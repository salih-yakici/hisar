"""inference sözleşme sahtesi: `FakeSpeakerRegistry` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeSpeakerRegistry:
    """`SpeakerRegistry` (gerçeği `OmniSpeakers`): ad → örnek; olmayanı silmek sessiz; `down` ise
    `voice_engine_unavailable` (503)."""

    def __init__(self) -> None:
        self.voices: dict[str, bytes] = {}
        self.down = False

    def _check(self) -> None:
        if self.down:
            raise AppError("voice_engine_unavailable", 503, "Ses modelinin kayıt defterine ulaşılamadı")

    async def names(self):
        self._check()
        return set(self.voices)

    async def upload(self, name, audio, filename, content_type, consent):
        self._check()
        self.voices[name] = audio

    async def delete(self, name):
        self._check()
        self.voices.pop(name, None)
