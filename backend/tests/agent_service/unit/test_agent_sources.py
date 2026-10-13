"""HS adım 4b: ajan kaynakları kayıt defteri ve mühürlü ajan (docs/planlar/MP.md §6)."""
import uuid

import pytest

from agent_service.services.agent_runner import AgentRunner, ConcurrencyGate
from agent_service.services.agent_sources import AgentSources, StudioAgentSource
from hisar_core.assistants import Definition
from hisar_core.skills import Skill
from modules.harness.contract import ResolvedAgent
from tests.agent_service.unit.test_agent_runner import (
    PORTAL_USER,
    FakeFiles,
    FakeSandbox,
    Library,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    code_limits,
    tool_call,
)
from tests.contracts.studio.fakes import FakeAssistantCatalog

DEF = Definition("medium", "Gizli talimat", ())


class Source:
    def __init__(self, prefix, agent=None):
        self.prefix, self.agent, self.calls = prefix, agent, []

    async def resolve(self, tenant_id, ident, version):
        self.calls.append((tenant_id, ident, version))
        return self.agent


async def test_registry_routes_by_prefix_and_unknown_is_none():
    studio, market = Source("assistant", "s"), Source("market", "m")
    sources = AgentSources((studio, market))
    t = uuid.uuid4()
    assert await sources.resolve(t, "market:fatura-ajani", 3) == "m" and market.calls == [(t, "fatura-ajani", 3)]
    assert await sources.resolve(t, "assistant:x") == "s" and studio.calls == [(t, "x", None)]
    for unknown in ("baska:x", "x", "assistant:", ""):
        assert await sources.resolve(t, unknown) is None
    with pytest.raises(ValueError):
        AgentSources((Source("assistant"), Source("assistant")))


async def test_studio_source_is_the_assistant_catalog_unsealed():
    t = uuid.uuid4()
    catalog = FakeAssistantCatalog()
    catalog.add(t, "sozlesme", "Sözleşme", DEF, versions={1: (DEF, (), {"a": {}})}, published=1)
    got = await StudioAgentSource(catalog).resolve(t, "sozlesme", None)
    assert got == ResolvedAgent("assistant:sozlesme", "Sözleşme", None, DEF, (), {"a": {}})
    assert not got.sealed and got.context == {} and got.config_schema.fields == ()
    assert await StudioAgentSource(catalog).resolve(uuid.uuid4(), "sozlesme", None) is None


async def test_sealed_agent_code_is_not_shown_in_steps():
    """Mühürlü ajanın kodu ortağın içeriğidir: adımda dil görünür, kod ve çıktı görünmez (MP K3)."""
    skill = Skill("excel-raporu", "Excel raporu", "Veri", "Excel üret", "Betiği çalıştır", kind="gorev",
                  files=(("scripts/rapor.py", "print(1)"),))
    sealed = ResolvedAgent("assistant:veri", "Veri", None,
                           Definition("medium", "Veri asistanı.", (), skills=("excel-raporu",), code_exec=True),
                           sealed=True)
    model = ScriptedModel(tool_call("kod_calistir", {"kod": "print(42)"}), answer("Rapor hazır."))
    runner = AgentRunner(model, code_limits(), Search(), Library(), ConcurrencyGate(), Store(),
                         {"excel-raporu": skill}, sandbox=FakeSandbox(), files=FakeFiles(),
                         sources=AgentSources((Source("assistant", sealed),)))
    out = await runner.handle(PORTAL_USER, body(model="assistant:veri"))
    step = out.body["metadata"]["steps"][0]
    assert step["tool"] == "kod_calistir" and step["ok"]
    assert step["arguments"] == {"dil": "python"} and not step.get("output")
