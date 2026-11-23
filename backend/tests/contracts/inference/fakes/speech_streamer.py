"""inference sözleşme sahtesi: `FakeSpeechStreamer` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeSpeechStreamer:
    """`SpeechStreamer` (gerçeği `OmniSpeechStream`): verilen PCM parçaları sırayla; `down` ise ilk parçadan önce
    `speech_unavailable` (503). Çağrılar `calls`'ta: (metin, ses, hız)."""

    def __init__(self, *parts: bytes, rate: int = 1000, down: bool = False) -> None:
        self.parts, self.rate, self.down, self.calls = parts, rate, down, []

    async def stream(self, text, voice, speed=None):
        self.calls.append((text, voice, speed))
        if self.down:
            raise AppError("speech_unavailable", 503, "Ses modeline ulaşılamadı; biraz sonra tekrar dene")
        for p in self.parts:
            yield p
