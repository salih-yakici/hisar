"""connections sözleşme sahtesi: `FakeMcp` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.connections.contract import (
    ConnectionKind,
    ConnectionStatus,
    Health,
    HealthStatus,
    IdentityMode,
    McpConnection,
    ProvisionStatus,
)
from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeMcp:
    """McpRepository: RLS gibi kiracıya süzülü; kısa ad kiracıda benzersiz. Başka kurumun ya da olmayan bağlantıya
    yazım sessizce etkisiz (Postgres'te `WHERE tenant_id AND id`). Bağlantı silinince araç kataloğu, OAuth istemcisi
    ve bağlı hesaplar da gider (FK CASCADE gibi); katalog ada göre sıralı."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return {i: c for i, (t, c) in self._w.mcp.items() if t == self._t}

    def _change(self, connection_id, **fields) -> bool:
        """Kurumun bağlantısını değiştirir; değilse etkisiz (False)."""
        c = self._mine().get(connection_id)
        if c is None:
            return False
        self._w.mcp[connection_id] = (self._t, replace(c, **fields))
        return True

    def _provision(self):
        return self._w.__dict__.setdefault("mcp_provision", {})       # bağlantı → (kimlik türü, şifreli sır)

    def _catalogs(self):
        return self._w.__dict__.setdefault("mcp_catalog", {})

    async def list(self):
        return sorted(self._mine().values(), key=lambda c: c.created_at)

    async def approved_slugs(self):
        return frozenset(c.slug for c in self._mine().values() if c.status == ConnectionStatus.APPROVED)

    async def get(self, connection_id):
        return self._mine().get(connection_id)

    async def lock(self, connection_id):
        return await self.get(connection_id)

    async def create(self, slug, name, catalog_slug, url, hosting, server_name, created_by, context=None,
                     kind=ConnectionKind.MCP, identity_mode=IdentityMode.TENANT, user_server_name=None, auth=None):
        if any(c.slug == slug for c in self._mine().values()):
            raise AppError("mcp_connection_exists", 409, "x")
        c = McpConnection(uuid4(), slug, name, catalog_slug, url, hosting, ConnectionStatus.PENDING, None, None,
                          server_name, (), now(), None, (), context, ConnectionKind(kind), IdentityMode(identity_mode),
                          None, user_server_name, provision_status=ProvisionStatus.PROVISIONING)
        self._w.mcp[c.id] = (self._t, c)
        self._provision()[c.id] = (auth, None)
        return c.id

    # açılış saga'sı (DZ3 A3): kimlik türü ve şifreli sır yalnızca açılış süresince
    async def set_provision_secret(self, connection_id, secret_enc):
        if connection_id in self._mine():
            auth, _ = self._provision().get(connection_id, (None, None))
            self._provision()[connection_id] = (auth, secret_enc)

    async def provision_secret(self, connection_id):
        return self._provision().get(connection_id, (None, None)) if connection_id in self._mine() else (None, None)

    async def set_servers(self, connection_id, server_id, user_server_id):
        self._change(connection_id, server_id=server_id, user_server_id=user_server_id)

    async def set_provision_status(self, connection_id, status):
        if self._change(connection_id, provision_status=ProvisionStatus(status)):
            auth, _ = self._provision().get(connection_id, (None, None))
            self._provision()[connection_id] = (auth, None)

    async def set_catalog_subject(self, connection_id, subject):
        self._change(connection_id, catalog_subject=subject)

    async def save_oauth_client(self, connection_id, client):
        if connection_id in self._mine():
            self._w.__dict__.setdefault("mcp_oauth", {})[connection_id] = client

    async def oauth_client(self, connection_id):
        return self._w.__dict__.get("mcp_oauth", {}).get(connection_id) if connection_id in self._mine() else None

    def _links(self):
        return self._w.__dict__.setdefault("mcp_links", {})        # (kiracı, bağlantı, kimlik) → zaman

    async def link_user(self, connection_id, subject):
        """Yeniden bağlanınca zaman yenilenir (Postgres `ON CONFLICT DO UPDATE SET linked_at`)."""
        self._links().pop((self._t, connection_id, subject), None)
        self._links()[(self._t, connection_id, subject)] = now()

    async def unlink_user(self, connection_id, subject):
        self._links().pop((self._t, connection_id, subject), None)

    async def linked_users(self, connection_id):
        """Bağlanma sırasıyla."""
        return [s for (t, c, s) in self._links() if t == self._t and c == connection_id]

    async def link_counts(self):
        out: dict = {}
        for t, c, _ in self._links():
            if t == self._t:
                out[c] = out.get(c, 0) + 1
        return out

    async def links_of(self, subject):
        return {c: at for (t, c, s), at in self._links().items() if t == self._t and s == subject}

    async def unlink_everywhere(self, subject):
        for key in [k for k in self._links() if k[0] == self._t and k[2] == subject]:
            del self._links()[key]

    async def set_status(self, connection_id, status, note):
        self._change(connection_id, status=ConnectionStatus(status), review_note=note, reviewed_at=now())

    async def set_allowed_groups(self, connection_id, groups):
        self._change(connection_id, allowed_groups=tuple(groups))

    async def set_note(self, connection_id, note):
        self._change(connection_id, review_note=note)

    async def set_health(self, connection_id, health):
        self._change(connection_id, health=replace(health, checked_at=now(), source=None))

    async def forget_auth_failure(self, connection_id):
        c = await self.get(connection_id)
        if c is not None and c.health.status == HealthStatus.AUTH_FAILED:
            self._change(connection_id, health=Health())

    async def set_context(self, connection_id, context):
        self._change(connection_id, context=context)

    async def set_tools(self, connection_id, tools, write_tools=()):
        self._change(connection_id, enabled_tools=tuple(tools), write_tools=tuple(write_tools))

    async def delete(self, connection_id):
        if connection_id in self._mine():
            del self._w.mcp[connection_id]
            self._catalogs().pop(connection_id, None)
            self._provision().pop(connection_id, None)
            self._w.__dict__.setdefault("mcp_oauth", {}).pop(connection_id, None)
            for key in [k for k in self._links() if k[1] == connection_id]:
                del self._links()[key]

    async def save_catalog(self, connection_id, tools):
        """Katalog bu listeyle değişir (listede olmayan kalkar); şemasız araç `{"type": "object"}` saklanır. Yeni
        eklenen araç sayısı döner (Postgres: `RETURNING (xmax = 0)`)."""
        if connection_id not in self._mine():
            return 0
        before = {t.name for t in self._catalogs().get(connection_id, [])}
        self._catalogs()[connection_id] = [replace(t, input_schema=t.input_schema or {"type": "object"})
                                           for t in tools]
        return sum(t.name not in before for t in tools)

    async def reset_embeddings(self, connection_id):
        self._w.__dict__.setdefault("mcp_reembed", []).append(connection_id)

    async def catalog_age_h(self, connection_id):
        """Hiç araç yoksa None (Postgres: boş kümede `max(listed_at)`)."""
        return 0.0 if connection_id in self._mine() and self._catalogs().get(connection_id) else None

    async def catalog(self, connection_id):
        if connection_id not in self._mine():
            return []
        return sorted(self._catalogs().get(connection_id, []), key=lambda t: t.name)
