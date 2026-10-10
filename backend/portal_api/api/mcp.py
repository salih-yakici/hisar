from uuid import UUID

from fastapi import APIRouter, Depends, Response

from hisar_core.identity import Principal
from portal_api.api.schemas import (
    McpCatalogOut,
    McpConnectIn,
    McpConnectionOut,
    McpContextIn,
    McpCredentialsIn,
    McpToolOut,
    McpToolsIn,
    McpToolsOut,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import get_mcp_service
from portal_api.domain.mcp import McpConnection
from portal_api.services.mcp_service import McpService

router = APIRouter(prefix="/mcp")


def _out(c: McpConnection) -> McpConnectionOut:
    return McpConnectionOut(id=c.id, slug=c.slug, name=c.name, catalog_slug=c.catalog_slug, url=c.url,
                            hosting=c.hosting, status=c.status, review_note=c.review_note,
                            enabled_tools=list(c.enabled_tools), write_tools=list(c.write_tools),
                            context=c.context, created_at=c.created_at, reviewed_at=c.reviewed_at)


@router.get("/catalog", response_model=list[McpCatalogOut])
async def catalog(principal: Principal = Depends(current_principal), svc: McpService = Depends(get_mcp_service)):
    return [McpCatalogOut(slug=c.slug, name=c.name, vendor=c.vendor, category=c.category, hosting=c.hosting,
                          data_leaves=c.data_leaves, connectable=c.connectable, auth=c.auth,
                          description=c.description, url=c.url, context_label=c.context_label,
                          context_placeholder=c.context_placeholder, context_required=c.context_required)
            for c in svc.catalog()]


@router.get("/connections", response_model=list[McpConnectionOut])
async def connections(principal: Principal = Depends(current_principal), svc: McpService = Depends(get_mcp_service)):
    return [_out(c) for c in await svc.list(principal)]


@router.post("/connections", response_model=McpConnectionOut, status_code=201)
async def connect(body: McpConnectIn, principal: Principal = Depends(current_principal),
                  svc: McpService = Depends(get_mcp_service)):
    return _out(await svc.connect(principal, name=body.name, catalog_slug=body.catalog_slug, url=body.url,
                                  auth=body.auth, secret=body.secret, user_id=None, context=body.context))


@router.get("/connections/{connection_id}/tools", response_model=McpToolsOut)
async def tools(connection_id: UUID, principal: Principal = Depends(current_principal),
                svc: McpService = Depends(get_mcp_service)):
    connection, available = await svc.tools(principal, connection_id)
    enabled, writes = set(connection.enabled_tools), set(connection.write_tools)
    return McpToolsOut(connection=_out(connection), tools=[
        McpToolOut(name=t.name, title=t.title, description=t.description, read_only=t.read_only,
                   destructive=t.destructive, schema_tokens=t.schema_tokens, enabled=t.name in enabled,
                   write_enabled=t.name in writes)
        for t in available])


@router.put("/connections/{connection_id}/tools", response_model=McpConnectionOut)
async def set_tools(connection_id: UUID, body: McpToolsIn, principal: Principal = Depends(current_principal),
                    svc: McpService = Depends(get_mcp_service)):
    return _out(await svc.set_tools(principal, connection_id, body.tools, body.write_tools))


@router.patch("/connections/{connection_id}", response_model=McpConnectionOut)
async def set_context(connection_id: UUID, body: McpContextIn, principal: Principal = Depends(current_principal),
                      svc: McpService = Depends(get_mcp_service)):
    return _out(await svc.set_context(principal, connection_id, body.context))


@router.put("/connections/{connection_id}/credentials", response_model=McpConnectionOut)
async def update_credentials(connection_id: UUID, body: McpCredentialsIn,
                             principal: Principal = Depends(current_principal),
                             svc: McpService = Depends(get_mcp_service)):
    return _out(await svc.update_credentials(principal, connection_id, body.auth, body.secret))


@router.delete("/connections/{connection_id}", status_code=204)
async def delete(connection_id: UUID, principal: Principal = Depends(current_principal),
                 svc: McpService = Depends(get_mcp_service)):
    await svc.delete(principal, connection_id)
    return Response(status_code=204)
