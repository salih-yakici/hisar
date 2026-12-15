"""voice modülünün dış bağımlılıkları — telefon numaraları (TEL, ADR-106). Paket: `modules/voice/ports/__init__.py`."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID

from modules.voice.contract import PhoneNumber


class PhoneNumberStore(Protocol):
    """Numara eşlemesi deposu (`hisar_ops`): yazma veritabanının yazma fonksiyonlarıyla, asistan denetimi, işlem kaydı
    ve kurumun denetim kaydı aynı işlemde. Numara ve işlemi yapan temizlenmiş gelir."""

    async def assign(self, actor: str, number: str, tenant_id: UUID, assistant_id: UUID) -> PhoneNumber: ...

    async def list(self, tenant_id: UUID | None = None) -> list[PhoneNumber]: ...

    async def disable(self, actor: str, number: str) -> PhoneNumber: ...
