"""HTTP sözleşmesi: Koruma kuralları (docs/03 › Koruma kuralları, ADR-019)."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


def _body(**over):
    body = {"enabled": True, "scan_output": False, "scan_documents": True,
            "entities": {"tckn": {"enabled": True, "action": "BLOCK"}, "plaka": {"enabled": True, "action": "MASK"}},
            "custom": [{"kind": "keyword", "label": "Gizli proje", "value": "  Proje   Kartal ", "action": "MASK"},
                       {"kind": "pattern", "label": "Proje kodu", "value": "PRJ-####", "action": "MASK"}]}
    return body | over


async def test_defaults_are_off_and_list_pack(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/guardrails")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["enabled"] is False and body["applied_at"] is None and body["max_rules"] == 30
    by = {e["slug"]: e for e in body["entities"]}
    assert by["tckn"]["enabled"] and by["tckn"]["label"] == "TCKN" and not by["plaka"]["enabled"]
    assert body["pack"]["version"] == 1 and body["custom"] == []


async def test_save_applies_to_tenant_team_then_persists(client, idp, world, guardrail_gw):
    t = await _setup(client, idp, world)
    r = await client.put("/guardrails", json=_body(), headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["applied_at"] and body["custom"][0]["value"] == "Proje Kartal"            # boşluk sadeleşti
    alias, guards = guardrail_gw.applied[t.id]
    assert alias == "acme"                                                                # takım adı = kurum kısa adı
    params = guards[""]
    names = [p["name"] for p in params["patterns"]]
    assert names[0] == "VKN" and "PLAKA" in names and names[-1] == "PROJE_KODU"
    assert "TCKN" not in names and "IBAN" not in names                                    # sağlamalı: ayrı koruyucu
    assert guards["-sagla"]["guardrail"] == "custom_code" and "'TCKN', " in guards["-sagla"]["custom_code"]
    assert "'BLOCK']" in guards["-sagla"]["custom_code"]
    assert params["blocked_words"] == [{"keyword": "proje kartal", "action": "MASK"}]
    assert (await client.get("/guardrails")).json()["entities"][0]["action"] == "BLOCK"   # kalıcı
    action, detail = next((a, d) for tid, a, _, d in world.audit if tid == t.id and a == "guardrails.updated")
    assert detail["custom_rules"] == 2 and "Kartal" not in str(detail)                    # değer denetime yazılmaz


async def test_disable_detaches(client, idp, world, guardrail_gw):
    t = await _setup(client, idp, world)
    await client.put("/guardrails", json=_body(), headers=CSRF)
    r = await client.put("/guardrails", json=_body(enabled=False), headers=CSRF)
    assert r.status_code == 200 and guardrail_gw.applied[t.id] == ("acme", {"": None, "-sagla": None})
    assert r.json()["custom"]                                                             # kurallar saklanır


async def test_gateway_failure_rolls_back(client, idp, world, guardrail_gw):
    t = await _setup(client, idp, world)
    guardrail_gw.down = True
    r = await client.put("/guardrails", json=_body(), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "guardrail_unavailable")
    assert t.id not in world.guardrails and (await client.get("/guardrails")).json()["enabled"] is False


async def test_not_loaded_in_gateway_fails_closed(client, idp, world, guardrail_gw):
    """KR: geçidin geri çağrı sınırı doluysa koruyucu yüklenmez — kaydetme başarılı görünmemeli (istek korumasız
    geçerdi); tablo yazılmaz, ekran "kapalı" kalır."""
    t = await _setup(client, idp, world)
    guardrail_gw.full = True
    r = await client.put("/guardrails", json=_body(), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "guardrail_not_loaded")
    assert t.id not in world.guardrails and (await client.get("/guardrails")).json()["enabled"] is False


async def test_validation_and_rule_limit(client, idp, world, guardrail_gw):
    await _setup(client, idp, world)
    bad = [_body(entities={"ehliyet": {"enabled": True, "action": "MASK"}}),
           _body(custom=[{"kind": "pattern", "label": "Kod", "value": "PRJ", "action": "MASK"}]),
           _body(custom=[{"kind": "regex", "label": "Kod", "value": "(a+)+", "action": "MASK"}]),
           _body(entities={"tckn": {"enabled": True, "action": "LOG"}}),
           _body(custom=[{"kind": "kelime", "label": "Gizli", "value": "Proje", "action": "MASK"}]),   # eski değer
           _body(custom=[{"kind": "kalip", "label": "Kod", "value": "PRJ-##", "action": "MASK"}])]     # (DZ5 12a-2)
    for body in bad:
        r = await client.put("/guardrails", json=body, headers=CSRF)
        assert r.json()["error"]["code"] == "validation_error", body
    world.guardrail_rules_per_tenant = 1
    r = await client.put("/guardrails", json=_body(), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guardrail_rule_limit_reached")
    assert guardrail_gw.applied == {}


async def test_preview_masks_and_blocks_without_saving(client, idp, world, guardrail_gw):
    t = await _setup(client, idp, world)
    settings = _body(entities={"tckn": {"enabled": True, "action": "MASK"}})
    r = await client.post("/guardrails/preview", headers=CSRF, json={
        "settings": settings, "text": "TCKN 10000000146, proje kartal PRJ-2024, tel 0532 123 45 67"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["text"] == ("TCKN [TCKN_REDACTED], [KEYWORD_REDACTED] [PROJE_KODU_REDACTED], tel [TELEFON_REDACTED]")
    assert body["blocked_by"] is None
    assert {f["label"] for f in body["findings"]} == {"TCKN", "TELEFON", "PROJE_KODU", "proje kartal"}
    r = await client.post("/guardrails/preview", headers=CSRF,
                          json={"settings": _body(), "text": "No 10000000146"})
    assert r.json()["blocked_by"] == "TCKN" and r.json()["text"] == "No 10000000146"
    assert guardrail_gw.applied == {} and t.id not in world.guardrails


async def test_member_cannot_read_change_or_preview(client, idp, world):
    """Kurallar `platform.guardrails.view` (TL 2026-11-18: üye görmez)."""
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/guardrails")).status_code == 403
    assert (await client.put("/guardrails", json=_body(), headers=CSRF)).status_code == 403
    r = await client.post("/guardrails/preview", json={"settings": _body(), "text": "x"}, headers=CSRF)
    assert r.status_code == 403


async def test_tenants_are_isolated(client, idp, world, guardrail_gw):
    a = await _setup(client, idp, world)
    await client.put("/guardrails", json=_body(), headers=CSRF)
    b = await _setup(client, idp, world, "rakip")
    body = (await client.get("/guardrails")).json()
    assert body["enabled"] is False and body["custom"] == []
    assert set(guardrail_gw.applied) == {a.id} and b.id not in world.guardrails
