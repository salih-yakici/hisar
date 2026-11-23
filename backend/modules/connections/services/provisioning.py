"""Bağlantı açma saga'sı (DZ3 A3, ANAYASA §5 Saga + Idempotency): MCP ve REST API bağlantısının LiteLLM sunucusu.

Sıra: istek önce satırı yazar (`provision_status = provisioning`; tekillik ve kurum sınırı aynı işlemde, kurum
kimliğinin sırrı `Crypto` ile şifreli) ve açılış işini aynı transaction'da kuyruğa koyar. İş akışı
(`workflows/provision.py`, DBOS) yalnızca kiracı + bağlantı kimliği taşır ve bu sınıfın adımlarını koşar:

1. `create_servers`: LiteLLM sunucusu çağıranın verdiği kimlikle (bağlantı kimliği; karma kipte ikinci sunucu
   UUIDv5) — yeniden denemede aynı kimlik, var olan sunucu başarı sayılır (geçit adaptörü doğrular).
2. `check`: sunucu denenir (yalnızca araç listesi; kurum verisi gitmez). Kimlik reddedilirse saga başarısız;
   ulaşılamazsa not düşülür, bağlantı bekler; katalogdaki kurum içi kartsa hemen onaylı (ADR-021 eki). Sonunda
   `ready`, sır silinir.
3. Başarısızlıkta telafi `fail`: sunucular silinir (yoksa da başarı), `failed`, denetim kaydı.

İstek sonucu bir süre bekler (`await_provisioning`): bugünkü eşzamanlı yanıt korunur; süre dolarsa bağlantı
`provisioning` döner, ön yüz yoklar. Eşzamanlı başarısızlıkta satır silinir (aynı adla yeniden denenebilir) ve hata
istemciye döner.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from uuid import UUID

from hisar_core.crypto import Crypto
from hisar_core.errors import AppError, Shared
from hisar_core.jobs import JobResults
from modules.connections.contract import (
    CatalogServer,
    ConnectionKind,
    ConnectionStatus,
    McpConnection,
    ProvisionStatus,
    provision_job_id,
)
from modules.connections.domain.mcp import auto_approvable, user_server_id
from modules.connections.domain.oauth import OAuthClient
from modules.connections.ports import ApiBridge, ConnectionsScope, McpGateway

PROVISION_WAIT_S = 20.0             # istek açılışı bu kadar bekler; sonra 202 + provisioning (ön yüz yoklar)
PROVISIONED = "ready"               # iş akışının başarı sonucu; başarısızlıkta hata kodu döner
IDEMPOTENCY_SCOPE = "connections.connect"
USER_MODE_NOTE = "Araçları okumak için bağlantıda “Hesabımı bağla”ya bas."
UNREACHABLE_NOTE = ("Bağlantı denemesi: sunucuya ulaşılamadı ya da araçları okunamadı. Adresi ve sunucunun "
                    "erişimini kontrol et.")


def secret_context(connection_id: UUID) -> str:
    """Kurum kimliği sırrının şifreleme bağlamı: başka bağlantıya taşınamaz."""
    return f"mcp:{connection_id}"


class ConnectionProvisioning:
    """İş akışının adımları; her adım tekrar koşabilir (DBOS kurtarma, yeniden deneme)."""

    def __init__(self, scope: ConnectionsScope, gateway: McpGateway, catalog: Mapping[str, CatalogServer],
                 box: Crypto | None, bridge: ApiBridge | None) -> None:
        self._scope, self._gateway, self._catalog = scope, gateway, catalog
        self._box, self._bridge = box, bridge

    async def create_servers(self, tenant_id: UUID, connection_id: UUID) -> None:
        async with self._scope(tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            if connection is None or connection.provision_status != ProvisionStatus.PROVISIONING:
                return
            auth, secret_enc = await uow.mcp.provision_secret(connection_id)
            client = await uow.mcp.oauth_client(connection_id) if connection.links_users() else None
        server_id = str(connection.id)
        second = user_server_id(connection.id) if connection.second_server() else None
        description = f"{connection.name} ({connection.hosting})"
        if connection.kind == ConnectionKind.API:
            bridge = self._need_bridge()
            await self._gateway.create_server(server_id, connection.server_name,
                                              bridge.connection_url(tenant_id, connection_id), "bearer",
                                              bridge.connection_token(tenant_id, connection_id),
                                              f"{connection.name} (REST API)")
        elif not connection.tenant_credentials():
            client = _need_client(client)
            await self._gateway.create_oauth_server(server_id, connection.server_name, connection.url, client,
                                                    await self._client_secret(client, connection_id), description)
        else:
            secret = await self._open(secret_enc, secret_context(connection_id))
            await self._gateway.create_server(server_id, connection.server_name, connection.url, auth or "none",
                                              secret, description)
            if second is not None:
                client = _need_client(client)
                await self._gateway.create_oauth_server(second, connection.user_server_name or "", connection.url,
                                                        client, await self._client_secret(client, connection_id),
                                                        description)
        async with self._scope(tenant_id) as uow:
            await uow.mcp.set_servers(connection_id, server_id, second)

    async def check(self, tenant_id: UUID, connection_id: UUID) -> None:
        """Kimlik reddedilirse AppError(mcp_auth_failed) yükselir (saga telafiye geçer)."""
        async with self._scope(tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
        if connection is None or connection.provision_status != ProvisionStatus.PROVISIONING:
            return
        if not connection.tenant_credentials():   # kullanıcı kipi: araç listesi yöneticinin hesabıyla (OAuth sonrası)
            await self._ready(tenant_id, connection_id, USER_MODE_NOTE)
            return
        try:
            listed = await self._gateway.list_tools(connection.server_name)
        except AppError as exc:
            if exc.code == "mcp_auth_failed":
                raise
            await self._ready(tenant_id, connection_id, UNREACHABLE_NOTE)
            return
        auto = (connection.kind == ConnectionKind.MCP
                and auto_approvable(self._catalog.get(connection.catalog_slug or "")))
        async with self._scope(tenant_id) as uow:
            if auto:
                await uow.mcp.save_catalog(connection_id, listed)
                await uow.mcp.set_status(connection_id, ConnectionStatus.APPROVED, "otomatik: katalog, kurum içi")
                await uow.audit.append("mcp.auto_approved", resource=str(connection_id), actor_type="system",
                                       detail={"by": "otomatik", "catalog": connection.catalog_slug})
            await uow.mcp.set_provision_status(connection_id, ProvisionStatus.READY)

    async def fail(self, tenant_id: UUID, connection_id: UUID, error_code: str) -> None:
        """Telafi: LiteLLM'de kalan sunucular silinir (404 kabul), bağlantı `failed`, denetim kaydı."""
        async with self._scope(tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
        if connection is None:
            return
        await self._gateway.delete_server(str(connection.id))
        if connection.second_server():
            await self._gateway.delete_server(user_server_id(connection.id))
        async with self._scope(tenant_id) as uow:
            await uow.mcp.set_provision_status(connection_id, ProvisionStatus.FAILED)
            await uow.audit.append("mcp.provision_failed", resource=str(connection_id), actor_type="system",
                                   detail={"error_code": error_code})

    async def _ready(self, tenant_id: UUID, connection_id: UUID, note: str) -> None:
        async with self._scope(tenant_id) as uow:
            await uow.mcp.set_note(connection_id, note)
            await uow.mcp.set_provision_status(connection_id, ProvisionStatus.READY)

    async def _open(self, secret_enc: str | None, context: str) -> str | None:
        if secret_enc is None:
            return None
        if self._box is None:
            raise AppError("secret_store_unavailable", 503, "Bağlantı sırrı bu kurulumda saklanamıyor")
        return await self._box.open(secret_enc, context)

    async def _client_secret(self, client: OAuthClient, connection_id: UUID) -> str | None:
        return await self._open(client.client_secret_enc, f"oauth:{connection_id}")

    def _need_bridge(self) -> ApiBridge:
        if self._bridge is None:
            raise AppError("api_bridge_disabled", 503, "REST API bağlantısı bu kurulumda kapalı")
        return self._bridge


def _need_client(client: OAuthClient | None) -> OAuthClient:
    if client is None:                       # satırla aynı işlemde yazılır; yoksa kayıt bozuk
        raise AppError("mcp_oauth_unsupported", 422, "Bağlantının OAuth istemcisi bulunamadı")
    return client


# --- İstek tarafı: Idempotency-Key ve sonucu bekleme --------------------------------------------------------------

def request_hash(fields: Mapping[str, object]) -> str:
    """İsteğin özeti (sır özetlenmez: aynı anahtar başka sırla gelirse ilk bağlantı döner)."""
    return hashlib.sha256(json.dumps(fields, sort_keys=True, default=str).encode()).hexdigest()


async def reserve(scope: ConnectionsScope, tenant_id: UUID, key: str | None, digest: str) -> McpConnection | None:
    """Anahtar ayrılır (ayrı işlem, documents yüklemesiyle aynı düzen); tamamlanmış istekse bağlantının güncel hâli."""
    if not key:
        return None
    async with scope(tenant_id) as uow:
        stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, key, digest)
        if stored is None:
            return None
        connection = await uow.mcp.get(UUID(str(stored["connection_id"])))
    if connection is None:
        raise AppError("not_found", 404, "Bağlantı bulunamadı")
    return connection


async def release(scope: ConnectionsScope, tenant_id: UUID, key: str | None) -> None:
    if key:
        async with scope(tenant_id) as uow:
            await uow.idempotency.release(IDEMPOTENCY_SCOPE, key)


async def await_provisioning(scope: ConnectionsScope, results: JobResults, tenant_id: UUID, connection_id: UUID,
                             key: str | None) -> McpConnection:
    outcome = await results.wait(provision_job_id(connection_id), PROVISION_WAIT_S)
    async with scope(tenant_id) as uow:
        if outcome is None or outcome == PROVISIONED:
            if key:
                await uow.idempotency.complete(IDEMPOTENCY_SCOPE, key, {"connection_id": str(connection_id)})
            connection = await uow.mcp.get(connection_id)
            if connection is None:
                raise AppError("not_found", 404, "Bağlantı bulunamadı")
            return connection
        await uow.mcp.delete(connection_id)
        if key:
            await uow.idempotency.release(IDEMPOTENCY_SCOPE, key)
    raise failure(outcome)


def failure(code: str) -> AppError:
    """İş akışının döndürdüğü kod → istemcinin hatası (ileti DBOS'a yazılmadığı için burada)."""
    match code:
        case "mcp_auth_failed":
            return AppError("mcp_auth_failed", 502,
                            "Bağlı sistem kimlik bilgisini reddetti; kullanıcı adı / anahtarı kontrol edip güncelle")
        case "mcp_server_rejected":
            return AppError("mcp_server_rejected", 502, "Model geçidi MCP sunucu kaydını reddetti")
        case "gateway_unavailable":
            return AppError.shared(Shared.GATEWAY_UNAVAILABLE)
        case _:
            return AppError("internal_error", 500, "Bağlantı açılamadı")
