"""Nesne deposu istemcisi (ANAYASA §3 B5, §8; ADR-028): S3 uyumlu RustFS, aiobotocore ile (botocore üzerine async).

Modüllerin `ObjectStore` adaptörleri bunu kullanır; satıcı tipi adaptörlerin dışına çıkmaz. Her servis kullanıcısı
yalnızca kendi kovasına / önekine yetkilidir (infra/objectstore politikaları, security Z7). Hata sınırda bir kez
loglanır (ANAYASA §4.3): `storage.error`, `error_code`, `operation`, `duration_ms`.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from dataclasses import dataclass
from datetime import datetime
from typing import Any, BinaryIO

from aiobotocore.config import AioConfig
from aiobotocore.session import get_session
from aiohttp import ClientError as HttpError
from botocore.exceptions import BotoCoreError, ClientError

log = logging.getLogger("hisar.storage")

_DELETE_BATCH = 1000                       # S3 DeleteObjects üst sınırı
_MISSING = {"NoSuchKey", "404", "NotFound"}
_CONFIG = AioConfig(
    signature_version="s3v4",
    s3={"addressing_style": "path"},
    connect_timeout=5, read_timeout=60,
    retries={"max_attempts": 3, "mode": "standard"},
)


class StorageError(Exception):
    """Depo erişilemez ya da işlemi reddetti. Nesnenin yokluğu hata değildir (`None` döner)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class S3Config:
    endpoint: str                          # host:port (RustFS)
    access_key: str
    secret_key: str
    secure: bool = False
    region: str = "us-east-1"


@dataclass(frozen=True)
class ObjectInfo:
    key: str
    last_modified: datetime


class _Missing(Exception):
    pass


class S3Bucket:
    """Tek kovaya bağlı async istemci. Bağlantı ilk kullanımda açılır, `aclose` ile kapanır."""

    def __init__(self, config: S3Config, bucket: str) -> None:
        self._cfg, self.bucket = config, bucket
        self._stack: AsyncExitStack | None = None
        self._client: Any = None
        self._lock = asyncio.Lock()

    async def put(self, key: str, data: bytes | BinaryIO, content_type: str, size: int | None = None) -> None:
        if not isinstance(data, bytes):
            data.seek(0)
        length = len(data) if isinstance(data, bytes) else size
        extra = {"ContentLength": length} if length is not None else {}
        await self._call("put_object", Bucket=self.bucket, Key=key, Body=data, ContentType=content_type, **extra)

    async def get(self, key: str) -> bytes | None:
        try:
            response = await self._call("get_object", Bucket=self.bucket, Key=key)
        except _Missing:
            return None
        async with response["Body"] as body:
            try:
                return await body.read()
            except (HttpError, OSError) as exc:
                raise self._fail("get_object", type(exc).__name__, time.perf_counter()) from exc

    async def modified(self, key: str) -> datetime | None:
        try:
            return (await self._call("head_object", Bucket=self.bucket, Key=key))["LastModified"]
        except _Missing:
            return None

    async def list(self, prefix: str) -> AsyncIterator[ObjectInfo]:
        client, started = await self._open(), time.perf_counter()
        try:
            async for page in client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix):
                for obj in page.get("Contents", []):
                    yield ObjectInfo(obj["Key"], obj["LastModified"])
        except (ClientError, BotoCoreError, HttpError, OSError) as exc:
            raise self._fail("list_objects_v2", _code(exc), started) from exc

    async def delete(self, keys: list[str]) -> int:
        for start in range(0, len(keys), _DELETE_BATCH):
            batch = [{"Key": k} for k in keys[start:start + _DELETE_BATCH]]
            result = await self._call("delete_objects", Bucket=self.bucket, Delete={"Objects": batch, "Quiet": True})
            if result.get("Errors"):
                raise self._fail("delete_objects", str(result["Errors"][0].get("Code", "delete_failed")),
                                 time.perf_counter())
        return len(keys)

    async def delete_prefix(self, prefix: str) -> int:
        return await self.delete([o.key async for o in self.list(prefix)])

    async def aclose(self) -> None:
        if self._stack is not None:
            await self._stack.aclose()
            self._stack, self._client = None, None

    async def _call(self, operation: str, **params: Any) -> Any:
        client, started = await self._open(), time.perf_counter()
        try:
            return await getattr(client, operation)(**params)
        except ClientError as exc:
            if _code(exc) in _MISSING:
                raise _Missing from None
            raise self._fail(operation, _code(exc), started) from exc
        except (BotoCoreError, HttpError, OSError) as exc:
            raise self._fail(operation, type(exc).__name__, started) from exc

    def _fail(self, operation: str, code: str, started: float) -> StorageError:
        log.warning("storage.error", exc_info=True, extra={
            "error_code": code, "operation": operation, "bucket": self.bucket,
            "duration_ms": round((time.perf_counter() - started) * 1000)})
        return StorageError(code)

    async def _open(self) -> Any:
        if self._client is None:
            async with self._lock:
                if self._client is None:
                    stack = AsyncExitStack()
                    scheme = "https" if self._cfg.secure else "http"
                    self._client = await stack.enter_async_context(get_session().create_client(
                        "s3", endpoint_url=f"{scheme}://{self._cfg.endpoint}", region_name=self._cfg.region,
                        aws_access_key_id=self._cfg.access_key, aws_secret_access_key=self._cfg.secret_key,
                        config=_CONFIG))
                    self._stack = stack
        return self._client


def _code(exc: Exception) -> str:
    if isinstance(exc, ClientError):
        return str(exc.response.get("Error", {}).get("Code", "client_error"))
    return type(exc).__name__
