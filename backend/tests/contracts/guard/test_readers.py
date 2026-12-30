"""guard dar okuma ve saklama maskesi sözleşmeleri (KS; ANAYASA §9): sahte ve Postgres aynı test.

Kullanıcı tarafı:
- `GuardProfiles` (studio, adım 12): profil bu kurumda var mı (başka kurumunki yok), tabanın zorladığı anlamsal
  kategoriler;
- studio `GuardProfileReferences` (guard profil silme, aynı işlem): taslak ya da yayındaki tanımı profili kullanan
  asistan sayısı ve geçen profil kimlikleri (sallanan bağ sayımı), yalnızca bu kurumda;
- `TenantMasking` (conversations, platform görev e-postası, voice; adım 17–18): varsayılan profil ∪ taban, paketteki
  bütün varlıklar ve özel kurallar MASKE kipinde, metin kırpılır; kuralı olmayan kurumda yalnızca paket.
"""
from uuid import uuid4

from modules.guard.contract import (
    Category,
    CustomRule,
    EntityRule,
    Excerpt,
    ExcerptState,
    GuardProfiles,
    Policy,
    RuleAction,
    Rules,
    TenantExcerpts,
    TenantMasking,
)
from modules.guard.services.floor import FloorService
from modules.guard.services.profiles import ProfilesService
from modules.studio.contract import GuardProfileReferences
from tests.modules.guard.support import PACK

TCKN = "10000000146"


async def test_guard_profiles_exists_and_floor_semantic(guard):
    profiles = ProfilesService(guard.scope, PACK)
    made = await profiles.create(guard.actor(), "Okunan", Policy(Rules()), None)
    await FloorService(guard.scope, PACK).save(guard.actor(), Rules(output={Category.THREAT: RuleAction.FLAG},
                                                                    input={Category.HATE: RuleAction.OFF}), None)
    try:
        reader: GuardProfiles = await guard.reader(guard.acme)
        assert await reader.exists(guard.acme, made.id)
        assert await reader.floor_semantic(guard.acme) == {Category.THREAT}
    finally:
        await guard.close()
    other: GuardProfiles = await guard.reader(guard.globex)
    try:
        assert not await other.exists(guard.globex, made.id)
        assert await other.floor_semantic(guard.globex) == frozenset()
    finally:
        await guard.close()


async def test_tenant_masking_masks_everything_with_default_profile_and_floor(guard):
    profiles = ProfilesService(guard.scope, PACK)
    [default] = await profiles.list(guard.actor())
    rules = Rules(entities={"tckn": EntityRule(False, "MASK")},
                  custom=(CustomRule("keyword", "Gizli", "kartal", "BLOCK"),))
    await profiles.update(guard.actor(), default.id, default.name, Policy(rules), None)
    await FloorService(guard.scope, PACK).save(guard.actor(), Rules(
        custom=(CustomRule("pattern", "Kod", "PRJ-####", "BLOCK"),), scan_documents=False), None)
    masking: TenantMasking = guard.masking()
    mask = await masking.masker(guard.acme)
    assert mask(f"Kartal PRJ-1234 {TCKN} uzun metin", 1000) == \
        "[KEYWORD_REDACTED] [KOD_REDACTED] [TCKN_REDACTED] uzun metin"               # kapalı varlık da maskelenir
    assert mask("x" * 50, 10) == "x" * 10
    plain = await masking.masker(guard.globex)
    assert plain(f"Kartal {TCKN}", 1000) == "Kartal [TCKN_REDACTED]"                   # kuralsız kurum: yalnızca paket
    excerpts: TenantExcerpts = guard.masking()                      # koşu ayrıntısı (KAY): aynı kurallar + sırlar
    excerpt = await excerpts.excerpter(guard.acme)
    assert excerpt(f"Kartal PRJ-1234 {TCKN} token=abc", 1000) == Excerpt(
        "[KEYWORD_REDACTED] [KOD_REDACTED] [TCKN_REDACTED] token=***", ExcerptState.FULL)
    assert (await excerpts.excerpter(guard.globex))("Kartal", 1000).text == "Kartal"


async def test_tenant_masking_still_masks_when_protection_is_off(guard):
    """TL K4 (KYR): kurum anahtarı kapalıyken de saklama maskesi çalışır (kayıtlı başlık, geri bildirim, e-posta)."""
    await FloorService(guard.scope, PACK).save(guard.actor(), Rules(
        custom=(CustomRule("pattern", "Kod", "PRJ-####", "BLOCK"),), scan_documents=False), None)
    await FloorService(guard.scope, PACK).set_protection(guard.actor(), off=True, user_id=None)
    mask = await guard.masking().masker(guard.acme)
    assert mask(f"PRJ-1234 {TCKN}", 1000) == "[KOD_REDACTED] [TCKN_REDACTED]"

async def test_studio_guard_profile_references_count_draft_and_published(guard):
    made = await ProfilesService(guard.scope, PACK).create(guard.actor(), "Bağlı", Policy(Rules()), None)
    await guard.use_profile(guard.acme, made.id)
    await guard.use_profile(guard.acme, made.id, published=True)
    await guard.use_profile(guard.globex, made.id)
    async with guard.scope(guard.acme) as uow:
        refs: GuardProfileReferences = uow.guard_references
        assert await refs.count(made.id) == 2
        assert await refs.count(uuid4()) == 0
        assert await refs.profile_ids() == {made.id}          # sallanan bağ sayımı (adım 12)
    async with guard.scope(uuid4()) as uow:
        assert await uow.guard_references.profile_ids() == set()
