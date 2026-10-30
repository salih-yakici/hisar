"""Görev koşusu dökümü (GK): sürerken adımlar checkpoint'ten; süren alt görev iç adımlarıyla."""
import uuid
from dataclasses import dataclass

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from modules.harness.domain import run_trail
from modules.harness.domain.agent import Step
from modules.harness.services.task_transcript import live_steps


@dataclass
class Item:
    config: dict
    checkpoint: dict


class Saver:
    def __init__(self, *items):
        self.items = items

    async def alist(self, config, limit=None):
        for ns, messages in self.items:
            yield Item({"configurable": {"thread_id": "t", "checkpoint_ns": ns}},
                       {"channel_values": {"messages": messages}})


def tool(name, cid="x"):
    return ToolMessage(content="ok", tool_call_id=cid, name=name, artifact=run_trail.pack(
        [Step(name, {"query": "q"}, True, None)], [], []))


async def test_finished_steps_and_running_subtask_with_inner_steps():
    root = [HumanMessage("iş"), AIMessage("", tool_calls=[{"name": "search_documents", "args": {}, "id": "a"}]),
            tool("search_documents", "a"),
            AIMessage("", tool_calls=[{"name": "sub_task", "args": {"skill": "record", "task": "Kayıt aç"}, "id": "b"}])]
    nested = [HumanMessage("Kayıt aç"), AIMessage("", tool_calls=[{"name": "kayit", "args": {}, "id": "c"}]),
              tool("mcp:Jira/search", "c")]
    # en yeni checkpoint önce gelir; eskiler yok sayılır
    out = await live_steps(Saver(("", root), ("tools:1", nested), ("", []), ("tools:1", [])), str(uuid.uuid4()))
    assert [s["tool"] for s in out] == ["search_documents", "sub_task:record"]
    running = out[1]
    assert running["running"] is True and running["arguments"] == {"task": "Kayıt aç"}
    assert [s["tool"] for s in running["steps"]] == ["mcp:Jira/search"]


async def test_finished_subtask_is_not_running_and_empty_thread_is_empty():
    root = [AIMessage("", tool_calls=[{"name": "sub_task", "args": {"task": "x"}, "id": "b"}]), tool("sub_task:general", "b")]
    assert [s.get("running") for s in await live_steps(Saver(("", root)), "t")] == [None]
    assert await live_steps(Saver(), "t") == []
