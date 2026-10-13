"""AssistantStore'un Postgres uygulaması: tenant_session (RLS) + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.assistants import Definition
from hisar_core.db import tenant_session
from hisar_core.skills import Skill
from modules.studio.contract import StoredAssistant

_GET = text("""
    SELECT a.slug, a.name, a.definition,
           coalesce(array_agg(ac.collection_id) FILTER (WHERE ac.collection_id IS NOT NULL), '{}') AS collection_ids
      FROM assistants a
      LEFT JOIN assistant_collections ac ON ac.tenant_id = a.tenant_id AND ac.assistant_id = a.id
     WHERE a.tenant_id = :t AND a.slug = :slug
     GROUP BY a.id
""")


_PUBLISHED = text("""
    SELECT a.slug, a.name, v.definition, v.collection_ids, v.skills_snapshot
      FROM assistants a
      JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
     WHERE a.tenant_id = :t AND a.slug = :slug AND v.version = coalesce(CAST(:v AS int), a.published_version)
""")
# Test ortamı (ADR-047): `assistant:<ad>@test` test etiketindeki sürüm
_TEST = text("""
    SELECT a.slug, a.name, v.definition, v.collection_ids, v.skills_snapshot
      FROM assistants a
      JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
     WHERE a.tenant_id = :t AND a.slug = :slug AND v.version = a.test_version
""")

_GENERAL = text("SELECT enabled, instructions FROM tenant_general_assistant WHERE tenant_id = :t")
_TENANT_INSTRUCTIONS = text("SELECT instructions FROM tenant_agent_settings WHERE tenant_id = :t")
_TENANT_SKILLS = text("""
    SELECT s.slug, v.version, v.title, v.description, v.kind, v.category, v.body, v.files
      FROM tenant_skills s
      JOIN tenant_skill_versions v ON v.tenant_id = s.tenant_id AND v.slug = s.slug AND v.version = s.published_version
     WHERE s.tenant_id = :t AND s.slug = ANY(:slugs)
""")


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
        definition = row.definition if isinstance(row.definition, dict) else json.loads(row.definition)
        snapshot = getattr(row, "skills_snapshot", None)
        if isinstance(snapshot, str):
            snapshot = json.loads(snapshot)
        return StoredAssistant(row.slug, row.name, Definition.from_dict(definition), tuple(row.collection_ids),
                               snapshot)

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_GENERAL, {"t": tenant_id})).first()
        return (bool(row.enabled), row.instructions or "") if row else (True, "")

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
            files = r.files if isinstance(r.files, dict) else json.loads(r.files or "{}")
            out[r.slug] = Skill(r.slug, r.title, r.category, r.description, r.body, kind=r.kind, version=r.version,
                                files=tuple(sorted((str(k), str(v)) for k, v in files.items())), source="kurum")
        return out
