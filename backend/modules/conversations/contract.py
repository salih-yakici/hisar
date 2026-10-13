"""conversations sözleşmesi (ANAYASA §2, B2): konuşmalar ve Agent Protocol thread'leri (AP adım 2, ADR-063).

Thread = konuşma; sahibi bu modül. Agent Protocol thread'inin sahibi API anahtarıdır (`owner` = anahtarın izi);
portal konuşmaları (kullanıcılı) bu sözleşmede görünmez. Her çağrı sahibe süzülür: başkasının thread'i yok sayılır.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol
from uuid import UUID

THREAD_SORTS = ("created_at", "updated_at")
METADATA_MAX_CHARS = 4096                 # göç 0050 CHECK ile aynı


@dataclass(frozen=True)
class Thread:
    id: UUID
    metadata: dict = field(default_factory=dict)
    assistant_id: UUID | None = None      # ilk koşuda bağlanan studio asistanı (adım 3); yoksa asistansız
    message_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class ThreadMessage:
    seq: int
    role: str                             # user | assistant
    content: str
    created_at: datetime | None = None


class Threads(Protocol):
    async def create(self, tenant_id: UUID, owner: str, metadata: dict, thread_id: UUID | None = None) -> Thread:
        """`thread_id` verilir ve kiracıda varsa AppError(thread_exists, 409) — sahibi kim olursa olsun."""
        ...

    async def get(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None: ...

    async def search(self, tenant_id: UUID, owner: str, *, metadata: dict | None = None,
                     ids: tuple[UUID, ...] | None = None, sort: str = "updated_at", descending: bool = True,
                     limit: int = 10, offset: int = 0) -> list[Thread]:
        """`metadata`: verilen her anahtar-değer eşleşir (içerme); `sort`: THREAD_SORTS (eşitlikte kimlik)."""
        ...

    async def count(self, tenant_id: UUID, owner: str, metadata: dict | None = None) -> int: ...

    async def update_metadata(self, tenant_id: UUID, owner: str, thread_id: UUID, metadata: dict) -> Thread | None:
        """Birleştirir (Agent Protocol PATCH): verilen anahtarlar yazılır, ötekiler kalır."""
        ...

    async def delete(self, tenant_id: UUID, owner: str, thread_id: UUID) -> bool: ...

    async def messages(self, tenant_id: UUID, owner: str, thread_id: UUID) -> list[ThreadMessage] | None:
        """Eskiden yeniye; thread yoksa (ya da başkasınınsa) None."""
        ...


def clean_metadata(raw: object) -> dict:
    """Thread metadata'sı: düz nesne, anahtar ≤ 64 karakter metin, değer metin / sayı / mantıksal / boş; JSON hâli
    ≤ METADATA_MAX_CHARS. Uymazsa ValueError (çağıran 422'ye çevirir)."""
    if raw is None:
        return {}
    if not isinstance(raw, dict) or any(not isinstance(k, str) or not 0 < len(k) <= 64 for k in raw):
        raise ValueError("metadata düz bir nesne olmalı")
    if any(v is not None and not isinstance(v, str | int | float | bool) for v in raw.values()):
        raise ValueError("metadata değerleri metin, sayı ya da mantıksal olmalı")
    if len(json.dumps(raw, ensure_ascii=False)) > METADATA_MAX_CHARS:
        raise ValueError(f"metadata en çok {METADATA_MAX_CHARS} karakter")
    return dict(raw)
