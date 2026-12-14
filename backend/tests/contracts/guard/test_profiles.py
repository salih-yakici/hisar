"""guard profilleri ve taban (KS; ANAYASA §9 sözleşme testi): gerçek servisler (`ProfilesService`, `FloorService`)
sahte kapsamla ve Postgres kapsamıyla (bileşimin `GuardUnit`'i) aynı testten geçer.

- Varsayılan profil ilk okumada paket varsayılanlarıyla izle kipinde kurulur, silinemez (409).
- Ad kurumda büyük / küçük harf duyarsız tekil (409); profil sınırı (409); başka kurumun profili 404.
- Taslak ya da yayındaki tanımı profili kullanan asistan varken silme 409 `guard_profile_in_use` (sayıyla);
  kullanılmayan silinir. Varsayılan taşınır.
- Taban yalnızca `platform.guardrails.floor` ile (yönetici 403); denetim kaydında kural değeri yok.
- Kurum anahtarı "Korumayı tamamen kapat" (KYR, göç 0116) aynı izinle; varsayılan kapalı değil (`false`), kapatma ve
  açma denetim kaydında, değişmeyen istek kayıt yazmaz, tabanı kaydetmek anahtarı değiştirmez.
"""
import asyncio
from dataclasses import replace

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.guard.contract import Category, CustomRule, EntityRule, Mode, Policy, RuleAction, Rules
from modules.guard.domain.policy import DEFAULT_PROFILE_NAME
from modules.guard.services.floor import PROTECTION_DISABLED, PROTECTION_ENABLED, FloorService
from modules.guard.services.profiles import ProfilesService, ensure_default
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import fake_scope
from tests.modules.guard.support import PACK

POLICY = Policy(Rules(input={Category.INSULT: RuleAction.FLAG},
                      custom=(CustomRule("keyword", "Gizli", "Proje Kartal", "MASK"),)), Mode.ENFORCE)


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


async def test_default_profile_is_created_on_first_read_in_monitor_mode(guard):
    svc = ProfilesService(guard.scope, PACK)
    [default] = await svc.list(guard.actor())
    assert (default.name, default.is_default, default.policy.mode) == (DEFAULT_PROFILE_NAME, True, Mode.MONITOR)
    assert default.policy.rules.entities["tckn"] == EntityRule(True, "MASK")
    assert [p.id for p in await svc.list(guard.actor())] == [default.id]               # ikinci okumada yeni yok
    with pytest.raises(AppError) as e:
        await svc.delete(guard.actor(), default.id, None)
    assert _code(e) == ("guard_default_profile_locked", 409)


async def test_create_update_names_and_cross_tenant(guard):
    svc = ProfilesService(guard.scope, PACK)
    owner = guard.actor()
    made = await svc.create(owner, "  Call   center ", POLICY, None)
    assert made.name == "Call center" and made.policy.mode == Mode.ENFORCE
    assert made.policy.rules.entities["plaka"] == EntityRule(False, "MASK")             # paket doldurulur
    with pytest.raises(AppError) as e:
        await svc.create(owner, "CALL CENTER", POLICY, None)
    assert _code(e) == ("guard_profile_name_taken", 409)
    updated = await svc.update(owner, made.id, "Çağrı", replace(POLICY, mode=Mode.MONITOR), None)
    assert (updated.name, updated.policy.mode) == ("Çağrı", Mode.MONITOR)
    assert (await svc.get(owner, made.id)).policy.rules.custom == POLICY.rules.custom
    other = guard.actor(guard.globex)
    for call in (svc.get(other, made.id), svc.update(other, made.id, "x", POLICY, None),
                 svc.delete(other, made.id, None), svc.set_default(other, made.id, None)):
        with pytest.raises(AppError) as e:
            await call
        assert _code(e) == ("guard_profile_not_found", 404)
    with pytest.raises(AppError) as e:
        await svc.create(guard.actor(role=Role.MEMBER), "Üye", POLICY, None)
    assert _code(e) == ("forbidden", 403)



async def test_concurrent_first_reads_create_one_default(guard):
    """Eşzamanlı ilk okuma (KS inceleme madde 8): ilk işlem varsayılanı kurup henüz bitirmemişken ikincisi de kurmaya
    çalışır; ikinci bekler, yazmayı atlar ve kurulanı okur — tek varsayılan, hata yok."""
    async def second():
        async with guard.scope(guard.acme) as uow:
            return await ensure_default(uow, PACK)

    async with guard.scope(guard.acme) as uow:
        made = await ensure_default(uow, PACK)
        other = asyncio.create_task(second())
        await asyncio.sleep(0.3)                               # ikinci işlem ilkinin kaydını bekliyor (Postgres)
    assert (await other).id == made.id
    assert [p.id for p in await ProfilesService(guard.scope, PACK).list(guard.actor())] == [made.id]


async def test_in_use_profile_cannot_be_deleted_and_default_moves(guard):
    svc = ProfilesService(guard.scope, PACK)
    owner = guard.actor()
    used, published, free = [await svc.create(owner, n, POLICY, None) for n in ("Kullanılan", "Yayında", "Boş")]
    await guard.use_profile(guard.acme, used.id)
    await guard.use_profile(guard.acme, used.id)
    await guard.use_profile(guard.acme, published.id, published=True)
    await guard.use_profile(guard.globex, free.id)                                     # başka kurumun bağı sayılmaz
    with pytest.raises(AppError) as e:
        await svc.delete(owner, used.id, None)
    assert _code(e) == ("guard_profile_in_use", 409) and e.value.details == [{"field": "assistants", "issue": "2"}]
    with pytest.raises(AppError) as e:
        await svc.delete(owner, published.id, None)
    assert _code(e) == ("guard_profile_in_use", 409)
    await svc.delete(owner, free.id, None)
    assert free.id not in {p.id for p in await svc.list(owner)}
    moved = await svc.set_default(owner, used.id, None)
    assert moved.is_default and [p.name for p in await svc.list(owner) if p.is_default] == ["Kullanılan"]


async def test_profile_limit(guard):
    scope = fake_scope(guard.store, {**DEFAULTS, Limit.GUARD_PROFILES_PER_TENANT: 2}) if guard.fake else guard.scope
    svc = ProfilesService(scope, PACK)
    limit = 2 if guard.fake else DEFAULTS[Limit.GUARD_PROFILES_PER_TENANT]
    for i in range(limit - 1):                                                         # varsayılan da sayılır
        await svc.create(guard.actor(), f"Profil {i}", POLICY, None)
    with pytest.raises(AppError) as e:
        await svc.create(guard.actor(), "Fazla", POLICY, None)
    assert _code(e) == ("guard_profile_limit_reached", 409)


async def test_floor_needs_its_own_permission(guard):
    svc = FloorService(guard.scope, PACK)
    assert (await svc.get(guard.actor(role=Role.ADMIN))).updated_at is None
    rules = Rules(input={Category.HATE: RuleAction.BLOCK}, entities={"iban": EntityRule(True, "BLOCK")},
                  custom=(CustomRule("keyword", "Gizli", "Proje Kartal", "MASK"),), scan_documents=False)
    with pytest.raises(AppError) as e:
        await svc.save(guard.actor(role=Role.ADMIN), rules, None)                     # profil düzenleyen değiştiremez
    assert _code(e) == ("forbidden", 403)
    saved = await svc.save(guard.actor(), rules, None)
    assert saved.rules == rules and (await svc.get(guard.actor(guard.globex))).updated_at is None
    if guard.fake:
        [(_, action, _, detail)] = [a for a in guard.store.audit if a[1] == "guard.floor_updated"]
        assert detail["custom_rules"] == 1 and "Proje Kartal" not in str(detail)


async def test_create_with_idempotency_key_replays_the_first_profile(guard):
    """KS adım 11 (`POST /guardrails/profiles`, `Idempotency-Key`): aynı anahtar ve gövdeyle ikinci istek yeni profil
    açmaz, ilkini döner; aynı anahtar farklı gövdeyle `idempotency_key_reused`; anahtar kurum başına."""
    svc = ProfilesService(guard.scope, PACK)
    owner = guard.actor()
    first = await svc.create(owner, "Çağrı", POLICY, None, "anahtar-0001")
    again = await svc.create(owner, "Çağrı", POLICY, None, "anahtar-0001")
    assert again.id == first.id and len(await svc.list(owner)) == 2            # varsayılan + bir profil
    with pytest.raises(AppError) as e:
        await svc.create(owner, "Başka", POLICY, None, "anahtar-0001")
    assert _code(e) == ("idempotency_key_reused", 422)
    other = await svc.create(guard.actor(guard.globex), "Çağrı", POLICY, None, "anahtar-0001")
    assert other.id != first.id


async def _protection_events(guard, tenant) -> list[str]:
    """Kurumun koruma anahtarı denetim olayları, eskiden yeniye (Postgres'te paylaşılan kurumun önceki izleri de)."""
    if guard.fake:
        return [a[1] for a in guard.store.audit if a[0] == tenant and a[1].startswith("guard.protection_")]
    async with tenant_session(guard.sessions, tenant) as s:
        rows = await s.execute(text("SELECT action FROM audit_log WHERE tenant_id = :t AND action LIKE "
                                    "'guard.protection_%' ORDER BY created_at, id"), {"t": tenant})
        return [r.action for r in rows]


async def _protection_details(guard, tenant) -> list[dict]:
    if guard.fake:
        return [a[3] for a in guard.store.audit if a[0] == tenant and a[1].startswith("guard.protection_")]
    async with tenant_session(guard.sessions, tenant) as s:
        rows = await s.execute(text("SELECT detail FROM audit_log WHERE tenant_id = :t AND action LIKE "
                                    "'guard.protection_%' ORDER BY created_at, id"), {"t": tenant})
        return [r.detail for r in rows]


async def _protection_off(guard, tenant) -> bool | None:
    async with guard.scope(tenant) as uow:
        stored = await uow.guard_floor.get()
    return stored.protection_off if stored else None


async def test_protection_switch_needs_floor_permission_is_audited_and_survives_floor_saves(guard):
    svc = FloorService(guard.scope, PACK)
    owner = guard.actor()
    before = await _protection_events(guard, guard.acme)
    with pytest.raises(AppError) as e:
        await svc.set_protection(guard.actor(role=Role.ADMIN), off=True, user_id=None)    # profil düzenleyen kapatamaz
    assert _code(e) == ("forbidden", 403)
    assert await svc.set_protection(owner, off=False, user_id=None) is False              # zaten açık: satır, kayıt yok
    assert await _protection_off(guard, guard.acme) is None
    assert await svc.set_protection(owner, off=True, user_id=None) is True                # satırsız kurum: boş tabanla
    assert await _protection_off(guard, guard.acme) is True
    assert (await svc.get(guard.actor())).rules.custom == ()
    assert await svc.set_protection(owner, off=True, user_id=None) is True                # değişmedi: kayıt yok
    await svc.save(guard.actor(), Rules(input={Category.HATE: RuleAction.BLOCK}), None)
    assert await _protection_off(guard, guard.acme) is True                               # taban kaydı anahtarı korur
    assert await svc.set_protection(owner, off=False, user_id=None) is False
    assert await _protection_off(guard, guard.acme) is False
    assert (await svc.get(guard.actor())).rules.input == {Category.HATE: RuleAction.BLOCK}
    events = await _protection_events(guard, guard.acme)
    assert events[len(before):] == [PROTECTION_DISABLED, PROTECTION_ENABLED]
    by = {"by": owner.subject}                                  # ayrıntıda yalnızca kim (user_id None olabilir)
    assert (await _protection_details(guard, guard.acme))[len(before):] == [by, by]


async def test_floor_row_defaults_to_protection_on(guard):
    """Göç 0116: sütunu vermeyen yazım (taban kaydı) `protection_off = false`."""
    await FloorService(guard.scope, PACK).save(guard.actor(guard.globex), Rules(), None)
    assert await _protection_off(guard, guard.globex) is False
