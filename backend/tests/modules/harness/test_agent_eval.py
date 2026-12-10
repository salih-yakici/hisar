"""H7 (ADR-047): değerlendirmede bağlı sisteme gidilmez (kayıtlı yanıt), kayıt kipi canlı okur ve yanıtı döndürür,
alt asistan (asistan araç olarak) aynı anahtarla ve yazmasız çalışır, `@test` test sürümünü çalıştırır."""
from modules.harness.domain.caller import CallerKey
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import Definition, Delegate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    COL,
    TENANT,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    tool_call,
)
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, Client, Dir, Pending, tool_names

API = CallerKey(key="sk-app", tenant_id=TENANT, alias="acme/app", team_id="t")
READ_DEF = Definition("medium", "Sen Jira asistanısın.", (), 0.1, mcp=("jira",), mcp_write=True)


class LiveCounter(Client):
    """Canlı bağlı sistem: değerlendirmede hiç çağrılmamalı."""


class VersionedStore(Store):
    """`version`: draft | test | int | None (üretim) — çağrılan sürüm kaydedilir."""

    def __init__(self, by_version):
        super().__init__()
        self.by_version = by_version

    async def get(self, tenant_id, slug, version=None):
        self.asked = getattr(self, "asked", []) + [(slug, version)]
        return self.by_version.get((slug, version))


def runner(model, store, client=None, limits=None):
    return AgentRunner(model, limits or Limits(mcp_action_ttl_s=900, delegates_per_assistant=3,
                                               delegate_timeout_s=60),
                       Search(), Library(), ConcurrencyGate(), store, {}, Dir(), client or LiveCounter(),
                       pending=Pending(), checkpoints=checkpoints_of(None), model_context=lambda role: 16384)


def ask(text, model="assistant:jira-asistani", **meta):
    return {"model": model, "messages": [{"role": "user", "content": text}], "metadata": meta}


EVAL = {"hisar_channel": "eval"}
TOOLS = [{"connection": "jira", "tool": "searchJiraIssuesUsingJql", "description": "Ara",
          "input_schema": {"type": "object", "properties": {"jql": {"type": "string"}}}}]


async def test_eval_uses_recorded_responses_and_never_calls_live_system():
    client = LiveCounter()
    store = VersionedStore({("jira-asistani", "draft"): StoredAssistant("jira-asistani", "Jira", READ_DEF, ())})
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "project = SCRUM"}),
                          tool_call("jira__searchJiraIssuesUsingJql", {"jql": "project = OTHER"}, cid="c2"),
                          answer("SCRUM'da 2 kayıt var."))
    out = await runner(model, store, client).handle(PORTAL, ask("SCRUM'da kaç kayıt var?", **EVAL, hisar_eval={
        "tools": TOOLS, "mocks": [{"tool": "searchJiraIssuesUsingJql", "args": {"jql": "SCRUM"},
                                   "response": "SCRUM-1, SCRUM-2"}]}))
    assert client.calls == []                                              # canlıya hiç gidilmedi
    assert tool_names(model) == ["jira__searchJiraIssuesUsingJql", "jira__createJiraIssue",
                                 "read_tool_result", "current_time"]        # katalog + kayıt + okuma (BG) + saat
    steps = out.body["metadata"]["steps"]
    assert steps[0]["ok"] is True and steps[0]["arguments"] == {"jql": "project = SCRUM"}
    assert steps[1]["ok"] is False and steps[1]["message"].startswith("Kayıtlı yanıt yok")
    tool_msgs = [m for m in model.calls[1][1]["messages"] if m["role"] == "tool"]
    assert "SCRUM-1, SCRUM-2" in tool_msgs[-1]["content"]


async def test_eval_without_snapshot_uses_catalog_schema_and_calls_stay_recorded():
    client = LiveCounter()
    store = VersionedStore({("jira-asistani", "draft"): StoredAssistant("jira-asistani", "Jira", READ_DEF, ())})
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Önerildi."))
    out = await runner(model, store, client).handle(PORTAL, ask("Kayıt aç", **EVAL, hisar_eval={"mocks": []}))
    assert client.calls == []                                              # şema katalogdan
    assert out.body["metadata"]["steps"][0]["dry_run"] is True              # yazma kuru


async def test_record_mode_reads_live_and_returns_responses():
    client = LiveCounter()
    store = VersionedStore({("jira-asistani", "draft"): StoredAssistant("jira-asistani", "Jira", READ_DEF, ())})
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "project = SCRUM"}), answer("2 kayıt."))
    out = await runner(model, store, client).handle(PORTAL, ask("Kaç kayıt?", **EVAL, hisar_record=True))
    assert len(client.calls) == 1
    (rec,) = out.body["metadata"]["recorded"]
    assert rec["connection"] == "jira" and rec["tool"] == "searchJiraIssuesUsingJql"
    assert rec["arguments"] == {"jql": "project = SCRUM"} and rec["response"] == "SCRUM-12 oluşturuldu"


async def test_record_flag_ignored_outside_eval_channel():
    store = VersionedStore({("jira-asistani", None): StoredAssistant("jira-asistani", "Jira", READ_DEF, ())})
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}), answer("ok"))
    out = await runner(model, store).handle(API, ask("x", hisar_record=True))
    assert "recorded" not in out.body["metadata"]


async def test_test_environment_runs_test_version():
    store = VersionedStore({("jira-asistani", "test"): StoredAssistant("jira-asistani", "Jira", READ_DEF, ())})
    await runner(ScriptedModel(answer("ok")), store).handle(API, ask("x", model="assistant:jira-asistani@test"))
    assert store.asked[0] == ("jira-asistani", "test")


async def test_eval_with_version_pins_it():
    store = VersionedStore({("jira-asistani", 3): StoredAssistant("jira-asistani", "Jira", READ_DEF, ())})
    await runner(ScriptedModel(answer("ok")), store).handle(PORTAL, ask("x", model="assistant:jira-asistani@v3",
                                                                        **EVAL))
    assert store.asked[0] == ("jira-asistani", 3)


HR = Definition("medium", "Sen İK asistanısın.", (), 0.1, mcp=("jira",), mcp_write=True,
                delegates=(Delegate("politika", "İzin ve yan haklar politikası soruları"),))
POLICY = Definition("medium", "Politika asistanı.", ("search_documents",), 0.1, mcp=("jira",), mcp_write=True,
                    delegates=(Delegate("ik", "geri"),))


async def test_delegate_runs_published_assistant_with_same_key_and_no_write():
    client = LiveCounter()
    store = VersionedStore({("ik", None): StoredAssistant("ik", "İK", HR, ()),
                            ("politika", None): StoredAssistant("politika", "Politika", POLICY, (COL,))})
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "politika", "question": "Yıllık izin kaç gün?"}),
                          tool_call("search_documents", {"query": "yıllık izin"}, cid="s1"),
                          answer("On dört gün [1]."),
                          answer("Politikaya göre 14 gün."))
    out = await runner(model, store, client).handle(API, ask("İzin kaç gün?", model="assistant:ik"))
    assert {c[0] for c in model.calls} == {"sk-app"}                        # alt çağrı da müşterinin anahtarıyla
    parent_tools = tool_names(model, 0)
    assert "ask_assistant" in parent_tools
    sub_tools = tool_names(model, 1)
    assert "ask_assistant" not in sub_tools                                  # derinlik 1
    assert not any(t.endswith("createJiraIssue") for t in sub_tools)        # alt asistanda yazma yok
    (step,) = out.body["metadata"]["steps"]
    assert step["tool"] == "assistant:politika" and step["ok"] is True
    assert step["steps"][0]["tool"] == "search_documents"
    assert ("politika", None) in store.asked                                # üretim sürümü (taslak değil)
    assert out.body["usage"]["total_tokens"] == 4 * 15                      # alt çalıştırmanın kullanımı eklendi


async def test_delegate_unknown_assistant_is_tool_error():
    store = VersionedStore({("ik", None): StoredAssistant("ik", "İK", HR, ())})
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "politika", "question": "x"}), answer("Bulamadım."))
    out = await runner(model, store).handle(API, ask("x", model="assistant:ik"))
    assert out.body["metadata"]["steps"][0]["ok"] is False
