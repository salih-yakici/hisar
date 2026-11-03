"""Asistan işlemine dört göz (KK-B): kurum kuralı "İkinci kişi onaylar" — işlemi isteyen kendi kartından ikinci onaya
gönderir, başka bir yönetici (ya da kuralda seçilenler) Onay istekleri'nden onaylar; sonra isteyen çalıştırır (görevde
kendiliğinden sürer). Saf: durum ve uygunluk."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

KIND = "agent_action"            # change_requests.kind


@dataclass(frozen=True)
class FourEyesAction:
    id: UUID
    user_subject: str
    assistant_slug: str
    connection_slug: str
    tool: str
    arguments: dict
    status: str                   # pending | approved | rejected | failed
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
    state: str                    # none | pending | approved | rejected | withdrawn | expired | stale | closed
    approvers: tuple[str, ...]    # onaylayabilecek kişilerin e-postası (isteyen hariç)
    request_id: UUID | None = None
    decided_by: str | None = None     # e-posta
    note: str | None = None           # ret gerekçesi
    decided_at: datetime | None = None


# İstek kapandıysa (ret, geri çekme, süre, geçersiz) isteyen yeniden gönderebilir
REOPENABLE = frozenset({"rejected", "withdrawn", "expired", "stale"})


def eligible(admins: list[tuple[UUID, str, str]], requester: str,
             approvers: tuple[str, ...]) -> list[tuple[UUID, str, str]]:
    """Onaylayabilecekler: owner/admin, isteyen değil; kural kişi seçtiyse yalnızca onlar."""
    return [a for a in admins if a[1] != requester and (not approvers or str(a[0]) in approvers)]
