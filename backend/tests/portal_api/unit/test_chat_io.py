"""Portal sohbet akışı: veri yokken yorum satırı (CAK), erken hata HTTP hatası, istemci kopunca iptal."""
import asyncio
import json

import pytest

from apps.portal_api.api.conversations import chat_io
from hisar_core.errors import AppError
from modules.conversations.contract import ChatAnswer, ChatDelta, ChatQueued

ANSWER = ChatAnswer("Tamam.", (), ())


@pytest.fixture(autouse=True)
def _short(monkeypatch):
    monkeypatch.setattr(chat_io, "SILENCE_S", 0.02)


async def _frames(events) -> list[bytes]:
    return [chunk async for chunk in (await chat_io.sse_response(events)).body_iterator]


async def test_silence_is_filled_before_and_after_the_first_event():
    async def slow():
        await asyncio.sleep(0.07)
        yield ChatDelta("Tamam.")
        await asyncio.sleep(0.07)
        yield ANSWER

    frames = await _frames(slow())
    first = next(i for i, f in enumerate(frames) if f != chat_io.SILENCE)
    assert first >= 1 and chat_io.SILENCE in frames[first + 1:-1]
    assert [json.loads(f[6:])["type"] for f in frames if f != chat_io.SILENCE] == ["delta", "done"]
    assert chat_io.SILENCE.startswith(b":") and chat_io.SILENCE.endswith(b"\n\n")


async def test_steady_stream_has_no_comment_and_queue_reason_only_when_known():
    async def steady():
        yield ChatQueued(2)
        yield ChatQueued(0, "code")
        yield ANSWER

    frames = await _frames(steady())
    assert frames[:2] == [b'data: {"type": "queued", "position": 2}\n\n',
                          b'data: {"type": "queued", "position": 0, "reason": "code"}\n\n']
    assert len(frames) == 3


async def test_early_error_is_raised_late_error_is_an_event():
    async def fails(after):
        await asyncio.sleep(after)
        raise AppError("agent_busy", 429, "meşgul")
        yield

    with pytest.raises(AppError) as e:
        await chat_io.sse_response(fails(0))
    assert e.value.code == "agent_busy"
    frames = await _frames(fails(0.05))
    assert frames[0] == chat_io.SILENCE
    assert json.loads(frames[-1][6:]) == {"type": "error", "code": "agent_busy", "message": "meşgul"}


@pytest.mark.parametrize("while_waiting", [True, False], ids=["beklerken", "yorumda"])
async def test_disconnect_cancels_the_run(while_waiting):
    stopped = asyncio.Event()

    async def endless():
        try:
            yield ChatDelta("Bir ")
            await asyncio.sleep(60)
        finally:
            stopped.set()

    body = (await chat_io.sse_response(endless())).body_iterator
    assert json.loads((await anext(body))[6:])["text"] == "Bir "
    if while_waiting:
        reading = asyncio.ensure_future(anext(body))
        await asyncio.sleep(0)
        reading.cancel()
    else:
        assert await anext(body) == chat_io.SILENCE
        await body.aclose()
    await asyncio.wait_for(stopped.wait(), 1)
