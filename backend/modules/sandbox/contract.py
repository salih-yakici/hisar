"""sandbox sözleşmesi (ANAYASA §2, B2; HS): kod çalıştırma ve ağ politikası."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID


class SandboxPolicy(Protocol):
    """Kurumun sandbox ağ izin listesi (göç 0046, RLS): tekil, kararlı sırayla; kayıt yoksa boş (ağ kapalı)."""

    async def list(self, tenant_id: UUID) -> tuple[str, ...]: ...
