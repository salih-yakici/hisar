"""connections sözleşme sahtesi: `FakeToolCatalog` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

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
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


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
        return [McpServer(s, c.name, c.server_name, c.write, c.context, c.catalog_slug,
                          created_at=c.created_at) for s in sorted(set(slugs))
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
