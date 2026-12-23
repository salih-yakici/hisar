"""harness `Runs` (ANAYASA §9 sözleşme testi; HS adım 4c). Aynı testler sahteye ve HTTP uygulamasına (`langgraph_sdk`
istemcisi → agent-service'in Agent Protocol uçları, ASGI üzerinden; koşucu yerine ortak senaryo).

Kullanıcı tarafı — portal (sohbet, gömme, değerlendirme) şuna dayanır:
- `wait` son durumu verir: cevap iletisi (`messages[-1].content`), Hisar ayrıntısı (`hisar`), kullanım (`usage`);
- `stream` sırayla: `metadata`, metin parçaları (`messages`; birleşimi cevap), adımlar (`custom`), `values` (wait ile
  aynı son durum), `end`; akış ortasındaki hata `error` parçasıdır (`data.error` = kod);
- koşu başlamadan hata `AppError` (kodu ve durumu agent-service'inki); bilinmeyen asistan `assistant_not_found`;
- bağlam (`context`) koşucuya aynen ulaşır; onay kararı LangGraph'ın devam biçimiyle (`command.resume`).
"""
import uuid

import httpx
import pytest
from fastapi import Request

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import get_chat_service
from apps.agent_service.main import create_app
from hisar_core.errors import AppError
from modules.harness.adapters.http_runs import HttpRuns
from modules.harness.contract import Runs
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import Completion, Stream
from modules.harness.domain.run_stream import AgentProtocolParts
from modules.harness.services.chat_service import ChatService
from tests.agent_service.fakes import FakeTenantLimits
from tests.contracts.harness.fakes import FakeRuns, scene

TENANT = uuid.uuid4()
CALLERS = {"sk-portal": CallerKey("sk-portal", TENANT, "portal", purpose="portal-chat", user="u-1"),
           "sk-api": CallerKey("sk-api", TENANT, "api")}
ASK = [{"role": "user", "content": "izin"}]
CONTEXT = {"hisar_channel": "eval", "hisar_workspace": str(uuid.uuid4())}


async def _scripted(caller, body, *, protocol):
    """agent-service'te koşucunun yerine: senaryo, gerçek kodlayıcıyla Agent Protocol akışına."""
    assert protocol == "agent"
    meta = dict(body["metadata"])
    action = meta.pop("hisar_action", None)
    command = {"resume": {"action_id": action["id"], "decision": action["decision"]}} if action else None
    s = scene(body["messages"], meta, command)
    if s.fail is not None:
        raise s.fail
    completion = {"choices": [{"message": {"content": s.answer}}], "metadata": s.hisar, "usage": s.usage}
    if not body["stream"]:
        if s.break_error is not None:
            raise s.break_error
        return Completion(completion)
    parts = AgentProtocolParts()

    async def chunks():
        yield parts.start()
        for i, d in enumerate(s.deltas):
            if s.break_after is not None and i == s.break_after:
                break
            yield parts.delta(d)
        if s.break_error is not None:
            yield parts.error({"code": s.break_error.code, "message": s.break_error.message})
            yield parts.end()
            return
        for step in s.steps:
            yield parts.step(step)
        yield parts.done(completion, s.answer)
        yield parts.end()

    return Stream(chunks())


async def _caller(request: Request):
    key = request.headers.get("authorization", "").removeprefix("Bearer ")
    return CALLERS[key]


@pytest.fixture(params=["sahte", "http"])
async def runs(request):
    if request.param == "sahte":
        yield FakeRuns()
        return
    app = create_app()
    chat = ChatService(None, FakeTenantLimits())
    chat.register_prefix("assistant:", _scripted)
    app.dependency_overrides[get_caller] = _caller
    app.dependency_overrides[get_chat_service] = lambda: chat
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http:
        yield HttpRuns(http)


async def test_wait_returns_final_values(runs):
    r: Runs = runs
    out = await r.wait("sk-portal", "assistant:ik", ASK, CONTEXT)
    assert out["messages"][-1]["content"] == "Merhaba!"
    assert out["hisar"]["steps"][0]["tool"] == "search_documents" and out["hisar"]["sources"] == []
    assert out["hisar"]["context_keys"] == sorted(CONTEXT)                  # bağlam koşucuya ulaştı
    assert out["usage"] == {"prompt_tokens": 3, "completion_tokens": 2}


async def test_project_context_reaches_the_runner(runs):
    """KPA (ADR-110): portal genel sohbetinin proje talimatı bağlamla (`hisar_project`) koşucuya ulaşır; okuma kuralı
    (yalnızca portal sohbet anahtarı + portal kanalı + genel hedef) harness'ta, `test_project_instructions`."""
    context = {"hisar_project": {"instructions": "Tablo ile cevap ver.", "shared": True}}
    out = await runs.wait("sk-portal", "assistant:general-assistant", ASK, context)
    assert out["hisar"]["context_keys"] == sorted(context)


async def test_stream_parts_in_order_and_values_match_wait(runs):
    parts = [p async for p in runs.stream("sk-portal", "assistant:ik", ASK, CONTEXT)]
    events = [p.event for p in parts]
    assert events[0] == "metadata" and events[-1] == "end" and events[-2] == "values"
    text = "".join(p.data[0]["content"] for p in parts if p.event == "messages")
    assert text == "Merhaba!"
    assert [p.data["tool"] for p in parts if p.event == "custom"] == ["search_documents"]
    assert parts[-2].data == await runs.wait("sk-portal", "assistant:ik", ASK, CONTEXT)


async def test_resume_with_command(runs):
    cmd = {"resume": {"action_id": "a-1", "decision": "approve"}}
    out = await runs.wait("sk-portal", "assistant:ik", ASK, {}, cmd)
    assert out["hisar"]["action"] == {"id": "a-1", "status": "approved"}
    parts = [p async for p in runs.stream("sk-portal", "assistant:ik", ASK, {}, cmd | {"resume": {
        "action_id": "a-2", "decision": "reject"}})]
    assert parts[-2].data["hisar"]["action"] == {"id": "a-2", "status": "rejected"}


async def test_errors_before_start_are_app_errors(runs):
    busy = [{"role": "user", "content": "meşgul"}]
    for call in (lambda: runs.wait("sk-portal", "assistant:ik", busy, {}),
                 lambda: _drain(runs.stream("sk-portal", "assistant:ik", busy, {}))):
        with pytest.raises(AppError) as e:
            await call()
        assert (e.value.code, e.value.status) == ("agent_busy", 429)
    with pytest.raises(AppError) as e:
        await runs.wait("sk-portal", "strong", ASK, {})                       # düz model ajan koşusu değil
    assert e.value.code == "assistant_not_found"


async def test_mid_stream_error_is_an_error_part(runs):
    parts = [p async for p in runs.stream("sk-portal", "assistant:ik", [{"role": "user", "content": "yarıda"}], {})]
    errors = [p for p in parts if p.event == "error"]
    assert len(errors) == 1 and errors[0].data["error"] == "model_timeout"
    assert "values" not in [p.event for p in parts]


async def _drain(stream):
    return [p async for p in stream]


async def test_http_endpoints_are_internal_only():
    """Sağlayıcı tarafı: Agent Protocol uçları müşteri API'si değil — API anahtarı 404."""
    app = create_app()
    chat = ChatService(None, FakeTenantLimits())
    chat.register_prefix("assistant:", _scripted)
    app.dependency_overrides[get_caller] = _caller
    app.dependency_overrides[get_chat_service] = lambda: chat
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http:
        with pytest.raises(AppError) as e:
            await HttpRuns(http).wait("sk-api", "assistant:ik", ASK, {})
    assert (e.value.code, e.value.status) == ("not_found", 404)
