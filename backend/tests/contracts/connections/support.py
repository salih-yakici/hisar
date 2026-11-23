"""connections sözleşme testlerinin ortak yardımcıları: bağlantı kurma (kurum işleminde, connections deposuyla),
denetim kaydını okuma, açılış iş akışının adımlarını bekleme anında koşan `JobResults` (iki kapsamda aynı) ve Postgres
tarafında testin kurduğu bağlantıları silme (paylaşılan veritabanı; tohum kurumlarda iz kalmasın — araçlar, kurallar,
REST tanımı, OAuth istemcisi ve bağlı hesaplar bağlantıyla birlikte gider, FK CASCADE)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from hisar_core.crypto import LocalCrypto
from hisar_core.db import tenant_session
from hisar_core.secretbox import SecretBox
from modules.connections.contract import (
    PROVISION_WORKFLOW,
    ConnectionKind,
    ConnectionStatus,
    IdentityMode,
    McpConnection,
    McpTool,
    ProvisionStatus,
    provision_job_id,
)
from modules.connections.domain.mcp import server_name, user_server_id
from modules.connections.domain.oauth import user_server_name
from tests.contracts.connections.fakes import run_provision

BOX = LocalCrypto(SecretBox("t" * 40))          # api-secrets yerine (portal testleriyle aynı)
READ = McpTool("izin_bakiyesi", "İzin bakiyesi", "Kalan izin", True)
WRITE = McpTool("izin_talebi_olustur", "İzin talebi", "Talep oluşturur", False)


def code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


class Made:
    """Testin kurduğu bağlantılar: `new` depoyla kurar (varsayılan: açılışı bitmiş, onaylı, LiteLLM sunucusu yazılmış),
    `track` servisle kurulanı silinecekler listesine ekler."""

    def __init__(self, side) -> None:
        self._side, self.ids = side, []

    def track(self, tenant: UUID, connection_id: UUID) -> None:
        self.ids.append((tenant, connection_id))

    async def new(self, tenant: UUID | None = None, *, name: str | None = None, kind: ConnectionKind = ConnectionKind.MCP,
                  identity_mode: IdentityMode = IdentityMode.TENANT, approved: bool = True, provisioned: bool = True,
                  groups: tuple[str, ...] = (), tools: list[McpTool] | None = None,
                  enabled: tuple[str, ...] = (), write: tuple[str, ...] = ()) -> McpConnection:
        tenant, identity_mode = tenant or self._side.acme, IdentityMode(identity_mode)
        slug = f"soz-{uuid4().hex[:10]}"
        sname = server_name(tenant, slug)
        async with self._side.scope(tenant) as uow:
            cid = await uow.mcp.create(slug, name or f"Sözleşme {slug}", None, f"https://mcp.{slug}.example.com/mcp",
                                       "on-prem", sname, None, kind=kind, identity_mode=identity_mode,
                                       user_server_name=user_server_name(sname) if identity_mode.second_server else None,
                                       auth="none")
            self.track(tenant, cid)
            if provisioned:
                await uow.mcp.set_servers(cid, str(cid), user_server_id(cid) if identity_mode.second_server else None)
                await uow.mcp.set_provision_status(cid, ProvisionStatus.READY)
            if approved:
                await uow.mcp.set_status(cid, ConnectionStatus.APPROVED, None)
            if groups:
                await uow.mcp.set_allowed_groups(cid, groups)
            if tools is not None:
                await uow.mcp.save_catalog(cid, tools)
            if enabled or write:
                await uow.mcp.set_tools(cid, enabled, write)
            return await uow.mcp.get(cid)


@asynccontextmanager
async def made(side) -> AsyncIterator[Made]:
    m = Made(side)
    try:
        yield m
    finally:
        if not side.fake:
            for tenant, cid in m.ids:
                async with side.scope(tenant) as uow:
                    await uow.mcp.delete(cid)


async def audited(side, tenant: UUID, resource: str) -> list[tuple[str, dict]]:
    """Kaynağın denetim kayıtları (eylem, ayrıntı), yazılma sırasıyla."""
    if side.fake:
        return [(a, d) for t, a, r, d in side.world.audit if t == tenant and r == resource]
    async with tenant_session(side.sessions, tenant) as s:
        rows = await s.execute(text("SELECT action, detail FROM audit_log WHERE tenant_id = :t AND resource = :r "
                                    "ORDER BY id"), {"t": tenant, "r": resource})
        return [(r.action, r.detail) for r in rows]


class StepResults:
    """`JobResults` yerine, iki kapsamda aynı: bekleme anında kuyruğa giren açılış işini (`Side.queued`) iş akışının
    adımlarıyla koşar (`run_provision` = `workflows/provision.py`). `pending` açıkken iş sürüyor sayılır (None).
    Gerçek DBOS iş akışı ve DbosJobResults: tests/db/test_connection_provision.py."""

    def __init__(self, side, provisioning) -> None:
        self._side, self._provisioning = side, provisioning      # provisioning: ConnectionProvisioning
        self.pending = False

    async def wait(self, job_id: str, timeout_s: float) -> str | None:
        if self.pending:
            return None
        (args,) = [a for a in self._side.queued(PROVISION_WORKFLOW) if provision_job_id(UUID(a[1])) == job_id]
        return await run_provision(self._provisioning, *args)
