"""AssistantCatalog'un Postgres uygulaması: tenant_session (RLS) + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.json_values import is_object
from hisar_core.resource_access import Grants, use_groups
from modules.studio.adapters.pg_general_assistant import PgGeneralAssistantRepository
from modules.studio.contract import AssistantSummary, Definition, GeneralAssistantSetup, Skill, StoredAssistant

_GET = text("""
    SELECT a.slug, a.name, a.definition, a.allowed_groups, a.view_groups, a.edit_groups, a.delete_groups,
           a.archived_at IS NOT NULL AS archived,
           coalesce(array_agg(ac.collection_id) FILTER (WHERE ac.collection_id IS NOT NULL), '{}') AS collection_ids
      FROM assistants a
      LEFT JOIN assistant_collections ac ON ac.tenant_id = a.tenant_id AND ac.assistant_id = a.id
     WHERE a.tenant_id = :t AND a.slug = :slug
     GROUP BY a.id
""")


_PUBLISHED = text("""
    SELECT a.slug, a.name, a.allowed_groups, a.view_groups, a.edit_groups, a.delete_groups,
           v.definition, v.collection_ids, v.skills_snapshot,
           a.archived_at IS NOT NULL AS archived
      FROM assistants a
      JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
     WHERE a.tenant_id = :t AND a.slug = :slug AND v.version = coalesce(CAST(:v AS int), a.published_version)
""")
# Test ortamı (ADR-047): `assistant:<ad>@test` test etiketindeki sürüm
_TEST = text("""
    SELECT a.slug, a.name, a.allowed_groups, a.view_groups, a.edit_groups, a.delete_groups,
           v.definition, v.collection_ids, v.skills_snapshot,
           a.archived_at IS NOT NULL AS archived
      FROM assistants a
      JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
     WHERE a.tenant_id = :t AND a.slug = :slug AND v.version = a.test_version
""")

# Yayımlı asistanların kartı (Agent Protocol, API anahtarı): gruba kısıtlı asistan API'de yok (AY K1 a); ad süzgeci
# Türkçe büyük-küçük harf duyarsız alt dize (harness `fold_name`'in SQL
# karşılığı; strpos: joker karakter kaçışı gerekmez)
_PUBLISHED_FILTER = """
     WHERE a.tenant_id = :t AND a.published_version IS NOT NULL AND cardinality(a.allowed_groups) = 0
       AND a.archived_at IS NULL
       AND (CAST(:slug AS text) IS NULL OR a.slug = :slug)
       AND (CAST(:name AS text) IS NULL
            OR strpos(translate(lower(a.name), 'ı', 'i'), translate(lower(:name), 'ı', 'i')) > 0)
"""
_SORT_COLUMNS = {"name": "a.name", "created_at": "a.created_at", "updated_at": "a.updated_at"}

_GENERAL = text("SELECT enabled, instructions FROM tenant_general_assistant WHERE tenant_id = :t")
_TENANT_INSTRUCTIONS = text("SELECT instructions FROM tenant_agent_settings WHERE tenant_id = :t")
_TENANT_SKILLS = text("""
    SELECT s.slug, v.version, v.title, v.description, v.kind, v.category, v.body, v.files, v.tool_scope
      FROM tenant_skills s
      JOIN tenant_skill_versions v ON v.tenant_id = s.tenant_id AND v.slug = s.slug AND v.version = s.published_version
     WHERE s.tenant_id = :t AND s.slug = ANY(:slugs)
""")


def _grants(row: Row[Any]) -> Grants:
    return Grants(*(tuple(getattr(row, c) or ()) for c in ("allowed_groups", "view_groups", "edit_groups",
                                                            "delete_groups")))


class PgAssistantCatalog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def get(self, tenant_id: UUID, slug: str, version: int | str | None = None) -> StoredAssistant | None:
        """Taslak (assistants), yayın sürümü (assistant_versions, ADR-043) ya da test etiketi (ADR-047)."""
        async with tenant_session(self._sessions, tenant_id) as s:
            if version == "draft":
                row = (await s.execute(_GET, {"t": tenant_id, "slug": slug})).first()
            elif version == "test":
                row = (await s.execute(_TEST, {"t": tenant_id, "slug": slug})).first()
            else:
                row = (await s.execute(_PUBLISHED, {"t": tenant_id, "slug": slug,
                                                    "v": version if isinstance(version, int) else None})).first()
        if row is None:
            return None
        definition = row.definition if is_object(row.definition) else json.loads(row.definition)
        snapshot = getattr(row, "skills_snapshot", None)
        if isinstance(snapshot, str):
            snapshot = json.loads(snapshot)
        return StoredAssistant(row.slug, row.name, Definition.from_dict(definition), tuple(row.collection_ids),
                               snapshot, use_groups(_grants(row)), bool(row.archived))

    async def published(self, tenant_id: UUID, *, name: str | None = None, slug: str | None = None,
                        sort: str = "name", descending: bool = False, limit: int = 10,
                        offset: int = 0) -> list[AssistantSummary]:
        column = _SORT_COLUMNS[sort]                    # sözleşme dışı sıralama KeyError: çağıran doğrular
        direction = "DESC" if descending else "ASC"
        query = text(f"""
            SELECT a.slug, a.name, a.description, a.published_version, a.created_at, a.updated_at
              FROM assistants a {_PUBLISHED_FILTER}
             ORDER BY {column} {direction}, a.slug
             LIMIT :limit OFFSET :offset""")
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(query, {"t": tenant_id, "slug": slug, "name": name, "limit": limit,
                                            "offset": offset})).all()
        return [AssistantSummary(r.slug, r.name, r.description, r.published_version, r.created_at, r.updated_at)
                for r in rows]

    async def count_published(self, tenant_id: UUID, name: str | None = None) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return int((await s.execute(text(f"SELECT count(*) FROM assistants a {_PUBLISHED_FILTER}"),
                                        {"t": tenant_id, "slug": None, "name": name})).scalar_one())

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_GENERAL, {"t": tenant_id})).first()
        return (bool(row.enabled), row.instructions or "") if row else (True, "")

    async def general_settings(self, tenant_id: UUID) -> GeneralAssistantSetup:
        async with tenant_session(self._sessions, tenant_id) as s:
            repo = PgGeneralAssistantRepository(s, tenant_id)
            return GeneralAssistantSetup(await repo.get(), await repo.collection_ids())

    async def tenant_instructions(self, tenant_id: UUID) -> str:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_TENANT_INSTRUCTIONS, {"t": tenant_id})).first()
        return (row.instructions or "") if row else ""

    async def tenant_skills(self, tenant_id: UUID, slugs: tuple[str, ...]) -> dict[str, Skill]:
        if not slugs:
            return {}
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(_TENANT_SKILLS, {"t": tenant_id, "slugs": list(slugs)})).all()
        out: dict[str, Skill] = {}
        for r in rows:
            files = r.files if is_object(r.files) else json.loads(r.files or "{}")
            out[r.slug] = Skill(r.slug, r.title, r.category, r.description, r.body, kind=r.kind, version=r.version,
                                files=tuple(sorted((str(k), str(v)) for k, v in files.items())), source="org",
                                tool_scope=tuple(r.tool_scope or ()))
        return out
