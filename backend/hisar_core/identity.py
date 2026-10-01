"""Ortak kimlik: her giriş kapısının (oturum, API anahtarı, servis) ürettiği değer.

Alt katmanlar kimliğin nereden geldiğini bilmez, yalnızca Principal görür
(docs/14 kalıp kataloğu). Kimlik bilgisi (anahtar, token) buraya girmez.
"""
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.errors import AppError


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

    def require_role(self, *allowed: Role) -> None:
        """Kendi kiracısında yetki yetersiz → 403 (başka kiracı zaten 404, docs/03)."""
        if self.role not in allowed:
            raise AppError("forbidden", 403, "Bu işlem için yetkin yok")
