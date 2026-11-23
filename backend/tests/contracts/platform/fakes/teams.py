"""platform sözleşme sahtesi: `FakeTeams` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError


class FakeTeams:
    def __init__(self) -> None:
        self.teams: dict[UUID, str] = {}
        self.create_calls = 0
        self.fail_next = False
        self.suspended: set[str] = set()

    budgets: dict = {}

    rates: dict = {}

    async def set_team_rate(self, team_id: str, tpm: int, rpm: int):
        self.rates = {**self.rates, team_id: (tpm, rpm)}

    async def set_team_budget(self, team_id: str, max_budget):
        self.budgets = {**self.budgets, team_id: max_budget}

    async def suspend_team(self, team_id: str) -> int:
        self.suspended.add(team_id)
        return 2

    async def reactivate_team(self, team_id: str) -> int:
        self.suspended.discard(team_id)
        return 2

    async def ensure_team(self, tenant_id: UUID, slug: str) -> str:
        if self.fail_next:
            self.fail_next = False
            raise AppError("gateway_unavailable", 502, "x")
        if tenant_id not in self.teams:
            self.create_calls += 1
            self.teams[tenant_id] = f"team-{slug}"
        return self.teams[tenant_id]
