"""sandbox-egress süreci (ADR-053; M1: `apps/` bileşimi, §15.19): `python -m apps.sandbox_egress.main`.
Vekil `modules/sandbox/adapters/egress_proxy.py`; burada yalnızca ayar ve dinleme. M1 adım 4'te squid'e geçer."""
from __future__ import annotations

import asyncio
import logging

from pydantic_settings import BaseSettings, SettingsConfigDict

from hisar_core.log import configure_logging
from modules.sandbox.adapters.egress_proxy import HEAD_MAX, EgressProxy

log = logging.getLogger("hisar.sandbox.egress")


class EgressSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    sandbox_egress_secret: str = ""
    listen_port: int = 3128
    max_connections: int = 200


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
