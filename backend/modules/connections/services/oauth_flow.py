"""Kullanıcı başına OAuth akışı (ADR-072, KK2): portal güdümlü — başlat ve geri dönüş.

Başlat (her rol, kendi adına): bağlantının OAuth istemcisiyle yetki adresi kurulur (PKCE S256 + `state`); akış
durumu Redis'te 10 dk, tek kullanımlık ve başlatan kullanıcıya bağlı. Geri dönüş: `state` aynı kullanıcı ve kurumla
eşleşmeli; kod belirtece çevrilir, belirteç kullanıcının kimliğiyle geçide kaydedilir (Hisar veritabanına yazılmaz,
loglanmaz). Yönetici kullanıcı kipindeki bağlantıyı ilk kez bağlarsa araç kataloğu onun kimliğiyle okunur.

Kullanamadığı (grubu dışındaki, YT3 K9) bağlantıya hesap bağlanmaz: başlatma 404 (varlık sızmaz; görünmeyen bağlantı
deseni), geri dönüş akış arada gruptan çıkılmışsa tamamlanmaz. Kural `may_link`, "Bağlı hesaplarım" da aynısını uygular.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from hisar_core.crypto import Crypto
from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level, level
from modules.connections.contract import McpConnection
from modules.connections.domain.oauth import FLOW_TTL_S, FlowState, authorize_url, new_state, pkce, safe_return
from modules.connections.ports import ConnectionsScope, McpGateway, OAuthFlows, OAuthServer

log = logging.getLogger("hisar.mcp")
_STATE = ("mcp_oauth_state_invalid", 400, "Bağlantı isteğinin süresi doldu ya da geçersiz; yeniden bağla")
_NOT_FOUND = "Bağlantı bulunamadı"


class McpOAuthFlow:
    def __init__(self, scope: ConnectionsScope, gateway: McpGateway, oauth: OAuthServer, flows: OAuthFlows,
                 box: Crypto, redirect_uri: str,
                 after_link: Callable[[Principal, McpConnection], Awaitable[None]]) -> None:
        self._scope, self._gateway, self._oauth, self._flows = scope, gateway, oauth, flows
        self._box, self._redirect_uri, self._after_link = box, redirect_uri, after_link

    async def start(self, actor: Principal, connection_id: UUID | None, return_to: str | None,
                    slug: str | None = None) -> str:
        """Yetki adresi. Bağlantı kimliğiyle ya da kısa adıyla (sohbetteki "hesabını bağla" kartı). Üye yalnızca
        onaylı bağlantıyı bağlar; yönetici bekleyen kullanıcı kipi bağlantıyı da (katalog onun hesabıyla okunur)."""
        async with self._scope(actor.tenant_id) as uow:
            if connection_id is not None:
                connection = await uow.mcp.get(connection_id)
            else:
                connection = next((c for c in await uow.mcp.list() if c.slug == slug), None)
            client = await uow.mcp.oauth_client(connection.id) if connection else None
        manager = actor.can(Perm.CONNECTIONS_MANAGE)
        if connection is None or (connection.status != "approved" and not manager) or not may_link(actor, connection):
            raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
        if connection.status == "rejected":
            raise AppError("mcp_not_approved", 409, "Bağlantı reddedilmiş; yeniden bağla")
        if connection.identity_mode == "tenant" or client is None:
            raise AppError("mcp_identity_mode_mismatch", 409,
                           "Bu bağlantı kurum hesabıyla çalışır; kişisel bağlantı gerekmez")
        verifier, challenge = pkce()
        state = new_state()
        await self._flows.put(state, FlowState(str(actor.tenant_id), str(connection.id), actor.subject, verifier,
                                               safe_return(return_to)), FLOW_TTL_S)
        return authorize_url(client.authorization_endpoint, client.client_id, self._redirect_uri, state, challenge,
                             client.scopes, connection.url)

    async def callback(self, actor: Principal, state: str, code: str | None,
                       error: str | None) -> tuple[str, str | None]:
        """Geri dönüş: (dönülecek portal yolu, hata kodu ya da None) — tarayıcı her durumda portala döner.
        `state` başka kullanıcının / kurumun değilse, kullanıldıysa ya da süresi dolduysa `mcp_oauth_state_invalid`
        (yol "/"); sağlayıcıda reddedildiyse `mcp_oauth_denied`."""
        flow = await self._flows.pop(state) if state else None
        if flow is None or flow.subject != actor.subject or flow.tenant_id != str(actor.tenant_id):
            return "/", _STATE[0]
        try:
            await self._complete(actor, flow, code, error)
        except AppError as exc:
            return flow.return_to, exc.code
        return flow.return_to, None

    async def _complete(self, actor: Principal, flow: FlowState, code: str | None, error: str | None) -> None:
        if error or not code:
            raise AppError("mcp_oauth_denied", 400, "Bağlı sistemde giriş onaylanmadı")
        connection_id = UUID(flow.connection_id)
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            client = await uow.mcp.oauth_client(connection_id) if connection else None
        if connection is None or client is None:
            raise AppError(*_STATE)
        if not may_link(actor, connection):            # akış sürerken gruptan çıktı
            raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
        secret = await self._box.open(client.client_secret_enc, f"oauth:{connection_id}") if client.client_secret_enc \
            else None
        tokens = await self._oauth.exchange(client, secret, code, flow.verifier, self._redirect_uri, connection.url)
        server_id = user_server(connection)
        await self._gateway.store_user_token(server_id, actor.subject, tokens)
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.link_user(connection_id, actor.subject)
            await uow.audit.append("mcp.user_linked", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject})
        log.info("mcp.user_linked", extra={"connection": connection.slug})
        try:
            await self._after_link(actor, connection)
        except AppError as exc:            # belirteç kaydedildi; katalog sonraki yenilemede / araçlar penceresinde
            log.warning("mcp.catalog_after_link_failed", extra={"code": exc.code})

    async def unlink(self, actor: Principal, connection_id: UUID) -> None:
        """Kullanıcı kendi bağlantısını kaldırır (geçitteki belirteci silinir)."""
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
        if connection is None or connection.identity_mode == "tenant":
            raise AppError("not_found", 404, "Bağlantı bulunamadı")
        await self._gateway.delete_user_token(user_server(connection), actor.subject)
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.unlink_user(connection_id, actor.subject)
            await uow.audit.append("mcp.user_unlinked", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject})


def may_link(actor: Principal, connection: McpConnection) -> bool:
    """Kişi bağlantıya kendi hesabını bağlayabilir mi (YT3 K9): bağlantıyı kullanabiliyorsa — kullanır grubu boş, etkin
    grupları kesişiyor ya da `content.view_all`. Harness'in koşudaki kuralıyla (`CallerKey.may_use`) aynı girdiler:
    aracı ona verilmeyecek bağlantıya hesap bağlamak anlamsız."""
    manager = Level.USE if actor.can(Perm.CONTENT_VIEW_ALL) else None
    return level(actor.groups, Grants(connection.allowed_groups), manager) is not None


def user_server(connection: McpConnection) -> str:
    server = connection.user_server_id if connection.identity_mode == "mixed" else connection.server_id
    if not server:
        raise AppError("mcp_not_approved", 409, "Bağlantı reddedilmiş; yeniden bağla")
    return server
