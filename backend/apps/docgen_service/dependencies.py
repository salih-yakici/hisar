"""docgen-service bileşimi (SM): port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4).

Kiracı işlemi yalnızca docgen tablosu (okuma) + kısıtlar (platform); denetim kaydı ve başka modülün tablosu yok
(security koşul 6). Hisar varsayılan şablonu açılışta kurum şablonlarıyla aynı denetimden geçer (security koşul 3);
geçmezse süreç başlamaz. Ölçü yazı tiplerinin SHA-256'sı açılışta denetlenir (security koşul 8).
"""
from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.docgen_service.config import DocgenSettings
from hisar_core.config import relaxed_env
from hisar_core.crypto import VaultRequiredError, make_signer
from hisar_core.db import tenant_session
from hisar_core.job_token import JobTokenVerifier
from hisar_core.json_values import as_array
from hisar_core.limits import Limit
from modules.docgen.adapters.measure_fonts import load_fonts
from modules.docgen.adapters.pg_templates import PgTemplateRepository
from modules.docgen.adapters.pillow_logo import PillowLogoCleaner
from modules.docgen.adapters.pptx_draw import PptxDeckDrawer
from modules.docgen.adapters.pptx_inspector import PptxTemplateInspector
from modules.docgen.contract import DOCGEN_TOKEN_AUDIENCE, DOCGEN_TOKEN_SIGNERS
from modules.docgen.ports import TemplateObjects, TemplateRecords, TemplateRepository, TenantLimits
from modules.docgen.services.gate import WorkGate
from modules.docgen.services.processing import TemplateProcessing
from modules.docgen.services.rendering import RenderService
from modules.platform.adapters.pg_limits import PgTenantLimits

DEFAULT_TEMPLATE = Path(__file__).resolve().parents[2] / "modules" / "docgen" / "assets" / "hisar-default.pptx"


def template_records(sessions: async_sessionmaker[AsyncSession]) -> TemplateRecords:
    @asynccontextmanager
    async def scope(tenant_id: UUID) -> AsyncGenerator[TemplateRepository]:
        async with tenant_session(sessions, tenant_id) as s:
            yield PgTemplateRepository(s, tenant_id)
    return scope


def token_verifier(settings: DocgenSettings) -> JobTokenVerifier:
    """İş belirteci: yalnızca üç çağıranın kasa anahtarı, hedef docgen-service. Açık anahtarlar kasa kuruluysa kasadan
    (`TransitSigner.public_jwks`); `DOCGEN_JOB_JWKS` yalnızca yerel / test yedeği (guard-service emsali)."""
    signers = [make_signer(name) for name in DOCGEN_TOKEN_SIGNERS.values()]
    if all(signers):
        jwks: dict[str, object] = {"keys": [k for signer in signers if signer
                                            for k in as_array(signer.public_jwks().get("keys"))]}
    elif relaxed_env():
        jwks = json.loads(settings.docgen_job_jwks or "{}")
    else:
        raise VaultRequiredError("docgen iş belirteci anahtarları kasa ister (docgen-portal, -agent, -runs)")
    if not as_array(jwks.get("keys")):
        raise RuntimeError("docgen iş belirteci anahtarları yok (kasa ya da yerelde DOCGEN_JOB_JWKS)")
    return JobTokenVerifier(jwks, DOCGEN_TOKEN_AUDIENCE, frozenset(DOCGEN_TOKEN_SIGNERS.values()))


@dataclass(frozen=True)
class DocgenServices:
    processing: TemplateProcessing
    rendering: RenderService
    verifier: JobTokenVerifier


def build(settings: DocgenSettings, records: TemplateRecords, objects: TemplateObjects, limits: TenantLimits,
          defaults: Mapping[Limit, int], *, verifier: JobTokenVerifier | None = None) -> DocgenServices:
    """`verifier` yalnızca testlerde (test anahtarı)."""
    inspector, gate = PptxTemplateInspector(), WorkGate(settings.docgen_max_concurrency)
    default = inspector.inspect(DEFAULT_TEMPLATE.read_bytes(),
                                defaults[Limit.PRESENTATION_TEMPLATE_UNPACKED_MAX_BYTES]).data
    processing = TemplateProcessing(objects, inspector, PillowLogoCleaner(), limits, gate)
    rendering = RenderService(records, objects, PptxDeckDrawer(load_fonts()), limits, gate, default)
    return DocgenServices(processing, rendering, verifier or token_verifier(settings))


def pg_limits(sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int]) -> TenantLimits:
    return PgTenantLimits(sessions, defaults).effective
