"""Portalın asistan / model çağrıları (H20 adım 9): çağrının kurulması ve gönderilmesi, sohbetten ayrı.

- `ChatCalls`: doğrulanmış çağrı planı — erişim (koleksiyon, yayın durumu), taslak doğrulaması, koleksiyon grupları,
  kurum bağlamı (takım, kısa ad, dakikalık sınır). Portal sohbeti ve değerlendirme aynı kuralı kullanır.
- `CallSender`: planı kurumun kısa ömürlü çağrı anahtarıyla (platform `CallKeys`) harness'e (`Runs` üzerinden
  `AssistantGateway`) ya da düz modele gönderir; dakikalık sınır akış başlamadan; LiteLLM'de düşmüş anahtar bir kez
  yenilenir. Harcama kiracıya (ADR-009).
"""
from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field, replace
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.conversations.contract import (
    PORTAL_ASSISTANT,
    AssistantGateway,
    ChatAnswer,
    ChatEvent,
    ChatMessage,
    ModelGateway,
    ProjectInstructions,
    clean_messages,
    single_answer,
    whole_answer,
)
from modules.conversations.domain.feedback import SHARED_QUESTION_MAX
from modules.conversations.ports import ConversationsScope, ConversationsUnit
from modules.knowledge.contract import Collection, can_view, is_manager, require_active, search_groups
from modules.platform.contract import CallKeys, current_tenant
from modules.studio.contract import (
    DRAFT_SLUG,
    GENERAL_MODEL,
    Definition,
    can_use,
    clean_collection_ids,
    require_guard_off_allowed,
)


@dataclass(frozen=True)
class Call:
    """Doğrulanmış tek çağrı: tek seferlik ya da akışlı gönderilir."""
    actor: Principal
    team: str
    slug: str
    per_minute: int
    groups: tuple[str, ...]
    model: str
    messages: list[ChatMessage]
    metadata: dict[str, Any] = field(default_factory=dict[str, Any])
    system: str | None = None
    temperature: float | None = None
    stream: bool = True           # asistan başına `stream` (düz modelde hep açık); platform anahtarı ayrıca

    @property
    def is_agent(self) -> bool:
        return self.model.startswith("assistant:")


def _no_roles(_tenant_id: UUID) -> frozenset[str] | None:
    return None


class ChatCalls:
    def __init__(self, scope: ConversationsScope, known_skills: frozenset[str] | None = None,
                 model_name: Callable[[str], str] = str,
                 assistant_models: Callable[[UUID], frozenset[str]] | None = None) -> None:
        """`model_name`: rol (strong, medium, judge) → LiteLLM'deki model adı (models.toml, ANAYASA §7.5)."""
        self._scope, self._skills, self._model_name = scope, known_skills, model_name
        self._roles = assistant_models or _no_roles                 # kiracı → seçebileceği roller (H18)

    async def collection(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage]) -> Call:
        async with self._scope(actor.tenant_id) as uow:
            messages = await _cleaned(uow, messages)
            collection = await uow.collections.get(collection_id)
            if collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Koleksiyon bulunamadı")
            require_active(collection)                  # YT3 K12 b: arşivdeki koleksiyonla sohbet yok
            team, slug, per_minute = await _tenant_context(uow)
        return Call(actor, team, slug, per_minute, search_groups(actor, collection), PORTAL_ASSISTANT, messages,
                    {"collection_ids": [str(collection.id)]})

    async def assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                        draft: tuple[Definition, list[UUID]] | None, *, published_only: bool = True,
                        min_chars: int = 0) -> Call:
        async with self._scope(actor.tenant_id) as uow:
            messages = await _cleaned(uow, messages, min_chars)
            assistant = await uow.assistants.get(assistant_id)
            if assistant is None:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            if assistant.archived_at is not None:
                # AR: arşivdeki asistanın konuşması okunur (konuşma uçları), yeni ileti yok
                raise AppError("assistant_archived", 409, "Bu asistan arşivde")
            if not can_use(manager=is_manager(actor), groups=actor.groups, grants=assistant.grants):
                # AY K2: erişimi kalkan kullanıcı eski sohbetini okur (konuşma uçları) ama yeni ileti gönderemez
                raise AppError("assistant_access_removed", 403, "Bu asistana erişimin yok")
            # Yaşam döngüsü (ADR-043): kanallar yayın sürümünü çalıştırır; hiç yayınlanmamış asistanla sohbet yok
            # (değerlendirme ve formdaki deneme taslakla çalışır)
            if draft is None and published_only and assistant.published_version is None:
                raise AppError("assistant_not_published", 409, "Asistan henüz yayınlanmadı; önce yayınla")
            collection_ids = assistant.collection_ids
            definition = None
            if draft is not None:
                actor.require(Perm.CHAT_DRAFT)
                require_guard_off_allowed(actor, draft[0])      # "Koruma kapalı" taslak: asistan izni (KYR)
                definition = await self._validated(uow, actor, draft[0])
                collection_ids = clean_collection_ids(draft[1])
            collections = [c for c in [await uow.collections.get(cid) for cid in collection_ids] if c]
            team, slug, per_minute = await _tenant_context(uow)
        groups = _assistant_groups(actor, collections)
        if definition is None:
            # Asistan belleği önerisi yalnızca düzenleyebilene (AM5): agent-service kurum belirtecinden okur (SG F2)
            return Call(actor, team, slug, per_minute, groups, f"assistant:{assistant.slug}", messages, {},
                        stream=assistant.definition.stream)
        # `assistant`: asistana özel araç kuralı denemede de uygulansın diye (KGD); ad yukarıda okunan kayıttan
        metadata = {"draft": {"definition": definition.to_dict(), "collection_ids": [str(c.id) for c in collections],
                              "assistant": assistant.slug}}
        return Call(actor, team, slug, per_minute, groups, f"assistant:{DRAFT_SLUG}", messages, metadata,
                    stream=definition.stream)

    async def evaluation(self, actor: Principal, assistant_id: UUID, question: str,
                         draft: tuple[Definition, list[UUID]] | None = None, version: int | None = None,
                         eval_data: dict[str, Any] | None = None, *, record: bool = False) -> Call:
        """Değerlendirme koşusu (ADR-047): asistan sağlığına girmez; `version` o yayın sürümü, `eval_data` kayıtlı
        bağlı sistem yanıtları (dış sisteme gidilmez), `record` kayıt kipi (okumalar canlı, yanıtlar döner).
        Soru sınırı kurum sınırıyla eval sorusunun şema tavanının büyüğü: kayıtlı vaka kurum ayarıyla düşmez (GSA)."""
        call = await self.assistant(actor, assistant_id, [ChatMessage("user", question)], draft, published_only=False,
                                    min_chars=SHARED_QUESTION_MAX)
        call.metadata["hisar_channel"] = "eval"
        if record:
            call.metadata["hisar_record"] = True
        else:
            call.metadata["hisar_eval"] = eval_data or {"mocks": [], "tools": []}
        if version is not None and draft is None:
            call = replace(call, model=f"{call.model}@v{version}")
        return call

    async def preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                      messages: list[ChatMessage]) -> Call:
        actor.require(Perm.CHAT_DRAFT)
        require_guard_off_allowed(actor, definition)            # "Koruma kapalı" taslak: asistan izni (KYR)
        async with self._scope(actor.tenant_id) as uow:
            messages = await _cleaned(uow, messages)
            definition = await self._validated(uow, actor, definition)
            collections = [c for c in [await uow.collections.get(cid)
                                       for cid in clean_collection_ids(collection_ids)] if c]
            team, slug, per_minute = await _tenant_context(uow)
        metadata = {"draft": {"definition": definition.to_dict(), "collection_ids": [str(c.id) for c in collections]}}
        return Call(actor, team, slug, per_minute, _assistant_groups(actor, collections),
                    f"assistant:{DRAFT_SLUG}", messages, metadata, stream=definition.stream)

    async def general(self, actor: Principal, messages: list[ChatMessage]) -> Call:
        """Genel sohbet (ADR-037, GY): belge araması açıksa gruplar genel sohbete bağlı koleksiyonlarla asistandaki
        kuralla (`_assistant_groups`); kapalıysa boş — anahtar hiçbir koleksiyonu göremez."""
        async with self._scope(actor.tenant_id) as uow:
            messages = await _cleaned(uow, messages)
            settings = await uow.general_assistant.get()
            if not settings.enabled:
                raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
            groups: tuple[str, ...] = ()
            if settings.documents:
                linked = [await uow.collections.get(cid) for cid in await uow.general_assistant.collection_ids()]
                groups = _assistant_groups(actor, [c for c in linked if c])
            team, slug, per_minute = await _tenant_context(uow)
        return Call(actor, team, slug, per_minute, groups, GENERAL_MODEL, messages)

    async def plain(self, actor: Principal, role: str, system: str, prompt: str, temperature: float) -> Call:
        """Platformun kendi işi (yargıç, soru önerisi): takma ad, doküman ve araç yok, gruplar boş."""
        async with self._scope(actor.tenant_id) as uow:
            team, slug, per_minute = await _tenant_context(uow)
        return Call(actor, team, slug, per_minute, (), self._model_name(role), [ChatMessage("user", prompt)], {},
                    system=system, temperature=temperature, stream=False)

    async def _validated(self, uow: ConversationsUnit, actor: Principal, definition: Definition) -> Definition:
        limits = await uow.effective_limits()
        return definition.validated(limits[Limit.TOOLS_PER_ASSISTANT], await self._known_skills(uow),
                                    await uow.mcp.approved_slugs(), limits[Limit.MCP_PER_ASSISTANT],
                                    self._roles(actor.tenant_id), max_prompt=limits[Limit.ASSISTANT_PROMPT_MAX_CHARS],
                                    max_skills=limits[Limit.SKILLS_PER_ASSISTANT])

    async def _known_skills(self, uow: ConversationsUnit) -> frozenset[str] | None:
        """Taslakta seçilebilen skill'ler: platform + kurumun yayınlanmış skill'leri (ADR-045)."""
        if self._skills is None:
            return None
        return self._skills | frozenset(await uow.skills.published())


class CallSender:
    def __init__(self, call_keys: CallKeys, assistants: AssistantGateway, models: ModelGateway,
                 *, streaming: bool = True) -> None:
        """`assistants`: asistan koşusu (harness `Runs`); `models`: düz model. `streaming`: platform anahtarı."""
        self._keys, self._assistants, self._models, self._streaming = call_keys, assistants, models, streaming

    async def send(self, call: Call) -> ChatAnswer:
        await self._keys.admit(call.actor.tenant_id, call.per_minute)
        started = time.monotonic()
        try:
            answer = await self._ask(await self._key(call), call)
        except AppError as exc:
            if exc.code != "invalid_api_key":
                raise
            # Anahtar LiteLLM'de düşmüş (silinmiş/süresi dolmuş): bir kez yenisiyle dene
            await self._keys.renew(call.actor.tenant_id, call.actor.subject, call.groups,
                                   manager=is_manager(call.actor))
            answer = await self._ask(await self._key(call), call)
        return replace(answer, duration_ms=round((time.monotonic() - started) * 1000))

    async def open(self, call: Call) -> AsyncIterator[ChatEvent]:
        """Akış platformda kapalıysa tek seferlik cevap tek parça olarak gelir. Asistanda kapalıysa çağrı yine akışlıdır
        (CAK: sıra yazısı ve canlı bağlantı), cevap sonda tek parça — arayüz aynı."""
        if not self._streaming or not (call.stream or call.is_agent):
            return single_answer(await self.send(call))
        await self._keys.admit(call.actor.tenant_id, call.per_minute)
        events = self._relay(call, await self._key(call))
        return events if call.stream else whole_answer(events)

    async def _relay(self, call: Call, key: str) -> AsyncIterator[ChatEvent]:
        started, emitted = time.monotonic(), False
        try:
            async for event in self._stream(key, call):
                emitted = True
                yield _timed(event, started)
            return
        except AppError as exc:
            if exc.code != "invalid_api_key" or emitted:
                raise
        await self._keys.renew(call.actor.tenant_id, call.actor.subject, call.groups, manager=is_manager(call.actor))
        async for event in self._stream(await self._key(call), call):
            yield _timed(event, started)

    async def _ask(self, key: str, call: Call) -> ChatAnswer:
        if call.is_agent:
            return await self._assistants.ask(key, call.model, call.messages, call.metadata)
        return await self._models.ask(key, call.model, call.messages, call.system, call.temperature)

    def _stream(self, key: str, call: Call) -> AsyncIterator[ChatEvent]:
        if call.is_agent:
            return self._assistants.stream(key, call.model, call.messages, call.metadata)
        return self._models.stream(key, call.model, call.messages, call.system, call.temperature)

    async def _key(self, call: Call) -> str:
        """(kullanıcı, gruplar) başına kısa ömürlü anahtar; gruplar anahtar metadata'sında."""
        return await self._keys.key(call.actor.tenant_id, call.team, call.slug, call.actor.subject, call.groups,
                                    manager=is_manager(call.actor))


def with_extras(call: Call, attachments: list[dict[str, Any]] | None = None, action: dict[str, Any] | None = None,
                workspace: UUID | None = None, summary: str | None = None,
                project_instructions: ProjectInstructions | None = None) -> Call:
    """Yalnızca portal sohbet anahtarından okunan ekler: dosya metni (ADR-038), onay kararı (ADR-040), kalıcı
    çalışma alanı = konuşma kimliği (ADR-053), konuşmanın saklı özeti (AM2; "" → kip açık, henüz özet yok),
    kişisel projenin talimatı (KPA; yoksa anahtar yok, proje adı ve kimliği gönderilmez). `shared` (PPY) false iken de
    açıkça gider: harness olmayan alanı paylaşılmamış sayar."""
    if project_instructions is not None:
        call.metadata["hisar_project"] = {"instructions": project_instructions.text,
                                          "shared": project_instructions.shared}
    if summary is not None:
        call.metadata["hisar_summary"] = {"text": summary}
    if attachments:
        call.metadata["attachments"] = attachments
    if action:
        call.metadata["hisar_action"] = action
    if workspace is not None:
        call.metadata["hisar_workspace"] = str(workspace)
    return call


def _timed(event: ChatEvent, started: float) -> ChatEvent:
    if isinstance(event, ChatAnswer):
        return replace(event, duration_ms=round((time.monotonic() - started) * 1000))
    return event


async def _cleaned(uow: ConversationsUnit, messages: list[ChatMessage], min_chars: int = 0) -> list[ChatMessage]:
    """Durumsuz portal kanalı (koleksiyon, asistan, önizleme / Dene, genel): her ileti kurumun ileti sınırıyla (GSA);
    `min_chars` sınırın tabanı (değerlendirme: eval sorusunun şema tavanı)."""
    return clean_messages(messages, max(min_chars, (await uow.effective_limits())[Limit.CHAT_MESSAGE_MAX_CHARS]))


async def _tenant_context(uow: ConversationsUnit) -> tuple[str, str, int]:
    team = await uow.tenants.litellm_team()
    if team is None:
        raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")
    return team, (await current_tenant(uow.tenants)).slug, (await uow.effective_limits())[Limit.AGENT_CALLS_PER_MINUTE]


def _assistant_groups(actor: Principal, collections: list[Collection]) -> tuple[str, ...]:
    """Koleksiyon kuralıyla aynı (`search_groups`): modül izni olan bağlı koleksiyonların tamamını görür; diğerleri
    kendi gruplarıyla."""
    return tuple(dict.fromkeys((*actor.groups, *(g for c in collections for g in search_groups(actor, c)))))
