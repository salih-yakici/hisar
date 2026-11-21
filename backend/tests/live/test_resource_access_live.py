"""YT3 adım 9 uçtan uca: asistan kademeleri gerçek Keycloak belirteciyle (grup tam yolu, üst yollarıyla açılır).

Kişi alt gruba (`canli-satis/istanbul`) girer → `kullanır`ı üst gruba (`canli-satis`) açık, yayındaki asistanı
yeni girişte vitrin olarak görür; `düzenler` grubundaki kişi taslağı düzenler, yalnızca kullanan 403 alır; gruptan
çıkan kişi sonraki belirteçte 404 alır (varlık sızmaz). Kullanma `GET /assistants/{id}` ile kanıtlanır: sohbet de
aynı kademe kuralını (`hisar_core.resource_access.level`, etkin gruplarla) uygular, model çağrısı gerekmez. Çalışan portal-api (Traefik), sahip ve üye oturumlarıyla API üzerinden; temizlik
`provisioned_tenant` (realm silinir: grup ve kişiler de; kiracı satırı silinince asistan da)."""
import pytest

from .test_roles_groups_live import CSRF, _invite, _sign_in

pytestmark = pytest.mark.live
EDIT, PARENT, CHILD = "canli-duzen", "canli-satis", "canli-satis/istanbul"


async def _listed(client) -> dict[str, str]:
    return {a["id"]: a["access"] for a in (await client.get("/assistants")).json()}


async def test_subgroup_uses_parent_grant_editor_edits_and_removal_hides_on_next_token(provisioned_tenant):
    t = provisioned_tenant
    async with _sign_in(t["email"]) as owner:
        for body in ({"name": PARENT}, {"name": "istanbul", "parent": PARENT}, {"name": EDIT}):
            r = await owner.post("/settings/groups", json=body, headers=CSRF)
            assert r.status_code == 201, r.text
        r = await owner.post("/assistants", json={"template_slug": "general-document", "name": "Canlı satış"},
                             headers=CSRF)
        assert r.status_code == 201, r.text
        assistant = r.json()
        aid = assistant["id"]
        r = await owner.put(f"/assistants/{aid}/access", json={"allowed_groups": [PARENT], "edit_groups": [EDIT]},
                            headers=CSRF)
        assert r.status_code == 200, r.text
        assert (r.json()["allowed_groups"], r.json()["edit_groups"]) == ([PARENT], [EDIT])
        r = await owner.post(f"/assistants/{aid}/publish", json={"note": "canlı"}, headers=CSRF)
        assert r.status_code == 200 and r.json()["published_version"] == 1, r.text

        user_id, user_email = await _invite(owner, t["slug"], "member")
        editor_id, editor_email = await _invite(owner, t["slug"], "member")

    async with _sign_in(user_email) as user:                    # grupsuz: yok gibi
        assert (await user.get(f"/assistants/{aid}")).status_code == 404
        assert aid not in await _listed(user)

    async with _sign_in(t["email"]) as owner:
        r = await owner.put(f"/settings/groups/{CHILD}/members/{user_id}", headers=CSRF)
        assert r.status_code == 200 and r.json()["groups"] == [CHILD], r.text
        r = await owner.put(f"/settings/groups/{EDIT}/members/{editor_id}", headers=CSRF)
        assert r.status_code == 200 and r.json()["groups"] == [EDIT], r.text

    prompt = assistant["definition"]["system_prompt"] + "\n- Satış ekibinin taslağı."
    body = {"name": assistant["name"], "description": assistant["description"],
            "definition": {**assistant["definition"], "system_prompt": prompt},
            "collection_ids": assistant["collection_ids"]}

    async with _sign_in(user_email) as user:                    # yeni belirteç: alt grup yolu → üst gruba açık
        r = await user.get(f"/assistants/{aid}")
        assert r.status_code == 200, r.text
        assert r.json()["access"] == "use" and "definition" not in r.json()    # vitrin (K7)
        assert (await _listed(user)).get(aid) == "use"
        r = await user.put(f"/assistants/{aid}", json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), r.text

    async with _sign_in(editor_email) as editor:
        r = await editor.get(f"/assistants/{aid}")
        assert r.status_code == 200 and r.json()["access"] == "edit", r.text
        r = await editor.put(f"/assistants/{aid}", json=body, headers=CSRF)
        assert r.status_code == 200, r.text
        assert r.json()["definition"]["system_prompt"] == prompt and r.json()["has_unpublished_changes"]

    async with _sign_in(t["email"]) as owner:
        r = await owner.delete(f"/settings/groups/{CHILD}/members/{user_id}", headers=CSRF)
        assert r.status_code == 200 and r.json()["groups"] == [], r.text

    async with _sign_in(user_email) as user:                    # sonraki belirteç: grup yok → 404
        assert (await user.get(f"/assistants/{aid}")).status_code == 404
        assert aid not in await _listed(user)
        r = await user.put(f"/assistants/{aid}", json=body, headers=CSRF)
        assert r.status_code == 404, r.text
