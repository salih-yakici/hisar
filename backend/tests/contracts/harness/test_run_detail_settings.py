"""Kurumun koşu ayrıntısı ayarı (KAY, ADR-112; ANAYASA §9 sözleşme testi): gerçek `RunDetailSettingsService` sahte
kapsamla (`FakeWorld`) ve Postgres kapsamıyla (`PgTenantScope`, `limits` + `audit_log`, RLS) aynı testten geçer.
Yazılan değer kurumun etkin kısıtlarında (`effective_limits`) dört kısıtla birlikte okunur."""
from __future__ import annotations

import pytest

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.harness.services.run_detail_settings import RunDetailSettings, RunDetailSettingsService
from tests.contracts.conversations.support import fails
from tests.contracts.harness.support import sql

KEYS = (Limit.RUN_DETAIL_ALLOWED, Limit.RUN_DETAIL_RETENTION_DAYS, Limit.RUN_DETAIL_TEXT_CHARS,
        Limit.RUN_DETAIL_RUN_CHARS)
DEFAULT = (0, 30, 2000, 60_000)


@pytest.fixture
async def side(scope):
    await _forget(scope)                                          # önceki testin izi kalmasın (paylaşılan veritabanı)
    try:
        yield scope
    finally:
        await _forget(scope)


async def _forget(side) -> None:
    if side.fake:
        return
    for tenant in (side.acme, side.globex):
        await sql(side, tenant, "DELETE FROM limits WHERE tenant_id = :t AND key LIKE 'run_detail_%'")


async def _values(side, tenant) -> tuple[int, ...]:
    async with side.scope(tenant) as uow:
        limits = await uow.effective_limits()
    return tuple(limits[k] for k in KEYS)


async def _changes(side, tenant) -> list[tuple[str, int, int, str, str]]:
    if side.fake:
        found = [(k, d) for t, a, k, d in side.world.audit
                 if t == tenant and a == "limit.changed" and k.startswith("run_detail_")]
    else:
        rows = await sql(side, tenant, "SELECT resource, detail FROM audit_log WHERE tenant_id = :t "
                                       "AND action = 'limit.changed' AND resource LIKE 'run_detail_%' ORDER BY id")
        found = [(r.resource, r.detail) for r in rows]
    return [(k, d["old"], d["new"], d["by"], d["reason"]) for k, d in found]


async def test_owner_opens_and_sets_days_with_tenant_trace(side):
    svc, owner = RunDetailSettingsService(side.scope, installed=True), side.actor(role=Role.OWNER, subject="kc-sahip")
    before = len(await _changes(side, side.acme))
    assert await _values(side, side.acme) == DEFAULT and await svc.view(owner) == RunDetailSettings(False, 30, 7, 90)
    assert await svc.set(owner, allowed=True, retention_days=90, reason="  metin hazır ") == \
        RunDetailSettings(True, 90, 7, 90)
    assert await _values(side, side.acme) == (1, 90, 2000, 60_000)
    await svc.set(owner, allowed=True, retention_days=90, reason=None)                       # değişmeyen yazılmaz
    assert (await _changes(side, side.acme))[before:] == [
        ("run_detail_allowed", 0, 1, "kurum:kc-sahip", "metin hazır"),
        ("run_detail_retention_days", 30, 90, "kurum:kc-sahip", "metin hazır")]


async def test_closed_installation_refuses_opening_and_writes_nothing(side):
    before = await _changes(side, side.acme)
    svc = RunDetailSettingsService(side.scope, installed=False)
    owner = side.actor(role=Role.OWNER)
    await fails(svc.set(owner, allowed=True, retention_days=60, reason=None), ("run_detail_disabled", 409))
    assert await _values(side, side.acme) == DEFAULT and await _changes(side, side.acme) == before


async def test_admin_is_refused_and_setting_stays_in_its_tenant(side):
    svc = RunDetailSettingsService(side.scope, installed=True)
    admin = side.actor(role=Role.ADMIN)
    await fails(svc.view(admin), ("forbidden", 403))
    await fails(svc.set(admin, allowed=True, retention_days=30, reason=None), ("forbidden", 403))
    await svc.set(side.actor(role=Role.OWNER), allowed=True, retention_days=7, reason=None)
    assert (await _values(side, side.acme))[:2] == (1, 7) and await _values(side, side.globex) == DEFAULT
