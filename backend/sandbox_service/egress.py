"""sandbox-egress (ADR-053): sandbox konteynerlerinin tek çıkışı. `python -m sandbox_service.egress`

Yalnızca HTTPS tüneli (CONNECT ad:443). Her istek oturum belirteci taşır (Proxy-Authorization); izin listesi
belirtecin içinde, imzalı. Ad vekilde çözülür ve YALNIZCA genel adreslere bağlanılır (özel / iç / metadata
reddi; DNS hilesi de buraya takılır: çözülen adrese bağlanılır). Düz HTTP, başka port, IP hedefi yok. İçerik
görülmez (TLS); loglanan: sonuç, kiracı izi, ad. Metrik portu YOK: vekil sandbox ağında, açtığı her port
sandbox'lardan erişilebilir olurdu (sayımlar Loki'den, `egress.allowed` / `egress.denied`).
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import socket
import time

from pydantic_settings import BaseSettings, SettingsConfigDict

from hisar_core.log import configure_logging
from hisar_core.sandbox_net import host_allowed
from sandbox_service.domain.egress import HTTPS_PORT, connect_target, proxy_token, public_address, verify

log = logging.getLogger("hisar.sandbox.egress")

HEAD_MAX = 8192
CONNECT_TIMEOUT_S = 10.0
IDLE_TIMEOUT_S = 120.0
TUNNEL_MAX_S = 900.0


class EgressSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    sandbox_egress_secret: str = ""
    listen_port: int = 3128
    max_connections: int = 200


async def _resolve(host: str) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, HTTPS_PORT, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(i[4][0] for i in infos))


class EgressProxy:
    def __init__(self, secret: str, resolve=_resolve, max_connections: int = 200, port: int = HTTPS_PORT,
                 is_public=public_address) -> None:
        """`port` / `is_public` yalnızca testlerde (yerel sahte sunucu)."""
        if not secret:
            raise RuntimeError("SANDBOX_EGRESS_SECRET tanımlı değil")
        self._secret, self._resolve, self._port, self._is_public = secret, resolve, port, is_public
        self._slots = asyncio.Semaphore(max_connections)

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            async with self._slots:
                await self._handle(reader, writer)
        except Exception as err:  # noqa: BLE001 — tek bağlantının hatası vekili düşürmez
            log.warning("egress.error", extra={"error": type(err).__name__})
        finally:
            with contextlib.suppress(Exception):
                writer.close()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError):
            return
        lines = head[:HEAD_MAX].decode("latin-1").split("\r\n")
        target = connect_target(lines[0])
        headers = {k.strip().lower(): v.strip() for k, _, v in (ln.partition(":") for ln in lines[1:] if ln)}
        grant = verify(self._secret, proxy_token(headers.get("proxy-authorization")) or "", time.time())
        if grant is None:
            return await self._deny(writer, 407, "auth", None, b"Proxy-Authenticate: Basic realm=\"hisar\"\r\n")
        if target is None or target[1] != HTTPS_PORT:
            return await self._deny(writer, 403, "method", grant.tenant_hint)
        host = target[0]
        if not host_allowed(host, grant.domains):
            return await self._deny(writer, 403, "domain", grant.tenant_hint, host=host)
        try:
            addresses = await asyncio.wait_for(self._resolve(host), CONNECT_TIMEOUT_S)
        except (OSError, TimeoutError):
            return await self._deny(writer, 502, "dns", grant.tenant_hint, host=host)
        # Adlardan biri bile iç adrese çözülüyorsa reddedilir (karışık kayıtla iç ağa sızma denemesi)
        if not addresses or not all(self._is_public(a) for a in addresses):
            return await self._deny(writer, 403, "address", grant.tenant_hint, host=host)
        try:
            up_reader, up_writer = await asyncio.wait_for(
                asyncio.open_connection(addresses[0], self._port), CONNECT_TIMEOUT_S)
        except (OSError, TimeoutError):
            return await self._deny(writer, 502, "connect", grant.tenant_hint, host=host)
        writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
        await writer.drain()
        log.info("egress.allowed", extra={"tenant_hint": grant.tenant_hint, "host": host})
        try:
            await asyncio.wait_for(asyncio.gather(_pipe(reader, up_writer), _pipe(up_reader, writer)), TUNNEL_MAX_S)
        except TimeoutError:
            pass
        finally:
            with contextlib.suppress(Exception):
                up_writer.close()

    async def _deny(self, writer: asyncio.StreamWriter, status: int, reason: str, tenant_hint: str | None,
                    extra: bytes = b"", host: str | None = None) -> None:
        log.info("egress.denied", extra={"reason": reason, "tenant_hint": tenant_hint, "host": host})
        text = {403: "Forbidden", 407: "Proxy Authentication Required", 502: "Bad Gateway"}[status]
        body = f"sandbox-egress: {reason}\n".encode()
        writer.write(f"HTTP/1.1 {status} {text}\r\n".encode() + extra
                     + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
        with contextlib.suppress(Exception):
            await writer.drain()


async def _pipe(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
    try:
        while True:
            chunk = await asyncio.wait_for(src.read(65536), IDLE_TIMEOUT_S)
            if not chunk:
                break
            dst.write(chunk)
            await dst.drain()
    except (OSError, TimeoutError, asyncio.IncompleteReadError):
        pass
    finally:
        with contextlib.suppress(Exception):
            dst.close()


async def main() -> None:
    settings = EgressSettings()
    proxy = EgressProxy(settings.sandbox_egress_secret, max_connections=settings.max_connections)
    server = await asyncio.start_server(proxy.handle, "0.0.0.0", settings.listen_port, limit=HEAD_MAX)
    log.info("egress.ready", extra={"port": settings.listen_port})
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    configure_logging("sandbox-egress")
    asyncio.run(main())
