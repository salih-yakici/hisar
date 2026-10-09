"""HTTP sözleşmesi: kendini iyileştiren döngü (ADR-036) — kullanıcı yalnızca kendi konuşmasına geri bildirim verir;
yöneticiye varsayılan olarak yalnızca sayı gider; açıkça paylaşılırsa maskeli soru + cevap değerlendirme adayı olur;
aday yöneticinin düzeltmesiyle altın sete eklenir; geri çekme ve konuşma silme içeriği de siler."""
from hisar_core.identity import Role

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup
from .test_documents_api import _collection


async def _conversation(client, assistant_id, question="Yıllık izin kaç gün?"):
    r = await client.post(f"/assistants/{assistant_id}/chat", json={"message": question}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json()["message_seq"] == 1                      # kaydedilen cevabın sırası (geri bildirim bununla)
    return r.json()["conversation_id"]


async def _feedback(client, cid, seq, **body):
    return await client.put(f"/conversations/{cid}/messages/{seq}/feedback", json=body, headers=CSRF)


async def test_feedback_counts_reach_admin_but_content_only_when_shared(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    private = await _conversation(client, a["id"], "Benim maaşım neden düştü?")
    shared = await _conversation(client, a["id"], "İzin için kime yazmalıyım, ayse.yilmaz@ornek.com uygun mu?")

    assert (await _feedback(client, private, 0, rating=1)).status_code == 422          # kullanıcı iletisi
    r = await _feedback(client, private, 1, rating=-1, reason="incomplete")
    assert r.status_code == 200 and r.json() == {"rating": -1, "reason": "incomplete", "note": None,
                                                 "shared": False}
    r = await _feedback(client, shared, 1, rating=-1, reason="wrong", note="Yanlış kişiyi söyledi", share=True)
    assert r.json()["shared"] is True
    detail = (await client.get(f"/conversations/{shared}")).json()
    assert [m["seq"] for m in detail["messages"]] == [0, 1] and detail["messages"][1]["feedback"]["rating"] == -1

    await sign_in(client, idp, claims("u-acme", "acme"))                              # kurum yöneticisi
    assert (await _feedback(client, private, 1, rating=1)).status_code == 404         # başkasının konuşması
    insights = (await client.get(f"/assistants/{a['id']}/insights")).json()
    assert insights["satisfaction"] == {"up": 0, "down": 2, "reasons": {"incomplete": 1, "wrong": 1},
                                        "pending_candidates": 1}
    candidates = (await client.get(f"/assistants/{a['id']}/eval/candidates")).json()
    assert len(candidates) == 1                                                       # paylaşılmayan görünmez
    c = candidates[0]
    assert "maaş" not in c["question"] and "ayse.yilmaz@ornek.com" not in c["question"]   # e-posta maskeli
    assert c["answer"] == "On dört gün [1]." and c["note"] == "Yanlış kişiyi söyledi"
    assert c["sources"][0]["filename"] == "izin.md"

    world.add_user(t, "u-uye2", role=Role.MEMBER)                                     # üye aday göremez
    await sign_in(client, idp, claims("u-uye2", "acme"))
    assert (await client.get(f"/assistants/{a['id']}/eval/candidates")).status_code == 403


async def test_candidate_becomes_eval_case_once(client, idp, world):
    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    cid = await _conversation(client, a["id"])
    await _feedback(client, cid, 1, rating=-1, reason="wrong", share=True)
    candidate = (await client.get(f"/assistants/{a['id']}/eval/candidates")).json()[0]
    body = {"question": "Yıllık izin kaç gün?", "expected": "Yirmi gün.", "must_include": ["20"]}
    r = await client.post(f"/assistants/{a['id']}/eval/candidates/{candidate['id']}/accept", json=body,
                          headers=CSRF)
    assert r.status_code == 200, r.text
    assert [(x["question"], x["tag"]) for x in r.json()] == [("Yıllık izin kaç gün?", "geri-bildirim")]
    again = await client.post(f"/assistants/{a['id']}/eval/candidates/{candidate['id']}/accept", json=body,
                              headers=CSRF)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "eval_candidate_closed")
    assert (await client.get(f"/assistants/{a['id']}/eval/candidates")).json() == []
    cid2 = await _conversation(client, a["id"])                                       # aynı soru sette var
    await _feedback(client, cid2, 1, rating=-1, reason="wrong", share=True)
    dup = (await client.get(f"/assistants/{a['id']}/eval/candidates")).json()[0]
    r = await client.post(f"/assistants/{a['id']}/eval/candidates/{dup['id']}/accept", json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "eval_case_duplicate")
    other = await _create(client, [col["id"]], name="Başka")                         # aday başka asistana ait değil
    r = await client.post(f"/assistants/{other['id']}/eval/candidates/{candidate['id']}/dismiss", headers=CSRF)
    assert r.status_code == 404


async def test_withdraw_and_conversation_delete_remove_shared_content(client, idp, world):
    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    first = await _conversation(client, a["id"])
    second = await _conversation(client, a["id"], "Mesai ücreti nasıl hesaplanır?")
    for cid in (first, second):
        await _feedback(client, cid, 1, rating=1, share=True)
    assert len((await client.get(f"/assistants/{a['id']}/eval/candidates")).json()) == 2
    assert (await client.delete(f"/conversations/{first}/messages/1/feedback", headers=CSRF)).status_code == 204
    assert (await client.delete(f"/conversations/{second}", headers=CSRF)).status_code == 204
    assert (await client.get(f"/assistants/{a['id']}/eval/candidates")).json() == []
    assert (await client.get(f"/assistants/{a['id']}/insights")).json()["satisfaction"]["up"] == 0


async def test_collection_chat_feedback_is_never_shared(client, idp, world):
    await _setup(client, idp, world)
    col = await _collection(client, "Genel", [])
    r = await client.post(f"/collections/{col['id']}/chat", json={"message": "Mesai?"}, headers=CSRF)
    cid = r.json()["conversation_id"]
    r = await _feedback(client, cid, 1, rating=-1, reason="other", share=True)
    assert r.status_code == 200 and r.json()["shared"] is False
