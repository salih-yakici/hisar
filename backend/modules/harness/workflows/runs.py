"""Arka plan koşusu iş akışı (H20 adım 7b, §15.13): runs-worker'da, `harness.runs` kuyruğu.

İş akışı tek adım: koşuyu al ve yürüt (`RunService.execute_queued`). DBOS'ta yalnızca kimlikler (§2); girdi, şifreli
anahtar ve devam kararı `runs` satırında. Adım tamamlanmadan işçi düşerse DBOS işi yeniden yürütür: koşu zaten
running'dir, grafik checkpointer'daki son süper adımdan sürer (kalıcılık ayrımı: DBOS yaşam döngüsü, checkpointer
grafiğin durumu). Kurtarma sınırlı: aynı koşu süreci tekrar tekrar düşürüyorsa sonsuza dek denenmez.

Thread'de istek sürecinde koşu sürüyorsa (H20 adım 8a) iş dayanıklı uykuyla bekler ve yeniden dener; işçi bu arada
yeniden başlasa da sıra korunur.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance

from hisar_core.durable import INSTANCE_NAME, RECOVERY_MAX
from hisar_core.log import request_id_var, tenant_id_var
from modules.harness.contract import RUN_WORKFLOW, RUNS_CLASS
from modules.harness.services.run_service import RunService

BUSY_WAIT_S = 2


@DBOS.dbos_class(class_name=RUNS_CLASS)
class RunWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.agent_service.runs_worker) `launch`'tan önce kurulur. Servis koşu başına kurulur (istek
    bağlamı örnekte): kurucu fabrikayı alır."""

    def __init__(self, service: Callable[[], RunService]) -> None:
        self._service = service
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_execute")
    async def _execute(self, tenant_id: str, run_id: str) -> str:
        request_id_var.set(uuid.uuid4().hex)            # koşu özetinin istek kimliği (Loki ile eşleşir)
        tenant_id_var.set(tenant_id)
        return await self._service().execute_queued(UUID(tenant_id), UUID(run_id))

    @DBOS.workflow(name=RUN_WORKFLOW, max_recovery_attempts=RECOVERY_MAX)
    async def run_background(self, tenant_id: str, run_id: str) -> str:
        while (status := await self._execute(tenant_id, run_id)) == "busy":
            await DBOS.sleep_async(BUSY_WAIT_S)
        return status
