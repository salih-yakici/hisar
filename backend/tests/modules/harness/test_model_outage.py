"""Kesinti hataları ve yedek model (AHD adım 2b): tür yalnız `gateway_unavailable` ve `model_timeout`'ta değişir, dışarı
aynı kod / durum / ayrıntı çıkar; yedek açıkken planlayıcı ve özet çıplak modelin kopyasıyla koşar."""
import asyncio
import json
import uuid
from dataclasses import replace

import httpx
import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import Completion, Stream
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.studio.contract import Definition, PlanMode
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    outage,
    tool_call,
)
from tests.modules.harness.test_image_calls import SUMMARY_MARK, studio
from tests.modules.harness.test_mcp_write import API, PORTAL
from tests.modules.harness.test_runs import service

CALLER = CallerKey(key="sk-acme", tenant_id=uuid.uuid4(), alias="acme")
HIGH = ReasoningEffort.HIGH
CALL = {"model": "m", "messages": []}


def refuse(status, body=None):
    return lambda request: httpx.Response(status, json=body or {"error": {"message": "x"}})


def unreachable(request):
    raise httpx.ConnectError("kapalı")


def silent(request):
    raise httpx.ReadTimeout("süre")


def broken_stream(request):
    async def body():
        yield b'data: {"error": {"message": "ic hata"}}\n\n'
    return httpx.Response(200, content=body())


async def _failure(handler, stream):
    async with httpx.AsyncClient(base_url="http://litellm", transport=httpx.MockTransport(handler)) as client:
        gateway = LiteLLMGateway(client)
        with pytest.raises(AppError) as e:
            if stream:
                _ = [c async for c in await gateway.stream_chat(CALLER, CALL)]
            else:
                await gateway.complete(CALLER, CALL)
    return e.value


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("handler,code,status", [
    (unreachable, "gateway_unavailable", 502), (refuse(500), "gateway_unavailable", 502), (silent, "model_timeout", 504)])
async def test_outages_have_their_own_type_with_the_same_code_and_status(handler, code, status, stream):
    error = await _failure(handler, stream)
    assert (error.code, error.status) == (code, status) and isinstance(error, LiteLLMGateway.outages)


async def test_a_stream_cut_midway_is_an_outage():
    error = await _failure(broken_stream, True)
    assert error.code == "gateway_unavailable" and isinstance(error, LiteLLMGateway.outages)


def _sse(text):
    return b"data: " + json.dumps({"choices": [{"index": 0, "delta": {"content": text}}]}).encode() + b"\n\n"


def _breaking(asked, head, end):
    """Asıl modelin 200'lü akışı `head`'den sonra `end()` ile biter; yedek cevabı tam verir."""
    def handler(request):
        asked.append(json.loads(request.content)["model"])

        async def body():
            if asked[-1] == "hisar-yedek":
                yield _sse("Yedekten.") + b"data: [DONE]\n\n"
                return
            for part in head:
                yield part
            await end()
        return httpx.Response(200, content=body())
    return handler


@pytest.mark.parametrize("head", [(), (_sse("Yarım "), _sse("metin"))])
@pytest.mark.parametrize("error,code", [(httpx.ReadTimeout("süre"), "model_timeout"),
                                        (httpx.RemoteProtocolError("koptu"), "gateway_unavailable")])
async def test_a_connection_lost_while_reading_the_stream_goes_to_the_fallback(head, error, code):
    """200 başlığından sonra susan ya da kopan bağlantı da kesintidir: yedek bir kez denenir, son cevap onunkidir."""
    async def lose():
        raise error
    assert isinstance(failure := await _failure(_breaking([], head, lose), True), LiteLLMGateway.outages)
    assert failure.code == code
    asked = []
    async with httpx.AsyncClient(base_url="http://litellm",
                                 transport=httpx.MockTransport(_breaking(asked, head, lose))) as client:
        out = await _runner(LiteLLMGateway(client), Definition("strong", "S", (), 0.1)).handle(PORTAL, {
            "model": "assistant:analist", "stream": True, "messages": [{"role": "user", "content": "Kaç gün?"}]})
        raw = b"".join([c async for c in out.chunks]).decode()
    events = [json.loads(line[6:]) for line in raw.splitlines() if line.startswith("data: {")]
    assert asked == ["hisar-strong", "hisar-yedek"] and not any("error" in e for e in events)
    assert events[-1]["metadata"]["answer"] == "Yedekten."


async def test_a_cancelled_client_is_not_an_outage():
    """İstemcinin iptali kesinti türüne çevrilmez, olduğu gibi yükselir (yedek yalnız kesinti türünde denenir)."""
    asked, reading = [], asyncio.Event()

    async def hang():
        reading.set()
        await asyncio.sleep(3600)
    async with httpx.AsyncClient(base_url="http://litellm",
                                 transport=httpx.MockTransport(_breaking(asked, (_sse("Yarım "),), hang))) as client:
        async def read():
            return [c async for c in await LiteLLMGateway(client).stream_chat(CALLER, CALL)]
        task = asyncio.create_task(read())
        await reading.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert asked == ["m"]


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("status", [400, 401, 403, 429])
async def test_other_refusals_are_not_outages(status, stream):
    assert type(await _failure(refuse(status), stream)) is AppError


def _runner(model, definition, **limits):
    return AgentRunner(model, Limits(agent_fallback_enabled=1, **limits), Search(), Library(), ConcurrencyGate(),
                       Store(studio("analist", definition)), checkpoints=checkpoints_of(None),
                       model_context=lambda role: 16384, model_name=lambda role: f"hisar-{role}",
                       model_fallback=lambda role: "hisar-yedek",
                       model_reasoning=lambda role: ReasoningSpec((ReasoningEffort.NONE, HIGH), ReasoningEffort.NONE, HIGH))


def _bodies(model):
    return [b for _, b in model.calls]


async def test_planner_runs_on_strong_while_a_fallback_is_configured():
    """Sarılı modelin kopyası değişikliği sessizce yok sayardı: planlayıcı `strong` yerine asistanın modeline giderdi."""
    definition = Definition("medium", "Sen analistsin.", (), 0.1, plan_mode=PlanMode.ALWAYS, reasoning_effort=HIGH)
    draft = tool_call("PlanDraft", {"goal": "Rapor", "steps": [{"content": "Oku", "skill": "general"}],
                                    "assumptions": [], "questions": []}, cid="pd")
    done = tool_call("SubTaskResult", {"summary": "Tamam", "findings": [], "files": [], "status": "done"}, cid="sr")
    model = ScriptedModel(draft, outage(), done, answer("Bitti."))
    out = await _runner(model, definition).handle(PORTAL, {
        "model": "assistant:analist", "messages": [{"role": "user", "content": "Rapor hazırla"}]})
    assert out.body["choices"][0]["message"]["content"] == "Bitti."
    # Adımın tipli çıktısı (ToolStrategy) yedeğe de araç olarak bağlanır
    assert [b["model"] for b in _bodies(model)] == ["hisar-strong", "hisar-medium", "hisar-yedek", "hisar-medium"]
    assert "SubTaskResult" in [t["function"]["name"] for t in _bodies(model)[2]["tools"]]


async def test_summary_does_not_think_while_a_fallback_is_configured():
    history = [{"role": r, "content": f"eski {i} " + "x" * 400} for i in range(6) for r in ("user", "assistant")]
    model = ScriptedModel(answer("## ÖZET\nEski konuşma."), outage(), answer("Yedekten."))
    await _runner(model, Definition("strong", "S", (), 0.1, reasoning_effort=HIGH), context_summary_trigger_pct=10,
                  context_summary_keep_pct=10).handle(replace(PORTAL, purpose="api"), {
        "model": "assistant:analist", "messages": [*history, {"role": "user", "content": "Kaç gün?"}]})
    summary, main, backup = _bodies(model)
    assert SUMMARY_MARK in summary["messages"][-1]["content"] and summary["model"] == "hisar-strong"
    assert [b.get("reasoning_effort") for b in (summary, main, backup)] == [None, "high", None]


# --- çalıştırma API'si ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("stream", [False, True])
async def test_empty_final_answer_is_stored_empty_even_if_half_text_was_streamed(stream):
    """Dosyası olan koşu boş cevapla geçerli biter: akışta giden yarım metin çalıştırmanın çıktısı olmaz."""
    meta = {"files": [{"id": "f1"}]}

    async def handle(caller, body, **kw):
        if not stream:
            return Completion({"choices": [{"message": {"content": ""}}], "metadata": meta})

        async def chunks():
            yield b'data: ' + json.dumps({"choices": [{"delta": {"content": "Yarım"}}]}).encode() + b"\n\n"
            yield b'data: ' + json.dumps({"choices": [{"delta": {}}], "metadata": meta | {"answer": ""}}).encode() + b"\n\n"
        return Stream(chunks())

    svc = service(handle)
    out = await svc.start(API, {"model": "assistant:x", "input": "rapor", "stream": stream})
    if stream:
        _ = [c async for c in out.chunks]
    (run,) = svc._store.rows.values()
    assert run.status == "completed" and run.output["text"] == "" and run.output["files"] == [{"id": "f1"}]
