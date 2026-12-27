"""Bekleyen onay ve değişen uç, gerçek parçalarla (ARC, G-T1): connections'ın uç servisi, araç kataloğu ve harness'in
onay deposu Postgres'te; koşu gerçek `AgentRunner`. Uç değişir / silinir / bağlantı yeniden kurulur ve araç yeniden
açılır; eski onay (ikinci onaylı olan da) dış sisteme gitmez, işlem `failed` olur."""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.contract import ConnectionStatus, ToolRule
from modules.connections.domain.api_operations import as_tools
from modules.connections.domain.api_tools import manual_operation
from modules.connections.services.api_operations_service import ApiOperationsService
from modules.connections.services.mcp_service import McpService
from modules.harness.adapters.pg_action_approvals import PgActionApprovals
from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.studio.contract import Definition
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.connections.fakes import FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import made
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_mcp_write import PORTAL, Client, ask

DESC = "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası."
WRITE = {"method": "post", "path": "/talepler", "name": "talep_ac", "description": DESC}


@pytest.fixture
def side(scope):
    if scope.fake:
        pytest.skip("gerçek katalog ve onay deposu yalnızca Postgres'te")
    return scope


class Run:
    def __init__(self, side, connection) -> None:
        self.side, self.c, self.client = side, connection, Client()
        self.owner, self.saver = side.actor(), InMemorySaver()
        self.ops = ApiOperationsService(side.scope)
        self.mcp = McpService(side.scope, FakeMcpGateway(), FakeResolver(), {})

    async def handle(self, model, body):
        definition = Definition("medium", "S", (), 0.1, mcp=(self.c.slug,), mcp_write=True)
        limits = Limits(mcp_action_ttl_s=900, four_eyes_action_ttl_s=900)
        runner = AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(),
                             Store(StoredAssistant("jira-asistani", "Talep", definition, ())), {},
                             PgToolCatalog(self.side.sessions, PgAuditLog), self.client,
                             pending=PgPendingActions(self.side.sessions, PgAuditLog),
                             checkpoints=checkpoints_of(self.saver), model_context=lambda role: 16384)
        return (await runner.handle(replace(PORTAL, tenant_id=self.side.acme), body)).body["metadata"]

    async def propose(self) -> str:
        meta = await self.handle(ScriptedModel(tool_call(f"{self.c.slug}__talep_ac", {"gun": 1})), ask())
        assert "pending_action" in meta, meta
        return meta["pending_action"]["id"]

    async def approve(self, action):
        return await self.handle(ScriptedModel(answer("Bitti.")),
                                 ask("Onaylıyorum", hisar_action={"id": action, "decision": "approve"}))

    async def status(self, action) -> str:
        async with tenant_session(self.side.sessions, self.side.acme) as s:
            return (await s.execute(text("SELECT status FROM mcp_pending_actions WHERE tenant_id = :t AND id = :i"),
                                    {"t": self.side.acme, "i": UUID(action)})).scalar_one()

    async def reopen(self, *names) -> None:
        await self.mcp.set_tools(self.owner, self.c.id, [], list(names))


async def _api(side, m, slug=None):
    c = await m.new(kind="api")
    async with side.scope(side.acme) as uow:
        operation = manual_operation(WRITE)
        await uow.api_connections.create(c.id, "none", None, None, "manual", None, None, [operation])
        await uow.mcp.save_catalog(c.id, as_tools([operation]))
        await uow.mcp.set_tools(c.id, (), ("talep_ac",))
    if slug is not None:                                 # aynı kısa adla yeniden kurulan bağlantı
        async with tenant_session(side.sessions, side.acme) as s:
            await s.execute(text("UPDATE mcp_connections SET slug = :s WHERE tenant_id = :t AND id = :i"),
                            {"s": slug, "t": side.acme, "i": c.id})
    return c


async def _edit(run, m):
    await run.ops.update(run.owner, run.c.id, "talep_ac", {**WRITE, "path": "/odemeler"})
    await run.reopen("talep_ac_2")


async def _delete_and_add(run, m):
    await run.ops.delete(run.owner, run.c.id, "talep_ac")
    saved = await run.ops.add(run.owner, run.c.id, {**WRITE, "path": "/odemeler"})
    await run.reopen(saved.operation.name)


async def _recreate(run, m):
    async with run.side.scope(run.side.acme) as uow:
        await uow.mcp.delete(run.c.id)
    await _api(run.side, m, slug=run.c.slug)


async def _suspend(run, m):
    async with run.side.scope(run.side.acme) as uow:
        await uow.mcp.set_status(run.c.id, ConnectionStatus.REJECTED, None)


async def test_untouched_operation_runs_after_approval(side):
    async with made(side) as m:
        run = Run(side, await _api(side, m))
        action = await run.propose()
        await run.ops.update(run.owner, run.c.id, "talep_ac", {**WRITE, "description": DESC + " Yeni açıklama."})
        assert (await run.approve(action))["action"]["status"] == "approved"      # yalnız açıklama: ad ve onay aynı
        assert len(run.client.calls) == 1 and await run.status(action) == "approved"


@pytest.mark.parametrize("change", [_edit, _delete_and_add, _recreate, _suspend])
@pytest.mark.parametrize("four_eyes", [False, True])
async def test_old_approval_never_reaches_a_changed_operation(side, change, four_eyes):
    async with made(side) as m:
        run = Run(side, await _api(side, m))
        if four_eyes:
            async with side.scope(side.acme) as uow:
                await uow.tool_rules.create(ToolRule(None, "İkinci kişi", run.c.slug, "talep_ac", (), "second"),
                                            run.c.id, "kc-acme")
        action = await run.propose()
        if four_eyes:
            async with tenant_session(side.sessions, side.acme) as s:
                assert (await PgActionApprovals(s, side.acme).get(UUID(action))).four_eyes
                await PgActionApprovals(s, side.acme).approve_second(UUID(action), "u-mehmet")
        await change(run, m)
        with pytest.raises(AppError) as e:
            await run.approve(action)
        assert (e.value.code, e.value.status) == ("mcp_action_expired", 410)
        assert run.client.calls == [] and await run.status(action) == "failed"


async def test_postgres_always_dates_both_sides(side):
    """Zaman karşılaştırmasının dayanağı: bağlantının ve önerinin zamanı üç okuma yolunda da dolu."""
    async with made(side) as m:
        c = await _api(side, m)
        (server,) = await PgToolCatalog(side.sessions, PgAuditLog).approved(side.acme, (c.slug,))
        store = PgPendingActions(side.sessions, PgAuditLog)
        saved = await store.propose(side.acme, "u", "a", c.slug, "talep_ac", {}, 900, thread_id="t-" + c.slug,
                                    tool_call_id="c1")
        found = await store.find(side.acme, "t-" + c.slug, "c1")
        decided = await store.decide(side.acme, saved.id, "u", "a", approve=True)
        again = await store.decide(side.acme, saved.id, "u", "a", approve=True, again=True)
        assert server.created_at is not None and server.created_at <= saved.created_at
        assert found.created_at == decided.created_at == again.created_at == saved.created_at
