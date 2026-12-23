"""Proje paylaşımı şemaları (PPY, ADR-110 Ek 1): paylaşım listesi, başkalarının projeleri, kişi araması."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from apps.portal_api.api.schemas import OutModel
from modules.conversations.contract import (
    ProjectAccess,
    ProjectShare,
    ProjectShareList,
    ShareLevel,
)
from modules.platform.contract import GROUP_PATH_MAX, MEMBER_QUERY_MAX, MEMBER_QUERY_MIN, MemberMatches

SHARES_MAX = 200                # şema tavanı (kısıt aralığının üst ucu); asıl sınır kurumun `project_shares_max`'ı


class ProjectSharingOut(OutModel):
    """Paylaşımın sayıları; kimlerle paylaşıldığı yalnızca sahibin paylaşım listesinde."""
    users: int
    groups: int
    everyone: bool


class UserShareIn(BaseModel):
    user_id: UUID
    level: ShareLevel


class GroupShareIn(BaseModel):
    path: str = Field(min_length=1, max_length=GROUP_PATH_MAX)
    level: ShareLevel


class ProjectSharesIn(BaseModel):
    """Listenin tamamı. `version`: okunan listenin sürümü (zorunlu). `everyone`: bütün kuruma, yalnızca görüntüleme."""
    version: int
    users: list[UserShareIn] = Field(default_factory=list[UserShareIn], max_length=SHARES_MAX)
    groups: list[GroupShareIn] = Field(default_factory=list[GroupShareIn], max_length=SHARES_MAX)
    everyone: bool = False

    def shares(self) -> list[ProjectShare]:
        return [*(ProjectShare(u.level, u.user_id) for u in self.users),
                *(ProjectShare(g.level, group_path=g.path) for g in self.groups),
                *([ProjectShare(ShareLevel.VIEW)] if self.everyone else [])]


class UserShareOut(OutModel):
    user_id: UUID
    email: str
    level: ShareLevel


class GroupShareOut(OutModel):
    path: str
    level: ShareLevel


class ProjectSharesOut(OutModel):
    version: int
    users: list[UserShareOut]
    groups: list[GroupShareOut]
    everyone: bool

    @classmethod
    def listed(cls, found: ProjectShareList) -> "ProjectSharesOut":
        users = [UserShareOut.of(s, email=found.emails.get(s.user_id, ""))
                 for s in found.shares if s.user_id is not None]
        groups = [GroupShareOut.of(s, path=s.group_path) for s in found.shares if s.group_path is not None]
        return cls.of(found, users=users, groups=groups, everyone=any(s.everyone for s in found.shares))


class ProjectCardOut(OutModel):
    """Başkasının projesi. `summary`: talimatın ilk satırı, en çok 200 karakter."""
    id: UUID
    name: str
    summary: str
    owner_email: str | None
    access: ProjectAccess
    can_leave: bool
    updated_at: datetime


class SharedProjectsOut(OutModel):
    """En çok 200 kart; `truncated` listenin kesildiğini söyler."""
    items: list[ProjectCardOut]
    truncated: bool


class ShareCandidatesIn(BaseModel):
    """Arama metni gövdede gider: adres satırı erişim loguna düşer."""
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=MEMBER_QUERY_MIN,
                                            max_length=MEMBER_QUERY_MAX)]


class ShareCandidateOut(OutModel):
    user_id: UUID
    email: str


class ShareCandidatesOut(OutModel):
    people: list[ShareCandidateOut]
    groups: list[str]

    @classmethod
    def found(cls, matches: MemberMatches) -> "ShareCandidatesOut":
        return cls(people=[ShareCandidateOut(user_id=i, email=email) for i, email in matches.people],
                   groups=list(matches.groups))
