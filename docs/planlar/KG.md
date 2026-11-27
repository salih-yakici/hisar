# KG — Giriş temaları ve marka: Keycloak ekranları, e-postalar, portal giriş düzeni, yeni logo, güvenlik yörüngesi düzeltmesi

**Durum: sürüm 12 (2026-11-27). TL onaylı (2026-11-27 — "Onayla (Önerilen)"; Ek 4 "tek renk katman" reddinin tersine çevrilmesi dahil); denetmen 10. tur bekliyor.** Sürüm 11 TL onaylı (2026-11-27 — "KG sürüm 11 ile düzelt (Önerilen)"); 9. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-kg-tasarim-9.md`, Ş14–Ş15). Sürüm 12 yalnızca bu şartları işler. Sürüm 11 yalnızca adım 9'u ekler (adım 8 hedefli reviewer bulguları). Sürüm 10 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); Ş12 TL kararı `docs/denetim/2026-11-27-tl-karar-kg-adim8-ana-oturum.md` ("Ana oturum (Önerilen)"); 8. tur UYGUN (`docs/denetim/2026-11-27-kg-tasarim-8.md`); adım 8 uygulandı (`760fb6c3`). Sürüm 9 TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K9 "Evet, turkuaz (Önerilen)", K10 "Magenta kalsın (Önerilen)"); 7. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-kg-tasarim-7.md`, Ş12–Ş13). Sürüm 10 yalnızca bu şartları işler. Sürüm 9 yalnızca adım 8'i ekler (hero tek ton ve Başla düğmesi; TL: "katmanlı yapıyı tek renk turkuaz yapalım. ayrıca başla butonu da bizim yeşilimsi ton olsun.", kapsam "Hero levha yığını (Önerilen)", süreç "KG sürüm 9, aynı PR (Önerilen)"); adım 0–7 uygulandı, teslim kapısı UYGUN (`docs/denetim/2026-11-27-kg-teslim.md`), PR #5 birleşmedi. Sürüm 8 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); 6. tur UYGUN (`docs/denetim/2026-11-27-kg-tasarim-6.md`). Sürüm 7 TL onaylı (2026-11-27 — "KG'ye düzeltme adımı (Önerilen)"); 5. tur ŞARTLI UYGUN (`docs/denetim/2026-11-27-kg-tasarim-5.md`, Ş11). Sürüm 8 yalnızca Ş11'i işler. Sürüm 6 TL onaylı (2026-11-27 — "Onayla (Önerilen)"); tasarım kapısı UYGUN (`docs/denetim/2026-11-27-kg-tasarim-4.md`); adım 0–6 uygulandı. Sürüm 7 yalnızca hat sonu reviewer bulgularının düzeltme adımını (adım 7) ekler (TL: "KG'ye düzeltme adımı (Önerilen)"); istisna kapsamı `docs/denetim/2026-11-27-tl-karar-kg-istisna-kapsam.md`. Sürüm 5 TL onaylı (2026-11-26 — "Onayla (Önerilen)"); 3. tur ŞARTLI UYGUN (`docs/denetim/2026-11-26-kg-tasarim-3.md`, Ş8–Ş10). Sürüm 6 yalnızca bu şartları ve önerileri işler. Sürüm 4 TL onaylı (2026-11-26 — "Onayla (Önerilen)"). Sürüm 5, TL'nin karşılama renk sadeleştirmesini KG'ye ekleme kararını (K8, "KG'ye ekle") işler. Sürüm 3 TL onaylı (2026-11-26 — "Onayla (Önerilen)"); 2. tur ŞARTLI UYGUN (`docs/denetim/2026-11-26-kg-tasarim-2.md`, Ş7). Sürüm 4 yalnızca Ş7'yi işler. Sürüm 2 TL onaylı (2026-11-26 — "Onayla (Önerilen)"); tasarım kapısı
ŞARTLI UYGUN (`docs/denetim/2026-11-26-kg-tasarim.md`). Sürüm 3 yalnızca o kaydın altı şartını ve önerilerini işler
(Sürüm notu, sonda); K1–K7 değişmez. Sürüm 1 TL onaylı (2026-11-26 — "Önerilerle onayla (Önerilen)",
K1–K5 önerilen; denetmene gitmedi). Sürüm 2, TL'nin sürüm 1 onayından hemen sonraki isteğini ekler (logo, yörünge;
K6–K7, TL seçimleri: logo "A (Önerilen)", plan "KG sürüm 2'ye ekle (Önerilen)"). K1–K5 değişmez.

- **Kaynak / TL isteği (aynen):** "lokale kuralım ve keycloak temasını da buna göre güncelleyelim, ayrıca keycloakta bu
  ekran tamamen eski bunu atlamayı unutma" (ekran görüntüsü: portal `/login`, "Oturum aç").
- **Bağlam:** KT (ADR-090 Ek 4) karşılama sayfasını yeni palete taşıdı; Ek 4 "Keycloak teması ayrı bir planla yeni palete
  uyumlanır" dedi (`docs/planlar/KT.md` › İleride). TL'nin gösterdiği "eski ekran" Keycloak değil, portalın kendi giriş
  sayfası (`/login`, `AuthLayout`); ikisi birlikte ele alınır, çünkü kullanıcı karşılamadan → portal giriş → Keycloak'a
  tek akışta geçer.
- **Sürüm 2 TL isteği (aynen):** "burası tam olmamış tasarım da ki gibi, ayrıca fabreon logosunu da yeşil, lime, magenta
  renklerle güncelle." (ekran görüntüsü: karşılama › Güvenlik ve KVKK yörüngesi, 1280–1440 px arası).
- **Sürüm 5 TL kararı (aynen):** "bu arada çok mu renk cümbüşü oldu welcome page 😃 tarafsız yorumunu merak ediyorum." →
  önce/sonra tuval panosu ("Renk sadeleştirmesi — önce / sonra", `https://claude.ai/artifact/Ecv6i4MHcxyqxmiXMM1QnT`;
  gerçek sayfa, yalnızca CSS değeri değiştirilerek) → "KG'ye ekle".
- **Kapsam dışı:** portalın oturum sonrası teması (kenar çubuğu, paneller; açık / koyu tema aynen; yalnızca logo
  değişir), karşılamanın hero sahnesi ile bölüm yapısı ve içeriği (güvenlik bölümünde K7 düzeni; diğer bölümlerde
  yalnızca K8 renk değerleri, metin vurgu sınıfı ve ölü ton alanı),
  Keycloak sayfa şablonları (`.ftl` giriş sayfaları; yalnızca CSS), realm ayarları, metinler.
- **Boyut:** orta. Ön yüz (`frontend/src/app`, paylaşılan token CSS, logo, güvenlik yörüngesi), Keycloak teması (`infra/keycloak/themes/hisar`,
  CSS + e-posta şablonu), belge. Göç, API, arka uç yok.

## Bugün (ölçüldü)

- **Portal giriş düzeni** `frontend/src/app/auth-layout.tsx`: portal teması (kullanıcının açık / koyu seçimi), `bg-card`
  başlık bandı + `border-b`, `FabreonMark`, `LanguageSwitcher`, `ThemeToggle`; içerik `max-w-lg` sütun, düz zemin.
  Kullananlar: `routes/login.tsx` (Oturum aç, e-posta → kurum realm'i), `routes/onboarding.tsx` (`EntryPage`: başvuru,
  bekleme, ret), `routes/ops_.login.tsx` (operatör girişi). Düğme portalın Royal Blue `--primary`'si.
- **Karşılama tokenları** `features/landing/components/hero/landing.css:5–41` `.dark.landing-theme` bloğu (zemin
  `#061827`, kart `#062634`, birincil magenta `#C91268`, halka turkuaz `#08D1D1`, `--iris*`, Inter, iki radyal ışıklı
  zemin); blok satır 6–41, font `@import` satır 4. Dosya 521 satır, yalnızca `landing-page.tsx:8`'de içe aktarılıyor;
  geri kalanı hero sahnesi. `AuthLayout`'un `wide` prop'u hiçbir kullanıcıda geçilmiyor (ölü).
- **Keycloak giriş teması** `infra/keycloak/themes/hisar/login/resources/css/fabreon.css` (288 satır; `theme.properties`
  `parent=keycloak.v2`, `darkMode=true`): eski palet — `--h-background #21232e`, kart `rgb(40 43 56 / .72)`,
  `--h-iris #7cf2de`, iris geçişli birincil düğme (`#5eead4 → #8b5cf6`, koyu yazı `#14161f`, satır 216–231), bağlantı
  üzerine gelme `#a7f7ea`, menü `#2a2d3a`, zeminde mavi / mor radyal ışık + kare ızgara (66–76). Logo karosu Royal Blue
  (`rgb(16 91 255 / .55)` gölge, 97). `--h-iris-1 #5eead4` / `--h-iris-2 #8b5cf6` (34–35): kart üst çizgisi
  `.pf-v5-c-login__main::before` (117) ve `--pf-v5-global--primary-color--200` (51). Tarayıcıda görüldü (kayıt ekranı, `prompt=create`): Charcoal kart, turkuaz→mor
  "Kayıt ol" düğmesi.
- **E-posta** `infra/keycloak/themes/hisar/email/html/template.ftl`: `#21232E` başlık bandı, satır içi Katman-F (karo
  `#105BFF`, çubuklar `#5EEAD4` / `#ffffff` / `#a9c3ff`), `#5EEAD4 → #8B5CF6` 3 px çizgi, beyaz gövde, `#21232E` yazı,
  `#105BFF` bağlantı.
- **Keycloak yerelde `start-dev`** (`compose.yml:344`): tema önbelleği kapalı, CSS değişikliği sayfa yenilemeyle görünür.
  Sunucuda `start --optimized`: tema önbelleği açık, Keycloak yeniden başlatılır (Ek 2'deki sunucu adımı).
- **S2:** yazılı kural (docs/10:880, `style.ts:29` yorumu, ADR-090 Ek 4) "renk değişmezi yalnızca `index.css`,
  landing CSS dosyaları ve izinli logo"; test (`scan.ts:31`) yalnızca TS/TSX tarıyor. Yeni token dosyası bu yazılı
  kümenin dışında kalacağı için kural metni Ek 5 ve docs/10'da genişletilir (Ş2). Tailwind `dark:` varyantı
  `.dark *` ile çalışır (`index.css:19`), karşılama aynı yöntemle portal temasından bağımsız koyu.

- **Logo** "Katman-F": Royal Blue karo (`#105BFF → #3B7BFF`), üst çubuk iris (`#5EEAD4 → #8B5CF6`), alt iki çubuk beyaz
  .92 / .55. Beş kopya: `components/shared/fabreon-mark.tsx` (portal kenar çubuğu `app-shell.tsx`, `auth-layout.tsx`,
  karşılama `landing-page.tsx`), `frontend/public/favicon.svg`, `infra/keycloak/themes/hisar/login/resources/img/
  fabreon-mark.svg` (+ `fabreon.css:97` mavi gölge), `email/html/template.ftl` satır içi karo ve çubuklar. S2 logoda renk
  değişmezine izin veriyor (`style.ts:29`, izinli logolar).
- **Güvenlik yörüngesi** (`sections/security-orbit.css`, `security-section.tsx`; KT): ≥1280 px'te dar elips (yatay 199,
  dikey 300 px yarıçap), küre 320 px, düğüm 100 px, yan düğümler `±149 px`'te; başlık (`Eyebrow` + `h2`) yörüngenin
  üstünde akışta; ikonlar `lucide-react` (Server, Database, EyeOff, VenetianMask, KeyRound, ClipboardCheck), hepsi turkuaz.
  Onaylı tasarım (tuval › Güvenlik ve KVKK — yörünge, 1440 px): **tam çember** yarıçap 360, küre 360 px, düğüm 108 px
  altıgen köşelerinde (üst / alt `±360`, yanlar `±312, ±180`), yan metin düğümün dışında 300 px, başlık sol üstte mutlak,
  her ikonda bir ayrıntı lime (`#C6FF3A`), zemin küre çevresinde mor ışık. TL'nin ekranındaki fark: elips ve sıkışık yan
  düğümler, başlığın yörüngeyi aşağı itmesi, lime ayrıntı yok. Kap: `kit-parts.tsx:97` `max-w-[1240px] px-4 sm:px-8 lg:px-14`
  (≥1240'ta iç genişlik 1128).

- **Lime kullanımı (karşılama):** `--iris` (lime `#C6FF3A`, `brand-theme` / bugün `landing.css:30`) hem küçük işaretlerde
  (eyebrow noktası `sections.css:44`, onay ikonları, nabız, rozet zemini `hero.tsx:44`) hem metin rengi olarak
  kullanılıyor: eyebrow yazısı `sections.css:37`, pill vurgusu `:137`, `vision-platform-sections.tsx:47, 87`,
  `models-agents-sections.tsx:34, 160, 238`, `catalog-developers-sections.tsx:41`, `services-sections.tsx:45`;
  üst çubuk bağlantılarının üzerine gelme rengi `landing-page.tsx:62` (`hover:text-[var(--iris)]`); güvenlik başlığı
  geçişi `security-orbit.css:8` (turkuaz → lime). Tuval ölçümünde lime renkli metin öğesi 63.
- **Sektör kartları:** `content.ts:154–162` `SOLUTIONS[].tone` + `SolutionTone` tipi, `solutions-section.tsx:39`
  `lp-sol-${s.tone}`, `solutions.css:43–66` altı ton sınıfı; test `landing-sections.test.tsx:59–65` ton sırasını ölçüyor.
- **Bölüm tonları** `sections/tones.css:34–49`: mor ton magenta .22 + mor .20 ışık, taban `#150f3a → #0a1534`; turkuaz ton
  turkuaz .16 + lime .07 ışık.

## Hazır çözüm notu (§6)

| İhtiyaç | Karar |
|---|---|
| Portal giriş ekranlarında yeni palet | Karşılamanın token bloğu aynen: blok `src/brand-theme.css`'e taşınır (`index.css`'in yanı), `AuthLayout` kökü `dark landing-theme` sınıfını alır. Yeni token, yeni paket yok |
| Giriş kartı | Bileşim: `auth-layout.tsx` içinde `AuthCard` (bayrak prop'u yok, §4.2.2) |
| Keycloak renkleri | Mevcut `--h-*` değişkenleri ve PatternFly 5 değişkenleri (Ek 2 mekanizması); yalnızca değerler. Şablon (`.ftl`) değişmez |
| Zemin kavisli çizgisi | Portal: KT'nin `sections/tones.css` satır içi SVG çizgisi deseni (K5). Keycloak: mevcut `body#keycloak-bg` `background` kuralına bir katman (yeni seçici yok) |
| E-posta | Satır içi renkler (istemci uyumu, Ek 2); yalnızca değerler |
| Logo | Mevcut SVG geometri aynen; yalnızca dolgu değerleri (beş kopya) |
| İkonlarda lime ayrıntı | `lucide-react` kalır (§6); lime, lucide'ın her ikona koyduğu `lucide-<ad>` sınıfıyla seçilir (paketin kendi mekanizması). Konum sınıfı ya da genel `:last-child` yok. Tasarımdaki el çizimi ikonlar kopyalanmaz |
| Tam çember yörünge | Mevcut CSS mutlak konumlama; ölçüler özel özelliklerle (`--r`, `--node`, `--text`, `--orb`), kırılımlarda yalnızca bunlar değişir |

## Tasarım

### Portal giriş düzeni (`AuthLayout`)
- Kök `div`: `dark landing-theme auth-stage flex min-h-svh flex-col text-foreground`. Tokenlar karşılamadakiyle aynı;
  düğme magenta, halka turkuaz, kart `#062634`, Inter.
- Token bloğu (font `@import` dahil) `landing.css`'ten `frontend/src/brand-theme.css`'e taşınır (seçici
  `.dark.landing-theme` aynen). İki yerde TS yan etki içe aktarımıyla yüklenir: `landing-page.tsx` (diğer landing
  CSS'leri gibi) ve `auth-layout.tsx`; Vite tekilleştirir. `landing.css`'te `@import` yok. Hero sahnesi giriş paketine
  girmez.
- `.auth-stage`, `.auth-bar`, `.auth-card` ayrı dosyada: `frontend/src/app/auth-layout.css` (`@layer components`).
  `.auth-stage`: `color-scheme: dark`, zemine karşılamanın radyal ışıkları + alt kenarda tek kavisli turkuaz → magenta
  ışık çizgisi (K5), sabit konum; hareket yok.
- Başlık bandı: `bg-card` yerine saydam cam (`rgb(6 38 52 / .45)` + alt kenar `rgb(240 246 255 / .12)`), işaret ve ad
  aynı. `ThemeToggle` bu düzenden kalkar (K3): ekran her zaman koyu, düğme hiçbir şeyi değiştirmez.
- Kart bileşimle: aynı dosyada `export function AuthCard({ children })` (cam kart, `rounded-2xl p-6 sm:p-8`); `login`
  ve `ops_.login` içeriklerini `AuthCard` ile sarar, `onboarding` (`EntryPage`) kendi kartlarını taşıdığı için sarmaz
  (K2). İçerik sütunu `max-w-md`. Ölü `wide` prop'u kaldırılır.
- Açılan menüler (`LanguageSwitcher`) portal kökünde (`body`) açılır, yani portal temasıyla: karşılamadaki durumun aynısı;
  bu planda değişmez (İleride).

### Keycloak giriş teması (`fabreon.css`)
| Değişken / kural | Bugün | Yeni |
|---|---|---|
| `--h-background` | `#21232e` | `#061827` |
| `--h-foreground` / `--h-muted-foreground` | `#ffffff` / `#b4b8c7` | `#f0f6ff` / `#c2cbd5` |
| `--h-card` | `rgb(40 43 56 / .72)` | `rgb(6 38 52 / .72)` |
| `--h-border` / `--h-input` | beyaz .12 / .16 | `rgb(240 246 255 / .12)` / `/ .16` |
| `--h-iris` (bağlantı, halka) | `#7cf2de` | `#08d1d1`; üzerine gelme `#5ee6e6` |
| `--h-iris-1` / `--h-iris-2` (kart üst çizgisi, `primary-color--200`) | `#5eead4` / `#8b5cf6` | `#08d1d1` / `#c91268` (kart üst çizgisi turkuaz → magenta) |
| `--h-ring` | turkuaz .35 | `rgb(8 209 209 / .4)` |
| birincil düğme | iris geçişi, koyu yazı | düz magenta `#c91268`, beyaz yazı (5,57:1), üzerine gelme `#db1a78` (portal "Başla" ile aynı) |
| ikincil (tertiary) düğme | iris kenar | cam: `rgb(240 246 255 / .14)` kenar |
| menü / açılır liste | `#2a2d3a` | `#0a2e40` |
| zemin (`body#keycloak-bg` `background`) | mavi + mor ışık, ızgara | turkuaz (`rgb(8 209 209 / .12)`) + mor (`rgb(123 47 247 / .12)`) ışık, ızgara aynı; kavisli çizgi aynı kurala bir katman (satır içi SVG `url()`, alt kenar; K5) |
| logo | Royal Blue karo, mavi gölge | yeni logo (K6), gölge `rgb(8 209 209 / .35)` |

Dosya başındaki yorum ve `theme.properties` yorumu yeni paleti anlatır. Yeni seçici yok; yalnızca değer, birincil ve
tertiary kurallarının gövdesi ve zemin kuralına bir katman.

### E-posta (`template.ftl`)
- Başlık bandı `#21232E` → `#061827`; alt çizgi `#5EEAD4 → #8B5CF6` → `#08D1D1 → #C91268` (düz yedek `#08D1D1`).
- Gövde yazısı `#21232E` → `#0B2B39` (beyaz üzerinde 14:1 üstü); bağlantı `#105BFF` → `#C91268` (beyaz üzerinde 5,57:1).
- Katman-F işareti yeni renklerde (K6, aşağıda › Logo).

### Logo (K6: seçenek A)
- Karo: gece laciverti geçiş `#0B3A4A → #062634`, kenar turkuaz `#08D1D1` .6 opaklık, 1,5 birim çizgi.
- Çubuklar (üstten alta, geometri aynen): lime `#C6FF3A`, turkuaz `#08D1D1`, magenta `#C91268`.
- Beş kopyada aynı değerler; `fabreon-mark.tsx` yorumu ("mavi karo … iris") yeni renkleri anlatır. Keycloak logo gölgesi
  `rgb(16 91 255 / .55)` → `rgb(8 209 209 / .35)`. E-postada karo `#0B3A4A` düz (istemciler geçişi göstermez), kenar
  `#08D1D1`, çubuklar aynı üç renk. Favicon aynı SVG.
- Açık tema portal kenar çubuğunda da aynı logo: koyu karo beyaz zeminde kontrastlı (karo kendi zeminini taşır).

### Güvenlik yörüngesi düzeltmesi (K7)
- **≥1440 px (tasarımın aynısı):** `.lp-orbit` yüksekliği ~1100; halka tam çember `r = 360` (720 px, kesik turkuaz .38);
  küre 360 px merkezde; düğüm 108 px (`box-shadow` halkası 10 px); düğüm merkezleri p1 `(0, −360)`, p2 `(+312, −180)`,
  p3 `(+312, +180)`, p4 `(0, +360)`, p5 `(−312, +180)`, p6 `(−312, −180)`; yan metin 300 px, düğüm kenarından 14 px
  dışarıda (sağdakiler sola, soldakiler sağa yaslı), üst metin düğümün üstünde, alt metin altında, ortalı 400 px.
- **1280–1439 px:** aynı düzen ölçekli: `r = 300`, küre 300, düğüm 96, yan metin 260 px (yatay toplam ±582 px; 1280'de
  58 px kenar payı; yatay taşma yok).
- **Başlık:** ≥1280'de `Eyebrow` + `h2` yörünge kabının sol üstünde mutlak (tasarımdaki gibi, `max-width` 380 px),
  yörünge yukarı kayar; <1280'de akışta (bugünkü gibi). p6 metniyle çakışma adım 5'te öğe kutularıyla ölçülür; çakışırsa
  başlık kutusu daraltılır ya da kap yüksekliği artırılır (değer, yapı değil).
- **Ölçüler özel özelliklerle:** `.lp-orbit` ≥1280'de `--r: 300px; --node: 96px; --orb: 300px; --text: 260px`, ≥1440'ta
  `--r: 360px; --node: 108px; --orb: 360px; --text: 300px`; konumlar tek blokta `calc()` ile (yan düğüm yatayı
  `0.866 * var(--r)`, dikeyi `0.5 * var(--r)`). Konum blokları kopyalanmaz.
- **İkonlar:** turkuaz kalır; lime ayrıntı lucide ikon sınıfıyla (kurulu lucide-react 1.50.0 düğüm sırasıyla doğrulandı):

  | İkon | Seçici | Lime olan |
  |---|---|---|
  | Server | `.lucide-server line` | iki nokta |
  | Database | `.lucide-database path:last-child` | orta bant |
  | EyeOff | `.lucide-eye-off path:last-child` | çapraz çizgi |
  | VenetianMask | `.lucide-venetian-mask path:nth-child(odd)` | iki göz yuvası |
  | KeyRound | `.lucide-key-round circle` | anahtar deliği |
  | ClipboardCheck | `.lucide-clipboard-check path:last-child` | onay işareti |

  Seçiciler `.lp-orbit-node` altında; KeyRound deliği `fill: currentColor` olduğundan `fill` de lime.
- **Zemin:** `lp-tone-navy` korunur, küre arkasına tasarımdaki mor ışık (`rgb(123 47 247 / .16)`, 800×600) `.lp-orbit::before`.
- <1280 (tablet / telefon) değişmez. Erişilebilirlik aynı (dekoratif `div aria-hidden`, `#security` / `aria-labelledby`).

### Renk sadeleştirmesi (K8; tuvaldeki "sonra" değerleri)
- **Cümbüş iki yerde:** hero katmanları ve güvenlik küresi değişmez.
- **Lime yalnızca küçük işaret:** yeni token `--lp-label: #7fe6e6` (açık turkuaz; `#062634` üzerinde 10:1 üstü) metin
  vurgusu için `brand-theme.css`'te; yukarıda sayılan metin kullanımları `--iris` → `--lp-label` (CSS'te değer, TSX'te
  yalnızca sınıf adı: `text-[var(--iris)]` → `text-(--lp-label)`). Nokta, onay ikonu, nabız, rozet zemini, kenar ve
  parıltılar `--iris` (lime) kalır. Güvenlik başlığı geçişi `#f0f6ff 45% → #08d1d1` (lime yok).
- **Sektör kartları tek ton:** `.lp-sol` `--sol: #08d1d1; --sol-ink: var(--lp-label)`, kart zemini turkuaz %8; altı ton sınıfı,
  `SOLUTIONS[].tone`, `SolutionTone` tipi, `content.ts:153` ton yorumu ve `lp-sol-${tone}` sınıfı kalkar / güncellenir
  (ölü kalmasın); sektörü ikon taşır. Test
  ton sırası yerine altı kartın ikon + sektör adı taşıdığını ölçer.
- **Bölüm tonları sakin:** mor ton magenta .10 + mor .10, taban `#0c1638 → #0a1836 → #081a30`; turkuaz ton turkuaz .10,
  lime ışığı kalkar, taban `#05293f → #06233a → #061827`. Kavisli geçiş çizgileri aynı.
- Yalnızca CSS değerleri, bir token, sınıf adı değişimi ve ölü ton alanının silinmesi; yapı ve hareket aynı.

## Dosya listesi

| Dosya | Değişiklik | Sahip | Adım |
|---|---|---|---|
| `docs/adr/README.md` | ADR-090 Ek 5 | yönetici (TL onaylı belge commit'i) | 0 |
| `frontend/src/brand-theme.css` | yeni: `.dark.landing-theme` token bloğu + font (taşındı) | frontend-engineer | 1 |
| `frontend/src/features/landing/components/hero/landing.css` | token bloğu ve font `@import` çıkar | frontend-engineer | 1 |
| `frontend/src/features/landing/components/landing-page.tsx` | `import "@/brand-theme.css"` | frontend-engineer | 1 |
| `frontend/src/app/auth-layout.css` | yeni: `.auth-stage`, `.auth-bar`, `.auth-card` | frontend-engineer | 1 |
| `frontend/src/app/auth-layout.tsx` | kök sınıflar, cam başlık, `ThemeToggle` kalkar, `AuthCard`, `wide` kalkar | frontend-engineer | 1 |
| `frontend/src/routes/login.tsx`, `routes/ops_.login.tsx` | içerik `AuthCard` ile | frontend-engineer | 1 |
| `frontend/src/app/auth-layout.test.tsx` | yeni (davranış): tema düğmesi rolüyle yok, dil seçici var, `AuthCard` içinde başlık | frontend-engineer | 1 |
| `docs/10-portal-tasarim.md` | :880 S2 satırı (landing CSS + `brand-theme.css` + `app/auth-layout.css`); giriş / başvuru ekranları görünüm cümlesi | frontend-engineer | 1 |
| `docs/design-dna.md` | :46 "Yalnızca `/welcome` … `hero/landing.css`" (metin aşağıda) | frontend-engineer | 1 |
| `frontend/src/components/shared/fabreon-mark.tsx`, `frontend/public/favicon.svg` | logo renkleri ve yorum (K6) | frontend-engineer | 4 |
| `infra/keycloak/themes/hisar/login/resources/img/fabreon-mark.svg`, `fabreon.css:97` gölge | logo renkleri | devops | 4 |
| `docs/10-portal-tasarim.md` | :118–119 "logo karosu Royal Blue kalır", :141 "mavi karoda … üstteki iris" | frontend-engineer | 4 |
| `docs/design-dna.md` | palet tablosu logo satırı | frontend-engineer | 4 |
| `infra/keycloak/themes/hisar/login/resources/css/fabreon.css`, `theme.properties` | değerler (tablo), yorum | devops | 2 |
| `docs/design-dna.md` | Keycloak paragrafı (giriş ekranları) | devops | 2 |
| `infra/keycloak/themes/hisar/email/html/template.ftl` | renk değerleri ve satır içi logo | devops | 3 |
| `docs/design-dna.md` | Keycloak paragrafına e-posta cümlesi | devops | 3 |
| `frontend/src/features/landing/components/sections/security-orbit.css`, `security-section.tsx` | yörünge (K7); TSX yalnızca başlığın kap içine alınması | frontend-engineer | 5 |
| `frontend/src/features/landing/components/sections/landing-sections.test.tsx` | `#security` / `aria-labelledby` → `h2` bağı korunur | frontend-engineer | 5 |
| `docs/10-portal-tasarim.md` | güvenlik yörüngesi cümlesi (tam çember, kırılımlar) | frontend-engineer | 5 |
| `frontend/src/brand-theme.css` | `--lp-label` tokenı | frontend-engineer | 6 |
| `frontend/src/features/landing/components/sections/sections.css`, `tones.css`, `solutions.css`, `security-orbit.css` | metin vurgusu `--lp-label`, ton değerleri, tek ton kart, başlık geçişi | frontend-engineer | 6 |
| `…/sections/vision-platform-sections.tsx`, `models-agents-sections.tsx`, `catalog-developers-sections.tsx`, `services-sections.tsx` | metin sınıfı `text-(--lp-label)` (yalnızca metin öğeleri) | frontend-engineer | 6 |
| `frontend/src/features/landing/components/landing-page.tsx` | :62 `hover:text-[var(--iris)]` → `hover:text-(--lp-label)` | frontend-engineer | 6 |
| `frontend/src/features/landing/content.ts`, `…/sections/solutions-section.tsx` | `tone` alanı, `SolutionTone` ve :153 yorumu | frontend-engineer | 6 |
| `…/sections/landing-sections.test.tsx` | sektör kartı testi: ikon + sektör adı | frontend-engineer | 6 |
| `docs/design-dna.md` | palet tablosu: `iris` satırı "yalnızca küçük işaret", yeni `label` satırı, bölüm tonları "sakin" | frontend-engineer | 6 |
| `docs/10-portal-tasarim.md` | :159 "kendi tonu" → tek ton, sektörü ikon taşır | frontend-engineer | 6 |

## Hat sonu düzeltmesi (sürüm 7; reviewer bulguları, adım 7)

- **ORTA — başvuru ekranlarında bağlantı kontrastı:** `features/auth/components/entry-notices-parts.tsx:43, 61` destek
  bağlantısı `text-primary` (artık magenta `#C91268`, `#061827` üzerinde ≈3,2:1, yalnızca renkle ayrılıyor). Düzeltme:
  `login.tsx`'teki "Başvur" bağlantısı gibi `font-medium text-foreground underline underline-offset-4` (kalıcı alt
  çizgi, ≥4,5:1). Yalnızca sınıf adı.
- **DÜŞÜK — Keycloak:** `fabreon.css:88` başlık rengi `#e9eaf0 !important` → `var(--h-foreground)`; `:165` yer tutucu
  `#7d8296` → `#94a3b0` (`#062634`/giriş zemini üzerinde ≥4,5:1); `--h-ring` yarı saydam → opak `#08d1d1` (odak halkası
  ≥3:1, WCAG 1.4.11; giriş alanının `box-shadow` halkası ve düğme `outline`'ı aynı değişkenden); geçiş listesi
  `box-shadow, filter` → `box-shadow, background-color` (birincil düğme rengi yumuşak değişir; `filter` artık yok).
- **DÜŞÜK — eskimiş metin:** docs/10:118 "lime `#C6FF3A` vurgu" → "lime yalnızca küçük işaret, metin vurgusu
  `--lp-label`"; `kit-parts.tsx:8` yorumu "iris üst etiket" → "üst etiket (`--lp-label`, lime nokta)";
  `landing-sections.test.tsx:46` test adı "kendi tonunda" → "tek tonda, sektörü ikon taşır".

| Dosya | Sahip |
|---|---|
| `frontend/src/features/auth/components/entry-notices-parts.tsx`, `frontend/src/features/landing/components/sections/{kit-parts.tsx,landing-sections.test.tsx}`, `docs/10-portal-tasarim.md` | frontend-engineer |
| `infra/keycloak/themes/hisar/login/resources/css/fabreon.css` | devops |

Doğrulama: `vitest` (`features/auth`, `features/landing`, `code-standard`), `tsc -b`, `eslint`, `prettier`; tarayıcıda
Keycloak giriş (yer tutucu, odak halkası, düğme üzerine gelme) ve başvuru bildirimlerinin bağlantısı (oturum gerektirdiği
için bileşen testiyle: bağlantının `underline` sınıfı ve rolü). Tek commit; sonra tam koşu ve teslim kapısı.

## Hero tek ton ve Başla düğmesi (sürüm 9; adım 8)

**Bugün (ölçüldü, `git grep`):**
- `hero/hero-tones.css:8–27` dört levha `.hx-slabw:nth-child(1–4)` kendi tonunda: mavi `#2f6bff`, mor `#7b2ff7`, magenta
  `#c91268`, turuncu `#f5911e` (`--iris-1`, `--iris-2`, `--iris`); levha kenarı, parıltısı, öğeleri ve etiket noktası
  (`landing.css` `.hx-tag b::before` → `var(--iris)`) bu değişkenlerden. `:42–47` zemindeki kurdeleler (satır içi SVG)
  magenta–turuncu, mor–magenta, mavi–turkuaz.
- `landing.css:313–317` Türkiye haritası `--iris-1 #2f6bff` → `--iris-2 #c91268` (batıdan doğuya).
- `sections/sections.css:5–27` `.lp-cta` (üç "Başla": `landing-page.tsx:67` üst çubuk, `hero.tsx:70`, `trust-sections.tsx:51`
  sayfa sonu): magenta `#c91268` dolgu, beyaz yazı (5,57:1), magenta gölge; odak `0 0 0 3px #061827, 0 0 0 5px var(--iris)`.
- Testlerde ve `e2e/`'de bu renklere ya da `.lp-cta`'ya bağ yok (`git grep`).

**Tasarım (yalnızca CSS değerleri; yapı, animasyon, TSX değişmez):**
- Dört levha tek ton turkuaz: her `nth-child`'da `--iris-1: #08d1d1; --iris-2: #5ee6e6; --iris: #08d1d1` (yinelenen dört
  blok tek `.hx-slabw` kuralına iner; levha başına ton kalkar). Etiket noktaları da turkuaz (aynı değişken).
- Kurdeleler turkuaz ailesinde: gradyan `a` `#08d1d1` → `#7fe6e6`, `b` `#08d1d1`, `c` `#7fe6e6` → `#08d1d1` (saydamlık ve
  yollar aynı).
- Harita turkuaz: `.hx-map` `--iris-1: #08d1d1; --iris-2: #7fe6e6` (K9).
- `.lp-cta`: lime `#c6ff3a` dolgu, gece laciverti `#061827` yazı (≈15:1), gölge `rgb(198 255 58 / .45)`, üzerine gelme
  `rgb(198 255 58 / .55)` + `brightness(1.08)` (aynı); odak halkası turkuaz `0 0 0 3px #061827, 0 0 0 5px #08d1d1` (lime
  düğmede lime halka ayırt edilmez). Yorum satırı yeni değerlere.
- Kapsam dışı (K10): portal ve Keycloak birincil düğmeleri ("Oturum aç", "Giriş yap") magenta kalır; "Platformu keşfet"
  cam düğmesi aynen.

| Dosya | Değişiklik | Sahip |
|---|---|---|
| `frontend/src/features/landing/components/hero/hero-tones.css` | levha tonu tek turkuaz, kurdele gradyanları, yorumlar | frontend-engineer |
| `frontend/src/features/landing/components/hero/landing.css` | `.hx-map` `--iris-1/2` turkuaz (K9) ve yorum | frontend-engineer |
| `frontend/src/features/landing/components/sections/sections.css` | `.lp-cta` değerleri ve yorum; dosya başı yorumu "Magenta yalnızca düğmede" → "Başla lime" | frontend-engineer |
| `docs/10-portal-tasarim.md` | :122 "magenta düğme" → "lime düğme, lacivert yazı"; :125 levha tonu; :133 "noktası levhanın tonunda" → "turkuaz nokta"; :134 harita; :135 kurdeleler | frontend-engineer |
| `docs/design-dna.md` | palet tablosu: `hero katmanları` satırı "tek ton turkuaz"; `iris-1 → iris-2` satırındaki harita turkuaz; `primary` satırından "hero" çıkar, "karşılamadaki Başla lime (lacivert yazı)" eklenir; `iris` satırı "Küçük işaret ve karşılamadaki Başla dolgusu" ("yalnızca" kalkar) | frontend-engineer |
| `docs/adr/README.md` | Ek 5'e "Hero tek ton ve Başla" maddesi (metin aşağıda) | yönetici (TL onaylı belge commit'i) |

Doğrulama: `vitest` (`features/landing`, `code-standard`, `architecture`), `tsc -b`, `eslint`, `prettier`; tarayıcıda
`/welcome` 1440 ve 375: levhaların ve etiket noktalarının hesaplanan rengi turkuaz (dört levhada `--iris` aynı), üç "Başla"
düğmesinin dolgusu `rgb(198, 255, 58)`, yazısı `rgb(6, 24, 39)`, klavyeyle odak halkası görünür; önce / sonra ekran
görüntüsü. Ek 5 maddesi ayrı belge commit'i (önce); anayasa değişikliği incelemesi ek teslim kapısında (adım 0 düzeni). Kod tek commit; `hero-tones.css` dosya başı yorumundaki "Sıra SlabStack ve SlabTags'te aynı" cümlesi tek tona göre güncellenir; sonra hedefli reviewer (yalnızca adım 8 farkı), tam
koşu ve teslim kapısı (ek tur).

## Adım 8 kapanış düzeltmesi (sürüm 11; hedefli reviewer bulguları, adım 9)

- **ORTA — docs/10:118 tema satırı:** "magenta `#C91268` birincil eylem, lime `#C6FF3A` yalnızca küçük işaret" → "magenta
  `#C91268` birincil eylem (karşılamadaki Başla lime, lacivert yazı), lime `#C6FF3A` küçük işaret ve Başla dolgusu" (Ek 5
  maddesi ve design-dna `iris` satırıyla aynı söyleyiş).
- **DÜŞÜK — `hero/hero.tsx:11` JSDoc:** "katmanlı levha yığını (katman başına ton)" → "katmanlı levha yığını (tek ton
  turkuaz)". Yalnızca yorum; davranış yok.
- **Eskimiş yorumlar (Ş15):** `hero/turkiye-map.tsx:6` "batıdan doğuya mavi → magenta" → "batıdan doğuya turkuaz → açık
  turkuaz (KG)"; `src/brand-theme.css:32` "lime yalnızca küçük işarette (ADR-090 Ek 5)" → "lime küçük işarette ve
  karşılamadaki Başla dolgusunda (ADR-090 Ek 5)". docs/10:118'deki "turkuaz `#08D1D1` → magenta sahne" doğru kalır (genel
  sahne ışıkları `--iris-1 → --iris-2` kökte turkuaz → magenta; bölüm ışıkları ve küre), değişmez.
- **ADR (Ş14, ayrı belge commit'i, yönetici, TL onaylı):** Ek 5 "Hero tek ton ve Başla" maddesinin sonuna (Geri dönüş'ten
  önce): "Ek 4'ün reddettiği 'tek renk katman (levhalar birbirine karışıyor)' TL kararıyla seçildi; levhalar tonla değil
  öğeleri (yonga, model kutuları, bilgi dalgaları, agent'lar) ve etiketleriyle ayrışır (adım 8 tarayıcı görüntüsü, 1440 ve
  375). Ek 4'ün harita reddindeki 'katman tonlarına mavi → magenta daha uygun' gerekçesi de katman tonu kalktığı için
  düşer; harita turkuaz → açık turkuaz." Anayasa değişikliği incelemesi ek teslim kapısında.

| Dosya | Sahip |
|---|---|
| `docs/10-portal-tasarim.md`, `frontend/src/features/landing/components/hero/{hero.tsx,turkiye-map.tsx}`, `frontend/src/brand-theme.css` | frontend-engineer (yönetici yazar; istisna kaydı adım 8 ve ek teslim kapısına kadar, hedefli reviewer düzeltmeleri dahil) |
| `docs/adr/README.md` (Ek 5 cümlesi) | yönetici (TL onaylı belge commit'i, kod commit'inden önce) |

Doğrulama: `prettier`, `eslint`, `tsc -b` (yorum), `vitest features/landing`. Tek commit; tam koşu adım 8 sonrasında yapıldı
(162 dosya / 660 test); yalnızca yorum ve belge değiştiği için yeniden tam koşu yerine hedefli kontroller, sonra ek teslim kapısı.

## Adımlar (adım başı commit)

Her kod adımı commit'i (1–5) `TL onayı:`, `Denetim: docs/denetim/<UYGUN kaydı> @ <plan SHA>` ve `TL istisnası:` satırlarını
taşır; alan belgesi değişiklikleri (design-dna, docs/10) kendi kod adımının commit'inde.

0. **ADR-090 Ek 5** (yönetici, TL onaylı belge commit'i; metin aşağıda). Ek 5, anayasa değişikliği incelemesinden teslim
   kapısıyla birlikte geçer (§10: yürürlük TL onaylı commit'le, inceleme sonra).
1. **Portal giriş düzeni** (frontend-engineer): dosya listesindeki adım 1 satırları. Doğrulama: `tsc -b`, `vitest`
   (`app/auth-layout`, `features/landing`, `code-standard`, `architecture`), `prettier`, `eslint`; tarayıcıda `/login`,
   `/ops/login`, `/onboarding` (1440, 375; TR + EN; portal açık temadayken de koyu) ve `/welcome`'un değişmediği.
4. **Logo** (frontend-engineer + devops): portal kenar çubuğu (açık ve koyu tema), karşılama, giriş, Keycloak başlığı,
   favicon; 24 ve 36 px.
2. **Keycloak giriş teması** (devops): yerel Keycloak'ta giriş (kurum realm'i), kayıt (`prompt=create`), parola
   sıfırlama ve operatör realm'i (`hisar-ops`) giriş ekranı; 1440 ve 375; klavyeyle odak halkası. Form gönderilmez.
3. **E-posta şablonu** (devops): Mailpit'e düşen bir Keycloak e-postası (K4) — görüntü.
6. **Renk sadeleştirmesi** (frontend-engineer): dosya listesindeki adım 6 satırları. Doğrulama: `tsc -b`, `vitest`
   (`features/landing`, `code-standard`, `architecture`, `i18n-keys`), `prettier`, `eslint`; tarayıcıda 1440 ve 375, tuvaldeki "sonra"
   panosuyla yan yana; lime renkli metin öğesi kalmadığı (hesaplanan renk ölçümü; üst çubuk bağlantısı üzerine gelme
   durumunda da), küçük işaretlerin lime kaldığı.
5. **Güvenlik yörüngesi** (frontend-engineer): 1440, 1366, 1280 (TR + EN), 1024, 375; tasarım tuvaliyle yan yana ekran
   görüntüsü; yatay taşma yok; düğüm, metin ve başlık kutuları çakışmıyor (ölçülür); azaltılmış harekette küre durur.

8. **Hero tek ton ve Başla düğmesi** (frontend-engineer, yönetici yazar — `docs/denetim/2026-11-27-tl-karar-kg-adim8-ana-oturum.md`; Ek 5 maddesi yönetici): "Hero tek ton ve Başla düğmesi"
   bölümündeki dosyalar ve doğrulama.

9. **Adım 8 kapanış düzeltmesi** (yönetici yazar, sahip frontend-engineer): "Adım 8 kapanış düzeltmesi" bölümü.

Uygulama sırası 0 → 1 → 4 → 2 → 3 → 5 → 6 → 7 → 8 → 9 (logo önce, giriş ekranları yeni logoyla doğrulanır); numaralar kimlik.
Sonra hat sonu `reviewer`, tek tam koşu (vitest, tsc -b, eslint, prettier src e2e, vite build), teslim kapısı.

## Anayasa / ADR etkisi

**ADR-090 Ek 5 (taslak):**
> **Ek 5 (2026-11-26, KG; TL: "keycloak temasını da buna göre güncelleyelim, ayrıca keycloakta bu ekran tamamen eski bunu
> atlamayı unutma", "fabreon logosunu da yeşil, lime, magenta renklerle güncelle"; logo seçimi "A (Önerilen)").**
> - **Giriş yüzeyleri** karşılamanın paletinde (Ek 4): portalın panel dışı ekranları (`AuthLayout`: oturum aç,
>   operatör girişi, başvuru / bekleme / ret) her zaman koyu, `.landing-theme` tokenlarıyla (tek yer
>   `frontend/src/brand-theme.css`), cam başlık, alt kenarda kavisli ışık çizgisi, tema düğmesi yok. Keycloak giriş /
>   kayıt ekranları (Ek 2 mekanizması, yalnızca CSS değerleri) gece laciverti zemin, magenta birincil düğme, turkuaz
>   bağlantı ve halka; e-postalar gece laciverti başlık, turkuaz → magenta çizgi, magenta bağlantı.
> - **Logo "Katman-F"** (geometri aynı): gece laciverti karo `#0B3A4A → #062634`, turkuaz `#08D1D1` kenar, çubuklar
>   üstten alta lime `#C6FF3A`, turkuaz `#08D1D1`, magenta `#C91268`; portal, karşılama, Keycloak, e-posta (karo düz
>   `#0B3A4A`) ve favicon'da aynı.
> - **Güvenlik yörüngesi** (Ek 4) onaylı tasarımdaki tam çembere getirildi: ≥1440 px yarıçap 360, 1280–1439 px 300;
>   başlık sol üstte; ikonlarda lime ayrıntı (lucide ikon sınıfıyla).
> - **Renk sadeleştirmesi** (TL: "KG'ye ekle"): renk cümbüşü yalnızca hero katmanları ve güvenlik küresinde; magenta
>   eylem ve marka işaretlerinde (düğme, logo çubuğu, geçiş çizgileri, hero / küre, bölüm ışığı), düz metin ve kart
>   zemininde magenta yok; lime yalnızca küçük işaret (nokta, onay, rozet), metin vurgusu açık turkuaz `--lp-label #7FE6E6`;
>   sektör kartları tek turkuaz ton (sektörü ikon taşır); mor ve turkuaz bölüm tonları yarı yoğunlukta.
> - **Hero tek ton ve Başla** (sürüm 9; TL: "katmanlı yapıyı tek renk turkuaz yapalım. ayrıca başla butonu da bizim
>   yeşilimsi ton olsun."): hero levhaları, etiket noktaları ve zemin kurdeleleri tek ton turkuaz (`#08D1D1`, açığı
>   `#5EE6E6` / `#7FE6E6`); Türkiye haritası da turkuaz; karşılamadaki "Başla" çağrısı lime `#C6FF3A`
>   dolgu, gece laciverti yazı, turkuaz odak halkası. Portal ve Keycloak birincil düğmeleri magenta kalır. Böylece renk
>   cümbüşü yalnızca güvenlik küresinde. Bu madde aynı ekteki üç ifadenin yerine geçer: "Renk sadeleştirmesi" maddesindeki "renk cümbüşü yalnızca hero katmanları ve güvenlik küresinde" → yalnızca güvenlik küresinde; magentanın "hero / küre" kullanımından "hero" kalkar (küre kalır); "lime yalnızca küçük işaret" (ve Ek 4'ün yerine geçen madde 4) → lime küçük işaret ve karşılamadaki Başla dolgusu. Geri dönüş: `hero-tones.css`, `.hx-map` ve `.lp-cta` değerleri.
> - **Ek 4'ün yerine geçen maddeleri:** (1) "Logo karosu Royal Blue `#105BFF` kalır" → yukarıdaki logo; (2) "Renkler
>   yalnızca landing CSS dosyalarında (S2)" → renk değişmezi landing CSS dosyalarında, `src/brand-theme.css`'te ve
>   `app/auth-layout.css`'te (S2 konum kümesi buna göre); (3) "Keycloak teması (Ek 2) bu ekle değişmez" → bu ekle yeni
>   palete uyumlandı; (4) "lime `#C6FF3A` vurgu" → lime yalnızca küçük işaret, metin vurgusu `--lp-label`.
> - **Reddedilenler:** giriş ekranlarına kullanıcının portal temasını bırakmak (karşılama → giriş → Keycloak akışında
>   tema üç kez değişiyordu) · Keycloak'ta iris geçişli düğmeyi korumak (magenta eylemle çelişir) · logoda turkuaz →
>   magenta ya da magenta → mor karo (seçenek B, C) · Keycloak sayfa şablonlarını değiştirmek (CSS yeterli; şablon
>   değişikliği sürüm yükseltmesini zorlaştırır) · tasarımdaki el çizimi ikonları kopyalamak (kendi ikon kodu; lucide
>   yeterli).
> - **Geri dönüş:** `fabreon.css` / `template.ftl` değerleri, `AuthLayout` sınıfları ve `auth-layout.css` geri alınır
>   (token dosyası karşılamada kalır); logo beş kopyada eski değerlere döner; yörünge `security-orbit.css`'teki özel
>   özellik değerleri ve başlık konumu geri alınarak elipse döner; sadeleştirme `tones.css` / `solutions.css` değerleri,
>   `--lp-label` kullanımları ve kart ton alanı geri alınarak döner.

**design-dna** (adımlara dağıtılmış):
- Adım 1, :46: "Yalnızca `/welcome`; … token'lar `.landing-theme` altında (`hero/landing.css`) …" → "Karşılama sayfası
  ve portalın panel dışı ekranları (`AuthLayout`); her zaman koyu, token'lar `.landing-theme` altında
  (`src/brand-theme.css`), portalın oturum sonrası teması değişmez."
- Adım 2–3, Keycloak paragrafı: "Keycloak giriş, kayıt ve e-postaları (`infra/keycloak/themes/hisar`) karşılamanın
  paletinde, her zaman koyu (ADR-090 Ek 5): gece laciverti zemin, magenta birincil düğme, turkuaz bağlantı; e-postada
  gece laciverti başlık bandı, turkuaz → magenta çizgi, magenta bağlantı."
- Adım 6, palet tablosu: `primary` satırı "Magenta `#C91268` | Birincil eylem ve marka işaretleri (logo çubuğu, geçiş
  çizgileri, hero / küre); düz metin ve kart zemininde yok"; `iris` satırı "Lime `#C6FF3A` | Yalnızca küçük işaret: eyebrow noktası, onay, rozet, nabız";
  yeni satır "label | Açık turkuaz `#7FE6E6` | Metin vurgusu: eyebrow yazısı, küçük başlık, mono etiket"; bölüm tonları
  satırına "yarı yoğunluk".
- Adım 4, palet tablosu: "logo karosu | Royal Blue `#105BFF`" → "logo | gece laciverti karo, turkuaz kenar, çubuklar
  lime / turkuaz / magenta".

Anayasa metni değişmez; ADR eki ve S2 konum kümesinin yazılı hâli (docs/10:880) değişir; `style.ts:29` yorumu test-engineer'a ayrı iş (İleride). §8: yeni
teknoloji yok. Değişmezlere dokunmaz. Anayasa boşluğu (denetmen önerisi, TL'ye): §4.1 madde 8 "400 satır" CSS'i kapsıyor mu
belirsiz; `landing.css` bu plandan sonra ~485 satır.

## İleride
- Reviewer DÜŞÜK (Ş11 ile adım 7'den çıkarıldı): `security-orbit.css` lime ayrıntıda `#c6ff3a` → `var(--iris)`; `landing-sections.test.tsx:69` yinelenen `getByText("Bankacılık")` satırı.
- `frontend/src/test/rules/style.ts:29` S2 yorumunun Ek 5 konum kümesine güncellenmesi (sahibi test-engineer; denetmen 2. tur Ş7). O zamana kadar yorum eski kalır; yazılı kural docs/10:880 ve Ek 5'te güncel. İsteğe bağlı: S2'yi testteki gerçek hâline eşitleyen ADR-094 eki (TL kararı).
- Açılır menülerin (`LanguageSwitcher`, kullanıcı menüsü) koyu tema altında portal kökünde açılması (karşılamada da
  böyle): Radix `Portal` `container`'ı ile tema kökü — ayrı küçük iş.
- Kalıcı ADR-098 eki ("kod ana oturumda") — KT'den süren takip.

## Doğrulama
- Adım başı hedefli test (yukarıda); sonda tek tam koşu.
- Görsel: tarayıcıda ekran görüntüleri (portal üç ekran, Keycloak dört ekran, e-posta); yatay taşma yok, kontrast:
  magenta düğme beyaz yazı 5,57:1, turkuaz bağlantı `#061827` üzerinde 9:1 üstü.
- E2E yok (TL istemedikçe); `e2e/` giriş senaryoları seçicileri (`getByRole("button", { name: … })`) değişmiyor.
- Sunucu: portal imajı + `infra/keycloak/themes` `git pull` ve Keycloak yeniden başlatma (tema önbelleği). Kısıt anahtarı
  yok, `make up-app` gerekmez.

## TL kararları / soruları (öneriyle)
- **K1 Yürütme:** KT gibi kod ana oturumda, auditor / reviewer alt ajan (TL istisnası, bu plana sınırlı kayıt).
  *Öneri: evet.*
- **K2 Kapsam:** `AuthLayout`'un üç kullanıcısı birden (oturum aç, operatör girişi, başvuru / bekleme / ret); kart yalnızca
  iki giriş ekranında. *Öneri: evet (tek düzen, tek görünüm).*
- **K3 Tema düğmesi:** giriş ekranlarından kalkar, her zaman koyu. *Öneri: kalksın.*
- **K4 E-posta:** şablon da güncellenir; doğrulama Mailpit'te, yerel demo kurumunda parola sıfırlama e-postasıyla (TL
  kendi deneme hesabıyla tetikler; ben parola girmem). *Öneri: evet.*
- **K6 Logo (sürüm 2):** seçenek A — TL seçti ("A (Önerilen)").
- **K7 Yörünge (sürüm 2):** tasarımdaki tam çember, başlık sol üstte, lime ayrıntılar; 1280–1439 ölçekli; KG'ye eklenir
  — TL seçti ("KG sürüm 2'ye ekle (Önerilen)").
- **K8 Renk sadeleştirmesi (sürüm 5):** tuvaldeki "sonra" değerleriyle KG'ye eklenir — TL seçti ("KG'ye ekle").
- **K9 Harita (sürüm 9):** hero'nun altındaki nokta Türkiye haritası (bugün mavi → magenta) da turkuaz
  (`#08D1D1` → `#7FE6E6`). — TL seçti ("Evet, turkuaz (Önerilen)").
- **K10 Diğer birincil düğmeler (sürüm 9):** yalnızca karşılamadaki üç "Başla" lime; portal giriş ve Keycloak "Oturum aç" /
  "Giriş yap" magenta kalır. — TL seçti ("Magenta kalsın (Önerilen)").
- **K5 Kavisli çizgi:** portal giriş ve Keycloak zemininin alt kenarında tek kavisli turkuaz → magenta çizgi.
  *Öneri: evet, tek çizgi (yoğunluk düşük).*

## Sürüm notu
- **Sürüm 2 (2026-11-26):** TL'nin sürüm 1 onayından sonraki isteği eklendi: logo yeni renklerde (K6, A) ve güvenlik
  yörüngesinin onaylı tasarıma getirilmesi (K7). Bugün, Hazır çözüm, Tasarım (Logo, Güvenlik yörüngesi), Dosya listesi,
  Adımlar 4–5, Ek 5 ve design-dna metni güncellendi. K1–K5 aynen.
- **Sürüm 3 (2026-11-26):** tasarım kapısı şartları (`docs/denetim/2026-11-26-kg-tasarim.md`):
  - Ş1: design-dna değişiklikleri adım 1, 2–3, 4 commit'lerine dağıtıldı; adım 0 yalnızca Ek 5; Ek 5 anayasa
    değişikliği incelemesi teslim kapısıyla (Adımlar).
  - Ş2: Ek 5'e TL'nin sürüm 2 sözü, logo A değerleri, yörünge, Ek 4'ün yerine geçen üç maddesi, S2 konumu ve logo /
    yörünge geri dönüşü eklendi; docs/10:880 ve `style.ts` yorumu adım 1'de; Bugün'deki S2 cümlesi düzeltildi.
  - Ş3: docs/10:118–119, :141 (adım 4) ve design-dna:46 (adım 1) dosya listesinde.
  - Ş4: `--h-iris-1` / `--h-iris-2` tabloda; satır 176 → 97.
  - Ş5: lime seçicileri `lucide-<ad>` sınıfıyla, kurulu paketin düğüm sırasıyla doğrulanmış tablo; konum seçicisi yok.
  - Ş6: `card` bayrağı yerine `AuthCard` bileşimi; ölü `wide` kalkar.
  - Öneriler: token dosyası TS yan etki içe aktarımıyla iki yerde (Vite tekilleştirir), yeri `src/brand-theme.css`
    (`src/styles/` yerine), `.auth-*` sınıfları `app/auth-layout.css`'te; yörünge özel özelliklerle; `.auth-stage`'e
    `color-scheme: dark`; test davranış ölçer; Keycloak kavisli çizgi mevcut `background` kuralında katman; Bugün'deki
    satır / sınıf yanlışları düzeltildi; CSS 400 satır boşluğu TL'ye.
- **Sürüm 4 (2026-11-26):** Ş7 (2. tur): `style.ts` yorum değişikliği plandan çıkarıldı, test-engineer'a ayrı iş (İleride); S2'nin yazılı kümesi docs/10:880 ve Ek 5'te güncel. Adım 5 başlık / p6 çakışma ölçümü teslim notuna yazılacak (öneri).
- **Sürüm 5 (2026-11-26):** K8 renk sadeleştirmesi eklendi (Bugün, Tasarım › Renk sadeleştirmesi, Dosya listesi ve Adım 6, Ek 5 maddesi ve geri dönüşü, design-dna adım 6). K1–K7 ve sürüm 4'ün geri kalanı aynen.
- **Sürüm 6 (2026-11-27):** 3. tur şartları: Ş8 Kapsam dışı satırı K8'e göre; Ş9 `landing-page.tsx:62` üzerine gelme rengi Bugün'de ve adım 6'da; Ş10 Ek 5 ve design-dna'da magenta "eylem ve marka işaretleri; düz metin ve kart zemininde yok". Öneriler: `--sol-ink: var(--lp-label)`, adım 6 vitest'e `architecture`, Ek 4 yerine geçen maddeler (4) lime.
- **Sürüm 7 (2026-11-27):** hat sonu reviewer bulguları için adım 7 (Hat sonu düzeltmesi bölümü). İstisna kapsamı TL kararıyla adım 6 ve 7'ye genişledi (`docs/denetim/2026-11-27-tl-karar-kg-istisna-kapsam.md`). Adım 0–6 ve tasarım değişmez.
- **Sürüm 8 (2026-11-27):** Ş11 (5. tur): TL'ye gösterilen seçenek metninin kapsamadığı iki kalem (lime token, yinelenen test satırı) adım 7'den çıkarılıp İleride'ye yazıldı. Adım 7'nin geri kalanı aynen.
- **Sürüm 9 (2026-11-27):** TL isteği: hero katmanları tek ton turkuaz, "Başla" lime (Hero tek ton ve Başla düğmesi bölümü, adım 8, Ek 5 maddesi, K9–K10). Adım 0–7 ve tasarımları değişmez.
- **Sürüm 10 (2026-11-27):** 7. tur şartları: Ş12 adım 8 ve ek teslim kapısına kadar yürütme biçimi TL kararıyla kayda yazılır (koddan önce); Ş13 Ek 5 maddesi önceki üç ifadenin yerine geçtiğini yazar, design-dna `primary` / `iris` satırları ve docs/10:133 dosya listesinde. Öneriler: Ek 5 incelemesi ek teslim kapısında, `hero-tones.css` yorum cümlesi.
- **Sürüm 11 (2026-11-27):** adım 8 hedefli reviewer bulguları için adım 9 (docs/10:116–117 tema satırı, `hero.tsx:11` yorumu). Adım 0–8 değişmez.
- **Sürüm 12 (2026-11-27):** 9. tur şartları: Ş14 Ek 5'e Ek 4'ün "tek renk katman" reddinin TL kararıyla tersine çevrildiği cümlesi (ayrı ADR commit'i); Ş15 `turkiye-map.tsx:6` ve `brand-theme.css:32` yorumları adım 9'a; docs/10 satır numarası :118. Adım 0–8 değişmez.
