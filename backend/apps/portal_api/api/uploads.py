"""Çok parçalı tek dosya yükleme (M5): gövde okunmadan Content-Length tavanı, tek `file` alanı, form her durumda
kapanır. Doküman, sohbet eki, avatar ve değerlendirme seti içe aktarması aynı kuralı kullanır."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import BinaryIO

from fastapi import Request
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError

MULTIPART_OVERHEAD = 64 * 1024     # sınır + başlıklar
# OpenAPI: gövde çok parçalı, tek `file` alanı (FastAPI imzadan çıkaramaz; form elle okunur)
UPLOAD_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
}}}}}


@dataclass(frozen=True)
class SingleFile:
    """Formdaki tek dosya; Starlette `UploadFile.size`'ı isteğe bağlı tipler, burada denetlenmiş."""
    upload: UploadFile
    size: int

    @property
    def filename(self) -> str | None:
        return self.upload.filename

    @property
    def file(self) -> BinaryIO:
        return self.upload.file

    async def read(self, size: int = -1) -> bytes:
        return await self.upload.read(size)


@asynccontextmanager
async def single_file(request: Request, max_bytes: int, too_large: AppError,
                      overhead: int = MULTIPART_OVERHEAD) -> AsyncGenerator[SingleFile]:
    """`too_large`: sınır aşılınca dönen 413 hatası (uca özgü kod). Dosyanın kendisi sınırı ayrıca aşabilir; içeriği
    okuyan denetler."""
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    if int(length) > max_bytes + overhead:
        raise too_large
    form = await request.form(max_files=1, max_fields=1)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile) or file.size is None:
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        yield SingleFile(file, file.size)
    finally:
        await form.close()
