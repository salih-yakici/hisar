"""Telefon yolu (TEL, ADR-106): Asterisk `chan_websocket` ile Pipecat arasındaki serileştirici ve yolun kapısı.

Asterisk her çağrı için `ws://voice-agent:8700/voice-agent/sip?number=<dahili>` adresine Basic kimlikle bağlanır
(`websocket_client.conf`, `c(slin16)f(json)`). Denetim iletileri JSON metin, medya ikili slin16 (16 kHz, 16 bit, tek
kanal, küçük uçlu; 20 ms = 640 bayt). Kareler gerçek Asterisk 22.12.0'dan yakalandı (V4,
`tests/fixtures/asterisk/`).

- Gelen: `MEDIA_START` (yalnızca `format`, `optimal_frame_size`, `ptime` okunur; kanal adı ve kanal değişkenleri
  okunmaz, loglanmaz — T8), `MEDIA_XOFF` / `MEDIA_XON` (Asterisk'in kuyruğu dolu / boşaldı: ses gönderimi bekler),
  ikili ses → `InputAudioRawFrame`. XON `XOFF_MAX_S` içinde gelmezse santral takılmış sayılır: `HANGUP` gönderilir,
  sonraki ses atılır ve `on_stall` görüşmeyi kapatır (bitiş nedeni `error`).
- Giden: ses → ikili slin16; araya girme → `FLUSH_MEDIA` (Asterisk'in kuyruğundaki söylenmemiş ses atılır); bitiş →
  `HANGUP`. Tarayıcıya giden ileti kareleri (RTVI, koşu olayları) Asterisk'e gönderilmez.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import re
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from loguru import logger
from pipecat.audio.utils import create_stream_resampler
from pipecat.frames.frames import (
    AudioRawFrame,
    CancelFrame,
    EndFrame,
    Frame,
    InputAudioRawFrame,
    InterruptionFrame,
)
from pipecat.processors.frame_processor import FrameProcessorSetup
from pipecat.serializers.base_serializer import FrameSerializer

ASTERISK_RATE = 16_000                      # slin16
ASTERISK_FORMAT = "slin16"
FLUSH_MEDIA = json.dumps({"command": "FLUSH_MEDIA"})
HANGUP = json.dumps({"command": "HANGUP"})
XOFF_MAX_S = 5.0                            # Asterisk'in kuyruğu 18 sn sesle dolar; XON bundan uzun gecikmez
_NUMBER = re.compile(r"[1-9][0-9]{2,14}")   # yalnızca rakam, 3–15 hane, ilk hane 1–9 (CHECK ve dialplan ile aynı)


@dataclass(frozen=True)
class MediaStart:
    """`MEDIA_START`'ın okunan alanları (gerisi okunmaz)."""
    format: str
    frame_size: int
    ptime: int


class AsteriskFrameSerializer(FrameSerializer):
    def __init__(self, xoff_max_s: float = XOFF_MAX_S) -> None:
        super().__init__(FrameSerializer.InputParams(resampler_clear_after_secs=None))
        self._rate, self._xoff_max_s = ASTERISK_RATE, xoff_max_s
        self._in = create_stream_resampler(clear_after_secs=None)
        self._out = create_stream_resampler(clear_after_secs=None)
        self._flowing = asyncio.Event()
        self._flowing.set()
        self._closing = False               # HANGUP gönderildi: ses artık gönderilmez
        self._stall: asyncio.Task | None = None
        self.media: MediaStart | None = None
        self.on_stall: Callable[[], Awaitable[None]] | None = None     # XON gelmedi: görüşmeyi kapatır (session)

    async def setup(self, setup: FrameProcessorSetup) -> None:
        self._rate = setup.audio_in_sample_rate or ASTERISK_RATE

    async def serialize(self, frame: Frame) -> str | bytes | None:
        if isinstance(frame, InterruptionFrame):
            self._flowing.set()             # FLUSH kuyruğu boşaltır; Asterisk XON'u da gönderir
            return FLUSH_MEDIA
        if isinstance(frame, (EndFrame, CancelFrame)):
            self._close()                   # XOFF'ta bekleyen ses bırakılır (atılır), bitiş beklemeye takılmaz
            return HANGUP
        if isinstance(frame, AudioRawFrame):
            return await self._audio(frame)
        return None

    async def _audio(self, frame: AudioRawFrame) -> bytes | str | None:
        if not self._closing and not self._flowing.is_set():
            try:                            # MEDIA_XOFF: Asterisk'in kuyruğu dolu, XON'a kadar gönderme (sınırlı)
                await asyncio.wait_for(self._flowing.wait(), self._xoff_max_s)
            except TimeoutError:
                return self._stalled()
        if self._closing:
            return None
        audio = await self._out.resample(frame.audio, frame.sample_rate, ASTERISK_RATE)
        return audio or None

    def _close(self) -> None:
        self._closing = True
        self._flowing.set()

    def _stalled(self) -> str | None:
        if self._closing:
            return None
        self._close()
        logger.warning("voice.phone_media_stalled")
        if self.on_stall is not None:       # ayrı görev: görüşmeyi kapatmak bu çıkış görevini de iptal eder
            self._stall = asyncio.create_task(self.on_stall())
        return HANGUP

    async def deserialize(self, data: str | bytes) -> Frame | None:
        if isinstance(data, bytes):
            audio = await self._in.resample(data, ASTERISK_RATE, self._rate)
            return InputAudioRawFrame(audio=audio, sample_rate=self._rate, num_channels=1) if audio else None
        try:
            message = json.loads(data)
        except ValueError:
            return None
        event = message.get("event") if isinstance(message, dict) else None
        if event == "MEDIA_START":
            return self._start(message)
        if event == "MEDIA_XOFF":
            self._flowing.clear()
        elif event == "MEDIA_XON":
            self._flowing.set()
        return None

    def _start(self, message: dict) -> Frame | None:
        fmt, size, ptime = message.get("format"), message.get("optimal_frame_size"), message.get("ptime")
        self.media = MediaStart(fmt if isinstance(fmt, str) else "", size if isinstance(size, int) else 0,
                                ptime if isinstance(ptime, int) else 0)
        if self.media.format != ASTERISK_FORMAT:       # dialplan c(slin16) verir; başka biçim çalınamaz
            logger.warning("voice.phone_media_format_unsupported")
            return EndFrame()
        return None


def valid_number(raw: str) -> bool:
    return _NUMBER.fullmatch(raw) is not None


def sip_authorized(header: str | None, user: str, password: str) -> bool:
    """Basic kimlik: parola yapılandırılmamışsa her bağlantı reddedilir (boş parola boş Basic'le eşleşmesin); kullanıcı
    ve parola birlikte, bayt üzerinde sabit süreli karşılaştırılır (T6)."""
    if not password or not user or not header:
        return False
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        decoded = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError):
        return False
    given_user, sep, given_password = decoded.partition(b":")
    user_ok = secrets.compare_digest(given_user, user.encode())
    password_ok = secrets.compare_digest(given_password, password.encode())
    return bool(sep) and user_ok and password_ok
