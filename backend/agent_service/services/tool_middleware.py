"""Araç çağrısının kesişen kaygıları (H20 adım 2, ANAYASA §6.1 Ç1–Ç2): her biri `wrap_tool_call` ara katmanı ve
yürütmeyi ToolNode'a (`handler`) bırakır. Sıra (dıştan içe): iz → kurum kuralı → yazma kipi → adım → kayıtlı yanıt.

- **iz** (ADR-050): adımın adı, süresi, sonucu, kayıt sayısı; girdi / çıktı yok (§7.7). Adımın birikimleri
  (adım, kaynak, iz) araç iletisinin `artifact`'ında checkpoint'e girer: kurtarılan koşu onlardan sürer (7b).
- **kurum kuralı** (ADR-049): bağlı sistem çağrısından önce, yalnızca daraltır; `deny` → araç çalışmaz.
- **yazma kipi** (ADR-040, ADR-044, ADR-046): kuru çalıştırma, API'de otomatik onay, onay için durma (`interrupt`).
  Yazma aracı ToolNode'a yalnızca onaydan sonra, onaylanmış araç nesnesiyle gider (`request.override(tool=…)`).
- **adım**: süre sınırı, hata türü, kayıt kipi (ADR-047), `Step` ve akış olayı (`get_stream_writer`, Ç7), araç
  sonucu sözleşmesi (etiket + ipucu).
- **kayıtlı yanıt** (ADR-047, değerlendirme): bağlı sisteme gidilmez, yanıt kayıttan.

Harness'in kendi araçları (alt asistan, `arac_ara`) adımlarını kendileri yazar; buradaki katmanlar onlara dokunmaz.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from agent_service.domain import recorded as recorded_mod
from agent_service.domain import run_trail, tool_result
from agent_service.domain.agent import ActionDecision, AgentResult, ProposedAction, Step
from agent_service.domain.caller import CallerKey
from agent_service.domain.policy import Decision, auto_approved
from agent_service.domain.run_context import RunContext
from agent_service.ports import PendingActions, ToolCatalog
from agent_service.services.toolbox import McpBinding, Toolbox, ToolError
from hisar_core import tool_rules
from hisar_core.errors import AppError
from hisar_core.limits import Limit

log = logging.getLogger("hisar.agent")
CODE_STEP_OUTPUT = 4000                 # adımda gösterilen kod / çıktı (yalnızca portal)
MCP_ARGS_MAX = 10                       # adımda gösterilen bağlı sistem argümanı sayısı

Handler = Callable[[ToolCallRequest], Awaitable[Any]]


@dataclass
class ApprovalScope:
    """Bekleyen işlem kaydının anahtarı (ADR-054): alt asistanların önerileri kökün thread'ine ve asistanına bağlanır
    (karar kökte verilir); çağrı kimliği zincirle önekli (`d1/w1`); öneri hakkı zincir boyunca tek. Durma ve devam
    LangGraph'ındır (alt asistan iç içe grafik, H20 adım 5); bu yalnızca ürünün kayıt kuralı."""
    thread: str
    prefix: str
    slug: str
    claimed: list[str]


@dataclass
class ToolRun:
    """Bir ajan çalıştırmasının (kök ya da alt asistan) araç katmanlarının paylaştığı durum: asistan, yazma kipi,
    araç kutusu, biriken sonuç, onay kapsamı. Değişmez istek bağlamı (çağıran, kanal) burada değil,
    `runtime.context`'te (`RunContext`, Ç3)."""
    assistant: Any                              # AssistantDefinition
    write: Decision
    toolbox: Toolbox
    result: AgentResult
    timeout_s: int
    limits: Any                                 # TenantLimits
    approvals: ApprovalScope
    thread: str | None = None
    pending: PendingActions | None = None
    directory: ToolCatalog | None = None
    hint: Callable[[McpBinding | None, str, str], str | None] = lambda binding, name, status: None
    harness_tools: frozenset[str] = frozenset()     # adımını kendisi yazan araçlar (alt asistan, arac_ara)
    _rules: list = field(default_factory=list)

    async def rules(self, ctx: RunContext) -> list:
        if not self._rules and self.directory is not None:
            self._rules.append(await self.directory.rules(ctx.caller.tenant_id, self.assistant.mcp))
        return self._rules[0] if self._rules else []

    async def emit(self, event: dict) -> None:
        """Akış olayı (Ç7): akışlı koşuda `custom` parçası, değilse etkisiz."""
        get_stream_writer()(event)

    def binding(self, request: ToolCallRequest) -> McpBinding | None:
        return self.toolbox.binding(request.tool_call["name"])


def _message(request: ToolCallRequest, content: str) -> ToolMessage:
    call = request.tool_call
    return ToolMessage(content=content, tool_call_id=call["id"], name=call["name"])


def _ctx(request: ToolCallRequest) -> RunContext:
    return request.runtime.context


def _args(request: ToolCallRequest) -> dict:
    return dict(request.tool_call.get("args") or {})


def step_args(step: str, args: dict, caller: CallerKey, sealed: bool = False) -> dict:
    """Adımda gösterilen girdi. Bağlı sistem çağrısında girdinin tamamı (kısaltılmış) — çağıranın kendi verisi,
    portal ve API'de; gömülü pencerede gösterilmez (dış kullanıcıya iç sorgu gitmez). Loglanmaz (ANAYASA §7.7)."""
    if step == "kod_calistir" and sealed:                     # mühürlü ajanın kodu ortağın içeriğidir (MP K3)
        return {"dil": str(args.get("dil") or "python")}
    if step == "kod_calistir" and caller.is_portal_chat:      # kullanıcı kendi adımında kodu görür
        return {"dil": str(args.get("dil") or "python"), "kod": str(args.get("kod") or "")[:CODE_STEP_OUTPUT]}
    if step.startswith("mcp:") and not caller.is_embed:
        return {str(k)[:60]: (v[:200] if isinstance(v, str) else v if isinstance(v, int | float | bool) else
                              json.dumps(v, ensure_ascii=False)[:200])
                for k, v in list(args.items())[:MCP_ARGS_MAX]}
    return public_args(args)


def public_args(args: dict) -> dict:
    """Yanıttaki adım özeti: kısa, yalnızca bilinen alanlar."""
    keep = ("query", "document_id", "page_from", "page_to", "expression", "top_k", "dosya", "dil", "yol", "klasor")
    return {k: (v[:200] if isinstance(v, str) else v) for k, v in args.items() if k in keep}


def short(text: str) -> str:
    """Kullanıcıya gösterilecek kısa hata metni (tek satır, ≤ 300 karakter)."""
    return " ".join(text.split())[:300]


class ToolTrace(AgentMiddleware):
    """Koşu izi (ADR-050): en dıştaki katman; adımlar içeride yazılır, burada süre ve özet eklenir."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        result, toolbox = self._run.result, self._run.toolbox
        before, cited, traced = len(result.steps), len(toolbox.sources), len(result.trace)
        started_at = time.monotonic()
        try:
            out = await handler(request)
        finally:
            ms = int((time.monotonic() - started_at) * 1000)
            for s in result.steps[before:] or [Step(request.tool_call["name"], {}, False, "failed")]:
                result.trace.append({"k": "tool", "tool": s.tool[:120], "ok": s.ok, "ms": ms,
                                     **({"error": s.error} if s.error else {}),
                                     **({"count": s.count} if s.count is not None else {}),
                                     **({"pending": True} if s.pending else {})})
        if isinstance(out, ToolMessage) and out.artifact is None:
            run_id = _ctx(request).run_id
            out.artifact = run_trail.pack(result.steps[before:], toolbox.sources[cited:], result.trace[traced:],
                                          str(run_id) if run_id else None)
        return out


def restore_trail(messages: list, result: AgentResult, toolbox: Toolbox, run: str) -> None:
    """Kurtarılan koşu (H20 adım 7b): checkpoint'teki bu koşunun araç iletilerinin `artifact`'ından adımlar,
    kaynaklar ve iz (thread'de önceki koşularınki alınmaz)."""
    for message in messages:
        if isinstance(message, ToolMessage):
            steps, sources, trace = run_trail.unpack(message.artifact, run)
            result.steps.extend(steps)
            toolbox.restore_sources(sources)
            result.trace.extend(trace)


class ToolRules(AgentMiddleware):
    """Kurum kuralları (ADR-049): bağlı sistem çağrısından önce; `approve` sonucu yazma katmanına iletilir."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run
        self.forced: set[str] = set()                # kuralın onayı zorunlu kıldığı çağrılar (çağrı kimliği)

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, binding = self._run, self._run.binding(request)
        if binding is None:
            return await handler(request)
        args, ctx = _args(request), _ctx(request)
        verdict = tool_rules.evaluate(await run.rules(ctx), binding.connection_slug, binding.tool, args,
                                      run.assistant.slug, ctx.channel, binding.write)
        if verdict.effect == "approve":
            self.forced.add(str(request.tool_call.get("id") or ""))
        if verdict.effect != "deny":
            return await handler(request)
        rule = verdict.rule
        note = f"{rule.name}" + (f": {rule.message}" if rule.message else "")
        shown = step_args(binding.step, args, ctx.caller)
        run.result.steps.append(Step(binding.step, shown, False, "policy_denied",
                                     message=None if ctx.caller.is_embed else short(note)))
        await run.emit({"type": "step", "tool": binding.step, "ok": False, "arguments": shown,
                        "error": "policy_denied", **({} if ctx.caller.is_embed else {"message": short(note)})})
        if run.directory is not None and rule.id is not None:
            await run.directory.record_rule(ctx.caller.tenant_id, rule.id, binding.tool, "deny")
        log.info("agent.tool", extra={"tool": "mcp", "ok": False, "error": "policy_denied"})
        return _message(request, f"Araç başarısız: kurum kuralı bu çağrıyı engelledi ({note}). İşlemi bu girdilerle "
                                 "yapma; uygunsa girdiyi kurala uygun hâle getir, değilse kullanıcıya yapılamadığını "
                                 "ve nedenini söyle.")


class WriteGate(AgentMiddleware):
    """Yazma araçlarının bu kanaldaki kaderi (ADR-040/044/046): kuru, otomatik ya da onay için durma."""

    def __init__(self, run: ToolRun, rules: ToolRules, confirmed: Callable[[str], BaseTool]) -> None:
        """`confirmed`: araç adı → onaylanmış yürütmeyle aynı araç (ToolNode yalnızca onu çalıştırır)."""
        super().__init__()
        self._run, self._rules, self._confirmed = run, rules, confirmed

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, binding = self._run, self._run.binding(request)
        if binding is None or not binding.write:
            return await handler(request)
        args, call_id, ctx = _args(request), str(request.tool_call.get("id") or ""), _ctx(request)
        if run.write == "dry_run":
            return await self._dry_run(request, binding, args, ctx)
        forced = call_id in self._rules.forced
        action_id: uuid.UUID | None = None
        if not forced and auto_approved(ctx.channel, run.assistant.api_write, run.assistant.api_auto_tools,
                                        binding.tool):
            # API'de yöneticinin seçtiği araç: onaysız çalışır, denetime yazılır (ADR-046)
            if run.pending is not None:
                await run.pending.record_auto(ctx.caller.tenant_id, ctx.caller.user or "api", run.assistant.slug,
                                              binding.connection_slug, binding.tool)
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "decision": "auto"})
        else:
            approval = await self._await_approval(binding, args, call_id, ctx)
            if isinstance(approval, str):
                return _message(request, approval)
            action_id = approval
        response = await handler(request.override(tool=self._confirmed(request.tool_call["name"])))
        if action_id is not None:
            ok = not (isinstance(response, ToolMessage) and response.status == "error")
            run.result.decision = ActionDecision(action_id, "approved" if ok else "failed")
            if not ok and run.pending is not None:
                await run.pending.failed(ctx.caller.tenant_id, action_id)
        return response

    async def _dry_run(self, request: ToolCallRequest, binding: McpBinding, args: dict,
                       ctx: RunContext) -> ToolMessage:
        """Kuru çalıştırma (önizleme, değerlendirme): dış sisteme gitmez; açıkça işaretli."""
        run = self._run
        shown = step_args(binding.step, args, ctx.caller)
        run.result.steps.append(Step(binding.step, shown, True, None, dry_run=True))
        await run.emit({"type": "step", "tool": binding.step, "ok": True, "arguments": shown, "dry_run": True})
        log.info("agent.tool", extra={"tool": "mcp", "ok": True, "dry_run": True})
        return _message(request, "[kuru çalıştırma]\nİşlem yapılmadı (kuru çalıştırma). Gerçek kanalda kullanıcı "
                                 f"onayıyla şu çağrı yapılırdı: {binding.tool}("
                                 f"{json.dumps(args, ensure_ascii=False)[:500]}). Değişikliğin yapıldığını söyleme.")

    async def _await_approval(self, binding: McpBinding, args: dict, call_id: str,
                              ctx: RunContext) -> uuid.UUID | str:
        """Onay için dur (ADR-044): işlem yazılır, çalıştırma `interrupt` ile durur; karar gelince aynı
        çalıştırma buradan sürer. Devamda düğüm baştan çalışır — öneri (thread, çağrı) ile tekildir."""
        run = self._run
        assert run.pending is not None and ctx.caller.user is not None and run.thread is not None
        approvals, tenant = run.approvals, ctx.caller.tenant_id
        call_id = f"{approvals.prefix}{call_id}" if call_id else call_id     # alt asistanda zincirle önekli
        existing = await run.pending.find(tenant, approvals.thread, call_id) if call_id else None
        if existing is None:
            claimed = approvals.claimed
            if claimed and claimed[0] != call_id:          # await'ten önce: paralel çağrıda yarış yok
                return ("Bu cevapta zaten onay bekleyen bir işlem var. Başka yazma işlemi önerme; kullanıcı önce onu "
                        "onaylasın ya da vazgeçsin.")
            claimed.append(call_id)
            ttl = await run.limits.get(tenant, Limit.MCP_ACTION_TTL_S)
            # Kayıt kökün thread'i ve asistanıyla (ADR-054): karar kökte verilir, zincir oradan sürer
            saved = await run.pending.propose(tenant, ctx.caller.user, approvals.slug, binding.connection_slug,
                                              binding.tool, args, ttl, thread_id=approvals.thread,
                                              tool_call_id=call_id)
            run.result.pending_action = ProposedAction(saved.id, binding.connection, binding.tool, args,
                                                       saved.expires_at.isoformat())
            shown = step_args(binding.step, args, ctx.caller)
            run.result.steps.append(Step(binding.step, shown, True, None, pending=True))
            await run.emit({"type": "step", "tool": binding.step, "ok": True, "arguments": shown, "pending": True})
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "pending": True})
            action_id = saved.id
        else:
            action_id = existing.id
        decision = interrupt({"action_id": str(action_id)})      # ilk geçişte burada durur
        if decision == "approve":
            return action_id
        run.result.decision = ActionDecision(action_id, "rejected")
        run.result.steps.append(Step(binding.step, {}, False, "rejected"))
        await run.emit({"type": "step", "tool": binding.step, "ok": False, "arguments": {}, "error": "rejected"})
        log.info("agent.tool", extra={"tool": "mcp", "ok": False, "decision": "rejected"})
        return "Kullanıcı bu işlemi onaylamadı; işlem YAPILMADI. Bunu kısaca belirt."


class ToolSteps(AgentMiddleware):
    """Yürütme sonucunun adımı: süre sınırı, hata türü, kayıt kipi, adım + akış olayı, araç sonucu sözleşmesi."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, name = self._run, request.tool_call["name"]
        if name in run.harness_tools:
            return await handler(request)
        args = _args(request)
        step, binding = run.toolbox.step_name(name, args), run.binding(request)
        run.toolbox.last_exec = None
        error: str | None = None
        message: str | None = None
        ctx = _ctx(request)
        caller = ctx.caller
        if request.tool is None:                     # model listede olmayan bir araç uydurdu
            output, ok, error = f"Araç başarısız: Bilinmeyen araç: {name}", False, "failed"
        else:
            try:
                response = await asyncio.wait_for(handler(request), timeout=run.timeout_s)
                output, ok = str(response.content) if isinstance(response, ToolMessage) else str(response), True
            except ToolError as exc:
                output, ok = f"Araç başarısız: {exc}", False
                error = "tool_error" if step.startswith("mcp:") else "failed"
                message = short(str(exc)) if step.startswith("mcp:") and caller.is_portal_chat else None
            except TimeoutError:
                output, ok, error = f"Araç başarısız: {run.timeout_s} sn içinde yanıt vermedi", False, "timeout"
            except AppError as exc:                  # alt servis (rag, MCP geçidi) hatası: döngü sürer
                output, ok = f"Araç başarısız: {exc.message}", False
                error = "unreachable" if exc.code == "mcp_unreachable" else "failed"
                message = short(exc.message) if caller.is_portal_chat else None
        if ctx.record_mode and binding is not None and not binding.write:
            # Kayıt kipi (ADR-047): okunan yanıt senaryoya kaydedilmek üzere döner (loglanmaz)
            run.result.recorded.append({
                "connection": binding.connection_slug, "connection_name": binding.connection, "tool": binding.tool,
                "description": binding.description, "input_schema": binding.schema, "arguments": args,
                "response": output[:recorded_mod.RECORD_OUTPUT_MAX], "is_error": not ok,
                "truncated": len(output) > recorded_mod.RECORD_OUTPUT_MAX})
        # Araç sonucu sözleşmesi (docs/19 §3.3): etiket + ipucu; boş sonuç ayrı işaretli
        outcome = tool_result.classify(output, failed=not ok)
        shown = step_args(step, args, caller, run.assistant.sealed)
        # Kod çıktısı yalnızca kullanıcının kendi adımında (portal); API / gömmede ve mühürlü ajanda yok, loglanmaz
        code_out = output[:CODE_STEP_OUTPUT] if step == "kod_calistir" and caller.is_portal_chat \
            and not run.assistant.sealed else None
        run.result.steps.append(Step(step, shown, ok, error, message=message, count=outcome.count,
                                     empty=outcome.status == "empty", output=code_out))
        await run.emit({"type": "step", "tool": step, "ok": ok, "arguments": shown,
                        **({"output": code_out} if code_out else {}),
                        **({"error": error} if error else {}), **({"message": message} if message else {}),
                        **({"count": outcome.count} if outcome.count is not None else {}),
                        **({"empty": True} if outcome.status == "empty" else {})})
        kind = "mcp" if step.startswith("mcp:") else "skill" if step.startswith("skill:") else step
        log.info("agent.tool", extra={"tool": kind, "ok": ok, "outcome": outcome.status,
                                      **({"decision": "approved"} if binding is not None and binding.write else {})})
        rendered = tool_result.render(outcome, output, run.hint(binding, name, outcome.status))
        return ToolMessage(content=rendered, tool_call_id=request.tool_call["id"], name=name,
                           status="success" if ok else "error")


class RecordedAnswers(AgentMiddleware):
    """Değerlendirme (ADR-047): bağlı sistem çağrısı kayıtlı yanıttan; eşleşme yoksa açık "kayıtlı yanıt yok"
    hatası. Canlıya hiç düşmez."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        recorded, binding = _ctx(request).recorded, self._run.binding(request)
        if recorded is None or binding is None:
            return await handler(request)
        text, failed = recorded.answer(binding.connection, binding.tool, _args(request))
        if failed:
            raise ToolError(text[:300] or "bağlı sistem hata döndü")
        return _message(request, text or "Sonuç boş.")


def tool_layers(run: ToolRun, confirmed: Callable[[str], BaseTool]) -> list[AgentMiddleware]:
    """Araç katmanları, dıştan içe."""
    rules = ToolRules(run)
    return [ToolTrace(run), rules, WriteGate(run, rules, confirmed), ToolSteps(run), RecordedAnswers(run)]
