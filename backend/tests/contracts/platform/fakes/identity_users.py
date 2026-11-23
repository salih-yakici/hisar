"""platform sözleşme sahtesi: `FakeIdentityUsers` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.platform.domain.roles import AccessSources, TenantGroup, TenantRole


class FakeIdentityUsers:
    """RealmAdmin (YT1, YT2): kurum realm'i başına hesaplar; rol, çıkış, silme ve kurulum e-postası kaydedilir; kurum
    rolleri, gruplar, üyelik ve gruba rol Keycloak gibi (etkin izinler doğrudan + grup + sistem rolü)."""

    def __init__(self) -> None:
        self.accounts: dict[tuple[str, str], str] = {}      # (kısa ad, e-posta) → sub
        self.with_password: set[str] = set()
        self.roles: dict[str, str] = {}                      # sub → sistem rolü
        self.extra_permissions: dict[str, frozenset[str]] = {}   # sub → kurum rolünden gelen izinler (YT2)
        self.logouts: list[str] = []
        self.removed: list[str] = []
        self.emails_sent: list[str] = []
        self.custom_roles: dict[tuple[str, str], TenantRole] = {}    # (kısa ad, rol adı) → rol
        self.grants: dict[tuple[str, str], set[str]] = {}            # (kısa ad, sub) → kurum rolleri
        self.group_roles: dict[tuple[str, str], set[str]] = {}       # (kısa ad, grup) → gruba verilen roller
        self.members: dict[tuple[str, str], set[str]] = {}           # (kısa ad, grup) → üyeler
        self.sso_links: dict[str, object] = {}                       # kısa ad → SsoLink (Keycloak'taki sağlayıcı)
        self.sso_values: dict[tuple[str, str], tuple[str, ...]] = {}  # (kısa ad, grup) → SSO değerleri (YT2 K7)

    def existing(self, slug: str, email: str) -> str:
        """Kurum realm'inde parolasını belirlemiş hesap."""
        sub = self.accounts.setdefault((slug, email), f"kc-{slug}-{email.split('@')[0]}")
        self.with_password.add(sub)
        return sub

    async def ensure_user(self, slug: str, email: str, roles=(), verified: bool = True) -> tuple[str, bool]:
        sub = self.accounts.setdefault((slug, email), f"kc-{slug}-{email.split('@')[0]}")
        return sub, sub not in self.with_password

    async def set_role(self, slug: str, subject: str, role: str) -> bool:
        changed = self.roles.get(subject) != role
        self.roles[subject] = role
        if changed:
            self.logouts.append(subject)
        return changed

    def _role_perms(self, slug: str, name: str) -> frozenset[str]:
        from hisar_core.permissions import CATALOG
        if name.startswith("rol:k-"):
            return self.custom_roles[(slug, name)].permissions if (slug, name) in self.custom_roles else frozenset()
        system = name.removeprefix("rol:")
        return frozenset(p.value for p, info in CATALOG.items() if system in info.roles)

    async def effective_permissions(self, slug: str, subject: str) -> frozenset[str]:
        from hisar_core.permissions import permissions_for_role
        out = self.extra_permissions.get(subject, frozenset()) | permissions_for_role(self.roles.get(subject))
        for role in self.grants.get((slug, subject), set()):
            out |= self._role_perms(slug, role)
        for group in await self.user_groups(slug, subject):
            out |= await self.group_permissions(slug, group)
        return out

    async def send_setup_email(self, slug: str, subject: str) -> None:
        self.emails_sent.append(subject)

    async def remove(self, slug: str, subject: str) -> None:
        self.removed.append(subject)

    # --- YT2: kurum rolleri ---
    async def list_roles(self, slug):
        system = [TenantRole(f"rol:{r}", "", "Sistem rolü", self._role_perms(slug, f"rol:{r}"))
                  for r in ("owner", "admin", "member")]
        return system + sorted((r for (s, _), r in self.custom_roles.items() if s == slug), key=lambda r: r.name)

    async def role(self, slug, name):
        if name.startswith("rol:k-"):
            return self.custom_roles.get((slug, name))
        return next((r for r in await self.list_roles(slug) if r.name == name), None)

    async def create_role(self, slug, role):
        if (slug, role.name) in self.custom_roles:
            raise AppError("role_exists", 409, "x")
        self.custom_roles[(slug, role.name)] = role

    async def update_role(self, slug, role):
        self.custom_roles[(slug, role.name)] = role

    async def delete_role(self, slug, name):
        self.custom_roles.pop((slug, name), None)
        for (s, _), held in [*self.grants.items(), *self.group_roles.items()]:
            if s == slug:
                held.discard(name)

    async def role_holders(self, slug, name):
        users = sorted(sub for (s, sub), held in self.grants.items() if s == slug and name in held)
        groups = sorted(g for (s, g), held in self.group_roles.items() if s == slug and name in held)
        return users, groups

    async def grant_role(self, slug, subject, name):
        self.grants.setdefault((slug, subject), set()).add(name)

    async def revoke_role(self, slug, subject, name):
        self.grants.get((slug, subject), set()).discard(name)

    async def access_sources(self, slug, subject):
        direct = sorted(self.grants.get((slug, subject), set()) | (
            {f"rol:{self.roles[subject]}"} if subject in self.roles else set()))
        groups = tuple(TenantGroup(g, tuple(sorted(self.group_roles[(slug, g)])))
                       for g in await self.user_groups(slug, subject))
        named = {*direct, *(r for g in groups for r in g.roles)}
        effective = frozenset(named) | await self.effective_permissions(slug, subject)
        return AccessSources(tuple(direct), groups, effective, {n: self._role_perms(slug, n) for n in named})

    # --- YT2: gruplar ---
    async def list_groups(self, slug):
        """Ağacın bütün grupları (yol); alt grup Keycloak'taki gibi üst grubun rollerini ayrıca taşımaz."""
        return [TenantGroup(g, tuple(sorted(r))) for (s, g), r in sorted(self.group_roles.items()) if s == slug]

    async def group(self, slug, name):
        return TenantGroup(name, tuple(sorted(self.group_roles[(slug, name)]))) if (slug, name) in self.group_roles else None

    def _require_group(self, slug, name):
        if (slug, name) not in self.group_roles:
            raise AppError("group_not_found", 404, "x")

    async def create_group(self, slug, name):
        if (slug, name) in self.group_roles:
            raise AppError("group_exists", 409, "x")
        parent = name.rpartition("/")[0]
        if parent and (slug, parent) not in self.group_roles:
            raise AppError("group_not_found", 404, "x")
        self.group_roles[(slug, name)] = set()

    async def delete_group(self, slug, name):
        """Alt gruplarıyla birlikte (Keycloak)."""
        for s, g in [k for k in self.group_roles if k[0] == slug and (k[1] == name or k[1].startswith(f"{name}/"))]:
            self.group_roles.pop((s, g), None)
            self.members.pop((s, g), None)

    async def group_members(self, slug, name):
        self._require_group(slug, name)
        return sorted(self.members.get((slug, name), set()))

    async def add_member(self, slug, name, subject):
        self._require_group(slug, name)
        self.members.setdefault((slug, name), set()).add(subject)

    async def remove_member(self, slug, name, subject):
        self._require_group(slug, name)
        self.members.get((slug, name), set()).discard(subject)

    async def user_groups(self, slug, subject):
        return tuple(sorted(g for (s, g), m in self.members.items() if s == slug and subject in m))

    async def set_group_roles(self, slug, name, roles):
        self._require_group(slug, name)
        self.group_roles[(slug, name)] = set(roles)

    async def group_permissions(self, slug, name):
        """Üst grupların rolleri de (Keycloak'ın grup bileşik eşlemesi gibi)."""
        self._require_group(slug, name)
        out: frozenset[str] = frozenset()
        parts = name.split("/")
        for path in ("/".join(parts[:i]) for i in range(1, len(parts) + 1)):
            for role in self.group_roles.get((slug, path), ()):
                out |= self._role_perms(slug, role)
        return out

    # --- YT2 K7: SSO grup eşlemesi ---
    async def sso_link(self, slug):
        return self.sso_links.get(slug)

    async def group_sso_rules(self, slug, name):
        return self.sso_values.get((slug, name), ())

    async def set_group_sso_rules(self, slug, name, link, rules):
        """YT3 K5: kural listesi (kural = koşullar VE); saklanan tam olarak budur."""
        if rules and (slug not in self.sso_links or link is None):
            raise AppError("sso_not_live", 409, "x")
        if rules:
            self.sso_values[(slug, name)] = tuple(rules)
        else:
            self.sso_values.pop((slug, name), None)
