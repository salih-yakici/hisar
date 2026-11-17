import logging
from collections.abc import Mapping
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.platform.contract import Notice, Tenant, TenantStatus, notify_job
from modules.platform.ports import (
    OrganizationAdmin,
    PlatformScope,
    ProvisioningLock,
    TeamAdmin,
    TenantDirectory,
    TenantRealms,
)

log = logging.getLogger(__name__)


class ProvisioningService:
    """Kiracı onayı ve kurulumu — saga / süreç yöneticisi (ANAYASA §5, ADR-014).

    pending_approval → provisioning → [kurum realm'i + sahip hesabı (YT1) ya da eski Keycloak organizasyonu,
    LiteLLM takımı] → active.
    Her dış adım idempotent; yarıda kalan `resume` ile kaldığı yerden tamamlanır.
    Tüm akış tek kilit altında: kapasite yarışı ve çift kaynak yok.
    """

    def __init__(self, directory: TenantDirectory, scope: PlatformScope, orgs: OrganizationAdmin,
                 teams: TeamAdmin, lock: ProvisioningLock, platform_limits: Mapping[Limit, int],
                 realms: TenantRealms | None = None) -> None:
        """`realms` verilirse kurum kendi realm'inde kurulur (YT1, ADR-092); organizasyon yolu geçiş için."""
        self._directory, self._scope, self._orgs, self._teams = directory, scope, orgs, teams
        self._realms = realms
        self._lock = lock
        self._capacity = platform_limits[Limit.ACTIVE_TENANTS]

    async def approve(self, slug: str, actor: str) -> Tenant:
        async with self._lock():
            entry = await self._entry(slug)
            if entry.status is TenantStatus.PENDING_APPROVAL:
                if self._capacity and await self._directory.active_count() >= self._capacity:   # 0 = sınırsız
                    raise AppError("capacity_full", 409,
                                   f"Aktif kiracı sınırı ({self._capacity}) dolu; başvuru beklemede kalır")
                await self._move(entry.tenant_id, {TenantStatus.PENDING_APPROVAL}, TenantStatus.PROVISIONING,
                                 "tenant.approved", actor)
            elif entry.status is not TenantStatus.PROVISIONING:
                raise AppError("invalid_tenant_status", 409, f"Kiracı durumu onaya uygun değil: {entry.status}")
            return await self._provision(entry.tenant_id, actor)

    async def resume(self, slug: str, actor: str) -> Tenant:
        """Yarıda kalan kurulumu tamamlar (yalnızca provisioning)."""
        async with self._lock():
            entry = await self._entry(slug)
            if entry.status is not TenantStatus.PROVISIONING:
                raise AppError("invalid_tenant_status", 409, f"Tamamlanacak kurulum yok: {entry.status}")
            return await self._provision(entry.tenant_id, actor)

    async def reject(self, slug: str, actor: str, reason: str) -> None:
        async with self._lock():
            entry = await self._entry(slug)
            await self._move(entry.tenant_id, {TenantStatus.PENDING_APPROVAL}, TenantStatus.REJECTED,
                             "tenant.rejected", actor, {"reason": reason})
            # Başvuranın üyeliği kalkar: tek kiracı kuralı yeniden başvurusunu engellemesin (ADR-015)
            async with self._scope(entry.tenant_id) as uow:
                for user in await uow.users.list():
                    await uow.users.delete(user.id)
                await uow.tenants.release_slug()        # kısa ad kalıcı kapılamasın (Z10)

    async def suspend(self, slug: str, actor: str, reason: str) -> int:
        """Askıya alma (security Z8): takımın her anahtarı anında engellenir, sonra durum değişir.

        Sıra bilinçli: engelleme idempotent ve önce yapılır; yarıda kalırsa kiracı hâlâ
        `active` görünür ve komut yeniden çalıştırılabilir (tersi: askıda görünüp çalışan anahtar).
        """
        async with self._lock():
            entry = await self._entry(slug)
            if entry.status is not TenantStatus.ACTIVE:
                raise AppError("invalid_tenant_status", 409, f"Askıya alınamaz: {entry.status}")
            async with self._scope(entry.tenant_id) as uow:
                team = await uow.tenants.litellm_team()
            blocked = await self._teams.suspend_team(team) if team else 0
            await self._move(entry.tenant_id, {TenantStatus.ACTIVE}, TenantStatus.SUSPENDED,
                             "tenant.suspended", actor, {"reason": reason, "blocked_keys": blocked})
            return blocked

    async def reactivate(self, slug: str, actor: str) -> int:
        async with self._lock():
            entry = await self._entry(slug)
            async with self._scope(entry.tenant_id) as uow:
                team = await uow.tenants.litellm_team()
            count = await self._teams.reactivate_team(team) if team else 0
            await self._move(entry.tenant_id, {TenantStatus.SUSPENDED}, TenantStatus.ACTIVE,
                             "tenant.reactivated", actor)
            return count

    async def _provision(self, tenant_id: UUID, actor: str) -> Tenant:
        try:
            return await self._provision_steps(tenant_id, actor)
        except AppError as exc:
            # Yarıda kalan kurulum iz bırakır (security Z12); resume ile tamamlanır
            async with self._scope(tenant_id) as uow:
                await uow.audit.append("tenant.provisioning_failed", detail={"by": actor, "error": exc.code})
            raise

    async def _provision_steps(self, tenant_id: UUID, actor: str) -> Tenant:
        async with self._scope(tenant_id) as uow:
            tenant = await uow.tenants.get()
            owners = await uow.users.with_role(Role.OWNER)
            known_org = await uow.tenants.idp_org()

        if self._realms is not None:
            org_id = await self._provision_realm(tenant_id, tenant.slug, tenant.name, owners)
        else:
            org_id = await self._orgs.ensure_org(tenant.slug, tenant.name, tenant_id, known_org)
            if org_id != known_org:     # kimlik hemen kayda: yarıda kalırsa resume aynı organizasyonu tanır
                async with self._scope(tenant_id) as uow:
                    await uow.tenants.set_idp_org(org_id)
            for owner in owners:
                await self._orgs.ensure_member(org_id, owner.subject)
        team_id = await self._teams.ensure_team(tenant_id, tenant.slug)
        await self._sync_rate(tenant_id, team_id)

        async with self._scope(tenant_id) as uow:
            await uow.tenants.set_litellm_team(team_id)
            if not await uow.tenants.transition({TenantStatus.PROVISIONING}, TenantStatus.ACTIVE):
                raise AppError("invalid_tenant_status", 409, "Kurulum sırasında kiracı durumu değişti")
            await uow.audit.append("tenant.activated", resource=tenant.slug,
                                   detail={"by": actor, "idp_org_id": org_id, "litellm_team_id": team_id})
            for owner in owners:   # onay e-postası etkinleşmeyle aynı transaction'da kuyrukta (H17)
                await uow.jobs.enqueue(notify_job(tenant_id, Notice.TENANT_APPROVED, str(tenant_id), owner.id))
            tenant = await uow.tenants.get()
        return tenant

    async def _provision_realm(self, tenant_id: UUID, slug: str, name: str, owners: list) -> str:
        """Kurum realm'i (YT1): realm açılır, başvuran sahipler o realm'de rol:owner ile oluşturulur ve parola
        belirleme e-postası alır; kayıttaki kimlik yeni hesaba taşınır (başvuru hesabı hisar realm'inde kalır,
        sonra silinir). Her adım idempotent: yarıda kalırsa resume aynı hesabı bulur; parolası olmayan hesaba
        e-posta yeniden gider (ilk gönderim düştüyse sahip parolasız kalmaz)."""
        assert self._realms is not None
        await self._realms.ensure(slug, tenant_id, name)
        for owner in owners:
            subject, needs_setup = await self._realms.ensure_user(slug, owner.email, ("rol:owner",))
            if subject != owner.subject:
                async with self._scope(tenant_id) as uow:
                    await uow.users.set_subject(owner.id, subject)
            if needs_setup:
                await self._realms.send_setup_email(slug, subject)
        return f"realm:{slug}"

    async def sync_team_limits(self, tenant_id: UUID) -> bool:
        """Kurumun etkin team_tpm / team_rpm kısıtlarını LiteLLM takımına yazar (Y12). Takım yoksa False."""
        async with self._scope(tenant_id) as uow:
            team = await uow.tenants.litellm_team()
        if team is None:
            return False
        await self._sync_rate(tenant_id, team)
        return True

    async def _sync_rate(self, tenant_id: UUID, team_id: str) -> None:
        async with self._scope(tenant_id) as uow:
            limits = await uow.effective_limits()
        await self._teams.set_team_rate(team_id, limits[Limit.TEAM_TPM], limits[Limit.TEAM_RPM])

    async def _entry(self, slug: str):
        entry = await self._directory.by_org_alias(slug)
        if entry is None:
            raise AppError("tenant_not_found", 404, f"Kiracı yok: {slug}")
        return entry

    async def _move(self, tenant_id: UUID, allowed: set[TenantStatus], to: TenantStatus,
                    action: str, actor: str, detail: dict | None = None) -> None:
        async with self._scope(tenant_id) as uow:
            if not await uow.tenants.transition(allowed, to):
                raise AppError("invalid_tenant_status", 409, f"Geçiş yapılamaz → {to}")
            slug = (await uow.tenants.get()).slug
            await uow.audit.append(action, resource=slug, detail={"by": actor, **(detail or {})})
