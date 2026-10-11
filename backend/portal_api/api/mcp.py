from uuid import UUID

from fastapi import APIRouter, Depends, Response

from hisar_core.identity import Principal
from hisar_core.tool_rules import Condition, ToolRule
from portal_api.api.schemas import (
    McpCatalogOut,
    McpConnectIn,
    McpConnectionOut,
    McpContextIn,
    McpCredentialsIn,
    McpToolOut,
    McpToolsIn,
    McpToolsOut,
    ToolRuleConditionIO,
    ToolRuleIn,
    ToolRuleOut,
    ToolRulesOrderIn,
    ToolRuleTestIn,
    ToolRuleTestOut,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import get_mcp_service, get_tool_rules_service
from portal_api.domain.mcp import McpConnection
from portal_api.services.mcp_service import McpService
from portal_api.services.tool_rules_service import ToolRulesService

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
                   write_enabled=t.name in writes, input_schema=t.input_schema)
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


# --- kurum araç kuralları (ADR-049) ---------------------------------------------------------------------------
def _rule_out(rule: ToolRule, warnings: tuple[str, ...] = ()) -> ToolRuleOut:
    return ToolRuleOut(id=rule.id, position=rule.position, name=rule.name, connection=rule.connection, tool=rule.tool,
                       conditions=[ToolRuleConditionIO(field=c.field, op=c.op, value=c.value)  # type: ignore[arg-type]
                                   for c in rule.conditions],
                       effect=rule.effect, message=rule.message, assistants=list(rule.assistants),  # type: ignore[arg-type]
                       channels=list(rule.channels), enabled=rule.enabled, warnings=list(warnings))  # type: ignore[arg-type]


def _rule_in(body: ToolRuleIn, rule_id: UUID | None = None) -> ToolRule:
    return ToolRule(rule_id, body.name, body.connection, body.tool,
                    tuple(Condition(c.field, c.op, c.value) for c in body.conditions), body.effect, body.message,
                    tuple(body.assistants), tuple(body.channels), body.enabled)


@router.get("/rules", response_model=list[ToolRuleOut])
async def list_rules(principal: Principal = Depends(current_principal),
                     svc: ToolRulesService = Depends(get_tool_rules_service)):
    return [_rule_out(r) for r in await svc.list(principal)]


@router.post("/rules", response_model=ToolRuleOut, status_code=201)
async def create_rule(body: ToolRuleIn, principal: Principal = Depends(current_principal),
                      svc: ToolRulesService = Depends(get_tool_rules_service)):
    saved = await svc.create(principal, _rule_in(body))
    return _rule_out(saved.rule, saved.warnings)


@router.put("/rules/order", response_model=list[ToolRuleOut])
async def reorder_rules(body: ToolRulesOrderIn, principal: Principal = Depends(current_principal),
                        svc: ToolRulesService = Depends(get_tool_rules_service)):
    """Sıra: ilk eşleşen kural karar verir."""
    return [_rule_out(r) for r in await svc.reorder(principal, body.ids)]


@router.post("/rules/test", response_model=ToolRuleTestOut)
async def test_rules(body: ToolRuleTestIn, principal: Principal = Depends(current_principal),
                     svc: ToolRulesService = Depends(get_tool_rules_service)):
    """Kaydetmeden dene: örnek girdiyle hangi kural ne der."""
    draft = _rule_in(body.draft, body.draft_id) if body.draft else None
    v = await svc.test(principal, body.connection, body.tool, body.arguments, body.assistant, body.channel, draft)
    return ToolRuleTestOut(effect=v.effect, rule_id=v.rule.id if v.rule else None,  # type: ignore[arg-type]
                           rule_name=v.rule.name if v.rule else None, message=v.rule.message if v.rule else None)


@router.put("/rules/{rule_id}", response_model=ToolRuleOut)
async def update_rule(rule_id: UUID, body: ToolRuleIn, principal: Principal = Depends(current_principal),
                      svc: ToolRulesService = Depends(get_tool_rules_service)):
    saved = await svc.update(principal, rule_id, _rule_in(body, rule_id))
    return _rule_out(saved.rule, saved.warnings)


@router.delete("/rules/{rule_id}", status_code=204)
async def delete_rule(rule_id: UUID, principal: Principal = Depends(current_principal),
                      svc: ToolRulesService = Depends(get_tool_rules_service)):
    await svc.delete(principal, rule_id)
    return Response(status_code=204)
