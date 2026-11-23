"""Kurum rolleri ve grupları — saf kurallar (YT2, ADR-092; docs/planlar/YT2.md K2, K4, K6).

Rol Keycloak'ta `hisar-portal` istemcisinin bileşik rolüdür: sistem rolleri `rol:<owner|admin|member>` (şablon, kurum
değiştiremez), kurumun kendi rolleri `rol:k-<anahtar>` (düz izin listesi; rol içinde rol yok). Yetki yükseltme
yasağı (K4) burada tek yerde: kimse kendi etkin izninde olmayanı role koyamaz, taşımadığı izinleri içeren rolü / grubu
kimseye veremez ya da alamaz, kendi rolünü / grubunu değiştiremez.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import ALL, SYSTEM_ROLES, Perm, expand

ROLE_PREFIX = "rol:"
CUSTOM_ROLE_PREFIX = "rol:k-"
SYSTEM_ROLE_NAMES = frozenset(f"{ROLE_PREFIX}{r}" for r in SYSTEM_ROLES)
ROLE_KEY_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$"
DISPLAY_NAME_MAX = 80
DESCRIPTION_MAX = 300
GROUP_NOT_FOUND = ("group_not_found", 404, "Grup bulunamadı")          # realm grupları (adaptör ve servis)


@dataclass(frozen=True)
class TenantRole:
    """Kurum realm'indeki bileşik rol. `permissions` bileşiğin doğrudan içeriği (katalog izinleri)."""

    name: str                       # Keycloak adı: rol:owner | rol:k-<anahtar>
    display_name: str = ""
    description: str = ""
    permissions: frozenset[str] = frozenset()

    @property
    def system(self) -> bool:
        return self.name in SYSTEM_ROLE_NAMES

    @property
    def key(self) -> str:
        return self.name.removeprefix(CUSTOM_ROLE_PREFIX) if is_custom_role(self.name) else \
            self.name.removeprefix(ROLE_PREFIX)


@dataclass(frozen=True)
class TenantGroup:
    """Kurum realm'inin grubu; `name` ağaçtaki yolu (YT3 K4), `roles` gruba verilmiş bileşik roller (yalnızca kurum
    rolleri; üst grubun rolleri Keycloak'ta alt gruba da iner)."""

    name: str
    roles: tuple[str, ...] = ()

    @property
    def parent(self) -> str | None:
        return self.name.rpartition("/")[0] or None


# Alt grup segmentinde ayrılmış adlar: grup yolu uç adresinde (`/settings/groups/{yol}/members/...`) karışmasın
RESERVED_SEGMENTS = frozenset({"members", "roles", "sso"})


def in_tree(name: str, root: str) -> bool:
    """`name` kökü `root` olan ağaçta mı (kendisi ya da alt grubu; önek değil, yol segmenti)."""
    return name == root or name.startswith(f"{root}/")


def group_path(parent: str | None, name: str, depth_max: int) -> str:
    """Yeni grubun yolu: ad tek segment (bugünkü desen), üst grubun altında; derinlik `group_depth_max` (YT3 K11),
    tam yol biçimi ve uzunluğu sözleşmede (`normalize_groups`)."""
    if "/" in name or (parent and name in RESERVED_SEGMENTS):
        raise AppError("validation_error", 422, "Grup adı tek parça olmalı; alt grup için üst grubu seç")
    path = f"{parent.strip('/')}/{name}" if parent else name
    require_group_depth(path, depth_max)
    return path


def require_group_depth(path: str, depth_max: int) -> None:
    if path.count("/") + 1 > depth_max:
        raise AppError("group_too_deep", 422, f"Grup ağacı en fazla {depth_max} düzey")


@dataclass(frozen=True)
class AccessSources:
    """Kişinin yetkisinin Keycloak'taki kaynakları ("neden yetkili", YT2 §4)."""

    direct: tuple[str, ...]                      # kişiye doğrudan verilen istemci rolleri (sistem, kurum, izin)
    groups: tuple[TenantGroup, ...]              # kişinin grupları ve grupların rolleri
    effective: frozenset[str]                    # Keycloak'ın çözdüğü etkin istemci rolleri (varsayılan rol dahil)
    role_permissions: Mapping[str, frozenset[str]]   # karşılaşılan her bileşik rolün izinleri


def is_custom_role(name: str) -> bool:
    return name.startswith(CUSTOM_ROLE_PREFIX)


def is_role(name: str) -> bool:
    """Bileşik rol mü (sistem ya da kurum); değilse katalog izni ya da yabancı istemci rolü."""
    return name in SYSTEM_ROLE_NAMES or is_custom_role(name)


def role_name(key: str) -> str:
    """API'deki rol anahtarı → Keycloak adı: sistem rolü (`owner` …) ya da kurum rolü (`rol:k-<anahtar>`). Sistem
    anahtarları kurum rolüne verilemez (karışmasın)."""
    return f"{ROLE_PREFIX}{key}" if key in SYSTEM_ROLES else custom_role_name(key)


def custom_role_name(key: str) -> str:
    if not re.fullmatch(ROLE_KEY_PATTERN, key):
        raise AppError("validation_error", 422, f"Rol anahtarı biçimi {ROLE_KEY_PATTERN}")
    return f"{CUSTOM_ROLE_PREFIX}{key}"


def check_role_text(display_name: str, description: str) -> tuple[str, str]:
    display_name, description = display_name.strip(), description.strip()
    if not display_name or len(display_name) > DISPLAY_NAME_MAX or len(description) > DESCRIPTION_MAX:
        raise AppError("validation_error", 422,
                       f"Rol adı 1–{DISPLAY_NAME_MAX}, açıklama en çok {DESCRIPTION_MAX} karakter")
    return display_name, description


def check_permissions(permissions: Iterable[str], max_permissions: int) -> frozenset[str]:
    """Yalnızca katalog izinleri (rol içinde rol yok, K2); sayı kurumun sınırında (K6)."""
    chosen = frozenset(permissions)
    if unknown := sorted(chosen - ALL):
        raise AppError("validation_error", 422, "Katalogda olmayan izin",
                       details=[{"field": "permissions", "issue": p} for p in unknown[:10]])
    if len(chosen) > max_permissions:
        raise AppError("role_permission_limit", 409, f"Bir rolde en çok {max_permissions} izin olabilir")
    return chosen


def require_mutable(role: TenantRole) -> None:
    """Sistem rolleri şablondur (kc-sync-realms katalogla eşitler): değiştirilemez, silinemez, gruba / kişiye bu yoldan
    verilemez (sistem rolü kullanıcı ekranında, kişi başına tek)."""
    if not is_custom_role(role.name):
        raise AppError("system_role_locked", 409, "Sistem rolleri değiştirilemez")


def require_holds(actor: Principal, permissions: Iterable[str]) -> None:
    """K4: verilen / konan izinlerin (kapsadıklarıyla) hepsi kişinin etkin izinlerinde olmalı."""
    if missing := sorted(expand(permissions) - actor.perms):
        raise AppError("permission_not_held", 403, "Sahip olmadığın bir izni veremezsin",
                       details=[{"field": "permissions", "issue": p} for p in missing[:10]])


def require_not_self(actor: Principal, subject: str) -> None:
    """K4: kişi kendi rolünü ve grubunu değiştiremez (kendini yükseltemez, son yetkisini de kazayla bırakamaz)."""
    if actor.subject == subject:
        raise AppError("self_access_change", 403, "Kendi rolünü ya da grubunu değiştiremezsin")


def require_not_member(actor: Principal, members: Iterable[str]) -> None:
    """K4: üyesi olduğu grubun rollerini değiştirmek ya da grubu silmek kendi erişimini değiştirir."""
    if actor.subject in set(members):
        require_not_self(actor, actor.subject)


def require_can_view(actor: Principal) -> None:
    actor.require(Perm.ROLES_VIEW)


def require_can_define(actor: Principal, added: Iterable[str]) -> None:
    """Rol tanımı (K3: varsayılanı yalnızca sahip); eklenen izinler kişinin kendi izinlerinde (K4)."""
    actor.require(Perm.ROLES_MANAGE)
    require_holds(actor, added)


def require_can_grant_to_user(actor: Principal, subject: str, permissions: Iterable[str]) -> None:
    """Kişiye kurum rolü vermek / almak: kullanıcı yönetimi + rolün izinleri kişide + kendisi değil."""
    actor.require(Perm.USERS_MANAGE)
    require_not_self(actor, subject)
    require_holds(actor, permissions)


def require_can_change_group(actor: Principal, permissions: Iterable[str], subject: str | None = None) -> None:
    """Gruba üye / rol vermek, almak ya da grubu silmek: grup yönetimi + grubun (yeni ve eski) izinleri kişide;
    üyelik değişiyorsa kendisi değil."""
    actor.require(Perm.GROUPS_MANAGE)
    if subject is not None:
        require_not_self(actor, subject)
    require_holds(actor, permissions)


def require_role_capacity(count: int, limit: int) -> None:
    """K6: kurumun özel rol sınırı (limits.toml, panelden)."""
    if count >= limit:
        raise AppError("role_limit_reached", 409, f"Kurum rolü sınırı ({limit}) dolu")


def require_group_capacity(count: int, limit: int) -> None:
    """K6: kurumun grup sınırı (limits.toml, panelden)."""
    if count >= limit:
        raise AppError("group_limit_reached", 409, f"Grup sınırı ({limit}) dolu")
