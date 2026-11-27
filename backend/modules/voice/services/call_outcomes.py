"""Görüşme sonucunun dış okuması (ADR-100, GS adım 3; docs/03 › Görüşme sonucu): kurumun anahtarı yeter (K4).

Yok / başka kurum / şemasız / koşul tutmadı / analiz başarısız / süresi doldu ayrımı verilmez (`call_outcome_not_found`,
404); şemalı görüşmenin analizi sürüyorsa `analysis_pending` (409). Liste eskiden yeniye, opak imleçle; sayfa tavanı
kurum kısıtından (`voice_outcomes_page_max`), dışı 422 — sessiz kırpma yok.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.contract import TenantLimits
from modules.studio.contract import OutcomeSchema
from modules.voice.contract import CallInsights, OutcomePosition, StoredOutcome
from modules.voice.domain.call_outcome import (
    CSV_BOM,
    OutcomeAbsence,
    csv_columns,
    csv_header,
    csv_line,
    csv_row,
    decode_cursor,
    encode_cursor,
)
from modules.voice.ports import CallOutcomes

DEFAULT_PAGE = 50
CSV_CHUNK = 500                  # dışa aktarımda bir okumada en çok satır (kısa transaction'lar)


@dataclass(frozen=True)
class OutcomePage:
    data: list[StoredOutcome]
    next_cursor: str | None


class CallOutcomeReader:
    def __init__(self, store: CallOutcomes, limits: TenantLimits) -> None:
        self._store, self._limits = store, limits

    async def get(self, tenant_id: UUID, call_id: UUID, by: str) -> StoredOutcome:
        match await self._store.get(tenant_id, call_id, by):
            case StoredOutcome() as found:
                return found
            case OutcomeAbsence.PENDING:
                raise AppError("analysis_pending", 409, "Görüşmenin analizi henüz bitmedi; biraz sonra yeniden dene")
            case OutcomeAbsence.ABSENT:
                raise AppError("call_outcome_not_found", 404, "Görüşme sonucu bulunamadı")

    async def page(self, tenant_id: UUID, by: str, *, assistant: str | None, since: datetime | None,
                   until: datetime | None, limit: int | None, cursor: str | None) -> OutcomePage:
        if since is not None and until is not None and since > until:
            raise AppError("validation_error", 422, "since, until'den sonra olamaz",
                           [{"field": "since", "issue": "after_until"}])
        ceiling = await self._limits.get(tenant_id, Limit.VOICE_OUTCOMES_PAGE_MAX)
        size = min(DEFAULT_PAGE, ceiling) if limit is None else limit
        if not 1 <= size <= ceiling:
            raise AppError("validation_error", 422, f"limit 1–{ceiling} olmalı",
                           [{"field": "limit", "issue": "less_than_equal"}])
        after = decode_cursor(cursor) if cursor else None
        rows, more = await self._store.page(tenant_id, by, assistant=assistant, since=since, until=until,
                                            after=after, limit=size)
        return OutcomePage(rows, encode_cursor((rows[-1].created_at, rows[-1].call_id)) if more else None)


class CallOutcomeExport:
    """Görüşme sonucunun portal CSV'si (GS adım 5a, K12): şema sütunları dönemin sürümlerinden, satırlar kısa
    transaction'lı parçalarla (anahtar kümeli); denetim kaydı `outcome_schemas`'ta, akıştan önce (router çağırır)."""

    def __init__(self, insights: CallInsights) -> None:
        self._insights = insights

    async def lines(self, tenant_id: UUID, assistant: str, start: date, end: date, timezone: str,
                    schemas: list[OutcomeSchema]) -> AsyncIterator[str]:
        columns, tz = csv_columns(schemas), ZoneInfo(timezone)
        yield CSV_BOM + csv_line(csv_header(columns))
        after: OutcomePosition | None = None
        while True:
            rows = await self._insights.outcome_rows(tenant_id, assistant, start, end, timezone, after, CSV_CHUNK)
            for row in rows:
                yield csv_line(csv_row(row, columns, tz))
            if len(rows) < CSV_CHUNK:
                return
            after = (rows[-1].call_at, rows[-1].outcome.call_id)
