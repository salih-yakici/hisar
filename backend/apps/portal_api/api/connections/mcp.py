from http import HTTPStatus
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from apps.portal_api.api.connections.schemas import (
    ApiConnectIn,
    ApiCredentialsIn,
    ApiDetailOut,
    ApiManualOperationIn,
    ApiOperationHealthOut,
    ApiOperationOut,
    ApiOperationRemovedOut,
    ApiOperationSavedOut,
    ApiOperationUpdateIn,
    ApiParamOut,
    ApiPreviewOut,
    ApiSourceIn,
    ApiTryIn,
    ApiTryOut,
    ConnectionCheckOut,
    McpCatalogOut,
    McpConnectIn,
    McpConnectionOut,
    McpContextIn,
    McpCredentialsIn,
    McpMyLinkOut,
    McpOAuthStartIn,
    McpOAuthStartOut,
    McpRevokedOut,
    McpToolOut,
    McpToolsIn,
    McpToolsOut,
    OperationHealthOut,
    SkippedOperationOut,
    ToolLabelsOut,
    ToolRuleIn,
    ToolRuleOut,
    ToolRulesOrderIn,
    ToolRuleTestIn,
    ToolRuleTestOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import UseAccessIn
from apps.portal_api.wiring.connections import (
    get_api_connections_service,
    get_api_operations_service,
    get_connection_access,
    get_connection_health,
    get_mcp_links,
    get_mcp_oauth,
    get_mcp_service,
    get_tool_rules_service,
)
from hisar_core.errors import AppError
from hisar_core.http import IdempotencyKey
from hisar_core.identity import Principal
from modules.connections.contract import (
    ApiConnections,
    ApiOperations,
    ApiSource,
    Condition,
    ConnectionAccess,
    ConnectionHealth,
    Health,
    McpConnection,
    McpConnections,
    McpOAuthLinks,
    McpUserLinks,
    ProvisionStatus,
    ToolRule,
    ToolRules,
)

router = APIRouter(prefix="/mcp")


def _out(c: McpConnection, linked: int | None = None) -> McpConnectionOut:
    """Sözleşmenin alanları adlarıyla (S10); bağlı kişi sayısı yalnızca kullanıcı / karma kipte."""
    return McpConnectionOut.of(c, linked_users=linked if c.links_users() else None)


def _created(response: Response, c: McpConnection) -> McpConnectionOut:
    """Açılış süre içinde bittiyse 201; sürüyorsa 202 + `provision_status=provisioning` (ön yüz yoklar, DZ3 A3)."""
    if c.provision_status == ProvisionStatus.PROVISIONING:
        response.status_code = HTTPStatus.ACCEPTED
    return _out(c)


@router.get("/catalog", response_model=list[McpCatalogOut])
async def catalog(principal: Principal = Depends(current_principal), svc: McpConnections = Depends(get_mcp_service)):
    return [McpCatalogOut.model_validate(c) for c in svc.catalog()]


@router.get("/tool-labels", response_model=ToolLabelsOut)
async def tool_labels(request: Request, principal: Principal = Depends(current_principal)):
    """Bağlı sistem araçlarının okunur adları, katalogdan (açılışta okunur): adım ve onay kartı."""
    return request.app.state.tool_labels


@router.get("/connections", response_model=list[McpConnectionOut])
async def connections(principal: Principal = Depends(current_principal),
                      svc: McpConnections = Depends(get_mcp_service), links: McpUserLinks = Depends(get_mcp_links)):
    listed = await svc.list(principal)
    counts = await links.counts(principal)
    return [_out(c, counts.get(c.id, 0)) for c in listed]


@router.post("/connections", response_model=McpConnectionOut, status_code=201,
             responses={202: {"model": McpConnectionOut, "description": "LiteLLM sunucusu hâlâ kuruluyor"}})
async def connect(body: McpConnectIn, response: Response, principal: Principal = Depends(current_principal),
                  svc: McpConnections = Depends(get_mcp_service),
                  idempotency_key: IdempotencyKey = None):
    """`Idempotency-Key`: aynı anahtar ve istekle gelen tekrar yeni bağlantı açmaz, ilkinin güncel hâlini döner."""
    return _created(response, await svc.connect(principal, **body.model_dump(), user_id=None,
                                                idempotency_key=idempotency_key))


# --- kullanıcı başına OAuth (ADR-072) -------------------------------------------------------------------------
@router.post("/oauth/start", response_model=McpOAuthStartOut)
async def oauth_start(body: McpOAuthStartIn, principal: Principal = Depends(current_principal),
                      flow: McpOAuthLinks = Depends(get_mcp_oauth)):
    """Kullanıcı kendi hesabını bağlar: tarayıcı dönen adrese gider (her rol, kendi adına)."""
    if body.connection_id is None and not body.connection_slug:
        raise AppError("validation_error", 422, "Bağlantı gerekli")
    return McpOAuthStartOut(authorize_url=await flow.start(principal, body.connection_id, body.return_to,
                                                           slug=body.connection_slug))


@router.get("/oauth/callback", include_in_schema=False)
async def oauth_callback(state: str = "", code: str | None = None, error: str | None = None,
                         principal: Principal = Depends(current_principal),
                         flow: McpOAuthLinks = Depends(get_mcp_oauth)):
    """Sağlayıcının geri dönüşü (tarayıcı): portala döner, sonuç sorguda (`account=connected` |
    `account=error&code=`)."""
    path, failed = await flow.callback(principal, state, code, error)
    sep = "&" if "?" in path else "?"
    return RedirectResponse(f"{path}{sep}" + (f"account=error&code={failed}" if failed else "account=connected"),
                            status_code=303)


@router.get("/my-links", response_model=list[McpMyLinkOut])
async def my_links(principal: Principal = Depends(current_principal), links: McpUserLinks = Depends(get_mcp_links)):
    """Bağlı hesaplarım (KK3, her rol): belirteç ve süresi görünmez."""
    return [McpMyLinkOut.of(c, connection_id=c.id, linked_at=at) for c, at in await links.mine(principal)]


@router.post("/connections/{connection_id}/oauth/revoke-all", response_model=McpRevokedOut)
async def oauth_revoke_all(connection_id: UUID, principal: Principal = Depends(current_principal),
                           links: McpUserLinks = Depends(get_mcp_links)):
    """Kurum genelinde kapat (KK3, owner/admin): bütün kullanıcı belirteçleri silinir, herkes yeniden bağlar."""
    return McpRevokedOut(count=await links.revoke_all(principal, connection_id))


@router.delete("/connections/{connection_id}/oauth", status_code=204)
async def oauth_unlink(connection_id: UUID, principal: Principal = Depends(current_principal),
                       flow: McpOAuthLinks = Depends(get_mcp_oauth)):
    await flow.unlink(principal, connection_id)
    return Response(status_code=204)


@router.get("/connections/{connection_id}/tools", response_model=McpToolsOut)
async def tools(connection_id: UUID, principal: Principal = Depends(current_principal),
                svc: McpConnections = Depends(get_mcp_service)):
    connection, available = await svc.tools(principal, connection_id)
    enabled, writes = set(connection.enabled_tools), set(connection.write_tools)
    return McpToolsOut(connection=_out(connection), tools=[
        McpToolOut.of(t, enabled=t.name in enabled, write_enabled=t.name in writes) for t in available])


@router.put("/connections/{connection_id}/tools", response_model=McpConnectionOut)
async def set_tools(connection_id: UUID, body: McpToolsIn, principal: Principal = Depends(current_principal),
                    svc: McpConnections = Depends(get_mcp_service)):
    return _out(await svc.set_tools(principal, connection_id, body.tools, body.write_tools))


@router.patch("/connections/{connection_id}", response_model=McpConnectionOut)
async def set_context(connection_id: UUID, body: McpContextIn, principal: Principal = Depends(current_principal),
                      svc: McpConnections = Depends(get_mcp_service)):
    return _out(await svc.set_context(principal, connection_id, body.context))


@router.put("/connections/{connection_id}/access", response_model=McpConnectionOut)
async def set_access(connection_id: UUID, body: UseAccessIn, principal: Principal = Depends(current_principal),
                     svc: ConnectionAccess = Depends(get_connection_access)):
    """Kullanabilen gruplar (YT3 K9): grubu dışındaki kişinin sohbetinde / görevinde / sesli görüşmesinde bu
    bağlantının araçları ajana verilmez; API anahtarı kanalında gruplu bağlantı kapalı. Boş = herkes."""
    return _out(await svc.set_access(principal, connection_id, body.allowed_groups))


@router.put("/connections/{connection_id}/credentials", response_model=McpConnectionOut)
async def update_credentials(connection_id: UUID, body: McpCredentialsIn,
                             principal: Principal = Depends(current_principal),
                             svc: McpConnections = Depends(get_mcp_service)):
    return _out(await svc.update_credentials(principal, connection_id, body.auth, body.secret))


@router.post("/connections/{connection_id}/check", response_model=ConnectionCheckOut)
async def check(connection_id: UUID, principal: Principal = Depends(current_principal),
                svc: ConnectionHealth = Depends(get_connection_health)):
    """"Şimdi denetle" (ARC): onaylı bağlantı gerçek sistemde denenir; araç ya da yazan uç çağrılmaz."""
    done = await svc.check(principal, connection_id)
    return ConnectionCheckOut.of(done, connection=_out(done.connection), operations=[
        OperationHealthOut(name=n, health=ApiOperationHealthOut.model_validate(h)) for n, h in done.operations.items()],
        skipped=[SkippedOperationOut(name=n, reason=r) for n, r in done.skipped.items()])


@router.delete("/connections/{connection_id}", status_code=204)
async def delete(connection_id: UUID, principal: Principal = Depends(current_principal),
                 svc: McpConnections = Depends(get_mcp_service)):
    await svc.delete(principal, connection_id)
    return Response(status_code=204)


# --- kurum araç kuralları (ADR-049) ---------------------------------------------------------------------------
def _rule_out(rule: ToolRule, warnings: tuple[str, ...] = ()) -> ToolRuleOut:
    return ToolRuleOut.of(rule, approvers=[UUID(a) for a in rule.approvers], warnings=list(warnings))


def _rule_in(body: ToolRuleIn, rule_id: UUID | None = None) -> ToolRule:
    return ToolRule(rule_id, body.name, body.connection, body.tool,
                    tuple(Condition(c.field, c.op, c.value) for c in body.conditions), body.effect, body.message,
                    tuple(body.assistants), tuple(body.channels), body.enabled,
                    approvers=tuple(str(a) for a in body.approvers))


@router.get("/rules", response_model=list[ToolRuleOut])
async def list_rules(principal: Principal = Depends(current_principal),
                     svc: ToolRules = Depends(get_tool_rules_service)):
    return [_rule_out(r) for r in await svc.list(principal)]


@router.post("/rules", response_model=ToolRuleOut, status_code=201)
async def create_rule(body: ToolRuleIn, principal: Principal = Depends(current_principal),
                      svc: ToolRules = Depends(get_tool_rules_service)):
    saved = await svc.create(principal, _rule_in(body))
    return _rule_out(saved.rule, saved.warnings)


@router.put("/rules/order", response_model=list[ToolRuleOut])
async def reorder_rules(body: ToolRulesOrderIn, principal: Principal = Depends(current_principal),
                        svc: ToolRules = Depends(get_tool_rules_service)):
    """Sıra: ilk eşleşen kural karar verir."""
    return [_rule_out(r) for r in await svc.reorder(principal, body.ids)]


@router.post("/rules/test", response_model=ToolRuleTestOut)
async def test_rules(body: ToolRuleTestIn, principal: Principal = Depends(current_principal),
                     svc: ToolRules = Depends(get_tool_rules_service)):
    """Kaydetmeden dene: örnek girdiyle hangi kural ne der."""
    draft = _rule_in(body.draft, body.draft_id) if body.draft else None
    v = await svc.test(principal, body.connection, body.tool, body.arguments, body.assistant, body.channel, draft)
    return ToolRuleTestOut.of(v, rule_id=v.rule.id if v.rule else None, rule_name=v.rule.name if v.rule else None,
                              message=v.rule.message if v.rule else None)


@router.put("/rules/{rule_id}", response_model=ToolRuleOut)
async def update_rule(rule_id: UUID, body: ToolRuleIn, principal: Principal = Depends(current_principal),
                      svc: ToolRules = Depends(get_tool_rules_service)):
    saved = await svc.update(principal, rule_id, _rule_in(body, rule_id))
    return _rule_out(saved.rule, saved.warnings)


@router.delete("/rules/{rule_id}", status_code=204)
async def delete_rule(rule_id: UUID, principal: Principal = Depends(current_principal),
                      svc: ToolRules = Depends(get_tool_rules_service)):
    await svc.delete(principal, rule_id)
    return Response(status_code=204)


# --- REST API bağlantısı (ADR-051) -----------------------------------------------------------------------------
def _operation(op: ApiOperationUpdateIn) -> dict[str, Any]:
    return {**op.model_dump(exclude={"params"}), "params": [p.model_dump(by_alias=True) for p in op.params]}


def _source(body: ApiSourceIn) -> ApiSource:
    return ApiSource(body.kind, body.spec_text, body.spec_url, tuple(_operation(op) for op in body.operations))


def _preview_out(op: Any) -> ApiOperationOut:     # connections'ın işlemi (ParseResult.operations)
    return ApiOperationOut.of(op, params=[p.name for p in op.params], has_body=op.body is not None, parameters=None,
                              body_schema=None, body_required=None, health=None)


def _param_out(p: Any) -> ApiParamOut:
    kind, items = p.form_type()
    return ApiParamOut.of(p, type=kind, items=items,
                          description=p.description[:300])       # eski kayıtta uzun olabilir: `ApiParamIn` sınırı


def _op_out(op: Any, health: Health) -> ApiOperationOut:     # connections'ın işlemi (ApiDetail.operations)
    return ApiOperationOut.of(op, params=[p.name for p in op.params], has_body=op.body is not None,
                              parameters=[_param_out(p) for p in op.params], body_schema=op.body,
                              health=ApiOperationHealthOut.model_validate(health))


@router.post("/api/preview", response_model=ApiPreviewOut)
async def api_preview(body: ApiSourceIn, principal: Principal = Depends(current_principal),
                      svc: ApiConnections = Depends(get_api_connections_service)):
    """Kaydetmeden: spec ya da elle uçlardan çıkan işlemler, sınıfları ve uyarılar."""
    r = await svc.preview(principal, _source(body))
    return ApiPreviewOut.of(r, servers=r.servers[:5], warnings=r.warnings[:50],
                            operations=[_preview_out(o) for o in r.operations])


@router.post("/api/connections", response_model=McpConnectionOut, status_code=201,
             responses={202: {"model": McpConnectionOut, "description": "LiteLLM sunucusu hâlâ kuruluyor"}})
async def api_connect(body: ApiConnectIn, response: Response, principal: Principal = Depends(current_principal),
                      svc: ApiConnections = Depends(get_api_connections_service),
                      idempotency_key: IdempotencyKey = None):
    return _created(response, await svc.connect(principal, **body.model_dump(exclude={"source"}),
                                                source=_source(body.source), user_id=None,
                                                idempotency_key=idempotency_key))


@router.get("/api/connections/{connection_id}", response_model=ApiDetailOut)
async def api_detail(connection_id: UUID, principal: Principal = Depends(current_principal),
                     svc: ApiConnections = Depends(get_api_connections_service)):
    d = await svc.detail(principal, connection_id)
    return ApiDetailOut.of(d, connection=_out(d.connection), operations=[
        _op_out(o, d.health.get(o.name, Health())) for o in d.operations])


@router.post("/api/connections/{connection_id}/operations", response_model=ApiOperationSavedOut, status_code=201)
async def api_operation_add(connection_id: UUID, body: ApiManualOperationIn,
                            principal: Principal = Depends(current_principal),
                            svc: ApiOperations = Depends(get_api_operations_service),
                            idempotency_key: IdempotencyKey = None):
    """Kapalı eklenir; açmak `PUT /mcp/connections/{id}/tools`. İstenen ad kullanılamıyorsa sunucu ekli ad verir."""
    saved = await svc.add(principal, connection_id, _operation(body), idempotency_key)
    return ApiOperationSavedOut.of(saved, operation=_op_out(saved.operation, saved.health))


@router.put("/api/connections/{connection_id}/operations/{name}", response_model=ApiOperationSavedOut)
async def api_operation_update(connection_id: UUID, name: str, body: ApiOperationUpdateIn,
                               principal: Principal = Depends(current_principal),
                               svc: ApiOperations = Depends(get_api_operations_service)):
    """Bir ad, bir anlam (ADR-051 eki): yöntem, yol ya da sınıf (yazan uçta parametre ve gövde de) değişince uç yeni ad
    alır ve kapanır."""
    saved = await svc.update(principal, connection_id, name, _operation(body))
    return ApiOperationSavedOut.of(saved, operation=_op_out(saved.operation, saved.health))


@router.delete("/api/connections/{connection_id}/operations/{name}", response_model=ApiOperationRemovedOut)
async def api_operation_delete(connection_id: UUID, name: str, principal: Principal = Depends(current_principal),
                               svc: ApiOperations = Depends(get_api_operations_service)):
    return ApiOperationRemovedOut.model_validate(await svc.delete(principal, connection_id, name))


@router.put("/api/connections/{connection_id}/credentials", response_model=McpConnectionOut)
async def api_credentials(connection_id: UUID, body: ApiCredentialsIn,
                          principal: Principal = Depends(current_principal),
                          svc: ApiConnections = Depends(get_api_connections_service)):
    return _out(await svc.update_credentials(principal, connection_id, body.auth, body.auth_name, body.secret))


@router.post("/api/connections/{connection_id}/try", response_model=ApiTryOut)
async def api_try(connection_id: UUID, body: ApiTryIn, principal: Principal = Depends(current_principal),
                  svc: ApiConnections = Depends(get_api_connections_service)):
    """Okuma işlemini örnek girdiyle dene (gerçek sistem; yanıt loglanmaz)."""
    text, error = await svc.try_operation(principal, connection_id, body.name, body.arguments)
    return ApiTryOut(text=text[:4000], is_error=error)
