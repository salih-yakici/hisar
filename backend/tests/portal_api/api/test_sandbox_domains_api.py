"""H13 (ADR-053) HTTP sözleşmesi: sandbox ağ izin listesi — biçim, tekillik, sınır, denetim, yalnızca owner/admin,
kiracı ayrımı."""
from hisar_core.identity import Role

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

URL = "/tenants/me/sandbox-domains"


async def test_add_validates_normalizes_and_audits(client, idp, world, sandbox_store):
    t = await _setup(client, idp, world)
    for bad in ("10.0.0.5", "localhost", "db.internal", "https://a.com/x", "a.*.com", "api.firma.com:8443"):
        r = await client.post(URL, json={"domain": bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "sandbox_domain_invalid"), bad
    r = await client.post(URL, json={"domain": " HTTPS://PyPI.org/ ", "note": "paket indeksi"}, headers=CSRF)
    assert r.status_code == 201 and r.json()["domain"] == "pypi.org" and r.json()["note"] == "paket indeksi"
    r = await client.post(URL, json={"domain": "pypi.org"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "sandbox_domain_exists")
    assert (await client.post(URL, json={"domain": "*.firma.com.tr"}, headers=CSRF)).status_code == 201
    listed = (await client.get(URL)).json()
    assert [d["domain"] for d in listed] == ["*.firma.com.tr", "pypi.org"]
    assert (await client.delete(f"{URL}/{listed[1]['id']}", headers=CSRF)).status_code == 204
    assert [d["domain"] for d in (await client.get(URL)).json()] == ["*.firma.com.tr"]
    actions = [(act, domain) for tid, act, domain in sandbox_store.audit if tid == t.id]
    assert actions == [("sandbox_domain.added", "pypi.org"), ("sandbox_domain.added", "*.firma.com.tr"),
                       ("sandbox_domain.removed", "pypi.org")]


async def test_limit(client, idp, world):
    await _setup(client, idp, world)
    world.sandbox_domains_max = 2
    for d in ("a.com", "b.com"):
        assert (await client.post(URL, json={"domain": d}, headers=CSRF)).status_code == 201
    r = await client.post(URL, json={"domain": "c.com"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "sandbox_domain_limit_reached")


async def test_member_and_other_tenant_cannot_see(client, idp, world):
    t = await _setup(client, idp, world)
    domain_id = (await client.post(URL, json={"domain": "pypi.org"}, headers=CSRF)).json()["id"]
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    assert (await client.get(URL)).json()["error"]["code"] == "forbidden"
    assert (await client.post(URL, json={"domain": "a.com"}, headers=CSRF)).json()["error"]["code"] == "forbidden"
    await _setup(client, idp, world, slug="globex")
    assert (await client.get(URL)).json() == []
    assert (await client.delete(f"{URL}/{domain_id}", headers=CSRF)).status_code == 404


async def test_bulk_add_reports_skipped_and_audits_each(client, idp, world, sandbox_store):
    """IE: toplu ekleme — eklenenler denetime tek tek, atlananlar nedeniyle; sınırı aşarsa hiçbiri; yalnızca yönetici."""
    t = await _setup(client, idp, world)
    assert (await client.post(URL, json={"domain": "pypi.org"}, headers=CSRF)).status_code == 201
    r = await client.post(f"{URL}/bulk", json={"domains": ["*.firma.com.tr", "pypi.org", "localhost", "a.com",
                                                           "A.com"], "note": "toplu"}, headers=CSRF)
    assert r.status_code == 200
    assert [d["domain"] for d in r.json()["added"]] == ["*.firma.com.tr", "a.com"]
    assert r.json()["skipped"] == [{"domain": "pypi.org", "reason": "exists"}, {"domain": "localhost",
                                   "reason": "invalid"}, {"domain": "a.com", "reason": "duplicate"}]
    added = [domain for tid, act, domain in sandbox_store.audit if tid == t.id and act == "sandbox_domain.added"]
    assert added == ["pypi.org", "*.firma.com.tr", "a.com"]
    world.sandbox_domains_max = 4
    r = await client.post(f"{URL}/bulk", json={"domains": ["b.com", "c.com"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "sandbox_domain_limit_reached")
    assert {d["field"]: d["issue"] for d in r.json()["error"]["details"]} == {"limit": "4", "current": "3",
                                                                               "adding": "2"}
    assert len((await client.get(URL)).json()) == 3
    assert (await client.post(f"{URL}/bulk", json={"domains": []}, headers=CSRF)).status_code == 422
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    r = await client.post(f"{URL}/bulk", json={"domains": ["d.com"]}, headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"


async def test_internet_mode_and_block_list(client, idp, world, sandbox_store):
    """IE: kip varsayılan izin listesi; açık kipe geçiş denetime yazılır; engel listesi ayrı tür; yalnızca yönetici."""
    t = await _setup(client, idp, world)
    mode = "/tenants/me/sandbox-internet"
    assert (await client.get(mode)).json() == {"mode": "allowlist"}
    assert (await client.put(mode, json={"mode": "kapali"}, headers=CSRF)).status_code == 422
    assert (await client.put(mode, json={"mode": "open"}, headers=CSRF)).json() == {"mode": "open"}
    assert (await client.get(mode)).json() == {"mode": "open"}
    r = await client.post(URL, json={"domain": "reklam.com", "kind": "block"}, headers=CSRF)
    assert r.status_code == 201 and r.json()["kind"] == "block"
    r = await client.post(f"{URL}/bulk", json={"domains": ["*.izci.net"], "kind": "block"}, headers=CSRF)
    assert [d["kind"] for d in r.json()["added"]] == ["block"]
    assert (await client.post(URL, json={"domain": "reklam.com"}, headers=CSRF)).json()["kind"] == "allow"
    assert sorted((d["kind"], d["domain"]) for d in (await client.get(URL)).json()) == [
        ("allow", "reklam.com"), ("block", "*.izci.net"), ("block", "reklam.com")]
    assert (t.id, "sandbox.internet_mode_changed", "allowlist->open") in sandbox_store.audit
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    assert (await client.get(mode)).json()["error"]["code"] == "forbidden"
    assert (await client.put(mode, json={"mode": "allowlist"}, headers=CSRF)).json()["error"]["code"] == "forbidden"
