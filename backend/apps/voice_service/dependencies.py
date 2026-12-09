"""voice-service süreci (voice): bağlama, port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.voice_service.config import VoiceSettings
from hisar_core import durable
from hisar_core.crypto import Crypto, make_crypto
from hisar_core.durable import DbosJobs
from hisar_core.jobs import JobEvents, Subscription
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.processes import WEBHOOK_APP
from modules.guard.adapters.pack import load_pack
from modules.guard.contract import Pack
from modules.harness.contract import ON_CALL_OUTCOME, WEBHOOK_QUEUE
from modules.harness.contract import WORKFLOW_CLASSES as HARNESS_WORKFLOWS
from modules.inference.adapters.litellm_audio import LiteLLMAudio
from modules.inference.adapters.omni_speakers import speaker_registry
from modules.inference.adapters.omni_stream import speech_streamer
from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.platform.adapters.guardrail_storage_masker import mask_for_storage
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_tenant_guardrail_settings import PgTenantGuardrailSettings
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.contract import GuardrailSettings, TenantGuardrailSettings, TenantLimits
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.http_watermark import HttpWatermarker
from modules.voice.adapters.pg_batches import PgBatchStore
from modules.voice.adapters.pg_call_outcomes import PgCallOutcomes
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.adapters.pg_central_lexicon import PgCachedCentralLexicon
from modules.voice.adapters.pg_lexicon import PgCachedLexicon, PgLexiconStore
from modules.voice.adapters.pg_library import PgVoiceStore
from modules.voice.adapters.pg_syntheses import PgSynthesisLog
from modules.voice.adapters.s3_audio import S3AudioObjects
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import WORKFLOW_CLASSES as VOICE_WORKFLOWS
from modules.voice.contract import CallOutcomeRecorded
from modules.voice.services.batch_service import BatchService
from modules.voice.services.call_outcomes import CallOutcomeReader
from modules.voice.services.call_service import CallRecorder
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096): voice-service ve voice-worker. voice-worker görüşme sonucu
# olayını yayınlar (ADR-100), tüketicisi harness'ın webhook-worker'ında; içe aktarılan sözleşmelerin eşlemesi bütün
# olarak (ingest-worker emsali; tests/test_workflow_wiring.py)
WORKFLOW_CLASSES = {**HARNESS_WORKFLOWS, **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS, **VOICE_WORKFLOWS}
CALL_EVENT_SUBSCRIPTIONS = (Subscription(CallOutcomeRecorded.NAME, WEBHOOK_APP, WEBHOOK_QUEUE, ON_CALL_OUTCOME),)


Closer = Callable[[], Awaitable[None]]       # süreç kapanışında çağrılır (kova, DBOS istemcisi)


class GuardrailTextMasker:
    """voice `TextMasker`'ı (ADR-100): kurumun koruma ayarı (platform sözleşmesi) + KVKK desen paketi; kurum ayar
    yapmamışsa paketin varsayılanı."""

    def __init__(self, pack: Pack, settings: TenantGuardrailSettings) -> None:
        self._pack, self._settings = pack, settings

    async def for_tenant(self, tenant_id: UUID) -> Callable[[str, int], str]:
        stored = await self._settings.settings(tenant_id)
        active = stored if stored is not None else GuardrailSettings.defaults(self._pack)
        return lambda text, limit: mask_for_storage(active, self._pack, text, limit)


def build_call_analysis(settings: VoiceSettings, sessions: async_sessionmaker[AsyncSession]) -> tuple[
        PgCallLog, PgTenantTimezones, GuardrailTextMasker, Closer]:
    """voice-worker'ın görüşme analizi bağımlılıkları (ADR-100): olay yayınlayan kayıt, kurum saat dilimi, maske.
    Desen paketi yoksa açılmaz (sonuç maskesiz yazılmaz)."""
    pack = load_pack(settings.guardrail_pack_file)
    client = durable.make_client(instances=WORKFLOW_CLASSES)

    async def close_client() -> None:
        client.destroy()

    log = PgCallLog(sessions, events=lambda s: JobEvents(DbosJobs(s, client), CALL_EVENT_SUBSCRIPTIONS))
    masker = GuardrailTextMasker(pack, PgTenantGuardrailSettings(sessions))
    return log, PgTenantTimezones(sessions), masker, close_client


def voice_crypto(settings: VoiceSettings) -> Crypto | None:
    """Toplu ses ve görüşme anahtarının şifresi: kasada transit `voice-batch` (SG F1.7); kasasız kurulumda
    VOICE_BATCH_KEY_SECRET ile; ikisi de yoksa None (özellik kapalı)."""
    return make_crypto("voice-batch", settings.voice_batch_key_secret)


def build_speech(settings: VoiceSettings, http: httpx.AsyncClient, limits: TenantLimits,
                 sessions: async_sessionmaker[AsyncSession]) -> SpeechService:
    """Açılışta bir kez: rol yoksa uç kapalı (yerel); bilinmeyen aile ya da eksik ses kataloğu süreci açmaz. Kurum
    sözlüğü (S3) önbellekli okunur, merkezi sözlük (ADR-088 ek) de önbellekli; kurum sesleri
    (S4a) her istekte veritabanından (geri çekme anında); her seslendirmeye filigran ve kayıt (S4b)."""
    cat = catalog(settings.models_file, settings.model_backend)
    transcriber, synthesizer = build_engines(cat, LiteLLMAudio(http, settings.speech_timeout_s))
    speakers = None
    if settings.voice_files_secret:
        bucket = S3Bucket(S3Config(settings.objectstore_endpoint, settings.voice_files_user,
                                   settings.voice_files_secret, settings.objectstore_secure), settings.voice_bucket)
        speakers = SpeakerSync(speaker_registry(cat, http, settings.vllm_api_key), S3AudioObjects(bucket))
    return SpeechService(transcriber, synthesizer, load_voices(settings.voice_catalog_dir), limits,
                         PgCachedLexicon(PgLexiconStore(sessions, PgAuditLog)), PgVoiceStore(sessions, PgAuditLog),
                         speakers, HttpWatermarker(http, settings.watermark_url, settings.watermark_token)
                         if settings.watermark_url and settings.watermark_token else None,
                         PgSynthesisLog(sessions), speech_streamer(cat, http, settings.vllm_api_key),
                         PgCachedCentralLexicon(sessions))


def model_names(settings: VoiceSettings) -> dict[str, str]:
    cat = catalog(settings.models_file, settings.model_backend)
    return {role: cat.name(role) for role in ("stt", "tts") if cat.has(role)}


def batch_objects(settings: VoiceSettings) -> tuple[S3AudioObjects, S3Bucket]:
    """Toplu iş kayıtları (SES S5): `voice` kovası, sürecin kendi kullanıcısıyla (voice-service / voice-worker)."""
    if not settings.voice_files_secret:
        raise RuntimeError("toplu iş: VOICE_FILES_SECRET gerekli (voice kovası)")
    bucket = S3Bucket(S3Config(settings.objectstore_endpoint, settings.voice_files_user, settings.voice_files_secret,
                               settings.objectstore_secure), settings.voice_bucket)
    return S3AudioObjects(bucket), bucket


def build_batches(settings: VoiceSettings, sessions: async_sessionmaker[AsyncSession],
                  limits: TenantLimits) -> tuple[BatchService | None, list[Closer]]:
    """Toplu iş (SES S5): `voice` kovasının sırrı ya da şifreleme (`voice_crypto`) yoksa kapalı (None, uçlar 503).
    Kuyruğa koyma satırla aynı transaction'da (DBOS istemcisi). (servis, kapatıcılar)."""
    crypto = voice_crypto(settings)
    if not settings.voice_files_secret or crypto is None:
        return None, []
    objects, bucket = batch_objects(settings)
    client = durable.make_client(instances=WORKFLOW_CLASSES)

    async def close_client() -> None:
        client.destroy()
    store = PgBatchStore(sessions, PgAuditLog, lambda s: DbosJobs(s, client))
    return BatchService(store, objects, limits, crypto, PgTenantTimezones(sessions)), [bucket.aclose, close_client]


def build_call_outcomes(sessions: async_sessionmaker[AsyncSession], limits: TenantLimits) -> CallOutcomeReader:
    """Görüşme sonucunun dış okuması (GS adım 3, ADR-100): okuma denetim kaydıyla."""
    return CallOutcomeReader(PgCallOutcomes(sessions, PgAuditLog), limits)


def build_calls(settings: VoiceSettings, sessions: async_sessionmaker[AsyncSession],
                limits: TenantLimits) -> tuple[CallRecorder, list[Closer]]:
    """Sesli görüşme kaydı (S6, S6b): her zaman açık; şifreleme (`voice_crypto`) varsa görüşme analizi de (çağrı
    anahtarı satırda şifreli, iş kayıtla aynı transaction'da kuyruğa). (servis, kapatıcılar)."""
    crypto = voice_crypto(settings)
    if crypto is None:
        return CallRecorder(PgCallLog(sessions), limits), []
    client = durable.make_client(instances=WORKFLOW_CLASSES)

    async def close_client() -> None:
        client.destroy()
    return CallRecorder(PgCallLog(sessions, lambda s: DbosJobs(s, client)), limits, crypto), [close_client]
