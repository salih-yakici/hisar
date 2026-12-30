"""Asistan koşu özeti (ADR-031; göç 0055 `runs`): agent-service yazar, portal kendi kurumununkini toplar; RLS
kurumları ayırır; değerlendirme koşuları ölçüye girmez; biten koşu değiştirilemez; `hisar_ro` yalnızca içeriksiz
sütunları okur; süpürücü saklama süresi dolanı siler."""
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.adapters.pg_run_stats import PgAssistantRunRepository
from modules.harness.domain.run_record import RunRecord, ToolCall
from modules.harness.workflows.retention import PgHarnessRetentionScope

NOW = datetime.now(UTC)
TODAY = NOW.date()
TZ = "UTC"            # kayıtlar ve TODAY UTC'de; kurumun günü dilimli çağrıyla (BK D3)


def _run(slug="ik", ms=1000, outcome="answered", channel="portal", started=NOW, **kw):
    code = kw.pop("code", None)
    return RunRecord(slug, channel, started, ms, outcome, code, kw.pop("category", None), kw.pop("rule", None),
                     kw.pop("tools", ()), kw.pop("rid", None))


async def _stats(app_engine, tenant, start=TODAY - timedelta(days=1), end=TODAY):
    async with tenant_session(async_sessionmaker(app_engine), tenant) as s:
        repo = PgAssistantRunRepository(s, tenant)
        return (await repo.per_assistant(start, end, timezone=TZ), await repo.errors_by_category(start, end, timezone=TZ),
                await repo.guard_blocks(start, end, timezone=TZ), await repo.connections(start, end, timezone=TZ),
                await repo.recent_errors(start, end, 10, timezone=TZ))


async def test_runs_are_aggregated_per_tenant_without_eval(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    mcp_ok, mcp_down = ToolCall("mcp:İK Sistemi/izin", True), ToolCall("mcp:İK Sistemi/izin", False, "unreachable")
    for ms in (100, 200, 300, 400, 10_000):
        await log.record(acme, _run(ms=ms, tools=(ToolCall("search_documents", True), mcp_ok)))
    await log.record(acme, _run(outcome="not_found", ms=500, tools=(mcp_down,)))
    await log.record(acme, _run(outcome="error", code="content_blocked", category="guard", rule="TCKN",
                                rid="ab" * 16))
    await log.record(acme, _run(outcome="error", code="content_blocked", category="guard", rule="word"))
    await log.record(acme, _run(outcome="error", ms=99_999, channel="eval", code="model_timeout",
                                category="timeout"))                                    # ölçüye girmez
    await log.record(globex, _run(slug="satis"))

    per, cats, guards, conns, recent = await _stats(app_engine, acme)
    (ik,) = per
    assert (ik["runs"], ik["answered"], ik["not_found"], ik["errors"]) == (8, 5, 1, 2)
    assert ik["p95_ms"] > 1000 and ik["p95_ms"] < 99_999                                  # eval yok
    assert cats == [{"assistant_slug": "ik", "error_category": "guard", "n": 2}]
    assert {g["rule"]: g["n"] for g in guards} == {"TCKN": 1, "word": 1}
    assert [(c["connection"], c["calls"], c["failed"], c["unreachable"]) for c in conns] == [("İK Sistemi", 6, 1, 1)]
    assert recent[0]["error_code"] == "content_blocked" and {r["request_id"] for r in recent} == {"ab" * 16, None}
    assert [p["assistant_slug"] for p in (await _stats(app_engine, globex))[0]] == ["satis"]   # RLS


async def test_rows_cannot_be_rewritten_and_retention_sweeps(app_engine, ro_engine, tenants):
    acme = tenants["acme"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    await log.record(acme, _run(slug="eski", started=NOW - timedelta(days=120)))
    await log.record(acme, _run(slug="yeni"))
    with pytest.raises(DBAPIError, match="biten koşu değiştirilemez"):                   # göç 0055 tetikleyicisi
        async with tenant_session(async_sessionmaker(app_engine), acme) as s:
            await s.execute(text("UPDATE runs SET outcome = 'answered' WHERE tenant_id = :t AND assistant_slug = 'yeni'"),
                            {"t": acme})
    async with ro_engine.connect() as conn:                                               # hisar_ro: özet evet, içerik hayır
        await conn.execute(text("SELECT assistant_slug, outcome, duration_ms FROM runs LIMIT 1"))
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT input FROM runs LIMIT 1"))
    with pytest.raises(DBAPIError):                                                       # içerik alanı yok, biçim
        await log.record(acme, _run(rule="kötü kelime var"))
    async with PgHarnessRetentionScope(async_sessionmaker(app_engine, expire_on_commit=False))(acme) as store:
        assert await store.purge_assistant_runs(timedelta(days=90)) >= 1
    per = (await _stats(app_engine, acme, start=date(2020, 1, 1)))[0]
    assert "eski" not in {p["assistant_slug"] for p in per} and "yeni" in {p["assistant_slug"] for p in per}


async def test_stopped_and_failed_runs_count_in_the_monthly_budget(app_engine, tenants):
    """KAY (TL 2026-12-30): durdurulan ve hata veren koşunun o ana kadarki tokenı kişinin aylık bütçesine girer."""
    from dataclasses import replace
    from uuid import uuid4

    acme, subject = tenants["acme"]["tenant"], f"u-{uuid4().hex}"
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgRunLog(sessions)
    for run, tokens in ((_run(), 100), (_run(outcome="cancelled"), 20),
                        (_run(outcome="error", code="model_timeout", category="timeout"), 3)):
        await log.record(acme, replace(run, prompt_tokens=tokens, user_subject=subject))
    assert await log.month_tokens(acme, subject, NOW - timedelta(days=1)) == 123          # koşu başındaki denetim
    async with tenant_session(sessions, acme) as s:                                       # Analitik'teki bütçe çubuğu
        assert await PgAssistantRunRepository(s, acme).tokens_since(NOW - timedelta(days=1), subject) == {subject: 123}


async def test_member_usage_month_tokens_and_forgetting(app_engine, tenants):
    """KK (göç 0082): kişi başına kırılım ve aylık toplam; biten satırda yalnızca kişinin kimliği boşaltılabilir."""
    from dataclasses import replace

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgRunLog(sessions)
    subject = f"u-{__import__('uuid').uuid4().hex}"
    await log.record(acme, replace(_run(slug="kk-a"), prompt_tokens=700, completion_tokens=300, user_subject=subject))
    await log.record(acme, replace(_run(slug="kk-b", outcome="error", code="model_timeout", category="timeout"),
                                   prompt_tokens=100, user_subject=subject))
    await log.record(acme, replace(_run(slug="kk-a", started=NOW - timedelta(days=40)), prompt_tokens=9000,
                                   user_subject=subject))                                  # geçen dönem
    await log.record(globex, replace(_run(slug="kk-a"), prompt_tokens=5, user_subject=subject))   # başka kurum
    assert await log.month_tokens(acme, subject, NOW - timedelta(days=1)) == 1100
    async with tenant_session(sessions, acme) as s:
        repo = PgAssistantRunRepository(s, acme)
        (row,) = [r for r in await repo.users(TODAY - timedelta(days=1), TODAY, 500, timezone=TZ) if r["user_subject"] == subject]
        assert (row["runs"], row["prompt_tokens"], row["completion_tokens"], row["errors"], row["assistants"]) == \
            (2, 800, 300, 1, 2)
        assert (await repo.tokens_since(NOW - timedelta(days=1), subject)) == {subject: 1100}
    with pytest.raises(DBAPIError, match="biten koşu değiştirilemez"):                   # kimlikle başka alan değişmez
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("UPDATE runs SET user_subject = NULL, prompt_tokens = 0 WHERE user_subject = :u"),
                            {"u": subject})
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE runs SET user_subject = NULL WHERE user_subject = :u"), {"u": subject})
    assert await log.month_tokens(acme, subject, NOW - timedelta(days=1)) == 0


async def test_context_pressure_is_aggregated(app_engine, tenants):
    """ADR-032: ortalama bağlam (KV baskısı) ve geçmişi kırpılan koşu sayısı."""
    from dataclasses import replace

    acme = tenants["acme"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    await log.record(acme, replace(_run(slug="baglam"), context_tokens=4000, history_dropped=3))
    await log.record(acme, replace(_run(slug="baglam"), context_tokens=2000))
    (row,) = [p for p in (await _stats(app_engine, acme))[0] if p["assistant_slug"] == "baglam"]
    assert (row["avg_context_tokens"], row["windowed"]) == (3000, 1)


async def test_ops_health_counts_across_tenants_only_for_ops(app_engine, ops_engine, tenants):
    """ADR-032: operatör kurumlar arası yalnızca sayıları görür; uygulama rolü çağıramaz; eval hariç."""
    from datetime import UTC, datetime, timedelta

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    await log.record(acme, _run(slug="saglik", outcome="error", code="model_timeout", category="timeout"))
    await log.record(acme, _run(slug="saglik"))
    await log.record(acme, _run(slug="saglik", outcome="error", code="content_blocked", category="guard"))
    await log.record(acme, _run(slug="saglik", channel="eval"))
    await log.record(globex, _run(slug="saglik-globex"))
    since = datetime.now(UTC) - timedelta(days=1)
    async with ops_engine.connect() as conn:
        rows = {(r.tenant_id, r.assistant_slug): r for r in
                await conn.execute(text("SELECT * FROM assistant_ops_health(:s)"), {"s": since})}
        cols = list((await conn.execute(text("SELECT * FROM assistant_ops_health(:s) LIMIT 0"), {"s": since})).keys())
    row = rows[(acme, "saglik")]
    assert (row.runs, row.errors, row.our_errors, row.answered) == (3, 2, 1, 1)               # eval sayılmaz
    assert (globex, "saglik-globex") in rows
    assert not {"request_id", "content", "user_id", "guard_rule"} & set(cols)
    with pytest.raises(DBAPIError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT * FROM assistant_ops_health(now())"))


async def test_run_trace_is_written_listed_and_isolated(app_engine, tenants):
    """ADR-050 (göç 0043): içeriksiz zaman çizelgesi yazılır; liste süzgeçleri ve tek koşu; kiracı ayrımı."""
    from dataclasses import replace

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    timeline = ({"k": "model", "ms": 900, "tokens": 300, "tools": 1},
                {"k": "tool", "tool": "mcp:İK/izin", "ok": True, "ms": 120, "count": 2},
                {"k": "model", "ms": 700, "tokens": 0, "problem": "empty"}, {"k": "retry", "reason": "empty"})
    empty = replace(_run(slug="iz", outcome="error", code="empty_answer", category="model"), model_role="strong",
                    turns=4, retries=2, fallback_used=True, finish="empty", timeline=timeline)
    await log.record(acme, empty)
    await log.record(acme, replace(_run(slug="iz", started=NOW - timedelta(minutes=5)), finish="answered",
                                   turns=1, timeline=({"k": "model", "ms": 400, "tokens": 50},)))
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        repo = PgAssistantRunRepository(s, acme)
        rows = await repo.list_runs(TODAY - timedelta(days=1), TODAY, "iz", None, None, 50, timezone=TZ)
        assert [r["finish"] for r in rows] == ["empty", "answered"]
        only = await repo.list_runs(TODAY - timedelta(days=1), TODAY, "iz", None, "empty", 50, timezone=TZ)
        assert len(only) == 1 and only[0]["retries"] == 2 and only[0]["fallback_used"]
        detail = await repo.get_run(only[0]["id"])
        assert [e["k"] for e in detail["timeline"]] == ["model", "tool", "model", "retry"]
        assert detail["model_role"] == "strong" and detail["turns"] == 4
        recent = await repo.recent_errors(TODAY - timedelta(days=1), TODAY, 10, "iz", timezone=TZ)
        assert recent[0]["id"] == only[0]["id"]
        run_id = only[0]["id"]
    async with tenant_session(async_sessionmaker(app_engine), globex) as s:
        assert await PgAssistantRunRepository(s, globex).get_run(run_id) is None               # RLS + ANAYASA §7.1
    # Durdurulan koşu (göç 0081): hata sayılmaz, kendi bitişiyle süzülür
    await log.record(acme, replace(_run(slug="iz", outcome="cancelled"), finish="cancelled"))
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        repo = PgAssistantRunRepository(s, acme)
        stopped = await repo.list_runs(TODAY - timedelta(days=1), TODAY, "iz", None, "cancelled", 50, timezone=TZ)
        assert len(stopped) == 1 and stopped[0]["error_code"] is None


async def test_day_range_is_utc_whatever_the_process_time_zone(app_engine, tenants, monkeypatch):
    """Gün = UTC günü; sınırlar sürecin yerel saat diliminden bağımsız (yerel +03'te 21:00–24:00 UTC kaymıyordu)."""
    import time as _time

    monkeypatch.setenv("TZ", "Europe/Istanbul")
    _time.tzset()
    try:
        acme = tenants["acme"]["tenant"]
        late = datetime(2026, 10, 12, 22, 30, tzinfo=UTC)                    # İstanbul'da 13 Ekim 01:30
        await PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False)).record(
            acme, _run(slug="sinir", started=late))
        day = date(2026, 10, 12)
        per, *_ = await _stats(app_engine, acme, start=day, end=day)
        assert [r["assistant_slug"] for r in per if r["assistant_slug"] == "sinir"] == ["sinir"]  # göreli tarihli kayıtlar aynı güne düşebilir
        per_next, *_ = await _stats(app_engine, acme, start=day + timedelta(days=1), end=day + timedelta(days=1))
        assert [r for r in per_next if r["assistant_slug"] == "sinir"] == []
    finally:
        monkeypatch.delenv("TZ")
        _time.tzset()


async def test_api_run_lifecycle_in_single_table(app_engine, app_sessions, tenants):
    """H20 adım 7 (göç 0055): /v1/runs koşusu ve özetleri tek tabloda. Dış durum adları aynı; ilk çalıştırmanın özeti
    API satırına, onaydan sonraki devam alt satır; portal koşu izi API koşusuna bağlanır; biten koşu değişmez."""
    from dataclasses import replace

    from modules.harness.adapters.pg_runs import PgRunStore
    acme = tenants["acme"]["tenant"]
    store, log = PgRunStore(app_sessions), PgRunLog(app_sessions)
    run = await store.create(acme, "e" * 24, "anahtar", "assistant:yasam@v2", "running", {"messages": []})
    assert run.status == "running" and not run.durable
    first = replace(_run(slug="yasam", channel="api"), api_run_id=str(run.id), finish="approval")
    await log.record(acme, first)                                                     # özet API satırına
    paused = await store.update(acme, run.id, "requires_action", {"text": "onay"}, {"type": "approve_tool_call"})
    assert paused.status == "requires_action"
    await log.record(acme, replace(first, finish="answered", resumed=True))           # devam: alt satır
    done = await store.update(acme, run.id, "completed", {"text": "tamam"})
    assert done.status == "completed" and done.output == {"text": "tamam"}
    async with tenant_session(app_sessions, acme) as s:
        rows = (await s.execute(text("SELECT id, parent_id, status, outcome FROM runs WHERE tenant_id = :t "
                                     "AND (id = :r OR parent_id = :r) ORDER BY parent_id NULLS FIRST"),
                                {"t": acme, "r": run.id})).all()
        repo = PgAssistantRunRepository(s, acme)
        child = await repo.get_run(rows[1].id)
    assert [(r.parent_id, r.status, r.outcome) for r in rows] == [(None, "success", "answered"),
                                                                   (run.id, "success", "answered")]
    assert child["api_run_id"] == run.id
    with pytest.raises(DBAPIError, match="biten koşu değiştirilemez"):
        await store.update(acme, run.id, "failed", error_code="x")
    cancelled = await store.create(acme, "e" * 24, None, "assistant:yasam", "queued", {"messages": []})
    assert (await store.update(acme, cancelled.id, "cancelled")).status == "cancelled"   # interrupted, işlemsiz


async def test_end_user_is_recorded_and_broken_down_per_tenant(app_engine, tenants):
    """H20 adım 8d: koşu özeti son kullanıcıyı yazar; portalın kırılımı kurumun kendi kullanıcılarını toplar."""
    from dataclasses import replace
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    log, tag = PgRunLog(async_sessionmaker(app_engine)), __import__("uuid").uuid4().hex[:8]
    a, b = f"kullanici-{tag}-a", f"kullanici-{tag}-b"
    for tenant, user, outcome in ((acme, a, "answered"), (acme, a, "error"), (acme, b, "answered"),
                                  (globex, a, "answered")):
        code = "model_timeout" if outcome == "error" else None
        await log.record(tenant, replace(_run(channel="api", outcome=outcome, code=code), end_user=user,
                                         prompt_tokens=100, completion_tokens=10))
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        rows = {r["end_user"]: r for r in await PgAssistantRunRepository(s, acme).end_users(TODAY, TODAY, 500, timezone=TZ)}
    assert (rows[a]["runs"], rows[a]["prompt_tokens"], rows[a]["completion_tokens"], rows[a]["errors"]) == (
        2, 200, 20, 1)
    assert rows[b]["runs"] == 1                                       # globex'in aynı kimlikli kullanıcısı karışmaz


async def test_reliability_counts_retry_reasons_without_eval(app_engine, tenants):
    """DG: koşu izindeki yeniden deneme nedenleri sayılır; değerlendirme ve önizleme koşuları ölçüye girmez."""
    from dataclasses import replace

    tenant = tenants["globex"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    trail = ({"k": "model", "problem": "announced_action"}, {"k": "retry", "reason": "announced_action"},
             {"k": "model"}, {"k": "retry", "reason": "fabricated_approval"})
    await log.record(tenant, replace(_run(slug="jira"), timeline=trail))
    await log.record(tenant, replace(_run(slug="jira"), timeline=({"k": "retry", "reason": "announced_action"},)))
    await log.record(tenant, replace(_run(slug="jira", channel="eval"),
                                     timeline=({"k": "retry", "reason": "empty"},)))
    async with tenant_session(async_sessionmaker(app_engine), tenant) as s:
        rows = await PgAssistantRunRepository(s, tenant).reliability(TODAY - timedelta(days=1), TODAY, "jira",
                                                                timezone=TZ)
    assert [(r["reason"], r["n"]) for r in rows] == [("announced_action", 2), ("fabricated_approval", 1)]


async def test_value_counts_done_work_and_writes(app_engine, tenants):
    """KK-C: tamamlanan iş (onaya duran ilk yarı sayılmaz, değerlendirme / önizleme iş değil), görev koşusu, kişi;
    karar verilmiş yazma işlemleri asistan başına."""
    from dataclasses import replace

    from modules.harness.adapters.pg_action_approvals import PgActionApprovals
    from modules.harness.adapters.pg_pending_actions import PgPendingActions
    from modules.harness.domain.four_eyes import NETWORK_CODE
    from modules.platform.adapters.pg_audit import PgAuditLog

    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgRunLog(sessions)
    await log.record(acme, replace(_run(slug="kd-a"), user_subject="u-1"))
    await log.record(acme, replace(_run(slug="kd-a", channel="task"), user_subject="u-2"))
    await log.record(acme, replace(_run(slug="kd-a"), finish="approval"))                    # onayda durdu
    await log.record(acme, _run(slug="kd-a", channel="eval"))
    await log.record(acme, _run(slug="kd-a", channel="preview"))
    pending = PgPendingActions(sessions, PgAuditLog)
    for approve in (True, True, False):
        action = await pending.propose(acme, "u-1", "kd-a", "jira", "createJiraIssue", {}, 900)
        await pending.decide(acme, action.id, "u-1", "kd-a", approve=approve)
    await pending.record_auto(acme, "u-1", "kd-a", *NETWORK_CODE)          # ağa çıkan kod yazma değil (CY2 Y6)
    async with tenant_session(sessions, acme) as s:
        (row,) = [r for r in await PgAssistantRunRepository(s, acme).value(TODAY - timedelta(days=1), TODAY, timezone=TZ)
                  if r["assistant_slug"] == "kd-a"]
        writes, auto = await PgActionApprovals(s, acme).write_counts(NOW - timedelta(days=1), NOW + timedelta(days=1))
    assert (row["done"], row["task_runs"], row["people"]) == (2, 1, 2)
    assert writes["kd-a"] == (2, 1) and auto == 0
    async with tenant_session(sessions, acme) as s:          # görev sayımları (runs_today) başka testte
        await s.execute(text("DELETE FROM runs WHERE tenant_id = :t AND assistant_slug = 'kd-a'"), {"t": acme})


async def test_activity_and_channels_are_grouped_per_tenant(app_engine, tenants):
    """Yeniden tasarım: haftanın günü × saat (Europe/Istanbul) ve gün × kanal; değerlendirme koşusu girmez."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    log = PgRunLog(async_sessionmaker(app_engine, expire_on_commit=False))
    at = datetime(TODAY.year, TODAY.month, TODAY.day, 7, 30, tzinfo=UTC)          # İstanbul 10:30
    for ch in ("portal", "portal", "api"):
        await log.record(acme, _run(slug="desen", channel=ch, started=at))
    await log.record(acme, _run(slug="desen", channel="eval", started=at))
    await log.record(globex, _run(slug="desen", channel="api", started=at))
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        repo = PgAssistantRunRepository(s, acme)
        activity = await repo.activity(TODAY, TODAY, "Europe/Istanbul", "desen")
        in_utc = await repo.activity(TODAY, TODAY, "UTC", "desen")          # kurumun dilimiyle (DZ3 A5)
        channels = await repo.channels_daily(TODAY, TODAY, "desen", timezone=TZ)
    assert activity == [{"dow": at.isoweekday(), "hour": 10, "runs": 3}]
    assert in_utc == [{"dow": at.isoweekday(), "hour": 7, "runs": 3}]
    assert {(c["channel"], c["runs"]) for c in channels} == {("portal", 2), ("api", 1)}


async def test_run_detail_finds_who_decided_and_keeps_the_timeline_limit(app_engine, tenants):
    """KAY: karar veren çizelgeye yazılmaz, işlemden okunur (dört gözde ikinci kişi, rette isteyen); başka kurumun
    işlemi görünmez; 200 tavanını aşan koşu yine yazılır."""
    from dataclasses import replace

    from modules.harness.adapters.pg_action_approvals import PgActionApprovals
    from modules.harness.adapters.pg_pending_actions import PgPendingActions
    from modules.platform.adapters.pg_audit import PgAuditLog

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = PgPendingActions(sessions, PgAuditLog)

    async def decided(tenant, *, approve=True, second=None):
        action = await store.propose(tenant, "u-ayse", "jira", "atlassian", "ac", {}, 900, four_eyes=second is not None)
        if second:
            async with tenant_session(sessions, tenant) as s:
                await PgActionApprovals(s, tenant).approve_second(action.id, second)
        await store.decide(tenant, action.id, "u-ayse", "jira", approve=approve)
        return str(action.id)

    own, four = await decided(acme), await decided(acme, second="u-mehmet")
    refused, foreign = await decided(acme, approve=False, second="u-mehmet"), await decided(globex)
    events = tuple({"k": "approval", "action_id": a, "tool": "mcp:Jira/ac", "decision": "approve"}
                   for a in (own, four, refused, foreign))
    many = tuple({"k": "tool", "tool": "calculate", "ok": True} for _ in range(250))
    run = replace(_run(slug="onayli"), user_subject="u-ayse", timeline=(*many, *events, {"k": "model", "ms": 1}))
    await PgRunLog(sessions).record(acme, run)
    async with tenant_session(sessions, acme) as s:
        repo = PgAssistantRunRepository(s, acme)
        (row,) = await repo.list_runs(TODAY - timedelta(days=1), TODAY, "onayli", None, None, 5, timezone=TZ)
        detail = await repo.get_run(row["id"])
    assert detail["user_subject"] == "u-ayse"
    assert detail["approvers"] == {own: "u-ayse", four: "u-mehmet", refused: "u-ayse"}
    assert len(detail["timeline"]) == 200 and detail["timeline"][-1] == {"k": "model", "ms": 1, "dropped": 55}
    assert [e["action_id"] for e in detail["timeline"] if e["k"] == "approval"] == [own, four, refused, foreign]
    assert "u-mehmet" not in str(detail["timeline"])
