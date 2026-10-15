"""evaluation'ın olay tüketicisi (H19 adım 2, ANAYASA §2 K2): asistan silinince altın seti, koşuları (sonuçlarıyla,
modül içi FK) ve kayıtlı araç şemaları silinir — FK'nın (göç 0054'e kadar ON DELETE CASCADE) yaptığının aynısı.

FK yerine olay (B1, B4): bu tablolar evaluation'ın, temizliği evaluation yapar. Tek DBOS transaction'ı; iki kez gelse de
sonuç aynı. Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS
from sqlalchemy import text

from apps.portal_api.ports import ON_ASSISTANT_DELETED_EVALUATION
from hisar_core.durable import datasource


@datasource.transaction
async def _purge_assistant(tenant_id: str, assistant_id: str) -> int:
    s, params = datasource.session(), {"t": UUID(tenant_id), "id": UUID(assistant_id)}
    await s.execute(text("DELETE FROM assistant_mock_tools WHERE tenant_id = :t AND assistant_id = :id"), params)
    await s.execute(text("DELETE FROM eval_cases WHERE tenant_id = :t AND assistant_id = :id"), params)
    result = await s.execute(text("DELETE FROM eval_runs WHERE tenant_id = :t AND assistant_id = :id"), params)
    return result.rowcount or 0


@DBOS.workflow(name=ON_ASSISTANT_DELETED_EVALUATION)
async def on_assistant_deleted(tenant_id: str, assistant_id: str) -> int:
    return await _purge_assistant(tenant_id, assistant_id)
