"""Kurum skill'leri (göç 0037, ADR-045): RLS + her sorguda açık tenant_id (ANAYASA §7.1). Sürümler değişmez."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from modules.studio.contract import SkillContent, SkillUsage, SkillVersion, TenantSkill

_SELECT = """
    SELECT s.slug, s.title, s.description, s.kind, s.category, s.body, s.files, s.tool_scope, s.published_version,
           s.created_by, s.created_at, s.changed_by, s.changed_at, v.content_hash AS published_hash
      FROM tenant_skills s
      LEFT JOIN tenant_skill_versions v ON v.tenant_id = s.tenant_id AND v.slug = s.slug
                                       AND v.version = s.published_version
     WHERE s.tenant_id = :t {where}
"""
_VERSION_COLS = ("version, title, description, kind, category, body, files, tool_scope, content_hash, note, warnings, "
                 "published_by, published_at")


def _files(raw: dict[str, object] | str | None) -> tuple[tuple[str, str], ...]:
    data = raw if isinstance(raw, dict) else json.loads(raw or "{}")
    return tuple(sorted((str(k), str(v)) for k, v in data.items()))


def _content(r: Row[Any]) -> SkillContent:
    return SkillContent(r.title, r.description, r.kind, r.category, r.body, _files(r.files), tuple(r.tool_scope or ()))


def _skill(r: Row[Any]) -> TenantSkill:
    return TenantSkill(r.slug, _content(r), r.published_version, r.published_hash, r.created_by, r.created_at,
                       r.changed_by, r.changed_at)


def _version(r: Row[Any]) -> SkillVersion:
    return SkillVersion(r.version, _content(r), r.content_hash, r.note, r.warnings, r.published_by, r.published_at)


class PgSkillRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[TenantSkill]:
        rows = await self._s.execute(text(_SELECT.format(where="") + " ORDER BY s.title"), {"t": self._t})
        return [_skill(r) for r in rows]

    async def get(self, slug: str) -> TenantSkill | None:
        row = (await self._s.execute(text(_SELECT.format(where="AND s.slug = :slug")),
                                     {"t": self._t, "slug": slug})).first()
        return _skill(row) if row else None

    async def count(self) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM tenant_skills WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one()

    async def create(self, slug: str, content: SkillContent, actor: str) -> None:
        try:
            async with self._s.begin_nested():
                await self._s.execute(text("""
                    INSERT INTO tenant_skills (tenant_id, slug, title, description, kind, category, body, files,
                                               tool_scope, created_by, changed_by)
                    VALUES (:t, :slug, :title, :d, :k, :c, :b, CAST(:f AS jsonb), :ts, :by, :by)"""),
                    {"t": self._t, "slug": slug, **_params(content), "by": actor})
        except IntegrityError:
            raise AppError("skill_slug_taken", 409, "Bu kısa adla bir skill zaten var") from None

    async def update(self, slug: str, content: SkillContent, actor: str) -> None:
        await self._s.execute(text("""
            UPDATE tenant_skills SET title = :title, description = :d, kind = :k, category = :c, body = :b,
                   files = CAST(:f AS jsonb), tool_scope = :ts, changed_by = :by, changed_at = now()
             WHERE tenant_id = :t AND slug = :slug"""),
            {"t": self._t, "slug": slug, **_params(content), "by": actor})

    async def delete(self, slug: str) -> None:
        await self._s.execute(text("DELETE FROM tenant_skills WHERE tenant_id = :t AND slug = :slug"),
                              {"t": self._t, "slug": slug})

    # --- sürümler: değişmez, yalnızca eklenir -------------------------------------------------------------
    async def add_version(self, slug: str, content: SkillContent, note: str, warnings: int, actor: str) -> int:
        """Yeni sürüm (en büyük + 1) ve etkin yayın; skill satırı kilitli (aynı anda iki yayın aynı numarayı almaz)."""
        await self._s.execute(text("SELECT 1 FROM tenant_skills WHERE tenant_id = :t AND slug = :slug FOR UPDATE"),
                              {"t": self._t, "slug": slug})
        version = (await self._s.execute(text(
            "SELECT coalesce(max(version), 0) + 1 FROM tenant_skill_versions WHERE tenant_id = :t AND slug = :slug"),
            {"t": self._t, "slug": slug})).scalar_one()
        await self._s.execute(text("""
            INSERT INTO tenant_skill_versions (tenant_id, slug, version, title, description, kind, category, body,
                                               files, tool_scope, content_hash, note, warnings, published_by)
            VALUES (:t, :slug, :v, :title, :d, :k, :c, :b, CAST(:f AS jsonb), :ts, :h, :n, :w, :by)"""),
            {"t": self._t, "slug": slug, "v": version, **_params(content), "h": content.content_hash(), "n": note,
             "w": warnings, "by": actor})
        await self._s.execute(text(
            "UPDATE tenant_skills SET published_version = :v WHERE tenant_id = :t AND slug = :slug"),
            {"t": self._t, "slug": slug, "v": version})
        return version

    async def versions(self, slug: str) -> list[SkillVersion]:
        rows = await self._s.execute(text(f"""
            SELECT {_VERSION_COLS} FROM tenant_skill_versions WHERE tenant_id = :t AND slug = :slug
             ORDER BY version DESC"""), {"t": self._t, "slug": slug})
        return [_version(r) for r in rows]

    async def version(self, slug: str, version: int) -> SkillVersion | None:
        row = (await self._s.execute(text(f"""
            SELECT {_VERSION_COLS} FROM tenant_skill_versions
             WHERE tenant_id = :t AND slug = :slug AND version = :v"""),
            {"t": self._t, "slug": slug, "v": version})).first()
        return _version(row) if row else None

    async def published(self) -> dict[str, tuple[int, SkillContent]]:
        """Asistanların görebildiği skill'ler: her birinin etkin yayın sürümü."""
        rows = await self._s.execute(text(f"""
            SELECT {", ".join("v." + c.strip() for c in _VERSION_COLS.split(","))}, s.slug
              FROM tenant_skills s
              JOIN tenant_skill_versions v ON v.tenant_id = s.tenant_id AND v.slug = s.slug
                                          AND v.version = s.published_version
             WHERE s.tenant_id = :t"""), {"t": self._t})
        return {r.slug: (r.version, _content(r)) for r in rows}

    async def usage(self, slug: str) -> list[SkillUsage]:
        """Skill'i kullanan asistanlar: taslakta seçili ya da etkin yayın sürümünde kopyası olan."""
        rows = await self._s.execute(text("""
            SELECT a.id, a.name, (a.definition -> 'skills') ? :slug AS in_draft,
                   (pv.skills_snapshot -> :slug ->> 'version')::int AS published_skill_version,
                   (pv.skills_snapshot ? :slug) AS in_published
              FROM assistants a
              LEFT JOIN assistant_versions pv ON pv.tenant_id = a.tenant_id AND pv.assistant_id = a.id
                                             AND pv.version = a.published_version
             WHERE a.tenant_id = :t AND ((a.definition -> 'skills') ? :slug OR coalesce(pv.skills_snapshot ? :slug,
                                                                                        false))
             ORDER BY a.name"""), {"t": self._t, "slug": slug})
        return [SkillUsage(str(r.id), r.name, bool(r.in_draft),
                           r.published_skill_version if r.in_published else None) for r in rows]


def _params(c: SkillContent) -> dict[str, Any]:
    return {"title": c.title, "d": c.description, "k": c.kind, "c": c.category, "b": c.body,
            "f": json.dumps(dict(c.files), ensure_ascii=False), "ts": list(c.tool_scope)}
