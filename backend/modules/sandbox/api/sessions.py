"""İç API (ADR-042): agent-service oturum açar, komut çalıştırır, dosya koyar / alır, kapatır. Kurum her istekte
çağıranın imzalı bildiriminden (`get_tenant`, SG F0.2), gövdeden değil."""
import asyncio
import base64
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from hisar_core.errors import AppError
from modules.sandbox.api.deps import Sessions, get_relay, get_sessions, get_tenant, require_service, same_tenant
from modules.sandbox.contract import DomainError, WorkspaceSpec, clean_pattern
from modules.sandbox.domain.spec import Limits
from modules.sandbox.ports import McpRelay

router = APIRouter(prefix="/v1", dependencies=[Depends(require_service)])


class LimitsIn(BaseModel):
    cpu_millis: int = Field(ge=1)
    memory_mb: int = Field(ge=16)
    pids: int = Field(ge=8)
    disk_mb: int = Field(ge=8)
    exec_timeout_s: int = Field(ge=1)
    ttl_s: int = Field(ge=10)


class WorkspaceIn(BaseModel):
    id: UUID                                  # konuşma
    max_mb: int = Field(ge=1, le=10_240)
    ttl_s: int = Field(ge=60, le=30 * 86400)
    max_count: int = Field(ge=1, le=1000)


class OpenIn(BaseModel):
    tenant_id: UUID | None = None             # eski çağıran; kurum bildirimden
    limits: LimitsIn
    concurrency: int = Field(ge=1, le=50)
    # Ağ çıkışı (ADR-053): kurumun desenleri (izin listesi ya da IE açık kipte `*` + `!` engeller); boş = ağsız
    domains: list[str] = Field(default_factory=list, max_length=1024)   # boyutu belirteç bütçesi sınırlar
    # Konuşmanın kalıcı alanı (M1 adım 5); destekleyen yolda oturum o alanda açılır
    workspace: WorkspaceIn | None = None
    # Tarayıcılı oturum (TA, ADR-078): ağlı olmalı (domains); MCP ucu /sessions/{id}/mcp
    browser: bool = False
    # Konuşmaya bağlı tarayıcı: aynı anahtarla açılan oturum, açıksa sürer (onay beklerken sayfa kalır)
    key: str | None = Field(default=None, pattern=r"^[0-9a-f]{24}$")


class OpenOut(BaseModel):
    id: str
    isolation: str             # gvisor | runc-dev
    network: bool = False      # oturum vekil üzerinden ağa çıkabiliyor mu
    persistent: bool = False   # çalışma alanı sandbox'ta kalıcı (agent-sandbox); değilse çağıran saklar
    browser: bool = False      # tarayıcılı oturum: MCP ucu /v1/sessions/{id}/mcp
    resumed: bool = False      # konuşmaya bağlı tarayıcı açık bulundu (sayfa durumu sürüyor)


class ExecIn(BaseModel):
    tenant_id: UUID | None = None             # eski çağıran; kurum bildirimden
    argv: list[str] = Field(min_length=1, max_length=50)
    timeout_s: int | None = Field(default=None, ge=1)


class ExecOut(BaseModel):
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    truncated: bool


class FileIn(BaseModel):
    path: str = Field(min_length=1, max_length=300)
    content_b64: str


class PutIn(BaseModel):
    tenant_id: UUID | None = None             # eski çağıran; kurum bildirimden
    files: list[FileIn] = Field(max_length=50)


class FileOut(BaseModel):
    path: str
    size: int
    content_b64: str


class ListOut(BaseModel):
    files: list[dict[str, Any]]


def _isolation(svc: Sessions) -> str:
    return "gvisor" if svc.runtime == "runsc" else "runc-dev"


@router.post("/sessions", response_model=OpenOut, status_code=201)
async def open_session(body: OpenIn, svc: Sessions = Depends(get_sessions), tenant: UUID = Depends(get_tenant)):
    same_tenant(body.tenant_id, tenant)
    try:
        domains = [clean_pattern(d) for d in body.domains]
    except DomainError as exc:
        raise AppError("validation_error", 422, str(exc)) from None
    ws = body.workspace
    workspace = WorkspaceSpec(ws.id, ws.max_mb, ws.ttl_s, ws.max_count) if ws else None
    session = await svc.open(tenant, Limits(**body.limits.model_dump()), body.concurrency, domains,
                             workspace, browser=body.browser, key=body.key if body.browser else None)
    return OpenOut(id=session.id, isolation=_isolation(svc), network=session.network,
                   persistent=session.persistent, browser=body.browser, resumed=session.resumed)


MCP_BODY_MAX = 1_048_576       # tek MCP isteği (araç argümanı); sayfa içeriği yanıtta, sınırı istemcide


@router.api_route("/sessions/{session_id}/mcp", methods=["GET", "POST", "DELETE"], include_in_schema=False)
async def browser_mcp(session_id: str, request: Request, tenant_id: UUID | None = None,
                      svc: Sessions = Depends(get_sessions), relay: McpRelay = Depends(get_relay),
                      tenant: UUID = Depends(get_tenant)):
    """Tarayıcılı oturumun MCP ucu (TA): istek kurumun alanındaki pod'a aktarılır (başka kurumun oturumu bulunmaz)."""
    same_tenant(tenant_id, tenant)
    body = await request.body()
    if len(body) > MCP_BODY_MAX:
        raise AppError("payload_too_large", 413, "İstek çok büyük")
    url = await svc.browser_url(tenant, session_id)
    given = {k.lower(): v for k, v in request.headers.items()}
    stored = None if "mcp-session-id" in given else await svc.browser_session(tenant, session_id)
    if stored:                       # başlatılmış oturuma dönüş: kimlik claim'den (bağlantılar arası sayfa kalır)
        given["mcp-session-id"] = stored
    status, headers, stream = await relay.forward(request.method, url, given, body)
    if "mcp-session-id" in headers and headers["mcp-session-id"] != stored and "mcp-session-id" not in \
            {k.lower() for k in request.headers}:
        await svc.remember_browser_session(tenant, session_id, headers["mcp-session-id"])
    return StreamingResponse(stream, status_code=status, headers=headers)


@router.post("/sessions/{session_id}/exec", response_model=ExecOut)
async def run(session_id: str, body: ExecIn, svc: Sessions = Depends(get_sessions),
              tenant: UUID = Depends(get_tenant)):
    same_tenant(body.tenant_id, tenant)
    r = await svc.exec(tenant, session_id, body.argv, body.timeout_s)
    return ExecOut(**r.__dict__)


@router.put("/sessions/{session_id}/files")
async def put_files(session_id: str, body: PutIn, svc: Sessions = Depends(get_sessions),
                    tenant: UUID = Depends(get_tenant)):
    same_tenant(body.tenant_id, tenant)
    try:
        files = {f.path: base64.b64decode(f.content_b64, validate=True) for f in body.files}
    except ValueError:
        raise AppError("validation_error", 422, "Dosya içeriği base64 olmalı") from None
    return {"written": await svc.put_files(tenant, session_id, files)}


@router.get("/sessions/{session_id}/file", response_model=FileOut)
async def get_file(session_id: str, path: str, tenant_id: UUID | None = None, svc: Sessions = Depends(get_sessions),
                   tenant: UUID = Depends(get_tenant)):
    same_tenant(tenant_id, tenant)
    data = await svc.get_file(tenant, session_id, path)
    if data is None:
        raise AppError("sandbox_file_not_found", 404, "Dosya yok")
    return FileOut(path=path, size=len(data), content_b64=base64.b64encode(data).decode())


@router.get("/sessions/{session_id}/list", response_model=ListOut)
async def list_files(session_id: str, path: str = ".", tenant_id: UUID | None = None,
                     svc: Sessions = Depends(get_sessions), tenant: UUID = Depends(get_tenant)):
    same_tenant(tenant_id, tenant)
    return ListOut(files=[{"path": p, "size": s} for p, s in await svc.list_files(tenant, session_id, path)])


@router.post("/sessions/{session_id}/renew", status_code=204)
async def renew(session_id: str, svc: Sessions = Depends(get_sessions), tenant: UUID = Depends(get_tenant)):
    """Süren koşunun oturumu (CAK): süreyi servis belirler, istekte alan yok."""
    await svc.renew(tenant, session_id)
    return Response(status_code=204)


ARCHIVE_BODY_S = 60


async def _body(request: Request, max_bytes: int) -> bytes:
    """Gövde akışta sayılır (bildirilen boyuta bakılmaz) ve süreyle sınırlıdır: yavaş gövde aktarım yerini tutmaz."""
    data = bytearray()
    try:
        async with asyncio.timeout(ARCHIVE_BODY_S):
            async for chunk in request.stream():
                data += chunk
                if len(data) > max_bytes:
                    raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
    except TimeoutError:
        raise AppError("sandbox_unavailable", 502, "Kod çalıştırma ortamına ulaşılamadı") from None
    return bytes(data)


@router.get("/sessions/{session_id}/archive", response_class=Response)
async def pack(session_id: str, max_bytes: int = Query(ge=1), svc: Sessions = Depends(get_sessions),
               tenant: UUID = Depends(get_tenant)):
    async with svc.archives.transfer():
        return Response(await svc.pack(tenant, session_id, max_bytes), media_type="application/gzip")


@router.put("/sessions/{session_id}/archive", status_code=204)
async def unpack(session_id: str, request: Request, svc: Sessions = Depends(get_sessions),
                 tenant: UUID = Depends(get_tenant)):
    async with svc.archives.transfer():
        await svc.unpack(tenant, session_id, await _body(request, svc.archives.max_bytes))
    return Response(status_code=204)


@router.delete("/sessions/{session_id}", status_code=204)
async def close(session_id: str, tenant_id: UUID | None = None, svc: Sessions = Depends(get_sessions),
                tenant: UUID = Depends(get_tenant)):
    same_tenant(tenant_id, tenant)
    await svc.close(tenant, session_id)
    return Response(status_code=204)
