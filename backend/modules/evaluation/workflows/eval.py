"""Değerlendirme koşusu iş akışı (ADR-024; H17; evaluation modülü, H19): portal-api süreç içi işçisinde, `eval`
kuyruğu (kiracı başına bölümlü).

Tek adım: çalıştırıcı her soruyu ayrı işlemde yazar ve yazılmış soruları atlar. İşçi yarıda kalırsa DBOS iş akışını
kurtarır, adım kaldığı yerden sürer. İçerik (soru, cevap) DBOS'a girmez; adımın sonucu yalnızca koşu durumu.
Beklenmeyen hata adımda yakalanır (hata metni DBOS'a yazılmaz), koşu `internal_error` ile biter.
"""
from __future__ import annotations

import logging
from typing import Protocol
from uuid import UUID

from dbos import DBOS

from modules.evaluation.contract import EVAL_WORKFLOW, RunStatus

log = logging.getLogger("hisar.eval")


class Runner(Protocol):
    async def execute(self, tenant_id: UUID, run_id: UUID) -> RunStatus: ...

    async def abort(self, tenant_id: UUID, run_id: UUID) -> None: ...


_runner: Runner | None = None


def bind(runner: Runner) -> None:
    """Süreç açılışında bağlanır (apps.portal_api.main)."""
    global _runner
    _runner = runner


@DBOS.step()
async def _execute(tenant_id: str, run_id: str) -> str:
    if _runner is None:
        raise RuntimeError("değerlendirme iş akışı bağlanmadı (apps.portal_api.main)")
    try:
        return (await _runner.execute(UUID(tenant_id), UUID(run_id))).value
    except Exception:  # noqa: BLE001 — hata metni DBOS'a yazılmaz (§2); ayrıntı logda
        log.exception("eval.error", extra={"run_id": run_id})
        await _runner.abort(UUID(tenant_id), UUID(run_id))
        return "failed"


@DBOS.workflow(name=EVAL_WORKFLOW)
async def run_assistant_eval(tenant_id: str, run_id: str) -> str:
    return await _execute(tenant_id, run_id)
