"""portal-api bağlaması — voice (SES S2): Ses Stüdyosu genel API ile aynı servisten (ADR-088), süreç içinden; çağrı
kullanıcının kısa ömürlü portal anahtarıyla (platform `CallKeys`, portal sohbetiyle aynı) — harcama kuruma, kişiyle."""
from fastapi import Depends, Request

from apps.portal_api.adapters.search_key import PortalSearchKeys
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_call_keys, get_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.identity import Principal
from modules.inference.adapters.litellm_audio import LiteLLMAudio
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.contract import ApiKeyIdentity, CallKeys
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.pg_lexicon import CachedLexicon, PgLexiconStore
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import Lexicon, Speech
from modules.voice.services.lexicon_service import LexiconService
from modules.voice.services.speech_service import SpeechService

SPEECH_TIMEOUT_S = 120.0


def get_speech(request: Request) -> Speech:
    """Süreç başına bir kez (ilk istekte): rol yoksa (yerel) uçlar speech_unavailable."""
    state = request.app.state
    if getattr(state, "speech", None) is None:
        s = get_portal_settings()
        engines = build_engines(catalog(s.models_file, s.model_backend),
                                LiteLLMAudio(state.http, SPEECH_TIMEOUT_S, base_url=s.litellm_base_url))
        state.speech = SpeechService(*engines, load_voices(s.catalog_dir / "voices"),
                                     PgTenantLimits(state.sessions, state.limit_defaults),
                                     CachedLexicon(PgLexiconStore(state.sessions, PgAuditLog)))
    return state.speech


def get_lexicon(request: Request) -> Lexicon:
    """Kurum sözlüğü yönetimi (S3); seslendirmede önbellekten okunur (en geç 60 sn'de geçerli)."""
    state = request.app.state
    return LexiconService(PgLexiconStore(state.sessions, PgAuditLog),
                          PgTenantLimits(state.sessions, state.limit_defaults))


async def get_voice_caller(principal: Principal = Depends(current_principal),
                           scope: PgTenantScope = Depends(get_scope),
                           call_keys: CallKeys = Depends(get_call_keys)) -> ApiKeyIdentity:
    key = await PortalSearchKeys(scope, call_keys).key(principal, principal.groups)
    return ApiKeyIdentity(key, principal.tenant_id, "", None, {"user": principal.subject})
