"""Proje paylaşımı sözleşmesi (PPY, ADR-110 Ek 1): yetki, paylaşım satırı, kart ve servis arayüzü."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from hisar_core.identity import Principal
from modules.platform.contract import MemberMatches


class ShareLevel(StrEnum):
    """Sahibin verdiği yetki. Bütün kuruma yalnızca görüntüleme verilir."""
    VIEW = "view"
    EDIT = "edit"


class ProjectAccess(StrEnum):
    """İsteyenin projedeki etkin yetkisi: sahip > düzenleyen > görüntüleyen."""
    OWNER = "owner"
    EDIT = "edit"
    VIEW = "view"


class SharedScope(StrEnum):
    """Listenin kaynağı: kişiye ya da grubuna paylaşılanlar | bütün kuruma açılanlar."""
    SHARED = "shared"
    ORG = "org"


@dataclass(frozen=True)
class ProjectShare:
    """Paylaşım satırı: kişi ya da grup; ikisi de boşsa bütün kurum."""
    level: ShareLevel
    user_id: UUID | None = None
    group_path: str | None = None

    @property
    def everyone(self) -> bool:
        return self.user_id is None and self.group_path is None

    @property
    def subject(self) -> str:
        """Denetim kaydındaki özne: kimlik ya da grup yolu (e-posta yazılmaz)."""
        if self.user_id is not None:
            return f"user:{self.user_id}"
        return f"group:{self.group_path}" if self.group_path is not None else "everyone"


@dataclass(frozen=True)
class ProjectSharing:
    """Paylaşımın özeti: yalnızca sayılar. Kimlerle paylaşıldığını yalnızca sahibi, paylaşım listesinden görür.
    `editors`: düzenleme yetkisi verilmiş biri var (koşunun `shared` işareti için; API'de dönmez)."""
    users: int = 0
    groups: int = 0
    everyone: bool = False
    editors: bool = False


@dataclass(frozen=True)
class ProjectShareList:
    """Projenin paylaşım listesi (yalnızca sahibe) ve yazarken geri gönderilecek sürüm. `emails`: kişilerin adresi."""
    version: int
    shares: tuple[ProjectShare, ...]
    emails: Mapping[UUID, str]


@dataclass(frozen=True)
class ProjectCard:
    """Benimle paylaşılan / kuruma açık projenin kartı. `summary`: talimatın ilk satırı, kısaltılmış."""
    id: UUID
    name: str
    summary: str
    owner_email: str | None
    access: ProjectAccess
    can_leave: bool
    updated_at: datetime


@dataclass(frozen=True)
class SharedProjects:
    items: tuple[ProjectCard, ...]
    truncated: bool             # liste sınırda kesildi


class ProjectShares(Protocol):
    """Proje paylaşımı. Projeyi görmeyen (kurum yöneticisi dahil) 404 `project_not_found`, görüp yetkisi yetmeyen 403
    `forbidden`. Kurumda projeler kapalıysa 403 `projects_disabled`; paylaşım kapalıysa (`project_shares_max` = 0) her
    işlem, proje aranmadan 403 `project_sharing_disabled` (satırlar silinmez)."""

    async def shared(self, actor: Principal, scope: SharedScope) -> SharedProjects:
        """Başkalarının projeleri, en son güncellenen önce; kendi projelerin yok."""
        ...

    async def list(self, actor: Principal, project_id: UUID) -> ProjectShareList:
        """Yalnızca sahip."""
        ...

    async def replace(self, actor: Principal, project_id: UUID, version: int,
                      shares: Sequence[ProjectShare]) -> ProjectShareList:
        """Listenin tamamını yazar (yalnızca sahip); `version` güncel değilse 409 `project_conflict`. Kapalı projeyi
        bütün kuruma açmak `conversations.projects.share_org` ister, kapatmak istemez."""
        ...

    async def leave(self, actor: Principal, project_id: UUID) -> None:
        """Kişiye verilen paylaşımı bırakır; grubuyla ya da kurumla gelen erişim sürer. Kendi satırı yoksa 403."""
        ...

    async def candidates(self, actor: Principal, query: str) -> MemberMatches:
        """Paylaşım için kişi ve grup araması; kişi başına hız sınırlı (429 `rate_limited`). Sorgu loglanmaz."""
        ...
