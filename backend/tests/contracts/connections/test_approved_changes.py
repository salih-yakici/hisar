"""Onaylanan araç açma ve araç kuralı kararı kendileri yazar (CY2 K6, G8): karar değişiklikle aynı işlemdedir; istek
arada sonuçlandıysa değişiklik de olmaz. Ortak davranış (geri alma, `approve`'un yeniden okuması):
tests/contracts/platform/test_change_requests.py; burada gerçek uygulayanların kendi kilitleriyle birlikte yarışı."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.connections.contract import ToolRule
from modules.connections.services.mcp_service import McpService
from modules.connections.services.tool_rules_service import ToolRulesService, rule_to_dict
from modules.platform.contract import ChangeKind, ChangeStatus, Proposal, digest
from modules.platform.services.change_requests import ChangeRequestsService
from tests.contracts.conftest import pg_side
from tests.contracts.connections.fakes import FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import READ, WRITE, audited, code, made

CASES = ["tools", "create", "update", "reorder", "delete"]


@dataclass
class _Case:
    kind: ChangeKind
    apply: Any                  # (yönetici, onaylanan istek) → uygulanır
    state: Any                  # () → değişikliğin göründüğü değer
    request: Any
    audit: tuple[str, str] | None = None      # (kaynak, eylem): kaç kez uygulandığı


@asynccontextmanager
async def _case(side, name: str):
    owner = side.actor()
    rules = ToolRulesService(side.scope)
    async with made(side) as m:
        c = await m.new(tools=[READ, WRITE], enabled=(READ.name,), write=() if name == "tools" else (WRITE.name,))

        async def ask(kind, payload, fingerprint):
            async with side.scope(side.acme) as uow:
                return (await uow.approvals.propose("kc-isteyen", Proposal(
                    kind, f"h-{uuid4().hex[:8]}", "Hedef", payload, fingerprint))).request
        if name == "tools":
            mcp = McpService(side.scope, FakeMcpGateway(), FakeResolver(), {})

            async def writes():
                async with side.scope(side.acme) as uow:
                    return (await uow.mcp.get(c.id)).write_tools
            request = await ask(ChangeKind.MCP_WRITE_TOOLS, {}, digest([[READ.name], []]))
            yield _Case(ChangeKind.MCP_WRITE_TOOLS, lambda actor, cr: mcp.set_tools(
                actor, c.id, [READ.name], [WRITE.name], approved=cr), writes, request,
                (str(c.id), "mcp.write_tools_changed"))
            return
        rule = ToolRule(None, "Kural", c.slug, WRITE.name, (), "deny")
        first = (await rules.create(owner, rule)).rule
        await rules.create(owner, ToolRule(None, "İkinci", c.slug, WRITE.name, (), "deny"))
        listed = await rules.list(owner)
        body = rule_to_dict(ToolRule(None, "Yeni", c.slug, WRITE.name, (), "deny"))
        payload = {"create": {"rule": body}, "update": {"rule_id": str(first.id), "rule": body},
                   "delete": {"rule_id": str(first.id)},
                   "reorder": {"ids": [str(r.id) for r in reversed(listed)]}}[name]

        async def names():
            return [(r.id, r.name) for r in await rules.list(owner)]
        request = await ask(ChangeKind.TOOL_RULES, {"op": name, **payload}, digest(
            [rule_to_dict(r) | {"id": str(r.id), "position": r.position} for r in listed]))
        try:
            yield _Case(ChangeKind.TOOL_RULES, rules.apply_change, names, request)
        finally:
            left = {r.id for r in await rules.list(owner)}
            order = [r.id for r in listed if r.id in left]
            await rules.reorder(owner, order + [i for i in left if i not in order])        # tohum sırası geri


@pytest.fixture
def side(request):
    """Yarış yalnızca gerçek Postgres'te; senkron fikstür: kapsam test döngüsünden önce kurulur."""
    return pg_side(request)


async def _status(side, request):
    async with side.scope(side.acme) as uow:
        found = await uow.approvals.get(request.id)
        return found.status, found.decided_by


@pytest.mark.parametrize("name", CASES)
async def test_approved_change_writes_the_decision_itself(scope, name):
    async with _case(scope, name) as case:
        before = await case.state()
        await case.apply(scope.actor(), case.request)
        assert await _status(scope, case.request) == ("approved", "kc-acme")
        assert await case.state() != before


@pytest.mark.parametrize("name", CASES)
async def test_closed_request_changes_nothing(scope, name):
    async with _case(scope, name) as case:
        before = await case.state()
        async with scope.scope(scope.acme) as uow:
            await uow.approvals.decide(case.request.id, ChangeStatus.REJECTED, "kc-baska", "olmaz")
        with pytest.raises(AppError) as e:
            await case.apply(scope.actor(), case.request)
        assert code(e) == ("change_request_closed", 409)
        assert await case.state() == before and (await _status(scope, case.request))[0] == "rejected"


@pytest.mark.parametrize("name", ["tools", "create"])
async def test_two_admins_at_once_change_once(side, name):
    async with _case(side, name) as case:
        before = await case.state()
        both = asyncio.Barrier(2)

        async def together(actor, cr):               # ikisi de isteği bekliyor görmüş olsun
            await both.wait()
            return await case.apply(actor, cr)
        service = ChangeRequestsService(side.scope, {case.kind: together})
        results = await asyncio.wait_for(asyncio.gather(
            *(service.approve(side.actor(role=Role.ADMIN, subject=s), case.request.id) for s in ("kc-bir", "kc-iki")),
            return_exceptions=True), 20)
        assert [e.code for e in results if isinstance(e, BaseException)] == ["change_request_closed"], results
        after = await case.state()
        if case.audit:
            resource, action = case.audit
            assert [a for a, _ in await audited(side, side.acme, resource)].count(action) == 1
        else:
            assert len(after) == len(before) + 1
        assert [a for a, _ in await audited(side, side.acme, str(case.request.id))].count("change.approved") == 1


@pytest.mark.parametrize("name", ["tools", "create"])
@pytest.mark.parametrize("approve_first", [True, False])
async def test_approval_racing_a_rejection_has_one_outcome(side, name, approve_first):
    async with _case(side, name) as case:
        before = await case.state()
        service = ChangeRequestsService(side.scope, {case.kind: case.apply})
        admin = side.actor(role=Role.ADMIN, subject="kc-bir")
        calls = [service.approve(admin, case.request.id),
                 service.reject(side.actor(role=Role.ADMIN, subject="kc-iki"), case.request.id, "olmaz")]
        results = await asyncio.wait_for(asyncio.gather(
            *(calls if approve_first else reversed(calls)), return_exceptions=True), 20)
        assert [e.code for e in results if isinstance(e, BaseException)] == ["change_request_closed"], results
        status, _ = await _status(side, case.request)
        assert (await case.state() != before) is (status == "approved")
