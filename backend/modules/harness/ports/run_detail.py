"""harness'ın koşu ayrıntısı portları (KAY, ADR-112): toplu maskeleyici (guard-service iç ucu) ve kayıt. Metin
loglanmaz; hata sabit kod taşır."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol
from uuid import UUID

from modules.harness.domain.run_detail import MaskedText


class TextMasker(Protocol):
    async def mask(self, tenant_id: UUID, texts: Sequence[str], limit: int) -> list[MaskedText]:
        """Metinler, kurumun kurallarıyla maskelenmiş ve ham `limit`'te kesilmiş, aynı sırada. Biri bile yapılamazsa
        `MaskingError`: hiçbiri yazılmaz."""
        ...


class RunDetailStore(Protocol):
    async def save(self, tenant_id: UUID, run_id: UUID, steps: list[dict[str, Any]], *, truncated: bool) -> bool:
        """Koşunun ayrıntısı, koşu satırının kilidi altında. Koşu silindiyse, kişisi kaldırıldıysa ya da artık üye
        değilse yazmaz, False (K9). Yazılamazsa `RunDetailStoreError`."""
        ...
