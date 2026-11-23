"""HTTP sözleşmesi: MCP marketplace ve bağlantılar (docs/03 › MCP, ADR-021)."""
from hisar_core.identity import Role
from modules.connections.contract import TEAM_SYNC_WORKFLOW
from modules.connections.services.mcp_service import McpService
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

CUSTOM = {"name": "İK Sistemi", "url": "https://mcp.firma.com.tr/mcp", "auth": "bearer", "secret": "gizli-belirtec"}


async def _connect(client, body=None):
    r = await client.post("/mcp/connections", json=body or CUSTOM, headers=CSRF)
    assert r.status_code == 201, r.text
    return r.json()


def _operator(world, mcp_gw, resolver, app_catalog):
    return McpService(world, mcp_gw, resolver, app_catalog)


async def _run_team_sync(world, mcp_gw, resolver, tenant_id):
    """M3 adım 5: takım izni istek içinde değil, kuyruktaki iş akışında (portal-api DBOS işçisi) yazılır."""
    pending = [j for j in world.jobs if j.workflow == TEAM_SYNC_WORKFLOW]
    assert pending and all(j.partition == str(tenant_id) for j in pending)
    world.jobs[:] = [j for j in world.jobs if j.workflow != TEAM_SYNC_WORKFLOW]
    assert await McpService(world, mcp_gw, resolver, {}).sync_team(tenant_id)


async def _approve(client, world, mcp_gw, resolver, tenant, connection_id):
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    from uuid import UUID
    return await _operator(world, mcp_gw, resolver, catalog).review(tenant.id, UUID(connection_id), approve=True,
                                                                     actor="operator:test")


async def test_tool_labels_come_from_catalog_with_both_languages(client, idp, world):
    """Okunur adlar katalogdan (ADR-023 eki): kart etiketi, tarayıcı, ortak alanlar, teknik alanlar."""
    await _setup(client, idp, world)
    labels = (await client.get("/mcp/tool-labels")).json()
    create = labels["cards"]["atlassian-cloud"]["tools"]["createJiraIssue"]
    assert create["act"] == {"tr": "Jira'da kayıt açma", "en": "Create a Jira issue"}
    assert labels["cards"]["browser"]["tools"]["browser_navigate"]["arg"] == "url"
    assert labels["fields"]["summary"] == {"tr": "Başlık", "en": "Title"} and "cloudId" in labels["technical"]
    assert "github" not in labels["cards"]                     # etiketsiz kart: ön yüz sunucu başlığına düşer


async def test_catalog_lists_cards_and_hides_dev_only(client, idp, world, mcp_gw, resolver):
    await _setup(client, idp, world)
    cards = {c["slug"]: c for c in (await client.get("/mcp/catalog")).json()}
    assert cards["github"]["hosting"] == "cloud" and cards["github"]["data_leaves"] is True
    assert cards["org-api"]["data_leaves"] is False and cards["microsoft-365"]["connectable"] is False
    assert "jira-issue-management" in cards["atlassian-cloud"]["skills"]            # şablon hazırlığı: önerilen bağlantı
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    # Geliştirme kartı yalnızca demo ana makinesi tanımlıysa (sunucuda MCP_DEV_HOSTS boş)
    assert "org-hr-demo" not in {c.slug for c in McpService(world, mcp_gw, resolver, catalog).catalog()}
    dev = McpService(world, mcp_gw, resolver, catalog, frozenset({"mcp-demo"}))
    assert "org-hr-demo" in {c.slug for c in dev.catalog()}


async def test_connect_creates_inert_server_and_pending_row(client, idp, world, mcp_gw):
    t = await _setup(client, idp, world)
    body = await _connect(client)
    assert body["status"] == "pending" and body["slug"] == "ik-sistemi" and body["hosting"] == "on-prem"
    assert "secret" not in body and "server_id" not in body
    (server,) = mcp_gw.servers.values()
    assert server["url"] == CUSTOM["url"] and server["secret"] == "gizli-belirtec" and server["auth"] == "bearer"
    assert server["name"] == f"h{t.id.hex[:10]}_ik_sistemi"                   # LiteLLM adda - kabul etmez
    assert mcp_gw.team_permissions == {}                                        # onaysız: hiçbir takıma açık değil
    audit = next(d for tid, a, _, d in world.audit if tid == t.id and a == "mcp.requested")
    assert audit["host"] == "mcp.firma.com.tr" and "gizli" not in str(audit)


async def test_connect_validations(client, idp, world, resolver, mcp_gw):
    await _setup(client, idp, world)
    cases = [
        ({**CUSTOM, "url": "http://mcp.firma.com/"}, (422, "validation_error")),
        ({**CUSTOM, "url": "https://keycloak:8080/"}, (422, "url_not_public")),
        ({**CUSTOM, "url": "https://10.0.0.5/"}, (422, "url_not_public")),
        ({**CUSTOM, "secret": ""}, (422, "validation_error")),
        ({"name": "GitHub", "catalog_slug": "microsoft-365", "auth": "none"}, (409, "mcp_not_connectable")),
        ({"name": "Xyz", "catalog_slug": "yok", "auth": "none"}, (404, "not_found")),
    ]
    for body, expected in cases:
        r = await client.post("/mcp/connections", json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == expected, body
    resolver.answers["ic.firma.com.tr"] = ["192.168.1.10"]                    # genel ad, iç adrese çözülüyor
    r = await client.post("/mcp/connections", json={**CUSTOM, "url": "https://ic.firma.com.tr/"}, headers=CSRF)
    assert r.json()["error"]["code"] == "url_not_public"
    assert mcp_gw.servers == {}


async def test_catalog_card_uses_fixed_url_and_duplicate_name_conflicts(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    body = await _connect(client, {"name": "GitHub", "catalog_slug": "github", "url": "https://kotu.com/",
                                   "auth": "none", "secret": "ghp_x"})
    assert body["url"] == "https://api.githubcopilot.com/mcp/" and body["hosting"] == "cloud"
    assert next(iter(mcp_gw.servers.values()))["auth"] == "bearer"            # kartın kimlik türü
    r = await client.post("/mcp/connections", json={**CUSTOM, "name": "GitHub"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "mcp_connection_exists")


async def test_limit(client, idp, world):
    await _setup(client, idp, world)
    world.mcp_connections_per_tenant = 1
    await _connect(client)
    r = await client.post("/mcp/connections", json={**CUSTOM, "name": "İkinci sistem"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "mcp_connection_limit_reached")


async def test_approve_then_enable_only_read_only_tools(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    pending = (await client.get(f"/mcp/connections/{c['id']}/tools")).json()
    assert pending["tools"] == []                                              # onaysızken araç okunmaz
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin_bakiyesi"]}, headers=CSRF)
    assert r.json()["error"]["code"] == "mcp_not_approved"

    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    tools = {x["name"]: x for x in (await client.get(f"/mcp/connections/{c['id']}/tools")).json()["tools"]}
    assert tools["izin_bakiyesi"]["read_only"] and not tools["izin_talebi_olustur"]["read_only"]
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin_talebi_olustur"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "mcp_write_tool_blocked")   # ANAYASA §7.8
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin_bakiyesi"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["enabled_tools"] == ["izin_bakiyesi"]
    (sid,) = mcp_gw.servers
    assert "team-acme" not in mcp_gw.team_permissions                         # istek LiteLLM'e yazmaz
    await _run_team_sync(world, mcp_gw, resolver, t.id)
    assert mcp_gw.team_permissions["team-acme"] == {sid: ["izin_bakiyesi"]}

    # Onaylı yazma (ADR-040): ayrı listede açılır, izne eklenir; okuma listesi değişmez
    r = await client.put(f"/mcp/connections/{c['id']}/tools",
                         json={"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["write_tools"] == ["izin_talebi_olustur"]
    await _run_team_sync(world, mcp_gw, resolver, t.id)
    assert mcp_gw.team_permissions["team-acme"] == {sid: ["izin_bakiyesi", "izin_talebi_olustur"]}
    tools = {x["name"]: x for x in (await client.get(f"/mcp/connections/{c['id']}/tools")).json()["tools"]}
    assert tools["izin_talebi_olustur"]["write_enabled"] and not tools["izin_talebi_olustur"]["enabled"]
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin_bakiyesi"]}, headers=CSRF)
    assert r.json()["write_tools"] == ["izin_talebi_olustur"]                  # write_tools verilmezse değişmez

    # Silme: LiteLLM sunucusu hemen, takım izni iş akışıyla kalkar
    r = await client.delete(f"/mcp/connections/{c['id']}", headers=CSRF)
    assert r.status_code == 204 and mcp_gw.servers == {}
    await _run_team_sync(world, mcp_gw, resolver, t.id)
    assert mcp_gw.team_permissions["team-acme"] == {}


async def test_reject_removes_server(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    from uuid import UUID
    svc = McpService(world, mcp_gw, resolver, client._transport.app.state.mcp_catalog)  # type: ignore[attr-defined]
    reviewed = await svc.review(t.id, UUID(c["id"]), approve=False, actor="operator:test", note="adres doğrulanamadı")
    assert reviewed.status == "rejected" and reviewed.review_note == "adres doğrulanamadı" and mcp_gw.servers == {}


async def test_assistant_can_use_only_approved_connections(client, idp, world, mcp_gw, resolver):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    definition = {"model": "strong", "system_prompt": "İK asistanı.", "tools": ["search_documents"],
                  "mcp": ["ik-sistemi"]}
    body = {"template_slug": "hr-policy", "name": "İK canlı", "definition": definition}
    r = await client.post("/assistants", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")          # henüz onaysız
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    r = await client.post("/assistants", json=body, headers=CSRF)
    assert r.status_code == 201 and r.json()["definition"]["mcp"] == ["ik-sistemi"]


async def test_members_and_other_tenants_cannot_manage(client, idp, world):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/mcp/connections")).status_code == 403
    assert (await client.post("/mcp/connections", json=CUSTOM, headers=CSRF)).status_code == 403
    await _setup(client, idp, world, "rakip")
    assert (await client.get("/mcp/connections")).json() == []
    r = await client.delete(f"/mcp/connections/{c['id']}", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")


async def test_only_risky_connections_wait_for_operator(client, idp, world, mcp_gw):
    """Katalog + kurum içi ulaşılabilir → onaylı; özel adres, bulut ya da ulaşılamayan → operatör bekler."""
    t = await _setup(client, idp, world)
    card = {"name": "Kurum API", "catalog_slug": "org-api", "url": "https://api.firma.com.tr/mcp", "auth": "bearer",
            "secret": "gizli"}
    body = await _connect(client, card)
    assert body["status"] == "approved" and body["hosting"] == "on-prem"
    audit = next(d for tid, a, _, d in world.audit if tid == t.id and a == "mcp.auto_approved")
    assert audit["catalog"] == "org-api"
    assert (await _connect(client))["status"] == "pending"                    # katalog dışı özel adres
    github = await _connect(client, {"name": "GitHub", "catalog_slug": "github", "auth": "none", "secret": "x"})
    assert github["status"] == "pending"                                       # bulut: veri dışarı çıkar
    mcp_gw.unreachable = True
    body = await _connect(client, {**card, "name": "Kurum API 2"})
    assert body["status"] == "pending"                                         # ulaşılamıyor: operatöre düşer


async def test_connection_context_set_on_connect_and_editable(client, idp, world, mcp_gw, resolver):
    """Bağlantı bilgisi (site, proje) bağlantıda durur; Atlassian kartında zorunlu; sonradan düzenlenir."""
    await _setup(client, idp, world)
    resolver.answers["mcp.atlassian.com"] = ["104.18.1.1"]
    catalog = {c["slug"]: c for c in (await client.get("/mcp/catalog")).json()}
    assert catalog["atlassian-cloud"]["context_required"] and catalog["atlassian-cloud"]["auth"] == "basic"
    body = {"name": "Atlassian", "catalog_slug": "atlassian-cloud", "auth": "basic", "secret": "a@b.com:tok"}
    r = await client.post("/mcp/connections", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")         # site bilgisi şart
    c = await _connect(client, body | {"context": "  Site: firma.atlassian.net\n  Proje:   SCRUM "})
    assert c["context"] == "Site: firma.atlassian.net\nProje: SCRUM"
    r = await client.patch(f"/mcp/connections/{c['id']}", json={"context": "Site: firma.atlassian.net"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["context"] == "Site: firma.atlassian.net"
    r = await client.patch(f"/mcp/connections/{c['id']}", json={"context": ""}, headers=CSRF)
    assert r.status_code == 422                                                           # zorunlu kartta silinemez


async def test_credentials_are_trimmed_and_can_be_replaced(client, idp, world, mcp_gw, resolver):
    """Yapıştırılan anahtardaki boşluk kırpılır; kimlik bilgisi bağlantı silinmeden yenilenir (yanıtta dönmez)."""
    await _setup(client, idp, world)
    resolver.answers["mcp.atlassian.com"] = ["104.18.1.1"]
    body = {"name": "Atlassian", "catalog_slug": "atlassian-cloud", "auth": "basic",
            "secret": " a@b.com : eski-anahtar \n", "context": "Site: firma.atlassian.net"}
    c = await _connect(client, body)
    (sid,) = mcp_gw.servers
    assert mcp_gw.servers[sid]["secret"] == "a@b.com:eski-anahtar"
    r = await client.put(f"/mcp/connections/{c['id']}/credentials", json={"secret": "a@b.com:yeni-anahtar "},
                         headers=CSRF)
    assert r.status_code == 200 and "anahtar" not in r.text
    assert mcp_gw.servers[sid] == mcp_gw.servers[sid] | {"auth": "basic", "secret": "a@b.com:yeni-anahtar"}
    r = await client.put(f"/mcp/connections/{c['id']}/credentials", json={"secret": "yalniz-anahtar"}, headers=CSRF)
    assert r.status_code == 422                                                  # basic: e-posta şart


async def test_connect_reports_rejected_credentials_and_unreachable_server(client, idp, world, mcp_gw, resolver):
    """Bağlanırken sunucu denenir: kimlik reddedilirse bağlantı oluşmaz ve hata döner; ulaşılamazsa neden yazılır."""
    await _setup(client, idp, world)
    resolver.answers["mcp.atlassian.com"] = ["104.18.1.1"]
    body = {"name": "Atlassian", "catalog_slug": "atlassian-cloud", "auth": "basic", "secret": "a@b.com:yanlis",
            "context": "Site: firma.atlassian.net"}
    mcp_gw.auth_failed = True
    r = await client.post("/mcp/connections", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "mcp_auth_failed")
    assert (await client.get("/mcp/connections")).json() == [] and mcp_gw.servers == {}       # artık kalmadı

    mcp_gw.auth_failed, mcp_gw.unreachable = False, True
    c = await _connect(client, body)
    assert c["status"] == "pending" and "ulaşılamadı" in c["review_note"]


async def test_tool_catalog_saved_on_approval_and_refreshed(client, idp, world, mcp_gw, resolver):
    """ADR-048: onay ve araç kaydı kataloğu yazar (şemasıyla); yenileme süresi dolanları okur, ulaşılamayan atlanır."""
    from uuid import UUID

    from modules.connections.contract import McpTool
    t = await _setup(client, idp, world)
    c = await _connect(client)
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    saved = world.mcp_catalog[UUID(c["id"])]
    assert {x.name for x in saved} == {"izin_bakiyesi", "izin_talebi_olustur"}
    mcp_gw.tools = [*mcp_gw.tools, McpTool("yeni_arac", None, "Yeni", True, input_schema={"type": "object"})]
    await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin_bakiyesi"]}, headers=CSRF)
    assert "yeni_arac" in {x.name for x in world.mcp_catalog[UUID(c["id"])]}
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    service = _operator(world, mcp_gw, resolver, catalog)
    world.mcp_catalog.clear()                                       # süresi dolmuş (hiç listelenmemiş) sayılır
    assert await service.refresh_catalog(t.id) == (1, 0)
    world.mcp_catalog.clear()
    mcp_gw.unreachable = True
    assert await service.refresh_catalog(t.id) == (0, 1)


def test_schema_hash_changes_with_description_or_schema():
    from modules.connections.contract import McpTool
    a = McpTool("t", None, "açıklama", True, input_schema={"type": "object"})
    assert a.schema_hash == McpTool("t", "başlık", "açıklama", True, input_schema={"type": "object"}).schema_hash
    assert a.schema_hash != McpTool("t", None, "başka", True, input_schema={"type": "object"}).schema_hash
    assert a.schema_hash != McpTool("t", None, "açıklama", True, input_schema={"type": "string"}).schema_hash


def test_catalog_logo_is_a_file_name_only(tmp_path):
    """DS: kart logosu portalın kendi klasöründen (CSP img-src 'self'); yol ya da dış adres kart açılışta reddedilir."""
    import pytest

    from modules.connections.adapters.mcp_catalog import load_mcp_catalog
    card = ("servers:\n- {slug: x, name: X, vendor: V, category: C, hosting: on-prem, data_leaves: false,\n"
            "   connectable: true, auth: bearer, description: d, logo: %s}\n")
    ok = tmp_path / "ok.yaml"
    ok.write_text(card % "x-logo.svg")
    assert load_mcp_catalog(ok)["x"].logo == "x-logo.svg"
    for bad in ("../x.svg", "https://cdn.example.com/x.svg", "x.gif"):
        f = tmp_path / "bad.yaml"
        f.write_text(card % f'"{bad}"')
        with pytest.raises(ValueError, match="logo"):
            load_mcp_catalog(f)


def test_every_catalog_logo_file_exists():
    """DS: kataloğa yazılan logo portalda yoksa kart kırık görsel gösterir; dosya frontend/public/mcp-logos'ta olmalı."""
    from pathlib import Path

    from modules.connections.adapters.mcp_catalog import load_mcp_catalog
    root = Path(__file__).resolve().parents[4]
    cards = load_mcp_catalog(root / "catalog/mcp/catalog.yaml").values()
    missing = [c.logo for c in cards if c.logo and not (root / "frontend/public/mcp-logos" / c.logo).is_file()]
    assert missing == [] and any(c.logo for c in cards)
