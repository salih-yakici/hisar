"""YT3 K9 — ajan kullanıcıyı aşmaz: gruba kısıtlı bağlantının araçları, bağlantıyı kullanamayan çağıranın koşusunda
modele hiç verilmez (yedekte de yok). Kanallar: portal sohbeti (grup ağacı, yönetici), görev (sahibin o koşudaki
grupları), API anahtarı (yalnızca grupsuz bağlantılar), gömme (imzalı oturumun grubu), alt asistan (son kullanıcının
anahtarı)."""
from dataclasses import replace

from modules.harness.domain.caller import CallerKey
from modules.harness.ports import McpServer, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import Definition, Delegate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_eval import VersionedStore, ask
from tests.modules.harness.test_agent_runner import (
    IZIN,
    SERVER,
    TENANT,
    Library,
    Limits,
    McpClient,
    McpDir,
    ScriptedModel,
    Search,
    answer,
    body,
    mcp_runner,
    tool_call,
)
from tests.modules.harness.test_mcp_write import Client, Dir, Pending, tool_names

RESTRICTED = replace(SERVER, allowed_groups=("ik",))
TOOL = "ik-sistemi__izin_bakiyesi"


def portal(groups=(), manager=False) -> CallerKey:
    return CallerKey(key="sk-chat", tenant_id=TENANT, alias="acme/portal", team_id="t", purpose="portal-chat",
                     user="u-ayse", user_groups=groups, manager=manager)


def task(groups) -> CallerKey:
    return CallerKey(key="sk-task", tenant_id=TENANT, alias="acme/task", team_id="t", purpose="task",
                     user="u-ayse", user_groups=groups, task_id="7b0c2f8e-55a4-4a0e-9a4f-0c8d1b2e3f40")


API = CallerKey(key="sk-app", tenant_id=TENANT, alias="acme/app", team_id="t", user_groups=("ik",))


def embed(groups, restricted=True) -> CallerKey:
    return CallerKey(key="sk-embed", tenant_id=TENANT, alias="acme/embed", team_id="t", purpose="embed",
                     embed_assistant="ik", embed_restricted=restricted, user_groups=groups)


async def offered(caller: CallerKey, server: McpServer = RESTRICTED) -> list[str]:
    model = ScriptedModel(answer("Tamam."))
    await mcp_runner(model, McpDir(servers=(server,), tools=(IZIN,)), McpClient()).handle(
        caller, body(model="assistant:ik"))
    return [t["function"]["name"] for t in model.calls[0][1].get("tools") or []]


async def test_portal_outsider_gets_no_tools_member_and_subgroup_and_manager_do():
    assert TOOL not in await offered(portal(("satis",)))
    assert TOOL in await offered(portal(("ik",)))
    assert TOOL in await offered(portal(("ik", "ik/bordro")))           # etkin gruplar: alt grup üyesi üst yolu taşır
    assert TOOL in await offered(portal(manager=True))                  # content.view_all
    assert TOOL in await offered(portal(("satis",)), SERVER)            # grupsuz bağlantı herkese


async def test_outsider_cannot_call_restricted_tool_even_by_name():
    model = ScriptedModel(tool_call(TOOL, {"personel_no": "1002"}), answer("Bilmiyorum."))
    client = McpClient()
    await mcp_runner(model, McpDir(servers=(RESTRICTED,), tools=(IZIN,)), client).handle(
        portal(("satis",)), body(model="assistant:ik"))
    assert client.calls == []                                           # bağlı sisteme hiç gidilmedi


async def test_task_rechecks_owner_groups_each_run():
    assert TOOL in await offered(task(("ik",)))
    assert TOOL not in await offered(task(()))                          # sahip gruptan çıktı: sonraki koşuda yok


async def test_api_key_only_groupless_connections():
    assert TOOL not in await offered(API)                               # koleksiyon grupları anahtara eklense de
    assert TOOL in await offered(API, SERVER)


async def test_embed_by_signed_session_groups():
    assert TOOL in await offered(embed(("ik",)))
    assert TOOL not in await offered(embed(("satis",)))
    assert TOOL not in await offered(embed((), restricted=False))       # grupsuz gömme oturumu


class RestrictedDir(Dir):
    async def approved(self, tenant_id, slugs):
        return [replace(s, allowed_groups=("muhasebe",)) for s in await super().approved(tenant_id, slugs)]


async def test_sub_assistant_runs_with_end_user_key_and_same_filter():
    sub = Definition("medium", "Jira asistanı.", (), 0.1, mcp=("jira",))
    boss = Definition("medium", "Yönetici.", (), 0.1, delegates=(Delegate("jira", "Jira'da aramak"),))
    store = VersionedStore({("yonetici", None): StoredAssistant("yonetici", "Yönetici", boss, ()),
                            ("jira", None): StoredAssistant("jira", "Jira", sub, ())})
    for groups, visible in ((("satis",), False), (("muhasebe",), True)):
        model = ScriptedModel(tool_call("ask_assistant", {"assistant": "jira", "question": "SCRUM'da ne var?"}),
                              answer("Bilgi yok."), answer("Alt asistan cevapladı."))
        runner = AgentRunner(model, Limits(delegates_per_assistant=3, delegate_timeout_s=60), Search(), Library(),
                             ConcurrencyGate(), store, {}, RestrictedDir(), Client(), pending=Pending(),
                             checkpoints=checkpoints_of(None), model_context=lambda role: 16384)
        await runner.handle(portal(groups), ask("Sor", model="assistant:yonetici"))
        assert ("jira__searchJiraIssuesUsingJql" in tool_names(model, 1)) is visible, groups


async def _system_prompt(caller: CallerKey, servers) -> str:
    model = ScriptedModel(answer("Tamam."))
    await mcp_runner(model, McpDir(servers=servers, tools=(IZIN,)), McpClient()).handle(
        caller, body(model="assistant:ik"))
    return model.calls[0][1]["messages"][0]["content"]


async def test_access_blocked_is_told_apart_from_unreachable_without_names():
    """YT3 karar 6: erişimle düşen bağlantı ajana "ulaşılamıyor" diye söylenmez; ayrı cümle, bağlantı ve grup adı
    vermeden."""
    text = await _system_prompt(portal(("satis",)), (RESTRICTED,))
    assert "erişim izinleri nedeniyle bu kullanıcıya açık değil" in text and "ulaşılamıyor" not in text
    env = text.split("# Ortam", 1)[1]
    assert "İK sistemi" not in env and "ik-sistemi" not in env and "ik" not in env.lower().split()
    member = await _system_prompt(portal(("ik",)), (RESTRICTED,))
    assert "erişim izinleri" not in member and "ulaşılamıyor" not in member
