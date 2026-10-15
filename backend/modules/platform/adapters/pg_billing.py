from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.platform.domain.billing import Billing


class PgBillingRepository:
    """Kurum fiyatı (göç 0018): uygulama rolü yalnızca okur; yazma set_tenant_billing() ile, hisar_ops'ta."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> Billing:
        row = (await self._s.execute(text(
            "SELECT price_factor, monthly_budget FROM tenant_billing WHERE tenant_id = :t"), {"t": self._t})).first()
        if row is None:
            return Billing()
        return Billing(float(row.price_factor), None if row.monthly_budget is None else float(row.monthly_budget))
