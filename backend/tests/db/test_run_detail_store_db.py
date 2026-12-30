"""Koşu ayrıntısının yazılması ve silinmesi (KAY K9): kişi çıkarma ile yazma hangi sırada gelirse gelsin ayrıntı
kalmaz; saklama süresi kurumun kararıdır. Gerçek Postgres, uygulama rolü; yalnız kendi koşuları."""
import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.limits import Limit
from modules.harness.adapters.pg_run_details import PgRunDetails
from modules.harness.domain.run_detail import RunDetailStoreError
from modules.harness.workflows import events
from modules.harness.workflows.retention import HarnessRetention, PgHarnessRetention, PgHarnessRetentionScope
from modules.platform.adapters.pg_users import PgUserRepository
from tests.db.test_run_details_db import new_run, sessions, stored  # noqa: F401 — `sessions` fikstür

STEPS = [{"id": "c1", "inputs": [{"name": "jql", "text": "Türkçe metin", "state": "full"}]}]


@pytest.fixture
async def person(sessions, owner_engine, tenants):  # noqa: F811
    acme, subject = tenants["acme"]["tenant"], f"u-{uuid.uuid4().hex}"
    owner = async_sessionmaker(owner_engine)
    async with tenant_session(owner, acme) as s:
        await s.execute(text("INSERT INTO users (tenant_id, idp_subject, email, role) VALUES (:t, :s, :e, 'member')"),
                        {"t": acme, "s": subject, "e": f"{subject}@acme.test"})
    yield subject
    async with tenant_session(owner, acme) as s:
        await s.execute(text("DELETE FROM users WHERE tenant_id = :t AND idp_subject = :s"), {"t": acme, "s": subject})


async def test_detail_is_written_for_a_member_only(sessions, tenants, person):  # noqa: F811
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    store = PgRunDetails(sessions, PgUserRepository)
    ours = await new_run(sessions, acme, user_subject=person)
    assert await store.save(acme, ours, STEPS, truncated=True)
    async with tenant_session(sessions, acme) as s:
        row = (await s.execute(text("SELECT steps, truncated FROM run_details WHERE run_id = :r"), {"r": ours})).one()
    assert (row.steps, row.truncated) == (STEPS, True)
    stranger, nobody = (await new_run(sessions, acme, user_subject="u-yabanci"), await new_run(sessions, acme))
    for tenant, run in ((acme, stranger), (acme, nobody), (acme, uuid.uuid4()), (globex, ours)):
        assert not await store.save(tenant, run, STEPS, truncated=False)
    assert not {stranger, nobody} & await stored(sessions, acme)


async def test_recovered_run_keeps_the_first_record(sessions, tenants, person):  # noqa: F811
    """Süreç yazdıktan sonra düştü, kurtarılan koşu yeniden yazıyor: hata değil, ilk kayıt durur."""
    acme, store = tenants["acme"]["tenant"], PgRunDetails(sessions, PgUserRepository)
    run = await new_run(sessions, acme, user_subject=person)
    assert await store.save(acme, run, STEPS, truncated=False)
    assert await store.save(acme, run, [], truncated=True)
    async with tenant_session(sessions, acme) as s:
        row = (await s.execute(text("SELECT steps, truncated FROM run_details WHERE run_id = :r"), {"r": run})).one()
    assert (row.steps, row.truncated) == (STEPS, False)


async def test_store_error_has_no_content(sessions, tenants, person):  # noqa: F811
    acme, store = tenants["acme"]["tenant"], PgRunDetails(sessions, PgUserRepository)
    run = await new_run(sessions, acme, user_subject=person)
    with pytest.raises(RunDetailStoreError) as info:                                   # jsonb NUL almaz
        await store.save(acme, run, [{"id": "c1", "output": {"text": "gizli\x00", "state": "full"}}], truncated=False)
    assert "gizli" not in repr(info.value) and info.value.__context__ is None and info.value.__cause__ is None


@pytest.mark.parametrize("first", ["write", "removal"])
async def test_removed_person_leaves_no_detail_in_either_order(sessions, tenants, person, first, monkeypatch):  # noqa: F811
    """Silme işinin gövdesi aynı yalıtım düzeyinde (READ COMMITTED). İlki satır kilidini tutarken ikincisi başlar ve bekler; sonunda ayrıntı yok, koşunun özeti kalır."""
    acme = tenants["acme"]["tenant"]
    run = await new_run(sessions, acme, user_subject=person)
    held, release = asyncio.Event(), asyncio.Event()

    class Members(PgUserRepository):
        async def get_by_subject(self, subject):
            found = await super().get_by_subject(subject)
            if first == "write":
                held.set()
                await release.wait()
            return found

    async def write():
        return await PgRunDetails(sessions, Members).save(acme, run, STEPS, truncated=False)

    async def remove():
        async with tenant_session(sessions, acme) as s:
            monkeypatch.setattr(events, "datasource", SimpleNamespace(session=lambda: s))
            await events._forget_user_memory.__wrapped__(str(acme), person)
            if first == "removal":
                held.set()
                await release.wait()

    one = asyncio.create_task(write() if first == "write" else remove())
    await asyncio.wait_for(held.wait(), 5)
    two = asyncio.create_task(remove() if first == "write" else write())
    await asyncio.sleep(0.2)
    waited = not two.done()                                                            # satır kilidini bekliyor
    release.set()
    done = await asyncio.wait_for(asyncio.gather(one, two), 10)
    assert waited
    assert done[0 if first == "write" else 1] is (first == "write")
    assert run not in await stored(sessions, acme)
    async with tenant_session(sessions, acme) as s:
        assert (await s.execute(text("SELECT user_subject FROM runs WHERE id = :r"), {"r": run})).scalar_one() is None


@pytest.mark.parametrize("days", [7, 30, 90])
async def test_details_expire_after_the_tenants_days(sessions, tenants, days):  # noqa: F811
    acme = tenants["acme"]["tenant"]
    old, fresh = await new_run(sessions, acme), await new_run(sessions, acme)
    async with tenant_session(sessions, acme) as s:
        for run, age in ((old, timedelta(days=days, minutes=1)), (fresh, timedelta(days=days, minutes=-1))):
            await s.execute(text("INSERT INTO run_details (tenant_id, run_id, steps, created_at) "
                                 "VALUES (:t, :r, '[]', :at)"), {"t": acme, "r": run, "at": datetime.now(UTC) - age})
    async with PgHarnessRetentionScope(sessions)(acme) as store:
        await store.purge_run_details(timedelta(days=days))
    left = await stored(sessions, acme)
    assert old not in left and fresh in left
    async with tenant_session(sessions, acme) as s:                                    # özet kalır
        assert (await s.execute(text("SELECT count(*) FROM runs WHERE id = :r"), {"r": old})).scalar() == 1


async def test_retention_job_uses_the_tenants_own_days(sessions, monkeypatch):  # noqa: F811
    seen, tenant = [], uuid.uuid4()

    class Tenants:
        async def tenant_ids(self):
            return [tenant]

    class Limits:
        async def get(self, tenant_id, limit):
            return 45 if limit == Limit.RUN_DETAIL_RETENTION_DAYS else 1

    async def purge(self, older_than):
        seen.append((self._t, older_than))
        return 0
    monkeypatch.setattr(PgHarnessRetention, "purge_run_details", purge)
    await HarnessRetention(sessions, Tenants(), Limits(), 90).run()                    # satırı olmayan kurum
    assert seen == [(tenant, timedelta(days=45))]
