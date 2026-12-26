"""Kurtarılan arka plan koşusu (CY), gerçek onay deposu ve gerçek checkpointer'la (Postgres, RLS): bir işlemin kararı
başka işlemin kartına uygulanmaz. Bütün yollar bellek içi dünyada: tests/modules/harness/test_recovered_cards.py."""
import uuid
from dataclasses import replace

import pytest

from modules.harness.adapters.pg_pending_actions import PgPendingActions
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.platform.adapters.pg_audit import PgAuditLog
from tests.modules.harness.test_agent_runner import ScriptedModel, tool_call
from tests.modules.harness.test_mcp_write import API
from tests.modules.harness.test_stale_approval import CRM, World


@pytest.fixture
async def world(scope, request):
    if scope.fake:
        pytest.skip("gerçek onay deposu ve checkpointer yalnızca Postgres'te")
    pools = TenantCheckpointers(conninfo(request.getfixturevalue("urls")["app"]))
    w = World(replace(CRM, api_write="approve"), caller=replace(API, tenant_id=scope.acme))
    w.pending, w.checkpoints = PgPendingActions(scope.sessions, PgAuditLog), pools
    yield w
    await pools.close()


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
