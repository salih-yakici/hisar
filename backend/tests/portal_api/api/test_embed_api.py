"""HTTP sözleşmesi: gömme (docs/03 › Gömme, ADR-020) — ayar, oturum, iframe, sohbet."""
import asyncio
import hashlib
import json
import shutil

import pytest

from apps.portal_api.api.conversations import chat_io
from hisar_core.errors import AppError
from hisar_core.gateway_errors import block_error
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.conversations.contract import (
    ChatAnswer,
    ChatDelta,
    ChatProgress,
    ChatQueued,
    ChatStatus,
    ChatStep,
)
from scripts.openapi import schema
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup

ORIGIN = "https://ik.firma.com"


async def _ready(client, idp, world, gateway, slug="acme", origins=(ORIGIN,)):
    """Kiracı + asistan (gömme açık) + müşteri API anahtarı."""
    t = await _setup(client, idp, world, slug)
    a = await _create(client, [], name="İK Asistanı")
    r = await client.put(f"/assistants/{a['id']}/embed", json={"enabled": True, "allowed_origins": list(origins)},
                         headers=CSRF)
    assert r.status_code == 200, r.text
    key = (await client.post("/api-keys", json={"name": "ik-uygulamasi"}, headers=CSRF)).json()["key"]
    return t, a, key


async def _session(client, key, assistant, **body):
    return await client.post("/v1/embed/sessions", json={"assistant": assistant, **body},
                             headers={"Authorization": f"Bearer {key}"})


async def test_settings_default_validate_and_normalize(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    url = f"/assistants/{a['id']}/embed"
    body = (await client.get(url)).json()
    assert body["enabled"] is False and body["allowed_origins"] == []
    assert body["widget_url"].endswith("/embed/v1/widget.js") and body["sessions_url"].endswith("/v1/embed/sessions")
    for bad in (["http://ik.firma.com"], ["https://ik.firma.com/yol"], ["javascript:alert(1)"],
                ["https://user@ik.firma.com"], [f"https://a{i}.firma.com" for i in range(11)]):
        r = await client.put(url, json={"enabled": True, "allowed_origins": bad}, headers=CSRF)
        assert r.json()["error"]["code"] == "validation_error", bad
    r = await client.put(url, json={"enabled": True, "allowed_origins": []}, headers=CSRF)
    assert r.json()["error"]["code"] == "validation_error"                          # açık ama adres yok
    r = await client.put(url, json={"enabled": True, "allowed_origins": [
        "HTTPS://IK.Firma.com/", "https://*.erp.firma.com", "http://localhost:3000", "https://ik.firma.com"]},
        headers=CSRF)
    assert r.status_code == 200
    assert r.json()["allowed_origins"] == ["https://ik.firma.com", "https://*.erp.firma.com", "http://localhost:3000"]
    assert any(act == "assistant.embed_updated" for tid, act, _, _ in world.audit if tid == t.id)


async def test_settings_admin_only_and_tenant_scoped(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/assistants/{a['id']}/embed")).status_code == 403
    await _setup(client, idp, world, "rakip")
    r = await client.put(f"/assistants/{a['id']}/embed", json={"enabled": False}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found")


async def test_backend_opens_session_with_api_key(client, idp, world, gateway, embed_sessions):
    t, a, key = await _ready(client, idp, world, gateway)
    r = await _session(client, key, f"assistant:{a['slug']}")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["token"].startswith("hes_") and body["assistant"] == f"assistant:{a['slug']}"
    assert body["frame_url"].endswith(f"/embed/v1/frame?t={body['token']}")
    (session, ttl), = embed_sessions.sessions.values()
    assert ttl == 900 and session.tenant_id == t.id and session.origins == (ORIGIN,) and not session.restricted
    assert body["token"] not in embed_sessions.sessions                             # yalnızca özet saklanır


async def test_session_rejections(client, idp, world, gateway):
    t, a, key = await _ready(client, idp, world, gateway)
    cases = [
        ({}, a["slug"], {}, (401, "invalid_api_key")),                                       # anahtar yok
        ({"Authorization": "Bearer sk-uydurma"}, a["slug"], {}, (401, "invalid_api_key")),
        ({"Authorization": f"Bearer {key}"}, "yok-boyle", {}, (404, "assistant_not_found")),
        ({"Authorization": f"Bearer {key}"}, a["slug"], {"ttl_s": 1800}, (422, "validation_error")),
        ({"Authorization": f"Bearer {key}"}, a["slug"], {"user_groups": ["İK Ekibi"]}, (422, "validation_error")),
    ]
    for headers, assistant, extra, expected in cases:
        r = await client.post("/v1/embed/sessions", json={"assistant": assistant, **extra}, headers=headers)
        assert (r.status_code, r.json()["error"]["code"]) == expected, (headers, assistant, extra)
    # Portalın kendi kısa ömürlü sohbet anahtarı oturum açamaz
    _, chat_secret = await gateway.create_chat_key("team-acme", t.id, "acme", (), 3600)
    r = await _session(client, chat_secret, a["slug"])
    assert r.json()["error"]["code"] == "invalid_api_key"
    # Gömme kapatılınca oturum açılmaz
    await client.put(f"/assistants/{a['id']}/embed", json={"enabled": False, "allowed_origins": [ORIGIN]},
                     headers=CSRF)
    r = await _session(client, key, a["slug"])
    assert (r.status_code, r.json()["error"]["code"]) == (403, "embed_disabled")


async def test_key_of_other_tenant_cannot_reach_this_assistant(client, idp, world, gateway, embed_sessions):
    acme, a, _ = await _ready(client, idp, world, gateway)
    rival, _, rival_key = await _ready(client, idp, world, gateway, slug="rakip")
    # Kısa ad aynı olsa bile anahtarın kiracısında aranır: rakibin kendi asistanı bulunur, acme'ninki değil
    r = await _session(client, rival_key, a["slug"])
    assert r.status_code == 201
    (session, _), = embed_sessions.sessions.values()
    assert session.tenant_id == rival.id and str(session.assistant_id) != a["id"]


async def test_frame_sets_frame_ancestors_and_never_caches(client, idp, world, gateway):
    _, a, key = await _ready(client, idp, world, gateway, origins=(ORIGIN, "https://*.erp.firma.com"))
    token = (await _session(client, key, a["slug"])).json()["token"]
    r = await client.get("/embed/v1/frame", params={"t": token, "theme": "dark"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    csp = r.headers["content-security-policy"]
    assert "frame-ancestors https://ik.firma.com https://*.erp.firma.com" in csp and "script-src 'self'" in csp
    assert r.headers["cache-control"] == "no-store" and r.headers["referrer-policy"] == "no-referrer"
    assert "İK Asistanı" in r.text and 'data-theme="dark"' in r.text and token not in r.text
    bad = await client.get("/embed/v1/frame", params={"t": "hes_" + "x" * 40, "theme": "<script>"})
    assert "frame-ancestors *" in bad.headers["content-security-policy"] and "İK Asistanı" not in bad.text
    assert 'data-theme="auto"' in bad.text


async def test_widget_chat_uses_embed_key_for_this_assistant_only(client, idp, world, gateway, assistants):
    t, a, key = await _ready(client, idp, world, gateway)
    token = (await _session(client, key, a["slug"])).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}                                    # CSRF başlığı yok: çerezsiz uç
    info = (await client.get("/embed/v1/session", headers=auth)).json()
    assert info["assistant_name"] == "İK Asistanı" and info["allowed_origins"] == [ORIGIN]
    r = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "İzin?"}]}, headers=auth)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"] == "On dört gün [1]." and "document_id" not in body["sources"][0]
    call = assistants.calls[-1]
    assert call["assistant"] == f"assistant:{a['slug']}" and gateway.embed_meta[call["key"]] == (a["slug"], False)
    assert gateway.keys[gateway.chat_secrets[call["key"]][0]].team_id == "team-acme"   # harcama kiracıya
    # İkinci oturum aynı kısa ömürlü anahtarı kullanır (her sayfa açılışında LiteLLM anahtarı üretilmez)
    token2 = (await _session(client, key, a["slug"])).json()["token"]
    await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "x"}]},
                      headers={"Authorization": f"Bearer {token2}"})
    assert assistants.calls[-1]["key"] == call["key"]
    # Gömme anahtarları müşterinin anahtar listesinde görünmez
    assert [k["name"] for k in (await client.get("/api-keys")).json()] == ["ik-uygulamasi"]


async def test_groups_narrow_access(client, idp, world, gateway, assistants):
    _, a, key = await _ready(client, idp, world, gateway)
    token = (await _session(client, key, a["slug"], user_groups=["ik", "Yonetim"])).json()["token"]
    await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "x"}]},
                      headers={"Authorization": f"Bearer {token}"})
    call = assistants.calls[-1]
    assert call["groups"] == ("ik", "yonetim") and gateway.embed_meta[call["key"]] == (a["slug"], True)


async def test_chat_rejects_bad_token_disabled_and_rate(client, idp, world, gateway, limiter):
    _, a, key = await _ready(client, idp, world, gateway)
    msg = {"messages": [{"role": "user", "content": "x"}]}
    for headers in ({}, {"Authorization": "Bearer hes_yok" + "x" * 40}, {"Authorization": "Bearer sk-anahtar"}):
        r = await client.post("/embed/v1/chat", json=msg, headers=headers)
        assert (r.status_code, r.json()["error"]["code"]) == (401, "embed_session_invalid")
    token = (await _session(client, key, a["slug"])).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    limiter.counts[f"embed:{hashlib.sha256(token.encode()).hexdigest()}"] = 20
    r = await client.post("/embed/v1/chat", json=msg, headers=auth)
    assert (r.status_code, r.json()["error"]["code"]) == (429, "rate_limited")
    limiter.counts.clear()
    await client.put(f"/assistants/{a['id']}/embed", json={"enabled": False, "allowed_origins": [ORIGIN]},
                     headers=CSRF)
    r = await client.post("/embed/v1/chat", json=msg, headers=auth)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "embed_disabled")    # açık oturum da durur


async def test_widget_script_is_served_cross_origin(client):
    r = await client.get("/embed/v1/widget.js")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/javascript")
    assert r.headers["cross-origin-resource-policy"] == "cross-origin" and "Hisar" in r.text
    assert (await client.get("/embed/v1/../main.py")).status_code == 404
    assert (await client.get("/embed/v1/frame.html")).status_code == 404            # şablon doğrudan sunulmaz


async def test_frame_script_has_approved_block_texts_by_side(client):
    """KSD2 K2: pencere engel metni tarafa göre (mesaj / cevap / bilinmiyor), TR ve EN onaylı metinler aynen; eski
    "kişisel veri" metni yok. Taraf yalnızca `details` içindeki {field: "side"} satırından okunur."""
    r = await client.get("/embed/v1/frame.js")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/javascript")
    for text in (
        "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Mesajını düzenleyip yeniden gönderebilirsin. "
        "Bu kuralları asistanı sunan kurum belirler.",
        "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Sorunu farklı biçimde sormayı deneyebilirsin. "
        "Bu kuralları asistanı sunan kurum belirler.",
        "İleti güvenlik kurallarına takıldı. İçeriği değiştirip yeniden deneyebilirsin. Bu kuralları asistanı sunan "
        "kurum belirler.",
        "Your message was blocked by security rules and wasn't sent to the assistant. Edit your message and send it "
        "again. The organization providing this assistant sets these rules.",
        "The assistant's answer was blocked by security rules and wasn't shown. Try rephrasing your question. The "
        "organization providing this assistant sets these rules.",
        "The message was blocked by security rules. Change the content and try again. The organization providing "
        "this assistant sets these rules.",
    ):
        assert text in r.text, text
    assert "kişisel veri içeriyor olabilir" not in r.text and "it may contain personal data" not in r.text
    assert 'd.field === "side"' in r.text and r.text.count("throw failure(") == 3      # api, stream HTTP, akış olayı
    # KSD2 K4: saat aracının canlı adım metni (onaylı, TR / EN)
    assert 'current_time: "Saate bakıyor…"' in r.text and 'current_time: "Checking the time…"' in r.text


async def test_widget_stream_sends_deltas_and_embed_safe_done(client, idp, world, gateway, assistants, limiter):
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    msg = {"messages": [{"role": "user", "content": "İzin?"}]}
    r = await client.post("/embed/v1/chat/stream", json=msg, headers=auth)              # CSRF yok: çerezsiz uç
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["x-content-type-options"] == "nosniff"
    events = [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")]
    assert events[-1]["type"] == "done" and [e for e in events if e["type"] == "delta"]
    assert "".join(e["text"] for e in events if e["type"] == "delta").strip() == "On dört gün [1]."
    done = events[-1]
    assert done["answer"] == "On dört gün [1]." and "document_id" not in done["sources"][0]
    assert set(done) == {"type", "answer", "sources"}                                  # iç ayrıntı (adım, kullanım) yok
    assert all(set(e) == {"type", "tool", "ok"} for e in events if e["type"] == "step")
    assert assistants.calls[-1]["assistant"] == f"assistant:{a['slug']}"
    # Sınırlar akıştan önce: normal HTTP hatası
    await client.put(f"/assistants/{a['id']}/embed", json={"enabled": False, "allowed_origins": [ORIGIN]},
                     headers=CSRF)
    r = await client.post("/embed/v1/chat/stream", json=msg, headers=auth)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "embed_disabled")


async def test_widget_stream_passes_the_turn_without_its_reason(client, idp, world, gateway, assistants, monkeypatch):
    """Dış sözleşme (CAK): sıra olayı yalnız `{type, position}`; 0 (sıra geldi) pencereye iletilir, `reason` çıkmaz."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}

    async def queued(*_args, **_kwargs):
        yield ChatQueued(2, "code")
        yield ChatQueued(0, "code")
        yield ChatAnswer("Tamam.", (), ())

    monkeypatch.setattr(assistants, "stream", queued)
    r = await client.post("/embed/v1/chat/stream", json={"messages": [{"role": "user", "content": "x"}]}, headers=auth)
    events = [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")]
    assert events[:2] == [{"type": "queued", "position": 2}, {"type": "queued", "position": 0}]
    assert events[2]["type"] == "done"


async def test_widget_stream_respects_assistant_switch(client, idp, world, gateway, assistants):
    _, a, key = await _ready(client, idp, world, gateway)
    r = await client.put(f"/assistants/{a['id']}", headers=CSRF, json={
        "name": a["name"], "definition": {**a["definition"], "stream": False}, "collection_ids": []})
    assert r.status_code == 200
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    r = await client.post("/embed/v1/chat/stream", json={"messages": [{"role": "user", "content": "x"}]}, headers=auth)
    events = [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")]
    assert [e["type"] for e in events] == ["delta", "done"] and assistants.streams == 1      # iç akış (CAK)
    assert events[0]["text"] == events[1]["answer"]


@pytest.mark.parametrize("started", [False, True], ids=["ilk olaydan once", "akista"])
async def test_widget_comments_only_after_the_first_event(client, idp, world, gateway, assistants, monkeypatch, started):
    """Dış sözleşme: ilk olaydan önceki hata geç gelse de HTTP yanıtıdır. Akış başladıktan sonraki sessizlikte yorum
    satırı gider (CAK), hata `error` olayıdır (iç mesaj çıkmaz)."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}

    async def fails(*_args, **_kwargs):
        if started:
            yield ChatQueued(1)
        await asyncio.sleep(0.2)
        raise AppError("model_timeout", 504, "iç mesaj")

    monkeypatch.setattr(chat_io, "SILENCE_S", 0.05)
    monkeypatch.setattr(assistants, "stream", fails)
    r = await client.post("/embed/v1/chat/stream", json={"messages": [{"role": "user", "content": "x"}]}, headers=auth)
    if not started:
        assert (r.status_code, r.json()["error"]["code"]) == (504, "model_timeout")
        return
    first, *comments, last = r.text.removesuffix("\n\n").split("\n\n")
    assert r.status_code == 200 and json.loads(first[6:]) == {"type": "queued", "position": 1}
    assert comments and set(comments) == {": bekliyor"}
    assert json.loads(last[6:]) == {"type": "error", "code": "model_timeout"}


async def test_widget_switched_off_stream_shows_only_the_turn(client, idp, world, gateway, assistants, monkeypatch):
    """CAK: akışı kapalı asistanda pencereye yalnız sıra ve bitmiş cevap gider; ara metin, adım ve durum çıkmaz."""
    _, a, key = await _ready(client, idp, world, gateway)
    await client.put(f"/assistants/{a['id']}", headers=CSRF, json={
        "name": a["name"], "definition": {**a["definition"], "stream": False}, "collection_ids": []})
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}

    async def run(*_args, **_kwargs):
        yield ChatStatus("Belgelerde arıyor")
        yield ChatDelta("ham-metin")
        yield ChatQueued(1, "code")
        yield ChatProgress(ChatStep("run_code", {}, True))
        yield ChatAnswer("Tamam.", (), ())

    monkeypatch.setattr(assistants, "stream", run)
    r = await client.post("/embed/v1/chat/stream", json={"messages": [{"role": "user", "content": "x"}]}, headers=auth)
    events = [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")]
    assert events[:2] == [{"type": "queued", "position": 1}, {"type": "delta", "text": "Tamam."}]
    assert [e["type"] for e in events[2:]] == ["done"] and "ham-metin" not in r.text


async def test_widget_stream_error_frame_carries_only_side(client, idp, world, gateway, assistants, monkeypatch):
    """Dış sözleşme (KSD2 K2, docs/03 › Gömme): akış ortası hata çerçevesi `code` ve yalnızca `side` ayrıntısını
    taşır; kural adı (`rule`) ve iç mesaj ziyaretçiye çıkmaz. Ayrıntısız hatada `details` hiç yazılmaz."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    msg = {"messages": [{"role": "user", "content": "x"}]}
    raised: list[AppError] = []

    async def blocked(*_args, **_kwargs):
        yield ChatProgress(ChatStep("search_documents", {"query": "x"}, True))   # ön arama adımı engelden önce
        raise raised[-1]

    monkeypatch.setattr(assistants, "stream", blocked)

    async def frame(exc: AppError) -> dict:
        raised.append(exc)
        r = await client.post("/embed/v1/chat/stream", json=msg, headers=auth)
        assert r.status_code == 200
        events = [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")]
        assert events[0]["type"] == "step"
        return events[-1]

    assert await frame(block_error("TCKN", "input")) == {
        "type": "error", "code": "content_blocked", "details": [{"field": "side", "issue": "input"}]}
    assert await frame(block_error("", "output")) == {
        "type": "error", "code": "content_blocked", "details": [{"field": "side", "issue": "output"}]}
    assert await frame(block_error("TCKN")) == {"type": "error", "code": "content_blocked"}      # taraf bilinmiyor
    assert await frame(AppError("assistant_unavailable", 502, "kesildi")) == {
        "type": "error", "code": "assistant_unavailable"}                                        # bugünkü çerçeve


REFUSAL = "Bu konuda yardımcı olamıyorum. Sorularınız için BT destek hattını arayabilirsiniz."
TENANT = {"field": "message", "issue": "tenant"}


async def test_widget_error_carries_tenant_refusal_only_when_marked(client, idp, world, gateway, assistants,
                                                                    monkeypatch):
    """Dış sözleşme (KYR C, docs/03 › Gömme): kurumun ret metni işaretliyse (`{field: "message", issue: "tenant"}`)
    akış ortası çerçeve `message` ve işareti taşır; akışsız ve akış öncesi hata gövdesi de aynı ileti ve işareti.
    İşaretsiz engelde çerçeve KSD2 biçiminde kalır (iç mesaj yok); işaret yalnızca `content_blocked`'da geçerli."""
    _, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    msg = {"messages": [{"role": "user", "content": "x"}]}
    raised: list[AppError] = []

    async def mid_stream(*_args, **_kwargs):
        yield ChatProgress(ChatStep("search_documents", {"query": "x"}, True))
        raise raised[-1]

    async def at_once(*_args, **_kwargs):
        raise raised[-1]

    async def first_event(*_args, **_kwargs):          # ilk olaydan önce: akış açılmadan HTTP hatası
        raise raised[-1]
        yield

    async def frame(exc: AppError) -> dict:
        raised.append(exc)
        monkeypatch.setattr(assistants, "stream", mid_stream)
        r = await client.post("/embed/v1/chat/stream", json=msg, headers=auth)
        assert r.status_code == 200
        return [json.loads(b[6:]) for b in r.text.split("\n\n") if b.startswith("data: ")][-1]

    # Akış ortası: işaretli → message + side + işaret; kural adı (`rule`) yine yok
    assert await frame(block_error("GUARD_TOPIC", "input", REFUSAL)) == {
        "type": "error", "code": "content_blocked", "message": REFUSAL,
        "details": [{"field": "side", "issue": "input"}, TENANT]}
    assert await frame(block_error("TCKN", "output", REFUSAL)) == {
        "type": "error", "code": "content_blocked", "message": REFUSAL,
        "details": [{"field": "side", "issue": "output"}, TENANT]}
    assert await frame(block_error("TCKN", None, REFUSAL)) == {
        "type": "error", "code": "content_blocked", "message": REFUSAL, "details": [TENANT]}
    # İşaretsiz: KSD2 biçimi, `message` yok
    assert await frame(block_error("GUARD_TOPIC", "input")) == {
        "type": "error", "code": "content_blocked", "details": [{"field": "side", "issue": "input"}]}
    # İşaret başka kodda geçersiz: iç servisin iletisi ziyaretçiye çıkmaz
    assert await frame(AppError("assistant_unavailable", 502, "iç ayrıntı", [TENANT])) == {
        "type": "error", "code": "assistant_unavailable"}

    # Akışsız ve akış öncesi: normal HTTP hata gövdesi; işaretliyse ileti kurumun metni
    raised.append(block_error("GUARD_TOPIC", "input", REFUSAL))
    monkeypatch.setattr(assistants, "ask", at_once)
    monkeypatch.setattr(assistants, "stream", first_event)
    for path in ("/embed/v1/chat", "/embed/v1/chat/stream"):
        r = await client.post(path, json=msg, headers=auth)
        err = r.json()["error"]
        assert (r.status_code, err["code"], err["message"]) == (400, "content_blocked", REFUSAL), path
        assert err["details"][-2:] == [{"field": "side", "issue": "input"}, TENANT]
    raised.append(block_error("GUARD_TOPIC", "input"))
    for path in ("/embed/v1/chat", "/embed/v1/chat/stream"):
        err = (await client.post(path, json=msg, headers=auth)).json()["error"]
        assert err["code"] == "content_blocked" and TENANT not in err["details"] and err["message"] != REFUSAL, path


async def test_frame_script_shows_tenant_refusal_only_when_marked(client):
    """KYR C (gömülü pencere kurum metni = `{{message}}` aynen): `frame.js` kurumun metnini yalnızca
    {field: "message", issue: "tenant"} işaretinden okur ve engel kutusunda ek cümlesiz gösterir; işaret yoksa KSD2'nin
    taraflı metinleri. Metin `textContent` ile yazılır (HTML değil)."""
    js = (await client.get("/embed/v1/frame.js")).text
    assert 'd.field === "message" && d.issue === "tenant"' in js
    assert 'e.tenant = tenant && typeof err.message === "string" && err.message.trim() ? err.message : null' in js
    assert '(e.tenant || (e.side && MESSAGES["content_blocked_" + e.side]))' in js
    assert 'e.code === "content_blocked" &&' in js and "innerHTML" not in js


async def test_frame_hides_chart_block_also_mid_stream(client):
    """SM (security koşul 10): pencere `hisar-chart` bloğunu çizmez, gizler; akışın her önekinde ne blok içeriği ne yarım
    açılış çiti görünür, öteki metin ve başka çitli bloklar aynen kalır. Canlı metin de son cevap da `shown`'dan geçer."""
    js = (await client.get("/embed/v1/frame.js")).text
    assert "live.textContent = shown(raw)" in js and "var text = shown(data.answer)" in js
    shown = js[js.index("  var CHART = "):js.index("  function answer(")]
    full = ('Satışlar:\n\n```hisar-chart\n{"version": 1, "series": [1, 2]}\n```\n\nToplam [1] arttı.\n'
            '```hisar-summary\n{"cards": []}\n```')
    script = shown + "process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(shown)))"
    texts = [full[:n] for n in range(len(full) + 1)]
    node = shutil.which("node")
    assert node, "node gerekli (pyright kapısıyla aynı araç)"
    proc = await asyncio.create_subprocess_exec(node, "-e", script, json.dumps(texts), stdout=asyncio.subprocess.PIPE)
    stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    assert proc.returncode == 0
    out = json.loads(stdout)
    for prefix, seen in zip(texts, out, strict=True):
        assert "hisar-chart" not in seen and "version" not in seen, prefix
        assert not (seen.endswith("`") and "hisar-summary" not in seen), prefix
    assert out[-1] == 'Satışlar:\n\nToplam [1] arttı.\n```hisar-summary\n{"cards": []}\n```'


async def test_embed_paths_enforce_body_limit_in_app(client):
    """Gömme yolları traefik'te tamponsuz (ADR-022): gövde sınırı uygulamada."""
    for path in ("/embed/v1/chat/stream", "/embed/v1/chat", "/v1/embed/sessions"):
        r = await client.post(path, content=b"x" * 10, headers={"content-length": "20000000",
                                                                "content-type": "application/json"})
        assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large", path


async def test_frame_language(client, idp, world, gateway):
    _, a, key = await _ready(client, idp, world, gateway)
    token = (await _session(client, key, a["slug"])).json()["token"]
    en = (await client.get("/embed/v1/frame", params={"t": token, "lang": "en"})).text
    assert '<html lang="en"' in en and "Type your question" in en and "Sorunu yaz" not in en
    tr = (await client.get("/embed/v1/frame", params={"t": token, "lang": "<x>"})).text
    assert '<html lang="tr"' in tr and "Sorunu yaz" in tr                         # bilinmeyen dil → Türkçe
    assert "{{" not in en and "{{" not in tr                                       # yer tutucu kalmaz


async def test_suspended_tenant_cannot_open_session_or_chat(client, idp, world, gateway):
    """Güvenlik incelemesi 2026-10: askıya alınan kurumun açık oturumu ve yeni oturum isteği durur (anahtar
    LiteLLM'de engellenene ya da önbellekteki gömme anahtarı düşene kadar beklenmez)."""
    from dataclasses import replace

    from modules.platform.contract import TenantStatus

    t, a, key = await _ready(client, idp, world, gateway)
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    msg = {"messages": [{"role": "user", "content": "x"}]}
    world.tenants[t.id] = replace(world.tenants[t.id], status=TenantStatus.SUSPENDED)
    for path in ("/embed/v1/chat", "/embed/v1/chat/stream"):
        r = await client.post(path, json=msg, headers=auth)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "tenant_not_active"), path
    r = await _session(client, key, a["slug"])
    assert (r.status_code, r.json()["error"]["code"]) == (403, "tenant_not_active")
    world.tenants[t.id] = replace(world.tenants[t.id], status=TenantStatus.ACTIVE)
    assert (await client.post("/embed/v1/chat", json=msg, headers=auth)).status_code == 200


async def test_portal_preview_frames_only_in_portal_even_when_disabled(client, idp, world, gateway, assistants):
    """Portal önizlemesi: gömme kapalıyken de açılır; pencere yalnızca portalın adresinde çerçevelenir; sohbet
    çalışır; yalnızca owner/admin."""
    from urllib.parse import parse_qs, urlsplit

    from apps.portal_api.config import get_portal_settings
    from hisar_core.identity import Role

    t = await _setup(client, idp, world)
    a = await _create(client, [], name="İK Asistanı")                           # gömme hiç açılmadı
    r = await client.post(f"/assistants/{a['id']}/embed/preview", headers=CSRF)
    assert r.status_code == 201, r.text
    token = parse_qs(urlsplit(r.json()["frame_url"]).query)["t"][0]
    portal = urlsplit(get_portal_settings().portal_url)
    frame = await client.get("/embed/v1/frame", params={"t": token})
    assert f"frame-ancestors {portal.scheme}://{portal.netloc}" in frame.headers["content-security-policy"]
    chat = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "İzin?"}]},
                             headers={"Authorization": f"Bearer {token}"})
    assert chat.status_code == 200, chat.text

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.post(f"/assistants/{a['id']}/embed/preview", headers=CSRF)).status_code == 403


async def test_preview_session_marks_channel_for_dry_run(client, idp, world, gateway, assistants):
    """Asistan önizlemesi (ADR-044): gövdeye önizleme işareti gider (agent yazmayı kuru çalıştırır); normal oturumda yok."""
    await _setup(client, idp, world)
    a = await _create(client, [])
    preview = (await client.post(f"/assistants/{a['id']}/embed/preview", headers=CSRF)).json()
    token = preview["frame_url"].split("t=")[1].split("&")[0]
    r = await client.post("/embed/v1/chat/stream", json={"messages": [{"role": "user", "content": "x"}]},
                          headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    meta = assistants.calls[-1]["metadata"]
    assert meta["hisar_channel"] == "preview" and set(meta) == {"hisar_channel", "hisar_embed_session"}   # kimlik yok: yazma yok


async def test_embed_message_limit_stays_4000_whatever_the_tenant_limit(client, idp, world, gateway, assistants):
    """GSA (public-api şart 3): kurumun portal ileti sınırı (`chat_message_max_chars`) gömülü pencereye uygulanmaz.
    Kurum sınırı 100.000 iken gömmede 4.000 kabul, 4.001 akışsız ve akışlı uçta akış başlamadan 422 tek zarf."""
    t, a, key = await _ready(client, idp, world, gateway)
    world.__dict__.setdefault("limit_overrides", {}).setdefault(t.id, {})[Limit.CHAT_MESSAGE_MAX_CHARS] = 100_000
    auth = {"Authorization": f"Bearer {(await _session(client, key, a['slug'])).json()['token']}"}
    ok = await client.post("/embed/v1/chat", json={"messages": [{"role": "user", "content": "x" * 4000}]},
                           headers=auth)
    assert ok.status_code == 200, ok.text
    calls = len(assistants.calls)
    too_long = {"messages": [{"role": "user", "content": "x" * 4001}]}
    for path in ("/embed/v1/chat", "/embed/v1/chat/stream"):
        r = await client.post(path, json=too_long, headers=auth)
        assert r.status_code == 422 and r.headers["content-type"].startswith("application/json")
        assert set(r.json()) == {"error"} and r.json()["error"]["code"] == "validation_error"
    assert len(assistants.calls) == calls


def test_embed_openapi_schema_unchanged():
    """GSA (public-api şart 3a–b): gömme uçları `ChatIn`'i kullanır; ileti 1–4.000, ileti sayısı 1–20."""
    doc = schema("portal")
    for path in ("/embed/v1/chat", "/embed/v1/chat/stream"):
        ref = doc["paths"][path]["post"]["requestBody"]["content"]["application/json"]["schema"]["$ref"]
        assert ref.endswith("/ChatIn")
    schemas = doc["components"]["schemas"]
    content = schemas["ChatMessageIn"]["properties"]["content"]
    messages = schemas["ChatIn"]["properties"]["messages"]
    assert (content["minLength"], content["maxLength"]) == (1, 4000)
    assert (messages["minItems"], messages["maxItems"]) == (1, 20)
    assert schemas["PortalChatMessageIn"]["properties"]["content"]["maxLength"] == 100_000
