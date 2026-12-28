"""Kesintili çalıştırma ve bitiş (ADR-044): checkpoint ve onay kararıyla devam, mühürlü thread işareti (MP D3), son
durumdan cevap; onayda durduysa durum saklanır, değilse thread silinir (arka plan koşusunda sonuç kaydedildikten
sonra: arada düşen koşu biten grafikten aynı cevapla kurtarılır, CY)."""
from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import Command

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.harness.domain.agent import ActionDecision, AgentResult
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.decision import DecisionKind
from modules.harness.domain.four_eyes import ActionStatus
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_trail import RUN_KEY, SEALED_KEY
from modules.harness.ports import Library, PendingAction, PendingActions, ToolCatalog
from modules.harness.services.answer_checks import (
    AWAITING_APPROVAL,
    PLAN_NOTICE,
    executed_write,
    from_fallback,
    unknown_write,
)
from modules.harness.services.approval_check import APPROVAL_STALE, still_open
from modules.harness.services.context_summary import new_summary
from modules.harness.services.plan_tool import notice
from modules.harness.services.plan_view import turn_start
from modules.harness.services.run_layers import RunState
from modules.harness.services.run_result import finish_answer
from modules.harness.services.tool_middleware import ApprovalScope
from modules.harness.services.write_gate import INNER_CARDS, OWN_CARDS

Checkpoints = Callable[[uuid.UUID], Awaitable[Any]]      # kiracı → checkpointer (ADR-044)


async def resume_thread(pending_actions: PendingActions | None, ctx: RunContext, assistant: AssistantDefinition,
                        action: ApprovalDecision, saver: Any, directory: ToolCatalog | None) -> PendingAction:
    """Kullanıcının kararı (ADR-044): işlem kilitlenip karar yazılır; işlem döner (`thread_id`: aynı çalıştırma).
    Durum yoksa (süre doldu, süpürüldü, eski kayıt) işlem başarısız sayılır ve süresi doldu denir.
    Onayda (düzenleyerek onay dahil) araç hâlâ açık mı diye bakılır (ARC); araç değişse de ret ve not sürer.
    İstisna: asistanda yazma tümüyle kapatıldıysa (kart açabilen başka özelliği de yoksa) karar, ret dahil, buraya
    gelmeden `mcp_action_not_found` alır (`agent_runner.py`). Kurtarmada burada bakılmaz: işlem
    düşmeden önce çalışmış olabilir, çalışacaksa `WriteGate` yürütmeden hemen önce bakar."""
    caller = ctx.caller
    assert pending_actions is not None and caller.user is not None
    pending = await pending_actions.decide(caller.tenant_id, action.id, caller.user, assistant.slug,
                                           approve=action.approved,
                                           again=ctx.recovering, edited=action.kind == DecisionKind.EDIT)
    state = await saver.aget_tuple({"configurable": {"thread_id": pending.thread_id}}) \
        if saver is not None and pending.thread_id else None
    if state is None:
        await pending_actions.failed(caller.tenant_id, action.id)
        raise AppError("mcp_action_expired", 410, APPROVAL_STALE)
    if action.approved and not ctx.recovering and (pending.connection_slug, pending.tool) not in OWN_CARDS \
            and not await still_open(directory, caller.tenant_id, pending):
        await pending_actions.failed(caller.tenant_id, action.id)
        if saver is not None and ctx.thread is None:
            await saver.adelete_thread(pending.thread_id)        # sürmeyecek: durum tutulmaz (thread'inki kalır)
        raise AppError("mcp_action_expired", 410, APPROVAL_STALE)
    return pending


async def sealed_thread(saver: Any, thread: str | None) -> bool:
    if thread is None:
        return False
    last = await saver.aget_tuple({"configurable": {"thread_id": thread}})
    meta: dict[str, Any] = (last.metadata or {}) if last is not None else {}
    return bool(meta.get(SEALED_KEY))


def plan_pauses(assistant: AssistantDefinition) -> bool:
    """Plan durabilir mi (PY): plan onayı ya da adımlarda yazma olabilir. Yazmasız planlı koşu (genel sohbet)
    checkpoint'e yazılmaz: durma (interrupt) yoktur."""
    return assistant.plan_approval or bool(assistant.write_connections) or assistant.browser


async def checkpoint(r: RunState, action: ApprovalDecision | None, checkpoints: Checkpoints | None,
                     pending: PendingActions | None, directory: ToolCatalog | None) -> None:
    """Kesintili çalıştırma (ADR-044, arka plan koşusu H20 7b): durum checkpointer'da; alt asistan kökünkini iç içe
    kullanır. Kurtarma (DBOS): thread'in son checkpoint'i bu koşununsa grafik oradan sürer."""
    ctx, nested, scope = r.ctx, r.sub.depth > 0, r.sub.scope
    # Kararla süren koşu (ARC D-E3): onay beklerken yazma aracı kapandıysa da durum okunur, ret ve not sürer
    writes = action is not None or r.web_write or any(b.write for b in r.mcp.values())
    pausable = (r.write == "approve" and writes) or (
        (bool(r.delegates) or r.subtasks or (r.plan_on and plan_pauses(r.assistant))) and ctx.approvals_ready
        and ctx.channel in ("portal", "api", "embed")) \
        or ctx.durable \
        or ctx.thread is not None or (r.long_memory is not None and ctx.approvals_ready)
    r.saver = await checkpoints(ctx.caller.tenant_id) \
        if pausable and not nested and checkpoints is not None else None
    if ctx.thread is not None and not nested and r.saver is None:
        raise AppError("internal_error", 500, "Thread koşusu checkpointer olmadan yürütülemez")
    # Thread koşusu kendi thread'inde (8a); arka plan koşusunun thread'i koşu kimliği (7b); yoksa geçici
    r.thread = scope.thread if nested and scope is not None else (
        (ctx.thread or (str(ctx.run_id) if ctx.durable else str(uuid.uuid4()))) if r.saver is not None else None)
    # Öneriler kökün thread'ine bağlanır; bu çalıştırmada öneri hakkı tek (paralel çağrılarda ve alt asistanlarda)
    r.approvals = scope or ApprovalScope(r.thread or "", "", r.assistant.slug, [])
    r.resumed = action is not None
    if action is not None:
        saved = await resume_thread(pending, ctx, r.assistant, action, r.saver, directory)
        r.thread = str(saved.thread_id)
        if saved.status != ActionStatus.PENDING:   # kurtarma: karar uygulanmıştı; çağrı yeniden koşarsa üstüne yazılır
            r.result.decision = ActionDecision(saved.id, _outcome(saved))
        r.approvals.thread = r.thread              # kök: öneriler devam edilen thread'e bağlı
    if r.own_browser is not None:
        r.own_browser.bind(r.thread)        # onayla duran koşu sürünce aynı tarayıcı (aynı sayfa) bulunur
    if ctx.recovering and not nested and r.saver is not None and r.thread is not None:
        last = await r.saver.aget_tuple({"configurable": {"thread_id": r.thread}})
        r.recovered = last is not None and last.metadata.get(RUN_KEY) == str(ctx.run_id)


def _outcome(saved: PendingAction) -> ActionStatus:
    """Kararı verilmiş işlemin koşudaki sonucu, satırından. Onaylanmış ama dış çağrısı hiç başlamamış yazma yapılmadı
    (düzenlemeyi kural engelledi): `rejected`. Plan ve bellek kartında dış çağrı yoktur, onayları olduğu gibi."""
    if saved.status == ActionStatus.APPROVED and not saved.started \
            and (saved.connection_slug, saved.tool) not in INNER_CARDS:
        return ActionStatus.REJECTED
    return saved.status


async def graph_input(r: RunState, state: Any, history: list[Any], action: ApprovalDecision | None) -> Any:
    """Grafiğin girdisi. Karar yalnız kendi işleminin bekleyen kesintisine, kesinti kimliğiyle verilir (CY; düz devam
    değeri iç içe grafiğin sonraki kesintisine de uygulanırdı). Kurtarılan koşuda karar zaten uygulanmışsa grafik son
    durumdan sürer; bekleyen başka kart yeniden gösterilir ve koşunun tek öneri hakkı onundur."""
    if action is None and not r.recovered:
        return {"messages": history}
    waiting = {str(i.value.get("action_id")): i.id for i in (state.interrupts if state is not None else ())
               if is_object(i.value)}
    if action is not None and str(action.id) in waiting:
        return Command(resume={waiting[str(action.id)]: action.resume()})
    if action is not None and not r.ctx.recovering:       # durum bu işlemi beklemiyor: süresi doldu sayılır
        await r.tool_run.pending.failed(r.ctx.caller.tenant_id, action.id)
        raise AppError("mcp_action_expired", 410, APPROVAL_STALE)
    r.approvals.claimed.extend(waiting)
    return None


async def finish(r: RunState, agent: Any, config: dict[str, Any], final: dict[str, Any],
                 library: Library) -> AgentResult:
    """Son durumdan cevap; onayda durduysa durum saklanır, değilse thread silinir; `finish_answer`. Arka plan koşusunda
    silme `result.release` ile sonucu kaydedene bırakılır (CY)."""
    result, saver, ctx = r.result, r.saver, r.ctx
    if result.pending_action is None and (ctx.resuming or ctx.recovering) and saver is not None \
            and (await agent.aget_state(config)).interrupts:
        # Koşu var olan kartta durdu ama kart gösterilemez (`approval_card.show_again`): karar başka yerden verilmiş
        raise AppError("mcp_action_decided", 409, "Bu işlem için zaten karar verildi")
    if r.summarize_history:
        result.summary, result.summary_covered = new_summary(final.get("messages") or [], r.history_count)
    messages: list[Any] = final.get("messages") or []
    result.executed_write |= executed_write(messages)          # kurtarılan alt koşuda yazma önceki süreçte olabilir
    result.unknown_write = unknown_write(messages)
    notice = plan_notice(r, messages)
    # Yedek: bu süreçteki izden (`trace_event`) ya da turun önceki süreçte yazılmış cevaplarından
    result.fallback_used |= any(isinstance(m, AIMessage) and from_fallback(m, r.model)
                                for m in messages[turn_start(messages):])
    last = messages[-1] if messages else None
    answer = last.content if isinstance(last, AIMessage) and isinstance(last.content, str) else ""
    result.structured = final.get("structured_response")
    answer = getattr(result.structured, "summary", None) or answer
    if notice and result.pending_action is None:            # planın sabit notu (PY): kod ekler, model yazmaz
        answer = f"{answer.rstrip()}\n\n{notice}" if answer.strip() else notice
    if saver is not None and r.thread is not None:
        if result.pending_action is not None:
            # Onayda durdu: durum karar ya da süre dolana kadar saklanır (süpürücü siler)
            answer = answer.strip() or AWAITING_APPROVAL
        elif ctx.thread is None:
            release = partial(saver.adelete_thread, r.thread)     # bitti: durum tutulmaz (kalıcı thread'inki kalır)
            if ctx.durable:
                result.release = release
            else:
                await release()
    result = await finish_answer(result, answer, r.assistant, r.toolbox.sources, r.collections,
                                 attached=r.attached, caller=ctx.caller, library=library,
                                 needs_documents=r.needs_documents)
    if result.guarded and saver is not None and ctx.thread is not None and isinstance(last, AIMessage):
        # Thread'in durumu da sızan metni taşımasın: aynı ileti kimliğiyle sabit cevap (LangGraph add_messages)
        await agent.aupdate_state(config, {"messages": [AIMessage(content=result.answer, id=last.id)]})
    return result


def plan_notice(r: RunState, messages: list[Any]) -> str:
    """Planın cevaba eklenen notu: plan aracı koştuysa onun notu; zorunlu iş akışı satırı olan asistanda kök
    çalıştırmada plan hiç koşmadıysa "zorunlu adım yapılmadı" (security koşul 5, yönetici kararı: garanti yazılandan
    geniş görünmez). Plan kapalı ses kanalında da (telefon dahil) not eklenir: garanti kanaldan bağımsızdır.
    Kurtarılan ya da onaydan sonra süren koşuda plan önceki istekte koşmuş olabilir: not bu turun plan iletisinden."""
    if r.plan_notice is not None:
        return r.plan_notice
    saved = next((m.additional_kwargs[PLAN_NOTICE] for m in messages[turn_start(messages):]
                  if PLAN_NOTICE in m.additional_kwargs), None)
    if saved is not None:
        return str(saved)
    return notice(None, r.assistant.workflow, ask=False) if r.sub.depth == 0 else ""
