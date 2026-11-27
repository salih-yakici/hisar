PLAN SÜRÜMÜ: `75f84b17887f85a15036c4a7da50bacb94feff31` — `docs/planlar/CK.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Plan doğru yerde, yığının içinde ve yalnızca CSS ile yapılıyor. Yama yok, yeni teknoloji yok. Tek eksik var: yeni `FrameViz` eski görselin yerine geçince eski görselin CSS kuralları kullanılmaz hale geliyor, plan bunların silinmesini dosya listesine yazmamış (§4.2 madde 8). Bu şart plana işlenip TL'ye gösterilmeden kod yazılmaz.

Ön koşullar (kendim doğruladım): Commit iletisinde `TL onayı: 2026-11-27 — "Onayla (Önerilen)" …` satırı var. `git diff 75f84b17 -- docs/planlar/CK.md` boş, HEAD = 75f84b17. Kodu ana oturumun yazması için kayıt `docs/denetim/2026-11-27-tl-karar-ck-ana-oturum.md` mevcut; plan, kod commit'inde `TL istisnası:` satırını öngörüyor.

BULGULAR (önem sırasıyla):
1. [ORTA] [ANAYASA §4.2 madde 8: "Ölü kod … yok. Silinen davranışın kodu da silinir."] Eski görselin CSS'i ölü kalacak ve dosya listesinde silinmesi yok.
   Dosya: frontend/src/features/landing/components/sections/sections.css:253–255, :315–319; frontend/src/features/landing/components/hero/landing.css:471–473
   Sorun: `.lp-spin` sınıfını ve `@keyframes lp-spin`'i yalnızca `FrameViz` kullanıyor (services-sections.tsx:112). `.lp-orb-glow` sınıfının da tek kullanıcısı `FrameViz` (services-sections.tsx:114; security-orbit.css'teki `lp-orb-glow-ring` ve `@keyframes lp-orb-glow` ayrı adlar, bu silmeden etkilenmez). Plan `FrameViz`'i yeniden yazıyor ama bu kurallar dosya listesinde yok. Plan yalnızca "sections.css'e yeni stil eklenmez" diyor.
   Kanıt: `git grep -n "lp-spin\|lp-orb-glow" -- frontend/src` çıktısında bu sınıflar yalnızca bu satırlarda geçiyor.
   Çözüm: Dosya listesine iki satır ekle: `sections.css` için ".lp-spin ve @keyframes lp-spin silinir", `landing.css` için ".lp-orb-glow silinir" (sahip frontend-engineer). Adım 1'in doğrulamasına da `git grep -n "lp-spin\|\.lp-orb-glow\b" -- frontend/src` → boş eklensin. Bu silme sections.css'i 400 satıra yaklaştırır; yeni stil eklenmediği için §4.1 madde 8 belirsizliği büyümez.

Sorduğun noktalar:
- **`@property` ve `conic-gradient` (§6, §8):** İkisi de CSS standardı; yeni teknoloji ya da bağımlılık değil. §8 satır 532 (React, TypeScript, Vite, Tailwind) ve satır 568 ("sürekli döngüler CSS") ile docs/10:120 ve :136 bu yolu zaten gösteriyor.
  - `@property` yığında zaten yayında: Tailwind v4 derlenmiş CSS'e kendi `@property --tw-*` tanımlarını yazıyor (`frontend/dist/assets/*.css`: `@property --tw-animation-delay` …). Yani yığının kendi mekanizması.
  - `conic-gradient` ve `mask` için depoda örnek var: `security-orbit.css:42–57`.
  - MDN'e göre `@property` "Baseline 2024, newly available" (Temmuz 2024'ten beri bütün güncel tarayıcılarda). Desteklemeyen tarayıcı kuralı yok sayar, açı canlanmaz. Planın "durağan kenar kalır, bozulma olmaz" iddiası bununla tutarlı.
  - SVG `rect` yolunun reddedilme gerekçesi (değişken genişlikte `preserveAspectRatio="none"` köşe yarıçapını bozar) doğru. Motion kullanmamak docs/10 kuralına uygun.
  - Yama değil: ışık, seçilen mekanizmanın (CSS animasyonu) kendisiyle yapılıyor.
- **Yeni CSS dosyası ve S2:** S2 renk değişmezini yalnızca TS/TSX'te arıyor. `style.colorLiterals` taramayı `scan.ts` kaynaklarıyla yapıyor, bunlar `.ts`/`.tsx` dosyaları. Kuralın adı da "renk değişmezi yalnızca CSS'te …". design-dna:65–66 bölüm renklerinin yerini "landing CSS dosyaları (`hero/*.css`, `sections/*.css`)" olarak tanımlıyor. `sections/frame-layer.css` bu kümenin içinde ve emsali var (`security-orbit.css`, `solutions.css`, `tones.css`). Renk değerleri Ek 4 / Ek 5 paletinde: `#08D1D1`, `#7FE6E6` (design-dna:57, 60 "harita turkuaz → açık turkuaz"), lime küçük işaret ve rozet (design-dna:59), magenta yok (Ek 5 "cümbüş yalnızca kürede").
- **Test planı ve i18n:** §9 seviyesine uygun bir bileşen testi planlanmış, E2E yok; bu doğru. `i18n-keys.test.ts`, `k("…")` ile yazılan her anahtarın İngilizcesini istiyor; yedi yetenek anahtarı `content.ts` içinde `k()` ile yazılırsa bu test kapsar. Bugün bu anahtarların hiçbiri yok, plan bunu doğru ölçmüş. İki uygulama ayrıntısı var (karar etkilemez, aşağıda öneri 1 ve 2): servis adları sayfada başka kartlarda da `h3` olarak geçiyor, bu yüzden test `within(<çerçeve kartı>)` ile sınırlanmalı, yoksa çoklu eşleşme olur. "RAGaaS" anahtar değil, düz dize.
- **`aria-hidden` ve CSS ile sütun değişimi:** Erişilebilirlik sorunu yok. Görselde odaklanabilir öğe yok ve görsel erişilebilirlik ağacının dışında. Okuma ve odak sırası DOM'u izliyor: önce `h3`, sonra `p`. WCAG 1.3.2 (anlamlı sıra) ve 2.4.3 (odak sırası) açısından sorun yok. Anlamı açıklama taşıyor; landing.json:58'deki metin yedi yeteneği tek tek sayıyor, kendim doğruladım. Uygulamada şuna dikkat: sütun değişimi yalnızca grid yerleşimiyle (grid alanları ya da sütun atama) yapılmalı, `h3` ile `p` arasındaki sıra değişmemeli.

Şartın durumu (önceki kayıt yok): ilk tasarım kapısı.
- Ş1 (bulgu 1) → karşılanmadı.

Koşulan testler:
- `cd frontend && npx vitest run src/features/landing src/i18n-keys.test.ts src/code-standard.test.ts` → çıkış 0, "Test Files 3 passed (3), Tests 48 passed (48)". Bu, değişiklik öncesi taban ölçümü.
- E2E koşulmadı (TL istemedi).

Doğrulanamayan risk:
- Rozetler kenar çizgisini kendi zeminiyle kesecek (plan: "zemin kart rengi"). `.lp-tile` zemini yarı saydam ya da geçişli ise düz bir rozet zemini kartla tam örtüşmez. Bunu yalnızca planın adım 1'deki ekran görüntüsü gösterir.
- 1024 px'te görsel sütunu yaklaşık üçte iki genişlikte (~600 px). Üst kenara oturan dört rozet EN metinlerle sığacak gibi görünüyor ama ölçülmedi. Planın "öğe kutuları ölçülür" adımı bunu kapsıyor.
- `.lp-tile` `overflow: hidden` (sections.css:106). Kenarın üstüne taşan rozet ya da ışık yayı kartın kenarında kırpılabilir.

ÖNERİLER (karar etkilemez):
1. Beş servis çipi `SERVICES` listesinden (frame dışındakiler) türetilsin, adlar elle tekrar yazılmasın. Ad değişince görsel kendiliğinden güncel kalır; `RAGaaS` düz dizesi de tek yerde durur.
2. Testteki metin sorguları çerçeve kartıyla sınırlansın (`within`).
3. CSS'te ham onaltılık değerler yerine mevcut tokenler kullanılsın: `var(--iris-1)`, `var(--lp-label)`, lime nokta için `var(--iris)`. S2 bunu zorunlu tutmuyor; amaç palet tek kaynakta kalsın.
4. Anayasa boşluğu, bu planın dışında ve önceden var: `hero/landing.css` 481 satır, `sections.css` 422 satır. §4.1 madde 8'in CSS'i kapsayıp kapsamadığı TL kararını bekliyor (KG'den sürüyor).

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/CK.md
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/sections/services-sections.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/sections/sections.css
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/hero/landing.css
- /Users/salihyakici/Documents/hisar/frontend/src/code-standard.test.ts
- /Users/salihyakici/Documents/hisar/frontend/src/test/rules/style.ts
- /Users/salihyakici/Documents/hisar/docs/design-dna.md
