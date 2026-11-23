"""Bağlantı açma saga'sı gerçek DBOS ve Postgres'te (DZ3 A3, ANAYASA §5 Saga + Idempotency).

- Yarıda kesilen açma: işçi, geçit sunucuyu kaydettikten sonra ama satıra yazmadan ölür; yeniden açılan işçi adımı
  tekrarlar, aynı kimlikle ikinci kayıt "zaten var" sayılır (LiteLLM 400 → varlık sorgusu, geçit adaptörü) ve
  bağlantı tek sunucuyla `ready` olur; şifreli sır satırdan silinir.
- Telafi: kimlik reddedilince sunucu silinir, bağlantı `failed`, denetim kaydı; DBOS'ta sır yok.
"""
import asyncio

from dbos import DBOS
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core import durable
from hisar_core.crypto import LocalCrypto
from hisar_core.db import tenant_session
from hisar_core.jobs import Queue
from hisar_core.processes import PORTAL_APP
from hisar_core.secretbox import SecretBox
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.connections.contract import TEAM_SYNC_QUEUE, provision_job
from modules.connections.services.provisioning import ConnectionProvisioning, secret_context
from modules.connections.workflows.provision import ProvisionWorkflows
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from tests.contracts.connections.fakes import FakeMcpGateway
from tests.db.test_workflows import DEFAULTS, _dbos_text
from tests.workflow_instances import fresh

BOX = LocalCrypto(SecretBox("p" * 40))
SECRET = "kurum-belirteci-4711"


class DyingGateway(FakeMcpGateway):
    """İlk kayıtta sunucuyu yazar, sonra yanıt vermeden "ölür" (işçi düşer)."""

    def __init__(self) -> None:
        super().__init__()
        self.dying = True
        self.stuck: list[asyncio.Task] = []

    async def create_server(self, server_id, server_name, url, auth, secret, description):
        await super().create_server(server_id, server_name, url, auth, secret, description)
        if self.dying:
            self.stuck.append(asyncio.current_task())
            await asyncio.Event().wait()


def _scope(sessions, client):
    return PgTenantScope(sessions, DEFAULTS, client, audit=PgAuditLog, approvals=PgApprovals,
                         idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables,
                         connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


async def _request(scope, tenant, slug: str):
    """Saga'nın ilk adımı (`McpService._request` ile aynı): satır, şifreli sır ve iş tek işlemde."""
    async with scope(tenant) as uow:
        connection_id = await uow.mcp.create(slug, slug.upper(), None, "https://mcp.acme.example.com/mcp", "on-prem",
                                             f"hacme_{slug}", None, auth="bearer")
        await uow.mcp.set_provision_secret(connection_id, await BOX.seal(SECRET, secret_context(connection_id)))
        await uow.jobs.enqueue(provision_job(tenant, connection_id))
    return connection_id


async def _until(predicate, timeout_s: float = 20) -> None:
    for _ in range(int(timeout_s * 10)):
        if predicate():
            return
        await asyncio.sleep(0.1)
    raise AssertionError("beklenen durum oluşmadı")


async def _row(sessions, tenant, connection_id):
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text("SELECT provision_status, server_id, secret_enc FROM mcp_connections "
                                     "WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": connection_id})).one()


async def test_interrupted_provisioning_recovers_with_one_server(app_engine, owner_engine, urls, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    gateway = DyingGateway()
    scope = _scope(sessions, client)
    workflows = [fresh(ProvisionWorkflows, ConnectionProvisioning(scope, gateway, {}, BOX, None))]
    try:
        await durable.launch(PORTAL_APP, app_engine, [Queue(TEAM_SYNC_QUEUE, partition_concurrency=1)],
                             instances=workflows)
        connection_id = await _request(scope, acme, "kesilen")
        job_id = provision_job(acme, connection_id).job_id
        await _until(lambda: bool(gateway.stuck))            # geçit kaydı aldı, satıra yazılmadan işçi düştü
        await durable.shutdown()
        for task in gateway.stuck:
            task.cancel()
        assert (await _row(sessions, acme, connection_id)).provision_status == "provisioning"

        gateway.dying = False
        await durable.launch(PORTAL_APP, app_engine, [Queue(TEAM_SYNC_QUEUE, partition_concurrency=1)],
                             instances=workflows)
        assert await (await DBOS.retrieve_workflow_async(job_id)).get_result() == "ready"
        row = await _row(sessions, acme, connection_id)
        assert (row.provision_status, row.server_id, row.secret_enc) == ("ready", str(connection_id), None)
        assert list(gateway.servers) == [str(connection_id)] and gateway.servers[str(connection_id)]["secret"] == SECRET
        assert SECRET not in await _dbos_text(owner_engine, job_id)
    finally:
        await durable.shutdown()
        client.destroy()


async def test_rejected_credentials_compensate(app_engine, owner_engine, urls, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    gateway = FakeMcpGateway()
    gateway.auth_failed = True
    scope = _scope(sessions, client)
    workflows = [fresh(ProvisionWorkflows, ConnectionProvisioning(scope, gateway, {}, BOX, None))]
    try:
        await durable.launch(PORTAL_APP, app_engine, [Queue(TEAM_SYNC_QUEUE, partition_concurrency=1)],
                             instances=workflows)
        connection_id = await _request(scope, acme, "reddedilen")
        job_id = provision_job(acme, connection_id).job_id
        assert await (await DBOS.retrieve_workflow_async(job_id)).get_result() == "mcp_auth_failed"
        row = await _row(sessions, acme, connection_id)
        assert (row.provision_status, row.secret_enc) == ("failed", None) and gateway.servers == {}
        async with tenant_session(sessions, acme) as s:
            audit = (await s.execute(text("SELECT detail FROM audit_log WHERE tenant_id = :t AND resource = :r "
                                          "AND action = 'mcp.provision_failed'"),
                                     {"t": acme, "r": str(connection_id)})).scalar_one()
        assert audit == {"error_code": "mcp_auth_failed"}
        assert SECRET not in await _dbos_text(owner_engine, job_id)
    finally:
        await durable.shutdown()
        client.destroy()
