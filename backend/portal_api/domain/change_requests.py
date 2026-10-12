"""Dört göz (ADR-052): değişiklik istekleri — saf alan modeli.

Kurum bir bayrağı açtığında işlem uygulanmaz, istek olur; başka bir owner/admin onaylayınca istekteki dondurulmuş
hâlle uygulanır. Onayda hedef değiştiyse (parmak izi) istek geçersiz olur. Onaylayan isteyenden farklı olmalı.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from hisar_core.assistants import Definition
from hisar_core.errors import AppError

KINDS = ("assistant_publish", "assistant_promote", "mcp_write_tools", "skill_publish", "tool_rules", "publish_rules")
STATUSES = ("pending", "approved", "rejected", "stale", "withdrawn", "expired")
FLAGS = ("four_eyes_publish", "four_eyes_write", "four_eyes_skills", "four_eyes_rules")
TTL_DAYS = 7
SUMMARY_MAX = 40
VALUE_MAX = 300


@dataclass(frozen=True)
class ChangeRequest:
    id: UUID
    kind: str
    target: str
    target_label: str
    payload: dict
    fingerprint: str
    summary: list[dict]
    note: str | None
    requested_by: str
    requester_email: str | None
    status: str
    decided_by: str | None
    decision_note: str | None
    created_at: datetime
    decided_at: datetime | None
    expires_at: datetime


@dataclass(frozen=True)
class Proposal:
    """Servisin hazırladığı istek: hedef, dondurulmuş içerik, parmak izi, özet."""
    kind: str
    target: str
    target_label: str
    payload: dict
    fingerprint: str
    summary: list[dict] = field(default_factory=list)
    note: str | None = None


class PendingApproval(Exception):  # noqa: N818 — hata değil: işlem onaya gitti (202)
    """Bayrak açık: işlem uygulanmadı, istek kaydedildi. API 202 + istek döner; diğer yöneticilere e-posta."""

    def __init__(self, request: ChangeRequest, recipients: list[str], tenant_name: str) -> None:
        super().__init__(request.kind)
        self.request, self.recipients, self.tenant_name = request, recipients, tenant_name


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:32]


def _short(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= VALUE_MAX else text[:VALUE_MAX] + "…"


def change(field_name: str, before: object, after: object) -> dict:
    return {"field": field_name, "before": _short(before), "after": _short(after)}


def definition_changes(before: Definition | None, after: Definition, before_collections: tuple = (),
                       after_collections: tuple = ()) -> list[dict]:
    """Asistan tanımı farkı (alan: önce → sonra), içerik kısaltılmış. Önceki yoksa ilk yayın."""
    old = before.to_dict() if before is not None else {}
    new = after.to_dict()
    out = [change(k, old.get(k, "—"), new.get(k)) for k in sorted(new) if old.get(k) != new.get(k)]
    if before_collections != after_collections:
        out.append(change("collections", len(before_collections), len(after_collections)))
    return out[:SUMMARY_MAX]


def widens_write(before: Definition | None, after: Definition) -> bool:
    """Yayın, yazma iznini genişletiyor mu (four_eyes_write): onaylı yazma açılıyor, API yazma kipi büyüyor ya da
    otomatik yazma listesine araç ekleniyor."""
    order = {"off": 0, "approve": 1, "auto": 2}
    if after.mcp_write and not (before and before.mcp_write):
        return True
    if order.get(after.api_write, 0) > order.get(before.api_write if before else "off", 0):
        return True
    return bool(set(after.api_auto_tools) - set(before.api_auto_tools if before else ()))


def clean_decision_note(note: str | None, required: bool) -> str | None:
    value = " ".join((note or "").split())[:500] or None
    if required and not value:
        raise AppError("validation_error", 422, "Ret için gerekçe yaz")
    return value
