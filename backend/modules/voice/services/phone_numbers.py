"""Telefon numarası yönetimi (TEL, ADR-106; yalnızca ops-api): numara biçimi ve işlemi yapan doğrulanır, yazma
depoda tek işlemde (asistan denetimi, numara, işlem kaydı, kurumun denetim kaydı). Yetki bileşimde (ops-api)."""
from __future__ import annotations

from uuid import UUID

from modules.voice.contract import PhoneNumber
from modules.voice.domain.phone import clean_actor, clean_number
from modules.voice.ports import PhoneNumberStore


class PhoneNumberService:
    def __init__(self, store: PhoneNumberStore) -> None:
        self._store = store

    async def assign(self, actor: str, number: str, tenant_id: UUID, assistant_id: UUID) -> PhoneNumber:
        return await self._store.assign(clean_actor(actor), clean_number(number), tenant_id, assistant_id)

    async def list(self, tenant_id: UUID | None = None) -> list[PhoneNumber]:
        return await self._store.list(tenant_id)

    async def disable(self, actor: str, number: str) -> PhoneNumber:
        return await self._store.disable(clean_actor(actor), clean_number(number))
