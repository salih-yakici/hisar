"""Proje paylaşımı (PPY, ADR-110 Ek 1): başkalarının projeleri, paylaşım listesi, ayrılma, kişi araması.

- Projeler ya da paylaşım kurumda kapalıysa proje aranmadan 403 (`projects_disabled`, `project_sharing_disabled`).
- Liste yazma: yalnızca sahip, güncel `version` ile. Proje satırı kilitlenir, saklı listeyle fark alınır; bütün kuruma
  açma izni (`share_org`) istemcinin dediğine değil saklı satıra göre, aynı işlemde aranır. Yeni kişi ve grup kurumun
  üye kaydında aranır; bulunamayan 422, başka kurumun kimliğiyle hiç olmayan aynı ayrıntıyı alır.
- Her değişiklik projenin sürümünü artırır: ayrılan kişi sahibin eski ekranından geri eklenmez, bu sırada denetimde
  bekleyen kayıt yazılmaz.
- Denetim kaydında yalnızca kimlikler, grup yolları ve yetkiler; e-posta, proje adı ve arama metni yazılmaz, loglanmaz.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.ratelimit import PER_MINUTE, RateBucket
from modules.conversations.contract import (
    Project,
    ProjectAccess,
    ProjectCard,
    ProjectShare,
    ProjectShareList,
    SharedProjects,
    SharedScope,
)
from modules.conversations.domain.project import PROJECT_NOT_FOUND, require_open
from modules.conversations.domain.project_access import (
    check_shares,
    first_line,
    not_found_details,
    require_sharing,
    require_version,
    seen_by,
    share_changes,
)
from modules.conversations.ports import ConversationsScope, ConversationsUnit, RateLimiter
from modules.conversations.services.actors import current_user_id
from modules.conversations.services.project_access import accessible_project
from modules.platform.contract import MEMBER_QUERY_MAX, MEMBER_QUERY_MIN, MemberMatches

SHARE_SEARCH_BUCKET = RateBucket("project-share-search", PER_MINUTE, "project_share_search_per_minute")   # kişi başına
LIST_LIMIT = 200
CANDIDATES = 10                 # kişi ve grup için ayrı ayrı


class ProjectShareService:
    def __init__(self, scope: ConversationsScope, limiter: RateLimiter) -> None:
        self._scope, self._limiter = scope, limiter

    async def shared(self, actor: Principal, scope: SharedScope) -> SharedProjects:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _opened(uow, actor)
            found = await uow.projects.shared(user_id, actor.groups, scope, LIST_LIMIT + 1)
            shares = await uow.project_shares.for_projects([p.id for p in found])
            seen = [v for p in found[:LIST_LIMIT]
                    if (v := seen_by(p, shares.get(p.id, []), user_id, actor.groups, limits)) is not None]
            emails = await uow.users.emails({p.owner_id for p in seen})
        return SharedProjects(tuple(_card(p, emails) for p in seen), len(found) > LIST_LIMIT)

    async def list(self, actor: Principal, project_id: UUID) -> ProjectShareList:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _opened(uow, actor)
            project = await accessible_project(uow, actor, user_id, limits, project_id, ProjectAccess.OWNER)
            return await _listed(uow, project.id, project.version)

    async def replace(self, actor: Principal, project_id: UUID, version: int,
                      shares: Sequence[ProjectShare]) -> ProjectShareList:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _opened(uow, actor)
            project = await self._locked(uow, actor, user_id, limits, project_id, ProjectAccess.OWNER)
            require_version(project.version, version)
            stored = (await uow.project_shares.for_projects([project_id])).get(project_id, [])
            changes = share_changes(stored, shares)
            check_shares(project, shares, changes, require_sharing(limits))
            if changes.opens_org:
                actor.require(Perm.PROJECTS_SHARE_ORG)
            await _require_known(uow, shares, changes.new_subjects)
            if not changes.removed and not changes.added:
                return await _listed(uow, project_id, project.version)
            for share in changes.removed:
                await uow.project_shares.remove(project_id, share)
            for share in changes.added:
                await uow.project_shares.add(project_id, share)
            current = await uow.projects.bump(project_id)
            if details := changes.audit():
                await _audit(uow, "project.shared", actor, user_id, project_id, changes=details)
            if changes.opens_org or changes.closes_org:
                await _audit(uow, "project.org_opened" if changes.opens_org else "project.org_closed", actor, user_id,
                             project_id)
            return await _listed(uow, project_id, current)

    async def leave(self, actor: Principal, project_id: UUID) -> None:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _opened(uow, actor)
            project = await self._locked(uow, actor, user_id, limits, project_id, ProjectAccess.VIEW)
            if not project.can_leave:
                raise AppError("forbidden", 403, "Yalnızca sana doğrudan paylaşılan projeden ayrılabilirsin")
            shares = (await uow.project_shares.for_projects([project_id]))[project_id]
            await uow.project_shares.remove(project_id, next(s for s in shares if s.user_id == user_id))
            await uow.projects.bump(project_id)
            await _audit(uow, "project.left", actor, user_id, project_id)

    async def candidates(self, actor: Principal, query: str) -> MemberMatches:
        actor.require(Perm.CHAT_USE)
        async with self._scope(actor.tenant_id) as uow:
            user_id, limits = await _opened(uow, actor)
        if not await self._limiter.hit(SHARE_SEARCH_BUCKET.key(actor.tenant_id, actor.subject),
                                       limits[Limit.PROJECT_SHARE_SEARCH_PER_MINUTE], SHARE_SEARCH_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Kişi araması sınırı doldu; bir dakika sonra yeniden dene")
        query = query.strip()
        if not MEMBER_QUERY_MIN <= len(query) <= MEMBER_QUERY_MAX:
            raise AppError("validation_error", 422,
                           f"Arama metni {MEMBER_QUERY_MIN}–{MEMBER_QUERY_MAX} karakter olmalı")
        async with self._scope(actor.tenant_id) as uow:
            found = await uow.users.search(query, CANDIDATES + 1)               # kendisi çıkarılacak
        people = tuple(p for p in found.people if p[0] != user_id)[:CANDIDATES]
        return replace(found, people=people, groups=found.groups[:CANDIDATES])

    @staticmethod
    async def _locked(uow: ConversationsUnit, actor: Principal, user_id: UUID, limits: Mapping[Limit, int],
                      project_id: UUID, minimum: ProjectAccess) -> Project:
        """Proje satırını kilitler, yetkiyi kilit altında okur: aynı anda iki paylaşım yazması sıralanır."""
        if not await uow.projects.lock(project_id):
            raise AppError(*PROJECT_NOT_FOUND)
        return await accessible_project(uow, actor, user_id, limits, project_id, minimum)


async def _opened(uow: ConversationsUnit, actor: Principal) -> tuple[UUID, Mapping[Limit, int]]:
    """Kişi ve kısıtlar; projeler ya da paylaşım kapalıysa proje aranmadan 403 (security §8 şart 2.7, 2.9)."""
    user_id = await current_user_id(uow, actor)
    limits = await uow.effective_limits()
    require_open(limits)
    require_sharing(limits)
    return user_id, limits


async def _require_known(uow: ConversationsUnit, shares: Sequence[ProjectShare],
                         new: Collection[ProjectShare]) -> None:
    """Yalnızca yeni eklenenler aranır: sonradan üyesi kalmayan grubun satırı listeyi kilitlemez."""
    users = {s.user_id: s.subject for s in new if s.user_id is not None}
    groups = {s.group_path: s.subject for s in new if s.group_path is not None}
    emails, known = await uow.users.emails(users.keys()), await uow.users.known_groups(groups.keys())
    missing = {s for i, s in users.items() if i not in emails} | {s for g, s in groups.items() if g not in known}
    if missing:
        raise AppError("validation_error", 422, "Paylaşım listesindeki kişi ya da grup kurumda bulunamadı",
                       not_found_details(shares, missing))


async def _listed(uow: ConversationsUnit, project_id: UUID, version: int) -> ProjectShareList:
    shares = (await uow.project_shares.for_projects([project_id])).get(project_id, [])
    emails = await uow.users.emails({s.user_id for s in shares if s.user_id is not None})
    return ProjectShareList(version, tuple(shares), emails)


def _card(p: Project, emails: Mapping[UUID, str]) -> ProjectCard:
    return ProjectCard(p.id, p.name, first_line(p.instructions), emails.get(p.owner_id), p.access, p.can_leave,
                       p.updated_at)


async def _audit(uow: ConversationsUnit, action: str, actor: Principal, user_id: UUID, project_id: UUID,
                 **detail: object) -> None:
    await uow.audit.append(action, resource=str(project_id), actor_type="user", user_id=user_id,
                           detail={"by": actor.subject, **detail})
