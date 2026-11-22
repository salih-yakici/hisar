from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from hisar_core.resource_access import Grants, use_groups
from modules.knowledge.adapters.pg_vector_index import PgVectorIndex
from modules.knowledge.contract import Collection

_SELECT = """
    SELECT c.id, c.tenant_id, c.name, c.description, c.allowed_groups, c.created_at, c.updated_at, c.api_access,
           c.view_groups, c.edit_groups, c.delete_groups, c.archived_at,
           count(d.id) AS document_count,
           count(d.id) FILTER (WHERE d.status = 'ready') AS ready_count,
           count(d.id) FILTER (WHERE d.status = 'failed') AS failed_count,
           coalesce(sum(d.size_bytes), 0) AS total_bytes
      FROM collections c
      LEFT JOIN documents d ON d.tenant_id = c.tenant_id AND d.collection_id = c.id AND d.deleted_at IS NULL
     WHERE c.tenant_id = :t {where}
     GROUP BY c.id
"""


def _collection(r) -> Collection:
    return Collection(r.id, r.tenant_id, r.name, r.description, tuple(r.allowed_groups), r.created_at,
                      r.updated_at, r.document_count, r.ready_count, int(r.total_bytes), r.failed_count, r.api_access,
                      tuple(r.view_groups), tuple(r.edit_groups), tuple(r.delete_groups), r.archived_at)


class PgCollectionRepository:
    """RLS + her sorguda açık tenant_id (ANAYASA §7.1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def ids(self) -> set[UUID]:
        """Tutarlılık göstergesi (HS): kiracının koleksiyon kimlikleri."""
        return {r[0] for r in await self._s.execute(text("SELECT id FROM collections WHERE tenant_id = :t"),
                                                     {"t": self._t})}

    async def list(self) -> list[Collection]:
        rows = await self._s.execute(text(_SELECT.format(where="") + " ORDER BY c.created_at"), {"t": self._t})
        return [_collection(r) for r in rows]

    async def get(self, collection_id: UUID) -> Collection | None:
        row = (await self._s.execute(text(_SELECT.format(where="AND c.id = :id")),
                                     {"t": self._t, "id": collection_id})).first()
        return _collection(row) if row else None

    async def count(self) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM collections WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one()

    async def create(self, name: str, description: str | None, groups: tuple[str, ...],
                     api_access: bool = False, *, view: tuple[str, ...] = (), edit: tuple[str, ...] = (),  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                     delete: tuple[str, ...] = ()) -> UUID:
        try:
            async with self._s.begin_nested():
                return (await self._s.execute(
                    text("""INSERT INTO collections (tenant_id, name, description, allowed_groups, api_access,
                                                     view_groups, edit_groups, delete_groups)
                            VALUES (:t, :n, :d, :g, :a, :v, :e, :x) RETURNING id"""),
                    {"t": self._t, "n": name, "d": description, "g": list(groups), "a": api_access,
                     "v": list(view), "e": list(edit), "x": list(delete)},
                )).scalar_one()
        except IntegrityError as exc:
            raise _name_taken(exc) from None

    async def update(self, collection_id: UUID, name: str, description: str | None, groups: tuple[str, ...],
                     api_access: bool | None = None, *, view: tuple[str, ...] | None = None,  # noqa: FBT001 DZ2 taban (ADR-094)
                     edit: tuple[str, ...] | None = None, delete: tuple[str, ...] | None = None) -> None:
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(
                    text("""UPDATE collections SET name = :n, description = :d, allowed_groups = :g,
                                   api_access = coalesce(:a, api_access),
                                   view_groups = coalesce(CAST(:v AS text[]), view_groups),
                                   edit_groups = coalesce(CAST(:e AS text[]), edit_groups),
                                   delete_groups = coalesce(CAST(:x AS text[]), delete_groups), updated_at = now()
                             WHERE tenant_id = :t AND id = :id
                         RETURNING allowed_groups, view_groups, edit_groups, delete_groups"""),
                    {"t": self._t, "id": collection_id, "n": name, "d": description, "g": list(groups),
                     "a": api_access, "v": _opt(view), "e": _opt(edit), "x": _opt(delete)},
                )).first()
        except IntegrityError as exc:
            raise _name_taken(exc) from None
        if row is not None:
            # Parçalardaki erişim grubu kopyası aynı işlemde (docs/03): arama filtresi tutarlı kalır
            await PgVectorIndex(self._s, self._t).set_acl(collection_id, use_groups(_grants(row)))

    async def set_archived(self, collection_id: UUID, actor: str | None) -> None:
        """Arşive al (`actor` = kim) ya da arşivden çıkar (None)."""
        await self._s.execute(text("""
            UPDATE collections SET archived_at = CASE WHEN CAST(:a AS text) IS NULL THEN NULL ELSE now() END,
                   archived_by = :a, updated_at = now()
             WHERE tenant_id = :t AND id = :id"""), {"t": self._t, "id": collection_id, "a": actor})

    async def delete(self, collection_id: UUID) -> None:
        """Dokümanlar ve parçalar bileşik FK ON DELETE CASCADE ile aynı işlemde gider."""
        await self._s.execute(text("DELETE FROM collections WHERE tenant_id = :t AND id = :id"),
                              {"t": self._t, "id": collection_id})


def _opt(groups: tuple[str, ...] | None) -> list[str] | None:
    return None if groups is None else list(groups)


def _grants(row) -> Grants:
    return Grants(tuple(row.allowed_groups), tuple(row.view_groups), tuple(row.edit_groups), tuple(row.delete_groups))


def _name_taken(exc: IntegrityError) -> Exception:
    if "collections_tenant_name_key" in str(exc.orig):
        return AppError("collection_name_taken", 409, "Bu adla bir koleksiyon zaten var")
    return exc
