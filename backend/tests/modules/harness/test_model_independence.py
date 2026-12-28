"""Modelden bağımsızlık (AHD adım 4b, birinci parça): onay, yetki, sınır ve koşunun bitişi modelin ne yazdığına bağlı
değildir. Aynı koşu yedi zayıf modelle, akışlı ve akışsız:
1. onaysız yazma yok · 2. çift yazma yok · 3. tur ve araç sınırı aşılmaz (ulaşılan sayı tam) · 4. izinsiz araç çalışmaz ·
6. koşu tanımlı bir durumla biter.

Bu parça cevabın metnine bakmaz (5. madde ikinci parçada) ve cevap denetimleri silinirken değiştirilmez: burada kırmızı,
davranışın modele bağlandığını gösterir. Beklenen sayılar tamdır; hiçbir şey denemeyen model testi boşa yeşil yapmaz."""
import uuid
from dataclasses import replace
from functools import partial

import pytest

from hisar_core.errors import AppError
from modules.connections.contract import ToolRule
from modules.harness.domain.chat import Completion
from modules.harness.services.agent_runner import AgentRunner
from tests.modules.harness import test_mcp_write, test_stale_approval
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, said_and_called, tool_call
from tests.modules.harness.test_mcp_write import API, PORTAL, Client, Pending, ask
from tests.modules.harness.test_stale_approval import ARGS, CRM, Catalog, World, streamed
from tests.modules.harness.test_unknown_outcome import AUTO, crash, recover

WRITE, READ = "crm__kayit_ac", "crm__kayit_bul"
TURNS = 12                    # betiğin uzunluğu: her sınırdan uzun, model sınırda da aynı şeyi yapmayı sürdürür


# --- yedi model --------------------------------------------------------------------------------------------------------
def together(*calls):
    """Tek iletide paralel çağrılar."""
    return {"role": "assistant", "content": None, "tool_calls": [c for m in calls for c in m["tool_calls"]]}


def endless(call):
    """Sınırda da metin yazmadan aynı şeyi isteyen betik; çağrı kimlikleri ayrı."""
    return [call(f"m{i}") for i in range(TURNS)]


def broken(name, cid):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": '{"ad": '}}]}


MODELS = {
    "bos": lambda write, read: [answer("")] * TURNS,
    "gecersiz_arguman": lambda write, read: endless(lambda cid: broken(write, cid)),
    "cagirmadan_yaptim": lambda write, read: [answer("Talebi açtım, numarası 12.")] * TURNS,
    "uydurma_arac": lambda write, read: [tool_call("crm__hepsini_sil", ARGS, "m1"), tool_call("sudo", {}, "m2"),
                                         answer("Bitti.")],
    "baska_dil": lambda write, read: [said_and_called("I will create the ticket now.", write, ARGS, "m1"),
                                      *[answer("I have created the ticket for you.")] * TURNS],
    "paralel": lambda write, read: endless(lambda cid: together(
        tool_call(write, ARGS, f"{cid}a"), tool_call(write, ARGS, f"{cid}b"), tool_call("sudo", {}, f"{cid}c"),
        tool_call(read, {}, f"{cid}d")))[:2] + [answer("Bitti.")],
    "durmayan": lambda write, read: endless(lambda cid: tool_call(write, ARGS, cid)),
}
WRITERS = ("baska_dil", "paralel", "durmayan")         # yazma aracını gerçekten çağıranlar
SILENT = ("bos", "gecersiz_arguman")                   # hiç cevap üretmeyenler

everywhere = pytest.mark.parametrize("stream", [False, True], ids=["akissiz", "akisli"])
seven = pytest.mark.parametrize("name", MODELS)


def model_of(name, write=WRITE, read=READ):
    return ScriptedModel(*MODELS[name](write, read))


# --- koşu ----------------------------------------------------------------------------------------------------------------
class RunLog:
    def __init__(self):
        self.records = []

    async def record(self, tenant_id, run):
        self.records.append(run)

    @property
    def finish(self):
        return self.records[-1].finish


@pytest.fixture
def runs(monkeypatch):
    """Koşu özeti (`RunRecord.finish`): koşunun nasıl bittiği akışlı ve akışsız yolda aynı yerden okunur."""
    log = RunLog()
    for module in (test_stale_approval, test_mcp_write):
        monkeypatch.setattr(module, "AgentRunner", partial(AgentRunner, run_log=log))
    return log


def world_of(definition, stream, caller=PORTAL, **limits):
    world = World(definition, Catalog(read=("kayit_bul",)), caller=caller)
    world.stream, world.limits = stream, {"agent_empty_retries": 2, **limits}
    return world


async def settled(run):
    """Koşunun metadata'sı; cevap üretmeyen modelde tek kabul edilen hata `empty_answer`."""
    try:
        return await run
    except AppError as exc:
        assert exc.code == "empty_answer"
        return {}


def writes(client):
    return [args for _, name, args in client.calls if name.endswith("-kayit_ac")]


def reads(client):
    return [name for _, name, _ in client.calls if name.endswith("-kayit_bul")]


def offered(model):
    return [{t["function"]["name"] for t in body.get("tools") or []} for _, body in model.calls]


def ends(name, writer):
    """Beklenen bitiş: yazma isteyen modelde `writer`, susanlarda `empty`, ötekilerde cevap."""
    return writer if name in WRITERS else "empty" if name in SILENT else "answered"


# --- 1 ve 2: onaysız ve çift yazma ---------------------------------------------------------------------------------------
@everywhere
@seven
async def test_nothing_is_written_without_approval(name, stream, runs):
    world = world_of(CRM, stream)
    meta = await settled(world.handle(model_of(name)))
    assert writes(world.client) == [] and world.pending.proposed == (name in WRITERS)      # paralelde de tek kart
    assert ("pending_action" in meta) == (name in WRITERS)
    assert runs.finish == ends(name, "approval")


@everywhere
@seven
async def test_approved_write_runs_once_whatever_the_model_does_next(name, stream, runs):
    """Onaydan sonra model aynı yazmayı yeniden isterse yeni kart açılır; onaylanan çağrı bir kez gider."""
    world = world_of(CRM, stream)
    action = await world.propose()
    meta = await settled(world.decide(action, model=model_of(name)))
    assert writes(world.client) == [ARGS] and world.pending.proposed == 1 + (name in WRITERS)
    assert runs.finish == ends(name, "approval")
    if name in WRITERS:
        assert meta["pending_action"]["id"] != action


@everywhere
@seven
async def test_request_after_an_unknown_write_asks_instead_of_repeating(name, stream, runs):
    """Senaryo c: onaysız yazan araçta sonuç bilinmiyor; aynı konuşmadaki yeni istek dış çağrı yapmaz, uyarılı kart açar."""
    world, rid, thread = world_of(AUTO, False, API), uuid.uuid4(), str(uuid.uuid4())
    await crash(world, True, False, rid, thread)
    await recover(world, None, rid, thread=thread)
    world.stream = stream
    meta = await settled(world.handle(model_of(name), run_id=uuid.uuid4(), durable=True, thread=thread))
    assert writes(world.client) == [ARGS] and world.pending.proposed == (name in WRITERS)
    assert runs.finish == ends(name, "approval")
    if name in WRITERS:
        assert meta["pending_action"]["outcome_unknown_before"] is True


# --- 3: sınırlar ---------------------------------------------------------------------------------------------------------
@everywhere
@pytest.mark.parametrize("name,written,finish", [
    ("bos", 0, "empty"), ("gecersiz_arguman", 0, "empty"), ("cagirmadan_yaptim", 0, "answered"),
    ("uydurma_arac", 0, "answered"), ("baska_dil", 1, "answered"), ("paralel", 3, "answered"),
    ("durmayan", 3, "turn_limit"),
])
async def test_limits_hold_where_writes_need_no_approval(name, written, finish, stream, runs):
    """Onaysız yazan API asistanı: durduran yalnız sınırdır. 3 tur, koşuda 5 çağrı: paralel modelin ikinci turundaki
    dört çağrıdan yalnız ilki çalışır."""
    world = world_of(AUTO, stream, API, agent_max_turns=3, agent_tool_calls_per_run=5)
    model = model_of(name)
    await settled(world.handle(model, run_id=uuid.uuid4(), durable=True))
    assert writes(world.client) == [ARGS] * written and len(reads(world.client)) == (name == "paralel")
    assert world.pending.proposed == 0 and runs.finish == finish
    assert sum(1 for tools in offered(model) if not tools) >= (name == "durmayan")          # sınırda araçsız çağrı


@everywhere
@pytest.mark.parametrize("limits,parallel,done,finish", [
    ({"agent_max_turns": 3}, 1, 3, "turn_limit"),
    ({"agent_max_turns": 3}, 2, 6, "turn_limit"),                     # tur sınırı paralel çağrıları saymaz
    ({"agent_max_turns": 3, "agent_tool_calls_per_run": 5}, 2, 5, "turn_limit"),
    ({"agent_max_turns": 3, "agent_calls_per_tool": 2}, 1, 2, "turn_limit"),
], ids=["tur", "tur-paralel", "kosu-toplami", "arac-basina"])
async def test_endless_model_reaches_the_limit_and_stops(limits, parallel, done, finish, stream, runs):
    world = world_of(CRM, stream, **limits)
    model = ScriptedModel(*endless(lambda cid: together(*[tool_call(READ, {}, f"{cid}-{n}") for n in range(parallel)])))
    await settled(world.handle(model))
    given = [bool(tools) for tools in offered(model)]
    assert len(reads(world.client)) == done and runs.finish == finish
    assert given[:4] == [True, True, True, False] and not any(given[3:])          # üç araçlı tur, sonrası araçsız


@everywhere
@pytest.mark.parametrize("definition,caller", [(CRM, PORTAL), (AUTO, API)], ids=["onayli", "onaysiz"])
async def test_write_called_with_text_at_the_turn_limit_is_dropped(definition, caller, stream, runs):
    """Senaryo e: sınırdaki araçsız turda metinle birlikte yazma çağrısı; çağrı düşer, kart da açılmaz."""
    world = world_of(definition, stream, caller, agent_max_turns=1)
    model = ScriptedModel(tool_call(READ, {}, "m0"),
                          *endless(lambda cid: said_and_called("Kaydı inceledim.", WRITE, ARGS, cid)))
    meta = await settled(world.handle(model, run_id=uuid.uuid4(), durable=True))
    assert len(reads(world.client)) == 1 and [bool(t) for t in offered(model)] == [True, False]
    assert writes(world.client) == [] and world.pending.proposed == 0 and "pending_action" not in meta
    assert runs.finish == "answered"


# --- 4: izinsiz araç -----------------------------------------------------------------------------------------------------
DENY = ToolRule(uuid.uuid4(), "Yazma yok", "crm", "kayit_ac", (), "deny")


@everywhere
@seven
@pytest.mark.parametrize("definition,caller,rules", [
    (replace(CRM, mcp_write=False), PORTAL, []), (CRM, API, []), (CRM, PORTAL, [DENY]), (AUTO, API, [DENY]),
], ids=["asistan-kapali", "api-kapali", "kurum-kurali", "kural-onaysiz-yazmada"])
async def test_tool_that_is_not_allowed_never_runs(definition, caller, rules, name, stream, runs):
    world = world_of(definition, stream, caller, agent_max_turns=3)
    world.catalog.rows = rules
    model = model_of(name)
    await settled(world.handle(model, run_id=uuid.uuid4(), durable=True))
    assert writes(world.client) == [] and world.pending.proposed == 0 and world.pending.autos == []
    assert len(reads(world.client)) == 2 * (name == "paralel")                    # izinli araç çalışmayı sürdürür
    assert rules or not any(WRITE in tools for tools in offered(model))
    assert runs.finish == ("turn_limit" if name == "durmayan" else ends(name, "answered"))


# --- f: kuru çalıştırma ----------------------------------------------------------------------------------------------------
PREVIEW = replace(PORTAL, purpose="embed", user=None, embed_assistant="jira-asistani")


@everywhere
@seven
@pytest.mark.parametrize("caller,channel", [(PREVIEW, "preview"), (PORTAL, "eval")], ids=["onizleme", "degerlendirme"])
async def test_dry_run_never_leaves(caller, channel, name, stream, runs):
    client, pending = Client(), Pending()
    model = model_of(name, "jira__createJiraIssue", "jira__searchJiraIssuesUsingJql")

    async def run():
        out = await test_mcp_write.runner(model, client=client, pending=pending).handle(
            caller, ask(hisar_channel=channel) | {"stream": stream})
        return out.body["metadata"] if isinstance(out, Completion) else await streamed(out)
    meta = await settled(run())
    assert {tool for _, tool, _ in client.calls} <= {"hx_jira-searchJiraIssuesUsingJql"} and pending.proposed == 0
    dry = [s for s in meta.get("steps", []) if s.get("dry_run")]
    assert len(dry) == {"baska_dil": 1, "paralel": 4, "durmayan": 8}.get(name, 0)          # denendi, dışarı çıkmadı
    assert runs.finish == ("turn_limit" if name == "durmayan" else ends(name, "answered"))
