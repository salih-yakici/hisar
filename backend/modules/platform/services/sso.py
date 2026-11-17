"""Kurum SSO sihirbazı (ADR-034): sahibi kurar, yöneticisi görür. Keycloak'a dokunmaz — operatör onaylar, ops-api
uygular. Grup eşlemesi ve aç/kapa onaysızdır (uygulamada; Keycloak değişmez)."""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.platform.domain.sso import (
    SsoConfig,
    check_submittable,
    clean_draft,
    clean_group_map,
    dns_record,
    domain_proven,
    idp_alias,
    resolved_public,
)
from modules.platform.ports import HostResolver, PlatformScope, TxtResolver


@dataclass(frozen=True)
class ServiceProvider:
    """Kurumun kendi sağlayıcısına gireceği bilgiler (Keycloak aracı)."""

    redirect_uri: str          # OIDC yönlendirme adresi = SAML ACS
    saml_entity_id: str
    saml_metadata_url: str


@dataclass(frozen=True)
class SsoView:
    config: SsoConfig | None
    sp: ServiceProvider
    dns_name: str | None
    dns_value: str | None


class SsoService:
    def __init__(self, scope: PlatformScope, txt: TxtResolver, hosts: HostResolver, *, keycloak_public_url: str,
                 realm: str, dev_hosts: frozenset[str] = frozenset(),
                 dev_verified_domains: frozenset[str] = frozenset()) -> None:
        """`dev_verified_domains`: yalnızca yerel geliştirme — DNS'i olmayan deneme alanları (ör. hisar.test)."""
        self._scope, self._txt, self._hosts = scope, txt, hosts
        self._kc, self._realm = keycloak_public_url.rstrip("/"), realm
        self._dev_hosts, self._dev_domains = dev_hosts, dev_verified_domains

    async def view(self, actor: Principal) -> SsoView:
        actor.require(Perm.SSO_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            cfg = await uow.sso.get()
            tenant = await uow.tenants.get()
        assert tenant is not None
        broker = f"{self._kc}/realms/{self._realm}/broker/{idp_alias(tenant.slug)}/endpoint"
        sp = ServiceProvider(broker, f"{self._kc}/realms/{self._realm}", f"{broker}/descriptor")
        name, value = dns_record(cfg.domain, cfg.domain_token) if cfg else (None, None)
        return SsoView(cfg, sp, name, value)

    async def save(self, actor: Principal, *, protocol: str, provider: str, metadata_url: str,
                   client_id: str | None, client_secret: str | None, domain: str, email_claim: str | None,
                   group_claim: str | None) -> SsoView:
        """Taslak kaydı. Onaydaki istek düzenlenirse taslağa döner (yeniden gönderilir); canlı bağlantı yeni onaya
        kadar eski ayarla çalışmayı sürdürür."""
        actor.require(Perm.SSO_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            current = await uow.sso.get(lock=True)
            draft = clean_draft(protocol=protocol, provider=provider, metadata_url=metadata_url,
                                client_id=client_id, client_secret=client_secret, domain=domain,
                                email_claim=email_claim, group_claim=group_claim,
                                had_secret=bool(current and current.has_secret and current.protocol.value == protocol),
                                dev_hosts=self._dev_hosts)
            await self._check_public(draft.metadata_url)
            await uow.sso.save_draft(draft)
            await uow.audit.append("sso.saved", actor_type="user", detail={"domain": draft.domain,
                                                                           "protocol": draft.protocol.value})
        return await self.view(actor)

    async def verify_domain(self, actor: Principal) -> SsoView:
        actor.require(Perm.SSO_MANAGE)
        cfg = await self._require(actor)
        if not cfg.domain_verified:
            name, _ = dns_record(cfg.domain, cfg.domain_token)
            if cfg.domain not in self._dev_domains and not domain_proven(await self._txt.txt(name), cfg.domain_token):
                raise AppError("sso_dns_not_found", 409,
                               "DNS kaydı bulunamadı. Kayıt yeni eklendiyse yayılması birkaç dakika sürebilir.")
            async with self._scope(actor.tenant_id) as uow:
                await uow.sso.mark_verified()
                await uow.audit.append("sso.domain_verified", actor_type="user", detail={"domain": cfg.domain})
        return await self.view(actor)

    async def submit(self, actor: Principal) -> SsoView:
        actor.require(Perm.SSO_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            cfg = await uow.sso.get(lock=True)
            if cfg is None:
                raise AppError("sso_not_configured", 404, "Önce bağlantı bilgilerini kaydet")
            check_submittable(cfg)
            who = await self._who(uow, actor)
            await uow.sso.submit(who)
            await uow.audit.append("sso.submitted", actor_type="user", detail={"domain": cfg.domain})
        return await self.view(actor)

    async def set_groups(self, actor: Principal, group_map: dict[str, str]) -> SsoView:
        actor.require(Perm.SSO_GROUPS)
        cleaned = clean_group_map(group_map)
        await self._require(actor)
        async with self._scope(actor.tenant_id) as uow:
            await uow.sso.set_group_map(cleaned)
            await uow.audit.append("sso.groups_changed", actor_type="user", detail={"rules": len(cleaned)})
        return await self.view(actor)

    async def set_enabled(self, actor: Principal, enabled: bool) -> SsoView:
        """Kapatınca kurumun sağlayıcısından gelen girişler kuruma bağlanmaz (Keycloak kaydı operatörde kalır)."""
        actor.require(Perm.SSO_MANAGE)
        cfg = await self._require(actor)
        if not cfg.live:
            raise AppError("sso_not_live", 409, "SSO henüz etkin değil")
        async with self._scope(actor.tenant_id) as uow:
            await uow.sso.set_enabled(enabled)
            await uow.audit.append("sso.enabled" if enabled else "sso.disabled", actor_type="user")
        return await self.view(actor)

    async def withdraw(self, actor: Principal) -> None:
        """Henüz canlı olmayan isteği siler. Canlı bağlantıyı kaldırmak operatörden istenir."""
        actor.require(Perm.SSO_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            cfg = await uow.sso.get(lock=True)
            if cfg is None:
                return
            if cfg.live:
                raise AppError("sso_live", 409, "Etkin SSO bağlantısını kapatmak için önce kapat, kaldırma için "
                               "destekle iletişime geç")
            await uow.sso.delete()
            await uow.audit.append("sso.withdrawn", actor_type="user")

    async def _require(self, actor: Principal) -> SsoConfig:
        async with self._scope(actor.tenant_id) as uow:
            cfg = await uow.sso.get()
        if cfg is None:
            raise AppError("sso_not_configured", 404, "Önce bağlantı bilgilerini kaydet")
        return cfg

    async def _check_public(self, url: str) -> None:
        host = (urlsplit(url).hostname or "").lower()
        if host not in self._dev_hosts:
            resolved_public(await self._hosts.resolve(host))   # Keycloak bu adresi okuyacak: iç ağa yönelmesin

    @staticmethod
    async def _who(uow, actor: Principal) -> str:
        user = await uow.users.get_by_subject(actor.subject)
        return user.email if user else actor.subject

