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
4. **Uygulama ayrıntıları kabul (ajan commit'ten önce durdu):**
   - DBOS'ta kalan `platform.reconcile_guardrails` zamanlaması: temizlik komutuna `RETIRED_SCHEDULES`
     (`DBOSClient.delete_schedule_async`, yoksa işlem yok) + test. Plan metninde yok; eski yolun silinmesinin gereği.
   - `tests/modules/platform/test_guardrails_domain.py`'nin yaşayan kodu sınayan kısmı aynı girdi ve beklentiyle
     `tests/modules/guard/test_rules.py`'ye taşındı (22 test); yalnızca silinen koda dayananlar gitti.
   - Başka sahipli testler (zayıflatma yok): `tests/modules/voice/test_call_outcome.py` (eşdeğerlik testi silindi,
     bir test girdisi düz sözlüğe), `tests/contracts/world.py` (eski `FakeGuardrails`), `tests/test_access_map.py` (örnek
     uç `GET /guardrails/profiles`), `tests/db/test_guardrail_repository.py` (silinen deponun testi) — `Sahiplik
     istisnası:` satırlarıyla.
   - Belge tüketicileri: docs/11:136, `catalog/guardrails/kvkk.yaml` baş yorumu (paket sürümü aynı), değişiklik notu
     docs/03 › Koruma (KS) bölümünde (silinen uçlar portal iç uçları, dış sözleşme tablosu değil); eski özel kural
     sözdizimi bilgisi KS bölümüne taşındı.
   - `infra/Makefile:427` yardım metni adım 22'de (devops).
5. **Security (uygun, veto yok) önerisi:** tüketicisiz `READ` yolları `/policies/list`, `/policies/attachments/list`,
   `/v2/guardrails/list` da geçitten kalkar (yetkiyi yalnızca daraltır, portal kullanmıyor; temizlik ana anahtarla
   doğrudan gider). Adım 21 commit'inde. Sunucuda temizlik komutu iki kez koşar; ikincisi 0 / 0 / 0 basmalı.
