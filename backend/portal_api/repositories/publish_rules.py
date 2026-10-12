"""Kurumun yayın kuralları (göç 0036, ADR-043): RLS + açık tenant_id (ANAYASA §7.1). Satır yoksa kural yok."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.publish import PublishRules


class PgPublishRulesRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> PublishRules:
        row = (await self._s.execute(text(
            "SELECT min_eval_score, require_eval, changed_by, changed_at, four_eyes_publish, four_eyes_write,"
            " four_eyes_skills, four_eyes_rules FROM tenant_publish_rules WHERE tenant_id = :t"),
            {"t": self._t})).first()
        return PublishRules(row.min_eval_score, row.require_eval, row.changed_by, row.changed_at,
                            row.four_eyes_publish, row.four_eyes_write, row.four_eyes_skills,
                            row.four_eyes_rules) if row else PublishRules()

    async def save(self, min_eval_score: int | None, require_eval: bool, actor: str,
                   flags: dict[str, bool] | None = None) -> None:
        f = flags or {}
        await self._s.execute(text("""
            INSERT INTO tenant_publish_rules (tenant_id, min_eval_score, require_eval, changed_by, changed_at,
                                              four_eyes_publish, four_eyes_write, four_eyes_skills, four_eyes_rules)
            VALUES (:t, :m, :r, :by, now(), :fp, :fw, :fs, :fr)
            ON CONFLICT (tenant_id) DO UPDATE SET min_eval_score = EXCLUDED.min_eval_score,
              require_eval = EXCLUDED.require_eval, changed_by = EXCLUDED.changed_by, changed_at = now(),
              four_eyes_publish = EXCLUDED.four_eyes_publish, four_eyes_write = EXCLUDED.four_eyes_write,
              four_eyes_skills = EXCLUDED.four_eyes_skills, four_eyes_rules = EXCLUDED.four_eyes_rules"""),
            {"t": self._t, "m": min_eval_score, "r": require_eval, "by": actor,
             "fp": bool(f.get("four_eyes_publish")), "fw": bool(f.get("four_eyes_write")),
             "fs": bool(f.get("four_eyes_skills")), "fr": bool(f.get("four_eyes_rules"))})
