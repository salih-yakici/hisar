from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from hisar_core.resource_access import Grants
from modules.studio.contract import Assistant, AssistantVersion, Definition

_SELECT = """
    SELECT a.id, a.slug, a.name, a.description, a.template_slug, a.template_version, a.definition,
           a.created_at, a.updated_at, a.published_version, a.draft_changed_at, a.test_version, a.allowed_groups,
           a.archived_at, a.template_dismissed_version, a.view_groups, a.edit_groups, a.delete_groups,
           pv.fingerprint AS published_fingerprint, pv.published_at,
           jsonb_typeof(pv.definition -> 'voice') = 'object' AS published_voice,
           coalesce(pv.definition ->> 'code_exec' = 'true', false) AS published_code_exec,
           pv.definition ->> 'model' AS published_model,
           CASE WHEN a.avatar = 'upload' THEN 'upload:' || left(av.sha256, 12) ELSE a.avatar END AS avatar,
           coalesce(array_agg(ac.collection_id ORDER BY ac.collection_id)
                    FILTER (WHERE ac.collection_id IS NOT NULL), '{{}}') AS collection_ids
      FROM assistants a
      LEFT JOIN assistant_collections ac ON ac.tenant_id = a.tenant_id AND ac.assistant_id = a.id
      LEFT JOIN assistant_avatars av ON av.tenant_id = a.tenant_id AND av.assistant_id = a.id
      LEFT JOIN assistant_versions pv ON pv.tenant_id = a.tenant_id AND pv.assistant_id = a.id
                                     AND pv.version = a.published_version
     WHERE a.tenant_id = :t {where}
     GROUP BY a.id, av.sha256, pv.fingerprint, pv.published_at, pv.definition
"""


def _assistant(r: Row[Any]) -> Assistant:
    definition = r.definition if is_object(r.definition) else json.loads(r.definition)
    return Assistant(r.id, r.slug, r.name, r.description, r.template_slug, r.template_version,
                     Definition.from_dict(definition), tuple(r.collection_ids), r.created_at, r.updated_at,
                     r.avatar, r.published_version, r.published_fingerprint, r.published_at, r.draft_changed_at,
                     r.test_version, tuple(r.allowed_groups or ()), r.archived_at, r.template_dismissed_version,
                     tuple(r.view_groups or ()), tuple(r.edit_groups or ()), tuple(r.delete_groups or ()),
                     bool(r.published_voice), bool(r.published_code_exec), r.published_model)


class PgAssistantRepository:
    """RLS + her sorguda açık tenant_id (ANAYASA §7.1). Koleksiyon bağı bileşik FK'li (göç 0011)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def reference_ids(self) -> tuple[set[UUID], set[UUID]]:
        """Tutarlılık göstergesi (HS): (asistan kimlikleri, bağlı koleksiyon kimlikleri)."""
        own = {r[0] for r in await self._s.execute(text("SELECT id FROM assistants WHERE tenant_id = :t"),
                                                    {"t": self._t})}
        linked = {r[0] for r in await self._s.execute(text(
            "SELECT DISTINCT collection_id FROM assistant_collections WHERE tenant_id = :t"), {"t": self._t})}
        return own, linked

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

    async def slugs(self) -> set[str]:
        """`AssistantSlugs` (studio sözleşmesi): kiracının bütün asistan kısa adları."""
        rows = await self._s.execute(text("SELECT slug FROM assistants WHERE tenant_id = :t"), {"t": self._t})
        return {r.slug for r in rows}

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
            UPDATE assistants SET name = :n, description = :d, definition = CAST(:def AS jsonb), updated_at = now(),
                   draft_changed_at = now()
             WHERE tenant_id = :t AND id = :id"""),
            {"t": self._t, "id": assistant_id, "n": name, "d": description,
             "def": json.dumps(definition.to_dict(), ensure_ascii=False)})

    async def apply_template(self, assistant_id: UUID, version: int, definition: Definition) -> None:
        """Şablonun yeni sürümü taslağa (SK): tanım ve şablon sürümü birlikte; yayın kurumun kuralıyla ayrı."""
        await self._s.execute(text("""
            UPDATE assistants SET definition = CAST(:def AS jsonb), template_version = :v, updated_at = now(),
                   draft_changed_at = now()
             WHERE tenant_id = :t AND id = :id"""),
            {"t": self._t, "id": assistant_id, "v": version,
             "def": json.dumps(definition.to_dict(), ensure_ascii=False)})

    async def dismiss_template(self, assistant_id: UUID, version: int) -> None:
        await self._s.execute(text("""UPDATE assistants SET template_dismissed_version = :v
                                       WHERE tenant_id = :t AND id = :id"""),
                              {"t": self._t, "id": assistant_id, "v": version})

    async def set_collections(self, assistant_id: UUID, collection_ids: tuple[UUID, ...]) -> None:
        """Bilgi tabanı yeniden bağlama tek işlemde (docs/10): eskiler silinir, yeniler eklenir (taslak değişir)."""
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

    async def set_archived(self, assistant_id: UUID, by: str | None) -> None:
        """`by` verilirse arşivler, None ise arşivden çıkarır (AR)."""
        await self._s.execute(text("""
            UPDATE assistants SET archived_at = CASE WHEN CAST(:by AS text) IS NULL THEN NULL ELSE now() END,
                   archived_by = :by, updated_at = now() WHERE tenant_id = :t AND id = :id"""),
            {"t": self._t, "id": assistant_id, "by": by})

    async def delegated_by(self, slug: str) -> list[str]:
        """Bu asistanı alt asistan olarak kullanan, arşivde olmayan asistanların adları (taslak ya da yayın sürümü)."""
        needle = json.dumps([{"assistant": slug}])
        rows = await self._s.execute(text("""
            SELECT DISTINCT a.name FROM assistants a
              LEFT JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
                                            AND v.version = a.published_version
             WHERE a.tenant_id = :t AND a.archived_at IS NULL AND a.slug <> :slug
               AND (a.definition -> 'delegates' @> CAST(:n AS jsonb)
                    OR v.definition -> 'delegates' @> CAST(:n AS jsonb))
             ORDER BY a.name"""), {"t": self._t, "slug": slug, "n": needle})
        return [r.name for r in rows]

    async def set_access(self, assistant_id: UUID, grants: Grants) -> None:
        await self._s.execute(text(
            """UPDATE assistants SET allowed_groups = :g, view_groups = :v, edit_groups = :e, delete_groups = :x,
                                     updated_at = now()
                WHERE tenant_id = :t AND id = :id"""),
            {"t": self._t, "id": assistant_id, "g": list(grants.allowed), "v": list(grants.view),
             "e": list(grants.edit), "x": list(grants.delete)})

    async def set_avatar(self, assistant_id: UUID, avatar: str | None) -> None:
        """`preset:…` | `upload` | None (varsayılan). Hazır avatara ya da varsayılana dönünce görsel silinir."""
        await self._s.execute(text(
            "UPDATE assistants SET avatar = :v, updated_at = now() WHERE tenant_id = :t AND id = :id"),
            {"t": self._t, "id": assistant_id, "v": avatar})
        if avatar != "upload":
            await self._s.execute(text(
                "DELETE FROM assistant_avatars WHERE tenant_id = :t AND assistant_id = :id"),
                {"t": self._t, "id": assistant_id})

    async def value_minutes(self) -> dict[UUID, int | None]:
        rows = await self._s.execute(text("SELECT id, value_minutes FROM assistants WHERE tenant_id = :t"),
                                     {"t": self._t})
        return {r.id: r.value_minutes for r in rows}

    async def set_value_minutes(self, assistant_id: UUID, minutes: int | None) -> None:
        await self._s.execute(text(
            "UPDATE assistants SET value_minutes = :m, updated_at = now() WHERE tenant_id = :t AND id = :id"),
            {"t": self._t, "id": assistant_id, "m": minutes})

    async def save_avatar_image(self, assistant_id: UUID, image: bytes, sha256: str) -> None:
        await self._s.execute(text("""
            INSERT INTO assistant_avatars (tenant_id, assistant_id, image, sha256) VALUES (:t, :id, :img, :sha)
            ON CONFLICT (tenant_id, assistant_id)
              DO UPDATE SET image = EXCLUDED.image, sha256 = EXCLUDED.sha256, updated_at = now()"""),
            {"t": self._t, "id": assistant_id, "img": image, "sha": sha256})

    async def avatar_image(self, assistant_id: UUID) -> tuple[bytes, str] | None:
        row = (await self._s.execute(text(
            "SELECT image, sha256 FROM assistant_avatars WHERE tenant_id = :t AND assistant_id = :id"),
            {"t": self._t, "id": assistant_id})).first()
        return (bytes(row.image), row.sha256) if row else None

    # --- sürümler (göç 0036, ADR-043): değişmez; yalnızca eklenir ---------------------------------------
    async def add_version(self, assistant_id: UUID, definition: Definition, collection_ids: tuple[UUID, ...],
                          skills_snapshot: dict[str, Any], fingerprint: str, note: str, actor: str,
                          target: str = "all") -> int:
        """Yeni sürüm (en büyük + 1); asistan satırı kilitli: aynı anda iki yayın aynı numarayı almaz.
        `target` (ADR-047): all → üretim ve test bu sürüm; test → yalnızca test etiketi."""
        await self._s.execute(text("SELECT 1 FROM assistants WHERE tenant_id = :t AND id = :a FOR UPDATE"),
                              {"t": self._t, "a": assistant_id})
        version = (await self._s.execute(text(
            "SELECT coalesce(max(version), 0) + 1 FROM assistant_versions"
            " WHERE tenant_id = :t AND assistant_id = :a"),
            {"t": self._t, "a": assistant_id})).scalar_one()
        await self._s.execute(text("""
            INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, collection_ids,
                                            skills_snapshot, fingerprint, note, published_by)
            VALUES (:t, :a, :v, CAST(:d AS jsonb), CAST(:c AS uuid[]), CAST(:s AS jsonb), :f, :n, :by)"""),
            {"t": self._t, "a": assistant_id, "v": version, "d": json.dumps(definition.to_dict(), ensure_ascii=False),
             "c": list(collection_ids), "s": json.dumps(skills_snapshot, ensure_ascii=False), "f": fingerprint,
             "n": note, "by": actor})
        await self.point(assistant_id, version, test=True, production=target == "all")
        return version

    async def point(self, assistant_id: UUID, version: int, *, test: bool, production: bool) -> None:
        """Ortam etiketleri (ADR-047): üretim = published_version, test = test_version."""
        sets = [*(["published_version = :v"] if production else []), *(["test_version = :v"] if test else [])]
        if sets:
            await self._s.execute(text(f"UPDATE assistants SET {', '.join(sets)} WHERE tenant_id = :t AND id = :a"),
                                  {"t": self._t, "a": assistant_id, "v": version})

    async def versions(self, assistant_id: UUID) -> list[AssistantVersion]:
        rows = await self._s.execute(text(f"""
            SELECT {_VERSION_COLS} FROM assistant_versions WHERE tenant_id = :t AND assistant_id = :a
             ORDER BY version DESC"""), {"t": self._t, "a": assistant_id})
        return [_version(r) for r in rows]

    async def version(self, assistant_id: UUID, version: int) -> AssistantVersion | None:
        row = (await self._s.execute(text(f"""
            SELECT {_VERSION_COLS} FROM assistant_versions
             WHERE tenant_id = :t AND assistant_id = :a AND version = :v"""),
            {"t": self._t, "a": assistant_id, "v": version})).first()
        return _version(row) if row else None


_VERSION_COLS = "version, definition, collection_ids, fingerprint, note, published_by, published_at, skills_snapshot"


def _version(r: Row[Any]) -> AssistantVersion:
    definition = r.definition if is_object(r.definition) else json.loads(r.definition)
    snapshot = r.skills_snapshot if r.skills_snapshot is None or is_object(r.skills_snapshot) else \
        json.loads(r.skills_snapshot)
    return AssistantVersion(r.version, Definition.from_dict(definition), tuple(r.collection_ids), r.fingerprint,
                            r.note, r.published_by, r.published_at, snapshot)
