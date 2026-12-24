"""docgen sözleşme testlerinin kapsamı (ANAYASA §9): aynı test sahte kapsama (`tests/contracts/docgen/fakes.py`) ve
gerçek kapsama (portal-api'nin docgen bağlaması `docgen_scope`; gerçek Postgres, RLS) karşı koşar. Postgres tarafında
sözleşme kurumları (`acme-c`, `globex-c`); testin kurduğu şablonlar ve kurum sunum anahtarı önce ve sonra silinir
(paylaşılan veritabanı).
Kısıtlar testte açık: kurum başına 2 şablon, 4 KB şablon, 64 B logo (`.env` ve `limits.toml` değerine yaslanmaz)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.docgen import docgen_scope
from hisar_core.db import tenant_session
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from tests.contracts.conftest import DEFAULTS
from tests.contracts.docgen.fakes import DocgenStore, FakeTemplateFiles, fake_scope

LIMITS = {**DEFAULTS, Limit.PRESENTATION_TEMPLATES_PER_TENANT: 2, Limit.PRESENTATION_TEMPLATE_MAX_BYTES: 4096,
          Limit.PRESENTATION_LOGO_MAX_BYTES: 64}


@dataclass
class DocgenSide:
    kind: str
    scope: Any
    acme: UUID
    globex: UUID
    files: FakeTemplateFiles
    store: DocgenStore | None = None
    sessions: Any = None

    @property
    def fake(self) -> bool:
        return self.kind == "sahte"

    def actor(self, tenant: UUID | None = None, role: Role = Role.ADMIN) -> Principal:
        return Principal(tenant or self.acme, Actor.USER, f"kc-docgen-{role.value}", role)

    async def audit(self, tenant: UUID, resource: str) -> list[tuple[str, dict]]:
        """Kaynağın denetim kayıtları (eylem, ayrıntı), eskiden yeniye."""
        if self.fake:
            return [(a, d) for t, a, r, d in self.store.audit if t == tenant and r == resource]
        async with tenant_session(self.sessions, tenant) as s:
            rows = await s.execute(text("SELECT action, detail FROM audit_log WHERE tenant_id = :t AND resource = :r "
                                        "ORDER BY id"), {"t": tenant, "r": resource})
            return [(r.action, r.detail or {}) for r in rows]

    async def cleanup(self) -> None:
        if self.fake:
            return
        for tenant in (self.acme, self.globex):
            async with tenant_session(self.sessions, tenant) as s:
                await s.execute(text("DELETE FROM presentation_templates WHERE tenant_id = :t"), {"t": tenant})
                await s.execute(text("DELETE FROM limits WHERE tenant_id = :t AND key = :k"),
                                {"t": tenant, "k": Limit.PRESENTATIONS_ALLOWED.value})


@pytest.fixture(params=["sahte", "postgres"])
def docgen_side(request) -> DocgenSide:
    files = FakeTemplateFiles()
    if request.param == "sahte":
        store = DocgenStore()
        return DocgenSide("sahte", fake_scope(store, LIMITS), uuid4(), uuid4(), files, store=store)
    acme, globex = request.getfixturevalue("contract_tenants")
    sessions = async_sessionmaker(request.getfixturevalue("app_engine"), expire_on_commit=False)
    return DocgenSide("postgres", docgen_scope(sessions, LIMITS), acme["tenant"], globex["tenant"], files,
                      sessions=sessions)


@pytest.fixture
async def docgen(docgen_side):
    await docgen_side.cleanup()                                   # önceki testin izi kalmasın
    try:
        yield docgen_side
    finally:
        await docgen_side.cleanup()
