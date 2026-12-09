"""Koruma profilleri (göç 0115): RLS + her sorguda açık tenant_id (ANAYASA §7.1). Kurum başına tek varsayılan."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.json_values import as_object
from modules.guard.ports import JsonObject, ProfileNameTakenError, ProfileRecord

_COLS = "id, name, is_default, policy, created_at, updated_at, updated_by"
_NAME_INDEX = "guard_profiles_name"


def _record(r: Row[Any]) -> ProfileRecord:
    return ProfileRecord(r.id, r.name, r.is_default, _json(r.policy), r.created_at, r.updated_at, r.updated_by)


def _json(value: object) -> JsonObject:
    return as_object(json.loads(value) if isinstance(value, str) else value)


def _name_taken(e: IntegrityError) -> bool:
    return _NAME_INDEX in str(e.orig)


class PgProfileRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[ProfileRecord]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM guard_profiles WHERE tenant_id = :t "
                                          "ORDER BY is_default DESC, lower(name)"), {"t": self._t})
        return [_record(r) for r in rows]

    async def get(self, profile_id: UUID) -> ProfileRecord | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM guard_profiles WHERE tenant_id = :t AND id = :p"),
                                     {"t": self._t, "p": profile_id})).first()
        return _record(row) if row else None

    async def get_default(self) -> ProfileRecord | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM guard_profiles WHERE tenant_id = :t AND is_default"),
                                     {"t": self._t})).first()
        return _record(row) if row else None

    async def find(self, name: str) -> ProfileRecord | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM guard_profiles WHERE tenant_id = :t "
                                          "AND lower(name) = lower(:n)"), {"t": self._t, "n": name})).first()
        return _record(row) if row else None

    async def exists(self, profile_id: UUID) -> bool:
        return (await self._s.execute(text("SELECT EXISTS (SELECT 1 FROM guard_profiles "
                                           "WHERE tenant_id = :t AND id = :p)"),
                                      {"t": self._t, "p": profile_id})).scalar_one()

    async def count(self) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM guard_profiles WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one()

    async def create(self, name: str, policy: JsonObject, *, is_default: bool, actor: UUID | None) -> ProfileRecord:
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(text(f"""
                    INSERT INTO guard_profiles (tenant_id, name, is_default, policy, updated_by)
                    VALUES (:t, :n, :d, CAST(:p AS jsonb), :by) RETURNING {_COLS}"""),
                    {"t": self._t, "n": name, "d": is_default, "p": json.dumps(policy, ensure_ascii=False),
                     "by": actor})).one()
        except IntegrityError as e:
            if _name_taken(e):
                raise ProfileNameTakenError(name) from None
            raise
        return _record(row)

    async def create_default(self, name: str, policy: JsonObject) -> ProfileRecord | None:
        """İki tekil indeks de (`guard_profiles_default`, `guard_profiles_name`) çakışmada yazmayı atlatır; eşzamanlı
        kurulumda ikinci işlem birincinin bitmesini bekler."""
        row = (await self._s.execute(text(f"""
            INSERT INTO guard_profiles (tenant_id, name, is_default, policy)
            VALUES (:t, :n, true, CAST(:p AS jsonb)) ON CONFLICT DO NOTHING RETURNING {_COLS}"""),
            {"t": self._t, "n": name, "p": json.dumps(policy, ensure_ascii=False)})).first()
        return _record(row) if row else None

    async def update(self, profile_id: UUID, name: str, policy: JsonObject, actor: UUID | None) -> ProfileRecord | None:
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(text(f"""
                    UPDATE guard_profiles SET name = :n, policy = CAST(:p AS jsonb), updated_by = :by,
                           updated_at = now()
                     WHERE tenant_id = :t AND id = :id RETURNING {_COLS}"""),
                    {"t": self._t, "id": profile_id, "n": name, "p": json.dumps(policy, ensure_ascii=False),
                     "by": actor})).first()
        except IntegrityError as e:
            if _name_taken(e):
                raise ProfileNameTakenError(name) from None
            raise
        return _record(row) if row else None

    async def set_default(self, profile_id: UUID) -> bool:
        if not await self.exists(profile_id):
            return False
        # İki ayrı komut: kısmi tekil indeks satır satır denetlenir, eski varsayılan önce düşer
        await self._s.execute(text("UPDATE guard_profiles SET is_default = false "
                                   "WHERE tenant_id = :t AND is_default AND id <> :p"), {"t": self._t, "p": profile_id})
        await self._s.execute(text("UPDATE guard_profiles SET is_default = true WHERE tenant_id = :t AND id = :p"),
                              {"t": self._t, "p": profile_id})
        return True

    async def delete(self, profile_id: UUID) -> bool:
        result = await self._s.execute(text("DELETE FROM guard_profiles WHERE tenant_id = :t AND id = :p RETURNING id"),
                                       {"t": self._t, "p": profile_id})
        return result.first() is not None
