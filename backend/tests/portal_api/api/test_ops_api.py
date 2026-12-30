"""Operatör konsolu HTTP sözleşmesi (ADR-029, Y2): giriş rol + ikinci etken ister, işlemler CLI ile aynı
sağlama servisinden geçer, denetim kaydında kişiye bağlı operatör görünür, müşteri portalında bu yollar yok."""
import tomllib
from copy import deepcopy
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest

from apps.shared.views.assistant_health_service import AssistantHealthService
from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.config import INFRA_DIR
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.domain.catalog import parse
from modules.inference.services.pricing_service import PricingService
from modules.platform.contract import TenantStatus
from modules.platform.domain.login import IdentityClaims
from modules.platform.services.login import LoginService, SingleRealm
from modules.platform.services.login_policies import OperatorOnly
from modules.platform.services.ops_console import OpsConsoleService
from modules.platform.services.provisioning import ProvisioningService
from tests.contracts.connections.fakes import FakeResolver
from tests.contracts.harness.fakes import FakeGateProbe
from tests.contracts.inference.fakes import FakeModelDeployments, FakeModelPriceLog
from tests.contracts.platform.fakes import (
    FakeApiKeyGateway,
    FakeIdP,
    FakeLock,
    FakeLoginStateStore,
    FakeRateLimiter,
    FakeSessionStore,
    FakeSsoIdentity,
    FakeTeams,
    FakeTenantRealms,
    FakeUsageSource,
)
from tests.contracts.world import FakeWorld

CSRF = {"X-Hisar-CSRF": "1"}


class FakeOpsDirectory:
    """hisar_ops görünümü: dizin satırları + sayılar (içerik yok)."""

    def __init__(self, world: FakeWorld, teams: FakeTeams) -> None:
        self._w, self._teams = world, teams

    async def list(self, status=None):
        return [{"tenant_id": t.id, "slug": t.slug, "status": t.status.value, "name": t.name,
                 "requester_email_domain": "kurum.test", "created_at": datetime(2026, 10, 1, tzinfo=UTC)}
                for t in self._w.tenants.values() if status is None or t.status is status]

    async def stats(self):
        from modules.platform.domain.billing import Billing

        billing = getattr(self._w, "billing", {})
        return [{"tenant_id": tid, "litellm_team_id": self._teams.teams.get(tid), "n_users": len(users),
                 "n_collections": 0, "n_documents": 3, "n_assistants": 1, "last_activity": None,
                 "price_factor": billing.get(tid, Billing()).price_factor,
                 "monthly_budget": billing.get(tid, Billing()).monthly_budget}
                for tid, users in self._w.users.items()]

    async def assistant_health(self, since):
        return getattr(self._w, "ops_health_rows", [])

    async def sso_queue(self):
        return [{"tenant_id": tid, "protocol": c.protocol.value, "provider": c.provider.value, "domain": c.domain,
                 "status": c.status.value, "live": c.live, "enabled": c.enabled, "submitted_by": c.submitted_by,
                 "submitted_at": c.submitted_at, "updated_at": c.updated_at}
                for tid, (c, _) in self._w.sso.items() if c.status.value == "submitted" or c.live]

    async def set_billing(self, tenant_id, billing, actor):
        self._w.billing = {**getattr(self._w, "billing", {}), tenant_id: billing}
        self._w.audit.append((tenant_id, "tenant.billing_changed", None, {"by": actor}))


class FakeMcpQueue:
    async def pending(self):
        return []

    async def tenant_of(self, connection_id):
        return None


@pytest.fixture
def parts():
    return FakeWorld(), FakeTeams(), FakeIdP(), FakeSessionStore()


@pytest.fixture
async def client(parts, monkeypatch):
    from apps.ops_api import dependencies as deps
    from apps.ops_api.config import get_ops_settings

    for name in ("KC_OPS_CLIENT_SECRET", "LITELLM_MASTER_KEY"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("OPS_DATABASE_URL", "postgresql+psycopg://x:y@localhost:1/x")
    monkeypatch.setenv("OPS_REDIS_URL", "redis://ops:x@localhost:1/0")
    monkeypatch.setenv("OPS_URL", "http://ops.test")
    get_ops_settings.cache_clear()
    from apps.ops_api.main import create_ops_app

    world, teams, idp, sessions = parts
    app = create_ops_app(sync_models=False)
    auth = LoginService(SingleRealm(idp), sessions, FakeLoginStateStore(), FakeRateLimiter(), 10, OperatorOnly())
    provisioning = ProvisioningService(world, world, FakeTenantRealms(), teams, FakeLock(),
                                       {Limit.ACTIVE_TENANTS: 50})
    keys = FakeApiKeyGateway()
    keys.month_spend = 10.0
    console = OpsConsoleService(provisioning, FakeOpsDirectory(world, teams), FakeMcpQueue(), None,
                                FakeUsageSource(), teams=teams, keys=keys)
    pricing = PricingService(catalog(INFRA_DIR / "models.toml", "ollama"), FakeModelPriceLog(), FakeModelDeployments())
    app.state.test_pricing = pricing
    from apps.ops_api.views.health import OpsHealthService
    from apps.shared.views.assistant_health import HealthThresholds
    health = OpsHealthService(FakeOpsDirectory(world, teams), AssistantHealthService(world, 90, lambda: CLOCK), HealthThresholds())
    from hisar_core.limits import load_defaults, load_hints
    from modules.platform.services.ops_limits import OpsLimitsService
    limits = OpsLimitsService(FakeOpsDirectory(world, teams), world, load_defaults(INFRA_DIR / "limits.toml"),
                              provisioning, model_context=16384, hints=load_hints(INFRA_DIR / "limits.toml"))
    from modules.platform.services.ops_sso import OpsSsoService
    app.state.test_kc = FakeSsoIdentity()
    sso = OpsSsoService(FakeOpsDirectory(world, teams), world, app.state.test_kc, FakeResolver())
    app.dependency_overrides[deps.get_ops_sso] = lambda: sso
    from apps.ops_api.views.capacity import OpsCapacityService
    app.state.test_gate = gate = FakeGateProbe()
    capacity = OpsCapacityService(FakeOpsDirectory(world, teams), world, gate)
    app.dependency_overrides[deps.get_ops_capacity] = lambda: capacity
    app.dependency_overrides.update({deps.get_ops_auth_service: lambda: auth, deps.get_ops_console: lambda: console,
                                     deps.get_pricing: lambda: pricing, deps.get_ops_health: lambda: health,
                                     deps.get_ops_limits: lambda: limits})
    from modules.studio.services.template_catalog import TemplateCatalogService
    from tests.contracts.studio.fakes import FakeTemplateCatalogStore
    from tests.modules.studio.test_template_catalog import BUILTIN
    app.state.test_catalog_store = catalog_store = FakeTemplateCatalogStore()
    app.dependency_overrides[deps.get_template_catalog] = \
        lambda: TemplateCatalogService(catalog_store, BUILTIN, frozenset(), 6, catalog_store.tenant_map)
    from modules.voice.contract import CentralInput
    from modules.voice.services.central_lexicon_service import CentralLexiconService
    from tests.contracts.voice.fakes import FakeCentralLexiconStore
    app.state.test_central = central = FakeCentralLexiconStore([CentralInput("POS", "pos")])
    from modules.studio.services.wait_phrases import CentralWaitPhrasesService
    from tests.contracts.studio.fakes import FakeCentralWaitPhrases
    app.state.test_wait = wait = FakeCentralWaitPhrases()
    app.dependency_overrides[deps.get_central_wait_phrases] = lambda: CentralWaitPhrasesService(wait)
    app.dependency_overrides[deps.get_central_lexicon] = lambda: CentralLexiconService(central)
    async with app.router.lifespan_context(app), \
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ops.test") as c:
        yield c
    get_ops_settings.cache_clear()


def _operator(roles=("platform-operator",), amr=("pwd", "otp")) -> IdentityClaims:
    return IdentityClaims("kc-op", "nobetci@hisar.test", True, idp_session_id="sid-op", id_token="idtok-op",
                          roles=roles, amr=amr)


async def _login(client, idp, who: IdentityClaims) -> httpx.Response:
    r = await client.get("/auth/login")
    assert r.status_code == 302
    login, _ = idp.authorized[-1]
    return await client.get("/auth/callback", params={"code": idp.issue(who, login.nonce), "state": login.oidc_state})


async def test_login_requires_operator_role_and_second_factor(client, parts):
    _, _, idp, _ = parts
    assert (await client.get("/ops/applications")).status_code == 401
    r = await _login(client, idp, _operator(roles=()))                    # müşteri hesabı / rolsüz
    assert (r.status_code, r.headers["location"]) == (302, "http://ops.test/ops/login?error=operator_required")
    r = await _login(client, idp, _operator(amr=("pwd",)))               # OTP'siz (SSO çerezi vb.)
    assert (r.status_code, r.headers["location"]) == (302, "http://ops.test/ops/login?error=mfa_required")
    assert "hisar_ops_session" not in r.headers.get("set-cookie", "")
    r = await _login(client, idp, _operator())
    assert r.status_code == 302 and r.headers["location"] == "http://ops.test/ops"
    cookie = r.headers["set-cookie"]
    assert "hisar_ops_session=" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert (await client.get("/ops/me")).json()["email"] == "nobetci@hisar.test"


async def test_catalog_editor_enters_console_but_not_tenant_limit_or_price_routes(client, parts):
    """SK: katalog editörü aynı giriş kuralıyla (rol + OTP) konsola girer; kurum, kısıt, fiyat, araç uçları kapalı."""
    world, _, idp, _ = parts
    world.add_tenant("acme")
    r = await _login(client, idp, _operator(roles=("catalog-editor",), amr=("pwd",)))
    assert r.headers["location"].endswith("error=mfa_required")
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    assert (await client.get("/ops/me")).json()["roles"] == ["catalog-editor"]
    for path in ("/ops/applications", "/ops/tenants", "/ops/tenants/acme", "/ops/tools"):
        r = await client.get(path)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "operator_role_required"), path
    r = await client.post("/ops/tenants/acme/suspend", json={"reason": "Ödeme gecikti"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "operator_role_required")
    await _login(client, idp, _operator(roles=("platform-operator", "offline_access")))
    assert (await client.get("/ops/me")).json()["roles"] == ["platform-operator"]       # realm'in öteki rolleri girmez
    assert (await client.get("/ops/tenants")).status_code == 200


async def test_catalog_editor_uploads_yaml_publishes_and_withdraws(client, parts):
    """SK adım 3: katalog editörü YAML taslağı yükler, seçili kuruma yayımlar, geri çeker; işlem kaydında kişisel
    kimlik; müşteri hesabı ve CSRF'siz istek giremez."""
    _, _, idp, _ = parts
    assert (await client.get("/ops/templates")).status_code == 401
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    yaml_text = ("slug: satin-alma\nname: Satın alma\ndescription: Teklifler\nmodel: strong\n"
                 "tools: [search_documents]\nsystem_prompt: Kısa cevap ver.\nexample_questions: ['Teklif ne?']\n")
    assert (await client.post("/ops/templates/draft", json={"yaml": yaml_text})).status_code == 403    # CSRF
    r = await client.post("/ops/templates/draft", json={"yaml": "slug: [kırık"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "template_invalid")
    r = await client.post("/ops/templates/draft", json={"yaml": yaml_text}, headers=CSRF)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "draft" and d["card"]["name"] == "Satın alma" and "slug: satin-alma" in d["draft_yaml"]
    r = await client.post("/ops/templates/satin-alma/publish", json={"audience": "selected", "tenants": ["acme"]},
                          headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["latest_version"], r.json()["audience_tenants"]) == (1, ["acme"])
    rows = {x["slug"]: x for x in (await client.get("/ops/templates")).json()}
    assert rows["satin-alma"]["status"] == "published" and rows["general-document"]["source"] == "builtin"
    r = await client.post("/ops/templates/draft", json={"yaml": yaml_text, "document": {}}, headers=CSRF)
    assert r.status_code == 422                                                       # ikisinden yalnızca biri
    form = {**d["draft"], "name": "Satın alma (form)"}
    r = await client.post("/ops/templates/draft", json={"document": form}, headers=CSRF)
    assert (r.json()["card"]["name"], r.json()["unpublished_changes"]) == ("Satın alma (form)", True)
    r = await client.post("/ops/templates/draft", json={"document": {**form, "retrieval_mode": "routed"}}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "template_invalid")      # kalkan kip (AHD): formda 422
    r = await client.post("/ops/templates/draft", json={"yaml": yaml_text + "retrieval_mode: routed\n"}, headers=CSRF)
    assert (r.status_code, r.json()["draft"]["retrieval_mode"]) == (200, "auto")        # eski dosya `auto` okunur
    r = await client.post("/ops/templates/satin-alma/withdraw", json={"reason": "Kategori yanlış"}, headers=CSRF)
    assert r.json()["status"] == "withdrawn"
    events = r.json()["events"]
    assert [e["action"] for e in events] == ["withdrawn", "draft_saved", "draft_saved", "published",
                                             "draft_saved"]
    assert {e["actor"] for e in events} == {"ops:nobetci@hisar.test"}


async def test_template_card_fields_in_draft_and_listed_rejected(client, parts):
    """SGT: taslak kartı `how_it_works` / `data_note` alanlarını gösterir; `listed` yalnızca dosya kataloğunda
    (`listed: false` de 422)."""
    _, _, idp, _ = parts
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    base = "slug: satin-alma\nname: Satın alma\ndescription: Teklifler\nmodel: strong\ntools: []\nsystem_prompt: Kısa.\n"
    card = "how_it_works: [{text: Teklifleri okur}, {text: Rapor, optional: true}]\ndata_note: PDF teklifler\n"
    r = await client.post("/ops/templates/draft", json={"yaml": base + card}, headers=CSRF)
    assert r.status_code == 200, r.text
    c = r.json()["card"]
    assert (c["listed"], c["data_note"], [s["optional"] for s in c["how_it_works"]]) == (True, "PDF teklifler",
                                                                                         [False, True])
    r = await client.post("/ops/templates/draft", json={"yaml": base + "listed: false\n"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "template_invalid")


async def test_catalog_editor_manages_the_central_lexicon(client, parts):
    """Merkezi sözlük (ADR-088 ek): katalog editörü listeler, ekler, düzenler, siler; çakışma 409, işlem kaydında
    kişisel kimlik; oturumsuz ve CSRF'siz istek giremez."""
    _, _, idp, _ = parts
    assert (await client.get("/ops/voice/lexicon")).status_code == 401
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    assert [e["term"] for e in (await client.get("/ops/voice/lexicon")).json()] == ["POS"]
    body = {"term": "rica", "reading": "ridja", "case_sensitive": False, "stem": True, "domain": "word"}
    assert (await client.post("/ops/voice/lexicon", json=body)).status_code == 403             # CSRF
    r = await client.post("/ops/voice/lexicon", json=body, headers=CSRF)
    assert r.status_code == 201, r.text
    created = r.json()
    assert (created["stem"], created["updated_by"]) == (True, "ops:nobetci@hisar.test")
    r = await client.post("/ops/voice/lexicon", json={**body, "term": "RICA"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "central_term_exists")
    r = await client.post("/ops/voice/lexicon", json={**body, "term": "x", "domain": "spor"}, headers=CSRF)
    assert r.status_code == 422
    r = await client.post("/ops/voice/lexicon", json={**body, "term": "y", "domain": "kelime"}, headers=CSRF)
    assert r.status_code == 422                                                     # eski Türkçe değer (DZ5 12a-2)
    r = await client.put(f"/ops/voice/lexicon/{created['id']}", json={**body, "reading": "ridca"}, headers=CSRF)
    assert r.json()["reading"] == "ridca"
    assert (await client.delete(f"/ops/voice/lexicon/{created['id']}", headers=CSRF)).status_code == 204
    events = client._transport.app.state.test_central.events
    assert [(a, t) for a, t, _ in events] == [("added", "rica"), ("updated", "rica"), ("removed", "rica")]


async def test_catalog_editor_updates_central_wait_phrases(client, parts):
    """Bekleme ifadeleri (göç 0096): katalog editörü merkezi varsayılanı günceller; araç türünde durum satırı zorunlu,
    ses türünde yok sayılır; işlem kaydında kişisel kimlik."""
    _, _, idp, _ = parts
    assert (await client.get("/ops/wait-phrases")).status_code == 401
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    rows = (await client.get("/ops/wait-phrases")).json()
    assert rows[0]["kind"] == "documents" and len(rows) == 11
    r = await client.put("/ops/wait-phrases/documents", json={"status": "Belgelerde arıyor…",
                                                              "phrases": ["Belgelere bakıyorum."]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "Belgelerde arıyor"
    assert r.json()["updated_by"] == "ops:nobetci@hisar.test"
    r = await client.put("/ops/wait-phrases/documents", json={"status": "", "phrases": ["x"]}, headers=CSRF)
    assert r.status_code == 422
    r = await client.put("/ops/wait-phrases/silence", json={"status": "yok", "phrases": ["Orada mısınız?"]},
                         headers=CSRF)
    assert r.json()["status"] is None
    assert (await client.put("/ops/wait-phrases/spor", json={"phrases": ["x"]}, headers=CSRF)).status_code == 422


async def test_approve_reject_suspend_through_provisioning_with_personal_audit(client, parts):
    world, teams, idp, _ = parts
    pending = world.add_tenant("basvuru", status=TenantStatus.PENDING_APPROVAL, requested_by="kc-b")
    world.add_user(pending, "kc-b", role=Role.OWNER)
    other = world.add_tenant("ikinci", status=TenantStatus.PENDING_APPROVAL, requested_by="kc-c")
    world.add_user(other, "kc-c", role=Role.OWNER)
    await _login(client, idp, _operator())

    apps = (await client.get("/ops/applications")).json()
    assert [a["slug"] for a in apps] == ["basvuru", "ikinci"] and apps[0]["requester_domain"] == "kurum.test"
    assert (await client.post("/ops/applications/basvuru/approve")).status_code == 403          # CSRF yok
    r = await client.post("/ops/applications/basvuru/approve", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "active"
    assert world.tenants[pending.id].status is TenantStatus.ACTIVE and pending.id in teams.teams

    r = await client.post("/ops/applications/ikinci/reject", json={"reason": "x"}, headers=CSRF)
    assert r.status_code == 422                                                                # gerekçe şart
    assert (await client.post("/ops/applications/ikinci/reject", json={"reason": "Kurum doğrulanamadı"},
                              headers=CSRF)).status_code == 204

    r = await client.post("/ops/tenants/basvuru/suspend", json={"reason": "Ödeme gecikti"}, headers=CSRF)
    assert r.status_code == 200 and world.tenants[pending.id].status is TenantStatus.SUSPENDED
    assert (await client.post("/ops/tenants/basvuru/reactivate", headers=CSRF)).status_code == 200

    by = {(a, d.get("by")) for _, a, _, d in world.audit if a.startswith("tenant.")}
    assert ("tenant.activated", "ops:nobetci@hisar.test") in by and ("tenant.rejected", "ops:nobetci@hisar.test") in by


async def test_tenant_list_and_detail_show_counts_and_usage_not_content(client, parts):
    world, teams, idp, _ = parts
    t = world.add_tenant("acme")
    world.add_user(t, "kc-acme", role=Role.OWNER)
    teams.teams[t.id] = "team-acme"
    await _login(client, idp, _operator())
    (row,) = [r for r in (await client.get("/ops/tenants", params={"status": "active"})).json() if r["slug"] == "acme"]
    assert row["users"] == 1 and row["documents"] == 3 and row["usage"]["requests"] == 4
    assert set(row) == {"tenant_id", "slug", "name", "status", "requester_domain", "created_at", "users",
                        "collections", "documents", "assistants", "last_activity", "usage", "price_factor",
                        "monthly_budget", "customer_spend"}
    detail = (await client.get("/ops/tenants/acme")).json()
    assert detail["tenant"]["slug"] == "acme" and len(detail["daily"]) == 30
    assert (await client.get("/ops/tenants/yok")).status_code == 404


async def test_logout_ends_operator_session(client, parts):
    _, _, idp, sessions = parts
    await _login(client, idp, _operator())
    r = await client.post("/auth/logout", headers=CSRF)
    assert r.status_code == 200 and "id_token_hint=idtok-op" in r.json()["logout_url"] and sessions.data == {}


async def test_customer_portal_has_no_operator_routes():
    from apps.portal_api.main import create_app

    paths = {getattr(r, "path", "") for r in create_app().routes}
    assert not any(p.startswith("/ops") for p in paths)


async def test_billing_sets_customer_price_and_list_unit_team_budget(client, parts):
    """ADR-030: kurum fiyatı = liste × çarpan; LiteLLM'e bütçe / çarpan (liste biriminde) yazılır."""
    world, teams, idp, _ = parts
    t = world.add_tenant("acme")
    world.add_user(t, "kc-acme", role=Role.OWNER)
    teams.teams[t.id] = "team-acme"
    await _login(client, idp, _operator())
    body = {"price_factor": 0.8, "monthly_budget": 1000}
    assert (await client.put("/ops/tenants/acme/billing", json=body)).status_code == 403          # CSRF
    r = await client.put("/ops/tenants/acme/billing", json=body, headers=CSRF)
    assert r.status_code == 200 and (r.json()["price_factor"], r.json()["monthly_budget"]) == (0.8, 1000)
    assert teams.budgets["team-acme"] == pytest.approx(1250)                     # 1000 / 0,8 liste biriminde
    detail = (await client.get("/ops/tenants/acme")).json()
    assert detail["tenant"]["customer_spend"] == pytest.approx(detail["tenant"]["usage"]["spend"] * 0.8)
    assert detail["month_spend"] == pytest.approx(8.0)                           # 10 liste × 0,8
    assert ("tenant.billing_changed", "ops:nobetci@hisar.test") in {(a, d.get("by")) for _, a, _, d in world.audit}
    r = await client.put("/ops/tenants/acme/billing", json={"price_factor": 1, "monthly_budget": None}, headers=CSRF)
    assert r.status_code == 200 and teams.budgets["team-acme"] is None                         # sınırsız
    bad = await client.put("/ops/tenants/acme/billing", json={"price_factor": 0, "monthly_budget": None}, headers=CSRF)
    assert bad.status_code == 422


async def test_tools_come_from_config_and_only_http(client, parts, monkeypatch):
    from apps.ops_api.config import get_ops_settings

    _, _, idp, _ = parts
    assert (await client.get("/ops/tools")).status_code == 401
    await _login(client, idp, _operator())
    s = get_ops_settings()
    monkeypatch.setattr(s, "ops_link_mailpit", "")                        # boş = gizli
    monkeypatch.setattr(s, "ops_link_prometheus", "javascript:alert(1)")  # http(s) değil = gizli
    tools = {t["key"]: t["url"] for t in (await client.get("/ops/tools")).json()}
    assert tools["grafana"] == s.ops_link_grafana and "mailpit" not in tools and "prometheus" not in tools


async def test_list_price_change_is_recorded_with_operator_and_pushed_to_gateway(client, parts):
    """ADR-030 eki: konsoldan yeni liste fiyatı → geçmişe operatörle kaydedilir, LiteLLM'e hemen yazılır;
    takma ad (hisar-judge) modelinin fiyatını izler; iç modeller fiyatlanmaz."""
    _, _, idp, _ = parts
    assert (await client.get("/ops/prices")).status_code == 401
    await _login(client, idp, _operator())
    pricing = client._transport.app.state.test_pricing  # type: ignore[attr-defined]
    cat = catalog(INFRA_DIR / "models.toml", "ollama")
    strong = cat.model("strong")

    body = (await client.get("/ops/prices")).json()
    assert body["currency"] == cat.currency
    rows = {m["model"]: m for m in body["models"]}
    assert set(rows) == {m.name for m in cat.models.values() if m.customer}
    assert rows[strong.name]["price_in"] == strong.price_in and rows[strong.name]["last_change"] is None
    assert "hisar-judge" in rows[strong.name]["aliases"]

    change = {"price_in": 55, "price_out": 160, "reason": "2027 fiyat listesi"}
    assert (await client.put(f"/ops/prices/{strong.name}", json=change)).status_code == 403          # CSRF
    r = await client.put(f"/ops/prices/{strong.name}", json=change, headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json()["price_in"] == 55 and r.json()["last_change"]["changed_by"] == "ops:nobetci@hisar.test"
    pushed = {d["model_name"]: d["litellm_params"] for d in pricing._gateway.desired}
    assert pushed[strong.name]["input_cost_per_token"] == pytest.approx(55 / 1e6)
    assert pushed["hisar-judge"]["output_cost_per_token"] == pytest.approx(160 / 1e6)

    await client.put(f"/ops/prices/{strong.name}", json={**change, "price_in": 60}, headers=CSRF)
    history = (await client.get(f"/ops/prices/{strong.name}/history")).json()
    assert [h["price_in"] for h in history] == [60, 55] and history[0]["reason"] == "2027 fiyat listesi"

    for model, payload, code in [
        ("hisar-judge", change, 404),                                   # takma ad ayrı fiyatlanmaz
        ("hisar-yok", change, 404),
        (strong.name, {**change, "price_in": -1}, 422),
        (strong.name, {**change, "reason": "x"}, 422),
    ]:
        r = await client.put(f"/ops/prices/{model}", json=payload, headers=CSRF)
        assert r.status_code == code, (model, payload, r.text)


PLATFORM_TRIAL = "deneme-platform"


def _models_catalog_with_standby_and_retired():
    """vllm kataloğu + beklemedeki (açık strong'un kopyası, ayrı port, payı strong'unki) ve emekli (payı yazılı) model;
    koruma rolü `customer = false` deneme modeline bağlı (pay 0; gerçek katalogda koruma beklemede olabilir, Q4)."""
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    vllm, strong = raw["vllm"]["models"], raw["vllm"]["roles"]["strong"]
    port = max(m.get("port", 0) for m in vllm.values()) + 1
    vllm[PLATFORM_TRIAL] = {"kind": "chat", "customer": False, "context": 8192, "gpu_share": 0.0,
                            "args": ["--language-model-only"],
                            "port": port}
    raw["vllm"]["roles"]["guard"] = PLATFORM_TRIAL
    vllm["yedek-27b"] = deepcopy(vllm[strong]) | {"port": port + 1, "state": "standby"}
    vllm["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True, "replacement": strong,
                        "retired_on": date(2027, 1, 15), "gpu_share": 0.3}
    return parse(raw, "vllm")


async def test_models_lists_states_roles_and_active_share_total(client, parts):
    """MY adım 6: konsol Modeller (salt okunur). Açık modellerin pay toplamı 0,92; rol ve takma ad modele
    göre; beklemedeki ve emekli model listede ama paya girmez; emekli satırda pay ve bağlam yok (konsol "—").
    Uç parametresiz ve kiracısız (katalog süreç yapılandırması): geçersiz girdi ve çapraz kiracı durumu yok."""
    _, _, idp, _ = parts
    app = client._transport.app  # type: ignore[attr-defined]
    assert (await client.get("/ops/models")).status_code == 401
    await _login(client, idp, _operator())

    vllm = catalog(INFRA_DIR / "models.toml", "vllm")
    app.dependency_overrides[get_model_catalog] = lambda: vllm
    body = (await client.get("/ops/models")).json()
    assert (body["backend"], body["share_total"]) == ("vllm", pytest.approx(0.92))
    rows = {m["model"]: m for m in body["models"]}
    listed = [*vllm.models.values(), *vllm.inactive.values()]            # katalogda beklemedeki model olabilir (Q4)
    assert set(rows) == {m.name for m in listed}
    assert {n: r["state"] for n, r in rows.items()} == {m.name: m.state.value for m in listed}
    strong_share = vllm.model("strong").spec["gpu_share"]
    strong = rows[vllm.model("strong").name]
    assert (strong["roles"], strong["aliases"]) == (["strong", "medium", "judge"], ["hisar-judge"])
    assert strong["context"] == vllm.model("strong").context and strong["gpu_share"] == pytest.approx(strong_share)
    assert rows[vllm.model("stt").name]["context"] is None                     # ses modelinde bağlam yok

    app.dependency_overrides[get_model_catalog] = _models_catalog_with_standby_and_retired
    body = (await client.get("/ops/models")).json()
    assert body["share_total"] == pytest.approx(0.92)                           # beklemedeki pay sayılmaz
    rows = {m["model"]: m for m in body["models"]}
    assert (rows[f"hisar-{PLATFORM_TRIAL}"]["customer"], rows[f"hisar-{PLATFORM_TRIAL}"]["roles"]) == (False, ["guard"])
    standby, retired = rows["hisar-yedek-27b"], rows["hisar-eski-14b"]
    assert (standby["state"], standby["roles"], standby["gpu_share"]) == ("standby", [], pytest.approx(strong_share))
    assert standby["context"] == vllm.model("strong").context and standby["replacement"] is None
    assert retired == {"model": "hisar-eski-14b", "key": "eski-14b", "kind": "chat", "state": "retired",
                       "customer": True, "roles": [], "aliases": [], "gpu_share": None, "context": None,
                       "replacement": vllm.model("strong").name, "retired_on": "2027-01-15"}
    assert [m["state"] for m in body["models"]][-2:] == ["standby", "retired"]  # açıklar önce


async def test_models_require_platform_operator(client, parts):
    """Müşteri hesabı konsola giremez; katalog editörü Modeller'i göremez (fiyat ve kısıt uçlarıyla aynı, SK)."""
    _, _, idp, _ = parts
    r = await _login(client, idp, _operator(roles=()))
    assert r.headers["location"].endswith("error=operator_required")
    assert (await client.get("/ops/models")).status_code == 401
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    r = await client.get("/ops/models")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "operator_role_required")


# Kurum raporunun saati (BK D3): kurum gününün ilk saati; UTC'de bir önceki gün. Beklenen gün zoneinfo ile hesaplanır.
TENANT_TZ = "Europe/Istanbul"
ZONE = ZoneInfo(TENANT_TZ)
CLOCK = datetime.combine(datetime.now(ZONE).date(), time(0, 30), ZONE).astimezone(UTC)


async def test_assistant_health_across_tenants_flags_and_tenant_report(client, parts):
    """ADR-032: eşik aşanlar önce; az koşuda işaret yok; kurum ayrıntısı kurum yöneticisinin raporuyla aynı."""
    world, _, idp, _ = parts
    acme = world.add_tenant("acme", status=TenantStatus.ACTIVE)
    beta = world.add_tenant("beta", status=TenantStatus.ACTIVE)

    def row(t, slug, runs, our, nf, p95):
        return {"tenant_id": t.id, "assistant_slug": slug, "assistant_name": slug.upper(), "runs": runs,
                "answered": runs - our - nf, "not_found": nf, "errors": our, "our_errors": our, "avg_ms": 2000,
                "p95_ms": p95, "avg_context_tokens": 3000, "liked": 4, "disliked": 1}
    world.ops_health_rows = [row(acme, "sakin", 200, 1, 10, 5000), row(beta, "yavas", 50, 0, 0, 45_000),
                             row(acme, "bozuk", 100, 20, 0, 9000), row(beta, "az", 3, 3, 0, 90_000)]
    assert (await client.get("/ops/assistant-health")).status_code == 401
    await _login(client, idp, _operator())
    body = (await client.get("/ops/assistant-health", params={"days": 7})).json()
    order = [(r["tenant_slug"], r["assistant_slug"], r["flags"]) for r in body["rows"]]
    assert order[0] == ("acme", "bozuk", ["errors"]) and order[1] == ("beta", "yavas", ["slow"])
    assert ("beta", "az", []) in order and body["thresholds"]["min_runs"] == 20          # 3 koşu: işaret yok
    assert (body["rows"][0]["liked"], body["rows"][0]["disliked"]) == (4, 1)          # memnuniyet: yalnızca sayı
    assert (await client.get("/ops/assistant-health", params={"days": 3})).status_code == 422

    world.run_stats = {acme.id: {"per_assistant": [
        {"assistant_slug": "bozuk", "runs": 100, "answered": 80, "not_found": 0, "errors": 20, "avg_ms": 2000,
         "p95_ms": 9000, "avg_context_tokens": 3000, "windowed": 2}]}}
    async with world(acme.id) as uow:
        await uow.tenants.set_timezone(TENANT_TZ)
    report = (await client.get("/ops/tenants/acme/assistant-health")).json()
    assert report["assistants"][0]["errors"] == 20 and report["assistants"][0]["windowed"] == 2
    # "Bugün" kurumun günü (sürecin UTC günü değil); 7 günlük pencere o günde biter
    tenant_day = CLOCK.astimezone(ZoneInfo(TENANT_TZ)).date()
    assert tenant_day != CLOCK.date()
    assert (report["end"], report["start"]) == (tenant_day.isoformat(), (tenant_day - timedelta(days=6)).isoformat())
    assert (await client.get("/ops/tenants/yok/assistant-health")).status_code == 404


async def test_operator_sees_fixed_general_assistant_name(client, parts):
    """IKK: kurumun genel asistana verdiği ad operatörün iki sağlık ekranında da görünmez; kurumun raporunda görünür."""
    world, _, idp, _ = parts
    acme = world.add_tenant("acme", status=TenantStatus.ACTIVE)
    async with world(acme.id) as uow:
        await uow.general_assistant.save(enabled=True, instructions=None, actor="test", identity={"name": "Ada"})
    counts = {"assistant_slug": "general-assistant", "runs": 3, "answered": 2, "not_found": 0, "errors": 1, "avg_ms": 9,
              "p95_ms": 9}
    world.run_stats = {acme.id: {"per_assistant": [counts], "recent": [
        {"started_at": CLOCK, "assistant_slug": "general-assistant", "error_code": "x", "error_category": "internal",
         "guard_rule": None, "request_id": "ab"}]}}
    world.ops_health_rows = [{"tenant_id": acme.id, "assistant_name": None, "our_errors": 1, "avg_context_tokens": 0,
                              **counts}]
    await _login(client, idp, _operator())
    listed = await client.get("/ops/assistant-health", params={"days": 7})
    report = await client.get("/ops/tenants/acme/assistant-health")
    assert (listed.status_code, report.status_code) == (200, 200)
    assert "Ada" not in listed.text + report.text
    body = report.json()
    assert listed.json()["rows"][0]["assistant_name"] == "Genel asistan"
    assert (body["assistants"][0]["name"], body["recent_errors"][0]["assistant_name"]) == ("Genel asistan",) * 2
    own = await AssistantHealthService(world, 90, lambda: CLOCK).report_for_tenant(acme.id, None, None)
    assert (own.assistants[0].name, own.recent_errors[0].assistant_name) == ("Ada", "Ada")


async def test_chat_message_limit_in_console_chat_group_within_bounds(client, parts):
    """GSA (K4): portal ileti sınırı konsolda "chat" grubunda, önerilen varsayılan 60.000; platform aralığı
    1.000–100.000 dışı reddedilir (999, 100.001), 100.000 kabul (2× kuralı içinde)."""
    world, _teams, idp, _ = parts
    t = world.add_tenant("acme", status=TenantStatus.ACTIVE)
    world.team_ids[t.id] = "team-acme"
    await _login(client, idp, _operator())
    rows = {r["key"]: r for r in (await client.get("/ops/tenants/acme/limits")).json()["rows"]}
    row = rows["chat_message_max_chars"]
    assert (row["group"], row["default"], row["override"]) == ("chat", 60000, None) and row["hint"]

    def put(value: int):
        return client.put("/ops/tenants/acme/limits/chat_message_max_chars",
                          json={"value": value, "reason": "uzun sözleşme metinleri"}, headers=CSRF)
    for value in (999, 100_001):
        assert (await put(value)).json()["error"]["code"] == "limit_invalid_value"
    assert (await put(100_000)).status_code == 204


async def test_tenant_limits_from_console_same_rules_as_cli(client, parts):
    """ADR-032 › 3b: kuruma özel kısıt — 2× tavanı, gerekçe, model bağlamı tavanı, denetim kaydı, team_* senkronu;
    platform-geneli (global) kısıt konsoldan değişmez."""
    world, teams, idp, _ = parts
    t = world.add_tenant("acme", status=TenantStatus.ACTIVE)
    world.team_ids[t.id] = "team-acme"
    await _login(client, idp, _operator())
    body = (await client.get("/ops/tenants/acme/limits")).json()
    rows = {r["key"]: r for r in body["rows"]}
    assert body["model_context"] == 16384 and rows["chat_history_tokens"]["override"] is None
    assert rows["chat_history_tokens"]["max_allowed"] == 16384                     # 2×12000 > model bağlamı
    assert "active_tenants" not in rows
    assert all(r["hint"] for r in body["rows"])                                    # her kısıtın ipucu var
    assert rows["agent_queue_wait_s"]["hint"].startswith("Kapı doluysa")            # iç etiket (ADR-087:) yok
    speaker = {"voice_speaker_check": 0, "voice_speaker_threshold_pct": 30, "voice_speaker_enroll_ms": 3000,   # KV
               "voice_speaker_window_ms": 800, "voice_speaker_min_ms": 400, "voice_speaker_reject_streak": 4}
    for key, default in speaker.items():
        assert (rows[key]["group"], rows[key]["default"]) == ("voice", default) and not rows[key]["hint"].startswith("KV")
    assert rows["voice_speaker_threshold_pct"]["max_allowed"] == 60                    # 2× etkin, üst sınır 90
    preview = rows["voice_previews_per_hour"]                                          # GSS: "Dinle" kotası
    assert (preview["group"], preview["default"], preview["max_allowed"]) == ("voice", 30, 60)
    assert not preview["hint"].startswith("GSS")
    for flag in ("voice_speaker_check", "voice_call_analysis", "task_full_autonomy_allowed"):   # KV 1b: bayrak tavanı
        assert rows[flag]["max_allowed"] == 1

    def put(key: str, value: int, reason: str = "büyük dokümanlarla çalışıyorlar"):
        return client.put(f"/ops/tenants/acme/limits/{key}", json={"value": value, "reason": reason}, headers=CSRF)
    assert (await put("chat_history_tokens", 16000)).status_code == 204
    assert (await put("chat_history_tokens", 20000)).json()["error"]["code"] == "limit_above_model_context"
    assert (await put("agent_max_turns", 200)).json()["error"]["code"] == "limit_increase_too_large"   # 64 → 200
    assert (await put("agent_max_turns", 10, reason="x")).status_code == 422
    assert (await put("active_tenants", 5)).json()["error"]["code"] == "limit_not_tenant_scoped"   # platform geneli
    assert (await put("voice_speaker_check", 2)).json()["error"]["code"] == "limit_invalid_value"   # KV: bayrak
    assert (await put("voice_speaker_threshold_pct", 95)).json()["error"]["code"] == "limit_invalid_value"   # 10–90
    assert (await put("voice_speaker_check", 1)).status_code == 204
    assert (await put("team_rpm", 500)).status_code == 204
    assert teams.rates["team-acme"][1] == 500                                               # LiteLLM'e de yazıldı

    body = (await client.get("/ops/tenants/acme/limits")).json()
    assert {r["key"]: r["override"] for r in body["rows"]}["chat_history_tokens"] == 16000
    assert body["changes"][0]["key"] == "team_rpm" and body["changes"][0]["by"] == "ops:nobetci@hisar.test"
    r = await client.post("/ops/tenants/acme/limits/chat_history_tokens/reset",
                          json={"reason": "deneme bitti"}, headers=CSRF)
    assert r.status_code == 204
    assert {r["key"]: r["override"] for r in (await client.get("/ops/tenants/acme/limits")).json()["rows"]}[
        "chat_history_tokens"] is None
    # WA (ADR-107): web araması açma kurumun kararı — konsolda yok, değiştirilemez; aylık sınır operatörün (2× kuralı)
    assert "web_search_allowed" not in rows
    assert (rows["web_searches_per_month"]["group"], rows["web_searches_per_month"]["default"]) == ("rate", 300)
    assert (await put("web_search_allowed", 1)).json()["error"]["code"] == "limit_not_tenant_scoped"
    r = await client.post("/ops/tenants/acme/limits/web_search_allowed/reset", json={"reason": "deneme"},
                          headers=CSRF)
    assert r.json()["error"]["code"] == "limit_not_tenant_scoped"
    assert (await put("web_searches_per_month", 601)).json()["error"]["code"] == "limit_increase_too_large"
    assert (await put("web_searches_per_month", 600)).status_code == 204
    # GY 9e (ADR-108 GY eki, security koşul 5): sunum anahtarı da kurumun kararı — konsolda yok, değiştirilemez
    assert "presentations_allowed" not in rows
    for value in (0, 1):
        assert (await put("presentations_allowed", value)).json()["error"]["code"] == "limit_not_tenant_scoped"
    r = await client.post("/ops/tenants/acme/limits/presentations_allowed/reset", json={"reason": "deneme"},
                          headers=CSRF)
    assert r.json()["error"]["code"] == "limit_not_tenant_scoped"
    # KAY (ADR-112): koşu ayrıntısının anahtarı ve süresi de kurumun kararı; uzunluk sınırları operatörün
    for key in ("run_detail_allowed", "run_detail_retention_days"):
        assert key not in rows
        assert (await put(key, 1)).json()["error"]["code"] == "limit_not_tenant_scoped"
    assert (rows["run_detail_text_chars"]["default"], rows["run_detail_run_chars"]["default"]) == (2000, 60000)
    # GR (K4, security koşul 13): sohbette resim anahtarı da kurumun kararı — konsolda yok, değiştirilemez
    assert "image_input_allowed" not in rows
    for value in (0, 1):
        assert (await put("image_input_allowed", value)).json()["error"]["code"] == "limit_not_tenant_scoped"
    r = await client.post("/ops/tenants/acme/limits/image_input_allowed/reset", json={"reason": "deneme"},
                          headers=CSRF)
    assert r.json()["error"]["code"] == "limit_not_tenant_scoped"


async def test_sso_queue_approve_and_remove(client, parts):
    """ADR-034: bekleyen istek kuyrukta; onay Keycloak'a uygular ve sırrı siler; kaldırma gerekçe ister."""
    from modules.platform.domain.sso import clean_draft

    world, _, idp, _ = parts
    t = world.add_tenant("acme")
    async with world(t.id) as uow:
        await uow.sso.save_draft(clean_draft(
            protocol="saml", provider="adfs", metadata_url="https://adfs.acme.com.tr/FederationMetadata.xml",
            client_id=None, client_secret=None, domain="acme.com.tr", email_claim=None, group_claim=None,
            had_secret=False))
        await uow.sso.mark_verified()
        await uow.sso.submit("sahip@acme.com.tr")
    await _login(client, idp, _operator())
    rows = (await client.get("/ops/sso")).json()
    assert [(r["tenant_slug"], r["status"]) for r in rows] == [("acme", "submitted")]
    detail = (await client.get("/ops/tenants/acme/sso")).json()
    assert detail["status"] == "submitted" and detail["dns_name"] == "_hisar-sso.acme.com.tr"
    assert (await client.post("/ops/tenants/acme/sso/approve", json={})).status_code == 403          # CSRF
    assert (await client.post("/ops/tenants/acme/sso/approve", json={}, headers=CSRF)).status_code == 204
    kc = client._transport.app.state.test_kc
    assert kc.idps["sso-acme"][1]["providerId"] == "saml"
    assert (await client.get("/ops/tenants/acme/sso")).json()["status"] == "live"
    assert (await client.post("/ops/tenants/acme/sso/remove", json={"reason": "x"}, headers=CSRF)).status_code == 422
    r = await client.post("/ops/tenants/acme/sso/remove", json={"reason": "Kurum istedi"}, headers=CSRF)
    assert r.status_code == 204 and not kc.idps
    by = {(a, d.get("by")) for _, a, _, d in world.audit if a.startswith("sso.")}
    assert ("sso.approved", "ops:nobetci@hisar.test") in by and ("sso.removed", "ops:nobetci@hisar.test") in by


async def test_capacity_shows_active_and_waiting_against_the_tenants_limit(client, parts):
    """ADR-087 kokpit: etkin kurumların kapısı (çalışan, sırada, sınır); en dolu önce; yalnızca operatör."""
    from modules.harness.contract import GateLoad
    world, teams, idp, _ = parts
    a = world.add_tenant("acme", status=TenantStatus.ACTIVE)
    b = world.add_tenant("beta", status=TenantStatus.ACTIVE)
    world.add_tenant("gamma", status=TenantStatus.PENDING_APPROVAL)
    client._transport.app.state.test_gate.loads = {a.id: GateLoad(7, 2), b.id: GateLoad(1, 0)}  # type: ignore[attr-defined]
    await _login(client, idp, _operator())
    rows = (await client.get("/ops/capacity")).json()
    assert [(r["slug"], r["active"], r["waiting"], r["limit"]) for r in rows] == [("acme", 7, 2, 30), ("beta", 1, 0, 30)]
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    assert (await client.get("/ops/capacity")).status_code == 403

