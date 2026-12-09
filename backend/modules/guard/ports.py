"""guard modülünün portları (ANAYASA §4, §5): depo arayüzleri ve saklanan kayıtlar (göç 0115).

Kiracı depoları kiracıyı kurucuda alır ve her SQL'de `tenant_id` süzer (§7.1); bileşim tek `tenant_session` içinde
kurar. `policy` ve `rules` jsonb'nin biçimi guard alanınındır: depo JSON nesnesini aynen saklar ve döner.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

JsonObject = Mapping[str, object]


class ProfileNameTakenError(Exception):
    """Kurumda aynı adlı (büyük / küçük harf duyarsız) profil var; servis kendi hata koduna çevirir."""


@dataclass(frozen=True)
class ProfileRecord:
    id: UUID
    name: str
    is_default: bool
    policy: JsonObject
    created_at: datetime
    updated_at: datetime
    updated_by: UUID | None


@dataclass(frozen=True)
class FloorRecord:
    rules: JsonObject
    updated_at: datetime
    updated_by: UUID | None


@dataclass(frozen=True)
class ActivityKey:
    """Etkinlik sayacının bir hücresi. `rule` yalnızca etiket; kural değeri ve konu metni yazılmaz (ADR-019 madde 5)."""
    day: date
    profile_id: UUID
    source: str
    side: str
    rule_kind: str
    rule: str
    outcome: str


@dataclass(frozen=True)
class ActivityCount:
    key: ActivityKey
    count: int


@dataclass(frozen=True)
class ModelChange:
    """Koruma modeli seçiminin bir satırı; `judge_model` None = kapalı."""
    judge_model: str | None
    changed_at: datetime
    changed_by: str


class GuardProfileRepository(Protocol):
    async def list(self) -> list[ProfileRecord]: ...
    async def get(self, profile_id: UUID) -> ProfileRecord | None: ...
    async def get_default(self) -> ProfileRecord | None: ...
    async def exists(self, profile_id: UUID) -> bool: ...
    async def count(self) -> int: ...
    async def create(self, name: str, policy: JsonObject, *, is_default: bool, actor: UUID | None) -> ProfileRecord:
        """Ad kurumda alınmışsa `ProfileNameTakenError`."""
        ...
    async def update(self, profile_id: UUID, name: str, policy: JsonObject, actor: UUID | None) -> ProfileRecord | None:
        """Profil yoksa None; ad alınmışsa `ProfileNameTakenError`."""
        ...
    async def set_default(self, profile_id: UUID) -> bool:
        """Varsayılanı bu profile taşır (aynı işlemde eskisi düşer); profil yoksa False."""
        ...
    async def delete(self, profile_id: UUID) -> bool: ...


class GuardFloorRepository(Protocol):
    async def get(self) -> FloorRecord | None: ...
    async def save(self, rules: JsonObject, actor: UUID | None) -> FloorRecord: ...


class GuardActivityRepository(Protocol):
    async def add(self, keys: Sequence[ActivityKey]) -> None:
        """Her anahtar için sayaca bir ekler (aynı anahtar listede birden çoksa o kadar)."""
        ...
    async def since(self, day: date) -> list[ActivityCount]: ...


class GuardModelChanges(Protocol):
    """Kiracısız, yalnızca eklenir (göç 0115): geçerli seçim son satır."""
    async def latest(self) -> ModelChange | None: ...
    async def record(self, judge_model: str | None, changed_by: str) -> ModelChange: ...
