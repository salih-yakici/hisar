"""Studio'nun `AssistantWorkload` okuması (AR): asistanın koşuları ve görevleri harness'in tablolarında. Aynı kiracı
işleminde; RLS + açık tenant_id."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Süren iş: kuyrukta, çalışan ya da onay bekleyen (interrupted + bekleyen işlem). İptal edilen koşu interrupted ama
# bekleyen işlemsizdir (pg_runs: cancelled ↔ interrupted) — sayılmaz.
_BUSY = "(status IN ('pending', 'running') OR (status = 'interrupted' AND required_action IS NOT NULL))"


class PgAssistantWorkload:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def busy_runs(self, slug: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM runs WHERE tenant_id = :t AND assistant_slug = :s AND {_BUSY}"""),
            {"t": self._t, "s": slug})).scalar_one()

    async def cancel_runs(self, slug: str) -> int:
        """Kuyruktaki / bekleyen koşular iptal (/v1/runs iptaliyle aynı anlam: interrupted, bekleyen işlem yok)."""
        result = await self._s.execute(text(f"""
            UPDATE runs SET status = 'interrupted', required_action = NULL, error_code = 'cancelled',
                   key_sealed = NULL, input_files = NULL, command = NULL, updated_at = now()
             WHERE tenant_id = :t AND assistant_slug = :s AND {_BUSY}"""), {"t": self._t, "s": slug})
        return result.rowcount or 0

    async def tasks_for(self, assistant_id: UUID) -> int:
        return (await self._s.execute(text(
            "SELECT count(*) FROM agent_tasks WHERE tenant_id = :t AND assistant_id = :a"),
            {"t": self._t, "a": assistant_id})).scalar_one()

    async def api_calls(self, slug: str, days: int) -> int:
        return (await self._s.execute(text("""
            SELECT count(*) FROM runs WHERE tenant_id = :t AND assistant_slug = :s AND channel = 'api'
               AND created_at > now() - make_interval(days => :d)"""),
            {"t": self._t, "s": slug, "d": days})).scalar_one()
