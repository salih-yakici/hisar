"""REST API bağlantıları (ADR-051, owner/admin): OpenAPI / Swagger ya da elle tanımlanan uçlar köprü (api-bridge)
üzerinden MCP sunucusu olarak bağlanır.

Bağlantı bir `mcp_connections` satırıdır (kind = api): araç seçimi, kurum kuralları, onaylı yazma, bağımlılık
uyarıları ve operatör onayı aynen işler. Kurumun temel adresi `clean_url` ile denetlenir; spec'teki sunucu adresi
kullanılmaz. Müşterinin sırrı şifreli yazılır (bağlam bağlantı kimliği), yanıtta ve denetim kaydında yok. Dış
istekler (spec indirme, deneme, çağrı) yalnızca köprüden, çıkış vekiliyle.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core import api_tools
from hisar_core.api_tools import Operation, ParseResult
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.secretbox import SecretBox
from portal_api.domain.assistant import slug_base
from portal_api.domain.mcp import McpConnection, check_resolved, clean_context, clean_url, server_name
from portal_api.ports import ApiBridge, HostResolver, McpGateway, TenantScope

AUTHS = ("none", "bearer", "api_key_header", "api_key_query", "basic")
MANUAL_MAX = 200


@dataclass(frozen=True)
class ApiSource:
    kind: str                            # openapi | manual
    spec_text: str | None = None
    spec_url: str | None = None
    manual: tuple[dict, ...] = ()


@dataclass(frozen=True)
class ApiDetail:
    connection: McpConnection
    auth: str
    auth_name: str | None
    source: str
    spec_title: str | None
    spec_version: str | None
    operations: list[Operation]


class ApiConnectionsService:
    def __init__(self, scope: TenantScope, gateway: McpGateway, bridge: ApiBridge, resolver: HostResolver,
                 box: SecretBox, probe, dev_hosts: frozenset[str] = frozenset()) -> None:
        """`probe`: McpService.probe — bağlanınca araç listesi köprüden denenir (ADR-021 akışı)."""
        self._scope, self._gateway, self._bridge, self._resolver = scope, gateway, bridge, resolver
        self._box, self._probe, self._dev = box, probe, dev_hosts

    async def _parse(self, source: ApiSource) -> ParseResult:
        if source.kind == "manual":
            if not source.manual or len(source.manual) > MANUAL_MAX:
                raise AppError("api_spec_invalid", 422, f"1–{MANUAL_MAX} uç tanımla")
            ops = [api_tools.manual_operation(dict(m)) for m in source.manual]
            if len({o.name for o in ops}) != len(ops):
                raise AppError("api_spec_invalid", 422, "İki uç aynı adı taşıyor; adları değiştir")
            return ParseResult(operations=ops)
        if source.kind != "openapi":
            raise AppError("validation_error", 422, "Kaynak: openapi ya da manual")
        text = source.spec_text
        if not text:
            if not source.spec_url:
                raise AppError("api_spec_invalid", 422, "Spec dosyası, metni ya da adresi gerekli")
            url = clean_url(source.spec_url, self._dev)
            host = urlsplit(url).hostname or ""
            if host not in self._dev:
                check_resolved(await self._resolver.resolve(host))
            text = await self._bridge.fetch_spec(url)
        return api_tools.parse_spec(text)

    async def preview(self, actor: Principal, source: ApiSource) -> ParseResult:
        """Kaydetmeden: işlemler (ad, yöntem, yol, sınıf), uyarılar, spec'teki sunucu adresleri (öneri)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        return await self._parse(source)

    async def connect(self, actor: Principal, *, name: str, base_url: str, auth: str, auth_name: str | None,
                      secret: str | None, source: ApiSource, selected: list[str] | None,
                      kinds: dict[str, str], context: str | None, user_id: UUID | None) -> McpConnection:
        actor.require_role(Role.OWNER, Role.ADMIN)
        parsed = await self._parse(source)
        ops = parsed.operations
        if selected is not None:
            unknown = set(selected) - {o.name for o in ops}
            if unknown:
                raise AppError("api_spec_invalid", 422, f"Spec'te olmayan işlem: {', '.join(sorted(unknown))[:200]}")
            ops = [o for o in ops if o.name in set(selected)]
        ops = [replace(o, kind=_narrow(o, kinds.get(o.name))) for o in ops]
        if not ops:
            raise AppError("api_spec_invalid", 422, "En az bir işlem seç")
        auth, auth_name, secret = _clean_auth(auth, auth_name, secret)
        clean = clean_url(base_url, self._dev)
        host = urlsplit(clean).hostname or ""
        if host not in self._dev:
            check_resolved(await self._resolver.resolve(host))
        name = " ".join(name.split())[:60]
        slug = slug_base(name)[:32].strip("-")
        if len(name) < 2 or len(slug) < 3:
            raise AppError("validation_error", 422, "Ad en az 3 harf ya da rakam içermeli")
        context = clean_context(context)
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            if len(ops) > limits[Limit.API_OPERATIONS_PER_CONNECTION]:
                raise AppError("api_operation_limit_reached", 409,
                               f"Bağlantı başına en çok {limits[Limit.API_OPERATIONS_PER_CONNECTION]} işlem")
            existing = await uow.mcp.list()
            if len(existing) >= limits[Limit.MCP_CONNECTIONS_PER_TENANT]:
                raise AppError("mcp_connection_limit_reached", 409, "Bağlantı sınırı doldu")
            if any(c.slug == slug for c in existing):
                raise AppError("mcp_connection_exists", 409, "Bu adla bir bağlantı zaten var")
            sname = server_name(actor.tenant_id, slug)
            connection_id = await uow.mcp.create(slug, name, None, clean, "kurum-ici", sname, None, user_id,
                                                 context, kind="api")
            sealed = self._box.seal(secret, str(connection_id)) if secret else None
            await uow.api_connections.create(connection_id, auth, auth_name, sealed, source.kind, parsed.title,
                                             parsed.version, ops)
            await uow.audit.append("mcp.requested", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject, "kind": "api", "host": host, "source": source.kind,
                                           "operations": len(ops)})
        try:
            server_id = await self._gateway.create_server(
                sname, self._bridge.connection_url(actor.tenant_id, connection_id), "bearer",
                self._bridge.connection_token(actor.tenant_id, connection_id), f"{name} (REST API)")
        except BaseException:
            async with self._scope(actor.tenant_id) as uow:      # LiteLLM'e yazılamadıysa satır kalmasın
                await uow.mcp.delete(connection_id)
            raise
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.set_server_id(connection_id, server_id)
            created = await uow.mcp.get(connection_id)
        assert created is not None
        return await self._probe(actor, created, False)          # özel bağlantı: operatör onayı (ADR-021)

    async def detail(self, actor: Principal, connection_id: UUID) -> ApiDetail:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            info = await uow.api_connections.get(connection_id) if connection else None
            if connection is None or info is None:
                raise AppError("not_found", 404, "API bağlantısı bulunamadı")
            ops = await uow.api_connections.operations(connection_id)
        return ApiDetail(connection, info.auth, info.auth_name, info.source, info.spec_title, info.spec_version, ops)

    async def update_credentials(self, actor: Principal, connection_id: UUID, auth: str, auth_name: str | None,
                                 secret: str | None) -> McpConnection:
        actor.require_role(Role.OWNER, Role.ADMIN)
        auth, auth_name, secret = _clean_auth(auth, auth_name, secret)
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            if connection is None or await uow.api_connections.get(connection_id) is None:
                raise AppError("not_found", 404, "API bağlantısı bulunamadı")
            await uow.api_connections.set_secret(connection_id, auth, auth_name,
                                                 self._box.seal(secret, str(connection_id)) if secret else None)
            await uow.audit.append("mcp.credentials_updated", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject, "kind": "api", "auth": auth})
        return connection

    async def try_operation(self, actor: Principal, connection_id: UUID, name: str, arguments: dict
                            ) -> tuple[str, bool]:
        """Yalnızca okuma işlemi: gerçek sisteme gider (köprü ve çıkış vekiliyle). Yanıt loglanmaz (ANAYASA §7.7)."""
        detail = await self.detail(actor, connection_id)
        op = next((o for o in detail.operations if o.name == name), None)
        if op is None:
            raise AppError("not_found", 404, "İşlem bulunamadı")
        if op.kind != "read":
            raise AppError("api_call_invalid", 422, "Yalnızca okuma işlemleri denenebilir")
        return await self._bridge.try_operation(actor.tenant_id, connection_id, name, arguments)


def _narrow(op: Operation, chosen: str | None) -> str:
    """Yöneticinin sınıf seçimi yalnızca daraltır; genişletme denemesi hata (sessizce yok sayılmaz)."""
    if not chosen:
        return op.kind
    kind = api_tools.narrowed(op.method, chosen)
    if api_tools.KINDS.index(kind) < api_tools.KINDS.index(op.kind):
        raise AppError("api_spec_invalid", 422, f"{op.name}: sınıf yalnızca daraltılabilir")
    return kind


def _clean_auth(auth: str, auth_name: str | None, secret: str | None) -> tuple[str, str | None, str | None]:
    if auth not in AUTHS:
        raise AppError("validation_error", 422, f"Kimlik doğrulama: {', '.join(AUTHS)}")
    secret = (secret or "").strip() or None
    if auth == "none":
        return auth, None, None
    if not secret:
        raise AppError("validation_error", 422, "Anahtar ya da belirteç gerekli")
    if auth == "basic":
        user, _, key = secret.partition(":")
        if not re.fullmatch(r"[^:\s]+", user.strip()) or not key.strip():
            raise AppError("validation_error", 422, "Kullanıcı adı ve parola: kullanici:parola")
        secret = f"{user.strip()}:{key.strip()}"
    name = (auth_name or "").strip() or None
    if auth in ("api_key_header", "api_key_query"):
        if not name or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
            raise AppError("validation_error", 422, "Anahtarın adı gerekli (ör. X-API-Key ya da api_key)")
        if auth == "api_key_header" and name.lower() in ("host", "content-length", "cookie", "authorization"):
            raise AppError("validation_error", 422, "Bu başlık adı kullanılamaz")
        return auth, name, secret
    return auth, None, secret
