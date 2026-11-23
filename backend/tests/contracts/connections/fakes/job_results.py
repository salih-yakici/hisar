"""connections sözleşme sahtesi: `FakeJobResults` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


async def run_provision(svc, tenant_id, connection_id):
    """`workflows/provision.py`'nin adımları, DBOS'suz (yeniden deneme yok)."""
    from uuid import UUID

    from modules.connections.services.provisioning import PROVISIONED
    tenant, connection = UUID(str(tenant_id)), UUID(str(connection_id))
    try:
        await svc.create_servers(tenant, connection)
        await svc.check(tenant, connection)
    except AppError as exc:
        await svc.fail(tenant, connection, exc.code)
        return exc.code
    return PROVISIONED


class FakeJobResults:
    """`JobResults` yerine: bekleme anında kuyruktaki açılış işini (DZ3 A3) iş akışının sırasıyla koşar —
    `workflows/provision.py` ile aynı adımlar. `pending` açıkken iş sürüyor sayılır (202, iş kuyrukta kalır)."""

    def __init__(self, world, provisioning) -> None:
        self._w, self._provisioning = world, provisioning       # provisioning: () -> ConnectionProvisioning
        self.pending = False

    async def wait(self, job_id, timeout_s):
        from modules.connections.contract import PROVISION_WORKFLOW
        if self.pending:
            return None
        (job,) = [j for j in self._w.jobs if j.job_id == job_id]
        self._w.jobs.remove(job)
        assert job.workflow == PROVISION_WORKFLOW and job.partition == job.args[0]
        return await run_provision(self._provisioning(), *job.args)
