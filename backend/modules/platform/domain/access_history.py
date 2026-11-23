"""Erişim geçmişi (EG, TL 2026-11-22): kişinin etkin izinleri ve grupları değişince "kişiye ne oldu" kaydı.

Mevcut olaylar ("kim ne yaptı": `role.granted`, `group.member_added` …) aynen kalır; izdüşüm yazımında eski ve yeni
değerin farkı `user.access_changed` olarak aynı işlemde yazılır (giriş, SSO girişi ve eşitleme dahil — Keycloak'ta
elle yapılan değişiklik de böyle yakalanır). Yalnızca izin ve grup adları; içerik yok.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TypeGuard
from uuid import UUID

ACCESS_CHANGED = "user.access_changed"

# Erişim geçmişi ekranının olayları (başka denetim kaydı dönmez)
HISTORY_ACTIONS: tuple[str, ...] = (
    "role.created", "role.updated", "role.deleted", "role.granted", "role.revoked",
    "group.created", "group.deleted", "group.member_added", "group.member_removed", "group.roles_set",
    "group.sso_set", "user.invited", "user.updated", "user.removed", "user.role_reconciled", "user.sso_joined",
    ACCESS_CHANGED,
)


@dataclass(frozen=True)
class AccessCause:
    """Değişikliğin nedeni: `cause` olay adı ya da `login` / `sso_login` / `reconcile`; `by` işlemi yapanın `sub`'ı
    (sistemse "system"); `actor_id` işlemi yapanın `users.id`'si (yoksa boş); `via` rol ya da grup adı."""

    cause: str
    by: str = "system"
    actor_id: UUID | None = None
    via: str | None = None


def access_delta(before_groups: Iterable[str], before_permissions: Iterable[str], after_groups: Iterable[str],
                 after_permissions: Iterable[str]) -> dict[str, list[str]] | None:
    """Grup ve (açılmış) izin farkı; fark yoksa None. İzinler çağıranda `expand` edilmiş olmalı."""
    bg, ag, bp, ap = set(before_groups), set(after_groups), set(before_permissions), set(after_permissions)
    delta = {"permissions_added": sorted(ap - bp), "permissions_removed": sorted(bp - ap),
             "groups_added": sorted(ag - bg), "groups_removed": sorted(bg - ag)}
    return delta if any(delta.values()) else None


# --- Okuma (Ayarlar › Erişim geçmişi) -----------------------------------------------------------------------------

HISTORY_PAGE_MAX = 100
_TARGET_IN_DETAIL = frozenset({"role.granted", "role.revoked", "group.member_added", "group.member_removed"})


@dataclass(frozen=True)
class AuditRow:
    """`audit_log` satırı (yalnızca geçmiş olayları; adaptör süzer)."""

    id: int
    at: datetime
    action: str
    actor_id: UUID | None
    resource: str | None
    detail: Mapping[str, Any]


@dataclass(frozen=True)
class AccessEvent:
    id: int
    at: datetime
    action: str
    actor_id: UUID | None
    target_id: UUID | None
    via: str | None
    cause: str | None = None
    permissions_added: tuple[str, ...] = ()
    permissions_removed: tuple[str, ...] = ()
    groups_added: tuple[str, ...] = ()
    groups_removed: tuple[str, ...] = ()
    roles_added: tuple[str, ...] = ()
    roles_removed: tuple[str, ...] = ()
    role: str | None = None
    from_role: str | None = None


def _uuid(value: Any) -> UUID | None:
    try:
        return UUID(str(value)) if value else None
    except ValueError:
        return None


def _names(value: Any) -> tuple[str, ...]:
    return tuple(str(v) for v in value) if _is_list(value) else ()


def _is_list(value: object) -> TypeGuard[list[object]]:
    """Denetim kaydı ayrıntısı (JSON) dizisi; `hisar_core.json_values` domain açık listesinde değil (§4)."""
    return isinstance(value, list)


def to_event(row: AuditRow) -> AccessEvent:
    """Olayı ekranın biçimine çevirir: kime (kişi olaylarında kayıt, rol / grup üyeliğinde ayrıntı), hangi rol / grup
    üzerinden, izin / grup / rol farkı. Ayrıntıdaki başka alan dönmez."""
    d, action = row.detail, row.action
    if action == ACCESS_CHANGED:
        return AccessEvent(row.id, row.at, action, row.actor_id, _uuid(row.resource), d.get("via"), d.get("cause"),
                           _names(d.get("permissions_added")), _names(d.get("permissions_removed")),
                           _names(d.get("groups_added")), _names(d.get("groups_removed")))
    target = _uuid(d.get("user")) if action in _TARGET_IN_DETAIL else (
        _uuid(row.resource) if action.startswith("user.") else None)
    via = row.resource if action.startswith(("role.", "group.")) else None
    added = _names(d.get("permissions")) if action == "role.created" else (
        _names(d.get("added")) if action == "role.updated" else ())
    removed = _names(d.get("removed")) if action == "role.updated" else ()
    roles = (_names(d.get("added")), _names(d.get("removed"))) if action == "group.roles_set" else ((), ())
    return AccessEvent(row.id, row.at, action, row.actor_id, target, via, None, added, removed,
                       roles_added=roles[0], roles_removed=roles[1],
                       role=d.get("role") if action in ("user.updated", "user.invited", "user.role_reconciled")
                       else None,
                       from_role=d.get("from_role") if action in ("user.updated", "user.role_reconciled") else None)
