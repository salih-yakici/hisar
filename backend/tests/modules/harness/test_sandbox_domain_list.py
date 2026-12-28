"""KGD (ADR-053): kurumun kayıtlı alan listesi oturuma kesilmeden gider. Sınır (`sandbox_domains_per_tenant`) yalnızca
yeni kaydı durdurur; kesilseydi açık internet kipinde listenin sonundaki engeller uygulanmazdı."""
import pytest
from pydantic import ValidationError

from modules.sandbox.api.sessions import OpenIn
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness.test_agent_runner import FakeDomains, ScriptedModel, answer, code_limits, tool_call
from tests.modules.harness.test_browser_tools import Mcp, form_ask
from tests.modules.harness.test_browser_tools import runner as browser_runner
from tests.modules.harness.test_eval_no_network import KINDS, run_code_in
from tests.modules.harness.test_mcp_write import PORTAL

LIMIT = code_limits().values["sandbox_domains_per_tenant"]
SESSION_MAX = 1024                       # sandbox-service'in tek oturumda kabul ettiği desen


def open_internet(blocks):
    return ("*", *(f"!engel{i}.example" for i in range(blocks)))


@pytest.mark.parametrize("blocks", [LIMIT, LIMIT + 10], ids=["sinir_kadar", "sinirdan_cok"])
@pytest.mark.parametrize("kind", KINDS)
async def test_every_saved_block_reaches_the_code_session(kind, blocks):
    opened, _ = await run_code_in(kind, open_internet(blocks))
    assert opened == open_internet(blocks)


async def test_names_saved_before_the_limit_was_lowered_stay_allowed():
    names = tuple(f"site{i}.example" for i in range(LIMIT + 10))
    assert (await run_code_in("kok", names))[0] == names


@pytest.mark.parametrize("blocks", [LIMIT, LIMIT + 10], ids=["sinir_kadar", "sinirdan_cok"])
async def test_every_saved_block_reaches_the_browser_session(blocks):
    model = ScriptedModel(tool_call("browser_navigate", {"url": "https://haber.example"}), answer("Açık."))
    sandbox = FakeSandboxes()
    await browser_runner(model, sandbox, Mcp(), FakeDomains(*open_internet(blocks))).handle(PORTAL, form_ask())
    (opened,) = sandbox.opened
    assert opened.domains == open_internet(blocks)


async def test_list_over_the_session_maximum_is_refused_not_cut():
    """Aşan liste kapalı yöne düşer: ajan katmanı olduğu gibi gönderir, sandbox-service oturumu açmaz."""
    names = open_internet(SESSION_MAX)
    assert (await run_code_in("kok", names))[0] == names
    limits = {"cpu_millis": 1000, "memory_mb": 512, "pids": 64, "disk_mb": 128, "exec_timeout_s": 30, "ttl_s": 300}
    assert OpenIn(limits=limits, concurrency=1, domains=names[:SESSION_MAX])
    with pytest.raises(ValidationError, match="domains"):
        OpenIn(limits=limits, concurrency=1, domains=names)
