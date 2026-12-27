"""platform onay sözleşmesi (`Approvals`, ANAYASA §9 sözleşme testi; HS adım 2).

Aynı testler sahteye (`FakeApprovals`) ve Postgres uygulamasına (`PgApprovals`) karşı koşar.

Kullanıcı tarafı — studio (asistan yayını, yayın kuralları, skill) ve connections (yazma aracı, araç kuralları)
şuna dayanır:
- bayrak yoksa hepsi kapalı; verilmeyen bayrak korunur; ilk bayrağı açmak iki yönetici ister;
- `propose` isteği bekleyen olarak kaydeder, `PendingApprovalError` döner, diğer yöneticilere (isteyene değil) e-posta işi
  koyar; aynı hedefte ikinci bekleyen istek `change_request_exists`;
- `decide` isteği sonuçlandırır, isteyene e-posta işi koyar; sonuçlanmış istekte `change_request_closed` verir, denetim
  kaydı ve e-posta işi eklemez;
- kiracılar birbirinin isteğini görmez.
"""
import uuid
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.permissions import permissions_for_role
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.contract import Approvals, Notice, PendingApprovalError, Proposal
from tests.contracts.platform.fakes import FakeApprovals


def _proposal() -> Proposal:
    """Her test kendi hedefi: aynı kiracıda başka testlerin isteğiyle çakışmaz (hedef başına tek bekleyen)."""
    return Proposal("assistant_publish", f"a-{uuid.uuid4().hex[:8]}", "İK", {"assistant_id": "a-1"}, "fp",
                    [{"field": "x", "before": "1", "after": "2"}], "not")


class _Jobs:
    def __init__(self):
        self.jobs = []

    async def enqueue(self, job):
        self.jobs.append(job)


class _Audit:
    def __init__(self):
        self.actions = []

    async def append(self, action, resource=None, detail=None, actor_type="system", user_id=None):
        self.actions.append(action)


def _notices(jobs: _Jobs) -> list[tuple[str, str]]:
    return [(j.args[1], j.args[3]) for j in jobs.jobs]


@pytest.fixture(params=["sahte", "postgres"])
async def scope(request, app_engine, owner_engine, tenants):
    """(kiracı) → (Approvals, jobs, audit) üreten kapsam + iki yöneticinin (subject, kullanıcı kimliği)."""
    acme, globex = tenants["acme"], tenants["globex"]
    second = {"id": uuid.uuid4(), "sub": f"kc-ikinci-{uuid.uuid4().hex[:6]}"}
    admins = {acme["tenant"]: [(acme["user"], "kc-acme"), (second["id"], second["sub"])], globex["tenant"]: []}
    if request.param == "sahte":
        state = {}

        @asynccontextmanager
        async def open_(tenant_id, with_second=True):
            jobs, audit = _Jobs(), _Audit()
            people = [(i, s, f"{s}@test") for i, s in admins[tenant_id]][: None if with_second else 1]
            yield FakeApprovals(state, tenant_id, jobs, audit, lambda: people), jobs, audit
    else:
        sessions = async_sessionmaker(app_engine, expire_on_commit=False)

        @asynccontextmanager
        async def open_(tenant_id, with_second=True):
            async with tenant_session(sessions, tenant_id) as s:
                if tenant_id == acme["tenant"]:
                    await s.execute(text("DELETE FROM users WHERE tenant_id = :t AND idp_subject LIKE 'kc-ikinci-%'"),
                                    {"t": tenant_id})
                    if with_second:
                        await s.execute(text("""INSERT INTO users (id, tenant_id, idp_subject, email, role,
                                                                   permissions)
                                                VALUES (:id, :t, :sub, :em, 'admin', :p)"""),
                                        {"id": second["id"], "t": tenant_id, "sub": second["sub"],
                                         "em": f"{second['sub']}@test", "p": sorted(permissions_for_role("admin"))})
                    # Başlangıç: bütün bayraklar kapalı (satır silinmez; başka testlerin tohum verisi)
                    await s.execute(text("UPDATE tenant_approval_rules SET publish = false, write = false, "
                                         "skills = false, rules = false WHERE tenant_id = :t"), {"t": tenant_id})
                jobs, audit = _Jobs(), _Audit()
                yield PgApprovals(s, tenant_id, jobs, audit), jobs, audit
    return open_, acme["tenant"], globex["tenant"], second["sub"]


async def test_rules_default_off_preserve_unset_and_need_two_admins(scope):
    open_, acme, _globex, _second = scope
    async with open_(acme, with_second=False) as (approvals, _jobs, _audit):
        a: Approvals = approvals
        assert not (await a.rules()).any
        with pytest.raises(AppError) as e:
            await a.save_rules({"publish": True}, "kc-acme")
        assert e.value.code == "four_eyes_needs_two_admins"
    async with open_(acme) as (a, _jobs, _audit):
        await a.save_rules({"publish": True, "rules": True}, "kc-acme")
        await a.save_rules({"write": True}, "kc-acme")                       # verilmeyen bayrak korunur
        rules = await a.rules()
        assert (rules.publish, rules.write, rules.skills, rules.rules, rules.changed_by) == (
            True, True, False, True, "kc-acme")


async def test_propose_notifies_other_admins_and_one_pending_per_target(scope):
    open_, acme, globex, second = scope
    async with open_(acme) as (a, jobs, audit):
        p = _proposal()
        pending = await a.propose("kc-acme", p)
        assert isinstance(pending, PendingApprovalError) and pending.request.status == "pending"
        assert pending.request.payload == {"assistant_id": "a-1"} and pending.request.summary[0]["field"] == "x"
        assert [k for k, _ in _notices(jobs)] == [Notice.CHANGE_REQUESTED]          # isteyene değil, diğerine
        assert "change.requested" in audit.actions
        with pytest.raises(AppError) as e:
            await a.propose(second, p)
        assert e.value.code == "change_request_exists"
        assert pending.request.id in [r.id for r in await a.list(pending=True)]
    async with open_(globex) as (other, _jobs, _audit):
        assert await other.get(pending.request.id) is None                         # kiracı ayrımı


async def test_decide_closes_once_and_tells_the_requester(scope):
    open_, acme, _globex, second = scope
    async with open_(acme) as (a, jobs, audit):
        request = (await a.propose("kc-acme", _proposal())).request
        jobs.jobs.clear()
        decided = await a.decide(request.id, "approved", second, None)
        assert (decided.status, decided.decided_by) == ("approved", second)
        assert [k for k, _ in _notices(jobs)] == [Notice.CHANGE_DECIDED]
        assert "change.approved" in audit.actions
        audit.actions.clear()
        jobs.jobs.clear()
        for status in ("rejected", "stale", "approved"):                              # sonuçlanmış: değişmez
            with pytest.raises(AppError) as e:
                await a.decide(request.id, status, second, "geç")
            assert (e.value.code, e.value.status) == ("change_request_closed", 409)
        assert (await a.get(request.id, lock=True)).status == "approved"
        assert not audit.actions and not jobs.jobs
        assert request.id in {r.id for r in await a.list(pending=False)}


async def test_postgres_refuses_self_approval_and_expires_old_requests(app_engine, tenants):
    """Yalnızca gerçek uygulama: veritabanı kuralları (CHECK) ve süre dolumu."""
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        a = PgApprovals(s, acme, _Jobs(), _Audit())
        request = (await a.propose("kc-acme", Proposal("skill_publish", f"s-{uuid.uuid4().hex[:8]}", "S", {}, "f"))).request
        with pytest.raises(Exception):  # noqa: B017 — CHECK ihlali (sürücü hatası)
            async with s.begin_nested():
                await s.execute(text("UPDATE change_requests SET status = 'approved', decided_by = requested_by "
                                     "WHERE tenant_id = :t AND id = :i"), {"t": acme, "i": request.id})
        await s.execute(text("UPDATE change_requests SET expires_at = now() - interval '1 second' "
                             "WHERE tenant_id = :t AND id = :i"), {"t": acme, "i": request.id})
        assert (await a.get(request.id)).status == "expired"
