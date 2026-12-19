"""HTTP sözleşmesi: genel sohbet yetenek anahtarları ve genel sohbete bağlı koleksiyonlar (GY, ADR-037 eki).

Anahtarlar `GET /tenants/me/general-assistant`'ta herkese (Sohbet ekranı bilir), bağlı koleksiyonlar yalnızca
`studio.assistants.manage` ile ayrı uçta (üyeye 403; ayar yanıtında kimlik yok, TN1). Başka kurumun koleksiyonu 404,
arşivdeki 409, sınır üstü 422. Denetim kaydı içeriksiz: anahtarlar ayrı alanlarda (web araması dahil), koleksiyon
sayısı; talimat metni ve koleksiyon adı yok."""
import uuid

from hisar_core.identity import Role
from modules.knowledge.contract import MAX_COLLECTIONS
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_chat_api import _setup
from .test_documents_api import _collection

SWITCHES = ("code_exec", "file_upload", "documents", "user_memory", "web_search", "plan_mode_allowed", "charts",
            "presentations")
URL, COLLECTIONS = "/tenants/me/general-assistant", "/tenants/me/general-assistant/collections"


async def test_switches_default_partial_update_and_audit(client, idp, world):
    t = await _setup(client, idp, world)
    got = (await client.get(URL)).json()
    assert {k: got[k] for k in SWITCHES} == {"code_exec": True, "file_upload": True, "documents": True,
                                             "user_memory": True, "web_search": False,     # K1
                                             "plan_mode_allowed": True,                   # göç B: açık
                                             "charts": True, "presentations": True}       # göç C: açık
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "web_search": True,
                                    "code_exec": False}, headers=CSRF)
    assert r.status_code == 200, r.text
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "documents": False},
                         headers=CSRF)
    assert {k: r.json()[k] for k in SWITCHES} == {"code_exec": False, "file_upload": True, "documents": False,
                                                  "user_memory": True, "web_search": True,
                                                  "plan_mode_allowed": True, "charts": True,
                                                  "presentations": True}                     # gönderilmeyen korunur
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "plan_mode_allowed": False,
                                    "web_search": None}, headers=CSRF)                  # None = değişmez
    assert {k: r.json()[k] for k in SWITCHES} == {"code_exec": False, "file_upload": True, "documents": False,
                                                  "user_memory": True, "web_search": True,
                                                  "plan_mode_allowed": False, "charts": True, "presentations": True}
    assert (await client.get(URL)).json()["plan_mode_allowed"] is False
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "charts": False},
                         headers=CSRF)                                                   # göç C: yalnız grafik
    assert {k: r.json()[k] for k in ("charts", "presentations", "plan_mode_allowed")} == {
        "charts": False, "presentations": True, "plan_mode_allowed": False}
    r = await client.put(URL, json={"enabled": True, "instructions": "Gizli talimat", "presentations": False,
                                    "charts": None}, headers=CSRF)                      # None = değişmez
    assert {k: r.json()[k] for k in ("charts", "presentations")} == {"charts": False, "presentations": False}
    changes = [d for _t, a, _r, d in world.audit if a == "general_assistant.changed"]
    assert changes[-1] == {"enabled": True, "instructions": True, "code_exec": False, "file_upload": True,
                           "documents": False, "user_memory": True, "web_search": True, "plan_mode_allowed": False,
                           "charts": False, "presentations": False, "collections": 0}
    assert (changes[-2]["charts"], changes[-2]["presentations"]) == (False, True)       # ayrı alan, ayrı kayıt
    assert changes[-3]["plan_mode_allowed"] is False and changes[-3]["charts"] is True
    assert changes[-4]["plan_mode_allowed"] is True
    assert changes[-5]["web_search"] is True and "Gizli" not in str(changes)              # koşul 5 / 6

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    got = (await client.get(URL)).json()
    assert got["documents"] is False and "collection_ids" not in got                      # üye anahtarları görür
    assert (got["plan_mode_allowed"], got["charts"], got["presentations"]) == (False, False, False)
    for body in ({"enabled": True, "web_search": False}, {"enabled": True, "plan_mode_allowed": True},
                 {"enabled": True, "charts": True}, {"enabled": True, "presentations": True}):
        r = await client.put(URL, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    assert (await client.get(URL)).json()["presentations"] is False                      # 403: değer değişmedi


async def test_collections_need_permission_and_stay_in_tenant(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK Gizli Yönetmelik")
    r = await client.put(COLLECTIONS, json={"collection_ids": [col["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()) == (200, {"collection_ids": [col["id"]]})
    assert (await client.get(COLLECTIONS)).json() == {"collection_ids": [col["id"]]}
    assert "collection_ids" not in (await client.get(URL)).json()                      # TN1: ayar yanıtında yok
    detail = [d for _t, a, _r, d in world.audit if a == "general_assistant.changed"][-1]
    assert detail["collections"] == 1 and "Gizli" not in str(detail) and col["id"] not in str(detail)
    too_many = {"collection_ids": [str(uuid.uuid4()) for _ in range(MAX_COLLECTIONS + 1)]}
    assert (await client.put(COLLECTIONS, json=too_many, headers=CSRF)).status_code == 422

    archived = await _collection(client, "Arşiv")
    assert (await client.post(f"/collections/{archived['id']}/archive", headers=CSRF)).status_code == 204
    r = await client.put(COLLECTIONS, json={"collection_ids": [col["id"], archived["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "collection_archived")
    assert (await client.get(COLLECTIONS)).json() == {"collection_ids": [col["id"]]}      # reddedilen iz bırakmaz

    world.add_user(t, "u-uye", role=Role.MEMBER)                                       # koşul 8
    await sign_in(client, idp, claims("u-uye"))
    for r in (await client.get(COLLECTIONS), await client.put(COLLECTIONS, json={"collection_ids": []},
                                                              headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")

    await _setup(client, idp, world, slug="globex")                                     # koşul 1
    assert (await client.get(COLLECTIONS)).json() == {"collection_ids": []}
    r = await client.put(COLLECTIONS, json={"collection_ids": [col["id"]]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "collection_not_found")
