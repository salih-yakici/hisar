PLAN SÜRÜMÜ: `4698404bba442e8383ad864c26f0fb6a6a098721` — `docs/planlar/KG.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Plan doğru yerde ve yığın içinde. Yeni teknoloji, paket, API, göç ya da arka uç değişikliği yok. Mevcut mekanizmalar kullanılıyor: `.dark.landing-theme` tokenları, Keycloak `--h-*` / PatternFly değişkenleri, satır içi e-posta renkleri. Mimari testleri `app/` → `styles/` ve `features/landing` → `styles/` CSS içe aktarımını engellemiyor. Kalan sorunlar şunlar: KT 1. turda (Ş4) yakalanan sahiplik / commit hatası aynen tekrarlanmış. ADR-090 Ek 5 taslağı logo kararını ve S2 konum genişlemesini yazmıyor. Keycloak değer tablosu eksik. Lime ikon seçicisi yanlış. `card` bir bayrak parametresi. ŞARTLI UYGUN kod izni değildir.

BULGULAR (önem sırasıyla):

1. [ANAYASA §10 › Kapsam, §11; team-workflow "alan belgeleri → değişen kodun sahibi, kodla aynı commit'te"; ADR-098 ek 5 madde 4] `KG.md` › Adımlar, adım 0 ve Dosya listesi ("`docs/design-dna.md` … yönetici (adım 0)").
   - Sorun: design-dna bir alan belgesi; `tl_approval.py:37-46` bu dosyaya dokunan commit'te `Denetim:` satırı ister. Plan değişikliği kodsuz adım 0'a ve "yönetici" sahipliğine koyuyor. TL istisna kaydı (`docs/denetim/2026-11-26-tl-karar-kg-ana-oturum.md`, "Geçerlilik: yalnızca … kod adımları 1–5") adım 0'ı kapsamıyor.
   - Plan, ADR-090 Ek 5'in anayasa değişikliği incelemesinden geçeceğini de yazmıyor.
   - Bu, KT tasarım kaydındaki bulgu 4 / Ş4'ün aynısı (`docs/denetim/2026-11-26-kt-tasarim.md:30-33`).
   - Düzeltme: design-dna değişiklikleri ilgili kod commit'lerine dağıtılsın: giriş / token yolu adım 1'e, Keycloak paragrafı adım 2'ye, logo satırı adım 4'e. Her commit `TL istisnası:` ve `Denetim:` satırlarını taşısın. Adım 0'da yalnızca ADR-090 Ek 5 kalsın. Planda "Ek 5 anayasa değişikliği incelemesinden geçer (teslim kapısıyla birlikte)" cümlesi yer alsın.

2. [ANAYASA §10 ADR kalemleri; §4.2 › Kod standardı (S2 ayrıntısı docs/10 "Kod standardı"); denetmen tasarım kapısı madde 10] `KG.md` › Anayasa / ADR etkisi (Ek 5 taslağı) ve › Bugün (S2 maddesi).
   - Ek 5'in Karar bölümünde yeni logo yok. Seçenek B ve C reddedilenlerde geçiyor ama seçilen A'nın değerleri (gece laciverti karo, turkuaz kenar, lime / turkuaz / magenta çubuklar) yazılmamış. Geri dönüş bölümü logoyu ve yörüngeyi anmıyor.
   - TL'nin sürüm 2 sözü Ek 5'in başlığında yok ("fabreon logosunu da yeşil, lime, magenta renklerle güncelle").
   - "Logo karosu … bu ekle kapanır" ifadesi belirsiz. Ek 4'te kalkan madde açıkça "Logo karosu Royal Blue `#105BFF` kalır" (`docs/adr/README.md:3912`).
   - Ek 4 "Renkler yalnızca landing CSS dosyalarında (S2)" diyor (`docs/adr/README.md:3911`). docs/10:880'deki S2 tanımı da "yalnızca `index.css`, `landing.css` ve izinli logo". Plan token bloğunu bu kümenin dışına, `src/styles/brand-theme.css`'e taşıyor. Bu, S2'nin yazılı konum kapsamını genişletir. Plandaki Bugün maddesi "CSS serbest" diyor; `style.ts:29` yorumu ise "yalnızca index.css / landing.css". Test yalnızca TS/TSX tarıyor (`scan.ts:31`), ama yazılı kural daha dar.
   - Düzeltme:
     - Ek 5'e TL'nin sürüm 2 sözü, logo kararı (A değerleri) ve logo / yörünge geri dönüşü eklensin.
     - Ek 5, Ek 4'ün iki maddesinin yerine geçtiğini açıkça yazsın: logo karosu ve renk konumu. Renk konumu maddesinin yeni hâli: "renk değişmezi landing CSS dosyalarında ve `src/styles/brand-theme.css`'te".
     - docs/10:880 S2 satırı adım 1 commit'inde buna göre güncellensin: landing CSS dosyaları + `styles/brand-theme.css`.
     - Bugün'deki S2 cümlesi düzeltilsin.

3. [ANAYASA §13 bitti tanımı (belge güncel); §4.2 tutarlılık] `KG.md` › Dosya listesi.
   - Değişiklikten sonra yanlış kalacak cümleler planda yok:
     - `docs/10-portal-tasarim.md:118-119`: "logo karosu Royal Blue kalır"
     - `docs/10-portal-tasarim.md:141`: "mavi karoda … üstteki iris"
     - `docs/design-dna.md:46`: "Yalnızca `/welcome`; … token'lar `.landing-theme` altında (`hero/landing.css`)". Tokenlar artık `styles/brand-theme.css`'te ve giriş ekranlarında da kullanılıyor.
   - Düzeltme: docs/10:118 ve :141 adım 4'ün, design-dna:46 adım 1'in dosya listesine eklensin.

4. [ANAYASA §1.1 (eksik uygulama), plan tutarlılığı] `KG.md` › Keycloak giriş teması tablosu.
   - `--h-iris-1: #5eead4` ve `--h-iris-2: #8b5cf6` (`fabreon.css:34-35`) tabloda yok.
   - Bu değişkenleri kullanan yerler:
     - kart üst çizgisi `.pf-v5-c-login__main::before` (`fabreon.css:117`)
     - `--pf-v5-global--primary-color--200` (`fabreon.css:51`)
   - Plan "yalnızca tablodaki değerler" dediği için bu yerlerde eski turkuaz → mor iris kalır.
   - Bugün'deki "gölge, 176" satır numarası yanlış; gerçek satır `fabreon.css:97`. Plan aynı değeri başka yerde 97 olarak veriyor.
   - Düzeltme: tabloya `--h-iris-1` / `--h-iris-2` için yeni değerler eklensin (öneri: `#08d1d1` / `#c91268`, kart üst çizgisi turkuaz → magenta). Satır numarası düzeltilsin.

5. [ANAYASA §6 (bileşenin kendi mekanizması), §1.1; "Bugün" iddiası birincil kaynakla] `KG.md` › Hazır çözüm notu ("`.lp-orbit-node svg > :last-child` ve gerekirse konum başına seçici") ve › Tasarım › Güvenlik yörüngesi › İkonlar.
   - Kurulu lucide-react 1.50.0'ın düğüm sırasıyla (`node_modules/lucide-react/dist/esm/icons/*.mjs`) `:last-child` şunları seçer:
     - Server: iki noktadan yalnızca biri (plan "iki nokta çizgisi" diyor)
     - Database: orta bant (plan "alt bant" diyor)
     - VenetianMask: tek göz yuvası (plan "göz yuvaları" diyor)
     - KeyRound: anahtar deliği dairesi (plan "diş" diyor)
   - Planın yedek yolu olan konum sınıfı (`.p<n>`), CSS'i `SECURITY` içerik sırasına bağlar.
   - lucide her ikona kendi sınıfını koyar: `lucide-<ad>` (`shared/src/build/buildLucideIconNode.mjs:20`). Ikona özgü biçim için bileşenin kendi mekanizması bu.
   - Düzeltme: seçiciler ikon sınıfıyla yazılsın ve her ikonun alt öğesi kurulu paketin sırasıyla planda doğru verilsin:

     | İkon | Seçici |
     |---|---|
     | Server | `.lucide-server line` (iki nokta) |
     | Database | `.lucide-database path:last-child` (orta bant) |
     | EyeOff | `.lucide-eye-off path:last-child` (çapraz) |
     | VenetianMask | `.lucide-venetian-mask path:nth-child(odd)` (iki göz yuvası) |
     | KeyRound | `.lucide-key-round circle` (delik; "diş" ifadesi düzeltilsin) |
     | ClipboardCheck | `.lucide-clipboard-check path:last-child` (onay) |

     `.p<n>` ve genel `svg > :last-child` kullanılmasın.

6. [ANAYASA §4.2.2 bayrak parametresi; §4.2 ölü kod] `KG.md` › Dosya listesi ("`auth-layout.tsx` … `card` prop'u"); `frontend/src/app/auth-layout.tsx:11-16`.
   - `card` boolean prop'u düzenin çıktısını değiştiren bir bayrak.
   - Aynı dosyadaki `wide` prop'u ölü: üç kullanıcıdan hiçbiri geçmiyor (`routes/login.tsx:32`, `routes/ops_.login.tsx:36`, `routes/onboarding.tsx:22`).
   - Düzeltme: kart bileşimle kurulsun. Örneğin aynı dosyada `AuthCard` (S12 uyumlu); `login` ve `ops_.login` içeriklerini onunla sarar. `wide` prop'u kaldırılsın.

Şartlar:
- Ş1: Bulgu 1. design-dna değişiklikleri ilgili kod adımlarının commit'lerine dağıtılır (`TL istisnası:` + `Denetim:`). Adım 0 yalnızca ADR-090 Ek 5 olur. Ek 5'in anayasa değişikliği incelemesi planda yazılır.
- Ş2: Bulgu 2. Ek 5 şunları içerir: TL'nin sürüm 2 sözü, logo A kararı ve değerleri, logo / yörünge geri dönüşü, Ek 4'ün "logo karosu" ve "renkler yalnızca landing CSS" maddelerinin açıkça yerine geçmesi ve S2 konumuna `src/styles/brand-theme.css`'in eklenmesi. docs/10:880 adım 1'de güncellenir. Bugün'deki S2 cümlesi düzeltilir.
- Ş3: Bulgu 3. docs/10:118, docs/10:141 ve design-dna:46 dosya listesine ve ilgili adımlara eklenir.
- Ş4: Bulgu 4. Keycloak tablosuna `--h-iris-1` / `--h-iris-2` eklenir. Satır numarası 176 → 97 düzeltilir.
- Ş5: Bulgu 5. Lime ayrıntı `lucide-<ad>` sınıfıyla seçilir. Her ikonun alt öğesi kurulu pakete göre doğru yazılır. Konum seçicisi kullanılmaz.
- Ş6: Bulgu 6. `card` bayrağı yerine bileşim kullanılır. Ölü `wide` prop'u kaldırılır.

Doğrulananlar (kanıt):
- TL onayı: commit iletisinde `TL onayı: 2026-11-26 — "Onayla (Önerilen)"`. `tl_approval.py main HEAD` → "2 commit denetlendi, 0 sorunlu", çıkış 0. `git diff 4698404b -- docs/planlar/KG.md` boş.
- Mimari: `architecture.test.ts` ve `layers.ts` yalnızca `.ts/.tsx` dosyalarındaki `from` içe aktarımlarını tarıyor. CSS içe aktarımı (`import "….css"` / `@import`) hiçbir kuralın kapsamında değil. Yeni dosya bir özellikten başka bir özelliğe içe aktarma yaratmıyor.
- Dosya boyutu testi yalnızca TS/TSX ölçüyor. Dokunulan TSX dosyaları küçük: auth-layout 38, login 46, ops_.login 59, security-section 44 satır.
- S2 logo izin listesi `code-standard.test.ts:27` (`fabreon-mark.tsx`).
- Logo beş kopya: `git grep 105BFF` sonuçları fabreon-mark.tsx, favicon.svg, Keycloak fabreon-mark.svg ve template.ftl. Gölge `fabreon.css:97`'de.
- Keycloak: `theme.properties` `parent=keycloak.v2`, `darkMode=true`. `compose.yml:344` `start-dev`; Keycloak belgesi (server/configuration): "Theme-caching and template-caching is disabled."
- Kontrast (WCAG formülü, kendi hesabım):

  | Ön plan | Zemin | Oran |
  |---|---|---|
  | `#C91268` | beyaz | 5.57 |
  | `#DB1A78` | beyaz | 4.74 |
  | `#08D1D1` | `#061827` | 9.46 |
  | `#0B2B39` | beyaz | 14.8 |

- §8: yeni paket ya da teknoloji yok. `@fontsource-variable/inter` ve `lucide-react` zaten kurulu.

ÖNERİLER (karar etkilemez):
- Token dosyasını `landing.css` içinde CSS `@import` ile ve `auth-layout.tsx`'te TS ile, yani iki kez yüklemek, Inter font-face ve token bloğunu iki CSS parçasına kopyalayabilir. `landing-page.tsx`'te diğer CSS'ler gibi TS yan etki içe aktarımıyla yüklemek Vite'ın tekilleştirmesini kullanır.
- `src/styles/` tek dosyalık yeni bir üst dizin; §4.1 ağacında yok (ağaç kapsamlı değil, yasak da değil). `src/` kökü (`index.css`'in yanı) daha az yapı ekler. `.auth-*` sınıflarının "brand-theme" adlı dosyada durması da adı bulanıklaştırıyor.
- `security-orbit.css`: 1280 ve 1440 kırılımlarında konum bloklarını kopyalamak yerine `--r`, `--node`, `--text` özel özellikleri tanımlanıp yalnızca bunlar yeniden verilebilir. Daha kısa olur ve kopya blok önlenir.
- `.auth-stage`'e `color-scheme: dark` eklenebilir. Portal açık temadayken yerel form denetimleri ve kaydırma çubuğu açık kalır.
- `auth-layout.test.tsx`'te sınıf adı yerine davranış ölçülebilir: tema düğmesinin rolüyle yokluğu, kartın içinde başlığın bulunması (§9, teslim madde 9).
- Keycloak'taki kavisli çizgi (K5), "yeni seçici yok" kuralıyla yalnızca mevcut `background` kuralına bir katman olarak eklenebilir. Planda açıkça yazılması yürütmede tereddüdü önler.
- Bugün bölümündeki küçük yanlışlar: `landing.css` token bloğu 6–41. Dosya 521 satır ("60–532" değil). Kap sınıfı `px-4 sm:px-8 lg:px-14`.
- Anayasa boşluğu (TL'ye): §4.1 madde 8 "400 satır sınırdır" CSS'i kapsıyor mu belirsiz. Test yalnızca TS/TSX ölçüyor; `landing.css` bugün 521 satır, bu plandan sonra ~485 kalır.

Koşulan testler: `python3 .github/scripts/tl_approval.py main HEAD` → çıkış 0, "2 commit denetlendi, 0 sorunlu". Ön yüz testleri koşulmadı: tasarım kapısı, kod yok.
Doğrulanamayan risk: Onaylı tasarım tuvaline (Guvenlik.dc.html) göre yörünge ölçüleri (r 360/300, düğüm 108/96, metin 300/260) tarayıcıda ölçülmedi. 1440'ta yatay toplam ±680 px, kabın iç genişliğini (1128) aşar. Bölümde `overflow-x-clip` olduğu için görünüm alanı içinde kalması gerekir (kaydırma çubuğuyla 1440'ta ~32 px, 1280'de ~50 px pay). Adım 5'teki ölçüm bunu doğrulamalı. Başlığın sol üstte mutlak konumu, p6'nın sola uzanan metniyle çakışabilir.
