"""ADR-049 bağımlılık hesabı (saf): her sorun türü, taslak ↔ yayın önemi, değerlendirme araç / şema denetimi."""
from modules.evaluation.contract import EvalCase, MockSpec, ToolExpectation
from modules.studio.contract import Definition, Delegate
from modules.studio.domain.dependencies import (
    Connection,
    Peer,
    TenantState,
    definition_issues,
    eval_issues,
    mock_hash,
    uses,
)

SCHEMA = {"type": "object", "properties": {"gun": {"type": "integer"}}}
STATE = TenantState(
    connections={"ik": Connection("approved", ("izin_talebi",), {"izin_bakiyesi": mock_hash("Kalan", None),
                                                                  "izin_talebi": mock_hash("Talep", SCHEMA)}),
                 "jira": Connection("pending", ())},
    skills=frozenset({"excel"}),
    assistants={"yardimci": Peer(True), "draft": Peer(False), "geri": Peer(True, ("ana",))})


def _d(**kw) -> Definition:
    return Definition(model="strong", system_prompt="x", tools=(), **kw)


def _kinds(issues):
    return sorted((i.kind, i.severity, i.subject) for i in issues)


def test_clean_definition_has_no_issues():
    d = _d(mcp=("ik",), mcp_write=True, api_write="auto", api_auto_tools=("izin_talebi",), skills=("excel",),
           delegates=(Delegate("yardimci", "x"),))
    assert definition_issues("ana", d, STATE, "draft") == []


def test_each_kind():
    d = _d(mcp=("ik", "jira", "silinen"), mcp_write=True, api_write="auto",
           api_auto_tools=("izin_talebi", "eski_arac"), skills=("excel", "kalkan"),
           delegates=(Delegate("yok", "x"), Delegate("draft", "x"), Delegate("geri", "x")))
    assert _kinds(definition_issues("ana", d, STATE, "draft")) == [
        ("auto_tool_stale", "warning", "eski_arac"), ("connection_missing", "warning", "silinen"),
        ("connection_unapproved", "warning", "jira"), ("delegate_cycle", "warning", "geri"),
        ("delegate_missing", "warning", "yok"), ("delegate_unpublished", "warning", "draft"),
        ("skill_missing", "warning", "kalkan")]


def test_write_tools_gone_and_published_skill_is_info():
    state = TenantState({"ik": Connection("approved", ())}, frozenset(), {})
    issues = definition_issues("ana", _d(mcp=("ik",), mcp_write=True, skills=("kalkan",)), state, "production", 3)
    assert _kinds(issues) == [("skill_missing", "info", "kalkan"), ("write_tools_gone", "warning", "ik")]
    assert {i.version for i in issues} == {3} and {i.target for i in issues} == {"production"}


def test_eval_tool_missing_and_schema_changed():
    d = _d(mcp=("ik",), delegates=(Delegate("yardimci", "x"),))
    cases = [EvalCase("a", expect_tools=(ToolExpectation("izin_bakiyesi"), ToolExpectation("ik/izin_talebi"),
                                         ToolExpectation("search_documents"), ToolExpectation("assistant:yardimci"))),
             EvalCase("b", forbid_tools=("silinen_arac",), mocks=(MockSpec("jira_ara", "{}"),))]
    mocks = [{"connection": "ik", "tool": "izin_bakiyesi", "description": "Kalan", "input_schema": None},
             {"connection": "ik", "tool": "izin_talebi", "description": "Talep (eski)", "input_schema": SCHEMA},
             {"connection": "silinen", "tool": "x", "description": "", "input_schema": None}]
    issues = eval_issues(d, cases, mocks, STATE)
    assert [(i.kind, i.subject, i.case) for i in issues] == [
        ("eval_tool_missing", "silinen_arac", 2), ("eval_tool_missing", "jira_ara", 2),
        ("eval_schema_changed", "ik/izin_talebi", None)]



def test_presentation_tool_is_agent_tool_not_catalog():
    """SM: `create_presentation` yerleşik araç; değerlendirme beklentisi bağlı sistem kataloğunda aranmaz."""
    d = Definition(model="strong", system_prompt="x", tools=("create_presentation",))
    cases = [EvalCase("a", expect_tools=(ToolExpectation("create_presentation"),))]
    assert eval_issues(d, cases, [], STATE) == []

def test_uses():
    d = _d(mcp=("ik",), skills=("excel",))
    assert uses(d, connection="ik") and uses(d, skill="excel")
    assert not uses(d, connection="jira") and not uses(d, skill="kalkan")


def test_delegate_open_to_fewer_people_warns():
    """AY K3: alt asistan üst asistandan dar gruba açıksa uyarı (engel değil)."""
    from dataclasses import replace

    state = replace(STATE, assistants={**STATE.assistants, "muhasebe": Peer(True, (), ("finans",))})
    d = _d(delegates=(Delegate("muhasebe", "x"),))
    assert _kinds(definition_issues("ana", d, state, "draft")) == [
        ("delegate_narrower_access", "warning", "muhasebe")]                             # üst herkese açık
    assert _kinds(definition_issues("ana", d, state, "draft", own_groups=("ik",))) == [
        ("delegate_narrower_access", "warning", "muhasebe")]                             # farklı grup
    assert definition_issues("ana", d, state, "draft", own_groups=("finans",)) == []     # aynı kitle
    # YT3 grup ağacı: üst gruba açık alt asistan alt grubu kapsar; alt gruba açık olan üst grubu kapsamaz
    assert definition_issues("ana", d, state, "draft", own_groups=("finans/muhasebe",)) == []
    deeper = replace(state, assistants={**state.assistants, "muhasebe": Peer(True, (), ("finans/muhasebe",))})
    assert _kinds(definition_issues("ana", d, deeper, "draft", own_groups=("finans",))) == [
        ("delegate_narrower_access", "warning", "muhasebe")]



def test_connection_and_voice_narrower_than_audience_warn_not_block():
    """YT3 K9: bağlantı ya da ses asistanın kitlesinden dar gruba açıksa uyarı (grup ağacıyla)."""
    from dataclasses import replace

    from modules.studio.contract import VoiceChannel
    from modules.voice.contract import DEFAULT_VOICE
    state = replace(STATE, connections={**STATE.connections, "crm": Connection("approved", (), {}, ("satis",))},
                    voices={"7f0e": ("satis",)})
    d = _d(mcp=("crm",), voice=VoiceChannel(voice="7f0e"))
    assert _kinds(definition_issues("ana", d, state, "draft")) == [
        ("connection_narrower_access", "warning", "crm"), ("voice_narrower_access", "warning", "7f0e")]
    assert definition_issues("ana", d, state, "draft", own_groups=("satis/bolge",)) == []    # alt grup kitlesi
    assert definition_issues("ana", _d(mcp=("crm",), voice=VoiceChannel(voice=DEFAULT_VOICE)), state, "draft",
                             own_groups=("satis",)) == []
