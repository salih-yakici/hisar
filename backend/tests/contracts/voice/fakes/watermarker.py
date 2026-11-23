"""voice sözleşme sahtesi: `FakeWatermarker` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

MEDIA = {"wav": "audio/wav", "flac": "audio/flac", "mp3": "audio/mpeg", "opus": "audio/ogg", "pcm": "audio/pcm"}


class FakeWatermarker:
    """Filigran servisinin sahtesi: sesi değiştirmez, çağrıyı kaydeder; okuma sonucu testten verilir."""

    def __init__(self, reading=None, fail=None):
        self.embedded: list = []                 # (ses, kod, biçim)
        self.reading, self.fail = reading, fail

    async def embed(self, audio, code, response_format):
        from modules.voice.ports import Marked
        if self.fail:
            raise self.fail
        self.embedded.append((audio, code, response_format))
        return Marked(audio, MEDIA[response_format], 1500)

    async def embed_pcm(self, pcm, code, rate):
        if self.fail:
            raise self.fail
        self.embedded.append((pcm, code, f"pcm@{rate}"))
        return pcm

    async def read(self, audio):
        if self.fail:
            raise self.fail
        return self.reading
