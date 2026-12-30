"""Asistan koşu özeti (ADR-031): asistan sağlığı ve hata kategorisi için, İÇERİKSİZ.

Soru, cevap, araç girdisi ve çıktısı burada YOK (ANAYASA §7.7, KVKK): yalnızca süre, sonuç, hata kodu/kategorisi,
koruma kuralının etiketi (TCKN, IBAN… ya da "word"; kelimenin kendisi asla) ve araç adımlarının adı + sonucu.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from hisar_core.errors import AppError
from modules.harness.contract import Channel, RunOutcome

# Müşterinin bir şey yapabileceği kategoriler; gerisi "internal" (bizim hatamız → referans koduyla destek)
_CATEGORIES = {
    "budget_exceeded": "limit", "quota_exceeded": "limit", "agent_busy": "limit",
    "request_token_limit_exceeded": "limit", "user_budget_exceeded": "limit",
    "content_blocked": "guard",
    "context_too_long": "context",
    "model_timeout": "timeout",
    "gateway_unavailable": "model", "gateway_rejected": "model", "empty_answer": "model",
    "search_unavailable": "search",
}


@dataclass(frozen=True)
class ToolCall:
    tool: str                  # search_documents, calculate, mcp:<bağlantı>/<araç> — girdi yok
    ok: bool
    error: str | None = None   # unreachable | tool_error | timeout | failed


@dataclass(frozen=True)
class RunRecord:
    assistant_slug: str
    channel: Channel
    started_at: datetime
    duration_ms: int
    outcome: RunOutcome
    error_code: str | None = None
    error_category: str | None = None
    guard_rule: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    request_id: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    context_tokens: int = 0          # modele giden en büyük tahmini bağlam (ADR-032)
    history_dropped: int = 0
    # Koşu izi (ADR-050): içeriksiz zaman çizelgesi ve güvenilirlik sayıları
    model_role: str | None = None
    turns: int = 0
    retries: int = 0
    fallback_used: bool = False
    finish: str | None = None            # answered | not_found | empty | turn_limit | approval | error | cancelled
    timeline: tuple[dict[str, Any], ...] = ()
    api_run_id: str | None = None        # çalıştırma API'sinin koşusu (ADR-046)
    resumed: bool = False                # onaydan sonra devam: API koşusunun alt satırı (H20 adım 7)
    end_user: str | None = None          # son kullanıcı kimliği (H20 adım 8d); içerik değil
    user_subject: str | None = None      # koşuyu başlatan portal üyesi (KK; sohbet, önizleme, görev); içerik değil
    detail_on: bool = False              # koşu başlarken kurumun ayrıntı kaydı açık mıydı (KAY)

    @property
    def status(self) -> str:
        """Agent Protocol durumu (göç 0055): onayda duran `interrupted`, hata `error`, gerisi `success`."""
        if self.finish == "approval":
            return "interrupted"
        return "error" if self.outcome == RunOutcome.ERROR else "success"


def classify(exc: BaseException) -> tuple[str, str, str | None]:
    """Hata → (kod, kategori, koruma kuralı etiketi)."""
    if not isinstance(exc, AppError):
        return "internal_error", "internal", None
    rule = next((d.get("issue") for d in exc.details if d.get("field") == "rule"), None)
    return exc.code, _CATEGORIES.get(exc.code, "internal"), rule
