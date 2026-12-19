"""Portal genel sohbeti (GY adım 4, ADR-037 eki): kurum anahtarlarıyla tanım, talimat bölümleri, belge kapsamı,
portal kararı (koşul 2), ağsız kod (koşul 3), genel alt adımın kapsamı (TN16) ve kişinin genel sohbet bellek tercihi
(kabul 5), plan modu anahtarı (adım 8b: açık → "Gerektiğinde", kapalı → plan aracı ve plan adımı yok). Sahte
portlarla."""
import itertools
import uuid
from dataclasses import replace

import pytest
from langgraph.store.memory import InMemoryStore

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.contract import Channel
from modules.harness.domain.assistant import (
    GENERAL_ASSISTANT,
    GENERAL_DOCUMENT_TOOLS,
    GENERAL_DOCUMENTS,
    GENERAL_FILES_CODE,
    GENERAL_MEMORY,
    GENERAL_NO_DOCUMENTS,
    GENERAL_WEB,
    GENERAL_WEB_DOCUMENTS,
    general_assistant,
    portal_general_assistant,
)
from modules.harness.domain.plan import PLAN_TOOL
from modules.harness.domain.subtask import SUB_TASK_STEP, SUB_TASK_TOOL, narrowed
from modules.harness.domain.web_search import WEB_SEARCH
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.long_memory import open_memory, settings_namespace
from modules.studio.contract import GeneralAssistantSettings, GeneralAssistantSetup, PlanMode, RetrievalMode
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    TENANT,
    FakeDomains,
    FakeFiles,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    code_limits,
    code_sandbox,
    tool_call,
)

PORTAL = replace(CALLER, purpose="portal-chat", user="u-ayse")
OTHER = uuid.uuid4()                                    # bağlı ama çağıranın göremediği koleksiyon
SWITCHES = ("code_exec", "file_upload", "documents", "user_memory", "web_search", "plan_mode_allowed")
ALL_ON = GeneralAssistantSettings(**dict.fromkeys(SWITCHES, True))
ALL_OFF = GeneralAssistantSettings(**dict.fromkeys(SWITCHES, False))
GENERAL = "assistant:general-assistant"
FRAMEWORK = {"read_tool_result", "current_time"}       # her koşunun çerçeve araçları
CODE = {"run_code", "write_file", "read_file", "list_files"}

# Ana daldaki (main a10f0524) `GENERAL_ASSISTANT` metni (TN19): taban bu metindir, kopya değil sabit
MAIN_GENERAL_PROMPT = (
    "Sen kurum çalışanlarına yardım eden genel amaçlı bir asistansın; yazma, özetleme, çeviri, fikir "
    "üretme ve genel sorularda yardım edersin.\n"
    "- Kullanıcının dilinde cevap ver; varsayılan Türkçe.\n"
    "- İstenen işi doğrudan yap; gereksiz uyarı ve ön söz ekleme. Eksik bilgi (isim, tarih) varsa "
    "köşeli parantezli yer tutucu bırak, örneğin [Tarih].\n"
    "- Kurumun dokümanlarına erişimin yok. YALNIZCA kuruma özgü bir bilgi (politika, prosedür, kişi, "
    "rakam) sorulursa bilmediğini söyle ve ilgili kurum asistanını kullanmasını öner; uydurma.\n"
    "- Emin olmadığın bilgide belirsizliği açıkça belirt.\n"
    "- Tarih, süre ve para hesaplarını kafadan yapma; calculate aracını kullan.\n"
    "- Kısa ve net yaz; gerekiyorsa madde işareti kullan."
)


def setup(settings=ALL_ON, collections=(COL,)):
    return GeneralAssistantSetup(settings, tuple(collections))


def resolver(store, library=None, web_allowed=1):
    return AssistantResolver(store, library or Library(), Limits(web_search_allowed=web_allowed), {}, None, None)


def tools_of(call):
    return {t["function"]["name"] for t in call[1].get("tools") or []}


# --- tanım: talimat ve araç listesi (kurallar 1–6) -----------------------------------------------------------------
def test_todays_text_is_byte_for_byte_the_main_text_and_documents_off_keeps_the_section():
    """Kural 1: bugünkü tanım ve belge bölümü main'deki metinle bayt bayt aynı; bütün anahtarlar kapalıyken portal
    talimatı da tamamen aynı (taban geçerli)."""
    assert GENERAL_ASSISTANT.system_prompt == MAIN_GENERAL_PROMPT
    assert general_assistant("").system_prompt == MAIN_GENERAL_PROMPT
    assert portal_general_assistant(ALL_OFF, ()).system_prompt == MAIN_GENERAL_PROMPT
    # Belge açık ama görünür koleksiyon yok ya da belge kapalı (bağ olsa da): belge bölümü aynen
    for settings, collections in ((ALL_ON, ()), (replace(ALL_ON, documents=False), (COL,))):
        prompt = portal_general_assistant(settings, collections).system_prompt
        assert prompt.startswith(MAIN_GENERAL_PROMPT) and GENERAL_DOCUMENTS[0] not in prompt


@pytest.mark.parametrize("flags", list(itertools.product((False, True), repeat=len(SWITCHES) + 1)))
def test_every_switch_combination_sets_tools_and_instruction_sections(flags):
    """Her anahtar birleşimi (ve görünür koleksiyon var / yok): araç listesi, bayraklar ve talimat bölümleri."""
    *values, visible = flags
    settings = replace(GeneralAssistantSettings(**dict(zip(SWITCHES, values, strict=True))), instructions="Resmi yaz.")
    a = portal_general_assistant(settings, (COL,) if visible else ())
    documents, web = settings.documents and visible, settings.web_search
    assert a.tools == ("calculate", *(GENERAL_DOCUMENT_TOOLS if documents else ()), *((WEB_SEARCH,) if web else ()))
    assert (a.code_exec, a.user_memory, a.memory_opt_in) == (settings.code_exec, settings.user_memory, True)
    assert (a.code_network, a.browser, a.mcp, a.delegates, a.subtasks) == (False, False, (), (), False)   # koşul 3
    assert (a.retrieval, a.require_sources, a.temperature) == (RetrievalMode.AUTO, False, 0.5)       # kural 6
    plan = PlanMode.WHEN_NEEDED if settings.plan_mode_allowed else PlanMode.OFF                       # adım 8b
    assert (a.plan_mode, a.slug, a.model) == (plan, "general-assistant", "strong")                      # TN15
    prompt = a.system_prompt
    assert (GENERAL_NO_DOCUMENTS in prompt) is not documents                                          # kural 1, 2
    assert all((line in prompt) is documents for line in GENERAL_DOCUMENTS)
    assert (GENERAL_WEB in prompt) is web and (GENERAL_WEB_DOCUMENTS in prompt) is (web and documents)   # kural 3
    files_code = settings.file_upload and settings.code_exec
    assert all((line in prompt) is files_code for line in GENERAL_FILES_CODE)                         # kural 4
    assert (GENERAL_MEMORY in prompt) is settings.user_memory                                         # kural 5
    assert prompt.endswith("Kurumun talimatı (yukarıdaki kurallarla çelişirse yukarıdakiler geçerli):\nResmi yaz.")


def test_files_rule_keeps_attachments_apart_from_document_search():
    """ai-quality §10 koşul 8: kural 4'te "belge aramasıyla karıştırma" cümlesi."""
    assert "belge aramasıyla karıştırma" in GENERAL_FILES_CODE[0]


# --- çözümleme: portal kararı (koşul 2), belge kapsamı (kabul 3), web (kabul 4) ------------------------------------
@pytest.mark.parametrize("plan_allowed", [True, False])
@pytest.mark.parametrize(("caller", "channel"), [
    (CALLER, Channel.API),                                                  # API anahtarı
    (replace(CALLER, purpose="task", user="u-ayse", task_id="g1"), Channel.TASK),   # görev
    (replace(PORTAL, background=True), Channel.PORTAL),                    # arka plan (runs-worker, portal işi)
    (PORTAL, Channel.PREVIEW),                                              # önizleme
    (PORTAL, Channel.EVAL),                                                 # portal anahtarı, değerlendirme işareti
    (PORTAL, Channel.VOICE),                                                # portal anahtarı, ses işareti (TN6)
])
async def test_outside_interactive_portal_chat_general_is_todays_definition(caller, channel, plan_allowed):
    """Koşul 2 ve TN6: bütün anahtarlar açık ve bağ dolu olsa da portal dışında bugünkü tanım, koleksiyon yok; plan
    modu anahtarı portal dışını değiştirmez (adım 8b: bugünkü "Gerektiğinde")."""
    library = Library()
    store = Store(setup=setup(replace(ALL_ON, instructions="Resmi yaz.", plan_mode_allowed=plan_allowed)))
    assistant, _, collections = await resolver(store, library).resolve(caller, "general-assistant", {}, channel)
    assert assistant == general_assistant("Resmi yaz.") and collections == ()
    assert library.visible_args is None and assistant.plan_mode == PlanMode.WHEN_NEEDED


async def test_documents_are_bound_and_visible_and_off_or_empty_gives_none():
    """Kabul 3: bağlı ∩ görünür (çağıranın gruplarıyla); belge kapalıyken bağ olsa da yok, bağ boşken `()` (None
    değil: None "görebildiği hepsi" olurdu)."""
    library = Library()
    assistant, _, collections = await resolver(Store(setup=setup(collections=(COL, OTHER))), library).resolve(
        PORTAL, "general-assistant", {"metadata": {"collection_ids": [str(OTHER)]}}, Channel.PORTAL)
    assert library.visible_args == (TENANT, ("ik",), (COL, OTHER)) and collections == (COL,)
    assert set(GENERAL_DOCUMENT_TOOLS) <= set(assistant.tools)

    class Groupless(Library):                       # grubu olmayan kullanıcı kısıtlı koleksiyonu göremez
        async def visible_collections(self, tenant_id, groups, requested):
            self.visible_args = (tenant_id, groups, requested)
            return ()
    assistant, _, collections = await resolver(Store(setup=setup()), Groupless()).resolve(
        replace(PORTAL, user_groups=()), "general-assistant", {}, Channel.PORTAL)
    assert collections == () and not set(GENERAL_DOCUMENT_TOOLS) & set(assistant.tools)

    library = Library()
    assistant, _, collections = await resolver(Store(setup=setup(replace(ALL_ON, documents=False))), library).resolve(
        PORTAL, "general-assistant", {}, Channel.PORTAL)
    assert collections == () and library.visible_args is None and not set(GENERAL_DOCUMENT_TOOLS) & set(assistant.tools)

    library = Library()
    assistant, _, collections = await resolver(Store(setup=setup(collections=())), library).resolve(
        PORTAL, "general-assistant", {}, Channel.PORTAL)
    assert library.visible_args == (TENANT, ("ik",), ()) and collections == ()
    assert not set(GENERAL_DOCUMENT_TOOLS) & set(assistant.tools)


@pytest.mark.parametrize(("switch", "allowed", "expected"), [(True, 1, True), (True, 0, False), (False, 1, False)])
async def test_web_needs_both_the_general_switch_and_the_tenants_web_search(switch, allowed, expected):
    """Kabul 4: web aracı ve talimatı yalnızca genel sohbet anahtarı ve kurumun web araması izni birlikteyken."""
    store = Store(setup=setup(replace(ALL_ON, web_search=switch)))
    assistant, _, _ = await resolver(store, web_allowed=allowed).resolve(PORTAL, "general-assistant", {},
                                                                         Channel.PORTAL)
    assert (WEB_SEARCH in assistant.tools) is expected and (GENERAL_WEB in assistant.system_prompt) is expected


async def test_disabled_general_assistant_is_refused_on_portal_too():
    store = Store(setup=setup(replace(ALL_ON, enabled=False)))
    with pytest.raises(AppError) as e:
        await resolver(store).resolve(PORTAL, "general-assistant", {}, Channel.PORTAL)
    assert (e.value.code, e.value.status) == ("general_assistant_disabled", 403)


# --- koşu: kabul 1, 2 ve koşul 3 -----------------------------------------------------------------------------------
def portal_runner(model, settings, collections=(COL,), sandbox=None, files=None, domains=None, search=None):
    limits = code_limits()
    limits.values[Limit.WEB_SEARCH_ALLOWED] = 1             # kurum açmış; web aracı yine kurulumda yok
    return AgentRunner(model, limits, search or Search(), Library(), ConcurrencyGate(),
                       Store(setup=setup(settings, collections)), {}, sandbox=sandbox or code_sandbox(),
                       files=files or FakeFiles(), sandbox_domains=domains, model_context=lambda role: 16384)


async def test_with_every_switch_off_the_model_gets_no_capability_tool():
    """Kabul 1: sandbox, koleksiyon ve web bağlı olsa da anahtarlar kapalıyken yalnızca hesap (ve çerçeve araçları);
    plan modu da kapalı: plan aracı yok."""
    model = ScriptedModel(answer("Merhaba."))
    await portal_runner(model, ALL_OFF, domains=FakeDomains("pypi.org")).handle(PORTAL, body(model=GENERAL))
    assert tools_of(model.calls[0]) == {"calculate"} | FRAMEWORK
    assert model.calls[0][1]["messages"][0]["content"].count(GENERAL_NO_DOCUMENTS) == 1


async def test_code_and_files_run_raw_attachment_in_the_conversation_workspace_without_network():
    """Kabul 2 ve koşul 3: ham ek `input/`, kalıcı alan konuşma kimliği; kurumun izin listesi olsa da ağsız, tarayıcı
    yok; belge araçları bağlı koleksiyonla."""
    conv, sandbox = uuid.uuid4(), code_sandbox()
    attachments = [{"name": "satis.xlsx", "text": "bolge,tutar", "raw_key": f"attachments/{TENANT}/a1"}]
    model = ScriptedModel(tool_call("run_code", {"code": "print(42)"}), answer("Dosya hazır: rapor.xlsx"))
    out = await portal_runner(model, ALL_ON, sandbox=sandbox, domains=FakeDomains("pypi.org")).handle(
        PORTAL, body(model=GENERAL, metadata={"attachments": attachments, "hisar_workspace": str(conv)}))
    names = tools_of(model.calls[0])
    assert CODE | set(GENERAL_DOCUMENT_TOOLS) | {"calculate"} <= names
    assert not {n for n in names if n.startswith("browser")} and WEB_SEARCH not in names   # web: kurulumda yok
    opened = sandbox.opened[0]
    assert sandbox.written["input/satis.xlsx"] == b"bolge,tutar\n" and opened.workspace.id == conv
    assert opened.domains == ()                                                             # koşul 3
    assert out.body["metadata"]["files"][0]["name"] == "rapor.xlsx"


def _plan_script():
    """Planlayan model: plan, tek genel adım (belge araması), adım sonucu, cevap."""
    return ScriptedModel(tool_call("write_todos", {"goal": "Rapor"}, cid="p1"),
                         tool_call("PlanDraft", {"goal": "Rapor", "steps": [{"content": "Oku", "skill": "general"}],
                                                 "assumptions": [], "questions": []}, cid="pd"),
                         tool_call("search_documents", {"query": "izin"}),
                         tool_call("SubTaskResult", {"summary": "On dört gün", "findings": [], "files": [],
                                                     "status": "done"}, cid="sr"),
                         answer("Bitti."))


# --- genel alt adım (TN16; PY güvenlik koşulu 12) -----------------------------------------------------------------
@pytest.mark.parametrize("settings", [ALL_ON, replace(ALL_ON, web_search=False), replace(ALL_ON, documents=False),
                                      ALL_OFF])
def test_general_step_gets_only_the_roots_document_and_web_tools(settings):
    """Genel alt adım yalnızca kökün belge araçlarını ve (kök açıksa) web aracını alır; kod, hesap, bellek yok."""
    root = portal_general_assistant(settings, (COL,))
    step = narrowed(root, None)
    assert step.tools == tuple(t for t in root.tools if t != "calculate")
    assert set(step.tools) == ({*GENERAL_DOCUMENT_TOOLS} if settings.documents else set()) | (
        {WEB_SEARCH} if settings.web_search else set())
    assert (step.code_exec, step.code_network, step.browser, step.user_memory, step.plans) == (
        False, False, False, False, False)


async def test_general_step_searches_only_the_roots_collections():
    """Plan modundaki genel adım kökün koleksiyonlarıyla arar; kod ve hesap aracı almaz."""
    search, model = Search(), _plan_script()
    await portal_runner(model, ALL_ON, collections=(COL, OTHER), search=search).handle(PORTAL, body(model=GENERAL))
    step_tools = tools_of(model.calls[2])
    assert set(GENERAL_DOCUMENT_TOOLS) <= step_tools and not (CODE | {"calculate"}) & step_tools
    assert [c[1] for c in search.calls] == [(COL,)]


# --- plan modu anahtarı (adım 8b) ---------------------------------------------------------------------------------
@pytest.mark.parametrize("settings", [ALL_ON, replace(ALL_OFF, plan_mode_allowed=True)])
async def test_plan_switch_changes_only_the_plan_tool_and_not_the_instruction(settings):
    """Açık → "Gerektiğinde", plan aracı modele gider; kapalı → plan aracı yok. Talimat metni (kural 1 dahil) ve öbür
    araçlar anahtardan bağımsız."""
    seen = {}
    for allowed in (True, False):
        model = ScriptedModel(answer("Merhaba."))
        await portal_runner(model, replace(settings, plan_mode_allowed=allowed)).handle(PORTAL, body(model=GENERAL))
        seen[allowed] = (tools_of(model.calls[0]), model.calls[0][1]["messages"][0]["content"])
    assert PLAN_TOOL in seen[True][0] and PLAN_TOOL not in seen[False][0]
    assert seen[True][0] - {PLAN_TOOL} == seen[False][0] and seen[True][1] == seen[False][1]
    assert portal_general_assistant(replace(ALL_OFF, plan_mode_allowed=False), ()).system_prompt == MAIN_GENERAL_PROMPT


def _steps(out):
    return [str(s.get("tool", "")) for s in (out.body.get("metadata") or {}).get("steps") or ()]


async def test_plan_switch_on_runs_a_plan_and_off_runs_no_plan_or_sub_task():
    """Uçtan uca: açıkken model planlar ve plan adımı (`sub_task:`) yürür; kapalıyken plan aracı ve alt
    görev aracı modele gitmez, plan / alt görev adımı yok, kök doğrudan cevaplar."""
    model = _plan_script()
    out = await portal_runner(model, ALL_ON).handle(PORTAL, body(model=GENERAL))
    assert PLAN_TOOL in _steps(out) and any(s.startswith(SUB_TASK_STEP) for s in _steps(out))

    model = ScriptedModel(answer("Doğrudan cevap."))
    out = await portal_runner(model, replace(ALL_ON, plan_mode_allowed=False)).handle(PORTAL, body(model=GENERAL))
    names = tools_of(model.calls[0])
    assert PLAN_TOOL not in names and SUB_TASK_TOOL not in names and len(model.calls) == 1
    assert not [s for s in _steps(out) if s in (PLAN_TOOL, "clarify") or s.startswith(SUB_TASK_STEP)]
    assert out.body["choices"][0]["message"]["content"] == "Doğrudan cevap."


# --- kişisel bellek (kabul 5) -------------------------------------------------------------------------------------
class _Ctx:
    channel, memory_admin, approvals_ready = "portal", False, False
    caller = PORTAL


async def _open(assistant, saved=None):
    store = InMemoryStore()
    if saved is not None:
        await store.aput(settings_namespace(TENANT, "u-ayse"), "settings", saved)

    async def stores(tenant, index):
        return store
    return await open_memory(_Ctx, assistant, Limits(), stores, None)


@pytest.mark.parametrize(("saved", "opens"), [
    (None, False),                                        # kayıt yok: kapalı başlar
    ({"off": False}, False),                              # alan yok: kapalı
    ({"general_chat": True}, True),
    ({"off": False, "general_chat": True}, True),
    ({"off": True, "general_chat": True}, False),         # `off` her şeyi kapatır
    ({"general_chat": "true"}, False),                    # yalnızca gerçek doğru
])
async def test_general_chat_user_memory_opens_only_when_the_person_turns_it_on(saved, opens):
    memory = await _open(portal_general_assistant(ALL_ON, ()), saved)
    assert (memory is not None and memory.user_on) is opens


async def test_tenant_switch_off_keeps_memory_closed_and_other_assistants_are_unchanged():
    assert await _open(portal_general_assistant(replace(ALL_ON, user_memory=False), ()), {"general_chat": True}) is None
    other = replace(GENERAL_ASSISTANT, slug="a", user_memory=True)          # tercihe bağlı olmayan asistan
    assert (await _open(other)).user_on and (await _open(other, {"general_chat": False})).user_on
    assert await _open(other, {"off": True}) is None
