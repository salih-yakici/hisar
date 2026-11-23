"""voice sözleşme sahtesi: `FakeLexiconStore` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from hisar_core.errors import AppError
from modules.voice.contract import LexiconEntry


class FakeLexiconStore:
    def __init__(self):
        self.rows: dict = {}                     # (tenant, id) → LexiconEntry
        self.audit: list = []

    def _taken(self, tenant_id, kind, term, skip=None):
        return any(t == tenant_id and e.kind == kind and e.term.lower() == term.lower() and e.id != skip
                   for (t, _), e in self.rows.items())

    async def list(self, tenant_id, kind=None):
        return sorted((e for (t, _), e in self.rows.items() if t == tenant_id and kind in (None, e.kind)),
                      key=lambda e: (e.kind, e.term.lower()))

    async def count(self, tenant_id):
        return sum(1 for t, _ in self.rows if t == tenant_id)

    async def add(self, tenant_id, entry, actor):
        if self._taken(tenant_id, entry.kind, entry.term):
            raise AppError("lexicon_entry_exists", 409, "var")
        row = LexiconEntry(uuid4(), entry.kind, entry.term, entry.reading, entry.case_sensitive, entry.note, actor,
                           datetime.now(UTC))
        self.rows[(tenant_id, row.id)] = row
        self.audit.append(("voice.lexicon_added", row.id))
        return row

    async def update(self, tenant_id, entry_id, entry, actor):
        row = self.rows.get((tenant_id, entry_id))
        if row is None or row.kind != entry.kind:
            raise AppError("not_found", 404, "yok")
        if self._taken(tenant_id, entry.kind, entry.term, skip=entry_id):
            raise AppError("lexicon_entry_exists", 409, "var")
        row = replace(row, term=entry.term, reading=entry.reading, case_sensitive=entry.case_sensitive,
                      note=entry.note)
        self.rows[(tenant_id, entry_id)] = row
        return row

    async def delete(self, tenant_id, entry_id, actor):
        if self.rows.pop((tenant_id, entry_id), None) is None:
            raise AppError("not_found", 404, "yok")
