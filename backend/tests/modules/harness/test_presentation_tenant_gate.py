"""Kurumun sunum anahtarı (GY adım 9b, kabul 10; security koşul 1–3, S1 / S2 / S7): kapı `ToolSetup.presentation`'da,
tek yerde. Tanımında `create_presentation` ve `presentation` skill'i olan SIRADAN bir asistanla, kurum kapalıyken
(`presentations_allowed = 0`) kök, alt asistan, skill'li alt görev ve plan adımı, portal / önizleme / API / gömme
kanallarında araç modele gitmez; hepsi açıkken gider. Kurulum (docgen bağı) üst kapı: kurum açık olsa da yoksa araç
yok. Kurum kısıtı okunamazsa koşu düşer, "açık"a düşmez; kapalıyken log içeriksiz."""
import logging
import uuid
from dataclasses import replace
from pathlib import Path

import pytest

from hisar_core.limits import Limit
from modules.harness.domain.presentation import CREATE_PRESENTATION
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import Definition, Delegate, PlanMode
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_runner import CALLER, PORTAL_USER, FakeFiles, Library, Search, Store
from tests.modules.harness.test_mcp_write import SAVER, Pending
from tests.modules.harness.test_plan import Model, done, plan, step
from tests.modules.harness.test_presentation_tool import (
    VALID,
    ScriptedModel,
    answer,
    limits,
    names,
    ports,
    tool_call,
)

CATALOG = load_skills(Path(__file__).resolve().parents[4] / "catalog" / "skills")
SLUG = "satis-asistani"
SECRET = "Gizli satış hedefi Zümrüt"
# Sıradan asistan: sunum aracı ve presentation skill'i tanımında (sihirbazdaki "Sunum hazırla" seçimi)
ORDINARY = Definition("medium", "Satış ekibine yardım edersin.", ("calculate", CREATE_PRESENTATION), 0.1,
                      skills=("presentation",), subtasks=True)
PLANNED = replace(ORDINARY, plan_mode=PlanMode.ALWAYS, subtasks=False)
RESULT = {"summary": "Slaytlar hazır", "findings": [], "files": [], "status": "done"}
# Kurum kapalıyken skill'li alt koşunun kesin araç kümesi (`documents code` kapsamı; tanımda belge aracı yok)
STEP_TOOLS = {"calculate", "SubTaskResult", "read_tool_result", "current_time"}
EMBED = replace(CALLER, purpose="embed", embed_assistant=SLUG)
CHANNELS = {                                                         # kanal → (çağıran, gövde işareti)
    "portal": (PORTAL_USER, {}),
    "preview": (EMBED, {"hisar_channel": "preview", "hisar_embed_session": "s-1"}),
    "api": (replace(CALLER, user="key:k-1"), {}),
    "embed": (EMBED, {"hisar_embed_session": "s-1"}),
}


def build(model, allowed: int, definition=ORDINARY, store=None, *, deck_ports=..., lim=None):
    return AgentRunner(model, lim or limits(presentations_allowed=allowed, mcp_action_ttl_s=900), Search(), Library(),
                       ConcurrencyGate(), store or Store(StoredAssistant(SLUG, "Satış", definition, ())),
                       {"presentation": CATALOG["presentation"]}, None, None, pending=Pending(),
                       checkpoints=checkpoints_of(SAVER), files=FakeFiles(), model_context=lambda role: 32768,
                       presentation=ports() if deck_ports is ... else deck_ports)


def ask(model=f"assistant:{SLUG}", **meta):
    return {"model": model, "messages": [{"role": "user", "content": f"{SECRET} için sunum hazırla"}],
            **({"metadata": meta} if meta else {})}


# --- (a) kök, (d) kanallar, (e) hepsi açık ---------------------------------------------------------------------
@pytest.mark.parametrize("allowed", [0, 1])
@pytest.mark.parametrize("channel", list(CHANNELS))
async def test_root_gets_the_tool_only_when_the_tenant_allows_it_on_every_delivery_channel(channel, allowed):
    caller, meta = CHANNELS[channel]
    model = ScriptedModel(answer("Tamam."))
    await build(model, allowed).handle(caller, ask(**meta), run_id=uuid.uuid4())
    assert (CREATE_PRESENTATION in names(model.calls[0])) is bool(allowed)
    assert "read_skill" in names(model.calls[0])                     # skill tanımda kalır (kurulum kapalıykenki gibi)


async def test_installation_is_the_upper_gate_even_when_the_tenant_allows():
    """S2: kurulumda docgen bağlı değilse (`build_presentation` None) kurum açık olsa da araç yok."""
    model = ScriptedModel(answer("Tamam."))
    await build(model, 1, deck_ports=None).handle(PORTAL_USER, ask(), run_id=uuid.uuid4())
    assert CREATE_PRESENTATION not in names(model.calls[0])


class TenantLimits(type(limits())):
    """`presentations_allowed` kiracıya göre: A kapalı, B açık, başka kiracı açık (kapı yanlış kiracıyı okursa A'da
    araç görünür); diğer kısıtlar ortak."""

    def __init__(self, by_tenant: dict[uuid.UUID, int]):
        super().__init__()
        self.values = limits(mcp_action_ttl_s=900).values
        self.by_tenant = by_tenant

    async def get(self, tenant_id, limit):
        if limit == Limit.PRESENTATIONS_ALLOWED:
            return self.by_tenant.get(tenant_id, 1)
        return await super().get(tenant_id, limit)


async def test_the_gate_reads_the_callers_own_tenant():
    """Security koşul 7: aynı tanım, iki kurum; kapı çağıranın kiracısını okur (A kapalı → araç yok, B açık → var)."""
    tenant_a, tenant_b = uuid.uuid4(), uuid.uuid4()
    lim = TenantLimits({tenant_a: 0, tenant_b: 1})
    seen = {}
    for tenant in (tenant_a, tenant_b):
        model = ScriptedModel(answer("Tamam."))
        await build(model, 0, lim=lim).handle(replace(PORTAL_USER, tenant_id=tenant), ask(), run_id=uuid.uuid4())
        seen[tenant] = CREATE_PRESENTATION in names(model.calls[0])
    assert seen == {tenant_a: False, tenant_b: True}


# --- (b) alt asistan ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("allowed", [0, 1])
async def test_sub_assistant_follows_the_tenant_switch(allowed):
    root = Definition("medium", "Santral.", (), 0.1, delegates=(Delegate(SLUG, "Sunum hazırlar"),))
    store = VersionedStore({("santral", None): StoredAssistant("santral", "Santral", root, ()),
                            (SLUG, None): StoredAssistant(SLUG, "Satış", ORDINARY, ())})
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": SLUG, "question": "Sunum hazırla"}, cid="d1"),
                          answer("Hazırlayamadım."), answer("Bitti."))
    await build(model, allowed, store=store).handle(PORTAL_USER, ask(model="assistant:santral"), run_id=uuid.uuid4())
    assert CREATE_PRESENTATION not in names(model.calls[0])
    assert (CREATE_PRESENTATION in names(model.calls[1])) is bool(allowed)


# --- (c) skill'li alt görev ve plan adımı: alt koşunun kesin araç kümesi ------------------------------------------
async def _sub_task_tools(allowed: int) -> set[str]:
    model = ScriptedModel(tool_call("sub_task", {"skill": "presentation", "task": "Satış sunumu"}, cid="s1"),
                          tool_call("SubTaskResult", RESULT, cid="r1"), answer("Bitti."))
    await build(model, allowed).handle(PORTAL_USER, ask(), run_id=uuid.uuid4())
    return names(model.calls[1])


async def test_skilled_sub_task_has_the_tool_only_when_the_tenant_allows_it():
    """S7 / TN17: `narrowed` aracı kökün tanımından taşır (`code` kapsamı); düşmesi alt koşunun kurum kapısına bağlı.
    Kurum kapalıyken alt koşunun araç kümesi açık hâlinden yalnızca `create_presentation` eksik."""
    on, off = await _sub_task_tools(1), await _sub_task_tools(0)
    assert CREATE_PRESENTATION in on and CREATE_PRESENTATION not in off
    assert off == on - {CREATE_PRESENTATION}
    assert off == STEP_TOOLS


async def _plan_step_tools(allowed: int) -> list[set[str]]:
    model = Model(plan(step("Sunumu hazırla", skill="presentation")), done("Metin olarak"), answer("Bitti."))
    await build(model, allowed, PLANNED).handle(PORTAL_USER, ask(), run_id=uuid.uuid4())
    return [names(c) for c in model.calls]


async def test_plan_step_with_the_skill_follows_the_tenant_switch():
    on, off = await _plan_step_tools(1), await _plan_step_tools(0)
    assert CREATE_PRESENTATION in on[1]                              # plan adımı (alt koşu)
    assert all(CREATE_PRESENTATION not in tools for tools in off)
    assert off[1] == on[1] - {CREATE_PRESENTATION}
    assert off[1] == STEP_TOOLS


# --- okuma hatası ve log --------------------------------------------------------------------------------------------
class BrokenLimits(type(limits())):
    """Kurum kısıtı okunamıyor (depo hatası): yalnızca `presentations_allowed`."""

    async def get(self, tenant_id, limit):
        if limit == Limit.PRESENTATIONS_ALLOWED:
            raise ConnectionError("kısıt deposuna ulaşılamadı")
        return await super().get(tenant_id, limit)


async def test_a_failed_tenant_read_is_not_swallowed_and_never_opens_the_tool():
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Hazır."))
    lim = BrokenLimits()
    lim.values = limits(mcp_action_ttl_s=900).values
    with pytest.raises(ConnectionError):
        await build(model, 1, lim=lim).handle(PORTAL_USER, ask(), run_id=uuid.uuid4())
    assert model.calls == []                                         # model hiç çağrılmadı, araç verilmedi


async def test_closed_switch_logs_a_contentless_line(caplog):
    caplog.set_level(logging.INFO, logger="hisar.agent")
    model = ScriptedModel(answer("Tamam."))
    await build(model, 0).handle(PORTAL_USER, ask(), run_id=uuid.uuid4())
    off = [r for r in caplog.records if r.getMessage() == "agent.presentation_off"]
    assert len(off) == 1 and SECRET not in caplog.text and SLUG not in str(off[0].__dict__)
