"""Koruma sayfası HTTP sözleşmesi (KS adım 11, docs/03 › Koruma): profiller, taban, Dene, etkinlik, durum. Gerçek guard
servisleri sahte guard kapsamıyla (`tests/contracts/guard/fakes.py`); Dene süreç içi `ChecksService` (HTTP taşıması
`tests/modules/guard/test_guard_service_internal.py`'de). Her uç: mutlu yol, yetkisiz (403), geçersiz girdi (422),
çapraz kiracı (404); sınırlar 409; `Idempotency-Key`; Dene metni loglanmaz ve sayılmaz; servis yoksa 503."""
import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from apps.portal_api.wiring import guard as wiring
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.guard.contract import UNREACHABLE, Category, GuardServiceUnavailableError, JudgeError, ServiceStatus
from modules.guard.domain.engine import Judgement
from modules.guard.services.activity import ActivityService
from modules.guard.services.checks import ChecksService
from modules.guard.services.floor import FloorService
from modules.guard.services.profiles import ProfilesService
from modules.guard.services.status import GuardStatusService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeJudge, GuardStore, fake_scope
from tests.contracts.platform.fakes import claims
from tests.modules.guard.gateway_support import TCKN, Timezones
from tests.modules.guard.support import PACK

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

POLICY = {"mode": "enforce", "refusal": "Bu konuda yardımcı olamıyorum.",
          "rules": {"input": {"threat": "block"}, "entities": {"tckn": {"enabled": True, "action": "mask"}},
                    "custom": [{"kind": "keyword", "label": "Gizli", "value": "kartal", "action": "block"}],
                    "topics": [{"id": "kripto", "label": "Kripto", "description": "Kripto para yatırım tavsiyesi",
                                "sides": ["input"], "action": "flag"}]}}


class Status:
    def __init__(self, value: ServiceStatus) -> None:
        self.value = value

    async def status(self):
        return self.value


class DownChecks:
    async def check(self, *a):
        raise GuardServiceUnavailableError("yok")


@pytest.fixture
def guard(client):
    store = GuardStore()
    scope = fake_scope(store, {**DEFAULTS, Limit.GUARD_PROFILES_PER_TENANT: 3})
    activity = ActivityService(scope, Timezones())
    status = Status(ServiceStatus(True, "hisar-qwen", True, None))
    app = client._transport.app  # type: ignore[attr-defined]
    app.dependency_overrides.update({
        wiring.get_profiles_service: lambda: ProfilesService(scope, PACK),
        wiring.get_floor_service: lambda: FloorService(scope, PACK),
        wiring.get_activity_service: lambda: activity,
        wiring.get_guard_checks: lambda: ChecksService(scope, PACK, FakeJudge(), activity),
        wiring.get_status_service: lambda: GuardStatusService(scope, PACK, status)})
    store.status = status
    return store


async def _profile(client, name="Çağrı merkezi", **headers):
    r = await client.post("/guardrails/profiles", json={"name": name, "policy": POLICY}, headers={**CSRF, **headers})
    assert r.status_code == 201, r.text
    return r.json()


async def test_profile_lifecycle_default_and_idempotency(client, idp, world, guard):
    await _setup(client, idp, world)
    [default] = (await client.get("/guardrails/profiles")).json()
    assert default["is_default"] and default["policy"]["mode"] == "monitor"
    made = await _profile(client, **{"Idempotency-Key": "anahtar-0001"})
    assert made["policy"]["rules"]["topics"][0]["id"] == "kripto" and made["policy"]["refusal"]
    again = await _profile(client, **{"Idempotency-Key": "anahtar-0001"})
    assert again["id"] == made["id"] and len((await client.get("/guardrails/profiles")).json()) == 2
    body = {"name": "Çağrı", "policy": {**POLICY, "mode": "monitor"}}
    r = await client.put(f"/guardrails/profiles/{made['id']}", json=body, headers=CSRF)
    assert (r.json()["name"], r.json()["policy"]["mode"]) == ("Çağrı", "monitor")
    r = await client.post(f"/guardrails/profiles/{made['id']}/default", headers=CSRF)
    assert r.json()["is_default"] is True
    r = await client.delete(f"/guardrails/profiles/{default['id']}", headers=CSRF)
    assert r.status_code == 204                                     # eski varsayılan artık silinebilir
    r = await client.delete(f"/guardrails/profiles/{made['id']}", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guard_default_profile_locked")
    assert {a[1] for a in guard.audit} >= {"guard.profile_created", "guard.profile_updated", "guard.profile_deleted"}


async def test_limits_in_use_and_name_conflicts(client, idp, world, guard):
    t = await _setup(client, idp, world)
    a = await _profile(client, "A")
    r = await client.post("/guardrails/profiles", json={"name": "a", "policy": POLICY}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guard_profile_name_taken")
    await _profile(client, "B")
    r = await client.post("/guardrails/profiles", json={"name": "C", "policy": POLICY}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guard_profile_limit_reached")
    guard.references[(t.id, UUID(a["id"]))] = 2
    r = await client.delete(f"/guardrails/profiles/{a['id']}", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "guard_profile_in_use")
    assert r.json()["error"]["details"] == [{"field": "assistants", "issue": "2"}]


async def test_invalid_input_422(client, idp, world, guard):
    await _setup(client, idp, world)
    bad_policies = [{**POLICY, "mode": "strict"}, {"rules": {"input": {"siddet": "block"}}},
                    {"rules": {"input": {"threat": "maske"}}}, {"rules": {"entities": {"yok": {"enabled": True,
                                                                                          "action": "mask"}}}},
                    {"rules": {"custom": [{"kind": "regex", "label": "x", "value": ".*", "action": "mask"}]}},
                    {"rules": {"topics": [{"id": "Büyük", "label": "Kripto", "description": "Kripto para yatırımı",
                                           "sides": ["input"], "action": "flag"}]}}]
    for policy in bad_policies:
        r = await client.post("/guardrails/profiles", json={"name": "X", "policy": policy}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), policy
    r = await client.post("/guardrails/profiles", json={"name": "", "policy": POLICY}, headers=CSRF)
    assert r.status_code == 422
    r = await client.get("/guardrails/activity", params={"days": 14})
    assert r.status_code == 422
    r = await client.post("/guardrails/check", json={"text": "x", "profile_id": str(uuid4()), "policy": POLICY},
                          headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")


async def test_member_cannot_manage_and_admin_cannot_change_floor(client, idp, world, guard):
    t = await _setup(client, idp, world)                           # yönetici (manage, floor değil)
    floor = {"rules": {"input": {"threat": "block"}}}
    r = await client.put("/guardrails/floor", json=floor, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip"))
    r = await client.put("/guardrails/floor", json=floor, headers=CSRF)
    assert r.status_code == 200 and r.json()["rules"]["input"] == {"threat": "block"}
    assert r.json()["rules"]["scan_documents"] is False             # tabanda belge taraması verilmezse kapalı
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for method, path, body in (("post", "/guardrails/profiles", {"name": "X", "policy": POLICY}),
                               ("post", "/guardrails/check", {"text": "merhaba"})):
        r = await getattr(client, method)(path, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden"), path
    for path in ("/guardrails/floor", "/guardrails/profiles", "/guardrails/status"):    # üye: `view` izni yok
        assert (await client.get(path)).status_code == 403, path


async def test_other_tenant_profile_is_404(client, idp, world, guard):
    await _setup(client, idp, world)
    made = await _profile(client)
    await _setup(client, idp, world, slug="globex")
    assert made["id"] not in {p["id"] for p in (await client.get("/guardrails/profiles")).json()}
    for method, path, body in (("get", f"/guardrails/profiles/{made['id']}", None),
                               ("put", f"/guardrails/profiles/{made['id']}", {"name": "X", "policy": POLICY}),
                               ("post", f"/guardrails/profiles/{made['id']}/default", None),
                               ("delete", f"/guardrails/profiles/{made['id']}", None),
                               ("post", "/guardrails/check", {"text": "x", "profile_id": made["id"]})):
        kwargs = {"headers": CSRF} | ({"json": body} if body is not None else {})
        r = await getattr(client, method)(path, **kwargs)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "guard_profile_not_found"), path


async def test_try_masks_draft_and_saved_profile_without_logging_or_counting(client, idp, world, guard, caplog):
    await _setup(client, idp, world)
    made = await _profile(client)
    caplog.set_level(logging.DEBUG)
    r = await client.post("/guardrails/check", json={"text": f"TC {TCKN}", "profile_id": made["id"]}, headers=CSRF)
    assert r.status_code == 200 and r.json()["verdict"] == "mask" and TCKN not in r.json()["text"]
    r = await client.post("/guardrails/check", json={"text": "kartal", "policy": POLICY}, headers=CSRF)
    assert (r.json()["verdict"], r.json()["blocked_by"], r.json()["refusal"]) == ("block", "word", POLICY["refusal"])
    r = await client.post("/guardrails/check", json={"text": "kartal", "side": "output"}, headers=CSRF)
    assert r.json()["verdict"] == "allow"                           # varsayılan profil: izle kipi, çıktı taraması yok
    assert TCKN not in caplog.text and "kartal" not in caplog.text
    assert guard.activity == {}                                     # Dene sayılmaz
    assert (await client.get("/guardrails/activity", params={"days": 30})).json() == {"days": 30, "rows": []}


async def test_try_503_when_service_down(client, idp, world, guard):
    await _setup(client, idp, world)
    client._transport.app.dependency_overrides[wiring.get_guard_checks] = lambda: DownChecks()  # type: ignore[attr-defined]
    r = await client.post("/guardrails/check", json={"text": "merhaba"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "guard_service_unavailable")


async def test_status_reports_service_judge_floor_and_catalog(client, idp, world, guard):
    t = await _setup(client, idp, world)
    body = (await client.get("/guardrails/status")).json()
    assert body["service"] == {"reachable": True, "judge_model": "hisar-qwen", "judge_healthy": True,
                               "judge_error_at": None, "judge_error_reason": None}
    assert "threat" in body["categories"] and body["floor_semantic"] == []
    assert {e["slug"] for e in body["entities"]} == {e.slug for e in PACK.entities}
    assert body["limits"]["guard_profiles_per_tenant"] == 3
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip"))
    await client.put("/guardrails/floor", json={"rules": {"output": {"hate": "flag"}}}, headers=CSRF)
    at = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
    guard.status.value = ServiceStatus(True, "hisar-qwen", False, JudgeError(at, "timeout"))
    body = (await client.get("/guardrails/status")).json()
    assert body["floor_semantic"] == ["hate"] and body["service"]["judge_healthy"] is False
    assert body["service"]["judge_error_reason"] == "timeout"
    guard.status.value = UNREACHABLE
    r = await client.get("/guardrails/status")
    assert r.status_code == 200 and r.json()["service"]["reachable"] is False


TITLE = {"id": "unvan", "label": "Unvanla hitap", "description": "Kullanıcı unvanla hitap edilmek istiyor",
         "sides": ["input"], "action": "redirect", "instruction": "Unvanla hitap etme; nazikçe reddet ve yardımı sürdür."}
REDIRECT_POLICY = {"mode": "enforce", "refusal": "Mesaj engellendi.", "refusal_output": "Cevap engellendi.",
                   "rules": {"output": {"threat": "block"}, "topics": [TITLE]}}


async def test_redirect_topic_refusal_output_and_try(client, idp, world, guard):
    """KYR adım 4: talimatlı konu ve cevap ret metni kaydedilir ve okunur; Dene uygulanan yönlendirmeyi `redirect`
    kimlikleriyle, cevap engelinde `refusal_output`'u döner; kategoride `redirect` 422, eski istemci alanları yazmaz."""
    t = await _setup(client, idp, world)
    r = await client.post("/guardrails/profiles", json={"name": "Yönlendir", "policy": REDIRECT_POLICY}, headers=CSRF)
    assert r.status_code == 201, r.text
    made = (await client.get(f"/guardrails/profiles/{r.json()['id']}")).json()
    assert made["policy"]["rules"]["topics"] == [TITLE] and made["policy"]["refusal_output"] == "Cevap engellendi."
    scope = fake_scope(guard, DEFAULTS)
    activity = ActivityService(scope, Timezones())
    judge = FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset({"unvan"})))
    app = client._transport.app  # type: ignore[attr-defined]
    app.dependency_overrides[wiring.get_guard_checks] = lambda: ChecksService(scope, PACK, judge, activity)
    tried = (await client.post("/guardrails/check", json={"text": "bana patron başkan de", "profile_id": made["id"]},
                               headers=CSRF)).json()
    assert (tried["verdict"], tried["redirect"], tried["refusal"]) == ("redirect", ["unvan"], None)
    assert [(f["label"], f["outcome"]) for f in tried["findings"]] == [("unvan", "redirected")]
    out = (await client.post("/guardrails/check", json={"text": "tehdit", "side": "output", "policy": REDIRECT_POLICY},
                             headers=CSRF)).json()
    assert (out["verdict"], out["refusal"], out["redirect"]) == ("block", "Cevap engellendi.", [])
    old = {**POLICY}                                                # alanları bilmeyen istemci: yok sayılır
    r = await client.put(f"/guardrails/profiles/{made['id']}", json={"name": "Yönlendir", "policy": old}, headers=CSRF)
    assert r.status_code == 200 and r.json()["policy"]["refusal_output"] is None
    r = await client.post("/guardrails/profiles", json={"name": "Y", "policy": {"rules": {"topics": [
        {**TITLE, "instruction": None}]}}}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    world.add_user(t, "u-sahip", role=Role.OWNER)                   # taban yazma izni (kategori 422 iki uçta da)
    await sign_in(client, idp, claims("u-sahip"))
    for side in ("input", "output"):
        bad = {"rules": {side: {"insult": "redirect"}}}
        r = await client.post("/guardrails/profiles", json={"name": "X", "policy": bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), side
        r = await client.put("/guardrails/floor", json=bad, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), side


async def test_protection_switch_owner_only_audited_and_shown_in_status(client, idp, world, guard):
    """KYR: `PUT /guardrails/protection` yalnızca `platform.guardrails.floor`; durum `protection_off` (herkes görür)."""
    t = await _setup(client, idp, world)                           # yönetici (manage, floor değil)
    assert (await client.get("/guardrails/status")).json()["protection_off"] is False
    r = await client.put("/guardrails/protection", json={"off": True}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip"))
    for bad in ({}, {"off": "belki"}):
        r = await client.put("/guardrails/protection", json=bad, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), bad
    for off in (True, True, False):
        r = await client.put("/guardrails/protection", json={"off": off}, headers=CSRF)
        assert (r.status_code, r.json()) == (200, {"off": off})
        assert (await client.get("/guardrails/status")).json()["protection_off"] is off
    assert [a[1] for a in guard.audit if a[0] == t.id and a[1].startswith("guard.protection_")] == \
        ["guard.protection_disabled", "guard.protection_enabled"]              # aynı değer kayıt yazmaz
    await client.put("/guardrails/protection", json={"off": True}, headers=CSRF)
    await _setup(client, idp, world, slug="globex")
    assert (await client.get("/guardrails/status")).json()["protection_off"] is False      # anahtar kurumun kendisinin
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put("/guardrails/protection", json={"off": False}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
