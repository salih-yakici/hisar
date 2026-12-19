"""Model geçidi portları: gömme, yeniden sıralama, ses (ADR-088), tek seferlik sohbet (SES S5)."""
from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol


class EmbeddingUnavailableError(Exception):
    """Geçici: model yanıt vermedi / zaman aşımı. Yeniden denenebilir."""


class EmbeddingGateway(Protocol):
    """Gömme (`embedding` rolü). Anahtar, model ve boyut kurulumda bağlıdır; içerik loglanmaz (ADR-005)."""

    async def embed(self, texts: list[str], metadata: dict[str, str]) -> list[list[float]]:
        """Sırası girdiyle aynı vektörler. Geçici hata EmbeddingUnavailableError; boyut uyuşmazlığı RuntimeError."""
        ...


class RerankUnavailableError(Exception):
    """Yeniden sıralayıcı yanıt vermedi / zaman aşımı / beklenmeyen cevap. Arama RRF sırasıyla sürer (RR K2)."""


class RerankGateway(Protocol):
    """Yeniden sıralama (`reranker` rolü). Anahtar ve model kurulumda bağlıdır; içerik loglanmaz (ADR-005)."""

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        """Her dokümanın ilgililik puanı, girdiyle aynı sırada. Hata: RerankUnavailableError."""
        ...


# --- Ses (ADR-088): stt / tts rolleri için model geçidi ----------------------------------------------------------
@dataclass(frozen=True)
class AudioStream:
    """Geçitten gelen ses (TTS): parçalar akar; `aclose` bağlantıyı bırakır (yanıt bitince ya da kesilince)."""
    media_type: str
    chunks: AsyncIterator[bytes]
    aclose: Callable[[], Awaitable[None]]


class AudioGateway(Protocol):
    """Ses çağrıları kurum anahtarıyla (ADR-009); içerik loglanmaz. Hata AppError — eşleme geçit uygulamasında, ham
    geçit mesajı aktarılmaz (takım, bütçe, iç ad sızabilir)."""

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str, content_type: str,
                         fields: Mapping[str, str | list[str]]) -> tuple[bytes, str]:
        """(gövde, içerik türü); gövde istenen biçimde (json, text, srt, vtt, verbose_json)."""
        ...

    async def speech(self, key: str, model: str, body: Mapping[str, object]) -> AudioStream: ...


class ChatGateway(Protocol):
    """Tek seferlik, yapılandırılmış model çağrısı (SES S5: transkript analizi) kurum anahtarıyla (ADR-009); ajan
    döngüsü değil — ajan çağrıları harness'ta. Çıktı JSON şemasına uyar (OpenAI `response_format: json_schema`;
    vLLM ve Ollama LiteLLM'den destekler). İçerik loglanmaz. Hata AppError: gateway_unavailable (502), model_timeout
    (504), budget_exceeded / quota_exceeded (429), chat_model_not_allowed (403), gateway_rejected (400),
    invalid_model_output (502; şemaya uymayan yanıt)."""

    async def complete_json(self, key: str, model: str, system: str, user: str, schema: Mapping[str, object],
                            name: str, metadata: Mapping[str, str] | None = None) -> dict[str, Any]: ...


class SpeakerRegistry(Protocol):
    """TTS modelinin kendi ses kayıt defteri (ADR-088 eki, S4): kurum sesinin örneği onaydan sonra anlamsız adla
    yüklenir, seslendirmede yalnızca ad gider (LiteLLM'den). Yönetim çağrısı modele doğrudan (seslendirme değil,
    harcama yok). Hata: AppError(voice_engine_unavailable, 502)."""

    async def names(self) -> set[str]: ...

    async def upload(self, name: str, audio: bytes, filename: str, content_type: str, consent: str) -> None: ...

    async def delete(self, name: str) -> None:
        """Yoksa sessizce geçer."""
        ...


class SpeechStreamer(Protocol):
    """Akışlı TTS (ADR-089 ek 4): modelden ses parça parça, ilk parça hemen. LiteLLM `/audio/speech` sesi
    tamponladığından (ölçüldü: ilk bayt = toplam) ve geçiş ucunda kimlik doğrulama ücretli (Enterprise) olduğundan
    **zorunlu tek istisna** olarak modele doğrudan gidilir; diğer her model çağrısı LiteLLM'den. Anahtar ve bütçe
    çağıranda (voice) doğrulanır, harcama seslendirme kaydından. Çıktı: başlıksız 16 bit little-endian tek kanal PCM
    parçaları (`rate` Hz). Hata: AppError(speech_unavailable, 502)."""

    rate: int

    def stream(self, text: str, voice: str, speed: float | None = None) -> AsyncIterator[bytes]: ...
