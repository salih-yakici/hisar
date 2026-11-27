"""Görüşme sonucu okuma (ADR-100, GS adım 3; göç 0114): tenant_session (RLS) + açık tenant_id. Her başarılı okuma aynı
transaction'da denetim kaydı yazar (ayrıntıda yalnızca okuyan ve sayı; değer, açıklama, süzgeç yok)."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.contract import AuditLogFor
from modules.voice.contract import OutcomePosition, StoredOutcome
from modules.voice.domain.call_outcome import OutcomeAbsence

# Görüşmenin durumu ve sonucu tek ifadede (tek anlık görüntü): analiz iki okuma arasında kapanırsa sonucu olan
# görüşmeye "yok" denmesin (2026-11-27 inceleme YÜKSEK 1)
_ONE = """
    SELECT c.analysis_status, c.outcome_schema IS NOT NULL AND c.transcript_purged_at IS NULL AS has_schema,
           o.call_id, o.assistant, o.assistant_version, o.schema_name, o.created_at, o."values", o.statuses, o.turns
      FROM voice_calls c
      LEFT JOIN voice_call_outcomes o ON o.tenant_id = c.tenant_id AND o.call_id = c.id
     WHERE c.tenant_id = :t AND c.id = :c"""
# assistant süzgeçli ve süzgeçsiz iki sabit sorgu (OR-null kalıbı dizin seçimini bozmasın)
_PAGE_ALL = """
    SELECT o.call_id, o.assistant, o.assistant_version, o.schema_name, o.created_at, o."values", o.statuses, o.turns
      FROM voice_call_outcomes o
     WHERE o.tenant_id = :t
       AND (CAST(:since AS timestamptz) IS NULL OR o.created_at >= :since)
       AND (CAST(:until AS timestamptz) IS NULL OR o.created_at < :until)
       AND (CAST(:at AS timestamptz) IS NULL OR (o.created_at, o.call_id) > (:at, CAST(:cid AS uuid)))
     ORDER BY o.created_at, o.call_id LIMIT :n"""
_PAGE_ASSISTANT = """
    SELECT o.call_id, o.assistant, o.assistant_version, o.schema_name, o.created_at, o."values", o.statuses, o.turns
      FROM voice_call_outcomes o
     WHERE o.tenant_id = :t AND o.assistant = :a
       AND (CAST(:since AS timestamptz) IS NULL OR o.created_at >= :since)
       AND (CAST(:until AS timestamptz) IS NULL OR o.created_at < :until)
       AND (CAST(:at AS timestamptz) IS NULL OR (o.created_at, o.call_id) > (:at, CAST(:cid AS uuid)))
     ORDER BY o.created_at, o.call_id LIMIT :n"""


def _outcome(r: Any) -> StoredOutcome:
    return StoredOutcome(r.call_id, r.assistant, r.assistant_version, r.schema_name, r.created_at, dict(r.values),
                         dict(r.statuses), dict(r.turns))


class PgCallOutcomes:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    async def get(self, tenant_id: UUID, call_id: UUID, by: str) -> StoredOutcome | OutcomeAbsence:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(_ONE), {"t": tenant_id, "c": call_id})).one_or_none()
            if row is None or row.call_id is None:
                pending = row is not None and row.analysis_status == "pending" and row.has_schema
                return OutcomeAbsence.PENDING if pending else OutcomeAbsence.ABSENT
            await self._audit(s, tenant_id).append("voice.call_outcome_read", str(call_id), actor_type="user",
                                                   detail={"by": by})
        return _outcome(row)

    async def page(self, tenant_id: UUID, by: str, *, assistant: str | None, since: datetime | None,
                   until: datetime | None, after: OutcomePosition | None,
                   limit: int) -> tuple[list[StoredOutcome], bool]:
        """Eskiden yeniye (created_at, call_id); `since` dahil, `until` hariç; `after` konumundan sonrası. En çok
        `limit` satır ve sonraki sayfa var mı (bir fazlası okunur; denetim kaydına verilen satır sayısı)."""
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(_PAGE_ALL if assistant is None else _PAGE_ASSISTANT),
                                    {"t": tenant_id, "a": assistant, "since": since, "until": until,
                                     "at": after[0] if after else None, "cid": after[1] if after else None,
                                     "n": limit + 1})).all()
            more, rows = len(rows) > limit, rows[:limit]
            await self._audit(s, tenant_id).append("voice.call_outcomes_listed", None, actor_type="user",
                                                   detail={"by": by, "count": len(rows)})
        return [_outcome(r) for r in rows], more
