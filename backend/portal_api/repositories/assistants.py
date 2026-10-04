from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.assistants import Definition
from hisar_core.errors import AppError
from portal_api.domain.assistant import Assistant

_SELECT = """
    SELECT a.id, a.slug, a.name, a.description, a.template_slug, a.template_version, a.definition,
           a.created_at, a.updated_at,
           coalesce(array_agg(ac.collection_id ORDER BY ac.collection_id)
                    FILTER (WHERE ac.collection_id IS NOT NULL), '{{}}') AS collection_ids
      FROM assistants a
      LEFT JOIN assistant_collections ac ON ac.tenant_id = a.tenant_id AND ac.assistant_id = a.id
     WHERE a.tenant_id = :t {where}
     GROUP BY a.id
"""


def _assistant(r) -> Assistant:
    definition = r.definition if isinstance(r.definition, dict) else json.loads(r.definition)
    return Assistant(r.id, r.slug, r.name, r.description, r.template_slug, r.template_version,
                     Definition.from_dict(definition), tuple(r.collection_ids), r.created_at, r.updated_at)


class PgAssistantRepository:
    """RLS + her sorguda açık tenant_id (kural 1). Koleksiyon bağı bileşik FK'li (göç 0011)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[Assistant]:
        rows = await self._s.execute(text(_SELECT.format(where="") + " ORDER BY a.created_at"), {"t": self._t})
        return [_assistant(r) for r in rows]

    async def get(self, assistant_id: UUID) -> Assistant | None:
        row = (await self._s.execute(text(_SELECT.format(where="AND a.id = :id")),
                                     {"t": self._t, "id": assistant_id})).first()
        return _assistant(row) if row else None

    async def count(self) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM assistants WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one()

    async def slugs_like(self, base: str) -> set[str]:
        rows = await self._s.execute(
            text("SELECT slug FROM assistants WHERE tenant_id = :t AND (slug = :b OR slug LIKE :p)"),
            {"t": self._t, "b": base, "p": f"{base}-%"})
        return {r.slug for r in rows}

    async def create(self, slug: str, name: str, description: str | None, template_slug: str | None,
                     template_version: int | None, definition: Definition, created_by: UUID | None) -> UUID:
        try:
            async with self._s.begin_nested():
                return (await self._s.execute(text("""
                    INSERT INTO assistants (tenant_id, slug, name, description, template_slug, template_version,
                                            definition, created_by)
                    VALUES (:t, :slug, :n, :d, :ts, :tv, CAST(:def AS jsonb), :by) RETURNING id"""),
                    {"t": self._t, "slug": slug, "n": name, "d": description, "ts": template_slug,
                     "tv": template_version, "def": json.dumps(definition.to_dict(), ensure_ascii=False),
                     "by": created_by})).scalar_one()
        except IntegrityError:
            raise AppError("assistant_conflict", 409, "Aynı anda aynı adla asistan oluşturuldu; tekrar dene") from None

    async def update(self, assistant_id: UUID, name: str, description: str | None, definition: Definition) -> None:
        await self._s.execute(text("""
            UPDATE assistants SET name = :n, description = :d, definition = CAST(:def AS jsonb), updated_at = now()
             WHERE tenant_id = :t AND id = :id"""),
            {"t": self._t, "id": assistant_id, "n": name, "d": description,
             "def": json.dumps(definition.to_dict(), ensure_ascii=False)})

    async def set_collections(self, assistant_id: UUID, collection_ids: tuple[UUID, ...]) -> None:
        """Bilgi tabanı yeniden bağlama tek işlemde (docs/10): eskiler silinir, yeniler eklenir."""
        await self._s.execute(text("DELETE FROM assistant_collections WHERE tenant_id = :t AND assistant_id = :a"),
                              {"t": self._t, "a": assistant_id})
        if collection_ids:
            await self._s.execute(text("""
                INSERT INTO assistant_collections (tenant_id, assistant_id, collection_id)
                SELECT :t, :a, unnest(CAST(:ids AS uuid[]))"""),
                {"t": self._t, "a": assistant_id, "ids": list(collection_ids)})

    async def delete(self, assistant_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :id"),
                              {"t": self._t, "id": assistant_id})
