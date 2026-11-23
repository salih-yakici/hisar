"""Ses › Doğrulama ve kullanım geçmişi (SES S4b): portal yalnızca yetki, biçim ve kişi adı (kurallar
tests/modules/voice/test_watermark_use.py). Doğrulama kurum üyesi; sesin kullanım geçmişi owner/admin; portal
kullanıcısının kimliği e-postayla gösterilir, API anahtarının adı olduğu gibi."""
from hisar_core.identity import Role
from modules.voice.domain.watermark import tenant_code
from modules.voice.ports import Reading, SynthesisEntry
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService
from tests.contracts.inference.fakes import FakeAudioGateway, FakeSpeakerRegistry
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeObjects, FakeSynthesisLog, FakeVoiceStore, FakeWatermarker
from tests.contracts.voice.test_library import Limits as LibraryLimits
from tests.portal_api.api.test_voice_studio_api import RAW, Limits

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


def _wire(client, reading):
    from apps.portal_api.wiring.voice import get_library, get_speech
    from modules.inference.domain.catalog import parse
    from modules.voice.adapters.engines import build_engines
    from tests.modules.voice.test_speech_api import VOICES
    log, store, objects = FakeSynthesisLog(), FakeVoiceStore(), FakeObjects()
    speech = SpeechService(*build_engines(parse(RAW, "vllm"), FakeAudioGateway()), VOICES, Limits(),
                           watermarker=FakeWatermarker(reading), syntheses=log)
    library = VoiceLibraryService(store, objects, SpeakerSync(FakeSpeakerRegistry(), objects), LibraryLimits(), log)
    overrides = client._transport.app.dependency_overrides
    overrides[get_speech] = lambda: speech
    overrides[get_library] = lambda: library
    return log, library


async def test_member_checks_a_file_and_sees_matches_with_people_names(client, idp, world):
    t = await _setup(client, idp, world)
    log, _ = _wire(client, Reading(0.98, tenant_code(t.id), 4_000))
    await log.record(t.id, SynthesisEntry("varsayilan", None, "Varsayılan", "studio", "u-acme", 12, 4_100))
    await log.record(t.id, SynthesisEntry("varsayilan", None, "Varsayılan", "api", "ivr", 12, 3_900))
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/voice/detect", headers=CSRF, files={"file": ("a.mp3", b"ID3", "audio/mpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["watermarked"], body["origin"], body["probability"]) == (True, "tenant", 0.98)
    assert [(m["actor"], m["channel"]) for m in body["matches"]] == [("ivr", "api"), ("u-acme@test", "studio")]
    missing = await client.post("/voice/detect", headers=CSRF, files={"other": ("a.mp3", b"ID3")})
    assert missing.json()["error"]["code"] == "validation_error"
    client.cookies.clear()
    assert (await client.post("/voice/detect", headers=CSRF, files={"file": ("a", b"x")})).status_code == 401


async def test_voice_usage_is_for_admins(client, idp, world):
    t = await _setup(client, idp, world)
    log, library = _wire(client, Reading(0.0, 0, 1))
    voice = (await client.post("/voice/library", json={"name": "Duyuru", "owner_name": "Ayşe"},
                               headers=CSRF)).json()["id"]
    from uuid import UUID
    await log.record(t.id, SynthesisEntry(voice, UUID(voice), "Duyuru", "preview", "u-acme", 7, 2_000))
    r = await client.get(f"/voice/library/{voice}/usage")
    assert r.status_code == 200
    assert [(u["actor"], u["channel"], u["chars"]) for u in r.json()] == [("u-acme@test", "preview", 7)]
    assert (await client.get(f"/voice/library/{voice}/usage", params={"limit": 500})).status_code == 422
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/voice/library/{voice}/usage")).status_code == 403
