Sonuç: GEÇER (4667dfec)

4667dfec, DÜŞÜK-1'i kapatıyor. Bulgu yok.

**Metin.** TR metne "(otonom görevlerde kurum kuralına göre)" eklenmiş. Bu, görev kademesi 3–4'teki otomatik onayı (ADR-086) doğru anlatıyor. Aynı adımdaki plan onayı metniyle ("Otonom görevlerde (kademe 3–4) sorulmaz") de uyumlu. Metnin geri kalanı değişmemiş.

**TR / EN.** EN karşılığı ("(in autonomous tasks, per the organization's rules)") TR'yi birebir karşılıyor. Eski anahtar silinmiş, yenisi tek satırda; artık anahtar ya da eksik çeviri yok.

**i18n.** `t("…")` içindeki dize, `locales/en/assistants.json`'daki anahtarla birebir aynı. `i18n-keys.test.ts` yeşil.

**Kapsam.** Yalnızca iki dosya değişmiş (frontend-engineer yolu), +1/-1. `TL onayı:` ve `Denetim:` satırları var.

**DÜŞÜK-2.** "Eylem yok, sunucu ölçümünde izlenecek" kararını not aldım.

Koşulan testler:
- `cd frontend && npx vitest run src/i18n-keys.test.ts` → 0; 4 test geçti.
- `npx prettier --check` (iki dosya) → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` (tek başına) → 0; 14 commit denetlendi, 0 sorunlu.
- `npx tsc -b --noEmit`, `npm run lint` ve görsel doğrulama koşulmadı. Değişiklik yalnızca bir metin dizesi; tam koşu teslim kapısında yapılacak.

Doğrulanamayan risk: API `auto` kipindeki otomatik onay "otonom görev" sözüne açıkça girmiyor. Metin sohbet ve görev bağlamında yeterli; bu bir bulgu değil, yalnızca not. Bunun dışında yok.

Dosyalar:
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/step-behavior.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/locales/en/assistants.json
