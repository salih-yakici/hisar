"""Tarayıcı ajanı (TA, ADR-078): Playwright MCP araçları tarayıcılı sandbox oturumunda. Okuma serbest; yazan araç
(tıklama, form) onaya düşer, karar gelince AYNI tarayıcıda (konuşmaya bağlı oturum) bir kez çalışır. İzin listesi
yoksa, kanal izinli değilse ya da platform kapalıysa araç verilmez."""
import json
import uuid

import pytest

from hisar_core.limits import Limit
from modules.harness.domain.browser import HINT, PAGE_CLEARED, READ_ONLY_HINT, WRITE
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.browser_tools import BrowserToolError, BrowserTools
from modules.sandbox.contract import SandboxSession
from modules.studio.contract import Definition
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_mcp_write import PORTAL, SAVER, Pending, ask

WEB_DEF = Definition("medium", "Sen form asistanısın.", (), 0.1, browser=True)
FORM = {"fields": [{"name": "Ad", "type": "textbox", "target": "e5", "value": "Ayşe"}]}


class Sandbox:
    """Tarayıcılı oturumlar: anahtarla açık olan sürer (`resumed`), kapanan gider."""

    def __init__(self):
        self.opened, self.closed, self.live = [], [], set()

    async def open(self, tenant_id, limits, concurrency, domains=(), workspace=None, browser=False, key=None):
        self.opened.append((browser, tuple(domains), key))
        name = f"b-{key}" if key else f"s-{uuid.uuid4().hex[:24]}"
        resumed = name in self.live
        self.live.add(name)
        return SandboxSession(name, "runc-dev", resumed=resumed)

    async def browser_endpoint(self, tenant_id, session_id):
        return f"http://sandbox/v1/sessions/{session_id}/mcp?tenant_id={tenant_id}", {"x-hisar-service-token": "t"}

    async def close(self, tenant_id, session_id):
        self.closed.append(session_id)
        self.live.discard(session_id)


class Mcp:
    def __init__(self):
        self.started, self.calls = [], []

    async def start(self, url, headers):
        self.started.append(url)

    async def call(self, url, headers, tool, arguments):
        self.calls.append((url.split("/")[5], tool, arguments))
        return f"### Page\n- Page Title: Başvuru\n{tool} tamam", False


class Domains:
    def __init__(self, domains=("form.firma.com.tr",)):
        self.domains = list(domains)

    async def list(self, tenant_id):
        return self.domains


def runner(model, sandbox, mcp, domains=None, definition=WEB_DEF, pending=None):
    limits = Limits(sandbox_cpu_millis=1000, sandbox_memory_mb=1024, sandbox_pids=256, sandbox_disk_mb=256,
                    sandbox_exec_timeout_s=60, sandbox_session_ttl_s=600, sandbox_concurrency=2,
                    sandbox_domains_per_tenant=50, browser_result_chars=12000, browser_steps_per_run=30,
                    browser_history_tokens=30000,
                    mcp_action_ttl_s=900)
    return AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("form-asistani", "Form", definition, ())), {}, None, None,
                       pending=pending or Pending(), checkpoints=checkpoints_of(SAVER), sandbox=sandbox,
                       sandbox_domains=domains or Domains(), browser=mcp, model_context=lambda role: 16384)


def tool_names(model, i=0):
    return [t["function"]["name"] for t in model.calls[i][1].get("tools") or []]


def form_ask(text="Başvuru formunu doldur", **meta):
    return ask(text, **meta) | {"model": "assistant:form-asistani"}


async def test_read_tools_run_in_a_lazily_opened_browser_session_closed_at_the_end():
    model = ScriptedModel(tool_call("browser_navigate", {"url": "https://form.firma.com.tr"}),
                          answer("Sayfa açık: Başvuru."))
    sandbox, mcp = Sandbox(), Mcp()
    out = await runner(model, sandbox, mcp).handle(PORTAL, form_ask())
    assert {"browser_navigate", "browser_snapshot", "browser_fill_form"} <= set(tool_names(model))
    assert "browser_evaluate" not in tool_names(model) and "browser_run_code_unsafe" not in tool_names(model)
    assert HINT in model.calls[0][1]["messages"][0]["content"]
    ((browser, domains, key),) = sandbox.opened
    assert browser and domains == ("form.firma.com.tr",) and key and len(key) == 24
    assert mcp.calls == [(f"b-{key}", "browser_navigate", {"url": "https://form.firma.com.tr"})]
    assert sandbox.closed == [f"b-{key}"]                                      # koşu bitti: pod kapandı
    assert out.body["metadata"]["steps"][0]["tool"] == "mcp:Web tarayıcısı/browser_navigate"


async def test_form_fill_waits_for_approval_and_runs_once_in_the_same_browser():
    sandbox, mcp, pending = Sandbox(), Mcp(), Pending()
    first = ScriptedModel(tool_call("browser_navigate", {"url": "https://form.firma.com.tr"}),
                          tool_call("browser_fill_form", FORM, cid="c2"))
    out = await runner(first, sandbox, mcp, pending=pending).handle(PORTAL, form_ask())
    action = out.body["metadata"]["pending_action"]
    assert action["tool"] == "browser_fill_form" and action["arguments"] == FORM
    assert [c[1] for c in mcp.calls] == ["browser_navigate"]                   # form doldurulmadı
    assert sandbox.closed == []                                                # onay beklerken tarayıcı açık
    done_model = ScriptedModel(answer("Form dolduruldu."))
    done = await runner(done_model, sandbox, mcp, pending=pending).handle(
        PORTAL, form_ask("Onaylıyorum", hisar_action={"id": action["id"], "decision": "approve"}))
    assert [c[1] for c in mcp.calls] == ["browser_navigate", "browser_fill_form"]   # bir kez, onaydan sonra
    assert mcp.calls[0][0] == mcp.calls[1][0]                                  # aynı tarayıcı (aynı pod)
    assert len(mcp.started) == 1                                               # sürdürmede yeniden başlatılmadı
    assert done.body["metadata"]["action"]["status"] == "approved" and sandbox.closed == [mcp.calls[0][0]]


async def test_reject_never_touches_the_page():
    sandbox, mcp, pending = Sandbox(), Mcp(), Pending()
    out = await runner(ScriptedModel(tool_call("browser_click", {"target": "e9", "element": "Gönder"})), sandbox,
                       mcp, pending=pending).handle(PORTAL, form_ask())
    action_id = out.body["metadata"]["pending_action"]["id"]
    await runner(ScriptedModel(answer("Göndermedim.")), sandbox, mcp, pending=pending).handle(
        PORTAL, form_ask("Hayır", hisar_action={"id": action_id, "decision": "reject"}))
    assert mcp.calls == []


async def test_open_internet_mode_passes_star_and_blocks_to_the_session():
    """IE: açık kipte politika `*` + `!` engeller döner; tarayıcı açılır ve desenler olduğu gibi oturuma gider."""
    model = ScriptedModel(tool_call("browser_navigate", {"url": "https://haber.example"}), answer("Açık."))
    sandbox, mcp = Sandbox(), Mcp()
    await runner(model, sandbox, mcp, Domains(("*", "!reklam.com"))).handle(PORTAL, form_ask())
    ((browser, domains, _),) = sandbox.opened
    assert browser and domains == ("*", "!reklam.com")


@pytest.mark.parametrize("case", ["no_domains", "flag_off", "platform_off", "embed"])
async def test_no_browser_without_allowlist_flag_platform_or_in_embed(case):
    model = ScriptedModel(answer("Merhaba"))
    sandbox, mcp = Sandbox(), Mcp()
    definition = Definition("medium", "x", (), 0.1, browser=False) if case == "flag_off" else WEB_DEF
    r = runner(model, sandbox, None if case == "platform_off" else mcp,
               Domains(()) if case == "no_domains" else None, definition)
    body = form_ask() | ({"metadata": {"hisar_channel": "embed"}} if case == "embed" else {})
    caller = PORTAL
    if case == "embed":
        from dataclasses import replace
        caller = replace(PORTAL, purpose="embed")
    await r.handle(caller, body)
    assert not any(n.startswith("browser_") for n in tool_names(model)) and sandbox.opened == []


async def test_truncation_and_read_only_mode():
    class Long(Mcp):
        async def call(self, url, headers, tool, arguments):
            return "x" * 50, False
    tools = BrowserTools(Sandbox(), Long(), uuid.uuid4(), {}, 1, ("a.com",), result_chars=10, write=False)
    assert not set(tools.tools()) & WRITE                                       # yazma kapalı: yazan araç yok
    assert (await tools.run("browser_snapshot", {})).startswith("x" * 10 + "\n(kısaltıldı")
    with pytest.raises(BrowserToolError):
        await tools.run("browser_click", {"target": "e1"})                      # verilmeyen araç
    assert not hasattr(tools, "steps")                                         # sayaç durumda (DZ3 A4)


async def test_step_limit_is_counted_in_graph_state():
    """TA, DZ3 A4: koşu başına tarayıcı adımı grafiğin durumunda sayılır; sınırı aşan çağrı (aynı turdaki paralel
    çağrılar dahil) yürütülmez, modele hata döner."""
    urls = [f"https://form.firma.com.tr/{i}" for i in range(3)]
    parallel = {"role": "assistant", "content": None, "tool_calls": [
        {"id": f"p{i}", "type": "function", "function": {"name": "browser_navigate",
                                                         "arguments": json.dumps({"url": u})}}
        for i, u in enumerate(urls[1:])]}
    model = ScriptedModel(tool_call("browser_navigate", {"url": urls[0]}, cid="c0"), parallel, answer("Bitti."))
    mcp = Mcp()
    agent = runner(model, Sandbox(), mcp)
    agent._limits.values[Limit.BROWSER_STEPS_PER_RUN] = 2
    await agent.handle(PORTAL, form_ask())
    assert [c[1] for c in mcp.calls] == ["browser_navigate", "browser_navigate"]   # üçüncüsü yürütülmedi
    tools = [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]
    assert sum("adım sınırı doldu (2)" in t for t in tools) == 1


async def test_snapshot_file_link_becomes_an_instruction():
    """İşlem sonrası ağaç dosyada (Playwright MCP): bağlantı modelin ref sanmaması için yönergeye çevrilir."""
    class Linked(Mcp):
        async def call(self, url, headers, tool, arguments):
            return "### Page\n- Page Title: Form\n### Snapshot\n- [Snapshot](../../tmp/mcp/page-2026.yml)", False
    tools = BrowserTools(Sandbox(), Linked(), uuid.uuid4(), {}, 1, ("a.com",), 12000, 5)
    text = await tools.run("browser_navigate", {"url": "https://a.com"})
    assert "page-2026.yml" not in text and "browser_snapshot çağır" in text and "Page Title: Form" in text


async def test_read_only_assistant_gets_no_write_tools_and_no_approval():
    model = ScriptedModel(tool_call("browser_navigate", {"url": "https://form.firma.com.tr"}), answer("Okudum."))
    definition = Definition("medium", "Sen form asistanısın.", (), 0.1, browser=True, browser_read_only=True)
    out = await runner(model, Sandbox(), Mcp(), definition=definition).handle(PORTAL, form_ask())
    assert "browser_navigate" in tool_names(model) and not WRITE & set(tool_names(model))
    assert READ_ONLY_HINT in model.calls[0][1]["messages"][0]["content"]
    assert "pending_action" not in out.body["metadata"]
    assert "browser_read_only" not in WEB_DEF.to_dict()                        # kapalıyken parmak izi değişmez


async def test_old_pages_leave_the_model_call_over_the_threshold_last_results_stay():
    urls = [f"https://form.firma.com.tr/{i}" for i in range(5)]
    model = ScriptedModel(*[tool_call("browser_navigate", {"url": u}, cid=f"c{i}") for i, u in enumerate(urls)],
                          answer("Bitti."))
    agent = runner(model, Sandbox(), Mcp())
    agent._limits.values[Limit.BROWSER_HISTORY_TOKENS] = 100
    await agent.handle(PORTAL, form_ask())
    last = [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]
    assert last[:2] == [PAGE_CLEARED] * 2 and PAGE_CLEARED not in last[-3:]
