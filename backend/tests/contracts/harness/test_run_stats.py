"""harness `RunStats` (ANAYASA §9 sözleşme testi; ADR-031, ADR-050, KK, KK-C; DZ3 A1). Aynı testler sahte kapsama
(`FakeRunStats`, `uow.runs`) ve Postgres'e (`PgAssistantRunRepository`; RLS).

Sahte koşu özetini hesaplamaz: portal testleri kurum başına hazır satır verir (`world.run_stats`). Bu yüzden senaryo bir
kez yazılır: aynı koşular Postgres'e kayıt yoluyla (`PgRunLog`) yazılır, sahteye ise beklenen satırlar hazır verilir;
iki taraf aynı beklentiyle karşılaştırılır. Böylece gerçek SQL'in verdiği satırların şekli (anahtarlar, türler,
sıralama) ve sahtenin süzgeçleri (kısa ad, kanal, bitiş, `before`, `limit`, kişi, kurum) tek testte doğrulanır.
Toplamın ayrıntısı (yüzdelik, değerlendirme hariç, aralık sınırları, saklama) `tests/db/test_assistant_runs.py`'de;
sahte tarih aralığına ve kısa ada göre özet satırı süzmez (hazır satır o süzgecin sonucudur), bu iki süzgeç burada
yalnızca Postgres tarafında sınanır.

Kullanıcı tarafı — portal kullanım / içgörü / koşu izi / değer raporu ekranları ve kişi bütçesi şuna dayanır:
- özet satırları yalnızca kendi kurumunun koşularından; değerlendirme ve önizleme koşuları özetlere girmez ama koşu
  listesinde görünür; satır anahtarları ve türleri aşağıdaki gibi (gün `date`, zaman saat dilimli, kimlik UUID);
- koşu listesi en yeni önce, kanal / bitiş / `before` süzgeçli, en çok `limit`; tek koşu ayrıntısı iz alanlarıyla,
  başka kurumun koşusu None;
- kişi ve son kullanıcı kırılımı en çok kullanan önce; `tokens_since` kişi verilirse yalnızca o kişi.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.contract import RunStats
from modules.harness.domain.run_record import RunRecord, ToolCall
from tests.contracts.harness.support import sql, tables

TODAY = datetime.now(UTC).date()
BASE = datetime.combine(TODAY, time(12), UTC)         # gün dönümünden uzak: gün ve saat kesin
START, END = TODAY - timedelta(days=1), TODAY
TZ = "Europe/Istanbul"                                 # UTC+3: 12.00 → 15.00
RUN_COLS = ("id", "assistant_slug", "channel", "started_at", "duration_ms", "outcome", "error_code", "error_category",
            "guard_rule", "request_id", "prompt_tokens", "completion_tokens", "model_role", "turns", "retries",
            "fallback_used", "finish", "tool_calls")


def _records(s: str, s2: str, user: str, end_user: str) -> dict[str, list[RunRecord]]:
    run = RunRecord(s, "portal", BASE, 100, "answered", finish="answered")
    return {"acme": [
        replace(run, tool_calls=(ToolCall("mcp:Sis/oku", True), ToolCall("search_documents", True)),
                timeline=({"k": "retry", "reason": "empty"},), user_subject=user, prompt_tokens=10,
                completion_tokens=5, model_role="strong", turns=2, retries=1),
        replace(run, channel="api", started_at=BASE + timedelta(minutes=1), duration_ms=300, outcome="error",
                error_code="content_blocked", error_category="guard", guard_rule="TCKN", request_id="ab" * 16,
                end_user=end_user, prompt_tokens=20, finish="error"),
        replace(run, assistant_slug=s2, channel="task", started_at=BASE + timedelta(minutes=2), duration_ms=200,
                outcome="not_found", user_subject=user, prompt_tokens=1, completion_tokens=1, finish="not_found"),
        replace(run, channel="eval", started_at=BASE + timedelta(minutes=3), duration_ms=50),   # özete girmez
    ], "globex": [replace(run, duration_ms=10, user_subject=user, prompt_tokens=2, completion_tokens=1)]}


def _row(r: RunRecord, run_id) -> dict:
    tools = [{"tool": c.tool, "ok": c.ok, **({"error": c.error} if c.error else {})} for c in r.tool_calls]
    return {"id": run_id, "assistant_slug": r.assistant_slug, "channel": r.channel, "started_at": r.started_at,
            "duration_ms": r.duration_ms, "outcome": r.outcome, "error_code": r.error_code,
            "error_category": r.error_category, "guard_rule": r.guard_rule, "request_id": r.request_id,
            "prompt_tokens": r.prompt_tokens, "completion_tokens": r.completion_tokens, "model_role": r.model_role,
            "turns": r.turns, "retries": r.retries, "fallback_used": r.fallback_used, "finish": r.finish,
            "tool_calls": tools}


def _detail(r: RunRecord, run_id) -> dict:
    return _row(r, run_id) | {"timeline": list(r.timeline), "context_tokens": r.context_tokens,
                              "history_dropped": r.history_dropped, "api_run_id": None}


def _expected(s, s2, user, end_user, recs, ids) -> dict:
    """Senaryonun beklenen satırları — sahtenin hazır satırları da bunlar (`world.run_stats` biçimi)."""
    r1, r2, r3, r4 = recs["acme"]
    i1, i2, i3, i4 = ids["acme"]
    (g1,), (gi,) = recs["globex"], ids["globex"]
    acme = {
        "per_assistant": [
            {"assistant_slug": s, "runs": 2, "answered": 1, "not_found": 0, "errors": 1, "avg_ms": 200, "p95_ms": 290,
             "avg_context_tokens": None, "windowed": 0},
            {"assistant_slug": s2, "runs": 1, "answered": 0, "not_found": 1, "errors": 0, "avg_ms": 200,
             "p95_ms": 200, "avg_context_tokens": None, "windowed": 0}],
        "daily": [{"assistant_slug": s, "day": TODAY, "runs": 2, "errors": 1, "not_found": 0, "p95_ms": 290},
                  {"assistant_slug": s2, "day": TODAY, "runs": 1, "errors": 0, "not_found": 1, "p95_ms": 200}],
        "activity": [{"dow": TODAY.isoweekday(), "hour": 15, "runs": 2}],
        "channels": [{"day": TODAY, "channel": "api", "runs": 1}, {"day": TODAY, "channel": "portal", "runs": 1}],
        "categories": [{"assistant_slug": s, "error_category": "guard", "n": 1}],
        "guards": [{"rule": "TCKN", "n": 1}],
        "reliability": [{"reason": "empty", "n": 1}],
        "connections": [{"connection": "Sis", "calls": 1, "failed": 0, "unreachable": 0, "tool_error": 0,
                         "timeout": 0}],
        "recent": [{"id": i2, "started_at": r2.started_at, "assistant_slug": s, "error_code": "content_blocked",
                    "error_category": "guard", "guard_rule": "TCKN", "request_id": "ab" * 16}],
        "runs": [_detail(r, i) for r, i in ((r4, i4), (r3, i3), (r2, i2), (r1, i1))],
        "end_users": [{"end_user": end_user, "runs": 1, "prompt_tokens": 20, "completion_tokens": 0, "errors": 1,
                       "last_at": r2.started_at}],
        "users": [{"user_subject": user, "runs": 2, "prompt_tokens": 11, "completion_tokens": 6, "errors": 0,
                   "assistants": 2, "last_at": r3.started_at}],
        "value": [{"assistant_slug": s, "done": 1, "task_runs": 0, "people": 1},
                  {"assistant_slug": s2, "done": 0, "task_runs": 1, "people": 1}],
        "month_tokens": {user: 17},
    }
    return {"acme": acme, "globex": {"runs": [_detail(g1, gi)], "month_tokens": {user: 3}}}


@pytest.fixture
async def seeded(scope):
    """→ (taraf, beklenen satırlar, kısa ad, ikinci kısa ad, kişi, son kullanıcı, koşu kimlikleri)."""
    tag = uuid4().hex[:8]
    # kısa adlar sıralamada harmanlamadan bağımsız (rsa < rsb; "-" Postgres harmanlamasında yok sayılır)
    s, s2, user, end_user = f"rsa-{tag}", f"rsb-{tag}", f"u-{tag}", f"eu-{tag}"
    recs = _records(s, s2, user, end_user)
    tenants = {"acme": scope.acme, "globex": scope.globex}
    if scope.fake:
        ids = {k: [uuid4() for _ in v] for k, v in recs.items()}
        expected = _expected(s, s2, user, end_user, recs, ids)
        scope.world.run_stats = {tenants[k]: v for k, v in expected.items()}
        yield scope, expected, s, s2, user, end_user, ids
        return
    log = PgRunLog(scope.sessions)
    ids = {}
    for name, records in recs.items():
        for r in records:
            await log.record(tenants[name], r)
        rows = await sql(scope, tenants[name], "SELECT id, started_at, channel FROM runs WHERE tenant_id = :t AND "
                                                "assistant_slug IN (:a, :b)", a=s, b=s2)
        by_key = {(row.started_at, row.channel): row.id for row in rows}
        ids[name] = [by_key[(r.started_at, r.channel)] for r in records]
    try:
        yield scope, _expected(s, s2, user, end_user, recs, ids), s, s2, user, end_user, ids
    finally:
        for tenant in tenants.values():
            await sql(scope, tenant, "DELETE FROM runs WHERE tenant_id = :t AND assistant_slug IN (:a, :b)", a=s, b=s2)


def _ours(rows: list[dict], *slugs: str) -> list[dict]:
    return [r for r in rows if r["assistant_slug"] in slugs]


async def test_summaries(seeded):
    side, exp, s, s2, _user, _eu, _ids = seeded
    e = exp["acme"]
    async with tables(side, side.acme) as t:
        runs: RunStats = t.runs
        assert _ours(await runs.per_assistant(START, END), s, s2) == e["per_assistant"]      # en çok koşan önce
        assert await runs.per_assistant(START, END, s) == e["per_assistant"][:1]
        assert _ours(await runs.daily(START, END), s, s2) == e["daily"]
        assert await runs.daily(START, END, s2) == e["daily"][1:]
        assert await runs.activity(START, END, TZ, s) == e["activity"]
        assert await runs.channels_daily(START, END, s) == e["channels"]
        assert _ours(await runs.errors_by_category(START, END), s, s2) == e["categories"]
        assert await runs.errors_by_category(START, END, s2) == []
        assert await runs.guard_blocks(START, END, s) == e["guards"]
        assert await runs.reliability(START, END, s) == e["reliability"]
        assert await runs.connections(START, END, s) == e["connections"]
        assert await runs.recent_errors(START, END, 10, s) == e["recent"]
        assert await runs.recent_errors(START, END, 10, s2) == []
        value = sorted(_ours(await runs.value(START, END), s, s2), key=lambda r: r["assistant_slug"])
        assert value == sorted(e["value"], key=lambda r: r["assistant_slug"])
        if not side.fake:                                     # sahte hazır satırı süzmez (bkz. dosya başı)
            yesterday = TODAY - timedelta(days=1)
            assert _ours(await runs.per_assistant(yesterday, yesterday), s, s2) == []
            assert await runs.activity(START, END, TZ, s2) == [{"dow": TODAY.isoweekday(), "hour": 15, "runs": 1}]
            assert await runs.guard_blocks(START, END, s2) == []
            assert await runs.activity(START, END, "UTC", s) == [{"dow": TODAY.isoweekday(), "hour": 12, "runs": 2}]


async def test_people_and_tokens(seeded):
    side, exp, _s, _s2, user, end_user, _ids = seeded
    e = exp["acme"]
    async with tables(side, side.acme) as t:
        assert [r for r in await t.runs.end_users(START, END, 500) if r["end_user"] == end_user] == e["end_users"]
        assert [r for r in await t.runs.users(START, END, 500) if r["user_subject"] == user] == e["users"]
        assert await t.runs.tokens_since(BASE - timedelta(hours=1), user) == {user: 17}
        assert (await t.runs.tokens_since(BASE - timedelta(hours=1)))[user] == 17
        assert await t.runs.tokens_since(BASE - timedelta(hours=1), f"yok-{user}") == {}
    async with tables(side, side.globex) as t:                # kurum yalnızca kendi kişisini görür
        assert await t.runs.tokens_since(BASE - timedelta(hours=1), user) == {user: 3}


async def test_run_list_and_trace(seeded):
    side, exp, s, s2, _user, _eu, ids = seeded
    i1, i2, i3, i4 = ids["acme"]
    rows = {r["id"]: r for r in exp["acme"]["runs"]}

    def cols(found: list[dict]) -> list[dict]:
        """Liste satırının anahtarları (sahtenin hazır satırı iz alanlarını da taşıyabilir)."""
        return [{k: r[k] for k in RUN_COLS} for r in found]

    async with tables(side, side.acme) as t:
        runs: RunStats = t.runs
        listed = await runs.list_runs(START, END, s, None, None, 10)
        assert [r["id"] for r in listed] == [i4, i2, i1]                    # değerlendirme dahil, en yeni önce
        assert cols(listed) == cols([rows[i4], rows[i2], rows[i1]])
        if not side.fake:
            assert set(listed[0]) == set(RUN_COLS)
        assert [r["id"] for r in await runs.list_runs(START, END, s, "api", None, 10)] == [i2]
        assert [r["id"] for r in await runs.list_runs(START, END, s, None, "error", 10)] == [i2]
        assert [r["id"] for r in await runs.list_runs(START, END, s, None, None, 1)] == [i4]
        assert [r["id"] for r in await runs.list_runs(START, END, s, None, None, 10, before=BASE + timedelta(
            minutes=1))] == [i1]
        assert [r["id"] for r in await runs.list_runs(START, END, s2, None, None, 10)] == [i3]
        assert await runs.get_run(i1) == rows[i1]
        assert await runs.get_run(uuid4()) is None
    async with tables(side, side.globex) as t:
        assert [r["id"] for r in await t.runs.list_runs(START, END, s, None, None, 10)] == ids["globex"]
        assert await t.runs.get_run(i1) is None


# --- Kurumun günü (BK D3): aralık sınırı ve günlük gruplama kurumun diliminde -----------------------------------------
def _midnight() -> tuple[date, datetime, datetime]:
    """Kurum saatiyle D 23:30 ve D+1 00:30 (UTC'de ikisi de D günü) → (D, geç koşu, erken koşu)."""
    zone, day = ZoneInfo(TZ), TODAY - timedelta(days=3)
    late = datetime.combine(day, time(23, 30), zone).astimezone(UTC)
    early = datetime.combine(day + timedelta(days=1), time(0, 30), zone).astimezone(UTC)
    return day, late, early


@pytest.fixture
async def midnight(scope):
    """Postgres tarafı: iki koşu kayıt yoluyla yazılır. Sahte gün süzmez (dosya başı): gün sınırı orada ölçülemez."""
    if scope.fake:
        pytest.skip("sahte tarih aralığına ve güne göre süzmez; gün sınırı yalnızca Postgres tarafında ölçülür")
    slug = f"gy-{uuid4().hex[:8]}"
    day, late, early = _midnight()
    log = PgRunLog(scope.sessions)
    for at in (late, early):
        await log.record(scope.acme, RunRecord(slug, "portal", at, 100, "answered", finish="answered"))
    try:
        yield scope, slug, day, late
    finally:
        await sql(scope, scope.acme, "DELETE FROM runs WHERE tenant_id = :t AND assistant_slug = :a", a=slug)


async def test_tenant_day_is_consistent_across_midnight(midnight):
    """[D, D] penceresinde yalnızca D 23:30 sayılır; günlük döküm özetle, kanal dökümü ve değer raporu aynı sayıyı
    verir; gün `zoneinfo` ile hesaplanan kurum günü."""
    side, slug, day, late = midnight
    async with tables(side, side.acme) as t:
        runs: RunStats = t.runs
        per = await runs.per_assistant(day, day, slug, timezone=TZ)
        daily = await runs.daily(day, day, slug, timezone=TZ)
        channels = await runs.channels_daily(day, day, slug, timezone=TZ)
        value = _ours(await runs.value(day, day, timezone=TZ), slug)
        listed = await runs.list_runs(day, day, slug, None, None, 10, timezone=TZ)
    assert sum(r["runs"] for r in daily) == sum(r["runs"] for r in per) == 1
    assert [r["day"] for r in daily] == [late.astimezone(ZoneInfo(TZ)).date()]
    assert sum(r["runs"] for r in channels) == 1 and [r["day"] for r in channels] == [day]
    assert [r["done"] for r in value] == [1]
    assert [r["started_at"] for r in listed] == [late]


# BK adım 15'te silinir
async def test_without_timezone_the_day_is_utc(midnight):
    """Geçiş (B8 genişlet): dilim verilmezse UTC günü — iki koşu da D'de; sonuç `timezone="UTC"` ile aynı."""
    side, slug, day, _late = midnight
    async with tables(side, side.acme) as t:
        runs: RunStats = t.runs
        assert await runs.per_assistant(day, day, slug) == await runs.per_assistant(day, day, slug, timezone="UTC")
        assert sum(r["runs"] for r in await runs.daily(day, day, slug)) == 2


async def test_dated_methods_accept_timezone(scope):
    """Sözleşme imzası (sahte ve Postgres): tarih aralıklı yöntemler `timezone` anahtar sözcüğüyle çağrılır."""
    day, slug = TODAY, f"tz-{uuid4().hex[:8]}"
    async with tables(scope, scope.acme) as t:
        runs: RunStats = t.runs
        for found in (await runs.per_assistant(day, day, slug, timezone=TZ), await runs.daily(day, day, slug, timezone=TZ),
                      await runs.channels_daily(day, day, slug, timezone=TZ),
                      await runs.errors_by_category(day, day, slug, timezone=TZ),
                      await runs.guard_blocks(day, day, slug, timezone=TZ),
                      await runs.reliability(day, day, slug, timezone=TZ),
                      await runs.connections(day, day, slug, timezone=TZ),
                      await runs.recent_errors(day, day, 10, slug, timezone=TZ),
                      await runs.list_runs(day, day, slug, None, None, 10, timezone=TZ),
                      await runs.end_users(day, day, 10, timezone=TZ), await runs.users(day, day, 10, timezone=TZ),
                      await runs.value(day, day, timezone=TZ)):
            assert isinstance(found, list)
