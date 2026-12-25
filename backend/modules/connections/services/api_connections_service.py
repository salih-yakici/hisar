"""REST API bağlantıları (ADR-051, owner/admin): OpenAPI / Swagger ya da elle tanımlanan uçlar köprü (api-bridge)
üzerinden MCP sunucusu olarak bağlanır.

Bağlantı bir `mcp_connections` satırıdır (kind = api): araç seçimi, kurum kuralları, onaylı yazma, bağımlılık
uyarıları ve operatör onayı aynen işler. Kurumun temel adresi `clean_url` ile denetlenir; spec'teki sunucu adresi
kullanılmaz. Müşterinin sırrı şifreli yazılır (bağlam bağlantı kimliği), yanıtta ve denetim kaydında yok. Dış
istekler (spec indirme, deneme, çağrı) yalnızca köprüden, çıkış vekiliyle.
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core.crypto import Crypto
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.jobs import JobResults
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.urls import check_resolved, clean_url
from modules.connections.contract import (
    ApiDetail,
    ApiSource,
    ApiSourceKind,
    ConnectionKind,
    McpConnection,
    OperationKind,
    provision_job,
)
from modules.connections.domain import api_tools
from modules.connections.domain.api_operations import distinct_names
from modules.connections.domain.api_tools import Operation
from modules.connections.domain.health import with_operations
from modules.connections.domain.mcp import (
    CONNECTION_NAME_MIN,
    CONNECTION_SLUG_MIN,
    clean_context,
    connection_slug,
    server_name,
)
from modules.connections.domain.openapi_spec import ParseResult
from modules.connections.ports import ApiBridge, ConnectionsScope, HostResolver, SpecReader
from modules.connections.services.provisioning import await_provisioning, release, request_hash, reserve

AUTHS = ("none", "bearer", "api_key_header", "api_key_query", "basic")
MANUAL_MAX = 200




class ApiConnectionsService:
    def __init__(self, scope: ConnectionsScope, bridge: ApiBridge, resolver: HostResolver, box: Crypto,
                 results: JobResults, specs: SpecReader, dev_hosts: frozenset[str] = frozenset()) -> None:
        """`results`: açılış iş akışının sonucunu bekleyen (DZ3 A3); köprüden deneme iş akışının adımı. `specs`:
        OpenAPI / Swagger okuyucu (adaptör)."""
        self._scope, self._bridge, self._resolver = scope, bridge, resolver
        self._box, self._results, self._specs, self._dev = box, results, specs, dev_hosts

    async def _parse(self, source: ApiSource) -> ParseResult:
        if source.kind == ApiSourceKind.MANUAL:
            if not source.manual or len(source.manual) > MANUAL_MAX:
                raise AppError("api_spec_invalid", 422, f"1–{MANUAL_MAX} uç tanımla")
            ops = [api_tools.manual_operation(dict(m)) for m in source.manual]
            if len({o.name for o in ops}) != len(ops):
                raise AppError("api_spec_invalid", 422, "İki uç aynı adı taşıyor; adları değiştir")
            return ParseResult(operations=ops)
        if source.kind != ApiSourceKind.OPENAPI:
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
        return self._specs.parse(text)

    async def preview(self, actor: Principal, source: ApiSource) -> ParseResult:
        """Kaydetmeden: işlemler (ad, yöntem, yol, sınıf), uyarılar, spec'teki sunucu adresleri (öneri)."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        return await self._parse(source)

    async def connect(self, actor: Principal, *, name: str, base_url: str, auth: str, auth_name: str | None,
                      secret: str | None, source: ApiSource, selected: list[str] | None,
                      kinds: dict[str, str], context: str | None, user_id: UUID | None,
                      idempotency_key: str | None = None) -> McpConnection:
        """Bağlantı açma saga'sı MCP ile aynı (DZ3 A3): satır, şifreli sır ve açılış işi tek işlemde; köprü sunucusu
        iş akışında kurulur (belirteç bağlantı kimliğinden türer). Özel bağlantı: operatör onayı (ADR-021)."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        # Uçsuz API: elle kaynakta uç verilmezse bağlantı boş açılır, uçlar sonra eklenir (ARC)
        empty = source.kind == ApiSourceKind.MANUAL and not source.manual
        parsed = ParseResult() if empty else await self._parse(source)
        ops = parsed.operations
        if selected is not None:
            unknown = set(selected) - {o.name for o in ops}
            if unknown:
                raise AppError("api_spec_invalid", 422, f"Spec'te olmayan işlem: {', '.join(sorted(unknown))[:200]}")
            ops = [o for o in ops if o.name in set(selected)]
        ops = [replace(o, kind=_narrow(o, kinds.get(o.name))) for o in ops]
        if not ops and not empty:
            raise AppError("api_spec_invalid", 422, "En az bir işlem seç")
        auth, auth_name, secret = _clean_auth(auth, auth_name, secret)
        clean = clean_url(base_url, self._dev)
        host = urlsplit(clean).hostname or ""
        if host not in self._dev:
            check_resolved(await self._resolver.resolve(host))
        name = " ".join(name.split())[:60]
        slug = connection_slug(name)
        if len(name) < CONNECTION_NAME_MIN or len(slug) < CONNECTION_SLUG_MIN:
            raise AppError("validation_error", 422, "Ad en az 3 harf ya da rakam içermeli")
        ops = distinct_names(ops, slug)
        context = clean_context(context)
        digest = request_hash({"kind": "api", "name": name, "url": clean, "auth": auth, "auth_name": auth_name,
                               "operations": sorted(o.name for o in ops), "context": context})
        replayed = await reserve(self._scope, actor.tenant_id, idempotency_key, digest)
        if replayed is not None:
            return replayed
        try:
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
                connection_id = await uow.mcp.create(slug, name, None, clean, "on-prem",
                                                     server_name(actor.tenant_id, slug), user_id, context,
                                                     kind=ConnectionKind.API)
                sealed = await self._box.seal(secret, str(connection_id)) if secret else None
                await uow.api_connections.create(connection_id, auth, auth_name, sealed, source.kind, parsed.title,
                                                 parsed.version, ops)
                await uow.audit.append("mcp.requested", resource=str(connection_id), actor_type="user",
                                       detail={"by": actor.subject, "kind": "api", "host": host,
                                               "source": source.kind, "operations": len(ops)})
                await uow.jobs.enqueue(provision_job(actor.tenant_id, connection_id))
        except BaseException:
            await release(self._scope, actor.tenant_id, idempotency_key)
            raise
        return await await_provisioning(self._scope, self._results, actor.tenant_id, connection_id, idempotency_key)

    async def detail(self, actor: Principal, connection_id: UUID) -> ApiDetail:
        actor.require(Perm.CONNECTIONS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            info = await uow.api_connections.get(connection_id) if connection else None
            if connection is None or info is None:
                raise AppError("not_found", 404, "API bağlantısı bulunamadı")
            ops = await uow.api_connections.operations(connection_id)
            health = await uow.api_connections.operations_health(connection_id)
        if not actor.can(Perm.CONNECTIONS_MANAGE):               # örnek değer yalnızca yöneticiye
            ops = [replace(o, params=tuple(replace(p, example=None) for p in o.params)) for o in ops]
        return ApiDetail(with_operations(connection, health.values()), info.auth, info.auth_name, info.source,
                         info.spec_title, info.spec_version, ops, health)

    async def update_credentials(self, actor: Principal, connection_id: UUID, auth: str, auth_name: str | None,
                                 secret: str | None) -> McpConnection:
        actor.require(Perm.CONNECTIONS_MANAGE)
        auth, auth_name, secret = _clean_auth(auth, auth_name, secret)
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            if connection is None or await uow.api_connections.get(connection_id) is None:
                raise AppError("not_found", 404, "API bağlantısı bulunamadı")
            await uow.api_connections.set_secret(connection_id, auth, auth_name,
                                                 await self._box.seal(secret, str(connection_id)) if secret else None)
            await uow.api_connections.forget_auth_failure(connection_id)
            await uow.audit.append("mcp.credentials_updated", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject, "kind": "api", "auth": auth})
        return connection

    async def try_operation(self, actor: Principal, connection_id: UUID, name: str,
                            arguments: dict[str, Any]) -> tuple[str, bool]:
        """Yalnızca okuma işlemi: gerçek sisteme gider (köprü ve çıkış vekiliyle). Yanıt loglanmaz (ANAYASA §7.7)."""
        detail = await self.detail(actor, connection_id)
        op = next((o for o in detail.operations if o.name == name), None)
        if op is None:
            raise AppError("not_found", 404, "İşlem bulunamadı")
        if op.kind != OperationKind.READ:
            raise AppError("api_call_invalid", 422, "Yalnızca okuma işlemleri denenebilir")
        return await self._bridge.try_operation(actor.tenant_id, connection_id, name, arguments)


def _narrow(op: Operation, chosen: str | None) -> OperationKind:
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
