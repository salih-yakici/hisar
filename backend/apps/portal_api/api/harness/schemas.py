"""harness router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class WebhookIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    events: list[Literal["run.requires_action", "run.completed", "run.failed"]] = Field(min_length=1, max_length=3)


class WebhookOut(BaseModel):
    id: UUID
    url: str
    events: list[str]
    status: str                     # active | suspended (art arda başarısız teslimden sonra)
    failures: int
    last_status: str | None
    last_error: str | None
    last_at: datetime | None
    created_at: datetime


class WebhookCreatedOut(WebhookOut):
    secret: str                     # imza sırrı: yalnızca bir kez döner


class WebhookSecretOut(BaseModel):
    secret: str


class WebhookDeliveryOut(BaseModel):
    id: UUID
    event: str
    status: str                     # pending | delivered | failed
    attempts: int
    last_error: str | None
    created_at: datetime
    delivered_at: datetime | None
