"""Asistan koşu özeti (ADR-031): asistan sağlığı ve hata kategorisi için, İÇERİKSİZ.

Soru, cevap, araç girdisi ve çıktısı burada YOK (kural 4, KVKK): yalnızca süre, sonuç, hata kodu/kategorisi,
koruma kuralının etiketi (TCKN, IBAN… ya da "word"; kelimenin kendisi asla) ve araç adımlarının adı + sonucu.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hisar_core.errors import AppError

# Müşterinin bir şey yapabileceği kategoriler; gerisi "internal" (bizim hatamız → referans koduyla destek)
_CATEGORIES = {
    "budget_exceeded": "limit", "quota_exceeded": "limit", "agent_busy": "limit",
    "request_token_limit_exceeded": "limit",
    "content_blocked": "guard",
    "context_too_long": "context",
    "model_timeout": "timeout",
    "gateway_unavailable": "model", "gateway_rejected": "model",
    "search_unavailable": "search",
}
CHANNELS = ("portal", "api", "embed", "eval", "preview")


@dataclass(frozen=True)
class ToolCall:
    tool: str                  # search_documents, calculate, mcp:<bağlantı>/<araç> — girdi yok
    ok: bool
    error: str | None = None   # unreachable | tool_error | timeout | failed


@dataclass(frozen=True)
class RunRecord:
    assistant_slug: str
    channel: str
    started_at: datetime
    duration_ms: int
    outcome: str                         # answered | not_found | error
    error_code: str | None = None
    error_category: str | None = None
    guard_rule: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    request_id: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    context_tokens: int = 0          # modele giden en büyük tahmini bağlam (ADR-032)
    history_dropped: int = 0


def classify(exc: BaseException) -> tuple[str, str, str | None]:
    """Hata → (kod, kategori, koruma kuralı etiketi)."""
    if not isinstance(exc, AppError):
        return "internal_error", "internal", None
    rule = next((d.get("issue") for d in exc.details if d.get("field") == "rule"), None)
    return exc.code, _CATEGORIES.get(exc.code, "internal"), rule
