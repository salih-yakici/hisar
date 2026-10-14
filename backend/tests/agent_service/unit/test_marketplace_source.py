"""MP adım 4a: pazaryerinden kurulu ajan (`agent:<kurulum>`). İçerik yalnızca kaynakta, bellekte açılır; kurumun
değerleri talimata (mustache, D1), bağlantıya ve koleksiyona uygulanır; içeride tam kimlik (D2); önizleme,
değerlendirme, gömme ve sürüm eki kapalı (D4)."""
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from agent_service.domain.run import parse_request
from agent_service.services.agent_runner import AgentRunner, ConcurrencyGate
from agent_service.services.agent_sources import AgentSources, MarketplaceAgentSource
from hisar_core.assistants import Definition
from hisar_core.errors import AppError
from hisar_core.sealedbox import SealedBox, SealedBoxOpener, public_key_of
from hisar_core.skills import Skill
from modules.harness.contract import ConfigField, ConfigSchema
from modules.marketplace.contract import InstalledAgent
from tests.agent_service.unit.test_agent_runner import (
    CALLER,
    PORTAL_USER,
    TENANT,
    Library,
    Limits,
    RunLog,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    tool_call,
)

SECRET = "m" * 40
COL = uuid.uuid4()
SCHEMA = ConfigSchema((
    ConfigField("ton", "select", "Ton", required=True, options=("resmi", "samimi"), default="resmi"),
    ConfigField("imza", "text", "İmza"),
    ConfigField("jira", "connection", "Jira"),
    ConfigField("arsiv", "collection", "Arşiv"),
))
PROMPT = "Gizli talimat. Ton: {{&ton}}.{{#imza}} İmza: {{&imza}}{{/imza}}{{^imza}} İmzasız.{{/imza}}"
SKILL_MD = "---\nname: selamlama\ndescription: Selamlaşma yönergesi\n---\nGizli selamlama yönergesi."
PLATFORM = {"kisa-yanit": Skill("kisa-yanit", "Kısa yanıt", "", "", "Kısa yaz.")}


def _installed(config, kind="sealed", status="active", tools=("calculate",), slug="destek"):
    content = {"definition": Definition("strong", PROMPT, tools, mcp=("jira",),
                                        skills=("selamlama", "kisa-yanit")).to_dict(),
               "skills": {"selamlama": {"md": SKILL_MD, "files": {}}}}
    sealed = SealedBox(public_key_of(SECRET)).seal(json.dumps(content).encode(), "hisar-ornek:2")
    now = datetime.now(UTC)
    return InstalledAgent(slug, "Destek ajanı", "Kurulu ajan", "hisar-ornek", 2, kind, False, config, status,
                          SCHEMA, sealed, now, now)


class Installed:
    def __init__(self, *agents):
        self.agents = {a.slug: a for a in agents}

    async def get(self, tenant_id, slug):
        return self.agents.get(slug) if tenant_id == TENANT else None

    async def search(self, tenant_id, *, name, sort, descending, limit, offset):
        return list(self.agents.values())[offset:offset + limit]

    async def count(self, tenant_id, name):
        return len(self.agents)


def _source(*agents):
    return MarketplaceAgentSource(Installed(*agents), SealedBoxOpener(SECRET).open, PLATFORM)


async def test_values_fill_placeholders_connection_collection_and_skills():
    got = await _source(_installed({"imza": "Hisar & Ortak", "jira": "jira-acme", "arsiv": str(COL)})).resolve(
        TENANT, "destek", None)
    assert (got.assistant_id, got.name, got.sealed) == ("agent:destek", "Destek ajanı", True)
    assert got.definition.system_prompt == "Gizli talimat. Ton: resmi. İmza: Hisar & Ortak"   # varsayılan, kaçışsız
    assert got.definition.mcp == ("jira-acme",) and got.collection_ids == (COL,)
    assert got.skills_snapshot["selamlama"]["body"] == "Gizli selamlama yönergesi."
    assert got.skills_snapshot["selamlama"]["source"] == "marketplace:hisar-ornek"
    assert got.skills_snapshot["kisa-yanit"]["body"] == "Kısa yaz."
    assert got.context["ton"] == "resmi" and got.config_schema == SCHEMA


async def test_unset_optional_values_drop_connection_and_use_inverted_section():
    got = await _source(_installed({"ton": "samimi"}, kind="open")).resolve(TENANT, "destek", None)
    assert got.definition.system_prompt == "Gizli talimat. Ton: samimi. İmzasız."
    assert got.definition.mcp == () and got.collection_ids == () and not got.sealed       # open paket mühürsüz


async def test_no_version_pin_needs_config_and_broken_seal():
    source = _source(_installed({}), _installed({}, status="needs_config", slug="eksik"))
    for v in ("draft", "test", 1):
        assert await source.resolve(TENANT, "destek", v) is None                    # kurulu sürüm çalışır
    assert await source.resolve(uuid.uuid4(), "destek", None) is None                # başka kurum
    with pytest.raises(AppError) as e:
        await source.resolve(TENANT, "eksik", None)
    assert e.value.code == "installation_needs_config"
    broken = MarketplaceAgentSource(Installed(_installed({})), SealedBoxOpener("z" * 40).open, PLATFORM)
    with pytest.raises(AppError) as e:
        await broken.resolve(TENANT, "destek", None)
    assert e.value.code == "internal_error"


async def test_card_in_search_has_schema_but_no_content():
    info = (await _source(_installed({})).search(TENANT, name=None, sort="name", descending=False, limit=5,
                                                 offset=0))[0]
    assert (info.assistant_id, info.version, info.config_schema) == ("agent:destek", 2, SCHEMA)
    assert "Gizli" not in repr(info)


def _runner(model, log=None, studio=None):
    sources = AgentSources((_source(_installed({"imza": "Hisar"})),))
    return AgentRunner(model, Limits(), Search(), Library(), ConcurrencyGate(), studio or Store(), PLATFORM,
                       run_log=log, sources=sources)


async def test_runner_keeps_full_identity_and_renders_values():
    model, log = ScriptedModel(answer("Merhaba.")), RunLog()
    out = await _runner(model, log).handle(CALLER, body(model="agent:destek"))
    assert out.body["model"] == "agent:destek"
    system = model.calls[0][1]["messages"][0]["content"]
    assert "Ton: resmi. İmza: Hisar" in system and "{{" not in system
    assert log.records[-1][1].assistant_slug == "agent:destek"                      # studio "destek" ile karışmaz


@pytest.mark.parametrize("model_id", ["agent:destek@v2", "agent:destek@test", "agent:yok"])
async def test_version_suffix_and_unknown_are_not_found(model_id):
    with pytest.raises(AppError) as e:
        await _runner(ScriptedModel(answer("x"))).handle(CALLER, body(model=model_id))
    assert e.value.code == "assistant_not_found"


async def test_eval_preview_and_embed_are_closed():
    embed = replace(CALLER, purpose="embed", embed_assistant="destek")
    for caller, meta in ((PORTAL_USER, {"hisar_channel": "eval"}), (embed, {"hisar_channel": "preview"}),
                         (embed, {})):
        with pytest.raises(AppError) as e:
            await _runner(ScriptedModel(answer("x"))).handle(caller, body(model="agent:destek", metadata=meta))
        assert e.value.code == "assistant_not_found", meta


def test_entry_points_accept_agent_ids():
    req = parse_request({"model": "agent:destek", "input": "Selam"}, 1, 1)
    assert req.model == "agent:destek"
    with pytest.raises(AppError):
        parse_request({"model": "baska:destek", "input": "Selam"}, 1, 1)


def test_installed_agent_can_be_a_delegate():
    d = Definition("strong", "Üst.", ("calculate",),
                   delegates=(replace_delegate("agent:destek"),)).validated(5, frozenset())
    assert d.delegates[0].assistant == "agent:destek"
    for bad in ("agent:Destek", "agent:", "market:destek"):
        with pytest.raises(AppError):
            Definition("strong", "Üst.", (), delegates=(replace_delegate(bad),)).validated(5, frozenset())


def replace_delegate(slug):
    from hisar_core.assistants import Delegate
    return Delegate(slug, "Destek gerektiğinde")



async def test_studio_assistant_delegates_to_installed_agent():
    from agent_service.services.agent_sources import StudioAgentSource
    from hisar_core.assistants import Delegate
    from modules.studio.contract import StoredAssistant
    parent = StoredAssistant("ik", "İK", Definition("medium", "İK asistanı.", (),
                                                    delegates=(Delegate("agent:destek", "Destek soruları"),)), ())
    model = ScriptedModel(tool_call("asistana_sor", {"asistan": "agent:destek", "soru": "Selam?"}),
                          answer("Merhaba, Hisar."), answer("Destek ajanı selam söyledi."))
    sources = AgentSources((StudioAgentSource(Store(parent)), _source(_installed({"imza": "Hisar"}))))
    limits = Limits(delegates_per_assistant=3, delegate_timeout_s=60)
    out = await AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(), Store(parent), PLATFORM,
                            sources=sources).handle(CALLER, body(model="assistant:ik"))
    (step,) = out.body["metadata"]["steps"]
    assert step["tool"] == "asistan:agent:destek" and step["ok"] is True
    assert "Ton: resmi. İmza: Hisar" in model.calls[1][1]["messages"][0]["content"]
