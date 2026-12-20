"""Kurumun sohbette resim anahtarı (GR adım 5, K4; ANAYASA §9 sözleşme testi): gerçek `ImageInputSettingsService` sahte
kapsamla (`FakeWorld`) ve Postgres kapsamıyla (`PgTenantScope`, `limits` + `audit_log`, RLS) aynı testten geçer.

- Kurum ayarlarını değiştiren (`platform.settings.manage`) kapatır / açar; değer kurumun etkin kısıtında; önerilen
  varsayılan açık (`infra/limits.toml`).
- İzinsiz üye 403; değer ve denetim kaydı değişmez; izin kapsam açılmadan denetlenir.
- Denetim kaydı `limit.changed` aynı işlemde (security koşul 13): `by` = `kurum:<subject>`, gerekçe kırpılır, boşsa
  "kurum ayarı".
- Kurum ayarı başka kuruma geçmez.
"""
from __future__ import annotations

import pytest

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.conversations.services.image_input_settings import ImageInputSettingsService
from tests.contracts.conversations.support import fails, make_side, sql

KEY = Limit.IMAGE_INPUT_ALLOWED


@pytest.fixture(params=["sahte", "postgres"])
def made_side(request):
    return make_side(request)


@pytest.fixture
async def side(made_side):
    await _forget(made_side)                                      # önceki testin izi kalmasın (paylaşılan veritabanı)
    try:
        yield made_side
    finally:
        await _forget(made_side)


async def _forget(side) -> None:
    if side.fake:
        return
    for tenant in (side.acme, side.globex):
        await sql(side, tenant, "DELETE FROM limits WHERE tenant_id = :t AND key = :k", k=KEY.value)


async def _value(side, tenant) -> int:
    async with side.scope(tenant) as uow:
        return await uow.limits.get(tenant, KEY)


async def _changes(side, tenant) -> list[dict]:
    if side.fake:
        return [d for t, a, k, d in side.world.audit if t == tenant and a == "limit.changed" and k == KEY.value]
    rows = await sql(side, tenant, "SELECT detail FROM audit_log WHERE tenant_id = :t AND action = 'limit.changed' "
                                   "AND resource = :k ORDER BY id", k=KEY.value)
    return [r.detail for r in rows]


async def test_settings_manager_turns_image_input_off_and_on_with_tenant_trace(side):
    svc, admin = ImageInputSettingsService(side.scope), side.actor(role=Role.ADMIN, subject="kc-ayar")
    before = len(await _changes(side, side.acme))
    assert await _value(side, side.acme) == 1                                   # önerilen varsayılan açık (K4)
    assert await svc.set(admin, allowed=False, reason="  Pilot bitti  ") is False
    assert await _value(side, side.acme) == 0
    assert await svc.set(admin, allowed=True, reason=None) is True
    assert await _value(side, side.acme) == 1
    off, on = (await _changes(side, side.acme))[before:]
    assert off == {"old": 1, "new": 0, "by": "kurum:kc-ayar", "reason": "Pilot bitti"}
    assert on == {"old": 0, "new": 1, "by": "kurum:kc-ayar", "reason": "kurum ayarı"}


async def test_reason_is_cut_to_300_characters(side):
    svc = ImageInputSettingsService(side.scope)
    before = len(await _changes(side, side.acme))
    await svc.set(side.actor(), allowed=False, reason="g" * 400)
    [change] = (await _changes(side, side.acme))[before:]
    assert change["reason"] == "g" * 300


async def test_member_without_permission_gets_403_and_nothing_changes(side):
    svc = ImageInputSettingsService(side.scope)
    before = await _changes(side, side.acme)
    await fails(svc.set(side.actor(role=Role.MEMBER), allowed=False, reason=None), ("forbidden", 403))
    assert await _value(side, side.acme) == 1
    assert await _changes(side, side.acme) == before


async def test_tenant_setting_stays_in_its_tenant(side):
    svc = ImageInputSettingsService(side.scope)
    before = await _changes(side, side.globex)
    await svc.set(side.actor(), allowed=False, reason=None)
    assert (await _value(side, side.acme), await _value(side, side.globex)) == (0, 1)
    assert await _changes(side, side.globex) == before
