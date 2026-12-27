"""Onaylı yazma (ADR-040, ADR-044): yazma aracı çağrısında çalıştırma durur; karar gelince AYNI çalıştırma sürer —
onaysa araç bir kez çalışır, retse çalışmaz. Önizleme ve değerlendirmede kuru çalışır; API / gömmede verilmez."""
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.errors import AppError
from modules.harness.domain.agent import AgentResult, ProposedAction
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.four_eyes import ActionStatus
from modules.harness.ports import CallStart, CatalogTool, McpServer, PendingAction, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.chat_service import ChatService
from modules.harness.services.run_result import completion
from modules.studio.contract import Definition
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    TENANT,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    tool_call,
)

PORTAL = CallerKey(key="sk-chat", tenant_id=TENANT, alias="acme/portal", team_id="t", purpose="portal-chat",
                   user="u-ayse")
API = CallerKey(key="sk-app", tenant_id=TENANT, alias="acme/app", team_id="t")
WRITE_DEF = Definition("medium", "Sen Jira asistanısın.", (), 0.1, mcp=("jira",), mcp_write=True)
SERVER = McpServer("jira", "Atlassian Cloud", "hx_jira", ("createJiraIssue",))
SPECS = [CatalogTool("jira", "searchJiraIssuesUsingJql", "Ara", {"type": "object"}),
         CatalogTool("jira", "createJiraIssue", "Kayıt aç", {"type": "object"})]
ARGS = {"projectKey": "SCRUM", "summary": "Hisar deneme"}


class Dir:
    async def approved(self, tenant_id, slugs):
        return [SERVER] if "jira" in slugs else []

    async def tools(self, tenant_id, slugs):
        return list(SPECS) if "jira" in slugs else []

    async def rank(self, tenant_id, slugs, vector, limit):
        return []

    async def rules(self, tenant_id, slugs):
        return list(getattr(self, "tool_rules", [])) if "jira" in slugs else []

    async def record_rule(self, tenant_id, rule_id, tool, effect):
        self.recorded = getattr(self, "recorded", []) + [(rule_id, tool, effect)]


class Client:
    def __init__(self):
        self.calls = []

    async def call(self, caller, name, arguments, per_user=False):
        self.calls.append((caller.key, name, arguments))
        return "SCRUM-12 oluşturuldu", False


class Pending:
    """Onay deposu: (thread, çağrı) ile tekil öneri; karar bekleyen işlemi kilitler, dış çağrı hakkı bir kez verilir
    (gerçeği DB testinde)."""

    def __init__(self):
        self.rows, self.decided, self.failed_ids, self.proposed, self.autos = {}, [], [], 0, []

    async def propose(self, tenant_id, user, assistant_slug, connection_slug, tool, arguments, ttl_s, *,
                      thread_id=None, tool_call_id=None, four_eyes=False, approvers=()):
        self.proposed += 1
        self.four_eyes, self.approvers, self.ttl = four_eyes, approvers, ttl_s
        action = PendingAction(uuid.uuid4(), connection_slug, tool, arguments,
                               datetime.now(UTC) + timedelta(seconds=ttl_s), thread_id, user=user,
                               assistant_slug=assistant_slug, four_eyes=four_eyes)
        self.rows[action.id] = (user, assistant_slug, action, tool_call_id, "pending")
        return action

    def _seen(self, row):
        """Satırın bugünkü hâli: karar verilince argüman yok, durum güncel."""
        action = row[2]
        return replace(action, status=ActionStatus(row[4]), arguments=action.arguments if row[4] == "pending" else {})

    def _mark(self, action_id, **changes):
        row = self.rows[action_id]
        self.rows[action_id] = (*row[:2], replace(row[2], **changes), *row[3:])

    async def find(self, tenant_id, thread_id, tool_call_id):
        return next((self._seen(r) for r in self.rows.values()
                     if r[2].thread_id == thread_id and r[3] == tool_call_id), None)

    async def decide(self, tenant_id, action_id, user, assistant_slug, approve, again=False, edited=False):
        self.edited = getattr(self, "edited", []) + ([action_id] if edited else [])
        row = self.rows.get(action_id)
        if row is None or row[0] != user or row[1] != assistant_slug:
            raise AppError("mcp_action_not_found", 404, "x")
        if again and (row[4] == ("approved" if approve else "rejected")        # kurtarma: aynı karar
                      or (approve and row[4] == "failed" and row[2].started)):
            return self._seen(row)
        if row[4] != "pending":
            raise AppError("mcp_action_decided", 409, "x")
        if row[2].expires_at <= datetime.now(UTC):
            raise AppError("mcp_action_expired", 410, "x")
        self.rows[action_id] = (*row[:4], "approved" if approve else "rejected")
        self.decided.append((action_id, approve))
        return row[2]

    async def failed(self, tenant_id, action_id):
        self.failed_ids.append(action_id)
        if action_id in self.rows:
            self.rows[action_id] = (*self.rows[action_id][:4], "failed")

    async def finish(self, tenant_id, action_id, outcome):
        action = self.rows[action_id][2]
        if action.started and (action.outcome is None or (action.outcome == "no_reply" != outcome)):
            self._mark(action_id, outcome=outcome)
            self.rows[action_id] = (*self.rows[action_id][:4], "approved" if outcome == "done" else "failed")
            self.failed_ids += [] if outcome == "done" else [action_id]

    async def start(self, tenant_id, action_id):
        row = self.rows[action_id]
        if row[2].started:
            return CallStart.ALREADY
        if row[4] != "approved":
            return CallStart.REFUSED
        self._mark(action_id, started=True)
        return CallStart.GRANTED

    async def record_auto(self, tenant_id, approver, assistant_slug, connection_slug, tool, *, thread_id=None,
                          tool_call_id=None):
        found = await self.find(tenant_id, thread_id, tool_call_id) if thread_id and tool_call_id else None
        if found is not None:
            return CallStart.ALREADY if found.started else CallStart.REFUSED
        action = PendingAction(uuid.uuid4(), connection_slug, tool, {}, datetime.now(UTC),
                               thread_id if tool_call_id else None, user=approver, assistant_slug=assistant_slug,
                               started=True, automatic=True)
        self.rows[action.id] = (approver, assistant_slug, action, tool_call_id, "approved")
        self.autos.append(tool)
        return CallStart.GRANTED

    async def unknown_before(self, tenant_id, thread_id, connection_slug, tool):
        unknown = False                       # satırlar ekleniş sırasıyla: insanın onayladığı ve çalışan işlem kaldırır
        for _, _, action, _, _ in self.rows.values():
            if (action.thread_id, action.connection_slug, action.tool) == (thread_id, connection_slug, tool):
                unknown = action.outcome == "no_reply" or (unknown and (action.automatic or action.outcome != "done"))
        return unknown


SAVER = InMemorySaver()       # süreçler arası durum (gerçek Postgres saver'ı tests/db'de)


def runner(model, definition=WRITE_DEF, client=None, pending=None, saver=None):
    return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {}, Dir(), client or Client(),
                       pending=pending or Pending(), checkpoints=checkpoints_of(saver or SAVER), model_context=lambda role: 16384)


def ask(text="SCRUM'a kayıt aç", **meta):
    return {"model": "assistant:jira-asistani", "messages": [{"role": "user", "content": text}],
            **({"metadata": meta} if meta else {})}


def tool_names(model, i=0):
    return [t["function"]["name"] for t in model.calls[i][1].get("tools") or []]


async def test_write_call_stops_for_approval_without_executing():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    client, pending = Client(), Pending()
    out = await runner(model, client=client, pending=pending).handle(PORTAL, ask())
    assert tool_names(model) == ["jira__searchJiraIssuesUsingJql", "jira__createJiraIssue", "read_tool_result",
                                 "current_time"]
    assert "Onaylı yazma araçları: createJiraIssue" in model.calls[0][1]["messages"][0]["content"]
    assert client.calls == [] and len(model.calls) == 1                       # araçta durdu, model beklemede
    meta = out.body["metadata"]
    assert meta["pending_action"]["tool"] == "createJiraIssue" and meta["pending_action"]["arguments"] == ARGS
    assert meta["steps"] == [{"tool": "mcp:Atlassian Cloud/createJiraIssue", "arguments": ARGS, "ok": True,
                              "pending": True}]
    assert out.body["choices"][0]["message"]["content"].startswith("Bu işlem için onayın gerekiyor")
    (row,) = pending.rows.values()
    assert row[2].thread_id                                                   # durum hangi çalıştırmada


async def test_portal_step_and_card_carry_catalog_card_and_server_title(monkeypatch):
    """Okunur ad katalogdan (GET /mcp/tool-labels): adım ve kart kartın kısa adını, sunucunun başlığını taşır;
    API'de yok (dış sözleşme değişmez)."""
    labelled = replace(SERVER, catalog_slug="atlassian-cloud")
    titled = [replace(t, title="Create issue") if t.name == "createJiraIssue" else t for t in SPECS]
    monkeypatch.setattr(Dir, "approved", lambda self, tenant_id, slugs: _async([labelled]))
    monkeypatch.setattr(Dir, "tools", lambda self, tenant_id, slugs: _async(titled))
    for caller, shown in ((PORTAL, True), (API, False)):
        model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
        definition = replace(WRITE_DEF, api_write="approve") if caller is API else WRITE_DEF
        meta = (await runner(model, definition=definition).handle(caller, ask())).body["metadata"]
        card, step = meta["pending_action"], meta["steps"][0]
        assert (card.get("catalog"), card.get("title")) == (("atlassian-cloud", "Create issue") if shown else
                                                             (None, None))
        assert (step.get("catalog"), step.get("title")) == (card.get("catalog"), card.get("title"))


async def _async(value):
    return value


async def test_parallel_write_calls_make_one_proposal():
    two = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "jira__createJiraIssue", "arguments": json.dumps(ARGS)}},
        {"id": "c2", "type": "function", "function": {"name": "jira__createJiraIssue",
                                                      "arguments": json.dumps(ARGS | {"summary": "ikinci"})}}]}
    pending = Pending()
    await runner(ScriptedModel(two), pending=pending).handle(PORTAL, ask())
    assert pending.proposed == 1


async def _proposed(pending, client):
    out = await runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS)), client=client,
                       pending=pending).handle(PORTAL, ask())
    return out.body["metadata"]["pending_action"]["id"]


async def test_approve_resumes_same_run_tool_runs_once_and_model_continues():
    pending, client = Pending(), Client()
    action_id = await _proposed(pending, client)
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "key = SCRUM-12"}, cid="c3"),
                          answer("SCRUM-12 oluşturuldu ve doğrulandı."))
    done = await runner(model, client=client, pending=pending).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert client.calls[0] == ("sk-chat", "hx_jira-createJiraIssue", ARGS)          # ADR-009, tam bir kez
    assert [c[1] for c in client.calls] == ["hx_jira-createJiraIssue", "hx_jira-searchJiraIssuesUsingJql"]
    first = model.calls[0][1]["messages"]
    assert first[-1]["role"] == "tool" and first[-1]["content"] == "[sonuç]\nSCRUM-12 oluşturuldu"
    assert first[1]["content"] == "SCRUM'a kayıt aç"           # aynı çalıştırma: "Onaylıyorum" modele gitmedi
    meta = done.body["metadata"]
    assert meta["action"] == {"id": action_id, "status": "approved"} and "pending_action" not in meta
    assert done.body["choices"][0]["message"]["content"] == "SCRUM-12 oluşturuldu ve doğrulandı."


async def test_reject_resumes_without_running_tool():
    pending, client = Pending(), Client()
    action_id = await _proposed(pending, client)
    model = ScriptedModel(answer("Tamam, kayıt açılmadı."))
    done = await runner(model, client=client, pending=pending).handle(
        PORTAL, ask("Vazgeçtim", hisar_action={"id": action_id, "decision": "reject"}))
    assert client.calls == []
    assert "onaylamadı" in model.calls[0][1]["messages"][-1]["content"]
    meta = done.body["metadata"]
    assert meta["action"]["status"] == "rejected" and meta["steps"][0]["error"] == "rejected"


async def test_other_user_or_lost_state_cannot_resume():
    pending = Pending()
    action_id = await _proposed(pending, Client())
    with pytest.raises(AppError) as exc:
        await runner(ScriptedModel(), pending=pending).handle(
            replace(PORTAL, user="u-mehmet"), ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert exc.value.code == "mcp_action_not_found"
    with pytest.raises(AppError) as exc:                       # durum yok (süpürüldü): süresi doldu, başarısız
        await runner(ScriptedModel(), pending=pending, saver=InMemorySaver()).handle(
            PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert exc.value.code == "mcp_action_expired" and pending.failed_ids


async def test_preview_and_eval_dry_run_write_tools():
    """Kuru çalıştırma (ADR-044): yazma aracı modele verilir, dış sisteme gitmez, adım ve modele işaretli."""
    preview = replace(PORTAL, purpose="embed", user=None, embed_assistant="jira-asistani")
    for caller, meta in ((preview, {"hisar_channel": "preview"}), (PORTAL, {"hisar_channel": "eval"})):
        model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Kuru çalıştırma: kayıt açılırdı."))
        client = Client()
        out = await runner(model, client=client).handle(caller, ask(**meta))
        assert client.calls == []
        assert model.calls[1][1]["messages"][-1]["content"].startswith("[kuru çalıştırma]")
        assert "Bu çalıştırma kuru" in model.calls[0][1]["messages"][0]["content"]
        step = out.body["metadata"]["steps"][0]
        assert step["dry_run"] is True and "pending_action" not in out.body["metadata"]


@pytest.mark.parametrize("caller,meta,definition", [
    (API, {}, WRITE_DEF),                                                    # müşteri uygulaması
    (replace(PORTAL, purpose="embed", user=None, embed_assistant="jira-asistani"), {}, WRITE_DEF),   # gömme
    (replace(PORTAL, user=None), {}, WRITE_DEF),                             # kimliksiz eski anahtar
    (PORTAL, {}, replace(WRITE_DEF, mcp_write=False)),                       # asistan izin vermedi
    (API, {"hisar_channel": "preview"}, WRITE_DEF),                          # önizleme işareti yalnızca gömmede
])
async def test_write_tools_hidden_where_policy_denies(caller, meta, definition):
    model = ScriptedModel(answer("x"))
    await runner(model, definition=definition).handle(caller, ask(**meta))
    assert tool_names(model) == ["jira__searchJiraIssuesUsingJql", "read_tool_result", "current_time"]


async def test_decision_from_api_key_without_api_write_is_refused_and_never_runs():
    """API'de yazma kapalı (varsayılan): API anahtarından gelen karar işlem bulamaz (ADR-046)."""
    client = Client()
    model = ScriptedModel(answer("x"))
    with pytest.raises(AppError) as exc:
        await runner(model, client=client).handle(API, ask(hisar_action={"id": str(uuid.uuid4()),
                                                                         "decision": "approve"}))
    assert exc.value.code == "mcp_action_not_found" and client.calls == []


async def test_passthrough_rejects_mcp_tool_type():
    class Models:
        async def complete(self, caller, body):  # pragma: no cover
            raise AssertionError

    service = ChatService(Models(), Limits())
    with pytest.raises(AppError) as exc:
        await service.run(API, {"model": "hisar-qwen", "messages": [{"role": "user", "content": "x"}],
                                "tools": [{"type": "mcp", "server_url": "litellm_proxy", "require_approval": "never"}]})
    assert exc.value.code == "validation_error"


async def test_write_channel_limit_is_explained_to_model():
    """Gömülü pencere / API: yazma aracı yok; model değişikliğin nerede yapılabildiğini söyler, uydurmaz."""
    model = ScriptedModel(answer("x"))
    await runner(model).handle(API, ask("Kaydın adını değiştir"))
    assert "yalnızca kurum portalının Sohbet ekranında" in model.calls[0][1]["messages"][0]["content"]
    model = ScriptedModel(answer("x"))
    await runner(model).handle(PORTAL, ask("Kaydın adını değiştir"))
    assert "yalnızca kurum portalının Sohbet ekranında" not in model.calls[0][1]["messages"][0]["content"]


async def test_run_state_lives_in_graph_state_and_survives_approval():
    """Ç3, DZ3 A4: tur sayısı, yedek model kararı ve `search_tools`'la açılan araçlar nesnede değil grafiğin
    durumunda (checkpoint); onayda durup sürünce korunur: yedek modelle devam edilir, açılan araç izinli ve araç
    kutusunda (devamda çağrılınca yürür). Koşucunun `fallback_used`'ı son durumdan."""
    from modules.harness.services.harness import HisarMiddleware
    from modules.harness.services.toolbox import Toolbox

    class Reserve(Dir):                    # gömmesi olmayan yazma aracı seçilir, okuma aracı yedekte kalır
        async def tools(self, tenant_id, slugs):
            return [SPECS[0], replace(SPECS[1], embedded=False)]

    saver, pending, client = InMemorySaver(), Pending(), Client()

    def make(model):
        limits = Limits(mcp_action_ttl_s=900, tools_selected_per_run=1, agent_fallback_enabled=1)
        return AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("jira-asistani", "Jira", WRITE_DEF, ())), {}, Reserve(), client,
                           pending=pending, checkpoints=checkpoints_of(saver), model_context=lambda role: 16384,
                           model_fallback=lambda role: "hisar-yedek")

    first = ScriptedModel({"role": "assistant", "content": ""}, tool_call("search_tools", {"query": "ara"}),
                          tool_call("jira__createJiraIssue", ARGS, cid="c2"))
    out = await make(first).handle(PORTAL, ask())
    action = out.body["metadata"]["pending_action"]
    assert tool_names(first) == ["jira__createJiraIssue", "search_tools", "read_tool_result", "current_time"]
    assert first.calls[1][1]["model"] == "hisar-yedek"                       # boş cevap: yedek model
    assert "jira__searchJiraIssuesUsingJql" in tool_names(first, 2)           # açılan araç izin listesinde
    thread = pending.rows[uuid.UUID(action["id"])][2].thread_id
    values = (await saver.aget_tuple({"configurable": {"thread_id": thread}})).checkpoint["channel_values"]
    assert values["hisar_fallback"] is True and values["hisar_opened"] == ["jira__searchJiraIssuesUsingJql"]
    assert values["hisar_rounds"] == 2

    second = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "key = SCRUM-12"}, cid="c3"),
                           answer("SCRUM-12 açıldı."))
    done = await make(second).handle(PORTAL, ask("Onaylıyorum", hisar_action={"id": action["id"],
                                                                             "decision": "approve"}))
    assert [c[1] for c in client.calls] == ["hx_jira-createJiraIssue", "hx_jira-searchJiraIssuesUsingJql"]
    assert second.calls[0][1]["model"] == "hisar-yedek"                     # yedek kararı korundu
    assert "jira__searchJiraIssuesUsingJql" in tool_names(second)            # açılan araç devamda da izinli
    assert done.body["metadata"]["action"]["status"] == "approved"
    assert done.body["choices"][0]["message"]["content"] == "SCRUM-12 açıldı."

    layer = HisarMiddleware(allowed=["x"], max_turns=1, on_response=lambda message: None)
    assert not {"fallback_used", "_rounds_seen"} & set(vars(layer)) and not hasattr(layer, "allow")
    assert "last_exec" not in vars(Toolbox(PORTAL, (), (), Search(), Library(), document_chars=8000))


CLAIM = "Talebi oluşturdum."


class FailingClient(Client):
    async def call(self, caller, name, arguments, per_user=False):
        self.calls.append((caller.key, name, arguments))
        return "yetki yok", True


def _ops_denied():
    from modules.connections.contract import Condition, ToolRule

    async def rules(self, tenant_id, slugs):
        return [ToolRule(uuid.uuid4(), "OPS yasak", "jira", "createJiraIssue", (Condition("projectKey", "eq", "OPS"),),
                         "deny")]
    return rules


@pytest.mark.parametrize("decision, client", [
    ({"decision": "reject"}, Client),
    ({"decision": "respond", "message": "Başlığa tarih ekle"}, Client),
    ({"decision": "edit", "args": ARGS | {"projectKey": "OPS"}}, Client),           # düzenlenen girdide kural reddi
    ({"decision": "approve"}, FailingClient),                                       # yürüdü ama hata (status=error)
])
async def test_write_claim_after_unexecuted_write_is_replaced(decision, client, monkeypatch):
    """YI şart 1: ret, not, kural reddi ve hatayla dönen yazma yürütülmüş sayılmaz (işaretsiz): kartsız "oluşturdum"
    kullanıcıya gitmez, dürüst metin gider."""
    from modules.harness.services.answer_checks import WRITE_NOT_DONE

    monkeypatch.setattr(Dir, "rules", _ops_denied())
    pending, client = Pending(), client()
    action_id = await _proposed(pending, client)
    done = await runner(ScriptedModel(answer(CLAIM)), client=client, pending=pending).handle(
        PORTAL, ask("Karar", hisar_action={"id": action_id, **decision}))
    assert done.body["choices"][0]["message"]["content"] == WRITE_NOT_DONE
    assert done.body["metadata"]["context"]["problems"] == ["fabricated_write"]


async def test_write_claim_after_dry_run_is_replaced():
    from modules.harness.services.answer_checks import WRITE_NOT_DONE

    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer(CLAIM))
    out = await runner(model).handle(PORTAL, ask(hisar_channel="eval"))
    assert out.body["metadata"]["steps"][0]["dry_run"] is True
    assert out.body["choices"][0]["message"]["content"] == WRITE_NOT_DONE


async def test_write_claim_after_executed_write_is_kept():
    """Onaylı yürütme ve API otomatik onayından sonra "oluşturuldu" iddia değildir (yürütülmüş yazma işaretli)."""
    pending, client = Pending(), Client()
    action_id = await _proposed(pending, client)
    done = await runner(ScriptedModel(answer("Talebiniz oluşturuldu: SCRUM-12.")), client=client, pending=pending).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert done.body["choices"][0]["message"]["content"] == "Talebiniz oluşturuldu: SCRUM-12."
    assert "problems" not in done.body["metadata"]["context"]
    auto = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))
    client = Client()
    out = await runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer(CLAIM)), definition=auto,
                       client=client).handle(API, ask())
    assert len(client.calls) == 1 and out.body["choices"][0]["message"]["content"] == CLAIM


def test_card_carries_the_unknown_outcome_warning_only_when_true():
    card = ProposedAction(uuid.uuid4(), "Jira", "createJiraIssue", {}, "2026-12-26T00:00:00Z")
    for warned in (False, True):
        shown = completion("m", AgentResult("", pending_action=replace(card, outcome_unknown_before=warned)))
        assert shown["metadata"]["pending_action"].get("outcome_unknown_before") == (True if warned else None)
