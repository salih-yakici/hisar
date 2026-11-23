"""Onaylı yazma (göç 0032, ADR-040): öneri → karar atomik; yalnızca öneren kullanıcı ve aynı asistan; süresi
geçen çalışmaz; karar sonrası argümanlar silinir; denetim kaydı içeriksiz; RLS kurumları ayırır."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.harness.adapters.pg_pending_actions import PgPendingActions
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
