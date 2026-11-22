"""Genel API'de toplu transkripsiyon (SES S5): anahtar uçta, kurallar serviste (sözleşme testi). Anahtar yalnızca kendi
açtığı işleri görür; başlatınca işin anahtarı bu anahtar olur (şifreli); sonuçlar CSV; sırlar yoksa 503."""
import uuid

from hisar_core.crypto import LocalCrypto
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox
from modules.platform.contract import ApiKeyIdentity
from modules.voice.services.batch_service import BatchService
from tests.contracts.voice.fakes import FakeBatchStore, FakeJobs, FakeObjects
from tests.contracts.voice.test_batches import ZONES
from tests.modules.voice.test_speech_api import AUTH, T, _client

BOX = SecretBox("c" * 32)
CRYPTO = LocalCrypto(BOX)          # servisler asenkron Crypto portunu alır (SG F1.7)
OTHER = ApiKeyIdentity("sk-diger", T, "team-1", "acme/web", {})


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.VOICE_BATCHES_PER_TENANT: 5, Limit.VOICE_BATCH_FILES_MAX: 3, Limit.STT_FILE_MAX_BYTES: 1000,
                Limit.VOICE_BATCH_WINDOW_START: 22, Limit.VOICE_BATCH_WINDOW_END: 6}[limit]


def _wired():
    client, _ = _client()
    app = client._transport.app
    store, jobs = FakeBatchStore(FakeJobs()), None
    app.state.batches = BatchService(store, FakeObjects(), Limits(), CRYPTO, ZONES)
    keys = app.state.api_keys

    async def authenticate(key):
        return OTHER if key == "sk-diger" else await type(keys).authenticate(keys, key)
    app.state.api_keys.authenticate = authenticate
    return client, store, jobs


async def test_flow_and_ownership():
    client, store, _ = _wired()
    other = {"authorization": "Bearer sk-diger"}
    async with client as c:
        r = await c.post("/v1/audio/batches", headers=AUTH, json={"name": "Ekim", "questions": ["İptal mi?"]})
        assert r.status_code == 201 and r.json()["status"] == "draft" and r.json()["created_by"] == "uygulama"
        bid = r.json()["id"]
        f = await c.post(f"/v1/audio/batches/{bid}/files", headers=AUTH,
                         files={"file": ("../a.wav", b"RIFF", "audio/wav")})
        assert f.status_code == 201 and f.json()["filename"] == "a.wav"
        assert (await c.get(f"/v1/audio/batches/{bid}", headers=other)).status_code == 404   # başkasının işi
        assert (await c.get("/v1/audio/batches", headers=other)).json() == []
        started = await c.post(f"/v1/audio/batches/{bid}/start", headers=AUTH)
        assert started.json()["status"] == "queued"
        assert BOX.open(await store.sealed_key(T, uuid.UUID(bid)), bid) == "sk-kurum"
        detail = (await c.get(f"/v1/audio/batches/{bid}", headers=AUTH)).json()
        assert detail["files"] == 1 and detail["items"][0]["status"] == "pending"
        csv = await c.get(f"/v1/audio/batches/{bid}/results.csv", headers=AUTH)
        assert csv.headers["content-type"].startswith("text/csv") and "dosya,durum" in csv.text
        assert "İptal mi?" in csv.text
        assert (await c.get(f"/v1/audio/batches/{bid}/items/{detail['items'][0]['id']}/transcript",
                            headers=AUTH)).status_code == 404                                 # işlenmedi
        assert (await c.post(f"/v1/audio/batches/{bid}/cancel", headers=AUTH)).json()["status"] == "canceled"
        assert (await c.delete(f"/v1/audio/batches/{bid}", headers=AUTH)).status_code == 204
        big = await c.post(f"/v1/audio/batches/{bid}/files", headers=AUTH, files={"file": ("b.wav", b"x" * 70_000)})
        assert big.status_code == 404                                                         # silindi


async def test_closed_without_secrets():
    client, _ = _client()
    async with client as c:
        r = await c.post("/v1/audio/batches", headers=AUTH, json={"name": "Ekim"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "queue_unavailable")
