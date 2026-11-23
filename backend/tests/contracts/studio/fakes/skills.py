"""studio sözleşme sahtesi: `FakeSkills` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from tests.contracts.core.fakes import now


class FakeSkills:
    """Kurum skill'leri (ADR-045): kiracıya süzülü; sürümler değişmez, yalnızca eklenir."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        self._rows = world.__dict__.setdefault("tenant_skills", {})          # (tenant, slug) → dict
        self._vers = world.__dict__.setdefault("tenant_skill_versions", {})  # (tenant, slug) → [SkillVersion]

    def _skill(self, slug):
        from modules.studio.contract import TenantSkill
        row = self._rows.get((self._t, slug))
        if row is None:
            return None
        published = next((v for v in self._vers.get((self._t, slug), []) if v.version == row["published"]), None)
        return TenantSkill(slug, row["content"], row["published"], published.content_hash if published else None,
                           row["by"], row["at"], row["changed_by"], row["changed_at"])

    async def list(self):
        return sorted((self._skill(slug) for t, slug in self._rows if t == self._t), key=lambda s: s.content.title)

    async def get(self, slug):
        return self._skill(slug)

    async def count(self):
        return sum(1 for t, _ in self._rows if t == self._t)

    async def create(self, slug, content, actor):
        if (self._t, slug) in self._rows:
            raise AppError("skill_slug_taken", 409, "Bu kısa adla bir skill zaten var")
        self._rows[(self._t, slug)] = {"content": content, "published": None, "by": actor, "at": now(),
                                       "changed_by": actor, "changed_at": now()}

    async def update(self, slug, content, actor):
        row = self._rows[(self._t, slug)]
        row.update(content=content, changed_by=actor, changed_at=now())

    async def delete(self, slug):
        self._rows.pop((self._t, slug), None)
        self._vers.pop((self._t, slug), None)

    async def add_version(self, slug, content, note, warnings, actor):
        from modules.studio.contract import SkillVersion
        versions = self._vers.setdefault((self._t, slug), [])
        v = SkillVersion(len(versions) + 1, content, content.content_hash(), note, warnings, actor, now())
        versions.append(v)
        self._rows[(self._t, slug)]["published"] = v.version
        return v.version

    async def versions(self, slug):
        return list(reversed(self._vers.get((self._t, slug), [])))

    async def version(self, slug, version):
        return next((v for v in self._vers.get((self._t, slug), []) if v.version == version), None)

    async def published(self):
        out = {}
        for (t, slug), row in self._rows.items():
            if t == self._t and row["published"] is not None:
                v = next(v for v in self._vers[(t, slug)] if v.version == row["published"])
                out[slug] = (v.version, v.content)
        return out

    async def usage(self, slug):
        from modules.studio.contract import SkillUsage
        out = []
        for aid, (t, a) in self._w.assistants.items():
            if t != self._t:
                continue
            snap = self._w.__dict__.get("skill_snapshots", {}).get((aid, a.published_version)) or {}
            entry = snap.get(slug)
            if slug in a.definition.skills or entry is not None:
                out.append(SkillUsage(str(aid), a.name, slug in a.definition.skills,
                                      entry.get("version") if isinstance(entry, dict) else None))
        return sorted(out, key=lambda u: u.name)                 # Postgres: ORDER BY a.name
