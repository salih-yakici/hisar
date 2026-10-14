from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field, replace
from uuid import UUID

from hisar_core.assistants import DRAFT_SLUG, Definition
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from portal_api.domain.assistant import clean_collection_ids
from portal_api.domain.chat import (
    PORTAL_ASSISTANT,
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatMessage,
    ModelSettings,
    clean_messages,
)
from portal_api.domain.collection import Collection, can_view, is_manager, search_groups
from portal_api.domain.general_assistant import GENERAL_MODEL
from portal_api.ports import (
    ApiKeyGateway,
    AssistantGateway,
    ChatKeyStore,
    ModelGateway,
    RateLimiter,
    TenantScope,
)

log = logging.getLogger("hisar.chat")

JUDGE_MODEL = "judge"             # değerlendirme yargıcının rolü (kural 3)
CHAT_KEY_TTL_S = 3600            # LiteLLM anahtarının ömrü
CHAT_KEY_CACHE_S = 3300          # Redis'te bundan önce düşer: süresi dolmak üzere anahtar kullanılmaz


@dataclass(frozen=True)
class _Call:
    """Doğrulanmış tek sohbet çağrısı: tek seferlik ya da akışlı gönderilir."""
    actor: Principal
    team: str
    slug: str
    per_minute: int
    groups: tuple[str, ...]
    model: str
    messages: list[ChatMessage]
    metadata: dict = field(default_factory=dict)
    system: str | None = None
    temperature: float | None = None
    stream: bool = True           # asistan başına `stream` (düz modelde hep açık); platform anahtarı ayrıca

    @property
    def is_agent(self) -> bool:
        return self.model.startswith("assistant:")


class ChatService:
    """Portal sohbeti (docs/03): koleksiyonda "Asistana sor", asistan denemesi, playground.
    Harcama kiracıya (ADR-009): kiracı takımında kısa ömürlü portal sohbet anahtarı.
    Her yöntemin `stream_*` eşi cevabı yazıldıkça iletir; doğrulama ve sınırlar akış başlamadan uygulanır."""

    def __init__(self, scope: TenantScope, keys: ApiKeyGateway, assistants: AssistantGateway, models: ModelGateway,
                 key_store: ChatKeyStore, limiter: RateLimiter, known_skills: frozenset[str] | None = None,
                 streaming: bool = True, model_name: Callable[[str], str] = str,
                 assistant_models: Callable[[UUID], frozenset[str]] | None = None) -> None:
        """`assistants`: asistan koşusu; `models`: düz model (playground, yargıç). `model_name`: rol (strong,
        medium, judge) → LiteLLM'deki model adı (models.toml, ANAYASA §7.5)."""
        self._scope, self._keys, self._assistants, self._models = scope, keys, assistants, models
        self._model_name = model_name
        self._roles = assistant_models or (lambda tenant_id: None)   # kiracı → seçebileceği roller (H18)
        self._store, self._limiter = key_store, limiter
        self._skills = known_skills
        self._streaming = streaming          # platform anahtarı (CHAT_STREAMING)

    # --- tek seferlik ---------------------------------------------------------------------------------
    async def ask(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage],
                  attachments: list[dict] | None = None) -> ChatAnswer:
        """Koleksiyonda yerleşik doküman asistanı (1.5). `attachments`: sohbete eklenen dosyaların metni (ADR-038)."""
        return await self._send(_attach(await self._collection_call(actor, collection_id, messages), attachments))

    async def ask_assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                            draft: tuple[Definition, list[UUID]] | None = None, evaluation: bool = False,
                            attachments: list[dict] | None = None, action: dict | None = None,
                            version: int | None = None, eval_data: dict | None = None,
                            record: bool = False, workspace: UUID | None = None) -> ChatAnswer:
        """Kiracının asistanıyla sohbet (1.6). `draft`: kaydedilmemiş form değerleriyle deneme — yalnızca
        owner/admin; agent-service taslağı yalnızca portal sohbet anahtarından kabul eder. `evaluation`:
        değerlendirme koşusu — asistan sağlığı ölçülerine girmez (ADR-031). Değerlendirmede (ADR-047) `version`
        o yayın sürümünü çalıştırır (test / üretim hedefi), `eval_data` kayıtlı bağlı sistem yanıtları (koşu dış
        sisteme gitmez), `record` kayıt kipi (okumalar canlı, yanıtlar döner — senaryoya eklemek için)."""
        call = _act(_attach(await self._assistant_call(actor, assistant_id, messages, draft,
                                                       published_only=not evaluation), attachments), action)
        _workspace(call, workspace)
        if evaluation:
            call.metadata["hisar_channel"] = "eval"
            if version is not None and draft is None:
                call.model = f"{call.model}@v{version}"
            if record:
                call.metadata["hisar_record"] = True
            else:
                call.metadata["hisar_eval"] = eval_data or {"mocks": [], "tools": []}
        return await self._send(call)

    async def ask_preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                          messages: list[ChatMessage]) -> ChatAnswer:
        """Henüz kaydedilmemiş asistan (adım adım formun "Dene" adımı): yalnızca owner/admin."""
        return await self._send(await self._preview_call(actor, definition, collection_ids, messages))

    async def ask_general(self, actor: Principal, messages: list[ChatMessage],
                          attachments: list[dict] | None = None) -> ChatAnswer:
        """Genel asistan (ADR-037): dokümansız yerleşik asistan; kurum kapattıysa 403. Gruplar boş — anahtar
        hiçbir koleksiyonu göremez."""
        return await self._send(_attach(await self._general_call(actor, messages), attachments))

    async def ask_model(self, actor: Principal, settings: ModelSettings, messages: list[ChatMessage]) -> ChatAnswer:
        """Playground'da düz model (1.10.5): doküman ve araç yok, gruplar boş — anahtar hiçbir koleksiyonu
        göremez. Herkes kullanabilir (asistan sohbeti gibi); harcama ve dakikalık sınır aynı."""
        return await self._send(await self._model_call(actor, settings, messages))

    async def judge(self, actor: Principal, system: str, prompt: str) -> str:
        """Değerlendirme yargıcı (ADR-024): `judge` takma adı, sıcaklık 0, doküman yok; harcama kiracıya."""
        return await self.complete(actor, JUDGE_MODEL, system, prompt, 0.0)

    async def complete(self, actor: Principal, model: str, system: str, prompt: str, temperature: float) -> str:
        """Platformun kendi işi için tek seferlik model çağrısı (yargıç, soru önerisi): takma ad (ANAYASA §7.5),
        doküman ve araç yok, gruplar boş; harcama ve dakikalık sınır kiracının portal anahtarında."""
        async with self._scope(actor.tenant_id) as uow:
            team, slug, per_minute = await _tenant_context(uow)
        call = _Call(actor, team, slug, per_minute, (), self._model_name(model), [ChatMessage("user", prompt)], {},
                     system=system, temperature=temperature, stream=False)
        return (await self._send(call)).answer

    # --- akışlı (doğrulama ve dakikalık sınır burada, akış başlamadan) -----------------------------------
    async def stream(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage],
                     attachments: list[dict] | None = None) -> AsyncIterator[ChatEvent]:
        return await self._open(_attach(await self._collection_call(actor, collection_id, messages), attachments))

    async def stream_assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                               draft: tuple[Definition, list[UUID]] | None = None,
                               attachments: list[dict] | None = None,
                               action: dict | None = None,
                               workspace: UUID | None = None) -> AsyncIterator[ChatEvent]:
        return await self._open(_workspace(_act(_attach(await self._assistant_call(actor, assistant_id, messages,
                                                                                   draft), attachments), action),
                                           workspace))

    async def stream_preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                             messages: list[ChatMessage]) -> AsyncIterator[ChatEvent]:
        return await self._open(await self._preview_call(actor, definition, collection_ids, messages))

    async def stream_general(self, actor: Principal, messages: list[ChatMessage],
                             attachments: list[dict] | None = None) -> AsyncIterator[ChatEvent]:
        return await self._open(_attach(await self._general_call(actor, messages), attachments))

    async def stream_model(self, actor: Principal, settings: ModelSettings,
                           messages: list[ChatMessage]) -> AsyncIterator[ChatEvent]:
        return await self._open(await self._model_call(actor, settings, messages))

    # --- çağrı planları -------------------------------------------------------------------------------
    async def _collection_call(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage]) -> _Call:
        messages = clean_messages(messages)
        async with self._scope(actor.tenant_id) as uow:
            collection = await uow.collections.get(collection_id)
            if collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Koleksiyon bulunamadı")
            team, slug, per_minute = await _tenant_context(uow)
        return _Call(actor, team, slug, per_minute, search_groups(actor, collection), PORTAL_ASSISTANT, messages,
                     {"collection_ids": [str(collection.id)]})

    async def _assistant_call(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                              draft: tuple[Definition, list[UUID]] | None, published_only: bool = True) -> _Call:
        messages = clean_messages(messages)
        async with self._scope(actor.tenant_id) as uow:
            assistant = await uow.assistants.get(assistant_id)
            if assistant is None:
                raise AppError("not_found", 404, "Asistan bulunamadı")
            # Yaşam döngüsü (ADR-043): kanallar yayın sürümünü çalıştırır; hiç yayınlanmamış asistanla sohbet yok
            # (değerlendirme ve formdaki deneme taslakla çalışır)
            if draft is None and published_only and assistant.published_version is None:
                raise AppError("assistant_not_published", 409, "Asistan henüz yayınlanmadı; önce yayınla")
            collection_ids = assistant.collection_ids
            definition = None
            if draft is not None:
                actor.require_role(Role.OWNER, Role.ADMIN)
                definition = draft[0].validated((await uow.effective_limits())[Limit.TOOLS_PER_ASSISTANT],
                                                await self._known_skills(uow), await _approved_mcp(uow),
                                                (await uow.effective_limits())[Limit.MCP_PER_ASSISTANT],
                                                self._roles(actor.tenant_id))
                collection_ids = clean_collection_ids(draft[1])
            collections = [c for c in [await uow.collections.get(cid) for cid in collection_ids] if c]
            team, slug, per_minute = await _tenant_context(uow)
        groups = _assistant_groups(actor, collections)
        if definition is None:
            return _Call(actor, team, slug, per_minute, groups, f"assistant:{assistant.slug}", messages,
                         stream=assistant.definition.stream)
        metadata = {"draft": {"definition": definition.to_dict(), "collection_ids": [str(c.id) for c in collections]}}
        return _Call(actor, team, slug, per_minute, groups, f"assistant:{DRAFT_SLUG}", messages, metadata,
                     stream=definition.stream)

    async def _known_skills(self, uow) -> frozenset[str] | None:
        """Taslakta seçilebilen skill'ler: platform + kurumun yayınlanmış skill'leri (ADR-045)."""
        if self._skills is None:
            return None
        return self._skills | frozenset(await uow.skills.published())

    async def _preview_call(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                            messages: list[ChatMessage]) -> _Call:
        actor.require_role(Role.OWNER, Role.ADMIN)
        messages = clean_messages(messages)
        async with self._scope(actor.tenant_id) as uow:
            definition = definition.validated((await uow.effective_limits())[Limit.TOOLS_PER_ASSISTANT],
                                              await self._known_skills(uow), await _approved_mcp(uow),
                                                (await uow.effective_limits())[Limit.MCP_PER_ASSISTANT],
                                                self._roles(actor.tenant_id))
            ids = clean_collection_ids(collection_ids)
            collections = [c for c in [await uow.collections.get(cid) for cid in ids] if c]
            team, slug, per_minute = await _tenant_context(uow)
        metadata = {"draft": {"definition": definition.to_dict(), "collection_ids": [str(c.id) for c in collections]}}
        return _Call(actor, team, slug, per_minute, _assistant_groups(actor, collections),
                     f"assistant:{DRAFT_SLUG}", messages, metadata, stream=definition.stream)

    async def _general_call(self, actor: Principal, messages: list[ChatMessage]) -> _Call:
        messages = clean_messages(messages)
        async with self._scope(actor.tenant_id) as uow:
            if not (await uow.general_assistant.get()).enabled:
                raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
            team, slug, per_minute = await _tenant_context(uow)
        return _Call(actor, team, slug, per_minute, (), GENERAL_MODEL, messages)

    async def _model_call(self, actor: Principal, settings: ModelSettings, messages: list[ChatMessage]) -> _Call:
        settings = settings.validated(self._roles(actor.tenant_id))
        messages = clean_messages(messages)
        async with self._scope(actor.tenant_id) as uow:
            team, slug, per_minute = await _tenant_context(uow)
        return _Call(actor, team, slug, per_minute, (), self._model_name(settings.model), messages, {},
                     system=settings.system_prompt, temperature=settings.temperature)

    # --- gönderim -------------------------------------------------------------------------------------
    async def _send(self, call: _Call) -> ChatAnswer:
        await self._admit(call)
        started = time.monotonic()
        key = await self._key(call)
        try:
            answer = await self._ask(key, call)
        except AppError as exc:
            if exc.code != "invalid_api_key":
                raise
            # Anahtar LiteLLM'de düşmüş (silinmiş/süresi dolmuş): bir kez yenisiyle dene
            await self._store.drop(call.actor.tenant_id, call.actor.subject, call.groups)
            answer = await self._ask(await self._key(call), call)
        return replace(answer, duration_ms=round((time.monotonic() - started) * 1000))

    async def _open(self, call: _Call) -> AsyncIterator[ChatEvent]:
        """Akış kapalıysa (platform ya da asistan) tek seferlik cevap tek parça olarak gelir — arayüz aynı."""
        if not (self._streaming and call.stream):
            answer = await self._send(call)
            return _single(answer)
        await self._admit(call)
        return self._relay(call, await self._key(call))

    async def _relay(self, call: _Call, key: str) -> AsyncIterator[ChatEvent]:
        started, emitted = time.monotonic(), False
        try:
            async for event in self._stream(key, call):
                emitted = True
                yield _timed(event, started)
            return
        except AppError as exc:
            if exc.code != "invalid_api_key" or emitted:
                raise
        await self._store.drop(call.actor.tenant_id, call.actor.subject, call.groups)
        async for event in self._stream(await self._key(call), call):
            yield _timed(event, started)

    async def _ask(self, key: str, call: _Call) -> ChatAnswer:
        if call.is_agent:
            return await self._assistants.ask(key, call.model, call.messages, call.metadata)
        return await self._models.ask(key, call.model, call.messages, call.system, call.temperature)

    def _stream(self, key: str, call: _Call) -> AsyncIterator[ChatEvent]:
        if call.is_agent:
            return self._assistants.stream(key, call.model, call.messages, call.metadata)
        return self._models.stream(key, call.model, call.messages, call.system, call.temperature)

    async def _admit(self, call: _Call) -> None:
        if not await self._limiter.hit(f"agent:{call.actor.tenant_id}", call.per_minute, 60):
            raise AppError("rate_limited", 429, "Dakikalık asistan sınırı doldu")

    async def _key(self, call: _Call) -> str:
        """(kullanıcı, gruplar) başına kısa ömürlü anahtar; gruplar anahtar metadata'sında."""
        actor = call.actor
        cached = await self._store.get(actor.tenant_id, actor.subject, call.groups)
        if cached:
            return cached
        key_id, secret = await self._keys.create_chat_key(call.team, actor.tenant_id, call.slug, call.groups,
                                                          CHAT_KEY_TTL_S, user=actor.subject)
        previous = await self._store.put(actor.tenant_id, actor.subject, call.groups, key_id, secret, CHAT_KEY_CACHE_S)
        if previous and previous != key_id:
            try:
                await self._keys.delete_key(previous)      # süresi dolmuş anahtarlar LiteLLM'de birikmesin
            except AppError:
                log.warning("chat_key.cleanup_deferred")
        return secret


async def _single(answer: ChatAnswer) -> AsyncIterator[ChatEvent]:
    if answer.answer:
        yield ChatDelta(answer.answer)
    yield answer


def _timed(event: ChatEvent, started: float) -> ChatEvent:
    if isinstance(event, ChatAnswer):
        return replace(event, duration_ms=round((time.monotonic() - started) * 1000))
    return event


def _attach(call: _Call, attachments: list[dict] | None) -> _Call:
    """Ekli dosyaların metni (ADR-038) agent-service'e metadata ile; yalnızca portal sohbet anahtarıyla kabul edilir."""
    if attachments:
        call.metadata["attachments"] = attachments
    return call


async def _tenant_context(uow) -> tuple[str, str, int]:
    tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
    if team is None:
        raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")
    return team, tenant.slug, (await uow.effective_limits())[Limit.AGENT_CALLS_PER_MINUTE]


def _assistant_groups(actor: Principal, collections: list[Collection]) -> tuple[str, ...]:
    """Koleksiyon kuralıyla aynı: yönetici bağlı koleksiyonların tamamını görür; üye kendi gruplarıyla."""
    if not is_manager(actor):
        return actor.groups
    extra = (g for c in collections for g in c.allowed_groups)
    return tuple(dict.fromkeys((*actor.groups, *extra)))


async def _approved_mcp(uow) -> frozenset[str]:
    """Asistana yalnızca onaylı MCP bağlantıları verilebilir (ADR-021)."""
    return frozenset(c.slug for c in await uow.mcp.list() if c.status == "approved")


def _workspace(call: _Call, workspace: UUID | None) -> _Call:
    """Konuşmanın kalıcı sandbox çalışma alanı (ADR-053): konuşma kimliği; yalnızca portal sohbet anahtarından."""
    if workspace is not None:
        call.metadata["hisar_workspace"] = str(workspace)
    return call


def _act(call: _Call, action: dict | None) -> _Call:
    """Onay kartındaki karar (ADR-040) agent-service'e; yalnızca portal sohbet anahtarından okunur."""
    if action:
        call.metadata["hisar_action"] = action
    return call
