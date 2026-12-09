# Yönetici kararı — KS adım 21: eski koda dayanan testler ve sıra

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); commit'ten önce.

1. **Eşdeğerlik testleri:** eski `platform.contract.preview` / `mask_for_storage` / `GuardrailSettings` silinince bunlara
   dayanan eşdeğerlik testleri de kalkar: `tests/modules/guard/test_equivalence.py` (platform-engineer) ve
   `tests/modules/voice/test_call_outcome.py` içindeki eşdeğerlik testi (voice-engineer'ın dosyası; yalnızca o test
   silinir — `Sahiplik istisnası:` satırıyla). Davranışsız geçişin kanıtı adım 5 / 17 / 18 commit'lerinde koşup yeşil
   geçen hâlleriyle kayıtlıdır; teslim raporunda listelenir.
2. **Eski hata kodları:** arka uç ve docs/03 satırları adım 21'de; ön yüz `errors.ts` satırları hemen ardından
   frontend-engineer'ın küçük commit'iyle (adım 15 kararı madde 1).
3. **Güvenlik:** `litellm_gate.py` `FREE_WRITES` daraltması security danışmasıyla (commit başına); 9a ile 21 aynı
   dağıtımda (adım 9 kararı madde 6).
