"""Çok parçalı tek dosya yükleme (M5): gövde okunmadan Content-Length tavanı, tek `file` alanı, form her durumda
kapanır. Doküman, sohbet eki, avatar, kurum logosu ve değerlendirme seti içe aktarması aynı kuralı
kullanır. Tabloda saklanan küçük görselin (asistan avatarı, kurum logosu) yanıtı da burada: ETag, 304, `nosniff`."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, BinaryIO

from fastapi import Request, Response
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError

MULTIPART_OVERHEAD = 64 * 1024     # sınır + başlıklar
# OpenAPI: gövde çok parçalı, tek `file` alanı (FastAPI imzadan çıkaramaz; form elle okunur)
UPLOAD_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
}}}}}
WEBP: dict[int | str, dict[str, Any]] = {200: {"content": {"image/webp": {}}}}      # OpenAPI: yanıt gövdesi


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


def webp_response(request: Request, image: bytes, sha256: str, cache_control: str) -> Response:
    etag = f'"{sha256}"'
    headers = {"ETag": etag, "Cache-Control": cache_control, "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(image, media_type="image/webp", headers=headers)
