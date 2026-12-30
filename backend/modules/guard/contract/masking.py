"""Saklama maskesi (KS): sohbet soru konuları, geri bildirim, görev e-postası ve görüşme sonucu saklanmadan önce
kurumun kurallarıyla maskelenir — varsayılan profil ∪ taban, paketteki bütün varlıklar ve özel kurallar MASKE kipinde
(bugünkü kural, ADR-033 / ADR-036). Koruma Servisi'ne değil süreç içi kural motoruna bağlı: servis düşünce de
çalışır."""
from __future__ import annotations

from collections.abc import Callable
from typing import Protocol
from uuid import UUID

from modules.guard.contract.excerpt import Excerpt

Masker = Callable[[str, int], str]      # (metin, en çok karakter) → maskelenmiş ve kırpılmış metin


Excerpter = Callable[[str, int], Excerpt]      # (ham metin, sınır) → kesilmiş ve gizlenmiş metin (KAY)


class TenantMasking(Protocol):
    async def masker(self, tenant_id: UUID) -> Masker: ...


class TenantExcerpts(Protocol):
    """Koşu ayrıntısı (KAY): saklama maskesiyle aynı kurallar, `masked_excerpt` ile."""

    async def excerpter(self, tenant_id: UUID) -> Excerpter: ...
