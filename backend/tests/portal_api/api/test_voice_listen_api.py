"""Sesi dinle ucu (GSS adım 5; security şart 8 a–h, 10–12): `POST /voice/voices/{voice_id}/preview`, gövdesiz, izin
`voice.use`, kimlik portal kişisi (`get_voice_caller`). Hazır seste katalog örneği; kurum sesinde sabit cümlenin
filigranlı seslendirmesi ve seslendirme kaydı (kanal preview), ham örnek asla; yanıt `private, no-store`. Erişilemeyen
ses tek `unknown_voice` gövdesi; kişi başına saatlik sınır (kurum + kişi kovası). Kuralın ayrıntılı dalları servis
testinde (`tests/modules/voice/test_listen.py`); burada HTTP biçimi, izin ve kimlik."""
import logging
from dataclasses import replace

from hisar_core.config import INFRA_DIR
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.permissions import Perm, permissions_for_role
from modules.inference.domain.catalog import parse
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.domain.voices import SAMPLE_TEXT
from modules.voice.domain.watermark import tenant_code
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import LISTEN_BUCKET, SpeechService
from tests.contracts.inference.fakes import FakeAudioGateway, FakeSpeakerRegistry
from tests.contracts.platform.fakes import FakeRateLimiter, claims
from tests.contracts.voice.fakes import FakeObjects, FakeSynthesisLog, FakeWatermarker
from tests.modules.voice.test_library_use import RAW, _record

from .conftest import CSRF, sign_in
from .test_chat_api import _setup

CATALOG = INFRA_DIR.parent / "catalog" / "voices"
RAW_SAMPLE = b"RIFF-ham-ornek"
MISSING = "00000000-0000-4000-8000-000000000000"


class Limits:
    def __init__(self, per_hour: int) -> None:
        self.per_hour = per_hour

    async def get(self, tenant_id, limit):
        return {Limit.TTS_INPUT_CHARS: 500, Limit.VOICE_PREVIEWS_PER_HOUR: self.per_hour}[limit]


class Library:
    """Kurum sesleri kurum başına (başka kurumun kaydı görünmez)."""

    def __init__(self) -> None:
        self.records: dict = {}

    def add(self, tenant_id, status="approved", groups=()):
        r = _record(status=status, keys=())
        r = replace(r, profile=replace(r.profile, allowed_groups=groups),
                    sample_key=f"{tenant_id}/voices/{r.profile.id}/sample.wav")
        self.records[(tenant_id, r.profile.id)] = r
        return r

    async def record(self, tenant_id, voice_id):
        return self.records.get((tenant_id, voice_id))

    async def approved(self, tenant_id):
        return [r for (t, _), r in self.records.items() if t == tenant_id and r.profile.status == "approved"]


class Wired:
    def __init__(self, client, *, registry=True, per_hour=100):
        from apps.portal_api.wiring.voice import get_speech
        self.gateway, self.objects, self.log, self.wm = FakeAudioGateway(), FakeObjects(), FakeSynthesisLog(), \
            FakeWatermarker()
        self.library, self.limiter = Library(), FakeRateLimiter()
        self.service = SpeechService(*build_engines(parse(RAW, "vllm"), self.gateway), load_voices(CATALOG),
                                     Limits(per_hour), None, self.library,
                                     SpeakerSync(FakeSpeakerRegistry() if registry else None, self.objects), self.wm,
                                     self.log, limiter=self.limiter)
        client._transport.app.dependency_overrides[get_speech] = lambda: self.service

    def voice(self, tenant_id, **kw):
        r = self.library.add(tenant_id, **kw)
        self.objects.data[r.sample_key] = RAW_SAMPLE
        return str(r.profile.id)


def _listen(client, voice_id):
    return client.post(f"/voice/voices/{voice_id}/preview", headers=CSRF)


def _error(r):
    return r.status_code, r.json()["error"]["code"]


def _gist(r, voice_id):
    """Hata gövdesi istek kimliği olmadan, istekteki ses kimliği yer tutucuyla (gövdeler bayt bayt karşılaştırılır)."""
    error = {k: v for k, v in r.json()["error"].items() if k != "request_id"}
    return r.status_code, {**error, "message": error["message"].replace(voice_id, "<ses>")}


async def _member(client, idp, world, t, user="u-uye", groups=()):
    world.add_user(t, user, role=Role.MEMBER, groups=groups)
    await sign_in(client, idp, claims(user))


async def test_preset_returns_the_catalog_sample_uncached(client, idp, world):
    wired = Wired(client)
    t = await _setup(client, idp, world)
    await _member(client, idp, world, t)
    r = await _listen(client, "duru")
    assert r.status_code == 200, r.text
    assert r.content == (CATALOG / "samples" / "duru.wav").read_bytes()               # katalog örneği
    assert r.headers["content-type"] == "audio/wav" and r.headers["cache-control"] == "private, no-store"
    assert not hasattr(wired.gateway, "tts") and wired.log.rows == [] and wired.wm.embedded == []


async def test_clone_speaks_the_fixed_sentence_watermarked_recorded_never_the_raw_sample(client, idp, world, caplog):
    wired = Wired(client)
    t = await _setup(client, idp, world)
    voice = wired.voice(t.id)
    await _member(client, idp, world, t)
    caplog.set_level(logging.DEBUG)
    r = await _listen(client, voice)
    assert r.status_code == 200, r.text
    assert r.content == b"RIFF" and RAW_SAMPLE not in r.content                       # model çıktısı, ham örnek değil
    assert r.headers["content-type"] == "audio/wav" and r.headers["cache-control"] == "private, no-store"
    key, _, body = wired.gateway.tts
    assert key.startswith("sk-") and body["input"].startswith("Merhaba, size nasıl")  # metin sunucuda sabit
    assert wired.wm.embedded == [(b"RIFF", tenant_code(t.id), "wav")]
    [(tenant, row, voice_id)] = wired.log.rows
    assert (tenant, str(voice_id), row.channel, row.actor, row.chars) == (t.id, voice, "preview", "u-uye",
                                                                          len(SAMPLE_TEXT))
    for rec in caplog.records:                                                        # içerik loga girmez (§7.7)
        text = rec.getMessage() + repr(vars(rec))
        assert SAMPLE_TEXT not in text and "RIFF" not in text


async def test_without_voice_use_is_403_and_nothing_is_counted(client, idp, world):
    wired = Wired(client)
    t = await _setup(client, idp, world)
    world.add_user(t, "u-sessiz", role=Role.MEMBER)
    u = world.users[t.id]["u-sessiz"]
    world.users[t.id]["u-sessiz"] = replace(u, permissions=permissions_for_role("member") - {Perm.VOICE_USE.value})
    await sign_in(client, idp, claims("u-sessiz"))
    assert _error(await _listen(client, "duru")) == (403, "forbidden")
    assert wired.limiter.counts == {}


async def test_sampleless_preset_and_bad_ids_are_rejected(client, idp, world):
    wired = Wired(client)
    t = await _setup(client, idp, world)
    await _member(client, idp, world, t)
    unknown = await _listen(client, MISSING)
    assert _error(unknown) == (422, "unknown_voice")
    for value in ("default", "yok"):                                     # örneksiz hazır ses seslendirilmez
        assert _error(await _listen(client, value)) == (422, "unknown_voice")
    assert _error(await _listen(client, "x" * 41)) == (422, "validation_error")       # voice_id ≤ 40
    assert not hasattr(wired.gateway, "tts") and wired.log.rows == []


async def test_other_tenant_and_restricted_voices_look_like_a_missing_one(client, idp, world):
    """Şart 10: başka kurumun sesi ve grup dışı kişiye gruplu ses, var olmayan UUID ile aynı gövde (varlık sızmaz)."""
    wired = Wired(client)
    t = await _setup(client, idp, world)
    grouped = wired.voice(t.id, groups=("finans",))
    await _member(client, idp, world, t, "u-satis", groups=("satis",))
    missing = _gist(await _listen(client, MISSING), MISSING)
    assert missing[0] == 422 and missing[1]["code"] == "unknown_voice"
    assert _gist(await _listen(client, grouped), grouped) == missing

    acme_voice = wired.voice(t.id)
    await _setup(client, idp, world, slug="globex")
    assert _gist(await _listen(client, acme_voice), acme_voice) == missing
    assert not hasattr(wired.gateway, "tts") and wired.log.rows == []


async def test_approval_pending_voice_is_not_played(client, idp, world):
    """Şart 8 e: onay bekleyen ses yalnız kütüphane önizlemesinde; dinlemede erişebilen kişiye voice_unavailable."""
    wired = Wired(client)
    t = await _setup(client, idp, world)
    pending = wired.voice(t.id, status="approval_pending")
    await _member(client, idp, world, t)
    assert _error(await _listen(client, pending)) == (409, "voice_unavailable")
    assert not hasattr(wired.gateway, "tts") and wired.log.rows == []


async def test_limit_is_per_tenant_and_person(client, idp, world):
    """Şart 11: aşınca 429 `rate_limited`; başka kişinin ve başka kurumun kovası etkilenmez."""
    wired = Wired(client, per_hour=2)
    t = await _setup(client, idp, world)
    await _member(client, idp, world, t)
    assert (await _listen(client, "duru")).status_code == 200
    assert _error(await _listen(client, "default")) == (422, "unknown_voice")         # başarısız da sayılır
    assert _error(await _listen(client, "duru")) == (429, "rate_limited")
    await _member(client, idp, world, t, "u-diger")
    assert (await _listen(client, "duru")).status_code == 200                        # başka kişi
    g = await _setup(client, idp, world, slug="globex")
    await _member(client, idp, world, g, "u-globex")
    assert (await _listen(client, "duru")).status_code == 200                        # başka kurum
    assert wired.limiter.counts == {LISTEN_BUCKET.key(t.id, "u-uye"): 3, LISTEN_BUCKET.key(t.id, "u-diger"): 1,
                                    LISTEN_BUCKET.key(g.id, "u-globex"): 1}


async def test_without_speaker_registry_clone_is_not_synthesized_preset_sample_still_plays(client, idp, world):
    """Şart 12: kayıt defteri yokken kurum sesi seslendirilmez (`speech_disabled` 503; mevcut `_prepare` dalı), hazır
    seste statik katalog örneği."""
    wired = Wired(client, registry=False)
    t = await _setup(client, idp, world)
    voice = wired.voice(t.id)
    await _member(client, idp, world, t)
    assert _error(await _listen(client, voice)) == (503, "speech_disabled")
    r = await _listen(client, "duru")
    assert r.status_code == 200 and r.content == (CATALOG / "samples" / "duru.wav").read_bytes()
    assert not hasattr(wired.gateway, "tts") and wired.log.rows == []
