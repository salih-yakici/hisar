"""voice sözleşme sahtesi: `FakeCentralLexiconStore` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError


# --- Sesli görüşme analitiği (CallInsights) ve merkezi sözlük (CentralLexiconStore) -----------------------------
def pg_lower(s: str) -> str:
    """Postgres `lower` (UTF-8): `İ` → `i` (Python'da `i̇` olur)."""
    return s.replace("İ", "i").lower()


class FakeCentralLexiconStore:
    """`CentralLexiconStore` (merkezi sözlük, göç 0094): tam yazılış tekil (`central_term_exists` 409), olmayan kayıt
    `not_found` 404, liste alan + küçük harf yazılışa göre; her yazma işlem kaydıyla (`events`: eylem, yazılış, kişi)."""

    def __init__(self, entries=()):
        self.rows: dict[UUID, object] = {}
        self.events: list[tuple[str, str, str]] = []
        for e in entries:
            self._put(uuid4(), e, "seed")

    def _put(self, i, e, actor):
        from modules.voice.contract import CentralEntry
        self.rows[i] = CentralEntry(i, e.term, e.reading, e.case_sensitive, e.stem, e.domain, actor,
                                    datetime.now(UTC))
        return self.rows[i]

    def _taken(self, term, skip=None):
        if any(r.term == term and r.id != skip for r in self.rows.values()):
            raise AppError("central_term_exists", 409, "Bu yazılış merkezi sözlükte zaten var")

    async def list(self):
        return sorted(self.rows.values(), key=lambda e: (e.domain, pg_lower(e.term)))

    async def add(self, entry, actor):
        self._taken(entry.term)
        row = self._put(uuid4(), entry, actor)
        self.events.append(("added", entry.term, actor))
        return row

    async def update(self, entry_id, entry, actor):
        if entry_id not in self.rows:
            raise AppError("not_found", 404, "Sözlük kaydı bulunamadı")
        self._taken(entry.term, skip=entry_id)
        self.events.append(("updated", entry.term, actor))
        return self._put(entry_id, entry, actor)

    async def delete(self, entry_id, actor):
        row = self.rows.pop(entry_id, None)
        if row is None:
            raise AppError("not_found", 404, "Sözlük kaydı bulunamadı")
        self.events.append(("removed", row.term, actor))
