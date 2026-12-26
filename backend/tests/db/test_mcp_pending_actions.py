"""Onaylı yazma (göç 0032, ADR-040): öneri → karar atomik; yalnızca öneren kullanıcı ve aynı asistan; süresi
geçen çalışmaz; karar sonrası argümanlar silinir; denetim kaydı içeriksiz; RLS kurumları ayırır."""
import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.harness.adapters.pg_pending_actions import PgPendingActions, interrupt_writes
from modules.harness.domain.four_eyes import NETWORK_CODE, WriteOutcome
from modules.harness.ports import CallStart
from modules.platform.adapters.pg_audit import PgAuditLog

ARGS = {"projectKey": "SCRUM", "summary": "Gizli müşteri adı"}


def _store(app_engine):
    return PgPendingActions(async_sessionmaker(app_engine, expire_on_commit=False), PgAuditLog)


async def _row(app_engine, tenant, action_id):
    async with tenant_session(async_sessionmaker(app_engine), tenant) as s:
        return (await s.execute(text("SELECT status, arguments, decided_at FROM mcp_pending_actions "
                                     "WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": action_id})).first()


async def test_propose_then_approve_once(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    store = _store(app_engine)
    action = await store.propose(acme, "u-ayse", "jira", "atlassian", "createJiraIssue", ARGS, 900)
    assert action.arguments == ARGS and action.expires_at > datetime.now(UTC)

    with pytest.raises(AppError) as e:                                         # başka kullanıcı
        await store.decide(acme, action.id, "u-mehmet", "jira", approve=True)
    assert e.value.code == "mcp_action_not_found"
    with pytest.raises(AppError) as e:                                         # başka asistan
        await store.decide(acme, action.id, "u-ayse", "baska", approve=True)
    assert e.value.code == "mcp_action_not_found"

    decided = await store.decide(acme, action.id, "u-ayse", "jira", approve=True)
    assert decided.arguments == ARGS and decided.tool == "createJiraIssue"
    row = await _row(app_engine, acme, action.id)
    assert row.status == "approved" and row.arguments is None and row.decided_at is not None   # argüman silindi
    with pytest.raises(AppError) as e:                                         # ikinci kez çalışmaz
        await store.decide(acme, action.id, "u-ayse", "jira", approve=True)
    assert e.value.code == "mcp_action_decided"

    await store.failed(acme, action.id)
    assert (await _row(app_engine, acme, action.id)).status == "failed"

    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        audit = (await s.execute(text("SELECT action, detail::text AS d FROM audit_log WHERE tenant_id = :t "
                                      "AND resource = :r ORDER BY id"), {"t": acme, "r": str(action.id)})).all()
    assert [a.action for a in audit] == ["mcp.action_proposed", "mcp.action_approved"]
    assert all("Gizli müşteri" not in a.d for a in audit)                       # ANAYASA §7.7: argüman yok


async def test_reject_expired_and_other_tenant(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    store = _store(app_engine)
    action = await store.propose(acme, "u-ayse", "jira", "atlassian", "createJiraIssue", ARGS, 900)
    with pytest.raises(AppError) as e:                                         # RLS: başka kurum göremez
        await store.decide(globex, action.id, "u-ayse", "jira", approve=True)
    assert e.value.code == "mcp_action_not_found"
    await store.decide(acme, action.id, "u-ayse", "jira", approve=False)
    assert (await _row(app_engine, acme, action.id)).status == "rejected"

    old = await store.propose(acme, "u-ayse", "jira", "atlassian", "createJiraIssue", ARGS, 900)
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        await s.execute(text("UPDATE mcp_pending_actions SET expires_at = :e WHERE tenant_id = :t AND id = :i"),
                        {"e": datetime.now(UTC) - timedelta(seconds=1), "t": acme, "i": old.id})
    with pytest.raises(AppError) as e:
        await store.decide(acme, old.id, "u-ayse", "jira", approve=True)
    assert e.value.code == "mcp_action_expired"


async def test_four_eyes_action_needs_second_approval_before_it_runs(app_engine, tenants):
    """KK-B (göç 0083): dört gözlü işlem ikinci onay gelmeden çalışmaz, düzenlenemez; ikinci onaylayan isteyen
    olamaz (CHECK); onaydan sonra isteyen çalıştırır, denetimde ikinci kişi; ret her zaman serbest."""
    from sqlalchemy.exc import DBAPIError

    from modules.harness.adapters.pg_action_approvals import PgActionApprovals

    acme = tenants["acme"]["tenant"]
    store, sessions = _store(app_engine), async_sessionmaker(app_engine, expire_on_commit=False)
    action = await store.propose(acme, "u-ayse", "jira", "atlassian", "createJiraIssue", ARGS, 900,
                                 four_eyes=True, approvers=("11111111-1111-4111-8111-111111111111",))
    for edited, code in ((False, "four_eyes_waiting"), (True, "four_eyes_no_edit")):
        with pytest.raises(AppError) as e:
            await store.decide(acme, action.id, "u-ayse", "jira", approve=True, edited=edited)
        assert e.value.code == code
    async with tenant_session(sessions, acme) as s:
        row = await PgActionApprovals(s, acme).get(action.id)
        assert row.four_eyes and row.approvers == ("11111111-1111-4111-8111-111111111111",) and row.second_by is None
    with pytest.raises(DBAPIError, match="second_other"):                      # kendi işlemini ikinci kez onaylayamaz
        async with tenant_session(sessions, acme) as s:
            await PgActionApprovals(s, acme).approve_second(action.id, "u-ayse")
    async with tenant_session(sessions, acme) as s:
        await PgActionApprovals(s, acme).approve_second(action.id, "u-mehmet")
    decided = await store.decide(acme, action.id, "u-ayse", "jira", approve=True)
    assert decided.arguments == ARGS
    async with tenant_session(sessions, acme) as s:
        detail = (await s.execute(text("SELECT detail FROM audit_log WHERE tenant_id = :t AND resource = :r "
                                       "AND action = 'mcp.action_approved'"), {"t": acme, "r": str(action.id)})).scalar()
    assert detail["second_by"] == "u-mehmet"
    other = await store.propose(acme, "u-ayse", "jira", "atlassian", "createJiraIssue", ARGS, 900, four_eyes=True)
    await store.decide(acme, other.id, "u-ayse", "jira", approve=False)                # ret ikinci onaysız
    assert (await _row(app_engine, acme, other.id)).status == "rejected"


# --- Dış çağrı hakkı (CY, göç 0133): bir işlem için bir kez, yalnız onaylanmış satırda ---

async def _card(store, tenant, thread="t", call=None, tool="createJiraIssue", approve=True):
    action = await store.propose(tenant, "u-ayse", "jira", "atlassian", tool, ARGS, 900, thread_id=thread,
                                 tool_call_id=call or str(uuid4()))
    if approve:
        await store.decide(tenant, action.id, "u-ayse", "jira", approve=True)
    return action


async def _auto(store, tenant, thread, call, tool="createJiraIssue"):
    return await store.record_auto(tenant, "api:x", "jira", "atlassian", tool, thread_id=thread, tool_call_id=call)


async def _audits(app_engine, tenant, action_id):
    async with tenant_session(async_sessionmaker(app_engine), tenant) as s:
        return (await s.execute(text("SELECT count(*) FROM audit_log WHERE tenant_id = :t AND resource = :r"),
                                {"t": tenant, "r": str(action_id)})).scalar_one()


async def test_only_an_approved_action_may_start_and_only_once(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    store = _store(app_engine)
    action = await _card(store, acme, approve=False)
    assert await store.start(acme, action.id) == CallStart.REFUSED                  # kart onaylanmadı
    await store.decide(acme, action.id, "u-ayse", "jira", approve=True)
    assert await store.start(globex, action.id) == CallStart.REFUSED                # başka kurum: satırı göremez
    both = await asyncio.gather(*(store.start(acme, action.id) for _ in range(4)))
    assert sorted(both) == [CallStart.ALREADY] * 3 + [CallStart.GRANTED]
    rejected = await _card(store, acme, approve=False)
    await store.decide(acme, rejected.id, "u-ayse", "jira", approve=False)
    dropped = await _card(store, acme)
    await store.failed(acme, dropped.id)                                            # araç değişti, çağrı olmadı
    assert {await store.start(acme, a.id) for a in (rejected, dropped)} == {CallStart.REFUSED}


async def test_recovery_accepts_a_failed_action_only_if_its_call_started(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    store = _store(app_engine)
    for started in (True, False):
        action = await _card(store, acme)
        if started:
            await store.start(acme, action.id)
        await store.failed(acme, action.id)
        for approve, again in ((True, True), (True, False), (False, True)):
            if started and approve and again:
                assert (await store.decide(acme, action.id, "u-ayse", "jira", approve=True, again=True)).started
                continue
            with pytest.raises(AppError) as e:
                await store.decide(acme, action.id, "u-ayse", "jira", approve=approve, again=again)
            assert (e.value.code, e.value.status) == ("mcp_action_decided", 409)


async def test_automatic_write_is_recorded_once_per_call_without_arguments(app_engine, tenants):
    acme, globex, thread = tenants["acme"]["tenant"], tenants["globex"]["tenant"], str(uuid4())
    store = _store(app_engine)
    both = await asyncio.gather(*(_auto(store, acme, thread, "w1") for _ in range(4)))
    assert sorted(both) == [CallStart.ALREADY] * 3 + [CallStart.GRANTED]
    row = await store.find(acme, thread, "w1")
    assert row.started and row.automatic and row.status == "approved" and row.arguments == {}
    assert (await _row(app_engine, acme, row.id)).arguments is None and await _audits(app_engine, acme, row.id) == 1
    assert await store.find(globex, thread, "w1") is None
    assert await _auto(store, globex, thread, "w1") == CallStart.GRANTED            # anahtar kuruma özel
    assert await _auto(store, acme, thread, "w2") == CallStart.GRANTED              # yeni çağrı yeni işlem
    assert [await _auto(store, acme, None, "w1") for _ in range(2)] == [CallStart.GRANTED] * 2     # thread'siz koşu
    card = await _card(store, acme, thread, "w3", approve=False)
    found = await store.find(acme, thread, "w3")
    assert (found.id, found.user, found.assistant_slug, found.arguments) == (card.id, "u-ayse", "jira", ARGS)
    assert not found.started and not found.automatic and found.status == "pending"
    assert await _auto(store, acme, thread, "w3") == CallStart.REFUSED              # satır bir kart


async def test_unanswered_write_asks_until_a_person_approves_one_that_works(app_engine, tenants):
    acme, globex, thread = tenants["acme"]["tenant"], tenants["globex"]["tenant"], str(uuid4())
    store = _store(app_engine)

    async def asks(tenant=acme, th=thread, tool="createJiraIssue"):
        return await store.unknown_before(tenant, th, "atlassian", tool)

    async def card(outcome):
        action = await _card(store, acme, thread)
        await store.start(acme, action.id)
        await store.finish(acme, action.id, outcome)

    async def auto(call, outcome):
        await _auto(store, acme, thread, call)
        await store.finish(acme, (await store.find(acme, thread, call)).id, outcome)

    await card(WriteOutcome.ERROR)                                                  # kesin hata: sonucu biliniyor
    await auto("w0", WriteOutcome.ERROR)
    await _auto(store, acme, thread, "suren")                                       # sürüyor
    assert not await asks()
    await auto("w1", WriteOutcome.NO_REPLY)
    assert await asks()
    assert not (await asks(globex) or await asks(th="t-baska") or await asks(tool="editJiraIssue"))
    await auto("w2", WriteOutcome.DONE)                                             # başka otomatik yazma kaldırmaz
    await _card(store, acme, thread, approve=False)                                 # açık kart da
    await card(WriteOutcome.ERROR)                                                  # onaylı ama başarısız işlem de
    assert await asks()
    await card(WriteOutcome.DONE)
    assert not await asks()
    await card(WriteOutcome.NO_REPLY)                                               # kartla başlayan yazma da sayılır (D2)
    assert await asks()


async def test_network_code_is_audited_apart_and_leaves_no_code(app_engine, tenants):
    """Ağa çıkan kodun işareti bağlı sistem yazması görünmez (CY2 Y6)."""
    acme, thread, store = tenants["acme"]["tenant"], str(uuid4()), _store(app_engine)
    for start in (CallStart.GRANTED, CallStart.ALREADY):
        assert await store.record_auto(acme, "u-ayse", "veri", *NETWORK_CODE, thread_id=thread,
                                       tool_call_id="k1") == start
    row = await store.find(acme, thread, "k1")
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        audit = (await s.execute(text("SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r"),
                                 {"t": acme, "r": str(row.id)})).scalars().all()
    assert audit == ["sandbox.network_run"] and row.arguments in (None, {})


# --- Çağrının sonucu (CY2, göç 0134): tek yönlü; yalnız başlamış çağrıda ---

async def test_write_outcome_only_moves_forward(app_engine, tenants):
    acme, globex, thread = tenants["acme"]["tenant"], tenants["globex"]["tenant"], str(uuid4())
    store = _store(app_engine)

    async def after(*outcomes, started=True):
        call = str(uuid4())
        action = await _card(store, acme, thread, call)
        if started:
            await store.start(acme, action.id)
        for outcome in outcomes:
            await store.finish(globex, action.id, WriteOutcome.ERROR)                # başka kurum yazamaz
            await store.finish(acme, action.id, outcome)
        row = await store.find(acme, thread, call)
        return row.outcome, row.status

    done, error, lost = WriteOutcome.DONE, WriteOutcome.ERROR, WriteOutcome.NO_REPLY
    assert await after() == (None, "approved")
    assert await after(done, started=False) == (None, "approved")                   # çağrı yapılmadı: sonucu yok
    assert await after(done) == await after(done, lost) == await after(done, error) == (done, "approved")
    assert await after(error) == await after(error, lost) == await after(error, done) == (error, "failed")
    assert await after(lost) == (lost, "failed")
    assert await after(lost, done) == (done, "approved") and await after(lost, error) == (error, "failed")   # geç sonuç


async def test_interrupted_run_marks_only_its_own_open_calls(app_engine, tenants):
    acme, globex, thread = tenants["acme"]["tenant"], tenants["globex"]["tenant"], str(uuid4())
    store, sessions = _store(app_engine), async_sessionmaker(app_engine, expire_on_commit=False)
    await _auto(store, acme, thread, "eski")                                         # önceki koşunun satırı
    async with tenant_session(sessions, acme) as s:
        since = (await s.execute(text("SELECT now()"))).scalar_one()
    for call in ("acik", "bitti"):
        await _auto(store, acme, thread, call)
    await store.finish(acme, (await store.find(acme, thread, "bitti")).id, WriteOutcome.DONE)
    await _card(store, acme, thread, "kart")                                         # onaylandı, başlamadı
    await _auto(store, acme, thread + "-b", "baska")
    for tenant in (globex, acme):
        async with tenant_session(sessions, tenant) as s:
            await interrupt_writes(s, tenant, thread, since)
        found = {c: (await store.find(acme, thread, c)).outcome for c in ("eski", "acik", "bitti", "kart")}
        assert found == {"eski": None, "acik": "no_reply" if tenant == acme else None, "bitti": "done", "kart": None}
    assert (await store.find(acme, thread, "acik")).status == "failed"
    assert (await store.find(acme, thread + "-b", "baska")).outcome is None
