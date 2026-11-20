""""Neden yetkili" (YT2 §4) — saf: Keycloak'taki kaynaklardan (doğrudan rol, grup, varsayılan rol) izin başına kaynak
listesi. Yönetme okumayı kapsar (`IMPLIES`): kapsanan izin, kapsayanın kaynaklarıyla `implied_by` işaretli gelir."""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.permissions import ALL, IMPLIES, Perm
from modules.platform.domain.roles import AccessSources, is_role


@dataclass(frozen=True)
class Grant:
    """Bir rolün (ya da doğrudan verilmiş izin rolünün) kişiye geliş yolu."""

    role: str
    group: str | None = None        # grup üzerinden geldiyse grubun adı
    default: bool = False           # realm'in varsayılan rolünden (davetsiz / SSO ile gelen herkes)


@dataclass(frozen=True)
class PermissionSource:
    grant: Grant
    implied_by: str | None = None   # kapsayan izin (ör. `x.manage` → `x.view`)


@dataclass(frozen=True)
class UserAccess:
    roles: tuple[Grant, ...]                                         # bileşik roller ve geliş yolları
    groups: tuple[str, ...]
    permissions: tuple[tuple[str, tuple[PermissionSource, ...]], ...]   # izin → kaynakları (ada göre sıralı)


def explain(src: AccessSources) -> UserAccess:
    grants = [Grant(r) for r in src.direct] + [Grant(r, g.name) for g in src.groups for r in g.roles]
    reached = {g.role for g in grants}
    grants += [Grant(r, default=True) for r in sorted(src.effective) if is_role(r) and r not in reached]
    sources: dict[str, list[PermissionSource]] = {}
    for grant in grants:
        for perm in src.role_permissions.get(grant.role, frozenset({grant.role}) & ALL):
            sources.setdefault(perm, []).append(PermissionSource(grant))
    for perm in sorted((src.effective & ALL) - sources.keys()):     # varsayılan rolde doğrudan izin
        sources[perm] = [PermissionSource(Grant(perm, default=True))]
    _add_implied(sources)
    return UserAccess(tuple(g for g in grants if is_role(g.role)), tuple(sorted(g.name for g in src.groups)),
                      tuple((p, tuple(sources[p])) for p in sorted(sources)))


def _add_implied(sources: dict[str, list[PermissionSource]]) -> None:
    todo = [p for p in sources if p in ALL]
    while todo:
        perm = todo.pop()
        for implied in IMPLIES.get(Perm(perm), ()):
            inherited = [PermissionSource(s.grant, s.implied_by or perm) for s in sources[perm]]
            have = sources.setdefault(implied.value, [])
            new = [s for s in inherited if s not in have]
            if new:
                have.extend(new)
                todo.append(implied.value)
