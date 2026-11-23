"""connections `ApiConnections` (ANAYASA §9 sözleşme testi; DZ3 A1): REST API bağlantıları (ADR-051). Aynı gerçek
servis (`ApiConnectionsService` + açılış saga'sının adımları) iki dünyada:
- sahte: `FakeWorld` kapsamı (`FakeMcp`, `FakeApiConnections`, `FakeIdempotency`, `FakeAudit`) + `FakeApiBridge`;
- gerçek: `PgTenantScope` (RLS) + `HttpApiBridge` → api-bridge'in kendi FastAPI uygulaması (`apps.api_bridge.main
  .create_app`) süreç içi `httpx.ASGITransport` (servis belirteciyle) → gerçek `BridgeService` (`PgApiStore` sırrı
  Postgres'ten okuyup portalla aynı `LocalCrypto` ile çözer, `PgTenantLimits`, `HttpApiCaller`). Yalnızca müşterinin
  REST API'si ve spec adresi `httpx.MockTransport` (köprünün kendi test düzeni, tests/modules/connections/test_bridge.py).
LiteLLM MCP yönetimi dış bileşen: iki tarafta `FakeMcpGateway` (canlısı tests/live/test_mcp_server_idempotent_live.py).

Kullanıcı tarafı — portal REST API ekranı şuna dayanır:
- önizleme kaydetmez: spec metninden, adresinden (köprü indirir; indirilemezse `api_spec_fetch_failed` 422) ya da elle
  uçlardan (boş / fazla `api_spec_invalid` 422) işlemler;
- bağlama açılış saga'sıyla: LiteLLM sunucusu köprünün bağlantı adresi ve bağlantı belirteciyle (bearer) kurulur,
  bağlantı `pending` (operatör onayı), `ready`; aynı anahtar → aynı bağlantı; seçimde olmayan işlem ve sınıfı genişletme
  `api_spec_invalid` 422, hatalı kimlik `validation_error` 422, aynı ad `mcp_connection_exists` 409; geçit yoksa
  `gateway_unavailable` 502 ve satır kalmaz;
- ayrıntı kimlik türü, adı ve işlemler (sır yok); kimlik yenilenir; deneme yalnızca okuma işlemi (`api_call_invalid`
  422), olmayan işlem / bağlantı `not_found` 404; sır köprüde çözülür ve müşteri API'sine kimlik başlığıyla gider;
- başka kurumun bağlantısı `not_found` 404; yönetim `connections.manage` ister (403).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from uuid import uuid4

import httpx
import pytest

from apps.api_bridge.main import create_app
from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.connections.adapters.http_api_bridge import HttpApiBridge
from modules.connections.adapters.http_caller import HttpApiCaller
from modules.connections.adapters.openapi_reader import OpenApiSpecReader
from modules.connections.adapters.pg_bridge_store import PgApiStore
from modules.connections.contract import ApiConnections, ApiSource
from modules.connections.services.api_connections_service import ApiConnectionsService
from modules.connections.services.bridge import BridgeService
from modules.connections.services.provisioning import ConnectionProvisioning
from modules.platform.adapters.pg_limits import PgTenantLimits
from tests.contracts.conftest import DEFAULTS
from tests.contracts.connections.fakes import FakeApiBridge, FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import BOX, StepResults, audited, code, made

BASE = "https://ik.firma.com.tr/api"
SPEC_URL = "https://spec.firma.com.tr/openapi.json"
SPEC = json.dumps({"openapi": "3.0.0", "info": {"title": "İK API", "version": "2.1"}, "paths": {
    "/izin/{no}": {"get": {"operationId": "izin_bakiyesi", "parameters": [{"name": "no", "in": "path"}],
                           "summary": "Personel numarasına göre kalan yıllık izin gününü getirir"}},
    "/talepler": {"post": {"operationId": "talep_olustur", "summary": "Personel adına yeni bir izin talebi oluşturur",
                           "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}}}}}})
MANUAL = ({"method": "get", "path": "/stok", "name": "stok",
           "description": "Depodaki ürünlerin güncel stok miktarını listeler ve döndürür."},)
SECRET, PORTAL_TOKEN = "k" * 40, "p" * 32


@dataclass
class World:
    service: ApiConnections
    gateway: FakeMcpGateway
    bridge: object
    seen: list                       # müşteri API'sine giden istekler (yalnızca gerçek köprüde)


def customer(seen: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if str(request.url) == SPEC_URL:
            return httpx.Response(200, text=SPEC, headers={"content-type": "application/json"})
        if request.url.path == "/api/izin/1001":
            return httpx.Response(200, json={"kalan": 14})
        return httpx.Response(404, text="yok")
    return httpx.MockTransport(handler)


@pytest.fixture
async def world(scope):
    gateway, seen = FakeMcpGateway(), []
    if scope.fake:
        bridge = FakeApiBridge()
        bridge.specs[SPEC_URL] = SPEC
        http = None
    else:
        app = create_app()                       # yaşam döngüsü koşmaz: köprü servisi testte kurulur
        outbound = httpx.AsyncClient(transport=customer(seen))
        app.state.bridge = BridgeService(PgApiStore(scope.sessions, BOX), HttpApiCaller(outbound),
                                         PgTenantLimits(scope.sessions, DEFAULTS))
        app.state.bridge_secret, app.state.service_tokens = SECRET, {"portal-api": (PORTAL_TOKEN, None)}
        http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app))
        bridge = HttpApiBridge(http, "http://api-bridge:8500", SECRET, PORTAL_TOKEN, timeout_s=30.0)
    provisioning = ConnectionProvisioning(scope.scope, gateway, {}, BOX, bridge)
    service = ApiConnectionsService(scope.scope, bridge, FakeResolver(), BOX, StepResults(scope, provisioning),
                                    OpenApiSpecReader())
    yield World(service, gateway, bridge, seen)
    if http is not None:
        await http.aclose()


def _connect(svc: ApiConnections, actor, name: str, **kw):
    fields = {"base_url": BASE, "auth": "api_key_header", "auth_name": "X-API-Key", "secret": " gizli ",
              "source": ApiSource("openapi", spec_text=SPEC), "selected": None, "kinds": {}, "context": None,
              "user_id": None} | kw
    return svc.connect(actor, name=name, **fields)


async def test_preview(scope, world):
    owner, svc = scope.actor(), world.service
    by_url = await svc.preview(owner, ApiSource("openapi", spec_url=SPEC_URL))               # köprü indirir
    assert [(o.name, o.kind) for o in by_url.operations] == [("izin_bakiyesi", "read"), ("talep_olustur", "write")]
    assert (by_url.title, by_url.version) == ("İK API", "2.1")
    assert [o.name for o in (await svc.preview(owner, ApiSource("manual", manual=MANUAL))).operations] == ["stok"]
    for source, expected in ((ApiSource("openapi", spec_url="https://spec.firma.com.tr/yok.json"),
                              ("api_spec_fetch_failed", 422)),
                             (ApiSource("manual"), ("api_spec_invalid", 422)),
                             (ApiSource("openapi"), ("api_spec_invalid", 422)),
                             (ApiSource("graphql"), ("validation_error", 422))):
        with pytest.raises(AppError) as e:
            await svc.preview(owner, source)
        assert code(e) == expected
    with pytest.raises(AppError) as e:
        await svc.preview(scope.actor(role=Role.MEMBER, subject="kc-uye"), ApiSource("manual", manual=MANUAL))
    assert code(e) == ("forbidden", 403)


async def test_connect_detail_try_and_credentials(scope, world):
    owner, svc, gw = scope.actor(), world.service, world.gateway
    key, name = f"k-{uuid4().hex}", f"İK REST {uuid4().hex[:8]}"
    async with made(scope) as m:
        c = await _connect(svc, owner, name, kinds={"izin_bakiyesi": "read"}, idempotency_key=key)
        m.track(scope.acme, c.id)
        assert (c.kind, c.status, c.provision_status, c.server_id, c.url) == ("api", "pending", "ready", str(c.id),
                                                                              BASE)
        server = gw.servers[str(c.id)]                       # LiteLLM → köprü: bağlantı adresi ve belirteci
        assert (server["url"], server["auth"], server["secret"]) == (
            world.bridge.connection_url(scope.acme, c.id), "bearer", world.bridge.connection_token(scope.acme, c.id))
        assert (await _connect(svc, owner, name, kinds={"izin_bakiyesi": "read"}, idempotency_key=key)).id == c.id
        assert [a for a, _ in await audited(scope, scope.acme, str(c.id))] == ["mcp.requested"]

        detail = await svc.detail(owner, c.id)
        assert (detail.connection.id, detail.auth, detail.auth_name, detail.source, detail.spec_title,
                detail.spec_version) == (c.id, "api_key_header", "X-API-Key", "openapi", "İK API", "2.1")
        assert [o.name for o in detail.operations] == ["izin_bakiyesi", "talep_olustur"]

        text, error = await svc.try_operation(owner, c.id, "izin_bakiyesi", {"no": "1001"})
        assert '"kalan": 14' in text and error is False
        if not scope.fake:                                    # sır köprüde çözüldü, başlıkta gitti
            assert world.seen[-1].headers["X-API-Key"] == "gizli" and "gizli" not in str(world.seen[-1].url)
        for op, expected in (("talep_olustur", ("api_call_invalid", 422)), ("yok", ("not_found", 404))):
            with pytest.raises(AppError) as e:
                await svc.try_operation(owner, c.id, op, {})
            assert code(e) == expected

        updated = await svc.update_credentials(owner, c.id, "bearer", "yok-sayilir", " yeni-belirtec ")
        assert updated.id == c.id and (await svc.detail(owner, c.id)).auth_name is None
        await svc.try_operation(owner, c.id, "izin_bakiyesi", {"no": "1001"})
        if not scope.fake:
            assert world.seen[-1].headers["Authorization"] == "Bearer yeni-belirtec"
        assert [a for a, _ in await audited(scope, scope.acme, str(c.id))][-1] == "mcp.credentials_updated"

        globex = scope.actor(scope.globex)
        for call in (lambda: svc.detail(globex, c.id), lambda: svc.try_operation(globex, c.id, "izin_bakiyesi", {}),
                     lambda: svc.update_credentials(globex, c.id, "none", None, None),
                     lambda: svc.detail(owner, uuid4())):
            with pytest.raises(AppError) as e:
                await call()
            assert code(e) == ("not_found", 404)


async def test_connect_refusals_and_compensation(scope, world):
    owner, svc, gw = scope.actor(), world.service, world.gateway
    async with made(scope) as m:
        taken = await _connect(svc, owner, f"Alınmış {uuid4().hex[:8]}", source=ApiSource("manual", manual=MANUAL))
        m.track(scope.acme, taken.id)
        for kw, expected in (({"selected": ["yok_islem"]}, ("api_spec_invalid", 422)),
                             ({"kinds": {"talep_olustur": "read"}}, ("api_spec_invalid", 422)),   # genişletme
                             ({"selected": []}, ("api_spec_invalid", 422)),
                             ({"auth": "basic", "secret": "ikinoktayok"}, ("validation_error", 422)),
                             ({"auth": "api_key_header", "auth_name": "Cookie"}, ("validation_error", 422)),
                             ({"auth": "bearer", "secret": None}, ("validation_error", 422)),
                             ({"name": taken.name}, ("mcp_connection_exists", 409))):
            fields = {"name": f"Hatalı {uuid4().hex[:8]}"} | kw
            with pytest.raises(AppError) as e:
                await _connect(svc, owner, **fields)
            assert code(e) == expected

        gw.down, name = True, f"Düşen {uuid4().hex[:8]}"
        with pytest.raises(AppError) as e:
            await _connect(svc, owner, name)
        assert code(e) == ("gateway_unavailable", 502)
        async with scope.scope(scope.acme) as uow:
            assert name not in {c.name for c in await uow.mcp.list()}                    # telafi: satır yok
        assert str(taken.id) in gw.servers and len(gw.servers) == 1
