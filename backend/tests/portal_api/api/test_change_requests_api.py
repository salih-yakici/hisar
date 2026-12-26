"""H12 (ADR-052) HTTP sözleşmesi: dört göz — bayrak için iki yönetici, işlem istek olur (202), isteyen onaylayamaz,
başka yönetici onaylayınca istekteki hâlle uygulanır, hedef değiştiyse geçersiz, ret gerekçe ister, geri çekme,
kural / yazma aracı / skill / yayın kuralı istekleri, acil geri dönüş muaf ama bildirilir."""
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from apps.portal_api.api.platform.change_requests import change_out
from hisar_core.identity import Role
from modules.platform.contract import ChangeKind, ChangeRequest, ChangeStatus
from tests.contracts.core.fakes import deliver_notices
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup
from .test_mcp_api import _approve, _connect
from .test_skills_api import _skill

FLAGS = {"four_eyes_publish": True, "four_eyes_write": True, "four_eyes_skills": True, "four_eyes_rules": True}


async def _two_admins(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    r = await client.put("/tenants/me/publish-rules", json=FLAGS, headers=CSRF)
    assert r.status_code == 200, r.text
    return t


async def _as(client, idp, subject):
    await sign_in(client, idp, claims(subject))


async def test_flags_need_two_admins_and_then_changes_need_approval(client, idp, world, notifier):
    t = await _setup(client, idp, world)
    r = await client.put("/tenants/me/publish-rules", json=FLAGS, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "four_eyes_needs_two_admins")
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    assert (await client.put("/tenants/me/publish-rules", json=FLAGS, headers=CSRF)).json()["four_eyes_rules"]
    # Bayrağı kapatmak da onaya gider: tek yönetici dört gözü atlayamaz
    r = await client.put("/tenants/me/publish-rules", json={**FLAGS, "four_eyes_rules": False}, headers=CSRF)
    assert r.status_code == 202 and r.json()["change_request"]["kind"] == "publish_rules"
    assert (await client.get("/tenants/me/publish-rules")).json()["four_eyes_rules"] is True
    await deliver_notices(world, notifier)          # bildirim işçisi (H17)
    assert ("requested", "u-ikinci@test", "Yayın kuralları", "Yayın kuralları") in notifier.changes
    cr = r.json()["change_request"]["id"]
    await _as(client, idp, "u-ikinci")
    assert (await client.post(f"/change-requests/{cr}/approve", headers=CSRF)).status_code == 200
    assert (await client.get("/tenants/me/publish-rules")).json()["four_eyes_rules"] is False


async def test_publish_request_self_approval_stale_and_apply(client, idp, world, notifier):
    await _two_admins(client, idp, world)
    a = await _create(client, [], publish=False)
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "İlk yayın"}, headers=CSRF)
    assert r.status_code == 202, r.text
    cr = r.json()["change_request"]
    assert cr["kind"] == "assistant_publish" and cr["mine"] and cr["summary"]
    assert (await client.get(f"/assistants/{a['id']}")).json()["published_version"] is None    # uygulanmadı
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "four_eyes_self")
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "tekrar"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "change_request_exists")

    await _as(client, idp, "u-ikinci")
    pending = (await client.get("/change-requests")).json()
    assert [p["id"] for p in pending] == [cr["id"]] and not pending[0]["mine"]
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["decided_by"] == "u-ikinci"
    assert (await client.get(f"/assistants/{a['id']}")).json()["published_version"] == 1
    await deliver_notices(world, notifier)          # bildirim işçisi (H17)
    assert ("approved", "u-acme@test", "Asistan yayını", a["name"]) in notifier.changes

    # Taslak istekten sonra değişirse istek geçersiz olur
    await _as(client, idp, "u-acme")
    def body(prompt):
        return {"name": a["name"], "description": None, "collection_ids": a["collection_ids"],
                "definition": {**a["definition"], "system_prompt": prompt}}
    await client.put(f"/assistants/{a['id']}", json=body("v2 talimatı"), headers=CSRF)
    cr2 = (await client.post(f"/assistants/{a['id']}/publish", json={"note": "v2"}, headers=CSRF)).json()
    assert any(c["field"] == "system_prompt" for c in cr2["change_request"]["summary"])
    await client.put(f"/assistants/{a['id']}", json=body("istekten sonra değişti"), headers=CSRF)
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{cr2['change_request']['id']}/approve", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "change_request_stale")
    history = (await client.get("/change-requests", params={"pending": False})).json()
    assert {h["status"] for h in history} == {"approved", "stale"}


async def test_reject_needs_note_and_withdraw_only_by_requester(client, idp, world, notifier):
    await _two_admins(client, idp, world)
    a = await _create(client, [], publish=False)
    cr = (await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF)).json()
    cid = cr["change_request"]["id"]
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{cid}/reject", json={}, headers=CSRF)
    assert r.status_code == 422
    assert (await client.post(f"/change-requests/{cid}/withdraw", headers=CSRF)).status_code == 403
    r = await client.post(f"/change-requests/{cid}/reject", json={"note": "Değerlendirme yok"}, headers=CSRF)
    assert r.json()["status"] == "rejected" and r.json()["decision_note"] == "Değerlendirme yok"
    await deliver_notices(world, notifier)          # bildirim işçisi (H17)
    assert ("rejected", "u-acme@test", "Asistan yayını", a["name"]) in notifier.changes
    await _as(client, idp, "u-acme")
    cid = (await client.post(f"/assistants/{a['id']}/publish", json={"note": "y"}, headers=CSRF)).json()[
        "change_request"]["id"]
    assert (await client.post(f"/change-requests/{cid}/withdraw", headers=CSRF)).json()["status"] == "withdrawn"
    assert (await client.post(f"/change-requests/{cid}/approve", headers=CSRF)).status_code == 409


async def test_rules_write_tools_and_skill_go_through_approval(client, idp, world, mcp_gw, resolver):
    t = await _two_admins(client, idp, world)
    c = await _connect(client)
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    r = await client.put(f"/mcp/connections/{c['id']}/tools", json={"tools": ["izin_bakiyesi"]}, headers=CSRF)
    assert r.status_code == 200                                         # yalnızca okuma: istek gerekmez
    r = await client.put(f"/mcp/connections/{c['id']}/tools",
                         json={"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"]}, headers=CSRF)
    assert r.status_code == 202 and r.json()["change_request"]["kind"] == "mcp_write_tools"
    write_cr = r.json()["change_request"]["id"]
    rule = {"name": "Uzun izin", "connection": c["slug"], "tool": "*", "effect": "deny", "conditions": []}
    r = await client.post("/mcp/rules", json=rule, headers=CSRF)
    assert r.status_code == 202 and r.json()["change_request"]["kind"] == "tool_rules"
    rule_cr = r.json()["change_request"]["id"]
    s = await _skill(client)
    r = await client.post(f"/skills/{s['slug']}/publish", json={"note": "İlk"}, headers=CSRF)
    assert r.status_code == 202 and r.json()["change_request"]["kind"] == "skill_publish"
    skill_cr = r.json()["change_request"]["id"]

    await _as(client, idp, "u-ikinci")
    for cid in (write_cr, rule_cr, skill_cr):
        r = await client.post(f"/change-requests/{cid}/approve", headers=CSRF)
        assert r.status_code == 200, r.text
    assert world.mcp[UUID(c["id"])][1].write_tools == ("izin_talebi_olustur",)
    assert [x["name"] for x in (await client.get("/mcp/rules")).json()] == ["Uzun izin"]
    assert (await client.get(f"/skills/{s['slug']}")).json()["published_version"] == 1


async def test_restore_is_exempt_but_notifies(client, idp, world, notifier):
    await _setup(client, idp, world)
    a = await _create(client, [])                                     # bayraklar kapalıyken yayınlandı (v1)
    t = next(t for t in world.tenants.values() if t.slug == "acme")
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    await client.put("/tenants/me/publish-rules", json=FLAGS, headers=CSRF)
    r = await client.post(f"/assistants/{a['id']}/versions/1/restore", json={"note": "acil"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["published_version"] == 2
    await deliver_notices(world, notifier)          # bildirim işçisi (H17)
    assert ("restore", "u-ikinci@test", a["name"], 1) in notifier.changes


async def test_member_cannot_see_requests(client, idp, world):
    t = await _two_admins(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await _as(client, idp, "u-uye")
    assert (await client.get("/change-requests")).json()["error"]["code"] == "forbidden"


def test_widens_write_detects_only_widening():
    from modules.studio.contract import Definition
    from modules.studio.domain.four_eyes import widens_write
    base = Definition(model="strong", system_prompt="x", tools=())
    assert not widens_write(base, base) and not widens_write(None, base)
    assert widens_write(base, Definition(model="strong", system_prompt="x", tools=(), mcp_write=True))
    on = Definition(model="strong", system_prompt="x", tools=(), mcp_write=True, api_write="approve")
    assert widens_write(on, Definition(model="strong", system_prompt="x", tools=(), mcp_write=True,
                                       api_write="auto", api_auto_tools=("t",)))
    assert not widens_write(on, Definition(model="strong", system_prompt="x", tools=()))      # daraltma serbest


async def test_write_flag_alone_gates_only_widening_publish(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    await client.put("/tenants/me/publish-rules", json={"four_eyes_write": True}, headers=CSRF)
    a = await _create(client, [], publish=False)
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "yazmasız"}, headers=CSRF)
    assert r.status_code == 200                                            # yazma yok: doğrudan


@pytest.mark.parametrize(("extra", "shown"), [({"outcome_unknown_before": True}, True), ({}, "yok"),
                                              ({"outcome_unknown_before": "true"}, "yok")])
def test_second_approver_sees_the_unknown_outcome_warning(extra, shown):
    """CY2 Y3: ikinci onaylayan da "daha önce yapılmış olabilir" uyarısını görür; uyarı yoksa alan hiç yoktur."""
    now = datetime.now(UTC)
    request = ChangeRequest(uuid4(), ChangeKind.AGENT_ACTION, "a", "Jira", {
        "assistant": "yardim", "connection": "jira", "tool": "createJiraIssue", "arguments": {}, **extra},
        "f", [], None, "u-ayse", None, ChangeStatus.PENDING, None, None, now, None, now + timedelta(days=1))
    assert change_out(request).model_dump(mode="json")["action"].get("outcome_unknown_before", "yok") == shown
