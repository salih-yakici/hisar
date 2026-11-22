"""Koruma uzlaştırıcısı (KR): kayıtlı ayar tek kaynak; yüklü olmayan yeniden uygulanır, etkin olmayan kurumun
koruyucusu silinir, uygulamaya rağmen yüklenmeyen gösterge ile sayılır."""
import uuid
from dataclasses import replace
from pathlib import Path

import pytest

from hisar_core.config import INFRA_DIR
from modules.platform.adapters.guardrail_pack import load_pack
from modules.platform.contract import GuardrailSettings, TenantStatus
from modules.platform.services.guardrail_reconciler import GuardrailReconciler
from tests.contracts.platform.fakes import FakeGuardrailGateway
from tests.portal_api.fakes import FakeWorld

PACK = load_pack(Path(INFRA_DIR).parent / "catalog" / "guardrails" / "kvkk.yaml")


def _on():
    return replace(GuardrailSettings.defaults(PACK), enabled=True)


def _tenant(world, slug, status=TenantStatus.ACTIVE, settings=None):
    t = world.add_tenant(slug, status=status)
    world.team_ids[t.id] = f"team-{slug}"
    if settings is not None:
        world.guardrails[t.id] = (settings, None)
    return t


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def gw():
    return FakeGuardrailGateway()


def _reconciler(world, gw, seen):
    return GuardrailReconciler(world, world, gw, PACK, seen.append)


async def test_reapplies_missing_and_leaves_loaded_alone(world, gw):
    a, b = _tenant(world, "a", settings=_on()), _tenant(world, "b", settings=_on())
    await gw.apply(b.id, "b", {"": {"x": 1}, "-sagla": {"y": 1}})          # b zaten yüklü
    gw.applied.pop(a.id, None)
    seen: list[int] = []
    done = await _reconciler(world, gw, seen).run()
    assert (done.applied, done.removed, done.not_loaded) == (1, 0, 0) and seen == [0]
    assert gw.applied[a.id][0] == "a" and gw.loaded[a.id] == {"", "-sagla"}


async def test_inactive_and_unknown_tenants_lose_guardrails(world, gw):
    suspended = _tenant(world, "askida", status=TenantStatus.SUSPENDED, settings=_on())
    off = _tenant(world, "kapali", settings=GuardrailSettings.defaults(PACK))     # kayıtlı ama kapalı
    ghost = uuid.uuid4()                                                           # veritabanında yok
    for tid in (suspended.id, off.id, ghost):
        await gw.apply(tid, "x", {"": {"x": 1}})
    done = await _reconciler(world, gw, []).run()
    assert done.removed == 3 and set(gw.removed) == {suspended.id, off.id, ghost} and gw.applied == {}


async def test_not_loaded_is_counted_not_raised(world, gw):
    _tenant(world, "a", settings=_on())
    gw.full = True
    seen: list[int] = []
    done = await _reconciler(world, gw, seen).run()
    assert done.not_loaded == 1 and seen == [1]


async def test_tenant_without_settings_is_untouched(world, gw):
    _tenant(world, "yeni")
    done = await _reconciler(world, gw, []).run()
    assert (done.applied, done.removed, done.not_loaded) == (0, 0, 0) and gw.applied == {}
