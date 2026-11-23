"""Kurum SSO onayı (ADR-034): operatör inceler, ops-api Keycloak'ta kimlik sağlayıcıyı kurar ya da kaldırır.
İstemci sırrı yalnızca uygulanırken okunur ve aynı işlemde veritabanından silinir."""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core.errors import AppError
from modules.platform.domain.sso import (
    SsoConfig,
    SsoStatus,
    dns_record,
    idp_alias,
    idp_mappers,
    idp_representation,
    resolved_public,
)
from modules.platform.ports import HostResolver, OpsDirectory, PlatformScope, SsoIdentityAdmin
from modules.platform.services.ops_limits import OPS_NOTE_MAX, OPS_NOTE_MIN


@dataclass(frozen=True)
class SsoQueueRow:
    tenant_slug: str
    tenant_name: str
    protocol: str
    provider: str
    domain: str
    status: str
    live: bool
    enabled: bool
    submitted_by: str | None
    submitted_at: object
    updated_at: object


class OpsSsoService:
    def __init__(self, directory: OpsDirectory, scope: PlatformScope, idp: SsoIdentityAdmin, hosts: HostResolver,
                 dev_hosts: frozenset[str] = frozenset()) -> None:
        self._directory, self._scope, self._idp = directory, scope, idp
        self._hosts, self._dev_hosts = hosts, dev_hosts

    async def queue(self) -> list[SsoQueueRow]:
        """Onay bekleyenler önce, sonra canlı bağlantılar."""
        tenants = {t["tenant_id"]: t for t in await self._directory.list()}
        rows = [SsoQueueRow(tenants[r["tenant_id"]]["slug"], tenants[r["tenant_id"]]["name"], r["protocol"],
                            r["provider"], r["domain"], r["status"], r["live"], r["enabled"], r["submitted_by"],
                            r["submitted_at"], r["updated_at"])
                for r in await self._directory.sso_queue() if r["tenant_id"] in tenants]
        return sorted(rows, key=lambda r: (r.status != SsoStatus.SUBMITTED.value, r.tenant_slug))

    async def detail(self, slug: str) -> tuple[SsoConfig | None, str | None, str | None]:
        """(ayar, DNS kaydı adı, değeri). Sır dönmez."""
        tenant_id = await self._tenant(slug)
        async with self._scope(tenant_id) as uow:
            cfg = await uow.sso.get()
        if cfg is None:
            return None, None, None
        name, value = dns_record(cfg.domain, cfg.domain_token)
        return cfg, name, value

    async def approve(self, slug: str, actor: str, note: str | None) -> None:
        tenant_id = await self._tenant(slug)
        async with self._scope(tenant_id) as uow:
            cfg = await uow.sso.get()
            secret = await uow.sso.secret()
            tenant = await uow.tenants.get()
        if cfg is None or cfg.status is not SsoStatus.SUBMITTED:
            raise AppError("sso_not_submitted", 409, "Onay bekleyen SSO isteği yok")
        if not cfg.domain_verified:
            raise AppError("sso_domain_unverified", 409, "Alan adı doğrulanmamış")
        assert tenant is not None
        host = (urlsplit(cfg.metadata_url).hostname or "").lower()
        if host not in self._dev_hosts:
            resolved_public(await self._hosts.resolve(host))      # Keycloak iç ağa istek atmasın (yeniden denetim)
        imported = await self._idp.import_idp_config(slug, cfg.protocol.value, cfg.metadata_url)
        await self._idp.ensure_idp(slug, idp_representation(slug, tenant.name, cfg, imported, secret),
                                   idp_mappers(slug, cfg))
        async with self._scope(tenant_id) as uow:
            current = await uow.sso.get(lock=True)
            if current is None or current.updated_at != cfg.updated_at:
                # Keycloak'a uygulanan, incelenen hâliydi; kurum bu arada değiştirdiyse yeniden onay gerekir
                raise AppError("sso_changed", 409, "İstek inceleme sırasında değişti; yeniden incele")
            await uow.sso.review(True, actor, _note(note))
            await uow.audit.append("sso.approved", actor_type="system",
                                   detail={"by": actor, "domain": cfg.domain, "idp": idp_alias(slug)})

    async def reject(self, slug: str, actor: str, note: str) -> None:
        tenant_id = await self._tenant(slug)
        reason = _note(note)
        if reason is None:
            raise AppError("validation_error", 422, "Ret gerekçesi 3–300 karakter olmalı")
        async with self._scope(tenant_id) as uow:
            cfg = await uow.sso.get(lock=True)
            if cfg is None or cfg.status is not SsoStatus.SUBMITTED:
                raise AppError("sso_not_submitted", 409, "Onay bekleyen SSO isteği yok")
            await uow.sso.review(False, actor, reason)
            await uow.audit.append("sso.rejected", actor_type="system", detail={"by": actor, "reason": reason})

    async def remove(self, slug: str, actor: str, note: str) -> None:
        """Keycloak'tan kaldırır: kurumun sağlayıcısıyla giriş biter, parola/davet girişi sürer."""
        tenant_id = await self._tenant(slug)
        reason = _note(note)
        if reason is None:
            raise AppError("validation_error", 422, "Gerekçe 3–300 karakter olmalı")
        async with self._scope(tenant_id) as uow:
            cfg = await uow.sso.get()
        if cfg is None or not cfg.live:
            raise AppError("sso_not_live", 409, "Kurumun etkin SSO bağlantısı yok")
        await self._idp.remove_idp(slug, idp_alias(slug))
        async with self._scope(tenant_id) as uow:
            await uow.sso.unlink(actor, reason)
            await uow.audit.append("sso.removed", actor_type="system", detail={"by": actor, "reason": reason})

    async def _tenant(self, slug: str) -> UUID:
        entry = next((r for r in await self._directory.list() if r["slug"] == slug), None)
        if entry is None:
            raise AppError("tenant_not_found", 404, "Kurum bulunamadı")
        return entry["tenant_id"]


def _note(note: str | None) -> str | None:
    text = " ".join((note or "").split())
    if not text:
        return None
    if not OPS_NOTE_MIN <= len(text) <= OPS_NOTE_MAX:
        raise AppError("validation_error", 422, f"Not {OPS_NOTE_MIN}–{OPS_NOTE_MAX} karakter olmalı")
    return text
