"""VoxCPM2 seslendirme bağdaştırıcısı (ADR-088; geçit: inference `AudioGateway`)."""
from __future__ import annotations

from modules.inference.contract import AudioGateway, AudioStream
from modules.voice.contract import SpeechRequest


class VoxCpmSynthesizer:
    """VoxCPM2 (vLLM-Omni): ses adı modelin kayıt defterinden (hazır / yüklenen), 48 kHz."""
    family = "voxcpm"
    formats = ("wav", "pcm", "flac", "mp3", "opus")

    def __init__(self, gateway: AudioGateway, model: str) -> None:
        self._gateway, self._model = gateway, model

    async def synthesize(self, key: str, request: SpeechRequest, engine_voice: str) -> AudioStream:
        body = {"input": request.text, "voice": engine_voice, "response_format": request.response_format,
                "speed": request.speed}
        if request.instructions:           # LiteLLM iletir; VoxCPM2'nin okuyup okumadığı belgeli değil (deneme)
            body["instructions"] = request.instructions
        return await self._gateway.speech(key, self._model, body)
