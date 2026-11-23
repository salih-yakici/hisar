"""Arka plan koşusu iş akışı (H20 adım 7b, §15.13): runs-worker'da, `agent-runs` kuyruğu.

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

from dbos import DBOS

from hisar_core.durable import RECOVERY_MAX
from hisar_core.log import request_id_var, tenant_id_var
from modules.harness.contract import RUN_WORKFLOW
from modules.harness.services.run_service import RunService

BUSY_WAIT_S = 2
_service: Callable[[], RunService] | None = None


def bind(service: Callable[[], RunService]) -> None:
    """Süreç açılışında bağlanır (apps.agent_service.runs_worker). Servis koşu başına kurulur (istek bağlamı
    örnekte)."""
    global _service  # noqa: PLW0603 DZ2 taban (ADR-094)
    _service = service


@DBOS.step()
async def _execute(tenant_id: str, run_id: str) -> str:
    if _service is None:
        raise RuntimeError("koşu iş akışı bağlanmadı (apps.agent_service.runs_worker)")
    request_id_var.set(uuid.uuid4().hex)            # koşu özetinin istek kimliği (Loki ile eşleşir)
    tenant_id_var.set(tenant_id)
    return await _service().execute_queued(UUID(tenant_id), UUID(run_id))


@DBOS.workflow(name=RUN_WORKFLOW, max_recovery_attempts=RECOVERY_MAX)
async def run_background(tenant_id: str, run_id: str) -> str:
    while (status := await _execute(tenant_id, run_id)) == "busy":
        await DBOS.sleep_async(BUSY_WAIT_S)
    return status
