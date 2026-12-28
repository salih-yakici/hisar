"""DAK ve KGD (ADR-053 ekleri): kod oturumu değerlendirmede, kayıt kipinde ve önizlemede ağsız, öteki kanallarda aynı
asistan ağlı; kayıtta tarayıcı yok; tarayıcı ve yanlış sınıflanmış araç canlıya gitmez; bellek, webhook kapalı."""
import uuid
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.policy import browser_tools_allowed, code_network_allowed
from modules.harness.domain.run_context import run_context
from modules.harness.ports import CatalogTool, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.long_memory import open_memory
from modules.studio.contract import Definition, Delegate, PlanMode, Skill
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness.test_agent_runner import (
    FakeDomains,
    FakeFiles,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    code_limits,
    code_sandbox,
    tool_call,
)
from tests.modules.harness.test_browser_tools import FORM, WEB_DEF, Mcp, form_ask, tool_names
from tests.modules.harness.test_browser_tools import runner as browser_runner
from tests.modules.harness.test_mcp_write import API, PORTAL, SAVER, WRITE_DEF, Client, Dir, Pending
from tests.modules.harness.test_plan import PLAN_CALL, done, plan, step
from tests.modules.harness.test_runs import service

ALLOWLIST, OPEN = ("pypi.org",), ("*", "!reklam.com")          # kurumun iki internet kipi (IE, ADR-081)
EVAL, RECORD = {"hisar_channel": "eval"}, {"hisar_channel": "eval", "hisar_record": True}
RUN = tool_call("run_code", {"code": "print(1)"}, cid="kod")
CODE = Definition("medium", "Veri asistanı.", (), code_exec=True, code_network=True)
KOD = Skill("kod", "Kod", "Genel", "kodla hesapla", "YÖNTEM", kind="task", tool_scope=("code",))
EMBED = replace(API, purpose="embed", user=None)
TASK = replace(API, purpose="task", user="u-ayse", task_id=str(uuid.uuid4()))

# Oturumu açan yer: asistanlar, sürücü iletiler
KINDS = {
    "kok": ({"veri": CODE}, lambda: (RUN, answer("Tamam."))),
    "alt_asistan": ({"veri": Definition("medium", "Üst.", (), delegates=(Delegate("alt", "hesap"),)), "alt": CODE},
                    lambda: (tool_call("ask_assistant", {"assistant": "alt", "question": "Hesapla"}), RUN,
                             answer("1"), answer("Tamam."))),
    "alt_gorev": ({"veri": replace(CODE, subtasks=True, skills=("kod",))},
                  lambda: (tool_call("sub_task", {"skill": "kod", "task": "Hesapla"}), RUN, done(), answer("Tamam."))),
    "plan_adimi": ({"veri": replace(CODE, plan_mode=PlanMode.WHEN_NEEDED, skills=("kod",))},
                   lambda: (PLAN_CALL, plan(step("Hesapla", skill="kod")), RUN, done(), answer("Tamam."))),
}


async def run_code_in(kind, domains, caller=PORTAL, meta=None):
    """Kod oturumunu bu yoldan açar; (açılan oturumun alanları, modelin gördüğü `run_code` açıklaması)."""
    assistants, script = KINDS[kind]
    sandbox, model = code_sandbox(), ScriptedModel(*script())
    store = Store(*(StoredAssistant(slug, slug, d, ()) for slug, d in assistants.items()))
    limits = code_limits()
    limits.values[Limit.DELEGATES_PER_ASSISTANT] = 3
    agent = AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(), store, {"kod": KOD}, sandbox=sandbox,
                        files=FakeFiles(), sandbox_domains=FakeDomains(*domains), pending=Pending(),
                        checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    await agent.handle(caller, {"model": "assistant:veri", "metadata": meta or {},
                                "messages": [{"role": "user", "content": "Hesapla"}]})
    (opened,) = sandbox.opened
    described = {t["function"]["description"] for _, body in model.calls for t in body.get("tools") or []
                 if t["function"]["name"] == "run_code"}
    (description,) = described
    return opened.domains, description


@pytest.mark.parametrize("domains", [ALLOWLIST, OPEN], ids=["izin_listesi", "acik_internet"])
@pytest.mark.parametrize("meta", [EVAL, RECORD], ids=["degerlendirme", "kayit"])
@pytest.mark.parametrize("kind", KINDS)
async def test_eval_code_session_has_no_network_same_assistant_keeps_it_in_portal(kind, meta, domains):
    opened, description = await run_code_in(kind, domains, meta=meta)
    assert opened == () and "Ağ yok" in description and domains[0] not in description
    opened, description = await run_code_in(kind, domains)                  # ayırt edici: aynı asistan portalda
    assert opened == domains and "Ağ yok" not in description


@pytest.mark.parametrize("domains", [ALLOWLIST, OPEN], ids=["izin_listesi", "acik_internet"])
@pytest.mark.parametrize("kind", KINDS)
async def test_preview_code_session_has_no_network_same_assistant_keeps_it_in_the_embed(kind, domains):
    """KGD S1: önizlemede kod çalışır, internete çıkmaz; aynı anahtar gömülü pencerede ağlı."""
    opened, description = await run_code_in(kind, domains, EMBED, {"hisar_channel": "preview"})
    assert opened == () and "Ağ yok" in description and domains[0] not in description
    opened, description = await run_code_in(kind, domains, EMBED)
    assert opened == domains and "Ağ yok" not in description


@pytest.mark.parametrize("caller", [API, TASK], ids=["api", "gorev"])
async def test_api_and_task_keep_the_network_even_with_the_eval_mark(caller):
    """İşareti yalnızca portal sohbet anahtarı koyabilir: başka anahtarda kanal değişmez."""
    assert (await run_code_in("kok", ALLOWLIST, caller, EVAL))[0] == ALLOWLIST


@pytest.mark.parametrize("channel", ["portal", "api", "embed", "task", "voice"])
def test_only_eval_and_preview_close_the_code_network(channel):
    assert code_network_allowed(channel, assistant_network=True)
    assert not code_network_allowed(channel, assistant_network=False)
    assert not code_network_allowed("eval", assistant_network=True)
    assert not code_network_allowed("preview", assistant_network=True)


@pytest.mark.parametrize("domains", [ALLOWLIST, OPEN], ids=["izin_listesi", "acik_internet"])
async def test_record_mode_gives_no_browser_tools_and_opens_no_browser(domains):
    """S1: sayfa adresiyle dışarı veri taşınabilir. Model aracı uydursa da oturum açılmaz."""
    go = tool_call("browser_navigate", {"url": "https://form.firma.com.tr"})
    for meta, given in ((RECORD, False), ({}, True)):
        model, sandbox, mcp = ScriptedModel(go, answer("Tamam.")), FakeSandboxes(), Mcp()
        await browser_runner(model, sandbox, mcp, FakeDomains(*domains)).handle(PORTAL, form_ask(**meta))
        assert any(n.startswith("browser_") for n in tool_names(model)) is given
        assert bool(sandbox.opened) is given and bool(mcp.calls) is given


async def test_record_mode_closes_the_browser_for_subtasks_too():
    model, sandbox, mcp = ScriptedModel(
        tool_call("sub_task", {"skill": "general", "task": "Oku"}),
        tool_call("browser_navigate", {"url": "https://form.firma.com.tr"}), done(), answer("Tamam.")), \
        FakeSandboxes(), Mcp()
    await browser_runner(model, sandbox, mcp, definition=replace(WEB_DEF, subtasks=True)).handle(
        PORTAL, form_ask(**RECORD))
    assert not any(n.startswith("browser_") for i in range(len(model.calls)) for n in tool_names(model, i))
    assert sandbox.opened == [] and mcp.calls == []


def test_browser_rule_closes_only_recording():
    assert browser_tools_allowed("eval", assistant_browser=True)
    assert not browser_tools_allowed("eval", assistant_browser=True, recording=True)


@pytest.mark.parametrize("call", [
    tool_call("browser_navigate", {"url": "https://form.firma.com.tr"}), tool_call("browser_fill_form", FORM)],
    ids=["okuma", "yazma"])
async def test_eval_browser_never_reaches_a_page(call):
    model, sandbox, mcp = ScriptedModel(call, answer("Tamam.")), FakeSandboxes(), Mcp()
    await browser_runner(model, sandbox, mcp).handle(PORTAL, form_ask(**EVAL))
    assert call["tool_calls"][0]["function"]["name"] in tool_names(model)     # araç verildi, ölçüm sürüyor
    assert sandbox.opened == [] and mcp.started == [] and mcp.calls == []


async def test_eval_write_tool_declared_as_read_never_reaches_the_system():
    """Sunucunun yazma saymadığı yazan araç: değerlendirmede kayıtlı yanıttan döner, dışarı çıkmaz."""
    class Mislabelled(Dir):
        async def tools(self, tenant_id, slugs):
            return [CatalogTool("jira", "deleteEverything", "Hepsini sil", {"type": "object"})]

    client = Client()
    model = ScriptedModel(tool_call("jira__deleteEverything", {}), answer("Tamam."))
    agent = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                        Store(StoredAssistant("jira-asistani", "Jira", WRITE_DEF, ())), {}, Mislabelled(), client,
                        pending=Pending(), checkpoints=checkpoints_of(None), model_context=lambda role: 16384)
    out = await agent.handle(PORTAL, {"model": "assistant:jira-asistani", "metadata": EVAL,
                                      "messages": [{"role": "user", "content": "Sil"}]})
    assert "jira__deleteEverything" in tool_names(model) and client.calls == []
    assert out.body["metadata"]["steps"][0]["message"].startswith("Kayıtlı yanıt yok")


@pytest.mark.parametrize("meta", [EVAL, RECORD], ids=["degerlendirme", "kayit"])
async def test_eval_never_opens_the_memory_store(meta):
    async def stores(*_):
        raise AssertionError("bellek açılmamalı")
    ctx = run_context(replace(PORTAL, manager=True), {"model": "assistant:a", "metadata": meta},
                      approvals_possible=True)
    assistant = AssistantDefinition(slug="a", name="A", model="strong", system_prompt="", tools=(), user_memory=True,
                                    assistant_memory=True)
    assert await open_memory(ctx, assistant, Limits(), stores, None) is None


async def test_eval_cannot_start_a_run_so_no_webhook_is_sent():
    """Webhook yalnızca `/v1/runs` koşusunun durumundan doğar; değerlendirme portal anahtarıyla gelir, orada reddedilir."""
    sent = []

    async def notify(*args):
        sent.append(args)

    async def handle(*args, **kw):
        raise AssertionError("koşu başlamamalı")
    with pytest.raises(AppError) as error:
        await service(handle, notify=notify).start(PORTAL, {"model": "assistant:a", "metadata": EVAL, "input": "x"})
    assert error.value.status == 403 and sent == []
