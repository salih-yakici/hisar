"""Sistem başına yazma izni koşuda (ARC adım 6, ADR-040 eki): yazma aracı yalnız etkin kümedeki bağlantıdan verilir —
seçilenlerde, yedekte ve `search_tools`'ta; kökte, alt görevde, alt asistanda, süren koşuda ve görevde. Liste yokken
(ARC öncesi asistan) araçlar ve şemalar bugünkü gibi."""
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.limits import Limit
from modules.connections.contract import IdentityMode, ToolRule
from modules.evaluation.contract import EvalCase, ToolExpectation
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.subtask import narrowed
from modules.harness.domain.tasks import AUTONOMOUS, FULL, AgentTask
from modules.harness.ports import CatalogTool, McpServer, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.task_gate import gate_checks
from modules.studio.contract import Definition, Delegate, PlanMode
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, answer, tool_call
from tests.modules.harness.test_mcp_write import API, PORTAL, Client, Pending, tool_names
from tests.modules.harness.test_subtask import RESULT, skill
from tests.modules.harness.test_task_autonomy import Autonomy, caller

BOTH = Definition("medium", "Sen talep asistanısın.", (), 0.1, mcp=("crm", "ik"), mcp_write=True)
ONLY_CRM = replace(BOTH, mcp_write_connections=("crm",))
SERVERS = (McpServer("crm", "CRM", "hx_crm", ("kayit_ac",), identity_mode=IdentityMode.USER),
           McpServer("ik", "İK", "hx_ik", ("izin_ac",), identity_mode=IdentityMode.USER))
SCHEMA = {"type": "object", "properties": {"ad": {"type": "string"}}}
CATALOG = tuple(CatalogTool(c, t, f"{t} aracı", SCHEMA) for c, t in (
    ("crm", "kayit_ara"), ("crm", "kayit_ac"), ("ik", "izin_ara"), ("ik", "izin_ac")))
READS, CRM_WRITE, IK_WRITE = {"crm__kayit_ara", "ik__izin_ara"}, "crm__kayit_ac", "ik__izin_ac"


class TwoSystems:
    def __init__(self, rules=()):
        self._rules = list(rules)

    async def approved(self, tenant_id, slugs):
        return [s for s in SERVERS if s.slug in slugs]

    async def tools(self, tenant_id, slugs):
        return [t for t in CATALOG if t.connection in slugs]

    async def rank(self, tenant_id, slugs, vector, limit):
        return []

    async def rules(self, tenant_id, slugs):
        return self._rules

    async def record_rule(self, tenant_id, rule_id, tool, effect):
        return None


def build(model, definition, *, client=None, pending=None, saver=None, skills=(), limits=None, autonomy=None,
          others=None):
    store = VersionedStore({("talep", None): StoredAssistant("talep", "Talep", definition, ()), **(others or {})})
    return AgentRunner(model, limits or Limits(mcp_action_ttl_s=900, delegates_per_assistant=3), Search(), Library(),
                       ConcurrencyGate(), store, {k.slug: k for k in skills}, TwoSystems(), client or Client(),
                       pending=pending or Pending(), checkpoints=checkpoints_of(saver or InMemorySaver()),
                       autonomy=autonomy, model_context=lambda role: 16384)


def ask(text="Talep aç", **meta):
    return {"model": "assistant:talep", "messages": [{"role": "user", "content": text}],
            **({"metadata": meta} if meta else {})}


def mcp_names(model, i=0):
    return {n for n in tool_names(model, i) if n.startswith(("crm__", "ik__"))}


@pytest.mark.parametrize("chosen,expected", [
    (None, READS | {CRM_WRITE, IK_WRITE}), (("crm", "ik"), READS | {CRM_WRITE, IK_WRITE}),
    (("crm",), READS | {CRM_WRITE}), ((), READS), (("silinmis",), READS)])
async def test_write_tools_only_from_open_systems(chosen, expected):
    model = ScriptedModel(answer("x"))
    await build(model, replace(BOTH, mcp_write_connections=chosen)).handle(PORTAL, ask())
    assert mcp_names(model) == expected
    prompt = model.calls[0][1]["messages"][0]["content"]
    assert ("izin_ac" in prompt) is (IK_WRITE in expected)                    # ortam bölümü de saymaz


async def test_list_without_flag_opens_nothing():
    """`mcp_write` kapalıysa dolu liste de yazma açmaz (G-K1)."""
    model = ScriptedModel(answer("x"))
    await build(model, replace(ONLY_CRM, mcp_write=False)).handle(PORTAL, ask())
    assert mcp_names(model) == READS


async def test_old_assistant_keeps_tool_names_and_schemas():
    """Liste yokken modele giden araçlar bayt bayt sabit (A-T1)."""
    def shape(name, description, connection):
        return {"type": "function", "function": {"name": name, "description": f"[{connection}] {description}",
                                                 "parameters": SCHEMA}}
    read = [shape("crm__kayit_ara", "kayit_ara aracı", "CRM"), shape("ik__izin_ara", "izin_ara aracı", "İK")]
    write = [shape("crm__kayit_ac", "kayit_ac aracı", "CRM"), shape("ik__izin_ac", "izin_ac aracı", "İK")]
    for enabled, expected in ((True, [read[0], write[0], read[1], write[1]]), (False, read)):
        model = ScriptedModel(answer("x"))
        await build(model, replace(BOTH, mcp_write=enabled)).handle(PORTAL, ask())
        assert [t for t in model.calls[0][1]["tools"] if "__" in t["function"]["name"]] == expected


async def test_closed_write_tool_is_neither_in_reserve_nor_in_search():
    """Araçlar sığmayınca kalanlar yedekte: kapalı sistemin yazma aracı `search_tools`'la da açılmaz (A-T2)."""
    for definition, found in ((ONLY_CRM, False), (BOTH, True)):
        model = ScriptedModel(tool_call("search_tools", {"query": "izin_ac"}), answer("x"))
        await build(model, definition, limits=Limits(mcp_action_ttl_s=900, tools_selected_per_run=1)).handle(
            PORTAL, ask())
        assert "search_tools" in tool_names(model)
        assert (IK_WRITE in mcp_names(model, 1)) is found


async def test_model_cannot_call_closed_write_tool_by_name():
    model, client, pending = ScriptedModel(tool_call(IK_WRITE, {"ad": "x"}), answer("x")), Client(), Pending()
    await build(model, ONLY_CRM, client=client, pending=pending).handle(PORTAL, ask())
    assert client.calls == [] and pending.proposed == 0


@pytest.mark.parametrize("scope,expected", [
    (("connections_write",), READS | {CRM_WRITE}),             # yazma kapsamı: yalnız açık sistem
    (("connections",), READS),                                 # okuma kapsamı: açık listeye rağmen 0
    (("connections", "browser_write"), READS),                 # yalnız tarayıcıda yazar: bağlantıda 0
    (("browser_write",), set())])
async def test_subtask_gets_only_open_systems_and_only_in_write_scope(scope, expected):
    """G-T8, A-T3: `browser_write` kapsamı yazma kipini açar, bağlantı yazmasını açmaz."""
    for chosen in (("crm",), None):
        definition = replace(BOTH, mcp_write_connections=chosen, subtasks=True, browser=True, skills=("kayit",))
        model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "Aç"}),
                              tool_call("SubTaskResult", RESULT), answer("Bitti."))
        await build(model, definition, skills=(skill(scope=scope),)).handle(PORTAL, ask(), run_id=uuid.uuid4())
        allowed = expected | {IK_WRITE} if chosen is None and CRM_WRITE in expected else expected
        assert mcp_names(model, 1) == allowed, chosen


def test_narrowed_empties_set_without_write_scope():
    root = AssistantDefinition.from_definition("talep", "Talep", ONLY_CRM)
    assert root.write_connections == ("crm",) and root.mcp_write
    read = narrowed(root, skill(scope=("connections", "browser_write")))
    assert read.write_connections == () and read.mcp_write_connections == ()
    assert replace(read, mcp_write=True).write_connections == ()               # geçici tarayıcı izni kümeyi açmaz
    assert narrowed(root, skill()).write_connections == ("crm",)


async def test_plan_step_uses_same_set():
    """Plan adımı alt görevdir: aynı küme."""
    definition = replace(ONLY_CRM, plan_mode=PlanMode.WHEN_NEEDED, skills=("kayit",))
    plan = {"todos": [{"content": "Kayıt aç", "status": "pending", "skill": "kayit"}]}
    model = ScriptedModel(tool_call("write_todos", plan), *[answer("x")] * 6)
    await build(model, definition, skills=(skill(),)).handle(PORTAL, ask(), run_id=uuid.uuid4())
    assert len(model.calls) > 1 and all(IK_WRITE not in tool_names(model, i) for i in range(len(model.calls)))


async def test_sub_assistant_uses_its_own_list():
    """Alt asistan yalnız kendi listesini kullanır; üstün açık listesi ona geçmez, onunki üste (G-T8)."""
    boss = replace(BOTH, mcp_write_connections=("ik",), delegates=(Delegate("alt", "Talep açmak"),))
    others = {("alt", None): StoredAssistant("alt", "Alt", ONLY_CRM, ())}
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "alt", "question": "Aç"}), answer("x"), answer("y"))
    await build(model, boss, others=others).handle(PORTAL, ask())
    assert mcp_names(model, 0) == READS | {IK_WRITE} and mcp_names(model, 1) == READS | {CRM_WRITE}


async def test_resumed_run_drops_system_closed_meanwhile():
    """Onay beklerken sistemin yazması asistanda kapatıldı: onay verilse de dış çağrı yok."""
    saver, pending, client = InMemorySaver(), Pending(), Client()
    first = ScriptedModel(tool_call(IK_WRITE, {"ad": "x"}))
    out = await build(first, BOTH, client=client, pending=pending, saver=saver).handle(PORTAL, ask())
    action = out.body["metadata"]["pending_action"]["id"]
    second = ScriptedModel(answer("x"), answer("x"))
    await build(second, ONLY_CRM, client=client, pending=pending, saver=saver).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action, "decision": "approve"}))
    assert client.calls == []


@pytest.mark.parametrize("level", [3, 4])
async def test_task_levels_cannot_write_to_closed_system(level):
    """Kademe 4 her onaylı yazma aracını kendisi çalıştırır: yalnız açık sistemde (A-T2)."""
    for tool, calls in ((IK_WRITE, 0), (CRM_WRITE, 1 if level == 4 else 0)):
        model, client, autonomy = ScriptedModel(tool_call(tool, {"ad": "x"}), answer("x")), Client(), Autonomy()
        await build(model, ONLY_CRM, client=client, autonomy=autonomy).handle(
            caller(level), ask(), run_id=uuid.uuid4(), durable=True)
        assert mcp_names(model) == READS | {CRM_WRITE}
        assert len(client.calls) == calls and len(autonomy.records) == calls


async def test_api_auto_does_not_open_closed_system():
    definition = replace(ONLY_CRM, api_write="auto", api_auto_tools=("izin_ac", "kayit_ac"))
    for tool, calls in ((IK_WRITE, 0), (CRM_WRITE, 1)):
        model, client = ScriptedModel(tool_call(tool, {"ad": "x"}), answer("x")), Client()
        await build(model, definition, client=client).handle(API, ask())
        assert len(client.calls) == calls


async def test_api_auto_does_not_follow_renamed_operation():
    """Anlamı değişen uç yeni ad alır (ARC): eski adı taşıyan otomatik liste yeni ucu onaysız çalıştırmaz; geri
    yüklenen eski sürüm de aynı eski adı taşır (G-T2)."""
    model, client, pending = ScriptedModel(tool_call(CRM_WRITE, {"ad": "x"})), Client(), Pending()
    await build(model, replace(BOTH, api_write="auto", api_auto_tools=("kayit_ac_1",)), client=client,
                pending=pending).handle(API, ask())
    assert client.calls == [] and pending.proposed == 1


# --- görev kapısı (kademe 3 kuralı, kademe 4 aracı) --------------------------------------------------------------------

ASSISTANT_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
RULES = tuple(ToolRule(uuid.UUID(int=i), slug, slug, tool, (), "auto", channels=("task",), position=i)
              for i, (slug, tool) in enumerate((("crm", "kayit_ac"), ("ik", "izin_ac")), 1))


class _Uow:
    def __init__(self, definition):
        async def value(v):
            return v
        published = SimpleNamespace(definition=definition)
        connections = [SimpleNamespace(slug=s.slug, name=s.name, write_tools=s.write_tools, links_users=lambda: True)
                       for s in SERVERS]
        self.assistants = SimpleNamespace(
            get=lambda i: value(SimpleNamespace(id=ASSISTANT_ID, slug="talep", published_fingerprint="fp",
                                                published_version=1)), version=lambda i, v: value(published))
        self.mcp = SimpleNamespace(list=lambda: value(connections))
        self.tool_rules = SimpleNamespace(list=lambda: value(list(RULES)))
        self.evals = SimpleNamespace(latest_done_matching=lambda i, f: value(None))
        self.tasks = SimpleNamespace(autonomy_history=lambda i, w, s: value((None, 0, 0, 0)),
                                     full_autonomy=lambda: value(False))

    async def effective_limits(self):
        return {limit: 1 for limit in Limit}


async def _frozen(definition, level):
    task = AgentTask(uuid.uuid4(), "Gece", ASSISTANT_ID, "Talepleri işle", "0 3 * * *", "u-ayse", "failure", True, None,
                     None, None, datetime.now(UTC), level=3)
    checks, frozen = await gate_checks(_Uow(definition), task, level)
    return next(c for c in checks if c.key == "rules"), frozen


async def test_gate_counts_only_open_systems_at_both_levels():
    rule, frozen = await _frozen(ONLY_CRM, AUTONOMOUS)
    assert rule.ok and frozen["rules"] == [f"{uuid.UUID(int=1)}:1"]            # `ik` kuralı sayılmaz
    rule, frozen = await _frozen(ONLY_CRM, FULL)
    assert rule.ok and frozen["tools"] == ["crm/kayit_ac"]
    for closed in (replace(BOTH, mcp_write_connections=()), replace(ONLY_CRM, mcp_write=False)):
        for level in (AUTONOMOUS, FULL):
            rule, frozen = await _frozen(closed, level)
            assert not rule.ok and frozen["rules"] == [] and not frozen.get("tools")


@pytest.mark.parametrize("level", [AUTONOMOUS, FULL])
@pytest.mark.parametrize("form", ["{}", "CRM/{}", "mcp:CRM/{}"])
async def test_question_written_for_old_name_does_not_count_for_renamed_tool(level, form):
    """Ucun anlamı değişince adı da değişir (`talep_ac` → `talep_ac_2`): eski adı bekleyen değerlendirme sorusu yeni
    aracın soru sayısına girmez, görev kapısının `cases` satırı düşer. Yeni adla yazılan soru sayılır."""
    async def value(v):
        return v

    task = AgentTask(uuid.uuid4(), "Gece", ASSISTANT_ID, "Talepleri işle", "0 3 * * *", "u-ayse", "failure", True, None,
                     None, None, datetime.now(UTC), level=3)
    run = SimpleNamespace(id=uuid.uuid4(), total=1, passed=1, repeats=1, unstable=0, finished_at=datetime.now(UTC))
    for asked, ok, detail in (("talep_ac", False, "Eksik soru: talep_ac_2 (0/1)"),
                              ("talep_ac_2", True, "Her araç için yeterli soru")):
        uow = _Uow(ONLY_CRM)
        uow.mcp.list = lambda: value([SimpleNamespace(slug="crm", name="CRM", write_tools=("talep_ac_2",),
                                                      links_users=lambda: True)])
        uow.tool_rules.list = lambda: value([replace(RULES[0], tool="talep_ac_2")])
        case = EvalCase("Talep aç", expect_tools=(ToolExpectation(form.format(asked)),))
        uow.evals = SimpleNamespace(latest_done_matching=lambda i, f: value(run),
                                    run_cases=lambda i, case=case: value([case]))
        checks, _ = await gate_checks(uow, task, level)
        cases = next(c for c in checks if c.key == "cases")
        assert (cases.ok, cases.detail) == (ok, detail)


async def test_gate_snapshot_of_old_assistant_is_byte_identical():
    """D17: liste yok ve `mcp_write` açıkken istek parmak izinin girdisi değişmez."""
    base = ('{"assistant": "11111111-1111-4111-8111-111111111111", "version": "fp", "rules": '
            '["00000000-0000-0000-0000-000000000001:1", "00000000-0000-0000-0000-000000000002:2"], '
            '"instructions": "Talepleri işle"')
    for level, tail in ((AUTONOMOUS, "}"), (FULL, ', "level": 4, "tools": ["crm/kayit_ac", "ik/izin_ac"]}')):
        _, frozen = await _frozen(BOTH, level)
        assert json.dumps(frozen, ensure_ascii=False) == base + tail
