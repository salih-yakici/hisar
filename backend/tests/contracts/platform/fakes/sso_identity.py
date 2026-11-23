"""platform sözleşme sahtesi: `FakeSsoIdentity` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeSsoIdentity:
    """SsoIdentityAdmin: Keycloak'a uygulananlar kaydedilir."""

    def __init__(self) -> None:
        self.idps: dict[str, tuple[str, dict, list, str]] = {}    # idp alias → (org, temsil, eşleyiciler, alan)
        self.imported: list[tuple[str, str]] = []
        self.fail_import = False

    async def import_idp_config(self, slug, protocol, metadata_url):
        if self.fail_import:
            raise AppError("sso_metadata_unreadable", 422, "x")
        self.imported.append((protocol, metadata_url))
        return {"issuer": "https://login.example.com/x"} if protocol == "oidc" else {"entityId": "urn:x"}

    async def ensure_idp(self, slug, representation, mappers):
        self.idps[representation["alias"]] = (slug, representation, mappers)

    async def remove_idp(self, slug, idp_alias):
        self.idps.pop(idp_alias, None)

    async def migrate_group_map(self, slug, link, legacy):
        self.migrated = getattr(self, "migrated", []) + [(slug, link, dict(legacy))]
        return [f"SSO grup eşlemesi taşındı: {len(legacy)} değer"] if legacy else []
