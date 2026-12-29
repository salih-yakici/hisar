"""`Sandboxes` sözleşmesinin HTTP uygulaması (harness → sandbox-service; M1 adım 3): iç ağ, servis belirteci ve her
istekte kasada imzalı iş belirteci (SG F2 K3, `hisar_core.job_token`). İçerik loglanmaz (ANAYASA §7.7)."""
from __future__ import annotations

import base64
from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import AppError, relay
from hisar_core.job_token import JOB_TOKEN_HEADER, JobTokens
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.sandbox.contract import ExecOutcome, SandboxSession, WorkspaceSpec

# sandbox-service'in aktarılan kodları (ADR-095 aktarım kuralı); gerisi sandbox_unavailable 502
SANDBOX_ERRORS = {"sandbox_busy": 429, "browser_not_configured": 409, "sandbox_session_not_found": 404,
                  "sandbox_file_not_found": 404, "sandbox_file_too_large": 413, "sandbox_write_failed": 422,
                  "payload_too_large": 413, "validation_error": 422}

RENEW_S = 10                               # yenileme aralığından (15 sn) kısa


class HttpSandboxes:
    def __init__(self, client: httpx.AsyncClient, base_url: str, token: str, jobs: JobTokens, *, timeout_s: float,
                 open_timeout_s: float) -> None:
        """`timeout_s`: çağrının varsayılan süresi; `open_timeout_s`: oturum açılışı (hazır olma beklemesi dahil)."""
        self._c, self._base, self._token, self._jobs = client, base_url.rstrip("/"), token, jobs
        self._timeout, self._open_timeout = timeout_s, open_timeout_s

    async def _headers(self, tenant_id: UUID) -> dict[str, str]:
        """Servis belirteci + o kurumun kasada imzalı iş belirteci (süresince önbellekte, bitmeden yenilenir)."""
        return {SERVICE_TOKEN_HEADER: self._token, JOB_TOKEN_HEADER: await self._jobs.for_tenant(tenant_id)}

    async def _call(self, method: str, path: str, tenant_id: UUID, wait_s: float | None = None,
                    **kw: Any) -> httpx.Response:
        try:
            r = await self._c.request(method, self._base + path, headers=await self._headers(tenant_id),
                                      timeout=wait_s or self._timeout, **kw)
        except httpx.HTTPError:
            raise AppError("sandbox_unavailable", 502, "Kod çalıştırma ortamına ulaşılamadı") from None
        if r.is_error:
            raise relay(r.status_code, _json(r), "sandbox_unavailable", SANDBOX_ERRORS)
        return r

    async def open(self, tenant_id: UUID, limits: dict[str, int], concurrency: int,
                   domains: tuple[str, ...] = (), workspace: WorkspaceSpec | None = None,
                   *, browser: bool = False, key: str | None = None) -> SandboxSession:
        payload: dict[str, Any] = {"tenant_id": str(tenant_id), "limits": limits, "concurrency": concurrency,
                         "domains": list(domains), "browser": browser, "key": key}
        if workspace is not None:
            payload["workspace"] = {"id": str(workspace.id), "max_mb": workspace.max_mb, "ttl_s": workspace.ttl_s,
                                    "max_count": workspace.max_count}
        body = (await self._call("POST", "/v1/sessions", tenant_id, wait_s=self._open_timeout, json=payload)).json()
        return SandboxSession(body["id"], body["isolation"], bool(body.get("persistent")), bool(body.get("resumed")))

    async def browser_endpoint(self, tenant_id: UUID, session_id: str) -> tuple[str, dict[str, str]]:
        return f"{self._base}/v1/sessions/{session_id}/mcp?tenant_id={tenant_id}", await self._headers(tenant_id)

    async def exec(self, tenant_id: UUID, session_id: str, argv: list[str],
                   timeout_s: int | None = None) -> ExecOutcome:
        r = await self._call("POST", f"/v1/sessions/{session_id}/exec", tenant_id, wait_s=(timeout_s or 300) + 30,
                             json={"tenant_id": str(tenant_id), "argv": argv, "timeout_s": timeout_s})
        b = r.json()
        return ExecOutcome(b["exit_code"], b["stdout"], b["stderr"], b["duration_ms"], b["timed_out"], b["truncated"])

    async def put_files(self, tenant_id: UUID, session_id: str, files: dict[str, bytes]) -> None:
        if not files:
            return
        await self._call("PUT", f"/v1/sessions/{session_id}/files", tenant_id, wait_s=120.0, json={
            "tenant_id": str(tenant_id),
            "files": [{"path": p, "content_b64": base64.b64encode(d).decode()} for p, d in files.items()]})

    async def get_file(self, tenant_id: UUID, session_id: str, path: str) -> bytes | None:
        try:
            r = await self._call("GET", f"/v1/sessions/{session_id}/file", tenant_id, wait_s=120.0,
                                 params={"tenant_id": str(tenant_id), "path": path})
        except AppError as exc:
            if exc.code == "sandbox_file_not_found":
                return None
            raise
        return base64.b64decode(r.json()["content_b64"])

    async def list_files(self, tenant_id: UUID, session_id: str, path: str) -> list[tuple[str, int]]:
        r = await self._call("GET", f"/v1/sessions/{session_id}/list", tenant_id,
                             params={"tenant_id": str(tenant_id), "path": path})
        return [(f["path"], int(f["size"])) for f in r.json()["files"]]

    async def renew(self, tenant_id: UUID, session_id: str) -> None:
        await self._call("POST", f"/v1/sessions/{session_id}/renew", tenant_id, wait_s=RENEW_S)

    async def pack(self, tenant_id: UUID, session_id: str, max_bytes: int) -> bytes:
        return (await self._call("GET", f"/v1/sessions/{session_id}/archive", tenant_id, wait_s=120.0,
                                 params={"max_bytes": max_bytes})).content

    async def unpack(self, tenant_id: UUID, session_id: str, data: bytes) -> None:
        await self._call("PUT", f"/v1/sessions/{session_id}/archive", tenant_id, wait_s=120.0, content=data)

    async def close(self, tenant_id: UUID, session_id: str) -> None:
        try:
            await self._call("DELETE", f"/v1/sessions/{session_id}", tenant_id, params={"tenant_id": str(tenant_id)})
        except AppError as exc:
            if exc.code != "sandbox_session_not_found":
                raise


def _json(r: httpx.Response) -> object:
    try:
        return r.json()
    except ValueError:
        return None
