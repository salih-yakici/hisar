"""studio sözleşme sahtesi: `FakeCentralWaitPhrases` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.studio.contract import (
    CentralWaitPhrase,
)
from tests.contracts.core.fakes import now
from tests.contracts.studio.fakes.tenant_wait_phrase_store import CENTRAL_WAIT_PHRASES


class FakeCentralWaitPhrases:
    """`CentralWaitPhraseStore` (operatör): satırlar sabit, yalnızca güncellenir; bilinmeyen tür 404."""

    def __init__(self) -> None:
        self.rows = {k: (p.status_line, p.phrases, "göç", now()) for k, p in CENTRAL_WAIT_PHRASES.items()}

    def _row(self, kind: str) -> CentralWaitPhrase:
        return CentralWaitPhrase(kind, *self.rows[kind])

    async def list(self) -> list[CentralWaitPhrase]:
        return [self._row(k) for k in self.rows]

    async def update(self, kind: str, status: str | None, phrases, actor: str) -> CentralWaitPhrase:
        if kind not in self.rows:
            raise AppError("not_found", 404, "Bekleme ifadesi türü yok")
        self.rows[kind] = (status, tuple(phrases), actor, now())
        return self._row(kind)
