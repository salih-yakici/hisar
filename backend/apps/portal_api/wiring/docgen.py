"""Sunum şablonlarının bağlaması (SM): docgen'in kiracı işlemi — şablon tablosu, denetim kaydı ve idempotency
(platform sözleşmesi), kısıtlar — tek `tenant_session` içinde. Bileşimin ortak `PgTenantScope`'una katılmaz: docgen
tablosuna yalnızca portal-api'nin şablon uçları dokunur (security koşul 6; ops-api ve öbür süreçler `docgen` rolü
almaz).

Dosyanın kendisini yalnızca docgen-service açar ve nesne deposuna yazar (portal-api nesne deposu kullanıcısı almaz):
`TemplateFiles` HTTP istemcisi, servis belirteci + kasada imzalı iş belirteci (`docgen-portal`, `aud=docgen-service`).
İş belirteci imzalayıcısı süreç başına tek (önbellek); kasa yoksa sunum motoru kullanılamaz (`docgen_unavailable`).
İstemci ilk dosya işleminde kurulur (`OnDemandFiles`): liste, tekil ve PATCH docgen-service'siz çalışır, izin denetimi
her zaman önce."""
from __future__ import annotations

from collections.abc import AsyncGenerator, Awaitable, Callable, Iterable, Mapping
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_scope
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.crypto import make_signer
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.job_token import JobTokens
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore
from modules.docgen.adapters.http_files import HttpTemplateFiles
from modules.docgen.adapters.http_transport import UNAVAILABLE, HttpDocgenTransport
from modules.docgen.adapters.pg_templates import PgTemplateRepository
from modules.docgen.contract import DOCGEN_TOKEN_AUDIENCE, DOCGEN_TOKEN_SIGNERS
from modules.docgen.ports import DocgenScope, StoredTemplate, TemplateFiles, TemplateRecord
from modules.docgen.services.presentation_settings import PresentationSettingsService
from modules.docgen.services.templates import TemplatesService
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.services.users import actor_user_id


class PgDocgenUnit:
    def __init__(self, session: AsyncSession, tenant_id: UUID, defaults: Mapping[Limit, int]) -> None:
        self.presentation_templates = PgTemplateRepository(session, tenant_id)
        self.audit = PgAuditLog(session, tenant_id)
        self.idempotency = PgIdempotency(session, tenant_id)
        self._limits, self._tenant_id = LimitsService(defaults, PgLimitStore(session)), tenant_id

    async def effective_limits(self) -> Mapping[Limit, int]:
        return await self._limits.effective(self._tenant_id)

    async def allow_presentations(self, *, allowed: bool, by: str, reason: str) -> None:
        await self._limits.change(self._tenant_id, Limit.PRESENTATIONS_ALLOWED, int(allowed), by, reason,
                                  within_bounds=True)


def docgen_scope(sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int]) -> DocgenScope:
    @asynccontextmanager
    async def scope(tenant_id: UUID) -> AsyncGenerator[PgDocgenUnit]:
        async with tenant_session(sessions, tenant_id) as s:
            yield PgDocgenUnit(s, tenant_id, defaults)
    return scope


def _job_tokens(request: Request) -> JobTokens:
    """Süreç başına tek imzalayıcı (belirteç süresince önbellekte); kasa yoksa sunum motoru yok."""
    jobs: JobTokens | None = getattr(request.app.state, "docgen_jobs", None)
    if jobs is None:
        key = DOCGEN_TOKEN_SIGNERS["portal-api"]
        signer = make_signer(key)
        if signer is None:
            raise AppError(*UNAVAILABLE)
        jobs = JobTokens(signer.sign_jwt, key, DOCGEN_TOKEN_AUDIENCE)
        request.app.state.docgen_jobs = jobs
    return jobs


def get_template_files(request: Request) -> TemplateFiles:
    s = get_portal_settings()
    if not s.docgen_service_token:
        raise AppError(*UNAVAILABLE)
    return HttpTemplateFiles(HttpDocgenTransport(request.app.state.http, s.docgen_service_url, s.docgen_service_token,
                                                 _job_tokens(request), timeout_s=s.docgen_timeout_s))


class OnDemandFiles:
    """`TemplateFiles`: HTTP istemcisi ilk dosya işleminde kurulur (yükleme, logo, silme). Servis izni dosyaya
    dokunmadan önce denetler; docgen bağlı değilse yalnızca dosya işi `docgen_unavailable` (502) alır."""

    def __init__(self, request: Request) -> None:
        self._request = request

    async def store_template(self, tenant_id: UUID, template_id: UUID, content: bytes) -> StoredTemplate:
        return await get_template_files(self._request).store_template(tenant_id, template_id, content)

    async def store_logo(self, tenant_id: UUID, logo_id: UUID, content: bytes) -> str:
        return await get_template_files(self._request).store_logo(tenant_id, logo_id, content)

    async def delete(self, tenant_id: UUID, key: str) -> None:
        await get_template_files(self._request).delete(tenant_id, key)


def get_templates_service(request: Request) -> TemplatesService:
    return TemplatesService(docgen_scope(request.app.state.sessions, request.app.state.limit_defaults),
                            OnDemandFiles(request))


def get_presentation_settings(request: Request) -> PresentationSettingsService:
    return PresentationSettingsService(docgen_scope(request.app.state.sessions, request.app.state.limit_defaults))


async def docgen_actor_user(principal: Principal = Depends(current_principal),
                            scope: PgTenantScope = Depends(get_scope)) -> UUID | None:
    """`created_by` ve denetim kaydının kullanıcısı: oturumdaki kişinin kurumdaki kaydı."""
    async with scope(principal.tenant_id) as uow:
        return await actor_user_id(uow, principal)


TemplatePeople = Callable[[Iterable[TemplateRecord]], Awaitable[dict[UUID, str]]]


def docgen_people(principal: Principal = Depends(current_principal),
                  scope: PgTenantScope = Depends(get_scope)) -> TemplatePeople:
    """Şablonu yükleyenin gösterimi: satırlardaki `created_by` kimlikleri → e-posta. Router servisten (izin
    denetiminden) sonra çağırır; yalnızca bu kimlikler okunur. Kurumdan çıkmış kişi bulunmaz, yükleyen boş görünür."""
    async def lookup(records: Iterable[TemplateRecord]) -> dict[UUID, str]:
        wanted = {r.created_by for r in records if r.created_by is not None}
        if not wanted:
            return {}
        async with scope(principal.tenant_id) as uow:
            found = [await uow.users.get(user_id) for user_id in sorted(wanted)]
        return {u.id: u.email for u in found if u is not None}
    return lookup
