"""Ajan çalıştırıcı (docs/07, docs/19): asistanı çözer, bağlamı hazırlar, harness'i (Deep Agents, ADR-041)
çalıştırır, sonucu kaynak koruması ve atıf onarımıyla tamamlar.

Model çağrısı ModelGateway portundan (GatewayChatModel), müşterinin anahtarıyla (ADR-009). Döngü ve araç
yürütme çerçevesi Deep Agents'ın; Hisar kuralları HisarMiddleware'de ve buradaki kancalarda.
"""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import re
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langgraph.types import Command, interrupt

from agent_service.domain import recorded as recorded_mod
from agent_service.domain import tool_result
from agent_service.domain.agent import (
    ActionDecision,
    AgentResult,
    ProposedAction,
    Step,
    conversation,
    requested_collections,
)
from agent_service.domain.assistant import (
    ASSISTANT_PREFIX,
    BUILTIN_ASSISTANTS,
    GENERAL_ASSISTANT,
    GROUNDED_WITHOUT_SOURCES,
    NO_COLLECTIONS_ANSWER,
    NOT_FOUND_ANSWER,
    AssistantDefinition,
    general_assistant,
)
from agent_service.domain.attachments import Attachment, attachment_message, read_attachments
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.domain.citations import repair_citations
from agent_service.domain.context import (
    CHARS_PER_TOKEN,
    compact_tool_results,
    estimate_tokens,
    fit_history,
    input_budget,
    message_tokens,
    total_tokens,
)
from agent_service.domain.policy import Decision, auto_approved, code_tools_allowed, write_mode
from agent_service.domain.prompt import Connection, Environment, HarnessPrompt, compose
from agent_service.domain.run_record import CHANNELS, RunRecord, ToolCall, classify
from agent_service.ports import (
    AssistantCatalog,
    Calculator,
    CatalogTool,
    DocumentSearch,
    FileStore,
    Gate,
    Library,
    McpTools,
    ModelGateway,
    PendingActions,
    RunLog,
    Sandbox,
    SandboxPolicy,
    TenantLimits,
    ToolCatalog,
)
from agent_service.services.agent_sources import AgentSources, StudioAgentSource
from agent_service.services.code_tools import CodeTools, Workspace
from agent_service.services.gateway_model import GatewayChatModel, to_langchain, to_openai
from agent_service.services.harness import HisarMiddleware, build_agent, hisar_tool
from agent_service.services.recorded_mcp import RecordedMcpTools
from agent_service.services.toolbox import McpBinding, Toolbox, ToolError
from hisar_core import metrics, tool_rules
from hisar_core.assistants import DRAFT_SLUG, Definition
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.log import request_id_var
from hisar_core.skills import Skill

log = logging.getLogger("hisar.agent")
_CONTEXT_TOO_LONG = ("context_too_long", 400,
                     "Soru ve gereken bağlam modelin sınırını aşıyor; yeni bir sohbet başlat ya da soruyu kısalt")
ISTANBUL = ZoneInfo("Europe/Istanbul")
AWAITING_APPROVAL = "Bu işlem için onayın gerekiyor; aşağıdaki karttan onayla ya da vazgeç."
CODE_STEP_OUTPUT = 4000                 # adımda gösterilen kod / çıktı (yalnızca portal)
CODE_ENVIRONMENT = ("Kod çalıştırabilirsin (kod_calistir; Python ya da bash) — yalıtılmış çalışma alanı /workspace, "
                    "ağ yok, paket kurulamaz. Kullanıcının eklediği dosyalar girdi/, seçili skill'lerin dosyaları "
                    "skills/<ad>/ altında. Kullanıcıya verilecek dosyaları (Excel, PDF, grafik) cikti/ klasörüne yaz; "
                    "cevap bitince indirme olarak sunulur. Hesap ve veri işlemeyi tahminle değil kodla yap.")
ATTACHMENT_TOOL_RESERVE = 4000      # ekli dosya varken doküman araması çıktısına bırakılan pay (token)
MCP_SCHEMA_SHARE = 0.5              # bağlı sistem araç şemalarına ayrılan en çok pay (girdi bütçesinin)
DELEGATE_TOOL = "asistana_sor"      # alt asistan (ADR-047)
MAX_DELEGATE_DEPTH = 2               # platform tavanı (ADR-054); kurum kısıtı `delegate_depth_max` bunu aşamaz


@dataclass
class ApprovalScope:
    """İç içe onay (ADR-054): alt asistanların önerileri kök çalıştırmanın thread'ine ve asistanına bağlanır (karar
    kökte verilir, `_resume_thread` kökü sürer); çağrı kimliği zincirle önekli; öneri hakkı zincir boyunca tek."""
    thread: str
    prefix: str
    slug: str
    claimed: list[str]
SEARCH_TOOLS = "arac_ara"           # araç kataloğunda arama (ADR-048)
SEARCH_TOOLS_LIMIT = 5
SEARCH_TOOLS_SCHEMA = {"type": "function", "function": {
    "name": SEARCH_TOOLS,
    "description": ("Bağlı sistemlerde, elindeki araçlarla yapamadığın iş için araç arar (ör. 'izin talebi oluştur', "
                    "'müşteri sözleşmesi bul'). Bulunan araçlar bir sonraki adımda kullanılabilir olur."),
    "parameters": {"type": "object", "properties": {"sorgu": {"type": "string", "description": "Yapılacak iş"}},
                   "required": ["sorgu"]}}}
DELEGATE_ANSWER_MAX = 6000          # alt asistan cevabının üst asistana giden kısmı (karakter)


class ConcurrencyGate:
    """Kiracı başına eşzamanlı ajan (agent_concurrency), süreç içi. Çok kopyada Redis karşılığı kullanılır
    (adapters/redis_gate.py, ADR-048); arayüz aynı (ports.Gate)."""

    def __init__(self) -> None:
        self._active: dict[uuid.UUID, int] = defaultdict(int)

    async def try_enter(self, tenant_id: uuid.UUID, limit: int) -> bool:
        if self._active[tenant_id] >= limit:
            return False
        self._active[tenant_id] += 1
        return True

    async def leave(self, tenant_id: uuid.UUID) -> None:
        self._active[tenant_id] = max(0, self._active[tenant_id] - 1)


STREAM_START_GRACE_S = 30


_RELEASES: set[asyncio.Task] = set()     # bırakma görevleri: çöp toplayıcı yarıda kesmesin


class GateLease:
    """Eşzamanlılık kapısındaki tek giriş (ADR-050): bir kez bırakılır.

    Bırakma **ayrı bir görevde** çalışır: istemci koptuğunda Starlette isteği anyio ile iptal eder ve iptal edilmiş
    kapsamda `finally` içindeki her `await` yeniden iptal edilir — Redis kapısına giden `leave` hiç tamamlanmıyor,
    slot sızıyordu (2026-10-12 e2e). Akış `grace_s` içinde hiç başlamazsa da kendiliğinden bırakılır (üreteç
    çalışmazsa `finally` de çalışmaz)."""

    def __init__(self, gate: Gate, tenant_id: uuid.UUID, grace_s: float | None = None) -> None:
        self._gate, self._tenant = gate, tenant_id
        self._task: asyncio.Task | None = None
        self._timer = (asyncio.get_running_loop().call_later(grace_s, self._expire)
                       if grace_s is not None else None)

    def started(self) -> None:
        if self._timer is not None:
            self._timer.cancel()

    def _expire(self) -> None:
        if self._task is None:
            log.warning("agent.stream_not_started")
            self.release()

    def release(self) -> asyncio.Task:
        """İptalden etkilenmeyen bırakma; beklemek gerekmez (test için beklenebilir). İkinci çağrı aynı görevi döner."""
        if self._task is None:
            if self._timer is not None:
                self._timer.cancel()
            self._task = asyncio.get_running_loop().create_task(self._gate.leave(self._tenant))
            _RELEASES.add(self._task)
            self._task.add_done_callback(_RELEASES.discard)
        return self._task


class EmptyAnswer(AppError):
    """Model denemelere ve yedeğe rağmen cevap üretmedi (ADR-050). Koşu izi kayda geçsin diye sonucu taşır."""

    def __init__(self, result: AgentResult) -> None:
        super().__init__("empty_answer", 502, "Asistan şu an cevap üretemedi; biraz sonra tekrar dene.")
        self.result = result


class AgentRunner:
    def __init__(self, models: ModelGateway, limits: TenantLimits, search: DocumentSearch,
                 library: Library, gate: Gate, store: AssistantCatalog,
                 skills: dict | None = None, mcp_directory: ToolCatalog | None = None,
                 mcp_tools: McpTools | None = None, streaming: bool = True,
                 model_name: Callable[[str], str] = str, run_log: RunLog | None = None,
                 model_context: Callable[[str], int] = lambda role: 16384,
                 pending: PendingActions | None = None, harness: HarnessPrompt | None = None,
                 checkpoints: Callable[[uuid.UUID], Any] | None = None,
                 mcp_hints: dict[str, dict[str, str]] | None = None,
                 today: Callable[[], date] = lambda: datetime.now(ISTANBUL).date(),
                 sandbox: Sandbox | None = None, files: FileStore | None = None,
                 sandbox_domains: SandboxPolicy | None = None,
                 model_fallback: Callable[[str], str | None] = lambda role: None,
                 calculator: Calculator | None = None, sources: AgentSources | None = None) -> None:
        """`model_context`: rol → modelin bağlamı (token, models.toml `context`; ADR-032 bağlam bütçesi)."""
        """`model_name`: asistan tanımındaki rol (strong, medium) → LiteLLM'deki model adı (models.toml, §7.5)."""
        self._models, self._limits, self._search, self._library, self._gate = models, limits, search, library, gate
        self._model_name = model_name
        self._store, self._skills = store, skills or {}
        self._mcp_directory, self._mcp_tools = mcp_directory, mcp_tools
        self._streaming = streaming          # platform anahtarı (CHAT_STREAMING)
        self._run_log = run_log              # koşu özeti (ADR-031); yoksa kaydedilmez
        self._model_context = model_context
        self._pending = pending              # onaylı yazma (ADR-040); yoksa yazma araçları verilmez
        self._harness = harness              # platform kuralları (catalog/harness/system.md, ADR-041)
        self._checkpoints = checkpoints      # kiracı → checkpointer (kesintili çalıştırma, ADR-044)
        self._mcp_hints = mcp_hints or {}    # katalog kartı → {empty, error} ipucu (araç sonucu sözleşmesi)
        self._today = today
        self._sandbox, self._files = sandbox, files   # kod çalıştırma (ADR-042); yoksa kod araçları verilmez
        self._sandbox_domains = sandbox_domains       # ağ izin listesi (ADR-053); yoksa sandbox hep ağsız
        self._model_fallback = model_fallback  # rol → yedek modelin adı (models.toml fallbacks, ADR-050) ya da None
        self._calculator = calculator          # calculate aracı (adapters/expression.py); yoksa araç hata döner
        # Ajan kaynakları (HS 4b): verilmezse yalnızca studio asistanı
        self._sources = sources or AgentSources((StudioAgentSource(store),))

    async def handle(self, caller: CallerKey, body: dict, *, run_id: uuid.UUID | None = None,
                     inline_files: dict[str, bytes] | None = None) -> ChatOutcome:
        """ChatService'e `assistant:` önekiyle kayıtlı işleyici. `run_id` / `inline_files`: çalıştırma API'si
        (ADR-046) — üretilen dosya çalıştırmaya bağlanır, API girdisi dosyalar sandbox'a `girdi/` olarak girer.
        Bir AgentRunner tek istek içindir (dependencies her istekte kurar): bu bağlam örnekte tutulur."""
        self._run_id, self._inline_files = run_id, dict(inline_files or {})
        slug = str(body.get("model", ""))[len(ASSISTANT_PREFIX):]
        messages = conversation(body.get("messages"))
        if not messages or messages[-1]["role"] != "user":
            raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")

        started, channel = _now(), _channel(caller, body)
        meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
        # Değerlendirme (ADR-047): bağlı sisteme gidilmez, kayıtlı yanıtlar; kayıt kipinde okumalar canlı, çıktı döner
        self._record_mode = channel == "eval" and meta.get("hisar_record") is True
        self._recorded = None if channel != "eval" or self._record_mode else (
            recorded_mod.parse(meta.get("hisar_eval")) or recorded_mod.Recorded((), ()))
        self._environment = "test" if _split_version(slug)[1] == "test" else "production"
        assistant, caller, collections = await self._resolve(caller, slug, body, channel)
        # Onaylayan özne (ADR-046): portal kullanıcısı, API anahtarının izi ya da gömme ziyaretçisi
        caller = replace(caller, user=caller.user or _approver(caller, body, channel))
        self._owner = caller.user or _embed_session(caller, body)      # üretilen dosyanın sahibi
        # Ekli dosyalar (ADR-038) yalnızca portal sohbetinden; API / gömme anahtarında yok sayılır
        attachments = read_attachments(body) if caller.is_portal_chat else []
        # Kalıcı çalışma alanı (ADR-053): yalnızca portal sohbeti; anahtar konuşma kimliği (gövdeyi portal-api kurar)
        self._workspace_id = _workspace(caller, body) if channel == "portal" else None
        tenant = caller.tenant_id
        # İzin katmanı (ADR-044): yazma araçlarının bu kanaldaki kaderi — onay (portal), kuru (önizleme,
        # değerlendirme) ya da yok (API, gömme, taslak, kimliksiz anahtar)
        write = write_mode(channel, assistant.mcp_write and assistant.slug != DRAFT_SLUG, caller.user is not None,
                           self._pending is not None and self._checkpoints is not None,
                           api_write=assistant.api_write, embed_write=_embed_write(caller, body))
        # Alt asistanın yazma önerisi (ADR-054) üst çalıştırmanın kartıdır: kendi yazması olmayan asistan da karar alır
        self._approvals_ready = caller.user is not None and self._pending is not None and self._checkpoints is not None
        self._embed_write = _embed_write(caller, body)
        action = _action(body)
        if action is not None and write != "approve" and not (assistant.delegates and self._approvals_ready):
            raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
        if not await self._gate.try_enter(tenant, await self._limits.get(tenant, Limit.AGENT_CONCURRENCY)):
            exc = AppError("agent_busy", 429, "Eşzamanlı asistan sınırı dolu; biraz sonra tekrar dene")
            await self._record(caller, assistant, channel, started, None, exc)
            raise exc
        if body.get("stream") and self._streaming and assistant.stream:
            # Gerçek akış: eşzamanlılık kapısı akış bitince bırakılır (_stream_events finally). Akış hiç
            # başlatılmazsa (yanıt akmadan istek kesildi) `finally` çalışmaz: kira süreyle bırakılır (ADR-050)
            lease = GateLease(self._gate, tenant, STREAM_START_GRACE_S)
            return Stream(self._stream_events(caller, assistant, messages, collections, body.get("max_tokens"),
                                              channel, started, attachments, write, action, lease))
        try:
            result = await self.run(caller, assistant, messages, collections, body.get("max_tokens"),
                                    attachments=attachments, write=write, action=action,
                                    channel=channel)
        except Exception as exc:
            await self._record(caller, assistant, channel, started, None, exc)
            raise
        finally:
            GateLease(self._gate, tenant).release()     # istek iptal edilse de bırakılır (ADR-050)
        await self._record(caller, assistant, channel, started, result, None)
        completion = _completion(f"{ASSISTANT_PREFIX}{assistant.slug}", result)
        return Stream(_as_sse(completion)) if body.get("stream") else Completion(completion)

    async def _resolve(self, caller: CallerKey, slug: str, body: dict, channel: str = "api",
                       delegate: bool = False) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        """Asistan + çağıranın bu çalıştırmadaki erişimi (docs/03 › Asistan isteği):
        - genel asistan: koleksiyon yok; kurum kapattıysa 403 (ADR-037)
        - yerleşik doküman asistanı: çağıranın grupları, istekteki koleksiyonlar
        - taslak: yalnızca portal sohbet anahtarı; portal kullanıcısının gruplarıyla
        - kiracının asistanı: bağlı koleksiyonlar. Portal sohbetinde kullanıcının gruplarıyla kesişir;
          API anahtarında bağlama yetkidir — bağlı koleksiyonların grupları çağırana verilir."""
        tenant, requested = caller.tenant_id, requested_collections(body)
        if delegate and (slug in BUILTIN_ASSISTANTS or slug in (GENERAL_ASSISTANT.slug, DRAFT_SLUG) or "@" in slug):
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        if slug == GENERAL_ASSISTANT.slug:
            # Genel asistan (ADR-037): dokümansız, koleksiyon yok. Gömülü pencere asistana bağlıdır, burada yok.
            if caller.is_embed:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            enabled, instructions = await self._store.general(tenant)
            if not enabled:
                raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
            return general_assistant(instructions), caller, ()
        builtin = BUILTIN_ASSISTANTS.get(slug)
        if builtin is not None:
            return builtin, caller, await self._library.visible_collections(tenant, caller.user_groups, requested)
        if slug == DRAFT_SLUG:
            if not caller.is_portal_chat:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            draft = (body.get("metadata") or {}).get("draft") if isinstance(body.get("metadata"), dict) else None
            if not isinstance(draft, dict) or not isinstance(draft.get("definition"), dict):
                raise AppError("validation_error", 422, "Taslak tanımı eksik")
            try:
                raw = Definition.from_dict(draft["definition"])
                available = await self._available_skills(tenant, raw.skills)
                definition = raw.validated(await self._limits.get(tenant, Limit.TOOLS_PER_ASSISTANT),
                                           frozenset(available))
            except (TypeError, ValueError):
                raise AppError("validation_error", 422, "Taslak tanımı geçersiz") from None
            bound = requested_collections({"metadata": {"collection_ids": draft.get("collection_ids") or []}}) or ()
            assistant = AssistantDefinition.from_definition(DRAFT_SLUG, "Taslak", definition, available)
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        # Yaşam döngüsü (ADR-043): önizleme ve değerlendirme taslağı, diğer kanallar etkin yayını çalıştırır;
        # `assistant:<ad>@vN` o yayın sürümünü sabitler. Hiç yayınlanmamış asistan kanallarda yok.
        slug, pinned = _split_version(slug)
        if delegate:
            # Alt asistan (ADR-047): üst asistanın ortamındaki yayın — taslak hiçbir zaman (önizleme, değerlendirme
            # dahil); test ortamında test etiketi yoksa üretim sürümü
            agent_id = f"{ASSISTANT_PREFIX}{slug}"
            stored = (await self._sources.resolve(tenant, agent_id, "test")
                      if getattr(self, "_environment", "") == "test" else None) \
                or await self._sources.resolve(tenant, agent_id, None)
        else:
            # Değerlendirme test / üretim hedefinde sürümü sabitler (ADR-047); sürümsüz değerlendirme taslak
            stored = await self._sources.resolve(tenant, f"{ASSISTANT_PREFIX}{slug}",
                                                 pinned if channel == "eval" and pinned is not None else
                                                 "draft" if channel in ("preview", "eval") else pinned)
        if stored is None:
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        # Yayın sürümü skill'leri kendi kopyasından (ADR-043/045); taslak (ve göçle gelen v1) canlı depodan
        available = self._skills if stored.skills_snapshot is not None else \
            await self._available_skills(tenant, stored.definition.skills)
        assistant = AssistantDefinition.from_definition(stored.assistant_id.partition(":")[2], stored.name,
                                                        stored.definition, available, stored.skills_snapshot,
                                                        sealed=stored.sealed)
        bound = tuple(c for c in stored.collection_ids if requested is None or c in requested)
        if caller.narrows_by_groups:
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        granted, groups = await self._library.collection_grants(tenant, bound)
        return assistant, replace(caller, user_groups=tuple(dict.fromkeys((*caller.user_groups, *groups)))), granted

    async def _delegates(self, tenant: uuid.UUID, assistant: AssistantDefinition, depth: int,
                         chain: tuple[str, ...] = ()) -> dict[str, str]:
        """Alt asistanlar (ADR-047, ADR-054): zincir `delegate_depth_max`'a (tavan 2) kadar; zincirdeki asistan
        (döngü) ve kendisi verilmez, kurumun sınırına kadar."""
        if not assistant.delegates:
            return {}
        if depth >= min(MAX_DELEGATE_DEPTH, await self._limits.get(tenant, Limit.DELEGATE_DEPTH_MAX)):
            return {}
        cap = await self._limits.get(tenant, Limit.DELEGATES_PER_ASSISTANT)
        banned = {*chain, assistant.slug}
        return {d.assistant: d.when for d in assistant.delegates[:cap] if d.assistant not in banned}

    def _sub_write(self, channel: str, sub: AssistantDefinition, approvals: bool) -> Decision:
        """Alt asistanın yazma kipi (ADR-054): kanal ve onaylayan özne üstten; açıp açmamak alt asistanın kendi
        ayarı (onaylı yazma, API kipi). Onay için üst çalıştırma durdurulabilir olmalı (`approvals`)."""
        decision = write_mode(channel, sub.mcp_write, getattr(self, "_approvals_ready", False),
                              getattr(self, "_approvals_ready", False), api_write=sub.api_write,
                              embed_write=getattr(self, "_embed_write", False))
        return "deny" if decision == "approve" and not approvals else decision

    async def _code_tools(self, caller: CallerKey, assistant: AssistantDefinition, channel: str,
                          attachments: list[Attachment], depth: int = 0) -> CodeTools | None:
        """Kod çalıştırma araçları (ADR-042): asistanda açık, kanal izinli ve sandbox bağlıysa. Oturum tembel açılır."""
        if self._sandbox is None or not code_tools_allowed(channel, assistant.code_exec):
            return None
        tenant = caller.tenant_id
        get = self._limits.get
        limits = {"cpu_millis": await get(tenant, Limit.SANDBOX_CPU_MILLIS),
                  "memory_mb": await get(tenant, Limit.SANDBOX_MEMORY_MB),
                  "pids": await get(tenant, Limit.SANDBOX_PIDS), "disk_mb": await get(tenant, Limit.SANDBOX_DISK_MB),
                  "exec_timeout_s": await get(tenant, Limit.SANDBOX_EXEC_TIMEOUT_S),
                  "ttl_s": await get(tenant, Limit.SANDBOX_SESSION_TTL_S)}
        files = self._files
        inline = getattr(self, "_inline_files", {}) or {}

        async def inputs() -> dict[str, bytes]:
            out: dict[str, bytes] = {}
            for skill in assistant.skills:              # görev skill'lerinin dosyaları (betikler dahil)
                for path, content in skill.files:
                    out[f"skills/{skill.slug}/{path}"] = content.encode()
            for a in attachments:                       # ham ek yalnızca portal sohbetinde ve kiracı önekinde
                if a.raw_key and files is not None and caller.is_portal_chat:
                    data = await files.read_attachment(tenant, a.raw_key)
                    if data is not None:
                        out[f"girdi/{_safe_name(a.name)}"] = data
            for name, data in inline.items():           # çalıştırma API'sinin girdi dosyaları (ADR-046)
                out[f"girdi/{_safe_name(name)}"] = data
            return out

        domains: tuple[str, ...] = ()
        if assistant.code_network and self._sandbox_domains is not None:
            domains = (await self._sandbox_domains.list(tenant))[:await get(tenant, Limit.SANDBOX_DOMAINS_PER_TENANT)]
        workspace = None
        # Kalıcı alan yalnızca kök çalıştırmada: alt asistanlar (paralel olabilir) konuşmanın alanına yazmaz
        workspace_id = getattr(self, "_workspace_id", None) if depth == 0 else None
        if workspace_id is not None and files is not None:
            ttl_s = 60 * await get(tenant, Limit.SANDBOX_WORKSPACE_TTL_MIN)
            workspace = Workspace(load=lambda: files.load_workspace(tenant, workspace_id, ttl_s),
                                  save=lambda data: files.save_workspace(tenant, workspace_id, data),
                                  max_bytes=await get(tenant, Limit.SANDBOX_WORKSPACE_MB) * 1024 * 1024)
        return CodeTools(self._sandbox, tenant, limits, await get(tenant, Limit.SANDBOX_CONCURRENCY), inputs,
                         limits["exec_timeout_s"], domains, workspace)

    def _saver(self, caller: CallerKey, assistant: AssistantDefinition, channel: str):
        """Çıktı teslimi: sahibi bilinen çağrıya (portal kullanıcısı, API anahtarı, gömme ziyaretçisi / oturumu);
        değerlendirmede teslim yok."""
        owner = getattr(self, "_owner", None) or caller.user
        if self._files is None or owner is None or channel not in ("portal", "preview", "api", "embed"):
            return None
        files, tenant, run_id = self._files, caller.tenant_id, getattr(self, "_run_id", None)

        async def save(name: str, data: bytes, content_type: str):
            days = await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_RETENTION_DAYS)
            return await files.save_generated(tenant, owner, assistant.slug, name, data, content_type, days,
                                              run_id=run_id)
        return save

    async def _available_skills(self, tenant: uuid.UUID, selected: tuple[str, ...]) -> dict[str, Skill]:
        """Platform skill'leri + seçilenler arasındaki kurum skill'lerinin yayınlanmış sürümü (ADR-045)."""
        wanted = tuple(s for s in dict.fromkeys(selected) if s not in self._skills)
        return {**self._skills, **(await self._store.tenant_skills(tenant, wanted) if wanted else {})}

    async def _record(self, caller: CallerKey, assistant: AssistantDefinition, channel: str, started: float,
                      result: AgentResult | None, exc: BaseException | None) -> None:
        """Koşu özeti (ADR-031): içeriksiz. Taslak (deneme) kaydedilmez. Yazılamazsa cevap etkilenmez."""
        if assistant.slug == DRAFT_SLUG:
            return
        result = result if result is not None else getattr(exc, "result", None)
        steps = result.steps if result is not None else []
        code = category = rule = None
        if exc is not None:
            code, category, rule = classify(exc)
        outcome = "error" if exc is not None else ("not_found" if result and result.not_found else "answered")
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
            _finish(exc, result), tuple(result.trace) if result else (),
            str(self._run_id) if getattr(self, "_run_id", None) else None)
        if record.retries or record.fallback_used:
            metrics.observe_recovery(record.retries, record.fallback_used)
        metrics.observe_assistant_run(record.outcome, record.error_category, record.channel,
                                      record.duration_ms / 1000)
        if self._run_log is None:
            return
        try:
            await self._run_log.record(caller.tenant_id, record)
        except Exception:  # noqa: BLE001 — özet yazılamadı diye müşteriye hata dönmez
            log.warning("agent.run_record_failed", exc_info=True)

    async def _stream_events(self, caller: CallerKey, assistant: AssistantDefinition, messages: list[dict],
                             collections: tuple[uuid.UUID, ...], max_tokens: int | None,
                             channel: str = "api", started: float | None = None,
                             attachments: list[Attachment] | None = None, write: Decision = "deny",
                             action: tuple[uuid.UUID, bool] | None = None,
                             lease: GateLease | None = None) -> AsyncIterator[bytes]:
        """OpenAI uyumlu akış: metin parçaları `delta.content`; araç adımları `hisar` uzantısında; son parçada
        `metadata` (kaynaklar, adımlar ve **yetkili cevap** `answer` — atıf onarımı/kaynak koruması sonrası)."""
        queue: asyncio.Queue = asyncio.Queue()
        model = f"{ASSISTANT_PREFIX}{assistant.slug}"
        base = {"id": f"chatcmpl-hisar-{uuid.uuid4().hex}", "object": "chat.completion.chunk",
                "created": int(time.time()), "model": model}

        begun = started if started is not None else time.monotonic()

        async def work() -> None:
            try:
                result = await self.run(caller, assistant, messages, collections, max_tokens, sink=queue.put,
                                        attachments=attachments, write=write, action=action,
                                        channel=channel)
            except Exception as exc:  # noqa: BLE001 — istemciye hata parçası olarak gider
                log.warning("agent.stream_failed", exc_info=True)
                await self._record(caller, assistant, channel, begun, None, exc)
                await queue.put(("error", exc))
                return
            await self._record(caller, assistant, channel, begun, result, None)
            await queue.put(("done", result))

        def sse(payload: dict) -> bytes:
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()

        if lease is not None:
            lease.started()
        task = asyncio.create_task(work())
        try:
            yield sse(base | {"choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]})
            while True:
                item = await queue.get()
                if isinstance(item, tuple):
                    kind, value = item
                    if kind == "done":
                        final = _completion(model, value)
                        yield sse(base | {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                                          "usage": final["usage"],
                                          "metadata": final["metadata"] | {"answer": value.answer}})
                    else:
                        code, message = (value.code, value.message) if isinstance(value, AppError) else \
                            ("internal_error", "Beklenmeyen hata")
                        if not isinstance(value, AppError):
                            log.exception("agent.stream_failed", exc_info=value)
                        error: dict = {"code": code, "message": message, "request_id": request_id_var.get() or ""}
                        if isinstance(value, AppError) and value.details:
                            error["details"] = value.details
                        yield sse({"error": error})
                    break
                if item["type"] == "delta":
                    delta = {"content": item["text"]}
                    yield sse(base | {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]})
                else:
                    yield sse(base | {"choices": [{"index": 0, "delta": {}, "finish_reason": None}], "hisar": item})
            yield b"data: [DONE]\n\n"
        finally:
            if not task.done():
                task.cancel()                            # istemci koptu: model turu yarıda bırakılır
            (lease or GateLease(self._gate, caller.tenant_id)).release()   # iptalde de bırakılır (ADR-050)

    async def run(self, caller: CallerKey, assistant: AssistantDefinition, messages: list[dict],
                  collections: tuple[uuid.UUID, ...], max_tokens: int | None, sink=None,
                  attachments: list[Attachment] | None = None, write: Decision = "deny",
                  action: tuple[uuid.UUID, bool] | None = None, channel: str = "api",
                  depth: int = 0, chain: tuple[str, ...] = (), deadline: float | None = None,
                  scope: ApprovalScope | None = None, own_thread: str | None = None,
                  resume_with: str | None = None) -> AgentResult:
        """Alt asistan çalıştırması (ADR-047, ADR-054): `depth` zincirdeki yeri, `chain` üstteki asistanlar (döngü),
        `deadline` zincirin ortak süresi (monotonic), `scope` kökün onay kapsamı, `own_thread` alt çalıştırmanın
        durdurulabilir thread'i, `resume_with` kökte verilen kararla devam (approve | reject)."""
        tenant = caller.tenant_id
        max_turns = min(assistant.max_tool_calls, await self._limits.get(tenant, Limit.AGENT_MAX_TURNS))
        timeout_s = await self._limits.get(tenant, Limit.TOOL_CALL_TIMEOUT_S)
        result = AgentResult(answer="")

        # Bağlam bütçesi (ADR-032): sistem + araç şemaları sabit; kalan bütçeye geçmiş (pencere) ve araç çıktıları
        output_cap = max_tokens or await self._limits.get(tenant, Limit.REQUEST_OUTPUT_TOKENS)
        budget = input_budget(self._model_context(assistant.model), output_cap,
                              await self._limits.get(tenant, Limit.REQUEST_INPUT_TOKENS))
        # Bağlı sistemlerin araç şemaları büyük olabilir (Atlassian: araç başına 1–6 bin karakter): bütçenin
        # en çok yarısı; sığmayan araç bu koşuda verilmez, istek düşmez
        # Araç kataloğu ve anlamsal seçim (ADR-048): soruya en yakın araçlar verilir, kalanlar `arac_ara` ile açılır
        chosen, spare = await self._mcp_bindings(caller, assistant, write != "deny", messages[-1]["content"])
        mcp, result.mcp_tools_dropped = fit_tool_schemas(chosen, int(budget * MCP_SCHEMA_SHARE))
        spare = {**spare, **{k: v for k, v in chosen.items() if k not in mcp}}
        if result.mcp_tools_dropped:
            log.info("agent.mcp_tools_trimmed", extra={"dropped": result.mcp_tools_dropped, "kept": len(mcp)})
        code = await self._code_tools(caller, assistant, channel, attachments or [], depth)
        toolbox = Toolbox(caller, assistant.tools, collections, self._search, self._library, mcp,
                          getattr(self, "_mcp_port", None) or self._mcp_tools, assistant.skills, code,
                          calculator=self._calculator)
        delegates = await self._delegates(tenant, assistant, depth, chain)
        # Katmanlı talimat (docs/19 §3.1): platform kuralları > kurum talimatı > asistanın görevi > ortam
        env = Environment(
            today=self._today(), channel=channel,
            connections=tuple(dict.fromkeys(Connection(b.connection, b.context) for b in mcp.values())),
            write_tools=tuple(b.tool for b in mcp.values() if b.write and write == "approve"),
            # Onaylı yazma açık ama bu kanalda yazma aracı yok: model nerede yapılabildiğini söylesin (ADR-040)
            write_blocked=assistant.mcp_write and bool(mcp) and write == "deny",
            extra=(("Bu çalıştırma kuru: yazma araçları çağrılabilir ama gerçek sisteme gitmez; sonucu "
                    "\"[kuru çalıştırma]\" etiketiyle gelir. Değişikliğin yapıldığını söyleme.",)
                   if write == "dry_run" and any(b.write for b in mcp.values()) else ()) + (
                (CODE_ENVIRONMENT,) if code is not None else ()),
            # Bağlı sisteme ulaşılamadı: dokümansız asistanda kaynak koruması yok, uydurmasın diye açıkça söylenir
            unreachable=bool(assistant.mcp) and not mcp)
        system_prompt = compose(self._harness, await self._store.tenant_instructions(tenant),
                                assistant.system_prompt, env,
                                tuple((k.slug, k.name, k.description) for k in assistant.skills))
        result.harness_version = self._harness.version if self._harness else None
        tool_schemas = toolbox.schemas() + ([_delegate_schema(delegates)] if delegates else []) + (
            [SEARCH_TOOLS_SCHEMA] if spare else [])
        fixed = message_tokens({"content": system_prompt}) + estimate_tokens(json.dumps(tool_schemas))
        room = budget - fixed
        history_cap = await self._limits.get(tenant, Limit.CHAT_HISTORY_TOKENS)
        messages, result.history_dropped = fit_history(messages, max(0, min(history_cap, room)))
        if total_tokens(messages) > room:
            raise AppError(*_CONTEXT_TOO_LONG)
        if result.history_dropped:
            log.info("agent.history_windowed", extra={"dropped": result.history_dropped})
        attached = bool(attachments)
        if attachments:
            # Ekler son sorudan önce ayrı ileti: kalan bütçeye (araç çıktılarına pay bırakarak) sığacak kadar
            reserve = ATTACHMENT_TOOL_RESERVE if set(assistant.tools) & {"search_documents", "get_document"} else 500
            available = max(0, room - total_tokens(messages) - reserve) * CHARS_PER_TOKEN
            text, result.attachments_truncated = attachment_message(attachments, available)
            messages = [*messages[:-1], {"role": "user", "content": text}, messages[-1]]
            log.info("agent.attachments", extra={"count": len(attachments), "truncated": result.attachments_truncated})

        def prepare(history: list[BaseMessage]) -> list[BaseMessage]:
            """Bağlam bütçesi (ADR-032): eski araç çıktıları gerekirse yer tutucuya; yine sığmazsa hata."""
            convo, compacted = compact_tool_results([to_openai(m) for m in history], room)
            used = total_tokens(convo)
            if used > room:
                raise AppError(*_CONTEXT_TOO_LONG)
            result.context_tokens = max(result.context_tokens, used + fixed)
            if compacted:
                log.info("agent.tool_results_compacted", extra={"count": compacted})
                return to_langchain(convo)
            return history

        def on_response(message: AIMessage) -> None:
            usage = message.usage_metadata or {}
            for key, value in (("prompt_tokens", usage.get("input_tokens")),
                               ("completion_tokens", usage.get("output_tokens")),
                               ("total_tokens", usage.get("total_tokens"))):
                if isinstance(value, int):
                    result.usage[key] += value

        def grounded() -> bool:
            # Onay turu (ADR-040) dayanaklıdır: model kararın sonucunu anlatır
            return not assistant.require_sources or attached or bool(toolbox.sources) or (
                result.decision is not None) or any(
                step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith(("mcp:", "asistan:")))
                for step in result.steps)

        # Kesintili çalıştırma (ADR-044): onay gereken yazma aracı varsa durum checkpointer'da tutulur
        # Alt asistanlar yazma önerebilir (ADR-054): onay mümkünse bu çalıştırma da durdurulabilir olmalı
        pausable = (write == "approve" and any(b.write for b in mcp.values())) or (
            bool(delegates) and getattr(self, "_approvals_ready", False) and channel in ("portal", "api", "embed"))
        saver = self._checkpoints(tenant) if pausable and self._checkpoints is not None else None
        thread: str | None = (own_thread or str(uuid.uuid4())) if saver is not None else None
        # Öneriler kökün thread'ine bağlanır; bu çalıştırmada öneri hakkı tek (paralel çağrılarda ve alt asistanlarda)
        approvals = scope or ApprovalScope(thread or "", "", assistant.slug, [])
        claimed = approvals.claimed
        slots = asyncio.Semaphore(max(1, await self._limits.get(tenant, Limit.DELEGATE_PARALLEL_MAX))) \
            if delegates else contextlib.nullcontext()
        serial = asyncio.Lock()           # kiracı kapısı doluysa alt asistanlar sırayla (üstün yerinde)

        async def timed_tool(name: str, args: dict, call_id: str = "") -> str:
            """Koşu izi (ADR-050): adımın adı, süresi, sonucu ve kayıt sayısı — girdi / çıktı yok (ANAYASA §7.7)."""
            before, started_at = len(result.steps), time.monotonic()
            try:
                return await run_tool(name, args, call_id)
            finally:
                ms = int((time.monotonic() - started_at) * 1000)
                for s in result.steps[before:] or [Step(name, {}, False, "failed")]:
                    result.trace.append({"k": "tool", "tool": s.tool[:120], "ok": s.ok, "ms": ms,
                                         **({"error": s.error} if s.error else {}),
                                         **({"count": s.count} if s.count is not None else {}),
                                         **({"pending": True} if s.pending else {})})

        def on_event(kind: str, data: dict) -> None:
            if kind == "retry":
                result.retries += 1
            elif kind == "fallback":
                result.fallback_used = True
            elif kind == "model" and data.get("problem") == "empty_final":
                result.turn_limited = True
            if len(result.trace) < 190:
                result.trace.append({"k": kind, **data})

        async def run_tool(name: str, args: dict, call_id: str = "") -> str:
            """İzin katmanının kararıyla araç: kuru çalıştırma, onay için durma, süre sınırı, hata türü, adım
            kaydı (ANAYASA §7.7: içerik loglanmaz)."""
            if name == DELEGATE_TOOL and delegates:
                return await ask_delegate(args, call_id)
            if name == SEARCH_TOOLS and spare:
                return await search_tools(args)
            step = toolbox.step_name(name, args)
            toolbox.last_exec = None
            error: str | None = None
            message: str | None = None
            binding = toolbox.binding(name)
            writing = binding is not None and binding.write
            action_id: uuid.UUID | None = None
            verdict = None
            if binding is not None:
                # Kurum kuralları (ADR-049): bağlı sistem çağrısından önce, yalnızca daraltır
                verdict = tool_rules.evaluate(await rules(), binding.connection_slug, binding.tool, args,
                                              assistant.slug, channel, writing)
                if verdict.effect == "deny":
                    return await rule_denied(binding, args, verdict.rule)
            if writing:
                assert binding is not None
                if write == "dry_run":
                    return await dry_run(binding, args)
                forced = verdict is not None and verdict.effect == "approve"     # kural onayı zorunlu kıldı
                if not forced and auto_approved(channel, assistant.api_write, assistant.api_auto_tools,
                                                binding.tool):
                    # API'de yöneticinin seçtiği araç: onaysız çalışır, denetime yazılır (ADR-046)
                    if self._pending is not None:
                        await self._pending.record_auto(tenant, caller.user or "api", assistant.slug,
                                                        binding.connection_slug, binding.tool)
                    log.info("agent.tool", extra={"tool": "mcp", "ok": True, "decision": "auto"})
                else:
                    approval = await await_approval(binding, args, call_id)
                    if isinstance(approval, str):
                        return approval
                    action_id = approval
            try:
                output = await asyncio.wait_for(toolbox.run(name, args, confirmed=writing), timeout=timeout_s)
                ok = True
            except ToolError as exc:
                output, ok = f"Araç başarısız: {exc}", False
                error = "tool_error" if step.startswith("mcp:") else "failed"
                message = _short(str(exc)) if step.startswith("mcp:") and caller.is_portal_chat else None
            except TimeoutError:
                output, ok, error = f"Araç başarısız: {timeout_s} sn içinde yanıt vermedi", False, "timeout"
            except AppError as exc:                    # alt servis (rag, MCP geçidi) hatası: döngü sürer
                output, ok = f"Araç başarısız: {exc.message}", False
                error = "unreachable" if exc.code == "mcp_unreachable" else "failed"
                message = _short(exc.message) if caller.is_portal_chat else None
            if action_id is not None:
                result.decision = ActionDecision(action_id, "approved" if ok else "failed")
                if not ok:
                    assert self._pending is not None
                    await self._pending.failed(tenant, action_id)
            if getattr(self, "_record_mode", False) and binding is not None and not writing:
                # Kayıt kipi (ADR-047): okunan yanıt senaryoya kaydedilmek üzere döner (loglanmaz)
                result.recorded.append({"connection": binding.connection_slug, "connection_name": binding.connection,
                                        "tool": binding.tool, "description": binding.description,
                                        "input_schema": binding.schema, "arguments": args,
                                        "response": output[:recorded_mod.RECORD_OUTPUT_MAX], "is_error": not ok,
                                        "truncated": len(output) > recorded_mod.RECORD_OUTPUT_MAX})
            # Araç sonucu sözleşmesi (docs/19 §3.3): etiket + ipucu; boş sonuç ayrı işaretli
            outcome = tool_result.classify(output, failed=not ok)
            shown = _step_args(step, args, caller, assistant.sealed)
            # Kod çıktısı yalnızca kullanıcının kendi adımında (portal); API / gömmede ve mühürlü ajanda yok, loglanmaz
            code_out = output[:CODE_STEP_OUTPUT] if step == "kod_calistir" and caller.is_portal_chat \
                and not assistant.sealed else None
            result.steps.append(Step(step, shown, ok, error, message=message, count=outcome.count,
                                     empty=outcome.status == "empty", output=code_out))
            if sink is not None:
                await sink({"type": "step", "tool": step, "ok": ok, "arguments": shown,
                            **({"output": code_out} if code_out else {}),
                            **({"error": error} if error else {}), **({"message": message} if message else {}),
                            **({"count": outcome.count} if outcome.count is not None else {}),
                            **({"empty": True} if outcome.status == "empty" else {})})
            kind = "mcp" if step.startswith("mcp:") else "skill" if step.startswith("skill:") else step
            log.info("agent.tool", extra={"tool": kind, "ok": ok,
                                          "outcome": outcome.status, **({"decision": "approved"} if writing else {})})
            return tool_result.render(outcome, output, self._hint(binding, name, outcome.status))

        async def search_tools(args: dict) -> str:
            """`arac_ara` (ADR-048): elde olmayan aracı asistanın bağlantıları içinde arar, bulduklarını bu
            çalıştırmada kullanılabilir yapar (bir sonraki turda modele şemasıyla gider)."""
            query = " ".join(str(args.get("sorgu", "")).split())[:500]
            found = await self._search_reserve(caller, assistant, spare, query) if query else []
            if found:
                toolbox.add_mcp({k: spare.pop(k) for k in found})
                middleware.allow(found)
            result.steps.append(Step(SEARCH_TOOLS, {"sorgu": query}, True, None, count=len(found), empty=not found))
            if sink is not None:
                await sink({"type": "step", "tool": SEARCH_TOOLS, "ok": True, "arguments": {"sorgu": query},
                            "count": len(found), **({"empty": True} if not found else {})})
            log.info("agent.tool", extra={"tool": SEARCH_TOOLS, "ok": True, "count": len(found)})
            if not found:
                return "Uygun araç bulunamadı. Elindeki araçlarla devam et ya da yapılamadığını söyle."
            listing = "\n".join(f"- {k}: {(toolbox.binding(k).description or '')[:200]}" for k in found)
            return f"Şu araçlar artık kullanılabilir (bir sonraki adımda çağırabilirsin):\n{listing}"

        async def ask_delegate(args: dict, call_id: str = "") -> str:
            """Alt asistan (ADR-047, ADR-054): aynı anahtar, aynı kanal; cevabı araç sonucu olarak döner. Yazma
            önerisi üst çalıştırmanın onay kartı olur: alt çalıştırma kendi thread'inde durur, bu çalıştırma da
            durur; karar gelince önce alt (kararla), sonra bu sürer."""
            slug, question = str(args.get("asistan", "")).strip(), str(args.get("soru", "")).strip()[:4000]
            step_name = f"asistan:{slug}"
            shown = {"asistan": slug} if caller.is_embed else {"asistan": slug, "soru": question[:200]}
            sub: AgentResult | None = None
            error: str | None = None
            if slug not in delegates or not question:
                output, ok, error = (f"Araç başarısız: geçerli asistanlar {', '.join(delegates)}; soru boş olamaz",
                                     False, "failed")
            else:
                # Alt çalıştırmanın thread'i çağrıdan türetilir: devamda aynı thread bulunur
                child = str(uuid.uuid5(uuid.NAMESPACE_URL, f"hisar:{approvals.thread}:{call_id}")) \
                    if saver is not None and call_id else None
                paused = child is not None and await saver.aget_tuple({"configurable": {"thread_id": child}}) \
                    is not None
                # Devamda (kökte karar verildi) ilk interrupt kararı döndürür; ilk geçişte alt durduysa sonda durulur
                decision = interrupt({"delegate": slug}) if paused else None
                try:
                    sub_assistant, sub_caller, sub_collections = await self._resolve(
                        caller, slug, {"metadata": {}}, channel, delegate=True)
                    limit = float(await self._limits.get(tenant, Limit.DELEGATE_TIMEOUT_S))
                    if deadline is not None:
                        limit = max(1.0, min(limit, deadline - time.monotonic()))
                    sub_scope = ApprovalScope(approvals.thread, f"{approvals.prefix}{call_id}/", approvals.slug,
                                              approvals.claimed) if saver is not None else None
                    async with slots:
                        entered = await self._gate.try_enter(tenant, await self._limits.get(
                            tenant, Limit.AGENT_CONCURRENCY))
                        try:
                            async with (contextlib.nullcontext() if entered else serial):
                                sub = await asyncio.wait_for(self.run(
                                    sub_caller, sub_assistant, [{"role": "user", "content": question}],
                                    sub_collections, None, write=self._sub_write(channel, sub_assistant,
                                                                                 sub_scope is not None),
                                    channel=channel, depth=depth + 1, chain=(*chain, assistant.slug),
                                    deadline=time.monotonic() + limit, scope=sub_scope, own_thread=child,
                                    resume_with=decision), timeout=limit)
                        finally:
                            if entered:
                                GateLease(self._gate, tenant).release()
                    for key in result.usage:                  # harcama ve kullanım üst çalıştırmaya
                        result.usage[key] += sub.usage.get(key, 0)
                    output, ok = _delegate_output(sub), not sub.not_found
                    result.recorded.extend(sub.recorded)
                    if sub.decision is not None:
                        result.decision = sub.decision
                except TimeoutError:
                    output, ok, error = "Araç başarısız: alt asistan zamanında cevap vermedi", False, "timeout"
                except AppError as exc:
                    output, ok, error = f"Araç başarısız: {exc.message}", False, "failed"
            children = tuple(sub.steps) if sub is not None else ()
            proposed = sub.pending_action if sub is not None else None
            result.steps.append(Step(step_name, shown, ok, error, pending=proposed is not None, children=children))
            if sink is not None:
                await sink({"type": "step", "tool": step_name, "ok": ok, "arguments": shown,
                            **({"error": error} if error else {}), **({"pending": True} if proposed else {})})
            log.info("agent.tool", extra={"tool": "delegate", "ok": ok, **({"pending": True} if proposed else {})})
            if proposed is not None:
                # Alt asistan onay bekliyor: kart bu çalıştırmanın; zincir karta yazılır, burada durulur
                result.pending_action = replace(proposed, via=(slug, *proposed.via))
                interrupt({"action_id": str(proposed.id), "delegate": slug})
            return tool_result.render(tool_result.classify(output, failed=not ok), output, None)

        cached_rules: list = []

        async def rules() -> list:
            if not cached_rules and self._mcp_directory is not None:
                cached_rules.append(await self._mcp_directory.rules(tenant, assistant.mcp))
            return cached_rules[0] if cached_rules else []

        async def rule_denied(binding: McpBinding, args: dict, rule) -> str:
            """Kurum kuralı engelledi (ADR-049): araç çalışmaz; model ve kullanıcı nedenini görür, argüman loglanmaz."""
            note = f"{rule.name}" + (f": {rule.message}" if rule.message else "")
            shown = _step_args(binding.step, args, caller)
            result.steps.append(Step(binding.step, shown, False, "policy_denied",
                                     message=None if caller.is_embed else _short(note)))
            if sink is not None:
                await sink({"type": "step", "tool": binding.step, "ok": False, "arguments": shown,
                            "error": "policy_denied", **({} if caller.is_embed else {"message": _short(note)})})
            if self._mcp_directory is not None and rule.id is not None:
                await self._mcp_directory.record_rule(tenant, rule.id, binding.tool, "deny")
            log.info("agent.tool", extra={"tool": "mcp", "ok": False, "error": "policy_denied"})
            return (f"Araç başarısız: kurum kuralı bu çağrıyı engelledi ({note}). İşlemi bu girdilerle yapma; uygunsa "
                    "girdiyi kurala uygun hâle getir, değilse kullanıcıya yapılamadığını ve nedenini söyle.")

        async def dry_run(binding: McpBinding, args: dict) -> str:
            """Kuru çalıştırma (önizleme, değerlendirme): dış sisteme gitmez; açıkça işaretli."""
            shown = _step_args(binding.step, args, caller)
            result.steps.append(Step(binding.step, shown, True, None, dry_run=True))
            if sink is not None:
                await sink({"type": "step", "tool": binding.step, "ok": True, "arguments": shown, "dry_run": True})
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "dry_run": True})
            return ("[kuru çalıştırma]\nİşlem yapılmadı (kuru çalıştırma). Gerçek kanalda kullanıcı onayıyla şu çağrı "
                    f"yapılırdı: {binding.tool}({json.dumps(args, ensure_ascii=False)[:500]}). Değişikliğin "
                    "yapıldığını söyleme.")

        async def await_approval(binding: McpBinding, args: dict, call_id: str) -> uuid.UUID | str:
            """Onay için dur (ADR-044): işlem yazılır, çalıştırma `interrupt` ile durur; karar gelince aynı
            çalıştırma buradan sürer. Devamda düğüm baştan çalışır — öneri (thread, çağrı) ile tekildir."""
            assert self._pending is not None and caller.user is not None and thread is not None
            call_id = f"{approvals.prefix}{call_id}" if call_id else call_id     # alt asistanda zincirle önekli
            existing = await self._pending.find(tenant, approvals.thread, call_id) if call_id else None
            if existing is None:
                if claimed and claimed[0] != call_id:          # await'ten önce: paralel çağrıda yarış yok
                    return ("Bu cevapta zaten onay bekleyen bir işlem var. Başka yazma işlemi önerme; kullanıcı önce "
                            "onu onaylasın ya da vazgeçsin.")
                claimed.append(call_id)
                ttl = await self._limits.get(tenant, Limit.MCP_ACTION_TTL_S)
                # Kayıt kökün thread'i ve asistanıyla (ADR-054): karar kökte verilir, zincir oradan sürer
                saved = await self._pending.propose(tenant, caller.user, approvals.slug, binding.connection_slug,
                                                    binding.tool, args, ttl, thread_id=approvals.thread,
                                                    tool_call_id=call_id)
                result.pending_action = ProposedAction(saved.id, binding.connection, binding.tool, args,
                                                       saved.expires_at.isoformat())
                result.steps.append(Step(binding.step, _step_args(binding.step, args, caller), True, None,
                                         pending=True))
                if sink is not None:
                    await sink({"type": "step", "tool": binding.step, "ok": True,
                                "arguments": _step_args(binding.step, args, caller), "pending": True})
                log.info("agent.tool", extra={"tool": "mcp", "ok": True, "pending": True})
                action_id = saved.id
            else:
                action_id = existing.id
            decision = interrupt({"action_id": str(action_id)})      # ilk geçişte burada durur
            if decision == "approve":
                return action_id
            result.decision = ActionDecision(action_id, "rejected")
            result.steps.append(Step(binding.step, {}, False, "rejected"))
            if sink is not None:
                await sink({"type": "step", "tool": binding.step, "ok": False, "arguments": {}, "error": "rejected"})
            log.info("agent.tool", extra={"tool": "mcp", "ok": False, "decision": "rejected"})
            return "Kullanıcı bu işlemi onaylamadı; işlem YAPILMADI. Bunu kısaca belirt."

        resume: Command | None = None
        if resume_with is not None:                    # alt asistan: karar kökte verildi (ADR-054)
            resume = Command(resume=resume_with)
        elif action is not None:
            thread = await self._resume_thread(caller, assistant, action, saver)
            resume = Command(resume="approve" if action[1] else "reject")
            approvals.thread = thread                  # kök: öneriler devam edilen thread'e bağlı
        elif assistant.prefetch_search and "search_documents" in assistant.tools:
            messages = await self._prefetch(toolbox, result, messages, timeout_s)
            if sink is not None:
                last = result.steps[-1]
                await sink({"type": "step", "tool": last.tool, "ok": last.ok, "arguments": last.arguments})

        # Harness (ADR-041): Deep Agents döngüsü + Hisar middleware'i
        history = to_langchain(messages)
        session = str(getattr(self, "_run_id", None) or uuid.uuid4())     # Langfuse: izler koşuya göre (ADR-050)
        model = GatewayChatModel(gateway=self._models, caller=caller, model_name=self._model_name(assistant.model),
                                 temperature=assistant.temperature, max_tokens=max_tokens,
                                 tags_metadata=[f"t:{tenant}:assistant:{assistant.slug}"],   # ADR-018 etiketi
                                 session_id=session)
        fallback_name = self._model_fallback(assistant.model) if await self._limits.get(
            tenant, Limit.AGENT_FALLBACK_ENABLED) else None
        fallback = model.model_copy(update={"model_name": fallback_name}) if fallback_name else None
        schemas = tool_schemas
        # Yedekteki araçlar çerçeveye kayıtlı (arac_ara açınca çağrılabilsin) ama izin listesinde değil: model görmez
        hidden = [{"type": "function", "function": {
            "name": n, "description": f"[{b.connection}] {b.description}"[:1000], "parameters": b.schema}}
            for n, b in spare.items()]
        middleware = HisarMiddleware(allowed=[x["function"]["name"] for x in schemas], max_turns=max_turns,
                                     prepare=prepare, run_tool=timed_tool, on_response=on_response,
                                     retries=await self._limits.get(tenant, Limit.AGENT_EMPTY_RETRIES),
                                     fallback=fallback, on_event=on_event)
        agent = build_agent(model, [hisar_tool(x) for x in schemas + hidden], system_prompt, middleware,
                            checkpointer=saver)
        config: dict = {"recursion_limit": 10 * (max_turns + 2)}
        if thread is not None:
            config["configurable"] = {"thread_id": thread}
        graph_input: Any = resume if resume is not None else {"messages": history}
        try:
            if sink is None:
                final = await agent.ainvoke(graph_input, config=config)
            else:
                final = {}
                async for mode, payload in agent.astream(graph_input, config=config,
                                                         stream_mode=["messages", "values"]):
                    if mode == "values":
                        final = payload
                        continue
                    chunk = payload[0]
                    # Kaynak koruması devreye girecekse (dayanak yok) metin akıtılmaz: yerine sabit cevap gelir
                    if isinstance(chunk, AIMessageChunk) and isinstance(chunk.content, str) and chunk.content \
                            and grounded():
                        await sink({"type": "delta", "text": chunk.content})
        finally:
            if code is not None:            # oturum her durumda kapanır; çıktılar teslim edilir
                result.files = await code.finish(self._saver(caller, assistant, channel),
                                                 await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_FILES_MAX),
                                                 await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_MAX_BYTES))
                result.sandbox = code.isolation
        last = (final.get("messages") or [None])[-1]
        answer = last.content if isinstance(last, AIMessage) and isinstance(last.content, str) else ""
        if saver is not None and thread is not None:
            if result.pending_action is not None:
                # Onayda durdu: durum karar ya da süre dolana kadar saklanır (süpürücü siler)
                answer = answer.strip() or AWAITING_APPROVAL
            else:
                await saver.adelete_thread(thread)           # kesintisiz bitti: durum tutulmaz
        result.sources = toolbox.sources
        result.answer = repair_citations(answer, result.sources)
        if assistant.require_sources and not attached and not result.sources and result.decision is None and not any(
                step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith("mcp:"))
                for step in result.steps):
            # Dayanak yok: modelin metni (genel bilgiden uydurma olabilir) kullanıcıya gitmez
            result.answer = NOT_FOUND_ANSWER if collections else NO_COLLECTIONS_ANSWER
            result.not_found = "no_match" if collections else "no_collections"
            if caller.is_portal_chat:     # aranan koleksiyonların adı: yalnızca portal kullanıcısına (zaten görür)
                try:
                    result.searched_collections = await self._library.collection_names(tenant, collections)
                except Exception:  # noqa: BLE001 — ad yoksa cevap yine gider
                    log.warning("agent.collection_names_failed", exc_info=True)
            log.info("agent.ungrounded_answer_replaced", extra={"collections": len(collections)})
        if not result.answer.strip() and result.pending_action is None and not result.files:
            # Model denemelere ve yedeğe rağmen cevap üretmedi (ADR-050): sessiz boş "tamamlandı" yerine dürüst hata
            metrics.observe_empty_answer()
            log.warning("agent.empty_answer", extra={"retries": result.retries, "fallback": result.fallback_used})
            raise EmptyAnswer(result)
        return result


    async def _resume_thread(self, caller: CallerKey, assistant: AssistantDefinition,
                             action: tuple[uuid.UUID, bool], saver: Any) -> str:
        """Kullanıcının kararı (ADR-044): işlem kilitlenip karar yazılır; aynı çalıştırmanın thread'i döner.
        Durum yoksa (süre doldu, süpürüldü, eski kayıt) işlem başarısız sayılır ve süresi doldu denir."""
        action_id, approve = action
        assert self._pending is not None and caller.user is not None
        pending = await self._pending.decide(caller.tenant_id, action_id, caller.user, assistant.slug, approve)
        state = await saver.aget_tuple({"configurable": {"thread_id": pending.thread_id}}) \
            if saver is not None and pending.thread_id else None
        if state is None:
            await self._pending.failed(caller.tenant_id, action_id)
            raise AppError("mcp_action_expired", 410, "İşlemin onay süresi doldu; asistandan yeniden iste")
        return str(pending.thread_id)

    async def _mcp_bindings(self, caller: CallerKey, assistant: AssistantDefinition, allow_write: bool = False,
                            question: str = "") -> tuple[dict[str, McpBinding], dict[str, McpBinding]]:
        """Asistanın onaylı bağlantılarında kurumca açılmış araçlar, **katalogdan** (ADR-048; canlı listeleme yok).
        Yazma araçları (ADR-040) yalnızca `allow_write` iken. Dönüş: (modele verilenler, yedek — `arac_ara` ile
        açılır). Araç sayısı `tools_selected_per_run`'ı aşarsa soruya anlamsal yakınlıkla seçilir."""
        if not assistant.mcp or self._mcp_directory is None or self._mcp_tools is None:
            return {}, {}
        tenant = caller.tenant_id
        servers = await self._mcp_directory.approved(tenant, assistant.mcp)
        if not servers:
            return {}, {}
        by_slug = {s.slug: s for s in servers}
        catalog = list(await self._mcp_directory.tools(tenant, assistant.mcp))
        recorded = getattr(self, "_recorded", None)
        self._mcp_port = RecordedMcpTools(recorded, servers) if recorded is not None else self._mcp_tools
        if recorded is not None:
            # Değerlendirme (ADR-047): kayıtlı şema katalogdakinin yerine geçer, katalogda olmayan kayıt da eklenir
            snap = {(t.connection, t.tool): t for t in recorded.tools}
            known = {(t.connection, t.name) for t in catalog}
            catalog = [replace(t, description=snap[(t.connection, t.name)].description,
                               input_schema=snap[(t.connection, t.name)].input_schema)
                       if (t.connection, t.name) in snap else t for t in catalog] + [
                CatalogTool(c, n, x.description, x.input_schema, False) for (c, n), x in snap.items()
                if (c, n) not in known and c in by_slug]
        bindings: dict[str, McpBinding] = {}
        embedded: set[str] = set()
        for t in catalog:
            server = by_slug.get(t.connection)
            if server is None:
                continue
            write = t.name in server.write_tools
            if write and not allow_write:
                continue
            short = re.sub(r"[^A-Za-z0-9_-]", "_", f"{server.slug}__{t.name}")[:64]
            bindings[short] = McpBinding(f"{server.server_name}-{t.name}", server.name, t.name, t.description,
                                         t.input_schema or {"type": "object"}, server.slug, write, server.context,
                                         server.catalog_slug)
            if t.embedded:
                embedded.add(short)
        cap = await self._limits.get(tenant, Limit.TOOLS_SELECTED_PER_RUN)
        if len(bindings) <= cap:
            return bindings, {}
        order = await self._rank(caller, assistant, bindings, question, cap)
        # Gömmesi henüz olmayan (yeni) araçlar sıralanamaz: kalan yere eklenir
        order += [k for k in bindings if k not in embedded and k not in order][:max(0, cap - len(order))]
        chosen = {k: bindings[k] for k in order[:cap]}
        log.info("agent.tools_selected", extra={"total": len(bindings), "selected": len(chosen)})
        return chosen, {k: v for k, v in bindings.items() if k not in chosen}

    async def _rank(self, caller: CallerKey, assistant: AssistantDefinition, bindings: dict[str, McpBinding],
                    query: str, limit: int, floor: bool = True) -> list[str]:
        """Sorgu gömmesi (müşterinin anahtarı) + katalogda kosinüs sırası; eşik altı elenir. Gömme yoksa boş."""
        if not query.strip() or self._mcp_directory is None:
            return []
        try:
            vector = await self._models.embed(caller, self._model_name("embedding"), query[-2000:])
        except AppError:
            log.warning("agent.tool_select_unavailable")
            return []
        threshold = (await self._limits.get(caller.tenant_id, Limit.TOOL_SELECT_MIN_SCORE)) / 100 if floor else -1
        by_key = {(b.connection_slug, b.tool): k for k, b in bindings.items()}
        ranked = await self._mcp_directory.rank(caller.tenant_id, assistant.mcp, vector, limit * 3 + len(bindings))
        return [by_key[(slug, name)] for slug, name, score in ranked
                if (slug, name) in by_key and score >= threshold][:limit]

    async def _search_reserve(self, caller: CallerKey, assistant: AssistantDefinition,
                              reserve: dict[str, McpBinding], query: str) -> list[str]:
        """`arac_ara`: yedekteki araçlar içinde anlamsal arama; gömme yoksa ad / açıklama eşleşmesi."""
        found = await self._rank(caller, assistant, reserve, query, SEARCH_TOOLS_LIMIT, floor=False)
        if found:
            return found
        words = [w for w in re.split(r"\W+", query.lower()) if len(w) > 2]
        hits = [k for k, b in reserve.items() if any(w in f"{b.tool} {b.description}".lower() for w in words)]
        return hits[:SEARCH_TOOLS_LIMIT]

    def _hint(self, binding: McpBinding | None, name: str, status: str) -> str | None:
        """Boş sonuç / hata ipucu: bağlı sistemde katalog kartından, yerleşik araçta sabit."""
        if status not in ("empty", "error"):
            return None
        if binding is not None:
            return self._mcp_hints.get(binding.catalog_slug or "", {}).get(status)
        return BUILTIN_HINTS.get(name, {}).get(status)

    @staticmethod
    async def _prefetch(toolbox: Toolbox, result: AgentResult, messages: list[dict], timeout_s: int) -> list[dict]:
        """İlk aramayı ajan yapar; model sonucu bir araç çağrısı gibi görür (yeniden arama yapabilir)."""
        args = {"query": messages[-1]["content"][:500]}
        error = None
        try:
            output, ok = await asyncio.wait_for(toolbox.run("search_documents", args), timeout=timeout_s), True
        except (ToolError, AppError, TimeoutError) as exc:
            output, ok = f"Araç başarısız: {getattr(exc, 'message', None) or exc or 'zaman aşımı'}", False
            error = "timeout" if isinstance(exc, TimeoutError) else "failed"
        outcome = tool_result.classify(output, failed=not ok)
        output = tool_result.render(outcome, output, BUILTIN_HINTS["search_documents"].get(outcome.status))
        result.steps.append(Step("search_documents", _public_args(args), ok, error, empty=outcome.status == "empty"))
        log.info("agent.tool", extra={"tool": "search_documents", "ok": ok, "prefetch": True})
        call_id = "prefetch-search"
        return [*messages,
                {"role": "assistant", "content": "", "hisar_injected": True,
                 "tool_calls": [{"id": call_id, "type": "function", "function": {
                     "name": "search_documents", "arguments": json.dumps(args, ensure_ascii=False)}}]},
                {"role": "tool", "tool_call_id": call_id, "content": output}]


def fit_tool_schemas(mcp: dict[str, McpBinding], cap_tokens: int) -> tuple[dict[str, McpBinding], int]:
    """Seçim sırasıyla (ADR-048), şemaları bütçeye sığan araçlar; (kalanlar, düşen sayısı)."""
    kept: dict[str, McpBinding] = {}
    used = 0
    for name, b in mcp.items():
        cost = estimate_tokens(json.dumps(b.schema, ensure_ascii=False) + b.description) + 20
        if used + cost <= cap_tokens:
            kept[name] = b
            used += cost
    return kept, len(mcp) - len(kept)


BUILTIN_HINTS: dict[str, dict[str, str]] = {
    "search_documents": {"empty": "Farklı anahtar kelimelerle ya da daha genel bir ifadeyle bir kez daha ara."},
    "list_documents": {"empty": "Asistanın erişebildiği hazır doküman yok; bunu kullanıcıya söyle."},
}
MCP_ARGS_MAX = 10


def _safe_name(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9ÇĞİÖŞÜçğıöşü._ -]", "_", name.rsplit("/", 1)[-1]).strip(" .") or "dosya"
    return base[:120]


def _step_args(step: str, args: dict, caller: CallerKey, sealed: bool = False) -> dict:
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
    return _public_args(args)


def _public_args(args: dict) -> dict:
    """Yanıttaki adım özeti: kısa, yalnızca bilinen alanlar."""
    keep = ("query", "document_id", "page_from", "page_to", "expression", "top_k", "dosya", "dil", "yol", "klasor")
    return {k: (v[:200] if isinstance(v, str) else v) for k, v in args.items() if k in keep}


def _step_out(s: Step) -> dict:
    """Alt asistanın adımı (ADR-047): yalnızca özet alanlar; zincirde (ADR-054) kendi alt adımlarıyla."""
    return {"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
            **({"pending": True} if s.pending else {}), **({"dry_run": True} if s.dry_run else {}),
            **({"count": s.count} if s.count is not None else {}), **({"empty": True} if s.empty else {}),
            **({"message": s.message} if s.message else {}),
            **({"steps": [_step_out(c) for c in s.children]} if s.children else {})}


def _completion(model: str, result: AgentResult) -> dict:
    return {
        "id": f"chatcmpl-hisar-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": result.answer},
                     "finish_reason": "stop"}],
        "usage": result.usage,
        "metadata": {
            "sources": [{"n": s.n, "document_id": str(s.document_id), "filename": s.filename,
                         "heading_path": list(s.heading_path), "page_from": s.page_from} for s in result.sources],
            "steps": [{"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
                       **({"pending": True} if s.pending else {}), **({"message": s.message} if s.message else {}),
                       **({"count": s.count} if s.count is not None else {}), **({"empty": True} if s.empty else {}),
                       **({"dry_run": True} if s.dry_run else {}), **({"output": s.output} if s.output else {}),
                       **({"steps": [_step_out(c) for c in s.children]} if s.children else {})}
                      for s in result.steps],
            **({"recorded": result.recorded} if result.recorded else {}),
            **({"files": [{"id": str(f.id), "name": f.name, "size": f.size, "content_type": f.content_type}
                          for f in result.files]} if result.files else {}),
            **({"sandbox": {"isolation": result.sandbox}} if result.sandbox else {}),
            **({"not_found": {"reason": result.not_found, "collections": list(result.searched_collections)}}
               if result.not_found else {}),
            "context": {"history_dropped": result.history_dropped, "estimated_tokens": result.context_tokens,
                        **({"harness": result.harness_version} if result.harness_version else {}),
                        **({"mcp_tools_dropped": result.mcp_tools_dropped} if result.mcp_tools_dropped else {})},
            **({"attachments": {"truncated": True}} if result.attachments_truncated else {}),
            **({"pending_action": {"id": str(a.id), "connection": a.connection, "tool": a.tool,
                                   "arguments": a.arguments, "expires_at": a.expires_at,
                                   **({"via": list(a.via)} if a.via else {})}}
               if (a := result.pending_action) else {}),
            **({"action": {"id": str(d.id), "status": d.status}} if (d := result.decision) else {}),
        },
    }


async def _as_sse(completion: dict) -> AsyncIterator[bytes]:
    base = {k: completion[k] for k in ("id", "created", "model")} | {"object": "chat.completion.chunk"}
    content = completion["choices"][0]["message"]["content"]
    for delta, finish in (({"role": "assistant", "content": content}, None), ({}, "stop")):
        chunk = base | {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        if finish:
            chunk |= {"usage": completion["usage"], "metadata": completion["metadata"]}
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode()
    yield b"data: [DONE]\n\n"


def _now() -> float:
    return time.monotonic()


def _wall(started: float) -> datetime:
    """Monoton başlangıç → duvar saati (koşu kaydı için)."""
    return datetime.now(UTC) - timedelta(seconds=time.monotonic() - started)


def _split_version(slug: str) -> tuple[str, int | str | None]:
    """`ad@v3` → ("ad", 3); `ad@test` → ("ad", "test") (test ortamı, ADR-047); sürümsüz → (ad, None). Bozuk ek:
    bulunamadı (yanlış sürüme sessizce düşmez)."""
    if "@" not in slug:
        return slug, None
    name, _, tag = slug.partition("@")
    if tag == "test":
        return name, "test"
    if not re.fullmatch(r"v[1-9][0-9]{0,5}", tag):
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    return name, int(tag[1:])


def _delegate_schema(delegates: dict[str, str]) -> dict:
    """`asistana_sor`: kurumun başka asistanına soru (ADR-047). Açıklama, yöneticinin "ne zaman" metinlerinden."""
    when = "; ".join(f"{slug}: {text}" for slug, text in delegates.items())
    return {"type": "function", "function": {
        "name": DELEGATE_TOOL,
        "description": ("Kurumun başka bir asistanına soru sorar ya da iş verir ve cevabını döndürür. Birden çok "
                        "asistana aynı anda sorabilirsin. Yazma gerektiren işlemi kullanıcının onayına sunar. "
                        f"Ne zaman: {when}")[:1000],
        "parameters": {"type": "object", "properties": {
            "asistan": {"type": "string", "enum": list(delegates), "description": "Asistanın kısa adı"},
            "soru": {"type": "string", "description": "Asistana sorulacak, kendi başına anlaşılır soru"}},
            "required": ["asistan", "soru"]}}}


def _delegate_output(sub: AgentResult) -> str:
    """Alt asistanın cevabı üst asistana: atıf numaraları yerine kaynak adları (numaralar üstte anlamsız)."""
    text = re.sub(r"\[(\d{1,3})\]", "", sub.answer).strip()[:DELEGATE_ANSWER_MAX] or "Sonuç boş."
    names = list(dict.fromkeys(" › ".join((s.filename, *s.heading_path)) for s in sub.sources))[:8]
    return text + ("\n\nAlt asistanın kaynakları: " + "; ".join(names) if names else "")


def _approver(caller: CallerKey, body: dict, channel: str) -> str | None:
    """Onay verecek özne (ADR-046). Portal: kullanıcının kendisi (anahtar metadata'sı). API: anahtarın izi — aynı
    anahtar karar verir. Gömme: müşterinin sunucusunun oturuma verdiği ziyaretçi kimliği (yalnızca portal-api'nin
    gömme anahtarından okunur; ziyaretçi değiştiremez)."""
    if caller.is_portal_chat:
        return caller.user
    if caller.is_embed:
        meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
        visitor = meta.get("hisar_embed_user")
        return f"embed:{visitor}"[:200] if isinstance(visitor, str) and visitor.strip() else None
    if channel == "api":
        return "api:" + hashlib.sha256(caller.key.encode()).hexdigest()[:24]
    return None


def _embed_write(caller: CallerKey, body: dict) -> bool:
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    return caller.is_embed and meta.get("hisar_embed_write") is True


def _embed_session(caller: CallerKey, body: dict) -> str | None:
    """Kimliksiz gömme oturumu: üretilen dosyanın sahibi oturumdur (yalnızca o oturum indirir)."""
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    sid = meta.get("hisar_embed_session")
    return f"embedsess:{sid}"[:200] if caller.is_embed and isinstance(sid, str) and sid else None


def _workspace(caller: CallerKey, body: dict) -> uuid.UUID | None:
    """metadata.hisar_workspace: portal sohbetinde konuşma kimliği (ADR-053). Yalnızca portal sohbet anahtarından."""
    if not caller.is_portal_chat:
        return None
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    try:
        return uuid.UUID(str(meta.get("hisar_workspace"))) if meta.get("hisar_workspace") else None
    except ValueError:
        return None


def _action(body: dict) -> tuple[uuid.UUID, bool] | None:
    """metadata.hisar_action = {id, decision: approve | reject}. Karar yalnızca işlemi öneren özneden kabul edilir
    (onay deposu denetler); yazma bu kanalda onaylıysa okunur."""
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    raw = meta.get("hisar_action")
    if not isinstance(raw, dict):
        return None
    if raw.get("decision") not in ("approve", "reject"):
        raise AppError("validation_error", 422, "Karar: approve ya da reject")
    try:
        return uuid.UUID(str(raw.get("id"))), raw["decision"] == "approve"
    except ValueError:
        raise AppError("validation_error", 422, "İşlem kimliği geçersiz") from None


def _channel(caller: CallerKey, body: dict) -> str:
    """Koşu kanalı (ADR-031). Değerlendirme koşusu portal anahtarıyla gelir ve kendini işaretler: sağlık
    ölçülerine girmez. İşareti başka anahtar koysa yalnızca kendi kurumunun ölçüsünü etkiler."""
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    if caller.is_portal_chat and meta.get("hisar_channel") == "eval":
        channel = "eval"
    elif caller.is_embed and meta.get("hisar_channel") == "preview":
        # Asistan önizlemesi (gövdeyi portal-api kurar, son kullanıcı değiştiremez); işaret yalnızca daraltır:
        # yazma kuru çalışır, sağlık ölçülerine girmez
        channel = "preview"
    else:
        channel = "portal" if caller.is_portal_chat else "embed" if caller.is_embed else "api"
    return channel if channel in CHANNELS else "api"


def _short(text: str) -> str:
    """Kullanıcıya gösterilecek kısa hata metni (tek satır, ≤ 300 karakter)."""
    return " ".join(text.split())[:300]


def _finish(exc: BaseException | None, result: AgentResult | None) -> str:
    """Koşunun nasıl bittiği (ADR-050): boş cevap ve tur sınırı hatadan ve olağan cevaptan ayrı görünür."""
    if exc is not None:
        return "empty" if isinstance(exc, AppError) and exc.code == "empty_answer" else "error"
    if result is None:
        return "error"
    if result.pending_action is not None:
        return "approval"
    if result.not_found:
        return "not_found"
    return "turn_limit" if result.turn_limited else "answered"
