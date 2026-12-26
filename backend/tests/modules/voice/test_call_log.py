"""Sesli görüşme kaydı (SES S6, S6b): voice-agent özeti iç uca görüşmenin anahtarıyla gönderir; kurum ve kişi
anahtardan, özet doğrulanır (hata kodları süzülür; turlar ve konuşma ölçüleri platform tavanlarıyla); kayıt yoksa 503.
Görüşme anahtarı taze ve önbelleksiz. Saklama işi kurumun süresiyle, bir kiracının hatası diğerini durdurmaz."""
import uuid

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.contract import CALL_KEY_TTL_S
from modules.voice.domain.calls import Turn, parse_summary
from modules.voice.services.call_service import CallRecorder, CallRetention
from tests.modules.platform.test_batch_key import Cache, Issuer
from tests.modules.voice.test_speech_api import AUTH, T, _client

SUMMARY = {"assistant": "destek", "duration_s": 42.37, "turns": 3, "end_reason": "silence",
           "stt": {"avg_ms": 210, "max_ms": 400}, "llm": {"avg_ms": 900.4, "max_ms": None}, "tts": {},
           "errors": ["budget_exceeded", "Kişi adı: Ali", 7, "stt:a", "b"], "transcript": "merhaba"}
TRANSCRIPT = [{"role": "assistant", "text": "Merhaba, nasıl  yardımcı olabilirim?", "at_ms": 400},
              {"role": "user", "text": "Yıllık izin kaç gün?", "at_ms": 3100},
              {"role": "user", "text": "   ", "at_ms": 3200}, {"role": "bot", "text": "x", "at_ms": 1},
              {"role": "assistant", "text": "On dört gün.", "at_ms": 5200, "interrupted": True},
              {"role": "user", "text": "Teşekkürler", "at_ms": -5}]


class Calls:
    def __init__(self):
        self.saved = []

    async def record(self, tenant_id, actor, call, call_id=None):
        self.saved.append((tenant_id, actor, call))
        return uuid.uuid4()

    async def purge_transcripts(self, tenant_id, older_than_days):
        if older_than_days == 0:
            raise RuntimeError("bozuk kiracı")
        self.saved.append((tenant_id, older_than_days))
        return 2

    async def purge_outcomes(self, tenant_id, older_than_days):
        self.saved.append(("sonuç", tenant_id, older_than_days))
        return 1


class Limits:
    def __init__(self, values):
        self.values = values

    async def get(self, tenant_id, limit):
        return self.values.get((tenant_id, limit), self.values.get(limit))


def test_summary_is_validated_and_content_free():
    s = parse_summary(SUMMARY)
    assert (s.duration_s, s.turns, s.stt, s.llm, s.tts) == (42.4, 3, (210, 400), (900, None), (None, None))
    assert s.errors == ("budget_exceeded", "stt:a", "b")
    assert s.transcript == () and (s.user_talk_s, s.interruptions, s.latency) == (None, 0, (None, None))
    for bad in ({**SUMMARY, "end_reason": "x"}, {**SUMMARY, "assistant": ""}, {**SUMMARY, "turns": "çok"},
                {**SUMMARY, "duration_s": 9999}):
        with pytest.raises(AppError):
            parse_summary(bad)


def test_turns_and_speech_metrics_are_validated_and_capped():
    s = parse_summary({**SUMMARY, "transcript": TRANSCRIPT, "talk": {"user_s": 12.34, "bot_s": -1},
                       "interruptions": 2, "latency": {"avg_ms": 1150.6, "p95_ms": 1900}})
    assert s.transcript == (Turn("assistant", "Merhaba, nasıl yardımcı olabilirim?", 400),
                            Turn("user", "Yıllık izin kaç gün?", 3100),
                            Turn("assistant", "On dört gün.", 5200, True))
    assert (s.user_talk_s, s.bot_talk_s, s.interruptions, s.latency) == (12.3, None, 2, (1150, 1900))
    capped = parse_summary({**SUMMARY, "transcript": TRANSCRIPT}, turns_max=5, chars_max=40)
    assert [t.text for t in capped.transcript] == ["Merhaba, nasıl yardımcı olabilirim?", "Yıllı"]
    assert len(parse_summary({**SUMMARY, "transcript": TRANSCRIPT}, turns_max=1).transcript) == 1


async def test_recorder_uses_platform_caps():
    calls = Calls()
    t = uuid.uuid4()
    await CallRecorder(calls, Limits({Limit.VOICE_CALL_TURNS_MAX: 2, Limit.VOICE_CALL_TRANSCRIPT_CHARS: 1000})
                       ).record(t, "u-1", {**SUMMARY, "transcript": TRANSCRIPT})
    tenant, actor, call = calls.saved[0]
    assert (tenant, actor, len(call.transcript)) == (t, "u-1", 2)


async def test_retention_runs_per_tenant_with_its_days():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    class Dir:
        async def tenant_ids(self):
            return [a, b, c]
    calls = Calls()
    limits = Limits({Limit.VOICE_CALL_RETENTION_DAYS: 30, (b, Limit.VOICE_CALL_RETENTION_DAYS): 365,
                     (c, Limit.VOICE_CALL_RETENTION_DAYS): -1, Limit.VOICE_CALL_OUTCOME_RETENTION_DAYS: 365,
                     (a, Limit.VOICE_CALL_OUTCOME_RETENTION_DAYS): 0})
    real = calls.purge_transcripts

    async def purge(tenant_id, days):
        return await real(tenant_id, 0 if tenant_id == c else days)
    calls.purge_transcripts = purge
    assert await CallRetention(Dir(), calls, limits).run() == 4               # silinen görüşme metni
    # sonuç belgesi kendi süresiyle ve ayrı adımda (ADR-100; en az 1 gün): metin silme düşen kurumda (c) da koşar
    assert calls.saved == [(a, 30), ("sonuç", a, 1), (b, 365), ("sonuç", b, 365), ("sonuç", c, 365)]


async def test_internal_endpoint_records_with_the_key_identity():
    client, _ = _client()
    calls = Calls()
    async with client as c:
        assert (await c.post("/internal/voice/calls", headers=AUTH, json=SUMMARY)).status_code == 503
        c._transport.app.state.calls = CallRecorder(calls, Limits({Limit.VOICE_CALL_TURNS_MAX: 400,
                                                                   Limit.VOICE_CALL_TRANSCRIPT_CHARS: 100_000}))
        assert (await c.post("/internal/voice/calls", json=SUMMARY)).status_code == 401
        assert (await c.post("/internal/voice/calls", headers=AUTH, json=[1])).status_code == 422
        assert (await c.post("/internal/voice/calls", headers=AUTH,
                             json={**SUMMARY, "tenant_id": str(uuid.uuid4())})).status_code == 204
    tenant, actor, call = calls.saved[0]
    assert tenant == T and actor and call.assistant == "destek"


async def test_call_key_is_fresh_personal_and_uncached():
    issuer = Issuer()
    keys = CallKeysAdapter(issuer, Cache(), None)
    t = uuid.uuid4()
    assert await keys.fresh_key(t, "team-1", "acme", "u-1", ("g1",), manager=True) == "sk-1"
    assert await keys.fresh_key(t, "team-1", "acme", "u-1", ("g1",), manager=True) == "sk-2"
    assert issuer.calls[0] == ("team-1", "acme", ("g1",), CALL_KEY_TTL_S, {"user": "u-1", "manager": True})


def test_stage_totals_are_parsed_and_bounded():
    s = parse_summary({**SUMMARY, "stt": {"avg_ms": 200, "max_ms": 300, "total_ms": 400},
                       "llm": {"avg_ms": 900, "max_ms": 900, "total_ms": -5}, "tts": {"total_ms": True}})
    assert s.totals == (400, None, None)
    assert parse_summary(SUMMARY).totals == (None, None, None)


def test_latency_parts_keep_known_parts_in_order_and_bounds():
    s = parse_summary({**SUMMARY, "latency_parts": {"pipeline": 40, "endpointing_wait": 300.4, "bilinmeyen": 5,
                                                    "transcription": -1, "llm_inference": True,
                                                    "sentence_aggregation": 600_000}})
    assert s.latency_parts == {"endpointing_wait": 300, "pipeline": 40}
    assert list(s.latency_parts) == ["endpointing_wait", "pipeline"]
    assert parse_summary(SUMMARY).latency_parts is None
    assert parse_summary({**SUMMARY, "latency_parts": {}}).latency_parts is None


def test_outcome_schema_and_version_are_kept_only_when_valid_and_enabled():
    """GS (ADR-100): biletten gelen şema geçerli ve açıksa saklanır; bozuk, kapalı ya da alansız şema görüşmeyi
    düşürmez, yalnızca sonuç çıkarılmaz. Sürüm pozitif tam sayı."""
    schema = {"enabled": True, "name": "memnuniyet",
              "fields": [{"key": "puan", "type": "integer", "description": "Puan", "rule": {"min": 1, "max": 10}}]}
    s = parse_summary({**SUMMARY, "outcome": schema, "assistant_version": 2})
    assert s.outcome_schema is not None and s.outcome_schema["name"] == "memnuniyet" and s.assistant_version == 2
    assert parse_summary(SUMMARY).outcome_schema is None and parse_summary(SUMMARY).assistant_version is None
    assert not s.outcome_dropped and not parse_summary(SUMMARY).outcome_dropped
    for bad in ({**schema, "enabled": False}, {**schema, "fields": []}, {**schema, "name": "Büyük Ad"}, "şema"):
        dropped = parse_summary({**SUMMARY, "outcome": bad})
        assert dropped.outcome_schema is None and dropped.outcome_dropped          # düşme görünür
    for version in (0, -1, True, "3", 2.0):
        assert parse_summary({**SUMMARY, "assistant_version": version}).assistant_version is None


async def test_recorder_logs_a_dropped_outcome_schema_without_content(caplog):
    """Geçersiz şema görüşmeyi düşürmez ama iz bırakır (ADR-100; içeriksiz: yalnızca kurum)."""
    t = uuid.uuid4()
    calls = Calls()
    with caplog.at_level("WARNING", logger="hisar.voice"):
        await CallRecorder(calls, Limits({Limit.VOICE_CALL_TURNS_MAX: 400, Limit.VOICE_CALL_TRANSCRIPT_CHARS: 1000}),
                           None).record(t, "u-1", {**SUMMARY, "outcome": {"enabled": True, "name": "Gizli Ad"}})
    assert calls.saved[-1][2].outcome_schema is None
    warned = [r for r in caplog.records if r.message == "voice.call_outcome_schema_invalid"]
    assert len(warned) == 1 and warned[0].tenant_id == str(t) and "Gizli" not in caplog.text


def test_channel_defaults_to_browser_and_rejects_unknown():
    """TEL (ADR-106): tarayıcı yolu kanal göndermez; telefon yolu `phone`; bilinmeyen değer özeti geçersiz kılar."""
    from modules.voice.contract import CallChannel
    assert parse_summary(SUMMARY).channel is CallChannel.BROWSER
    assert parse_summary({**SUMMARY, "channel": "phone"}).channel is CallChannel.PHONE
    for bad in ("sip", 1, ["phone"]):
        with pytest.raises(AppError):
            parse_summary({**SUMMARY, "channel": bad})
