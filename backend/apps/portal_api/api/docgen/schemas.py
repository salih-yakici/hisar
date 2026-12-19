"""Sunum şablonu şemaları (SM adım 7, docs/03 › Sunum şablonları). Nesne anahtarı, özet ve ham envanter dışarı
çıkmaz; yalnızca yönetim ekranının gösterdiği alanlar (yerleşim özeti envanterden türetilir)."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.portal_api.api.schemas import OutModel
from modules.docgen.contract import Layout
from modules.docgen.domain.layout import CATALOG_LAYOUTS, missing_layouts
from modules.docgen.domain.templates import NAME_MAX


class TemplateLayoutsOut(BaseModel):
    """Çekirdek yerleşimlerden kaçını şablon karşılıyor. Eksik rolü olan şablon yüklemede reddedildiği için
    doğrulanmış şablonda `covered == total`, `missing` boş."""
    covered: int
    total: int
    missing: list[Layout] = Field(description="Şablonun karşılamadığı çekirdek yerleşimler (katalog sırasıyla)")


class PresentationTemplateOut(OutModel):
    id: UUID
    name: str
    is_default: bool
    has_logo: bool
    size: int
    layouts: TemplateLayoutsOut
    created_by: str | None = Field(description="Yükleyenin e-postası; kişi kurumdan çıkmışsa ya da operatörse boş")
    created_at: datetime
    updated_at: datetime


class _TemplateRow(Protocol):
    """Şablon kaydının (`TemplatesService` dönüşü) özetin ve yükleyenin okunduğu alanları."""
    @property
    def inventory(self) -> Mapping[str, object]: ...
    @property
    def created_by(self) -> UUID | None: ...


def template_out(record: _TemplateRow, emails: dict[UUID, str]) -> PresentationTemplateOut:
    missing = missing_layouts(record.inventory)
    layouts = TemplateLayoutsOut(covered=len(CATALOG_LAYOUTS) - len(missing), total=len(CATALOG_LAYOUTS),
                                 missing=list(missing))
    uploader = emails.get(record.created_by) if record.created_by else None
    return PresentationTemplateOut.of(record, layouts=layouts, created_by=uploader)


class PresentationTemplatePatch(BaseModel):
    """En az bir alan. `is_default: false` yalnızca bu şablon varsayılansa kurumu Hisar şablonuna döndürür."""
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=NAME_MAX)
    is_default: bool | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> PresentationTemplatePatch:
        if self.name is None and self.is_default is None:
            raise ValueError("en az bir alan gerekli (name, is_default)")
        return self


class PresentationsSettingIn(BaseModel):
    """Kurumun sunum anahtarı (GY 9e). Kurum ve kişi yalnızca oturumdan (§7.17); başka alan kabul edilmez."""
    model_config = ConfigDict(extra="forbid")
    allowed: bool
    reason: str | None = Field(default=None, max_length=300,
                               description="Denetim kaydındaki gerekçe; boşsa \"kurum ayarı\"")


class PresentationsSettingOut(BaseModel):
    """Kurumun yeni değeri; okuma `GET /tenants/me` `limits.presentations_allowed`."""
    allowed: bool
