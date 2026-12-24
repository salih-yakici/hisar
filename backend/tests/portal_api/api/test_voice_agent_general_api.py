"""Genel sohbet bileti (GSA adım 3): `POST /voice/agent/sessions` `general: true` ile. Hedef tam biri (`assistant_id`
ya da `general: true`; öteki her biçim 422); izin `voice.use` (erişim haritası) ve sohbet izni (görünüm); ret dallarında
Redis'e bilet yazılmaz, yanıtta anahtar yok; bilette kurum çağıranın kurumu. Kararların birim testleri
`unit/test_voice_ticket_service.py`'de."""
from dataclasses import replace

from hisar_core.identity import Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.studio.contract import GENERAL_SLUG, GeneralAssistantSettings, GeneralAssistantSetup
from modules.voice.contract import CALL_VOICE
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_voice_agent_api import Limits, PublishedCatalog, _assistant, _wire

GENERAL = {"general": True}


class GeneralCatalog(PublishedCatalog):
    """Genel asistanın kurum ayarı (`AssistantCatalog.general_settings`); kurum başına sorulan kimlikler tutulur."""

    def __init__(self, world, settings: GeneralAssistantSettings):
        super().__init__(world)
        self.settings, self.asked = settings, []

    async def general_settings(self, tenant_id):
        self.asked.append(tenant_id)
        return GeneralAssistantSetup(self.settings)


def _wire_general(client, world, settings=None, limits=None):
    from apps.portal_api.wiring.voice import get_assistant_catalog
    tickets = _wire(client, world, limits)
    catalog = GeneralCatalog(world, settings or GeneralAssistantSettings(voice_call=True))
    client._transport.app.dependency_overrides[get_assistant_catalog] = lambda: catalog
    return tickets, catalog


def _no_ticket(r, tickets):
    assert tickets.saved == {} and "sk-" not in r.text and "token" not in r.json()


async def test_general_ticket_targets_the_general_assistant_of_the_callers_tenant(client, idp, world):
    tickets, catalog = _wire_general(client, world, limits=Limits(voice_call_max_minutes=30))
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/voice/agent/sessions", headers=CSRF, json=GENERAL)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "key" not in body and body["path"] == "/voice-agent/ws"
    payload, ttl = tickets.saved[body["token"]]
    assert ttl == 60 and payload["tenant_id"] == str(t.id) and catalog.asked == [t.id]
    assert payload["assistant"] == GENERAL_SLUG and payload["assistant_version"] is None and "outcome" not in payload
    assert payload["key"].startswith("sk-chat-") and payload["voice"]["voice"] == CALL_VOICE   # GSS: Duru
    # süre tavanı: varsayılan ses kanalının 10 dakikası, kurum üst süresi (30) bunu büyütmez
    assert payload["voice"]["max_minutes"] == 10

    other = await _setup(client, idp, world, slug="globex")      # öteki kurumun kişisi kendi kurumunun biletini alır
    r = await client.post("/voice/agent/sessions", headers=CSRF, json=GENERAL)
    assert r.status_code == 200, r.text
    assert tickets.saved[r.json()["token"]][0]["tenant_id"] == str(other.id) and catalog.asked[-1] == other.id


async def test_general_ticket_is_capped_by_the_tenant_maximum(client, idp, world):
    tickets, _ = _wire_general(client, world, limits=Limits(voice_call_max_minutes=4))
    await _setup(client, idp, world)
    r = await client.post("/voice/agent/sessions", headers=CSRF, json=GENERAL)
    assert r.status_code == 200, r.text
    assert tickets.saved[r.json()["token"]][0]["voice"]["max_minutes"] == 4


async def test_target_must_be_exactly_one(client, idp, world):
    """Tam biri: ikisi birden, hiçbiri, `general: false` (tek başına ya da asistanla) ve `general: null` 422."""
    tickets, _ = _wire_general(client, world)
    await _setup(client, idp, world)
    a = await _assistant(client)
    for body in ({"assistant_id": a["id"], "general": True}, {}, {"general": False},
                 {"general": False, "assistant_id": a["id"]}, {"general": None}, {"general": "true"}):
        r = await client.post("/voice/agent/sessions", headers=CSRF, json=body)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), body
        _no_ticket(r, tickets)
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert r.status_code == 200, r.text                                # asistan yolu değişmez


async def test_without_voice_use_both_targets_are_403(client, idp, world):
    tickets, catalog = _wire_general(client, world)
    t = await _setup(client, idp, world)
    a = await _assistant(client)
    world.add_user(t, "u-sessiz", role=Role.MEMBER)
    u = world.users[t.id]["u-sessiz"]
    world.users[t.id]["u-sessiz"] = replace(u, permissions=permissions_for_role("member") - {Perm.VOICE_USE.value})
    await sign_in(client, idp, claims("u-sessiz"))
    for body in (GENERAL, {"assistant_id": a["id"]}):
        r = await client.post("/voice/agent/sessions", headers=CSRF, json=body)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
        _no_ticket(r, tickets)
    assert catalog.asked == []                                          # ayar okunmadan reddedilir


async def test_without_chat_use_the_general_ticket_is_403(client, idp, world):
    """security şartı 1: `voice.use` olup sohbet izni olmayan rol genel sohbetle sesli görüşemez."""
    tickets, catalog = _wire_general(client, world)
    t = await _setup(client, idp, world)
    world.add_user(t, "u-yazisiz", role=Role.MEMBER)
    u = world.users[t.id]["u-yazisiz"]
    world.users[t.id]["u-yazisiz"] = replace(u, permissions=permissions_for_role("member") - {Perm.CHAT_USE.value})
    await sign_in(client, idp, claims("u-yazisiz"))
    r = await client.post("/voice/agent/sessions", headers=CSRF, json=GENERAL)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    _no_ticket(r, tickets)
    assert catalog.asked == []


async def test_other_tenants_assistant_is_not_found(client, idp, world):
    tickets, _ = _wire_general(client, world)
    await _setup(client, idp, world)
    a = await _assistant(client)
    await _setup(client, idp, world, slug="globex")
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert (r.status_code, r.json()["error"]["code"]) == (404, "assistant_not_found")
    _no_ticket(r, tickets)


async def test_general_refusals_write_no_ticket(client, idp, world):
    """Genel asistan kurumda kapalı 403, `voice_call` kapalı 409 (varsayılan); ikisinde de bilet ve anahtar yok."""
    for settings, expected in ((GeneralAssistantSettings(enabled=False, voice_call=True),
                                (403, "general_assistant_disabled")),
                               (GeneralAssistantSettings(), (409, "voice_channel_off"))):
        client.cookies.clear()
        tickets, _ = _wire_general(client, world, settings)
        await _setup(client, idp, world, slug=f"kurum-{expected[1][:7]}")
        r = await client.post("/voice/agent/sessions", headers=CSRF, json=GENERAL)
        assert (r.status_code, r.json()["error"]["code"]) == expected
        _no_ticket(r, tickets)
