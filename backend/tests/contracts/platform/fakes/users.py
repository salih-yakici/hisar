"""platform sözleşme sahtesi: `FakeUsers` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.resource_access import effective_groups
from modules.platform.contract import MemberMatches, User
from modules.platform.domain.member_search import fold, matching_groups, person_term

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeUsers:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get_by_subject(self, subject: str) -> User | None:
        return self._w.users.get(self._t, {}).get(subject)   # yalnızca kendi kiracısı (RLS gibi)

    def _mine(self) -> dict[str, User]:
        return self._w.users.setdefault(self._t, {})

    async def get(self, user_id: UUID) -> User | None:
        return next((u for u in self._mine().values() if u.id == user_id), None)

    async def list(self) -> list[User]:
        return list(self._mine().values())

    async def emails(self, user_ids) -> dict[UUID, str]:
        return {u.id: u.email for u in self._mine().values() if u.id in set(user_ids)}

    async def known_groups(self, paths) -> frozenset[str]:
        return frozenset(paths) & frozenset(effective_groups(g for u in self._mine().values() for g in u.groups))

    async def search(self, query: str, limit: int) -> MemberMatches:
        term = person_term(query)
        people = sorted((u for u in self._mine().values() if term and term in fold(u.email.split("@", 1)[0])),
                        key=lambda u: u.email)
        return MemberMatches(tuple((u.id, u.email) for u in people[:limit]),
                             matching_groups((g for u in self._mine().values() for g in u.groups), query, limit))

    async def create(self, subject: str, email: str, role: Role, groups=()) -> User:
        if any(subject in us or any(u.email == email.lower() for u in us.values())
               for tid, us in self._w.users.items() if tid != self._t):
            raise AppError("user_in_other_tenant", 409, "x")     # tenant_members PK / e-posta tekil (0099)
        if subject in self._mine() or any(u.email == email for u in self._mine().values()):
            raise AppError("user_exists", 409, "x")
        u = User(uuid4(), self._t, subject, email, role, tuple(groups))
        self._mine()[subject] = u
        return u

    async def update(self, user_id: UUID, role: Role, groups) -> User:
        u = await self.get(user_id)
        self._mine()[u.subject] = replace(u, role=role, groups=tuple(groups))
        return self._mine()[u.subject]

    async def delete(self, user_id: UUID) -> None:
        u = await self.get(user_id)
        if u:
            del self._mine()[u.subject]

    async def set_subject(self, user_id: UUID, subject: str) -> None:
        u = await self.get(user_id)
        if u:
            del self._mine()[u.subject]
            self._mine()[subject] = replace(u, subject=subject)

    async def with_role(self, role: Role) -> list[User]:
        return [u for u in self._mine().values() if u.role is role]

    async def with_permission(self, permission) -> list[User]:
        return [u for u in self._mine().values() if u.can(permission)]

    async def set_permissions(self, user_id: UUID, permissions) -> None:
        u = await self.get(user_id)
        self._mine()[u.subject] = replace(u, permissions=frozenset(permissions))

    async def lock_owners(self) -> int:
        return len(await self.with_role(Role.OWNER))

    async def touch_login(self, subject: str, email: str, permissions, groups=None) -> User | None:
        u = self._mine().get(subject)
        if u is None:
            return None              # ADR-015: satır oluşturmaz
        self._mine()[subject] = replace(u, email=email, permissions=frozenset(permissions),
                                        groups=tuple(sorted(groups)) if groups is not None else u.groups)
        return self._mine()[subject]
