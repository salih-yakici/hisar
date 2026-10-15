"""Üretilen dosyayı indir (ADR-042, docs/03 › Dosyalar). Her zaman ek olarak; satır içi gösterim yok."""
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.harness import get_files_service
from hisar_core.identity import Principal
from modules.harness.services.files import FilesService

router = APIRouter(prefix="/files", tags=["files"])


@router.get("/{file_id}", response_class=Response, responses={200: {"content": {"application/octet-stream": {}}}})
async def download(file_id: UUID, principal: Principal = Depends(current_principal),
                   svc: FilesService = Depends(get_files_service)):
    found, data = await svc.download(principal, file_id)
    ascii_name = found.name.encode("ascii", "replace").decode().replace('"', "_")
    return Response(content=data, media_type=found.served_type, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(found.name)}",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
        "Content-Security-Policy": "default-src 'none'; sandbox",
    })
