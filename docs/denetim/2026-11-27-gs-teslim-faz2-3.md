PLAN SÜRÜMÜ: `a2f65fca7f3027623ce97195b4e131cacd6cf211` — `docs/planlar/GS.md` (sürüm 14)
KARAR: UYGUN
ÖZET: Bulgu 1 (plan test listesindeki iki eksik düzenleyici testi) e7087efa'da karşılandı. Bu commit d94abbdf'ye göre yalnızca bir test dosyasına ve dört `docs/denetim/` kaydına dokunuyor. Kapsam, plan sürüm 14 ile aynı; açık şart kalmadı.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-27-gs-teslim-faz2-2.md`):
1. Bulgu 1 (analiz kapalı uyarısı ve sunucu 422'si testleri) → karşılandı.
   - Uyarı testi: `frontend/src/features/assistants/components/wizard/outcome-card.test.tsx`
     - (a) `useTenantLimits`, `voice_call_analysis: 0` dönecek şekilde taklit ediliyor; kartta `role="status"` "Kurumda görüşme analizi kapalı" görünüyor.
     - Değer 1 iken uyarı görünmüyor (K3).
   - 422 testi:
     - (b) `validation_error` 422, `field: "definition.outcome"` ile gönderiliyor.
     - Gerçek `applyServerError` ve gerçek `FIELD_NAMES` (`wizard-values.ts`, bu commit'te değişmedi) üzerinden hata `errors.root`'a düşüyor.
     - `errors.outcome` boş kalıyor.
     - Formun altında çizim `assistant-wizard.tsx:350`'deki mevcut `InlineError` ile yapılıyor (K16).
   - Ölçüm: `npx vitest run …/outcome-card.test.tsx` → 1 dosya, 4 test geçti.
2. Önceki şart 1 (tarayıcı) → önceki kayıtta karşılandı. Analitik kısmı TL kararıyla kapandı (`2026-11-27-tl-karar-gs-teslim-tarayici.md`).

Kayıt ve trailer:
- e7087efa iletisinde `TL onayı:` satırları, `Denetim: …gs-tasarim-14.md @ a2f65fca…` ve test dosyası için ana oturum kaydına atıflı `TL istisnası:` var.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → "13 commit denetlendi, 0 sorunlu", çıkış 0.

ÖNERİLER (karar etkilemez):
- Test (b), `assistant-wizard.tsx`'teki kod eşlemesini (`tool_limit_reached`, `assistant_limit_reached`) satır içinde kopyalıyor. Asıl ölçülen yol doğru: `FIELD_NAMES` ve `applyServerError` gerçek. Ama sihirbazın eşlemesi değişirse bu test fark etmez. İleride eşleme sihirbazdan dışa açılıp testte o kullanılabilir.
- Yöneticinin yazdığı takipler TL teslim raporuna ve açık işler listesine girmeli:
  - sunucuda analitik ekranının görüntüsü;
  - yerel `gateway_unavailable` hatası;
  - ertelenen DÜŞÜK'ler;
  - §13 "veri üretilemeyen ekran" boşluğu;
  - `schemas.ts` bölme biçimi.
- Önceki iki kaydın önerileri aynen geçerli.

Koşulan testler (HEAD e7087efa; çalışma ağacında yalnızca kapsam dışı iki izlenmeyen yol):
- `git diff d94abbdf..HEAD -- frontend` → yalnızca `outcome-card.test.tsx` (+51/−3).
- `npx vitest run src/features/assistants/components/wizard/outcome-card.test.tsx` → 4 passed.
- `npx tsc -b --noEmit` → 0; `npx prettier --check src e2e` → 0; `npx eslint src/features/assistants` → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0.
- Tam koşu yeniden yapılmadı: değişen yalnızca tek bir test dosyası. d94abbdf'deki kendi koşumum geçerli: pytest 3983 passed, ön yüz kapıları 0, vitest tam takım 0, voice-agent 59 passed.

Doğrulanamayan risk:
- Analitik ekranının gerçek veriyle tarayıcı görüntüsü sunucudaki ilk ölçüme kadar görülmemiş olacak (TL kararı).
- Tarayıcı gözlemleri yöneticinin kaydına dayanıyor.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/outcome-card.test.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/assistant-wizard.tsx
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-teslim-faz2-2.md
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-tl-karar-gs-teslim-tarayici.md