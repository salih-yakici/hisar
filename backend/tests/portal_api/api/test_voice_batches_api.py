"""Ses › Toplu (SES S5): portal yalnızca yetki, biçim ve kişi adı (kurallar sözleşme testinde). Üye okur ve iş açar;
kayıt ekleme, başlatma, iptal ve silme işi açan ya da yönetici; başlatınca iş kişi adına basılan anahtarla şifrelenir."""
import json
from uuid import UUID

from hisar_core.crypto import LocalCrypto
from hisar_core.identity import Role
from hisar_core.secretbox import SecretBox
from modules.voice.ports import ItemResult
from modules.voice.services.batch_service import BatchService
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeBatchStore, FakeJobs, FakeObjects
from tests.contracts.voice.test_batches import ZONES, Limits

from .conftest import CSRF, sign_in
from .test_chat_api import _setup

BOX = SecretBox("d" * 32)
CRYPTO = LocalCrypto(BOX)          # servisler asenkron Crypto portunu alır (SG F1.7)


def _wire(client, objects=None):
    from apps.portal_api.wiring.voice import get_batches, get_voice_limits
    store, objects = FakeBatchStore(FakeJobs()), objects or FakeObjects()
    client._transport.app.dependency_overrides[get_batches] = lambda: BatchService(store, objects, Limits(), CRYPTO, ZONES)
    client._transport.app.dependency_overrides[get_voice_limits] = lambda: Limits()     # dosya sınırı (DB'ye gitmez)
    return store


async def test_member_creates_and_runs_own_batch_others_read_only(client, idp, world):
    store = _wire(client)
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/voice/batches", headers=CSRF, json={"name": "Ekim", "night": False})
    assert r.status_code == 201 and r.json()["mine"] is True
    bid = r.json()["id"]
    f = await client.post(f"/voice/batches/{bid}/files", headers=CSRF, files={"file": ("a.wav", b"RIFF", "audio/wav")})
    assert f.status_code == 201, f.text
    s = await client.post(f"/voice/batches/{bid}/start", headers=CSRF)
    assert s.status_code == 200, s.text
    assert s.json()["status"] == "queued" and BOX.open(await store.sealed_key(t.id, UUID(bid)), bid)
    listed = (await client.get("/voice/batches")).json()
    assert [(b["created_by"], b["mine"]) for b in listed] == [("u-uye@test", True)]

    world.add_user(t, "u-baska", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-baska"))
    detail = (await client.get(f"/voice/batches/{bid}")).json()
    assert detail["mine"] is False and detail["created_by"] == "u-uye@test" and len(detail["items"]) == 1
    assert (await client.post(f"/voice/batches/{bid}/cancel", headers=CSRF)).status_code == 403
    assert (await client.get(f"/voice/batches/{bid}/results.csv")).status_code == 200

    await sign_in(client, idp, claims("u-acme"))                         # yönetici
    assert (await client.post(f"/voice/batches/{bid}/cancel", headers=CSRF)).json()["status"] == "canceled"
    assert (await client.delete(f"/voice/batches/{bid}", headers=CSRF)).status_code == 204
    client.cookies.clear()
    assert (await client.get("/voice/batches")).status_code == 401


async def _transcribed(client, store, objects, tenant_id, stored: dict) -> str:
    """Bir kayıtlı iş açar ve kaydın saklı dökümünü `stored` yapar; dökümün yolunu döner."""
    bid = (await client.post("/voice/batches", headers=CSRF, json={"name": "Kasım", "night": False})).json()["id"]
    item = (await client.post(f"/voice/batches/{bid}/files", headers=CSRF,
                              files={"file": ("a.wav", b"RIFF", "audio/wav")})).json()["id"]
    objects.data["dokum"] = json.dumps(stored).encode()
    await store.finish_item(tenant_id, UUID(item), ItemResult("done", transcript_key="dokum"))
    return f"/voice/batches/{bid}/items/{item}/transcript"


async def test_transcript_returns_text_duration_and_segments_only(client, idp, world):
    objects = FakeObjects()
    store = _wire(client, objects)
    t = await _setup(client, idp, world)
    segment = {"id": 0, "start": 0.0, "end": 1.5, "text": "Merhaba"}
    url = await _transcribed(client, store, objects, t.id, {"text": "Merhaba", "duration": 1.5, "language": "tr",
                                                             "segments": [{**segment, "seek": 0, "tokens": [1]}]})
    r = await client.get(url)
    assert r.status_code == 200, r.text
    assert r.json() == {"text": "Merhaba", "duration": 1.5, "segments": [segment]}       # ek alanlar portalda düşer


async def test_transcript_without_duration_and_segments_keys_returns_null(client, idp, world):
    objects = FakeObjects()
    store = _wire(client, objects)
    t = await _setup(client, idp, world)
    r = await client.get(await _transcribed(client, store, objects, t.id, {"text": "Merhaba"}))
    assert r.status_code == 200, r.text
    assert r.json()["duration"] is None and r.json()["segments"] is None


async def test_transcript_needs_sign_in_and_hides_other_tenant(client, idp, world):
    objects = FakeObjects()
    store = _wire(client, objects)
    t = await _setup(client, idp, world)
    url = await _transcribed(client, store, objects, t.id, {"text": "Merhaba"})
    await _setup(client, idp, world, slug="globex")
    r = await client.get(url)
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    client.cookies.clear()
    assert (await client.get(url)).status_code == 401
