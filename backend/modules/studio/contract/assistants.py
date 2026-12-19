"""Asistan olayları ve okuma sözleşmesi `AssistantCatalog` (HS adım 4a): harness'in asistanı, skill'leri ve kurum
ayarlarını okuduğu tek yol."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar, Protocol
from uuid import UUID

from modules.studio.contract.definition import Definition
from modules.studio.contract.records import (
    Assistant,
    AssistantVersion,
    GeneralAssistantSettings,
    GeneralAssistantSetup,
)
from modules.studio.contract.skills import Skill


@dataclass(frozen=True)
class AssistantDeleted:
    """Asistan silindi. Tüketici: conversations (asistanla açılan konuşmalar ve geri bildirimleri)."""
    NAME: ClassVar[str] = "studio.assistant_deleted"
    tenant_id: UUID
    assistant_id: UUID

    @property
    def key(self) -> str:
        return str(self.assistant_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), str(self.assistant_id))


@dataclass(frozen=True)
class AssistantSlugRetired:
    """Asistan silindi, kısa adıyla (tüketici: harness, kısa ada bağlı bellek). Silmeyle aynı işlemde yayımlanır."""
    NAME: ClassVar[str] = "studio.assistant_slug_retired"
    tenant_id: UUID
    assistant_id: UUID
    slug: str

    @property
    def key(self) -> str:
        return str(self.assistant_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), self.slug)


class AssistantLookup(Protocol):
    """Aynı işlemde asistan kaydı (M6 K3): conversations (hedef var mı, kısa ad), platform (kurum özeti)."""

    async def get(self, assistant_id: UUID) -> Assistant | None: ...

    async def list(self) -> list[Assistant]: ...

    async def version(self, assistant_id: UUID, version: int) -> AssistantVersion | None:
        """Yayınlanmış bir sürüm (tanım donmuş): harness (OT O3 kapısı yayındaki sürümün bağlantılarına bakar)."""
        ...


class GeneralAssistantLookup(Protocol):
    """Aynı işlemde genel asistan ayarı (ADR-037): sohbet çağrısı, kurum özeti."""

    async def get(self) -> GeneralAssistantSettings: ...

    async def collection_ids(self) -> tuple[UUID, ...]:
        """Genel sohbete bağlı koleksiyonlar (GY; kimlik sırasıyla). Görünürlüğü çağıran kullanıcının erişimiyle
        süzer."""
        ...


class AssistantSlugs(Protocol):
    """Kiracı işlemi içinde asistan kısa adları (M4 adım 3): connections kurum kuralının asistan süzgecini doğrular.
    Portalın kiracı işleminde `uow.assistants` (studio tabloları, `StudioTablesFor`) sağlar."""

    async def slugs(self) -> set[str]: ...


# --- Okuma sözleşmesi: harness'in asistan kataloğu (HS adım 4a) ---------------------------------------------------


@dataclass(frozen=True)
class StoredAssistant:
    slug: str
    name: str
    definition: Definition
    collection_ids: tuple[UUID, ...]
    skills_snapshot: dict[str, Any] | None = None   # yayın anındaki skill içerikleri (ADR-043/045); None = canlı depo
    # Kullanabilen gruplar (AY; YT3: kademelerin birleşimi, `use_groups`): boş = herkes; sürümden bağımsız, güncel
    allowed_groups: tuple[str, ...] = ()
    archived: bool = False                # arşivde (AR): hiçbir kanalda çalışmaz

ASSISTANT_SORTS = ("name", "created_at", "updated_at")


@dataclass(frozen=True)
class AssistantSummary:
    """Yayımlı asistanın kimlik kartı (Agent Protocol asistan listesi, AP adım 1): tanım yok."""
    slug: str
    name: str
    description: str | None
    version: int                          # etkin yayın sürümü
    created_at: datetime
    updated_at: datetime


class AssistantCatalog(Protocol):
    """Kiracının asistanları (tablo, göç 0011). Kiracı süzgeçli."""

    async def published(self, tenant_id: UUID, *, name: str | None = None, slug: str | None = None,
                        sort: str = "name", descending: bool = False, limit: int = 10,
                        offset: int = 0) -> list[AssistantSummary]:
        """Yalnızca yayımlı asistanlar (yayınlanmamış çağrılamaz). `name`: ada alt dize, Türkçe büyük-küçük harf
        duyarsız (İ / I / ı / i aynı; harness `fold_name`);
        `sort`: ASSISTANT_SORTS (eşitlikte kısa ada göre)."""
        ...

    async def count_published(self, tenant_id: UUID, name: str | None = None) -> int: ...

    async def get(self, tenant_id: UUID, slug: str, version: int | str | None = None) -> StoredAssistant | None:
        """`None`: etkin yayın (yayınlanmamışsa None) · `"draft"`: taslak · `int`: o yayın sürümü (ADR-043)."""
        ...

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        """Genel asistan ayarı (göç 0028, ADR-037): (açık mı, kurum talimatı). Satır yoksa (True, "")."""
        ...

    async def general_settings(self, tenant_id: UUID) -> GeneralAssistantSetup:
        """Genel asistan ayarı (göç 0028, 0122; ADR-037 GY eki): açık mı, kurum talimatı, yetenek anahtarları ve genel
        sohbete bağlı koleksiyonlar. Satır yoksa varsayılan ayar, bağ yoksa `()`."""
        ...

    async def tenant_instructions(self, tenant_id: UUID) -> str:
        """Kurum talimatı (göç 0034): kurumun bütün asistanlarına; yoksa boş."""
        ...

    async def tenant_skills(self, tenant_id: UUID, slugs: tuple[str, ...]) -> dict[str, Skill]:
        """Kurumun yayınlanmış skill'leri (göç 0037, ADR-045), yalnızca istenen kısa adlar; etkin sürüm."""
        ...
