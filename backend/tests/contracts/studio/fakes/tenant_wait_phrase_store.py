"""studio sözleşme sahtesi: `FakeTenantWaitPhraseStore` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from modules.studio.contract import (
    VOICE_KINDS,
    WAIT_KINDS,
    WaitPhrase,
)
from tests.contracts.core.fakes import now

# --- bekleme ifadeleri (göç 0096) ---------------------------------------------------------------------------------
CENTRAL_WAIT_PHRASES = {k: WaitPhrase(k, None if k in VOICE_KINDS else f"{k} durum", (f"{k} cümle",))
                        for k in WAIT_KINDS}


class FakeTenantWaitPhraseStore:
    """`TenantWaitPhraseStore`: merkezi varsayılan (okuma) ve kurumun ifadesi, kurum başına (RLS gibi). Boş cümle
    listesi None okunur; sıfırlama yalnızca satır varsa denetime yazar (`audit`: kurum, eylem, tür)."""

    def __init__(self, central: dict[str, WaitPhrase] | None = None) -> None:
        self.central_rows = dict(CENTRAL_WAIT_PHRASES if central is None else central)
        self.rows: dict[UUID, dict[str, tuple[str | None, tuple[str, ...] | None, datetime]]] = {}
        self.audit: list[tuple[UUID, str, str]] = []
        self.reads = 0

    async def central(self) -> dict[str, WaitPhrase]:
        return dict(self.central_rows)

    async def own(self, tenant_id: UUID) -> dict[str, tuple[str | None, tuple[str, ...] | None, datetime]]:
        self.reads += 1
        return dict(self.rows.get(tenant_id, {}))

    async def save(self, tenant_id: UUID, kind: str, status: str | None, phrases: tuple[str, ...] | None,
                   actor: str) -> None:
        self.rows.setdefault(tenant_id, {})[kind] = (status, tuple(phrases) if phrases else None, now())
        self.audit.append((tenant_id, "tenant.wait_phrases_changed", kind))

    async def reset(self, tenant_id: UUID, kind: str, actor: str) -> None:
        mine = self.rows.get(tenant_id, {})
        if mine.pop(kind, None) is not None:
            self.audit.append((tenant_id, "tenant.wait_phrases_reset", kind))
        if not mine:
            self.rows.pop(tenant_id, None)
