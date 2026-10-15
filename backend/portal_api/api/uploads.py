"""Çok parçalı tek dosya yükleme (M5): gövde okunmadan Content-Length tavanı, tek `file` alanı, form her durumda
kapanır. Doküman, sohbet eki, avatar ve değerlendirme seti içe aktarması aynı kuralı kullanır."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Request
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError

MULTIPART_OVERHEAD = 64 * 1024     # sınır + başlıklar
# OpenAPI: gövde çok parçalı, tek `file` alanı (FastAPI imzadan çıkaramaz; form elle okunur)
UPLOAD_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
}}}}}


@asynccontextmanager
async def single_file(request: Request, max_bytes: int, too_large: tuple[str, str],
                      overhead: int = MULTIPART_OVERHEAD) -> AsyncIterator[UploadFile]:
    """`too_large`: (hata kodu, ileti) — 413. Dosyanın kendisi sınırı ayrıca aşabilir; içeriği okuyan denetler."""
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    if int(length) > max_bytes + overhead:
        raise AppError(too_large[0], 413, too_large[1])
    form = await request.form(max_files=1, max_fields=1)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile) or file.size is None:
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        yield file
    finally:
        await form.close()
