"""DYS 2a: kurumun araç sınırları (`TOOL_GROUPS`, ADR-076 eki): aralık `TENANT_BOUNDS`; aynı aracın sınırı toplamı
geçemez (yazma ve varsayılana dönüş, 0 = sınırsız iken uygulanmaz); reddedilen istek değer ve `limit.changed`
bırakmaz; kural öteki gruplarda yok. Uç okuma iznini kendisi sorar (K1)."""
import pytest

from apps.portal_api.api.harness.tool_limits import tool_limits
from apps.portal_api.wiring.tasks import get_tool_limits
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.domain.task_limits import USAGE_GROUPS
from modules.harness.services.task_limits import TaskLimitsService
from tests.contracts.world import FakeWorld

TOTAL, EACH = Limit.AGENT_TOOL_CALLS_PER_RUN, Limit.AGENT_CALLS_PER_TOOL


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def svc(world):
    return get_tool_limits(world)


def person(tenant, role=Role.OWNER, *perms):
    return Principal(tenant.id, Actor.USER, "u-sahip", role, permissions=frozenset(perms) if perms else None)


async def operator_sets(world, tenant, limit, *values):
    for value in values:
        async with world(tenant.id) as uow:
            await uow.limits.change(tenant.id, limit, value, "operator:ops@host", "pilot")


async def state(world, tenant):
    async with world(tenant.id) as uow:
        overrides = await uow.limits.overrides(tenant.id)
    return overrides, [d for tid, action, _, d in world.audit if action == "limit.changed" and tid == tenant.id]


async def refused(call):
    with pytest.raises(AppError) as exc:
        await call
    return exc.value.code, exc.value.status


async def test_view_shows_the_tenant_range_and_who_set_the_value(world, svc):
    t = world.add_tenant("acme")
    await operator_sets(world, t, TOTAL, 0)
    await svc.change(person(t), EACH, 12, None)
    rows, autonomous = await svc.view(person(t))
    assert [(r.key, r.value, r.min, r.max, r.editable, r.set_by) for r in rows] == [
        ("agent_tool_calls_per_run", 0, 5, 100, True, "operator"),
        ("agent_calls_per_tool", 12, 2, 50, True, "tenant")]
    assert autonomous == 0
    assert not any(r.editable for r in (await svc.view(person(t, Role.ADMIN)))[0])


@pytest.mark.parametrize(("key", "value"), [(TOTAL, 0), (TOTAL, 4), (TOTAL, 101), (EACH, 0), (EACH, 1), (EACH, 51)])
async def test_tenant_cannot_leave_its_range(world, svc, key, value):
    t = world.add_tenant("acme")
    await operator_sets(world, t, TOTAL if key is EACH else EACH, 0)          # sıra kuralı araya girmesin
    before = await state(world, t)
    assert await refused(svc.change(person(t), key, value, None)) == ("limit_invalid_value", 400)
    assert await state(world, t) == before


async def test_one_tool_cannot_exceed_the_total_in_either_direction(world, svc):
    t = world.add_tenant("acme")
    owner = person(t)
    await svc.change(owner, TOTAL, 20, None)
    await svc.change(owner, EACH, 20, None)                                   # eşit olabilir
    before = await state(world, t)
    assert await refused(svc.change(owner, EACH, 21, None)) == ("limit_invalid_value", 400)
    assert await refused(svc.change(owner, TOTAL, 19, None)) == ("limit_invalid_value", 400)
    assert await state(world, t) == before
    await svc.change(owner, TOTAL, 21, None)
    await svc.change(owner, EACH, 21, None)


async def test_reset_cannot_break_the_order_either(world, svc):
    t = world.add_tenant("acme")
    owner = person(t)
    async with world(t.id) as uow:
        total, each = uow.limits.default(TOTAL), uow.limits.default(EACH)
    await svc.change(owner, TOTAL, total + 10, None)
    await svc.change(owner, EACH, total + 1, None)
    before = await state(world, t)
    assert await refused(svc.reset(owner, TOTAL, None)) == ("limit_invalid_value", 400)
    assert await state(world, t) == before
    await svc.reset(owner, EACH, None)                                        # önce aynı aracınki, sonra toplam
    await svc.change(owner, EACH, each - 1, None)
    await svc.change(owner, TOTAL, each - 1, None)
    before = await state(world, t)
    assert await refused(svc.reset(owner, EACH, None)) == ("limit_invalid_value", 400)
    assert await state(world, t) == before
    await svc.reset(owner, TOTAL, None)
    await svc.reset(owner, EACH, None)
    assert (await state(world, t))[0] == {}


async def test_unlimited_from_the_operator_switches_the_order_rule_off(world, svc):
    t, other = world.add_tenant("acme"), world.add_tenant("globex")
    await operator_sets(world, t, TOTAL, 0)
    await svc.change(person(t), EACH, 50, None)
    await operator_sets(world, other, EACH, 0)
    await svc.change(person(other), TOTAL, 5, None)
    assert (await state(world, t))[0] == {TOTAL: 0, EACH: 50}                 # öteki kurumun değeri değişmedi
    assert (await state(world, other))[0] == {EACH: 0, TOTAL: 5}


async def test_operator_value_is_not_reset_and_other_keys_are_refused(world, svc):
    t = world.add_tenant("acme")
    await operator_sets(world, t, EACH, 5)
    assert await refused(svc.reset(person(t), EACH, None)) == ("forbidden", 403)
    assert await refused(svc.change(person(t), Limit.AGENT_MAX_TURNS, 9, None)) == ("forbidden", 403)
    assert await refused(svc.change(person(t), "yok", 9, None)) == ("not_found", 404)
    assert await refused(svc.change(person(t, Role.ADMIN), EACH, 4, None)) == ("forbidden", 403)
    for others in (TaskLimitsService(world), TaskLimitsService(world, USAGE_GROUPS, (), count_autonomous=False)):
        assert await refused(others.change(person(t), EACH, 4, None)) == ("forbidden", 403)


async def test_change_is_audited_with_the_tenant_trace(world, svc):
    t = world.add_tenant("acme")
    await svc.change(person(t), TOTAL, 40, " deneme ")
    entry = (await state(world, t))[1][-1]
    assert (entry["by"], entry["reason"], entry["new"]) == ("kurum:u-sahip", "deneme", 40)


async def test_endpoint_itself_asks_for_the_read_permission(world, svc):
    """Erişim haritasından ayrı: ucun kendisi `studio.assistants.manage` ister (K1)."""
    t = world.add_tenant("acme")
    for denied in (person(t, Role.MEMBER), person(t, Role.MEMBER, Perm.TASK_LIMITS.value)):
        assert await refused(tool_limits(denied, svc)) == ("forbidden", 403)
    rows = await tool_limits(person(t, Role.MEMBER, Perm.ASSISTANTS_MANAGE.value), svc)
    assert [(r.key, r.editable) for r in rows] == [(TOTAL.value, False), (EACH.value, False)]
