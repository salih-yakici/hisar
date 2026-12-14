"""evaluation `AssistantProbe`: asistanın değerlendirme kanalında çalıştırılması, yargıç ve tek seferlik model çağrısı
(ANAYASA §9 sözleşme testi; DZ3 A1). İki tarafta gerçek `RunsAssistantProbe` (çağrı planı `ChatCalls` kapsamdan,
kurumun kısa ömürlü anahtarı `CallKeysAdapter`, gönderim `CallSender`):
- sahte: `FakeWorld` kapsamı + portal testlerinin sahte geçitleri (`FakeAssistantGateway`, `FakeModelGateway`);
- gerçek: `PgTenantScope` (Postgres + RLS; asistan ve kurum gerçek depolarından) + `AgentServiceClient` → `HttpRuns` →
  agent-service'in kendi FastAPI uygulaması (süreç içi `httpx.ASGITransport`, koşucunun yerine senaryo gerçek Agent
  Protocol kodlayıcısıyla) ve `AgentModelChatClient` → agent-service `/v1/chat/completions` → harness `ChatService` →
  yalnızca LiteLLM `httpx.MockTransport` (tests/contracts/conversations/test_gateways.py düzeni). CI'da koşar.

Kullanıcı tarafı — `EvaluationService` (kayıt, soru önerisi) ve işçideki `EvalRunner` şuna dayanır:
- `ask` cevabı, kaynakları (`n`, `filename`, `heading_path`, `page_from`), adımları (`CaseResult.steps` biçimi),
  toplam token'ı, kayıt kipinde okunan yanıtları ve ajan katmanının sorunlarını verir;
- çağrı değerlendirme kanalındadır (`hisar_channel = eval`): kayıtlı yanıtlar (`hisar_eval`; verilmezse boş) ya da
  kayıt kipi (`hisar_record`); ortam sürümü `@v<n>`; formdaki taslak `draft` olarak gider; yayınlanmamış asistan da
  çalışır;
- olmayan ya da başka kurumun asistanı `assistant_not_found` 404, arşivdeki `assistant_archived` 409, servis kapalıysa
  `assistant_unavailable` 502;
- "Koruma kapalı" taslak (KYR sürüm 5) işçide de `ChatCalls` denetiminden geçer: `studio.assistants.manage`'siz
  kimlik `forbidden` 403 alır, asistana çağrı gitmez; sahip / yönetici rolünün varsayılan izinleriyle geçer;
- `judge` `judge` rolüyle sıcaklık 0, `complete` verilen rol / sistem / sıcaklıkla; cevap metni döner.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import get_chat_service
from apps.agent_service.main import create_app
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.permissions import Perm
from modules.conversations.adapters.agent_client import AgentModelChatClient, AgentServiceClient
from modules.conversations.contract import ChatAnswer, ChatSource, ChatStep, ChatUsage
from modules.conversations.services.chat_calls import CallSender, ChatCalls
from modules.evaluation.adapters.runs_assistant_probe import RunsAssistantProbe
from modules.evaluation.contract import AssistantProbe, ProbeReply
from modules.harness.adapters.http_runs import HttpRuns
from modules.harness.domain.chat import Completion
from modules.harness.services.chat_service import ChatService
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.studio.contract import Definition
from tests.agent_service.api.test_chat_api import _app
from tests.agent_service.fakes import FakeTenantLimits
from tests.contracts.conversations.fakes import FakeAssistantGateway
from tests.contracts.conversations.test_gateways import _caller_from, _down
from tests.contracts.evaluation.support import eval_side, fake_probe
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter
from tests.contracts.studio.support import made

ANSWER, USAGE = "On dört gün [1].", {"prompt_tokens": 900, "completion_tokens": 40}
SOURCE = {"n": 1, "filename": "izin.md", "heading_path": ["Madde 2"], "page_from": 3}
STEP = {"tool": "search_documents", "arguments": {"query": "yıllık izin"}, "ok": True}
JUDGE = '{"verdict": "correct", "reason": "Süre doğru verilmiş."}'
RECORDED = ({"connection": "crm", "tool": "find_customer", "arguments": {"q": "x"}, "response": "{}"},)


class Scenario:
    """agent-service'te koşucunun yerine: portal sahtesinin cevabı; `extra` bir sonraki cevaba kayıtlı yanıtlar ve
    sorunlar ekler. Gelen (model, metadata) kaydedilir."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.extra: dict | None = None

    async def __call__(self, caller, body, *, protocol):
        self.calls.append((body["model"], dict(body["metadata"])))
        meta = {"sources": [SOURCE | {"document_id": str(uuid4())}], "steps": [STEP]}
        if self.extra:
            meta |= {"recorded": list(self.extra["recorded"]), "context": {"problems": list(self.extra["problems"])}}
            self.extra = None
        return Completion({"choices": [{"message": {"content": ANSWER}}], "metadata": meta, "usage": USAGE})


class LiteLLM:
    """LiteLLM geçidi yerine: yargıç rolüne sahte geçidin yargıç cevabı, diğerine "Merhaba!"."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.bodies.append(body)
        content = JUDGE if body["model"] == "judge" else "Merhaba!"
        return httpx.Response(200, json={"choices": [{"index": 0, "message": {"role": "assistant",
                                                                                 "content": content}}],
                                         "usage": {"prompt_tokens": 12, "completion_tokens": 3}})


@pytest.fixture(params=["sahte", "agent"])
async def probe(request, app_engine, owner_engine):
    side = await eval_side("sahte" if request.param == "sahte" else "postgres", app_engine, owner_engine)
    if request.param == "sahte":
        gw = FakeAssistantGateway(FakeApiKeyGateway())

        def extra(recorded, problems):
            gw.next_answers = [ChatAnswer(ANSWER, (ChatSource(1, uuid4(), "izin.md", ("Madde 2",), 3),),
                                          (ChatStep("search_documents", {"query": "yıllık izin"}, True),),
                                          ChatUsage(900, 40), recorded=recorded, problems=problems)]

        def down():
            gw.down = True
            return fake_probe(side, gw)
        yield SimpleNamespace(side=side, probe=fake_probe(side, gw), extra=extra, down=down,
                              agent=lambda: [(c["assistant"], c["metadata"]) for c in gw.calls
                                             if c["assistant"].startswith("assistant:")],
                              plain=lambda: [(c["assistant"], c["system"], c["temperature"], c["messages"][-1].content)
                                             for c in gw.calls if not c["assistant"].startswith("assistant:")])
        return
    gateway, scenario, litellm = FakeApiKeyGateway(), Scenario(), LiteLLM()
    agent = create_app()
    chat = ChatService(None, FakeTenantLimits())
    chat.register_prefix("assistant:", scenario)
    agent.dependency_overrides[get_caller] = _caller_from(gateway)
    agent.dependency_overrides[get_chat_service] = lambda: chat
    models = _app(litellm)
    models.dependency_overrides[get_caller] = _caller_from(gateway)

    def build(runs_http, models_http):
        keys = CallKeysAdapter(gateway, FakeChatKeyStore(), FakeRateLimiter())
        sender = CallSender(keys, AgentServiceClient(HttpRuns(runs_http)),
                            AgentModelChatClient(models_http, "http://agent", 10), streaming=False)
        return RunsAssistantProbe(ChatCalls(side.scope, frozenset()), sender)

    def extra(recorded, problems):
        scenario.extra = {"recorded": recorded, "problems": problems}
    async with models.router.lifespan_context(models), \
            httpx.AsyncClient(transport=httpx.ASGITransport(app=agent), base_url="http://agent") as runs_http, \
            httpx.AsyncClient(transport=httpx.ASGITransport(app=models), base_url="http://agent") as models_http, \
            _down() as dead:
        yield SimpleNamespace(side=side, probe=build(runs_http, models_http), extra=extra,
                              down=lambda: build(dead, dead), agent=lambda: list(scenario.calls),
                              plain=lambda: [(b["model"], b["messages"][0]["content"], b.get("temperature"),
                                              b["messages"][-1]["content"]) for b in litellm.bodies])


async def _fails(call, expected: tuple[str, int]) -> None:
    with pytest.raises(AppError) as e:
        await call
    assert (e.value.code, e.value.status) == expected


async def test_ask_runs_assistant_in_eval_channel(probe):
    side, p = probe.side, probe.probe
    actor: AssistantProbe = p
    async with made(side) as m:
        a = await m.new()                                               # yayınlanmamış: değerlendirme çalıştırır
        reply = await actor.ask(side.actor(), a.id, "Yıllık izin kaç gün?")
        assert reply == ProbeReply(ANSWER, (SOURCE,), (STEP,), 940, (), ())
        model, meta = probe.agent()[-1]
        assert model == f"assistant:{a.slug}"
        assert (meta["hisar_channel"], meta["hisar_eval"]) == ("eval", {"mocks": [], "tools": []})
        assert "hisar_record" not in meta

        data = {"mocks": [{"tool": "find_customer", "response": "{}"}], "tools": []}
        await actor.ask(side.actor(), a.id, "Müşteri?", version=3, eval_data=data)
        model, meta = probe.agent()[-1]
        assert (model, meta["hisar_eval"]) == (f"assistant:{a.slug}@v3", data)

        probe.extra(RECORDED, ("empty_retry",))
        reply = await actor.ask(side.actor(), a.id, "Müşteri?", record=True)
        assert (reply.recorded, reply.problems) == (RECORDED, ("empty_retry",))
        model, meta = probe.agent()[-1]
        assert meta["hisar_record"] is True and "hisar_eval" not in meta

        draft = (Definition("strong", "Taslak talimatı", ()), [side.collection])
        await actor.ask(side.actor(), a.id, "Taslakla?", draft=draft, version=2)
        model, meta = probe.agent()[-1]
        assert model.startswith("assistant:") and "@v" not in model     # taslakta sürüm yok
        assert meta["draft"]["definition"]["system_prompt"] == "Taslak talimatı"
        assert meta["draft"]["collection_ids"] == [str(side.collection)]


async def test_ask_errors(probe):
    side, p = probe.side, probe.probe
    async with made(side) as m:
        a, other = await m.new(), await m.new(side.globex)
        await _fails(p.ask(side.actor(), uuid4(), "x"), ("assistant_not_found", 404))
        await _fails(p.ask(side.actor(), other.id, "x"), ("assistant_not_found", 404))               # başka kurum
        async with side.scope(side.acme) as uow:
            await uow.assistants.set_archived(a.id, "kc-acme")
        await _fails(p.ask(side.actor(), a.id, "x"), ("assistant_archived", 409))
        b = await m.new()
        await _fails(probe.down().ask(side.actor(), b.id, "x"), ("assistant_unavailable", 502))


async def test_ask_guard_off_draft_requires_assistant_permission(probe):
    side, p = probe.side, probe.probe
    off = (Definition("strong", "Taslak talimatı", (), guard_enabled=False), [])
    # ayırt edici izin kümesi: taslak izni var, asistan izni yok (varsayılan rollerde ikisi hep birlikte)
    drafter = Principal(side.acme, Actor.USER, "kc-acme", Role.MEMBER,
                        permissions=frozenset({Perm.CHAT_USE.value, Perm.CHAT_DRAFT.value}))
    async with made(side) as m:
        a = await m.new()
        calls = len(probe.agent())
        await _fails(p.ask(drafter, a.id, "Taslakla?", draft=off), ("forbidden", 403))
        assert len(probe.agent()) == calls                              # asistana çağrı gitmedi
        for role in (Role.OWNER, Role.ADMIN):                           # işçi kimliği: rol varsayılanları
            await p.ask(side.actor(role=role), a.id, "Taslakla?", draft=off)
            _, meta = probe.agent()[-1]
            assert meta["draft"]["definition"]["guard_enabled"] is False
        assert len(probe.agent()) == calls + 2


async def test_judge_and_complete(probe):
    side, p = probe.side, probe.probe
    assert await p.judge(side.actor(), "Sen bir yargıçsın.", "Cevap doğru mu?") == JUDGE
    assert probe.plain()[-1] == ("judge", "Sen bir yargıçsın.", 0.0, "Cevap doğru mu?")
    assert await p.complete(side.actor(), "strong", "Kısa yaz.", "Merhaba de", 0.3) == "Merhaba!"
    assert probe.plain()[-1] == ("strong", "Kısa yaz.", 0.3, "Merhaba de")
    await _fails(probe.down().judge(side.actor(), "s", "p"), ("assistant_unavailable", 502))
