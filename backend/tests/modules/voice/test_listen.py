"""Ses dinleme servisi (GSS Kabul 5; security şart 8 b–g, 10–12, servis düzeyi — uç adım 5'te): metin sunucuda sabit;
hazır seste katalogdaki örnek kayıt (model çağrısı yok), kurum sesinde sabit cümlenin filigranlı seslendirmesi ve
seslendirme kaydı (kanal preview), ham örnek asla; yalnız onaylı ve çağırana açık kurum sesi; örneksiz hazır ses
reddedilir; kişi başına saatlik sınır (kurum + kişi anahtarı, sayaç önce)."""
from dataclasses import replace
from uuid import UUID

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.domain.catalog import parse
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.engines import build_engines
from modules.voice.domain.voices import SAMPLE_TEXT
from modules.voice.domain.watermark import tenant_code
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import LISTEN_BUCKET, SpeechService
from tests.contracts.inference.fakes import FakeAudioGateway, FakeSpeakerRegistry
from tests.contracts.platform.fakes import FakeRateLimiter
from tests.contracts.voice.fakes import FakeObjects, FakeSynthesisLog, FakeWatermarker
from tests.modules.voice.test_library_use import MEMBER, RAW, Library, T, _record
from tests.modules.voice.test_speech_api import VOICES

PER_HOUR = 3
OUTSIDER = ApiKeyIdentity("sk-portal-2", T, "team", "acme/portal-sohbet-2", {"user": "mehmet", "user_groups": []})


class Limits:
    def __init__(self, per_hour: int) -> None:
        self.per_hour = per_hour

    async def get(self, tenant_id, limit):
        return {Limit.TTS_INPUT_CHARS: 500, Limit.VOICE_PREVIEWS_PER_HOUR: self.per_hour}[limit]


def _service(*records, registry=True, limiter=None, per_hour=100):
    gateway, objects, log, wm = FakeAudioGateway(), FakeObjects(), FakeSynthesisLog(), FakeWatermarker()
    for r in records:
        objects.data[r.sample_key] = b"RIFF-ornek"
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), gateway), VOICES, Limits(per_hour), None, Library(*records),
                        SpeakerSync(FakeSpeakerRegistry() if registry else None, objects), wm, log,
                        limiter=FakeRateLimiter() if limiter is None else limiter)
    return svc, gateway, log, wm


async def _body(stream):
    try:
        return b"".join([c async for c in stream.chunks])
    finally:
        await stream.aclose()


async def _refused(svc, caller, voice):
    with pytest.raises(AppError) as err:
        await svc.listen(caller, voice)
    return err.value


async def test_preset_returns_the_catalog_sample_without_calling_the_model():
    svc, gateway, log, wm = _service()
    duru = next(v for v in VOICES if v.voice.id == "duru")
    audio = await svc.listen(MEMBER, "duru")
    assert audio.media_type == "audio/wav" and await _body(audio) == duru.sample_audio
    assert not hasattr(gateway, "tts") and log.rows == [] and wm.embedded == []


async def test_clone_speaks_the_fixed_sentence_watermarked_and_recorded_never_the_raw_sample():
    voice = _record()
    svc, gateway, log, wm = _service(voice)
    audio = await svc.listen(MEMBER, str(voice.profile.id))
    body = await _body(audio)
    assert body == b"RIFF" and body != b"RIFF-ornek"                              # model çıktısı, örnek değil
    assert gateway.tts[2]["voice"] == "hvabc" and gateway.tts[2]["input"].startswith("Merhaba, size nasıl")
    assert wm.embedded == [(b"RIFF", tenant_code(T), "wav")]
    [(tenant, row, voice_id)] = log.rows
    assert (tenant, voice_id, row.channel, row.actor, row.chars) == (T, voice.profile.id, "preview", "ayse",
                                                                     len(SAMPLE_TEXT))


@pytest.mark.parametrize("voice", ["default", "yok", "../duru", "varsayilan"])
async def test_sampleless_preset_and_unknown_names_are_unknown_voice(voice):
    """Örneksiz hazır ses (rastgele konuşmacı) dinlemeden açılmaz (teslim notu f, şart 10)."""
    svc, gateway, _, _ = _service()
    err = await _refused(svc, MEMBER, voice)
    assert (err.code, err.status) == ("unknown_voice", 422) and not hasattr(gateway, "tts")


async def test_restricted_missing_and_unready_clones_look_alike_pending_and_suspended_are_unavailable():
    """Şart 8 e, 10: yok / başka kurumun / çağırana kapalı (gruplu) / taslak / rıza bekleyen → aynı unknown_voice
    gövdesi; erişebilen kişiye onay bekleyen, askıda, geri çekilmiş → voice_unavailable (onay bekleyen yalnız
    kütüphane önizlemesinde)."""
    grouped = _record()
    grouped = replace(grouped, profile=replace(grouped.profile, allowed_groups=("ik",)))
    states = {s: _record(status=s) for s in ("draft", "consent_pending", "approval_pending", "suspended", "revoked")}
    svc, gateway, log, _ = _service(grouped, *states.values())
    missing = "00000000-0000-4000-8000-000000000000"
    unknown = await _refused(svc, OUTSIDER, missing)
    same = await _refused(svc, OUTSIDER, str(grouped.profile.id))
    assert (same.code, same.status, same.details) == (unknown.code, unknown.status, unknown.details)
    for status in ("draft", "consent_pending"):
        assert (await _refused(svc, MEMBER, str(states[status].profile.id))).code == "unknown_voice"
    for status in ("approval_pending", "suspended", "revoked"):
        err = await _refused(svc, MEMBER, str(states[status].profile.id))
        assert (err.code, err.status) == ("voice_unavailable", 409)
    assert not hasattr(gateway, "tts") and log.rows == []


async def test_other_tenants_voice_is_unknown():
    voice = _record()
    svc, gateway, _, _ = _service(voice)
    stranger = replace(MEMBER, tenant_id=UUID(int=1))
    assert (await _refused(svc, stranger, str(voice.profile.id))).code == "unknown_voice"
    assert not hasattr(gateway, "tts")


async def test_limit_counts_every_request_per_tenant_and_person():
    """Şart 11: anahtar kurum + kişi; sayaç seslendirmeden önce, başarısız istek de sayılır, hazır ses örneği de."""
    limiter = FakeRateLimiter()
    svc, _, _, _ = _service(limiter=limiter, per_hour=PER_HOUR)
    await svc.listen(MEMBER, "duru")
    await _refused(svc, MEMBER, "default")                                       # başarısız da sayılır
    await svc.listen(MEMBER, "ebru")
    err = await _refused(svc, MEMBER, "duru")
    assert (err.code, err.status) == ("rate_limited", 429)
    assert limiter.counts == {LISTEN_BUCKET.key(T, "ayse"): PER_HOUR + 1}
    await svc.listen(OUTSIDER, "duru")                                           # başka kişinin kovası ayrı
    other_tenant = replace(MEMBER, tenant_id=UUID(int=2))
    await svc.listen(other_tenant, "duru")                                       # başka kurumun kovası ayrı
    assert LISTEN_BUCKET.key(T, "ayse") != LISTEN_BUCKET.key(other_tenant.tenant_id, "ayse")


async def test_without_registry_clone_is_not_synthesized_and_preset_sample_still_plays():
    """Şart 12: kayıt defteri yokken seslendirme yapılmaz; hazır seste statik katalog örneği."""
    voice = _record()
    svc, gateway, log, _ = _service(voice, registry=False)
    assert (await _refused(svc, MEMBER, str(voice.profile.id))).code == "speech_disabled"
    assert await _body(await svc.listen(MEMBER, "duru"))
    assert not hasattr(gateway, "tts") and log.rows == []


async def test_without_limiter_or_tts_role_nothing_plays():
    svc, _, _, _ = _service()
    svc._limiter = None
    with pytest.raises(RuntimeError, match="sınırlayıcı"):
        await svc.listen(MEMBER, "duru")
    svc, _, _, _ = _service()
    svc._synthesizer = None
    err = await _refused(svc, MEMBER, "duru")
    assert (err.code, err.status) == ("speech_disabled", 503)
