"""Sesli görüşme bileti görünümü (GS K11, `apps/portal_api/views/voice_ticket_service.py`): kararlar sahte sözleşmelerle —
sonuç şeması yayın sürümünden ve yalnızca açıksa, 409'lar, ses ve kurum 403'leri sırası, kısıt tavanı. Davranışın HTTP
yüzü `tests/portal_api/api/test_voice_agent_api.py`'de. Telefon bileti (TEL adım 7): kişisiz yol, her ret dalı ve
sırası; numara deposu `FakePhoneBook` (göç 0119'un davranışı). Genel sohbet bileti (GSA adım 3): ayar sunucudan, her
ret dalında anahtar yok, gövdede istekten gelen değer yok. Görüşme sesi (GSS adım 3): örneksiz hazır ses her bilette
görüşme sesine çözülür; genel bilette ayardaki ses kurum düzeyinde uygun ve kişinin listesinde değilse herkes için
görüşme sesi ve içeriksiz log satırı (security şart 2, 5, 12); asistan ve telefon biletinde 403 / 409 aynen (şart 3).
Ses soruları voice'un kendi kuralıyla (`modules.voice.domain.voices`) ve deponun ses kataloğuyla."""
import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from apps.portal_api.views.voice_ticket_service import PhoneTicketService, VoiceTicketService
from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from modules.platform.contract import ApiKeyIdentity, Tenant, TenantStatus
from modules.studio.contract import (
    GENERAL_SLUG,
    Assistant,
    Definition,
    FieldType,
    GeneralAssistantSettings,
    GeneralAssistantSetup,
    OutcomeField,
    OutcomeSchema,
    StoredAssistant,
    VoiceChannel,
    WaitPhrase,
)
from modules.voice.adapters.yaml_voices import load_presets
from modules.voice.contract import CALL_VOICE, DEFAULT_VOICE
from modules.voice.domain.voices import call_voice, general_unfit
from tests.contracts.voice.fakes import FakePhoneBook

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
    def __init__(self, published: Definition, general: GeneralAssistantSettings | None = None):
        self.published, self.asked = published, []
        self.general, self.general_asked = general or GeneralAssistantSettings(), []

    async def general_settings(self, tenant_id):
        self.general_asked.append(tenant_id)
        return GeneralAssistantSetup(self.general)

    async def get(self, tenant_id, slug, version=None):
        self.asked.append(version)
        return StoredAssistant(slug, "Anket", self.published, ())


class Phrases:
    async def effective(self, tenant_id):
        return {"silence": WaitPhrase("silence", None, ("Orada mısınız?",)),
                "documents": WaitPhrase("documents", "Belgelerde", ("Bakıyorum.",))}


PRESETS = load_presets(INFRA_DIR.parent / "catalog" / "voices", "voxcpm", registry=True)


class Voices:
    """`VoiceAccess`'in görüşme sesi soruları (voice kuralı); `clones`: kurumdaki ses → (durum, gruplar)."""

    def __init__(self, clones=None, presets=PRESETS):
        self.clones, self.presets, self.asked = clones or {}, presets, []

    async def call_voice(self, voice):
        return call_voice(self.presets, voice)

    async def unfit_for_general(self, voice):
        self.asked.append(voice)
        return general_unfit(self.presets, voice, self.clones.get(voice))


class Speech:
    """`listed`: kişinin ses listesindeki kurum sesleri (`voices(identity)`); hazır seslerin örneklileri hep listede."""

    def __init__(self, ok=True, listed=()):
        self.ok, self.listed, self.listed_for = ok, tuple(listed), []

    async def usable(self, identity, voice):
        return self.ok

    async def voices(self, identity):
        self.listed_for.append(identity)
        return [SimpleNamespace(id=v) for v in (*sorted(PRESETS.sampled), *self.listed)]


class Keys:
    def __init__(self):
        self.calls, self.minted = 0, []

    async def fresh_key(self, tenant_id, team, slug, subject, groups, manager=False):
        self.calls += 1
        self.minted.append((tenant_id, team, slug, subject, groups, manager))
        return "sk-chat-x"


class Limits:
    def __init__(self, **overrides):
        self.values = {Limit.VOICE_CALL_MAX_MINUTES: 10, Limit.VOICE_CALLS_CONCURRENT_PER_TENANT: 3,
                       Limit.VOICE_SPEAKER_CHECK: 0, **overrides}

    async def effective(self, tenant_id):
        return dict(self.values)


def _scope(ready=True, voices=None):
    tenants = SimpleNamespace(get=_value(SimpleNamespace(slug="acme") if ready else None),
                              litellm_team=_value("team-1"))
    voices = voices or Voices()

    @asynccontextmanager
    async def scope(tenant_id):
        yield SimpleNamespace(tenants=tenants, voices=voices)
    return scope


def _value(v):
    async def f():
        return v
    return f


def _service(*, assistants=None, published=BASE, speech=None, keys=None, limits=None, ready=True, general=None,
             voices=None):
    catalog = Catalog(published, general)
    service = VoiceTicketService(assistants or Assistants(), catalog, Phrases(), speech or Speech(), keys or Keys(),
                                 limits or Limits(), _scope(ready, voices))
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


# --- Genel sohbet bileti (GSA adım 3): genel asistanın kurum ayarı, varsayılan ses kanalı -------------------------

VOICE_ON = GeneralAssistantSettings(voice_call=True)


async def test_general_ticket_is_the_general_assistant_without_version_or_outcome():
    keys = Keys()
    service, catalog = _service(keys=keys, general=VOICE_ON, limits=Limits(**{Limit.VOICE_CALL_MAX_MINUTES: 30}))
    built = await service.general_ticket(PRINCIPAL, IDENTITY)
    assert catalog.general_asked == [T] and catalog.asked == []         # ayar her istekte sunucudan; yayın okunmaz
    assert built.payload["assistant"] == GENERAL_SLUG == "general-assistant"
    assert built.payload["assistant_version"] is None and "outcome" not in built.payload
    assert built.payload["tenant_id"] == str(T) and built.payload["key"] == "sk-chat-x"
    # varsayılan kanal, sesi görüşme sesi (GSS): örneksiz "default" değil
    assert built.payload["voice"] == {**VoiceChannel(voice=CALL_VOICE).to_dict(), "max_minutes": 10}
    assert built.payload["voice"]["voice"] == "duru"
    assert built.max_minutes == 10                                      # varsayılan kanalın 10 dakikası tavanı keser
    assert built.payload["max_concurrent"] == 3 and built.payload["wait"] == {"silence": ["Orada mısınız?"]}
    assert keys.minted == [(T, "team-1", "acme", "u-1", ("ik",), False)]     # kurum ve kişi principal'dan
    assert set(built.payload) == {"tenant_id", "assistant", "key", "max_concurrent", "voice", "wait",
                                  "assistant_version"}


async def test_general_ticket_duration_is_capped_by_the_tenant_limit():
    service, _ = _service(general=VOICE_ON, limits=Limits(**{Limit.VOICE_CALL_MAX_MINUTES: 4}))
    built = await service.general_ticket(PRINCIPAL, IDENTITY)
    assert built.max_minutes == 4 and built.payload["voice"]["max_minutes"] == 4


async def test_general_ticket_voice_is_checked_for_the_tenant_and_the_caller():
    speech, voices = Speech(), Voices()
    service, _ = _service(general=VOICE_ON, speech=speech, voices=voices)
    await service.general_ticket(PRINCIPAL, IDENTITY)
    assert voices.asked == [CALL_VOICE] and speech.listed_for == [IDENTITY]     # kurum düzeyi + kişinin listesi


NO_CHAT = replace(PRINCIPAL, permissions=frozenset({"voice.use"}))          # ses izni var, sohbet izni yok

# GSS (teslim notu d): genel bilette ses reddi (`voice_not_allowed`) yok — kullanılamayan ses görüşme sesine düşer
# (aşağıda `test_general_voice_falls_back_to_the_call_voice_for_everyone`)
GENERAL_REFUSALS = {      # dal → (principal, _service argümanları, kod, durum); sıra security şartı 2
    "no_chat_permission": (NO_CHAT, {"general": VOICE_ON}, "forbidden", 403),
    "general_disabled": (PRINCIPAL, {"general": GeneralAssistantSettings(enabled=False, voice_call=True)},
                         "general_assistant_disabled", 403),
    "voice_call_off": (PRINCIPAL, {"general": GeneralAssistantSettings()}, "voice_channel_off", 409),
    "tenant_not_ready": (PRINCIPAL, {"general": VOICE_ON, "ready": False}, "tenant_not_active", 403),
}


@pytest.mark.parametrize("case", GENERAL_REFUSALS)
async def test_every_general_refusal_mints_no_key(case, caplog):
    principal, kwargs, code, status = GENERAL_REFUSALS[case]
    keys = Keys()
    service, _ = _service(keys=keys, **kwargs)
    with pytest.raises(AppError) as err:
        await service.general_ticket(principal, IDENTITY)
    assert (err.value.code, err.value.status) == (code, status)
    assert keys.calls == 0 and "sk-" not in f"{err.value.message} {err.value.details}" and "sk-" not in caplog.text


async def test_no_chat_permission_is_refused_before_settings_are_read():
    service, catalog = _service(general=VOICE_ON)
    with pytest.raises(AppError):
        await service.general_ticket(NO_CHAT, IDENTITY)
    assert catalog.general_asked == []


async def test_general_disabled_wins_over_voice_call_off():
    service, _ = _service(general=GeneralAssistantSettings(enabled=False))
    with pytest.raises(AppError) as err:
        await service.general_ticket(PRINCIPAL, IDENTITY)
    assert err.value.code == "general_assistant_disabled"


# --- Görüşme sesi (GSS adım 3): genel bilette kurumun seçtiği ses ya da herkes için görüşme sesi ----------------

CLONE = "3b0c1f6e-8a2d-4e57-9c41-7f2a6d9e0b15"        # sabit: parametre kimlikleri koşudan koşuya aynı (ci_parts)
OPEN = {CLONE: ("approved", ())}                    # onaylı, gruba kısıtsız kurum sesi
FALLBACK_FIELDS = {"tenant_id", "voice_id", "reason"}
_RECORD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


def _fallbacks(caplog) -> list[dict]:
    """`voice.general_voice_fallback` satırlarının `extra=` alanları."""
    return [{k: v for k, v in vars(r).items() if k not in _RECORD} for r in caplog.records
            if r.name == "hisar.voice" and r.getMessage() == "voice.general_voice_fallback"]


async def _general(voice, *, clones=None, listed=(), presets=PRESETS, caplog=None):
    speech = Speech(listed=listed)
    service, _ = _service(general=replace(VOICE_ON, voice=voice), speech=speech, voices=Voices(clones, presets))
    with caplog.at_level(logging.WARNING, logger="hisar.voice"):
        built = await service.general_ticket(PRINCIPAL, IDENTITY)
    return built.payload["voice"]["voice"]


async def test_general_ticket_uses_the_chosen_voice_when_fit_and_listed(caplog):
    assert await _general("ebru", caplog=caplog) == "ebru"                      # örnekli hazır ses
    assert await _general(CLONE, clones=OPEN, listed=(CLONE,), caplog=caplog) == CLONE
    assert await _general(None, caplog=caplog) == CALL_VOICE                    # seçilmemiş: görüşme sesi
    assert _fallbacks(caplog) == []


@pytest.mark.parametrize(("voice", "clones", "listed", "reason"), [
    (CLONE, {CLONE: ("approved", ("ik",))}, (CLONE,), "restricted"),     # şart 2: sonradan kısıtlandı, üye listesinde
    (CLONE, OPEN, (), "restricted"),                                     # kurumda uygun, kişinin listesinde değil
    (CLONE, {CLONE: ("revoked", ())}, (), "not_approved"),
    (CLONE, {CLONE: ("suspended", ())}, (), "not_approved"),
    (CLONE, {}, (), "not_found"),                                        # silinmiş ya da başka kurumun
    (DEFAULT_VOICE, {}, (), "sampleless"),
])
async def test_general_voice_falls_back_to_the_call_voice_for_everyone(voice, clones, listed, reason, caplog):
    assert await _general(voice, clones=clones, listed=listed, caplog=caplog) == CALL_VOICE
    assert _fallbacks(caplog) == [{"tenant_id": str(T), "voice_id": voice, "reason": reason}]      # şart 5
    assert "Ses" not in caplog.text and "u-1" not in caplog.text                # ses adı, kişi yok


async def test_without_a_speaker_registry_the_general_ticket_is_the_call_voice_never_default(caplog):
    """Şart 12: kurulum seslendiremiyorsa düşüş yalnız görüşme sesine (seslendirme sonra 503); `default` asla."""
    off = replace(PRESETS, ready=False)
    assert await _general(None, presets=off, caplog=caplog) == CALL_VOICE
    assert _fallbacks(caplog) == []                                             # seçim yok: düşüş de yok
    for voice in ("ebru", CLONE, DEFAULT_VOICE):
        assert await _general(voice, clones=OPEN, listed=(CLONE,), presets=off, caplog=caplog) == CALL_VOICE
    assert [f["reason"] for f in _fallbacks(caplog)] == ["unavailable"] * 3


async def test_assistant_ticket_speaks_the_sampleless_preset_with_the_call_voice():
    """Şart 3: asistan biletinde yalnız örneksiz ses çözülür (`usable`'dan önce); öteki sesler aynen."""
    for voice, spoken in ((DEFAULT_VOICE, CALL_VOICE), ("ebru", "ebru"), (CLONE, CLONE)):
        speech = SeenSpeech()
        service, _ = _service(assistants=Assistants(replace(BASE, voice=VoiceChannel(voice=voice))),
                              published=replace(BASE, voice=VoiceChannel(voice=voice)), speech=speech)
        built = await service.ticket(PRINCIPAL, uuid.uuid4(), IDENTITY)
        assert built.payload["voice"]["voice"] == spoken and speech.seen == [(IDENTITY, spoken)]


async def test_assistant_ticket_keeps_refusing_a_restricted_voice():
    """Şart 3: kişiye açık olmayan ses görüşme sesine çevrilmez, 403 aynen."""
    keys = Keys()
    service, _ = _service(assistants=Assistants(replace(BASE, voice=VoiceChannel(voice=CLONE))), keys=keys,
                          speech=Speech(ok=False))
    with pytest.raises(AppError) as err:
        await service.ticket(PRINCIPAL, uuid.uuid4(), IDENTITY)
    assert (err.value.code, err.value.status, keys.calls) == ("voice_not_allowed", 403, 0)


# --- Telefon bileti (TEL adım 7, ADR-106): kişisiz arayan; numara kurumdan önce, her ret dalında anahtar yok --------

NUMBER = "4321"
OTHER = uuid.uuid4()                    # başka kurum


def _assistant(**kw):
    now = datetime.now(UTC)
    fields = {"id": uuid.uuid4(), "slug": "santral", "name": "Santral", "description": None, "template_slug": None,
              "template_version": None, "definition": BASE, "collection_ids": (), "created_at": now,
              "updated_at": now, "published_version": 3, **kw}
    return Assistant(**fields)


class PhoneKeys:
    def __init__(self, limited=False):
        self.limited, self.admitted, self.minted = limited, [], []

    async def admit(self, tenant_id, per_minute):
        self.admitted.append((tenant_id, per_minute))
        if self.limited:
            raise AppError("rate_limited", 429, "Dakikalık asistan sınırı doldu")

    async def phone_key(self, tenant_id, team, slug, assistant_slug, number_id):
        self.minted.append((tenant_id, team, slug, assistant_slug, number_id))
        return "sk-phone-x"

    async def fresh_key(self, *args, **kwargs):
        raise AssertionError("telefon yolu kişi anahtarı basmaz")


class SeenSpeech(Speech):
    def __init__(self, ok=True):
        super().__init__(ok)
        self.seen = []

    async def usable(self, identity, voice):
        self.seen.append((identity, voice))
        return self.ok


def _phone_scope(assistants: dict, status=TenantStatus.ACTIVE, team="team-1"):
    """Kurum işlemi: asistan yalnızca kendi kurumunda görünür (RLS'in sahtesi); girilen kurumlar `entered`'da."""
    entered = []

    @asynccontextmanager
    async def scope(tenant_id):
        entered.append(tenant_id)
        tenant = Tenant(tenant_id, "Acme", "acme", status) if status is not None else None
        found = assistants.get(tenant_id, {})
        yield SimpleNamespace(tenants=SimpleNamespace(get=_value(tenant), litellm_team=_value(team)),
                              assistants=SimpleNamespace(get=lambda aid: _value(found.get(aid))()), voices=Voices())
    scope.entered = entered
    return scope


async def _phone(assistant=None, *, mapped_to=None, keys=None, speech=None, catalog=None,
                 status=TenantStatus.ACTIVE, team="team-1"):
    """Numara `T`'ye ve `mapped_to` asistanına (yoksa `assistant`; "foreign": `OTHER`'ın asistanı) eşli."""
    assistant = assistant if assistant is not None else _assistant()
    foreign = _assistant(slug="baska")
    book = FakePhoneBook({T: {assistant.id}, OTHER: {foreign.id}})
    row = await book.assign("ops:ali", NUMBER, T, assistant.id)
    if mapped_to is not None:                       # operatör fonksiyonu atlasa bile (U6): başka kurumun asistanı
        book.numbers[NUMBER] = replace(row, assistant_id=foreign.id if mapped_to == "foreign" else mapped_to)
    scope = _phone_scope({T: {assistant.id: assistant}, OTHER: {foreign.id: foreign}}, status, team)
    keys, speech = keys or PhoneKeys(), speech or SeenSpeech()
    service = PhoneTicketService(book, catalog or Catalog(BASE), Phrases(), speech, keys,
                                 Limits(**{Limit.AGENT_CALLS_PER_MINUTE: 7}), scope)
    return service, SimpleNamespace(row=row, keys=keys, speech=speech, scope=scope, book=book)


async def test_phone_ticket_is_personless_bound_to_the_assistant_and_marked_phone():
    service, w = await _phone()
    built = await service.ticket(NUMBER)
    assert w.keys.admitted == [(T, 7)]
    assert w.keys.minted == [(T, "team-1", "acme", "santral", w.row.id)]
    assert built.payload["key"] == "sk-phone-x" and built.payload["channel"] == "phone"
    assert built.payload["assistant"] == "santral" and built.payload["assistant_version"] == 3
    assert built.payload["tenant_id"] == str(T) and built.payload["max_concurrent"] == 3
    assert built.max_minutes == 10                                  # kurum tavanı yayın sürümünün süresini keser
    identity, voice = w.speech.seen[0]                              # ses grupsuz, kişisiz kimlikle denetlenir
    assert voice == "ebru" and identity.user_groups == () and identity.metadata["user"] == f"phone:{w.row.id}"
    assert identity.metadata["purpose"] == "voice-phone" and identity.permissions == frozenset()


async def test_phone_ticket_speaks_the_sampleless_preset_with_the_call_voice():
    """GSS şart 3: telefonda da yalnız örneksiz ses görüşme sesine çözülür (`usable`'dan önce)."""
    service, w = await _phone(catalog=Catalog(replace(BASE, voice=VoiceChannel(voice=DEFAULT_VOICE))))
    assert (await service.ticket(NUMBER)).payload["voice"]["voice"] == CALL_VOICE
    assert w.speech.seen[0][1] == CALL_VOICE


async def test_voice_comes_from_the_published_version_not_the_draft():
    draft = _assistant(definition=replace(BASE, voice=None))      # taslakta ses kapalı, yayında açık
    service, _ = await _phone(draft)
    assert (await service.ticket(NUMBER)).payload["voice"]["voice"] == "ebru"
    published_off, _ = await _phone(catalog=Catalog(replace(BASE, voice=None)))
    with pytest.raises(AppError) as err:
        await published_off.ticket(NUMBER)
    assert (err.value.code, err.value.status) == ("voice_channel_off", 409)


@pytest.mark.parametrize("number", ["432", "43210", "+4321", "004321", " 4321", ""])
async def test_unknown_or_foreign_format_number_is_not_found_before_any_tenant_work(number):
    service, w = await _phone()
    with pytest.raises(AppError) as err:
        await service.ticket(number)
    assert (err.value.code, err.value.status) == ("not_found", 404)
    assert w.keys.admitted == [] and w.scope.entered == [] and w.keys.minted == []


async def test_disabled_number_is_not_found():
    service, w = await _phone()
    await w.book.disable("ops:ali", NUMBER)                         # sahte depo: PhoneNumberStore + PhoneDirectory
    with pytest.raises(AppError) as err:
        await service.ticket(NUMBER)
    assert err.value.code == "not_found" and w.keys.minted == []


async def test_per_minute_limit_comes_first_after_the_number():
    service, w = await _phone(keys=PhoneKeys(limited=True))
    with pytest.raises(AppError) as err:
        await service.ticket(NUMBER)
    assert (err.value.code, err.value.status) == ("rate_limited", 429)
    assert w.scope.entered == [] and w.keys.minted == [] and w.speech.seen == []


class _NoVersion:
    async def get(self, tenant_id, slug, version=None):
        return None


REFUSALS = {      # dal → (_phone argümanları, kod, durum)
    "suspended": (lambda: {"status": TenantStatus.SUSPENDED}, "tenant_not_active", 403),
    "no_tenant": (lambda: {"status": None}, "tenant_not_active", 403),
    "no_team": (lambda: {"team": None}, "tenant_not_active", 403),
    "deleted": (lambda: {"mapped_to": uuid.uuid4()}, "not_found", 404),
    "other_tenant": (lambda: {"mapped_to": "foreign"}, "not_found", 404),        # eşlemede başka kurumun (U6)
    "archived": (lambda: {"assistant": _assistant(archived_at=datetime.now(UTC))}, "assistant_archived", 409),
    "unpublished": (lambda: {"assistant": _assistant(published_version=None)}, "assistant_not_published", 409),
    "version_gone": (lambda: {"catalog": _NoVersion()}, "assistant_not_published", 409),
    "voice_off": (lambda: {"catalog": Catalog(replace(BASE, voice=None))}, "voice_channel_off", 409),
    "group_assistant": (lambda: {"assistant": _assistant(allowed_groups=("ik",))}, "forbidden", 403),
    "group_view_only": (lambda: {"assistant": _assistant(allowed_groups=("ik",), view_groups=("satis",))},
                        "forbidden", 403),
    "group_voice": (lambda: {"speech": SeenSpeech(ok=False)}, "forbidden", 403),
}


@pytest.mark.parametrize("case", REFUSALS)
async def test_every_refusal_mints_no_key(case):
    kwargs, code, status = REFUSALS[case]
    service, w = await _phone(**kwargs())
    with pytest.raises(AppError) as err:
        await service.ticket(NUMBER)
    assert (err.value.code, err.value.status) == (code, status)
    assert w.keys.minted == []
