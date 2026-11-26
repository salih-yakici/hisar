# KT — Karşılama teması: yeni palet, bölüm geçişleri, katman renkleri, güvenlik yörüngesi, sektör kartları

**Durum: sürüm 2 (2026-11-26). TL onaylı; denetmen tasarım kapısı bekliyor.** TL onayı (sürüm 2): 2026-11-26 —
"Onayla (Önerilen)". Sürüm 1 TL onaylı (2026-11-26 — "Önerilerle onayla (Önerilen)",
K1–K6 önerilen); tasarım kapısı ŞARTLI UYGUN (`docs/denetim/2026-11-26-kt-tasarim.md`). Sürüm 2 yalnızca o kaydın altı
şartını ve önerilerini işler (Sürüm notu, sonda); K1–K6 değişmez.

- **Kaynak / TL isteği (aynen, sırayla):** "https://hazelcast.com/ bu sitenin renk temasını incele, welcome page'i hero'daki
  görselleri bozmadan bu renk temasına çevirmek istiyorum, ayrıca arka planda ki kavisli renklerde güzel, bizimde öyle bir
  temamız olsun. Güvenlik ve KVKK kısmını şu görseldeki gibi yap, Önce tasarım çalış artifact olarak sonra uyarlayalım." ·
  "kvkk sayfasındaki çember içinde bulunan veri yazısını kaldır, o kürenin içindeki noktları animatik yap, küre de animatik
  kalp atışı gibi hareket edebilir, hero'da ki katmanlı yapıyı bozma … sadece rengi değiştir." · "türkiye ile katmanlı yapı
  arasındaki bağlanan çizgileri kaldır. Türkiye haritası da daha yatay dursun katmanlarla aynı eğimde olsun" · "kısımlar
  arası geçiş anlaşılır olmalı, evet başka bir parta geçtim hissini vermeli … Sektörel çözümlerde ki kartlar … okunabilir
  ayrı ayrı koyman lazım, sektör bazında" · "dört tonlu olsun, parlaklığını kıs biraz … katmanların rengi şu kalp gibi atan
  küre gibi" · "B olsun. Başlayalım uyarlamaya."
- **Onaylı tasarım:** tuval `https://claude.ai/artifact/Ecv6i4MHcxyqxmiXMM1QnT` (Hero, Güvenlik ve KVKK — yörünge, Renk
  paleti, Sayfanın bölümleri, Sektörel çözümler, Katman rengi seçenek **B**). Bu plan tuvaldekini koda çevirir; tuvalin
  görüntüleri gerçek sayfadan, önizlemede yalnızca CSS değişkeni değiştirilerek alındı (uygulanabilirlik kanıtı).
- **Kapsam dışı:** Keycloak teması (`infra/keycloak/themes/hisar`, K4), portal teması (yalnızca `.landing-theme`),
  içerik / bölüm sırası, Motion dışı yeni hareket kütüphanesi.
- **Boyut:** orta, yalnızca ön yüz (`frontend/src/features/landing`, `locales/en/landing.json`) ve belge
  (`docs/design-dna.md`, ADR-090 eki). Göç, API, arka uç yok.

## Bugün (ölçüldü)

- Tema `hero/landing.css` `.dark.landing-theme`: zemin Charcoal `#21232E`, birincil Royal Blue `#105BFF`, iris
  `#5EEAD4 → #8B5CF6`, `--iris #7CF2DE`, mürekkep ölçeği `--lp-ink-1…9`, `--lp-node`, `--lp-fan-*`, `lp-*` ışık sınıfları
  (satır 1–45, 505–580). `sections/sections.css` içinde sabit renkler: `.lp-cta` iris geçişi (6–26), `.lp-gb > .in`
  `#252836` (102), `.lp-rail-dot` `#21232e` (169), birkaç `rgb(94 234 212 …)` / `rgb(139 92 246 …)` geçişi.
- Tailwind yardımcıları (`bg-secondary`, `bg-card`, `bg-background` …) değişkeni öğede çözer
  (`index.css:21` `@theme inline`, `--color-secondary: var(--secondary)`; derlenmiş `.bg-secondary{background-color:
  var(--secondary)}`) ve `.dark.landing-theme` (`landing-page.tsx:30`) bu değişkenleri alt öğelere geçirir. Yeni değerler
  yalnızca `.dark.landing-theme` token'larında yazılır; yardımcı sınıf kuralı yazılmaz, `index.css` değişmez (sürüm 1'deki
  "kökte çözüyor" tespiti yanlıştı; tasarım kapısı bulgu 1).
- Hero (`hero/hero.tsx:100–112`): `figure` → `.hx-box` → `TurkiyeMap`, `LightBeams` (harita ile yığın arası ışık
  çizgileri), `SlabStack` (4 `.hx-slabw`, alttan üste: silikon, Model Hub, kurum bilgisi, agent'lar), `SlabTags`.
  Levha: `rotateX(58deg) rotateZ(-42deg)` (`landing.css:95`); harita `perspective(1000px) rotateX(40deg)` (`:359`).
  Levha renkleri `var(--iris-1)` / `var(--iris-2)` / `var(--iris)` üzerinden (`slab-stack.tsx` satır içi geçişler dahil).
- `Section` (`sections/kit-parts.tsx:80–100`): tek zemin, `py-20 lg:py-28`; bölümler arası ayrım yok.
- `SecuritySection` (`trust-sections.tsx:66–110`): kale halkaları, ortada "Veri", dört köşede `SECURITY` (4 madde).
- `SolutionsSection` (`trust-sections.tsx:17–64`): 6 kart yelpaze (Motion döndürme), `--lp-fan-<n>`.
- Testler: `src/test/rules/style.ts` S2 — TSX'te renk değişmezi yok, renk CSS'te; `e2e/landing.spec.ts` hero figure
  `aria-label`, SSS, `#security` bağlantısı; `src/i18n-keys.test.ts` her `k()` için `locales/en` karşılığı.

## Hazır çözüm notu (§6)

| İhtiyaç | Karar |
|---|---|
| Renk değişimi | Mevcut CSS değişkenleri (`.landing-theme`); yeni token adları yalnızca gerekirse. Yeni paket yok |
| Katman başına renk | CSS: `.hx-art > .hx-slabw:nth-child(n)` üzerinde `--iris-1/2` (bileşen değişmez); etiket noktası için `SlabTags` aynı sıra |
| Bölüm zemini ve geçiş | Mevcut `className` ile CSS sınıfı (`lp-tone-teal/violet/navy`); `Section`'a yeni prop yok, ham `<section>` kullanan katalog da aynı sınıfı alır. Zemin `::before` (`inset: 0`), geçiş çizgisi `::after` (satır içi SVG `url()`) |
| Küre kalp atışı, nokta hareketi | CSS `@keyframes` (mevcut `lp-*` animasyon deseni), `prefers-reduced-motion`'da durur; Motion gerekmez |
| Sektör ikonları | `lucide-react` (kurulu): Landmark, ShieldCheck, FileText, Cog, ShoppingBag, Zap |

Hazelcast'ten yalnızca renk fikri alındı; logo, yazı tipi (PP Telegraf, ücretli), görsel ya da metin alınmaz.

## Tasarım

### Palet (`landing.css` `.dark.landing-theme`)

| Rol | Eski | Yeni |
|---|---|---|
| zemin | `#21232E` | Gece `#061827` (+ geçiş `#061827 → #05324F → #071828`) |
| yüzey (kart, çip, düğüm) | `#282B38` / `#252836` | `#062634`; ikincil `#0A2E40` |
| yazı / mürekkep | beyaz → `#7D8296` | Buz `#F0F6FF` → `#8FA3AF` (`--lp-ink-1…9` yeniden) |
| birincil eylem (`.lp-cta`, `--primary`) | Royal Blue / iris geçişi | Magenta `#C91268` (beyaz yazı 5,9:1), üzerine gölge |
| vurgu (`--iris`) | `#7CF2DE` | Lime `#C6FF3A` (koyu yazı `#0B2B39`) |
| `--iris-1 → --iris-2` (genel sahne, harita) | `#5EEAD4 → #8B5CF6` | Turkuaz `#08D1D1` → Magenta `#C91268` |
| başlık vurgusu | beyaz → gri | beyaz → turkuaz; tuvaldeki gibi seçili satırda turkuaz → lime |
| ışık lekeleri (`lp-glow-*`, `lp-closing-*`, `lp-core-orb`) | mavi / mor | turkuaz, mor `#7B2FF7`, magenta |

Metin kontrastı (WCAG): açıklama `#A9B6C1` / `#061827` 8,7:1; düğme beyaz / magenta 5,57:1; lime / `#0B2B39` 12,5:1;
`#8FA3AF` / `#05324F` 5,09:1.

### Hero

- Yapı ve hareket aynı (`SlabStack`, `TurkiyeMap`, `SlabTags`); yalnızca renk, harita eğimi ve çizgiler değişir.
- **Katman renkleri (TL: B, küre tonları, kısık):** alttan üste silikon mavi `#2F6BFF`, Model Hub mor `#7B2FF7`, kurum
  bilgisi magenta `#C91268`, agent'lar turuncu `#F5911E` (her katmanda ikinci ton bir adım açık). Levha yüzeyi ortak koyu
  petrol (renk kenarda, parıltıda ve öğelerde); `.hx-art` parlaklığı ≈ %82. Etiket noktası katmanın rengini alır.
- **Harita:** `LightBeams` hero'dan çıkar (bileşen başka yerde kullanılmıyorsa silinir); harita levhalarla aynı eğimde:
  `rotateX(58deg) rotateZ(-42deg)`, ölçek ve konum tuvaldeki gibi (`translate(4%, -2%) … scale(.86)`), renk mavi →
  magenta (K5).
- Arka planda kavisli kurdeleler (tuvaldeki gibi magenta–turuncu, mor, mavi–turkuaz; bulanık, düşük opaklık), hero
  altına; dekoratif `aria-hidden`.

### Bölüm zeminleri ve geçişler

- **Tek mekanizma, 11 bölüm:** her bölümün kök `<section>`'ına `lp-tone-teal` / `lp-tone-violet` / `lp-tone-navy`
  sınıfı mevcut `className` ile verilir (`Section` bileşeni `className` alıyor; `CatalogSection`'ın ham `<section>`'ı
  `catalog-developers-sections.tsx:15` aynı sınıfı doğrudan alır). Sınıf: zemin `::before` (`position: absolute; inset:
  0; z-index: -1`, `Section` zaten tam genişlik), üst kenarda kavisli ışık çizgisi `::after`. Hero ton almaz. Sıra
  (TL'nin onayladığı tuval): vizyon turkuaz · platform mor · servisler lacivert · Model Hub
  turkuaz · agent'lar mor · katalog lacivert · geliştiriciler turkuaz · çözümler mor · güvenlik lacivert · SSS turkuaz ·
  kapanış mor.
- Ton zeminleri: turkuaz `#05324F → #061827` + turkuaz / lime parıltı; mor `#150F3A → #0A1534` + magenta / mor parıltı;
  lacivert `#061827 → #071828` + hafif turkuaz. Geçiş çizgisi: turkuaz bölümde lime → turkuaz → mavi, mor bölümde
  turkuaz → magenta → turuncu, lacivertte mor → turkuaz → lime.

### Güvenlik ve KVKK — yörünge (`SecuritySection` yeniden)

- Ortada kalp gibi atan küre: conic halka (magenta, turuncu, beyaz, mor, mavi), dış parıltı, içi nokta dokusu. Animasyon
  1,6 sn çift vuruş (ölçek + parıltı), noktalar akar / döner / parıldar; `prefers-reduced-motion`'da hepsi durur. Küre
  içinde yazı yok (TL).
- Kesik çizgili yörünge, üstünde 6 ikonlu düğüm (lucide; dekoratif), maddeler düğümün yanında: üst, sağ üst, sağ alt,
  alt, sol alt, sol üst. Mobilde (< lg) küre üstte, maddeler altta tek sütun liste (bugünkü desen).
- Başlık: eyebrow "Güvenlik ve KVKK" (görsel etiket, `id` taşımaz) + `h2 id="security-title"` "Veriniz binadan
  çıkmaz." (hero metninden). Kök `Section id="security" labelledBy="security-title"` korunur (e2e sayfa
  navigasyonu → `#security`).
- Küre ve yörünge `<figure>` değildir (`e2e/landing.spec.ts:13` `getByRole("figure")`; sayfada zaten iki figure var):
  dekoratif `div aria-hidden`, maddeler `ul > li > h3 + p`.
- `SECURITY` 6 maddeye çıkar (sıra tuvaldeki): Veri Türkiye'de kalır · Kurumlar birbirini göremez · İçerik kaydedilmez ·
  Kişisel veri maskelenir (SSS cevabından) · Frontier modeller kurum kararı · Her işlem denetim kaydında (yeni metin, K2).

### Sektörel çözümler (`SolutionsSection` yeniden)

- Yelpaze kaldırılır; 3×2 ızgara (mobilde 1, tablet 2 sütun). Her kart: sektör ikonu, sektör adı (büyük harf, renkli),
  çözüm adı (22 px). Kart başına ton: bankacılık turkuaz, sigorta lime, kamu mor, üretim turuncu, perakende magenta,
  enerji mavi (renk CSS sınıfında, `SOLUTIONS` yalnızca ton anahtarı taşır). "Yakında" rozeti ve üç madde (onaylı, hazır,
  sizin verinizle) kalır. Görünüme girişte kartlar sırayla yükselir (mevcut `Reveal`), azaltılmış harekette durur.

### Erişilebilirlik ve davranış

- Dekoratif katmanlar `aria-hidden`; hero `figure` `aria-label`'ı değişmez (e2e ona bakıyor). Güvenlik maddeleri `ul > li`
  + `h3`; sektör kartları `ul > li` + `h3`. Odak halkası lime / turkuaz, `--ring`.
- Hareket: yeni animasyonların hepsi `@media (prefers-reduced-motion: reduce)` altında durur.

## Dosya listesi

| Dosya | Değişiklik | Adım |
|---|---|---|
| `frontend/src/features/landing/components/hero/landing.css` | palet token'ları; katman / harita / kurdele; `.hx-beam`, `.hx-br*`, `.hx-cone`, `@keyframes hx-beamrun` ve azaltılmış hareket kuralları silinir | 1, 2 |
| `frontend/src/features/landing/components/sections/sections.css` | sabit renkler yeni palete | 1 |
| `frontend/src/features/landing/components/sections/tones.css` (yeni) | `lp-tone-*` zemin ve geçiş çizgisi | 3 |
| `frontend/src/features/landing/components/sections/security-orbit.css` (yeni) | yörünge, düğüm, küre ve animasyonları | 4 |
| `frontend/src/features/landing/components/sections/solutions.css` (yeni) | sektör kartları ve tonları | 5 |
| `frontend/src/features/landing/components/hero/hero.tsx`, `turkiye-map.tsx` | `LightBeams` ve `beams()` kullanımı kaldırılır, kurdele katmanı; belge yorumları ("ondan yükselen ışık") güncellenir | 2 |
| `frontend/src/features/landing/scene-data.ts` | `beams()` silinir | 2 |
| `frontend/src/features/landing/components/sections/*-sections.tsx`, `landing-page.tsx` | bölümlere `lp-tone-*`; `landing-page.tsx` yorumundaki "güvenlik halkaları" güncellenir | 3, 4 |
| `frontend/src/features/landing/components/sections/security-section.tsx`, `solutions-section.tsx` (yeni; `trust-sections.tsx`'ten taşınır) | `SecuritySection`, `SolutionsSection` yeniden | 4, 5 |
| `frontend/src/features/landing/components/sections/trust-sections.tsx` | iki bölüm çıkar (SSS, kapanış kalır) | 4, 5 |
| `frontend/src/features/landing/components/sections/trust-sections.test.tsx` (yeni) | güvenlik 6 `li > h3`, sektör 6 `li > h3` ve ton sınıfı | 4, 5 |
| `frontend/src/features/landing/content.ts` | `SECURITY` 6 madde + ikon, `SOLUTIONS` ikon + ton | 4, 5 |
| `frontend/src/locales/en/landing.json` | yeni metinlerin İngilizcesi | 4, 5 |
| `docs/design-dna.md` › Karşılama sayfası paleti | palet tablosu ve Keycloak cümlesi (metin aşağıda), adım 1 commit'inde | 1 |
| `docs/adr/README.md` ADR-090 eki | yalnızca ADR, TL onaylı yönetici commit'i | 0 |

400 satır (§4.1 madde 8): yeni CSS ayrı dosyalarda (`tones.css`, `security-orbit.css`, `solutions.css`), `landing.css`
(bugün 580) ve `sections.css` (444) büyümez; `landing.css` LightBeams kuralları silinince küçülür. Güvenlik ve çözümler
ayrı TSX dosyalarına taşınır.

## Adımlar (adım başı commit; sahip `frontend-engineer`, belge adımı yönetici)

Yürütme (K1, TL onaylı): kodu ana oturum yazar, kapılar alt ajan; yalnızca KT'ye sınırlı TL istisnası
(`docs/denetim/2026-11-26-tl-karar-kt-ana-oturum.md`). Her kod commit'i: `TL istisnası: 2026-11-26 — "Önerilerle onayla (Önerilen)" — <yollar> (sahip: frontend-engineer, yönetici yazdı; kayıt docs/denetim/2026-11-26-tl-karar-kt-ana-oturum.md)`.

0. **ADR-090 eki — yönetici** (TL onaylı metin, aşağıda). Yalnızca ADR; `TL onayı:` satırı. Anayasa değişikliği
   incelemesi teslim kapısında yapılır (denetmen ADR metnini orada inceler).
1. **Palet ve yüzeyler + design-dna.** Yalnızca `.dark.landing-theme` token değerleri (`--background`, `--card`,
   `--primary`, `--secondary`, `--muted`, `--ring`, `--iris*`, `--lp-ink-*`, `--lp-*`), `lp-*` ışık sınıfları,
   `sections.css` sabitleri, `.lp-cta` magenta, başlık vurgusu. Yardımcı sınıf kuralı yazılmaz, `index.css` değişmez.
   `docs/design-dna.md` aynı commit'te (metin: Anayasa / ADR etkisi); commit `TL istisnası:` ve `Denetim:` satırlarını
   taşır.
   - Doğrulama: tsc, eslint, prettier, `npx vitest run src/code-standard.test.ts src/architecture.test.ts`; tarayıcıda
     hero ve iki bölüm, 1440 ve 390 ekran görüntüsü.
2. **Hero: katman renkleri, harita, çizgiler, kurdeleler.** `.hx-slabw:nth-child(n)` tonları + etiket noktası; `.hx-art`
   parlaklığı; `.hx-map` eğimi ve ölçeği; LightBeams zinciri tamamen silinir: `LightBeams` bileşeni ve `hero.tsx`
   kullanımı, `turkiye-map.tsx:11` `beams()` çağrısı, `scene-data.ts:166` `beams()`, `landing.css:381-411` ve `:449`
   kuralları ile azaltılmış hareket karşılıkları; yorumlar güncellenir; hero altına kurdele katmanı (CSS / satır içi SVG,
   `aria-hidden`).
   - Doğrulama: hero 1440 / 390 ekran görüntüsü, azaltılmış harekette görünüm; e2e'nin baktığı `aria-label` değişmedi.
3. **Bölüm tonları ve geçişler.** `tones.css` sınıfları; 11 bölüme `className` ile sıra (katalog dahil).
   - Doğrulama: tam sayfa kaydırma görüntüleri (geçişler), 390'da yatay taşma yok.
4. **Güvenlik yörüngesi.** `SecuritySection` yeniden, `SECURITY` 6 madde, küre animasyonu.
   - Test: `i18n-keys.test.ts` (yeni metinler `locales/en`); `trust-sections.test.tsx` güvenlik 6 `li > h3`, `#security`
     ve `aria-labelledby` → `h2`; tarayıcıda 1440 / 390, azaltılmış hareket.
5. **Sektör kartları.** `SolutionsSection` yeniden, `SOLUTIONS` ikon + ton.
   - Test: aynı dosyada sektör 6 `li > h3` ve ton sınıfı; klavyeyle gezinti, kontrast.

Tam koşu yalnızca teslimden önce bir kez (ön yüz `vitest run`, tsc -b, eslint, `prettier --check src e2e`, vite build).
E2E: `e2e/landing.spec.ts` bu sayfanın senaryosu; TL isterse teslimden önce yalnızca bu dosya koşulur (K6).

## Anayasa / ADR etkisi

Yeni teknoloji yok (§8 değişmez). ADR-090 eki taslağı:

```markdown
**Ek 4 (2026-11-26, KT; TL: "B olsun. Başlayalım uyarlamaya.", plan: "Önerilerle onayla (Önerilen)"): karşılama teması
yenilendi.**
- **Karar:** palet gece laciverti `#061827` zemin, buz `#F0F6FF` yazı, magenta `#C91268` birincil eylem, lime `#C6FF3A`
  vurgu, turkuaz `#08D1D1` → magenta sahne geçişi; bölümler üç tonda (turkuaz, mor, lacivert) sırayla değişir,
  aralarında kavisli ışık çizgisi. Hero katmanları alttan üste mavi, mor, magenta, turuncu (güvenlik küresinin tonları),
  harita levhalarla aynı eğimde, harita ile yığın arası ışık çizgileri kaldırıldı. Güvenlik bölümü kalp atışı gibi atan
  küre çevresinde altı maddelik yörünge; sektör çözümleri ayrı kartlar. Renkler yalnızca landing CSS dosyalarında (S2),
  hareketler `prefers-reduced-motion`'da durur. Esin: hazelcast.com renk dili (logo, yazı tipi, görsel alınmadı).
- **Logo karosu** Royal Blue `#105BFF` kalır (portal ve Keycloak ile aynı marka işareti).
- **Keycloak teması (Ek 2) bu ekle değişmez:** giriş, kayıt ve e-postalar ayrı bir planla yeni palete uyumlanana kadar
  önceki karşılama paletiyle (Charcoal, iris) kalır; takip `docs/planlar/KT.md` › İleride.
- **Reddedilenler:** Keycloak'ı bu plana katmak (devops sahipli tema, ayrı prova) · harita için turkuaz → magenta (katman
  tonlarına mavi → magenta daha uygun) · güvenlikte beş madde (yörünge altı düğümle dengeli) · tek renk katman (levhalar
  birbirine karışıyor).
- **Geri dönüş:** değerler yalnızca `.landing-theme` token'larında ve landing CSS sınıflarında; eski değerlere bu dosyalar
  geri alınarak dönülür, bileşen yapısı (hero sahnesi) aynı kalır.
```

`docs/design-dna.md` › "Karşılama sayfası paleti" tablosunun yeni hali (adım 1):

```markdown
| Rol | Değer | Kullanım |
|---|---|---|
| background | Gece `#061827` (geçiş `#061827 → #05324F → #071828`) | Sayfa ve hero zemini |
| yüzey | `#062634` (ikincil `#0A2E40`) | Kart, çip, düğüm |
| primary | Magenta `#C91268` | Birincil düğme (beyaz yazı) |
| ring | Turkuaz `#08D1D1` | Odak halkası |
| logo karosu | Royal Blue `#105BFF` | Fabreon işareti (portal ve Keycloak ile aynı) |
| iris-1 → iris-2 | `#08D1D1` → `#C91268` | Genel sahne ışıkları; harita mavi `#2F6BFF` → magenta |
| hero katmanları | mavi `#2F6BFF`, mor `#7B2FF7`, magenta `#C91268`, turuncu `#F5911E` | Levhalar alttan üste, kenar ve parıltı; yüzey ortak koyu petrol |
| iris | Lime `#C6FF3A` | Küçük vurgu: rozet, etiket noktası, eyebrow işareti |
| bölüm tonları | turkuaz · mor · lacivert | Bölüm zeminleri sırayla, aralarında kavisli ışık çizgisi |
| cam yüzey | `rgb(6 38 52 / .45)` + `rgb(240 246 255 / .14)` kenar + bulanıklık | Çip, ikincil düğme |
```

Aynı bölümdeki Keycloak cümlesinin yeni metni (adım 1):

```markdown
Keycloak giriş, kayıt ve e-postaları (`infra/keycloak/themes/hisar`) şimdilik önceki karşılama paletiyle kalır (Charcoal
`#21232E`, iris birincil düğme, Katman-F işareti); KT ile değişmedi, ayrı bir planla yeni palete uyumlanır (ADR-090
Ek 4).
```

Başlık cümlesi: "başlık 400 ağırlık, sağa doğru beyazdan turkuaza solan metin".

## İleride

- Keycloak temasının yeni palete uyumlanması (ayrı plan, devops; K4).
- Kalıcı ADR-098 eki: kodu ana oturumun yazması (KV ve KT istisnaları).

## Doğrulama

- Adım kapıları yukarıda; görsel doğrulama her adımda tarayıcıda (1440 × 900, 390 × 844), ekran görüntüleri teslim
  notunda. Vercel kuralları: odak halkası, kontrast, hedef boyutu, azaltılmış hareket.
- Hat sonu inceleme: `reviewer` (alt ajan), adım 5'ten sonra, teslim kapısından önce.
- Teslim kapısı: `auditor`, push'tan önce; ADR eki (adım 0) anayasa değişikliği incelemesi de burada.

## TL kararları / soruları

- **K1 — Yürütme.** Öneri: kodu ana oturum yazar, kapılar (auditor, reviewer) alt ajan; KV'deki gibi yalnızca bu plana
  TL istisnası kaydı (`docs/denetim/2026-11-26-tl-karar-kt-ana-oturum.md`, `TL istisnası:` ileti satırı). Alternatif:
  önce ADR-098 eki (kalıcı düzen), sonra KT.
- **K2 — Yeni güvenlik maddesi metni.** Öneri: "Her işlem denetim kaydında — Kim, ne zaman, hangi ayarı değiştirdi kayda
  geçer; sorunun ve cevabın içeriği yazılmaz." Alternatif: madde sayısı 5 (yörüngede beş düğüm).
- **K3 — Logo karosu rengi.** Öneri: Royal Blue kalır (marka işareti; portal ve Keycloak'ta da aynı). Alternatif: turkuaz.
- **K4 — Keycloak teması.** design-dna "karşılama değişirse Keycloak da değişir" diyor. Öneri: ayrı küçük plan (devops
  sahipli tema dosyaları, giriş ekranı provası); bu plan yalnızca karşılama. Alternatif: bu plana adım 6 olarak eklenir.
- **K5 — Harita rengi.** Öneri: mavi → magenta (katman tonlarına uyar). Alternatif: turkuaz → magenta (genel sahne).
- **K6 — E2E.** Öneri: teslimden önce yalnızca `e2e/landing.spec.ts` koşulsun (sayfanın kendi senaryosu). Alternatif:
  E2E yok, yalnızca birim testleri ve tarayıcı görüntüleri.

## Sürüm notu

**Sürüm 2 (2026-11-26)** — tasarım kapısı `docs/denetim/2026-11-26-kt-tasarim.md` (ŞARTLI UYGUN) şartları:
1. Ş1: Tailwind tespiti düzeltildi (Bugün); adım 1 yalnızca `.dark.landing-theme` token değerleri, yardımcı sınıf kuralı
   yok, `index.css` değişmez.
2. Ş2: 11 bölüm için tek mekanizma: `lp-tone-*` sınıfı `className` ile; katalog dahil; `Section`'a prop yok; `::before`
   `inset: 0`.
3. Ş3: LightBeams zinciri (bileşen, `beams()` çağrısı, `scene-data.ts` `beams()`, CSS ve keyframes, yorumlar) dosya
   listesinde ve adım 2'de.
4. Ş4: design-dna adım 1 commit'inde (`TL istisnası:` + `Denetim:`); adım 0 yalnızca ADR eki, anayasa incelemesi teslim
   kapısında.
5. Ş5: ADR eki Keycloak (K4), logo (K3), reddedilenler, geri dönüş ve TL sözüyle; design-dna tablo ve Keycloak cümlesi
   aynen verildi.
6. Ş6: reviewer adımı; `#security` ve `h2 id="security-title"`; küre / yörünge `figure` değil.
Öneriler: yeni CSS ayrı dosyalarda (400 satır), kontrast 5,57:1, `trust-sections.test.tsx` yapısal testi, güvenlik ve
çözümler ayrı TSX dosyalarına; İleride bölümü (Keycloak, ADR-098 eki).

