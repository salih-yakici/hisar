"""Sözleşme testlerinin ortak kapsamı (ANAYASA §9): aynı test sahte kapsama (`FakeWorld`, portal testlerinin bellek
içi dünyası) ve gerçek kapsama (`PgTenantScope`, portalın bileşimi; gerçek Postgres, RLS) karşı koşar.

`scope` fikstürü → `Side(kind, scope, acme, globex)`. İki kurumun da sahibi `kc-<kısa ad>`, acme'nin bir koleksiyonu
(`collection`); sahte dünyada da aynı tohum kurulur (tests/fixtures/db.py). Kuyruğa giren işler (`queued`): sahte
tarafta dünyanın iş listesi, Postgres tarafında `PgTenantScope`'a verilen kaydedici DBOS istemcisi. Kapsamdan açılan birimde modüllerin depoları aynı adla bulunur
(`uow.users`, `uow.tenants`, `uow.assistants`, ...): sağlayıcı tarafı depo sözleşmeleri böyle karşılaştırılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import Collection
from modules.marketplace.adapters.pg_tables import PgMarketplaceTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.voice.adapters.pg_tables import PgVoiceTables

DEFAULTS = load_defaults(get_settings().limits_file)


class RecordingDbos:
    """DBOS istemcisinin yerine (`DbosJobs` yalnızca `enqueue_in_transaction` çağırır): kuyruğa giren işi kaydeder.
    Kayıt işlem geri alınsa da kalır; testler yalnızca başarılı işlemin işlerine bakar. İş akışı → sınıf eşlemesi
    portal-api'ninki (ADR-096)."""

    def __init__(self) -> None:
        self.enqueued: list[tuple[str, tuple]] = []
        self.workflow_classes = WORKFLOW_CLASSES

    def enqueue_in_transaction(self, sync_conn, options, *args) -> None:
        self.enqueued.append((options["workflow_name"], args))


@dataclass
class Side:
    kind: str                    # "sahte" | "postgres"
    scope: Any                   # TenantScope: `async with scope(tenant) as uow`
    acme: UUID
    globex: UUID
    world: Any = None            # sahte dünya (yalnızca sahte tarafta)
    sessions: Any = None         # oturum fabrikası (yalnızca Postgres tarafında)
    collection: UUID | None = None   # acme'nin koleksiyonu
    dbos: RecordingDbos = field(default_factory=RecordingDbos)

    @property
    def fake(self) -> bool:
        return self.kind == "sahte"

    def actor(self, tenant: UUID | None = None, role: Role = Role.OWNER, subject: str | None = None,
              groups: tuple[str, ...] = ()) -> Principal:
        """Kurumun kişisi; varsayılan acme'nin sahibi (`kc-acme`)."""
        tenant = tenant or self.acme
        return Principal(tenant, Actor.USER, subject or ("kc-acme" if tenant == self.acme else "kc-globex"), role,
                         groups)

    def queued(self, workflow: str) -> list[tuple]:
        """Kuyruğa giren işlerin argümanları (iş akışı adına göre)."""
        if self.fake:
            return [tuple(j.args) for j in self.world.jobs if j.workflow == workflow]
        return [args for name, args in self.dbos.enqueued if name == workflow]


def fake_side() -> Side:
    from tests.contracts.world import FakeWorld

    world = FakeWorld()
    ids = []
    for slug in ("acme", "globex"):
        t = world.add_tenant(slug)
        world.add_user(t, f"kc-{slug}", Role.OWNER, email=f"admin@{slug}.test")
        ids.append(t.id)
    collection = uuid4()
    world.collections[collection] = Collection(collection, ids[0], "Belgeler", None, (), datetime.now(UTC),
                                               datetime.now(UTC))
    return Side("sahte", world, ids[0], ids[1], world=world, collection=collection)


def pg_scope(app_engine, jobs_client: Any = None) -> tuple[PgTenantScope, async_sessionmaker]:
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    return PgTenantScope(sessions, DEFAULTS, jobs_client, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency,
                         harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables,
                         studio=PgStudioTables, conversations=PgConversationsTables, evals=PgEvalStore,
                         marketplace=PgMarketplaceTables, voice=PgVoiceTables), sessions


@pytest.fixture(params=["sahte", "postgres"])
def scope(request) -> Side:
    if request.param == "sahte":
        return fake_side()
    tenants = request.getfixturevalue("tenants")
    dbos = RecordingDbos()
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"), dbos)
    return Side("postgres", pg, tenants["acme"]["tenant"], tenants["globex"]["tenant"], sessions=sessions,
                collection=tenants["acme"]["collection"], dbos=dbos)
