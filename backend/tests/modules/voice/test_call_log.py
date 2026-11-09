"""Sesli görüşme kaydı (SES S6): voice-agent özeti iç uca görüşmenin anahtarıyla gönderir; kurum ve kişi anahtardan,
özet doğrulanır (içerik alanı yok, hata kodları süzülür); kayıt yoksa 503. Görüşme anahtarı taze ve önbelleksiz."""
import uuid

import pytest

from hisar_core.errors import AppError
from modules.platform.adapters.call_keys import PlatformCallKeys
from modules.platform.contract import CALL_KEY_TTL_S
from modules.voice.domain.calls import parse_summary
from tests.modules.platform.test_batch_key import Cache, Issuer
from tests.modules.voice.test_speech_api import AUTH, T, _client

SUMMARY = {"assistant": "destek", "duration_s": 42.37, "turns": 3, "end_reason": "silence",
           "stt": {"avg_ms": 210, "max_ms": 400}, "llm": {"avg_ms": 900.4, "max_ms": None}, "tts": {},
           "errors": ["budget_exceeded", "Kişi adı: Ali", 7, "a", "b", "c", "d"], "transcript": "merhaba"}


class Calls:
    def __init__(self):
        self.saved = []

    async def record(self, tenant_id, actor, call):
        self.saved.append((tenant_id, actor, call))


def test_summary_is_validated_and_content_free():
    s = parse_summary(SUMMARY)
    assert (s.duration_s, s.turns, s.stt, s.llm, s.tts) == (42.4, 3, (210, 400), (900, None), (None, None))
    assert s.errors == ("budget_exceeded", "a", "b")       # ilk beşten geçerliler and not hasattr(s, "transcript")
    for bad in ({**SUMMARY, "end_reason": "x"}, {**SUMMARY, "assistant": ""}, {**SUMMARY, "turns": "çok"},
                {**SUMMARY, "duration_s": 9999}):
        with pytest.raises(AppError):
            parse_summary(bad)


async def test_internal_endpoint_records_with_the_key_identity():
    client, _ = _client()
    calls = Calls()
    async with client as c:
        assert (await c.post("/internal/voice/calls", headers=AUTH, json=SUMMARY)).status_code == 503
        c._transport.app.state.calls = calls
        assert (await c.post("/internal/voice/calls", json=SUMMARY)).status_code == 401
        assert (await c.post("/internal/voice/calls", headers=AUTH, json=[1])).status_code == 422
        assert (await c.post("/internal/voice/calls", headers=AUTH,
                             json={**SUMMARY, "tenant_id": str(uuid.uuid4())})).status_code == 204
    tenant, actor, call = calls.saved[0]
    assert tenant == T and actor and call.assistant == "destek"


async def test_call_key_is_fresh_personal_and_uncached():
    issuer = Issuer()
    keys = PlatformCallKeys(issuer, Cache(), None)
    t = uuid.uuid4()
    assert await keys.fresh_key(t, "team-1", "acme", "u-1", ("g1",), True) == "sk-1"
    assert await keys.fresh_key(t, "team-1", "acme", "u-1", ("g1",), True) == "sk-2"
    assert issuer.calls[0] == ("team-1", "acme", ("g1",), CALL_KEY_TTL_S, {"user": "u-1", "manager": True})
