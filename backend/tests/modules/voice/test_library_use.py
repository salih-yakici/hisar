"""Kurum sesinin kullanımı (SES S4a, ADR-088 eki): seslendirme durumu her istekte okur (geri çekme anında), izinli
anahtar listesi, onay bekleyen yalnızca önizlemede; ad modelin kayıt defterinde yoksa örnek yüklenir; vLLM-Omni
bağdaştırıcısı; doğrulama cümlesi ve bağlantı sırrı."""
import json
import tomllib
import uuid
from datetime import UTC, datetime

import httpx
import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.adapters.omni_speakers import OmniSpeakers, speaker_registry
from modules.inference.domain.catalog import parse
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import SpeechRequest, VoiceProfile
from modules.voice.domain.library import make_token, new_phrase, parse_token, phrase_score
from modules.voice.ports import VoiceRecord
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService
from tests.contracts.voice.fakes import FakeObjects, FakeRegistry, FakeSynthesisLog, FakeWatermarker
from tests.modules.voice.test_engines import Gateway

T = uuid.uuid4()
RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
MEMBER = ApiKeyIdentity("sk-portal", T, "team", "acme/portal-sohbet-1", {"user": "ayse"})
IVR = ApiKeyIdentity("sk-ivr", T, "team", "acme/ivr", {})
OTHER = ApiKeyIdentity("sk-web", T, "team", "acme/web", {})


def _record(status="approved", keys=("ivr",), voice_id=None):
    now = datetime.now(UTC)
    profile = VoiceProfile(voice_id or uuid.uuid4(), "Duyuru", "", "Ayşe", status, keys, "ayse", "mehmet", 12.0,
                           now, now)
    return VoiceRecord(profile, "hvabc", f"{T}/voices/{profile.id}/sample.wav")


class Library:
    def __init__(self, *records):
        self.records = {r.profile.id: r for r in records}

    async def record(self, tenant_id, voice_id):
        return self.records.get(voice_id) if tenant_id == T else None

    async def approved(self, tenant_id):
        return [r for r in self.records.values() if r.profile.status == "approved"]


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.TTS_INPUT_CHARS: 500, Limit.STT_FILE_MAX_BYTES: 10_000}[limit]


def _service(*records):
    gateway, objects, registry = Gateway(), FakeObjects(), FakeRegistry()
    for r in records:
        objects.data[r.sample_key] = b"RIFF-ornek"
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), gateway), load_voices(INFRA_DIR.parent / "catalog" / "voices"),
                        Limits(), None, Library(*records), SpeakerSync(registry, objects), FakeWatermarker(),
                        FakeSynthesisLog())
    return svc, gateway, registry


async def test_clone_is_listed_for_allowed_callers_and_synthesized_by_engine_name():
    voice = _record()
    svc, gateway, registry = _service(voice)
    listed = [(v.id, v.kind) for v in await svc.voices(IVR)]
    assert listed[0] == ("varsayilan", "preset") and listed[-1] == (str(voice.profile.id), "clone")
    assert {k for _, k in listed[:-1]} == {"preset"}                              # hazır sesler önce
    assert [v.kind for v in await svc.voices(MEMBER)][-1] == "clone"               # portal üyesi her zaman
    assert "clone" not in [v.kind for v in await svc.voices(OTHER)]               # listede olmayan anahtar
    await svc.synthesize(IVR, SpeechRequest("Merhaba", str(voice.profile.id)))
    assert gateway.tts[2]["voice"] == "hvabc" and registry.voices == {"hvabc": b"RIFF-ornek"}   # ilk kullanımda yüklendi
    with pytest.raises(AppError) as e:
        await svc.synthesize(OTHER, SpeechRequest("Merhaba", str(voice.profile.id)))
    assert e.value.code == "unknown_voice"                                        # varlığı sızmaz


@pytest.mark.parametrize(("status", "preview", "code"), [
    ("suspended", False, "voice_unavailable"), ("revoked", False, "voice_unavailable"),
    ("approval_pending", False, "voice_unavailable"), ("draft", True, "unknown_voice"),
    ("consent_pending", False, "unknown_voice")])
async def test_unusable_states_are_refused_before_the_model(status, preview, code):
    voice = _record(status)
    svc, gateway, _ = _service(voice)
    with pytest.raises(AppError) as e:
        await svc.synthesize(IVR, SpeechRequest("Merhaba", str(voice.profile.id)), preview=preview)
    assert e.value.code == code and not hasattr(gateway, "tts")


async def test_preview_accepts_a_voice_awaiting_approval_and_unknown_ids_are_rejected():
    voice = _record("approval_pending", keys=())
    svc, gateway, _ = _service(voice)
    await svc.synthesize(MEMBER, SpeechRequest("Deneme", str(voice.profile.id)), preview=True)
    assert gateway.tts[2]["voice"] == "hvabc"
    for bad in ("yok-boyle", str(uuid.uuid4())):
        with pytest.raises(AppError) as e:
            await svc.synthesize(MEMBER, SpeechRequest("Deneme", bad))
        assert e.value.code == "unknown_voice"


async def test_speaker_sync_caches_the_registry_and_reuploads_after_a_wipe():
    objects, registry, now = FakeObjects(), FakeRegistry(), [0.0]
    objects.data["k"] = b"RIFF"
    calls = []
    real = registry.names

    async def names():
        calls.append(1)
        return await real()
    registry.names = names
    sync = SpeakerSync(registry, objects, ttl_s=60, clock=lambda: now[0])
    await sync.ensure("hv1", "k", uuid.uuid4())
    await sync.ensure("hv1", "k", uuid.uuid4())
    assert len(calls) == 1 and "hv1" in registry.voices
    registry.voices.clear()                                   # GPU diski silindi
    now[0] = 61
    await sync.ensure("hv1", "k", uuid.uuid4())
    assert "hv1" in registry.voices
    await sync.forget("hv1")
    assert registry.voices == {}
    with pytest.raises(AppError) as e:
        await sync.ensure("hv2", None, uuid.uuid4())
    assert e.value.code == "voice_unavailable"
    with pytest.raises(AppError) as e:
        await SpeakerSync(None, objects).ensure("hv1", "k", uuid.uuid4())
    assert e.value.code == "speech_unavailable"


async def test_omni_registry_adapter_and_address_from_the_catalog():
    seen = []

    def handler(request: httpx.Request):
        seen.append((request.method, request.url.path))
        if request.method == "GET":
            return httpx.Response(200, json={"voices": ["default"], "uploaded_voices": [{"name": "hv1"}, "hv2"]})
        if request.method == "POST":
            body = request.content
            assert b'name="name"' in body and b"hv3" in body and b'name="audio_sample"' in body
            return httpx.Response(200, json={"success": True})
        return httpx.Response(404, json={"success": False})
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        omni = OmniSpeakers(http, "http://gpu-server:8007")
        assert await omni.names() == {"hv1", "hv2"}
        await omni.upload("hv3", b"RIFF", "sample.wav", "audio/wav", consent="c1")
        await omni.delete("yok")                              # 404 sessiz
    assert seen == [("GET", "/v1/audio/voices"), ("POST", "/v1/audio/voices"), ("DELETE", "/v1/audio/voices/yok")]

    async def broken(request):
        raise httpx.ConnectError("kapalı")
    async with httpx.AsyncClient(transport=httpx.MockTransport(broken)) as http:
        with pytest.raises(AppError) as e:
            await OmniSpeakers(http, "http://gpu-server:8007").names()
    assert e.value.code == "voice_engine_unavailable"
    async with httpx.AsyncClient() as http:
        registry = speaker_registry(parse(RAW, "vllm"), http)
        assert registry is not None and registry._base == f"http://gpu-server:{RAW['vllm']['models']['voxcpm2']['port']}"
        assert speaker_registry(parse(RAW, "ollama"), http) is None


def test_phrase_score_ignores_case_punctuation_and_dotted_i():
    phrase = new_phrase()
    assert phrase_score(phrase, phrase.upper()) == 1.0
    assert phrase_score("Sesimin kopyalanmasına izin veriyorum: elma, ırmak.", "sesimin kopyalanmasina izin "
                                                                                "veriyorum elma IRMAK") == 1.0
    assert phrase_score(phrase, "merhaba") < 0.3
    assert len({new_phrase() for _ in range(20)}) > 15                            # her bağlantıya ayrı


def test_token_carries_tenant_and_consent_but_stores_only_a_hash():
    consent = uuid.uuid4()
    token, digest = make_token(T, consent)
    assert parse_token(token) == (T, consent, digest) and len(digest) == 32
    assert str(T) not in token and json.dumps(token)
    with pytest.raises(AppError):
        parse_token(token[:-2])
