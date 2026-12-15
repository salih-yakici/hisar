"""Telefon anahtarı (TEL adım 6, ADR-106; security S4): `voice-phone` amacı kurum belirteci istemez; kişisi
`phone:<numara>`, grupsuz ve yöneticisiz; kanal her zaman ses (yazma aracı yok); yalnızca anahtar üst verisindeki
bağlı asistan çağrılır (gövde ve `metadata` değiştiremez); gruba kısıtlı asistan ve alt asistan `may_use` ile red."""
from dataclasses import replace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.domain.caller import CallerKey
from modules.harness.ports import StoredAssistant
from modules.harness.services.caller_service import CallerService
from modules.harness.services.chat_service import ChatService
from modules.harness.services.thread_service import ThreadService
from modules.platform.contract import PHONE_PURPOSE, ApiKeyIdentity
from modules.studio.contract import Definition, Delegate
from tests.agent_service.fakes import FakeTenantLimits, checkpoints_of
from tests.contracts.conversations.fakes import FakeThreads
from tests.modules.harness import test_delegate_chain as chain
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_runner import TENANT, ScriptedModel, Store, answer, runner, tool_call
from tests.modules.harness.test_chat_service import FakeModelGateway
from tests.modules.harness.test_mcp_write import WRITE_DEF, Pending, tool_names
from tests.modules.harness.test_mcp_write import ask as write_ask
from tests.modules.harness.test_mcp_write import runner as write_runner
from tests.modules.harness.test_runs import Store as RunStore
from tests.modules.harness.test_runs import service as run_service

META = {"tenant_id": str(TENANT), "purpose": PHONE_PURPOSE, "user_groups": [], "user": "phone:n-1",
        "phone": {"assistant": "santral"}}


class Keys:
    def __init__(self, meta):
        self.meta = meta

    async def authenticate(self, key):
        return ApiKeyIdentity(key, TENANT, "t", "acme/telefon-santral-x", self.meta)


async def phone(meta=None) -> CallerKey:
    return await CallerService(Keys(META if meta is None else meta)).authenticate("sk-phone")


async def test_phone_key_is_personless_groupless_and_needs_no_org_token():
    forged = {**META, "user_groups": ["finans"], "manager": True, "embed": {"assistant": "baska"}}
    caller = await phone(forged)
    assert caller.is_phone and caller.phone_assistant == "santral" and caller.user == "phone:n-1"
    assert caller.user_groups == () and caller.manager is False and caller.embed_assistant is None
    assert not caller.needs_org_token and not caller.acts_as_user and not caller.narrows_by_groups


@pytest.mark.parametrize("meta", [
    {**META, "phone": {}},                                  # bağlı asistan yok
    {**META, "phone": {"assistant": ""}},
    {**META, "phone": "santral"},
    {**META, "user": "kc-ayse"},                            # portal kişisi telefon anahtarına yazılamaz
    {**META, "user": "phone:"},
    {k: v for k, v in META.items() if k != "user"},
])
async def test_broken_phone_key_calls_nothing(meta):
    with pytest.raises(AppError) as exc:
        await phone(meta)
    assert (exc.value.code, exc.value.status) == ("invalid_api_key", 401)


@pytest.mark.parametrize("flag", [None, "voice", "eval", "preview", "portal", "api", "embed", "task"])
async def test_phone_channel_is_always_voice(flag):
    from modules.harness.domain.run_context import channel_of, run_context
    body = {"model": "assistant:santral", "metadata": {} if flag is None else {"hisar_channel": flag}}
    caller = await phone()
    assert channel_of(caller, body) == "voice"
    ctx = run_context(caller, body, approvals_possible=True)
    assert ctx.channel == "voice" and ctx.workspace_id is None and ctx.summary is None and not ctx.memory_admin


@pytest.mark.parametrize("flag", ["portal", "api", "embed"])
async def test_phone_run_offers_no_write_tools(flag):
    """Asistanda onaylı yazma ve API yazma kipi açık olsa da: kanal ses, yazma aracı modele hiç verilmez."""
    caller = replace(await phone(), phone_assistant="jira-asistani")
    model = ScriptedModel(answer("Kayıt açamam."))
    out = await write_runner(model, replace(WRITE_DEF, api_write="approve"), pending=Pending()).handle(
        caller, write_ask(hisar_channel=flag, hisar_embed_write=True, hisar_embed_user="P-1"))
    assert "jira__createJiraIssue" not in tool_names(model)
    assert out.body["choices"][0]["message"]["content"] == "Kayıt açamam."


@pytest.fixture
def chat():
    service = ChatService(FakeModelGateway(), FakeTenantLimits({TENANT: {Limit.REQUEST_OUTPUT_TOKENS: 100}}))
    seen: list[str] = []

    async def handler(caller, body, *, protocol="openai"):
        seen.append(body["model"])
        return "ok"

    service.register_prefix("assistant:", handler)
    service.seen = seen          # type: ignore[attr-defined]
    return service


@pytest.mark.parametrize("model", ["assistant:baska", "assistant:santral@test", "assistant:santral@v2", "strong",
                                   "general-assistant", "assistant:general-assistant"])
async def test_phone_key_calls_only_its_bound_assistant(chat, model):
    body = {"model": model, "messages": [{"role": "user", "content": "x"}],
            "metadata": {"phone": {"assistant": model.removeprefix("assistant:")}, "hisar_channel": "api"}}
    with pytest.raises(AppError) as exc:
        await chat.run(await phone(), body)
    assert (exc.value.code, exc.value.status) == ("model_not_allowed", 403)
    assert chat.seen == []


async def test_phone_key_reaches_bound_assistant(chat):
    await chat.run(await phone(), {"model": "assistant:santral", "messages": [{"role": "user", "content": "x"}]})
    assert chat.seen == ["assistant:santral"]


def test_may_use_closed_for_any_group_list():
    caller = CallerKey(key="sk", tenant_id=TENANT, alias="a", purpose=PHONE_PURPOSE, phone_assistant="santral",
                       user="phone:n-1", user_groups=("finans",), manager=True)
    assert caller.may_use(()) is True
    assert caller.may_use(("finans",)) is False and caller.may_use(("ik", "finans")) is False


async def test_restricted_bound_assistant_is_not_found():
    restricted = StoredAssistant("santral", "Santral", Definition("strong", "Kısa cevap ver.", ()), (),
                                 allowed_groups=("finans",))
    with pytest.raises(AppError) as exc:
        await runner(ScriptedModel(answer("x")), store=Store(restricted)).handle(
            await phone(), {"model": "assistant:santral", "messages": [{"role": "user", "content": "Merhaba"}]})
    assert exc.value.code == "assistant_not_found"


async def test_restricted_sub_assistant_is_refused_by_may_use():
    root = Definition("medium", "Santral.", (), 0.1, delegates=(Delegate("finans", "Bütçe sorusu"),))
    secret = Definition("medium", "Finans.", (), 0.1)
    store = VersionedStore({("santral", None): StoredAssistant("santral", "Santral", root, ()),
                            ("finans", None): StoredAssistant("finans", "Finans", secret, (),
                                                              allowed_groups=("finans",))})
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "finans", "question": "Bütçe?"}, cid="d1"),
                          answer("Bu bilgiye erişemiyorum."))
    out = await chain.runner(model, store, Pending(), InMemorySaver()).handle(
        await phone(), {"model": "assistant:santral", "messages": [{"role": "user", "content": "Bütçe ne?"}]})
    assert out.body["choices"][0]["message"]["content"] == "Bu bilgiye erişemiyorum."
    root_turn, after_tool = model.calls                       # alt asistanın modeli hiç çağrılmadı
    assert after_tool[1]["messages"][-1]["role"] == "tool" and root_turn[1]["messages"][-1]["role"] == "user"


async def test_phone_key_cannot_use_runs_or_threads_api():
    """Çalıştırma ve thread API'si `ChatService`'in bağlı asistan denetimini atlardı: gömme gibi kapalı."""
    caller = await phone()
    with pytest.raises(AppError) as runs:
        await run_service(None).start(caller, {"model": "assistant:baska", "input": "x"})
    threads = ThreadService(FakeThreads(), FakeTenantLimits(), RunStore(), checkpoints_of(InMemorySaver()))
    with pytest.raises(AppError) as thread:
        await threads.create(caller, {})
    assert runs.value.code == "forbidden" and thread.value.code == "not_found"
