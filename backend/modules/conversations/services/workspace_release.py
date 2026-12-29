"""Silinen konuşmaların çalışma alanı arşivleri (CAK): satırı silen işlem bittikten sonra silinir. Hata isteği bozmaz
ama sayılır; kalan nesneyi (süren koşunun yeniden yazdığı dahil) süpürücü `sandbox_workspace_ttl_min` sonunda toplar.
Konuşma kimliği loglanmaz."""
from __future__ import annotations

import logging
from uuid import UUID

from hisar_core.errors import AppError
from modules.sandbox.contract import SandboxFiles

log = logging.getLogger("hisar.conversations")


async def release_workspaces(files: SandboxFiles | None, tenant_id: UUID, conversation_ids: list[UUID]) -> None:
    if not conversation_ids or files is None:
        return
    try:
        await files.delete_workspaces(tenant_id, conversation_ids)
    except AppError as exc:
        log.warning("conversations.workspace_delete_failed", extra={"objects": len(conversation_ids), "code": exc.code})
