"""Sohbet çağrısının biçimi (docs/03 › Asistana sor): ileti doğrulama, cevap ve akış olayları, asistan / model ağ
geçidi sözleşmeleri. Portal sohbeti, playground, gömme ve değerlendirme yoklaması ortak kullanır (M5)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from hisar_core.errors import AppError

MAX_MESSAGES = 20
MAX_CONTENT = 4000   # gömülü pencere (dış yüzey) ileti sınırı; portal sınırı kurumdan (`chat_message_max_chars`)
PORTAL_ASSISTANT = "assistant:document-assistant"


@dataclass(frozen=True)
class ChatMessage:
    role: str          # user | assistant
    content: str


@dataclass(frozen=True)
class ChatSource:
    n: int
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None


@dataclass(frozen=True)
class ChatStep:
    tool: str
    arguments: dict[str, Any]
    ok: bool
    error: str | None = None          # başarısız adımın nedeni: unreachable | tool_error | timeout | failed | rejected
    pending: bool = False             # yazma aracı önerildi, kullanıcı onayı bekliyor (ADR-040)
    message: str | None = None        # bağlı sistemin hata metni (kısa; yalnızca kullanıcının kendi cevabında)
    count: int | None = None          # araç sonucunda tanınan kayıt sayısı
    empty: bool = False               # araç boş sonuç döndü
    dry_run: bool = False             # kuru çalıştırma: yazma dış sisteme gitmedi (önizleme, değerlendirme)
    output: str | None = None         # araç sonucu / kod çıktısı (kısaltılmış; yalnızca kullanıcının kendi cevabında)
    children: tuple[ChatStep, ...] = ()   # alt asistanın adımları (ADR-047)
    link: str | None = None           # auth_required: kullanıcının bağlaması gereken bağlantının kısa adı (ADR-072)
    duration_ms: int | None = None    # aracın çalışma süresi
    catalog: str | None = None        # bağlı sistemin katalog kartı (okunur ad katalog etiketinden)
    title: str | None = None          # sunucunun verdiği araç adı (katalogda etiket yoksa)
    found_titles: tuple[str, ...] | None = None     # doküman aramasının / okumasının bulduğu dosya adı ve başlıklar


@dataclass(frozen=True)
class ChatFile:
    """Sandbox'ta üretilip teslim edilen dosya (ADR-042): kart; içerik GET /files/{id} ile."""
    id: UUID
    name: str
    size: int
    content_type: str


@dataclass(frozen=True)
class PendingActionInfo:
    """Onay kartı (ADR-040): hangi sistemin hangi aracı, hangi alanlarla. Argümanlar kullanıcının kendi verisi."""
    id: UUID
    connection: str
    tool: str
    arguments: dict[str, Any]
    expires_at: datetime
    via: tuple[str, ...] = ()      # öneriyi yapan alt asistan zinciri (ADR-054), üstten alta kısa adlar
    catalog: str | None = None     # katalog kartı ve sunucu başlığı (kartın okunur adı)
    title: str | None = None
    four_eyes: bool = False        # kurum kuralı ikinci onay istedi (KK-B)
    outcome_unknown_before: bool = False     # önceki denemeye cevap gelmedi, işlem yapılmış olabilir (CY2)


class ActionOutcome(StrEnum):
    """Bu cevapta uygulanan onay kararı; failed: onaylandı ama araç hata verdi."""
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True)
class ActionResult:
    id: UUID
    status: ActionOutcome


@dataclass(frozen=True)
class NotFound:
    """Dayanak bulunamadı (ADR-031): aranan koleksiyonlar — yalnızca kullanıcının zaten görebildikleri."""
    reason: str                       # no_match | no_collections
    collections: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChatUsage:
    prompt_tokens: int
    completion_tokens: int


@dataclass(frozen=True)
class ChatAnswer:
    answer: str
    sources: tuple[ChatSource, ...]
    steps: tuple[ChatStep, ...]
    usage: ChatUsage | None = None
    duration_ms: int = 0              # portal-api'nin ölçtüğü uçtan uca süre (playground)
    not_found: NotFound | None = None
    conversation_id: UUID | None = None   # portal konuşma geçmişine yazıldıysa (ADR-032)
    message_seq: int | None = None        # kayıtlı cevabın konuşmadaki sırası: geri bildirim bununla (ADR-036)
    pending_action: PendingActionInfo | None = None   # onay bekleyen yazma (ADR-040)
    action: ActionResult | None = None                # bu turda uygulanan karar
    files: tuple[ChatFile, ...] = ()                  # kod çalıştırmasının teslim ettiği dosyalar (ADR-042)
    recorded: tuple[dict[str, Any], ...] = ()         # kayıt kipi: okunan bağlı sistem yanıtları (ADR-047)
    problems: tuple[str, ...] = ()                    # DG: ajan katmanının yakaladığı sorunlar (neden adı, içeriksiz)
    summary: str | None = None                        # AM2: yenilenen konuşma özeti (konuşma saklar); içerik
    summary_covered: int = 0                          # özetin kapsadığı, gönderilen geçmişin baştan ileti sayısı


@dataclass(frozen=True)
class ChatDelta:
    """Akışta cevabın yeni parçası (yazıldıkça)."""
    text: str


@dataclass(frozen=True)
class ChatProgress:
    """Akışta tamamlanan araç adımı (ör. dokümanlarda arama, bağlı sistem sorgusu)."""
    step: ChatStep


@dataclass(frozen=True)
class ChatQueued:
    """Akışta sıra (ADR-087): sıradaki yer; sıra gelince koşu kendiliğinden sürer. `reason` yoksa kurumun asistan
    kapısı, "code" kod çalıştırma sırası (CAK; orada 0 = sıra geldi)."""
    position: int
    reason: str | None = None


@dataclass(frozen=True)
class ChatStatus:
    """Akışta araç başladı (göç 0096): kurumun bekleme ifadesinden durum satırı ("Belgelerde arıyor"); araç adı yok."""
    text: str


ChatEvent = ChatDelta | ChatProgress | ChatQueued | ChatStatus | ChatAnswer   # son olay her zaman ChatAnswer


async def single_answer(answer: ChatAnswer) -> AsyncIterator[ChatEvent]:
    """Hazır cevap akış biçiminde: metin tek parça, ardından cevabın kendisi."""
    if answer.answer:
        yield ChatDelta(answer.answer)
    yield answer


async def whole_answer(events: AsyncIterator[ChatEvent]) -> AsyncIterator[ChatEvent]:
    """Akışı kapalı asistanın iç akışı (CAK): yalnız sıra olayı geçer, cevap sonda yetkili hâliyle tek parça gelir;
    ara metin, adım ve durum satırı çıkmaz."""
    async for event in events:
        if isinstance(event, ChatQueued):
            yield event
        elif isinstance(event, ChatAnswer):
            async for part in single_answer(event):
                yield part


def clean_messages(messages: list[ChatMessage], max_chars: int = MAX_CONTENT) -> list[ChatMessage]:
    """Durumsuz sohbetin iletileri: rolü ne olursa olsun her ileti `max_chars`'la. Verilmezse gömülü pencerenin
    sabit sınırı (`MAX_CONTENT`); portal kanalları kurumun `chat_message_max_chars` değerini verir (GSA)."""
    if not messages or len(messages) > MAX_MESSAGES:
        raise AppError("validation_error", 422, f"1–{MAX_MESSAGES} ileti gönderilmeli")
    out: list[ChatMessage] = []
    for m in messages:
        content = m.content.strip()
        if m.role not in ("user", "assistant") or not content or len(content) > max_chars:
            raise AppError("validation_error", 422, f"İleti boş olamaz, en fazla {max_chars} karakter")
        out.append(ChatMessage(m.role, content))
    if out[-1].role != "user":
        raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")
    return out


# --- ağ geçitleri: agent-service (harness `Runs`) ve düz model -------------------------------------------
class AssistantGateway(Protocol):
    """Asistan koşusu (agent-service, harness `Runs` sözleşmesi; HS 4c). Anahtar kiracının portal sohbet ya da
    gömme anahtarıdır (ADR-009). Onay kararı `metadata.hisar_action` ile gelir (devam komutu olarak gider)."""

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage],
                  metadata: dict[str, Any]) -> ChatAnswer:
        """`assistant`: `assistant:<slug>`. Ulaşılamazsa AppError(assistant_unavailable); geçersiz anahtar
        AppError(invalid_api_key)."""
        ...

    def stream(self, api_key: str, assistant: str, messages: list[ChatMessage],
               metadata: dict[str, Any]) -> AsyncIterator[ChatEvent]:
        """Akış: ChatDelta / ChatProgress olayları, sonda ChatAnswer. Hatalar `ask` ile aynı AppError'lar."""
        ...


class ModelGateway(Protocol):
    """Düz model çağrısı (playground, yargıç, soru önerisi): ajan koşusu değil; OpenAI uyumlu uç (agent-service
    üzerinden LiteLLM, ADR-009). Doküman ve araç yok."""

    async def ask(self, api_key: str, model: str, messages: list[ChatMessage], system: str | None = None,
                  temperature: float | None = None) -> ChatAnswer:
        ...

    def stream(self, api_key: str, model: str, messages: list[ChatMessage], system: str | None = None,
               temperature: float | None = None) -> AsyncIterator[ChatEvent]:
        ...
