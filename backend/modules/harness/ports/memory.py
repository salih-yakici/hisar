"""Belleğim ve asistan belleği (AM5, ADR-084): portalın kiracı işleminde not deposu (`store`, LangGraph deposunun
tablosu), kısıtlar ve denetim kaydı."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID

from hisar_core.limits import LimitsService
from modules.platform.contract import AuditLog


class MemoryNotes(Protocol):
    async def notes(self, prefix: str, limit: int) -> list[tuple[str, str, datetime]]: ...

    async def notes_under(self, root: str, limit: int) -> list[tuple[str, str, str, datetime, str]]:
        """Kökün altındaki bütün ad alanları: (ad alanının kökten sonrası, anahtar, not, zaman, asistan adı)."""
        ...

    async def forget_under(self, root: str) -> int: ...

    async def edit(self, prefix: str, key: str, note: str) -> int: ...

    async def forget(self, prefix: str, key: str | None = None) -> int:
        """Bir not (anahtar) ya da ad alanının tamamı."""
        ...

    async def is_off(self, prefix: str, key: str) -> bool: ...

    async def set_off(self, prefix: str, key: str, *, off: bool) -> None: ...


class MemoryUnit(Protocol):
    @property
    def memory(self) -> MemoryNotes: ...
    @property
    def limits(self) -> LimitsService: ...
    @property
    def audit(self) -> AuditLog: ...


MemoryScope = Callable[[UUID], AbstractAsyncContextManager[MemoryUnit]]
