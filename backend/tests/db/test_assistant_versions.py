"""Asistan sürümleri (göç 0036, ADR-043): yayın kaydı değişmez — güncellenemez, tek başına silinemez; asistanla
birlikte (CASCADE) gider. RLS kurumları ayırır."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from hisar_core.db import tenant_session


async def test_versions_are_immutable_but_go_with_their_assistant(app_sessions, tenants):
    acme = tenants["acme"]
    t, a = acme["tenant"], acme["assistant"]
    with pytest.raises(DBAPIError, match="değiştirilemez"):
        async with tenant_session(app_sessions, t) as s:
            await s.execute(text("UPDATE assistant_versions SET note = 'x' WHERE tenant_id = :t AND assistant_id = :a"),
                            {"t": t, "a": a})
    with pytest.raises(DBAPIError, match="değiştirilemez"):
        async with tenant_session(app_sessions, t) as s:
            await s.execute(text("DELETE FROM assistant_versions WHERE tenant_id = :t AND assistant_id = :a"),
                            {"t": t, "a": a})

    other = uuid.uuid4()
    async with tenant_session(app_sessions, t) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:id, :t, 'gecici', 'Geçici', '{}'::jsonb)"), {"id": other, "t": t})
        await s.execute(text("INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, "
                             "collection_ids, fingerprint, note, published_by) "
                             "VALUES (:t, :a, 1, '{}'::jsonb, '{}', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'n', 'u')"), {"t": t, "a": other})
    async with tenant_session(app_sessions, t) as s:
        await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a"), {"t": t, "a": other})
    async with tenant_session(app_sessions, t) as s:
        left = (await s.execute(text("SELECT count(*) FROM assistant_versions WHERE tenant_id = :t "
                                     "AND assistant_id = :a"), {"t": t, "a": other})).scalar()
    assert left == 0                                                           # asistan silinince sürümleri de


async def test_version_cannot_be_written_for_other_tenant(app_sessions, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    with pytest.raises(DBAPIError):
        async with tenant_session(app_sessions, acme["tenant"]) as s:
            await s.execute(text("INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, "
                                 "collection_ids, fingerprint, note, published_by) "
                                 "VALUES (:t, :a, 9, '{}'::jsonb, '{}', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'n', 'u')"),
                            {"t": globex["tenant"], "a": globex["assistant"]})
