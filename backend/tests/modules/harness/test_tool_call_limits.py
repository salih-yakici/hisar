"""DYS K4: araç çağrısı sınırları (`ToolCallLimitMiddleware`) onayda duran koşuda ve sınır değişince. Koşu sayacı
çerçevede kalıcı değildir (`UntrackedValue`): onaydan sonra süren koşuda baştan başlar. Sınır frendir, kesin tavan
değildir; yazma onayı ondan bağımsızdır."""
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.limits import Limit
from tests.modules.harness.test_agent_runner import Limits, ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, Client, Pending, ask, runner

SEARCH, WRITE = "jira__searchJiraIssuesUsingJql", "jira__createJiraIssue"


def limits_of(**over):
    return Limits(mcp_action_ttl_s=900, **over)


def search(cid):
    return tool_call(SEARCH, {"jql": f"key = {cid}"}, cid=cid)


def called(client):
    return [name.removeprefix("hx_jira-") for _, name, _ in client.calls]


async def approve(action_id, model, **world):
    return await runner(model, **world).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))


@pytest.mark.parametrize(("limits", "before", "after"), [
    ({"agent_tool_calls_per_run": 2}, 1, 2),        # toplam: arama + yazma ile doldu; onaydan sonra yine 2 hak
    ({"agent_calls_per_tool": 1}, 1, 1),            # aynı araç: araması doldu; onaydan sonra yine 1 hak
])
async def test_run_counters_restart_after_an_approval(limits, before, after):
    client, world = Client(), {"pending": Pending(), "saver": InMemorySaver(), "limits": limits_of(**limits)}
    first = await runner(ScriptedModel(search("b1"), tool_call(WRITE, ARGS, cid="w1")), client=client,
                         **world).handle(PORTAL, ask())
    card = first.body["metadata"]["pending_action"]
    assert called(client) == ["searchJiraIssuesUsingJql"] * before
    model = ScriptedModel(*[search(f"a{i}") for i in range(after + 1)], answer("Bitti."))
    done = await approve(card["id"], model, client=client, **world)
    assert called(client)[before:] == ["createJiraIssue", *["searchJiraIssuesUsingJql"] * after]
    assert done.body["choices"][0]["message"]["content"] == "Bitti."


async def test_without_an_approval_the_same_calls_are_cut():
    """Karşılaştırma: onay araya girmezse aynı sınır üçüncü çağrıyı reddeder."""
    client = Client()
    model = ScriptedModel(*[search(f"a{i}") for i in range(3)], answer("Bitti."))
    await runner(model, client=client, limits=limits_of(agent_tool_calls_per_run=2)).handle(PORTAL, ask())
    assert len(client.calls) == 2


async def test_highest_limits_still_ask_for_every_write():
    client, world = Client(), {"pending": Pending(), "saver": InMemorySaver(),
                               "limits": limits_of(agent_tool_calls_per_run=100, agent_calls_per_tool=50)}
    first = await runner(ScriptedModel(tool_call(WRITE, ARGS, cid="w1")), client=client, **world).handle(PORTAL, ask())
    assert client.calls == []
    second = await approve(first.body["metadata"]["pending_action"]["id"],
                           ScriptedModel(tool_call(WRITE, ARGS | {"summary": "ikinci"}, cid="w2")),
                           client=client, **world)
    assert called(client) == ["createJiraIssue"]                    # yalnız onaylanan çalıştı
    assert second.body["metadata"]["pending_action"]["arguments"]["summary"] == "ikinci"


async def test_changed_limit_applies_to_the_next_run_of_the_same_runner():
    limits, client = limits_of(agent_tool_calls_per_run=1), Client()
    model = ScriptedModel(search("a1"), search("a2"), answer("Bir."), search("b1"), search("b2"), answer("İki."))
    agent = runner(model, client=client, limits=limits)
    await agent.handle(PORTAL, ask())
    assert len(client.calls) == 1
    limits.values[Limit.AGENT_TOOL_CALLS_PER_RUN] = 2
    await agent.handle(PORTAL, ask())
    assert len(client.calls) == 1 + 2
