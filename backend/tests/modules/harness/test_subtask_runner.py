"""Tek alt görev birimi (PY adım 2, `SubTaskRunner`): `sub_task` aracı ve plan yürütücüsü aynı kapsamı, yazma
kararını ve onay kapsamı önekini kullanır. Uçtan uca davranış test_subtask.py / test_subtask_write.py'de."""
import asyncio
import uuid
from types import SimpleNamespace

from modules.harness.domain.agent import ActionDecision, AgentResult
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.subtask import SharedSessions
from modules.harness.services.call_trail import RunTrail
from modules.harness.services.code_queue import QueueNotice
from modules.harness.services.subtask_tool import SubTaskResult, SubTaskRunner
from modules.harness.services.tool_middleware import ApprovalScope
from tests.modules.harness.test_agent_runner import Limits
from tests.modules.harness.test_mcp_write import PORTAL
from tests.modules.harness.test_subtask import base, skill


class Resolver:
    def __init__(self):
        self.calls = []

    def sub_write(self, ctx, sub, *, approvals):
        self.calls.append((sub.mcp_write, approvals))
        return "approve" if approvals else "deny"


def _runner(pausable, assistant=None):
    seen, resolver = [], Resolver()

    async def sub_run(ctx, scoped, messages, collections, org, *, write, sub):
        seen.append((scoped, messages, write, sub))
        return AgentResult(answer="tamam")

    run = SimpleNamespace(assistant=assistant or base(), result=AgentResult(answer=""),
                          approvals=ApprovalScope("th", "d1/", "is", []), queue=QueueNotice(), trail=RunTrail("d1/"))
    runner = SubTaskRunner(RunContext(PORTAL), run, (), resolver, Limits(), sub_run, pausable, ("kok",), None,
                           False, SharedSessions(), asyncio.Semaphore(1))
    return runner, seen, resolver


async def test_pausable_run_gets_prefixed_scope_and_resolver_decision():
    runner, seen, resolver = _runner(pausable=True)
    child = AgentResult(answer="")
    await runner(skill(), "Kaydı aç", "c7", child)
    ((scoped, messages, write, sub),) = seen
    assert sub.scope.prefix == "d1/c7/" and sub.scope.thread == "th"
    assert sub.scope.claimed is runner.run.approvals.claimed                        # tek öneri hakkı kökle ortak
    assert write == "approve" and resolver.calls == [(True, True)]
    assert sub.result is child and sub.depth == 1 and sub.chain == ("kok", "is")
    assert sub.response_format.schema is SubTaskResult and messages == [{"role": "user", "content": "Kaydı aç"}]
    assert scoped.mcp_write and not scoped.subtasks


async def test_unpausable_run_has_no_scope_and_write_is_denied():
    runner, seen, resolver = _runner(pausable=False)
    await runner(skill(), "Kaydı aç", "c1", AgentResult(answer=""))
    ((_, _, write, sub),) = seen
    assert sub.scope is None and write == "deny" and resolver.calls == [(True, False)]


async def test_browser_write_scope_reaches_write_decision_but_not_definition():
    """Önceden var olan davranış aynen (PY kaydı §2): `browser_write` kapsamı yazma kararına `mcp_write` olarak
    gider; alt koşuya giden tanımda `mcp_write` daraltılmış kalır, tarayıcı yazması paylaşılan oturumla açılır."""
    runner, seen, resolver = _runner(pausable=True)
    await runner(skill(scope=("browser", "browser_write")), "Formu doldur", "c2", AgentResult(answer=""))
    ((scoped, _, _, sub),) = seen
    assert resolver.calls == [(True, True)] and not scoped.mcp_write and sub.shared.browser_write


async def test_output_is_typed_result_and_carries_decision():
    runner, _, _ = _runner(pausable=True)
    text = await runner.output(AgentResult(answer="düz", structured=SubTaskResult(summary="özet")))
    assert '"summary": "özet"' in text and runner.run.result.decision is None
    decided = ActionDecision(uuid.uuid4(), "approved")
    await runner.output(AgentResult(answer="x", decision=decided))
    assert runner.run.result.decision is decided                                      # alt koşunun kararı köke
