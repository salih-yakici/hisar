"""HTTP sözleşmesi: sohbete dosya ekleme (ADR-038) — metin çıkarılır (dosya saklanmaz), iletiyle gönderilince
konuşmaya bağlanır ve sonraki sorularda da modele gider; yalnızca sahibi kullanır; sınırlar kısıtlardan."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup
from .test_documents_api import _collection

NOTES = "# Toplantı\n\nKarar: proje Mart'ta başlar.\n".encode()


async def _attach(client, name="notlar.md", data=NOTES):
    return await client.post("/chat/attachments", files={"file": (name, data)}, headers=CSRF)


async def test_attachment_goes_to_model_with_every_turn_and_is_listed(client, idp, world, assistants):
    await _setup(client, idp, world)
    r = await _attach(client)
    assert r.status_code == 201, r.text
    att = r.json()
    assert att["filename"] == "notlar.md" and att["chars"] > 0 and att["truncated"] is False
    r = await client.post("/chat", json={"message": "Özetle", "attachment_ids": [att["id"]]}, headers=CSRF)
    assert r.status_code == 200, r.text
    cid = r.json()["conversation_id"]
    sent = assistants.calls[-1]["metadata"]["attachments"]
    assert sent == [{"name": "notlar.md", "text": "# Toplantı\n\nKarar: proje Mart'ta başlar."}]
    # Takip sorusu: ek yeniden gönderilmeden modele gider
    await client.post("/chat", json={"message": "Ne zaman başlıyor?", "conversation_id": cid}, headers=CSRF)
    assert assistants.calls[-1]["metadata"]["attachments"] == sent
    detail = (await client.get(f"/conversations/{cid}")).json()
    assert [m["attachments"] for m in detail["messages"]][:2] == [[att], []]       # soru iletisine bağlı
    # Gönderilmiş ek tekrar kullanılamaz, silinemez
    r = await client.post("/chat", json={"message": "x", "attachment_ids": [att["id"]]}, headers=CSRF)
    assert r.status_code == 404
    assert (await client.delete(f"/chat/attachments/{att['id']}", headers=CSRF)).status_code == 404
    # Konuşma silinince ek de gider (CASCADE: tests/db/test_chat_attachments.py)


async def test_attachment_with_assistant_and_owner_only(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    att = (await _attach(client)).json()
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post(f"/assistants/{a['id']}/chat", json={"message": "x", "attachment_ids": [att["id"]]},
                          headers=CSRF)
    assert r.status_code == 404                                                     # başkasının eki
    assert (await client.delete(f"/chat/attachments/{att['id']}", headers=CSRF)).status_code == 404
    mine = (await _attach(client)).json()
    r = await client.post(f"/assistants/{a['id']}/chat", json={"message": "Karşılaştır",
                                                                "attachment_ids": [mine["id"]]}, headers=CSRF)
    assert r.status_code == 200 and assistants.calls[-1]["metadata"]["attachments"][0]["name"] == "notlar.md"
    # Durumsuz biçimde ek yok
    r = await client.post(f"/assistants/{a['id']}/chat", json={"messages": [{"role": "user", "content": "x"}],
                                                                "attachment_ids": [mine["id"]]}, headers=CSRF)
    assert r.status_code == 422


async def test_attachment_limits(client, idp, world, assistants):
    await _setup(client, idp, world)
    assert (await _attach(client, "x.exe", b"MZ")).status_code == 415
    assert (await _attach(client, "bos.txt", b"   \n")).json()["error"]["code"] == "empty_document"
    ids = [(await _attach(client)).json()["id"] for _ in range(4)]
    r = await client.post("/chat", json={"message": "x", "attachment_ids": ids}, headers=CSRF)
    assert r.status_code == 422                                                     # ileti başına 3
    assert (await client.delete(f"/chat/attachments/{ids[3]}", headers=CSRF)).status_code == 204
    world.chat_attachment_chars = 60
    r = await client.post("/chat", json={"message": "x", "attachment_ids": ids[:3]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "attachment_budget_full")


async def test_draft_trial_takes_attachments_without_saving(client, idp, world, assistants):
    """SB: playground'da kaydedilmemiş ayarla denemede ek modele gider; konuşmaya bağlanmaz, sonraki turda yine
    gönderilebilir; başkasının eki 404."""
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    att = (await _attach(client)).json()
    body = {"messages": [{"role": "user", "content": "Özetle"}], "attachment_ids": [att["id"]],
            "draft": {"definition": a["definition"], "collection_ids": []}}
    for _ in range(2):                                                              # her turda yeniden gönderilir
        r = await client.post(f"/assistants/{a['id']}/chat", json=body, headers=CSRF)
        assert r.status_code == 200, r.text
        assert assistants.calls[-1]["metadata"]["attachments"][0]["name"] == "notlar.md"
        assert r.json().get("conversation_id") is None                               # saklanmaz
    assert (await client.get("/conversations")).json() == []
    assert (await client.delete(f"/chat/attachments/{att['id']}", headers=CSRF)).status_code == 204   # hâlâ bekliyor
    world.add_user(t, "u-yonetici", role=Role.ADMIN)
    other = (await _attach(client)).json()
    await sign_in(client, idp, claims("u-yonetici"))
    r = await client.post(f"/assistants/{a['id']}/chat", json={**body, "attachment_ids": [other["id"]]}, headers=CSRF)
    assert r.status_code == 404
