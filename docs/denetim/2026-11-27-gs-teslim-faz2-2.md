PLAN SÜRÜMÜ: `a2f65fca7f3027623ce97195b4e131cacd6cf211` — `docs/planlar/GS.md` (sürüm 14)
KARAR: ŞARTLI UYGUN
ÖZET: Şart 1 karşılandı: sihirbaz tarayıcıda doğrulandı, analitik kısmı TL'nin yazılı kararıyla bileşen testine bırakıldı. Kanıtı yeniden okurken ilk turda kaçırdığım bir eksik buldum: planın test listesindeki iki düzenleyici testi yok. Kod değişmedi (HEAD d94abbdf; index'te yalnızca üç `docs/denetim/` kaydı var). Bu karar push izni değildir.

BULGULAR (önem sırasıyla):
1. [ANAYASA §13, §9; teslim kapısı bak 1 ve 9; plan "Testler" › Portal] Planın onaylı test listesinde düzenleyici için "sunucu 422'si … ; analiz kapalı uyarısı" maddeleri var. İkisinin de testi yok. İlk turda bunu kaçırdım (§12 gereği burada düşüyorum).
   Kanıt: `grep -rln "analizi kapalı|voice_call_analysis" frontend/src` yalnızca şunları buluyor: `outcome-card.tsx`, `locales/en/assistants.json`, `tenant-limits/defaults.ts`, üretilen tipler, `limits/labels.ts`. Bir test dosyası yok. `outcome-card.test.tsx` yalnızca iki durumu ölçüyor: gizli alanın hatası ve ses kapalıyken uyarı. Uyarı (K3, TL kararı) tarayıcı kaydında da görülmemiş (`2026-11-27-gs-teslim-faz2-tarayici.md`'de geçmiyor).
   Sunucu 422'si `assistant-wizard.tsx:350`'deki `errors.root` ile gösteriliyor. Bu origin/main'de de olan, bu fazda değişmeyen bir mekanizma. Ama sonuç şemasıyla ilgili bir 422'nin formun altına düştüğünü ölçen test yok. Yöneticinin "bileşen testinde" demesini doğrulayamadım.
   Düzeltme: `outcome-card.test.tsx`'e (plan 5b yolu, sahibi frontend-engineer, ana oturum TL kaydıyla) iki test eklenir:
   (a) `useTenantLimits` `voice_call_analysis: 0` dönünce "Kurumda görüşme analizi kapalı" uyarısı görünür, 1 dönünce görünmez;
   (b) sihirbaz kaydı sunucudan 422 (`validation_error`, studio `_fail` iletisi) alınca ileti formun altında (`root`) görünür.
   Ardından hedefli `npx vitest run src/features/assistants`, `tsc -b`, `lint`, `prettier` koşulur, commit atılır ve teslim kapısı yeniden çağrılır.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-27-gs-teslim-faz2.md`):
1. Şart 1 (ekranın son hâli tarayıcıda) → karşılandı (kısmen kanıtla, kalanı TL kararıyla).
   - Sihirbaz: `2026-11-27-gs-teslim-faz2-tarayici.md` d94abbdf'den derlenmiş imajlarla görüldü. Görülenler:
     - 1440×900 ve 390×844 (390'da `scrollWidth` = `innerWidth`);
     - şablonun ses kanalı ve sonuç kartı;
     - kapalı ama alanlı kart;
     - tam sayı koşulunda 11 değerinin reddi;
     - ses kapalıyken `role="alert"` uyarısı;
     - Tab sırası ve 3 px `:focus-visible` halkası.
   - Analitik (liste, CSV düğmesi, detaydaki sonuç bölümü): yerelde görüşme yok. TL'nin yazılı kararı `2026-11-27-tl-karar-gs-teslim-tarayici.md` § 2: "Bileşen testi yeter" (söz aynen). Kapsam `calls.test.tsx`'teki üç test; ilk turda okudum, geçiyorlar.
   - Kendim tarayıcıda açmadım; kanıt yöneticinin kaydıdır.

ÖNERİLER (karar etkilemez):
- Anayasa boşluğu: §13 › Ekran şartından yazılı TL kararıyla vazgeçmeyi yalnızca "erişimi yalnızca TL'de olan hesabın arkasındaki ekran" için öngörüyor (ANAYASA:845-848). Analitik ekranı bu sınıfta değil. Buradaki vazgeçmeyi TL'nin tek seferlik kararı olarak kabul ettim, ama genel bir maddesi yok. TL, ANAYASA §13'e "veri üretilemeyen ekran" durumunu ekleyip eklemeyeceğine karar vermeli.
- TL kararındaki takip ("gerçek görüntü sunucudaki ilk ölçümde") izlenebilir bir yere yazılmalı: plan "İleride" ya da açık işler listesi. Yerel model geçidinin `gateway_unavailable` hatası ayrı iş olarak kayda geçmeli.
- Önceki kaydın önerileri aynen geçerli.

Koşulan testler:
- `git status --porcelain` → yalnızca üç yeni `docs/denetim/` kaydı (index) ve kapsam dışı iki izlenmeyen yol. `git diff HEAD --stat` → 3 Markdown dosyası, kod yok. HEAD d94abbdf.
- Arama: `grep -rln "analizi kapalı|voice_call_analysis" frontend/src` (sonucu yukarıda); `git grep errors.root origin/main -- assistant-wizard.tsx` → satır 348 (önceden var olan mekanizma).
- Tam koşu yeniden yapılmadı: kod değişmedi, önceki turdaki koşum (pytest 3983 passed, ön yüz kapıları 0) geçerli.

Doğrulanamayan risk:
- Tarayıcı gözlemleri yöneticinin kaydına dayanıyor; ekran görüntülerini görmedim.
- Analitik ekranının gerçek veriyle görüntüsü sunucudaki ilk ölçüme kadar görülmemiş olacak.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-teslim-faz2-tarayici.md
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-tl-karar-gs-teslim-tarayici.md
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/outcome-card.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/outcome-card.test.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/assistant-wizard.tsx
- /Users/salihyakici/Documents/hisar/docs/planlar/GS.md