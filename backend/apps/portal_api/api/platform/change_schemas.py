"""Dört göz isteği şemaları (ADR-052): `platform/schemas.py`'den ayrı (400 satır sınırı, §4)."""
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from apps.portal_api.api.schemas import OutModel
from modules.platform.contract import ChangeKind, ChangeStatus


class ChangeItemOut(OutModel):
    field: str
    before: str
    after: str


class ChangeActionOut(OutModel):
    """`agent_action` isteğinin işlemi (KK-B): onaylayan kartta tam hâlini görür (okunur alanlar, kod bloğu)."""
    assistant: str
    connection: str
    connection_name: str
    catalog: str | None = None
    tool: str
    arguments: dict[str, Any]
    # Önceki denemeye cevap gelmedi, işlem yapılmış olabilir (CY2): yalnız uyarı varken gönderilir
    outcome_unknown_before: bool | None = Field(None, exclude_if=lambda warned: not warned)


class ChangeRequestOut(OutModel):
    """Dört göz isteği (ADR-052). Dondurulmuş içerik (payload) dönmez; özet döner — asistan işleminde (KK-B)
    onaylanacak işlemin kendisi `action`'da (onaylayan neyi onayladığını tam görmeli)."""
    id: UUID
    kind: ChangeKind
    target_ref: str = Field(alias="target")     # hedefin kimliği; değer kümesi değil
    target_label: str
    summary: list[ChangeItemOut]
    note: str | None
    requested_by: str
    requester_email: str | None
    status: ChangeStatus
    decided_by: str | None
    decision_note: str | None
    created_at: datetime
    decided_at: datetime | None
    expires_at: datetime
    mine: bool = False
    action: ChangeActionOut | None = None


class ChangeDecisionIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)
