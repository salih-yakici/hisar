"""voice-service süreci (voice): bağlama, port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from __future__ import annotations

import httpx

from apps.voice_service.config import VoiceSettings
from modules.inference.adapters.litellm_audio import LiteLLMAudio
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.contract import TenantLimits
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.pg_lexicon import CachedLexicon, PgLexiconStore
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.services.speech_service import SpeechService


def build_speech(settings: VoiceSettings, http: httpx.AsyncClient, limits: TenantLimits, sessions) -> SpeechService:
    """Açılışta bir kez: rol yoksa uç kapalı (yerel); bilinmeyen aile ya da eksik ses kataloğu süreci açmaz. Kurum
    sözlüğü (S3) önbellekli okunur."""
    cat = catalog(settings.models_file, settings.model_backend)
    transcriber, synthesizer = build_engines(cat, LiteLLMAudio(http, settings.speech_timeout_s))
    return SpeechService(transcriber, synthesizer, load_voices(settings.voice_catalog_dir), limits,
                         CachedLexicon(PgLexiconStore(sessions, PgAuditLog)))


def model_names(settings: VoiceSettings) -> dict[str, str]:
    cat = catalog(settings.models_file, settings.model_backend)
    return {role: cat.name(role) for role in ("stt", "tts") if cat.has(role)}
