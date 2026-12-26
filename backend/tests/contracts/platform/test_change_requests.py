"""Yönetici onayının uygulanması (CY2 K6): karar değişiklikle aynı işlemde yazılır, sonuçlanmış istek uygulanmaz.

Sahte ve gerçek kapsam birlikte; geri alma ve eşzamanlılık yalnızca gerçek Postgres'te (sahte dünya geri almaz).
Uygulayanın yaptığı değişikliğin yerini kurumun denetim kaydındaki `test.applied` satırı tutar."""
from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.platform.contract import ChangeKind, ChangeStatus, Proposal
from modules.platform.services.change_requests import ChangeRequestsService
from tests.contracts.conftest import pg_side

KIND = ChangeKind.SKILL_PUBLISH


@pytest.fixture
def side(request):
    """Yalnızca Postgres kapsamı; senkron, çünkü `pg_side` oturum fikstürlerini kendisi ister."""
    return pg_side(request)


async def _request(side):
    async with side.scope(side.acme) as uow:
        return (await uow.approvals.propose("kc-isteyen", Proposal(KIND, f"s-{uuid.uuid4().hex[:8]}", "S", {}, "f"))).request


def _applier(side, *, decides: bool, before=None, after=None):
    async def apply(actor, request):
        async with side.scope(actor.tenant_id) as uow:
            if before:
                await before(request)
            await uow.audit.append("test.applied", resource=str(request.id))
            if decides:
                await uow.approvals.decide(request.id, ChangeStatus.APPROVED, actor.subject, None)
        if after:
            await after(request)
    return apply


def _service(side, apply) -> ChangeRequestsService:
    return ChangeRequestsService(side.scope, {KIND: apply})


def _reviewer(side, subject: str = "kc-onaylayan"):
    return side.actor(role=Role.ADMIN, subject=subject)


async def _status(side, request) -> str:
    async with side.scope(side.acme) as uow:
        return (await uow.approvals.get(request.id)).status


async def _actions(side, request) -> list[str]:
    async with tenant_session(side.sessions, side.acme) as s:
        rows = await s.execute(text("SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r ORDER BY id"),
                               {"t": side.acme, "r": str(request.id)})
        return [r.action for r in rows]


async def test_approve_returns_the_decided_request_and_decides_once(scope):
    request = await _request(scope)
    decided = await _service(scope, _applier(scope, decides=True)).approve(_reviewer(scope), request.id)
    assert (decided.status, decided.decided_by) == ("approved", "kc-onaylayan")
    if not scope.fake:
        assert (await _actions(scope, request)).count("change.approved") == 1


async def test_applier_that_does_not_decide_is_an_error(scope):
    """Kararı yazmayan uygulayan kod hatasıdır: `approve` onun yerine karar yazmaz, sessizce başarı da dönmez."""
    request = await _request(scope)
    with pytest.raises(RuntimeError, match="karar"):
        await _service(scope, _applier(scope, decides=False)).approve(_reviewer(scope), request.id)
    assert await _status(scope, request) == "pending"
    if not scope.fake:
        assert "change.approved" not in await _actions(scope, request)


@pytest.mark.parametrize("closed", [ChangeStatus.REJECTED, ChangeStatus.WITHDRAWN])
async def test_approve_is_not_successful_when_the_request_was_closed_meanwhile(scope, closed):
    """Uygulayan bitti ama istek onaylı değil, reddedildi ya da geri çekildi: başarı dönmez (G9)."""
    async def close(request):
        async with scope.scope(scope.acme) as uow:
            await uow.approvals.decide(request.id, closed, "kc-baska", "olmaz")
    request = await _request(scope)
    with pytest.raises(AppError) as e:
        await _service(scope, _applier(scope, decides=False, after=close)).approve(_reviewer(scope), request.id)
    assert (e.value.code, e.value.status) == ("change_request_closed", 409)
    assert await _status(scope, request) == closed


async def test_stale_target_of_a_closed_request_is_reported_as_closed(scope):
    """Öteki yönetici uyguladı, hedef bu yüzden değişti: istek "geçersiz" değil "sonuçlanmış" (G8)."""
    async def apply(actor, request):
        async with scope.scope(scope.acme) as uow:
            await uow.approvals.decide(request.id, ChangeStatus.APPROVED, "kc-baska", None)
        raise AppError("change_request_stale", 409, "Hedef değişti")
    request = await _request(scope)
    with pytest.raises(AppError) as e:
        await _service(scope, apply).approve(_reviewer(scope), request.id)
    assert e.value.code == "change_request_closed" and await _status(scope, request) == "approved"
    if not scope.fake:
        assert "change.stale" not in await _actions(scope, request)


async def test_two_admins_at_once_apply_the_change_once(side):
    both = asyncio.Barrier(2)

    async def together(_request):
        await both.wait()
    cr = await _request(side)
    service = _service(side, _applier(side, decides=True, before=together))
    results = await asyncio.wait_for(asyncio.gather(
        *(service.approve(_reviewer(side, s), cr.id) for s in ("kc-bir", "kc-iki")), return_exceptions=True), 20)
    failed = [r for r in results if isinstance(r, AppError)]
    assert [e.code for e in failed] == ["change_request_closed"], results
    assert sorted(await _actions(side, cr)) == ["change.approved", "change.requested", "test.applied"]


async def test_rejection_during_the_change_rolls_the_change_back(side):
    async def reject(cr):
        async with side.scope(side.acme) as uow:
            await uow.approvals.decide(cr.id, ChangeStatus.REJECTED, "kc-baska", "olmaz")
    cr = await _request(side)
    with pytest.raises(AppError) as e:
        await _service(side, _applier(side, decides=True, before=reject)).approve(_reviewer(side), cr.id)
    assert e.value.code == "change_request_closed" and await _status(side, cr) == "rejected"
    assert "test.applied" not in await _actions(side, cr)
