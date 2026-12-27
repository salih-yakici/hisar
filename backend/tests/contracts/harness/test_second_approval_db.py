"""İkinci onayın kararı kartla aynı işlemde (CY2 K6), gerçek Postgres'te: sonradan ya da aynı anda gelen ret kartla
isteği ayrı duruma düşüremez. Görev koşusunu sürdüren iş: tests/db/test_task_resume_db.py."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.contract import TASK_RESUME_WORKFLOW
from modules.harness.services.action_approvals import ActionApprovalsService
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.contract import NOTIFY_WORKFLOW, ChangeKind, Notice
from modules.platform.services.change_requests import ChangeRequestsService
from tests.contracts.conftest import pg_side

OWNER = "kc-isteyen"


@pytest.fixture
def pg(request):
    """Yalnızca Postgres kapsamı; senkron, çünkü `pg_side` oturum fikstürlerini kendisi ister."""
    return pg_side(request)


@pytest.fixture
async def side(pg):
    async with pg.scope(pg.acme) as uow:
        member = await uow.users.create(OWNER, "isteyen@acme-c.test", Role.MEMBER, ())
    yield pg
    async with pg.scope(pg.acme) as uow:
        await uow.users.delete(member.id)


async def _asked(side):
    store = PgPendingActions(side.sessions, PgAuditLog)
    action = await store.propose(side.acme, OWNER, "jira", "atlassian", "createJiraIssue", {"summary": "x"}, 900,
                                 thread_id=str(uuid4()), tool_call_id="c1", four_eyes=True)
    service = ActionApprovalsService(side.scope)
    asked = await service.request(side.actor(role=Role.MEMBER, subject=OWNER), action.id, None)
    return SimpleNamespace(
        store=store, action=action.id, request=asked.request_id,
        changes=ChangeRequestsService(side.scope, {ChangeKind.AGENT_ACTION: service.apply}),
        reviewer=side.actor(subject=side.subject()))          # onaylayan kurumun gerçek yöneticisi


async def _state(side, x) -> tuple[str, bool]:
    async with side.scope(side.acme) as uow:
        return (await uow.approvals.get(x.request)).status, (await uow.actions.get(x.action)).second_by is not None


async def test_rejection_after_the_second_approval_is_refused(side):
    x = await _asked(side)
    assert (await x.changes.approve(x.reviewer, x.request)).status == "approved"
    with pytest.raises(AppError) as e:
        await x.changes.reject(x.reviewer, x.request, "geç kaldım")
    assert (e.value.code, e.value.status) == ("change_request_closed", 409)
    assert await _state(side, x) == ("approved", True)
    assert [a[1] for a in side.queued(NOTIFY_WORKFLOW) if a[2] == str(x.request)].count(Notice.CHANGE_DECIDED) == 1
    assert side.queued(TASK_RESUME_WORKFLOW) == [(str(side.acme), str(x.action))]


@pytest.mark.parametrize("first", ["onay", "ret"])
async def test_approval_and_rejection_at_once_leave_one_decision(side, first):
    x = await _asked(side)
    calls = [x.changes.approve(x.reviewer, x.request), x.changes.reject(x.reviewer, x.request, "olmaz")]
    results = await asyncio.wait_for(
        asyncio.gather(*(calls if first == "onay" else calls[::-1]), return_exceptions=True), 20)
    (failed,) = [r for r in results if isinstance(r, BaseException)]
    assert isinstance(failed, AppError) and failed.code == "change_request_closed", results
    (won,) = [r for r in results if not isinstance(r, BaseException)]
    assert await _state(side, x) == (won.status, won.status == "approved")
    if won.status == "rejected":                               # ret kazandı: koşuyu sürdüren iş de yok
        assert side.queued(TASK_RESUME_WORKFLOW) == []
