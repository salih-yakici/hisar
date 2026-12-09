"""Davranışsız geçişin kanıtı (KS kabul ölçütü): göç 0115'in taşıdığı her profil için eski `platform.contract.preview`
ile yeni `evaluate_rules` aynı metni, aynı engel etiketini ve aynı bulguları verir — paket örnekleri (her varlık açık,
maske ve engel) ve özel kural örnekleri (kelime, kalıp, karışık). Koruması kapalı kurumun profili izle kipinde: uygulanan
kurallarla metin değişmez (bugün de değişmiyor). Eski kod adım 21'de silinene kadar."""
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from modules.guard.adapters.storage_masker import StorageUnitMasker
from modules.guard.contract import Policy, Side, evaluate_rules
from modules.guard.domain.floor import effective
from modules.guard.domain.policy import EMPTY_FLOOR, policy_from_json, with_pack
from modules.guard.ports import ProfileRecord
from modules.platform.adapters.guardrail_storage_masker import mask_for_storage
from modules.platform.contract import GuardrailSettings, preview
from tests.modules.guard.support import PACK, migrated_policy

CUSTOM = [{"kind": "pattern", "label": "Proje kodu", "value": "PRJ-####", "action": "MASK"},
          {"kind": "keyword", "label": "Gizli proje", "value": "Proje Kartal", "action": "MASK"},
          {"kind": "pattern", "label": "Sözleşme", "value": "SZ-??-##", "action": "BLOCK"},
          {"kind": "keyword", "label": "Yasak", "value": "kara liste", "action": "BLOCK"}]
TEXTS = ["Merhaba, nasıl yardımcı olabilirim?",
         "PRJ-1234 için Proje Kartal ekibine yaz; TCKN 10000000146.",
         "Sözleşme SZ-AB-12 ve kara liste konusu.",
         "Kara Liste ve proje kartal, PRJ-0001 PRJ-0002."]


def _settings(**kw) -> dict:
    return {"enabled": True, "entities": {e.slug: {"enabled": True, "action": "MASK"} for e in PACK.entities}, **kw}


def _both(settings: dict, text: str):
    old = preview(GuardrailSettings.from_dict(settings).with_pack(PACK), PACK, text)
    policy = policy_from_json(migrated_policy(settings))
    new = evaluate_rules(Policy(with_pack(policy.rules, PACK)).rules, PACK, text, Side.INPUT)
    return old, new


def _same(old, new) -> None:
    assert new.text == old.text
    assert new.blocked_by == old.blocked_by
    assert [(f.label, f.count, f.action) for f in new.findings] == [(f.label, f.count, f.action) for f in old.findings]


@pytest.mark.parametrize("entity", [e.slug for e in PACK.entities])
@pytest.mark.parametrize("action", ["MASK", "BLOCK"])
def test_pack_examples_are_equivalent(entity, action):
    e = PACK.entity(entity)
    settings = {"enabled": True, "entities": {s.slug: {"enabled": s.slug == entity, "action": action}
                                              for s in PACK.entities}}
    for text in (*e.examples_match, *e.examples_no_match, f"Not: {' / '.join(e.examples_match)} bitti."):
        _same(*_both(settings, text))


@pytest.mark.parametrize("text", TEXTS)
@pytest.mark.parametrize("custom", [CUSTOM, CUSTOM[:2], CUSTOM[2:], list(reversed(CUSTOM))])
def test_custom_rule_examples_are_equivalent(text, custom):
    _same(*_both(_settings(custom=custom), text))


def test_defaults_scan_flags_and_partial_entities_are_equivalent():
    settings = {"enabled": True, "scan_output": True, "scan_documents": False, "custom": CUSTOM[:2],
                "entities": {"tckn": {"enabled": True, "action": "BLOCK"}, "eposta": {"enabled": False,
                                                                                    "action": "MASK"}}}
    for text in [*TEXTS, "ali@ornek.com.tr ve 10000000146"]:
        _same(*_both(settings, text))


def test_disabled_tenant_moves_to_monitor_and_nothing_applied_changes():
    settings = _settings(enabled=False, custom=CUSTOM)
    policy = policy_from_json(migrated_policy(settings))
    applied = effective(Policy(with_pack(policy.rules, PACK), policy.mode), EMPTY_FLOOR, semantic=True).applied
    for text in TEXTS:
        old = preview(GuardrailSettings.from_dict(settings).with_pack(PACK), PACK, text)
        assert old.text == text and old.blocked_by is None                     # bugün kapalı: değişmez
        new = evaluate_rules(applied, PACK, text, Side.INPUT)
        assert (new.text, new.blocked_by, new.findings) == (text, None, ())


class _Tables:
    """Kurumun guard tabloları (göç 0115'in taşıdığı varsayılan profil; taban yok)."""

    def __init__(self, settings: dict | None) -> None:
        now = datetime.now(UTC)
        self.profile = ProfileRecord(uuid4(), "Kurum varsayılanı", True, migrated_policy(settings), now, now, None) \
            if settings is not None else None

    async def get_default(self):
        return self.profile

    async def get(self):
        return None


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("settings", [None, "custom"])
async def test_storage_mask_is_equivalent(settings, enabled):
    """KS adım 17: guard'ın saklama maskesi (varsayılan profil ∪ taban, MASKE kipi) eski platform maskesiyle
    (`mask_for_storage`, kurum ayarından bağımsız MASKE kipi) aynı metne aynı maskeyi verir; kurum kuralı yoksa yalnızca
    paket. Kapalı kurumun (izle kipi) ve engel kipindeki kuralın da saklamada maskelenmesi aynı."""
    raw = _settings(custom=CUSTOM, enabled=enabled) if settings else None
    old_settings = GuardrailSettings.from_dict(raw) if raw else GuardrailSettings.defaults(PACK)
    tables = _Tables(raw)
    mask = await StorageUnitMasker(PACK).for_tenant(SimpleNamespace(guard_profiles=tables, guard_floor=tables))
    for text in [*TEXTS, "ali.veli@ornek.com, 0532 123 45 67"]:
        for limit in (1000, 20):
            assert mask(text, limit) == mask_for_storage(old_settings, PACK, text, limit), (text, limit)
