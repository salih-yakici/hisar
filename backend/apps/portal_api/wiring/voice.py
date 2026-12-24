"""portal-api bağlaması — voice (SES S2–S4a): Ses Stüdyosu genel API ile aynı servisten (ADR-088), süreç içinden; çağrı
kullanıcının kısa ömürlü portal anahtarıyla (platform `CallKeys`, portal sohbetiyle aynı) — harcama kuruma, kişiyle.
Kurum sesleri (S4a): kütüphane yönetimi ve girişsiz rıza akışı; örnekler `voice` kovasında (portal-voice kullanıcısı),
modelin kayıt defteri `SpeakerRegistry`'den (vLLM-Omni; yerelde yok). Filigran ve seslendirme kaydı (S4b): stüdyo ve
önizleme de genel API ile aynı servisten geçer."""
from datetime import UTC, datetime
from functools import partial
from uuid import UUID

from fastapi import Depends, Request
from redis.asyncio import Redis

from apps.portal_api.adapters.portal_search_keys import PortalSearchKeys
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_call_keys, get_scope
from apps.portal_api.views.voice_ticket_service import PhoneTicketService, VoiceTicketService
from apps.portal_api.wiring.studio import get_assistants_service, get_wait_phrase_source
from apps.shared.views.days import Clock
from apps.shared.wiring.transaction import AppState, PgTenantScope
from hisar_core.crypto import make_crypto
from hisar_core.durable import DbosJobs
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.permissions import Perm
from hisar_core.ratelimit import RedisRateLimiter
from modules.inference.adapters.litellm_audio import LiteLLMAudio
from modules.inference.adapters.omni_speakers import speaker_registry
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.contract import ApiKeyIdentity, CallKeys
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog
from modules.studio.contract import AssistantDefinitions, WaitPhraseSource
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.http_watermark import HttpWatermarker
from modules.voice.adapters.pg_batches import PgBatchStore
from modules.voice.adapters.pg_call_insights import PgCallInsights
from modules.voice.adapters.pg_central_lexicon import PgCachedCentralLexicon
from modules.voice.adapters.pg_lexicon import PgCachedLexicon, PgLexiconStore
from modules.voice.adapters.pg_library import PgDesignCandidates, PgVoiceStore
from modules.voice.adapters.pg_phone import PgPhoneDirectory
from modules.voice.adapters.pg_syntheses import PgSynthesisLog
from modules.voice.adapters.s3_audio import S3AudioObjects
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import Batches, CallInsights, Consent, Lexicon, Speech, VoiceDesign, VoiceLibrary
from modules.voice.ports import AudioObjects
from modules.voice.services.batch_service import BatchService
from modules.voice.services.call_outcomes import CallOutcomeExport
from modules.voice.services.consent_service import ConsentService
from modules.voice.services.design_service import DesignService
from modules.voice.services.lexicon_service import LexiconService
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService

CONSENT_SUBJECT = "ses-rizasi"          # rıza cümlesini yazıya döken çağrının kimliği (harcama kuruma)


class _NoObjects:
    """`voice` kovasının sırrı tanımsız: kayıt alınamaz (okuma / silme yok sayılır)."""

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        raise AppError("speech_disabled", 503, "Ses kayıtları için nesne deposu tanımlı değil (VOICE_FILES_SECRET)")

    async def get(self, key: str) -> bytes | None:
        return None

    async def delete(self, keys: list[str]) -> None:
        return None


def _objects(state: AppState) -> AudioObjects:
    if getattr(state, "voice_objects", None) is None:
        s = get_portal_settings()
        state.voice_objects = _NoObjects() if not s.voice_files_secret else S3AudioObjects(S3Bucket(
            S3Config(s.objectstore_endpoint, s.voice_files_user, s.voice_files_secret, s.objectstore_secure),
            s.voice_bucket))
    return state.voice_objects


def _speakers(state: AppState) -> SpeakerSync:
    if getattr(state, "voice_speakers", None) is None:
        s = get_portal_settings()
        state.voice_speakers = SpeakerSync(speaker_registry(catalog(s.models_file, s.model_backend), state.http,
                                                            s.vllm_api_key),
                                           _objects(state))
    return state.voice_speakers


def _limits(state: AppState) -> PgTenantLimits:
    return PgTenantLimits(state.sessions, state.limit_defaults)


def get_speech(request: Request) -> Speech:
    """Süreç başına bir kez (ilk istekte): rol yoksa (yerel) uçlar speech_disabled."""
    state = request.app.state
    if getattr(state, "speech", None) is None:
        s = get_portal_settings()
        engines = build_engines(catalog(s.models_file, s.model_backend),
                                LiteLLMAudio(state.http, s.speech_timeout_s, base_url=s.litellm_base_url))
        state.speech = SpeechService(*engines, load_voices(s.catalog_dir / "voices"), _limits(state),
                                     PgCachedLexicon(PgLexiconStore(state.sessions, PgAuditLog)),
                                     PgVoiceStore(state.sessions, PgAuditLog), _speakers(state),
                                     HttpWatermarker(state.http, s.watermark_url, s.watermark_token)
                                     if s.watermark_url and s.watermark_token else None,
                                     PgSynthesisLog(state.sessions),
                                     central=PgCachedCentralLexicon(state.sessions),
                                     limiter=RedisRateLimiter(state.redis))   # dinleme sınırı (GSS, kurum + kişi)
    return state.speech


def get_lexicon(request: Request) -> Lexicon:
    """Kurum sözlüğü yönetimi (S3); seslendirmede önbellekten okunur (en geç 60 sn'de geçerli)."""
    state = request.app.state
    return LexiconService(PgLexiconStore(state.sessions, PgAuditLog), _limits(state))


def get_library(request: Request) -> VoiceLibrary:
    state = request.app.state
    return VoiceLibraryService(PgVoiceStore(state.sessions, PgAuditLog), _objects(state), _speakers(state),
                               _limits(state), PgSynthesisLog(state.sessions))


class PortalTenantCaller:
    """Girişsiz rıza sayfasının kurumu: adı ve kurumun kısa ömürlü çağrı anahtarı (kişi yok; kimlik sabit)."""

    def __init__(self, scope: PgTenantScope, keys: CallKeys) -> None:
        self._scope, self._keys = scope, keys

    async def tenant_name(self, tenant_id: UUID) -> str:
        async with self._scope(tenant_id) as uow:
            tenant = await uow.tenants.get()
        return tenant.name if tenant else ""

    async def caller(self, tenant_id: UUID) -> ApiKeyIdentity:
        async with self._scope(tenant_id) as uow:
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
        if tenant is None or team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
        key = await self._keys.key(tenant_id, team, tenant.slug, CONSENT_SUBJECT, ())
        return ApiKeyIdentity(key, tenant_id, "", None, {"user": CONSENT_SUBJECT})


def get_consent(request: Request, scope: PgTenantScope = Depends(get_scope),
                call_keys: CallKeys = Depends(get_call_keys)) -> Consent:
    state = request.app.state
    return ConsentService(PgVoiceStore(state.sessions, PgAuditLog), _objects(state), get_speech(request),
                          PortalTenantCaller(scope, call_keys), _limits(state))


def voice_identity(principal: Principal, key: str) -> ApiKeyIdentity:
    """Portal kişisinin ses çağıranı: kişi, etkin grupları, yöneticiliği (`content.view_all`) ve izinleri —
    voice-service kurum belirtecinden aynı girdiyi kurar (`ApiKeyIdentity.bound_to`); kural `may_use_voice` (YT3 K9)."""
    return ApiKeyIdentity(key, principal.tenant_id, "", None, {
        "user": principal.subject, "manager": principal.can(Perm.CONTENT_VIEW_ALL),
        "user_groups": list(principal.groups), "permissions": sorted(principal.perms)})


async def get_voice_caller(principal: Principal = Depends(current_principal),
                           scope: PgTenantScope = Depends(get_scope),
                           call_keys: CallKeys = Depends(get_call_keys)) -> ApiKeyIdentity:
    key = await PortalSearchKeys(scope, call_keys).key(principal, principal.groups)
    return voice_identity(principal, key)


def get_batches(request: Request) -> Batches:
    """Toplu iş (SES S5): `voice` kovasının sırrı ya da şifreleme (kasada transit `voice-batch`; kasasız
    VOICE_BATCH_KEY_SECRET) yoksa kapalı (queue_disabled)."""
    state, s = request.app.state, get_portal_settings()
    crypto = make_crypto("voice-batch", s.voice_batch_key_secret)
    if not s.voice_files_secret or crypto is None:
        raise AppError("queue_disabled", 503, "Toplu iş bu kurulumda kapalı")
    store = PgBatchStore(state.sessions, PgAuditLog, lambda session: DbosJobs(session, state.jobs_client))
    return BatchService(store, _objects(state), _limits(state), crypto, PgTenantTimezones(state.sessions))


async def batch_key(principal: Principal, scope: PgTenantScope, keys: CallKeys) -> str:
    """Toplu işin çağrı anahtarı: kişi adına, 24 saatlik (kuyrukta şifreli saklanır)."""
    async with scope(principal.tenant_id) as uow:
        tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
    if tenant is None or team is None:
        raise AppError("tenant_not_active", 403, "Kurum hesabı hazır değil")
    return await keys.batch_key(principal.tenant_id, team, tenant.slug, principal.subject)


def get_design(request: Request) -> VoiceDesign:
    """Ses tasarlama: adaylar kurumun anahtarıyla seslendirme yolundan; örnekler `voice` kovasında."""
    state = request.app.state
    return DesignService(get_speech(request), _objects(state), PgDesignCandidates(state.sessions),
                         PgVoiceStore(state.sessions, PgAuditLog), _limits(state))


class RedisVoiceTickets:
    """Sesli görüşme bileti (SES S6): `vt:<bilet>`, kısa ömürlü; voice-agent GETDEL ile tek kez okur."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def put(self, token: str, payload: str, ttl_s: int) -> None:
        await self._redis.set(f"vt:{token}", payload, ex=ttl_s)


def get_voice_tickets(request: Request) -> RedisVoiceTickets:
    return RedisVoiceTickets(request.app.state.redis)


def get_assistant_catalog(request: Request) -> PgAssistantCatalog:
    """Asistanın yayın sürümü tanımı (görüşme bileti, ADR-100): sonuç şeması taslaktan değil yayından."""
    return PgAssistantCatalog(request.app.state.sessions)


def get_voice_limits(request: Request) -> PgTenantLimits:
    return _limits(request.app.state)


def get_call_insights(request: Request) -> CallInsights:
    """Analitik › Sesli görüşmeler (SES S6b): okuma; ayrıntı denetim kaydıyla."""
    return PgCallInsights(request.app.state.sessions, PgAuditLog)


def get_call_outcome_export(insights: CallInsights = Depends(get_call_insights)) -> CallOutcomeExport:
    """Görüşme sonucu CSV'si (GS adım 5a): satırlar insights'ın kısa transaction'lı parçalarıyla."""
    return CallOutcomeExport(insights)


def get_call_clock() -> Clock:
    """Görüşme raporunun saati (BK D3, ANAYASA §7.15): varsayılan bitiş günü bu andan, kurumun diliminde."""
    return partial(datetime.now, UTC)


def get_voice_ticket_service(
    assistants: AssistantDefinitions = Depends(get_assistants_service),
    catalog: PgAssistantCatalog = Depends(get_assistant_catalog),
    phrases: WaitPhraseSource = Depends(get_wait_phrase_source),
    speech: Speech = Depends(get_speech),
    keys: CallKeys = Depends(get_call_keys),
    limits: PgTenantLimits = Depends(get_voice_limits),
    scope: PgTenantScope = Depends(get_scope),
) -> VoiceTicketService:
    """Görüşme bileti görünümü (GS K11): mevcut sağlayıcılar `Depends` ile (testlerin override'ları geçerli)."""
    return VoiceTicketService(assistants, catalog, phrases, speech, keys, limits, scope)


def get_phone_ticket_service(
    request: Request,
    catalog: PgAssistantCatalog = Depends(get_assistant_catalog),
    phrases: WaitPhraseSource = Depends(get_wait_phrase_source),
    speech: Speech = Depends(get_speech),
    keys: CallKeys = Depends(get_call_keys),
    limits: PgTenantLimits = Depends(get_voice_limits),
    scope: PgTenantScope = Depends(get_scope),
) -> PhoneTicketService:
    """Telefon bileti görünümü (TEL, ADR-106): numara `voice_phone_route` okuma fonksiyonuyla (kurumdan önce);
    oturum ve kişi bağımlılığı yok."""
    return PhoneTicketService(PgPhoneDirectory(request.app.state.sessions), catalog, phrases, speech, keys, limits,
                              scope)
