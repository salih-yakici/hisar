"""HTTP sözleşmesi: portal konuşma geçmişi (ADR-032) — yalnızca sahibi görür, geçmiş sunucudan gelir,
başarısız cevapta hiçbir şey yazılmaz, sınır dolunca yeni sohbet."""
import json
from uuid import uuid4

import pytest

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup
from .test_documents_api import _collection


async def _ask(client, path, message, conversation_id=None):
    body = {"message": message, **({"conversation_id": conversation_id} if conversation_id else {})}
    r = await client.post(path, json=body, headers=CSRF)
    assert r.status_code == 200, r.text
    return r.json()


async def test_conversation_is_stored_and_history_comes_from_server(client, idp, world, assistants):
    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    path = f"/assistants/{a['id']}/chat"
    first = await _ask(client, path, "Yıllık izin kaç gün?")
    cid = first["conversation_id"]
    assert cid and first["answer"] == "On dört gün [1]."
    await _ask(client, path, "Peki yarım gün izin olur mu?", cid)
    sent = assistants.calls[-1]["messages"]
    assert [(m.role, m.content) for m in sent] == [("user", "Yıllık izin kaç gün?"), ("assistant", "On dört gün [1]."),
                                                    ("user", "Peki yarım gün izin olur mu?")]
    listed = (await client.get("/conversations", params={"assistant_id": a["id"]})).json()
    assert [(c["id"], c["title"], c["message_count"]) for c in listed] == [(cid, "Yıllık izin kaç gün?", 4)]
    detail = (await client.get(f"/conversations/{cid}")).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["messages"][1]["sources"][0]["filename"] == "izin.md"
    # Koleksiyon sohbeti ayrı hedef; başka hedefin konuşma kimliği kullanılamaz
    r = await client.post(f"/collections/{col['id']}/chat", json={"message": "x", "conversation_id": cid},
                          headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert (await _ask(client, f"/collections/{col['id']}/chat", "Mesai?"))["conversation_id"] != cid


async def test_only_owner_sees_conversation_not_even_admin(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, "Genel", [])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    cid = (await _ask(client, f"/collections/{col['id']}/chat", "Özel sorum"))["conversation_id"]
    await sign_in(client, idp, claims("u-acme"))                     # aynı kurumun yöneticisi
    assert (await client.get(f"/conversations/{cid}")).status_code == 404
    assert (await client.get("/conversations", params={"collection_id": col["id"]})).json() == []
    assert (await client.delete(f"/conversations/{cid}", headers=CSRF)).status_code == 404
    r = await client.post(f"/collections/{col['id']}/chat", json={"message": "devam", "conversation_id": cid},
                          headers=CSRF)
    assert r.status_code == 404


async def test_steps_endpoint_returns_the_owners_steps_and_404_to_others(client, idp, world, assistants):
    """KAY: konuşma yanıtı sayı ve süreyi taşır, adımlar ayrı uçtan; kurum yöneticisi 404."""
    from modules.conversations.contract import ChatAnswer, ChatStep

    t = await _setup(client, idp, world)
    col = await _collection(client, "Genel", [])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assistants.next_answers = [ChatAnswer("Tamam.", (), (ChatStep("run_code", {"code": "1"}, True, output="1"),))]
    cid = (await _ask(client, f"/collections/{col['id']}/chat", "Hesapla"))["conversation_id"]
    question, answer = (await client.get(f"/conversations/{cid}")).json()["messages"]
    assert (question["step_count"], answer["step_count"]) == (None, 1) and "steps" not in answer
    r = await client.get(f"/conversations/{cid}/messages/1/steps")
    assert r.status_code == 200 and [(s["tool"], s["output"], s["steps"]) for s in r.json()] == [("run_code", "1", [])]
    assert (await client.get(f"/conversations/{cid}/messages/x/steps")).status_code == 422
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.get(f"/conversations/{cid}/messages/1/steps")).status_code == 404


async def test_failure_writes_nothing_and_full_conversation_is_rejected(client, idp, world, assistants):
    await _setup(client, idp, world)
    col = await _collection(client, "Genel", [])
    path = f"/collections/{col['id']}/chat"
    assistants.down = True
    r = await client.post(path, json={"message": "soru"}, headers=CSRF)
    assert r.status_code == 502 and world.conversations == {}
    assistants.down = False
    world.conversation_messages_max = 4
    cid = (await _ask(client, path, "bir"))["conversation_id"]
    await _ask(client, path, "iki", cid)
    r = await client.post(path, json={"message": "üç", "conversation_id": cid}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "conversation_full")


async def test_stream_saves_on_done_and_modes_are_exclusive(client, idp, world):
    await _setup(client, idp, world)
    col = await _collection(client, "Genel", [])
    r = await client.post(f"/collections/{col['id']}/chat/stream", json={"message": "Yıllık izin?"}, headers=CSRF)
    done = [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")][-1]
    assert done["type"] == "done" and done["conversation_id"] in {str(k) for k in world.conversations}
    for bad in ({"message": "x", "messages": [{"role": "user", "content": "x"}]}, {},
                {"messages": [{"role": "user", "content": "x"}], "conversation_id": done["conversation_id"]}):
        assert (await client.post(f"/collections/{col['id']}/chat", json=bad, headers=CSRF)).status_code == 422
    # durumsuz biçim (taslak deneme, eski istemci) saklanmaz
    before = len(world.conversations)
    r = await client.post(f"/collections/{col['id']}/chat", json={"messages": [{"role": "user", "content": "x"}]},
                          headers=CSRF)
    assert r.status_code == 200 and r.json()["conversation_id"] is None and len(world.conversations) == before


async def test_delete_one_and_all_with_audit_but_no_content(client, idp, world):
    t = await _setup(client, idp, world)
    col = await _collection(client, "Genel", [])
    path = f"/collections/{col['id']}/chat"
    a = (await _ask(client, path, "gizli soru bir"))["conversation_id"]
    await _ask(client, path, "gizli soru iki")
    assert (await client.delete(f"/conversations/{a}", headers=CSRF)).status_code == 204
    assert (await client.delete("/conversations", headers=CSRF)).json() == {"deleted": 1}
    assert world.conversations == {}
    audits = [d for tid, act, _, d in world.audit if tid == t.id and act == "conversation.deleted"]
    assert len(audits) == 2 and "gizli" not in str(audits)
    assert (await client.get("/conversations")).json() == []                # süzgeçsiz: bütün konuşmalar (ADR-037)
    assert (await client.get("/conversations", params={"kind": "general",
                                                        "assistant_id": str(uuid4())})).status_code == 422


async def test_write_approval_card_is_stored_and_decision_passed_to_agent(client, idp, world, assistants):
    """ADR-040: onay kartı konuşmada saklanır (yeniden açınca görünür); karar agent-service'e metadata ile gider,
    yalnızca kayıtlı konuşmada ve asistan sohbetinde kabul edilir."""
    from datetime import UTC, datetime, timedelta

    from modules.conversations.contract import ActionResult, ChatAnswer, ChatStep, PendingActionInfo

    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    path = f"/assistants/{a['id']}/chat"
    action_id = uuid4()
    card = PendingActionInfo(action_id, "Atlassian Cloud", "createJiraIssue", {"summary": "Hisar deneme"},
                             datetime.now(UTC) + timedelta(minutes=15), via=("jira-yazici",))   # ADR-054
    assistants.next_answers = [
        ChatAnswer("Onayını bekliyorum.", (), (ChatStep("mcp:Atlassian Cloud/createJiraIssue", {}, True, None, True),),
                   pending_action=card),
        ChatAnswer("SCRUM-12 oluşturuldu.", (), (ChatStep("mcp:Atlassian Cloud/createJiraIssue", {}, True),),
                   action=ActionResult(action_id, "approved"))]
    first = await _ask(client, path, "SCRUM'a kayıt aç")
    assert first["pending_action"]["tool"] == "createJiraIssue" and first["steps"][0]["pending"] is True
    assert first["pending_action"]["via"] == ["jira-yazici"]
    cid = first["conversation_id"]

    r = await client.post(path, json={"message": "Onaylıyorum", "action": {"id": str(action_id), "decision": "approve"}},
                          headers=CSRF)
    assert r.status_code == 422                                                  # kayıtlı konuşma şart
    r = await client.post(path, json={"message": "Onaylıyorum", "conversation_id": cid,
                                      "action": {"id": str(action_id), "decision": "approve"}}, headers=CSRF)
    assert r.status_code == 200 and r.json()["action"] == {"id": str(action_id), "status": "approved"}
    assert assistants.calls[-1]["metadata"]["hisar_action"] == {"id": str(action_id), "decision": "approve"}

    detail = (await client.get(f"/conversations/{cid}")).json()
    replies = [m for m in detail["messages"] if m["role"] == "assistant"]
    assert replies[0]["pending_action"]["arguments"] == {"summary": "Hisar deneme"}
    assert replies[0]["pending_action"]["via"] == ["jira-yazici"]                 # saklanan kartta da zincir
    assert replies[1]["action"]["status"] == "approved" and replies[1]["pending_action"] is None


@pytest.mark.parametrize("warned", [True, False])
async def test_unknown_outcome_warning_reaches_the_chat_and_the_reopened_conversation(client, idp, world, assistants,
                                                                                      warned):
    """CY2 Y3 / A5: uyarı yanıtta, akışta ve yeniden açılan konuşmada durur; uyarı yoksa alan hiç yoktur."""
    from datetime import UTC, datetime, timedelta

    from modules.conversations.contract import ChatAnswer, PendingActionInfo

    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    answer = ChatAnswer("Onayını bekliyorum.", (), (), pending_action=PendingActionInfo(
        uuid4(), "Jira", "createJiraIssue", {}, datetime.now(UTC) + timedelta(minutes=15),
        outcome_unknown_before=warned))
    assistants.next_answers = [answer, answer]
    path, expected = f"/assistants/{a['id']}/chat", True if warned else "yok"
    first = await _ask(client, path, "Kayıt aç")
    assert first["pending_action"].get("outcome_unknown_before", "yok") == expected
    r = await client.post(f"{path}/stream", json={"message": "Kayıt aç"}, headers=CSRF)
    cards = [e["pending_action"] for line in r.text.splitlines() if line.startswith("data: {")
             if (e := json.loads(line[6:])).get("pending_action")]
    assert [c.get("outcome_unknown_before", "yok") for c in cards] == [expected]
    detail = (await client.get(f"/conversations/{first['conversation_id']}")).json()
    assert detail["messages"][1]["pending_action"].get("outcome_unknown_before", "yok") == expected


async def test_assistant_conversation_id_is_the_sandbox_workspace(client, idp, world, assistants):
    """ADR-053: asistan konuşmasının kimliği agent-service'e çalışma alanı anahtarı olarak gider; yeni konuşmada kimlik
    önceden seçilir ve konuşma o kimlikle kaydedilir."""
    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    path = f"/assistants/{a['id']}/chat"
    first = await _ask(client, path, "Rapor üret")
    assert assistants.calls[-1]["metadata"]["hisar_workspace"] == first["conversation_id"]
    await _ask(client, path, "Devam et", first["conversation_id"])
    assert assistants.calls[-1]["metadata"]["hisar_workspace"] == first["conversation_id"]


async def test_conversation_summary_is_sent_stored_and_replaces_covered_history(client, idp, world, assistants):
    """AM2: konuşma saklı özetiyle (yoksa "") agent-service'e gider; harness özeti yenileyince kapsadığı son iletinin
    sırasıyla saklanır, sonraki turda o iletiler gitmez, özet gider."""
    from modules.conversations.contract import ChatAnswer
    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    path = f"/assistants/{a['id']}/chat"
    first = await _ask(client, path, "Ankara'da 120 uzak çalışan var.")
    cid = first["conversation_id"]
    assert assistants.calls[-1]["metadata"]["hisar_summary"] == {"text": ""}          # kip açık, özet yok
    # İkinci turda harness gelen 2 iletiyi (ilk soru + cevap) özetledi
    assistants.next_answers = [ChatAnswer("Tamam.", (), (), summary="Ankara: 120 uzak çalışan.", summary_covered=2)]
    await _ask(client, path, "Peki İzmir?", cid)
    await _ask(client, path, "Ankara'da kapatabilir miyiz?", cid)
    last = assistants.calls[-1]
    assert last["metadata"]["hisar_summary"] == {"text": "Ankara: 120 uzak çalışan."}
    assert [m.content for m in last["messages"]] == ["Peki İzmir?", "Tamam.", "Ankara'da kapatabilir miyiz?"]
    detail = (await client.get(f"/conversations/{cid}")).json()
    assert len(detail["messages"]) == 6 and "summary" not in json.dumps(detail)        # kullanıcı geçmişi tam


async def test_collection_conversation_is_in_summary_mode_too(client, idp, world, assistants):
    """Koleksiyon sohbeti de kayıtlı konuşma: özet kipinde (önizleme ve değerlendirme değil)."""
    await _setup(client, idp, world)
    col = await _collection(client, "İK", [])
    await _ask(client, f"/collections/{col['id']}/chat", "Yıllık izin kaç gün?")
    assert assistants.calls[-1]["metadata"].get("hisar_summary") == {"text": ""}
