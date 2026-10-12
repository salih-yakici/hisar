"""MCP Streamable HTTP (JSON-RPC 2.0, application/json yanıt): LiteLLM bağlantı başına bu uca gelir (ADR-051).

`/t/<kiracı>/c/<bağlantı>/mcp` — belirteç bağlantıya özgü; kiracı ve bağlantı yoldan, sorgular RLS + açık
tenant_id ile süzülür. Desteklenen yöntemler: initialize, tools/list, tools/call, ping; bildirimler 202.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from api_bridge.api.auth import check_connection_token
from api_bridge.dependencies import get_bridge_service
from api_bridge.services.bridge import BridgeService
from hisar_core.errors import AppError

router = APIRouter()


async def _handle(msg: dict, svc: BridgeService, tenant_id: UUID, connection_id: UUID) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:                                          # bildirim (notifications/initialized)
        return None
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    try:
        if method == "initialize":
            result: dict = {"protocolVersion": params.get("protocolVersion", "2025-03-26"),
                            "capabilities": {"tools": {}}, "serverInfo": {"name": "hisar-api-bridge", "version": "1"}}
        elif method == "tools/list":
            result = {"tools": await svc.tools(tenant_id, connection_id)}
        elif method == "tools/call":
            args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
            text, error = await svc.call(tenant_id, connection_id, str(params.get("name") or ""), args)
            result = {"content": [{"type": "text", "text": text}], "isError": error}
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Yöntem yok"}}
    except AppError as exc:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": exc.message}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


@router.post("/t/{tenant_id}/c/{connection_id}/mcp")
async def mcp(tenant_id: UUID, connection_id: UUID, request: Request,
              svc: BridgeService = Depends(get_bridge_service)):
    check_connection_token(request, tenant_id, connection_id)
    try:
        body = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON değil"}}, 400)
    batch = body if isinstance(body, list) else [body]
    replies = [r for r in [await _handle(m, svc, tenant_id, connection_id) for m in batch[:20]
                           if isinstance(m, dict)] if r]
    if not replies:
        return Response(status_code=202)
    return JSONResponse(replies if isinstance(body, list) else replies[0])


@router.get("/t/{tenant_id}/c/{connection_id}/mcp")
async def no_sse(tenant_id: UUID, connection_id: UUID):        # SSE akışı sunulmaz
    return Response(status_code=405)


@router.delete("/t/{tenant_id}/c/{connection_id}/mcp")
async def end_session(tenant_id: UUID, connection_id: UUID):
    return Response(status_code=200)
