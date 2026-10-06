"""1. tur Ö4 (göç 0016): hisar_app kendi kurum satırını silemez, onaysız açamaz, takım/kimlik bağını sonradan
değiştiremez; operatör akışının gerçek yazmaları (başvuru, geçişler, kurulum, kısa ad bırakma) çalışır."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session


@pytest.fixture
def app(app_engine):
    return async_sessionmaker(app_engine, expire_on_commit=False)


async def _run(sessions, tid, sql, **params):
    async with tenant_session(sessions, tid) as s:
        return (await s.execute(text(sql), {"t": tid, **params})).rowcount


async def _denied(sessions, tid, sql, **params):
    with pytest.raises(DBAPIError) as e:
        await _run(sessions, tid, sql, **params)
    assert "permission denied" in str(e.value) or "tenants:" in str(e.value), str(e.value)


async def _signup(app) -> uuid.UUID:
    tid = uuid.uuid4()
    await _run(app, tid, "INSERT INTO tenants (id, name, slug, requested_by) VALUES (:t, 'Ö4 AŞ', :s, :r)",
               s=f"o4-{str(tid)[:8]}", r=f"kc-o4-{tid}")
    return tid


async def test_signup_insert_cannot_choose_status_or_bindings(app):
    tid = uuid.uuid4()
    await _denied(app, tid, "INSERT INTO tenants (id, name, slug, status) VALUES (:t, 'x', :s, 'active')",
                  s=f"x-{str(tid)[:8]}")
    await _denied(app, tid, "INSERT INTO tenants (id, name, slug, litellm_team_id) VALUES (:t, 'x', :s, 'takim')",
                  s=f"x-{str(tid)[:8]}")
    await _signup(app)


async def test_operator_flow_writes_still_work(app):
    tid = await _signup(app)
    assert await _run(app, tid, "UPDATE tenants SET status = 'provisioning' WHERE id = :t") == 1
    assert await _run(app, tid, "UPDATE tenants SET idp_org_id = 'org-o4', litellm_team_id = :m WHERE id = :t",
                      m=f"team-{tid}") == 1
    for to in ("active", "suspended", "active"):
        assert await _run(app, tid, "UPDATE tenants SET status = :to WHERE id = :t", to=to) == 1
    rejected = await _signup(app)
    await _run(app, rejected, "UPDATE tenants SET status = 'rejected' WHERE id = :t")
    assert await _run(app, rejected, "UPDATE tenants SET slug = slug || '~reddedildi~abcd1234' WHERE id = :t") == 1


async def test_app_cannot_delete_skip_approval_or_rebind(app):
    tid = await _signup(app)
    await _denied(app, tid, "DELETE FROM tenants WHERE id = :t")
    await _denied(app, tid, "UPDATE tenants SET status = 'active' WHERE id = :t")              # onaysız açma
    await _denied(app, tid, "UPDATE tenants SET name = 'başka' WHERE id = :t")                 # sütun yetkisi yok
    await _denied(app, tid, "UPDATE tenants SET slug = 'acme-taklit' WHERE id = :t")
    await _run(app, tid, "UPDATE tenants SET status = 'provisioning' WHERE id = :t")
    await _run(app, tid, "UPDATE tenants SET litellm_team_id = :m WHERE id = :t", m=f"team-{tid}")
    await _run(app, tid, "UPDATE tenants SET status = 'active' WHERE id = :t")
    await _denied(app, tid, "UPDATE tenants SET litellm_team_id = 'baska-takim' WHERE id = :t")   # etkin kurumda
    await _denied(app, tid, "UPDATE tenants SET status = 'pending_approval' WHERE id = :t")
