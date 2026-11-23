"""platform sözleşme sahtesi: `FakeSso` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace

from hisar_core.errors import AppError
from tests.contracts.core.fakes import now


class FakeSso:
    """SsoRepository (ADR-034): kurum başına tek satır; alan adı kurumlar arası tekil."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _put(self, **changes) -> None:
        cfg, secret = self._w.sso[self._t]
        secret = changes.pop("secret", secret)
        self._w.sso[self._t] = (replace(cfg, updated_at=now(), **changes), secret)

    async def get(self, *, lock=False):
        row = self._w.sso.get(self._t)
        return row[0] if row else None

    async def save_draft(self, d):
        from modules.platform.domain.sso import Protocol, SsoConfig, SsoStatus, new_domain_token
        if any(c.domain == d.domain for t, (c, _) in self._w.sso.items() if t != self._t):
            raise AppError("sso_domain_taken", 409, "x")
        current = self._w.sso.get(self._t)
        cfg, secret = current if current else (None, None)
        same = cfg is not None and cfg.domain == d.domain
        secret = None if d.protocol is Protocol.SAML else (d.client_secret or secret)
        new = SsoConfig(d.protocol, d.provider, d.metadata_url, d.client_id, secret is not None, d.domain,
                        cfg.domain_token if same else new_domain_token(), cfg.domain_verified_at if same else None,
                        d.email_claim, d.group_claim, SsoStatus.DRAFT,
                        cfg.live if cfg else False, cfg.enabled if cfg else True, updated_at=now())
        self._w.sso[self._t] = (new, secret)
        return new

    async def mark_verified(self):
        self._put(domain_verified_at=now())

    async def submit(self, actor):
        from modules.platform.domain.sso import SsoStatus
        self._put(status=SsoStatus.SUBMITTED, submitted_by=actor, submitted_at=now(), review_note=None)

    async def review(self, approved, actor, note):
        from modules.platform.domain.sso import SsoStatus
        cfg, _ = self._w.sso[self._t]
        self._put(status=SsoStatus.APPROVED if approved else SsoStatus.REJECTED, reviewed_by=actor,
                  reviewed_at=now(), review_note=note, has_secret=False, secret=None, live=cfg.live or approved)

    async def unlink(self, actor, note):
        from modules.platform.domain.sso import SsoStatus
        self._put(live=False, status=SsoStatus.DRAFT, has_secret=False, secret=None, reviewed_by=actor,
                  review_note=note)

    async def secret(self):
        row = self._w.sso.get(self._t)
        return row[1] if row else None

    async def legacy_group_map(self):
        return dict(self._w.sso_legacy_group_map.get(self._t, {}))

    async def clear_legacy_group_map(self):
        self._w.sso_legacy_group_map.pop(self._t, None)

    async def set_enabled(self, enabled):
        self._put(enabled=enabled)

    async def delete(self):
        self._w.sso.pop(self._t, None)
