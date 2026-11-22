from __future__ import annotations

import logging
import re
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from hisar_core.crypto import Crypto
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.urls import check_resolved, clean_url
from modules.connections.contract import CatalogServer, McpConnection, McpTool, team_sync_job
from modules.connections.domain.mcp import (
    auto_approvable,
    check_tools,
    clean_context,
    connection_slug,
    server_name,
    team_permissions,
)
from modules.connections.domain.oauth import check_mode, user_server_name
from modules.connections.ports import ConnectionsScope, HostResolver, McpGateway, OAuthServer
from modules.connections.services.mcp_identity import resolve_client, sealed
from modules.platform.contract import ChangeRequest, Proposal, change, decided_audit, digest

log = logging.getLogger("hisar.mcp")


class McpService:
    """MCP bağlantıları (docs/03 › MCP, ADR-021).

    Başvuru (owner/admin): adres doğrulanır, sunucu LiteLLM'de etkisiz kurulur, kayıt `pending`.
    Katalogdaki kurum içi sunucu ulaşılabilirse hemen `approved` (auto_approvable); diğerleri
    onay (operatör, konsol/CLI) bekler. Araçlar (owner/admin): okuma listesinde yalnızca salt okunurlar; yazma
    listesinde (ADR-040) yalnızca yıkıcı olmayanlar ve her çağrısı kullanıcı onayı ister;
    kiracı takımının LiteLLM izni her değişiklikte baştan yazılır (onaylı + aracı açık bağlantılar).
    """

    def __init__(self, scope: ConnectionsScope, gateway: McpGateway, resolver: HostResolver,
                 catalog: dict[str, CatalogServer], dev_hosts: frozenset[str] = frozenset(),
                 oauth: OAuthServer | None = None, box: Crypto | None = None, redirect_uri: str = "") -> None:
        """`oauth`, `box`, `redirect_uri`: kullanıcı / karma kip (ADR-072) — yetki sunucusu, istemci sırrının
        şifrelenmesi, portalın geri dönüş adresi."""
        self._scope, self._gateway, self._resolver = scope, gateway, resolver
        self._catalog, self._dev_hosts = catalog, dev_hosts
        self._oauth, self._box, self._redirect_uri = oauth, box, redirect_uri

    def catalog(self) -> list[CatalogServer]:
        """Geliştirmeye özel kartlar yalnızca geliştirme ana makinesi tanımlıysa görünür."""
        return [c for c in self._catalog.values()
                if not c.dev_only or (c.url and urlsplit(c.url).hostname in self._dev_hosts)]

    async def list(self, actor: Principal) -> list[McpConnection]:
        actor.require(Perm.CONNECTIONS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.mcp.list()

    async def connect(self, actor: Principal, *, name: str, catalog_slug: str | None, url: str | None,  # noqa: C901, PLR0915 DZ2 taban (ADR-094)
                      auth: str, secret: str | None, user_id: UUID | None,
                      context: str | None = None, identity_mode: str = "tenant",
                      oauth_client: dict | None = None) -> McpConnection:
        """`identity_mode` (ADR-072): tenant (kurumun tek kimliği) | user (her kullanıcı kendi hesabı, OAuth) |
        mixed (okuma kurum, yazma kullanıcı). Kullanıcı / karma kipte OAuth istemcisi keşif + DCR ile ya da
        `oauth_client` ile (yönetici girer: client_id, client_secret, gerekirse yetki ve belirteç adresleri)."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        mode = check_mode(identity_mode)
        card = None
        if catalog_slug is not None:
            card = next((c for c in self.catalog() if c.slug == catalog_slug), None)
            if card is None:
                raise AppError("not_found", 404, "Katalog kartı bulunamadı")
            if not card.connectable:
                raise AppError("mcp_not_connectable", 409, "Bu bağlantı henüz desteklenmiyor (yakında)")
            url, auth = card.url or url, card.auth
        if mode == "user":                      # kurum kimliği yok: her çağrı kullanıcının kendi belirteciyle
            auth, secret = "none", None
        context = clean_context(context)
        secret = _clean_secret(auth, secret)
        if card is not None and card.context_required and not context:
            raise AppError("validation_error", 422, f"{card.context_label or 'Bağlam'} gerekli")
        if auth not in ("none", "bearer", "api_key", "basic"):
            raise AppError("validation_error", 422, "Kimlik doğrulama: none, bearer, api_key ya da basic")
        if auth != "none" and not (secret or "").strip():
            raise AppError("validation_error", 422, "Belirteç gerekli")
        if auth == "basic" and not re.fullmatch(r"[^:\s]+:\S+", secret or ""):
            raise AppError("validation_error", 422, "Kullanıcı adı (e-posta) ve API anahtarı gerekli")
        clean = clean_url(url or "", self._dev_hosts)
        host = urlsplit(clean).hostname or ""
        if host not in self._dev_hosts:
            check_resolved(await self._resolver.resolve(host))
        name = " ".join(name.split())[:60]
        slug = connection_slug(name)
        if len(name) < 2 or len(slug) < 3:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError("validation_error", 422, "Ad en az 3 harf ya da rakam içermeli")
        hosting = card.hosting if card else "on-prem"
        async with self._scope(actor.tenant_id) as uow:
            existing = await uow.mcp.list()
            limit = (await uow.effective_limits())[Limit.MCP_CONNECTIONS_PER_TENANT]
            if len(existing) >= limit:
                raise AppError("mcp_connection_limit_reached", 409, f"En fazla {limit} MCP bağlantısı")
            if any(c.slug == slug for c in existing):
                raise AppError("mcp_connection_exists", 409, "Bu adla bir bağlantı zaten var")
        client, client_secret = (await resolve_client(self._oauth, self._box is not None, self._redirect_uri,
                                                      self._resolver, self._dev_hosts, clean, name, oauth_client or {})
                                 if mode != "tenant" else (None, None))
        sname, description = server_name(actor.tenant_id, slug), f"{name} ({hosting})"
        made: list[str] = []
        try:
            if mode == "user":
                assert client is not None
                made.append(await self._gateway.create_oauth_server(sname, clean, client, client_secret, description))
            else:
                made.append(await self._gateway.create_server(sname, clean, auth, secret, description))
                if mode == "mixed":
                    assert client is not None
                    made.append(await self._gateway.create_oauth_server(user_server_name(sname), clean, client,
                                                                        client_secret, description))
            async with self._scope(actor.tenant_id) as uow:
                connection_id = await uow.mcp.create(
                    slug, name, card.slug if card else None, clean, hosting, sname, made[0], user_id, context,
                    identity_mode=mode, user_server=(user_server_name(sname), made[1]) if mode == "mixed" else None)
                if client is not None:
                    await uow.mcp.save_oauth_client(connection_id, await sealed(client, client_secret, connection_id,
                                                                          self._box))
                # Adres denetim kaydında (operatör ve kurum görsün); belirteç asla
                await uow.audit.append("mcp.requested", resource=str(connection_id), actor_type="user",
                                       detail={"by": actor.subject, "catalog": card.slug if card else None,
                                               "host": host, "hosting": hosting, "identity_mode": mode,
                                               **({"oauth": client.registration} if client else {})})
                created = await uow.mcp.get(connection_id)
        except BaseException:
            for server_id in made:                     # DB yazılamadıysa LiteLLM'de artık kalmasın
                await self._gateway.delete_server(server_id)
            raise
        assert created is not None
        if mode == "user":                     # araç listesi bağlayan yöneticinin kendi hesabıyla (OAuth sonrası)
            async with self._scope(actor.tenant_id) as uow:
                await uow.mcp.set_note(created.id, "Araçları okumak için bağlantıda “Hesabımı bağla”ya bas.")
                noted = await uow.mcp.get(created.id)
            return noted or created
        return await self._probe(actor, created, auto_approvable(card))

    async def probe(self, actor: Principal, connection: McpConnection, auto: bool) -> McpConnection:  # noqa: FBT001 DZ2 taban (ADR-094)
        """API bağlantısı da aynı denemeden geçer (ADR-051)."""
        return await self._probe(actor, connection, auto)

    async def _probe(self, actor: Principal, connection: McpConnection, auto: bool) -> McpConnection:  # noqa: FBT001 DZ2 taban (ADR-094)
        """Bağlanırken sunucu hemen denenir (yalnızca araç listesi; kurum verisi gitmez):
        - kimlik reddedildi → bağlantı oluşturulmaz, hata kullanıcıya döner (yanlış anahtar sessizce kalmasın)
        - ulaşılamadı → bekliyor kalır, nedeni not olarak bağlantıda görünür
        - ulaşıldı → katalogdaki kurum içi kartsa hemen onaylı (ADR-021 eki), değilse operatör onayı."""
        try:
            listed = await self._gateway.list_tools(connection.server_name)
        except AppError as exc:
            if exc.code == "mcp_auth_failed":
                async with self._scope(actor.tenant_id) as uow:
                    await uow.mcp.delete(connection.id)
                if connection.server_id:
                    await self._gateway.delete_server(connection.server_id)
                raise
            async with self._scope(actor.tenant_id) as uow:
                await uow.mcp.set_note(connection.id, "Bağlantı denemesi: sunucuya ulaşılamadı ya da araçları "
                                                      "okunamadı. Adresi ve sunucunun erişimini kontrol et.")
                noted = await uow.mcp.get(connection.id)
            return noted or connection
        if not auto:
            return connection
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.save_catalog(connection.id, listed)
            await uow.mcp.set_status(connection.id, "approved", "otomatik: katalog, kurum içi")
            await uow.audit.append("mcp.auto_approved", resource=str(connection.id), actor_type="system",
                                   detail={"by": "otomatik", "catalog": connection.catalog_slug})
            approved = await uow.mcp.get(connection.id)
        assert approved is not None
        return approved

    async def tools(self, actor: Principal, connection_id: UUID) -> tuple[McpConnection, list[McpTool]]:
        actor.require(Perm.CONNECTIONS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            connection = _found(await uow.mcp.get(connection_id))
        if connection.status != "approved":
            return connection, []
        listed = await self._list(connection)
        async with self._scope(actor.tenant_id) as uow:          # açılış = katalog yenileme (ADR-048)
            await uow.mcp.save_catalog(connection_id, listed)
        return connection, listed

    async def set_tools(self, actor: Principal, connection_id: UUID, tools: list[str],
                        write_tools: list[str] | None = None, approved: ChangeRequest | None = None) -> McpConnection:
        """Dört göz (ADR-052): `four_eyes_write` açıksa bağlantıya yeni yazma aracı eklemek istek olur."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            connection = _found(await uow.mcp.get(connection_id))
            if connection.status != "approved":
                raise AppError("mcp_not_approved", 409, "Bağlantı henüz onaylanmadı")
            listed = await self._list(connection)
            chosen, writes = check_tools(tools, listed,
                                         connection.write_tools if write_tools is None else write_tools)
            state = digest([list(connection.enabled_tools), list(connection.write_tools)])
            if approved is not None:
                if approved.fingerprint != state:
                    raise AppError("change_request_stale", 409, "Araçlar istekten sonra değişti; yeniden iste")
            elif set(writes) - set(connection.write_tools) and (await uow.approvals.rules()).write:
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    "mcp_write_tools", str(connection_id), connection.name,
                    {"connection_id": str(connection_id), "tools": list(chosen), "write_tools": list(writes)}, state,
                    [change("write_tools", list(connection.write_tools), list(writes)),
                     *([change("tools", list(connection.enabled_tools), list(chosen))]
                       if tuple(chosen) != tuple(connection.enabled_tools) else [])]))
        if pending is not None:
            raise pending
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.set_tools(connection_id, chosen, writes)
            await uow.mcp.save_catalog(connection_id, listed)
            await uow.jobs.enqueue(team_sync_job(actor.tenant_id, uuid4().hex))   # izin LiteLLM'e iş akışıyla
            await uow.audit.append("mcp.tools_updated", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject, "tools": list(chosen)})
            if writes != connection.write_tools:
                await uow.audit.append("mcp.write_tools_changed", resource=str(connection_id), actor_type="user",
                                       detail={"write_tools": list(writes),
                                               **(decided_audit(actor, approved) if approved
                                                  else {"by": actor.subject})})
            updated = await uow.mcp.get(connection_id)
        assert updated is not None
        return updated

    async def set_context(self, actor: Principal, connection_id: UUID, context: str | None) -> McpConnection:
        """Bağlantı bağlamı (site, varsayılan proje…): bu bağlantıyı kullanan asistanların talimatına eklenir."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        value = clean_context(context)
        async with self._scope(actor.tenant_id) as uow:
            connection = _found(await uow.mcp.get(connection_id))
            card = self._catalog.get(connection.catalog_slug or "")
            if card is not None and card.context_required and not value:
                raise AppError("validation_error", 422, f"{card.context_label or 'Bağlam'} gerekli")
            await uow.mcp.set_context(connection_id, value)
            if value != connection.context:
                await uow.mcp.reset_embeddings(connection_id)      # bağlam araç metnine girer (ADR-048)
            await uow.audit.append("mcp.context_updated", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject})
            updated = await uow.mcp.get(connection_id)
        assert updated is not None
        return updated

    async def update_credentials(self, actor: Principal, connection_id: UUID, auth: str | None,
                                 secret: str | None) -> McpConnection:
        """Kimlik bilgisini yenile (anahtar süresi doldu, yanlış girildi). Katalog kartında kimlik türü karttan;
        özel bağlantıda istekten. Belirteç yalnızca LiteLLM'e gider; yanıtta ve denetim kaydında yok."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            connection = _found(await uow.mcp.get(connection_id))
        if connection.kind == "api":
            raise AppError("validation_error", 409, "REST API bağlantısının kimliği API bağlantısı ekranından değişir")
        if connection.identity_mode == "user":
            raise AppError("validation_error", 409,
                           "Bu bağlantıda kurum kimliği yok: her kullanıcı kendi hesabını bağlar")
        card = self._catalog.get(connection.catalog_slug or "")
        kind = card.auth if card is not None else (auth or "bearer")
        if kind not in ("none", "bearer", "api_key", "basic"):
            raise AppError("validation_error", 422, "Kimlik doğrulama: none, bearer, api_key ya da basic")
        secret = _clean_secret(kind, secret)
        if kind != "none" and not secret:
            raise AppError("validation_error", 422, "Belirteç gerekli")
        if kind == "basic" and not re.fullmatch(r"[^:\s]+:\S+", secret or ""):
            raise AppError("validation_error", 422, "Kullanıcı adı (e-posta) ve API anahtarı gerekli")
        if not connection.server_id:
            raise AppError("mcp_not_approved", 409, "Bağlantı reddedilmiş; yeniden bağla")
        await self._gateway.update_credentials(connection.server_id, connection.server_name, connection.url, kind,
                                               secret, f"{connection.name} ({connection.hosting})")
        async with self._scope(actor.tenant_id) as uow:
            await uow.audit.append("mcp.credentials_updated", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject})
        return connection

    async def refresh_catalog(self, tenant_id: UUID) -> tuple[int, int]:
        """Araç kataloğunu bağlı sistemlerden yeniler (işçi): `mcp_catalog_refresh_h`'tan eski olanlar. Bir sunucunun
        hatası diğerini durdurmaz; katalog o sunucu için eski hâliyle kalır. (yenilenen, başarısız) sayısı döner."""
        async with self._scope(tenant_id) as uow:
            every_h = (await uow.effective_limits())[Limit.MCP_CATALOG_REFRESH_H]
            connections = []
            for c in await uow.mcp.list():
                age = await uow.mcp.catalog_age_h(c.id) if c.status == "approved" else 0
                if c.status == "approved" and (age is None or age >= every_h):
                    connections.append(c)
        ok = failed = 0
        for c in connections:
            try:
                listed = await self._list(c)
            except AppError:
                failed += 1
                continue
            async with self._scope(tenant_id) as uow:
                await uow.mcp.save_catalog(c.id, listed)
            ok += 1
        return ok, failed

    async def delete(self, actor: Principal, connection_id: UUID) -> None:
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            connection = _found(await uow.mcp.get(connection_id))
            await uow.mcp.delete(connection_id)
            await uow.jobs.enqueue(team_sync_job(actor.tenant_id, uuid4().hex))   # izin iş akışıyla kalkar
            for server_id in _servers(connection):        # kullanıcı belirteçleri sunucuyla birlikte gider
                await self._gateway.delete_server(server_id)
            await uow.audit.append("mcp.deleted", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject})

    async def review(self, tenant_id: UUID, connection_id: UUID, approve: bool, actor: str,  # noqa: FBT001 DZ2 taban (ADR-094)
                     note: str | None = None) -> McpConnection:
        """Operatör (CLI). Onay tek başına araç açmaz: kurum salt okunur araçları ayrıca seçer."""
        async with self._scope(tenant_id) as uow:
            connection = _found(await uow.mcp.get(connection_id))
            if connection.status != "pending":
                raise AppError("mcp_already_reviewed", 409, f"Bağlantı zaten {connection.status}")
            if approve:                                                  # ulaşılabilir mi (vekil üzerinden)
                await uow.mcp.save_catalog(connection_id, await self._list(connection))
            await uow.mcp.set_status(connection_id, "approved" if approve else "rejected", note)
            if not approve:
                for server_id in _servers(connection):
                    await self._gateway.delete_server(server_id)
            await uow.audit.append("mcp.approved" if approve else "mcp.rejected", resource=str(connection_id),
                                   actor_type="system", detail={"by": actor, "note": note})   # operatör: by alanında
            reviewed = await uow.mcp.get(connection_id)
        assert reviewed is not None
        return reviewed

    async def _list(self, connection: McpConnection) -> list[McpTool]:
        """Bağlantının araçları: kurum / karma kipte kurum kimliğiyle; kullanıcı kipinde kurum kimliği olmadığından
        bağlayan yöneticinin kendi belirteciyle (`catalog_subject`)."""
        if connection.identity_mode != "user":
            return await self._gateway.list_tools(connection.server_name)
        if not connection.catalog_subject or not connection.server_id:
            raise AppError("mcp_user_auth_required", 409, "Araçları okumak için önce bağlantıda kendi hesabını bağla")
        return await self._gateway.list_tools_as(connection.server_name, connection.server_id,
                                                 connection.catalog_subject)

    async def after_link(self, actor: Principal, connection: McpConnection) -> None:
        """Kullanıcı kipinde yönetici hesabını bağladı (OAuth geri dönüşü): araç kataloğu onun kimliğiyle okunur;
        katalogdaki kurum içi kartsa bağlantı hemen onaylı (`_probe` ile aynı kural), değilse operatör onayı."""
        if connection.identity_mode != "user" or not actor.can(Perm.CONNECTIONS_MANAGE) or not connection.server_id:
            return
        listed = await self._gateway.list_tools_as(connection.server_name, connection.server_id, actor.subject)
        auto = connection.status == "pending" and auto_approvable(self._catalog.get(connection.catalog_slug or ""))
        async with self._scope(actor.tenant_id) as uow:
            await uow.mcp.set_catalog_subject(connection.id, actor.subject)
            await uow.mcp.save_catalog(connection.id, listed)
            await uow.mcp.set_note(connection.id, None)
            if auto:
                await uow.mcp.set_status(connection.id, "approved", "otomatik: katalog, kurum içi")
                await uow.audit.append("mcp.auto_approved", resource=str(connection.id), actor_type="system",
                                       detail={"by": "otomatik", "catalog": connection.catalog_slug})

    async def forget_user(self, tenant_id: UUID, subject: str) -> int:
        """Kullanıcı kurumdan çıktı (olay tüketicisi): geçitte sakladığı bütün belirteçler silinir. Kimliğiyle
        katalog okunan bağlantıda bu bağ kalkar (sonraki yenileme başka bir yöneticinin bağlamasını bekler)."""
        async with self._scope(tenant_id) as uow:
            connections = [c for c in await uow.mcp.list() if c.identity_mode != "tenant"]
        for c in connections:                     # kayıt dışı kalmış belirteç de gitsin: bütün kullanıcı kipleri
            server_id = c.user_server_id if c.identity_mode == "mixed" else c.server_id
            if server_id:
                await self._gateway.delete_user_token(server_id, subject)
        async with self._scope(tenant_id) as uow:
            await uow.mcp.unlink_everywhere(subject)
        return len(connections)

    async def sync_team(self, tenant_id: UUID) -> bool:
        """İş akışının adımı (`workflows/team.py`): kurumun güncel onaylı bağlantılarından LiteLLM takım izni (tam
        liste, üzerine yazar — idempotent). Takım yoksa (kurum etkin değil) False. Geçit yanıt vermezse AppError."""
        async with self._scope(tenant_id) as uow:
            team = await uow.tenants.litellm_team()
            connections = await uow.mcp.list()
        if team is None:
            return False
        await self._gateway.set_team_permissions(team, team_permissions(connections))
        return True


def _servers(connection: McpConnection) -> list[str]:
    return [s for s in (connection.server_id, connection.user_server_id) if s]


def _found(connection: McpConnection | None) -> McpConnection:
    if connection is None:
        raise AppError("not_found", 404, "Bağlantı bulunamadı")
    return connection


def _clean_secret(auth: str, secret: str | None) -> str | None:
    """Yapıştırırken gelen boşluk ve satır sonu atılır (Atlassian anahtarında 401 sebebiydi); basic'te iki parça
    ayrı ayrı kırpılır."""
    if secret is None:
        return None
    if auth == "basic" and ":" in secret:
        user, _, key = secret.partition(":")
        return f"{user.strip()}:{key.strip()}"
    return secret.strip()
