"""conversations sözleşmesi (ANAYASA §2, B2): konuşmalar ve Agent Protocol thread'leri (AP adım 2, ADR-063).

Thread = konuşma; sahibi bu modül (kimlik, sahip, meta veri). Thread'in durumu ve geçmişi harness'in checkpointer'ında
(H20 adım 8a). Agent Protocol thread'inin sahibi API anahtarıdır (`owner` = anahtarın izi);
portal konuşmaları (kullanıcılı) bu sözleşmede görünmez. Her çağrı sahibe süzülür: başkasının thread'i yok sayılır.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Protocol, TypeGuard
from uuid import UUID

THREAD_SORTS = ("created_at", "updated_at")
METADATA_MAX_CHARS = 4096                 # göç 0050 CHECK ile aynı
METADATA_KEY_MAX = 64


@dataclass(frozen=True)
class Thread:
    id: UUID
    metadata: dict[str, Any] = field(default_factory=dict[str, Any])
    assistant_id: UUID | None = None      # ilk koşuda bağlanan studio asistanı (adım 3); yoksa asistansız
    message_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class ThreadDeleted:
    """Agent Protocol thread'i silindi (sahibi sildi ya da saklama süresi doldu; H20 adım 8c). Tüketici: harness
    (süren koşuyu iptal eder; koşuları, bekleyen onayları ve checkpoint'leri siler). Veriyle aynı transaction'da."""
    NAME: ClassVar[str] = "conversations.thread_deleted"
    tenant_id: UUID
    thread_id: UUID

    @property
    def key(self) -> str:
        return str(self.thread_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), str(self.thread_id))


class Threads(Protocol):
    async def create(self, tenant_id: UUID, owner: str, metadata: dict[str, Any],
                     thread_id: UUID | None = None) -> Thread:
        """`thread_id` verilir ve kiracıda varsa AppError(thread_exists, 409) — sahibi kim olursa olsun."""
        ...

    async def get(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None: ...

    async def search(self, tenant_id: UUID, owner: str, *, metadata: dict[str, Any] | None = None,
                     ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = (), sort: str = "updated_at",
                     descending: bool = True, limit: int = 10, offset: int = 0) -> list[Thread]:
        """`metadata`: verilen her anahtar-değer eşleşir (içerme); `ids` yalnızca bunlar, `exclude` bunlar hariç
        (thread durumu harness'in koşularından süzülür); `sort`: THREAD_SORTS (eşitlikte kimlik)."""
        ...

    async def count(self, tenant_id: UUID, owner: str, metadata: dict[str, Any] | None = None, *,
                    ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = ()) -> int: ...

    async def update_metadata(self, tenant_id: UUID, owner: str, thread_id: UUID,
                              metadata: dict[str, Any]) -> Thread | None:
        """Birleştirir (Agent Protocol PATCH): verilen anahtarlar yazılır, ötekiler kalır."""
        ...

    async def delete(self, tenant_id: UUID, owner: str, thread_id: UUID) -> bool:
        """Silinirse `ThreadDeleted` aynı transaction'da yayımlanır."""
        ...

    async def touch(self, tenant_id: UUID, owner: str, thread_id: UUID) -> None:
        """Thread'de koşu başladı: son etkinlik (`updated_at`) güncellenir; saklama süresi buradan sayılır."""
        ...


def _mapping(value: object) -> TypeGuard[dict[object, object]]:
    """Düz nesne; anahtarın metin olduğu ayrıca denetlenir (çağıran sözlüğü JSON dışından da gelebilir)."""
    return isinstance(value, dict)


def clean_metadata(raw: object) -> dict[str, Any]:
    """Thread metadata'sı: düz nesne, anahtar ≤ 64 karakter metin, değer metin / sayı / mantıksal / boş; JSON hâli
    ≤ METADATA_MAX_CHARS. Uymazsa ValueError (çağıran 422'ye çevirir)."""
    if raw is None:
        return {}
    if not _mapping(raw) or any(not isinstance(k, str) or not 0 < len(k) <= METADATA_KEY_MAX for k in raw):
        raise ValueError("metadata düz bir nesne olmalı")
    if any(v is not None and not isinstance(v, str | int | float | bool) for v in raw.values()):
        raise ValueError("metadata değerleri metin, sayı ya da mantıksal olmalı")
    if len(json.dumps(raw, ensure_ascii=False)) > METADATA_MAX_CHARS:
        raise ValueError(f"metadata en çok {METADATA_MAX_CHARS} karakter")
    return {str(k): v for k, v in raw.items()}
