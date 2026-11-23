"""voice `VoiceLibrary` + `Consent` (ANAYASA §9 sözleşme testi; SES S4a). Aynı testler sahte depoya ve Postgres'e.

Portalın Ses › Kütüphane ekranı ve girişsiz rıza sayfası şuna dayanır: taslak → bağlantı → ses sahibi cümleyi okur
(STT puanı) → örnek kayıt → onay bekliyor → başka yönetici onaylar (dört göz) → askıya al / sürdür → geri çek (örnek ve
rıza kaydı silinir); bağlantı tek kullanımlık, süreli, sırrı tutmayan / başka kurumun bağlantısı aynı hatayla reddedilir;
liste yalnızca o kurumun; sınırda voice_limit_reached; aynı ad voice_exists.
"""
import io
import json
import wave
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.pg_library import PgVoiceStore
from modules.voice.contract import Consent, Transcript, VoiceDraft, VoiceLibrary
from modules.voice.domain.library import MAX_ATTEMPTS, parse_token
from modules.voice.services.consent_service import ConsentService
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from tests.contracts.inference.fakes import FakeSpeakerRegistry
from tests.contracts.voice.fakes import FakeObjects, FakeVoiceStore

LIMITS = {Limit.VOICE_PROFILES_PER_TENANT: 3, Limit.VOICE_SAMPLE_MIN_SECONDS: 8,
          Limit.VOICE_SAMPLE_MAX_SECONDS: 60, Limit.VOICE_CONSENT_LINK_HOURS: 72, Limit.RESOURCE_GROUPS_MAX: 3}


class Limits:
    def __init__(self, seeded: int = 0):
        self.seeded = seeded                     # Postgres'te kurum başına tohum sesi (tests/fixtures/db.py)

    async def get(self, tenant_id, limit):
        return LIMITS[limit] + (self.seeded if limit is Limit.VOICE_PROFILES_PER_TENANT else 0)


async def mine(library, tenant):
    return [v for v in await library.list(tenant) if v.requested_by != "tohum"]


class Speech:
    """Rıza cümlesini yazıya döken STT (gerçeği ses modeli; burada duyulan metin testten)."""
    heard = ""

    async def transcribe(self, caller, request):
        assert (request.language, request.response_format) == ("tr", "json")
        return Transcript(json.dumps({"text": self.heard}).encode(), "application/json")


class Tenants:
    async def tenant_name(self, tenant_id):
        return "Acme"

    async def caller(self, tenant_id):
        return ApiKeyIdentity("sk-rıza", tenant_id, "", None, {"user": "ses-rizasi"})


def wav(seconds: float) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * int(16000 * seconds))
    return buf.getvalue()


@pytest.fixture(params=["sahte", "postgres"])
async def voices(request, app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    store = FakeVoiceStore()
    if request.param == "postgres":
        store = PgVoiceStore(async_sessionmaker(app_engine, expire_on_commit=False), PgAuditLog)
    objects, registry, speech = FakeObjects(), FakeSpeakerRegistry(), Speech()
    library = VoiceLibraryService(store, objects, SpeakerSync(registry, objects),
                                  Limits(1 if request.param == "postgres" else 0))
    consent = ConsentService(store, objects, speech, Tenants(), Limits())
    yield library, consent, speech, objects, registry, a, b, store
    if request.param == "postgres":
        async with app_engine.begin() as c:
            for t in (a, b):
                await c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(t)})
                await c.execute(text("DELETE FROM voice_profiles WHERE tenant_id = :t AND requested_by <> 'tohum'"),
                                {"t": t})


async def _consented(library, consent, speech, tenant, name="Duyuru sesi", actor="ayse"):
    """Taslak → bağlantı → cümle doğrulandı → örnek kayıt → onay bekliyor."""
    voice = await library.create(tenant, VoiceDraft(name, "Ayşe Yılmaz"), actor)
    link = await library.invite(tenant, voice.id, actor)
    view = await consent.view(link.token)
    speech.heard = view.phrase.upper().replace(":", ".")          # büyük harf ve noktalama sayılmaz
    assert (await consent.verify(link.token, wav(4))).passed
    await consent.complete(link.token, wav(12))
    return voice, link


async def test_full_flow_with_four_eyes_suspend_and_revoke(voices):
    library, consent, speech, objects, registry, a, _, store = voices
    lib: VoiceLibrary = library
    voice = await lib.create(a, VoiceDraft("  Duyuru   sesi ", " Ayşe Yılmaz ", allowed_keys=(" acme/ivr ", "")), "ayse")
    assert (voice.name, voice.owner_name, voice.allowed_keys, voice.status) == (
        "Duyuru sesi", "Ayşe Yılmaz", ("acme/ivr",), "draft")
    link = await lib.invite(a, voice.id, "ayse")
    assert link.expires_at - datetime.now(UTC) > timedelta(hours=71)
    c: Consent = consent
    view = await c.view(link.token)
    assert (view.tenant_name, view.voice_name, view.owner_name, view.status) == ("Acme", "Duyuru sesi",
                                                                                "Ayşe Yılmaz", "pending")
    assert view.phrase.startswith("Sesimin kopyalanmasına izin veriyorum") and view.attempts_left == MAX_ATTEMPTS
    speech.heard = "başka bir şey"
    failed = await c.verify(link.token, wav(4))
    assert (failed.passed, failed.attempts_left) == (False, MAX_ATTEMPTS - 1)
    with pytest.raises(AppError) as e:
        await c.complete(link.token, wav(12))                  # cümle doğrulanmadan örnek yok
    assert e.value.code == "phrase_not_verified"
    speech.heard = view.phrase.lower()
    assert (await c.verify(link.token, wav(4))).passed
    for bad in (wav(3), wav(61), b"not a wav"):
        with pytest.raises(AppError) as e:
            await c.complete(link.token, bad)
        assert e.value.code == "voice_sample_invalid"
    await c.complete(link.token, wav(12))
    pending = await lib.get(a, voice.id)
    assert (pending.status, pending.consent.status, round(pending.sample_seconds)) == ("approval_pending",
                                                                                      "accepted", 12)
    with pytest.raises(AppError) as e:
        await c.view(link.token)                               # bağlantı kullanıldı
    assert e.value.code == "consent_link_invalid"
    with pytest.raises(AppError) as e:
        await lib.approve(a, voice.id, "ayse")                 # oluşturan onaylayamaz
    assert e.value.code == "four_eyes_required"
    approved = await lib.approve(a, voice.id, "mehmet")
    assert (approved.status, approved.approved_by) == ("approved", "mehmet")
    assert [r.profile.id for r in await store.approved(a)] == [voice.id]
    assert (await lib.suspend(a, voice.id, "mehmet")).status == "suspended"
    assert (await lib.resume(a, voice.id, "ayse")).status == "approved"
    record = await store.record(a, voice.id)
    await SpeakerSync(registry, objects).ensure(record.engine_voice, record.sample_key, voice.id)
    assert record.engine_voice in registry.voices and len(objects.data) == 2      # örnek + rıza kaydı
    with pytest.raises(AppError) as e:
        await lib.delete(a, voice.id, "ayse")                  # onaylı ses silinmez, geri çekilir
    assert e.value.code == "invalid_voice_state"
    revoked = await lib.revoke(a, voice.id, "ayse")
    assert revoked.status == "revoked" and revoked.revoked_at is not None
    assert objects.data == {} and registry.voices == {}        # örnek, rıza kaydı ve modeldeki ad gitti
    assert (await store.record(a, voice.id)).sample_key is None
    assert await store.approved(a) == []
    for call in (lib.approve(a, voice.id, "mehmet"), lib.resume(a, voice.id, "mehmet"), lib.invite(a, voice.id, "x")):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == "invalid_voice_state"
    await lib.delete(a, voice.id, "ayse")
    assert await mine(lib, a) == []


async def test_isolation_names_and_limit(voices):
    library, consent, speech, _, _, a, b, _ = voices
    voice = await library.create(a, VoiceDraft("Duyuru", "Ayşe"), "ayse")
    with pytest.raises(AppError) as e:
        await library.create(a, VoiceDraft("DUYURU", "Başkası"), "ayse")
    assert e.value.code == "voice_exists"
    assert await library.create(b, VoiceDraft("Duyuru", "Ali"), "ali")          # başka kurumda serbest
    assert [v.name for v in await mine(library, a)] == ["Duyuru"]
    for call in (library.get(b, voice.id), library.invite(b, voice.id, "ali"), library.revoke(b, voice.id, "ali"),
                 library.update(b, voice.id, VoiceDraft("x", "y"), "ali")):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == "not_found"
    for bad in (VoiceDraft("", "Ayşe"), VoiceDraft("Ad", " "), VoiceDraft("x" * 61, "Ayşe"),
                VoiceDraft("Ad", "Ayşe", allowed_keys=tuple(f"k{i}" for i in range(21)))):
        with pytest.raises(AppError) as e:
            await library.create(a, bad, "ayse")
        assert e.value.code == "validation_error"
    await library.create(a, VoiceDraft("İkinci", "Ayşe"), "ayse")
    await library.create(a, VoiceDraft("Üçüncü", "Ayşe"), "ayse")
    with pytest.raises(AppError) as e:
        await library.create(a, VoiceDraft("Dördüncü", "Ayşe"), "ayse")
    assert e.value.code == "voice_limit_reached"
    renamed = await library.update(a, voice.id, VoiceDraft("Kampanya", "Ayşe Y.", "IVR", ("acme/ivr",)), "ayse")
    assert (renamed.name, renamed.description, renamed.allowed_keys) == ("Kampanya", "IVR", ("acme/ivr",))


async def test_links_are_single_use_scoped_and_expire(voices):
    library, consent, speech, _, _, a, b, store = voices
    voice = await library.create(a, VoiceDraft("Duyuru", "Ayşe"), "ayse")
    first = await library.invite(a, voice.id, "ayse")
    second = await library.invite(a, voice.id, "ayse")         # yeni bağlantı öncekini geçersiz kılar
    assert (await consent.view(second.token)).status == "pending"
    tenant, consent_id, _ = parse_token(second.token)
    forged = (await library.invite(b, (await library.create(b, VoiceDraft("B", "Ali"), "ali")).id, "ali")).token
    _, _, other_secret = parse_token(forged)
    for token in (first.token, "bozuk", second.token[:-4] + "AAAA", forged[:22] + second.token[22:]):
        with pytest.raises(AppError) as e:
            await consent.view(token)
        assert e.value.code == "consent_link_invalid"
    speech.heard = "yanlış"
    for _ in range(MAX_ATTEMPTS):
        await consent.verify(second.token, wav(3))
    with pytest.raises(AppError) as e:
        await consent.view(second.token)                       # deneme hakkı bitti
    assert e.value.code == "consent_link_invalid"
    third = await library.invite(a, voice.id, "ayse")
    await consent.decline(third.token)
    declined = await library.get(a, voice.id)
    assert (declined.status, declined.consent.status) == ("draft", "declined")
    with pytest.raises(AppError) as e:
        await consent.view(third.token)
    assert e.value.code == "consent_link_invalid"
    late = ConsentService(store, FakeObjects(), speech, Tenants(), Limits(),
                          clock=lambda: datetime.now(UTC) + timedelta(hours=73))
    fourth = await library.invite(a, voice.id, "ayse")
    with pytest.raises(AppError) as e:
        await late.view(fourth.token)                          # süresi doldu
    assert e.value.code == "consent_link_invalid"
    assert tenant == a and consent_id and other_secret


async def test_revoking_while_awaiting_approval_closes_the_link_and_media(voices):
    library, consent, speech, objects, _, a, _, _ = voices
    voice, link = await _consented(library, consent, speech, a)
    assert len(objects.data) == 2
    await library.revoke(a, voice.id, "mehmet")
    assert objects.data == {}
    assert replace(await library.get(a, voice.id), updated_at=None).status == "revoked"


async def test_access_groups_are_set_by_tenant_and_validated(voices):
    """YT3 K9: kullanır grupları; boş = herkes; biçim ve `resource_groups_max`; başka kurumun sesi not_found."""
    library, _, _, _, _, a, b, _ = voices
    voice = await library.create(a, VoiceDraft("Erişim", "Ayşe"), "ayse")
    assert voice.allowed_groups == ()
    updated = await library.set_access(a, voice.id, ["departman/finans", "satis", "satis"], "ayse")
    assert updated.allowed_groups == ("departman/finans", "satis")
    assert (await library.get(a, voice.id)).allowed_groups == ("departman/finans", "satis")
    for bad in (["Büyük Harf"], ["a", "b", "c", "d"]):
        with pytest.raises(AppError) as e:
            await library.set_access(a, voice.id, bad, "ayse")
        assert e.value.code == "validation_error"
    with pytest.raises(AppError) as e:
        await library.set_access(b, voice.id, ["satis"], "ali")
    assert e.value.code == "not_found"
    assert (await library.set_access(a, voice.id, [], "ayse")).allowed_groups == ()
