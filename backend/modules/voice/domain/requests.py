"""Ses isteklerinin doğrulaması (ADR-088): biçim, ses, hız ve kurum kısıtları. Saf."""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.voice.contract import TIMESTAMP_GRANULARITIES, SpeechRequest, TranscriptionRequest

SPEED_RANGE = (0.25, 4.0)            # OpenAI uyumlu aralık
PROMPT_MAX_CHARS = 1000              # Whisper ipucu metni (~224 token sınırının güvenli tarafı)
LANGUAGE_MAX = 8


def check_transcription(request: TranscriptionRequest, formats: tuple[str, ...], max_bytes: int,
                        granularities: tuple[str, ...] = TIMESTAMP_GRANULARITIES) -> None:
    if not request.audio:
        raise AppError("validation_error", 422, "Ses dosyası boş")
    if len(request.audio) > max_bytes:
        raise AppError("audio_too_large", 413, f"Ses dosyası en fazla {max_bytes} bayt")
    if request.response_format not in formats:
        raise AppError("validation_error", 422, f"response_format {', '.join(formats)} olmalı")
    if request.timestamps and (request.response_format != "verbose_json"
                               or any(t not in granularities for t in request.timestamps)):
        raise AppError("validation_error", 422,
                       f"timestamp_granularities yalnızca verbose_json ile: {', '.join(granularities)}")
    if request.language is not None and not (request.language.isalpha() and len(request.language) <= LANGUAGE_MAX):
        raise AppError("validation_error", 422, "language ISO 639-1 kodu olmalı (ör. tr)")
    if request.prompt is not None and len(request.prompt) > PROMPT_MAX_CHARS:
        raise AppError("validation_error", 422, f"prompt en fazla {PROMPT_MAX_CHARS} karakter")
    if request.temperature is not None and not 0 <= request.temperature <= 1:
        raise AppError("validation_error", 422, "temperature 0 ile 1 arasında olmalı")


def check_text(text: str, max_chars: int) -> None:
    if not text.strip():
        raise AppError("validation_error", 422, "input boş olamaz")
    if len(text) > max_chars:
        raise AppError("text_too_long", 413, f"Metin en fazla {max_chars} karakter; uzun metni parçalara böl")


def check_speech(request: SpeechRequest, formats: tuple[str, ...], max_chars: int) -> None:
    check_text(request.text, max_chars)
    if request.response_format not in formats:
        raise AppError("validation_error", 422, f"response_format {', '.join(formats)} olmalı")
    if not SPEED_RANGE[0] <= request.speed <= SPEED_RANGE[1]:
        raise AppError("validation_error", 422, f"speed {SPEED_RANGE[0]} ile {SPEED_RANGE[1]} arasında olmalı")
