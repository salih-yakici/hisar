"""Kurum SSO'su (göç 0025, ADR-034): RLS + açık tenant_id (ANAYASA §7.1). İstemci sırrı yalnız onay beklerken."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from modules.platform.domain.sso import Protocol, Provider, SsoConfig, SsoDraft, SsoStatus, new_domain_token

_COLUMNS = """protocol, provider, metadata_url, client_id, client_secret IS NOT NULL AS has_secret, domain,
              domain_token, domain_verified_at, email_claim, group_claim, status, live, enabled,
              submitted_by, submitted_at, reviewed_by, reviewed_at, review_note, updated_at"""


def _config(row: Row[Any]) -> SsoConfig:
    return SsoConfig(Protocol(row.protocol), Provider(row.provider), row.metadata_url, row.client_id,
                     bool(row.has_secret), row.domain, row.domain_token, row.domain_verified_at, row.email_claim,
                     row.group_claim, SsoStatus(row.status), row.live, row.enabled,
                     row.submitted_by, row.submitted_at, row.reviewed_by, row.reviewed_at, row.review_note,
                     row.updated_at)


class PgSsoRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self, *, lock: bool = False) -> SsoConfig | None:
        sql = f"SELECT {_COLUMNS} FROM tenant_sso WHERE tenant_id = :t" + (" FOR UPDATE" if lock else "")
        row = (await self._s.execute(text(sql), {"t": self._t})).first()
        return _config(row) if row else None

    async def save_draft(self, draft: SsoDraft) -> SsoConfig:
        """Taslağı yazar; durum taslağa döner. Alan adı değişirse doğrulama sıfırlanır, yeni kanıt değeri üretilir.
        Sır None ise var olan korunur (protokol SAML'a dönerse silinir)."""
        try:
            async with self._s.begin_nested():
                await self._s.execute(text("""
                    INSERT INTO tenant_sso (tenant_id, protocol, provider, metadata_url, client_id, client_secret,
                                            domain, domain_token, email_claim, group_claim)
                    VALUES (:t, :p, :pr, :u, :cid, :sec, :d, :tok, :ec, :gc)
                    ON CONFLICT (tenant_id) DO UPDATE SET
                      protocol = EXCLUDED.protocol, provider = EXCLUDED.provider,
                      metadata_url = EXCLUDED.metadata_url, client_id = EXCLUDED.client_id,
                      client_secret = CASE WHEN EXCLUDED.protocol = 'saml' THEN NULL
                                           ELSE coalesce(EXCLUDED.client_secret, tenant_sso.client_secret) END,
                      domain_token = CASE WHEN EXCLUDED.domain = tenant_sso.domain THEN tenant_sso.domain_token
                                          ELSE EXCLUDED.domain_token END,
                      domain_verified_at = CASE WHEN EXCLUDED.domain = tenant_sso.domain
                                                THEN tenant_sso.domain_verified_at END,
                      domain = EXCLUDED.domain, email_claim = EXCLUDED.email_claim,
                      group_claim = EXCLUDED.group_claim, status = 'draft', review_note = NULL, updated_at = now()"""),
                    {"t": self._t, "p": draft.protocol.value, "pr": draft.provider.value, "u": draft.metadata_url,
                     "cid": draft.client_id, "sec": draft.client_secret, "d": draft.domain, "tok": new_domain_token(),
                     "ec": draft.email_claim, "gc": draft.group_claim})
        except IntegrityError as exc:
            if "tenant_sso_domain" in str(exc.orig):
                raise AppError("sso_domain_taken", 409, "Bu alan adı başka bir kurumda kayıtlı") from None
            raise
        cfg = await self.get()
        assert cfg is not None
        return cfg

    async def mark_verified(self) -> None:
        await self._set("domain_verified_at = now()")

    async def submit(self, actor: str) -> None:
        await self._set("status = 'submitted', submitted_by = :by, submitted_at = now(), review_note = NULL", by=actor)

    async def review(self, *, approved: bool, actor: str, note: str | None) -> None:
        """Onay: canlı, sır silinir. Ret: sır silinir, var olan canlı bağlantı (önceki onay) sürer."""
        await self._set("""status = :st, reviewed_by = :by, reviewed_at = now(), review_note = :note,
                           client_secret = NULL, live = (live OR :ok)""",
                        st="approved" if approved else "rejected", by=actor, note=note, ok=approved)

    async def unlink(self, actor: str, note: str) -> None:
        """Operatör Keycloak'tan kaldırdı: canlı değil, istek taslağa döner (kurum yeniden gönderebilir)."""
        await self._set("""live = false, status = 'draft', client_secret = NULL, reviewed_by = :by,
                           reviewed_at = now(), review_note = :note""", by=actor, note=note)

    async def secret(self) -> str | None:
        return (await self._s.execute(text("SELECT client_secret FROM tenant_sso WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one_or_none()

    async def legacy_group_map(self) -> dict[str, str]:
        """Geçiş (ANAYASA §15.30): `group_map` sütunu yalnızca taşıma için okunur; taşıma sunucuda koşunca göçle
        düşer. Grup eşlemesi Keycloak'ta (YT2 K7)."""
        row = (await self._s.execute(text("SELECT group_map FROM tenant_sso WHERE tenant_id = :t"),
                                     {"t": self._t})).scalar_one_or_none()
        return dict(row or {})

    async def clear_legacy_group_map(self) -> None:
        await self._s.execute(text("UPDATE tenant_sso SET group_map = '{}'::jsonb WHERE tenant_id = :t"),
                              {"t": self._t})

    async def set_enabled(self, *, enabled: bool) -> None:
        await self._set("enabled = :e", e=enabled)

    async def delete(self) -> None:
        await self._s.execute(text("DELETE FROM tenant_sso WHERE tenant_id = :t"), {"t": self._t})

    async def _set(self, assignments: str, **params: object) -> None:
        await self._s.execute(text(f"UPDATE tenant_sso SET {assignments}, updated_at = now() WHERE tenant_id = :t"),
                              {"t": self._t, **params})
