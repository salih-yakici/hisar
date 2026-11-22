"""HTTP sözleşmesi: asistan yaşam döngüsü — taslak, yayın, sürümler, geri dönüş, yayın kuralları (ADR-043)."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.identity import Role
from modules.evaluation.contract import EvalRun, RunActor, RunStatus
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup

ASK = {"messages": [{"role": "user", "content": "izin?"}]}


async def _edit(client, a, prompt):
    d = a["definition"] | {"system_prompt": prompt}
    r = await client.put(f"/assistants/{a['id']}", json={"name": a["name"], "definition": d,
                                                          "collection_ids": a["collection_ids"]}, headers=CSRF)
    assert r.status_code == 200, r.text
    return r.json()


def _eval_done(world, tenant_id, assistant_id, passed, total, fingerprint):
    run = EvalRun(uuid4(), assistant_id, RunStatus.DONE, None, RunActor("u-admin", "admin", ()), total, total, passed,
                  created_at=datetime.now(UTC), finished_at=datetime.now(UTC))
    world.eval_runs[run.id] = (tenant_id, run, [])
    world.__dict__.setdefault("eval_fingerprints", {})[run.id] = fingerprint


async def test_new_assistant_is_draft_until_published(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    a = await _create(client, [], publish=False)
    assert a["published_version"] is None and a["has_unpublished_changes"] is True
    r = await client.post(f"/assistants/{a['id']}/chat", json=ASK, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "assistant_not_published")
    r = await client.put(f"/assistants/{a['id']}/embed", json={"enabled": True, "allowed_origins": ["https://acme.example"]},
                         headers=CSRF)
    assert r.json()["error"]["code"] == "assistant_not_published"
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/assistants")).json() == []                   # üye taslağı görmez


async def test_publish_versions_and_restore(client, idp, world, assistants):
    await _setup(client, idp, world)
    a = await _create(client, [])
    assert (a["published_version"], a["has_unpublished_changes"]) == (1, False)
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "aynı"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "nothing_to_publish")
    a = await _edit(client, a, "Yeni talimat.")
    assert a["published_version"] == 1 and a["has_unpublished_changes"] is True
    check = (await client.get(f"/assistants/{a['id']}/publish-check")).json()
    assert check["has_changes"] and check["can_publish"] and check["rules"] == []
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "Talimat kısaldı"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["published_version"] == 2
    versions = (await client.get(f"/assistants/{a['id']}/versions")).json()
    assert [(v["version"], v["active"], v["note"]) for v in versions] == [(2, True, "Talimat kısaldı"),
                                                                         (1, False, "İlk sürüm")]
    v1 = (await client.get(f"/assistants/{a['id']}/versions/1")).json()
    assert v1["definition"]["system_prompt"] != "Yeni talimat."
    r = await client.post(f"/assistants/{a['id']}/versions/1/restore", json={}, headers=CSRF)
    restored = r.json()
    assert r.status_code == 200 and restored["published_version"] == 3 and not restored["has_unpublished_changes"]
    assert restored["definition"]["system_prompt"] == v1["definition"]["system_prompt"]   # taslak da eşitlenir
    assert len((await client.get(f"/assistants/{a['id']}/versions")).json()) == 3     # geçmiş doğrusal
    assert (await client.get(f"/assistants/{a['id']}/versions/9")).status_code == 404


async def test_publish_rules_are_the_tenants_choice(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    rules = (await client.get("/tenants/me/publish-rules")).json()
    assert (rules["min_eval_score"], rules["require_eval"]) == (None, False)          # varsayılan: kural yok
    r = await client.put("/tenants/me/publish-rules", json={"min_eval_score": 80, "require_eval": False},
                         headers=CSRF)
    assert r.status_code == 200 and r.json()["min_eval_score"] == 80
    a = await _create(client, [], publish=False)
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "publish_rule_failed")
    fp = (await client.get(f"/assistants/{a['id']}/publish-check")).json()
    assert fp["can_publish"] is False and not fp["rules"][0]["ok"]
    draft_fp = world.assistants[UUID(a["id"])][1].draft_fingerprint
    _eval_done(world, t.id, UUID(a["id"]), 7, 10, draft_fp)                  # %70 < 80
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF)).status_code == 409
    _eval_done(world, t.id, UUID(a["id"]), 9, 10, "eski-taslak")            # skor yeter ama başka taslakla
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF)).status_code == 409
    _eval_done(world, t.id, UUID(a["id"]), 9, 10, draft_fp)
    r = await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF)
    assert r.status_code == 200, r.text
    r = await client.put("/tenants/me/publish-rules", json={"min_eval_score": 101, "require_eval": False},
                         headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"


async def test_member_cannot_publish_or_change_rules(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    a = await _create(client, [], publish=False)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for r in (await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF),
              await client.get(f"/assistants/{a['id']}/versions"),
              await client.put("/tenants/me/publish-rules", json={"require_eval": True}, headers=CSRF)):
        assert r.json()["error"]["code"] == "forbidden"


async def test_other_tenant_cannot_see_or_publish(client, idp, world, assistants):
    await _setup(client, idp, world)
    a = await _create(client, [])
    await _setup(client, idp, world, slug="rakip")
    assert (await client.get(f"/assistants/{a['id']}/versions")).status_code == 404
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "x"}, headers=CSRF)).status_code == 404
    assert (await client.post(f"/assistants/{a['id']}/versions/1/restore", json={}, headers=CSRF)).status_code == 404
