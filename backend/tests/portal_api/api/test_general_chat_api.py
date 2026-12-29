"""HTTP sözleşmesi: genel asistan ve Sohbet ekranı (ADR-037) — yerleşik asistan, konuşma geçmişiyle; yetenekleri
kurum anahtarlarıyla (GY); kurum kapatabilir / talimat ekler (owner/admin); geçmiş bütün hedefleri adlarıyla
listeler; geri bildirim paylaşılmaz."""
import pytest

from apps.shared.views.assistant_health import assistant_names, name_of
from hisar_core.identity import Role
from modules.studio.contract import GeneralAssistantSettings
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create
from .test_chat_api import _setup
from .test_documents_api import _collection


async def test_general_chat_saves_conversation_without_collections(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/chat", json={"message": "Bir e-posta taslağı yaz"}, headers=CSRF)
    assert r.status_code == 200, r.text
    cid = r.json()["conversation_id"]
    assert r.json()["message_seq"] == 1
    call = assistants.calls[-1]
    assert call["assistant"] == "assistant:general-assistant" and call["groups"] == ()     # koleksiyon göremez
    r = await client.post("/chat", json={"message": "Daha kısa", "conversation_id": cid}, headers=CSRF)
    assert r.json()["conversation_id"] == cid
    listed = (await client.get("/conversations", params={"kind": "general"})).json()
    assert [(c["id"], c["target_kind"], c["target_id"], c["target_name"]) for c in listed] == [
        (cid, "general", None, "Genel asistan")]
    # Genel konuşma asistan uçlarından sürdürülemez
    await sign_in(client, idp, claims("u-acme"))
    col = await _collection(client, "İK", [])
    a = await _create(client, [col["id"]])
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post(f"/assistants/{a['id']}/chat", json={"message": "x", "conversation_id": cid}, headers=CSRF)
    assert r.status_code == 404
    # Geri bildirim var, paylaşım yok
    r = await client.put(f"/conversations/{cid}/messages/1/feedback", json={"rating": -1, "reason": "wrong",
                                                                           "share": True}, headers=CSRF)
    assert r.status_code == 200 and r.json()["shared"] is False
    # Başkası göremez (kurum yöneticisi dahil)
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.get(f"/conversations/{cid}")).status_code == 404


async def test_history_lists_all_targets_with_names(client, idp, world, assistants):
    await _setup(client, idp, world)
    col = await _collection(client, "İK Yönetmelikleri", [])
    a = await _create(client, [col["id"]], name="İzin asistanı")
    await client.post("/chat", json={"message": "Merhaba"}, headers=CSRF)
    await client.post(f"/assistants/{a['id']}/chat", json={"message": "İzin?"}, headers=CSRF)
    await client.post(f"/collections/{col['id']}/chat", json={"message": "Mesai?"}, headers=CSRF)
    listed = (await client.get("/conversations")).json()
    assert sorted((c["target_kind"], c["target_name"]) for c in listed) == [
        ("assistant", "İzin asistanı"), ("collection", "İK Yönetmelikleri"), ("general", "Genel asistan")]


async def test_tenant_can_disable_and_instruct_general_assistant(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    assert (await client.get("/tenants/me")).json()["general_assistant"] is True
    assert (await client.get("/tenants/me/general-assistant")).json()["enabled"] is True     # varsayılan
    r = await client.put("/tenants/me/general-assistant", json={"enabled": False, "instructions": "Resmi yaz."},
                         headers=CSRF)
    assert r.status_code == 200 and r.json()["enabled"] is False and r.json()["instructions"] == "Resmi yaz."
    assert (await client.get("/tenants/me")).json()["general_assistant"] is False
    n = len(assistants.calls)
    r = await client.post("/chat", json={"message": "Merhaba"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "general_assistant_disabled")
    assert len(assistants.calls) == n                                                      # agent'a gitmedi
    assert any(e[1] == "general_assistant.changed" and "Resmi" not in str(e) for e in world.audit)

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/tenants/me/general-assistant")).status_code == 200            # üye görür
    r = await client.put("/tenants/me/general-assistant", json={"enabled": True}, headers=CSRF)
    assert r.status_code == 403                                                            # değiştiremez
    long = {"enabled": True, "instructions": "x" * 4001}
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.put("/tenants/me/general-assistant", json=long, headers=CSRF)).status_code == 422


async def test_default_instructions_are_shown_and_a_cleared_field_stays_empty(client, idp, world, assistants):
    """AHD2: kaydı olmayan kurum varsayılan metni alanda görür; silip kaydeden kurumda alan boş kalır."""
    await _setup(client, idp, world)
    shown = (await client.get("/tenants/me/general-assistant")).json()
    assert shown["instructions"] == GeneralAssistantSettings().instructions != "" and shown["changed_at"] is None
    r = await client.put("/tenants/me/general-assistant", json={"enabled": True, "instructions": ""}, headers=CSRF)
    assert r.status_code == 200 and r.json()["instructions"] == ""
    assert (await client.get("/tenants/me/general-assistant")).json()["instructions"] == ""


async def test_general_assistant_ratings_reach_health_report(client, idp, world, assistants):
    """ADR-038: genel asistanın 👍/👎'ı kurum raporunda general-assistant satırına sayılır (yalnızca sayı)."""
    t = await _setup(client, idp, world)
    cid = (await client.post("/chat", json={"message": "Merhaba"}, headers=CSRF)).json()["conversation_id"]
    await client.put(f"/conversations/{cid}/messages/1/feedback", json={"rating": 1}, headers=CSRF)
    world.run_stats = {t.id: {"per_assistant": [{"assistant_slug": "general-assistant", "runs": 1, "answered": 1,
                                                 "not_found": 0, "errors": 0, "avg_ms": 900, "p95_ms": 900}]}}
    (row,) = (await client.get("/usage/assistant-health")).json()["assistants"]
    assert (row["name"], row["liked"], row["disliked"]) == ("Genel asistan", 1, 0)


async def test_analytics_view_for_builtin_assistant(client, idp, world, assistants):
    """Analitik asistan görünümü (ADR-038 eki): yerleşik genel asistan slug'la; günlük 👍/👎 ve sağlık; değerlendirme
    yok; bilinmeyen slug 404; üye 403; sağlık raporunda ısı haritası satırları ve bekleyen aday sayısı."""
    from datetime import UTC, datetime

    from apps.shared.views.days import tenant_today
    from hisar_core.config import get_settings

    t = await _setup(client, idp, world)
    cid = (await client.post("/chat", json={"message": "Merhaba"}, headers=CSRF)).json()["conversation_id"]
    await client.put(f"/conversations/{cid}/messages/1/feedback", json={"rating": -1, "reason": "wrong"},
                     headers=CSRF)
    # Günler kurumun diliminde; sahte kurumun dilimi ayarsız → kurulum varsayılanı (sunucuyla aynı kaynak)
    today = tenant_today(get_settings().default_timezone, datetime.now(UTC))
    world.run_stats = {t.id: {
        "per_assistant": [{"assistant_slug": "general-assistant", "runs": 2, "answered": 1, "not_found": 0, "errors": 1,
                           "avg_ms": 900, "p95_ms": 1200}],
        "daily": [{"assistant_slug": "general-assistant", "day": today, "runs": 2, "errors": 1, "not_found": 0,
                   "p95_ms": 1200}]}}
    body = (await client.get("/usage/assistants/general-assistant")).json()
    assert (body["name"], body["builtin"], body["assistant_id"], body["evals"]) == ("Genel asistan", True, None, [])
    assert body["satisfaction"]["down"] == 1 and body["satisfaction_daily"] == [
        {"day": today.isoformat(), "up": 0, "down": 1}]
    assert body["health_daily"][0]["errors"] == 1
    report = (await client.get("/usage/assistant-health")).json()
    assert report["daily"][0]["slug"] == "general-assistant" and report["pending_candidates"] == 0
    assert (await client.get("/usage/assistants/yok")).status_code == 404
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage/assistants/general-assistant")).status_code == 403


async def test_tenant_agent_instructions_apply_to_all_assistants(client, idp, world, assistants):
    """Kurum talimatı (docs/19 §3.1): herkes okur, owner/admin değiştirir; denetim kaydı içeriksiz."""
    t = await _setup(client, idp, world)
    assert (await client.get("/tenants/me/agent-settings")).json()["instructions"] == ""         # varsayılan boş
    r = await client.put("/tenants/me/agent-settings", json={"instructions": "  Resmi dil, siz hitabı. "},
                         headers=CSRF)
    assert r.status_code == 200 and r.json()["instructions"] == "Resmi dil, siz hitabı."
    assert any(e[1] == "tenant.agent_instructions_changed" and "Resmi" not in str(e) for e in world.audit)
    assert (await client.put("/tenants/me/agent-settings", json={"instructions": "x" * 4001},
                             headers=CSRF)).status_code == 422
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/tenants/me/agent-settings")).status_code == 200
    assert (await client.put("/tenants/me/agent-settings", json={"instructions": "y"}, headers=CSRF)).status_code == 403


async def test_general_chat_switches_reach_the_call(client, idp, world, assistants):
    """GY: konuşma kimliği çalışma alanı; belge araması açıkken bağlı koleksiyonun grupları anahtara girer, kapalıyken
    boş; dosya ekleme kapalıyken ek 403 `general_attachments_disabled` (başkasının ek kimliği de aynı), modele gitmez."""
    t = await _setup(client, idp, world)
    col = await _collection(client, "İK", ["ik"])
    r = await client.put("/tenants/me/general-assistant/collections", json={"collection_ids": [col["id"]]},
                         headers=CSRF)
    assert r.status_code == 200, r.text
    cid = (await client.post("/chat", json={"message": "İzin?"}, headers=CSRF)).json()["conversation_id"]
    call = assistants.calls[-1]
    assert call["metadata"]["hisar_workspace"] == cid and "ik" in call["groups"]
    await client.put("/tenants/me/general-assistant", json={"enabled": True, "documents": False}, headers=CSRF)
    await client.post("/chat", json={"message": "İzin?", "conversation_id": cid}, headers=CSRF)
    assert assistants.calls[-1]["groups"] == ()

    mine = (await client.post("/chat/attachments", files={"file": ("a.md", b"# not\n")}, headers=CSRF)).json()
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    theirs = (await client.post("/chat/attachments", files={"file": ("b.md", b"# b\n")}, headers=CSRF)).json()
    await sign_in(client, idp, claims("u-acme"))
    await client.put("/tenants/me/general-assistant", json={"enabled": True, "file_upload": False}, headers=CSRF)
    n = len(assistants.calls)
    for att in (mine, theirs):
        for path in ("/chat", "/chat/stream"):
            r = await client.post(path, json={"message": "Eke bak", "attachment_ids": [att["id"]]}, headers=CSRF)
            assert (r.status_code, r.json()["error"]["code"]) == (403, "general_attachments_disabled")
    assert len(assistants.calls) == n                                                      # agent'a gitmedi


@pytest.mark.parametrize("given", ["Ada", None])
async def test_tenant_given_name_is_shown_everywhere_in_portal(client, idp, world, assistants, given):
    """IKK: kurumun genel asistana verdiği ad geçmişte ve raporlarda görünür; vermediyse "Genel asistan"."""
    from datetime import UTC, datetime

    t = await _setup(client, idp, world)
    await client.put("/tenants/me/general-assistant", json={"enabled": True, "name": given}, headers=CSRF)
    name, slug, now = given or "Genel asistan", "general-assistant", datetime.now(UTC)
    cid = (await client.post("/chat", json={"message": "Merhaba"}, headers=CSRF)).json()["conversation_id"]
    assert [c["target_name"] for c in (await client.get("/conversations")).json()] == [name]
    assert (await client.get(f"/conversations/{cid}")).json()["conversation"]["target_name"] == name
    world.run_stats = {t.id: {
        "per_assistant": [{"assistant_slug": slug, "runs": 1, "answered": 1, "not_found": 0, "errors": 0, "avg_ms": 9,
                           "p95_ms": 9}],
        "recent": [{"started_at": now, "assistant_slug": slug, "error_code": "x", "error_category": "internal",
                    "guard_rule": None, "request_id": "ab"}],
        "value": [{"assistant_slug": slug, "done": 1, "task_runs": 0, "people": 1}]}}
    health = (await client.get("/usage/assistant-health")).json()
    assert (health["assistants"][0]["name"], health["recent_errors"][0]["assistant_name"]) == (name, name)
    assert (await client.get(f"/usage/assistants/{slug}")).json()["name"] == name
    assert [a["name"] for a in (await client.get("/usage/value")).json()["assistants"]] == [name]


def test_assistant_names_prefer_the_tenants_own():
    """Koşu izi, kullanım deseni ve harcama raporu da bu eşlemeyi kullanır."""
    named = assistant_names([], GeneralAssistantSettings(name="Ada"))
    assert (name_of("general-assistant", named), name_of("document-assistant", named)) == ("Ada", "Doküman asistanı")
    assert name_of("general-assistant", assistant_names([], GeneralAssistantSettings())) == "Genel asistan"
