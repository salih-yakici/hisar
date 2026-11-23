"""sandbox router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from apps.portal_api.api.schemas import OutModel
from modules.sandbox.contract import DomainKind


class SandboxDomainIn(BaseModel):
    """Sandbox ağ izin listesi (ADR-053): alan adı (`api.firma.com.tr`) ya da alt alan jokeri (`*.firma.com.tr`).
    `kind` (IE): `allow` izin listesi, `block` açık kipteki engel listesi."""
    domain: str = Field(min_length=3, max_length=260)
    note: str | None = Field(default=None, max_length=200)
    kind: DomainKind = DomainKind.ALLOW


class SandboxDomainsBulkIn(BaseModel):
    """Toplu ekleme (IE): satır satır yapıştırılan ya da dosyadan okunan alan adları; biçim tek tek denetlenir."""
    domains: list[str] = Field(min_length=1, max_length=500)
    note: str | None = Field(default=None, max_length=200)
    kind: DomainKind = DomainKind.ALLOW


class SandboxDomainOut(OutModel):
    id: UUID
    domain: str
    note: str | None
    created_by: str | None
    created_at: datetime
    kind: DomainKind


class SkippedDomainOut(OutModel):
    domain: str
    reason: Literal["invalid", "exists", "duplicate"]


class SandboxDomainsBulkOut(OutModel):
    added: list[SandboxDomainOut]
    skipped: list[SkippedDomainOut]


class SandboxInternetIO(OutModel):
    """Kurumun internet kipi (IE, ADR-081): `allowlist` yalnızca izin listesi, `open` engel listesi dışında bütün genel
    internet (yalnızca HTTPS, iç adresler her kipte kapalı)."""
    mode: Literal["allowlist", "open"]
