from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from modules.connections.contract import (
    ConnectionKind,
    ConnectionStatus,
    Health,
    HealthStatus,
    IdentityMode,
    McpConnection,
    McpTool,
    ProvisionStatus,
)
from modules.connections.domain.oauth import OAuthClient

_COLS = ("id, slug, name, catalog_slug, url, hosting, status, review_note, server_id, server_name, enabled_tools, "
         "created_at, reviewed_at, write_tools, context, kind, identity_mode, user_server_id, user_server_name, "
         "catalog_subject, allowed_groups, provision_status, health, health_reason, health_latency_ms, "
         "health_checked_at")


def _row(r: Row[Any]) -> McpConnection:
    return McpConnection(r.id, r.slug, r.name, r.catalog_slug, r.url, r.hosting, ConnectionStatus(r.status),
                         r.review_note,
                         r.server_id, r.server_name, tuple(r.enabled_tools), r.created_at, r.reviewed_at,
                         tuple(r.write_tools), r.context, ConnectionKind(r.kind), IdentityMode(r.identity_mode),
                         r.user_server_id, r.user_server_name, r.catalog_subject, tuple(r.allowed_groups),
                         ProvisionStatus(r.provision_status),
                         Health(HealthStatus(r.health), r.health_reason, r.health_latency_ms, r.health_checked_at))


class PgMcpRepository:
    """Kiracının MCP bağlantıları (göç 0014): RLS + açık tenant_id (ANAYASA §7.1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[McpConnection]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM mcp_connections WHERE tenant_id = :t "
                                          "ORDER BY created_at"), {"t": self._t})
        return [_row(r) for r in rows]

    async def approved_slugs(self) -> frozenset[str]:
        rows = await self._s.execute(text("SELECT slug FROM mcp_connections WHERE tenant_id = :t AND status = :s"),
                                     {"t": self._t, "s": ConnectionStatus.APPROVED})
        return frozenset(r.slug for r in rows)

    async def get(self, connection_id: UUID) -> McpConnection | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM mcp_connections WHERE tenant_id = :t AND id = :i"),
                                     {"t": self._t, "i": connection_id})).first()
        return _row(row) if row else None

    async def lock(self, connection_id: UUID) -> McpConnection | None:
        row = (await self._s.execute(text(
            f"SELECT {_COLS} FROM mcp_connections WHERE tenant_id = :t AND id = :i FOR UPDATE"),
            {"t": self._t, "i": connection_id})).first()
        return _row(row) if row else None

    async def create(self, slug: str, name: str, catalog_slug: str | None, url: str, hosting: str,
                     server_name: str, created_by: UUID | None, context: str | None = None,
                     kind: ConnectionKind = ConnectionKind.MCP, identity_mode: IdentityMode = IdentityMode.TENANT,
                     user_server_name: str | None = None,
                     auth: str | None = None) -> UUID:
        """Açılış durumunda satır (DZ3 A3); `user_server_name`: karma kipte kullanıcı kimlikli ikinci sunucunun adı."""
        try:
            async with self._s.begin_nested():
                return (await self._s.execute(text("""
                    INSERT INTO mcp_connections (tenant_id, slug, name, catalog_slug, url, hosting, server_name,
                                                 created_by, context, kind, identity_mode, user_server_name, auth,
                                                 provision_status)
                    VALUES (:t, :slug, :n, :c, :u, :h, :sn, :by, :ctx, :k, :im, :usn, :a, 'provisioning')
                    RETURNING id"""),
                    {"t": self._t, "slug": slug, "n": name, "c": catalog_slug, "u": url, "h": hosting,
                     "sn": server_name, "by": created_by, "ctx": context, "k": kind, "im": identity_mode,
                     "usn": user_server_name, "a": auth})).scalar_one()
        except IntegrityError:
            raise AppError("mcp_connection_exists", 409, "Bu adla bir bağlantı zaten var") from None

    async def set_provision_secret(self, connection_id: UUID, secret_enc: str) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET secret_enc = :s, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "s": secret_enc})

    async def provision_secret(self, connection_id: UUID) -> tuple[str | None, str | None]:
        row = (await self._s.execute(text("""
            SELECT auth, secret_enc FROM mcp_connections WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id})).first()
        return (row.auth, row.secret_enc) if row else (None, None)

    async def set_servers(self, connection_id: UUID, server_id: str, user_server_id: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET server_id = :sid, user_server_id = :usid, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "sid": server_id, "usid": user_server_id})

    async def set_provision_status(self, connection_id: UUID, status: ProvisionStatus) -> None:
        """Açılış bitti (hazır ya da başarısız): şifreli sır satırda kalmaz."""
        await self._s.execute(text("""
            UPDATE mcp_connections SET provision_status = :s, secret_enc = NULL, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""), {"t": self._t, "i": connection_id, "s": status})

    async def set_status(self, connection_id: UUID, status: ConnectionStatus, note: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET status = :s, review_note = :n, reviewed_at = now(), updated_at = now()
             WHERE tenant_id = :t AND id = :i"""), {"t": self._t, "i": connection_id, "s": status, "n": note})

    async def set_tools(self, connection_id: UUID, tools: tuple[str, ...], write_tools: tuple[str, ...] = ()) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET enabled_tools = :tools, write_tools = :w, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "tools": list(tools), "w": list(write_tools)})

    async def set_allowed_groups(self, connection_id: UUID, groups: tuple[str, ...]) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET allowed_groups = :g, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "g": list(groups)})

    async def set_catalog_subject(self, connection_id: UUID, subject: str) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET catalog_subject = :s, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "s": subject})

    async def save_oauth_client(self, connection_id: UUID, client: OAuthClient) -> None:
        await self._s.execute(text("""
            INSERT INTO mcp_oauth_clients (tenant_id, connection_id, issuer, authorization_endpoint, token_endpoint,
                                           registration, client_id, client_secret_enc, scopes)
            VALUES (:t, :c, :iss, :a, :tok, :reg, :cid, :sec, :sc)
            ON CONFLICT (tenant_id, connection_id) DO UPDATE
               SET issuer = EXCLUDED.issuer, authorization_endpoint = EXCLUDED.authorization_endpoint,
                   token_endpoint = EXCLUDED.token_endpoint, registration = EXCLUDED.registration,
                   client_id = EXCLUDED.client_id, client_secret_enc = EXCLUDED.client_secret_enc,
                   scopes = EXCLUDED.scopes, updated_at = now()"""),
            {"t": self._t, "c": connection_id, "iss": client.issuer, "a": client.authorization_endpoint,
             "tok": client.token_endpoint, "reg": client.registration, "cid": client.client_id,
             "sec": client.client_secret_enc, "sc": list(client.scopes)})

    async def oauth_client(self, connection_id: UUID) -> OAuthClient | None:
        r = (await self._s.execute(text("""
            SELECT issuer, authorization_endpoint, token_endpoint, registration, client_id, client_secret_enc, scopes
              FROM mcp_oauth_clients WHERE tenant_id = :t AND connection_id = :c"""),
            {"t": self._t, "c": connection_id})).first()
        return OAuthClient(r.issuer, r.authorization_endpoint, r.token_endpoint, r.registration, r.client_id,
                           r.client_secret_enc, tuple(r.scopes)) if r else None

    # --- kullanıcıların bağlı hesapları (göç 0063): yalnızca kayıt, belirteç LiteLLM'de ---
    async def link_user(self, connection_id: UUID, subject: str) -> None:
        await self._s.execute(text("""
            INSERT INTO mcp_user_links (tenant_id, connection_id, subject) VALUES (:t, :c, :s)
            ON CONFLICT (tenant_id, connection_id, subject) DO UPDATE SET linked_at = now()"""),
            {"t": self._t, "c": connection_id, "s": subject})

    async def unlink_user(self, connection_id: UUID, subject: str) -> None:
        await self._s.execute(text("""
            DELETE FROM mcp_user_links WHERE tenant_id = :t AND connection_id = :c AND subject = :s"""),
            {"t": self._t, "c": connection_id, "s": subject})

    async def linked_users(self, connection_id: UUID) -> list[str]:
        rows = await self._s.execute(text("""
            SELECT subject FROM mcp_user_links WHERE tenant_id = :t AND connection_id = :c ORDER BY linked_at"""),
            {"t": self._t, "c": connection_id})
        return [r.subject for r in rows]

    async def link_counts(self) -> dict[UUID, int]:
        rows = await self._s.execute(text("""
            SELECT connection_id, count(*) AS n FROM mcp_user_links WHERE tenant_id = :t GROUP BY connection_id"""),
            {"t": self._t})
        return {r.connection_id: r.n for r in rows}

    async def links_of(self, subject: str) -> dict[UUID, datetime]:
        rows = await self._s.execute(text("""
            SELECT connection_id, linked_at FROM mcp_user_links WHERE tenant_id = :t AND subject = :s"""),
            {"t": self._t, "s": subject})
        return {r.connection_id: r.linked_at for r in rows}

    async def unlink_everywhere(self, subject: str) -> None:
        await self._s.execute(text("DELETE FROM mcp_user_links WHERE tenant_id = :t AND subject = :s"),
                              {"t": self._t, "s": subject})

    async def set_note(self, connection_id: UUID, note: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET review_note = :n, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "n": note})

    async def set_health(self, connection_id: UUID, health: Health) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET health = :h, health_reason = :r, health_latency_ms = :ms,
                   health_checked_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "h": health.status, "r": health.reason, "ms": health.latency_ms})

    async def forget_auth_failure(self, connection_id: UUID) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET health = 'unknown', health_reason = NULL, health_latency_ms = NULL,
                   health_checked_at = NULL
             WHERE tenant_id = :t AND id = :i AND health = 'auth_failed'"""), {"t": self._t, "i": connection_id})

    async def set_context(self, connection_id: UUID, context: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET context = :ctx, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "ctx": context})

    async def save_catalog(self, connection_id: UUID, tools: list[McpTool]) -> int:
        """Araç kataloğu (ADR-048): sunucudan okunan araçlar. Açıklama / şema değişen aracın gömmesi silinir
        (ingest-worker yeniden gömer); listede olmayan araç kalkar. Yeni eklenen araç sayısını döner."""
        inserted = 0
        for t in tools:
            result = await self._s.execute(text("""
                INSERT INTO mcp_tools (tenant_id, connection_id, name, title, description, input_schema, read_only,
                                       destructive, schema_tokens, schema_hash)
                VALUES (:t, :c, :n, :ti, :d, CAST(:s AS jsonb), :ro, :de, :tok, :h)
                ON CONFLICT (tenant_id, connection_id, name) DO UPDATE
                   SET title = EXCLUDED.title, description = EXCLUDED.description,
                       input_schema = EXCLUDED.input_schema, read_only = EXCLUDED.read_only,
                       destructive = EXCLUDED.destructive, schema_tokens = EXCLUDED.schema_tokens,
                       embedding = CASE WHEN mcp_tools.schema_hash = EXCLUDED.schema_hash THEN mcp_tools.embedding END,
                       schema_hash = EXCLUDED.schema_hash, listed_at = now()
                RETURNING (xmax = 0) AS inserted"""),
                {"t": self._t, "c": connection_id, "n": t.name, "ti": t.title, "d": t.description,
                 "s": json.dumps(t.input_schema or {"type": "object"}, ensure_ascii=False), "ro": t.read_only,
                 "de": t.destructive, "tok": t.schema_tokens, "h": t.schema_hash})
            inserted += int(bool(result.scalar_one()))
        await self._s.execute(text("""
            DELETE FROM mcp_tools WHERE tenant_id = :t AND connection_id = :c AND NOT (name = ANY(:names))"""),
            {"t": self._t, "c": connection_id, "names": [t.name for t in tools]})
        return inserted

    async def reset_embeddings(self, connection_id: UUID) -> None:
        """Bağlantı bilgisi değişti: araç metni değişir, ingest-worker yeniden gömer (ADR-048)."""
        await self._s.execute(text("UPDATE mcp_tools SET embedding = NULL WHERE tenant_id = :t AND connection_id = :c"),
                              {"t": self._t, "c": connection_id})

    async def catalog_age_h(self, connection_id: UUID) -> float | None:
        """Katalog en son ne zaman listelendi (saat); hiç yoksa None."""
        return (await self._s.execute(text("""
            SELECT extract(epoch FROM now() - max(listed_at)) / 3600 FROM mcp_tools
             WHERE tenant_id = :t AND connection_id = :c"""), {"t": self._t, "c": connection_id})).scalar_one()

    async def catalog(self, connection_id: UUID) -> list[McpTool]:
        rows = await self._s.execute(text("""
            SELECT name, title, description, read_only, destructive, schema_tokens, input_schema FROM mcp_tools
             WHERE tenant_id = :t AND connection_id = :c ORDER BY name"""), {"t": self._t, "c": connection_id})
        return [McpTool(r.name, r.title, r.description, r.read_only, r.destructive, r.schema_tokens, r.input_schema)
                for r in rows]

    async def delete(self, connection_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM mcp_connections WHERE tenant_id = :t AND id = :i"),
                              {"t": self._t, "i": connection_id})
