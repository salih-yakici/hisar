"""ADR-052 gerçek SQL: değişiklik isteği yaz / oku, hedef başına tek bekleyen, süre dolunca düşer, isteyen onaylayamaz
(CHECK), yayın kurallarında dört göz bayrakları, kiracı ayrımı."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from portal_api.domain.change_requests import Proposal
from portal_api.repositories.change_requests import PgChangeRequestRepository
from portal_api.repositories.publish_rules import PgPublishRulesRepository

P = Proposal("assistant_publish", "a-1", "İK", {"assistant_id": "a-1"}, "fp", [{"field": "x", "before": "1",
                                                                               "after": "2"}], "not")


async def test_requests_unique_pending_expiry_and_isolation(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    later = datetime.now(UTC) + timedelta(days=7)
    async with tenant_session(sessions, acme) as s:
        repo = PgChangeRequestRepository(s, acme)
        r = await repo.create(P, "u-1", "u1@x", later)
        assert r.status == "pending" and r.summary[0]["field"] == "x" and r.payload == {"assistant_id": "a-1"}
        with pytest.raises(AppError) as e:
            await repo.create(P, "u-2", None, later)
        assert e.value.code == "change_request_exists"
        await repo.decide(r.id, "approved", "u-2", None)
        assert (await repo.get(r.id)).status == "approved"
        again = await repo.create(P, "u-1", None, datetime.now(UTC) - timedelta(seconds=1))   # karar sonrası yeni
        assert (await repo.get(again.id)).status == "expired"                                # süresi geçti
        assert {again.id, r.id} <= {x.id for x in await repo.list(pending=False)}
    async with tenant_session(sessions, acme) as s:
        bad = await PgChangeRequestRepository(s, acme).create(
            Proposal("skill_publish", "s", "S", {}, "f"), "u-1", None, later)
        with pytest.raises(DBAPIError):
            async with s.begin_nested():
                await s.execute(text("UPDATE change_requests SET status = 'approved', decided_by = 'u-1' "
                                     "WHERE tenant_id = :t AND id = :i"), {"t": acme, "i": bad.id})
    async with tenant_session(sessions, globex) as s:
        assert await PgChangeRequestRepository(s, globex).get(r.id) is None


async def test_publish_rules_flags_round_trip(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgPublishRulesRepository(s, acme)
        await repo.save(70, True, "u-1", {"four_eyes_publish": True, "four_eyes_rules": True})
        rules = await repo.get()
        assert rules.four_eyes_publish and rules.four_eyes_rules and not rules.four_eyes_write
        assert rules.four_eyes_any and rules.min_eval_score == 70
        await repo.save(None, False, "u-1")
