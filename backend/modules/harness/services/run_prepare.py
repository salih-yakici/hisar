"""Koşu hazırlığı (motorun ilk aşamaları, docs/07): araç seçimi, katmanlı talimat, bağlam bütçesi ve ön arama.
Aşamalar ortak `RunState`'i doldurur; grafik ve çalıştırma `run_graph.py`'de."""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import SystemMessage

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.harness.domain.attachments import Attachment, attachment_message
from modules.harness.domain.browser import WRITE as WEB_WRITE
from modules.harness.domain.context import CONTEXT_TOO_LONG_MESSAGE, READ_TOOL_RESULT, current_question
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.plan import PLAN_TOOL, PLAN_TOOL_SCHEMA
from modules.harness.domain.prompt import Connection, HarnessPrompt, PromptEnvironment, compose
from modules.harness.domain.run_images import images_message
from modules.harness.domain.run_trail import seal_step
from modules.harness.domain.subtask import SUB_TASK_TOOL
from modules.harness.domain.subtask import tool_schema as subtask_schema
from modules.harness.ports import (
    AssistantCatalog,
    Calculator,
    Library,
    McpTools,
    PendingActions,
    SearchGateway,
    TaskAutonomy,
    TenantLimits,
    ToolCatalog,
)
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.context_summary import fit_history
from modules.harness.services.harness_tools import CURRENT_TIME, CURRENT_TIME_SCHEMA, READ_TOOL_RESULT_SCHEMA
from modules.harness.services.long_memory import PROPOSE_MEMORY, RECALL, REMEMBER, REMEMBER_USER, memory_context
from modules.harness.services.retrieval_router import RetrievalRouter
from modules.harness.services.run_layers import RunState, Sink, prompt_hints
from modules.harness.services.subtask_tool import scoped_browser
from modules.harness.services.token_budget import TOKEN_CHARS, TOKEN_COUNTER
from modules.harness.services.tool_middleware import ToolRun
from modules.harness.services.tool_setup import (
    DELEGATE_TOOL,
    SEARCH_TOOLS,
    SEARCH_TOOLS_SCHEMA,
    ToolSetup,
    delegate_schema,
    fit_tool_schemas,
)
from modules.harness.services.toolbox import Toolbox
from modules.studio.contract import WaitPhraseSource

log = logging.getLogger("hisar.agent")
ATTACHMENT_MIN_RESERVE = 500        # doküman aracı olmayan asistanda ek varken model cevabı dışında bırakılan pay


class RunPreparation:
    def __init__(self, *, limits: TenantLimits, setup: ToolSetup, search: SearchGateway, library: Library,
                 mcp_tools: McpTools | None, calculator: Calculator | None, resolver: AssistantResolver,
                 store: AssistantCatalog, harness: HarnessPrompt | None, router: RetrievalRouter,
                 wait_phrases: WaitPhraseSource | None, pending: PendingActions | None,
                 mcp_directory: ToolCatalog | None, autonomy: TaskAutonomy | None) -> None:
        self._limits, self._setup, self._search, self._library = limits, setup, search, library
        self._mcp_tools, self._calculator, self._resolver, self._store = mcp_tools, calculator, resolver, store
        self._harness, self._router, self._wait_phrases = harness, router, wait_phrases
        self._pending, self._mcp_directory, self._autonomy = pending, mcp_directory, autonomy

    async def select_tools(self, r: RunState, messages: list[dict[str, Any]],
                           attachments: list[Attachment] | None) -> None:
        """Araç seçimi: katalog ve anlamsal seçim (ADR-048; soruya en yakın araçlar, kalanlar `search_tools` ile),
        kod çalıştırma, tarayıcı (TA: yalnızca kök; yazma kapalıysa yazan araçlar yok), web araması (WA), sunum (SM),
        alt asistan ve alt görev."""
        ctx, assistant, tenant, depth, shared = r.ctx, r.assistant, r.ctx.caller.tenant_id, r.sub.depth, r.sub.shared
        chosen, spare, r.blocked = await self._setup.mcp_bindings(
            ctx, assistant, allow_write=r.write != "deny" and assistant.mcp_write,
            question=current_question(messages))
        r.mcp, r.result.mcp_tools_dropped = fit_tool_schemas(  # şemalar büyük olabilir; sığmayan araç verilmez
            chosen, r.budget * await self._limits.get(tenant, Limit.MCP_SCHEMA_BUDGET_PCT) // 100)
        r.spare = {**spare, **{k: v for k, v in chosen.items() if k not in r.mcp}}
        if r.result.mcp_tools_dropped:
            log.info("agent.mcp_tools_trimmed", extra={"dropped": r.result.mcp_tools_dropped, "kept": len(r.mcp)})
        r.code = (shared.code if assistant.code_exec else None) if shared else await self._setup.code_tools(
            ctx, assistant, attachments or [], depth)
        r.own_browser = await self._setup.browser_tools(ctx, assistant, write=r.write != "deny"
                                                        and not assistant.browser_read_only) if depth == 0 else None
        r.browser = scoped_browser(r.own_browser, shared, assistant, r.write)
        r.toolbox = Toolbox(ctx.caller, assistant.tools, r.collections, self._search, self._library, r.mcp,
                            self._mcp_tools, assistant.skills, r.code, calculator=self._calculator, browser=r.browser,
                            document_chars=await self._limits.get(tenant, Limit.DOCUMENT_RESULT_CHARS),
                            web_search=await self._setup.web_search(ctx, assistant, r.timeout_s),
                            presentation=await self._setup.presentation(ctx, assistant, r.result, r.files))
        r.web_write = r.browser is not None and any(n in WEB_WRITE for n in r.browser.tools())
        r.delegates = await self._resolver.delegates(tenant, assistant, depth, r.sub.chain)
        r.subtasks = assistant.subtasks and depth == 0

    async def prompt(self, r: RunState, messages: list[dict[str, Any]]) -> None:
        """Katmanlı talimat (docs/19 §3.1: platform > kurum > asistan > ortam), araç şemaları, sabit kısmın jetonu."""
        assistant, mcp, write = r.assistant, r.mcp, r.write
        env = PromptEnvironment(
            today=r.now().date(), channel=r.ctx.channel, timezone=r.timezone,
            connections=tuple(dict.fromkeys(Connection(b.connection, b.context) for b in mcp.values())),
            write_tools=tuple(b.tool for b in mcp.values() if b.write and write == "approve"),
            # Onaylı yazma açık ama bu kanalda yazma aracı yok: model nerede yapılabildiğini söylesin (ADR-040)
            write_blocked=assistant.mcp_write and bool(mcp) and write == "deny",
            extra=prompt_hints(r) + (await memory_context(r.long_memory, messages)),
            # Ulaşılamadı / erişim yok (YT3 K9) ayrı: dokümansız asistanda kaynak koruması yok, uydurmasın diye söylenir
            unreachable=bool(assistant.mcp) and not mcp and r.blocked != "all", access_blocked=r.blocked != "none")
        r.system_prompt = compose(self._harness, await self._store.tenant_instructions(r.ctx.caller.tenant_id),
                                  assistant.system_prompt, env,
                                  tuple((k.slug, k.name, k.description) for k in assistant.skills),
                                  sealed=assistant.sealed)
        r.result.harness_version = self._harness.version if self._harness else None
        r.tool_schemas = r.toolbox.schemas() + ([delegate_schema(r.delegates)] if r.delegates else []) + (
            [subtask_schema(assistant)] if r.subtasks else []) + ([PLAN_TOOL_SCHEMA] if r.plan_on else []) + (
            [SEARCH_TOOLS_SCHEMA] if r.spare else []) + (r.long_memory.schemas() if r.long_memory else [])
        # Okuma aracı (BG, K4′): yalnızca araçlı koşuda, koşu başında sabit (araçsız koşuda araç çıktısı oluşmaz)
        r.tool_schemas += [READ_TOOL_RESULT_SCHEMA] if r.tool_schemas else []
        r.tool_schemas += [CURRENT_TIME_SCHEMA]      # saat araçla, her çalıştırmada (KSD2 K4); okuma aracından sonra
        # Ara katmanın ana model çağrısına ekleyeceği resimler sabit kısımda: `image_tokens × sayı` (GR, kök koşu)
        images = r.ctx.images.reserve() if r.ctx.images is not None and r.sub.depth == 0 else 0
        r.fixed = TOKEN_COUNTER([SystemMessage(r.system_prompt)], tools=[*r.tool_schemas]) + images
        r.room = r.budget - r.fixed

    async def fit_context(self, r: RunState, messages: list[dict[str, Any]], attachments: list[Attachment] | None,
                          action: ApprovalDecision | None) -> list[dict[str, Any]]:
        """Bağlam bütçesi (ADR-032): geçmiş penceresi ya da özet kipi (AM2), sonra ekler (son sorudan önce)."""
        tenant, result = r.ctx.caller.tenant_id, r.result
        r.history_cap = await self._limits.get(tenant, Limit.CHAT_HISTORY_TOKENS)
        # Portal konuşmasında özet kipi (AM2): eski geçmiş düşmez, özetlenir; durumsuz kanallarda bugünkü pencere
        r.summarize_history = r.ctx.summary is not None and r.sub.depth == 0 and action is None
        messages, result.history_dropped = fit_history(
            messages, max(0, r.room if r.summarize_history else min(r.history_cap, r.room)))
        r.history_count = len(messages) - 1                  # gelen geçmiş (son soru hariç), ekten önce
        if TOKEN_COUNTER(messages) > r.room:
            raise AppError.shared(Shared.CONTEXT_TOO_LONG, CONTEXT_TOO_LONG_MESSAGE)
        if result.history_dropped:
            log.info("agent.history_windowed", extra={"dropped": result.history_dropped})
        # Resim (GR): kullanıcının verdiği içerik, eklerle aynı kaynak kuralı; portal ekleri son sorudan önce adıyla
        images = r.ctx.images if r.sub.depth == 0 else None
        r.attached = bool(attachments) or bool(images and images.sent())
        if images is not None and (listed := images_message(images)):
            messages = [*messages[:-1], {"role": "user", "content": listed}, messages[-1]]
        if attachments:
            reserve = await self._limits.get(tenant, Limit.ATTACHMENT_TOOL_RESERVE_TOKENS) \
                if set(r.assistant.tools) & {"search_documents", "get_document"} else ATTACHMENT_MIN_RESERVE
            available = max(0, r.room - TOKEN_COUNTER(messages) - reserve) * TOKEN_CHARS
            text, result.attachments_truncated = attachment_message(attachments, available)
            messages = [*messages[:-1], {"role": "user", "content": text}, messages[-1]]
            log.info("agent.attachments", extra={"count": len(attachments), "truncated": result.attachments_truncated})
        return messages

    async def prefetch(self, r: RunState, messages: list[dict[str, Any]], action: ApprovalDecision | None,
                       sink: Sink | None) -> list[dict[str, Any]]:
        """Araç katmanlarının ortak durumu (H20 adım 2) ve arama kipiyle ön arama (ilk turda, sürmeyen koşuda)."""
        assistant, tenant = r.assistant, r.ctx.caller.tenant_id
        r.tool_run = ToolRun(assistant, r.write, r.toolbox, r.result, r.timeout_s, self._limits, r.approvals,
                             thread=r.thread, pending=self._pending, directory=self._mcp_directory,
                             hint=self._setup.hint,
                             harness_tools=frozenset({DELEGATE_TOOL, SUB_TASK_TOOL, PLAN_TOOL, SEARCH_TOOLS, REMEMBER,
                                                      RECALL, REMEMBER_USER, PROPOSE_MEMORY, READ_TOOL_RESULT,
                                                      CURRENT_TIME}),
                             autonomy=self._autonomy,
                             wait=await self._wait_phrases.effective(tenant)
                             if sink is not None and self._wait_phrases is not None else {})
        if action is not None or "search_documents" not in assistant.tools or r.sub.resuming or r.recovered \
                or not await self._router.wants_search(r, messages):       # arama kipi (RM): tek karar yeri
            return messages
        if sink is not None and (event := r.tool_run.started_event("search_documents")):   # ön arama da duyurulur
            await sink(event)
        messages = await self._setup.prefetch(r.toolbox, r.result, messages, r.timeout_s,
                                              str(r.ctx.run_id) if r.ctx.run_id else None)
        r.result.steps[-1] = seal_step(r.result.steps[-1], sealed=assistant.sealed, hide_tools=assistant.hide_tools)
        r.prefetched = True                  # kaynak koruması ön kontrolü (AKK) bu adımı modelin aramasından ayırır
        r.turn_tokens = TOKEN_COUNTER(messages[-3:])     # soru + çağrı + sonuç özetten korunur (KSD2 K1)
        if sink is not None:
            last = r.result.steps[-1]
            await sink({"type": "step", "tool": last.tool, "ok": last.ok, "arguments": last.arguments})
        return messages
