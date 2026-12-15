"""voice sözleşmesi — telefon numaraları (TEL, ADR-106): numara → kurum ve asistan eşlemesi.

`PhoneDirectory` (portal-api telefon bileti, gösterge): numarayı kurumdan önce çözer, kurumun eşli asistanlarını
sayar. `PhoneNumbers` (yalnızca ops-api, `hisar_ops`): operatör atar, listeler, kapatır; her yazma asistan
denetimi, işlem kaydı ve kurumun denetim kaydıyla tek işlemde (veritabanı fonksiyonu, göç 0119).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class PhoneRoute:
    """Açık numaranın eşlemesi: yalnızca kimlikler (numaranın kendisi ve başka alan dönmez)."""
    number_id: UUID
    tenant_id: UUID
    assistant_id: UUID


@dataclass(frozen=True)
class PhoneNumber:
    id: UUID
    number: str
    tenant_id: UUID
    assistant_id: UUID
    enabled: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class PhoneDirectory(Protocol):
    """Numara çözümleme (kiracılar arası tabloyu okumadan, dar fonksiyonla)."""

    async def resolve(self, number: str) -> PhoneRoute | None:
        """Tam eşleşme, yalnızca açık numara; yoksa ya da kapalıysa None (başka kurumda var olup olmadığı
        sızdırılmaz)."""
        ...

    async def assistant_refs(self, tenant_id: UUID) -> set[UUID]:
        """Kurumun açık numaralarına eşli asistanlar (yetim bağ göstergesi); kurum kapsamı içeride kurulur."""
        ...


class PhoneNumbers(Protocol):
    """Numara yönetimi (ops-api). `actor`: kimliği doğrulanmış operatör (gövdeden ya da argümandan değil, §7.17).

    - `assign`: asistan o kurumda yoksa `not_found` (404); numara başka kurumdaysa (kapalı da olsa)
      `phone_number_taken` (409); aynı kurumda yeniden atama `reassigned` olayıdır ve numarayı açar.
    - `disable`: numara yoksa `not_found`.
    - Geçersiz numara (3–15 hane, ilk hane 1–9) `validation_error` (422).
    """

    async def assign(self, actor: str, number: str, tenant_id: UUID, assistant_id: UUID) -> PhoneNumber: ...

    async def list(self, tenant_id: UUID | None = None) -> list[PhoneNumber]: ...

    async def disable(self, actor: str, number: str) -> PhoneNumber: ...
