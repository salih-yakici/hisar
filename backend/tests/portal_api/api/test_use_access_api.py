"""YT3 K9 HTTP sözleşmesi: kurulu ajan, bağlantı ve sesin kullanır grupları. Erişimi yalnızca modül izni değiştirir
(`marketplace.manage`, `connections.manage`, `voice.library.manage`); başka kurumun kaydı 404; değişiklik denetim
kaydında (`<tür>.access`). Ses kütüphanesinde kişi yalnızca kullanabildiği sesleri görür (diğerine 404); sesli görüşme
asistanın sesi kişiye açık değilse açılmaz (`voice_not_allowed`, varsayılan sese düşülmez)."""
from hisar_core.identity import Role
from modules.voice.services.library_service import VoiceLibraryService
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService
from tests.contracts.inference.fakes import FakeSpeakerRegistry
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeObjects, FakeVoiceStore
from tests.contracts.voice.test_library import Limits as VoiceLimits

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_marketplace_api import _publish
from .test_mcp_api import _connect
from .test_voice_agent_api import VOICE
from .test_voice_agent_api import _wire as _wire_agent


def _audit(world, action):
    return [d for _, a, _, d in world.audit if a == action]


async def test_connection_access_needs_module_permission_and_is_tenant_scoped(client, idp, world):
    t = await _setup(client, idp, world)
    conn = await _connect(client)
    url = f"/mcp/connections/{conn['id']}/access"
    r = await client.put(url, json={"allowed_groups": ["departman/finans", "satis"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["allowed_groups"] == ["departman/finans", "satis"]
    assert [c["allowed_groups"] for c in (await client.get("/mcp/connections")).json()] == [
        ["departman/finans", "satis"]]
    assert _audit(world, "connection.access")[-1]["groups"] == ["departman/finans", "satis"]
    r = await client.put(url, json={"allowed_groups": ["Büyük Harf"]}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    world.resource_groups_max = 1
    r = await client.put(url, json={"allowed_groups": ["a", "b"]}, headers=CSRF)
    assert r.status_code == 422

    world.add_user(t, "u-uye", role=Role.MEMBER, groups=("satis",))
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put(url, json={"allowed_groups": []}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")

    await _setup(client, idp, world, slug="globex")
    r = await client.put(url, json={"allowed_groups": []}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")


async def test_installation_access_needs_module_permission_and_is_tenant_scoped(client, idp, world, market):
    t = await _setup(client, idp, world)
    _publish(market[0])
    r = await client.post("/marketplace/installations",
                          json={"package": "ornek", "slug": "destek", "config": {"ton": "resmi"}}, headers=CSRF)
    assert r.status_code == 201 and r.json()["allowed_groups"] == []
    r = await client.put("/marketplace/installations/destek/access", json={"allowed_groups": ["destek"]},
                         headers=CSRF)
    assert r.status_code == 200 and r.json()["allowed_groups"] == ["destek"]
    assert market[0].audit[-1][1] == "installation.access"           # (kurum, eylem, kayıt, ayrıntı)
    assert (await client.get("/marketplace/installations/destek")).json()["allowed_groups"] == ["destek"]

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put("/marketplace/installations/destek/access", json={"allowed_groups": []}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")

    await _setup(client, idp, world, slug="globex")
    r = await client.put("/marketplace/installations/destek/access", json={"allowed_groups": []}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")


def _wire_voice(client):
    from apps.portal_api.wiring.voice import get_library, get_speech
    store, objects = FakeVoiceStore(), FakeObjects()
    library = VoiceLibraryService(store, objects, SpeakerSync(FakeSpeakerRegistry(), objects), VoiceLimits())
    speech = SpeechService(None, None, [], VoiceLimits(), library=store)     # kural gerçek, model yok
    overrides = client._transport.app.dependency_overrides
    overrides[get_library] = lambda: library
    overrides[get_speech] = lambda: speech
    return store


async def test_voice_access_hides_voice_from_outsiders_and_blocks_voice_call(client, idp, world):
    _wire_voice(client)
    _wire_agent(client, world)
    t = await _setup(client, idp, world)
    voice = (await client.post("/voice/library", json={"name": "Finans sesi", "owner_name": "Ayşe"},
                               headers=CSRF)).json()
    r = await client.put(f"/voice/library/{voice['id']}/access", json={"allowed_groups": ["finans"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["allowed_groups"] == ["finans"]
    assert (await client.get("/voice/library")).json()[0]["id"] == voice["id"]      # yönetici hepsini görür
    body = {"name": "Finans sesli", "definition": {"model": "strong", "system_prompt": "Destek.", "tools": [],
                                                    "voice": {**VOICE, "voice": voice["id"]}}}
    a = (await client.post("/assistants", json=body, headers=CSRF)).json()
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "v1"}, headers=CSRF)).status_code == 200

    world.add_user(t, "u-satis", role=Role.MEMBER, groups=("satis",))
    await sign_in(client, idp, claims("u-satis"))
    assert (await client.get("/voice/library")).json() == []
    assert (await client.get(f"/voice/library/{voice['id']}")).status_code == 404
    r = await client.put(f"/voice/library/{voice['id']}/access", json={"allowed_groups": []}, headers=CSRF)
    assert r.status_code == 403
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert (r.status_code, r.json()["error"]["code"]) == (403, "voice_not_allowed")

    world.add_user(t, "u-finans", role=Role.MEMBER, groups=("finans/muhasebe",))
    await sign_in(client, idp, claims("u-finans"))
    assert [v["id"] for v in (await client.get("/voice/library")).json()] == [voice["id"]]
    assert (await client.get(f"/voice/library/{voice['id']}")).status_code == 200
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert r.status_code == 200, r.text

    await _setup(client, idp, world, slug="globex")
    r = await client.put(f"/voice/library/{voice['id']}/access", json={"allowed_groups": []}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
