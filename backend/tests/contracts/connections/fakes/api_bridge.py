"""connections sözleşme sahtesi: `FakeApiBridge` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.connections.ports import ApiCheck


class FakeApiBridge:
    def __init__(self) -> None:
        self.specs: dict[str, str] = {}
        self.tries: list = []
        self.checks: list = []
        self.report = ApiCheck({}, 0)

    def connection_url(self, tenant_id, connection_id):
        return f"http://api-bridge:8500/t/{tenant_id}/c/{connection_id}/mcp"

    def connection_token(self, tenant_id, connection_id):
        return f"tok-{connection_id}"

    async def fetch_spec(self, url):
        if url not in self.specs:
            raise AppError("api_spec_fetch_failed", 422, "x")
        return self.specs[url]

    async def try_operation(self, tenant_id, connection_id, name, arguments):
        self.tries.append((tenant_id, connection_id, name, arguments))
        return '{"kalan": 14}', False

    async def check(self, tenant_id, connection_id):
        self.checks.append((tenant_id, connection_id))
        return self.report
