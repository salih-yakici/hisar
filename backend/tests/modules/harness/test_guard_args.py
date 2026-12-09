"""Araç argümanı koruması (KS adım 13a, TL kararı madde 14 / K5): kendi `awrap_tool_call` ara katmanımız gerçek
`create_agent` grafiğinde, sahte model ve sahte kural istemcisiyle. Araç maskeli argümanı alır, koşu sürer; ENGEL'de
araç çalışmaz, koşu `content_blocked` ile biter ve aynı thread'in sonraki iletisi normal işlenir (teslim notu 4); izle
kipinde maske yok; metin akışı beklemez (teslim notu 5); kurallar alınamazsa araç maskesiz çalışır (K3); alt asistan
kendi profilinin kurallarıyla (motor üzerinden)."""
import json
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import ConfigDict

from hisar_core.crypto import CryptoError
from hisar_core.errors import AppError
from hisar_core.metrics import GUARD_CHECKS
from modules.guard.contract import (
    CustomRule,
    EntityRule,
    GuardServiceUnavailableError,
    Mode,
    Rules,
    RuleSnapshot,
)
from modules.harness.domain.caller import GuardSelection
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.guard_args import BLOCK_MARK, GuardArgs
from modules.studio.contract import Definition, Delegate, RetrievalMode
from tests.modules.guard.support import PACK
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    tool_call,
)

TCKN = "10000000146"
PROFILE = uuid.uuid4()
MASKING = Rules(entities={"tckn": EntityRule(True, "MASK")}, custom=(CustomRule("keyword", "Gizli", "kartal", "BLOCK"),),
                scan_output=True)
WORDS = "Birinci cümle burada. İkinci cümle de burada."
FIRST_TEXT_EVENT = 0          # ilk akış olayı modelin ilk metin parçası: ara katman metni hiç bekletmez


def snapshot(applied: Rules = MASKING, observed: Rules = MASKING, mode: Mode = Mode.ENFORCE) -> RuleSnapshot:
    return RuleSnapshot(mode, applied, observed, PACK, PROFILE)


class FakeRules:
    """`GuardRules`: kaydeder (kurum, profil, anlamsal); `fail` → servis erişilemez."""

    def __init__(self, snap: RuleSnapshot | None = None, *, fail: bool = False, unsigned: bool = False) -> None:
        self.snap, self.fail, self.unsigned, self.asked = snap or snapshot(), fail, unsigned, []

    async def rules(self, tenant_id, profile_id, *, semantic):
        self.asked.append((tenant_id, profile_id, semantic))
        if self.fail:
            raise GuardServiceUnavailableError("guard-service erişilemedi")
        if self.unsigned:                    # `HttpGuardRules` → `JobTokens.for_tenant`: kasa imzalayamadı
            raise CryptoError("imzalanamadı (guard-agent: ConnectionError)")
        return self.snap


class StrictModel(BaseChatModel):
    """Sırayla cevap verir; OpenAI uyumlu model gibi yanıtsız araç çağrısı içeren geçmişi reddeder."""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    script: Iterator[AIMessage]

    @property
    def _llm_type(self) -> str:
        return "strict-fake"

    def bind_tools(self, tools, **kw):
        return self

    @staticmethod
    def _check(messages: list[BaseMessage]) -> None:
        answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
        for m in messages:
            if isinstance(m, AIMessage) and any(c["id"] not in answered for c in m.tool_calls):
                raise ValueError("yanıtsız araç çağrısı (OpenAI: tool_call_id'li ileti gerekli)")

    def _generate(self, messages, stop=None, run_manager=None, **kw) -> ChatResult:
        self._check(messages)
        return ChatResult(generations=[ChatGeneration(message=next(self.script))])

    async def _astream(self, messages, stop=None, run_manager=None, **kw):
        self._check(messages)
        m = next(self.script)
        if m.tool_calls:
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=[
                {"name": c["name"], "args": json.dumps(c["args"], ensure_ascii=False), "id": c["id"], "index": i}
                for i, c in enumerate(m.tool_calls)]))
            return
        for word in str(m.content).split(" "):
            yield ChatGenerationChunk(message=AIMessageChunk(content=word + " "))


def _call(args: dict[str, Any], cid: str = "c1") -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": "kayit", "args": args, "id": cid}])


def _agent(script: list[AIMessage], ran: list[dict[str, Any]], rules: FakeRules | None, saver: Any = None):
    @tool
    def kayit(tckn: str, note: str = "") -> str:
        """Kişiyi kaydeder (sahte araç)."""
        ran.append({"tckn": tckn, "note": note})
        return "kaydedildi"

    layers = [GuardArgs(rules, CALLER.tenant_id, GuardSelection(str(PROFILE)))] if rules is not None else []
    return create_agent(StrictModel(script=iter(script)), tools=[kayit], middleware=layers, checkpointer=saver)


async def test_masked_argument_reaches_the_tool_and_the_run_continues():
    ran: list[dict[str, Any]] = []
    rules = FakeRules()
    out = await _agent([_call({"tckn": TCKN, "note": f"ali {TCKN}"}), AIMessage(content="Kaydettim.")], ran,
                       rules).ainvoke({"messages": [HumanMessage("kaydet")]})
    assert ran == [{"tckn": "[TCKN_REDACTED]", "note": "ali [TCKN_REDACTED]"}]
    assert out["messages"][-1].content == "Kaydettim."
    assert rules.asked == [(CALLER.tenant_id, PROFILE, True)]


async def test_block_skips_the_tool_ends_with_content_blocked_and_the_thread_continues():
    """Teslim notu 4: engel ara katmanın kendi araç iletisiyle kapanır; aynı thread / checkpoint'te sonraki ileti,
    yanıtsız araç çağrısını reddeden modelle normal işlenir."""
    ran: list[dict[str, Any]] = []
    saver, config = InMemorySaver(), {"configurable": {"thread_id": "t1"}}
    agent = _agent([_call({"tckn": "1", "note": "kartal uçtu"}), AIMessage(content="Merhaba, buyurun.")], ran,
                   FakeRules(), saver)
    blocked = GUARD_CHECKS.labels("rules", "output", "blocked")
    before = blocked._value.get()
    with pytest.raises(AppError) as e:
        await agent.ainvoke({"messages": [HumanMessage("kaydet")]}, config=config)
    assert blocked._value.get() - before == 1
    assert e.value.code == "content_blocked" and e.value.details == [{"field": "rule", "issue": "word"}]
    assert ran == []
    state = (await agent.aget_state(config)).values["messages"]
    assert isinstance(state[-1], ToolMessage) and state[-1].response_metadata[BLOCK_MARK] == "word"
    out = await agent.ainvoke({"messages": [HumanMessage("merhaba")]}, config=config)
    assert out["messages"][-1].content == "Merhaba, buyurun."


async def test_monitor_mode_does_not_mask():
    """İzle kipinde uygulanan kurallar yalnızca tabanınki (burada boş): araç ham argümanı alır."""
    ran: list[dict[str, Any]] = []
    await _agent([_call({"tckn": TCKN}), AIMessage(content="Tamam.")], ran,
                 FakeRules(snapshot(applied=Rules(), mode=Mode.MONITOR))).ainvoke({"messages": [HumanMessage("x")]})
    assert ran == [{"tckn": TCKN, "note": ""}]


async def _stream_texts(rules: FakeRules | None) -> list[str]:
    events = []
    agent = _agent([AIMessage(content=WORDS)], [], rules)
    async for chunk, meta in agent.astream({"messages": [HumanMessage("selam")]}, stream_mode="messages"):
        events.append(chunk.content if meta.get("langgraph_node") == "model" else None)
    return events


async def test_first_text_chunk_is_not_delayed_by_the_layer():
    """Teslim notu 5: ara katmanlı ve ara katmansız koşuda akış olayları aynı sırada; ilk olay ilk metin parçası
    (duvar saati yok). Araçsız koşuda kurallar hiç istenmez."""
    rules = FakeRules()
    with_layer, without = await _stream_texts(rules), await _stream_texts(None)
    assert with_layer == without and with_layer[FIRST_TEXT_EVENT] == WORDS.split(" ")[0] + " "
    assert [t for t in with_layer if t] == [w + " " for w in WORDS.split(" ")] and rules.asked == []


@pytest.mark.parametrize("failure", [{"fail": True}, {"unsigned": True}])
async def test_rules_unavailable_tool_runs_unmasked_with_warning(caplog, failure):
    """K3: guard-service erişilemez → araç maskesiz çalışır, `unchecked` sayılır, metinsiz uyarı; koşuda bir kez
    sorulur (her araçta beklenmez)."""
    ran: list[dict[str, Any]] = []
    rules = FakeRules(**failure)
    unchecked = GUARD_CHECKS.labels("rules", "output", "unchecked")
    before = unchecked._value.get()
    await _agent([_call({"tckn": TCKN}), _call({"tckn": TCKN}, "c2"), AIMessage(content="Tamam.")], ran,
                 rules).ainvoke({"messages": [HumanMessage("x")]})
    assert ran == [{"tckn": TCKN, "note": ""}] * 2 and len(rules.asked) == 1
    assert unchecked._value.get() - before == 2
    warnings = [r for r in caplog.records if r.name == "hisar.agent" and r.message == "guard.rules_unavailable"]
    assert len(warnings) == 1 and TCKN not in caplog.text


def _runner(model, rules: FakeRules, store: Store, search: Search | None = None) -> AgentRunner:
    return AgentRunner(model, Limits(delegates_per_assistant=3), search or Search(), Library(), ConcurrencyGate(),
                       store, model_context=lambda role: 16384, guard_rules=rules)


async def test_sub_assistant_uses_its_own_profile_rules():
    boss = StoredAssistant("yonetici", "Yönetici", Definition("medium", "Yönetici.", (), 0.1,
                                                               delegates=(Delegate("hukuk", "Hukuk sorusu"),)), (COL,))
    legal = StoredAssistant("hukuk", "Hukuk", Definition("medium", "Hukuk.", ("search_documents",), 0.1,
                                                          guard_profile=str(PROFILE), semantic_guard=False,
                                                          retrieval_mode=RetrievalMode.AUTO), (COL,))
    rules, search = FakeRules(), Search()
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "hukuk", "question": "İzin?"}),
                          tool_call("search_documents", {"query": f"izin {TCKN}"}), answer("On dört gün [1]."),
                          answer("On dört gün."))
    await _runner(model, rules, Store(boss, legal), search).handle(CALLER, body(model="assistant:yonetici"))
    assert [(p, s) for _, p, s in rules.asked] == [(None, True), (PROFILE, False)]
    assert search.calls[0][2] == "izin [TCKN_REDACTED]"


async def test_engine_block_raises_content_blocked_without_running_the_tool():
    legal = StoredAssistant("hukuk", "Hukuk", Definition("medium", "Hukuk.", ("search_documents",), 0.1,
                                                                     retrieval_mode=RetrievalMode.AUTO), (COL,))
    search = Search()
    model = ScriptedModel(tool_call("search_documents", {"query": "kartal"}), answer("yok"))
    with pytest.raises(AppError) as e:
        await _runner(model, FakeRules(), Store(legal), search).handle(CALLER, body(model="assistant:hukuk"))
    assert e.value.code == "content_blocked" and search.calls == []


def test_rules_wiring_fails_closed_on_server_and_warns_locally(monkeypatch, caplog):
    """Sessiz maskesizlik yok (yönetici kararı adım 13 madde 4): sunucu ortamında adres / belirteç / kasa eksikse süreç
    açılmaz; yerel / testte katman kurulmaz, bir uyarı."""
    from apps.agent_service.config import AgentSettings
    from apps.agent_service.wiring import infra
    from hisar_core.job_token import JobTokens
    from modules.guard.adapters.http_rules import HttpGuardRules
    from tests.modules.harness.test_guard_token import SIGNER, _sign
    client, tokens = httpx.AsyncClient(), JobTokens(_sign, SIGNER, "guard-service")
    bare = AgentSettings(guard_service_url=None, guard_service_token=None)
    monkeypatch.setattr(infra, "relaxed_env", lambda: True)
    assert infra.build_guard_rules(bare, client, tokens) is None
    assert [r.message for r in caplog.records if r.name == "hisar.agent"] == ["guard.rules_not_configured"]
    monkeypatch.setattr(infra, "relaxed_env", lambda: False)
    with pytest.raises(RuntimeError, match="GUARD_SERVICE_URL / GUARD_SERVICE_TOKEN"):
        infra.build_guard_rules(bare, client, tokens)
    full = AgentSettings(guard_service_url="http://guard-service:8500", guard_service_token="t" * 32)
    with pytest.raises(RuntimeError, match="kasa"):
        infra.build_guard_rules(full, client, None)
    assert isinstance(infra.build_guard_rules(full, client, tokens), HttpGuardRules)
