"""agent-service altyapı kurucuları (BK D2): kiracı kapısı ve şifre kutusu, kod çalıştırma ve tarayıcı, sandbox
dosyaları, taslak rolleri, pazaryeri kaynağı, arka plan koşusu ve bekleme ifadeleri önbelleği. Süreçler (`main`,
`runs_worker`) açılışta çağırır; istek sağlayıcıları `dependencies.py`'de, webhook-worker'ın teslimcisi
`webhooks.py`'de."""
import logging
from collections.abc import Callable
from types import SimpleNamespace

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.datastructures import State

from apps.agent_service.config import AgentSettings
from hisar_core.config import relaxed_env
from hisar_core.crypto import make_crypto, make_signer
from hisar_core.job_token import JobTokens
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.redis_client import redis_from_url
from hisar_core.sealedbox import SealedBoxOpener
from modules.guard.adapters.http_rules import HttpGuardRules
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.contract import GUARD_TOKEN_AUDIENCE, GUARD_TOKEN_SIGNERS
from modules.harness.adapters.http_browser_mcp import HttpBrowserMcp
from modules.harness.adapters.pg_run_idempotency import PgRunIdempotency
from modules.harness.adapters.pg_runs import PgRunStore
from modules.harness.adapters.pg_task_notices import PgTaskNotices
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.adapters.redis_gate import RedisGate
from modules.harness.adapters.s3_file_store import S3FileStore
from modules.harness.services.agent_runner import ConcurrencyGate
from modules.harness.services.agent_sources import MarketplaceAgentSource
from modules.harness.services.caller_service import CallerService
from modules.harness.services.run_service import Handler, RunService
from modules.harness.services.webhook_service import WebhookNotifier
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import SamplingParam
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.services.catalog import InstalledAgentDirectory
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.contract import JOB_TOKEN_AUDIENCE
from modules.studio.adapters.cached_wait_phrases import CachedWaitPhrases
from modules.studio.adapters.pg_wait_phrases import PgTenantWaitPhrases

log = logging.getLogger("hisar.agent")
AppState = State | SimpleNamespace     # agent-service `app.state`; runs-worker'da SimpleNamespace


def build_scaling(state: AppState, settings: AgentSettings) -> None:
    """Çok kopya (ADR-048): Redis verilmişse kopyalar arası ortak kiracı kapısı, yoksa süreç içi. Şifre anahtarı
    verilmişse arka plan koşusu (anahtar satırda şifreli, H20 adım 7b)."""
    crypto = make_crypto("runs-key", settings.runs_key_secret)        # kasada transit (SG F1.7)
    if crypto is not None:
        state.secret_box = crypto
    if not settings.agent_redis_url:
        state.agent_gate = ConcurrencyGate()
        return
    state.redis = redis_from_url(settings.agent_redis_url)
    state.agent_gate = RedisGate(state.redis)


def build_sandbox(settings: AgentSettings, client: httpx.AsyncClient,
                  job_key: str = "sandbox-agent") -> HttpSandboxes | None:
    """Kod çalıştırma (ADR-042): açıksa ve adres, belirteç ve kasa (iş belirteci imzası, SG F2 K3; `job_key` sürecin
    kasa anahtarı: agent-service `sandbox-agent`, runs-worker `sandbox-runs`) varsa; yoksa kod araçları verilmez."""
    signer = make_signer(job_key)
    if not (settings.sandbox_enabled and settings.sandbox_service_url and settings.sandbox_service_token and signer):
        return None
    return HttpSandboxes(client, settings.sandbox_service_url, settings.sandbox_service_token,
                         JobTokens(signer.sign_jwt, job_key, JOB_TOKEN_AUDIENCE),
                         timeout_s=settings.internal_http_timeout_s, open_timeout_s=settings.sandbox_open_timeout_s)


def build_guard_tokens(process: str) -> JobTokens | None:
    """Koruma belirteci (KS, ADR-104): asistan çağrısının profil / anlamsal iddiası, kasada sürecin kendi anahtarıyla
    (`GUARD_TOKEN_SIGNERS`: agent-service `guard-agent`, runs-worker `guard-runs`; `aud = guard-service`). Kasa yoksa
    None: model çağrısı belirteçsiz gider, geçit kurum varsayılanını uygular."""
    key = GUARD_TOKEN_SIGNERS[process]
    signer = make_signer(key)
    return JobTokens(signer.sign_jwt, key, GUARD_TOKEN_AUDIENCE) if signer is not None else None


def build_guard_rules(settings: AgentSettings, client: httpx.AsyncClient,
                      tokens: JobTokens | None) -> HttpGuardRules | None:
    """Araç argümanı maskesinin kuralları (KS 13a): guard-service iç ucu, sürecin servis ve koruma belirteciyle
    (B3 HTTP; guard tablosu yetkisi yok). Sessiz maskesizlik yok: sunucu ortamında adres, belirteç ya da kasa eksikse
    süreç açılmaz (guard-service emsali); yerel / testte katman kurulmaz, açılışta bir kez uyarı."""
    url, token = settings.guard_service_url, settings.guard_service_token
    if not (url and token and tokens is not None):
        missing = [name for name, ok in (("GUARD_SERVICE_URL", url), ("GUARD_SERVICE_TOKEN", token),
                                         ("kasa (koruma imza anahtarı)", tokens is not None)) if not ok]
        if not relaxed_env():
            raise RuntimeError(f"{' / '.join(missing)} tanımlı değil: araç argümanı koruması kurulamıyor (KS)")
        log.warning("guard.rules_not_configured", extra={"missing": missing})
        return None
    transport = HttpGuardTransport(client, url, token,
                                   timeout_s=settings.guard_rules_timeout_s)
    return HttpGuardRules(transport, tokens.for_tenant)


def build_browser(settings: AgentSettings, sandbox: object) -> HttpBrowserMcp | None:
    """Web tarayıcısı (TA, ADR-078): platform anahtarı açık ve sandbox bağlıysa; yoksa tarayıcı araçları verilmez."""
    return HttpBrowserMcp() if settings.browser_enabled and sandbox is not None else None


def build_file_store(settings: AgentSettings, sessions: async_sessionmaker[AsyncSession]) -> S3FileStore | None:
    """Sandbox dosyaları: agent-files kullanıcısıyla (ham eki oku, üretileni yaz)."""
    if not settings.sandbox_files_secret:
        return None
    config = S3Config(settings.objectstore_endpoint, settings.sandbox_files_user, settings.sandbox_files_secret,
                      settings.objectstore_secure)
    return S3FileStore(S3Bucket(config, settings.sandbox_bucket), sessions, PgAuditLog)


def assistant_roles(s: AgentSettings) -> frozenset[str]:
    """Taslakta izinli roller (inference `available_models`, H18; bugün kiracıdan bağımsız)."""
    return frozenset(m.role for m in catalog(s.models_file, s.model_backend).available_models(None))


def model_sampling(s: AgentSettings) -> Callable[[str], tuple[SamplingParam, ...]]:
    """Rol → modelin örnekleme şeması (MAY; inference `available_models`, studio'nun kayıtta denetlediği liste):
    asistanın gelişmiş değerleri çağrıda bununla temizlenir; şemasız ya da asistana kapalı rolde boş."""
    schema = {m.role: m.sampling for m in catalog(s.models_file, s.model_backend).available_models(None)}
    return lambda role: schema.get(role, ())


def build_marketplace_source(settings: AgentSettings, state: AppState) -> MarketplaceAgentSource | None:
    """Pazaryerinden kurulu ajan (MP adım 4): mühür anahtarı verilmişse; açılışta bir kez kurulur."""
    if not settings.marketplace_seal_key:
        return None
    installed = InstalledAgentDirectory(PgMarketplaceStore(state.sessions),
                                        PgTenantLimits(state.sessions, state.limit_defaults))
    opener = SealedBoxOpener(settings.marketplace_seal_key)
    return MarketplaceAgentSource(installed, opener.open, state.skills, opener.mark)


def build_run_service(state: AppState, handle: Handler) -> RunService:
    """Arka plan koşusu ve webhook bildirimi iş kuyruğuyla (DBOS); koşuyu runs-worker, teslimi webhook-worker
    yürütür. Şifre kutusu yoksa arka plan istenemez. İşçi anahtarı LiteLLM'den yeniden doğrular."""
    jobs = getattr(state, "jobs_client", None)
    notify = WebhookNotifier(PgWebhooks(state.sessions, PgAuditLog, jobs)).run_changed if jobs is not None else None
    callers = CallerService(LiteLLMApiKeys(state.http, PgTenantGuard(state.sessions)))
    tasks = PgTaskNotices(state.sessions, jobs).finished if jobs is not None else None    # OT O1
    return RunService(PgRunStore(state.sessions, jobs), handle, PgTenantLimits(state.sessions, state.limit_defaults),
                      getattr(state, "file_store", None), getattr(state, "secret_box", None), notify,
                      callers.authenticate, PgRunIdempotency(state.sessions, PgIdempotency), tasks)


def wait_phrases(state: AppState) -> CachedWaitPhrases:
    """Bekleme ifadeleri (göç 0096): süreç başına tek önbellek (kurum başına 60 sn)."""
    if getattr(state, "wait_phrases", None) is None:
        state.wait_phrases = CachedWaitPhrases(PgTenantWaitPhrases(state.sessions, PgAuditLog))
    return state.wait_phrases
