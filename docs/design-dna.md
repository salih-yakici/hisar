# Tasarım DNA'sı

Portalın görsel dilinin tek kaynağı. Değerler `frontend/src/index.css`'te birebir karşılığını bulur;
yeni renk ya da ölçü uydurulmaz. 1.10'da (2026-10-04) yeniden yazıldı: taban tema **shadcnblocks
"vtron"** (`npx shadcn add @shadcnblocks/theme/vtron`), örnek ekranlar shadcnblocks Admin Kit kalıpları.

## Konumlanma

| | Tercih | Neden |
|---|---|---|
| Kişilik | Canlı, modern, "AI-native bulut" | Vitrin ve günlük araç aynı ürün |
| Renk | Elektrik mavisi vurgu + 5 renkli grafik paleti | Marka tanınırlığı; veri renkle okunur |
| Derinlik | İnce kenarlık + yumuşak gölge, üzerine gelince yükselme | Kartlar dokunulabilir hissettirir |
| Köşe | Belirgin yuvarlak (1.3rem kart) | vtron kimliği |
| Yoğunluk | Ferah panel, sıkışık tablo | Panel nefes alır, listeler tarar |
| Hareket | Kısa ve anlamlı (yükselme, ilerleme, kayan grafik) | Canlılık; yorgunluk değil |

## Renk

Token'lar shadcn adlarıyla (`--primary`, `--muted-foreground` …). Açık/koyu iki tema.

| Rol | Açık | Koyu | Kullanım |
|---|---|---|---|
| primary | `oklch(0.573 0.234 264)` elektrik mavisi | aynı ton | Birincil buton, aktif gezinme, bağlantı, odak, grafik-1 |
| background | neredeyse beyaz | saf siyah | Sayfa zemini |
| card | beyaz | `oklch(0.168 0 0)` | Kart yüzeyi |
| muted-foreground | gri-lacivert | gri-lacivert | İkincil metin, etiket |
| accent / accent-soft | açık mavi tonu | koyu mavi tonu | Üzerine gelme, seçili satır, yumuşak vurgu zemini |
| chart-1…5 | mavi, camgöbeği, limon, yeşil, mercan | (koyu modda daha parlak) | Grafikler, üretilmiş kart görselleri; skill kategori simgesi (dekoratif, 1, 2, 4, 5 + nötr) |
| success / warning / destructive / info | yeşil / amber / kırmızı / mavi | | **Yalnızca durum** (hazır, işleniyor, hata, bilgi) |
| on-media / scrim | beyaz / siyah | aynı | Görsel, degrade ya da doygun dolgu üstündeki metin ve kenar (`text-on-media`); görsel üstü karartma (`bg-scrim/35`) |
| logo-plate / on-light | beyaz / koyu lacivert | aynı | Satıcı logosunun beyaz zemini; açık grafik bloğu üstündeki metin |
| avatar tonları | `--avatar-navy|teal|purple|graphite-from|to` | aynı | Asistan avatarının degradesi (`assistant-avatar.tsx` `TONES`) |
| voice / voice-soft | magenta `oklch(0.56 0.24 345)` / açık pembe zemin | `oklch(0.62 0.23 345)` / koyu magenta zemin | **Yalnızca Ses ekranları** (Ses Stüdyosu ve sonraki ses sayfaları): ses eylem butonu, okunuş vurgusu, panel üst çizgisi, kaydırıcı. Birincil mavinin yerine geçmez; diğer ekranlarda kullanılmaz (TL, SES S2) |

### Tema uyarlamaları (vtron'dan bilinçli sapmalar)

- vtron açık temada `muted-foreground` metinle aynı koyulukta: ikincil metin hiyerarşisi kaybolur →
  gri-lacivert.
- vtron `secondary` lacivert, `accent` beyaz: nötr rozetler okunmaz, üzerine gelme görünmez → nötr ve
  mavi tonlu yüzey.
- vtron `destructive` turuncu: hata uyarıdan ayrılmaz → kırmızı.
- vtron gölgeleri tamamen şeffaf → kart ve açılır katman için yumuşak, mavi tonlu gölge.

### Karşılama sayfası paleti (ADR-090 Ek 4, TL 2026-11-26)

Karşılama sayfası ve portalın panel dışı ekranları (`AuthLayout`); her zaman koyu, token'lar `.landing-theme` altında
(`src/brand-theme.css`), portalın oturum sonrası teması değişmez.

| Rol | Değer | Kullanım |
|---|---|---|
| background | Gece `#061827` (geçiş `#061827 → #05324F → #071828`) | Sayfa ve hero zemini |
| yüzey | `#062634` (ikincil `#0A2E40`) | Kart, çip, düğüm |
| primary | Magenta `#C91268` | Birincil eylem (beyaz yazı) ve marka işaretleri (logo çubuğu, geçiş çizgileri, küre); karşılamadaki Başla lime (lacivert yazı); düz metin ve kart zemininde yok |
| ring | Turkuaz `#08D1D1` | Odak halkası |
| logo | gece laciverti karo, turkuaz kenar, çubuklar lime / turkuaz / magenta | Fabreon işareti (portal, karşılama, Keycloak, e-posta, favicon; ADR-090 Ek 5) |
| iris-1 → iris-2 | `#08D1D1` → `#C91268` | Genel sahne ışıkları; harita turkuaz `#08D1D1` → `#7FE6E6` |
| hero katmanları | tek ton turkuaz `#08D1D1` (açığı `#5EE6E6`) | Levhalar, kenar, parıltı ve etiket noktası; yüzey ortak koyu petrol; kurdeleler turkuaz ailesinde |
| iris | Lime `#C6FF3A` | Küçük işaret (eyebrow noktası, onay, rozet, nabız) ve karşılamadaki Başla dolgusu |
| label | Açık turkuaz `#7FE6E6` | Metin vurgusu: eyebrow yazısı, küçük başlık, mono etiket (`--lp-label`) |
| bölüm tonları | turkuaz · mor · lacivert (yarı yoğunluk) | Bölüm zeminleri sırayla, aralarında kavisli ışık çizgisi |
| cam yüzey | `rgb(6 38 52 / .45)` + `rgb(240 246 255 / .14)` kenar + bulanıklık | Çip, ikincil düğme |

Yazı tipi karşılamada **Inter** (`@fontsource-variable/inter`); başlık 400 ağırlık, sağa doğru beyazdan turkuaza solan
metin. Bölüm bileşenlerinin renkleri de landing CSS dosyalarında (`hero/*.css`, `sections/*.css`; `--lp-ink-1…9`
mürekkep ölçeği, `--lp-node`, `lp-*` sınıfları); TSX'te renk değişmezi yok (S2).

Keycloak giriş, kayıt ve e-postaları (`infra/keycloak/themes/hisar`) karşılamanın paletinde, her zaman koyu (ADR-090
Ek 5): gece laciverti zemin, magenta birincil düğme, turkuaz bağlantı. E-postalar gece laciverti başlık bandı (yeni
logo, satır içi), turkuaz → magenta çizgi, beyaz gövde, magenta bağlantı.

## Tipografi

Font: **Open Sans** (kendi sunucumuzdan, `@fontsource-variable/open-sans`). Mono: **JetBrains Mono**.

| Kullanım | Boyut | Ağırlık |
|---|---|---|
| Landing başlığı | 44–64px | 700 izinli **yalnızca landing hero'da** |
| Sayfa başlığı | 24–28px | 600 |
| Bölüm başlığı | 18px | 600 |
| Kart başlığı | 15–16px | 600 |
| Büyük sayı (özet kart) | 28–32px, tabular | 600 |
| Gövde | 14px / 1.6 | 400 |
| Etiket, yardım | 12–13px | 400–500 |
| Üst etiket (eyebrow) | 11–12px, mono, `uppercase tracking-widest` | 500 |

Tokenler (`index.css @theme`, keyfi `text-[…px]` yok — S1): `text-2xs` 11px (üst etiket, grafik etiketi; DNA alt
sınırı), `text-label` 13px (etiket, yardım, tablo), `text-card-title` 15px (kart başlığı), `text-display` 28px (sayfa
başlığı, büyük sayı), `text-code` 0.9em (satır içi kod, çevresine göre). 12px için `text-xs`. Yeni token
`lib/utils.ts` `cn` font-size grubuna da yazılır (`lib/utils.test.tsx` denetler).

Kural: 800/900 kullanılmaz. Büyük harf yalnızca kısa üst etiketlerde (kod gibi: `KVKK · TÜRKİYE`);
cümle, düğme ve rozet cümle düzeninde. `lang="tr"` kökte olduğu için `İ/ı` doğru dönüşür.

## Boşluk ve ölçü

Taban 4px. Sayfa kenarı 16 / 24 / 32px (mobil / tablet / masaüstü). Kart iç boşluğu 20–24px. Bölüm
arası 32px. Buton/input 36px (mobilde 44px dokunma hedefi). Kenar çubuğu 256px, daraltılmış simge modu.

## Yüzey, kenar, köşe

| Öğe | Değer |
|---|---|
| Kart | `rounded-xl` (1.3rem), `border`, `bg-card`; tıklanabilirse `hover:shadow-md hover:-translate-y-0.5` |
| Kontrol (buton, input) | `rounded-md` |
| Rozet | pill |
| Açılır katman | `shadow-lg` |
| Diyalog yüksekliği | `max-h-(--dialog-max-height)` (90svh; mobilde adres çubuğu payı) |

## Ekran kalıpları

| Kalıp | Nerede | Anatomi |
|---|---|---|
| **Göz atma** | Skill'ler, Katalog, Araçlar › Hazır sistemler | Kartta arama + veriden süzgeç çipleri + sıralama; kart ızgarası, "Daha fazla göster", ayrıntı sağdan çekmecede (`components/shared/browse`). Skill'ler: çip yerine tek satır (arama, kaynak sekmesi, kategori ve tür listesi), bölüm başına bir ızgara; kategori simgesi kutusu (`CategoryIcon`) şablonda tek ton, skill'de grafik paletinden |
| **Görsel kart ızgarası** | Koleksiyonlar, Katalog, MCP marketplace | Üstte üretilmiş görsel (addan, `GeneratedArt`) + durum rozeti + mono kod + başlık; altında 2 sütun ölçü, ilerleme çubuğu |
| **Sade kart ızgarası** | Asistanlar | avatar + ad + kalite ve durum rozeti, iki satır açıklama, bilgi satırı, varsa uyarı satırı |
| **Panel** | Genel bakış | Karşılama satırı, 4 özet kart (sayı + değişim rozeti + küçük trend), ana grafik, hızlı erişim kutuları, servis durumu, son etkinlik |
| **Analitik** | Kullanım | Aktivite ısı haritası (5 ton yeşil-mavi), modele göre yığın sütun, tablo, CSV |
| **Çok adımlı form** | Asistan oluştur/düzenle | Üstte numaralı adımlar (tamam ✓, etkin dolu daire), sağda canlı özet/test |
| **Playground** | Asistan deneme | Üstte asistan çubuğu, solda sohbet, sağda çalışma paneli; ayarlar çekmecede, "Kodu al" |
| **Model kataloğu** | Modeller | kart ızgarası (ad, tür rozeti, gerçek ad mono, tek satır kullanım), ayrıntı sağdan panelde (sınırlar, parametreler, örnek) |

## Kart görseli

Lisanslı illüstrasyon kullanılmaz. Her öğe için **addan türetilen soyut manzara** (`components/shared/
generated-art.tsx`): tema grafik renkleri, deterministik, dekoratif (`aria-hidden`). Üstüne metin
konursa alttan karartma degrade ile okunurluk sağlanır.
Ana listelerin (asistanlar, koleksiyonlar, görevler, Playground) ilk boş hâlinde de aynı manzara `EmptyState`'in üstünde,
yanında tek cümle ve tek eylem; arama sonucu boşken görsel yok.

## Hareket

| Durum | Süre | Eğri |
|---|---|---|
| Hover, renk, gölge | 150ms | ease-out |
| Giriş/çıkış (dropdown, modal) | 180ms | ease-out |
| Gelen adım, onay kartı (belirme + 4px kayma) | 150ms | ease-out |
| Kart yükselme | 200ms | ease-out |
| Landing animasyonu | ≤ 6sn döngü | linear/ease-in-out |

`transition: all` **yasak** — özellik adı yazılır. `prefers-reduced-motion` tüm animasyonu kapatır.
İskelet yükleyicide nabız; spinner yalnızca buton içinde.

## Bileşen alışkanlıkları

**Boş durumlar** üç parçalı: tek cümle açıklama, birincil eylem, isteğe bağlı ikincil bağlantı.
**Formlar** tek sütun; etiket üstte, yardım altta, hata hemen altta. Çok alanlı akış modala konmaz.
**Kod ve anahtarlar** mono, ikincil yüzeyde, kopyala düğmesiyle. **Grafikler** recharts; renkler
yalnızca `--chart-*`, eksenler `muted-foreground`, ızgara `border`. Tek tema dosyası
`lib/charts/chart-theme.ts` (`AXIS_TICK`, `GRID`, `TOOLTIP_STYLE`, `CHART_PALETTE`), ipucu `lib/charts/chart-tooltip.tsx`;
grafik bileşenleri değeri yeniden yazmaz.

## Yapılmayacaklar

- Örnek ekranların birebir kopyası (kalıp alınır, içerik ve görsel bizim)
- Lisanssız stok görsel ve illüstrasyon
- Mor-pembe "AI" degrade arka planlar (vurgu mavi; degrade yalnızca üretilmiş görselde ve hero ışımasında). Ses
  vurgusu (magenta) düz renktir, degrade değildir; yalnızca Ses ekranlarında
- Emoji
- 800/900 font ağırlığı; landing dışında 700
- `transition-all`
- Durum renklerini dekorasyon için kullanmak

## Doğrulama

Her ekran tarayıcıda 1440×900 ve 390×844, açık ve koyu temada, klavye ile denenir; yatay taşma yok.
`frontend/src/architecture.test.ts` bu dosyanın denetlenebilir kurallarını uygular.
