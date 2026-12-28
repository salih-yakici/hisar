"""limits tablosu gerçek Postgres'te: kiracı izolasyonu ve denetim kaydı."""
from sqlalchemy import text

from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.limits import Limit, LimitsService, load_defaults
from hisar_core.limits.pg_store import PgLimitStore

DEFAULTS = load_defaults(get_settings().limits_file)


async def _get(sessions, tenant_id, limit):
    async with tenant_session(sessions, tenant_id) as s:
        return await LimitsService(DEFAULTS, PgLimitStore(s)).get(tenant_id, limit)


async def test_override_is_isolated_and_audited(app_sessions, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    async with tenant_session(app_sessions, acme) as s:
        await LimitsService(DEFAULTS, PgLimitStore(s)).change(
            acme, Limit.REQUEST_OUTPUT_TOKENS, 4000, "test", "pilot sözleşmesi"
        )

    assert await _get(app_sessions, acme, Limit.REQUEST_OUTPUT_TOKENS) == 4000
    assert await _get(app_sessions, globex, Limit.REQUEST_OUTPUT_TOKENS) == 8000

    async with tenant_session(app_sessions, acme) as s:
        detail = (await s.execute(text(
            "SELECT detail FROM audit_log WHERE action = 'limit.changed' AND resource = :k"
        ), {"k": "request_output_tokens"})).scalar_one()
    assert detail == {"old": 8000, "new": 4000, "by": "test", "reason": "pilot sözleşmesi"}

    # globex, acme'nin satırını da kaydını da göremez
    async with tenant_session(app_sessions, globex) as s:
        assert (await s.execute(text("SELECT count(*) FROM limits"))).scalar() == 0
        assert (await s.execute(text(
            "SELECT count(*) FROM audit_log WHERE action = 'limit.changed'"
        ))).scalar() == 0


async def test_upsert_keeps_single_row(app_sessions, tenants):
    acme = tenants["acme"]["tenant"]
    async with tenant_session(app_sessions, acme) as s:
        svc = LimitsService(DEFAULTS, PgLimitStore(s))
        await svc.change(acme, Limit.AGENT_MAX_TURNS, 6, "test", "a")
        await svc.change(acme, Limit.AGENT_MAX_TURNS, 5, "test", "b")
        n = (await s.execute(text("SELECT count(*) FROM limits WHERE key = 'agent_max_turns'"))).scalar()
    assert n == 1
    assert await _get(app_sessions, acme, Limit.AGENT_MAX_TURNS) == 5


async def test_override_of_a_removed_key_is_ignored(app_sessions, tenants):
    """Katalogdan kalkan anahtarın kurum değeri (AHD 22d, `retrieval_router_timeout_s`) okumayı bozmaz: göç gerekmez."""
    acme = tenants["acme"]["tenant"]
    async with tenant_session(app_sessions, acme) as s:
        await s.execute(text("INSERT INTO limits (tenant_id, key, value, updated_by) VALUES "
                             "(:t, 'retrieval_router_timeout_s', 9, 'test')"), {"t": acme})
        await LimitsService(DEFAULTS, PgLimitStore(s)).change(acme, Limit.CONTEXT_CHUNKS, 5, "test", "a")
        overrides = await PgLimitStore(s).overrides(acme)
    assert overrides[Limit.CONTEXT_CHUNKS] == 5 and "retrieval_router_timeout_s" not in {k.value for k in overrides}
