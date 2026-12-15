"""Telefon yolu (TEL, ADR-106): Asterisk serileştiricisi, `/voice-agent/sip` kapısı, telefon bileti ve kayıt kanalı.

Kareler gerçek Asterisk 22.12.0'dan (hisar-asterisk:1, V4): `channel originate WebSocket/voice-agent/c(slin16)f(json)
v(number=1001) application Milliwatt` ile bir sınama çağrısı (ton, içerik yok) yakalayıcı bir WebSocket sunucusuna
düşürüldü. `fixtures/asterisk/control.jsonl` Asterisk'in gönderdiği denetim iletileri (aynen, sırayla: MEDIA_START,
20 sn ses birden gönderilince MEDIA_XOFF, GET_STATUS yanıtı, FLUSH_MEDIA'dan sonra MEDIA_XON, yeniden STATUS);
`media-in.slin16` Asterisk'in ilk on medya karesi (20 ms = 640 bayt). Aynı çağrıda `{"command": "FLUSH_MEDIA"}`
kuyruğu boşalttı (STATUS `queue_length` 973 → 0) ve `{"command": "HANGUP"}` bağlantıyı 1000 ile kapattı."""
import asyncio
import base64
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from loguru import logger
from pipecat.frames.frames import (
    CancelFrame,
    EndFrame,
    InputAudioRawFrame,
    InterruptionFrame,
    OutputAudioRawFrame,
    OutputTransportMessageUrgentFrame,
)
from pipecat.serializers.protobuf import ProtobufFrameSerializer

from agent.asterisk import AsteriskFrameSerializer, MediaStart, sip_authorized, valid_number
from agent.clients import HisarError
from agent.config import Settings
from agent.session import (
    PHONE,
    Ticket,
    call_serializer,
    call_transport,
    finish_call,
    out_rate,
    parse_ticket,
    phone_ticket,
)
from tests.test_agent import TICKET

FIXTURES = Path(__file__).parent / "fixtures" / "asterisk"
CONTROL = FIXTURES.joinpath("control.jsonl").read_text().splitlines()
MEDIA_START, XOFF, STATUS_FULL, XON, STATUS_EMPTY = CONTROL
FRAME = 640
MEDIA = FIXTURES.joinpath("media-in.slin16").read_bytes()
FLUSH_SENT, HANGUP_SENT = '{"command": "FLUSH_MEDIA"}', '{"command": "HANGUP"}'   # V4'te Asterisk'in uyguladığı


async def _serializer(rate: int = 16_000) -> AsteriskFrameSerializer:
    s = AsteriskFrameSerializer()
    await s.setup(SimpleNamespace(audio_in_sample_rate=rate))      # hattın giriş hızı (Pipecat verir)
    return s


async def test_media_start_reads_only_format_and_frame_fields_and_logs_nothing():
    """T8: kanal adı ve kanal değişkenleri okunmaz, saklanmaz, loglanmaz."""
    seen = []
    sink = logger.add(seen.append, level="DEBUG", format="{message}")
    try:
        s = await _serializer()
        assert await s.deserialize(MEDIA_START) is None
    finally:
        logger.remove(sink)
    assert s.media == MediaStart("slin16", FRAME, 20)
    assert seen == []
    channel = json.loads(MEDIA_START)["channel"]
    assert channel not in repr(vars(s)) and "MEDIA_WEBSOCKET" not in repr(vars(s))


async def test_unsupported_media_format_ends_the_call():
    s = await _serializer()
    assert isinstance(await s.deserialize(MEDIA_START.replace('"slin16"', '"ulaw"')), EndFrame)


async def test_asterisk_media_frames_become_input_audio_byte_for_byte():
    s = await _serializer()
    frames = [await s.deserialize(MEDIA[i:i + FRAME]) for i in range(0, len(MEDIA), FRAME)]
    assert all(isinstance(f, InputAudioRawFrame) and f.sample_rate == 16_000 and f.num_channels == 1 for f in frames)
    assert b"".join(f.audio for f in frames) == MEDIA


async def test_output_audio_is_sent_as_binary_slin16():
    s = await _serializer()
    chunk = MEDIA[:FRAME]
    assert await s.serialize(OutputAudioRawFrame(chunk, 16_000, 1)) == chunk
    resampled = await s.serialize(OutputAudioRawFrame(b"\x00\x01" * 4800, 48_000, 1))   # 100 ms 48 kHz
    assert resampled is None or len(resampled) < 3200 + FRAME                             # ≤ 100 ms 16 kHz


async def test_interruption_flushes_and_end_hangs_up_with_the_commands_asterisk_applied():
    s = await _serializer()
    assert await s.serialize(InterruptionFrame()) == FLUSH_SENT
    assert await s.serialize(EndFrame()) == HANGUP_SENT
    assert await s.serialize(CancelFrame()) == HANGUP_SENT


async def test_xoff_holds_audio_until_xon():
    s = await _serializer()
    assert await s.deserialize(XOFF) is None
    send = asyncio.create_task(s.serialize(OutputAudioRawFrame(MEDIA[:FRAME], 16_000, 1)))
    await asyncio.sleep(0.05)
    assert not send.done()
    assert await s.deserialize(STATUS_FULL) is None             # durum yanıtı akışı değiştirmez
    await asyncio.sleep(0.01)
    assert not send.done()
    assert await s.deserialize(XON) is None
    assert await asyncio.wait_for(send, 1) == MEDIA[:FRAME]
    assert await s.deserialize(STATUS_EMPTY) is None


async def test_xoff_without_xon_hangs_up_once_and_ends_the_call():
    """Santral XON göndermezse ses süresiz beklemez: sınırda HANGUP, görüşme kapanır (bitiş nedeni session'da `error`),
    sonraki ses atılır."""
    s = AsteriskFrameSerializer(xoff_max_s=0.05)
    await s.setup(SimpleNamespace(audio_in_sample_rate=16_000))
    ended = asyncio.Event()

    async def on_stall():
        ended.set()

    s.on_stall = on_stall
    await s.deserialize(XOFF)
    assert await asyncio.wait_for(s.serialize(OutputAudioRawFrame(MEDIA[:FRAME], 16_000, 1)), 1) == HANGUP_SENT
    await asyncio.wait_for(ended.wait(), 1)
    assert await s.serialize(OutputAudioRawFrame(MEDIA[:FRAME], 16_000, 1)) is None
    await s.deserialize(XON)
    assert await s.serialize(OutputAudioRawFrame(MEDIA[:FRAME], 16_000, 1)) is None     # kapandı, XON açmaz


async def test_end_during_xoff_hangs_up_at_once_and_drops_held_audio():
    s = await _serializer()
    await s.deserialize(XOFF)
    held = asyncio.create_task(s.serialize(OutputAudioRawFrame(MEDIA[:FRAME], 16_000, 1)))
    await asyncio.sleep(0.02)
    assert await asyncio.wait_for(s.serialize(EndFrame()), 0.5) == HANGUP_SENT          # beklemeye takılmaz
    assert await asyncio.wait_for(held, 0.5) is None


async def test_interruption_releases_held_audio():
    """FLUSH_MEDIA Asterisk'in kuyruğunu boşaltır; bekleyen ses (yeni cevap) gönderilebilir."""
    s = await _serializer()
    await s.deserialize(XOFF)
    send = asyncio.create_task(s.serialize(OutputAudioRawFrame(MEDIA[:FRAME], 16_000, 1)))
    await asyncio.sleep(0.02)
    assert await s.serialize(InterruptionFrame()) == FLUSH_SENT
    assert await asyncio.wait_for(send, 1) == MEDIA[:FRAME]


async def test_browser_messages_and_bad_text_are_not_sent_or_parsed():
    s = await _serializer()
    assert await s.serialize(OutputTransportMessageUrgentFrame(message={"type": "run", "x": 1})) is None
    assert await s.deserialize("{bozuk") is None
    assert await s.deserialize('["MEDIA_XOFF"]') is None
    assert await s.deserialize('{"event":"DTMF_END","digit":"5"}') is None


def _basic(user: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


def test_sip_auth_rejects_without_configured_password_even_for_empty_basic():
    """T6: `secret()` varsayılanı boş; boş parola boş Basic'le eşleşmemeli."""
    for header in (_basic("", ""), _basic("asterisk", ""), "Basic ", "", None):
        assert not sip_authorized(header, "asterisk", "")


def test_sip_auth_compares_user_and_password_together():
    assert sip_authorized(_basic("asterisk", "dogru-parola"), "asterisk", "dogru-parola")
    assert not sip_authorized(_basic("asterisk", "yanlis-parola"), "asterisk", "dogru-parola")
    assert not sip_authorized(_basic("baskasi", "dogru-parola"), "asterisk", "dogru-parola")
    assert not sip_authorized(_basic("", ""), "asterisk", "dogru-parola")                 # boş Basic
    assert not sip_authorized("Basic ", "asterisk", "dogru-parola")
    assert not sip_authorized("Bearer dogru-parola", "asterisk", "dogru-parola")
    assert not sip_authorized("Basic !!!", "asterisk", "dogru-parola")                    # bozuk base64
    assert not sip_authorized("Basic " + base64.b64encode(b"asteriskdogru-parola").decode(), "asterisk",
                              "dogru-parola")                                              # ayraç yok


def test_number_is_digits_three_to_fifteen_not_starting_with_zero():
    for good in ("100", "1001", "905321234567", "1" + "0" * 14):
        assert valid_number(good)
    for bad in ("", "12", "0123", "00905", "+90532", "1" * 16, "12a4", "١٢٣", "123\n", " 123"):
        assert not valid_number(bad)


# --- /voice-agent/sip kapısı (kabulden önce red) -------------------------------------------------------------------

@pytest.fixture
def sip_app(monkeypatch):
    from fastapi.testclient import TestClient

    from agent import main
    calls = []

    async def fake_ticket(_http, _settings, number):
        calls.append(number)
        raise HisarError("not_found", 404)

    monkeypatch.setattr(main, "phone_ticket", fake_ticket)

    def client(password: str) -> TestClient:
        monkeypatch.setattr(main, "SETTINGS", replace(main.SETTINGS, telephony_user="asterisk",
                                                      telephony_password=password))
        return TestClient(main.app)
    return client, calls


def _rejected_before_accept(client, path: str, headers: dict) -> None:
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect) as exc, client.websocket_connect(path, headers=headers):
        pass
    assert exc.value.code == 1008


def test_sip_path_rejects_every_connection_when_password_is_not_configured(sip_app):
    client, calls = sip_app
    with client("") as c:
        for headers in ({}, {"authorization": _basic("asterisk", "")}, {"authorization": _basic("", "")}):
            _rejected_before_accept(c, "/voice-agent/sip?number=1001", headers)
    assert calls == []


def test_sip_path_rejects_wrong_or_empty_basic_and_bad_numbers(sip_app):
    client, calls = sip_app
    with client("dogru-parola") as c:
        for headers in ({}, {"authorization": _basic("asterisk", "yanlis")}, {"authorization": _basic("", "")}):
            _rejected_before_accept(c, "/voice-agent/sip?number=1001", headers)
        ok = {"authorization": _basic("asterisk", "dogru-parola")}
        for number in ("", "0123", "%2B90532", "12", "1" * 16):
            _rejected_before_accept(c, f"/voice-agent/sip?number={number}", ok)
    assert calls == []


def test_sip_path_asks_for_a_phone_ticket_after_accept_and_never_logs_the_number(sip_app):
    from starlette.websockets import WebSocketDisconnect
    client, calls = sip_app
    seen = []
    sink = logger.add(seen.append, level="DEBUG", format="{message}")
    try:
        auth = {"authorization": _basic("asterisk", "dogru-parola")}
        with (client("dogru-parola") as c, c.websocket_connect("/voice-agent/sip?number=905321234567",
                                                               headers=auth) as ws,
              pytest.raises(WebSocketDisconnect) as exc):
            ws.receive_text()
    finally:
        logger.remove(sink)
    assert calls == ["905321234567"] and exc.value.code == 4401
    assert seen and not any("905321234567" in str(m) for m in seen)


# --- telefon bileti ve görüşme -------------------------------------------------------------------------------------

async def test_phone_ticket_comes_from_portal_with_the_service_token():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(url=str(request.url), token=request.headers.get("x-hisar-service-token"),
                    body=json.loads(request.content))
        return httpx.Response(200, json={**TICKET, "channel": "phone", "renew": "olmamali"})

    settings = replace(Settings(), portal_url="http://portal/", portal_token="svc")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        ticket = await phone_ticket(http, settings, "1001")
    assert seen == {"url": "http://portal/voice/agent/phone-sessions", "token": "svc", "body": {"number": "1001"}}
    assert ticket.channel == PHONE and ticket.renew is None and ticket.assistant == "destek"


async def test_phone_ticket_refusal_carries_the_code():
    def handler(_request):
        return httpx.Response(429, json={"error": {"code": "rate_limited", "message": "x"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(HisarError) as exc:
            await phone_ticket(http, Settings(), "1001")
    assert (exc.value.code, exc.value.status) == ("rate_limited", 429)


def test_browser_ticket_stays_browser_even_if_the_body_says_phone():
    assert parse_ticket(json.dumps({**TICKET, "channel": "phone"})).channel == "browser"


def test_phone_call_uses_the_asterisk_serializer_at_16_khz():
    settings, browser = Settings(), parse_ticket(json.dumps(TICKET))
    phone = replace(browser, channel=PHONE)
    assert isinstance(call_serializer(phone), AsteriskFrameSerializer)
    assert isinstance(call_serializer(browser), ProtobufFrameSerializer)
    serializer = call_serializer(phone)
    assert call_transport(object(), phone, settings, serializer)._params.serializer is serializer
    assert (out_rate(phone, settings), out_rate(browser, settings)) == (16_000, settings.sample_rate_out)


class _Recorder:
    def __init__(self):
        self.summaries = []

    async def record_call(self, summary):
        self.summaries.append(summary)


async def test_call_record_carries_channel_phone_only_for_phone():
    from agent.services import CallStats
    browser: Ticket = parse_ticket(json.dumps(TICKET))
    for ticket, expected in ((replace(browser, channel=PHONE), "phone"), (browser, None)):
        client = _Recorder()
        await finish_call(client, ticket, CallStats(), None, 0.0, "client_left")
        assert client.summaries[0].get("channel") == expected
