"""HTTP sözleşmesi: sohbet akışı (SSE) — delta / step / done / error, sınırlar akıştan önce, gövde sınırı."""
import json

import pytest

from apps.portal_api import dependencies as deps
from hisar_core.errors import AppError
from modules.conversations.contract import (
    ChatAnswer,
    ChatDelta,
    ChatProgress,
    ChatQueued,
    ChatStatus,
    ChatStep,
)
from modules.studio.contract import Definition

from .conftest import CSRF
from .test_assistants_api import _create, _setup
from .test_documents_api import _collection

MSG = {"messages": [{"role": "user", "content": "Yıllık izin kaç gün?"}]}


def _events(text: str) -> list[dict]:
    return [json.loads(block[6:]) for block in text.split("\n\n") if block.startswith("data: ")]


async def test_assistant_stream_sends_steps_deltas_and_done(client, idp, world, assistants):
    await _setup(client, idp, world)
    a = await _create(client, [])
    r = await client.post(f"/assistants/{a['id']}/chat/stream", json=MSG, headers=CSRF)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["cache-control"].startswith("no-cache")
    events = _events(r.text)
    kinds = [e["type"] for e in events]
    assert kinds[0] == "step" and kinds[-1] == "done" and kinds.count("delta") >= 3
    assert "".join(e["text"] for e in events if e["type"] == "delta").strip() == "On dört gün [1]."
    done = events[-1]
    assert done["answer"] == "On dört gün [1]." and done["sources"][0]["filename"] == "izin.md"
    assert done["usage"] == {"prompt_tokens": 900, "completion_tokens": 40} and done["duration_ms"] >= 0
    assert assistants.calls[-1]["assistant"] == f"assistant:{a['slug']}"


async def test_stream_falls_back_to_single_chunk_when_assistant_stream_off(client, idp, world, assistants):
    await _setup(client, idp, world)
    a = await _create(client, [])
    definition = {**a["definition"], "stream": False}
    r = await client.put(f"/assistants/{a['id']}", headers=CSRF,
                         json={"name": a["name"], "definition": definition, "collection_ids": []})
    assert r.status_code == 200 and r.json()["definition"]["stream"] is False
    events = _events((await client.post(f"/assistants/{a['id']}/chat/stream", json=MSG, headers=CSRF)).text)
    assert [e["type"] for e in events] == ["delta", "done"] and assistants.streams == 1      # iç akış (CAK)
    assert events[0]["text"] == events[1]["answer"] == "On dört gün [1]."


async def test_switched_off_stream_shows_only_the_turn_and_the_final_answer(client, idp, world, assistants,
                                                                            monkeypatch):
    """CAK: ara metin (koruma sonradan değiştirmiş olabilir), adım ve durum satırı çıkmaz; yalnız sıra ve cevap."""
    await _setup(client, idp, world)
    a = await _create(client, [])
    await client.put(f"/assistants/{a['id']}", headers=CSRF, json={
        "name": a["name"], "definition": {**a["definition"], "stream": False}, "collection_ids": []})

    async def run(*_args, **_kwargs):
        yield ChatQueued(3)
        yield ChatStatus("Belgelerde arıyor")
        yield ChatDelta("ham-metin")
        yield ChatQueued(2, "code")
        yield ChatQueued(0, "code")
        yield ChatProgress(ChatStep("run_code", {}, True))
        yield ChatAnswer("Maskeli cevap.", (), ())

    monkeypatch.setattr(assistants, "stream", run)
    text = (await client.post(f"/assistants/{a['id']}/chat/stream", json=MSG, headers=CSRF)).text
    events = _events(text)
    assert events[:4] == [{"type": "queued", "position": 3}, {"type": "queued", "position": 2, "reason": "code"},
                          {"type": "queued", "position": 0, "reason": "code"},
                          {"type": "delta", "text": "Maskeli cevap."}]
    assert [e["type"] for e in events[4:]] == ["done"] and "ham-metin" not in text


@pytest.mark.parametrize("stream", [True, False])
async def test_request_is_not_resent_once_an_event_came(client, idp, world, assistants, monkeypatch, stream):
    await _setup(client, idp, world)
    a = await _create(client, [])
    await client.put(f"/assistants/{a['id']}", headers=CSRF, json={
        "name": a["name"], "definition": {**a["definition"], "stream": stream}, "collection_ids": []})
    sent = []

    async def run(*_args, **_kwargs):
        sent.append(1)
        yield ChatStatus("Belgelerde arıyor")
        raise AppError("invalid_api_key", 401, "x")

    monkeypatch.setattr(assistants, "stream", run)
    await client.post(f"/assistants/{a['id']}/chat/stream", json=MSG, headers=CSRF)
    assert len(sent) == 1


async def test_platform_switch_off_disables_streaming_and_reports_feature(client, idp, world, assistants, monkeypatch):
    await _setup(client, idp, world)
    col = await _collection(client)
    monkeypatch.setattr(deps.get_portal_settings(), "chat_streaming", False)       # CHAT_STREAMING=false
    events = _events((await client.post(f"/collections/{col['id']}/chat/stream", json=MSG, headers=CSRF)).text)
    assert [e["type"] for e in events] == ["delta", "done"] and getattr(assistants, "streams", 0) == 0
    assert (await client.get("/auth/me")).json()["features"] == {"chat_streaming": False, "code_exec": True,
                                                              "semantic_guard": False, "browser": False,
                                                              "web_search": False, "presentations": False,
                        "run_detail": False}
    monkeypatch.undo()
    features = (await client.get("/auth/me")).json()["features"]
    assert features == {"chat_streaming": True, "code_exec": True, "semantic_guard": False, "browser": False,
                        "web_search": False, "presentations": False,
                        "run_detail": False}                # yerel: guard rolü yok
    monkeypatch.setattr(deps.get_portal_settings(), "sandbox_enabled", False)      # DP K1 b: SANDBOX_ENABLED=false
    assert (await client.get("/auth/me")).json()["features"]["code_exec"] is False
    monkeypatch.setattr(deps.get_portal_settings(), "web_search_enabled", True)    # WA: WEB_SEARCH_ENABLED=true
    assert (await client.get("/auth/me")).json()["features"]["web_search"] is True


async def test_errors_before_stream_are_http_and_mid_stream_are_events(client, idp, world, assistants, limiter):
    t = await _setup(client, idp, world)
    col = await _collection(client)
    r = await client.post("/collections/00000000-0000-0000-0000-000000000000/chat/stream", json=MSG, headers=CSRF)
    assert r.status_code == 404
    limiter.counts[f"agent:{t.id}"] = 30
    r = await client.post(f"/collections/{col['id']}/chat/stream", json=MSG, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (429, "rate_limited")      # akış başlamadan
    limiter.counts.clear()
    assistants.fail_mid_stream = True
    events = _events((await client.post(f"/collections/{col['id']}/chat/stream", json=MSG, headers=CSRF)).text)
    assert events[0] == {"type": "delta", "text": "Yarım "}
    assert events[-1] == {"type": "error", "code": "assistant_unavailable", "message": "kesildi"}


async def test_preview_stream_and_draft_need_admin(client, idp, world):
    await _setup(client, idp, world)
    d = Definition("strong", "Deneme.", ("search_documents",)).to_dict()
    r = await client.post("/assistants/preview/chat/stream", headers=CSRF,
                          json={**MSG, "draft": {"definition": d, "collection_ids": []}})
    assert r.status_code == 200 and _events(r.text)[-1]["type"] == "done"


async def test_stream_body_limit(client, idp, world):
    await _setup(client, idp, world)
    r = await client.post("/chat/stream", content=b"x" * 10, headers={**CSRF, "content-length": "20000000",
                                                                         "content-type": "application/json"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"
