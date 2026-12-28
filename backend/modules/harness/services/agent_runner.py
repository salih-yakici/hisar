"""Ajan çalıştırıcı (docs/07, docs/19; H20 adım 3): isteğin giriş noktası — bağlamı kurar, asistanı çözer, izin
katmanını uygular, eşzamanlılık kapısını tutar, motoru (`engine.py`) çalıştırır, akışı kodlar ve koşu özetini yazar.

Asistan çözme `assistant_resolver.py`, araç kurulumu `tool_setup.py`, harness araçları `harness_tools.py`, araç
katmanları `tool_middleware.py`, sonuç `run_result.py`.
"""
from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable, Coroutine, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

from hisar_core import metrics
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.log import request_id_var
from modules.harness.contract import RunOutcome
from modules.harness.domain.agent import AgentResult, conversation
from modules.harness.domain.assistant import ASSISTANT_PREFIX, AssistantDefinition, agent_id
from modules.harness.domain.attachments import Attachment, read_attachments
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import ChatOutcome, Completion, Stream
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.gate import LEASE_S
from modules.harness.domain.policy import Decision, draft_write_allowed, write_mode
from modules.harness.domain.prompt import HarnessPrompt
from modules.harness.domain.run_context import RunContext, action, run_context
from modules.harness.domain.run_record import RunRecord, ToolCall, classify
from modules.harness.domain.run_stream import AgentProtocolParts, Encoder, OpenAIChunks, single_parts
from modules.harness.ports import (
    AssistantCatalog,
    BrowserMcp,
    Calculator,
    FileStore,
    Gate,
    Library,
    McpTools,
    ModelGateway,
    PendingActions,
    RunLog,
    Sandbox,
    SandboxPolicy,
    SavedReasoning,
    SearchGateway,
    TaskAutonomy,
    TenantLimits,
    ToolCatalog,
    UserTokens,
)
from modules.harness.services.agent_sources import AgentSources, StudioAgentSource
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.engine import AgentEngine
from modules.harness.services.gate_lease import GateLease, run_limit_s
from modules.harness.services.gate_queue import enter, new_ticket, turns
from modules.harness.services.image_input import ImageInput
from modules.harness.services.presentation_tool import PresentationPorts
from modules.harness.services.run_result import as_sse, completion, error_body, final_events, finish
from modules.harness.services.tenant_clock import TenantClockSource
from modules.harness.services.tool_setup import ToolSetup
from modules.harness.services.web_search_tool import WebSearchPorts
from modules.inference.contract import ReasoningSpec, SamplingParam, VisionSpec
from modules.platform.contract import TenantTimezones
from modules.studio.contract import DRAFT_SLUG, WaitPhraseSource

log = logging.getLogger("hisar.agent")
_Item = dict[str, Any] | tuple[str, Any]    # akış kuyruğu: olay ya da son öğe ("done" | "error", değer)


class ConcurrencyGate:
    """Kiracı başına eşzamanlı ajan (agent_concurrency), süreç içi. Çok kopyada Redis karşılığı kullanılır
    (adapters/redis_gate.py, ADR-048); arayüz ve kira davranışı aynı (ports.Gate, DZ3 A2): kimlikli kira, tazelenmeyen
    kira `LEASE_S` sonra düşer, çıkış yalnızca kendi kirasını siler."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._leases: dict[uuid.UUID, dict[str, float]] = defaultdict(dict)   # kira → son tazeleme
        self._waiting: dict[uuid.UUID, list[str]] = defaultdict(list)    # sıra (ADR-087): ilk gelen ilk girer

    def _live(self, tenant_id: uuid.UUID) -> dict[str, float]:
        leases, cutoff = self._leases[tenant_id], self._clock() - LEASE_S
        for lease in [k for k, beat in leases.items() if beat <= cutoff]:
            del leases[lease]
        return leases

    def _add(self, tenant_id: uuid.UUID, limit: int, lease: str) -> bool:
        leases = self._live(tenant_id)
        if len(leases) >= limit:
            return False
        leases[lease] = self._clock()
        return True

    async def enter(self, tenant_id: uuid.UUID, limit: int) -> str | None:
        lease = secrets.token_hex(8)
        return lease if self._add(tenant_id, limit, lease) else None

    async def join(self, tenant_id: uuid.UUID, limit: int, ticket: str) -> int:
        waiting = self._waiting[tenant_id]
        if ticket not in waiting:
            waiting.append(ticket)
        rank, free = waiting.index(ticket), limit - len(self._live(tenant_id))
        if rank < free and self._add(tenant_id, limit, ticket):
            waiting.remove(ticket)
            return 0
        return rank - max(free, 0) + 1

    async def cancel(self, tenant_id: uuid.UUID, ticket: str) -> None:
        if ticket in self._waiting[tenant_id]:
            self._waiting[tenant_id].remove(ticket)

    async def renew(self, tenant_id: uuid.UUID, lease: str) -> bool:
        leases = self._live(tenant_id)
        if lease not in leases:
            return False
        leases[lease] = self._clock()
        return True

    async def leave(self, tenant_id: uuid.UUID, lease: str) -> None:
        self._leases[tenant_id].pop(lease, None)


class AgentRunner:
    def __init__(self, models: ModelGateway, limits: TenantLimits, search: SearchGateway,
                 library: Library, gate: Gate, store: AssistantCatalog, skills: dict[str, Any] | None = None,
                 mcp_directory: ToolCatalog | None = None, mcp_tools: McpTools | None = None, *, streaming: bool = True,
                 model_name: Callable[[str], str] = str, run_log: RunLog | None = None,
                 model_context: Callable[[str], int] | None = None, pending: PendingActions | None = None,
                 harness: HarnessPrompt | None = None, checkpoints: Callable[[uuid.UUID], Awaitable[Any]] | None = None,
                 mcp_hints: dict[str, dict[str, str]] | None = None,
                 now: Callable[[], datetime] = lambda: datetime.now(UTC), sandbox_domains: SandboxPolicy | None = None,
                 sandbox: Sandbox | None = None, files: FileStore | None = None,
                 model_fallback: Callable[[str], str | None] = lambda role: None,
                 model_sampling: Callable[[str], Sequence[SamplingParam]] = lambda role: (),
                 model_reasoning: Callable[[str], ReasoningSpec | None] = lambda role: None,
                 model_vision: Callable[[str], VisionSpec | None] = lambda role: None, images: ImageInput | None = None,
                 fallback_vision: Callable[[str], VisionSpec | None] = lambda name: None,
                 calculator: Calculator | None = None, sources: AgentSources | None = None,
                 assistant_models: frozenset[str] | None = None, autonomy: TaskAutonomy | None = None,
                 stores: Callable[[uuid.UUID], Awaitable[Any]] | None = None, members: Any = None,
                 browser: BrowserMcp | None = None, user_tokens: UserTokens | None = None,
                 wait_phrases: WaitPhraseSource | None = None, zones: TenantTimezones | None = None,
                 web_search: WebSearchPorts | None = None, presentation: PresentationPorts | None = None,
                 saved_reasoning: SavedReasoning | None = None) -> None:
        """`model_context`: rol → modelin bağlamı (token, models.toml `context`; ADR-032 bağlam bütçesi) — zorunlu:
        sessiz bir varsayılan bütçeyi küçültür (arka plan koşusunda 16384 hatası). `model_name`: asistan tanımındaki
        rol (strong, medium) → LiteLLM'deki model adı (models.toml, §7.5). `model_sampling`: rol → modelin örnekleme
        şeması (MAY); verilmezse asistanın gelişmiş değerleri gönderilmez. `model_reasoning`: rol → düşünme (RE).
        `saved_reasoning`: kişinin genel sohbet seviyesi (GDS; yoksa kurumunki). `model_vision` / `images`: rol → resim
        girdisi ve kuralı (GR; yoksa resimli istek 422). `fallback_vision`: yedek modelin adı → resim girdisi."""
        if model_context is None:
            raise TypeError("AgentRunner: model_context gerekli (models.toml)")
        self._models, self._limits, self._search, self._library, self._gate = models, limits, search, library, gate
        self._model_name, self._model_vision, self._images = model_name, model_vision, images or ImageInput(limits)
        self._store, self._skills = store, skills or {}
        self._streaming = streaming          # platform anahtarı (CHAT_STREAMING)
        self._run_log = run_log              # koşu özeti (ADR-031); yoksa kaydedilmez
        self._user_tokens = user_tokens      # kişi başına aylık bütçe (KK); yoksa denetlenmez
        self._clock = TenantClockSource(now, zones)   # kurumun saat dilimi (DZ3 A5)
        self._model_context = model_context
        self._pending = pending              # onaylı yazma (ADR-040); yoksa yazma araçları verilmez
        self._checkpoints = checkpoints      # kiracı → checkpointer (kesintili çalıştırma, ADR-044 / ADR-064)
        self._mcp_hints = mcp_hints or {}    # katalog kartı → {empty, error} ipucu (araç sonucu sözleşmesi)
        self._sandbox, self._files = sandbox, files   # kod çalıştırma (ADR-042); yoksa kod araçları verilmez
        self._sandbox_domains = sandbox_domains       # ağ izin listesi (ADR-053); yoksa sandbox hep ağsız
        # Ajan kaynakları (HS 4b): verilmezse yalnızca studio asistanı
        self._sources = sources or AgentSources((StudioAgentSource(store),))
        self._assistant_models = assistant_models   # taslakta izinli roller (inference kataloğu, H18)
        self._resolver = AssistantResolver(store, library, limits, self._skills, self._sources, assistant_models,
                                           saved_reasoning=saved_reasoning, model_reasoning=model_reasoning)
        setup = ToolSetup(models, limits, model_name, mcp_directory, mcp_tools, self._mcp_hints, sandbox, files,
                          sandbox_domains, browser,     # tarayıcı (TA): sandbox + MCP istemcisi varsa
                          web_search, self._clock.local,   # web araması (WA): kurulumda açıksa; ay kurumun saatiyle
                          presentation)                    # sunum (SM): docgen bağlıysa
        self._engine = AgentEngine(
            models=models, limits=limits, search=search, library=library, store=store,
            resolver=self._resolver, setup=setup, mcp_directory=mcp_directory, mcp_tools=mcp_tools, pending=pending,
            checkpoints=checkpoints, harness=harness, clock=self._clock, model_name=model_name, calculator=calculator,
            model_fallback=model_fallback, model_sampling=model_sampling, model_reasoning=model_reasoning,
            model_vision=model_vision, fallback_vision=fallback_vision, autonomy=autonomy, stores=stores,
            members=members, model_context=model_context, wait_phrases=wait_phrases)

    async def handle(self, caller: CallerKey, body: dict[str, Any], *, run_id: uuid.UUID | None = None,
                     inline_files: dict[str, bytes] | None = None, protocol: str = "openai", durable: bool = False,
                     recovering: bool = False, thread: str | None = None) -> ChatOutcome:
        """ChatService'e `assistant:` önekiyle kayıtlı işleyici. `run_id` / `inline_files`: çalıştırma API'si
        (ADR-046) — üretilen dosya çalıştırmaya bağlanır, API girdisi dosyalar sandbox'a `input/` olarak girer.
        İstek bağlamı `RunContext`'te (Ç3); bu nesnede istek durumu tutulmaz.
        `protocol`: akışın tel biçimi — "openai" (müşteri API'si) ya da "agent" (Agent Protocol, portal; HS 4c).
        `durable` / `recovering`: arka plan koşusu (DBOS işi, H20 adım 7b) ve onun kurtarılması. `thread`: Agent
        Protocol thread'i (8a); geçmiş checkpoint'te, iletiler yalnızca bu koşunun girdisi."""
        model = str(body.get("model", ""))
        slug = model.removeprefix(ASSISTANT_PREFIX)          # kurulu ajan tam kimlikle kalır (agent:<ad>, MP D2)
        messages = conversation(body.get("messages"))
        if not messages or messages[-1]["role"] != "user":
            raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")
        started = time.monotonic()
        ctx = run_context(caller, body, approvals_possible=self._pending is not None and self._checkpoints is not None,
                          run_id=run_id, inline_files=inline_files, durable=durable, recovering=recovering,
                          thread=thread)
        assistant, resolved, collections = await self._resolver.resolve(
            caller, slug, body, ctx.channel, environment=ctx.environment, project=ctx.project_instructions)
        body, images = await self._images.for_run(resolved, body, self._model_vision(assistant.model))  # GR, rolle
        ctx = replace(ctx, caller=replace(resolved, user=ctx.caller.user), images=images)
        caller, channel, tenant = ctx.caller, ctx.channel, ctx.caller.tenant_id
        # Ekli dosyalar (ADR-038) yalnızca portal sohbetinden; API / gömme anahtarında yok sayılır
        attachments = read_attachments(body) if caller.is_portal_chat else []
        # İzin katmanı (ADR-044): yazma araçlarının bu kanaldaki kaderi (`domain/policy.py`: kanal, form taslağı).
        # Tarayıcının yazan araçları (TA) da aynı katmandan; MCP yazma araçları ayrıca asistanın etkin kümesiyle
        own_write = bool(assistant.write_connections or assistant.browser) and draft_write_allowed(
            channel, draft=ctx.draft)
        write = write_mode(channel, assistant_write=own_write, has_user=caller.user is not None,
                           approvals_available=self._pending is not None and self._checkpoints is not None,
                           api_write=assistant.api_write, embed_write=ctx.embed_write, task_level=caller.task_level)
        decision = action(body)
        # Alt koşunun önerisi (ADR-054) kökün kartıdır: yazması olmayan asistan da karar alır; form taslağı almaz (KGD)
        if decision is not None and (ctx.draft or write != "approve" and not (
                (assistant.delegates or assistant.subtasks or assistant.plans or assistant.user_memory
                 or assistant.assistant_memory) and ctx.approvals_ready)):
            raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
        try:
            await self._check_budget(caller, resuming=decision is not None)
        except AppError as exc:
            await self._record(ctx, assistant, started, None, exc)
            raise
        # Kurum kapısı (ADR-087): doluysa sırada bekler, ilk gelen ilk girer; arka plan koşusu daha uzun bekler
        limit = await self._limits.get(tenant, Limit.AGENT_CONCURRENCY)
        wait = await self._limits.get(tenant, Limit.AGENT_QUEUE_WAIT_BACKGROUND_S if ctx.durable
                                      else Limit.AGENT_QUEUE_WAIT_S)
        max_run = await run_limit_s(self._limits, tenant)      # kiranın tazelenme tavanı (DZ3 A2)
        if body.get("stream") and self._streaming and assistant.stream:
            # Gerçek akış: sıra akışın içinde ("sırada" olayları), kapı akış bitince bırakılır (_stream_events
            # finally). Akış hiç başlatılmazsa kapıya da girilmez
            encoder = AgentProtocolParts() if protocol == "agent" else \
                OpenAIChunks(agent_id(assistant.slug))
            ticket = new_ticket()
            return Stream(self._stream_events(ctx, assistant, messages, collections, body.get("max_tokens"),
                                              started, attachments, write, decision,
                                              turns(self._gate, tenant, limit, wait, ticket, background=ctx.durable),
                                              encoder, GateLease(self._gate, tenant, ticket, max_run)))
        try:
            lease = GateLease(self._gate, tenant, await enter(self._gate, tenant, limit, wait,
                                                              background=ctx.durable), max_run)
        except AppError as exc:
            await self._record(ctx, assistant, started, None, exc)
            raise
        lease.start()
        try:
            result = await self._engine.run(ctx, assistant, messages, collections, body.get("max_tokens"),
                                            attachments=attachments, write=write, action=decision)
        except Exception as exc:
            await self._record(ctx, assistant, started, None, exc)
            raise
        finally:
            await lease.release()                       # istek iptal edilse de bırakılır (ADR-050)
        await self._record(ctx, assistant, started, result, None)
        body_out = completion(agent_id(assistant.slug), result)
        if not body.get("stream"):
            return Completion(body_out, result.release)
        return Stream(single_parts(body_out) if protocol == "agent" else as_sse(body_out))

    async def _check_budget(self, caller: CallerKey, *, resuming: bool) -> None:
        """KK: kişinin aylık token sınırı (0 = sınırsız; ay kurumun saat diliminde). Onay kararıyla devam engellenmez:
        başlamış iş biter. Yalnızca portal üyesini temsil eden anahtar (sohbet, önizleme, görev)."""
        if self._user_tokens is None or resuming or not caller.acts_as_user or not caller.user:
            return
        limit = await self._limits.get(caller.tenant_id, Limit.USER_MONTHLY_TOKENS)
        if limit <= 0:
            return
        month = (await self._clock.local(caller.tenant_id)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if await self._user_tokens.month_tokens(caller.tenant_id, caller.user, month) >= limit:
            raise AppError("user_budget_exceeded", 429,
                           "Bu ayki kullanım sınırın doldu; yeni ay başında açılır ya da kurum yöneticin artırır")

    async def _record(self, ctx: RunContext, assistant: AssistantDefinition, started: float,
                      result: AgentResult | None, exc: BaseException | None, *, cancelled: bool = False) -> None:
        """Koşu özeti (ADR-031): içeriksiz. Taslak (deneme) kaydedilmez. Yazılamazsa cevap etkilenmez."""
        if assistant.slug == DRAFT_SLUG:
            return
        caller, channel = ctx.caller, ctx.channel
        result = result if result is not None else getattr(exc, "result", None)
        steps = result.steps if result is not None else []
        code = category = rule = None
        if exc is not None:
            code, category, rule = classify(exc)
        elif result is not None and result.guarded:      # cevap koruma kuralıyla değişti (kanarya, MP adım 5)
            code, category, rule = "content_blocked", "guard", result.guarded
        outcome = (RunOutcome.CANCELLED if cancelled else RunOutcome.ERROR if exc is not None or code is not None
                   else RunOutcome.NOT_FOUND if result and result.not_found else RunOutcome.ANSWERED)
        usage = result.usage if result is not None else {}
        rid = request_id_var.get()
        record = RunRecord(
            assistant.slug, channel, _wall(started), int((time.monotonic() - started) * 1000), outcome,
            code, category, rule if rule and re.fullmatch(r"[A-Za-z0-9_]{1,24}", rule) else None,
            tuple(ToolCall(s.tool, s.ok, s.error) for s in steps),
            rid if rid and re.fullmatch(r"[0-9a-f]{32}", rid) else None,
            int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0),
            result.context_tokens if result else 0, result.history_dropped if result else 0,
            assistant.model if re.fullmatch(r"[a-z]{1,16}", assistant.model or "") else None,
            sum(1 for e in result.trace if e.get("k") == "model") if result else 0,
            result.retries if result else 0, bool(result and result.fallback_used),
            "cancelled" if cancelled else finish(exc, result), tuple(result.trace) if result else (),
            # thread'de devam kendi koşusudur (özet kendi satırına); /v1/runs devamı alt satır
            str(ctx.run_id) if ctx.run_id else None, ctx.resuming and ctx.thread is None, ctx.end_user,
            caller.user if caller.acts_as_user else None)
        if record.retries or record.fallback_used:
            metrics.observe_recovery(record.retries, fallback_used=record.fallback_used)
        metrics.observe_assistant_run(record.outcome, record.error_category, record.channel,
                                      record.duration_ms / 1000)
        if self._run_log is None:
            return
        try:
            await self._run_log.record(caller.tenant_id, record)
        except Exception:
            log.warning("agent.run_record_failed", exc_info=True)

    async def _stream_events(self, ctx: RunContext, assistant: AssistantDefinition, messages: list[dict[str, Any]],
                             collections: tuple[uuid.UUID, ...], max_tokens: int | None,
                             started: float | None = None,
                             attachments: list[Attachment] | None = None, write: Decision = "deny",
                             action: ApprovalDecision | None = None,
                             turn: AsyncGenerator[int] | None = None,
                             encoder: Encoder | None = None, lease: GateLease | None = None) -> AsyncIterator[bytes]:
        """Akış: kapı doluysa sıradaki yer ("queued" olayı), metin parçaları, araç adımları, sonda **yetkili cevap**
        (atıf onarımı / kaynak koruması sonrası) ve kaynaklar. Tel biçimi `encoder`'da (domain/run_stream.py).
        `turn`, `lease`: kurum kapısına sıra (ADR-087) ve girilince tutulan kira (DZ3 A2); verilmezse kapı çağıranda
        alınmıştır."""
        queue: asyncio.Queue[_Item] = asyncio.Queue()
        model, begun = agent_id(assistant.slug), started if started is not None else time.monotonic()
        out = encoder or OpenAIChunks(model)
        work = partial(self._stream_work, queue, begun, ctx, assistant, messages, collections, max_tokens,
                       attachments=attachments, write=write, action=action)
        task: asyncio.Task[None] | None = None
        # Yer boşsa koşu hemen başlar; kapı doluysa akış sıradaki yeri bildirir, sıra gelince başlar
        position = 0 if turn is None else await anext(turn)
        entered = position == 0
        if entered and turn is not None:
            await turn.aclose()
        try:
            if entered:
                task = _started(work, lease)
            yield out.start()
            if not entered and turn is not None:
                try:
                    yield out.step({"type": "queued", "position": position})
                    async for position in turn:
                        if position:
                            yield out.step({"type": "queued", "position": position})
                except AppError as exc:                 # sıra gelmedi: koşu başlamadan biter
                    await self._record(ctx, assistant, begun, None, exc)
                    yield out.error(error_body(exc))
                    yield out.end()
                    return
                entered = True
                task = _started(work, lease)
            while not isinstance(item := await queue.get(), tuple):
                yield out.delta(item["text"]) if item["type"] == "delta" else out.step(item)
            for chunk in final_events(out, model, assistant, *item):
                yield chunk
            yield out.end()
        finally:
            if task is not None and not task.done():
                task.cancel()                            # istemci koptu: model turu yarıda bırakılır
            if entered and lease is not None:
                await lease.release()                    # iptalde de bırakılır (ADR-050)

    async def _stream_work(self, queue: asyncio.Queue[_Item], begun: float, ctx: RunContext,
                           assistant: AssistantDefinition, messages: list[dict[str, Any]],
                           collections: tuple[uuid.UUID, ...], max_tokens: int | None, **run: Any) -> None:
        try:
            result = await self._engine.run(ctx, assistant, messages, collections, max_tokens, sink=queue.put, **run)
        except asyncio.CancelledError:
            # İstemci durdurdu ya da koptu: koşu özeti `cancelled` (hata sayılmaz), iptal sürer
            await self._record(ctx, assistant, begun, None, None, cancelled=True)
            raise
        except Exception as exc:
            log.warning("agent.stream_failed", exc_info=True)
            await self._record(ctx, assistant, begun, None, exc)
            await queue.put(("error", exc))
            return
        await self._record(ctx, assistant, begun, result, None)
        await queue.put(("done", result))


def _started(work: Callable[[], Coroutine[Any, Any, None]], lease: GateLease | None) -> asyncio.Task[None]:
    if lease is not None:
        lease.start()
    return asyncio.create_task(work())


def _wall(started: float) -> datetime:
    """Monoton başlangıç → duvar saati (koşu kaydı için)."""
    return datetime.now(UTC) - timedelta(seconds=time.monotonic() - started)
