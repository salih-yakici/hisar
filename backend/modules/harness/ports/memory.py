"""Belleğim ve asistan belleği (AM5, ADR-084): portalın kiracı işleminde not deposu (`store`, LangGraph deposunun
tablosu), kısıtlar ve denetim kaydı."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from hisar_core.limits import LimitsService
from modules.platform.contract import AuditLog

# Kişinin bellek tercihi tek kayıtta (ADR-084; GY eki): alan adları. Kayıt ya da alan yoksa kapalı
PREF_OFF, PREF_GENERAL_CHAT = "off", "general_chat"
# Aynı kayıtta sohbet tercihi (GDS, ADR-026 eki): genel sohbette kişinin düşünme seviyesi; bellek anahtarlarından ayrı
PREF_REASONING = "reasoning_effort"


@dataclass(frozen=True)
class MemoryPreferences:
    """`off`: kişinin bütün kullanıcı notları kapalı. `general_chat`: genel sohbette kullanıcı notu açık (kişi açar)."""
    off: bool = False
    general_chat: bool = False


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

    async def preferences(self, prefix: str, key: str) -> MemoryPreferences: ...

    async def save_preferences(self, prefix: str, key: str, changes: Mapping[str, bool | str | None]) -> None:
        """Verilen alanlar yazılır, kayıttaki öbür alanlar korunur."""
        ...

    async def reasoning_preference(self, prefix: str, key: str) -> str | None:
        """Kişinin genel sohbetteki düşünme seviyesinin saklı adı (GDS); seçmediyse None. Okuyan, modelin bugünkü
        listesiyle temizler (`clean_reasoning`)."""
        ...


class SavedReasoning(Protocol):
    """Koşu tarafının okuması (GDS): kişinin düşünme seviyesinin saklı adı; seçmediyse None. Bellek deposundan ayrı:
    bellek kapalıyken de okunur."""

    async def __call__(self, tenant_id: UUID, prefix: str, key: str) -> str | None: ...


class MemoryUnit(Protocol):
    @property
    def memory(self) -> MemoryNotes: ...
    @property
    def limits(self) -> LimitsService: ...
    @property
    def audit(self) -> AuditLog: ...


MemoryScope = Callable[[UUID], AbstractAsyncContextManager[MemoryUnit]]
