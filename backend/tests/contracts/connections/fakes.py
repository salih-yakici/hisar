"""connections sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from uuid import UUID

from hisar_core.errors import AppError
from modules.connections.contract import CatalogTool, McpServer, ToolRule


@dataclass
class _Connection:
    name: str
    server_name: str
    approved: bool = True
    enabled: tuple[str, ...] = ()           # okuma için açılmış
    write: tuple[str, ...] = ()             # onaylı yazma için açılmış
    context: str | None = None
    catalog_slug: str | None = None
    tools: dict[str, tuple[str, dict, list[float] | None]] = field(default_factory=dict)  # ad → (açıklama, şema, gömme)


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))


class FakeToolCatalog:
    """`ToolCatalog`: yalnızca onaylı bağlantılar; açılmış (okuma ya da yazma listesindeki) araçlar; sıralama yalnızca
    gömülü araçlarda; etkin kurallar sırayla. Kiracılar ayrıdır; uygulanan kural kaydı `recorded`'a düşer."""

    def __init__(self) -> None:
        self.connections: dict[tuple[UUID, str], _Connection] = {}
        self.rule_list: list[tuple[UUID, ToolRule]] = []
        self.recorded: list[tuple[UUID, UUID, str, str]] = []

    def _open(self, tenant_id: UUID, slugs: tuple[str, ...]):
        for slug in sorted(slugs):
            c = self.connections.get((tenant_id, slug))
            if c is None or not c.approved:
                continue
            for name in sorted(c.tools):
                if name in c.enabled or name in c.write:
                    yield slug, name, c.tools[name]

    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]:
        return [McpServer(s, c.name, c.server_name, c.write, c.context, c.catalog_slug) for s in sorted(set(slugs))
                if (c := self.connections.get((tenant_id, s))) is not None and c.approved]

    async def tools(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[CatalogTool]:
        return [CatalogTool(s, n, d, schema, vec is not None) for s, n, (d, schema, vec) in self._open(tenant_id, slugs)]

    async def rank(self, tenant_id: UUID, slugs: tuple[str, ...], vector: list[float],
                   limit: int) -> list[tuple[str, str, float]]:
        scored = [(s, n, _cosine(vec, vector)) for s, n, (_d, _sc, vec) in self._open(tenant_id, slugs)
                  if vec is not None]
        return sorted(scored, key=lambda r: -r[2])[:limit]

    async def rules(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[ToolRule]:
        return sorted((r for t, r in self.rule_list if t == tenant_id and r.enabled and r.connection in slugs),
                      key=lambda r: r.position)

    async def record_rule(self, tenant_id: UUID, rule_id: UUID, tool: str, effect: str) -> None:
        self.recorded.append((tenant_id, rule_id, tool, effect))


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
