"""platform sözleşme sahtesi: `FakeGuardrailGateway` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeGuardrailGateway:
    """LiteLLM içerik filtresi yerine: hangi kiracıya hangi parametre uygulandı."""

    def __init__(self) -> None:
        self.applied: dict = {}                     # tenant_id → (takım adı, {ek: parametreler | None})
        self.loaded: dict = {}                      # tenant_id → bellekte yüklü ekler (KR)
        self.down = False
        self.full = False                           # geçidin geri çağrı sınırı dolu: yeni koruyucu yüklenmez
        self.removed: list = []

    async def apply(self, tenant_id, team_alias, guardrails):
        from hisar_core.errors import AppError
        if self.down:
            raise AppError("guardrail_unavailable", 502, "x")
        self.applied[tenant_id] = (team_alias, guardrails)
        wanted = {k for k, v in guardrails.items() if v is not None}
        self.loaded[tenant_id] = set() if self.full else wanted
        if wanted - self.loaded[tenant_id]:
            raise AppError("guardrail_not_loaded", 502, "x")

    async def tenants(self):
        return {t for t, (_, g) in self.applied.items() if any(v is not None for v in g.values())}

    async def missing(self, tenant_id, suffixes):
        return [s for s in suffixes if s not in self.loaded.get(tenant_id, set())]

    async def remove(self, tenant_id):
        self.applied.pop(tenant_id, None)
        self.loaded.pop(tenant_id, None)
        self.removed.append(tenant_id)
