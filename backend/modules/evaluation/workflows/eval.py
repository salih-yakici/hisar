"""Değerlendirme koşusu iş akışı (ADR-024; H17; evaluation modülü, H19): portal-api süreç içi işçisinde,
`evaluation.eval` kuyruğu (kiracı başına bölümlü).

Tek adım: çalıştırıcı her soruyu ayrı işlemde yazar ve yazılmış soruları atlar. İşçi yarıda kalırsa DBOS iş akışını
kurtarır, adım kaldığı yerden sürer. İçerik (soru, cevap) DBOS'a girmez; adımın sonucu yalnızca koşu durumu.
Beklenmeyen hata adımda yakalanır (hata metni DBOS'a yazılmaz), koşu `internal_error` ile biter.
"""
from __future__ import annotations

import logging
from typing import Protocol
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance

from hisar_core.durable import INSTANCE_NAME
from modules.evaluation.contract import EVAL_CLASS, EVAL_WORKFLOW, RunStatus

log = logging.getLogger("hisar.eval")


class Runner(Protocol):
    async def execute(self, tenant_id: UUID, run_id: UUID) -> RunStatus: ...

    async def abort(self, tenant_id: UUID, run_id: UUID) -> None: ...


@DBOS.dbos_class(class_name=EVAL_CLASS)
class EvalWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur; çalıştırıcı kurucuda."""

    def __init__(self, runner: Runner) -> None:
        self._runner = runner
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_execute")
    async def _execute(self, tenant_id: str, run_id: str) -> str:
        try:
            return (await self._runner.execute(UUID(tenant_id), UUID(run_id))).value
        except Exception:
            log.exception("eval.error", extra={"run_id": run_id})
            await self._runner.abort(UUID(tenant_id), UUID(run_id))
            return "failed"

    @DBOS.workflow(name=EVAL_WORKFLOW)
    async def run_assistant_eval(self, tenant_id: str, run_id: str) -> str:
        return await self._execute(tenant_id, run_id)
