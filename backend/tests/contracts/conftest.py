"""Sözleşme testlerinin ortak kapsamı (ANAYASA §9): aynı test sahte kapsama (`FakeWorld`, portal testlerinin bellek
içi dünyası) ve gerçek kapsama (`PgTenantScope`, portalın bileşimi; gerçek Postgres, RLS) karşı koşar.

`scope` fikstürü → `Side(kind, scope, acme, globex)`. İki kurumun da sahibi `kc-<kısa ad>`; sahte dünyada da aynı
tohum kurulur (tests/fixtures/db.py). Kapsamdan açılan birimde modüllerin depoları aynı adla bulunur
(`uow.users`, `uow.tenants`, `uow.assistants`, ...): sağlayıcı tarafı depo sözleşmeleri böyle karşılaştırılır.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.identity import Role
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.marketplace.adapters.pg_tables import PgMarketplaceTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.voice.adapters.pg_tables import PgVoiceTables

DEFAULTS = load_defaults(get_settings().limits_file)


@dataclass
class Side:
    kind: str                    # "sahte" | "postgres"
    scope: Any                   # TenantScope: `async with scope(tenant) as uow`
    acme: UUID
    globex: UUID
    world: Any = None            # sahte dünya (yalnızca sahte tarafta)
    sessions: Any = None         # oturum fabrikası (yalnızca Postgres tarafında)

    @property
    def fake(self) -> bool:
        return self.kind == "sahte"


def fake_side() -> Side:
    from tests.portal_api.fakes import FakeWorld

    world = FakeWorld()
    ids = []
    for slug in ("acme", "globex"):
        t = world.add_tenant(slug)
        world.add_user(t, f"kc-{slug}", Role.OWNER, email=f"admin@{slug}.test")
        ids.append(t.id)
    return Side("sahte", world, ids[0], ids[1], world=world)


def pg_scope(app_engine) -> tuple[PgTenantScope, async_sessionmaker]:
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    return PgTenantScope(sessions, DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency,
                         harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables,
                         studio=PgStudioTables, conversations=PgConversationsTables, evals=PgEvalStore,
                         marketplace=PgMarketplaceTables, voice=PgVoiceTables), sessions


@pytest.fixture(params=["sahte", "postgres"])
def scope(request) -> Side:
    if request.param == "sahte":
        return fake_side()
    tenants = request.getfixturevalue("tenants")
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"))
    return Side("postgres", pg, tenants["acme"]["tenant"], tenants["globex"]["tenant"], sessions=sessions)
