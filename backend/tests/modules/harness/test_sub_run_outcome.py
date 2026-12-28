"""Yazması yarıda kalan alt koşu (AHD): hatayla biterse kökün modeli işlemin sonucunun bilinmediğini araç iletisinde
okur; yazma yoksa ya da sonucu belliyse bu söz çıkmaz. Üç yol: alt asistan, alt görev, plan adımı."""
import asyncio
import uuid
from dataclasses import replace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.errors import AppError
from modules.harness.ports import StoredAssistant
from tests.modules.harness import test_delegate_chain as chain
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_eval import ask as eval_ask
from tests.modules.harness.test_agent_runner import Limits, ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import PORTAL, Client, Pending, ask
from tests.modules.harness.test_plan import PLAN_CALL, PLAN_DEF, build, plan, step
from tests.modules.harness.test_recovered_cards import DELEGATE, JIRA
from tests.modules.harness.test_stale_approval import streamed
from tests.modules.harness.test_subtask import ORCH
from tests.modules.harness.test_unknown_outcome import WARNING, WRITE, told, world_of
from tests.modules.harness.test_write_timeout import Hangs, outcomes

SUB_TASK = tool_call("sub_task", {"skill": "kayit", "task": "Aç"}, cid="t1")
STEPS = plan(step("Kaydı aç", id="a", skill="kayit"))
STREAM = pytest.mark.parametrize("stream", [False, True])


class Stalls(ScriptedModel):
    """`at` sırasındaki model çağrısı alt koşunun süresini doldurur."""

    def __init__(self, *messages, at):
        super().__init__(*messages)
        self.at = at

    async def _stall(self, out):
        if len(self.calls) == self.at:
            await asyncio.sleep(30)
        return out

    async def complete(self, caller, body):
        return await self._stall(await super().complete(caller, body))

    async def stream_chat(self, caller, body):
        return await self._stall(await super().stream_chat(caller, body))


async def _delegate(client, model, stream=False):
    world = world_of(True, True)
    world.client, world.stream, world.limits = client, stream, {"delegate_timeout_s": 1}
    return world, await world.handle(model)


@STREAM
async def test_root_reads_that_the_write_of_the_delegate_is_unknown(stream):
    model = ScriptedModel(DELEGATE, WRITE, answer("Kontrol edin."))
    world, meta = await _delegate(Hangs(), model, stream)
    text = told(model, -1)
    assert text.count(WARNING) == 1 and f"alt asistan zamanında cevap vermedi. {WARNING}" in text
    assert len(world.client.calls) == 1 and outcomes(world.pending) == ["no_reply"]
    assert meta["steps"][0]["error"] == "timeout"


@STREAM
@pytest.mark.parametrize("definition,before", [(ORCH, (SUB_TASK,)), (PLAN_DEF, (PLAN_CALL, STEPS))],
                         ids=["alt gorev", "plan adimi"])
async def test_root_reads_that_the_write_of_the_sub_task_is_unknown(definition, before, stream):
    """Yazma onaylandı, dış çağrı sürerken süre doldu. Kısa sonuç sınırı (200 karakter) cümleyi kesmez."""
    pending, saver, client = Pending(), InMemorySaver(), Hangs()
    limits = Limits(mcp_action_ttl_s=900, delegate_timeout_s=1, subtask_output_chars=200)

    async def handle(model, **over):
        return await build(model, definition, limits=limits, pending=pending, client=client, saver=saver).handle(
            PORTAL, {**ask("Rapor"), **over}, run_id=uuid.uuid4(), durable=True)
    first = await handle(ScriptedModel(*before, tool_call(JIRA, {"n": 1}, cid="w1")))
    action = {"id": first.body["metadata"]["pending_action"]["id"], "decision": "approve"}
    model = ScriptedModel(answer("Kontrol edin."))
    out = await handle(model, metadata={"hisar_action": action}, stream=stream)
    if stream:
        await streamed(out)
    assert told(model, -1).count(f"alt görev zamanında bitmedi. {WARNING}") == str(model.calls).count(WARNING) == 1
    assert len(client.calls) == 1 and outcomes(pending) == ["no_reply"]


async def test_a_grandchild_does_not_repeat_the_sentence():
    boss, pending, saver, client = chain.BOSS, Pending(), InMemorySaver(), Hangs()
    store = VersionedStore({(slug, None): StoredAssistant(slug, slug, d, ()) for slug, d in (
        ("ust", replace(boss, delegates=(replace(boss.delegates[0], assistant="yonetici"),))),
        ("yonetici", boss), ("jira-yazici", chain.WRITER))})
    calls = [tool_call("ask_assistant", {"assistant": slug, "question": "Aç"}, cid=slug)
             for slug in ("yonetici", "jira-yazici")]
    limits = Limits(mcp_action_ttl_s=900, delegates_per_assistant=3, delegate_timeout_s=2)

    async def handle(model, **meta):
        out = await chain.runner(model, store, pending, saver, client, limits).handle(
            PORTAL, eval_ask("Aç", model="assistant:ust", **meta))
        return out.body["metadata"]
    card = (await handle(ScriptedModel(*calls, tool_call(JIRA, {"n": 1}, cid="w1"))))["pending_action"]
    model = ScriptedModel(*(answer("Kontrol edin.") for _ in range(2)))
    await handle(model, hisar_action={"id": card["id"], "decision": "approve"})
    assert told(model, -1).count(WARNING) == 1 and len(client.calls) == 1


@STREAM
async def test_no_warning_when_nothing_was_written_or_the_outcome_is_known(stream):
    for messages, at, calls in (((DELEGATE,), 2, 0), ((DELEGATE, WRITE), 3, 1)):
        model = Stalls(*messages, answer("x"), answer("Bitti."), at=at)
        world, meta = await _delegate(Client(), model, stream)
        assert meta["steps"][0]["error"] == "timeout" and len(world.client.calls) == calls
        assert "zamanında cevap vermedi" in told(model, -1) and WARNING not in str(model.calls)


async def test_an_error_after_an_unanswered_write_also_tells_the_root():
    """Dış çağrı cevapsız kaldı, alt asistan sürerken model geçidi hata verdi."""
    class Breaks(ScriptedModel):
        async def complete(self, caller, body):
            if len(self.calls) == 2:
                self.calls.append((caller, body))
                raise AppError("gateway_unavailable", 502, "Model geçidine ulaşılamadı")
            return await super().complete(caller, body)

    class Unanswered(Client):
        async def call(self, *args, **kw):
            await super().call(*args, **kw)
            raise TimeoutError
    model = Breaks(DELEGATE, WRITE, answer("Kontrol edin."))
    world, _ = await _delegate(Unanswered(), model)
    assert f"Model geçidine ulaşılamadı. {WARNING}" in told(model, -1) and len(world.client.calls) == 1
