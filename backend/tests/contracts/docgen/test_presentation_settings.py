"""Kurumun sunum anahtarı (GY 9e; ANAYASA §9 sözleşme testi): gerçek `PresentationSettingsService` sahte kapsamla ve
Postgres kapsamıyla (portal-api'nin docgen bağlaması `PgDocgenUnit`) aynı testten geçer.

- İzinli (`docgen.templates.manage`) kişi açar / kapatır; değer kurumun etkin kısıtında (security koşul 4).
- İzinsiz üye 403, değer ve denetim kaydı değişmez; izin kapsam açılmadan denetlenir.
- Denetim kaydı `limit.changed`, `by` = `kurum:<subject>`, gerekçe kırpılır, boşsa "kurum ayarı" (koşul 6, TN21).
- Kurum ayarı başka kuruma geçmez (koşul 7).
"""
import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.docgen.services.presentation_settings import PresentationSettingsService

KEY = Limit.PRESENTATIONS_ALLOWED


async def _value(side, tenant) -> int:
    async with side.scope(tenant) as uow:
        return (await uow.effective_limits())[KEY]


async def _changes(side, tenant) -> list[dict]:
    return [d for a, d in await side.audit(tenant, KEY.value) if a == "limit.changed"]


async def test_manager_turns_presentations_off_and_on_with_tenant_trace(docgen):
    svc, admin = PresentationSettingsService(docgen.scope), docgen.actor()
    before = len(await _changes(docgen, docgen.acme))
    assert await svc.set(admin, allowed=False, reason="  Pilot bitti  ") is False
    assert await _value(docgen, docgen.acme) == 0
    assert await svc.set(admin, allowed=True, reason=None) is True
    assert await _value(docgen, docgen.acme) == 1
    off, on = (await _changes(docgen, docgen.acme))[before:]
    assert off == {"old": 1, "new": 0, "by": "kurum:kc-docgen-admin", "reason": "Pilot bitti"}
    assert on == {"old": 0, "new": 1, "by": "kurum:kc-docgen-admin", "reason": "kurum ayarı"}


async def test_reason_is_cut_to_300_characters(docgen):
    svc = PresentationSettingsService(docgen.scope)
    before = len(await _changes(docgen, docgen.acme))
    await svc.set(docgen.actor(), allowed=False, reason="g" * 400)
    [change] = (await _changes(docgen, docgen.acme))[before:]
    assert change["reason"] == "g" * 300


async def test_member_without_permission_gets_403_and_nothing_changes(docgen):
    svc = PresentationSettingsService(docgen.scope)
    before = await _changes(docgen, docgen.acme)
    with pytest.raises(AppError) as e:
        await svc.set(docgen.actor(role=Role.MEMBER), allowed=False, reason=None)
    assert (e.value.code, e.value.status) == ("forbidden", 403)
    assert await _value(docgen, docgen.acme) == 1
    assert await _changes(docgen, docgen.acme) == before


async def test_tenant_setting_stays_in_its_tenant(docgen):
    svc = PresentationSettingsService(docgen.scope)
    before = await _changes(docgen, docgen.globex)
    await svc.set(docgen.actor(), allowed=False, reason=None)
    assert (await _value(docgen, docgen.acme), await _value(docgen, docgen.globex)) == (0, 1)
    assert await _changes(docgen, docgen.globex) == before
