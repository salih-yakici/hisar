"""Alt görevde sunum aracı (SM adım 10b; TL kararı B, security koşulları kayıt §8, denetmen teslim notları §9):
`code` kapsamı `create_presentation`'ı da kapsar, skill araç vermez (tanımda yoksa yok), yalnız `documents` ya da
skill'siz (GENERAL → `READ_SCOPE`) adımda yok, `browser_write` / `connections_write` ve `READ_SCOPE` değişmez; teslim
kanalı olmayan görev ve değerlendirmede plan adımında yok; portalda plan adımının dosyası kullanıcıyla kaydedilir ve
kökün dosyalarına çıkar. Skill'siz planlı asistanda sunum kökte, plan sonrası üretilir (not 5)."""
from dataclasses import replace
from pathlib import Path

import pytest

from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.presentation import CREATE_PRESENTATION
from modules.harness.domain.subtask import READ_SCOPE, narrowed
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import Definition, PlanMode, Skill
from modules.studio.domain.publish import skill_updates
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import FakeFiles, Library, Search, Store
from tests.modules.harness.test_mcp_write import PORTAL, SAVER, Pending
from tests.modules.harness.test_plan import Model, done, names, plan, step
from tests.modules.harness.test_presentation_tool import VALID, answer, limits, ports, tool_call

CATALOG = load_skills(Path(__file__).resolve().parents[4] / "catalog" / "skills")
SLUG = "sunumcu"
USER = replace(PORTAL, user="u-ayse")


def skill(scope: tuple[str, ...]) -> Skill:
    return Skill("yontem", "yontem", "Genel", "yöntem", "YÖNTEM", kind="task", tool_scope=scope)


def base(**over) -> AssistantDefinition:
    return replace(AssistantDefinition(
        slug="is", name="İş", model="medium", system_prompt="Analist.",
        tools=("search_documents", "calculate", CREATE_PRESENTATION), mcp=("jira",), mcp_write=True, code_exec=True,
        browser=True, plan_mode=PlanMode.WHEN_NEEDED, subtasks=True), **over)


# --- kapsam (narrowed) -------------------------------------------------------------------------------------------
def test_code_scope_gives_the_tool_only_when_the_definition_has_it():
    assert CREATE_PRESENTATION in narrowed(base(), skill(("code",))).tools
    without = narrowed(base(tools=("search_documents", "calculate")), skill(("code",)))
    assert CREATE_PRESENTATION not in without.tools                          # skill araç vermez


def test_documents_only_and_skillless_steps_get_no_tool():
    assert CREATE_PRESENTATION not in narrowed(base(), skill(("documents",))).tools
    general = narrowed(base(), None)                                         # GENERAL plan adımı → READ_SCOPE
    assert READ_SCOPE == ("documents", "browser", "connections") and CREATE_PRESENTATION not in general.tools
    assert general.tools == ("search_documents",) and general.browser and general.mcp == ("jira",)
    assert not general.code_exec and not general.mcp_write


@pytest.mark.parametrize("scope", [(), ("documents",), ("browser",), ("browser_write",), ("connections",),
                                   ("connections_write",), ("documents", "browser", "connections_write")])
def test_other_scopes_are_unchanged_by_the_presentation_tool(scope):
    """Sunum aracının tanımda olması `code` dışı kapsamların sonucunu (araçlar dahil) değiştirmez."""
    with_tool = narrowed(base(), skill(scope))
    without = narrowed(base(tools=("search_documents", "calculate")), skill(scope))
    assert replace(with_tool, tools=()) == replace(without, tools=()) and with_tool.tools == without.tools


@pytest.mark.parametrize("slug", ["pdf-report", "vulnerability-impact-analysis", "presentation"])
def test_catalog_code_scoped_skills_get_the_tool_when_it_is_on(slug):
    """Bedel (TL kabul etti): `code` kapsamlı katalog skill'leri asistanda sunum açıksa aracı alır; presentation
    skill'i `documents code` (tarayıcı ve bağlantı okuması alt görevde düşer)."""
    assert "code" in CATALOG[slug].tool_scope
    assert CREATE_PRESENTATION in narrowed(base(), CATALOG[slug]).tools
    assert CREATE_PRESENTATION not in narrowed(base(tools=("calculate",)), CATALOG[slug]).tools
    if slug == "presentation":
        scoped = narrowed(base(), CATALOG[slug])
        assert set(CATALOG[slug].tool_scope) == {"documents", "code"} and not scoped.browser and scoped.mcp == ()


# --- planlı asistan (gerçek döngü, sahte model) ------------------------------------------------------------------
PLANNED = Definition("medium", "Sunum hazırlarsın.", (CREATE_PRESENTATION,), 0.1, plan_mode=PlanMode.ALWAYS,
                     skills=("presentation",))


def build(model, definition=PLANNED, files=None):
    return AgentRunner(model, limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant(SLUG, "Sunumcu", definition, ())),
                       {"presentation": CATALOG["presentation"]}, None, None, pending=Pending(), checkpoints=checkpoints_of(SAVER),
                       files=files if files is not None else FakeFiles(), model_context=lambda role: 32768,
                       presentation=ports())


def ask(**meta):
    return {"model": f"assistant:{SLUG}", "messages": [{"role": "user", "content": "Satış sunumu hazırla"}],
            **({"metadata": meta} if meta else {})}


async def test_portal_plan_step_saves_the_file_with_the_user_and_root_lists_it():
    files = FakeFiles()
    model = Model(plan(step("Sunumu hazırla", skill="presentation")), tool_call(CREATE_PRESENTATION, VALID, cid="cp"),
                  done("Sunum hazır"), answer("Sunum hazır."))
    out = await build(model, files=files).handle(USER, ask())
    step_call = model.calls[1]
    assert CREATE_PRESENTATION in names(step_call) and "Bu adım: Sunumu hazırla" in str(step_call[1]["messages"])
    assert files.saved[0][:3] == ("u-ayse", SLUG, "Sunum.pptx")
    assert [f["name"] for f in out.body["metadata"]["files"]] == ["Sunum.pptx"]


@pytest.mark.parametrize(("caller", "meta"), [(replace(USER, purpose="task", task_id="t-1"), {}),
                                              (USER, {"hisar_channel": "eval"})])
async def test_task_and_eval_plan_step_has_no_tool(caller, meta):
    model = Model(plan(step("Sunumu hazırla", skill="presentation")), done("Metin olarak"), answer("Bitti."))
    await build(model).handle(caller, ask(**meta))
    assert all(CREATE_PRESENTATION not in names(c) for c in model.calls)


async def test_without_the_skill_the_step_has_no_tool_and_the_root_draws_after_the_plan():
    """Not 5: presentation skill'i bağlı değilken plan adımı GENERAL (READ_SCOPE) — araç yok; kökte araç var, plan
    sonucundan sonra kök çağırırsa dosya kökte üretilir (modelin çağırması garanti değil; ölçüm adım 15)."""
    files = FakeFiles()
    definition = replace(PLANNED, skills=())
    model = Model(plan(step("Sunum içeriğini topla")), done("Slayt içerikleri"),
                  tool_call(CREATE_PRESENTATION, VALID, cid="kp"), answer("Sunum hazır."))
    out = await build(model, definition, files).handle(USER, ask())
    step_call, root_after = model.calls[1], model.calls[3]
    assert CREATE_PRESENTATION not in names(step_call)
    assert CREATE_PRESENTATION in names(root_after) and "[Plan sonucu" in str(root_after[1]["messages"])
    assert [f["name"] for f in out.body["metadata"]["files"]] == ["Sunum.pptx"]


# --- yayınlı sürüm (not 2): içerik özeti ------------------------------------------------------------------------
def test_published_presentation_snapshot_needs_republish_but_code_scoped_skills_do_not():
    """presentation skill'ine `tool-scope` eklendi: içerik özeti değişir, yayınlı sürümü olan asistanda "yeni yayın
    gerekir" uyarısı çıkar (yayın eski anlık görüntüyle, `READ_SCOPE` ile koşar). `code` kapsamı sunumu harness
    eşlemesinde kapsar: kurum ya da katalog skill'inin içeriği değişmez, uyarı çıkmaz, yayınlı sürüm hemen etkilenir."""
    old = replace(CATALOG["presentation"], tool_scope=())
    updates = skill_updates(("presentation",), CATALOG, {"presentation": old.snapshot()})
    assert [u.slug for u in updates] == ["presentation"]
    org = replace(skill(("documents", "code")), source="org")
    assert skill_updates(("yontem",), {"yontem": org}, {"yontem": org.snapshot()}) == []
