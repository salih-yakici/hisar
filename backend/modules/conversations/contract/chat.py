"""Sohbet çağrısının biçimi (docs/03 › Asistana sor): ileti doğrulama, cevap ve akış olayları, asistan / model ağ
geçidi sözleşmeleri. Portal sohbeti, playground, gömme ve değerlendirme yoklaması ortak kullanır (M5)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from hisar_core.errors import AppError

MAX_MESSAGES = 20
MAX_CONTENT = 4000
MAX_SYSTEM = 8000
PORTAL_ASSISTANT = "assistant:dokuman-asistani"
PLAYGROUND_MODELS = ("strong", "medium")      # takma adlar (ANAYASA §7.5); embedding sohbet modeli değil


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
    arguments: dict
    ok: bool
    error: str | None = None          # başarısız adımın nedeni: unreachable | tool_error | timeout | failed | rejected
    pending: bool = False             # yazma aracı önerildi, kullanıcı onayı bekliyor (ADR-040)
    message: str | None = None        # bağlı sistemin hata metni (kısa; yalnızca kullanıcının kendi cevabında)
    count: int | None = None          # araç sonucunda tanınan kayıt sayısı
    empty: bool = False               # araç boş sonuç döndü
    dry_run: bool = False             # kuru çalıştırma: yazma dış sisteme gitmedi (önizleme, değerlendirme)
    output: str | None = None         # kod çalıştırma çıktısı (kısaltılmış; yalnızca kullanıcının kendi cevabında)
    children: tuple[ChatStep, ...] = ()   # alt asistanın adımları (ADR-047)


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
    arguments: dict
    expires_at: datetime
    via: tuple[str, ...] = ()      # öneriyi yapan alt asistan zinciri (ADR-054), üstten alta kısa adlar


@dataclass(frozen=True)
class ActionResult:
    """Bu cevapta uygulanan karar: approved | rejected | failed."""
    id: UUID
    status: str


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
    recorded: tuple[dict, ...] = ()                   # kayıt kipi: okunan bağlı sistem yanıtları (ADR-047)


@dataclass(frozen=True)
class ChatDelta:
    """Akışta cevabın yeni parçası (yazıldıkça)."""
    text: str


@dataclass(frozen=True)
class ChatProgress:
    """Akışta tamamlanan araç adımı (ör. dokümanlarda arama, bağlı sistem sorgusu)."""
    step: ChatStep


ChatEvent = ChatDelta | ChatProgress | ChatAnswer     # son olay her zaman ChatAnswer (yetkili cevap)


@dataclass(frozen=True)
class ModelSettings:
    """Playground'da düz model (docs/03 › Playground): doküman yok, araç yok."""
    model: str
    system_prompt: str | None
    temperature: float

    def validated(self, models: frozenset[str] | None = None) -> ModelSettings:
        """`models`: kurumun seçebileceği roller (inference kataloğu, H18); verilmezse yerleşik roller."""
        allowed = models if models is not None else frozenset(PLAYGROUND_MODELS)
        if self.model not in allowed:
            raise AppError("validation_error", 422, f"Model: {', '.join(sorted(allowed))}")
        if not 0 <= self.temperature <= 1:
            raise AppError("validation_error", 422, "Sıcaklık 0 ile 1 arasında olmalı")
        system = (self.system_prompt or "").strip()
        if len(system) > MAX_SYSTEM:
            raise AppError("validation_error", 422, f"Talimat en fazla {MAX_SYSTEM} karakter")
        return ModelSettings(self.model, system or None, self.temperature)


def clean_messages(messages: list[ChatMessage]) -> list[ChatMessage]:
    if not messages or len(messages) > MAX_MESSAGES:
        raise AppError("validation_error", 422, f"1–{MAX_MESSAGES} ileti gönderilmeli")
    out = []
    for m in messages:
        content = m.content.strip()
        if m.role not in ("user", "assistant") or not content or len(content) > MAX_CONTENT:
            raise AppError("validation_error", 422, f"İleti boş olamaz, en fazla {MAX_CONTENT} karakter")
        out.append(ChatMessage(m.role, content))
    if out[-1].role != "user":
        raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")
    return out


# --- ağ geçitleri: agent-service (harness `Runs`) ve düz model -------------------------------------------
class AssistantGateway(Protocol):
    """Asistan koşusu (agent-service, harness `Runs` sözleşmesi; HS 4c). Anahtar kiracının portal sohbet ya da
    gömme anahtarıdır (ADR-009). Onay kararı `metadata.hisar_action` ile gelir (devam komutu olarak gider)."""

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict) -> ChatAnswer:
        """`assistant`: `assistant:<slug>`. Ulaşılamazsa AppError(assistant_unavailable); geçersiz anahtar
        AppError(invalid_api_key)."""
        ...

    def stream(self, api_key: str, assistant: str, messages: list[ChatMessage],
               metadata: dict) -> AsyncIterator[ChatEvent]:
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
