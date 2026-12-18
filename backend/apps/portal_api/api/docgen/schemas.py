"""Sunum şablonu şemaları (SM adım 7, docs/03 › Sunum şablonları). Nesne anahtarı, özet ve envanter dışarı çıkmaz;
yalnızca yönetim ekranının gösterdiği alanlar."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.portal_api.api.schemas import OutModel
from modules.docgen.domain.templates import NAME_MAX


class PresentationTemplateOut(OutModel):
    id: UUID
    name: str
    is_default: bool
    has_logo: bool
    size: int
    created_at: datetime
    updated_at: datetime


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
