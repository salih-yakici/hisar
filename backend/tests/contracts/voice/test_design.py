"""voice `VoiceDesign` (ANAYASA §9 sözleşme testi; SES ses tasarlama). Aynı testler sahte depoya ve Postgres'e.

Ses › Kütüphane'deki "Ses tasarla" şuna dayanır: aday üret (model rastgele ses; kurumun anahtarıyla, filigranlı) →
dinle → birini seç, ad ve tını ver → ses kurum sesi olur (tasarlanmış, rıza yok) ve onay bekler; oluşturan
onaylayamaz (dört göz); saatlik aday sınırı; süresi dolan aday seçilemez ve temizlenir; seçilmeyen silinir.
"""
import io
import wave
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.contract import AudioStream
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.pg_library import PgDesignCandidates, PgVoiceStore
from modules.voice.contract import VoiceDraft
from modules.voice.services.design_service import DesignRetention, DesignService
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from tests.contracts.inference.fakes import FakeSpeakerRegistry
from tests.contracts.voice.fakes import FakeDesignCandidates, FakeObjects, FakeVoiceStore

LIMITS = {Limit.VOICE_DESIGN_CANDIDATES_PER_HOUR: 4, Limit.VOICE_PROFILES_PER_TENANT: 50}


class Limits:
    async def get(self, tenant_id, limit):
        return LIMITS[limit]


def wav(seconds: float) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(b"\0\0" * int(48000 * seconds))
    return buf.getvalue()


class Speech:
    def __init__(self):
        self.calls = []

    async def synthesize(self, caller, request, preview=False):
        self.calls.append((caller.key, request.voice, preview))
        self.instructions = request.instructions

        async def chunks():
            yield wav(10)

        async def close():
            pass
        return AudioStream("audio/wav", chunks(), close)


@pytest.fixture(params=["sahte", "postgres"])
async def env(request, app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    objects, speech, clock = FakeObjects(), Speech(), {"now": datetime.now(UTC)}
    sessions = None
    if request.param == "sahte":
        store, candidates = FakeVoiceStore(), FakeDesignCandidates()
    else:
        sessions = async_sessionmaker(app_engine, expire_on_commit=False)
        store, candidates = PgVoiceStore(sessions, PgAuditLog), PgDesignCandidates(sessions)
    design = DesignService(speech, objects, candidates, store, Limits(), clock=lambda: clock["now"])
    library = VoiceLibraryService(store, objects, SpeakerSync(FakeSpeakerRegistry(), objects), Limits())
    yield {"design": design, "library": library, "objects": objects, "speech": speech, "a": a, "b": b,
           "candidates": candidates, "clock": clock, "sessions": sessions}
    if sessions is not None:
        for t in (a, b):
            async with tenant_session(sessions, t) as s:
                await s.execute(text("DELETE FROM voice_profiles WHERE tenant_id = :t AND requested_by <> 'tohum'"),
                                {"t": t})
                await s.execute(text("DELETE FROM voice_design_candidates WHERE tenant_id = :t "
                                     "AND created_by <> 'tohum'"), {"t": t})


def caller(tenant):
    return ApiKeyIdentity("sk-portal", tenant, "team", None, {"user": "ayse"})


async def test_candidates_pick_create_and_four_eyes(env):
    design, library, a = env["design"], env["library"], env["a"]
    made = await design.candidates(caller(a), "ayse", 3)
    assert len(made) == 3 and all(c.seconds == pytest.approx(10) for c in made)
    assert env["speech"].calls[0] == ("sk-portal", "varsayilan", True)          # kurumun anahtarıyla, filigranlı
    assert (await design.candidate_audio(a, made[1].id))[:4] == b"RIFF"
    voice = await design.create(a, made[1].id, VoiceDraft("Kurum Selin", "", "Çağrı karşılama", ("ivr",)), "kadin",
                                "ayse")
    assert (voice.kind, voice.gender, voice.status, voice.owner_name) == ("designed", "kadin", "approval_pending",
                                                                          "Yapay ses")
    assert voice.sample_seconds == pytest.approx(10) and voice.consent is None
    record = await library._store.record(a, voice.id)
    assert record.engine_voice.startswith("hv") and env["objects"].data[record.sample_key][:4] == b"RIFF"
    assert not any(k.endswith(f"{made[1].id}.wav") for k in env["objects"].data)   # seçilen aday taşındı
    with pytest.raises(AppError) as err:
        await design.candidate_audio(a, made[1].id)
    assert err.value.status == 404
    with pytest.raises(AppError, match="four_eyes_required"):
        await library.approve(a, voice.id, "ayse")
    assert (await library.approve(a, voice.id, "mehmet")).status == "approved"
    with pytest.raises(AppError):
        await design.candidate_audio(env["b"], made[0].id)                    # başka kurum görmez


async def test_limits_validation_and_expiry(env):
    design, a = env["design"], env["a"]
    first = await design.candidates(caller(a), "ayse", 3)
    with pytest.raises(AppError) as err:
        await design.candidates(caller(a), "ayse", 2)
    assert (err.value.code, err.value.status) == ("design_limit", 429)
    with pytest.raises(AppError, match="validation_error"):
        await design.create(a, first[0].id, VoiceDraft("Ad", "", ""), "cocuk", "ayse")
    with pytest.raises(AppError, match="validation_error"):
        await design.create(a, first[0].id, VoiceDraft("", "", ""), "erkek", "ayse")
    env["clock"]["now"] = datetime.now(UTC) + timedelta(hours=2)                # süresi doldu
    with pytest.raises(AppError) as err:
        await design.create(a, first[0].id, VoiceDraft("Geç", "", ""), "erkek", "ayse")
    assert err.value.status == 404


async def test_retention_removes_old_candidates(env):
    design, a = env["design"], env["a"]
    await design.candidates(caller(a), "ayse", 2)
    if env["sessions"] is not None:
        async with tenant_session(env["sessions"], a) as s:
            await s.execute(text("UPDATE voice_design_candidates SET created_at = now() - interval '2 hours' "
                                 "WHERE tenant_id = :t AND created_by = 'ayse'"), {"t": a})
        later = datetime.now(UTC)
    else:
        later = datetime.now(UTC) + timedelta(hours=2)

    class Directory:
        async def tenant_ids(self):
            return [a]
    assert await DesignRetention(Directory(), env["candidates"], env["objects"], clock=lambda: later).run() == 2
    assert not any("/design/" in k for k in env["objects"].data)


async def test_optional_prompt_goes_to_the_model_as_instructions(env):
    await env["design"].candidates(caller(env["a"]), "ayse", 1, "  Otuzlu yaşlarda,   sıcak bir kadın sesi ")
    assert env["speech"].instructions == "Otuzlu yaşlarda, sıcak bir kadın sesi"
    await env["design"].candidates(caller(env["a"]), "ayse", 1, "   ")
    assert env["speech"].instructions is None
