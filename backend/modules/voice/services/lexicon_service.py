"""Kurum sözlüğü yönetimi (SES S3): doğrulama, kurum kayıt sınırı (`voice_lexicon_entries_per_tenant`); yazma yetkisi
bileşimde (owner/admin). Uygulama `SpeechService`'te (okunuş, Whisper ipucu)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits
from modules.voice.contract import LexiconEntry, LexiconInput
from modules.voice.domain.lexicon import clean_entry
from modules.voice.ports import LexiconStore


class LexiconService:
    def __init__(self, store: LexiconStore, limits: TenantLimits) -> None:
        self._store, self._limits = store, limits

    async def list(self, tenant_id: UUID, kind: str | None = None) -> list[LexiconEntry]:
        return await self._store.list(tenant_id, kind)

    async def add(self, tenant_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry:
        entry = clean_entry(entry)
        ceiling = await self._limits.get(tenant_id, Limit.VOICE_LEXICON_ENTRIES_PER_TENANT)
        if await self._store.count(tenant_id) >= ceiling:
            raise AppError("lexicon_limit_reached", 409, f"Sözlük en çok {ceiling} kayıt alır; kullanılmayanı sil")
        return await self._store.add(tenant_id, entry, actor)

    async def update(self, tenant_id: UUID, entry_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry:
        return await self._store.update(tenant_id, entry_id, clean_entry(entry), actor)

    async def delete(self, tenant_id: UUID, entry_id: UUID, actor: str) -> None:
        await self._store.delete(tenant_id, entry_id, actor)
