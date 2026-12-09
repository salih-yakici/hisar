"""Sözleşme testlerinin ortak kapsamı (ANAYASA §9): aynı test sahte kapsama (`FakeWorld`, portal testlerinin bellek
içi dünyası) ve gerçek kapsama (`PgTenantScope`, portalın bileşimi; gerçek Postgres, RLS) karşı koşar.

`scope` fikstürü → `Side(kind, scope, acme, globex)`. Sözleşme testleri kendi iki kurumunu kurar (`acme-c`, `globex-c`;
SON D6): `tests/db`'nin oturum kurumlarına (`tenants`) bağlı değildir, onların bıraktığı durum sözleşme testini
etkilemez. İki kurumun da sahibi `kc-<kısa ad>` (`admin@<kısa ad>.test`), acme'nin bir koleksiyonu (`collection`);
sahte dünyada da aynı kurumlar ve tohum kurulur (tests/fixtures/db.py). Kurumun kısa adı, sahibinin öznesi ve
e-postası testte sabit değil `slug()`, `subject()`, `email()` ile okunur; `actor()`'ün varsayılan öznesi
sabittir (`kc-acme`), kurum sahibi gereken test öznesini `subject()` ile verir. Kuyruğa giren işler (`queued`): sahte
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
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.guard.adapters.pg_tables import PgGuardTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import Collection
from modules.marketplace.adapters.pg_tables import PgMarketplaceTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.voice.adapters.pg_tables import PgVoiceTables
from tests.fixtures.db import _seed_tenant

DEFAULTS = load_defaults(get_settings().limits_file)
SLUGS = ("acme-c", "globex-c")         # sözleşme kurumları; tests/db kurumlarıyla (acme, globex) çakışmaz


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
    slugs: dict[UUID, str] = field(default_factory=dict)    # kurum → kısa ad
    dbos: RecordingDbos = field(default_factory=RecordingDbos)

    @property
    def fake(self) -> bool:
        return self.kind == "sahte"

    def slug(self, tenant: UUID | None = None) -> str:
        """Kurumun kısa adı; varsayılan acme."""
        return self.slugs[tenant or self.acme]

    def subject(self, tenant: UUID | None = None) -> str:
        """Kurum sahibinin öznesi (`kc-<kısa ad>`); varsayılan acme."""
        return f"kc-{self.slug(tenant)}"

    def email(self, tenant: UUID | None = None) -> str:
        """Kurum sahibinin e-postası (`admin@<kısa ad>.test`); varsayılan acme."""
        return f"admin@{self.slug(tenant)}.test"

    def actor(self, tenant: UUID | None = None, role: Role = Role.OWNER, subject: str | None = None,
              groups: tuple[str, ...] = ()) -> Principal:
        """Kurumun kişisi; varsayılan özne sabit `kc-acme` / `kc-globex` (Postgres tarafında kurumda böyle bir kişi
        yoktur; kurumun gerçek sahibi gerekiyorsa `subject=self.subject()`)."""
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
    for slug in SLUGS:
        t = world.add_tenant(slug)
        world.add_user(t, f"kc-{slug}", Role.OWNER, email=f"admin@{slug}.test")
        ids.append(t.id)
    collection = uuid4()
    world.collections[collection] = Collection(collection, ids[0], "Belgeler", None, (), datetime.now(UTC),
                                               datetime.now(UTC))
    return Side("sahte", world, ids[0], ids[1], world=world, collection=collection, slugs=dict(zip(ids, SLUGS, strict=True)))


def pg_scope(app_engine, jobs_client: Any = None) -> tuple[PgTenantScope, async_sessionmaker]:
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    return PgTenantScope(sessions, DEFAULTS, jobs_client, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency,
                         harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables,
                         studio=PgStudioTables, conversations=PgConversationsTables, evals=PgEvalStore,
                         marketplace=PgMarketplaceTables, voice=PgVoiceTables, guard=PgGuardTables), sessions


@pytest.fixture(scope="session")
async def contract_tenants(owner_engine) -> tuple[dict, dict]:
    """Sözleşme testlerinin iki Postgres kurumu (oturumda bir kez; `tests/db` ile aynı tohum, ayrı kurum)."""
    sessions = async_sessionmaker(owner_engine)
    acme, globex = SLUGS
    return await _seed_tenant(sessions, acme), await _seed_tenant(sessions, globex)


def pg_side(request) -> Side:
    """Gerçek kapsam: sözleşme kurumları (`contract_tenants`) ve kaydedici DBOS istemcisiyle `PgTenantScope`."""
    acme, globex = request.getfixturevalue("contract_tenants")
    dbos = RecordingDbos()
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"), dbos)
    return Side("postgres", pg, acme["tenant"], globex["tenant"], sessions=sessions, collection=acme["collection"],
                dbos=dbos, slugs=dict(zip((acme["tenant"], globex["tenant"]), SLUGS, strict=True)))


@pytest.fixture(params=["sahte", "postgres"])
def scope(request) -> Side:
    return fake_side() if request.param == "sahte" else pg_side(request)
