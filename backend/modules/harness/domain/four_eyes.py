"""Asistan işlemine dört göz (KK-B): kurum kuralı "İkinci kişi onaylar" — işlemi isteyen kendi kartından ikinci onaya
gönderir, başka bir yönetici (ya da kuralda seçilenler) Onay istekleri'nden onaylar; sonra isteyen çalıştırır (görevde
kendiliğinden sürer). Saf: durum ve uygunluk."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from modules.platform.contract import ChangeKind

KIND = ChangeKind.AGENT_ACTION


class ActionStatus(StrEnum):
    """Onay bekleyen yazma işleminin durumu (`mcp_pending_actions`); failed: onaylandı ama araç hata verdi."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class WriteOutcome(StrEnum):
    """Başlamış dış çağrının sonucu (`mcp_pending_actions.outcome`, CY2); boşsa sürüyor ya da bilinmiyor."""
    DONE = "done"
    ERROR = "error"
    NO_REPLY = "no_reply"         # cevap gelmedi ya da koşu kesildi: işlem yapılmış olabilir


class SecondApprovalState(StrEnum):
    NONE = "none"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    STALE = "stale"
    CLOSED = "closed"


@dataclass(frozen=True)
class FourEyesAction:
    id: UUID
    user_subject: str
    assistant_slug: str
    connection_slug: str
    tool: str
    arguments: dict[str, Any]
    status: ActionStatus
    expires_at: datetime
    thread_id: str | None
    four_eyes: bool
    approvers: tuple[str, ...]    # kuraldan: onaylayabilecek yöneticiler (kullanıcı kimliği); boş = başka herhangi biri
    second_request: UUID | None
    second_by: str | None
    second_at: datetime | None


@dataclass(frozen=True)
class SecondApproval:
    """Kartın gördüğü ikinci onay durumu."""
    state: SecondApprovalState
    approvers: tuple[str, ...]    # onaylayabilecek kişilerin e-postası (isteyen hariç)
    request_id: UUID | None = None
    decided_by: str | None = None     # e-posta
    note: str | None = None           # ret gerekçesi
    decided_at: datetime | None = None


# İstek kapandıysa (ret, geri çekme, süre, geçersiz) isteyen yeniden gönderebilir
REOPENABLE = frozenset({SecondApprovalState.REJECTED, SecondApprovalState.WITHDRAWN, SecondApprovalState.EXPIRED,
                        SecondApprovalState.STALE})


def eligible(admins: list[tuple[UUID, str, str]], requester: str,
             approvers: tuple[str, ...]) -> list[tuple[UUID, str, str]]:
    """Onaylayabilecekler: owner/admin, isteyen değil; kural kişi seçtiyse yalnızca onlar."""
    return [a for a in admins if a[1] != requester and (not approvers or str(a[0]) in approvers)]
