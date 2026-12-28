"""Yan yana koşunun taban kolu gerçek Postgres'te (göç 0135, IAK): bileşik FK başka kurumun koşusunu reddeder, bir
kolun tek tabanı olur, kurum silinince iki satır birlikte gider; göç veri kaybetmeden geri alınıp yeniden kurulur."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.evaluation.contract import EvalCase, RunActor
from tests.db.test_projects import pair, superuser_engine  # noqa: F401  (iki taze kurum, aynı fikstür)
from tests.fixtures.db import _alembic, restore_head

ACTOR = RunActor("kc-1", "owner", ())


async def _run(s, tenant, assistant, base_for=None):
    return await PgEvalStore(s, tenant).create_run(assistant, ACTOR, [EvalCase("S?", "x")], None,
                                                      base_for_run_id=base_for)


async def test_link_is_tenant_bound_and_unique(superuser_engine, app_sessions, pair):  # noqa: F811
    (a, (assistant, _)), (b, _) = pair
    async with tenant_session(app_sessions, a) as s:
        form = await _run(s, a, assistant)
        base = await _run(s, a, assistant, form)
    async with tenant_session(app_sessions, b) as s:
        foreign = await _run(s, b, assistant)
    link = text("UPDATE eval_runs SET base_for_run_id = :to WHERE id = :id")
    for run, to in ((foreign, form), (form, form)):                     # RLS'i atlayan rolle: kısıtın kendisi
        with pytest.raises(IntegrityError):
            async with superuser_engine.begin() as conn:
                await conn.execute(link, {"id": run, "to": to})
    with pytest.raises(IntegrityError):                                 # ikinci taban
        async with tenant_session(app_sessions, a) as s:
            await _run(s, a, assistant, form)
    with pytest.raises(IntegrityError):                                 # yalnız formun kolu silinemez
        async with tenant_session(app_sessions, a) as s:
            await s.execute(text("DELETE FROM eval_runs WHERE id = :i"), {"i": form})
    async with superuser_engine.begin() as conn:                        # kurum silme: iki kol aynı komutla
        await conn.execute(text("DELETE FROM tenants WHERE id = :t"), {"t": a})
        assert (await conn.execute(text("SELECT count(*) FROM eval_runs WHERE id = ANY(:i)"),
                                   {"i": [form, base]})).scalar() == 0


async def test_migration_round_trip_keeps_runs(migrated, superuser_engine, app_sessions, pair, tenants):  # noqa: F811
    (a, (assistant, _)), _ = pair
    async with tenant_session(app_sessions, a) as s:
        form = await _run(s, a, assistant)
        base = await _run(s, a, assistant, form)
    count = text("SELECT count(*) FROM eval_runs WHERE id = ANY(:i)")
    column = text("SELECT count(*) FROM information_schema.columns WHERE table_name = 'eval_runs' "
                  "AND column_name = 'base_for_run_id'")
    try:
        _alembic(migrated, "downgrade", "0134")
        async with superuser_engine.begin() as conn:
            assert (await conn.execute(column)).scalar() == 0
            assert (await conn.execute(count, {"i": [form, base]})).scalar() == 2
    finally:
        await restore_head(migrated, async_sessionmaker(superuser_engine), tenants)
    async with tenant_session(app_sessions, a) as s:
        assert (await PgEvalStore(s, a).run(base)).base_for_run_id is None
        assert await _run(s, a, assistant, form)
