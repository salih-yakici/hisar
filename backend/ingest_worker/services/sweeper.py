"""Süpürücü (docs/02 › Silme davranışı). Periyodik, idempotent. Geçiş — ANAYASA §15 madde 3: başka modüllerin
tablosuna dokunan süpürme olay / outbox'a taşınacak.

Kiracı kiracı çalışır; her kiracının verisi kendi RLS bağlamında okunur (göç 0009).
- processing'de takılı (işçi çöktü) → yeniden kuyruğa ya da deneme bitti → failed
- pending'de kalmış (kuyruğa atılamadı) → kuyruğa (aynı iş kimliği: kopya oluşmaz)
- yetim nesneler (DB'de karşılığı yok / eski veya yarım sürüm) → sil
- süresi dolmuş idempotency anahtarları (24 sa, docs/03) → sil (2. tur Y11)
- saklama süresi dolmuş asistan koşu özetleri (ADR-031, ASSISTANT_RUN_RETENTION_DAYS) → sil
- saklama süresi dolmuş portal konuşmaları (ADR-032, kurumun conversation_retention_days kısıtı) → sil
- gönderilmemiş sohbet ekleri (ADR-038, 24 sa) → sil
- çalıştırma API'si kayıtları (ADR-046, api_run_retention_days) → sil
- sandbox dosyaları (ADR-042): süresi dolan ham ek (chat_attachment_raw_ttl_h) ve üretilen dosya
  (sandbox_output_retention_days), konuşmanın çalışma alanı (sandbox_workspace_ttl_min, ADR-053) → nesne +
  kayıt sil. Nesne yaşına göre: konuşma silinmiş olsa da yetim kalmaz
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

from hisar_core.limits import Limit
from ingest_worker.ports import ClaimedDocument, Limits, ObjectStore, Queue, TenantDirectory, TenantJobScope

log = logging.getLogger("hisar.sweeper")
STUCK_AFTER = timedelta(minutes=30)
PENDING_AFTER = timedelta(minutes=2)
IDEMPOTENCY_TTL = timedelta(hours=24)
PENDING_ATTACHMENT_TTL = timedelta(hours=24)
# Onay bekleyen çalıştırmanın durumu (ADR-044): onay süresi (mcp_action_ttl_s, varsayılan 15 dk) çoktan geçmiş olur
AGENT_CHECKPOINT_TTL = timedelta(hours=24)


@dataclass
class SweepReport:
    requeued: int = 0
    timed_out: int = 0
    orphan_objects: int = 0
    idempotency_purged: int = 0
    runs_purged: int = 0
    conversations_purged: int = 0
    attachments_purged: int = 0
    checkpoints_purged: int = 0
    sandbox_purged: int = 0
    errors: list[str] = field(default_factory=list)


class Sweeper:
    def __init__(self, directory: TenantDirectory, scope: TenantJobScope, store: ObjectStore, queue: Queue,
                 max_attempts: int, run_retention: timedelta = timedelta(days=90),
                 limits: Limits | None = None) -> None:
        self._dir, self._scope, self._store, self._queue = directory, scope, store, queue
        self._max_attempts, self._run_retention, self._limits = max_attempts, run_retention, limits

    async def run(self) -> SweepReport:
        report = SweepReport()
        for tenant_id in await self._dir.tenant_ids():
            try:
                await self._sweep_tenant(tenant_id, report)
            except Exception as exc:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                report.errors.append(type(exc).__name__)
                log.warning("sweeper.tenant_failed", extra={"tenant_id": str(tenant_id), "error": type(exc).__name__})
        log.info("sweeper.done", extra={"requeued": report.requeued, "timed_out": report.timed_out,
                                        "orphan_objects": report.orphan_objects,
                                        "idempotency_purged": report.idempotency_purged,
                                        "runs_purged": report.runs_purged,
                                        "conversations_purged": report.conversations_purged,
                                        "attachments_purged": report.attachments_purged,
                                        "checkpoints_purged": report.checkpoints_purged,
                                        "sandbox_purged": report.sandbox_purged})
        return report

    async def _sweep_tenant(self, tenant_id: UUID, report: SweepReport) -> None:
        keep = None
        if self._limits is not None:
            keep = timedelta(days=(await self._limits.effective(tenant_id))[Limit.CONVERSATION_RETENTION_DAYS])
        async with self._scope(tenant_id) as jobs:
            candidates = await jobs.sweep_candidates(STUCK_AFTER, PENDING_AFTER)
            if keep is not None:
                report.conversations_purged += await jobs.purge_conversations(keep)
            report.idempotency_purged += await jobs.purge_idempotency(IDEMPOTENCY_TTL)
            report.runs_purged += await jobs.purge_assistant_runs(self._run_retention)
            report.attachments_purged += await jobs.purge_pending_attachments(PENDING_ATTACHMENT_TTL)
            report.checkpoints_purged += await jobs.purge_agent_checkpoints(AGENT_CHECKPOINT_TTL)
            await jobs.purge_sandbox_rows()
        if self._limits is not None:
            limits = await self._limits.effective(tenant_id)
            async with self._scope(tenant_id) as jobs:
                report.runs_purged += await jobs.purge_api_runs(timedelta(days=limits[Limit.API_RUN_RETENTION_DAYS]))
            doomed = [*await self._store.sandbox_expired(f"attachments/{tenant_id}/",
                                                         timedelta(hours=limits[Limit.CHAT_ATTACHMENT_RAW_TTL_H])),
                      *await self._store.sandbox_expired(
                          f"generated/{tenant_id}/", timedelta(days=limits[Limit.SANDBOX_OUTPUT_RETENTION_DAYS])),
                      # Kalıcı çalışma alanı (ADR-053): son kullanımdan sonra
                      *await self._store.sandbox_expired(
                          f"workspaces/{tenant_id}/", timedelta(minutes=limits[Limit.SANDBOX_WORKSPACE_TTL_MIN]))]
            await self._store.delete_sandbox(doomed)
            report.sandbox_purged += len(doomed)
        for c in candidates:
            if c.status == "processing" and c.attempts >= self._max_attempts:
                async with self._scope(tenant_id) as jobs:
                    await jobs.fail(ClaimedDocument(c.id, c.collection_id, "", "", c.version, (), c.attempts),
                                    "processing_timeout")
                report.timed_out += 1
                continue
            if c.status == "processing":
                async with self._scope(tenant_id) as jobs:
                    claimed = ClaimedDocument(c.id, c.collection_id, "", "", c.version, (), c.attempts)
                    await jobs.back_to_pending(claimed)
            await self._queue.enqueue(tenant_id, c.id, c.version)
            report.requeued += 1

        objects = await self._store.document_objects(tenant_id)
        if not objects:
            return
        async with self._scope(tenant_id) as jobs:
            existing = await jobs.existing(list(objects))
        doomed: list[str] = []
        for document_id, (_collection, keys) in objects.items():
            state = existing.get(document_id)
            if state is None:
                doomed += keys                                   # doküman silinmiş
                continue
            version, status = state
            for key in keys:
                v = _version_of(key)
                if v is None or v > version or (v < version and status == "ready"):
                    doomed.append(key)                           # yarım yükleme ya da artık gereksiz eski sürüm
        if doomed:
            await self._store.delete(doomed)
            report.orphan_objects += len(doomed)


def _version_of(key: str) -> int | None:
    last = key.rsplit("/", 1)[-1]
    return int(last[1:]) if last.startswith("v") and last[1:].isdigit() else None
