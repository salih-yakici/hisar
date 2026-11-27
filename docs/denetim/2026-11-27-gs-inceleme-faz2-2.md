Sonuç: GEÇER

Çalışma ağacındaki düzeltmeleri hedefli inceledim (`git diff`; kayıt docs/denetim/2026-11-27-gs-inceleme-faz2.md). İki YÜKSEK ve ORTA bulgu kapandı, kodda kendim doğruladım. Kalan yalnızca iki DÜŞÜK; ikisi de yazana bırakılır. Kapsam dışı değişiklik yok: bütün dosyalar 5b'nin ön yüz yolları ve onların testleri.

**Kapanan bulgular:**
- **YÜKSEK 1, şablonun ses kanalı düşüyordu — kapandı.** `wizard-values.ts` içinde ortak saf `voiceValues(voice)` var; `fromAssistant` ve `fromTemplate` ikisi de onu kullanıyor, eski dönüşüm aynen taşınmış. `wizard-values.test.ts` "sesli ve şemalı şablon" testi `definitionOf(...)` sonrasında ses kanalının (`greeting`, `max_minutes`, `checklist`) ve şemanın (`outcome`) korunduğunu ölçüyor.
- **YÜKSEK 2, gizli alan hatası sihirbazı kilitliyordu — kapandı (a) yoluyla.**
  - Ses kanalı açıkken: `outcome-card.tsx` gövdeyi `enabled || fields.length > 0` iken çiziyor ve kapalıyken bir not gösteriyor. Satır ve hatası görünüyor.
  - Ses kanalı kapalıyken: `step-capabilities.tsx` `errors.outcome` varsa kartın yerine `InlineError` gösteriyor. `onInvalid` ve `go` kullanıcıyı Yetenekler adımına götürdüğünde ileti görünüyor.
  - Yeni `outcome-card.test.tsx` iki senaryoyu da gerçek `StepCapabilities` ile ölçüyor.
- **ORTA, kayıt koşulunun tam sayı değeri — kapandı.** `integerFits` sunucudaki `_integer_value` + `_in_range` kuralıyla aynı: değer tam sayı olmalı ve alanın `min` / `max` aralığında kalmalı. Testte 10 geçiyor, 11 ve 0 `when_equals` hatası veriyor.

**Kapanan DÜŞÜK bulgular:**
- `outcomeText` (NFC + boşluk sadeleştirme) açıklama ölçümünde ve `outcomeChoices`'ta kullanılıyor; testi var.
- Detayda sayılar `numberFormat`, ISO tarih-saat `formatDateTime` ile gösteriliyor.
- Düğmelerin `aria-label`'ları artık alan bağlamı taşıyor; yardım metninde `{{min}}–{{max}}` yer tutucusu var. `locales/en` anahtarları eşleşiyor; `i18n-keys` yeşil.

**Kalan DÜŞÜK bulgular (yazana bırakılır):**

[DÜŞÜK] Detayda metin değeri yanlışlıkla tarih-saat gibi biçimlenebilir
Dosya: frontend/src/features/analytics/components/call-outcome.tsx (`ISO_DATETIME`, `display`)
Sorun: Yanıtta alanın türü yok, bu yüzden tarih-saat ayrımı değerin biçimine bakılarak yapılıyor. Metin türündeki bir değer `2026-11-28T10:00 ...` gibi başlarsa `formatDateTime`'a gider ve "Invalid Date" ya da yanlış bir gösterim çıkabilir. Olasılığı düşük.
Çözüm: Düzenli ifadeyi tam ISO kalıbına sabitle (`$` ile sonlandır, saat dilimi eki zorunlu) ya da ileride türü yanıta ekle.

[DÜŞÜK] Aynı modülden bölünmüş import satırları
Dosya: frontend/src/features/assistants/components/assistant-wizard.tsx:26-27, wizard-values.ts:2-5, schemas.test.ts:5-6
Sorun: `../schemas`'tan iki ayrı `import` satırı var. Okunabilirlik açısından önemsiz; lint geçiyor.
Çözüm: Tek satırda birleştir.

**Denetmene:**
- `schemas.ts` 398 satır (sınır 400). Ayrı dosyaya bölme denendi ama S13 (`code-standard`, `featureLayout`) özellik kökünde `schemas.ts` dışında `*-schema.ts` dosyasını yasaklıyor; değişiklik geri alındı. Nasıl bölüneceği (alt klasör ya da kural istisnası) denetmenin kararı.
- `apps/portal_api/api/voice/calls.py` doğrudan voice'un domain ve service katmanını içe aktarıyor. Önceki raporda yazdığım not hâlâ açık.

Sapmalar: yok.

Koşulan testler:
- `cd frontend && npx tsc -b --noEmit` → çıkış 0
- `npx vitest run src/features/assistants src/features/analytics src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts` → çıkış 0; 33 dosya, 174 test geçti
- `npx eslint src/features/assistants src/features/analytics` → çıkış 0
- `npx prettier --check src/features/assistants src/features/analytics src/locales` → temiz
- Arka uç bu turda değişmedi; arka uç testleri yeniden koşulmadı (önceki tur: 422 geçti, 10 atlandı, çıkış 0).

Doğrulanamayan risk:
- Tarayıcıda görsel doğrulama yapmadım (1440 / 390 genişlik, klavye ile gezinme).
- Önceki turda yazdığım iki risk geçerli: sürümü NULL olan görüşmelerin şemaları tek şemaya iniyor (eski alanlar CSV'den sessizce düşebilir); akış sırasında hata olursa yarım CSV iner.
- CSV sütun adı çakışması şema kuralı değişikliği gerektiriyor; plan ve TL kararına bırakıldı.