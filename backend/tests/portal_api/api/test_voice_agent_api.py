"""Sesli dene (SES S6): görüşme bileti — ses kanalı açık ve yayınlanmış asistanda; bilet tek kullanımlık, 60 sn;
içinde kurum, asistanın kısa adı, taze anahtar, kurum sınırları (asistanın süresi kurum üst süresini aşamaz).
Anahtar tarayıcıya gitmez; erişemediği asistan not_found."""
import json
import logging

import pytest

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.studio.contract import StoredAssistant
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

VOICE = {"voice": "ebru", "greeting": "Merhaba", "interruptions": True, "silence_s": 20, "max_minutes": 25,
         "handoff": ""}


class Tickets:
    def __init__(self):
        self.saved = {}

    async def put(self, token, payload, ttl_s):
        self.saved[token] = (json.loads(payload), ttl_s)


SPEAKER = {Limit.VOICE_SPEAKER_CHECK: 0, Limit.VOICE_SPEAKER_THRESHOLD_PCT: 30, Limit.VOICE_SPEAKER_ENROLL_MS: 3000,
           Limit.VOICE_SPEAKER_WINDOW_MS: 800, Limit.VOICE_SPEAKER_MIN_MS: 400, Limit.VOICE_SPEAKER_REJECT_STREAK: 4}


class Limits:
    def __init__(self, **overrides):
        self.values = {Limit.VOICE_CALLS_CONCURRENT_PER_TENANT: 3, Limit.VOICE_CALL_MAX_MINUTES: 10, **SPEAKER,
                       **{Limit(k): v for k, v in overrides.items()}}

    async def get(self, tenant_id, limit):
        return self.values[limit]

    async def effective(self, tenant_id):
        return dict(self.values)


class PublishedCatalog:
    """`AssistantCatalog.get` sahtenin dünyasından: asistanın istenen yayın sürümünün tanımı (bilet, ADR-100)."""

    def __init__(self, world):
        self._w = world

    async def get(self, tenant_id, slug, version=None):
        for aid, (t, a) in self._w.assistants.items():
            if t == tenant_id and a.slug == slug:
                versions = self._w.__dict__.get("assistant_versions", {}).get(aid, ())
                v = next((v for v in versions if v.version == version), None)
                return None if v is None else StoredAssistant(slug, a.name, v.definition, v.collection_ids)
        return None


def _wire(client, world, limits=None):
    from apps.portal_api.wiring.voice import get_assistant_catalog, get_voice_limits, get_voice_tickets
    tickets, limits = Tickets(), limits or Limits()
    client._transport.app.dependency_overrides[get_assistant_catalog] = lambda: PublishedCatalog(world)
    client._transport.app.dependency_overrides[get_voice_tickets] = lambda: tickets
    client._transport.app.dependency_overrides[get_voice_limits] = lambda: limits
    from apps.portal_api.wiring.studio import get_wait_phrase_source
    from modules.studio.contract import WaitPhrase

    class Phrases:
        async def effective(self, tenant_id):
            return {"documents": WaitPhrase("documents", "Belgelerde arıyor", ("Bakıyorum.",)),
                    "silence": WaitPhrase("silence", None, ("Orada mısınız?",)),
                    "farewell": WaitPhrase("farewell", None, ("İyi günler.",))}
    client._transport.app.dependency_overrides[get_wait_phrase_source] = lambda: Phrases()
    return tickets


async def _assistant(client, voice=True, publish=True):
    body = {"name": "Sesli destek", "definition": {"model": "strong", "system_prompt": "Destek.", "tools": [],
                                                   **({"voice": VOICE} if voice else {})}}
    r = await client.post("/assistants", json=body, headers=CSRF)
    assert r.status_code == 201, r.text
    if publish:
        assert (await client.post(f"/assistants/{r.json()['id']}/publish", json={"note": "v1"},
                                  headers=CSRF)).status_code == 200
    return r.json()


async def test_ticket_for_voice_enabled_published_assistant(client, idp, world):
    tickets = _wire(client, world)
    t = await _setup(client, idp, world)
    a = await _assistant(client)
    assert a["definition"]["voice"]["voice"] == "ebru"
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["path"], body["sample_rate_in"], body["sample_rate_out"]) == ("/voice-agent/ws", 16000, 48000)
    payload, ttl = tickets.saved[body["token"]]
    assert ttl == 60 and payload["assistant"] == a["slug"] and payload["tenant_id"] == str(t.id)
    assert payload["key"].startswith("sk-chat-") and "key" not in body
    assert payload["max_concurrent"] == 3 and payload["voice"]["max_minutes"] == 10     # kurum üst süresi
    # bekleme ifadeleri: yalnızca ses türleri (araç türleri koşunun akışında gelir)
    assert payload["wait"] == {"silence": ["Orada mısınız?"], "farewell": ["İyi günler."]}
    assert "speaker" not in payload                     # KV: konuşmacı doğrulama kurumda kapalı (varsayılan)
    assert payload["assistant_version"] == 1 and "outcome" not in payload       # sonuç şeması yok (ADR-100)


async def test_ticket_carries_speaker_check_when_tenant_enabled(client, idp, world):
    """KV (ADR-089 ek 6): kurumda voice_speaker_check açıksa bilette kısıtlar; eşik yüzde → kosinüs."""
    tickets = _wire(client, world, Limits(voice_speaker_check=1, voice_speaker_threshold_pct=45, voice_speaker_window_ms=600))
    await _setup(client, idp, world)
    a = await _assistant(client)
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert r.status_code == 200, r.text
    payload, _ = tickets.saved[r.json()["token"]]
    assert payload["speaker"] == {"threshold": 0.45, "enroll_ms": 3000, "window_ms": 600, "min_ms": 400,
                                  "reject_streak": 4}
    assert "speaker" not in r.json()                    # yanıt şeması değişmez


async def test_ticket_refused_without_voice_channel_or_publish(client, idp, world):
    _wire(client, world)
    await _setup(client, idp, world)
    off = await _assistant(client, voice=False)
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": off["id"]})
    assert (r.status_code, r.json()["error"]["code"]) == (409, "voice_channel_off")
    draft = await _assistant(client, publish=False)
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": draft["id"]})
    assert r.json()["error"]["code"] == "assistant_not_published"
    client.cookies.clear()
    assert (await client.post("/voice/agent/sessions", headers=CSRF,
                              json={"assistant_id": off["id"]})).status_code == 401


OUTCOME = {"enabled": True, "name": "memnuniyet-anketi",
           "fields": [{"key": "puan", "type": "integer", "description": "Puan", "rule": {"min": 1, "max": 5}}]}


async def test_ticket_carries_outcome_schema_of_the_published_version(client, idp, world):
    """GS (ADR-100): bilette yayın sürümünün sonuç şeması ve sürümü; taslaktaki değişiklik bilete girmez; "kullanır"
    kademesindeki kişi (düzenleyemez) görüşmeyi açar. Şema kapalıysa bilette yok."""
    tickets = _wire(client, world)
    t = await _setup(client, idp, world)
    body = {"name": "Anket", "definition": {"model": "strong", "system_prompt": "Anket.", "tools": [],
                                            "voice": VOICE, "outcome": OUTCOME}}
    r = await client.post("/assistants", json=body, headers=CSRF)
    assert r.status_code == 201, r.text
    a = r.json()
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "v1"}, headers=CSRF)).status_code == 200
    draft = {**body["definition"], "outcome": {**OUTCOME, "name": "taslak-adi"}}
    r = await client.put(f"/assistants/{a['id']}", json={"name": "Anket", "definition": draft}, headers=CSRF)
    assert r.status_code == 200, r.text
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    assert r.status_code == 200, r.text
    payload, _ = tickets.saved[r.json()["token"]]
    assert payload["assistant_version"] == 1
    assert payload["outcome"]["name"] == "memnuniyet-anketi"              # yayın sürümü, taslak değil
    assert [f["key"] for f in payload["outcome"]["fields"]] == ["puan"]
    assert "outcome" not in r.json()                                       # yanıt şeması değişmez


async def test_ticket_has_no_outcome_when_schema_disabled(client, idp, world):
    tickets = _wire(client, world)
    await _setup(client, idp, world)
    body = {"name": "Kapalı", "definition": {"model": "strong", "system_prompt": "x", "tools": [], "voice": VOICE,
                                             "outcome": {**OUTCOME, "enabled": False}}}
    r = await client.post("/assistants", json=body, headers=CSRF)
    assert r.status_code == 201, r.text
    a = r.json()
    assert (await client.post(f"/assistants/{a['id']}/publish", json={"note": "v1"}, headers=CSRF)).status_code == 200
    r = await client.post("/voice/agent/sessions", headers=CSRF, json={"assistant_id": a["id"]})
    payload, _ = tickets.saved[r.json()["token"]]
    assert "outcome" not in payload and payload["assistant_version"] == 1


# --- Telefon bileti (TEL adım 8, T7): yalnızca voice-agent servis belirteci; çerez / oturum okunmaz ------------------

SERVICE = {"x-hisar-service-token": "svc-voice-agent"}
PHONE_KEY = "sk-phone-gizli-anahtar"


class PhoneTickets:
    """`PhoneTicketService` sahtesi: kurgu görünümde (birim testleri `unit/test_voice_ticket_service.py`)."""

    def __init__(self):
        self.numbers = []

    async def ticket(self, number):
        from apps.portal_api.views.voice_ticket_service import VoiceTicket
        from hisar_core.errors import AppError, Shared
        self.numbers.append(number)
        if number == "4321":
            return VoiceTicket({"tenant_id": "t", "assistant": "santral", "key": PHONE_KEY, "channel": "phone"}, 10)
        raise AppError.shared(Shared.NOT_FOUND, "Numara bulunamadı")      # eşsiz, kapalı ya da başka kurumda


@pytest.fixture
def phone(client, monkeypatch):
    from apps.portal_api.config import get_portal_settings
    from apps.portal_api.wiring.voice import get_phone_ticket_service
    monkeypatch.setenv("PORTAL_TOKEN_VOICE_AGENT", SERVICE["x-hisar-service-token"])
    get_portal_settings.cache_clear()
    tickets = PhoneTickets()
    client._transport.app.dependency_overrides[get_phone_ticket_service] = lambda: tickets
    yield tickets
    get_portal_settings.cache_clear()


async def test_phone_ticket_with_the_service_token_without_cookie_or_csrf(client, phone, caplog):
    """CSRF muafiyeti (T7): çerezsiz, CSRF başlıksız; anahtar yalnızca gövdede, logda ne anahtar ne numara."""
    caplog.set_level(logging.DEBUG)
    client.cookies.clear()
    r = await client.post("/voice/agent/phone-sessions", headers=SERVICE, json={"number": "4321"})
    assert r.status_code == 200, r.text
    assert r.json() == {"tenant_id": "t", "assistant": "santral", "key": PHONE_KEY, "channel": "phone"}
    assert phone.numbers == ["4321"]
    assert PHONE_KEY not in caplog.text and "4321" not in caplog.text


async def test_phone_ticket_without_or_with_wrong_service_token_is_401(client, phone):
    for headers in ({}, {"x-hisar-service-token": "yanlis"}, {"x-hisar-service-token": ""}):
        r = await client.post("/voice/agent/phone-sessions", headers=headers, json={"number": "4321"})
        assert (r.status_code, r.json()["error"]["code"]) == (401, "not_authenticated")
    assert phone.numbers == []                          # belirteçsiz istekte görünüm hiç çağrılmaz


async def test_session_cookie_alone_does_not_open_the_phone_ticket(client, idp, world, phone):
    """Oturum çerezi (ve CSRF başlığı) kimlik yerine geçmez: muafiyet yalnızca servis belirteci koşuluyla güvenli."""
    await _setup(client, idp, world)
    r = await client.post("/voice/agent/phone-sessions", headers=CSRF, json={"number": "4321"})
    assert (r.status_code, r.json()["error"]["code"]) == (401, "not_authenticated")
    r = await client.post("/voice/agent/phone-sessions", json={"number": "4321"})
    assert r.status_code == 401
    assert phone.numbers == []


async def test_service_token_is_not_configured_then_every_call_is_401(client, phone, monkeypatch):
    from apps.portal_api.config import get_portal_settings
    monkeypatch.delenv("PORTAL_TOKEN_VOICE_AGENT")
    get_portal_settings.cache_clear()
    for headers in ({}, {"x-hisar-service-token": ""}, SERVICE):
        r = await client.post("/voice/agent/phone-sessions", headers=headers, json={"number": "4321"})
        assert r.status_code == 401
    assert phone.numbers == []


async def test_unknown_number_is_not_found_with_the_same_body_as_any_refusal(client, phone):
    """Eşsiz, kapalı ve başka kurumdaki numara aynı `not_found` (varlık sızmaz)."""
    bodies = [(await client.post("/voice/agent/phone-sessions", headers=SERVICE, json={"number": n})).json()
              for n in ("9999", "+4321", "004321")]
    assert all(b["error"]["code"] == "not_found" for b in bodies)
    assert len({(b["error"]["code"], b["error"]["message"]) for b in bodies}) == 1     # istek kimliği dışında aynı
    r = await client.post("/voice/agent/phone-sessions", headers=SERVICE, json={})
    assert r.status_code == 422
