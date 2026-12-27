"""SpeechEngine bağdaştırıcıları (ADR-088): model ailesi → geçit çağrısı. Aile `models.toml` `family` alanından;
yeni aile = bir sınıf + kayıt defterine bir satır. Çağrılar inference'ın `AudioGateway`'inden (LiteLLM)."""
from __future__ import annotations

from modules.inference.contract import AudioGateway, ModelCatalog
from modules.voice.adapters.voxcpm_synthesizer import VoxCpmSynthesizer
from modules.voice.adapters.whisper_transcriber import WhisperTranscriber
from modules.voice.ports import Synthesizer, Transcriber

TRANSCRIBERS: dict[str, type] = {"whisper": WhisperTranscriber}
SYNTHESIZERS: dict[str, type] = {"voxcpm": VoxCpmSynthesizer}


def build_engines(catalog: ModelCatalog, gateway: AudioGateway) -> tuple[Transcriber | None, Synthesizer | None]:
    """Rol yoksa (yerel) None → uç kapalı. Bilinmeyen aile yapılandırma hatası: süreç açılmaz."""
    return (_engine(catalog, gateway, "stt", TRANSCRIBERS), _engine(catalog, gateway, "tts", SYNTHESIZERS))


def tts_family(catalog: ModelCatalog) -> str | None:
    """Seslendirme rolünün ailesi; rol yoksa None (hazır ses bilgisi, GSS Y9)."""
    return _family(catalog, "tts")


def _family(catalog: ModelCatalog, role: str) -> str | None:
    return catalog.model(role).spec["family"] if catalog.has(role) else None


def _engine(catalog: ModelCatalog, gateway: AudioGateway, role: str, registry: dict[str, type]):
    family = _family(catalog, role)
    if family is None:
        return None
    if family not in registry:
        raise RuntimeError(f"{role} rolünün ailesi '{family}' için bağdaştırıcı yok (voice/adapters/engines.py)")
    return registry[family](gateway, catalog.name(role))
