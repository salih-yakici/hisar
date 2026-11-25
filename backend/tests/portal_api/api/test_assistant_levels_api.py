"""YT3 adım 6 — asistan kademeleri HTTP'de: kullanana vitrin (K7), `görür` tanımı okur, `düzenler` taslak + yayın +
arşiv (K8: dört göz açıkken yayın onaya düşer), erişimi yalnızca modül izni değiştirir; kullanamayan 404 (varlık
sızmaz), kademesi yetmeyen 403; alt grup üyesi üst grubun kademesini alır; modül yöneticisi etkilenmez."""
from dataclasses import replace
from uuid import UUID

from hisar_core.identity import Role
from hisar_core.permissions import permissions_for_role
from modules.platform.contract import ApprovalRules
from modules.voice.contract import DEFAULT_VOICE
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup

DEFINITION_FIELDS = {"definition", "collection_ids", "allowed_groups", "view_groups", "edit_groups",
                     "delete_groups", "test_version", "has_unpublished_changes", "template_update"}


async def _as(client, idp, world, t, subject, groups=(), extra=()):
    if subject not in world.users[t.id]:
        u = world.add_user(t, subject, role=Role.MEMBER, groups=groups)
        if extra:
            world.users[t.id][subject] = replace(u, permissions=permissions_for_role("member") | set(extra))
    await sign_in(client, idp, claims(subject))


async def _leveled(client):
    """Yönetici: kullanır finans, görür denetim, düzenler finans/yonetim."""
    a = await _create(client, [])
    r = await client.put(f"/assistants/{a['id']}/access", json={
        "allowed_groups": ["finans"], "view_groups": ["denetim"], "edit_groups": ["finans/yonetim"]}, headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["access"] == "edit"                                     # yönetici: modül izni → düzenler
    assert (body["view_groups"], body["edit_groups"], body["delete_groups"]) == (["denetim"], ["finans/yonetim"], [])
    return body


def _definition(a: dict, prompt: str | None = None) -> dict:
    definition = a["definition"] | ({"system_prompt": prompt} if prompt else {})
    return {"name": a["name"], "description": a["description"], "definition": definition,
            "collection_ids": a["collection_ids"]}


async def test_outsider_and_rival_tenant_get_404_everywhere(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    calls = [("get", url, None), ("put", url, _definition(a)), ("get", f"{url}/versions", None),
             ("get", f"{url}/versions/1", None), ("post", f"{url}/publish", {"note": "x"}),
             ("get", f"{url}/publish-check", None), ("get", f"{url}/embed", None), ("post", f"{url}/archive", {}),
             ("get", f"{url}/archive-impact", None), ("put", f"{url}/avatar", {"preset": "bot-graphite"}),
             ("get", f"{url}/avatar.webp", None), ("get", f"{url}/template-update", None)]

    async def all_404():
        for method, path, body in calls:
            kw = {} if method == "get" else {"headers": CSRF} | ({"json": body} if body is not None else {})
            r = await getattr(client, method)(path, **kw)
            assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found"), path

    await _as(client, idp, world, t, "u-satis", ("satis",))            # grup dışı: varlık sızmaz
    assert (await client.get("/assistants")).json() == []
    await all_404()
    await _setup(client, idp, world, "rakip")                           # başka kurumun yöneticisi
    await all_404()


async def test_use_level_sees_showcase_and_cannot_edit(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    await _as(client, idp, world, t, "u-finans", ("finans",))
    listed = (await client.get("/assistants")).json()
    got = (await client.get(url)).json()
    for card in (listed[0], got):                                       # K7: vitrin, tanım yok
        assert card["access"] == "use" and card["name"] == a["name"] and card["published_version"] == 1
        assert not DEFINITION_FIELDS & card.keys(), card.keys()
        assert {"voice", "code_exec", "avatar", "description", "example_questions"} <= card.keys()   # açılış soruları
    for method, path, body in [("put", url, _definition(a)), ("get", f"{url}/versions", None),
                               ("post", f"{url}/publish", {"note": "x"}), ("get", f"{url}/embed", None),
                               ("post", f"{url}/archive", {}), ("put", f"{url}/avatar", {"preset": "bot-graphite"}),
                               ("get", f"{url}/template-update", None)]:
        kw = {} if method == "get" else {"headers": CSRF} | ({"json": body} if body is not None else {})
        r = await getattr(client, method)(path, **kw)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), path
    r = await client.post(f"{url}/chat", json={"message": "Bütçe?"}, headers=CSRF)
    assert r.status_code != 403, r.text                                  # kullanır sohbet eder (kanal kuralı aynı)


async def test_view_level_reads_definition_but_cannot_change(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    await _as(client, idp, world, t, "u-denetci", ("denetim",))
    got = (await client.get(url)).json()
    assert got["access"] == "view" and got["definition"]["system_prompt"] == a["definition"]["system_prompt"]
    assert got["allowed_groups"] == ["finans"] and got["view_groups"] is None   # kademe grupları modül iznine
    assert (await client.get(f"{url}/versions")).status_code == 200
    assert (await client.get(f"{url}/versions/1")).status_code == 200
    assert (await client.get(f"{url}/embed")).status_code == 200
    for method, path, body in [("put", url, _definition(a)), ("post", f"{url}/publish", {"note": "x"}),
                               ("put", f"{url}/embed", {"enabled": False, "origins": []}),
                               ("post", f"{url}/archive", {})]:
        r = await getattr(client, method)(path, headers=CSRF, json=body)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), path


async def test_edit_subgroup_edits_publishes_archives_but_cannot_change_access(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    await _as(client, idp, world, t, "u-butce", ("finans/yonetim/butce",))  # düzenler grubunun alt grubu
    assert (await client.get(url)).json()["access"] == "edit"
    r = await client.put(url, json=_definition(a, "Bütçeyi yanıtla") | {"name": "Bütçe Asistanı"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["name"] == "Bütçe Asistanı", r.text
    r = await client.post(f"{url}/publish", json={"note": "Ad değişti"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["published_version"] == 2, r.text
    assert (await client.put(f"{url}/avatar", json={"preset": "bot-graphite"}, headers=CSRF)).status_code == 200
    assert (await client.post(f"{url}/archive", json={}, headers=CSRF)).status_code == 204
    assert (await client.post(f"{url}/unarchive", headers=CSRF)).status_code == 204
    r = await client.put(f"{url}/access", json={"allowed_groups": []}, headers=CSRF)
    assert r.status_code == 403                                         # kimse kendini genişletemez (K2/K4)
    assert (await client.post("/assistants", json={"template_slug": "hr-policy", "name": "x"},
                              headers=CSRF)).status_code == 403           # oluşturma modül izninde


async def test_edit_level_publish_goes_to_four_eyes(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    world.__dict__.setdefault("approvals", {}).setdefault("rules", {})[t.id] = ApprovalRules(publish=True)
    await _as(client, idp, world, t, "u-yonetim", ("finans/yonetim",))
    await client.put(url, json=_definition(a, "Yeni talimat"), headers=CSRF)
    r = await client.post(f"{url}/publish", json={"note": "Onaya"}, headers=CSRF)
    assert r.status_code == 202 and r.json()["change_request"]["kind"] == "assistant_publish", r.text


async def test_module_admin_unaffected_and_access_lists_bounded_and_audited(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [], publish=False)                        # taslak: yönetici görür
    url = f"/assistants/{a['id']}"
    world.resource_groups_max = 2
    r = await client.put(f"{url}/access", json={"allowed_groups": [], "view_groups": ["a", "b", "c"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    r = await client.put(f"{url}/access", json={"allowed_groups": ["x"], "delete_groups": ["kurul"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["delete_groups"] == ["kurul"] and r.json()["view_groups"] == []
    r = await client.put(f"{url}/access", json={"allowed_groups": ["x"]}, headers=CSRF)
    assert r.json()["delete_groups"] == ["kurul"]                        # verilmeyen kademe değişmez
    detail = [d for tid, act, _, d in world.audit if tid == t.id and act == "assistant.access_changed"][0]
    assert detail["old_delete_groups"] == [] and detail["delete_groups"] == ["kurul"] and "view_groups" not in detail
    listed = (await client.get("/assistants")).json()
    assert listed[0]["access"] == "edit" and listed[0]["definition"]   # grupta olmasa da modül izni kapsar
    assert (await client.get(f"{url}/versions")).status_code == 200


async def test_publisher_module_sees_and_publishes_eval_outsider_gets_404(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    await _as(client, idp, world, t, "u-yayinci", ("satis",), extra=("studio.assistants.publish",))
    got = (await client.get(url)).json()
    assert got["access"] == "view" and got["definition"]                 # yayın izni bütün asistanları görür
    r = await client.post(f"{url}/publish", json={"note": "x"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "nothing_to_publish")   # kapıdan geçti (K8)
    assert (await client.put(url, json=_definition(a), headers=CSRF)).status_code == 403

    await _as(client, idp, world, t, "u-olcer", ("satis",), extra=("evaluation.view", "conversations.feedback.review"))
    for path in (f"{url}/eval/cases", f"{url}/eval/runs", f"{url}/eval/candidates"):
        r = await client.get(path)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found"), path   # modül izni var, asistan yok
    assert UUID(a["id"]) in world.assistants


async def test_delete_permission_alone_cannot_edit_but_purges_archived(client, idp, world):
    """Karar 10 (TL 2026-11-21): silme izni düzenleme vermez; bütün asistanları görür, arşivdekini kalıcı siler."""
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}"
    assert (await client.post(f"{url}/archive", json={}, headers=CSRF)).status_code == 204
    await _as(client, idp, world, t, "u-silici", ("satis",), extra=("studio.assistants.delete",))
    got = (await client.get(url)).json()
    assert got["access"] == "view" and got["archived_at"]               # arşivdekini görür
    for method, path, body in [("put", url, _definition(a)), ("post", f"{url}/unarchive", None)]:
        kw = {"headers": CSRF} | ({"json": body} if body is not None else {})
        r = await getattr(client, method)(path, **kw)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), path
    assert (await client.delete(url, headers=CSRF)).status_code == 204
    assert UUID(a["id"]) not in world.assistants


async def test_dependencies_need_view_level(client, idp, world):
    """YT3 adım 8a: uyarı paneli `görür` ve üstüne (düzenleyen de görür); kullanana 403, grup dışına 404."""
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    url = f"/assistants/{a['id']}/dependencies"
    await _as(client, idp, world, t, "u-denetci", ("denetim",))
    assert (await client.get(url)).status_code == 200
    await _as(client, idp, world, t, "u-butce", ("finans/yonetim",))
    assert (await client.get(url)).status_code == 200
    await _as(client, idp, world, t, "u-finans", ("finans",))
    assert (await client.get(url)).json()["error"]["code"] == "forbidden"
    await _as(client, idp, world, t, "u-satis", ("satis",))
    assert (await client.get(url)).status_code == 404


async def test_showcase_buttons_follow_published_version_not_draft(client, idp, world):
    """YT3 adım 8a: vitrinin `voice` / `code_exec`'i sohbetin çalıştırdığı yayın sürümünden."""
    t = await _setup(client, idp, world)
    a = await _leveled(client)
    voice = {"voice": DEFAULT_VOICE, "greeting": "Merhaba", "interruptions": True, "silence_s": 15}
    body = _definition(a)
    body["definition"] = body["definition"] | {"voice": voice}
    r = await client.put(f"/assistants/{a['id']}", json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    await _as(client, idp, world, t, "u-finans", ("finans",))
    assert (await client.get(f"/assistants/{a['id']}")).json()["voice"] is False         # taslakta, yayında değil
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "Sesli"}, headers=CSRF)).status_code \
        == 200
    await sign_in(client, idp, claims("u-finans"))
    assert (await client.get(f"/assistants/{a['id']}")).json()["voice"] is True
