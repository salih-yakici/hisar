"""Planla-yürüt (PY, security teslim testi; koşul 6): plan grafiği kökün checkpointer'ını ad alanıyla kullanır — gerçek
Postgres, kiracı havuzu (RLS), aynı thread. Plan adımının yazma onayından sonra koşu yeni süreçteymiş gibi (yeni
koşucu, yeni saver) sürer: biten adım yeniden koşmaz, yazma bir kez yürür; koşu bitince thread silinir."""
import uuid
from dataclasses import replace

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from tests.modules.harness.test_agent_runner import Library, Limits, Search, Store, answer, tool_call
from tests.modules.harness.test_mcp_write import API, ARGS, PORTAL, Client, Dir, Pending, ask
from tests.modules.harness.test_plan import (
    PLAN_CALL,
    PLAN_DEF,
    QUESTION,
    Model,
    done,
    plan,
    review,
    skill,
    step,
    users,
)
from tests.modules.harness.test_plan_results import (
    AUTO_DEF,
    BIG,
    FIRST,
    GO_ON,
    LONG,
    SMALL,
    SUMMARY,
    Results,
    clarified,
    judged,
    planners,
    reads,
)


@pytest.fixture
async def savers(urls):
    pools = TenantCheckpointers(conninfo(urls["app"]))
    yield pools
    await pools.close()


async def test_write_step_resumes_from_postgres_without_rerunning_finished_step(savers, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    caller = replace(PORTAL, tenant_id=acme)
    client, pending = Client(), Pending()
    model = Model(PLAN_CALL, plan(step("Kayıtları oku", id="a"), step("Kayıt aç", id="b", skill="kayit")),
                  done("Okundu"), review(), tool_call("jira__createJiraIssue", ARGS, cid="w1"), done("Açıldı"),
                  answer("Kayıt açıldı."))

    def runner():                                        # her çağrı yeni süreç gibi: durum yalnızca veritabanında
        return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("jira-asistani", "Jira", PLAN_DEF, ())), {"kayit": skill()}, Dir(),
                           client, pending=pending, checkpoints=savers, model_context=lambda role: 16384)

    first = await runner().handle(caller, ask("Oku ve kayıt aç"), run_id=uuid.uuid4())
    card = first.body["metadata"]["pending_action"]
    (row,) = pending.rows.values()
    thread = row[2].thread_id
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        spaces = (await s.execute(text("SELECT DISTINCT checkpoint_ns FROM checkpoints WHERE thread_id = :th"),
                                  {"th": thread})).scalars().all()
    assert "" in spaces and any(ns.count("|") >= 1 for ns in spaces)      # kök + iç içe plan grafiği, aynı thread
    out = await runner().handle(caller, ask("Karar", hisar_action={"id": card["id"], "decision": "approve"}))
    assert out.body["choices"][0]["message"]["content"] == "Kayıt açıldı."
    assert client.calls == [("sk-chat", "hx_jira-createJiraIssue", ARGS)]                       # bir kez
    assert len([c for c in model.calls if any("Bu adım: Kayıtları oku" in u for u in users(c))]) == 1
    todos = out.body["metadata"]["steps"][0]["arguments"]["todos"]
    assert [t["status"] for t in todos] == ["completed", "completed"]
    assert await (await savers(acme)).aget_tuple({"configurable": {"thread_id": thread}}) is None   # silindi


async def test_question_removed_by_the_summary_comes_from_the_input_checkpoint(savers, tenants):
    """GNS (security B2): özet soruyu durumdan sildi, koşu onaydan yeni süreçte sürüyor; soru girdi checkpoint'inden."""
    caller, pending = replace(PORTAL, tenant_id=tenants["acme"]["tenant"]), Pending()
    model = Model(*reads(1), SUMMARY, tool_call("jira__createJiraIssue", ARGS, cid="w1"), PLAN_CALL,
                  plan(step("Oku")), done(), answer("Bitti."))

    def runner():
        return AgentRunner(model, SMALL, Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("jira-asistani", "Jira", PLAN_DEF, ())), {"kayit": skill()}, Dir(),
                           Client(), pending=pending, checkpoints=savers, model_context=lambda role: 16384)

    card = (await runner().handle(caller, ask(LONG))).body["metadata"]["pending_action"]
    out = await runner().handle(caller, ask("Karar", hisar_action={"id": card["id"], "decision": "reject"}))
    (planner,) = planners(model)
    assert judged(planner) == LONG and out.body["choices"][0]["message"]["content"] == "Bitti."


async def test_start_conversation_and_ask_once_survive_summary_and_approval(savers, tenants):
    """GNS (reviewer 8): netleştirme → "devam" → özet → yazma onayı → yeni süreç: araçsız görünüm koşunun başındaki
    konuşmadır, ikinci soru sorulmaz. Araçsız görünüm için API'nin otomatik yazma kipi (security şart 2 b)."""
    caller = replace(API, tenant_id=tenants["acme"]["tenant"])
    pending, asked = Pending(), await clarified()
    definition = replace(AUTO_DEF, api_auto_tools=("searchJiraIssuesUsingJql",))
    model = Model(*reads(1), SUMMARY, tool_call("jira__createJiraIssue", ARGS, cid="w1"), PLAN_CALL,
                  plan(step("Oku"), questions=[QUESTION]), done(), answer("Bitti."))

    def runner():
        return AgentRunner(model, SMALL, Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {"kayit": skill()}, Dir(),
                           Results(BIG), pending=pending, checkpoints=savers, model_context=lambda role: 16384)

    card = (await runner().handle(caller, {**asked, "user": "ayse"})).body["metadata"]["pending_action"]
    out = await runner().handle(caller, {**ask("Karar", hisar_action={"id": card["id"], "decision": "reject"}),
                                         "user": "ayse"})
    (planner,) = planners(model)
    assert users(planner) == [FIRST, GO_ON] and out.body["choices"][0]["message"]["content"] == "Bitti."
