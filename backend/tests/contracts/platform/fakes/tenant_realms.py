"""platform sözleşme sahtesi: `FakeTenantRealms` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeTenantRealms:
    """TenantRealms (YT1): realm başına e-posta → kimlik; e-posta gönderimleri sayılır; `fail_after_user` ilk
    e-postada keser."""
    def __init__(self, fail_after_user=False):
        self.realms, self.users, self.emails, self.fail = {}, {}, [], fail_after_user
        self.roles: dict[str, dict] = {}            # slug → ad → TenantRole (hazır roller, RS)
        self.markers: dict[str, dict] = {}          # slug → realm öznitelikleri

    def realm_name(self, slug):
        return f"t-{slug}"

    async def list_roles(self, slug):
        return list(self.roles.setdefault(slug, {}).values())

    async def create_role(self, slug, role):
        self.roles.setdefault(slug, {})[role.name] = role

    async def realm_attribute(self, slug, key):
        return self.markers.get(slug, {}).get(key)

    async def set_realm_attribute(self, slug, key, value):
        self.markers.setdefault(slug, {})[key] = value

    async def ensure(self, slug, tenant_id, display_name):
        self.realms[slug] = tenant_id
        return []

    async def ensure_user(self, slug, email, roles):
        key = (slug, email)
        self.users.setdefault(key, (f"t-{slug}-{len(self.users)}", roles))
        return self.users[key][0], True             # parola henüz belirlenmedi

    async def send_setup_email(self, slug, subject):
        if self.fail:
            self.fail = False
            raise AppError("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")
        self.emails.append((slug, subject))
