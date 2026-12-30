"""Harness'in kendi araçları (H20 adım 3): `search_tools` (ADR-048), alt asistan `ask_assistant` (ADR-047, ADR-054),
`read_tool_result` (BG) ve `current_time` (KSD2 K4). Hepsi adımını kendisi yazar (`tool_middleware` onlara dokunmaz)."""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Annotated, Any

from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, InjectedToolArg, StructuredTool
from langgraph.errors import GraphInterrupt
from langgraph.types import Command
from pydantic import BaseModel

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.domain import tool_result
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.context import READ_TOOL_RESULT
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.prompt import clock_text
from modules.harness.domain.run_context import RunContext
from modules.harness.ports import TenantLimits
from modules.harness.services.answer_checks import marked_message
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.call_trail import note_running
from modules.harness.services.detail_capture import capture_question
from modules.harness.services.harness import hisar_tool, search_tool
from modules.harness.services.run_result import delegate_output
from modules.harness.services.sub_run import absorb, failure_text
from modules.harness.services.tool_middleware import SubRun, ToolRun, step_detail
from modules.harness.services.tool_results import read_result
from modules.harness.services.tool_setup import DELEGATE_TOOL, SEARCH_TOOLS, ToolSetup
from modules.harness.services.toolbox import McpBinding, Toolbox

log = logging.getLogger("hisar.agent")


@dataclass
class SearchTool:
    """`search_tools`: elde olmayan aracı asistanın bağlantıları içinde arar, bulduklarını bu çalıştırmada kullanılır
    yapar (bir sonraki turda modele şemasıyla gider). Açılanlar grafiğin durumuna yazılır (`HisarState.hisar_opened`,
    Ç3): izin listesi oradan okunur, onaydan sonra sürünce `reopen` araç kutusuna geri koyar."""
    ctx: RunContext
    run: ToolRun
    setup: ToolSetup
    spare: dict[str, McpBinding]

    def as_tool(self, schema: dict[str, Any]) -> BaseTool:
        return search_tool(schema, self)

    async def __call__(self, args: dict[str, Any], call_id: str = "") -> str | Command[Any]:
        query = " ".join(str(args.get("query", "")).split())[:500]
        found = await self.setup.search_reserve(self.ctx.caller, self.run.assistant, self.spare, query) \
            if query else []
        if found:
            self.run.toolbox.add_mcp({k: self.spare.pop(k) for k in found})
        await self.run.add_step(Step(SEARCH_TOOLS, {"query": query}, True, None, count=len(found), empty=not found))
        log.info("agent.tool", extra={"tool": SEARCH_TOOLS, "ok": True, "count": len(found)})
        if not found:
            return "Uygun araç bulunamadı."
        listing = "\n".join(f"- {k}: {_description(self.run.toolbox.binding(k))[:200]}" for k in found)
        text = f"Şu araçlar artık kullanılabilir (bir sonraki adımda çağırabilirsin):\n{listing}"
        return Command(update={"hisar_opened": list(found), "messages": [
            ToolMessage(content=text, tool_call_id=call_id, name=SEARCH_TOOLS)]})


async def reopened(agent: Any, config: dict[str, Any], toolbox: Toolbox, spare: dict[str, McpBinding], *,
                   resumed: bool) -> Any:
    """Onaydan devam / kurtarma (`resumed`, checkpoint'li grafik): son durum; durumdaki açılmış araçlar
    (`hisar_opened`, DZ3 A4) bu koşunun araç kutusuna geri konur. Yeni ya da checkpoint'siz koşuda None."""
    if not resumed or agent.checkpointer is None:
        return None
    snapshot = await agent.aget_state(config)
    opened = {k: spare.pop(k) for k in snapshot.values.get("hisar_opened") or () if k in spare}
    if opened:
        toolbox.add_mcp(opened)
    return snapshot


# Model yönlendirmesi (açıklama metni ai-quality onayıyla, BG adım 3)
READ_TOOL_RESULT_SCHEMA: dict[str, Any] = {"type": "function", "function": {
    "name": READ_TOOL_RESULT,
    "description": (
        "Bağlam sınırı için kısaltılmış ya da konuşma özetiyle bağlamdan çıkmış önceki bir araç sonucunun "
        "tamamını olduğu gibi okur. Böyle bir sonuçtaki ayrıntı gerektiğinde kullan. Kısaltılan sonucun yerindeki "
        "notta ref, araç adı ve karakter sayısı yazar; ref vermeden çağırınca okunabilir sonuçlar başvuru, araç "
        "adı ve karakter sayısıyla listelenir. Tamamı bağlama geri gelir ve yer kaplar. Tarayıcı sayfaları "
        "saklanmaz; gerekiyorsa adresi yeniden aç."),
    "parameters": {"type": "object", "properties": {"ref": {
        "type": "string",
        "description": ("Okunacak sonucun başvurusu (nottaki ref= değeri). Boş bırakırsan okunabilir sonuçlar "
                        "listelenir.")}}}}}


CURRENT_TIME = "current_time"
# Saat araçla (KSD2 K4): gizli saat notu yok; model saati yalnızca gerektiğinde ister (tarih ve hafta günü talimatta)
CURRENT_TIME_SCHEMA: dict[str, Any] = {"type": "function", "function": {
    "name": CURRENT_TIME,
    "description": ("Şu anki saati ve tarihi kurumun saat diliminde verir. Yalnızca saat ya da dakika gerektiğinde "
                    "çağır; bugünün tarihi ve hafta günü talimatta var."),
    "parameters": {"type": "object", "properties": {}}}}


def clock_tool(run: ToolRun, now: Callable[[], datetime], timezone: str) -> BaseTool:
    """`current_time`: kurumun saati (`RunState.now`, dilimi `timezone`), salt okunur, onaysız; adımını kendisi yazar
    (argümansız, içerik yok)."""
    async def _call(args: dict[str, Any]) -> str:
        await run.add_step(Step(CURRENT_TIME, {}, True, None))
        return clock_text(now(), timezone)

    return hisar_tool(CURRENT_TIME_SCHEMA, _call)


class _ReadArgs(BaseModel):
    """`read_tool_result` girdisi; koşunun durumu ToolNode'dan (`runtime` adlı enjekte argüman, `ToolRuntime.state`).
    Şemada `Any`: çerçevenin nesnesi doğrulanmaz, serileştirilmez."""
    ref: Any = ""                       # model çıktısı (dış sınır): tür aracın içinde daraltılır
    runtime: Annotated[Any, InjectedToolArg] = None


def read_tool(run: ToolRun | None = None) -> BaseTool:
    """`read_tool_result` (BG, K3′/K4′): koşunun grafik durumundan okur (önce `messages`, yoksa `hisar_tool_results`);
    saklanan metin aynen döner. Şema aynen modele (`metadata.openai`). `run` verilmişse `search_tools` gibi kendi
    adımını yazar (sürüm 8): girdi yalnızca başvuru, içerik yok; bulunamayan / tarayıcı başvurusu başarısız adım."""
    fn = READ_TOOL_RESULT_SCHEMA["function"]

    async def _call(runtime: ToolRuntime[Any, Any], ref: Any = "") -> str:
        key = str(ref or "").strip()
        text, ok = read_result(runtime.state, key)
        if run is not None:
            await run.add_step(Step(READ_TOOL_RESULT, {"ref": key[:200]} if key else {}, ok,
                                    None if ok else "failed"))
        return text

    return StructuredTool(name=fn["name"], description=fn["description"], args_schema=_ReadArgs, coroutine=_call,
                          metadata={"openai": READ_TOOL_RESULT_SCHEMA})


SubRunner = Callable[..., Awaitable[AgentResult]]


def _description(binding: McpBinding | None) -> str:
    return (binding.description or "") if binding is not None else ""


@dataclass
class DelegateTool:
    """Alt asistan: aynı anahtar, aynı kanal; cevabı araç sonucu olarak döner. Yazma önerisi kökün onay kartı olur:
    alt asistanın interrupt'ı LangGraph'ın iç içe grafik mekanizmasıyla kökü durdurur; karar gelince tek
    `Command(resume)` iki seviyeyi de sürer (§15.14)."""
    ctx: RunContext
    run: ToolRun
    delegates: dict[str, str]
    resolver: AssistantResolver
    limits: TenantLimits
    sub_run: SubRunner                          # motorun `run`'ı (alt asistan aynı motorla)
    pausable: bool                              # kök durdurulabilir (checkpointer var): alt asistan onay isteyebilir
    depth: int
    chain: tuple[str, ...]
    deadline: float | None
    # Koşunun alt koşu yuvası, alt görevle ortak (`RunGraph.graph`): kurumun kapısından yer almaz (ADR-087)
    slots: asyncio.Semaphore
    resuming: bool = False                      # kök kullanıcının kararıyla sürüyor
    files: FileQuota | None = None              # koşunun dosya sayacı (SM): alt asistan kökünkünü kullanır

    async def __call__(self, args: dict[str, Any], call_id: str = "") -> str | ToolMessage:
        ctx, run, result, approvals = self.ctx, self.run, self.run.result, self.run.approvals
        caller, tenant, assistant = ctx.caller, ctx.caller.tenant_id, run.assistant
        started = time.monotonic()
        slug, question = str(args.get("assistant", "")).strip(), str(args.get("question", "")).strip()[:4000]
        step_name = f"assistant:{slug}"
        shown = {"assistant": slug} if caller.is_embed else {"assistant": slug, "question": question[:200]}
        children: tuple[Step, ...] = ()
        error: str | None = None
        child = AgentResult(answer="")
        if slug not in self.delegates or not question:
            output, ok, error = (f"Araç başarısız: geçerli asistanlar {', '.join(self.delegates)}; soru boş olamaz",
                                 False, "failed")
        else:
            # Alt asistan bu aracın içinde iç içe grafik olarak koşar (H20 adım 5): durursa interrupt kökün thread'ine
            # LangGraph ad alanıyla yazılır ve buradan yukarı taşınır; kökün kararıyla (Command(resume)) kaldığı yerden
            # sürer. Kayıt anahtarı: kökün thread'i + çağrı yolu öneki + kökün asistanı. Biriken sonuç (`child`;
            # başarıda dönen sonucun kendisi) her çıkışta köke aktarılır (`absorb`).
            note_running(step_name)
            try:
                sub_assistant, sub_caller, sub_collections = await self.resolver.resolve(
                    caller, slug, {"metadata": {}}, ctx.channel, delegate=True, environment=ctx.environment)
                if not sub_assistant.sealed:
                    capture_question(str(args.get("question", "")).strip())
                limit = float(await self.limits.get(tenant, Limit.DELEGATE_TIMEOUT_S))
                if self.deadline is not None:
                    limit = max(1.0, min(limit, self.deadline - time.monotonic()))
                sub_scope = replace(approvals, prefix=f"{approvals.prefix}{call_id}/") if self.pausable else None
                async with self.slots:
                    sub = await asyncio.wait_for(self.sub_run(
                        replace(ctx, caller=sub_caller), sub_assistant,
                        [{"role": "user", "content": question}], sub_collections, None,
                        write=self.resolver.sub_write(ctx, sub_assistant, approvals=sub_scope is not None),
                        sub=SubRun(depth=self.depth + 1, chain=(*self.chain, assistant.slug),
                                   deadline=time.monotonic() + limit, scope=sub_scope, result=child,
                                   resuming=self.resuming, files=self.files, queue=run.queue,
                                   trail=run.trail.child(call_id, sealed=sub_assistant.sealed))), timeout=limit)
            except GraphInterrupt:
                # Alt asistan onay bekliyor: kart bu (kök) çalıştırmanın; zincir karta yazılır, durma yukarı taşınır
                proposed = child.pending_action
                await run.add_step(Step(step_name, shown, True, None, pending=proposed is not None,
                                        children=tuple(child.steps)))
                log.info("agent.tool", extra={"tool": "delegate", "ok": True, "pending": proposed is not None})
                if proposed is not None:
                    result.pending_action = replace(proposed, via=(slug, *proposed.via))
                raise
            except TimeoutError:
                output = failure_text("Araç başarısız: alt asistan zamanında cevap vermedi", child)
                ok, error = False, "timeout"
            except AppError as exc:
                output, ok, error = failure_text(f"Araç başarısız: {exc.message}", child), False, "failed"
            else:
                output, ok = delegate_output(sub), True
                if sub.decision is not None:
                    result.decision = sub.decision
            finally:
                absorb(result, child)             # harcama, kullanım ve kayıtlı okumalar üst çalıştırmaya
            children = tuple(child.steps)
        await run.add_step(Step(step_name, shown, ok, error, children=children,
                                not_found=child.not_found is not None, **step_detail(caller, output, started)))
        log.info("agent.tool", extra={"tool": "delegate", "ok": ok})
        rendered = tool_result.render(tool_result.classify(output, failed=not ok), output)
        # Yazma yürütüldüyse (hata / zaman aşımıyla bitse de) kökün iletisi işaretli
        return marked_message(rendered, tool_call_id=call_id, name=DELEGATE_TOOL, executed=child.executed_write,
                              unknown=child.unknown_write)
