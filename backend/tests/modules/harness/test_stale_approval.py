"""Bekleyen onayın yeniden denetimi (ARC adım 6; security G-E1, G-E2; denetmen D-E1, D-E3): onay beklerken araç değişti,
kapandı ya da bağlantı yeniden kurulduysa onay dış sisteme gitmez, işlem `failed` olur. Ret ve not her durumda sürer;
plan, bellek ve tarayıcı kartları etkilenmez (test_plan.py, test_long_memory.py, test_browser_tools.py). Gerçek uç
değişikliği ve Postgres: tests/contracts/harness/test_stale_approval_db.py."""
import asyncio
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import NodeCancelledError

from hisar_core.errors import AppError
from modules.harness.domain.browser import WRITE as BROWSER_WRITE
from modules.harness.ports import CatalogTool, McpServer, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.write_gate import OWN_CARDS
from modules.studio.contract import Definition, Delegate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, answer, tool_call
from tests.modules.harness.test_mcp_write import API, PORTAL, Client, Pending, ask
from tests.modules.harness.test_mcp_write import ARGS as MCP_ARGS
from tests.modules.harness.test_task_autonomy import AUTO_RULE, Autonomy
from tests.modules.harness.test_task_autonomy import caller as task_caller
from tests.modules.harness.test_task_autonomy import runner as task_runner

BEFORE = datetime.now(UTC) - timedelta(days=30)
CRM = Definition("medium", "Sen talep asistanısın.", (), 0.1, mcp=("crm",), mcp_write=True)
BOSS = Definition("medium", "Yönetici.", (), 0.1, delegates=(Delegate("alt", "Talep açmak"),))
ARGS = {"ad": "x"}


class Catalog:
    """Kurumun bağlantısı; test araya girip araçları değiştirir (`write`, `read`, `created_at`)."""

    def __init__(self, slug="crm", write=("kayit_ac",), read=()):
        self.slug, self.write, self.read, self.created_at, self.rows = slug, write, read, BEFORE, []

    async def approved(self, tenant_id, slugs):
        return [McpServer(self.slug, "CRM", "hx", self.write, created_at=self.created_at)] if self.slug in slugs else []

    async def tools(self, tenant_id, slugs):
        return [CatalogTool(self.slug, t, t, {"type": "object"}) for t in (*self.write, *self.read)] \
            if self.slug in slugs else []

    async def rank(self, tenant_id, slugs, vector, limit):
        return []

    async def rules(self, tenant_id, slugs):
        return self.rows

    async def record_rule(self, tenant_id, rule_id, tool, effect):
        return None


class Dated(Pending):
    """Öneri zamanı dolu (Postgres gibi)."""

    async def propose(self, *args, **kw):
        action = replace(await super().propose(*args, **kw), created_at=datetime.now(UTC))
        self.rows[action.id] = (*self.rows[action.id][:2], action, *self.rows[action.id][3:])
        return action


async def streamed(out):
    """Akışın son parçasındaki metadata; hata olayı akışsız yoldaki gibi `AppError`."""
    for line in b"".join([c async for c in out.chunks]).decode().splitlines():
        part = json.loads(line[6:]) if line.startswith("data: {") else {}
        if "error" in part:
            raise AppError(part["error"]["code"], 500, part["error"]["message"])
        if "metadata" in part:
            return part["metadata"]
    raise AssertionError("akış bitmedi")


class World:
    def __init__(self, definition=CRM, catalog=None, tool="crm__kayit_ac", caller=PORTAL):
        self.catalog, self.client, self.pending, self.saver = catalog or Catalog(), Client(), Dated(), InMemorySaver()
        self.definition, self.tool, self.caller = definition, tool, caller
        self.checkpoints, self.stream, self.child, self.text = checkpoints_of(self.saver), False, CRM, ""
        self.limits, self.fallback = {}, None              # ek kısıtlar ve yedek model adı
        self.autonomy = None                               # görevin onaysız yazmaları

    async def handle(self, model, text="Aç", caller=None, action=None, **kw):
        store = VersionedStore({("talep", None): StoredAssistant("talep", "Talep", self.definition, ()),
                                ("alt", None): StoredAssistant("alt", "Alt", self.child, ())})
        runner = AgentRunner(model, Limits(mcp_action_ttl_s=900, four_eyes_action_ttl_s=900,
                                           delegates_per_assistant=3, **self.limits), Search(), Library(),
                             ConcurrencyGate(), store, {}, self.catalog, self.client, pending=self.pending,
                             checkpoints=self.checkpoints, model_context=lambda role: 16384,
                             model_fallback=lambda role: self.fallback, autonomy=self.autonomy)
        out = await runner.handle(caller or self.caller, {
            "model": "assistant:talep", "messages": [{"role": "user", "content": text}],
            **({"metadata": {"hisar_action": action}} if action else {}),
            **({"stream": True} if self.stream else {})}, **kw)
        if self.stream:
            return await streamed(out)
        self.text = out.body["choices"][0]["message"]["content"]
        return out.body["metadata"]

    async def propose(self, *before):
        meta = await self.handle(ScriptedModel(*before, tool_call(self.tool, ARGS, cid="w1")))
        return meta["pending_action"]["id"]

    async def decide(self, action_id, kind="approve", model=None, **kw):
        extra = {"edit": {"args": {"ad": "y"}}, "respond": {"message": "Sonra"}}.get(kind, {})
        return await self.handle(model or ScriptedModel(answer("x"), answer("y")), "Karar",
                                 action={"id": action_id, "decision": kind, **extra}, **kw)

    async def refused(self, action_id, kind="approve", **kw):
        with pytest.raises(AppError) as e:
            await self.decide(action_id, kind, **kw)
        assert (e.value.code, e.value.status) == ("mcp_action_expired", 410)
        assert e.value.message == "Araç değişti ya da onayın süresi doldu; asistandan yeniden iste"
        assert self.client.calls == [] and self.pending.failed_ids == [uuid.UUID(action_id)]


def renamed(c):
    c.write = ("kayit_ac_2",)                      # anlamı değişti ve yeniden açıldı


def closed(c):
    c.write = ()


def became_read(c):
    c.write, c.read = (), ("kayit_ac",)


def recreated(c):
    c.created_at = datetime.now(UTC)               # silindi, aynı adla kuruldu, aynı araç açıldı


def removed(c):
    c.slug = "baska"


CHANGES = (renamed, closed, became_read, recreated, removed)


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("kind", ["approve", "edit"])
async def test_approval_of_changed_tool_calls_nothing_and_fails(change, kind):
    world = World()
    action = await world.propose()
    change(world.catalog)
    await world.refused(action, kind)
    assert not world.saver.storage                                             # sürmeyecek durum tutulmaz


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("kind,shown", [("reject", "onaylamadı"), ("respond", "Sonra")])
async def test_reject_and_note_still_continue(change, kind, shown):
    world = World()
    action = await world.propose()
    change(world.catalog)
    model = ScriptedModel(answer("Tamam."))
    meta = await world.decide(action, kind, model)
    assert meta["action"]["status"] == "rejected" and shown in model.calls[0][1]["messages"][-1]["content"]
    assert world.client.calls == [] and world.pending.failed_ids == []


@pytest.mark.parametrize("before", [True, False])
async def test_untouched_tool_still_runs(before):
    """Göçten önceki bekleyen onay da (G-T4): zamanı bilinmeyen kayıt yalnız listeyle sınanır."""
    world = World()
    action = await world.propose()
    if before:
        world.catalog.created_at = None
    assert (await world.decide(action))["action"]["status"] == "approved"
    assert len(world.client.calls) == 1 and world.pending.failed_ids == []


async def test_long_names_that_collide_after_cut_cannot_swap_tools():
    """G-E1: `kısaad__araç` 64 karakterde kesilir; eski ve yeni uç modele aynı adla görünür."""
    old = "t" * 62
    slug = "b" * 32
    definition = replace(CRM, mcp=(slug,))
    world = World(definition, Catalog(slug, (old,)), f"{slug}__{old}"[:64])
    action = await world.propose()
    world.catalog.write = (f"{old}_2",)                                        # eski ad kapandı: kayda bakılır
    await world.refused(action)

    world = World(definition, Catalog(slug, (old,)), f"{slug}__{old}"[:64])
    action = await world.propose()
    world.catalog.write = (old, f"{old}_2")                                    # ikisi de açık: bağ yenisine düşer
    meta = await world.decide(action)
    assert meta["action"]["status"] == "failed" and world.client.calls == []
    assert world.pending.failed_ids == [uuid.UUID(action)]


async def test_sub_assistant_approval_is_checked_by_its_own_connection():
    """G-E2: öneri kökün kaydında, kökün bağlantısı yok: geçerli onay çalışır, değişen araç düşer."""
    for change, calls in ((None, 1), (renamed, 0)):
        world = World(BOSS)
        action = await world.propose(tool_call("ask_assistant", {"assistant": "alt", "question": "Aç"}, cid="d1"))
        if change:
            change(world.catalog)
            await world.refused(action)
        else:
            assert (await world.decide(action))["action"]["status"] == "approved"
        assert len(world.client.calls) == calls


@pytest.mark.parametrize("change", CHANGES)
async def test_recovered_run_checks_right_before_the_call(change):
    """Karar yazıldıktan sonra süreç düştü, araç bu arada değişti: kurtarma eski onayla çağırmaz (D-E3)."""
    world = World(replace(CRM, api_write="approve"), caller=API)
    action = await world.propose()
    row = world.pending.rows[uuid.UUID(action)]
    await world.pending.decide(API.tenant_id, uuid.UUID(action), row[0], row[1], True)
    change(world.catalog)
    meta = await world.decide(action, run_id=uuid.uuid4(), durable=True, recovering=True)
    assert world.client.calls == [] and world.pending.failed_ids == [uuid.UUID(action)]
    assert meta["action"] == {"id": action, "status": "failed"}


async def test_recovered_run_does_not_fail_a_write_that_already_ran():
    """D-E3: yazma çalıştı, model turunda süreç düştü, sonra araç değişti: kurtarmada yeniden çağrılmaz, işlem düşmez."""
    world, rid = World(replace(CRM, api_write="approve"), caller=API), uuid.uuid4()
    action = await world.propose()

    class Down(ScriptedModel):
        async def complete(self, caller, body):
            raise ConnectionResetError("süreç düştü")

    with pytest.raises(Exception):  # noqa: B017 — düşme biçimi önemsiz; kurtarma ölçülür
        await world.decide(action, model=Down(), run_id=rid, durable=True)
    assert len(world.client.calls) == 1
    renamed(world.catalog)
    await world.decide(action, run_id=rid, durable=True, recovering=True)
    assert len(world.client.calls) == 1 and world.pending.failed_ids == []


@pytest.mark.parametrize("change", CHANGES)
async def test_recovered_run_says_outcome_unknown_when_the_call_may_have_run(change):
    """Dış çağrı gitti, sonucu kaydedilmeden süreç düştü, araç bu arada değişti: ikinci çağrı yok, "yapılmadı" denmez."""
    world, rid = World(replace(CRM, api_write="approve"), caller=API), uuid.uuid4()
    action = await world.propose()

    class Dies(Client):
        async def call(self, *args, **kw):
            await super().call(*args, **kw)
            raise asyncio.CancelledError                       # süreç düştü: düğüm bitmedi, checkpoint yok

    world.client = Dies()
    with pytest.raises(NodeCancelledError):
        await world.decide(action, run_id=rid, durable=True)
    assert len(world.client.calls) == 1 and world.pending.failed_ids == [uuid.UUID(action)]     # iptalde de yazılır
    change(world.catalog)
    model = ScriptedModel(answer("Kontrol edin."))
    meta = await world.decide(action, model=model, run_id=rid, durable=True, recovering=True)
    seen = model.calls[0][1]["messages"][-1]["content"]
    assert "sonucu bilinmiyor" in seen and "hedef sistemden kontrol et" in seen and "YAPILMADI" not in seen
    assert "sonucu bilinmiyor" in meta["steps"][-1]["message"]
    assert len(world.client.calls) == 1 and meta["action"] == {"id": action, "status": "failed"}


async def test_write_closed_for_the_system_or_access_lost_fails_the_approval():
    """Araç kurumda açık ama bu koşuda bağ yok (asistanda bu sistemin yazması kapatıldı, öteki açık): onay çalışmaz,
    işlem düşer. Yazma bütünüyle kapandıysa karar baştan bulunamaz (var olan kural)."""
    world = World()
    action = await world.propose()
    world.definition = replace(CRM, mcp_write=False)
    with pytest.raises(AppError) as e:
        await world.decide(action)
    assert e.value.code == "mcp_action_not_found" and world.client.calls == []
    world.definition = replace(CRM, mcp=("crm", "ik"), mcp_write_connections=("ik",))
    meta = await world.decide(action)
    assert meta["action"]["status"] == "failed" and world.client.calls == []
    assert world.pending.failed_ids == [uuid.UUID(action)]


async def test_decision_wins_over_auto_opened_meanwhile():
    """Kart açıkken araç API'de otomatik listeye alındı: ret yine çalıştırmaz."""
    world = World(replace(CRM, api_write="approve"), caller=API)
    action = await world.propose()
    world.definition = replace(CRM, api_write="auto", api_auto_tools=("kayit_ac",))
    meta = await world.decide(action, "reject")
    assert meta["action"]["status"] == "rejected" and world.client.calls == []


@pytest.mark.parametrize("level,rules", [(3, (AUTO_RULE,)), (4, ())])
@pytest.mark.parametrize("kind,calls", [("reject", 0), ("respond", 0), ("approve", 1)])
async def test_decision_wins_over_task_autonomy_opened_meanwhile(level, rules, kind, calls):
    """Kart açıkken araç görevin otomatik kapsamına girdi (kademe 3 kuralı eklendi ya da görev kademe 4'e çıktı): ret ve
    not çalıştırmaz; onay bir kez, kullanıcının kararıyla çalışır, onaysız yazma kaydı düşmez."""
    client, pending, autonomy = Client(), Pending(), Autonomy()
    first = ScriptedModel(tool_call("jira__createJiraIssue", MCP_ARGS, cid="w1"))
    out = await task_runner(first, autonomy, rules=(), client=client, pending=pending).handle(
        task_caller(3), ask(), run_id=uuid.uuid4(), durable=True)
    action = out.body["metadata"]["pending_action"]["id"]
    decision = {"id": action, "decision": kind, **({"message": "Sonra"} if kind == "respond" else {})}
    out = await task_runner(ScriptedModel(answer("Tamam.")), autonomy, rules=rules, client=client,
                            pending=pending).handle(
        task_caller(level), ask("Karar", hisar_action=decision), run_id=uuid.uuid4(), durable=True)
    assert out.body["metadata"]["action"]["status"] == ("approved" if calls else "rejected")
    assert len(client.calls) == calls and autonomy.records == []


@pytest.mark.parametrize("slug,tool", [("plan", "kayit_ac"), ("memory", "kayit_ac"), ("browser", "kayit_ac")])
async def test_connection_named_like_own_card_is_still_checked(slug, tool):
    """G-E2, D-E1: istisna yalnız kısa ada bakmaz; kurum "plan" adlı bağlantı açabilir."""
    world = World(replace(CRM, mcp=(slug,)), Catalog(slug, (tool,)), f"{slug}__{tool}")
    action = await world.propose()
    renamed(world.catalog)
    await world.refused(action)


@pytest.mark.parametrize("change", [closed, recreated, became_read])
async def test_connection_with_the_exact_own_card_pair_is_caught_at_the_call(change):
    """`browser` adlı bağlantının `browser_click` aracı yerleşik çiftle aynı: bağ gerçek olduğu için yine denetlenir."""
    assert ("browser", "browser_click") in OWN_CARDS and "browser_click" in BROWSER_WRITE
    world = World(replace(CRM, mcp=("browser",)), Catalog("browser", ("browser_click",)), "browser__browser_click")
    action = await world.propose()
    change(world.catalog)
    if change is became_read:
        world.catalog.read = ("browser_click",)
    meta = await world.decide(action)
    assert world.client.calls == [] and meta["action"]["status"] == "failed"
    assert world.pending.failed_ids == [uuid.UUID(action)]


def test_own_cards_are_exact_pairs():
    own = {("plan", "write_todos"), ("memory", "propose_memory"), ("memory", "remember_user")}
    assert own | {("browser", name) for name in BROWSER_WRITE} == OWN_CARDS
