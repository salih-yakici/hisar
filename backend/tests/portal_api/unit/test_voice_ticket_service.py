"""Sesli görüşme bileti görünümü (GS K11, `apps/portal_api/views/voice_ticket_service.py`): kararlar sahte sözleşmelerle —
sonuç şeması yayın sürümünden ve yalnızca açıksa, 409'lar, ses ve kurum 403'leri sırası, kısıt tavanı. Davranışın HTTP
yüzü `tests/portal_api/api/test_voice_agent_api.py`'de."""
import uuid
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace

import pytest

from apps.portal_api.views.voice_ticket_service import VoiceTicketService
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from modules.platform.contract import ApiKeyIdentity
from modules.studio.contract import (
    Definition,
    FieldType,
    OutcomeField,
    OutcomeSchema,
    StoredAssistant,
    VoiceChannel,
    WaitPhrase,
)

T = uuid.uuid4()
PRINCIPAL = Principal(T, Actor.USER, "u-1", Role.MEMBER, ("ik",))
IDENTITY = ApiKeyIdentity("", T, "", None, {})
SCHEMA = OutcomeSchema(True, "anket", (OutcomeField("puan", FieldType.INTEGER, "Puan", {"min": 1, "max": 5}),))
BASE = Definition(model="strong", system_prompt="x", tools=(), voice=VoiceChannel(voice="ebru", max_minutes=25))


class Assistants:
    def __init__(self, definition=BASE, published=2):
        self.definition, self.published = definition, published

    async def get(self, actor, assistant_id):
        return SimpleNamespace(slug="anket", definition=self.definition, published_version=self.published)


class Catalog:
    def __init__(self, published: Definition):
        self.published, self.asked = published, []

    async def get(self, tenant_id, slug, version=None):
        self.asked.append(version)
        return StoredAssistant(slug, "Anket", self.published, ())


class Phrases:
    async def effective(self, tenant_id):
        return {"silence": WaitPhrase("silence", None, ("Orada mısınız?",)),
                "documents": WaitPhrase("documents", "Belgelerde", ("Bakıyorum.",))}


class Speech:
    def __init__(self, ok=True):
        self.ok = ok

    async def usable(self, identity, voice):
        return self.ok


class Keys:
    def __init__(self):
        self.calls = 0

    async def fresh_key(self, tenant_id, team, slug, subject, groups, manager=False):
        self.calls += 1
        return "sk-chat-x"


class Limits:
    def __init__(self, **overrides):
        self.values = {Limit.VOICE_CALL_MAX_MINUTES: 10, Limit.VOICE_CALLS_CONCURRENT_PER_TENANT: 3,
                       Limit.VOICE_SPEAKER_CHECK: 0, **overrides}

    async def effective(self, tenant_id):
        return dict(self.values)


def _scope(ready=True):
    tenants = SimpleNamespace(get=_value(SimpleNamespace(slug="acme") if ready else None),
                              litellm_team=_value("team-1"))

    @asynccontextmanager
    async def scope(tenant_id):
        yield SimpleNamespace(tenants=tenants)
    return scope


def _value(v):
    async def f():
        return v
    return f


def _service(*, assistants=None, published=BASE, speech=None, keys=None, limits=None, ready=True):
    catalog = Catalog(published)
    service = VoiceTicketService(assistants or Assistants(), catalog, Phrases(), speech or Speech(), keys or Keys(),
                                 limits or Limits(), _scope(ready))
    return service, catalog


async def test_outcome_comes_from_the_published_version_only_when_enabled():
    draft = replace(BASE, outcome=replace(SCHEMA, name="taslak"))
    service, catalog = _service(assistants=Assistants(draft), published=replace(BASE, outcome=SCHEMA))
    built = await service.ticket(PRINCIPAL, uuid.uuid4(), IDENTITY)
    assert catalog.asked == [2] and built.payload["assistant_version"] == 2
    assert built.payload["outcome"]["name"] == "anket"                  # yayın sürümü, taslak değil
    off, _ = _service(published=replace(BASE, outcome=replace(SCHEMA, enabled=False)))
    assert "outcome" not in (await off.ticket(PRINCIPAL, uuid.uuid4(), IDENTITY)).payload


async def test_limits_cap_the_call_and_only_voice_phrases_ride_along():
    service, _ = _service(limits=Limits(**{Limit.VOICE_SPEAKER_CHECK: 1, Limit.VOICE_SPEAKER_THRESHOLD_PCT: 45,
                                           Limit.VOICE_SPEAKER_ENROLL_MS: 3000, Limit.VOICE_SPEAKER_WINDOW_MS: 800,
                                           Limit.VOICE_SPEAKER_MIN_MS: 400, Limit.VOICE_SPEAKER_REJECT_STREAK: 4}))
    built = await service.ticket(PRINCIPAL, uuid.uuid4(), IDENTITY)
    assert built.max_minutes == 10 and built.payload["voice"]["max_minutes"] == 10      # kurum tavanı asistanınkini keser
    assert built.payload["wait"] == {"silence": ["Orada mısınız?"]}
    assert built.payload["speaker"]["threshold"] == 0.45 and built.payload["key"] == "sk-chat-x"
    assert built.payload["tenant_id"] == str(T) and built.payload["max_concurrent"] == 3


@pytest.mark.parametrize(("kwargs", "code"), [
    ({"assistants": Assistants(replace(BASE, voice=None))}, "voice_channel_off"),
    ({"assistants": Assistants(published=None)}, "assistant_not_published"),
    ({"speech": Speech(ok=False)}, "voice_not_allowed"),
    ({"ready": False}, "tenant_not_active"),
])
async def test_refusals_happen_before_a_key_is_minted(kwargs, code):
    keys = Keys()
    service, _ = _service(keys=keys, **kwargs)
    with pytest.raises(AppError) as err:
        await service.ticket(PRINCIPAL, uuid.uuid4(), IDENTITY)
    assert err.value.code == code and keys.calls == 0
