"""conversations `StorageMasker`: saklanan metnin maskelenmesi (ANAYASA §9 sözleşme testi; DZ3 A1). Sağlayıcı tarafı:
aynı testler sahteye (`FakeStorageMasker`, `FakeWorld` kapsamı) ve gerçeğe (guard'ın `StorageUnitMasker`'ı, KS adım 17,
katalogdaki KVKK desen paketiyle; kurumun kuralları varsayılan koruma profili ∪ taban, `PgTenantScope` işleminde
Postgres'ten).

Kullanıcı tarafı — `FeedbackService` (paylaşılan soru / cevap / not) ve `ConversationService` (soru konusu için
yakalanan soru) şuna dayanır (tüketen davranışı test_feedback.py ve test_conversations.py'de, sahteyle):
- `for_tenant(uow)` kurumun kurallarını çağıranın işleminde okur (aynı işlemde yazılan kural geçerli; başka kurumun
  kuralı uygulanmaz) ve (metin, en çok karakter) → maskeli metin veren işlev döner;
- paketteki kişisel veri desenleri kurumun ayarından bağımsız MASKE kipinde (`[TCKN_REDACTED]`, `[EPOSTA_REDACTED]`);
  kurumun kendi kelime kuralı da engelleme kipinde olsa maskelenir (`[KEYWORD_REDACTED]`);
- sonuç en çok verilen karakter sayısındadır; kişisel veri içermeyen metin değişmez.
"""
from __future__ import annotations

import pytest

from hisar_core.config import INFRA_DIR
from modules.conversations.contract import StorageMasker
from modules.guard.adapters.pack import load_pack
from modules.guard.adapters.storage_masker import StorageUnitMasker
from modules.guard.contract import CustomRule, Policy, Rules
from modules.guard.domain.policy import DEFAULT_PROFILE_NAME, policy_to_json
from tests.contracts.conftest import Side, fake_side, pg_scope
from tests.contracts.conversations.fakes import FakeStorageMasker

PACK = load_pack(INFRA_DIR.parent / "catalog" / "guardrails" / "kvkk.yaml")
RULE = CustomRule("keyword", "Proje", "gizli proje", "BLOCK")


class RollbackError(Exception):
    """Kurumun kuralı yalnızca test işleminde: tohum kurumun koruma satırı kalıcı yazılmaz."""


async def _save_rule(uow) -> None:
    """Kurumun kelime kuralı çağıranın işleminde, guard'ın varsayılan koruma profiline (KS; iki tarafta da)."""
    policy = policy_to_json(Policy(Rules(custom=(RULE,))))
    found = await uow.guard_profiles.get_default()
    if found is None:
        await uow.guard_profiles.create(DEFAULT_PROFILE_NAME, policy, is_default=True, actor=None)
    else:
        await uow.guard_profiles.update(found.id, found.name, policy, None)


@pytest.fixture(params=["sahte", "guard"])
def masking(request) -> tuple[Side, StorageMasker]:
    if request.param == "sahte":
        return fake_side(), FakeStorageMasker()
    tenants = request.getfixturevalue("tenants")
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"))
    return (Side("postgres", pg, tenants["acme"]["tenant"], tenants["globex"]["tenant"], sessions=sessions),
            StorageUnitMasker(PACK))


async def test_pack_patterns_are_masked_and_clipped(masking):
    side, masker = masking
    async with side.scope(side.acme) as uow:
        mask = await masker.for_tenant(uow)
    assert mask("TC kimlik 10000000146 olan Ali", 1000) == "TC kimlik [TCKN_REDACTED] olan Ali"
    assert mask("ali.veli@ornek.com adresine yaz", 1000) == "[EPOSTA_REDACTED] adresine yaz"
    assert mask("Yıllık izin kaç gün?", 1000) == "Yıllık izin kaç gün?"
    assert mask("abcdefghij", 4) == "abcd"
    assert len(mask("x " * 50 + "ali@ornek.com", 60)) <= 60


async def test_tenant_rule_read_in_callers_transaction(masking):
    side, masker = masking
    with pytest.raises(RollbackError):
        async with side.scope(side.acme) as uow:
            await _save_rule(uow)
            mask = await masker.for_tenant(uow)
            assert mask("Gizli Proje hakkında ali@ornek.com", 1000) == "[KEYWORD_REDACTED] hakkında [EPOSTA_REDACTED]"
            raise RollbackError
    async with side.scope(side.acme) as uow:                       # geri alındı: kural yok
        assert (await masker.for_tenant(uow))("Gizli Proje", 1000) == "Gizli Proje"
    with pytest.raises(RollbackError):
        async with side.scope(side.acme) as uow:
            await _save_rule(uow)
            async with side.scope(side.globex) as other:           # başka kurumun işlemi kuralı görmez
                assert (await masker.for_tenant(other))("Gizli Proje", 1000) == "Gizli Proje"
            raise RollbackError
