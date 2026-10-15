"""Kullanıcı yönetimi kuralları — saf (docs/03 › Kullanıcılar, ADR-015)."""

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from modules.platform.contract import GROUP_PATTERN, MAX_GROUPS, normalize_groups  # noqa: F401 — platform kuralı


def require_can_assign(actor: Principal, target_role: Role, current_role: Role | None = None) -> None:
    """owner rolünü yalnızca owner verir, değiştirir veya kaldırır."""
    actor.require_role(Role.OWNER, Role.ADMIN)
    if Role.OWNER in (target_role, current_role) and actor.role is not Role.OWNER:
        raise AppError("forbidden", 403, "Sahip rolünü yalnızca kurum sahibi yönetebilir")


def ensure_not_last_owner(owner_count: int, current_role: Role, new_role: Role | None) -> None:
    """Son owner düşürülemez / silinemez (new_role None = silme)."""
    if current_role is Role.OWNER and new_role is not Role.OWNER and owner_count <= 1:
        raise AppError("last_owner", 409, "Kurumun son sahibi kaldırılamaz")
