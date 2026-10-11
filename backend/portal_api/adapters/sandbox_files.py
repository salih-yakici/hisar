"""Sandbox dosyaları (ADR-042): portal-files kullanıcısı — ham eki yazar / siler, üretilen dosyayı okur.
Başka kova ya da önek yetkisi yok (infra/minio/sandbox-portal-policy.json)."""
from __future__ import annotations

import contextlib
import io

from minio import Minio
from minio.error import S3Error
from starlette.concurrency import run_in_threadpool
from urllib3.exceptions import HTTPError

from hisar_core.errors import AppError


class MinioSandboxFiles:
    def __init__(self, client: Minio, bucket: str) -> None:
        self._c, self._bucket = client, bucket

    async def put_raw(self, key: str, data: bytes, content_type: str) -> None:
        try:
            await run_in_threadpool(self._c.put_object, self._bucket, key, io.BytesIO(data), len(data),
                                    content_type=content_type)
        except (S3Error, HTTPError, OSError) as exc:
            raise AppError("storage_unavailable", 502, f"Depolama hatası: {type(exc).__name__}") from None

    async def delete_raw(self, key: str) -> None:
        with contextlib.suppress(S3Error, HTTPError, OSError):     # süpürücü süresi dolunca yine siler
            await run_in_threadpool(self._c.remove_object, self._bucket, key)

    async def read_generated(self, key: str) -> bytes | None:
        def _read() -> bytes | None:
            try:
                r = self._c.get_object(self._bucket, key)
            except S3Error:
                return None
            try:
                return r.read()
            finally:
                r.close()
                r.release_conn()
        try:
            return await run_in_threadpool(_read)
        except (HTTPError, OSError) as exc:
            raise AppError("storage_unavailable", 502, f"Depolama hatası: {type(exc).__name__}") from None
