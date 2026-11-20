"""Ortak kimlik: her giriş kapısının (oturum, API anahtarı, servis) ürettiği değer.

Alt katmanlar kimliğin nereden geldiğini bilmez, yalnızca Principal görür
(ANAYASA §5). Kimlik bilgisi (anahtar, token) buraya girmez.
"""
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.permissions import Perm, expand, permissions_for_role


class Actor(StrEnum):
    USER = "user"          # portal oturumu (Keycloak)
    API_KEY = "api_key"    # müşteri uygulaması (LiteLLM sanal anahtarı)
    SERVICE = "service"    # servisler arası


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


@dataclass(frozen=True)
class Principal:
    tenant_id: UUID
    actor: Actor
    subject: str
    role: Role | None = None
    groups: tuple[str, ...] = ()
    # İzinler (YT, ADR-092): portal oturumunda Keycloak belirtecinden (YT1). Verilmemişse (API anahtarı, operatör
    # aracı, kullanıcısız iş) sistem rolünün varsayılan izinleri (`hisar_core.permissions.CATALOG`).
    permissions: frozenset[str] | None = None

    @cached_property
    def perms(self) -> frozenset[str]:
        if self.permissions is not None:
            return expand(self.permissions)
        return permissions_for_role(self.role.value if self.role else None)

    def can(self, permission: Perm) -> bool:
        return permission.value in self.perms

    def require(self, permission: Perm) -> None:
        """Kendi kiracısında izin yetersiz → 403 (başka kiracı zaten 404, docs/03; ANAYASA §7.18)."""
        if not self.can(permission):
            raise AppError("forbidden", 403, "Bu işlem için yetkin yok")
