"""Filigran ve seslendirme kaydı (SES S4b, ADR-088 eki): her seslendirmeye kurumun kodu gömülür (model WAV üretir,
istenen biçime filigran servisi kodlar), kayıt yazılmadan ses dönmez, servis yoksa ses verilmez; iz okuması kurum /
başka kurum / kısa kayıt / iz yok diye yorumlanır, bu kurumsa süresi yakın kayıtlar döner; AudioSeal servisi
bağdaştırıcısı; saklama işi."""
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from modules.inference.domain.catalog import parse
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.http_watermark import HttpWatermarker
from modules.voice.contract import DEFAULT_VOICE, SpeechRequest
from modules.voice.domain.watermark import actor, channel, origin, tenant_code, tolerance_ms
from modules.voice.ports import Reading, SynthesisEntry
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService
from modules.voice.services.synthesis_retention import SynthesisRetention
from tests.contracts.inference.fakes import FakeAudioGateway, FakeSpeakerRegistry
from tests.contracts.voice.fakes import FakeObjects, FakeSynthesisLog, FakeWatermarker
from tests.modules.voice.test_library_use import IVR, MEMBER, RAW, Library, Limits, T, _record
from tests.modules.voice.test_speech_api import VOICES


def _service(*records, watermarker=None, syntheses=None):
    gateway, objects = FakeAudioGateway(), FakeObjects()
    for r in records:
        objects.data[r.sample_key] = b"RIFF-ornek"
    wm = FakeWatermarker() if watermarker is None else watermarker
    log = FakeSynthesisLog() if syntheses is None else syntheses
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), gateway), VOICES, Limits(), None, Library(*records),
                        SpeakerSync(FakeSpeakerRegistry(), objects), wm, log)
    return svc, gateway, wm, log


async def _body(stream):
    return b"".join([c async for c in stream.chunks])


async def test_engine_makes_wav_and_the_watermark_service_encodes_the_requested_format():
    svc, gateway, wm, log = _service()
    audio = await svc.synthesize(IVR, SpeechRequest("15 TL", response_format="mp3"))
    assert gateway.tts[2]["response_format"] == "wav"                      # model hep WAV
    assert wm.embedded == [(b"RIFF", tenant_code(T), "mp3")]
    assert audio.media_type == "audio/mpeg" and await _body(audio) == b"RIFF"
    [(tenant, row, voice_id)] = log.rows
    assert (tenant, voice_id, row.voice, row.voice_name) == (T, None, "default", "Varsayılan")
    assert (row.channel, row.actor, row.chars, row.duration_ms) == ("api", "ivr", 5, 1500)   # özgün metin uzunluğu


async def test_old_default_voice_id_is_recorded_with_the_new_id():
    """§15 madde 35: eşanlamlı yalnızca istekte; saklanan kayıt yeni kimliği taşır."""
    svc, gateway, _, log = _service()
    await svc.synthesize(IVR, SpeechRequest("Merhaba", "varsayilan"))
    [(_, row, _)] = log.rows
    assert row.voice == DEFAULT_VOICE and gateway.tts[2]["voice"] == DEFAULT_VOICE


async def test_clone_studio_and_preview_are_recorded_with_the_voice():
    voice = _record(status="approval_pending")
    svc, _, _, log = _service(voice)
    await svc.synthesize(MEMBER, SpeechRequest("Merhaba", str(voice.profile.id)), preview=True)
    approved = _record()
    svc, _, _, log2 = _service(approved)
    await svc.synthesize(MEMBER, SpeechRequest("Merhaba", str(approved.profile.id)))
    assert [(r.channel, r.actor, r.voice_name, v) for _, r, v in log.rows] == [
        ("preview", "ayse", "Duyuru", voice.profile.id)]
    assert [(r.channel, v) for _, r, v in log2.rows] == [("studio", approved.profile.id)]


async def test_without_watermark_service_no_audio_is_produced():
    svc, gateway, _, _ = _service()
    svc._watermarker = None
    with pytest.raises(AppError) as err:
        await svc.synthesize(IVR, SpeechRequest("Merhaba"))
    assert (err.value.code, err.value.status) == ("watermark_disabled", 503)
    assert not hasattr(gateway, "tts")                                     # modele gidilmedi


async def test_watermark_failure_returns_no_audio_and_no_record():
    svc, _, _, log = _service(watermarker=FakeWatermarker(fail=AppError("watermark_unavailable", 502, "yok")))
    with pytest.raises(AppError) as err:
        await svc.synthesize(IVR, SpeechRequest("Merhaba"))
    assert err.value.code == "watermark_unavailable" and log.rows == []


async def test_detect_reads_the_tenant_code_and_lists_recordings_of_similar_length():
    log = FakeSynthesisLog()
    await log.record(T, SynthesisEntry("default", None, "Varsayılan", "api", "ivr", 10, 8_400))
    await log.record(T, SynthesisEntry("default", None, "Varsayılan", "api", "ivr", 10, 20_000))
    await log.record(uuid.uuid4(), SynthesisEntry("default", None, "Varsayılan", "api", "x", 10, 8_000))
    svc, _, _, _ = _service(watermarker=FakeWatermarker(Reading(0.987, tenant_code(T), 8_000)), syntheses=log)
    d = await svc.detect(IVR, b"RIFF")
    assert (d.watermarked, d.probability, d.origin, d.duration_ms) == (True, 0.99, "tenant", 8_000)
    assert [m.duration_ms for m in d.matches] == [8_400]


@pytest.mark.parametrize(("reading", "where"), [
    (Reading(0.9, tenant_code(T) ^ 1, 5_000), "other"),
    (Reading(0.9, tenant_code(T), 1_000), "unknown"),                     # kod 2 sn'den kısa seste okunmaz
    (Reading(0.03, tenant_code(T), 5_000), "none"),
])
async def test_detect_tells_other_tenant_short_clip_and_unmarked(reading, where):
    svc, _, _, _ = _service(watermarker=FakeWatermarker(reading))
    d = await svc.detect(IVR, b"RIFF")
    assert d.origin == where and d.watermarked is (where != "none") and d.matches == ()


async def test_detect_validates_the_upload():
    svc, _, _, _ = _service(watermarker=FakeWatermarker(Reading(0.0, 0, 1)))
    with pytest.raises(AppError, match="validation_error"):
        await svc.detect(IVR, b"")
    with pytest.raises(AppError) as err:
        await svc.detect(IVR, b"x" * 10_001)
    assert (err.value.code, err.value.status) == ("audio_too_large", 413)
    svc._watermarker = None
    with pytest.raises(AppError, match="watermark_disabled"):
        await svc.detect(IVR, b"RIFF")


def test_rules():
    a, b = uuid.UUID(int=1), uuid.UUID(int=2)
    assert 0 <= tenant_code(a) < 2**16 and tenant_code(a) == tenant_code(a) != tenant_code(b)
    assert origin(a, 0.5, tenant_code(a), 2_000) == "tenant" and origin(a, 0.49, tenant_code(a), 9_000) == "none"
    assert tolerance_ms(3_000) == 1_000 and tolerance_ms(60_000) == 6_000
    assert (channel(IVR, preview=False), channel(MEMBER, preview=False), channel(IVR, preview=True)) == ("api", "studio", "preview")
    assert (actor(IVR), actor(MEMBER), actor(ApiKeyIdentity("k", a, "", None, {}))) == ("ivr", "ayse", "api")


async def test_library_usage_needs_the_voice_and_returns_its_rows():
    voice = _record()
    log = FakeSynthesisLog()
    await log.record(T, SynthesisEntry(str(voice.profile.id), voice.profile.id, "Duyuru", "api", "ivr", 3, 900))
    await log.record(T, SynthesisEntry("default", None, "Varsayılan", "api", "ivr", 3, 900))
    objects = FakeObjects()
    library = VoiceLibraryService(Library(voice), objects, SpeakerSync(FakeSpeakerRegistry(), objects), Limits(), log)
    assert [r.voice for r in await library.usage(T, voice.profile.id, 50)] == [str(voice.profile.id)]
    with pytest.raises(AppError) as err:
        await library.usage(T, uuid.uuid4(), 50)
    assert err.value.status == 404


async def test_http_watermarker_sends_raw_audio_and_maps_errors():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, dict(request.url.params), request.headers["content-type"], request.content))
        assert request.headers["x-hisar-service-token"] == "w" * 32          # SG F0.4: servis belirteci
        if request.url.path == "/embed":
            return httpx.Response(200, content=b"ID3", headers={"content-type": "audio/mpeg",
                                                                "x-audio-duration-ms": "2500"})
        return httpx.Response(200, json={"probability": 1.0, "message": 43981, "duration_ms": 2500})
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        wm = HttpWatermarker(http, "http://watermark:8600/", "w" * 32)
        marked = await wm.embed(b"RIFF", 7, "mp3")
        reading = await wm.read(b"RIFF")
    assert (marked.audio, marked.media_type, marked.duration_ms) == (b"ID3", "audio/mpeg", 2500)
    assert (reading.probability, reading.code, reading.duration_ms) == (1.0, 43981, 2500)
    assert seen[0] == ("/embed", {"message": "7", "format": "mp3"}, "application/octet-stream", b"RIFF")
    assert seen[1][:1] == ("/detect",)

    for status, code in ((422, "unreadable_audio"), (413, "audio_too_large"), (500, "watermark_unavailable")):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r, s=status: httpx.Response(s))) as http:
            with pytest.raises(AppError) as err:
                await HttpWatermarker(http, "http://watermark:8600", "w" * 32).read(b"x")
        assert err.value.code == code

    def down(request):
        raise httpx.ConnectError("yok")
    async with httpx.AsyncClient(transport=httpx.MockTransport(down)) as http:
        with pytest.raises(AppError) as err:
            await HttpWatermarker(http, "http://watermark:8600", "w" * 32).embed(b"x", 1, "wav")
    assert (err.value.code, err.value.status) == ("watermark_unavailable", 502)


async def test_retention_purges_per_tenant_and_survives_a_failing_tenant():
    class Directory:
        async def tenant_ids(self):
            return [uuid.UUID(int=1), uuid.UUID(int=2), uuid.UUID(int=3)]

    class Log:
        calls = []

        async def purge(self, tenant_id, days):
            if tenant_id.int == 2:
                raise RuntimeError("bağlantı")
            self.calls.append((tenant_id.int, days))
            return 4

    class RetentionLimits:
        async def get(self, tenant_id, limit):
            return 0 if tenant_id.int == 3 else 365             # 0: süresiz

    log = Log()
    assert await SynthesisRetention(Directory(), log, RetentionLimits()).run() == 4
    assert log.calls == [(1, 365)]
