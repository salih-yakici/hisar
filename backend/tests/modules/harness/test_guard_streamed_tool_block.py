"""Akışlı cevapta araç argümanının engeli (KS adım 7, TL kararı madde 14; LiteLLM 1.103.4 denemesi
`scratchpad/ks7b-exp`): geçit araç çağrısı parçalarını engel kararından önce ham iletir (`tool_only`), akış sonunda
koruma servisinin ENGEL kararıyla `{"error": {"message": "Content blocked: <ETİKET>"}}` çerçevesi gelir; `finish_reason`
ve `[DONE]` gelmez. Harness araç çağrısını yalnızca akış hatasız bitince verir: koşu `content_blocked` ile biter, araç
çalışmaz, argüman kullanıcıya akmaz. Akış biçimi denemede ölçülen baytlardır."""
import json
from uuid import uuid4

import httpx
import pytest
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from hisar_core.errors import AppError
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain.caller import CallerKey
from modules.harness.services.gateway_model import GatewayChatModel

ARGS = '{"tckn": "10000000146", "not": "kayit"}'
_BASE = {"id": "c1", "created": 1, "model": "fake", "object": "chat.completion.chunk"}


def _event(payload: dict) -> bytes:
    return b"data: " + json.dumps(payload).encode() + b"\n\n"


def _tool_delta(call: dict) -> bytes:
    return _event({**_BASE, "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "type": "function", **call}]}}]})


MEASURED = [                                       # LiteLLM 1.103.4, `incremental_diff`, koruma servisi BLOCKED
    _tool_delta({"id": "call_1", "function": {"arguments": "", "name": "kayit"}}),
    _tool_delta({"function": {"arguments": ARGS[:12]}}),
    _tool_delta({"function": {"arguments": ARGS[12:]}}),
    _event({"error": {"message": "Content blocked: TCKN", "type": "None", "param": "None", "code": "400"}}),
]


PASSED = [*MEASURED[:3], _event({**_BASE, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}),
          b"data: [DONE]\n\n"]                    # engelsiz akış (karşılaştırma): araç çağrısı verilir


class _Stream(httpx.AsyncByteStream):
    def __init__(self, parts: list[bytes]) -> None:
        self._parts = parts

    async def __aiter__(self):
        for part in self._parts:
            yield part


def _model(parts: list[bytes] = MEASURED) -> GatewayChatModel:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=_Stream(parts))
    client = httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://litellm")
    return GatewayChatModel(gateway=LiteLLMGateway(client), caller=CallerKey("sk-test", uuid4(), None),
                            model_name="fake")


async def test_streamed_tool_call_is_not_yielded_before_the_block_frame():
    pieces = []
    with pytest.raises(AppError) as e:
        async for piece in _model()._astream([HumanMessage("kaydet")]):
            pieces.append(piece)
    assert e.value.code == "content_blocked" and e.value.message.endswith("(TCKN)")
    assert all(not p.message.tool_call_chunks for p in pieces)            # araç çağrısı hiç verilmedi
    passed = [p async for p in _model(PASSED)._astream([HumanMessage("kaydet")])]
    assert [c["args"] for p in passed for c in p.message.tool_call_chunks] == [ARGS]


async def test_agent_does_not_run_the_tool_when_the_stream_is_blocked():
    ran: list[dict] = []

    @tool
    def kayit(tckn: str, not_: str = "") -> str:
        """Kayıt aracı (sahte)."""
        ran.append({"tckn": tckn})
        return "tamam"

    agent = create_agent(_model(), tools=[kayit])
    with pytest.raises(AppError) as e:
        async for _ in agent.astream({"messages": [HumanMessage("kaydet")]}, stream_mode="messages"):
            pass
    assert e.value.code == "content_blocked" and ran == []
