"""HTTP sözleşmesi: kişisel projeler (KPA, ADR-110) — yalnızca sahibi görür (kurum yöneticisi ve başka kurum 404),
`Idempotency-Key` ilk projeyi döner, kurumda kapalıysa 403, girdi şemadan ve kısıttan 422, talimat engeli
`content_blocked` (kayıt yok), oturumsuz 401.

Sahtesiz zincir (KPT Kabul 4): portal ucu → `get_guard_checks` → `HttpGuardChecks` → `ASGITransport` → guard-service
`/internal/check` → gerçek `ChecksService`; taşıma sahtesiz, yargıç sahte, guard deposu bellek içi
(`fake_scope(GuardStore())`; portalın Etkinlik okuması aynı depoya bağlı). Postgres tarafı HTTP taşımasıyla
`tests/contracts/guard/test_checks.py::test_project_instructions_consumer_fields[postgres]`'te. Talimat denetimi
Koruma › Etkinlik'e `gateway` kaynağıyla sayılır."""
import logging
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from apps.guard_service.api import internal
from apps.portal_api.config import get_portal_settings
from apps.portal_api.wiring import guard as wiring
from hisar_core import errors
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from modules.guard.contract import Category, Mode, Policy, RuleAction, Rules
from modules.guard.domain.engine import Judgement
from modules.guard.ports import JudgeUnavailableError
from modules.guard.services.activity import ActivityService
from modules.guard.services.checks import ChecksService
from modules.guard.services.profiles import ProfilesService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.conversations.fakes import FakeGuardChecks
from tests.contracts.conversations.fakes.guard_checks import blocked
from tests.contracts.guard.fakes import FakeJudge, GuardStore, fake_scope
from tests.contracts.platform.fakes import claims
from tests.modules.guard.gateway_support import RULES, TCKN, Timezones
from tests.modules.guard.support import PACK

from .conftest import CSRF, sign_in
from .test_chat_api import _setup


@pytest.fixture
def guard(client):
    fake = FakeGuardChecks()
    client._transport.app.dependency_overrides[wiring.get_guard_checks] = lambda: fake  # type: ignore[attr-defined]
    return fake


async def _create(client, body, **headers):
    r = await client.post("/projects", json=body, headers={**CSRF, **headers})
    assert r.status_code == 201, r.text
    return r.json()


async def test_lifecycle_and_idempotency(client, idp, world, guard):
    await _setup(client, idp, world)
    body = {"name": "Bütçe 2027", "instructions": "Madde madde yaz."}
    made = await _create(client, body, **{"Idempotency-Key": "proje-0001"})
    assert {k: made[k] for k in ("name", "instructions", "conversation_count")} == {**body, "conversation_count": 0}
    assert (await _create(client, body, **{"Idempotency-Key": "proje-0001"}))["id"] == made["id"]
    assert [p["id"] for p in (await client.get("/projects")).json()] == [made["id"]]
    r = await client.patch(f"/projects/{made['id']}", json={"instructions": "Kısa yaz."}, headers=CSRF)
    assert (r.status_code, r.json()["instructions"], r.json()["name"]) == (200, "Kısa yaz.", "Bütçe 2027")
    assert (await client.get(f"/projects/{made['id']}")).json()["instructions"] == "Kısa yaz."
    assert (await client.delete(f"/projects/{made['id']}", headers=CSRF)).status_code == 204
    assert (await client.get(f"/projects/{made['id']}")).status_code == 404


async def test_admin_and_other_tenant_cannot_see(client, idp, world, guard):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    pid = (await _create(client, {"name": "Özel"}))["id"]
    await _setup(client, idp, world, slug="globex")                    # başka kurumun yöneticisi
    for who in ("u-acme", "u-globex"):                                 # aynı kurumun yöneticisi dahil
        await sign_in(client, idp, claims(who))
        assert (await client.get("/projects")).json() == []
        for r in (await client.get(f"/projects/{pid}"),
                  await client.patch(f"/projects/{pid}", json={"name": "x"}, headers=CSRF),
                  await client.delete(f"/projects/{pid}", headers=CSRF)):
            assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")


async def test_invalid_input_disabled_blocked_and_unauthenticated(client, idp, world, guard):
    await _setup(client, idp, world)
    for body in ({"name": ""}, {"name": "x" * 81}, {"name": "A", "instructions": "x" * 20_001}, {}):
        r = await client.post("/projects", json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), body
    pid = (await _create(client, {"name": "A"}))["id"]
    r = await client.patch(f"/projects/{pid}", json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    guard.reply = blocked("TCKN")
    r = await client.patch(f"/projects/{pid}", json={"instructions": "Kural dışı"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "content_blocked")
    assert {"field": "rule", "issue": "TCKN"} in r.json()["error"]["details"]
    assert (await client.get(f"/projects/{pid}")).json()["instructions"] == ""
    world.projects_per_user = 0
    for r in (await client.get("/projects"), await client.post("/projects", json={"name": "B"}, headers=CSRF),
              await client.get(f"/projects/{pid}")):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "projects_disabled")
    world.projects_per_user = 20
    assert (await client.get(f"/projects/{pid}")).status_code == 200          # veri silinmedi
    client.cookies.clear()
    assert (await client.get("/projects")).status_code == 401


async def test_project_chat_and_conversation_filter(client, idp, world, guard, assistants):
    """KPA adım 4: `POST /chat` `project_id` ile yeni sohbeti projeye yazar, talimatı koşu bağlamına koyar;
    `GET /conversations?project_id=` yalnızca sahibinin o projedeki sohbetleri; başkasının projesi 404."""
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    pid = (await _create(client, {"name": "Bütçe", "instructions": "Madde madde yaz."}))["id"]
    r = await client.post("/chat", json={"message": "Selam", "project_id": pid}, headers=CSRF)
    assert r.status_code == 200, r.text
    cid = r.json()["conversation_id"]
    assert assistants.calls[-1]["metadata"]["hisar_project"] == {"instructions": "Madde madde yaz.",
                                                                 "shared": False}
    r = await client.post("/chat", json={"message": "x", "conversation_id": cid, "project_id": pid}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    await client.post("/chat", json={"message": "Proje dışı"}, headers=CSRF)
    listed = (await client.get("/conversations", params={"project_id": pid})).json()
    assert [(c["id"], c["project_id"], c["project_name"], c["project_lost"]) for c in listed] == [
        (cid, pid, "Bütçe", False)]
    assert (await client.get(f"/projects/{pid}")).json()["conversation_count"] == 1
    r = await client.get("/conversations", params={"project_id": pid, "kind": "general"})
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    await sign_in(client, idp, claims("u-acme"))                       # kurum yöneticisi
    r = await client.post("/chat", json={"message": "x", "project_id": pid}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")
    r = await client.get("/conversations", params={"project_id": pid})
    assert (r.status_code, r.json()["error"]["code"]) == (404, "project_not_found")


GUARD_URL, GUARD_TOKEN = "http://guard", "p" * 32


@pytest.fixture
async def real_guard(client, monkeypatch):
    """guard-service'in iç router'ı gerçek `ChecksService`'le (yargıç sahte, guard deposu bellek içi); portal
    `get_guard_checks`'i değişmeden ona HTTP ile bağlanır (`app.state.http` → `ASGITransport`). Etkinlik ucu aynı guard
    deposunu okur."""
    store = GuardStore()
    limits = dict(DEFAULTS)
    scope = fake_scope(store, limits)
    activity = ActivityService(scope, Timezones())
    judge = FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset()))
    guard_app = FastAPI()
    errors.install(guard_app, "guard-service", None)
    guard_app.include_router(internal.router)
    guard_app.state.service_tokens = {"portal-api": GUARD_TOKEN}
    guard_app.state.services = SimpleNamespace(checks=ChecksService(scope, PACK, judge, activity))
    portal = client._transport.app  # type: ignore[attr-defined]
    settings = get_portal_settings()
    monkeypatch.setattr(settings, "guard_service_url", GUARD_URL)
    monkeypatch.setattr(settings, "guard_service_token", GUARD_TOKEN)
    portal.dependency_overrides[wiring.get_activity_service] = lambda: activity
    assert wiring.get_guard_checks not in portal.dependency_overrides
    async with httpx.AsyncClient(mounts={GUARD_URL: httpx.ASGITransport(app=guard_app)}) as http:
        monkeypatch.setattr(portal.state, "http", http)
        yield SimpleNamespace(store=store, scope=scope, limits=limits, judge=judge)


async def test_instructions_screened_over_http_and_counted(client, idp, world, real_guard, caplog):
    """KPT: talimatlı proje açılır (201), talimat değişir (200), engelli talimat 400 `content_blocked`; denetimler
    Etkinlik'te `gateway` satırı olarak yalnız kendi kurumuna yazılır (security şart 2); satırda ve logda metin yok
    (şart 3)."""
    t = await _setup(client, idp, world)
    owner = Principal(t.id, Actor.USER, "kc-owner", Role.OWNER)
    profiles = ProfilesService(real_guard.scope, PACK)
    [default] = await profiles.list(owner)
    rules = Rules(input={Category.THREAT: RuleAction.FLAG}, entities=RULES.entities, custom=RULES.custom)
    await profiles.update(owner, default.id, default.name, Policy(rules, Mode.ENFORCE, "Hayır."), None)
    caplog.set_level(logging.DEBUG)
    made = await _create(client, {"name": "Bütçe", "instructions": "Madde madde yaz."})
    assert made["instructions"] == "Madde madde yaz."
    r = await client.patch(f"/projects/{made['id']}", json={"instructions": f"Müşteri {TCKN} kısa yaz."},
                           headers=CSRF)
    assert (r.status_code, r.json()["instructions"]) == (200, "Müşteri [TCKN_REDACTED] kısa yaz.")
    r = await client.patch(f"/projects/{made['id']}", json={"instructions": f"kartal {TCKN}"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "content_blocked")
    rows = (await client.get("/guardrails/activity", params={"days": 7})).json()["rows"]
    assert sorted((x["source"], x["rule"], x["outcome"], x["count"]) for x in rows) == [
        ("gateway", "GIZLI", "blocked", 1), ("gateway", "threat", "flagged", 2)]
    assert {tenant for tenant, _ in real_guard.store.activity} == {t.id}
    assert "kartal" not in repr(real_guard.store.activity) and TCKN not in repr(real_guard.store.activity)
    assert "kartal" not in caplog.text and TCKN not in caplog.text and "Madde madde" not in caplog.text
    await _setup(client, idp, world, slug="globex")                    # başka kurumun yöneticisi
    assert (await client.get("/guardrails/activity", params={"days": 7})).json()["rows"] == []


async def test_long_instructions_are_judged_whole_and_bounded(client, idp, world, real_guard, caplog):
    """PPY: 20.000 karakterlik talimat açılır ve bütün pencereleriyle yargılanır (4 çağrı, Etkinlik'e tek satır); yalnız
    ortadaki pencerede denetlenemeyen metin 503, proje yok. Kurum `guard_check_max_chars`'ı talimat sınırının altına
    çektiyse 422 `guard_text_too_long` (denetmen Aşama 1 notu 4)."""
    t = await _setup(client, idp, world)
    world.project_instructions_chars = 20_000
    owner = Principal(t.id, Actor.USER, "kc-owner", Role.OWNER)
    profiles = ProfilesService(real_guard.scope, PACK)
    [default] = await profiles.list(owner)
    rules = Rules(input={Category.THREAT: RuleAction.FLAG})
    await profiles.update(owner, default.id, default.name, Policy(rules, Mode.ENFORCE, "Hayır."), None)
    caplog.set_level(logging.DEBUG)
    long = ("Madde madde yaz. " * 1200)[:20_000].strip()
    made = await _create(client, {"name": "Uzun", "instructions": long})
    assert made["instructions"] == long and len(real_guard.judge.calls) == 4
    assert [n for n in real_guard.store.activity.values()] == [1]
    judge = real_guard.judge.judge

    async def middle_fails(tenant_id, side, text, *args):
        if "ORTA" in text:
            raise JudgeUnavailableError("timeout")
        return await judge(tenant_id, side, text, *args)
    real_guard.judge.judge = middle_fails
    broken = long[:9_000] + "ORTA" + long[9_004:]
    r = await client.post("/projects", json={"name": "Yeni", "instructions": broken}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "guard_service_unavailable")
    real_guard.limits[Limit.GUARD_CHECK_MAX_CHARS] = 5_000
    r = await client.post("/projects", json={"name": "Yeni", "instructions": long}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "guard_text_too_long")
    assert [p["name"] for p in (await client.get("/projects")).json()] == ["Uzun"]
    assert "Madde madde" not in caplog.text and "ORTA" not in caplog.text
