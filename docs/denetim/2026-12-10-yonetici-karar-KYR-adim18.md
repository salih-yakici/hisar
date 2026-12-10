# Yönetici kararı — KYR adım 18 (2026-12-10)

Tür: (A) uygulama kararı (ADR-102 madde 2).

1. **Sabitin yeri.** Plan `GUARD_CHOICE_FIELDS`'in yerini örnek olarak `studio/contract/definition.py` verir; dosya 400 satır sınırında (`tests/test_modules.py` MAX_LINES). Sabit studio sözleşmesinin koruma dosyası `contract/guard_refs.py`'de, `__init__` dışa aktarır (fb2b09da). Ad planla aynı.
2. **Test sıkılaştırması.** Parametre satırlarına ek olarak TL onaylı iletinin tam eşitlik testi (tasarım-5 TESLİM NOTU 2).
