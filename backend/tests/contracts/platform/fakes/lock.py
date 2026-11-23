"""platform sözleşme sahtesi: `FakeLock` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from hisar_core.errors import AppError


class FakeLock:
    def __init__(self) -> None:
        self.held = False

    @asynccontextmanager
    async def __call__(self):
        if self.held:
            raise AppError("provisioning_in_progress", 409, "x")
        self.held = True
        try:
            yield
        finally:
            self.held = False
