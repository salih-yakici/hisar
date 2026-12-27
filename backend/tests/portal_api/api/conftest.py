"""portal-api HTTP testleri için ortak fikstürler: tüm port'lar bellek içi sahte."""
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from apps.portal_api import dependencies as deps
from apps.portal_api.main import create_app
from apps.portal_api.wiring import conversations as conversations_wiring
from apps.portal_api.wiring import platform as platform_wiring
from hisar_core.config import INFRA_DIR
from hisar_core.crypto import LocalCrypto
from hisar_core.secretbox import SecretBox
from modules.conversations.services.image_upload import ImageIntake
from modules.platform.services.login import SingleRealm
from modules.voice.adapters.yaml_voices import load_presets
from tests.contracts.connections.fakes import FakeJobResults, FakeMcpGateway, FakeResolver
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeImageStore, FakeModelGateway
from tests.contracts.evaluation.fakes import FakeEvalQueue
from tests.contracts.harness.fakes import FakeTaskScheduler, FakeWebhookQueue
from tests.contracts.knowledge.fakes import FakeIngestQueue, FakeObjectStore, FakeSearchGateway
from tests.contracts.platform.fakes import (
    FakeApiKeyGateway,
    FakeChatKeyStore,
    FakeIdentityUsers,
    FakeIdP,
    FakeLoginStateStore,
    FakeNotifier,
    FakeRateLimiter,
    FakeSessionStore,
    FakeTxt,
    FakeUsageSource,
)
from tests.contracts.world import FakeEmbedSessionStore, FakeServiceProbe, FakeWorld

CSRF = {"X-Hisar-CSRF": "1"}
SECRET_BOX = LocalCrypto(SecretBox("t" * 40))      # api-secrets yerine (REST API, OAuth ve MCP kurum sırrı)


@pytest.fixture
def txt():
    return FakeTxt()


# Hazır ses bilgisi (GSS Y9): portal açılışında bileşimin bağladığı gibi deponun ses kataloğundan, kayıt defteri hazır
VOICE_PRESETS = load_presets(INFRA_DIR.parent / "catalog" / "voices", "voxcpm", registry=True)


@pytest.fixture
def world():
    w = FakeWorld()
    w.voice_presets = VOICE_PRESETS
    return w


@pytest.fixture
def idp(world):
    return FakeIdP(world)          # kurum üyesi kurum realm'inden girer (YT1)


@pytest.fixture
def sessions():
    return FakeSessionStore()


@pytest.fixture
def identities():
    return FakeIdentityUsers()


@pytest.fixture
def gateway():
    return FakeApiKeyGateway()


@pytest.fixture
def store():
    return FakeObjectStore()


@pytest.fixture
def queue(world):
    return FakeIngestQueue(world)


@pytest.fixture
def eval_queue(world):
    return FakeEvalQueue(world)


@pytest.fixture
def webhook_queue(world):
    return FakeWebhookQueue(world)


@pytest.fixture
def search():
    return FakeSearchGateway()


@pytest.fixture
def assistants(gateway):
    return FakeAssistantGateway(gateway)


@pytest.fixture
def chat_keys():
    return FakeChatKeyStore()


@pytest.fixture
def usage():
    return FakeUsageSource()


@pytest.fixture
def embed_sessions():
    return FakeEmbedSessionStore()


@pytest.fixture
def mcp_gw():
    return FakeMcpGateway()


@pytest.fixture
def api_bridge():
    from tests.contracts.connections.fakes import FakeApiBridge
    return FakeApiBridge()


@pytest.fixture
def job_results(world, mcp_gw, api_bridge, request):
    """Bağlantı açma saga'sı (DZ3 A3): bekleme anında iş akışının adımları süreç içinde koşar."""
    from modules.connections.services.provisioning import ConnectionProvisioning
    holder: dict = {}
    results = FakeJobResults(world, lambda: ConnectionProvisioning(world, mcp_gw, holder["catalog"], SECRET_BOX,
                                                                   api_bridge))
    results.holder = holder                               # client fikstürü katalog yüklenince doldurur
    return results


@pytest.fixture
def resolver():
    return FakeResolver()


@pytest.fixture
def limiter():
    return FakeRateLimiter()


@pytest.fixture
def sandbox_files():
    from tests.contracts.sandbox.fakes import FakeSandboxFiles
    return FakeSandboxFiles()


@pytest.fixture
def image_store():
    """Sohbet resmi deposu (GR); testin görme kenarı `IMAGE_SIDE` (yerel katalogda görme modeli yok)."""
    return FakeImageStore()


IMAGE_SIDE = 64


@pytest.fixture
def notifier():
    return FakeNotifier()


@pytest.fixture
def market():
    """MP adım 3: bellek içi katalog deposu + kısıtlar (pazaryeri kurumda açık); servis gerçek."""
    from tests.contracts.marketplace.fakes import FakeMarketplaceLimits, FakeMarketplaceStore
    return FakeMarketplaceStore(), FakeMarketplaceLimits()


@pytest.fixture
def marketplace(market):
    from modules.marketplace.services.catalog import MarketplaceService
    from tests.contracts.harness.fakes import FakeContextValidator
    return MarketplaceService(*market, FakeContextValidator())


@pytest.fixture
def sandbox_store():
    """M1 adım 2: izin listesi sandbox modülünde; servis gerçek, depo bellek içi (denetim kaydı `audit`'te)."""
    from tests.contracts.sandbox.fakes import FakeDomainStore
    return FakeDomainStore()


@pytest.fixture
def sandbox_domains(sandbox_store, world):
    from modules.sandbox.services.domains import SandboxDomainsService

    class Limits:                                         # kurumun sınırı testte world.sandbox_domains_max
        async def get(self, tenant_id, limit):
            return getattr(world, "sandbox_domains_max", 50)
    return SandboxDomainsService(sandbox_store, Limits())


@pytest.fixture
async def client(world, idp, sessions, identities, gateway, store, queue, search, limiter, assistants, chat_keys, usage,
                 embed_sessions, mcp_gw, resolver, eval_queue, notifier, txt, sandbox_files,
                 webhook_queue, api_bridge, marketplace, sandbox_domains, job_results, image_store):
    app = create_app()
    login_states = FakeLoginStateStore()
    app.dependency_overrides.update({
        platform_wiring.get_identity_provider: lambda: SingleRealm(idp),        # portalda realm başına; testte tek sahte realm
        deps.get_session_store: lambda: sessions,
        platform_wiring.get_login_state_store: lambda: login_states,
        deps.get_rate_limiter: lambda: limiter,
        platform_wiring.get_directory: lambda: world,
        deps.get_scope: lambda: world,
        deps.get_library: lambda: world,
        platform_wiring.get_identity_users: lambda: identities,
        deps.get_api_key_gateway: lambda: gateway,
        deps.get_object_store: lambda: store,
        deps.get_ingest_queue: lambda: queue,
        deps.get_search_gateway: lambda: search,
        deps.get_assistant_gateway: lambda: assistants,
        deps.get_model_gateway: lambda: FakeModelGateway(assistants),
        deps.get_chat_key_store: lambda: chat_keys,
        deps.get_usage_source: lambda: usage,
        deps.get_service_probe: lambda: FakeServiceProbe(),
        deps.get_embed_session_store: lambda: embed_sessions,
        deps.get_mcp_gateway: lambda: mcp_gw,
        deps.get_host_resolver: lambda: resolver,
        platform_wiring.get_notifier: lambda: notifier,
        platform_wiring.get_txt_resolver: lambda: txt,
        deps.get_sandbox_files: lambda: sandbox_files,
        deps.get_image_store: lambda: image_store,
        conversations_wiring.get_image_intake: lambda: ImageIntake(image_store, app.state.image_cleaner, IMAGE_SIDE),
        deps.get_api_bridge: lambda: api_bridge,
        deps.get_api_secret_box: lambda: SECRET_BOX,
        deps.get_oauth_secret_box: lambda: SECRET_BOX,
        deps.get_job_results: lambda: job_results,
        deps.get_marketplace: lambda: marketplace,
        deps.get_sandbox_domains: lambda: sandbox_domains,
    })
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://api.test") as c,
    ):
        job_results.holder["catalog"] = app.state.mcp_catalog
        yield c


async def sign_in(client, idp, who, next_path="/panel"):
    r = await client.get("/auth/login", params={"next": next_path})
    assert r.status_code == 302
    state = parse_qs(urlparse(r.headers["location"]).query)["state"][0]
    login, _ = idp.authorized[-1]
    return await client.get("/auth/callback", params={"code": idp.issue(who, login.nonce), "state": state})


@pytest.fixture
def scheduler(client):
    """Görev zamanlayıcısı sahtesi (görev, otonomi, tetik, sonuç e-postası ve eylem onayı testleri)."""
    fake = FakeTaskScheduler()
    client._transport.app.dependency_overrides[deps.get_task_scheduler] = lambda: fake  # type: ignore[attr-defined]
    return fake
