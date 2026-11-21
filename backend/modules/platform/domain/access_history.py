"""Erişim geçmişi (EG, TL 2026-11-22): kişinin etkin izinleri ve grupları değişince "kişiye ne oldu" kaydı.

Mevcut olaylar ("kim ne yaptı": `role.granted`, `group.member_added` …) aynen kalır; izdüşüm yazımında eski ve yeni
değerin farkı `user.access_changed` olarak aynı işlemde yazılır (giriş, SSO girişi ve eşitleme dahil — Keycloak'ta
elle yapılan değişiklik de böyle yakalanır). Yalnızca izin ve grup adları; içerik yok.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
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
