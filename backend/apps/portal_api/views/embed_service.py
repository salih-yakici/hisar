from __future__ import annotations

import base64
import logging
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from apps.portal_api.views.embed import EmbedSession, clean_groups, clean_ttl, clean_visitor, new_token, token_digest
from apps.portal_api.views.ports import EmbedSessionStore
from apps.shared.views.ports import ViewScope
from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.ratelimit import PER_MINUTE, RateBucket
from hisar_core.resource_access import Level
from modules.conversations.contract import (
    AssistantGateway,
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatMessage,
    clean_messages,
)
from modules.platform.contract import (
    AGENT_CALLS_BUCKET,
    CALL_KEY_CACHE_S,
    CALL_KEY_TTL_S,
    INTERNAL_PURPOSES,
    Tenant,
    TenantStatus,
)
from modules.platform.ports import ApiKeyGateway, ChatKeyStore, RateLimiter
from modules.sandbox.contract import SandboxFiles
from modules.studio.contract import clean_environment, clean_origin, default_preset, require_level

log = logging.getLogger("hisar.embed")

SESSION_BUCKET = RateBucket("embed-session", PER_MINUTE, "embed_sessions_per_minute")     # kurum başına (ayar)
MESSAGE_BUCKET = RateBucket("embed", PER_MINUTE, "embed_messages_per_minute")            # oturum başına (ayar)
PREVIEW_TTL_S = 600                  # portal önizlemesi 10 dakika
_INVALID_SESSION = ("embed_session_invalid", 401, "Oturumun süresi doldu; sayfayı yenile")


class EmbedService:
    """Asistanı müşteri uygulamasına gömme (docs/03 › Gömme, ADR-020).

    Ayar studio'da (`AssistantAppearance`, M4). Oturum: müşteri arka ucu API anahtarıyla
    açar; tarayıcı yalnızca opak belirteci görür. Sohbet: belirteç → oturum → kiracı takımında kısa ömürlü
    gömme anahtarı (harcama kiracıya, ADR-009); anahtar tarayıcıya hiç inmez.
    """

    def __init__(self, scope: ViewScope, keys: ApiKeyGateway, assistants: AssistantGateway,
                 key_store: ChatKeyStore, sessions: EmbedSessionStore, limiter: RateLimiter, *,
                 max_ttl_s: int, messages_per_minute: int, sessions_per_minute: int, public_url: str,
                 streaming: bool = True, render_avatar: Callable[[str], str] | None = None,
                 files: SandboxFiles | None = None) -> None:
        """`render_avatar`: hazır avatar adı → SVG (ADR-039; pencere ön yüzün çizicisini taşımaz)."""
        self._render_avatar = render_avatar
        self._files = files                  # pencerede üretilen dosyayı indirme (ADR-046)
        self._scope, self._keys, self._assistants = scope, keys, assistants
        self.public_url, self.max_ttl_s = public_url.rstrip("/"), max_ttl_s
        self._streaming = streaming          # platform anahtarı (CHAT_STREAMING)
        self._store, self._sessions, self._limiter = key_store, sessions, limiter
        self._max_ttl, self._per_minute, self._sessions_per_minute = max_ttl_s, messages_per_minute, sessions_per_minute

    async def create_session(self, secret: str, assistant_slug: str, groups: list[str] | None,
                             ttl_s: int | None, user_id: str | None = None,
                             user_name: str | None = None, environment: str | None = None
                             ) -> tuple[str, EmbedSession]:
        """Müşteri arka ucu: `Authorization: Bearer <API anahtarı>`. Portalın kendi anahtarları (sohbet,
        gömme, indeksleme) oturum açamaz; anahtarın takımı kiracının takımı olmalı (Z9)."""
        ttl = clean_ttl(ttl_s, self._max_ttl)
        group_set, restricted = clean_groups(groups)
        visitor, visitor_name = clean_visitor(user_id, user_name)
        requested_env = clean_environment(environment)
        verified = await self._keys.verify_secret(secret) if secret else None
        if verified is None or verified.blocked or verified.purpose in INTERNAL_PURPOSES or not verified.tenant_id:
            raise AppError.shared(Shared.INVALID_API_KEY)
        try:
            tenant_id = UUID(verified.tenant_id)
        except ValueError:
            raise AppError.shared(Shared.INVALID_API_KEY) from None
        if not await self._limiter.hit(SESSION_BUCKET.key(tenant_id), self._sessions_per_minute,
                                       SESSION_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Dakikalık oturum sınırı doldu")
        async with self._scope(tenant_id) as uow:
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
            if team is None or team != verified.team_id:
                raise AppError.shared(Shared.INVALID_API_KEY)
            _require_active(tenant)
            assistant = next((a for a in await uow.assistants.list() if a.slug == assistant_slug), None)
            if assistant is None:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            settings = await uow.embeds.get(assistant.id)
        if not settings.enabled:
            raise AppError("embed_disabled", 403, "Bu asistan için gömme kapalı; portalda açılmalı")
        env = requested_env or settings.environment            # ADR-047: oturum ortam seçebilir (test sitesi)
        if env == "test" and assistant.test_version is None:
            raise AppError("environment_empty", 409, "Test ortamında sürüm yok")
        token = new_token()
        session = EmbedSession(tenant_id, assistant.id, assistant.slug, assistant.name, group_set, restricted,
                               settings.origins, datetime.now(UTC) + timedelta(seconds=ttl), user_id=visitor,
                               user_name=visitor_name, environment=env)
        await self._sessions.put(token_digest(token) or "", session, ttl)
        return token, session

    async def create_preview(self, actor: Principal, assistant_id: UUID, portal_origin: str
                             ) -> tuple[str, EmbedSession]:
        """Portalda pencere önizlemesi (owner/admin): müşterinin göreceği pencerenin aynısı, kısa ömürlü.
        Yalnızca portalın kendi adresinde çerçevelenir; gömme kapalıyken de açılır (açmadan önce görülsün).
        Gruplar müşterinin varsayılanı gibi verilmez (yalnızca grupsuz koleksiyonlar); harcama kiracıya.
        Asistanda `düzenler` kademesi ya da `studio.assistants.manage` (YT3; kullanamayana 404)."""
        origin = clean_origin(portal_origin)
        if not await self._limiter.hit(SESSION_BUCKET.key(actor.tenant_id), self._sessions_per_minute,
                                       SESSION_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Dakikalık oturum sınırı doldu")
        async with self._scope(actor.tenant_id) as uow:
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
        ttl = min(PREVIEW_TTL_S, self._max_ttl)
        token = new_token()
        session = EmbedSession(actor.tenant_id, assistant.id, assistant.slug, assistant.name, (), False, (origin,),
                               datetime.now(UTC) + timedelta(seconds=ttl), preview=True)
        await self._sessions.put(token_digest(token) or "", session, ttl)
        return token, session

    async def session(self, token: str) -> EmbedSession:
        digest = token_digest(token)
        session = await self._sessions.get(digest) if digest else None
        if session is None or session.expires_at <= datetime.now(UTC):
            raise AppError(*_INVALID_SESSION)
        return session

    async def avatar(self, session: EmbedSession) -> str | None:
        """Pencere başlığındaki avatar (ADR-039): data URL — yüklenmiş WebP ya da hazır avatarın SVG'si."""
        async with self._scope(session.tenant_id) as uow:
            assistant = await uow.assistants.get(session.assistant_id)
            if assistant is None:
                return None
            if (assistant.avatar or "").startswith("upload:"):
                found = await uow.assistants.avatar_image(assistant.id)
                if found:
                    return "data:image/webp;base64," + base64.b64encode(found[0]).decode()
        if self._render_avatar is None:
            return None
        avatar = assistant.avatar or ""
        preset = avatar[7:] if avatar.startswith("preset:") else default_preset(assistant.slug)
        return "data:image/svg+xml;base64," + base64.b64encode(self._render_avatar(preset).encode()).decode()

    async def chat(self, token: str, messages: list[ChatMessage], action: dict[str, Any] | None = None) -> ChatAnswer:
        session, team, slug, messages, _stream, meta = await self._prepare(token, messages, action)
        return await self.chat_prepared(session, team, slug, session.model, messages, meta)

    async def chat_stream(self, token: str, messages: list[ChatMessage],
                          action: dict[str, Any] | None = None) -> AsyncIterator[ChatEvent]:
        """Akışlı pencere sohbeti (ADR-022). Platform ya da asistanın `stream` ayarı kapalıysa tek parça."""
        session, team, slug, messages, stream, meta = await self._prepare(token, messages, action)
        model = session.model
        if not (self._streaming and stream):
            answer = await self.chat_prepared(session, team, slug, model, messages, meta)
            return _single(answer)
        return self._relay(session, team, slug, model, messages, await self._key(session, team, slug), meta)

    async def chat_prepared(self, session: EmbedSession, team: str, slug: str, model: str,
                            messages: list[ChatMessage], meta: dict[str, Any] | None = None) -> ChatAnswer:
        meta = meta if meta is not None else _meta(session)
        try:
            return await self._assistants.ask(await self._key(session, team, slug), model, messages, meta)
        except AppError as exc:
            if exc.code != "invalid_api_key":
                raise
        await self._store.drop(session.tenant_id, _subject(session), session.groups)
        return await self._assistants.ask(await self._key(session, team, slug), model, messages, meta)

    async def download(self, token: str, file_id: UUID) -> tuple[str, str, bytes]:
        """Pencerede üretilen dosya (ADR-046): yalnızca bu oturumun (ya da aynı ziyaretçinin) dosyası, süresi
        dolmamış. Başkasınınki 'yok' sayılır."""
        session = await self.session(token)
        owners = {f"embedsess:{_sid(token)}", *([f"embed:{session.user_id}"] if session.user_id else [])}
        async with self._scope(session.tenant_id) as uow:
            found = await uow.generated_files.get(file_id)
        if (found is None or found.user_subject not in owners or found.expires_at <= datetime.now(UTC)
                or self._files is None):
            raise AppError("file_not_found", 404, "Dosya bulunamadı ya da indirme süresi doldu")
        data = await self._files.read_generated(found.object_key)
        if data is None:
            raise AppError("file_not_found", 404, "Dosya bulunamadı ya da indirme süresi doldu")
        return found.name, found.served_type, data

    async def _relay(self, session: EmbedSession, team: str, slug: str, model: str, messages: list[ChatMessage],
                     key: str, meta: dict[str, Any] | None = None) -> AsyncIterator[ChatEvent]:
        meta = meta if meta is not None else _meta(session)
        emitted = False
        try:
            async for event in self._assistants.stream(key, model, messages, meta):
                emitted = True
                yield event
            return
        except AppError as exc:
            if exc.code != "invalid_api_key" or emitted:
                raise
        await self._store.drop(session.tenant_id, _subject(session), session.groups)
        key = await self._key(session, team, slug)
        async for event in self._assistants.stream(key, model, messages, meta):
            yield event

    async def _prepare(self, token: str, messages: list[ChatMessage], action: dict[str, Any] | None = None
                       ) -> tuple[EmbedSession, str, str, list[ChatMessage], bool, dict[str, Any]]:
        """Oturum, sınırlar ve gömme izni — akış başlamadan (hata normal HTTP yanıtı olur)."""
        session = await self.session(token)
        messages = clean_messages(messages)
        if not await self._limiter.hit(MESSAGE_BUCKET.key(token_digest(token)), self._per_minute,
                                       MESSAGE_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Çok hızlı soruyorsun; biraz bekle")
        async with self._scope(session.tenant_id) as uow:
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
            settings = await uow.embeds.get(session.assistant_id)
            assistant = await uow.assistants.get(session.assistant_id)
            per_minute = (await uow.effective_limits())[Limit.AGENT_CALLS_PER_MINUTE]
        tenant = _require_active(tenant)                                 # oturum açıldıktan sonra askıya alındı
        if team is None or not (settings.enabled or session.preview) or assistant is None:   # kapatıldı / silindi
            raise AppError("embed_disabled", 403, "Bu asistan için gömme kapalı")
        if not await self._limiter.hit(AGENT_CALLS_BUCKET.key(session.tenant_id), per_minute,
                                       AGENT_CALLS_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Dakikalık asistan sınırı doldu")
        meta = _meta(session, write_enabled=settings.write_enabled, sid=_sid(token))
        if action is not None:
            meta["hisar_action"] = action
        return session, team, tenant.slug, messages, assistant.definition.stream, meta

    async def _key(self, session: EmbedSession, team: str, slug: str) -> str:
        """(asistan, kısıt, gruplar) başına kısa ömürlü anahtar; her oturum için yeni anahtar üretilmez."""
        subject = _subject(session)
        cached = await self._store.get(session.tenant_id, subject, session.groups)
        if cached:
            return cached
        key_id, secret = await self._keys.create_embed_key(team, session.tenant_id, slug, session.assistant_slug,
                                                           session.groups, restricted=session.restricted,
                                                           ttl_s=CALL_KEY_TTL_S)
        previous = await self._store.put(session.tenant_id, subject, session.groups, key_id, secret, CALL_KEY_CACHE_S)
        if previous and previous != key_id:
            try:
                await self._keys.delete_key(previous)
            except AppError:
                log.warning("embed_key.cleanup_deferred")
        return secret


def _meta(session: EmbedSession, *, write_enabled: bool = False, sid: str | None = None) -> dict[str, Any]:
    """Gövdeyi portal-api kurar (ziyaretçi değiştiremez). Önizleme: yazma kuru çalışır, sağlık ölçüsüne girmez
    (ADR-044). Yazma (ADR-046): kurum açtıysa ve oturuma ziyaretçi kimliği verildiyse; onaylayan o ziyaretçi.
    Oturum izi: kimliksiz pencerede üretilen dosyanın sahibi (yalnızca o oturum indirir)."""
    meta: dict[str, Any] = {"hisar_channel": "preview"} if session.preview else {}
    if sid:
        meta["hisar_embed_session"] = sid
    if session.user_id:
        meta["hisar_embed_user"] = session.user_id
        meta["hisar_embed_write"] = bool(write_enabled) and not session.preview
    return meta


def _sid(token: str) -> str:
    return (token_digest(token) or "")[:16]


def _require_active(tenant: Tenant | None) -> Tenant:
    """Askıdaki / onay bekleyen kurum pencereden sohbet edemez (güvenlik incelemesi 2026-10): anahtarlar LiteLLM'de
    engellense de oturum belirteci ve önbellekteki gömme anahtarı ayrı yaşar."""
    if tenant is None or tenant.status is not TenantStatus.ACTIVE:
        raise AppError("tenant_not_active", 403, "Kurum hesabı etkin değil")
    return tenant


def _subject(session: EmbedSession) -> str:
    return f"embed:{session.assistant_slug}:{'kisitli' if session.restricted else 'acik'}"


async def _single(answer: ChatAnswer) -> AsyncIterator[ChatEvent]:
    if answer.answer:
        yield ChatDelta(answer.answer)
    yield answer
