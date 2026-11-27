"""Görüşme sonucu dış API sözleşmesi (GS adım 3, ADR-100; docs/03 › Görüşme sonucu; onay
docs/denetim/2026-11-27-gs-dis-sozlesme-api.md): voice-service uygulaması gerçek Postgres'le (PgCallOutcomes, RLS,
denetim kaydı). Tek sonuç şekli ve üç durum, tek 404 (yok / başka kurum / şemasız / analiz başarısız aynı kod ve mesaj),
409, 401'in girdiden önce gelmesi, 422'ler, liste zarfı, imleç döngüsü, yarı açık aralık, süzgeç, kurum ayrımı ve
değersiz denetim kaydı."""
import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.voice_service.dependencies import build_call_outcomes
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import ApiKeyIdentity
from modules.studio.contract import OutcomeSchema, ValueContext
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.domain.call_outcome import build_outcome
from modules.voice.domain.calls import CallSummary

ACTOR = "gs-api"
BASE = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
SCHEMA = {"enabled": True, "name": "memnuniyet",
          "fields": [{"key": "puan", "type": "integer", "description": "Puan", "rule": {"min": 1, "max": 10}}]}


PURPOSES = ("portal-chat", "portal-job", "embed", "task", "system-ingest", "mcp-oauth")


class Keys:
    """`sk-kurum`: müşterinin kurum anahtarı (amaç yok); `sk-<amaç>`: portalın iç anahtarları (K10)."""

    def __init__(self, tenant):
        self._tenant = tenant

    async def authenticate(self, key):
        if key == "sk-kurum":
            return ApiKeyIdentity(key, self._tenant, "team-1", "uygulama", {})
        purpose = key.removeprefix("sk-")
        if purpose in PURPOSES:
            return ApiKeyIdentity(key, self._tenant, "team-1", f"kurum/{purpose}", {"purpose": purpose})
        raise AppError("invalid_api_key", 401, "geçersiz")


class OrgTokens:
    """Kurum belirteci doğrulayıcı: görüşme sonucu uçlarında hiç çağrılmamalı (ret belirteçten önce)."""

    def __init__(self):
        self.calls = 0

    async def verify(self, token):
        self.calls += 1
        raise AssertionError("kurum belirteci görüşme sonucu uçlarında doğrulanmaz")


class Limits:
    async def get(self, tenant_id, limit):
        assert limit == Limit.VOICE_OUTCOMES_PAGE_MAX
        return 10


AUTH = {"authorization": "Bearer sk-kurum"}


def _client(app_engine, tenant, org_tokens=None):
    from apps.voice_service.main import create_app
    app = create_app()
    app.state.api_keys = Keys(tenant)
    app.state.org_tokens = org_tokens or OrgTokens()
    app.state.call_outcomes = build_call_outcomes(async_sessionmaker(app_engine, expire_on_commit=False), Limits())
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def _call(log, sessions, tenant, status="done", schema=True):
    call_id = uuid.uuid4()
    call = CallSummary("anket", 5.0, 1, (None, None), (None, None), (None, None), "silence", (),
                       outcome_schema=SCHEMA if schema else None, assistant_version=2 if schema else None)
    await log.record(tenant, ACTOR, call, call_id, "pending" if status == "pending" else "none")
    if status == "failed":
        async with tenant_session(sessions, tenant) as s:
            await s.execute(text("UPDATE voice_calls SET analysis_status = 'failed' WHERE id = :c"), {"c": call_id})
    return call_id


async def _outcome(sessions, tenant, call_id, at, assistant="anket", values=None, statuses=None, turns=None):
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("""
            INSERT INTO voice_call_outcomes (tenant_id, call_id, assistant, assistant_version, schema_name, "values",
                                             statuses, turns, created_at)
            VALUES (:t, :c, :a, 2, 'memnuniyet', CAST(:v AS jsonb), CAST(:s AS jsonb), CAST(:tu AS jsonb), :at)"""),
            {"t": tenant, "c": call_id, "a": assistant, "at": at,
             "v": json.dumps(values or {"puan": 9}),
             "s": json.dumps(statuses or {"puan": {"status": "ok"}}),
             "tu": json.dumps(turns or {"puan": 1})})


@pytest.fixture
async def world(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    yield sessions, log, acme, globex
    for t in (acme, globex):
        async with tenant_session(sessions, t) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE tenant_id = :t AND actor = :a"), {"t": t, "a": ACTOR})


def _error(r, code, status):
    body = r.json()["error"]
    assert (r.status_code, body["code"]) == (status, code)
    keys = {"code", "message", "request_id"} | ({"details"} if status == 422 else set())
    assert set(body) == keys and body["request_id"] == r.headers["x-request-id"]
    return body


async def test_single_outcome_shape_statuses_and_masked_text(app_engine, world):
    sessions, log, acme, _ = world
    call_id = await _call(log, sessions, acme)
    # neden gerçek doğrulayıcıdan (studio, adım 1c): reddedilen 15 nedene geçmez — uçtan uca bağ
    real = build_outcome(OutcomeSchema.from_dict(SCHEMA).validated(), {"puan": (15, 2)},
                         ValueContext(BASE.date(), "Europe/Istanbul"), lambda t, n: t[:n])
    assert real is not None and real.statuses["puan"]["status"] == "invalid"
    await _outcome(sessions, acme, call_id, BASE,
                   values={"puan": 15, "neden": "Beni [TELEFON] arayın", "onay": "belki"},   # ok dışı saklı değer
                   statuses={"puan": real.statuses["puan"],
                             "neden": {"status": "ok"},
                             "onay": {"status": "unanswered"}},
                   turns={"puan": 2, "neden": 3, "onay": 4})
    async with _client(app_engine, acme) as c:
        r = await c.get(f"/v1/audio/calls/{call_id}/outcome", headers=AUTH)
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"call_id", "assistant", "assistant_version", "schema_name", "created_at", "outcome"}
    assert (body["call_id"], body["assistant"], body["assistant_version"], body["schema_name"]) == (
        str(call_id), "anket", 2, "memnuniyet")
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    reason = body["outcome"]["puan"]["reason"]          # özellik sabitlenir, kesin metin değil (onay eki -api-3)
    assert isinstance(reason, str) and reason and "15" not in reason
    assert body["outcome"] == {
        "puan": {"value": None, "status": "invalid", "turn": None, "reason": reason},
        "neden": {"value": "Beni [TELEFON] arayın", "status": "ok", "turn": 3, "reason": None},
        "onay": {"value": None, "status": "unanswered", "turn": None, "reason": None}}


async def test_not_found_is_one_code_pending_is_409(app_engine, world):
    sessions, log, acme, globex = world
    theirs = await _call(log, sessions, globex)
    await _outcome(sessions, globex, theirs, BASE)
    cases = [uuid.uuid4(), theirs, await _call(log, sessions, acme, schema=False), await _call(log, sessions, acme, status="failed")]
    async with _client(app_engine, acme) as c:
        bodies = [_error(await c.get(f"/v1/audio/calls/{x}/outcome", headers=AUTH), "call_outcome_not_found", 404)
                  for x in cases]
        assert len({b["message"] for b in bodies}) == 1                          # ayrım verilmez
        pending = await _call(log, sessions, acme, status="pending")
        _error(await c.get(f"/v1/audio/calls/{pending}/outcome", headers=AUTH), "analysis_pending", 409)
        purged = await _call(log, sessions, acme, status="pending")              # metni silinmiş: analiz gelmez
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("UPDATE voice_calls SET transcript_purged_at = now() WHERE id = :c"), {"c": purged})
        _error(await c.get(f"/v1/audio/calls/{purged}/outcome", headers=AUTH), "call_outcome_not_found", 404)
        no_schema_pending = await _call(log, sessions, acme, status="pending", schema=False)
        _error(await c.get(f"/v1/audio/calls/{no_schema_pending}/outcome", headers=AUTH), "call_outcome_not_found", 404)
        _error(await c.get("/v1/audio/calls/bozuk/outcome", headers=AUTH), "validation_error", 422)


async def test_auth_comes_first(app_engine, world):
    _, _, acme, _ = world
    async with _client(app_engine, acme) as c:
        _error(await c.get(f"/v1/audio/calls/{uuid.uuid4()}/outcome"), "not_authenticated", 401)
        _error(await c.get("/v1/audio/calls/outcomes", headers={"authorization": "Bearer yanlis"}),
               "invalid_api_key", 401)
        _error(await c.get("/v1/audio/calls/outcomes?cursor=@@bozuk&limit=0"), "not_authenticated", 401)


async def test_cursor_walks_pages_in_order_without_gaps(app_engine, world):
    sessions, log, acme, globex = world
    expected = []
    for i in range(7):                                         # iki çift eşit zaman: eşitlikte call_id sırası
        call_id = await _call(log, sessions, acme)
        at = BASE + timedelta(minutes=i // 2 * 10)
        await _outcome(sessions, acme, call_id, at, assistant="anket" if i != 6 else "diger")
        expected.append((at, call_id))
    theirs = await _call(log, sessions, globex)
    await _outcome(sessions, globex, theirs, BASE)
    expected.sort()
    seen, cursor, pages = [], None, 0
    async with _client(app_engine, acme) as c:
        while True:
            params = {"limit": 3, "since": BASE.isoformat(), "until": (BASE + timedelta(days=1)).isoformat(),
                      **({"cursor": cursor} if cursor else {})}                 # oturum tohumu (bugün) dışarıda
            r = await c.get("/v1/audio/calls/outcomes", headers=AUTH, params=params)
            assert r.status_code == 200, r.text
            body = r.json()
            assert set(body) == {"data", "next_cursor"}
            assert body["data"]                                                  # sonda boş sayfa yok
            seen += [uuid.UUID(o["call_id"]) for o in body["data"]]
            pages += 1
            cursor = body["next_cursor"]
            if cursor is None:
                break
        assert pages == 3 and seen == [c_id for _, c_id in expected]             # çakışmasız, eksiksiz, sıralı
        assert theirs not in seen                                                # başka kurum yok
        only = (await c.get("/v1/audio/calls/outcomes", headers=AUTH, params={"assistant": "diger"})).json()
        assert [o["assistant"] for o in only["data"]] == ["diger"] and only["next_cursor"] is None
        window = {"since": (BASE + timedelta(minutes=10)).isoformat(), "until": (BASE + timedelta(minutes=30)).isoformat()}
        inside = (await c.get("/v1/audio/calls/outcomes", headers=AUTH, params=window)).json()["data"]
        assert {o["created_at"][:16] for o in inside} == {"2026-11-20T09:10", "2026-11-20T09:20"}   # since dahil, until hariç
        same = {"since": BASE.isoformat(), "until": BASE.isoformat()}
        assert (await c.get("/v1/audio/calls/outcomes", headers=AUTH, params=same)).json() == {
            "data": [], "next_cursor": None}


@pytest.mark.parametrize("params", [
    {"since": "2026-11-21T00:00:00+00:00", "until": "2026-11-20T00:00:00+00:00"},
    {"since": "2026-11-20T00:00:00"},                                            # saat dilimsiz
    {"since": "dün"},
    {"cursor": "@@bozuk"},
    {"limit": 0},
    {"limit": 11},                                                               # tavan + 1
])
async def test_invalid_list_input_is_422(app_engine, world, params):
    _, _, acme, _ = world
    async with _client(app_engine, acme) as c:
        _error(await c.get("/v1/audio/calls/outcomes", headers=AUTH, params=params), "validation_error", 422)


async def test_reads_are_audited_without_values(app_engine, world):
    sessions, log, acme, _ = world
    call_id = await _call(log, sessions, acme)
    await _outcome(sessions, acme, call_id, BASE, values={"puan": 7})
    await _outcome(sessions, acme, await _call(log, sessions, acme), BASE + timedelta(minutes=1))
    async with tenant_session(sessions, acme) as s:                  # denetim kaydı yalnızca eklenir: bu testin satırları
        start = (await s.execute(text("SELECT clock_timestamp()"))).scalar_one()
    async with _client(app_engine, acme) as c:
        assert (await c.get(f"/v1/audio/calls/{call_id}/outcome", headers=AUTH)).status_code == 200
        assert (await c.get("/v1/audio/calls/outcomes", headers=AUTH, params={"assistant": "anket"})).status_code == 200
        page = await c.get("/v1/audio/calls/outcomes", headers=AUTH, params={"assistant": "anket", "limit": 1})
        assert len(page.json()["data"]) == 1 and page.json()["next_cursor"] is not None
    async with tenant_session(sessions, acme) as s:
        rows = (await s.execute(text("""
            SELECT action, resource, detail FROM audit_log WHERE tenant_id = :t AND action LIKE 'voice.call_outcome%'
               AND created_at >= :start ORDER BY created_at"""), {"t": acme, "start": start})).all()
    assert [(r.action, r.resource) for r in rows] == [("voice.call_outcome_read", str(call_id)),
                                                      ("voice.call_outcomes_listed", None),
                                                      ("voice.call_outcomes_listed", None)]
    # sayı istemciye verilen satır: sonraki sayfa yoklaması (bir fazlası) sayılmaz
    assert [r.detail for r in rows] == [{"by": "uygulama"}, {"by": "uygulama", "count": 2},
                                        {"by": "uygulama", "count": 1}]


def test_outcome_routes_are_in_openapi():
    from apps.voice_service.main import create_app
    spec = create_app().openapi()
    assert "/v1/audio/calls/{call_id}/outcome" in spec["paths"]
    listing = spec["paths"]["/v1/audio/calls/outcomes"]["get"]
    assert {p["name"] for p in listing["parameters"]} == {"assistant", "since", "until", "limit", "cursor"}
    schema = listing["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/CallOutcomePage"}


ROUTES = ("/v1/audio/calls/{id}/outcome", "/v1/audio/calls/outcomes")


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("purpose", PURPOSES)
async def test_internal_keys_are_refused_before_org_token_and_input(app_engine, world, route, purpose):
    """K10 (security şart 1; onay eki docs/denetim/2026-11-27-gs-dis-sozlesme-api-2.md): amaçlı her iç anahtar 403
    `forbidden` — kurum belirteci geçerli de olsa, hiç doğrulanmadan; bozuk girdi 422'ye varmadan; denetim kaydı yok."""
    sessions, log, acme, _ = world
    call_id = await _call(log, sessions, acme)
    await _outcome(sessions, acme, call_id, BASE)
    tokens = OrgTokens()
    headers = {"authorization": f"Bearer sk-{purpose}", "x-hisar-org-token": "gecerli-belirtec"}
    async with tenant_session(sessions, acme) as s:
        start = (await s.execute(text("SELECT clock_timestamp()"))).scalar_one()
    async with _client(app_engine, acme, tokens) as c:
        good = route.format(id=call_id)
        bad = route.format(id="bozuk")
        for path, params in ((good, {}), (bad, {"limit": 0, "since": "2026-11-20T00:00:00"})):
            r = await c.get(path, headers=headers, params=params)
            body = _error(r, "forbidden", 403)
            assert "outcome" not in r.json() and "data" not in r.json() and body["message"]
        r = await c.get(good, headers={"authorization": f"Bearer sk-{purpose}"})        # belirteç başlığı yok
        _error(r, "forbidden", 403)
        ok = await c.get(good, headers=AUTH)                                            # kurum anahtarı: 200
        assert ok.status_code == 200, ok.text
    assert tokens.calls == 0
    async with tenant_session(sessions, acme) as s:
        audited = (await s.execute(text("""
            SELECT detail->>'by' FROM audit_log WHERE tenant_id = :t AND action LIKE 'voice.call_outcome%'
               AND created_at >= :start"""), {"t": acme, "start": start})).scalars().all()
    assert audited == ["uygulama"]                                  # yalnızca kurum anahtarının okuması


async def test_written_outcome_is_read_back_end_to_end(app_engine, world):
    """Dikiş testi (Faz 1 hat incelemesi): biletin şeması (`OutcomeSchema.to_dict`) → `parse_summary` → kayıt →
    `save_analysis(build_outcome(...))` → dış uç; elle INSERT yok."""
    from modules.voice.domain.call_analysis import CallAnalysis
    from modules.voice.domain.calls import parse_summary
    sessions, _, acme, _ = world
    schema = OutcomeSchema.from_dict(SCHEMA).validated()
    body = {"assistant": "anket", "duration_s": 5, "turns": 1, "end_reason": "silence",
            "outcome": schema.to_dict(), "assistant_version": 3}
    call = parse_summary(body)
    seen: list = []

    class Events:
        def __init__(self, s):
            pass

        async def publish(self, event):
            seen.append(event)
    log = PgCallLog(sessions, events=Events)
    call_id = uuid.uuid4()
    await log.record(acme, ACTOR, call, call_id, "pending", "mühürlü")
    pending = await log.pending(acme, call_id)
    assert pending is not None and pending.outcome == schema
    outcome = build_outcome(pending.outcome, {"puan": (11, 0)}, ValueContext(BASE.date(), "Europe/Istanbul"),
                            lambda t, n: t[:n])
    await log.save_analysis(acme, call_id, CallAnalysis("Özet", "neutral", (), "", (), None), outcome)
    assert len(seen) == 1
    async with _client(app_engine, acme) as c:
        r = await c.get(f"/v1/audio/calls/{call_id}/outcome", headers=AUTH)
    assert r.status_code == 200, r.text
    got = r.json()
    assert (got["assistant"], got["assistant_version"], got["schema_name"]) == ("anket", 3, "memnuniyet")
    puan = got["outcome"]["puan"]
    assert (puan["value"], puan["status"], puan["turn"]) == (None, "invalid", None)
    assert isinstance(puan["reason"], str) and "11" not in puan["reason"]
