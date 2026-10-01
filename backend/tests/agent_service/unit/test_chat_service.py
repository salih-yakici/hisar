"""ChatService: yönlendirme kararları, HTTP ve LiteLLM olmadan."""
import uuid
from collections.abc import AsyncIterator

import pytest

from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import Completion, Stream
from agent_service.services.chat_service import ChatService, assistant_not_available
from hisar_core.errors import AppError

CALLER = CallerKey(key="sk-acme", tenant_id=uuid.uuid4(), alias="acme")


class FakeModelGateway:
    """ModelGateway port'unun sahtesi: hangi anahtarla ne çağrıldığını kaydeder."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, CallerKey, dict]] = []

    async def complete(self, caller: CallerKey, body: dict) -> dict:
        self.calls.append(("complete", caller, body))
        return {"choices": [{"message": {"content": "Ankara"}}]}

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        self.calls.append(("stream", caller, body))

        async def chunks():
            yield b"data: [DONE]\n\n"

        return chunks()


@pytest.fixture
def models():
    return FakeModelGateway()


@pytest.fixture
def chat(models):
    service = ChatService(models)
    service.register_prefix("assistant:", assistant_not_available)
    return service


async def test_plain_model_passes_through_with_caller(chat, models):
    outcome = await chat.run(CALLER, {"model": "strong", "messages": []})
    assert isinstance(outcome, Completion)
    assert models.calls == [("complete", CALLER, {"model": "strong", "messages": []})]


async def test_stream_flag_selects_stream(chat, models):
    outcome = await chat.run(CALLER, {"model": "medium", "stream": True})
    assert isinstance(outcome, Stream)
    assert [c async for c in outcome.chunks] == [b"data: [DONE]\n\n"]
    assert models.calls[0][0] == "stream"


async def test_assistant_prefix_never_reaches_model(chat, models):
    with pytest.raises(AppError) as exc:
        await chat.run(CALLER, {"model": "assistant:sozlesme"})
    assert exc.value.code == "assistant_not_found"
    assert models.calls == []


async def test_new_route_is_a_registration_not_a_code_change(chat, models):
    """O ilkesi: yeni tür kayıtla eklenir; ChatService gövdesi değişmez."""
    seen = []

    async def runner(caller, body):
        seen.append((caller, body["model"]))
        return Completion({"ok": True})

    chat.register_prefix("tool:", runner)
    outcome = await chat.run(CALLER, {"model": "tool:hesap"})
    assert outcome == Completion({"ok": True})
    assert seen == [(CALLER, "tool:hesap")]
    assert models.calls == []
