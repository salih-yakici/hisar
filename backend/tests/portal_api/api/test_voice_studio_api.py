"""Ses Stüdyosu (SES S2): portal genel ses API'siyle aynı servisi kullanıcının kısa ömürlü portal anahtarıyla çağırır;
okunuş önizlemesi model çağırmaz; stüdyo yazıya dökmeyi zaman damgalı ister. Oturum ve CSRF portalın kendi kuralı."""
import tomllib

from hisar_core.config import INFRA_DIR
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.inference.domain.catalog import parse
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.services.speech_service import SpeechService
from tests.modules.voice.test_engines import Gateway

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_chat_api import _setup

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.STT_FILE_MAX_BYTES: 10_000, Limit.TTS_INPUT_CHARS: 200}[limit]


def _speech(client, backend="vllm"):
    from apps.portal_api.wiring.voice import get_speech
    gateway = Gateway()
    service = SpeechService(*build_engines(parse(RAW, backend), gateway),
                            load_voices(INFRA_DIR.parent / "catalog" / "voices"), Limits())
    client._transport.app.dependency_overrides[get_speech] = lambda: service
    return gateway


async def test_studio_requires_a_signed_in_member(client):
    _speech(client)
    assert (await client.get("/voice/voices")).status_code == 401


async def test_member_synthesizes_with_the_portal_key_and_turkish_reading(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    gateway = _speech(client)
    assert (await client.get("/voice/availability")).json() == {"stt": True, "tts": True}
    assert [v["id"] for v in (await client.get("/voice/voices")).json()] == ["varsayilan"]
    r = await client.post("/voice/speech", json={"input": "Tutar 15 TL"}, headers=CSRF)
    assert r.status_code == 200 and r.content == b"RIFF"
    key, _, body = gateway.tts
    assert key.startswith("sk-") and body["input"] == "Tutar on beş lira"         # kısa ömürlü portal anahtarı
    assert (await client.post("/voice/speech", json={"input": "x"})).status_code == 403   # CSRF


async def test_preview_and_transcription(client, idp, world):
    await _setup(client, idp, world)
    gateway = _speech(client)
    r = await client.post("/voice/normalize", json={"input": "Saat 09:30'da"}, headers=CSRF)
    assert r.json() == {"spoken": "Saat dokuz otuzda",
                        "changes": [{"start": 5, "end": 13, "original": "09:30'da", "spoken": "dokuz otuzda"}]}
    assert not hasattr(gateway, "tts")
    r = await client.post("/voice/transcriptions", headers=CSRF, files={"file": ("kayit.webm", b"\x1a\x45", "audio/webm")},
                          data={"language": "tr"})
    assert r.status_code == 200 and r.json() == {"text": "merhaba"}
    assert gateway.stt[3] == {"response_format": "verbose_json", "language": "tr"}


async def test_local_backend_reports_unavailable(client, idp, world):
    await _setup(client, idp, world)
    _speech(client, "ollama")
    assert (await client.get("/voice/availability")).json() == {"stt": False, "tts": False}
    r = await client.post("/voice/speech", json={"input": "Merhaba"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "speech_unavailable")
