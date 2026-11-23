"""inference sözleşme sahtesi: `FakeAudioGateway` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

import json

from hisar_core.errors import AppError
from modules.inference.contract import AudioStream


def key_check(keys: set[str] | None, key: str, code: str, message: str) -> None:
    """LiteLLM: tanınmayan / modele izni olmayan anahtar 401 / 403 → sözleşmenin izin hatası."""
    if keys is not None and key not in keys:
        raise AppError(code, 403, message)


class FakeAudioGateway:
    """`AudioGateway` (gerçeği `LiteLLMAudio`): transkripsiyon `response_format`'a göre (json / verbose_json gövdesi
    `text` alanlı, text / srt / vtt düz metin), seslendirme `audio/wav` akışı. `keys` verilirse yalnızca onlar geçer
    (`voice_model_not_allowed` 403); `down` ise `gateway_unavailable` (502). Son çağrılar `stt` / `tts`'te (çağrı
    yoksa öznitelik yok)."""

    def __init__(self, text: str = "merhaba", keys: set[str] | None = None, down: bool = False) -> None:
        self.text, self.keys, self.down = text, keys, down       # `stt` / `tts` yalnızca çağrılınca kurulur

    def _check(self, key: str) -> None:
        if self.down:
            raise AppError("gateway_unavailable", 502, "Model geçidi yanıt vermiyor")
        key_check(self.keys, key, "voice_model_not_allowed", "Bu anahtarın ses modeline erişim izni yok")

    async def transcribe(self, key, model, audio, filename, content_type, fields):
        self._check(key)
        self.stt = (key, model, filename, dict(fields))
        fmt = fields.get("response_format", "json")
        if fmt in ("text", "srt", "vtt"):
            return self.text.encode(), "text/plain; charset=utf-8"
        return json.dumps({"text": self.text}).encode(), "application/json"

    async def speech(self, key, model, body):
        self._check(key)
        self.tts = (key, model, dict(body))

        async def chunks():
            yield b"RIFF"

        async def close():
            pass
        return AudioStream("audio/wav", chunks(), close)
