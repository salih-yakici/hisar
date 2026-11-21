"""EG: `PgAuditLog.history` gerçek Postgres'te — olay süzgeci, kişi (kayıt ya da ayrıntı), rol / grup (kayıt ya da
`via`), tarih, imleç; RLS başka kurumun kaydını göstermez."""
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.domain.access_history import HISTORY_ACTIONS


async def test_history_filters_and_rls(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions, person = async_sessionmaker(app_engine), uuid.uuid4()
    async with tenant_session(sessions, acme) as s:
        log = PgAuditLog(s, acme)
        await log.append("role.created", "rol:k-tasarim", {"by": "x"})
        await log.append("role.granted", "rol:k-tasarim", {"by": "x", "user": str(person)})
        await log.append("user.access_changed", str(person), {"cause": "role.granted", "via": "rol:k-tasarim"})
        await log.append("group.member_added", "finans", {"by": "x", "user": str(uuid.uuid4())})
        await log.append("api_key.created", None, {"by": "x"})
    async with tenant_session(sessions, globex) as s:
        await PgAuditLog(s, globex).append("role.created", "rol:k-tasarim", {"by": "y"})
    async with tenant_session(sessions, acme) as s:
        log = PgAuditLog(s, acme)
        every = await log.history(HISTORY_ACTIONS)
        assert [r.action for r in every] == ["group.member_added", "user.access_changed", "role.granted",
                                             "role.created"]                      # api_key yok, globex yok
        assert {r.action for r in await log.history(HISTORY_ACTIONS, user=person)} == {
            "role.granted", "user.access_changed"}
        assert len(await log.history(HISTORY_ACTIONS, names=("rol:k-tasarim",))) == 3
        assert [r.action for r in await log.history(HISTORY_ACTIONS, names=("finans",))] == ["group.member_added"]
        page = await log.history(HISTORY_ACTIONS, limit=2)
        assert [r.id for r in await log.history(HISTORY_ACTIONS, before=page[-1].id)] == [every[2].id, every[3].id]
        assert await log.history(HISTORY_ACTIONS, since=datetime.now(UTC) + timedelta(hours=1)) == []
        assert every[1].detail["cause"] == "role.granted"
