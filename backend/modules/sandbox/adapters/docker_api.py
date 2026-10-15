"""Docker Engine API istemcisi — YALNIZCA süzgeçli vekile (sandbox-docker-api) gider; soket hiç görülmez."""
from __future__ import annotations

import httpx

from hisar_core.errors import AppError


class DockerApi:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._c = client

    async def create(self, spec: dict) -> str:
        r = await self._c.post("/containers/create", json=spec)
        if r.status_code != 201:
            raise AppError("sandbox_unavailable", 503, f"Sandbox açılamadı ({r.status_code})")
        return str(r.json()["Id"])

    async def start(self, container_id: str) -> None:
        r = await self._c.post(f"/containers/{container_id}/start")
        if r.status_code not in (204, 304):
            raise AppError("sandbox_unavailable", 503, f"Sandbox başlatılamadı ({r.status_code})")

    async def exec(self, container_id: str, body: dict, max_bytes: int, timeout_s: float) -> tuple[bytes, int | None]:
        r = await self._c.post(f"/containers/{container_id}/exec", json=body)
        if r.status_code != 201:
            raise AppError("sandbox_unavailable", 503, f"Komut başlatılamadı ({r.status_code})")
        exec_id = r.json()["Id"]
        data = bytearray()
        async with self._c.stream("POST", f"/exec/{exec_id}/start", json={"Detach": False, "Tty": False},
                                  timeout=httpx.Timeout(timeout_s, connect=5.0)) as resp:
            async for chunk in resp.aiter_raw():
                data.extend(chunk)
                if len(data) > max_bytes:
                    break                      # fazlası okunmaz; komut süre sınırıyla zaten biter
        info = await self._c.get(f"/exec/{exec_id}/json")
        code = info.json().get("ExitCode") if info.status_code == 200 else None
        return bytes(data), code

    async def state(self, container_id: str) -> dict | None:
        r = await self._c.get(f"/containers/{container_id}/json")
        return r.json().get("State") if r.status_code == 200 else None

    async def remove(self, container_id: str) -> None:
        await self._c.delete(f"/containers/{container_id}", params={"force": "true"})

    async def list(self) -> list[dict]:
        r = await self._c.get("/containers/json")
        return r.json() if r.status_code == 200 else []
