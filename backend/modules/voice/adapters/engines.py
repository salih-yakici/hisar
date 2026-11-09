"""SpeechEngine bağdaştırıcıları (ADR-088): model ailesi → geçit çağrısı. Aile `models.toml` `family` alanından;
yeni aile = bir sınıf + kayıt defterine bir satır. Çağrılar inference'ın `AudioGateway`'inden (LiteLLM)."""
from __future__ import annotations

from modules.inference.contract import AudioGateway, AudioStream, ModelCatalog
from modules.voice.contract import SpeechRequest, Transcript, TranscriptionRequest
from modules.voice.ports import Synthesizer, Transcriber


class WhisperTranscriber:
    """Whisper (vLLM v0.30, OpenAI uyumlu transkripsiyon): dil, ipucu metni. vLLM srt / vtt'yi reddeder; verbose_json
    her zaman segment zamanlarıyla döner (avg_logprob dahil), kelime zamanı yok — `timestamp_granularities`
    iletilmez."""
    family = "whisper"
    formats = ("json", "text", "verbose_json")
    granularities = ("segment",)

    def __init__(self, gateway: AudioGateway, model: str) -> None:
        self._gateway, self._model = gateway, model

    async def transcribe(self, key: str, request: TranscriptionRequest) -> Transcript:
        fields: dict[str, str | list[str]] = {"response_format": request.response_format}
        if request.language:
            fields["language"] = request.language
        if request.prompt:
            fields["prompt"] = request.prompt
        if request.temperature is not None:
            fields["temperature"] = str(request.temperature)
        body, media_type = await self._gateway.transcribe(key, self._model, request.audio, request.filename,
                                                          request.content_type, fields)
        return Transcript(body, media_type)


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


TRANSCRIBERS: dict[str, type] = {"whisper": WhisperTranscriber}
SYNTHESIZERS: dict[str, type] = {"voxcpm": VoxCpmSynthesizer}


def build_engines(catalog: ModelCatalog, gateway: AudioGateway) -> tuple[Transcriber | None, Synthesizer | None]:
    """Rol yoksa (yerel) None → uç kapalı. Bilinmeyen aile yapılandırma hatası: süreç açılmaz."""
    return (_engine(catalog, gateway, "stt", TRANSCRIBERS), _engine(catalog, gateway, "tts", SYNTHESIZERS))


def _engine(catalog: ModelCatalog, gateway: AudioGateway, role: str, registry: dict[str, type]):
    if not catalog.has(role):
        return None
    family = catalog.model(role).spec["family"]
    if family not in registry:
        raise RuntimeError(f"{role} rolünün ailesi '{family}' için bağdaştırıcı yok (voice/adapters/engines.py)")
    return registry[family](gateway, catalog.name(role))
