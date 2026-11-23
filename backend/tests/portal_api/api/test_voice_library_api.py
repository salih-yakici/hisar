"""Ses kütüphanesi ve rıza sayfası (SES S4a): portal yalnızca yetki ve biçim (kurallar sözleşme testinde,
tests/contracts/voice/test_library.py). Okuma üye, yazma owner/admin; onay başka yönetici; rıza uçları girişsiz, sır
`X-Voice-Consent` başlığında; önizleme yalnızca yönetici."""
from hisar_core.identity import Role
from modules.voice.services.consent_service import ConsentService
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from tests.contracts.inference.fakes import FakeSpeakerRegistry
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeObjects, FakeVoiceStore
from tests.contracts.voice.test_library import Limits, Speech, Tenants, wav

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


def _wire(client):
    from apps.portal_api.wiring.voice import get_consent, get_library
    store, objects, speech = FakeVoiceStore(), FakeObjects(), Speech()
    library = VoiceLibraryService(store, objects, SpeakerSync(FakeSpeakerRegistry(), objects), Limits())
    consent = ConsentService(store, objects, speech, Tenants(), Limits())
    overrides = client._transport.app.dependency_overrides
    overrides[get_library] = lambda: library
    overrides[get_consent] = lambda: consent
    return speech


async def test_admin_flow_member_reads_and_four_eyes(client, idp, world):
    speech = _wire(client)
    t = await _setup(client, idp, world)                                     # yönetici (oluşturan)
    r = await client.post("/voice/library", json={"name": "Duyuru", "owner_name": "Ayşe Yılmaz",
                                                  "allowed_keys": ["acme/ivr"]}, headers=CSRF)
    assert r.status_code == 201 and r.json()["status"] == "draft"
    voice = r.json()["id"]
    link = (await client.post(f"/voice/library/{voice}/invite", headers=CSRF)).json()
    assert link["token"] and link["expires_at"]

    client.cookies.clear()                                                   # ses sahibi: oturum yok
    head = {**CSRF, "X-Voice-Consent": link["token"]}
    assert (await client.get("/voice/consent")).status_code == 404           # başlıksız
    page = (await client.get("/voice/consent", headers=head)).json()
    assert (page["voice_name"], page["owner_name"], page["status"]) == ("Duyuru", "Ayşe Yılmaz", "pending")
    speech.heard = page["phrase"]
    r = await client.post("/voice/consent/phrase", headers=head, files={"file": ("a.wav", wav(4), "audio/wav")})
    assert r.status_code == 200 and r.json()["passed"] is True
    r = await client.post("/voice/consent/sample", headers=head, files={"file": ("s.wav", wav(12), "audio/wav")})
    assert r.status_code == 204
    assert (await client.get("/voice/consent", headers=head)).json()["error"]["code"] == "consent_link_invalid"

    await sign_in(client, idp, claims("u-acme"))
    r = await client.post(f"/voice/library/{voice}/approve", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "four_eyes_required")
    world.add_user(t, "u-yonetici2", role=Role.ADMIN)
    await sign_in(client, idp, claims("u-yonetici2"))
    r = await client.post(f"/voice/library/{voice}/approve", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "approved"

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    listed = (await client.get("/voice/library")).json()
    assert [(v["name"], v["status"], v["consent"]["status"]) for v in listed] == [("Duyuru", "approved", "accepted")]
    for method, path in (("post", "/voice/library"), ("post", f"/voice/library/{voice}/revoke"),
                         ("post", f"/voice/library/{voice}/invite"), ("delete", f"/voice/library/{voice}"),
                         ("post", f"/voice/library/{voice}/preview")):
        body = {"json": {"name": "x", "owner_name": "y"}} if path == "/voice/library" else (
            {"json": {"input": "deneme"}} if path.endswith("preview") else {})
        assert (await getattr(client, method)(path, headers=CSRF, **body)).status_code == 403, path


async def test_library_requires_sign_in_and_consent_decline(client, idp, world):
    _wire(client)
    assert (await client.get("/voice/library")).status_code == 401
    await _setup(client, idp, world)
    voice = (await client.post("/voice/library", json={"name": "Kampanya", "owner_name": "Ali"},
                               headers=CSRF)).json()["id"]
    token = (await client.post(f"/voice/library/{voice}/invite", headers=CSRF)).json()["token"]
    client.cookies.clear()
    r = await client.post("/voice/consent/decline", headers={**CSRF, "X-Voice-Consent": token})
    assert r.status_code == 204
    r = await client.post("/voice/consent/decline", headers={**CSRF, "X-Voice-Consent": "bozuk"})
    assert (r.status_code, r.json()["error"]["code"]) == (404, "consent_link_invalid")
