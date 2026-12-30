"""agent-service altyapı kurucuları (BK D2): kiracı kapısı ve şifre kutusu, kod çalıştırma ve tarayıcı, web araması,
sunum motoru, sandbox dosyaları, taslak rolleri, pazaryeri kaynağı, arka plan koşusu ve bekleme ifadeleri önbelleği.
Süreçler (`main`, `runs_worker`) açılışta çağırır; istek sağlayıcıları `dependencies.py`'de, webhook-worker'ın
teslimcisi `webhooks.py`'de."""
import logging
from collections.abc import Callable
from types import SimpleNamespace

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.datastructures import State

from apps.agent_service.config import AgentSettings
from hisar_core.crypto import make_crypto, make_signer
from hisar_core.job_token import JobTokens
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.redis_client import redis_from_url
from hisar_core.sealedbox import SealedBoxOpener
from modules.conversations.adapters.s3_images import S3ImageReader
from modules.docgen.adapters.http_renderer import HttpPresentationRenderer
from modules.docgen.adapters.http_transport import HttpDocgenTransport
from modules.docgen.api.deck_wire import DECKS, deck_from_json
from modules.docgen.contract import DOCGEN_TOKEN_AUDIENCE, DOCGEN_TOKEN_SIGNERS
from modules.guard.contract import GUARD_TOKEN_AUDIENCE, GUARD_TOKEN_SIGNERS
from modules.harness.adapters.brave_search import BraveWebSearch
from modules.harness.adapters.http_browser_mcp import HttpBrowserMcp
from modules.harness.adapters.http_query_masker import HttpQueryMasker
from modules.harness.adapters.http_text_masker import HttpTextMasker
from modules.harness.adapters.pg_run_details import PgRunDetails
from modules.harness.adapters.pg_run_idempotency import PgRunIdempotency
from modules.harness.adapters.pg_runs import PgRunStore
from modules.harness.adapters.pg_task_notices import PgTaskNotices
from modules.harness.adapters.pg_web_search_usage import PgWebSearchUsage
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.adapters.redis_gate import RedisGate
from modules.harness.adapters.s3_file_store import S3FileStore
from modules.harness.services.agent_sources import MarketplaceAgentSource
from modules.harness.services.caller_service import CallerService
from modules.harness.services.code_queue import CodeGates
from modules.harness.services.local_gate import ConcurrencyGate
from modules.harness.services.presentation_tool import PresentationPorts
from modules.harness.services.run_detail import RunDetailRecorder
from modules.harness.services.run_service import Handler, RunService
from modules.harness.services.web_search_tool import WebSearchPorts
from modules.harness.services.webhook_service import WebhookNotifier
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelCatalog, ReasoningSpec, SamplingParam, VisionSpec
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.services.catalog import InstalledAgentDirectory
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.adapters.pg_users import PgUserRepository
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.contract import JOB_TOKEN_AUDIENCE
from modules.studio.adapters.cached_wait_phrases import CachedWaitPhrases
from modules.studio.adapters.pg_wait_phrases import PgTenantWaitPhrases

AppState = State | SimpleNamespace     # agent-service `app.state`; runs-worker'da SimpleNamespace
log = logging.getLogger("hisar.agent")


def build_scaling(state: AppState, settings: AgentSettings) -> None:
    """Çok kopya (ADR-048): Redis verilmişse kopyalar arası ortak kiracı kapısı, yoksa süreç içi. Şifre anahtarı
    verilmişse arka plan koşusu (anahtar satırda şifreli, H20 adım 7b)."""
    crypto = make_crypto("runs-key", settings.runs_key_secret)        # kasada transit (SG F1.7)
    if crypto is not None:
        state.secret_box = crypto
    if not settings.agent_redis_url:
        state.agent_gate = ConcurrencyGate()
        state.code_gates = CodeGates(ConcurrencyGate(), ConcurrencyGate(), ConcurrencyGate())
        return
    state.redis = redis_from_url(settings.agent_redis_url)
    state.agent_gate = RedisGate(state.redis)
    # Kod çalıştırma (CAK): kurum payı, platform toplamı ve konuşma kilidi ayrı ad alanlarında
    state.code_gates = CodeGates(*(RedisGate(state.redis, space=f"gate:{name}") for name in ("code", "total", "files")))


SANDBOX_IDLE_S = 2.0        # sandbox-service boştaki bağlantıyı 5 sn'de kapatır (uvicorn varsayılanı)


def sandbox_http(settings: AgentSettings) -> httpx.AsyncClient:
    """sandbox-service istemcisi. Boştaki bağlantı sunucudan önce bırakılır: iki taraf aynı anda (5 sn) bıraktığında
    komutlar arasında bekleyen bağlantı isteğin ortasında kapanıp `ReadError` veriyordu (CAK)."""
    return httpx.AsyncClient(timeout=settings.sandbox_http_timeout_s, limits=httpx.Limits(
        max_connections=100, max_keepalive_connections=20, keepalive_expiry=SANDBOX_IDLE_S))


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


def build_browser(settings: AgentSettings, sandbox: object) -> HttpBrowserMcp | None:
    """Web tarayıcısı (TA, ADR-078): platform anahtarı açık ve sandbox bağlıysa; yoksa tarayıcı araçları verilmez."""
    return HttpBrowserMcp() if settings.browser_enabled and sandbox is not None else None


def build_web_search(settings: AgentSettings, state: AppState) -> None:
    """Web araması (WA, ADR-107): kurulum bayrağı açık ve anahtar, çıkış vekili, maskeleyici adresi ve belirteci
    verilmişse `state.web_search`; biri eksikse None (araç hiçbir koşuya verilmez, fail-closed). Brave istemcisi
    yalnızca vekilden (`trust_env=False`, yönlendirme izlenmez); süreç kapanırken `state.web_http` kapatılır.
    Maskeleyici iç ağda `state.http` ile (`/internal/mask`). `state.http` ve `state.sessions` önce kurulmuş olmalı."""
    state.web_search, state.web_http = None, None
    if not settings.web_search_enabled:
        return
    key, proxy = settings.brave_api_key, settings.egress_proxy
    guard_url, guard_token = settings.guard_service_url, settings.guard_service_token
    if not (key and proxy and guard_url and guard_token):
        missing = [name for name, value in (("BRAVE_API_KEY", key), ("EGRESS_PROXY", proxy),
                                            ("GUARD_SERVICE_URL", guard_url), ("GUARD_SERVICE_TOKEN", guard_token))
                   if not value]
        log.warning("agent.web_search_not_configured", extra={"missing": missing})
        return
    state.web_http = httpx.AsyncClient(proxy=proxy, trust_env=False, follow_redirects=False,
                                       timeout=settings.internal_http_timeout_s)
    state.web_search = WebSearchPorts(
        BraveWebSearch(state.web_http, key),
        HttpQueryMasker(state.http, guard_url, guard_token, timeout_s=settings.web_search_mask_timeout_s),
        PgWebSearchUsage(state.sessions))


def build_run_detail(settings: AgentSettings, client: httpx.AsyncClient,
                     sessions: async_sessionmaker[AsyncSession]) -> RunDetailRecorder | None:
    """Koşu ayrıntısı (KAY, ADR-112): yalnızca `RUN_DETAIL_ENABLED`'a bakar, web araması kapalıyken de çalışır. Guard
    adresi ya da belirteci yoksa None: koşular ayrıntısız sürer. Süreç başına tek (bekleyen iş sınırı ortak)."""
    if not settings.run_detail_enabled:
        return None
    url, token = settings.guard_service_url, settings.guard_service_token
    if not (url and token):
        log.warning("agent.run_detail_not_configured", extra={"missing": [
            name for name, value in (("GUARD_SERVICE_URL", url), ("GUARD_SERVICE_TOKEN", token)) if not value]})
        return None
    return RunDetailRecorder(HttpTextMasker(client, url, token), PgRunDetails(sessions, PgUserRepository))


CLIENT_MARGIN_S = 5      # sunum aracının katman süresi istemcininkinden uzun: süre dolunca Türkçe araç hatası


def build_presentation(settings: AgentSettings, client: httpx.AsyncClient,
                       process: str) -> PresentationPorts | None:
    """Sunum (SM, ADR-108): kurulum bayrağı açık, docgen-service adresi ve sürecin servis belirteci verilmiş ve kasa
    iş belirtecini imzalayabiliyorsa (`DOCGEN_TOKEN_SIGNERS`: agent-service `docgen-agent`, runs-worker `docgen-runs`;
    `aud = docgen-service`). Biri yoksa None: araç hiçbir koşuya verilmez (fail-closed). Yapı doğrulayıcı ve modele
    giden parametre şeması docgen'in taşıma katmanından (sözleşme tiplerinden tek kaynak, ikinci kopya yok)."""
    if not settings.presentations_enabled:
        return None
    url, token = settings.docgen_service_url, settings.docgen_service_token
    key = DOCGEN_TOKEN_SIGNERS[process]
    signer = make_signer(key)
    if not (url and token and signer):
        missing = [name for name, value in (("DOCGEN_SERVICE_URL", url), ("DOCGEN_SERVICE_TOKEN", token),
                                            ("kasa imzası", signer)) if not value]
        log.warning("agent.presentation_not_configured", extra={"missing": missing})
        return None
    transport = HttpDocgenTransport(client, url, token, JobTokens(signer.sign_jwt, key, DOCGEN_TOKEN_AUDIENCE),
                                    timeout_s=settings.docgen_timeout_s)
    return PresentationPorts(HttpPresentationRenderer(transport), deck_from_json, DECKS.json_schema(),
                             settings.docgen_timeout_s + CLIENT_MARGIN_S)


def build_file_store(settings: AgentSettings, sessions: async_sessionmaker[AsyncSession]) -> S3FileStore | None:
    """Sandbox dosyaları: agent-files kullanıcısıyla (ham eki oku, üretileni yaz)."""
    if not settings.sandbox_files_secret:
        return None
    config = S3Config(settings.objectstore_endpoint, settings.sandbox_files_user, settings.sandbox_files_secret,
                      settings.objectstore_secure)
    return S3FileStore(S3Bucket(config, settings.sandbox_bucket), sessions, PgAuditLog)


def build_image_reader(settings: AgentSettings, state: AppState) -> S3ImageReader | None:
    """Sohbet resmi okuyucusu (GR, K8; agent-images, yalnızca okuma). Kova `state.images_bucket`'ta (kapanışta
    kapatılır); sır tanımsızsa None (portal resmi modele adıyla gider)."""
    if not settings.images_store_secret:
        return None
    state.images_bucket = S3Bucket(S3Config(settings.objectstore_endpoint, settings.images_store_user,
                                            settings.images_store_secret, settings.objectstore_secure),
                                   settings.conversations_bucket)
    return S3ImageReader(state.images_bucket)


def assistant_roles(s: AgentSettings) -> frozenset[str]:
    """Taslakta izinli roller (inference `available_models`, H18; bugün kiracıdan bağımsız)."""
    return frozenset(m.role for m in catalog(s.models_file, s.model_backend).available_models(None))


def model_sampling(s: AgentSettings) -> Callable[[str], tuple[SamplingParam, ...]]:
    """Rol → modelin örnekleme şeması (MAY; inference `available_models`, studio'nun kayıtta denetlediği liste):
    asistanın gelişmiş değerleri çağrıda bununla temizlenir; şemasız ya da asistana kapalı rolde boş."""
    schema = {m.role: m.sampling for m in catalog(s.models_file, s.model_backend).available_models(None)}
    return lambda role: schema.get(role, ())


def model_reasoning(s: AgentSettings) -> Callable[[str], ReasoningSpec | None]:
    """Rol → modelin düşünme yeteneği (RE; inference `available_models`, studio'nun kayıtta denetlediği liste):
    asistanın seviyesi çağrıda bununla temizlenir; yeteneği olmayan ya da asistana kapalı rolde None."""
    specs = {m.role: m.reasoning for m in catalog(s.models_file, s.model_backend).available_models(None)}
    return lambda role: specs.get(role)


def model_vision(s: AgentSettings) -> Callable[[str], VisionSpec | None]:
    """Rol → modelin resim girdisi (GR; inference `available_models`): asistan yolunda resimli istek bununla
    denetlenir (görmesiz ya da asistana kapalı rolde None → 422 `image_input_unsupported`)."""
    specs = {m.role: m.vision for m in catalog(s.models_file, s.model_backend).available_models(None)}
    return lambda role: specs.get(role)


def vision_by_name(models: ModelCatalog) -> Callable[[str], VisionSpec | None]:
    """Dışarıya görünen model adı → resim girdisi (GR; düz model yolu): müşteri sohbet rollerinin adı
    (`available_models`, rol takma adı dahil); öteki ad None (resimli istek 422, arızada kapalı)."""
    specs = {m.name: m.vision for m in models.available_models(None)}
    return lambda name: specs.get(name)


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
    return RunService(PgRunStore(state.sessions, jobs, PgIdempotency), handle,
                      PgTenantLimits(state.sessions, state.limit_defaults),
                      getattr(state, "file_store", None), getattr(state, "secret_box", None), notify,
                      callers.authenticate, PgRunIdempotency(state.sessions, PgIdempotency), tasks)


def wait_phrases(state: AppState) -> CachedWaitPhrases:
    """Bekleme ifadeleri (göç 0096): süreç başına tek önbellek (kurum başına 60 sn)."""
    if getattr(state, "wait_phrases", None) is None:
        state.wait_phrases = CachedWaitPhrases(PgTenantWaitPhrases(state.sessions, PgAuditLog))
    return state.wait_phrases
