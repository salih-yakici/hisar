"""Üretilen dosyaları indirme (ADR-042): yalnızca kendi kurumunda; üreten kullanıcı ya da owner/admin; süresi
dolmamış. İçerik loglanmaz; denetimde yalnızca boyut."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.harness.contract import GeneratedFile
from modules.harness.ports import HarnessScope
from modules.sandbox.contract import SandboxFiles

_NOT_FOUND = ("file_not_found", 404, "Dosya bulunamadı ya da indirme süresi doldu")


class FilesService:
    def __init__(self, scope: HarnessScope, files: SandboxFiles | None) -> None:
        self._scope, self._files = scope, files

    async def download(self, actor: Principal, file_id: UUID) -> tuple[GeneratedFile, bytes]:
        if self._files is None:
            raise AppError(*_NOT_FOUND)
        async with self._scope(actor.tenant_id) as uow:
            found = await uow.generated_files.get(file_id)
            if found is None or found.expires_at <= datetime.now(UTC) or (
                    found.user_subject != actor.subject and not actor.can(Perm.FILES_VIEW_ALL)):
                raise AppError(*_NOT_FOUND)                 # başkasının dosyası: varlığı da söylenmez
            await uow.audit.append("file.downloaded", resource=str(file_id), actor_type="user",
                                   detail={"by": actor.subject, "size": found.size})
        data = await self._files.read_generated(found.object_key)
        if data is None:
            raise AppError(*_NOT_FOUND)
        return found, data
