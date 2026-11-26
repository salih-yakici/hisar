# KG — Giriş temaları: Keycloak ekranları, e-postalar ve portal giriş düzeni yeni palete

**Durum: sürüm 1 (2026-11-26). TL onaylı (2026-11-26 — "Önerilerle onayla (Önerilen)", K1–K5 önerilen); denetmen tasarım kapısı bekliyor.**

- **Kaynak / TL isteği (aynen):** "lokale kuralım ve keycloak temasını da buna göre güncelleyelim, ayrıca keycloakta bu
  ekran tamamen eski bunu atlamayı unutma" (ekran görüntüsü: portal `/login`, "Oturum aç").
- **Bağlam:** KT (ADR-090 Ek 4) karşılama sayfasını yeni palete taşıdı; Ek 4 "Keycloak teması ayrı bir planla yeni palete
  uyumlanır" dedi (`docs/planlar/KT.md` › İleride). TL'nin gösterdiği "eski ekran" Keycloak değil, portalın kendi giriş
  sayfası (`/login`, `AuthLayout`); ikisi birlikte ele alınır, çünkü kullanıcı karşılamadan → portal giriş → Keycloak'a
  tek akışta geçer.
- **Kapsam dışı:** portalın oturum sonrası teması (kenar çubuğu, paneller; açık / koyu tema aynen), karşılama sayfası,
  Keycloak sayfa şablonları (`.ftl` giriş sayfaları; yalnızca CSS), realm ayarları, metinler.
- **Boyut:** küçük-orta. Ön yüz (`frontend/src/app`, bir paylaşılan CSS), Keycloak teması (`infra/keycloak/themes/hisar`,
  CSS + e-posta şablonu), belge. Göç, API, arka uç yok.

## Bugün (ölçüldü)

- **Portal giriş düzeni** `frontend/src/app/auth-layout.tsx`: portal teması (kullanıcının açık / koyu seçimi), `bg-card`
  başlık bandı + `border-b`, `FabreonMark`, `LanguageSwitcher`, `ThemeToggle`; içerik `max-w-lg` sütun, düz zemin.
  Kullananlar: `routes/login.tsx` (Oturum aç, e-posta → kurum realm'i), `routes/onboarding.tsx` (`EntryPage`: başvuru,
  bekleme, ret), `routes/ops_.login.tsx` (operatör girişi). Düğme portalın Royal Blue `--primary`'si.
- **Karşılama tokenları** `features/landing/components/hero/landing.css:5–41` `.dark.landing-theme` bloğu (zemin
  `#061827`, kart `#062634`, birincil magenta `#C91268`, halka turkuaz `#08D1D1`, `--iris*`, Inter, iki radyal ışıklı
  zemin). Dosya yalnızca `landing-page.tsx:8`'de içe aktarılıyor; bloğun geri kalanı (60–532) hero sahnesi.
- **Keycloak giriş teması** `infra/keycloak/themes/hisar/login/resources/css/fabreon.css` (288 satır; `theme.properties`
  `parent=keycloak.v2`, `darkMode=true`): eski palet — `--h-background #21232e`, kart `rgb(40 43 56 / .72)`,
  `--h-iris #7cf2de`, iris geçişli birincil düğme (`#5eead4 → #8b5cf6`, koyu yazı `#14161f`, satır 216–231), bağlantı
  üzerine gelme `#a7f7ea`, menü `#2a2d3a`, zeminde mavi / mor radyal ışık + kare ızgara (66–76). Logo karosu Royal Blue
  (`rgb(16 91 255 / .55)` gölge, 176). Tarayıcıda görüldü (kayıt ekranı, `prompt=create`): Charcoal kart, turkuaz→mor
  "Kayıt ol" düğmesi.
- **E-posta** `infra/keycloak/themes/hisar/email/html/template.ftl`: `#21232E` başlık bandı, satır içi Katman-F (karo
  `#105BFF`, çubuklar `#5EEAD4` / `#ffffff` / `#a9c3ff`), `#5EEAD4 → #8B5CF6` 3 px çizgi, beyaz gövde, `#21232E` yazı,
  `#105BFF` bağlantı.
- **Keycloak yerelde `start-dev`** (`compose.yml:344`): tema önbelleği kapalı, CSS değişikliği sayfa yenilemeyle görünür.
  Sunucuda `start --optimized`: tema önbelleği açık, Keycloak yeniden başlatılır (Ek 2'deki sunucu adımı).
- **S2** (`src/test/rules/style.ts:29`): renk değişmezi yalnızca TS/TSX'te yasak; CSS serbest. Tailwind `dark:` varyantı
  `.dark *` ile çalışır (`index.css:19`), karşılama aynı yöntemle portal temasından bağımsız koyu.

## Hazır çözüm notu (§6)

| İhtiyaç | Karar |
|---|---|
| Portal giriş ekranlarında yeni palet | Karşılamanın token bloğu aynen: blok paylaşılan bir CSS dosyasına taşınır, `AuthLayout` kökü `dark landing-theme` sınıfını alır. Yeni token, yeni bileşen, yeni paket yok |
| Keycloak renkleri | Mevcut `--h-*` değişkenleri ve PatternFly 5 değişkenleri (Ek 2 mekanizması); yalnızca değerler. Şablon (`.ftl`) değişmez |
| Zemin kavisli çizgisi | KT'nin `sections/tones.css` `::after` satır içi SVG çizgisi deseni (K5) |
| E-posta | Satır içi renkler (istemci uyumu, Ek 2); yalnızca değerler |

## Tasarım

### Portal giriş düzeni (`AuthLayout`)
- Kök `div`: `dark landing-theme auth-stage flex min-h-svh flex-col text-foreground`. Tokenlar karşılamadakiyle aynı;
  düğme magenta, halka turkuaz, kart `#062634`, Inter.
- Token bloğu `landing.css`'ten `frontend/src/styles/brand-theme.css`'e taşınır (seçici `.dark.landing-theme` aynen;
  font içe aktarımı dahil). `landing.css` dosyanın başında onu içe aktarır, `auth-layout.tsx` de içe aktarır. Hero sahnesi
  giriş paketine girmez.
- `auth-stage` (aynı dosyada, `@layer components`): zemine karşılamanın radyal ışıkları + alt kenarda tek kavisli
  turkuaz → magenta ışık çizgisi (K5), sabit konum; `prefers-reduced-motion` gerekmez (hareket yok).
- Başlık bandı: `bg-card` yerine saydam cam (`rgb(6 38 52 / .45)` + alt kenar `rgb(240 246 255 / .12)`), işaret ve ad
  aynı. `ThemeToggle` bu düzenden kalkar (K3): ekran her zaman koyu, düğme hiçbir şeyi değiştirmez.
- İçerik sütunu: başlık + form bir cam kart içinde (`lp-glass` karşılığı, `rounded-2xl p-6 sm:p-8`), `max-w-md`.
  Kart yalnızca `login` ve `ops_.login`'de; `onboarding` (`EntryPage`) kendi kartlarını taşıdığı için düz kalır (K2).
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
| `--h-ring` | turkuaz .35 | `rgb(8 209 209 / .4)` |
| birincil düğme | iris geçişi, koyu yazı | düz magenta `#c91268`, beyaz yazı (5,57:1), üzerine gelme `#db1a78` (portal "Başla" ile aynı) |
| ikincil (tertiary) düğme | iris kenar | cam: `rgb(240 246 255 / .14)` kenar |
| menü / açılır liste | `#2a2d3a` | `#0a2e40` |
| zemin | mavi + mor ışık, ızgara | turkuaz (`rgb(8 209 209 / .12)`) + mor (`rgb(123 47 247 / .12)`) ışık, ızgara aynı, alt kenarda kavisli çizgi (K5) |
| logo karosu | Royal Blue | aynı (Ek 4, K3 KT) |

Dosya başındaki yorum ve `theme.properties` yorumu yeni paleti anlatır. Yeni seçici yok; yalnızca değer ve
yukarıdaki iki kuralın (birincil, tertiary) gövdesi.

### E-posta (`template.ftl`)
- Başlık bandı `#21232E` → `#061827`; alt çizgi `#5EEAD4 → #8B5CF6` → `#08D1D1 → #C91268` (düz yedek `#08D1D1`).
- Gövde yazısı `#21232E` → `#0B2B39` (beyaz üzerinde 14:1 üstü); bağlantı `#105BFF` → `#C91268` (beyaz üzerinde 5,57:1).
- Katman-F işaret çubukları (`#5EEAD4` / `#ffffff` / `#a9c3ff`) ve karo (`#105BFF`): marka işareti, aynen
  (`fabreon-mark.tsx` ile aynı).

## Dosya listesi

| Dosya | Değişiklik | Sahip |
|---|---|---|
| `frontend/src/styles/brand-theme.css` | yeni: `.dark.landing-theme` token bloğu (taşındı) + `.auth-stage`, `.auth-card`, `.auth-bar` | frontend-engineer |
| `frontend/src/features/landing/components/hero/landing.css` | token bloğu çıkar, `@import` ile paylaşılan dosya | frontend-engineer |
| `frontend/src/app/auth-layout.tsx` | kök sınıflar, cam başlık, `ThemeToggle` kalkar, `card` prop'u | frontend-engineer |
| `frontend/src/routes/login.tsx`, `routes/ops_.login.tsx` | içerik `card` ile | frontend-engineer |
| `frontend/src/app/auth-layout.test.tsx` | yeni: kökte `dark landing-theme`, tema düğmesi yok, `card` kartı | frontend-engineer |
| `infra/keycloak/themes/hisar/login/resources/css/fabreon.css` | değerler (tablo) | devops |
| `infra/keycloak/themes/hisar/login/theme.properties` | yorum | devops |
| `infra/keycloak/themes/hisar/email/html/template.ftl` | renk değerleri | devops |
| `docs/design-dna.md` | Keycloak cümlesi + portal giriş ekranları satırı | yönetici (adım 0) |
| `docs/adr/README.md` | ADR-090 Ek 5 | yönetici (adım 0) |
| `docs/10-portal-tasarim.md` | giriş / başvuru ekranları görünüm cümlesi | frontend-engineer (adım 1) |

## Adımlar (adım başı commit)

0. **ADR-090 Ek 5 + design-dna** (yönetici, TL onaylı belge commit'i). Metin aşağıda.
1. **Portal giriş düzeni** (frontend-engineer): `brand-theme.css`, `landing.css` içe aktarımı, `AuthLayout`, iki rota,
   test, docs/10. Doğrulama: `tsc -b`, `vitest` (`app/auth-layout`, `features/landing`, `code-standard`,
   `architecture`), `prettier`, `eslint`; tarayıcıda `/login`, `/ops/login`, `/onboarding` (1440, 375; TR + EN) ve
   `/welcome`'un aynı göründüğü (token taşıması görsel değişiklik yapmamalı).
2. **Keycloak giriş teması** (devops): `fabreon.css`, `theme.properties`. Doğrulama: yerel Keycloak'ta giriş (kurum
   realm'i), kayıt (`prompt=create`), parola sıfırlama ekranları ve operatör realm'i (`hisar-ops`) giriş ekranı;
   1440 ve 375; odak halkası klavyeyle görünür. Form gönderilmez.
3. **E-posta şablonu** (devops): `template.ftl`. Doğrulama: Mailpit'e düşen bir Keycloak e-postası (yerel demo
   kurumunda parola sıfırlama e-postası TL'nin kendi denemesiyle ya da `kcadm` test e-postasıyla; K4) — görüntü.

Sonra hat sonu `reviewer`, tek tam koşu (vitest, tsc -b, eslint, prettier src e2e, vite build), teslim kapısı.

## Anayasa / ADR etkisi

**ADR-090 Ek 5 (taslak):**
> **Ek 5 (2026-11-26, KG; TL: "keycloak temasını da buna göre güncelleyelim, ayrıca keycloakta bu ekran tamamen eski bunu
> atlamayı unutma").** Giriş yüzeyleri karşılamanın paletinde (Ek 4): portalın panel dışı ekranları (`AuthLayout`:
> oturum aç, operatör girişi, başvuru / bekleme / ret) her zaman koyu, `.landing-theme` tokenlarıyla (paylaşılan
> `src/styles/brand-theme.css`), cam başlık, alt kenarda kavisli ışık çizgisi, tema düğmesi yok. Keycloak giriş /
> kayıt ekranları (Ek 2 mekanizması, yalnızca CSS değerleri) gece laciverti zemin, magenta birincil düğme, turkuaz
> bağlantı ve halka; e-postalar gece laciverti başlık, turkuaz → magenta çizgi, magenta bağlantı. Logo karosu ve
> Katman-F işareti değişmez. Ek 4'ün "Keycloak teması bu ekle değişmez" maddesi bu ekle kapanır.
> **Reddedilenler:** giriş ekranlarına kullanıcının portal temasını bırakmak (karşılama → giriş → Keycloak akışında
> tema üç kez değişiyordu) · Keycloak'ta iris geçişli düğmeyi korumak (portal ve karşılamadaki magenta eylemle
> çelişir) · Keycloak sayfa şablonlarını değiştirmek (CSS yeterli; şablon güncellemesi Keycloak sürüm yükseltmesini
> zorlaştırır).
> **Geri dönüş:** `fabreon.css` / `template.ftl` değerleri ve `AuthLayout` sınıfları geri alınır; token dosyası
> karşılamada kalır.

**design-dna:** "Keycloak giriş, kayıt ve e-postaları … şimdilik önceki karşılama paletiyle kalır …" paragrafı yerine:
"Keycloak giriş, kayıt ve e-postaları (`infra/keycloak/themes/hisar`) ve portalın panel dışı ekranları (`AuthLayout`)
karşılamanın paletinde, her zaman koyu (ADR-090 Ek 5); tokenlar `src/styles/brand-theme.css`'te tek yerde."

Anayasa değişmez. §8: yeni teknoloji yok. Değişmezlere dokunmaz.

## İleride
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
- **K5 Kavisli çizgi:** portal giriş ve Keycloak zemininin alt kenarında tek kavisli turkuaz → magenta çizgi.
  *Öneri: evet, tek çizgi (yoğunluk düşük).*
