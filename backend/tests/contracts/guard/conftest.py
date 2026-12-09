"""guard sözleşme testlerinin kapsamı (ANAYASA §9): aynı test sahte kapsama (`tests/contracts/guard/fakes.py`) ve
gerçek kapsama (bileşimin `tenant_scope`'u — `PgTenantScope` + `PgGuardTables` + studio dar okuması; gerçek Postgres,
RLS) karşı koşar. Postgres tarafında sözleşme kurumları (`acme-c`, `globex-c`); testin kurduğu profil ve asistanlar
sonda silinir (paylaşılan veritabanı)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.shared.wiring.transaction import tenant_scope
from hisar_core.db import tenant_session
from hisar_core.identity import Actor, Principal, Role
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.adapters.pg_reader import PgGuardProfiles
from modules.guard.adapters.storage_masker import StorageMasker
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeGuardProfiles, FakeTenantMasking, GuardStore, fake_scope
from tests.modules.guard.support import PACK


@dataclass
class GuardSide:
    kind: str
    scope: Any
    acme: UUID
    globex: UUID
    store: GuardStore | None = None
    sessions: Any = None
    assistants: list[tuple[UUID, UUID]] = field(default_factory=list)

    @property
    def fake(self) -> bool:
        return self.kind == "sahte"

    def actor(self, tenant: UUID | None = None, role: Role = Role.OWNER) -> Principal:
        return Principal(tenant or self.acme, Actor.USER, f"kc-guard-{role.value}", role)

    def masking(self):
        return FakeTenantMasking(self.store, PACK) if self.fake else StorageMasker(self.sessions, PACK)

    async def reader(self, tenant: UUID):
        """`GuardProfiles` (dar okuma) — Postgres tarafında çağıranın işleminde, sahte tarafta depo üzerinden."""
        if self.fake:
            return FakeGuardProfiles(self.store)
        s = self.sessions()
        await s.begin()
        await s.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant)})
        self._open = s
        return PgGuardProfiles(PgProfileRepository(s, tenant), PgFloorRepository(s, tenant), tenant)

    async def close(self) -> None:
        if getattr(self, "_open", None) is not None:
            await self._open.rollback()
            await self._open.close()
            self._open = None

    async def use_profile(self, tenant: UUID, profile_id: UUID, *, published: bool = False) -> None:
        """Profili bir asistanın taslak (ya da yalnızca yayındaki) tanımına bağlar (studio tablosu, adım 12 alanı)."""
        if self.fake:
            key = (tenant, profile_id)
            self.store.references[key] = self.store.references.get(key, 0) + 1
            return
        aid, draft = uuid4(), {} if published else {"guard_profile": str(profile_id)}
        async with tenant_session(self.sessions, tenant) as s:
            await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                                 "VALUES (:a, :t, :s, 'Koruma', CAST(:d AS jsonb))"),
                            {"a": aid, "t": tenant, "s": f"koruma-{aid.hex[:8]}", "d": json.dumps(draft)})
            if published:
                await s.execute(text(
                    "INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, collection_ids, "
                    "fingerprint, note, published_by) VALUES (:t, :a, 1, CAST(:d AS jsonb), '{}', :f, 'n', 'u')"),
                    {"t": tenant, "a": aid, "d": json.dumps({"guard_profile": str(profile_id)}), "f": "c" * 64})
                await s.execute(text("UPDATE assistants SET published_version = 1 WHERE tenant_id = :t AND id = :a"),
                                {"t": tenant, "a": aid})
        self.assistants.append((tenant, aid))

    async def cleanup(self) -> None:
        await self.close()
        if self.fake:
            return
        for tenant in (self.acme, self.globex):
            async with tenant_session(self.sessions, tenant) as s:
                await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = ANY(:a)"),
                                {"t": tenant, "a": [a for t, a in self.assistants if t == tenant]})
                await s.execute(text("DELETE FROM guard_profiles WHERE tenant_id = :t"), {"t": tenant})
                await s.execute(text("DELETE FROM guard_floors WHERE tenant_id = :t"), {"t": tenant})
                await s.execute(text("DELETE FROM guard_activity WHERE tenant_id = :t"), {"t": tenant})


@pytest.fixture(params=["sahte", "postgres"])
def guard_side(request) -> GuardSide:
    if request.param == "sahte":
        store = GuardStore()
        return GuardSide("sahte", fake_scope(store, DEFAULTS), uuid4(), uuid4(), store=store)
    acme, globex = request.getfixturevalue("contract_tenants")
    sessions = async_sessionmaker(request.getfixturevalue("app_engine"), expire_on_commit=False)
    state = SimpleNamespace(sessions=sessions, limit_defaults=DEFAULTS, jobs_client=None)
    return GuardSide("postgres", tenant_scope(state), acme["tenant"], globex["tenant"], sessions=sessions)


@pytest.fixture
async def guard(guard_side):
    await guard_side.cleanup()                                    # önceki testin izi kalmasın
    try:
        yield guard_side
    finally:
        await guard_side.cleanup()
