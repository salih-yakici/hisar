"""evaluation'ın olay tüketicisi (H19 adım 2, ANAYASA §2 K2): asistan silinince altın seti, koşuları (sonuçlarıyla,
modül içi FK) ve kayıtlı araç şemaları silinir — FK'nın (göç 0054'e kadar ON DELETE CASCADE) yaptığının aynısı.

FK yerine olay (B1, B4): bu tablolar evaluation'ın, temizliği evaluation yapar. Tek DBOS transaction'ı; iki kez gelse de
sonuç aynı. Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from sqlalchemy import text

from hisar_core.db import affected
from hisar_core.durable import INSTANCE_NAME, datasource
from modules.evaluation.contract import EVENTS_CLASS, ON_ASSISTANT_DELETED


@datasource.transaction
async def _purge_assistant(tenant_id: str, assistant_id: str) -> int:
    s, params = datasource.session(), {"t": UUID(tenant_id), "id": UUID(assistant_id)}
    await s.execute(text("DELETE FROM assistant_mock_tools WHERE tenant_id = :t AND assistant_id = :id"), params)
    await s.execute(text("DELETE FROM eval_cases WHERE tenant_id = :t AND assistant_id = :id"), params)
    return await affected(s, text("DELETE FROM eval_runs WHERE tenant_id = :t AND assistant_id = :id"), params)


@DBOS.dbos_class(class_name=EVENTS_CLASS)
class EvaluationEvents(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur."""

    def __init__(self) -> None:
        super().__init__(INSTANCE_NAME)

    @DBOS.workflow(name=ON_ASSISTANT_DELETED)
    async def on_assistant_deleted(self, tenant_id: str, assistant_id: str) -> int:
        return await _purge_assistant(tenant_id, assistant_id)
