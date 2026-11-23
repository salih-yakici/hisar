"""platform sözleşme sahtesi: `FakeLoginStateStore` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from modules.platform.domain.login import LoginState


class FakeLoginStateStore:
    def __init__(self) -> None:
        self.data: dict[str, LoginState] = {}

    async def put(self, login: LoginState) -> None:
        self.data[login.oidc_state] = login

    async def pop(self, state: str) -> LoginState | None:
        return self.data.pop(state, None)
