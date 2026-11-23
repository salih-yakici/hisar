import logging
from collections.abc import Mapping
from uuid import uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.ratelimit import PER_HOUR, RateBucket
from modules.platform.contract import DirectoryEntry, Notice, TenantStatus, notify_job
from modules.platform.domain.client_ip import rate_bucket
from modules.platform.domain.session import SessionData
from modules.platform.domain.tenant import is_reserved_slug, normalize_company_name
from modules.platform.ports import PlatformScope, RateLimiter, TenantDirectory

log = logging.getLogger("hisar.signup")

SIGNUP_BUCKET = RateBucket("signup", PER_HOUR, "signup_per_hour_per_ip")
_OPEN = {TenantStatus.PENDING_APPROVAL, TenantStatus.PROVISIONING}


class SignupService:
    """Kendi kendine başvuru (ADR-014). Kiracı pending_approval açılır; onay operatörde."""

    def __init__(self, directory: TenantDirectory, scope: PlatformScope, limiter: RateLimiter,
                 platform_limits: Mapping[Limit, int], ops_email: str = "") -> None:
        self._directory, self._scope, self._limiter = directory, scope, limiter
        self._per_hour = platform_limits[Limit.SIGNUP_PER_HOUR_PER_IP]
        self._ops_email = ops_email

    async def submit(self, session: SessionData, company_name: str, slug: str, client_ip: str) -> DirectoryEntry:
        if not await self._limiter.hit(SIGNUP_BUCKET.key(rate_bucket(client_ip)), self._per_hour,
                                       SIGNUP_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Çok fazla başvuru; daha sonra tekrar dene")
        if not session.email_verified:
            raise AppError("email_not_verified", 403, "Önce e-posta adresini doğrula")
        if session.tenant_id is not None:
            raise AppError("already_member", 409, "Hesabın zaten bir kuruma bağlı")

        previous = await self._directory.signup_for_subject(session.subject)
        if previous and previous.status in _OPEN:
            raise AppError("signup_pending", 409, "Bekleyen bir başvurun var")
        if previous and previous.status is TenantStatus.ACTIVE:
            raise AppError("already_member", 409, "Başvurun onaylandı; yeniden giriş yap")

        try:
            name = normalize_company_name(company_name)
        except ValueError:
            raise AppError("validation_error", 422, "Kurum adı geçersiz") from None
        if is_reserved_slug(slug):
            raise AppError("slug_taken", 409, "Bu kısa ad kullanımda")   # ayrılmış = alınmış

        async with self._scope(uuid4()) as uow:
            tenant = await uow.tenants.create(name, slug, requested_by=session.subject,
                                              requester_email=session.email)
            owner = await uow.users.create(session.subject, session.email, Role.OWNER)
            await uow.audit.append("tenant.signup_requested", resource=slug, actor_type="user",
                                   user_id=owner.id, detail={"by": session.subject})
            # Operatöre e-posta başvuruyla aynı transaction'da kuyrukta (H17); gönderilince tenant.signup_notified
            if self._ops_email:
                await uow.jobs.enqueue(notify_job(tenant.id, Notice.SIGNUP_RECEIVED, str(tenant.id)))
            else:
                log.warning("signup.notice_disabled", extra={"tenant_id": str(tenant.id)})   # OPS_NOTIFY_EMAIL yok
        return DirectoryEntry(tenant.id, tenant.slug, tenant.status)

    async def status(self, session: SessionData) -> DirectoryEntry:
        entry = await self._directory.signup_for_subject(session.subject)
        if entry is None:
            raise AppError("not_found", 404, "Başvuru bulunamadı")
        return entry
