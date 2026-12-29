"""Sandbox kovası süpürmesi (ADR-042): nesne yaşına göre, kiracı öneki altında.

- ham sohbet eki (`attachments/`): `chat_attachment_raw_ttl_h`;
- üretilen dosya (`generated/`): `sandbox_output_retention_days` (kaydını runs-worker siler);
- konuşmanın çalışma alanı arşivi (`workspaces/`, CAK): `sandbox_workspace_ttl_min` (son kayıttan sonra).

Kayda değil nesne yaşına bakar: konuşma ya da kayıt silinmiş olsa da nesne yetim kalmaz. Silme yetkisi yalnızca
ingest-worker'ın kullanıcısında (security Z7; süreç bağlar); ajan süreci yalnızca yazar ve okur.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from hisar_core.limits import Limit
from modules.platform.contract import TenantDirectory, TenantLimits
from modules.sandbox.ports import SandboxObjects

log = logging.getLogger("hisar.sandbox")


class SandboxObjectSweep:
    def __init__(self, directory: TenantDirectory, objects: SandboxObjects, limits: TenantLimits) -> None:
        self._dir, self._objects, self._limits = directory, objects, limits

    async def run(self) -> int:
        deleted = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                limits = await self._limits.effective(tenant_id)
                doomed = [
                    *await self._objects.expired(
                        f"attachments/{tenant_id}/", timedelta(hours=limits[Limit.CHAT_ATTACHMENT_RAW_TTL_H])),
                    *await self._objects.expired(
                        f"generated/{tenant_id}/", timedelta(days=limits[Limit.SANDBOX_OUTPUT_RETENTION_DAYS])),
                    *await self._objects.expired(
                        f"workspaces/{tenant_id}/", timedelta(minutes=limits[Limit.SANDBOX_WORKSPACE_TTL_MIN]))]
                await self._objects.delete(doomed)
                deleted += len(doomed)
            except Exception:
                log.warning("sandbox.sweep_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if deleted:
            log.info("sandbox.swept", extra={"objects": deleted})
        return deleted
