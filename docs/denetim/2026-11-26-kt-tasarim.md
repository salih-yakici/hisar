PLAN SÜRÜMÜ: `73c46468a7ac76a334097a532b219ec5f2312a5d` — `docs/planlar/KT.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Kapsam, yığın ve S2 açısından plan doğru yerde: yalnızca `features/landing`, renkler CSS'te, yeni paket yok. Ama planın "ölçüldü" diye yazdığı Tailwind tespiti yanlış ve plan, bu tespite dayanarak yama sayılacak bir çözümü seçenek olarak açık bırakıyor (§1.1, §12). Bunun yanında katalog bölümüne ton verilemiyor, ölü kod zinciri eksik listelenmiş, design-dna için sahiplik ve adım yanlış, ADR eki taslağı eksik. Şartlar plana işlenip TL'ye gösterilmeden kod yazılmaz.

Önkoşul: `python3 .github/scripts/tl_approval.py main 73c46468` → çıkış 0 ("1 commit denetlendi, 0 sorunlu"). Commit iletisinde `TL onayı: 2026-11-26 — "Önerilerle onayla (Önerilen)"` satırı var. `git diff 73c46468 -- docs/planlar/KT.md` boş. TL istisnası kaydı `docs/denetim/2026-11-26-tl-karar-kt-ana-oturum.md` aynı commit'te; geçerliliği "yalnızca KT kod adımları 1–5".

Doğrulananlar:
- §8, yeni teknoloji yok: `frontend/package.json:35-36` içinde `lucide-react ^1.50.0` ve `motion 14.6.0`; kurulu sürümler de 1.50.0 ve 14.6.0. Plandaki altı ikon `node_modules/lucide-react/dist/esm/icons/` altında var (landmark, shield-check, file-text, cog, shopping-bag, zap). Motion ADR-090'a göre yalnızca `features/landing` altında kullanılabilir; plan da yalnızca orayı kullanıyor.
- S2: `frontend/src/test/rules/style.ts:29-37` (`colorLiterals`) yalnızca .ts/.tsx dosyalarını tarar, CSS'i taramaz. İzin listesinde yalnızca `components/shared/fabreon-mark.tsx` var (`code-standard.test.ts:27`). Plandaki desen (renk CSS'te, TSX'te `var(--…)` ya da ton anahtarı) S2'ye uyuyor. Bugünkü `trust-sections.tsx:49` satır içi stilde yalnızca `var()` kullanıyor.
- LightBeams yalnızca `hero/hero.tsx:8,110`'da kullanılıyor, başka yerde yok; kaldırılması doğru. Zincirin kalanı için bulgu 3'e bakın.
- e2e (`frontend/e2e/landing.spec.ts`): baktığı yerler şunlar. (1) Hero `figure` aria-label'ı `/silikon ve GPU, Model Hub/`: plan değiştirmiyor; "en altta Türkiye haritası" ifadesi harita kaldığı için doğru kalıyor. (2) `#services li` içinde GraphRAG / Yakında: dokunulmuyor. (3) `Başla` → register: korunuyor. (4) `#faq summary`: korunuyor. (5) Sayfa navigasyonunda "Güvenlik" → `#security`: `SecuritySection` yeniden yazılıyor, `id="security"` planda açıkça yazmıyor (şart 6). (6) Yatay taşma yok: adım 3'te ölçülüyor.
- Contrast hesabım (WCAG): beyaz/`#C91268` 5,57:1 (plan 5,9 diyor, yine de AA geçer); `#C6FF3A`/`#0B2B39` 12,5:1; `#A9B6C1`/`#061827` 8,7:1; `#8FA3AF`/`#05324F` 5,09:1.
- K6 (yalnızca `e2e/landing.spec.ts`) TL tarafından istenmiş sayılır; §9 tablosuna uyuyor.

BULGULAR (önem sırasıyla):
1. [ANAYASA §1.1, §6, §12] `docs/planlar/KT.md` › Bugün, 3. madde ve Adım 1. Plan, "Tailwind `bg-secondary`/`bg-card`/`bg-background` tema değişkenini `.landing-theme` altında değil kökte çözüyor" tespitini ölçülmüş olarak yazıyor ve çözüm olarak "bu yardımcıların `.landing-theme` kapsamlı karşılıkları ya da `@theme` eşlemesi"ni açık bırakıyor. Tespit yanlış.
   - Kanıt: `frontend/src/index.css:21` `@theme inline` ve `--color-secondary: var(--secondary)`. Derlenmiş çıktı `dist/assets/index-jG_tfUoJ.css`: `.bg-secondary{background-color:var(--secondary)}`, `.bg-background{background-color:var(--background)}`. Yani yardımcı sınıf değişkeni öğenin kendisinde, kalıtımla çözüyor.
   - Kanıt: `.dark.landing-theme` zaten `--secondary: #2a2d3a` ve `--background: #21232e` tanımlıyor (`hero/landing.css:6-28`). Kök `div.dark.landing-theme` (`landing-page.tsx:30`) bu değeri bütün alt öğelere geçiriyor.
   - Önizlemede değerin değişmemesinin en olası sebebi, değişkenin `:root`/`html` üzerinde ezilmesi. `.dark.landing-theme` kendi tanımını taşıdığı için kökteki değeri gölgeler.
   - Plandaki iki seçenek de kabul edilemez. Yardımcı sınıfın landing kapsamlı karşılığını yazmak, Tailwind'in tema mekanizmasını atlayıp belirti bastırmaktır (§1.1). `@theme` değiştirmek `index.css`'e, yani portal temasına dokunur; bu kapsam dışıdır.
   - Düzeltme: Bugün maddesi düzeltilsin. Adım 1 "yalnızca `.dark.landing-theme` içindeki token değerleri değişir; yardımcı sınıf kuralı yazılmaz, `index.css` değişmez" diye yazılsın.
2. [ANAYASA §4.1, §6.1 Ç1; amaç uyumu] `KT.md` › Bölüm zeminleri ve geçişler. Ton sırası "katalog lacivert"i içeriyor, ama `CatalogSection` `Section` kullanmıyor; ham `<section>` kullanıyor (`catalog-developers-sections.tsx:15`, tam genişlik kayan şerit). Yalnızca `Section`'a `tone` prop'u eklemek katalog bölümüne ulaşmaz; katalog için ikinci, plansız bir yol yazılır.
   - Düzeltme: plan 11 bölüm için tek bir mekanizma seçip yazsın. Daha basit ve eşdeğer yol şu: `lp-tone-*` sınıfları mevcut `className` prop'uyla verilir, `Section`'a yeni prop eklenmez, katalog da aynı sınıfı alır. Diğer seçenek `tone` prop'u ile katalog için açık yolun birlikte yazılmasıdır.
   - Ek not: `Section` zaten tam genişlikte (en dar `max-w` iç `div`'de). `::before` için `100vw` gerekmez, `inset: 0` yeterli.
3. [ANAYASA §4.2 ölü kod] `KT.md` › Dosya listesi. LightBeams'in kaldırılması tek bileşenle bitmiyor; geride kalacak ölü kod şunlar:
   - `turkiye-map.tsx:11` `const { branches: BRANCHES, twigs: TWIGS } = beams()`
   - `scene-data.ts:166` `beams()` (dosya, plan listesinde yok)
   - `landing.css:381-411` `.hx-beam`, `.hx-br*`, `.hx-cone`; `:449` `@keyframes hx-beamrun`; varsa bunların azaltılmış hareket kuralları
   - Düzeltme: `scene-data.ts` dosya listesine ve Adım 2'ye eklensin. Zincirin tamamı silinsin. Hero ve landing-page belge yorumlarındaki "ondan yükselen ışık" ve "güvenlik halkaları" ifadeleri güncellensin.
4. [ANAYASA §10 › Kapsam, §11; team-workflow sahiplik matrisi "alan belgeleri → değişen kodun sahibi, kodla aynı commit'te"] `KT.md` › Adımlar, adım 0.
   - `docs/design-dna.md` bir alan belgesi: `tl_approval.py:39,46` onun için `Denetim:` satırı ister. Sahibi frontend-engineer ve kodla aynı commit'te değişmeli.
   - Plan onu kodsuz adım 0'a ve "yönetici" sahipliğine koyuyor. TL istisna kaydı ise yalnızca "kod adımları 1–5"i kapsıyor; adım 0 kayıt dışında kalıyor.
   - Düzeltme: design-dna değişikliği adım 1'in (palet) commit'ine taşınsın; `TL istisnası:` ve `Denetim:` satırları onunla birlikte gelsin. Adım 0'da yalnızca ADR-090 eki kalsın. ADR ajan dışıdır: TL onaylı commit gerekir ve plan ADR commit'inin anayasa değişikliği incelemesinden geçeceğini yazsın (teslim kapısıyla birlikte olabilir).
5. [ANAYASA §10 ADR biçimi; ADR-090 Ek 2; design-dna Keycloak cümlesi] `KT.md` › Anayasa / ADR etkisi.
   - Çelişki: ADR-090 Ek 2 (`docs/adr/README.md`), Keycloak giriş, kayıt ve e-postalarının karşılama paletiyle (Charcoal, iris) aynı olduğunu söylüyor. `docs/design-dna.md:62` ise "değişirse karşılama sayfasıyla birlikte değişir" diyor.
   - K4 bu bağı bilerek ve geçici olarak koparıyor. Ek taslağı Keycloak'tan hiç söz etmiyor; design-dna için de yalnızca "K4'e göre" yazıyor, metin vermiyor. Böylece iki kayıt sessizce çelişik kalır.
   - Taslak K3'ü de (logo karosu Royal Blue) yazmıyor. design-dna tablosunda bugün `primary` satırı "birincil buton, logo karosu, odak" diye; birincil eylem magentaya geçince bu satırın bölünmesi gerekir.
   - Taslakta reddedilenler ve geri dönüş koşulu yok. Aynı gün KV'de ADR-089 ek 6 için aynı eksik şart olmuştu.
   - Düzeltme: ek metnine şunlar yazılsın: (a) "Keycloak teması (Ek 2) bu ekle değişmez; ayrı planla uyumlanana kadar eski paletle kalır" ve takibin yeri. (b) Logo karosu Royal Blue kalır (K3). (c) Reddedilenler: Keycloak'ı bu plana katmak, turkuaz → magenta harita, beş madde. (d) Geri dönüş koşulu: değerler yalnızca `.landing-theme` token'larında olduğu için eski değerlere dönülür. (e) TL'nin sözü `<söz>` yerine aynen yazılsın.
   - design-dna Keycloak cümlesinin yeni metni ve tablonun `primary` / logo satırları planda aynen verilsin.
6. [ANAYASA §10 adım 7; e2e uyumu] `KT.md` › Doğrulama.
   - (a) Reviewer adımı yok. K1 "kapılar (auditor, reviewer) alt ajan" diyor, ama Doğrulama bölümünde yalnızca teslim kapısı var. Teslim kapısından önce reviewer adımı eklensin.
   - (b) Yeniden yazılan `SecuritySection` için `id="security"` ve `aria-labelledby`'nin bir başlığa bağlı kaldığı açıkça yazılsın. Yeni h2 eklendiği için eyebrow'daki `id="security-title"`'ın nereye taşınacağı belirtilsin.
   - (c) Yörünge ve küre `<figure>` olarak yazılmasın. `e2e/landing.spec.ts:13` `page.getByRole("figure")` kullanıyor ve sayfada zaten iki `figure` var (`hero.tsx:99`, `models-agents-sections.tsx:16`); üçüncüsü riski artırır.

Şartlar (plana işlenip TL'ye gösterilecek, sonra yeniden denetim):
- Ş1: Bulgu 1. Bugün tespiti düzeltilir; Adım 1'de yalnızca `.dark.landing-theme` token değerleri değişir. Yardımcı sınıf karşılığı yazılmaz, `@theme` / `index.css` değişikliği yapılmaz.
- Ş2: Bulgu 2. Katalog dahil 11 bölümün ton mekanizması tek ve açık olarak yazılır.
- Ş3: Bulgu 3. `scene-data.ts` ve LightBeams'in bütün zinciri (veri, CSS, keyframes) dosya listesine ve Adım 2'ye girer.
- Ş4: Bulgu 4. design-dna adım 1 commit'ine taşınır; ADR eki adım 0'da kalır ve anayasa değişikliği incelemesi planda yazılır.
- Ş5: Bulgu 5. ADR eki metni Keycloak (K4), logo (K3), reddedilenler ve geri dönüş koşulunu içerir. design-dna Keycloak cümlesi ile `primary`/logo satırları aynen verilir.
- Ş6: Bulgu 6. Reviewer adımı; `#security` kimliği ve başlık bağı; yeni `figure` yok.

Şartların durumu (önceki kayıt varsa): önceki kayıt yok (ilk tasarım kapısı).

ÖNERİLER (karar etkilemez):
- Anayasa boşluğu (TL kararı): §4.1 madde 8 "400 satır sınırdır" diyor ve CSS'i hariç tutmuyor. Ama test (`architecture.test.ts:23-27`) yalnızca .ts/.tsx dosyalarını sayıyor. `landing.css` bugün 580, `sections.css` 444 satır ve plan ikisini de büyütüyor (katman, kurdele, küre, ton, yörünge, kart). Plan yeni CSS'i ayrı dosyalara koyabilir, ör. `sections/security-orbit.css`, `sections/tones.css`.
- Anayasa boşluğu: aynı gün ikinci kez "kod ana oturumda" TL istisnası kullanılıyor. KV kaydı "başka planda gerekirse ADR-098 ekiyle" diyordu. Sahiplik matrisi ile ek 5 madde 4'ün bu düzene oturmadığı KV kaydında da yazılı. Kalıcı ADR-098 eki öne alınabilir.
- Contrast değeri planda 5,9:1 yerine 5,57:1 olarak düzeltilebilir.
- `SecuritySection` ve `SolutionsSection` için 6 `li > h3` ile ton sınıfını ölçen küçük bir Testing Library testi, görsel doğrulamanın yanında yapısal bir regresyon koruması sağlar.
- Doğrulanamayan risk: `landing.spec.ts:13` `getByRole("figure")` bugün de iki öğeyle eşleşiyor gibi görünüyor (Playwright strict mode). K6 kapsamında e2e koşulursa KT'den bağımsız olarak kırılabilir. E2E'yi koşmadım.
