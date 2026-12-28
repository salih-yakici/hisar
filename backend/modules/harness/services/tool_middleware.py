"""Araç çağrısının kesişen kaygıları (H20 adım 2, ANAYASA §6.1 Ç1–Ç2): her biri `wrap_tool_call` ara katmanı ve
yürütmeyi ToolNode'a (`handler`) bırakır. Sıra (dıştan içe): iz → kurum kuralı → yazma kipi → adım → kayıtlı yanıt.

- **iz** (ADR-050): adımın adı, süresi, sonucu, kayıt sayısı; girdi / çıktı yok (§7.7). Adımın birikimleri
  (adım, kaynak, iz) araç iletisinin `artifact`'ında checkpoint'e girer: kurtarılan koşu onlardan sürer (7b).
- **kurum kuralı** (ADR-049): bağlı sistem çağrısından önce, yalnızca daraltır; `deny` → araç çalışmaz.
- **yazma kipi** (ADR-040, ADR-044, ADR-046, ADR-075): kuru çalıştırma, API'de otomatik onay, görevde kurala uyan
  onaysız yazma (kademe 3: bütçe, tekrar koruması, kullanıcı kimliği), onay için durma (`interrupt`).
  Yazma aracı ToolNode'a yalnızca onaydan sonra, onaylanmış araç nesnesiyle gider (`request.override(tool=…)`).
- **adım**: süre sınırı, hata türü, kayıt kipi (ADR-047), `Step` ve akış olayı (`get_stream_writer`, Ç7), araç
  sonucu sözleşmesi (etiket + ipucu).
- **kayıtlı yanıt** (ADR-047, değerlendirme): bağlı sisteme gidilmez, yanıt kayıttan.

Harness'in kendi araçları (alt asistan, alt görev, plan, `search_tools`) adımlarını kendileri yazar; buradaki katmanlar
onlara dokunmaz.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Protocol, cast

from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage
from langgraph.config import get_stream_writer
from langgraph.types import Command

from hisar_core.errors import AppError
from hisar_core.json_values import as_array, is_object
from modules.connections.contract import evaluate as evaluate_rules
from modules.harness.domain import recorded as recorded_mod
from modules.harness.domain import run_trail, tool_result
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.four_eyes import NoReplyError, UnansweredWriteError
from modules.harness.domain.policy import Decision
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.subtask import SharedSessions
from modules.harness.domain.tool_result import ToolStatus
from modules.harness.domain.wait import wait_kind
from modules.harness.domain.web_search import WEB_SEARCH
from modules.harness.domain.web_search import step_message as web_step_message
from modules.harness.ports import PendingActions, TaskAutonomy, ToolCatalog
from modules.harness.services.toolbox import McpBinding, Toolbox, ToolError
from modules.platform.contract import TenantLimits
from modules.studio.contract import WaitPhrase

log = logging.getLogger("hisar.agent")
CODE_STEP_OUTPUT = 4000                 # adımda gösterilen kod / çıktı (yalnızca portal)
STEP_RESULT_PREVIEW = 2000              # adımda gösterilen araç sonucu (yalnızca portal; adım ayrıntısı)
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
    # Bu yürütmede cevapsız kalan (bağlantı, araç) çiftleri: görevde o araç onaya düşer (CY2 G3); zincir boyunca tek
    unanswered: set[tuple[str, str]] = field(default_factory=set[tuple[str, str]])
    since: datetime = field(default_factory=lambda: datetime.now(UTC))   # yürütmenin başı: öncesi artık sürmüyor


@dataclass(frozen=True)
class SubRun:
    """Alt asistan / alt görev çalıştırmasının zincir bilgisi (ADR-047, ADR-054, AM3): `depth` zincirdeki yeri,
    `chain` üstteki asistanlar (döngü), `deadline` zincirin ortak süresi (monotonic), `scope` kökün onay kapsamı
    (bekleyen işlem kaydının anahtarı), `result` biriken sonuç (alt asistan durursa üstü onu okur), `resuming` kök
    kararla sürüyor; `shared`, `response_format`: alt görev kökün oturumlarını kullanır, tipli sonuç. Kök: `ROOT`."""
    depth: int = 0
    chain: tuple[str, ...] = ()
    deadline: float | None = None
    scope: ApprovalScope | None = None
    result: AgentResult | None = None
    resuming: bool = False
    shared: SharedSessions | None = None
    response_format: Any = None
    files: FileQuota | None = None              # koşunun dosya sayacı (SM): kökünkü; alt koşu aynısını kullanır


ROOT = SubRun()


@dataclass
class ToolRun:
    """Bir ajan çalıştırmasının (kök ya da alt asistan) araç katmanlarının paylaştığı durum: asistan, yazma kipi,
    araç kutusu, biriken sonuç, onay kapsamı. Değişmez istek bağlamı (çağıran, kanal) burada değil,
    `runtime.context`'te (`RunContext`, Ç3)."""
    assistant: AssistantDefinition
    write: Decision
    toolbox: Toolbox
    result: AgentResult
    timeout_s: int
    limits: TenantLimits
    approvals: ApprovalScope
    thread: str | None = None
    pending: PendingActions | None = None
    directory: ToolCatalog | None = None
    hint: Callable[[McpBinding | None, str, str], str | None] = lambda binding, name, status: None
    harness_tools: frozenset[str] = frozenset()     # adımını kendisi yazan araçlar (alt asistan, search_tools)
    autonomy: TaskAutonomy | None = None             # görevin onaysız yazmaları (OT O3)
    auto_calls: set[str] = field(default_factory=set[str])   # bu koşuda onaysız çalışan çağrılar ("kendisi yaptı")
    wait: Mapping[str, WaitPhrase] = field(default_factory=dict[str, WaitPhrase])   # kurumun bekleme ifadeleri (akış)
    _rules: list[Any] = field(default_factory=list[Any])
    _said: list[int] = field(default_factory=lambda: [0])

    async def rules(self, ctx: RunContext) -> list[Any]:
        if not self._rules and self.directory is not None:
            self._rules.append(await self.directory.rules(ctx.caller.tenant_id, self.assistant.mcp))
        return self._rules[0] if self._rules else []

    async def emit(self, event: dict[str, Any]) -> None:
        """Akış olayı (Ç7): akışlı koşuda `custom` parçası, değilse etkisiz."""
        get_stream_writer()(event)

    def started_event(self, tool: str) -> dict[str, Any] | None:
        """Araç başladı olayı (göç 0096): türü, yazı modu durum satırı ve sıradaki sesli cümle — araç adı yok (mühürlü
        ajanda da sızmaz). İfadesi olmayan tür (plan aracı) ya da akışsız koşu: yok. Ön arama da bunu kullanır."""
        kind = wait_kind(tool)
        return self.wait_event(kind) if kind else None

    def wait_event(self, kind: str) -> dict[str, Any] | None:
        """Bekleme olayı türüyle (araçsız bekleme, ör. akışın metni tuttuğu ilk tur: `general`, RM)."""
        phrase = self.wait.get(kind)
        if phrase is None:
            return None
        say = phrase.phrases[self._said[0] % len(phrase.phrases)] if phrase.phrases else None
        self._said[0] += 1
        return {"type": "step_started", "kind": kind, "status": phrase.status_line, "say": say}

    async def started(self, tool: str) -> None:
        """Araç başlıyor: olay akışa (grafiğin içinde, akış yazıcısıyla)."""
        if (event := self.started_event(tool)) is not None:
            await self.emit(event)

    async def add_step(self, step: Step) -> None:
        """Adımın tek yolu: mühürlü ajanda içeriği ayıklanır (MP adım 4b), sonuca eklenir ve akışa yayılır."""
        if step.tool.startswith("mcp:") and step.catalog is None:
            catalog, title = self.toolbox.label_of(step.tool)
            step = replace(step, catalog=catalog, title=title)
        shown = run_trail.seal_step(step, sealed=self.assistant.sealed, hide_tools=self.assistant.hide_tools)
        self.result.steps.append(shown)
        await self.emit(run_trail.step_event(shown))

    def binding(self, request: ToolCallRequest) -> McpBinding | None:
        return self.toolbox.binding(request.tool_call["name"])


def tool_message(request: ToolCallRequest, content: str) -> ToolMessage:
    call = request.tool_call
    return ToolMessage(content=content, tool_call_id=call["id"], name=call["name"])


class _TypedRequest(Protocol):
    """`ToolCallRequest.runtime` kütüphanede parametresiz `ToolRuntime` (bağlam tipi yazılmamış; dış kütüphane tip
    sınırı): bağlam her koşuda `RunContext` (`context_schema`)."""
    @property
    def runtime(self) -> ToolRuntime[RunContext | None, Any]: ...


def call_context(request: ToolCallRequest) -> RunContext:
    context = cast(_TypedRequest, request).runtime.context
    if context is None:
        raise RuntimeError("koşu bağlamı yok (RunContext)")
    return context


def call_args(request: ToolCallRequest) -> dict[str, Any]:
    return dict(request.tool_call.get("args") or {})


def step_args(step: str, args: dict[str, Any], caller: CallerKey) -> dict[str, Any]:
    """Adımda gösterilen girdi. Bağlı sistem çağrısında girdinin tamamı (kısaltılmış) — çağıranın kendi verisi,
    portal ve API'de; gömülü pencerede gösterilmez (dış kullanıcıya iç sorgu gitmez). Loglanmaz (ANAYASA §7.7).
    Mühürlü ajanda `ToolRun.add_step` ayrıca ayıklar (MP K3)."""
    if step == "run_code" and caller.is_portal_chat:      # kullanıcı kendi adımında kodu görür
        return {"language": str(args.get("language") or "python"),
                "code": str(args.get("code") or "")[:CODE_STEP_OUTPUT]}
    if step.startswith("mcp:") and not caller.is_embed:
        return {str(k)[:60]: (v[:200] if isinstance(v, str) else v if isinstance(v, int | float | bool) else
                              json.dumps(v, ensure_ascii=False)[:200])
                for k, v in list(args.items())[:MCP_ARGS_MAX]}
    return public_args(args)


def public_args(args: dict[str, Any]) -> dict[str, Any]:
    """Yanıttaki adım özeti: kısa, yalnızca bilinen alanlar."""
    keep = ("query", "document_id", "page_from", "page_to", "expression", "top_k", "file", "language", "path", "folder")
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
        message = _tool_message(out)
        if message is not None and message.artifact is None:
            run_id = call_context(request).run_id
            message.artifact = run_trail.pack(result.steps[before:], toolbox.sources[cited:], result.trace[traced:],
                                              str(run_id) if run_id else None)
        return out


def _tool_message(out: Any) -> ToolMessage | None:
    """Aracın iletisi: doğrudan ya da durumu da güncelleyen `Command`'ın içinde (`search_tools`)."""
    if isinstance(out, ToolMessage):
        return out
    if isinstance(out, Command) and is_object(out.update):
        return next((m for m in as_array(out.update.get("messages")) if isinstance(m, ToolMessage)), None)
    return None


def restore_trail(messages: list[Any], result: AgentResult, toolbox: Toolbox, run: str) -> None:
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
        self.auto: set[str] = set()                  # `auto` kuralına uyan çağrılar (ADR-049 eki; karar yazmada)
        self.second: dict[str, tuple[str, ...]] = {}  # `second` (dört göz, KK-B): çağrı → kuralın onaylayıcıları

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, binding = self._run, self._run.binding(request)
        if binding is None:
            return await handler(request)
        args, ctx = call_args(request), call_context(request)
        verdict = evaluate_rules(await run.rules(ctx), binding.connection_slug, binding.tool, args,
                                      ctx.rule_slug(run.assistant.slug), ctx.channel, write=binding.write)
        if verdict.effect in ("approve", "second"):
            self.forced.add(str(request.tool_call.get("id") or ""))
            if verdict.effect == "second" and verdict.rule is not None:
                self.second[str(request.tool_call.get("id") or "")] = verdict.rule.approvers
        elif verdict.effect == "auto":
            self.auto.add(str(request.tool_call.get("id") or ""))
        if verdict.effect != "deny":
            return await handler(request)
        rule = verdict.rule
        note = (rule.name + (f": {rule.message}" if rule.message else "")) if rule is not None else ""
        shown = step_args(binding.step, args, ctx.caller)
        await run.add_step(Step(binding.step, shown, False, "policy_denied",
                                message=None if ctx.caller.is_embed else short(note)))
        if run.directory is not None and rule is not None and rule.id is not None:
            await run.directory.record_rule(ctx.caller.tenant_id, rule.id, binding.tool, "deny")
        log.info("agent.tool", extra={"tool": "mcp", "ok": False, "error": "policy_denied"})
        return tool_message(request, f"Araç başarısız: kurum kuralı bu çağrıyı engelledi ({note}). İşlemi bu "
                                     "girdilerle yapma; uygunsa girdiyi kurala uygun hâle getir, değilse kullanıcıya "
                                     "yapılamadığını ve nedenini söyle.")


def step_detail(caller: CallerKey, output: str, started: float, limit: int = STEP_RESULT_PREVIEW) -> dict[str, Any]:
    """Adım ayrıntısı (Playground): sonucun başı ve süre yalnızca kullanıcının kendi adımında (portal); API / gömmede
    yok, mühürlüde sonuç ayıklanır (add_step), loglanmaz."""
    if not caller.is_portal_chat:
        return {}
    return {"output": output[:limit], "duration_ms": round((time.monotonic() - started) * 1000)}


async def _reply(call: Awaitable[Any], limit_s: float, *, write: bool) -> Any:
    try:
        return await asyncio.wait_for(call, timeout=limit_s)
    except (TimeoutError, NoReplyError) as exc:
        if write:
            raise UnansweredWriteError from exc
        raise


class ToolSteps(AgentMiddleware):
    """Yürütme sonucunun adımı: süre sınırı, hata türü, kayıt kipi, adım + akış olayı, araç sonucu sözleşmesi."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, name = self._run, request.tool_call["name"]
        await run.started(name if name in run.harness_tools else run.toolbox.step_name(name, call_args(request)))
        if name in run.harness_tools:
            return await handler(request)
        args = call_args(request)
        step, binding = run.toolbox.step_name(name, args), run.binding(request)
        error: str | None = None
        message: str | None = None
        link: str | None = None
        ctx = call_context(request)
        caller = ctx.caller
        started = time.monotonic()
        limit_s = run.toolbox.timeout_for(name, run.timeout_s)     # sunum aracı kendi istemci süresiyle (SM)
        if request.tool is None:                     # model listede olmayan bir araç uydurdu
            output, ok, error = f"Araç başarısız: Bilinmeyen araç: {name}", False, "failed"
        else:
            try:
                response = await _reply(handler(request), limit_s, write=binding is not None and binding.write)
                output, ok = str(response.content) if isinstance(response, ToolMessage) else str(response), True
            except ToolError as exc:
                output, ok = f"Araç başarısız: {exc}", False
                error = "tool_error" if step.startswith("mcp:") else "failed"
                message = short(str(exc)) if step.startswith("mcp:") and caller.is_portal_chat else None
                if step == WEB_SEARCH:      # sabit Türkçe neden (sınır / yapılamıyor); kaynak koruması okur (kabul 5)
                    message = web_step_message(str(exc))
            except TimeoutError:
                output, ok, error = f"Araç başarısız: {int(limit_s)} sn içinde yanıt vermedi", False, "timeout"
            except UnansweredWriteError:
                raise                                # sonucu bilinmeyen yazma: adımını yazma katmanı yazar (CY2)
            except AppError as exc:                  # alt servis (rag, MCP geçidi) hatası: döngü sürer
                output, ok = f"Araç başarısız: {exc.message}", False
                error = "unreachable" if exc.code == "mcp_unreachable" else "failed"
                message = short(exc.message) if caller.is_portal_chat else None
                if exc.code == "mcp_user_auth_required" and binding is not None:     # ADR-072
                    error, link = "auth_required", binding.connection_slug
                    output = (f"Araç çalışmadı: kullanıcı {binding.connection} hesabını henüz bağlamadı. Kullanıcıya "
                              f"sohbetteki “{binding.connection} hesabını bağla” düğmesiyle bağlamasını, sonra "
                              "isteği yinelemesini söyle. İşlemi yapmış gibi davranma.")
        if ctx.record_mode and binding is not None and not binding.write:
            # Kayıt kipi (ADR-047): okunan yanıt senaryoya kaydedilmek üzere döner (loglanmaz)
            run.result.recorded.append({
                "connection": binding.connection_slug, "connection_name": binding.connection, "tool": binding.tool,
                "description": binding.description, "input_schema": binding.schema, "arguments": args,
                "response": output[:recorded_mod.RECORD_OUTPUT_MAX], "is_error": not ok,
                "truncated": len(output) > recorded_mod.RECORD_OUTPUT_MAX})
        # Araç sonucu sözleşmesi (docs/19 §3.3): etiket + ipucu; boş sonuç ayrı işaretli
        outcome = tool_result.classify(output, failed=not ok)
        shown = step_args(step, args, caller)
        detail = step_detail(caller, output, started, CODE_STEP_OUTPUT if step == "run_code" else STEP_RESULT_PREVIEW)
        await run.add_step(Step(step, shown, ok, error, message=message, count=outcome.count,
                                empty=outcome.status == ToolStatus.EMPTY, link=link,
                                auto=str(request.tool_call.get("id") or "") in run.auto_calls, **detail))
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
        recorded, binding = call_context(request).recorded, self._run.binding(request)
        if recorded is None or binding is None:
            return await handler(request)
        text, failed = recorded.answer(binding.connection, binding.tool, call_args(request))
        if failed:
            raise ToolError(text[:300] or "bağlı sistem hata döndü")
        return tool_message(request, text or "Sonuç boş.")
