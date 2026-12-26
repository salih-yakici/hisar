"""Kurtarılan arka plan koşusu (CY), gerçek onay deposu ve gerçek checkpointer'la (Postgres, RLS): dış çağrı yinelenmez,
bir işlemin kararı başka işlemin kartına uygulanmaz. Bütün yollar bellek içi dünyada: tests/modules/harness/
test_recovered_cards.py ve test_unknown_outcome.py."""
import asyncio
import uuid
from dataclasses import replace

import pytest
from langgraph.errors import NodeCancelledError

from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.platform.adapters.pg_audit import PgAuditLog
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import API, Client
from tests.modules.harness.test_stale_approval import ARGS, CRM, World

AUTO = replace(CRM, api_write="auto", api_auto_tools=("kayit_ac",))
UNKNOWN = "sonucu bilinmiyor"


class Dies(Client):
    """İlk dış çağrı gitti, sonucu kaydedilmeden süreç düştü; ikinci bir çağrı olursa sayılır."""

    async def call(self, *args, **kw):
        out = await super().call(*args, **kw)
        if len(self.calls) == 1:
            raise asyncio.CancelledError
        return out


@pytest.fixture
async def world(scope, request):
    if scope.fake:
        pytest.skip("gerçek onay deposu ve checkpointer yalnızca Postgres'te")
    pools = TenantCheckpointers(conninfo(request.getfixturevalue("urls")["app"]))
    w = World(replace(CRM, api_write="approve"), caller=replace(API, tenant_id=scope.acme))
    w.pending, w.checkpoints = PgPendingActions(scope.sessions, PgAuditLog), pools
    yield w
    await pools.close()


async def test_approved_write_is_not_called_again(world):
    rid, action = uuid.uuid4(), await world.propose()
    world.client = Dies()
    with pytest.raises(NodeCancelledError):
        await world.decide(action, run_id=rid, durable=True)
    model = ScriptedModel(answer("Kontrol edin."))
    meta = await world.decide(action, model=model, run_id=rid, durable=True, recovering=True)
    assert len(world.client.calls) == 1
    assert UNKNOWN in model.calls[0][1]["messages"][-1]["content"]
    assert meta["action"] == {"id": action, "status": "failed"}


async def test_auto_write_is_not_called_again(world):
    world.definition, rid = AUTO, uuid.uuid4()
    world.client = Dies()
    with pytest.raises(NodeCancelledError):
        await world.handle(ScriptedModel(tool_call(world.tool, ARGS, cid="w1")), run_id=rid, durable=True)
    model = ScriptedModel(answer("Kontrol edin."))
    await world.handle(model, run_id=rid, durable=True, recovering=True)
    assert len(world.client.calls) == 1
    assert UNKNOWN in model.calls[0][1]["messages"][-1]["content"]


@pytest.mark.parametrize("kind", ["approve", "edit"])
async def test_decision_never_runs_the_next_card(world, kind):
    """w1 onaylandı ve çalıştı, w2'nin kartı açıldı, koşu "bitti" yazılmadan süreç düştü."""
    rid, first = uuid.uuid4(), await world.propose()
    meta = await world.decide(first, kind, ScriptedModel(tool_call(world.tool, {"ad": "2"}, cid="w2")),
                              run_id=rid, durable=True)
    card = meta["pending_action"]
    assert len(world.client.calls) == 1
    again = await world.decide(first, kind, ScriptedModel(), run_id=rid, durable=True, recovering=True)
    assert len(world.client.calls) == 1 and again["pending_action"] == card
    await world.decide(card["id"], run_id=uuid.uuid4(), durable=True)
    assert [c[2] for c in world.client.calls[1:]] == [{"ad": "2"}]
