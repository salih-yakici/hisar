"""Merkezi sözlük yönetimi (ADR-088 ek; operatör konsolu): doğrulama, yazılış çakışması, üst sınır. Yetki bileşimde
(ops-api, katalog operatörü). Uygulama `SpeechService`'te (kurum sözlüğüyle aynı aşama, kurum kaydı ezer)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from modules.voice.contract import CentralEntry, CentralInput
from modules.voice.domain.lexicon import CentralTerm, central_clash, clean_central
from modules.voice.ports import CentralLexiconStore

CENTRAL_MAX = 3000          # tek düzenli ifadeye derlenir; bu boyutta 400 karakterlik metin ~4 ms (ölçüldü)
_EXISTS = ("central_term_exists", 409, "Bu yazılış merkezi sözlükte zaten var")


class CentralLexiconService:
    def __init__(self, store: CentralLexiconStore) -> None:
        self._store = store

    async def list(self) -> list[CentralEntry]:
        return await self._store.list()

    async def add(self, entry: CentralInput, actor: str) -> CentralEntry:
        entry = clean_central(entry)
        current = await self._store.list()
        if len(current) >= CENTRAL_MAX:
            raise AppError("lexicon_limit_reached", 409, f"Merkezi sözlük en çok {CENTRAL_MAX} kayıt alır")
        self._check(entry, current)
        return await self._store.add(entry, actor)

    async def update(self, entry_id: UUID, entry: CentralInput, actor: str) -> CentralEntry:
        entry = clean_central(entry)
        self._check(entry, [e for e in await self._store.list() if e.id != entry_id])
        return await self._store.update(entry_id, entry, actor)

    async def delete(self, entry_id: UUID, actor: str) -> None:
        await self._store.delete(entry_id, actor)

    @staticmethod
    def _check(entry: CentralInput, others: list[CentralEntry]) -> None:
        if central_clash(entry, [CentralTerm(o.term, o.reading, o.case_sensitive, o.stem) for o in others]):
            raise AppError(*_EXISTS)
