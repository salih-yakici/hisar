"""Toplu iş akışı (SES S5): voice-worker'da, `voice-batch` kuyruğu (kurum başına bölümlü).

1. Sahiplenme — adım: iş running olur, bekleyen kayıtların kimlikleri döner (iptal edildiyse boş).
2. Kayıt kayıt — adım: yazıya dök → transkripti depoya yaz → analiz (`BatchRunner.process`). Geçici hata (geçit,
   zaman aşımı) adımın yeniden denemesiyle; denemeler tükenirse kayıt başarısız, iş sürer. Bütçe ya da anahtar sorunu
   işi durdurur. İş akışı kurtarılınca biten kayıt atlanır (transkript depodaysa yeniden yazıya dökülmez).
3. Bitiş — adım: done (ya da durdurma koduyla failed); şifreli anahtar silinir.
DBOS'ta yalnızca kimlik ve sonuç kodu (§2); içerik ve hata metni yazılmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from modules.voice.contract import BATCH_WORKFLOW
from modules.voice.services.batch_service import BatchRunner, TransientBatchError

log = logging.getLogger("hisar.voice")
RECOVERY_MAX = 3
_runner: BatchRunner | None = None


def bind(runner: BatchRunner) -> None:
    """Süreç açılışında bağlanır (apps.voice_service.worker)."""
    global _runner
    _runner = runner


def _get() -> BatchRunner:
    if _runner is None:
        raise RuntimeError("toplu iş akışı bağlanmadı (apps.voice_service.worker)")
    return _runner


@DBOS.step()
async def _claim(tenant_id: str, batch_id: str) -> list:
    """Bekleyen kayıtların kimlikleri (yalnızca kimlik, §2)."""
    return await _get().claim(UUID(tenant_id), UUID(batch_id))


@DBOS.step(retries_allowed=True, max_attempts=4, interval_seconds=30, backoff_rate=2,
           should_retry=lambda exc: isinstance(exc, TransientBatchError))
async def _process(tenant_id: str, batch_id: str, item_id: str) -> str:
    try:
        return await _get().process(UUID(tenant_id), UUID(batch_id), UUID(item_id))
    except TransientBatchError:
        raise
    except Exception:  # noqa: BLE001 — hata metni DBOS'a yazılmaz; ayrıntı logda
        log.exception("voice.batch_item_error", extra={"batch_id": batch_id, "item_id": item_id})
        await _get().fail_item(UUID(tenant_id), UUID(item_id), "batch_item_error")
        return "failed"


@DBOS.step()
async def _fail_item(tenant_id: str, item_id: str, code: str) -> None:
    await _get().fail_item(UUID(tenant_id), UUID(item_id), code)


@DBOS.step()
async def _finish(tenant_id: str, batch_id: str, code: str) -> str:
    return await _get().finish(UUID(tenant_id), UUID(batch_id), code or None)


@DBOS.workflow(name=BATCH_WORKFLOW, max_recovery_attempts=RECOVERY_MAX)
async def run_batch(tenant_id: str, batch_id: str) -> str:
    items = await _claim(tenant_id, batch_id)
    if not items:
        return await _finish(tenant_id, batch_id, "")       # iptal / yok: running değilse dokunmaz
    for item_id in items:
        try:
            outcome = await _process(tenant_id, batch_id, item_id)
        except DBOSMaxStepRetriesExceeded:
            await _fail_item(tenant_id, item_id, "batch_item_unavailable")
            continue
        if outcome == "canceled":
            return "canceled"
        if outcome.startswith("abort:"):
            log.warning("voice.batch_aborted", extra={"batch_id": batch_id, "code": outcome[6:]})
            return await _finish(tenant_id, batch_id, outcome[6:])
    return await _finish(tenant_id, batch_id, "")
