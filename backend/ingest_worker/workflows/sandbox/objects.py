"""Sandbox kovası süpürmesi (ADR-042, ADR-053): nesne yaşına göre, kiracı öneki altında.

- ham sohbet eki (`attachments/`): `chat_attachment_raw_ttl_h`;
- üretilen dosya (`generated/`): `sandbox_output_retention_days` (kaydını runs-worker siler);
- konuşmanın çalışma alanı (`workspaces/`): son kullanımdan `sandbox_workspace_ttl_min` sonra.

Kayda değil nesne yaşına bakar: konuşma ya da kayıt silinmiş olsa da nesne yetim kalmaz. Silme yetkisi yalnızca
ingest-worker'ın kullanıcısında (security Z7); ajan süreci yalnızca yazar ve okur.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from hisar_core.limits import Limit
from ingest_worker.ports import ObjectStore, TenantDirectory, TenantLimits

log = logging.getLogger("hisar.sandbox")


class SandboxObjectSweep:
    def __init__(self, directory: TenantDirectory, store: ObjectStore, limits: TenantLimits) -> None:
        self._dir, self._store, self._limits = directory, store, limits

    async def run(self) -> int:
        deleted = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                limits = await self._limits.effective(tenant_id)
                doomed = [
                    *await self._store.sandbox_expired(
                        f"attachments/{tenant_id}/", timedelta(hours=limits[Limit.CHAT_ATTACHMENT_RAW_TTL_H])),
                    *await self._store.sandbox_expired(
                        f"generated/{tenant_id}/", timedelta(days=limits[Limit.SANDBOX_OUTPUT_RETENTION_DAYS])),
                    *await self._store.sandbox_expired(
                        f"workspaces/{tenant_id}/", timedelta(minutes=limits[Limit.SANDBOX_WORKSPACE_TTL_MIN]))]
                await self._store.delete_sandbox(doomed)
                deleted += len(doomed)
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("sandbox.sweep_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if deleted:
            log.info("sandbox.swept", extra={"objects": deleted})
        return deleted
