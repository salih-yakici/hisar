"""Otonom görev (OT O1, ADR-073): saf kurallar. Zamanlama DBOS'un kendi zamanlayıcısında (cron, kurumun saat dilimi,
kalıcı, tek tetik); burada yalnızca görev kaydı ve kurum kuralı: en sık saatte bir (dakika alanı tek sayı).

Görev, sahibinin kimliği ve erişimiyle çalışır (AY grup erişimi, KK kullanıcı belirteci onun); kademe 0: yazma yok.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.text import clean_text
from modules.harness.contract import AgentRunStatus

NOTIFY = ("none", "failure", "always")
LEVELS = (0, 1, 2)          # formdan seçilen; kademe 3 yalnızca dört gözle (OT O3, `task_autonomy` isteği)
AUTONOMOUS: Final = 3       # kurala uyan yazma onaysız (OT O3)
FULL: Final = 4             # onaylı yazma listesindeki bütün araçlar onaysız (OT O4; kurum izni + dört göz)
NAME_MIN, TASK_NAME_MAX, TASK_INSTRUCTIONS_MAX = 2, 80, 4000
CRON_FIELDS = 5             # dakika saat gün ay haftanın günü (saniye yok)


@dataclass(frozen=True)
class AgentTask:
    id: UUID
    name: str
    assistant_id: UUID
    instructions: str
    cron: str
    owner_subject: str
    notify: str
    enabled: bool
    paused_reason: str | None
    last_run_id: UUID | None
    last_run_at: datetime | None
    created_at: datetime
    level: int = 0                  # 0 salt okunur · 1 taslak (yazma kuru) · 2 onaylı (OT O2) · 3 kurala uyan onaysız
    trigger: str = "none"           # none | signed | secret_url (olay tetikleyicisi, OT O2)
    lowered_reason: str | None = None   # kademe 3'ten kendiliğinden inişin nedeni (OT O3)
    email_result: bool = False      # TB3: tamamlanan koşunun cevabı (maskeli) sahibine e-postayla
    last_run_status: str | None = None  # son koşunun durumu (queued | running | requires_action | completed | failed)
    last_error_code: str | None = None  # son koşu hatayla bittiyse kodu (portal açıklamayı errors.ts'ten)
    failure_streak: int = 0             # son açılıştan beri üst üste hatalı koşu (otomatik durdurma sayacı)


@dataclass(frozen=True)
class TaskDraft:
    name: str
    assistant_id: UUID
    instructions: str
    cron: str
    notify: str = "failure"
    level: int = 0
    email_result: bool = False


@dataclass(frozen=True)
class TaskRun:
    """Görevin bir koşusu (görev geçmişi): durum, cevap metni (sahibinin ve kurum yöneticisinin gördüğü)."""
    id: UUID
    status: AgentRunStatus
    created_at: datetime
    duration_ms: int | None
    answer: str | None
    error_code: str | None
    steps: int
    proposed: tuple[dict[str, Any], ...] = ()   # kademe 1: kuru çalışan yazma işlemleri (araç, argümanlar) — "önerilen"
    auto: tuple[str, ...] = ()        # kademe 3: görevin kendisi yaptığı yazmalar (araç adımı) — "kendisi yaptı"


@dataclass(frozen=True)
class TaskRunRecord:
    """Koşu satırı (GK dökümü): `thread_id` canlı adımlar için."""
    status: AgentRunStatus
    thread_id: UUID | None
    output: dict[str, Any] | None
    error_code: str | None


@dataclass(frozen=True)
class TaskTranscript:
    """Koşunun dökümü (GK): adımlar (iç içe), cevap, dosyalar; yalnızca görevin sahibine."""
    status: AgentRunStatus
    steps: tuple[dict[str, Any], ...] = ()
    answer: str | None = None
    files: tuple[dict[str, Any], ...] = ()
    error_code: str | None = None
    sources: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class TaskApproval:
    """Sahibinin onay kutusunda bekleyen işlem (kademe 2): koşu durdu, karar sahibinin."""
    run_id: UUID
    task_id: UUID
    task_name: str
    action: dict[str, Any]                      # {id, connection, tool, arguments, expires_at}
    since: datetime

    def expired(self, now: datetime) -> bool:
        """Süresi dolan karta karar verilemez (`mcp_action_expired`): yeni koşuyu bekletmez."""
        until = self.action.get("expires_at")
        return until is not None and datetime.fromisoformat(until) <= now


_MINUTE = re.compile(r"^([0-9]|[1-5][0-9])$")


def schedule_name(task_id: UUID) -> str:
    """DBOS zamanlamasının adı (kurum kimliği gerekmez: görev kimliği tekil)."""
    return f"task-{task_id}"


def clean(draft: TaskDraft) -> TaskDraft:
    name = clean_text(draft.name, TASK_NAME_MAX, "Ad", min_len=NAME_MIN)
    text = draft.instructions.strip()
    if not text or len(text) > TASK_INSTRUCTIONS_MAX:
        raise AppError("validation_error", 422, f"Talimat 1–{TASK_INSTRUCTIONS_MAX} karakter olmalı")
    fields = draft.cron.split()
    # 5 alan (saniye yok) ve dakika tek sayı: en sık saatte bir. Alanların geri kalanını DBOS doğrular.
    if len(fields) != CRON_FIELDS or not _MINUTE.fullmatch(fields[0]):
        raise AppError("task_schedule_invalid", 422,
                       "Zamanlama en sık saatte bir olabilir (dakika tek sayı, ör. “30 8 * * 1-5”)")
    if draft.notify not in NOTIFY:
        raise AppError("validation_error", 422, "Bildirim: none, failure ya da always")
    if draft.level not in (*LEVELS, AUTONOMOUS, FULL):
        raise AppError("validation_error", 422, "Kademe: 0 (salt okunur), 1 (taslak), 2 (onaylı), 3 ya da 4")
    return TaskDraft(name, draft.assistant_id, text, " ".join(fields), draft.notify, draft.level,
                     bool(draft.email_result))


def write_digest(connection: str, tool: str, arguments: dict[str, Any]) -> str:
    """Onaysız yazmanın tekrar koruması (OT O3): aynı araç + aynı argüman → aynı SHA-256 özeti (anahtar sırası
    önemsiz). Argümanın kendisi saklanmaz (§7.7)."""
    return canonical_digest([connection, tool, arguments], default=str)
