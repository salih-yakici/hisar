"""Asistanı şablon olarak dışa aktarma (SD): kurumun owner / admin'i asistanını katalog biçiminde (YAML) indirir.
Bileşim burada: kaynak sürüm studio'dan, bağlantıların katalog kartı adları connections sözleşmesinden; dönüşüm
studio domain'inde (saf), YAML'a çevirme bu katmanda (iç katmanlarda yaml yok)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.connections import get_mcp_service
from apps.portal_api.wiring.studio import get_publishing_service
from apps.shared.api.templates import render
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.connections.contract import McpConnections
from modules.studio.contract import AssistantPublishing
from modules.studio.domain.template_export import export_template

router = APIRouter()


@router.get("/assistants/{assistant_id}/template-export", response_class=Response,
            responses={200: {"content": {"text/yaml": {}}}})
async def template_export(assistant_id: UUID, request: Request, version: int | None = None,
                          principal: Principal = Depends(current_principal),
                          svc: AssistantPublishing = Depends(get_publishing_service),
                          mcp: McpConnections = Depends(get_mcp_service)):
    assistant, definition, _ = await svc.export_source(principal, assistant_id, version)
    cards = tuple(c.catalog_slug for c in await mcp.list(principal) if c.slug in definition.mcp and c.catalog_slug)
    out = export_template(assistant.slug, assistant.name, assistant.description, definition,
                          catalog_skills=frozenset(request.app.state.skills), cards=cards,
                          collections=len(assistant.collection_ids), groups=len(assistant.allowed_groups),
                          max_tools=request.app.state.limit_defaults[Limit.TOOLS_PER_ASSISTANT])
    return Response(render(out), media_type="text/yaml; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{assistant.slug}.yaml"',
                             "Cache-Control": "no-store"})


