# Portal tasarımı

Portal müşterinin platformu gördüğü tek yüz. LiteLLM admin arayüzü asla müşteriye
açılmaz; portal onun API'sini çağırır ve kendi yüzünü gösterir.

## Yığın

| Katman | Seçim |
|---|---|
| Çatı | React 19 + TypeScript + Vite (shadcn/ui ve Tailwind v4 ile uyum için 18'den yükseltildi) |
| Yönlendirme | TanStack Router |
| Bileşen | shadcn/ui (Tailwind + Radix/Base UI) |
| Sunucu durumu | TanStack Query |
| Tablo | TanStack Table: `@tanstack/react-table` 9 (`useTable` + `rowSortingFeature` + `createSortedRowModel`; v8 `useReactTable` / `useLegacyTable` kullanılmaz). Sıralanan tablo elle `.sort` yazmaz (`sorted-tables` kuralı) |
| Form | react-hook-form + zod (`useForm` + `zodResolver` + `features/<x>/schemas.ts` + `applyServerError`; izlemede `useWatch`). Kapsam dışı (ölçüt: tek alanlı denetim ya da sohbet girişi; doğrulanacak alan kümesi yok): koleksiyon arama paneli, kayıt paneli soru alanı, sohbet giriş kutusu ve onay kartındaki `ActionNote` (DZ5 adım 8) |
| Grafik | Recharts |
| URL durumu | TanStack Router arama parametreleri (`validateSearch` + zod) |
| Bildirim | Sonner |
| Sınıf birleştirme | `cn` yalnızca `"cn"`'den; `"cn"` Vite / tsconfig takma adıyla `src/lib/utils.ts`'e (`createCn`, font-size grubu `index.css` tokenleriyle aynı) çözülür, shadcn bileşenleri dahil (DZ5 adım 0) |
| Yazı tipi | @fontsource (Inter, JetBrains Mono) — kendi sunucumuzdan; Google Fonts'a kullanıcı IP'si gitmez (ADR-005, KVKK) |
| API tipleri | openapi-typescript — portal-api `openapi.json`'dan üretilir, elle yazılmaz (`npm run gen:types`). `--enum-values`: değer kümeleri `<ad>Values` dizisi; form `z.enum(xValues)` |
| Test | Vitest + Testing Library (birim/bileşen), Playwright (uçtan uca, gerçek yığın) |

## Hazır kaynaklar

**Layout kabuğu:** `satnaing/shadcn-admin` (MIT, Vite + TanStack Router).
Kenar çubuğu, başlık, komut paleti, tema anahtarı oradan alınır. Ekranlar kendimiz.

**AI için markdown dokümanları** — `docs/vendor/` altına indir, sürümü sabitle:

| Kaynak | Adres | Kullanım |
|---|---|---|
| shadcn/ui indeksi | `ui.shadcn.com/llms.txt` | Bileşen seçimi |
| shadcn/ui skill | `raw.githubusercontent.com/shadcn-ui/ui/main/skills/shadcn/SKILL.md` | Kurulum ve kullanım |
| assistant-ui | `assistant-ui.com/llms-full.txt` | Sohbet/test paneli bileşenleri |

shadcn/ui'nin `llms-full.txt` dosyası yok; bileşen detayı için
`npx shadcn@latest docs <component>` ile URL alınır.

## Ekranlar

### Panel (yalnızca yönetici; üye Sohbet'e düşer)
Analitiğe boğulmaz; "bugün ne var, nereye gideyim".
- Karşılama ve başlangıç kılavuzu (tamamlanmadıysa).
- **Bugün şeridi:** bugünkü koşu, 7 günlük hata oranı, onayını bekleyen (değişiklik + görev), bugünkü jeton; her kartta son
  7 günün eğilim çizgisi (`Sparkline`, tek renk). Veri mevcut kullanım ve sağlık uçlarından (UTC gün).
- **¾ hızlı erişim:** üretilmiş manzara görselli kutucuklar (koleksiyon kartlarıyla aynı `GeneratedArt`):
  Sohbet, Asistan oluştur, Doküman yükle, Dokümanlarda ara, Analitik, API anahtarı, Araçlar.
- **¼ özet:** bu ay harcama (+ bütçe çubuğu), istek (30 g) ve değişim, memnuniyet, eşik aşan asistan, bekleyen
  değerlendirme adayı, servis durumu; "Analitik'te ayrıntı".
- Altta son etkinlik, kurum ve kısıtlar.

**Sağlık eşikleri** (ürün sabiti, K2; `lib/health-thresholds.ts`; Panel, Analitik, operatör konsolu ve asistan sağlığı aynı
değeri okur):

| Ölçü | Eşik |
|---|---|
| Hata oranı | uyarı > 0,05 · kötü > 0,15 |
| Bulamadım oranı | işaret > 0,4 |
| Memnuniyet | iyi ≥ 0,8 · uyarı ≥ 0,6 |
| Bütçe kullanımı | uyarı > 0,8 |
| Kapasite kullanımı | uyarı ≥ 0,7 · kritik ≥ 0,9 |
| Sesli görüşme gecikmesi (p50) | hedef ≤ 1500 ms |
| En az örnek | 20 çağrı · 10 oy |
| Kontrol maddesi uyumu | hedef 0,9 (metinde `formatPercent(CHECK_TARGET)`) |

### Asistan avatarı (ADR-039)
Asistan formu › Temel: 40 hazır YZ avatarı (ok tuşlarıyla gezilen radyo ızgarası), "Kendi görselini yükle"
(kurallar yazılı; tarayıcı yüklemeden önce denetler, sunucu yeniden kodlar), "Varsayılana dön". Erişilebilir
ad "<ad> (yapay zekâ asistanı)". Asistan ve şablon kartları: ağ deseni (+ avatar); koleksiyon kartı manzarada
kalır. Gömülü pencerenin başlığında da asistanın avatarı.

### Analitik (yeniden tasarım 2026-11-10; tasarım: https://claude.ai/artifact/NcAub4j7Zi7Jf2ciUvEzhY)
**Genelden detaya, üç seviye.** Seviye 1 yalnızca grafik ve kart; her kartın üstünde verinin anlattığı tek kalın cümle
(kurala dayalı, veriden; eşik altında susar — model kullanılmaz). Bir dilime / çubuğa / maddeye tıklayınca seviye 2
(o kesitin grafikleri, yol satırı, kaldırılabilir süzgeç çipleri); satır satır metin (soru, koşu, transkript) yalnızca
seviye 3'te. Ortak bileşenler `features/analytics/components/kit` (ChartCard, InsightCards, KpiTile, RankBars, Donut,
TopicBlocks, DrillHeader). Başlıkta bölüm gezintisi **Genel · Sesli görüşmeler · Koşular**; dönem ve görünüm bölümler arasında
korunur. `/analytics?range=7d|30d|90d|1y&assistant=<slug>`; "Görünüm" seçici: Tüm kurum ya da tek asistan (yerleşikler
dahil). Eski `/assistants/$id/stats` buraya yönlenir.

- **Genel bakış (kurum):**
  - **Bu dönem ne oldu?** en çok üç bulgu: kullanım değişimi (≥ %10) ve en büyük asistan; cevapsızların yoğunlaştığı
    konu (≥ %20) ya da cevapsız oranı (≥ %10); bütçe tahmini ya da hata oranı (≥ %5). Her biri ilgili detaya gider.
  - Göstergeler: **aktif kullanıcı** (benimseme: dönemde kullanan / üye), **kaynaklı cevap oranı**, **olumlu geri
    bildirim**, **bu ayki harcama** (bütçe doluluğu, ay sonu tahmini).
  - **Kullanım nereden geliyor?** kanala göre günlük yığılı alan (portal, API, görev, ses, gömme), asistan yayınları
    kesik çizgiyle işaretli; **Sorular nasıl sonuçlandı?** halka (cevaplandı / kaynak bulunamadı / hata).
  - **Asistanlar** sıralı çubuk (kullanım / kaynaklı cevap / memnuniyet; ortalama altı amber); **Bütçe gidişatı**
    (bu ayın kümülatif harcaması, bugünkü hızla tahmin, bütçe çizgisi).
  - **Ne soruluyor?** konu blokları (soru konuları açıksa; alan soru sayısı, amber: cevapsız oranı yüksek); **Ne
    zaman kullanılıyor?** gün × saat yoğunluğu.
  - Değer paneli ana ekrandan kalktı (TL 2026-11-10: kurumun bir ölçüsüne bağlanmadan anlamsız); Kayıtlar'da tahmini
    rapor olarak duruyor.
- **Asistan görünümü:** aynı iskelet; asistana özel bulgular (cevapsız konu, düşük memnuniyet ve en sık neden, baskın
  hata türü, yavaş yanıt), göstergeler (asistan çağrısı, kaynaklı cevap, memnuniyet, yanıt süresi), kanal ve sonuç,
  kalite (değerlendirme halkası, ölçülen kalite × memnuniyet), konular ve yoğunluk. Metin ağırlıklı paneller (memnuniyet
  nedenleri, eksik bilgi, soru konuları, günlük sağlık, hata ayrıntısı) kapalı "Satır satır ayrıntılar"da.
- **Soru sonucu detayı:** `/analytics/outcome/{answered|not_found|error}?range&assistant` — konu kırılımı (hatada hata
  türleri), zamanla oran (dönemin iki yarısı karşılaştırılır), asistana göre oran; seviye 3: konuların temsilci soruları
  (maskeli, kimin sorduğu yok), Koşular'a ve kaynaksızda koleksiyona bağlantı.
- **Kayıtlar:** `/analytics/records?range&tab` — asistan / anahtar / model kırılımı, kişiler (aylık bütçe), değer
  raporu (tahmini), asistan sağlığı ayrıntısı, CSV; Koşular'a bağlantı.

**Koşular (H10, ADR-050):** `/analytics/runs?range&assistant&channel&outcome` — süzgeçler (asistan, kanal, sonuç:
Cevaplandı / Bulunamadı / Onay bekliyor / Tur sınırı / Boş cevap / Hata) adreste; satır: zaman, asistan, sonuç
rozeti, yeniden deneme ve yedek model işareti, kanal · tur · araç adımı, süre; 50'lik sayfa, "Daha eski koşular".
"Bulunamadı": belge araması kaynak bulamadı; cevap modelindir, içeriği hakkında bir şey söylemez (AHD).
`/analytics/runs/$runId` (KAY): başlıkta asistan, zaman, kanal, **koşuyu başlatan** (e-posta; portal, önizleme, değerlendirme
ve görevde, üye çıkarıldıysa "Kişi bilgisi yok"; API, gömülü pencere ve sesli görüşmede satır yok) ve sonuç; özet sayılar
(sorun, üretilen dosya dahil); **Ne yaptı** adım satırları ve "Hepsi / Araçlar / Sorunlar" süzgeci: model turu, araç adımı
(skill, kodun dili, alt görevin iç adımları), üretilen dosyanın sayısı, türü ve boyutu, yazma onayının kararı ve onaylayan, araç
sınırına takılan çağrı, yeniden istendi, yedek modele geçildi, arama ön kontrolü (`route`: "Kaynak koruması ön kontrolü" ya da
"Arama ön kontrolü"; "doküman gerekli" / "doküman gerekmez" / "karar verilemedi, arandı"; ilki yalnız AHD öncesi koşularda).
İç adımı sorunlu satır da "Sorunlar"da görünür; kullanıcının vazgeçtiği işlem sorun sayılmaz ve
tek satırdır: karar satırı aracı ve kararı vereni yazar, aynı aracın adımı ayrıca yazılmaz (kararı çizelgede olmayan ret kendi
satırında kalır). Çok uzun koşuda düşen adım sayısı
altta yazar. Kişi adları `analytics.view` izniyle görünür (izin adı bunu söyler). Olay türü listesi kesin karşılıklı: yeni tür
derleme hatası verir, başka türün etiketine düşmez. Soru ve cevap hiçbir durumda yok.
**İçerik (KAY Aşama 2):** `analytics.run_detail.view` izni olan için, kurum kaydı açtıysa satırda ne yaptığı (komut, aranan
metin, alt görevin işi, bağlı sisteme giden alanlar, üretilen dosyanın adı), tıklayınca "Sonuç" ya da "Bulunanlar"; web
aramasında yalnız kayıt sayısı. Adımla çağrı kimliğinden eşleşir; vazgeçilen işlemin içeriği karar satırındadır. Metin maskeli
gelir ve düz metin çizilir; kısaltılan "…" ile biter, kısaltılamayan "kısaltılamadı" yazar. İçerik yoksa adımlar yine görünür,
alt yazı nedenini söyler (kayıt kapalı: Ayarlar'a yönlendirir; kayıt yazılamadı; saklama süresi doldu;
bu kanalda kayıt tutulmaz; kayıt yazılıyor; gösterilecek ayrıntı yok). Yazılan kayıt yoklanmaz, sayfa yeniden açılınca
görünür. Toplam sınıra sığmayan metin için altta "bazı adımların ayrıntısı yazılmadı" yazar (düşen adım cümlesinden ayrı).
Asistanda olmayan bir araç çağrıldıysa satır "Tanımsız araç" der; modelin yazdığı ad kayda girmez. İzin yoksa istek atılmaz.
Her istek denetim kaydına yazıldığı için bir açılış bir istektir: odaklanınca, yeniden bağlanınca ya da hatadan sonra
kendiliğinden yinelenmez; "Tekrar dene" elle.
**Adım satırı ortaktır** (`components/shared/step-rows`; sohbet de kullanır): bütün metin düz metin, görünmeyen ve yazı yönünü
değiştiren karakter `[U+202E]` gibi işaretle görünür (`lib/visible-text`).

### Landing (1.10.9; iş planıyla yenilendi 2026-10-20; yeni tasarım 2026-11-10, ADR-090)
`/welcome` (oturumsuz; oturumu olan panele yönlenir). İçerik "Hisar – Ürün Manifestosu ve İş Planı"
(Ekim 2026) sunumundan; iç konular (gölge kâr-zarar, kapılar, riskler, şirketleşme, gelir payı oranı) sayfada yok.
Kendi üst çubuğu (Hisar + Bulutpark logosu; Platform, Servisler, Model Hub, Agent'lar, Çözümler, Güvenlik, SSS çapaları; dil;
Oturum aç; Başla) ve alt bilgisi (Powered by Bulutpark).

- **Tema (ADR-090 Ek 4, TL 2026-11-26; KT):** sayfanın tamamı koyu — gece laciverti `#061827` zemin, buz `#F0F6FF` yazı,
  magenta `#C91268` birincil eylem (karşılamadaki Başla lime, lacivert yazı), lime `#C6FF3A` küçük işaret ve Başla dolgusu (metin vurgusu `--lp-label`), turkuaz `#08D1D1` → magenta sahne; logo yeni
  renklerde (ADR-090 Ek 5: gece laciverti karo, çubuklar lime / turkuaz / magenta); Inter; tema düğmesi yok (değerler design-dna › Karşılama sayfası paleti). Hareket Motion ile, yalnızca bu
  sayfada; sürekli döngüler CSS.
- **Hero:** "Silikondan / otonom agent'a, / Türkiye'de." (vaat: silikondan otonom agent'a, Türkiye odaklı), alt metin,
  **Başla** (lime düğme, lacivert yazı; kayıt sayfasına) ve **Platformu keşfet** (#platform), "Tek platform, tek API, tek fatura" altında servis çipleri (Model Hub,
  Inference API, RAGaaS, Agent Harness, Otonom görevler, Sesli agent). Sağda **katmanlı levha yığını** (CSS 3B; 2026-10-20
  "levha yığını kullanılmadı" kararının yerine TL 2026-11-10), alttan üste ve her levhada kendi animasyonu; KG'den
  beri levhalar tek ton turkuaz (renk kenarda, parıltıda ve öğelerde, yüzey ortak koyu petrol, sahne parlaklığı kısık;
  renk cümbüşü yalnızca güvenlik küresinde):
  - **Silikon · GPU:** ortada işlemci yongası (çekirdekleri yanıp söner), dört yana devre izlerinde akan sinyal;
  - **Model Hub:** 3×3 model kutusu, sırayla parlayarak hizmete girer;
  - **Kurum bilgisi · RAG:** akan bilgi dalgaları ve parlayan düğümler;
  - **Agent'lar · ses:** robot agent ordusu (anten, vizör gözler; çalışanların gözü yanıp söner), ortada dışa yayılan ses
    halkası ve halka dizili ses çubukları.

  Etiketler levhanın sağ köşesine hizalı, turkuaz noktalı, levhayla birlikte salınır (mobilde gizli). Yığının
  altında levhalarla aynı eğimde yatan **net nokta Türkiye haritası** (batıdan doğuya turkuaz → açık turkuaz; altı büyük şehirde
  halka); harita ile yığın arasında ışık çizgisi yok (KT). Zeminde kavisli ışık kurdeleleri (turkuaz ailesinde). Giriş akışı bir kez (başlık satırları maskeden sırayla, metin, düğmeler, çipler; harita belirerek);
  sürekli döngüler CSS. Azaltılmış harekette akış ve döngüler durur, sahne durağan; anlamı
  figure'ün açıklaması taşır. Kart yok; dış görsel / video yok. Hero altında sektör satırı ("Kurumlar için, sektöre
  hazır").
- **Güvenlik bandı** başlığı yalnızca "Güvenlik ve KVKK" (TL, 2026-10-20: slogan cümlesi kaldırıldı).
- **Marka (TL 2026-11-12):** kamuya açık ad **Fabreon**; işaret "Katman-F" (gece laciverti, turkuaz kenarlı karoda soldan hizalı, kısalan üç çubuk; üstten alta lime, turkuaz, magenta; ADR-090 Ek 5), yazı Inter 600. Karşılama sayfası, portal ve operatör konsolu (kenar çubuğu, sekme başlığı
  "… · Fabreon", favicon, görünen metinler) ve Keycloak ekranları; teknik adlar (API başlıkları, kod, realm kimliği)
  Hisar kalır (ADR-090 ek 3). **Kurum logosu (IKK):** portalda kurumun logosu varsa menünün üstünde logo ve kurum adı,
  altında küçük "Fabreon"; yoksa (ve sohbet izni olmayan rolde) işaret, "Fabreon" ve altında kurum adı. Operatör
  konsolu değişmez.
- **Alt bölümler (sections/, Motion):** kart dizisi yok, her bölümün kendi görseli. Bölümler sırayla üç zemin tonu alır
  (turkuaz · mor · lacivert; `sections/tones.css`), her geçişte üst kenarda kavisli ışık çizgisi yeni bölüme geçildiğini
  gösterir (KT).
  - **Vizyon:** kaydırdıkça kelime kelime aydınlanan cümle; ışık hattında üç söz.
  - **Platform:** "Parça değil, AI Native Bulut platform"; solda kopuk süzülen parçalar (piyasa), sağda iris kenarlı
    Fabreon bloğu (dört değer).
  - **Servisler:** bento; yayındaki altı servisin her birinde canlı mini görsel (Model Hub LLM · STT · TTS, akan API
    cevabı, kaynak işaretli RAG, agent grafiği, ses dalgası; çerçeve katmanı: servisleri saran turkuaz çerçeve, kenarda dolaşan ışık ve kenara oturan yetenek rozetleri, ≥1024 px görsel solda metin sağda); yol haritası kayan şeritte ("Yakında").
  - **Model Hub:** kullanım şekilleri (paylaşımlı, ayrılmış — yakında, kurum içi — talep üzerine), frontier notu;
    altı katmanın animasyonlu yığını (silikon → agent'lar; levhalar sırayla iner, ışık alttan tarar, Model Hub parlak).
  - **Agent'lar:** tetikleyiciler → guardrail halkalı agent → onay kapısı → altı araç akış şeması (≥1280 px; altında
    dikey akış), Agent Studio şeridi, koşu izi ve kademe kartları, dört şablon.
    İş planına ait kaldıraç adımları sayfada yok (TL 2026-11-12).
  - **Araç kataloğu** karşılıklı kayan şeritlerde (kademe başına), fiyat notu altta → **kod örneği** (penceresi ve
    akan, kaynak numaralı cevap balonu; yerelde de üretim adresi) → **marketplace** sektör kartları ("Yakında"; sektör
    başına ayrı kart — ikon, sektör adı, çözüm başlığı; tek turkuaz ton, sektörü ikon taşır (ADR-090 Ek 5); masaüstü 3×2, tablet 2, telefon 1 sütun) →
    **güvenlik** yörüngesi ("Veriniz binadan çıkmaz."; ortada kalp gibi atan küre, kesik çizgili tam çember
    yörüngede altıgen köşelerinde altı ikonlu madde, başlık sol üstte; yarıçap 1280–1439 px 300, ≥1440 px 360; ikonlarda
    lime ayrıntı (ADR-090 Ek 5); 1280 px altında başlık ve küre üstte, maddeler iki — telefonda tek — sütun liste; azaltılmış harekette durur) →
    **SSS** → **son çağrı**.
- **Yol haritası rozeti:** henüz olmayan yapı taşı, model, şablon ve paket **"Yakında"** (mavi pill, kart kesik
  kenarlı); kurum içi işletim **"Talep üzerine"**. Bayrak `content.ts`'te (`soon`, `onRequest`); servis çıkınca
  yalnızca bayrak kalkar.

### Kayıt ve başvuru (ADR-014)

Oturumu olmayan ziyaretçi önce **karşılama sayfasına** (`/welcome`) gelir: Hisar'ın ne
olduğu, üç adımda nasıl başlanacağı (hesap aç → kurum başvurusu, elle onay → anahtar/doküman/
asistan) ve iki düğme: **Hesap oluştur** (doğrudan Keycloak kayıt formu, `/auth/register`) ve
**Giriş yap** (`/auth/login`). Korumalı bir sayfadan gelindiyse yol `?next=` ile taşınır; yalnızca
uygulama içi yol kabul edilir (`safeNext`). Oturumu olan karşılamada kalmaz, panele gider.

Giriş ve kayıt formları Keycloak sayfalarında (portal parola formu göstermez).

Görünüm (ADR-090 Ek 5): panel dışı ekranlar (`AuthLayout`: oturum aç, operatör girişi, başvuru / bekleme / ret) her
zaman koyu, karşılamanın tokenlarıyla (`src/brand-theme.css`, `.dark.landing-theme`); cam başlık bandı (işaret, dil
seçici; tema düğmesi yok), zeminde karşılamanın ışıkları ve alt kenarda tek kavisli turkuaz → magenta çizgi
(`app/auth-layout.css`). Oturum aç ve operatör girişi içeriği cam kartta (`AuthCard`); başvuru ekranları kendi
kartlarını taşır.
Girişten sonra portal `/auth/me` cevabına göre yönlendirir:

| Durum | Ekran |
|---|---|
| E-posta doğrulanmamış | "E-postanı doğrula" + yeniden gönder bağlantısı (Keycloak) |
| Kiracı yok, başvuru yok | **Başvuru formu:** kurum adı, kısa ad (canlı biçim kontrolü), bir cümle "ne olacak" açıklaması |
| `pending_approval` | **Bekleme ekranı:** "Başvurun inceleniyor, onaylanınca e-posta alacaksın"; tahmini süre; çıkış |
| `rejected` | Nazik ret + iletişim bağlantısı |
| Kiracı `active` | Portal; kurulum bitmemişse (`setup_state: pending`) **kurumun ilk kurulumu** (`/setup`) |
| Kiracı `suspended` | "Kurum hesabı askıda" + destek bağlantısı |
| Başvuru onaylandı, oturum eski | "Başvurun onaylandı" → kendiliğinden yeniden giriş (Keycloak oturumu açık, parola sorulmaz) |

Karar `features/auth/entry.ts` içinde saf fonksiyondur (testli). Bekleme ekranı
durumu 30 sn'de bir yoklar; onay gelince ekran kendiliğinden değişir. Keycloak
sayfaları portalda seçili dille açılır (`ui_locales`, varsayılan Türkçe; ADR-023).

### Kurumun ilk kurulumu (IKK)
Yeni kurumda portal `/setup` ekranında açılır; kurulum bitene kadar başka sayfaya geçilmez, çıkış yalnız "Çıkış yap".
Kilit yalnız ekran akışıdır, yetki sınırı değildir: uçların hepsi kendi iznini ister. Kurum bilgisi okunamazsa ya da
yarım saniyede gelmezse portal açılır; geç gelen `pending` kabuğu kurulum ekranına döndürür.

- **Kim doldurur:** `studio.assistants.manage`, `platform.settings.manage`, `knowledge.collections.manage` ve bugünkü
  talimatı okumak için `conversations.chat.use` izinleri olan kişi. Ötekiler "Kurulum tamamlanmadı" ekranını görür;
  yönetici bitirince Sohbet kendiliğinden açılır.
- **Akış:** açılış (geçilebilir) → Kimlik (ad ve kimlik, zorunlu) → Üslup → Görünüm (simge, kurum logosu) → Belgeler →
  son bakış → kapanış → Sohbet. Üslup, görünüm ve belgeler "Şimdilik geç" ile geçilir. Hareketi azalt açıksa küre ve
  geçişler durur, açılış ve kapanış kısalır.
- **Kaydedilen metin ekranda görünendir:** talimat = kimlik kutusu + üslup kutusu. Üslupta önceden seçili seçenek yok;
  kutu kurumun bugünkü talimatıyla açılır, adım geçilirse o metin değişmez. Öneri cümleleri arayüz dilinden bağımsız
  Türkçedir.
- **Belgeler** "Kurum belgeleri" koleksiyonuna yüklenir ve genel sohbete bağlanır; ekran, bütün çalışanların bu
  belgelerden cevap alacağını dosya seçilmeden söyler. Var olan koleksiyon ancak genel sohbete bağlı, dış API'ye kapalı,
  bütün gruplara açık, arşivde olmayan ve başka asistana bağlı olmayan "Kurum belgeleri" ise kullanılır; değilse yenisi
  açılır ("Kurum belgeleri 2").
- **Yarıda kalırsa:** logo ve belgeler seçilince yüklenmiştir; yazılanlar aynı sekmede durur (dosya adı ve içeriği
  tutulmaz). İki yönetici birden doldurursa ilk bitiren geçerlidir, ikinciye söylenir ve portal açılır.
- **Var olan kurum** kilitlenmez. Talimatı hiç yazılmamışsa (`reminder`) ve genel asistan açıksa, kurulumu yapabilen
  kişi Panel'in en üstünde hatırlatma görür; "Sonra" o sekmede gizler, "Kurulumu aç" aynı akışı açar.

Kod: `frontend/src/routes/setup.tsx`, `routes/-setup/`; küre `components/shared/brand-orb`.

### Başlarken kartı
Kurulumdan ayrı, üç adım; atlanabilir ama tamamlama oranı takip edilir:

1. **İlk anahtarını oluştur** → anahtar modalda bir kez gösterilir
2. **İlk koleksiyonunu aç ve doküman yükle** → işleme durumu canlı
3. **Bir asistan seç** → katalogdan, koleksiyona bağlanır, test sohbeti açılır

Üçüncü adım bitince müşteri çalışan bir şey görmüş olur. Kartın amacı bu.

İlerleme ayrı saklanmaz, veriden türetilir: anahtar var mı, koleksiyon var mı,
asistan var mı. 1.2'de 1. adım çalışır; 2. ve 3. adım arka uçları (1.3, 1.6)
gelene kadar görünür ama devre dışıdır.

Uygulama (1.2): Genel bakışın üstünde "Başlarken" kartı, yalnızca owner/admin görür.
Adımlar `features/onboarding/steps.ts` saf fonksiyonundan; 1. adım
`/api-keys?olustur=true` ile oluşturma diyaloğunu açar. "Kılavuzu gizle" tarayıcıya
özgü bir kolaylıktır (localStorage, kiracı başına), ilerleme değildir.

### API anahtarları
Tablo: ad, maskeli anahtar, bütçe, harcama, son kullanım, durum.
(1.2'de son kullanım yok, bütçe toplamdır — bkz. docs/09 › Açık arayüz maddeleri.)
Oluştur → modal (ad, aylık bütçe, hız limiti) → anahtar **bir kez** gösterilir,
kopyala butonu, "bir daha gösterilmeyecek" uyarısı.

Altında başlangıç kılavuzu (API kullanımının tek başlangıç noktası, AKB): `base_url`, "Her anahtar tüm hizmetlerde
çalışır; hizmet başına ayrı anahtar gerekmez." ve "Nereden başlamalı?" altında yönlendirmeler; her biri yalnızca
hedefini görebilene: Modeller (`platform.catalog.view`), Asistanlar (`studio.assistants.view`; asistan › Dene ve yayınla
› API ile kullan, yerleşik doküman asistanının model adı `assistant:document-assistant`), Koleksiyonlar
(`knowledge.collections.manage`, koleksiyonun API sekmesinin koşulu). Hiç izin yoksa bölüm görünmez.
Anahtar bir kez gösterilirken altında tek satır: "Bu anahtar tüm hizmetlerde çalışır. Nereden başlayacağın bu sayfadaki
Başlangıç kılavuzunda." (bağlantı, seçim ve örnek yok; AKB). Anahtar gösterilirken Esc ve dışarı tıklama pencereyi
kapatmaz; "Kopyaladım, kapat" kapatır.

### Modeller (MH)
Entegrasyon menüsünde, API anahtarlarının önünde; izin `platform.catalog.view` (sahip, yönetici, üye). Kurumda açık her
model için bir kart: sohbet, vektör gömme, ses tanıma, seslendirme (yerel katalogda ses kartları yok). Asistan ve bilgi
tabanı model değildir, API'leri kendi sayfasında (asistan › Dene ve yayınla › API ile kullan; koleksiyon › API sekmesi;
AKB). Kartta başlık, tür rozeti, sunucudan gelen gerçek ad (mono; rol adı görünmez), tek satır kullanım ve özellik
çipleri (sohbette "Bağlam: … token", gömmede vektör boyu). Üstte `base_url`.

Karta tıklanınca ayrıntı sağdan panelde açılır, adres `?model=<hizmet>` (paylaşılabilir; geçersiz değer, eski
`assistant` / `knowledge` dahil, düşer; panel kapanınca parametre kalkar). Panel sırası: başlık ve rozet, gerçek ad
(kopyala), ne işe yarar, Sınırlar, Parametreler, Örnek (curl · Python · TypeScript; sohbet, gömme, ses tanıma ve
seslendirmede "Gelişmiş parametrelerle"), anahtar notu (`FABREON_API_KEY`; anahtarları görebilene API anahtarları
bağlantısı).
- Sınırlar kurumun kısıtlarından: sohbette "Girdi" (kurumun istek başına girdisi ile model bağlamından küçük olanı) ve
  "Çıktı"; model kullanan her kartta kurum geneli hız sınırı (dakikada istek, dakikada token) ve "kurumun bütün
  anahtarları birlikte" notu; ses kartlarında dosya boyutu / metin uzunluğu. Vektör gömme panelinde "Sıralama" başlığı
  altında "Arama sonuçları şu modelle sıralanır: <ad>" (sıralama rolü açıksa; K1); gömme açıklaması koleksiyonları
  yönetene koleksiyon › API sekmesini gösterir.
- Parametreler: sohbette modelin şemasından ad, açıklama, aralık ve önerilen değer; seste yalnızca ad ve açıklama.
- Örnekler tek kaynaktan (`lib/api-examples`), hizmet kataloğu `lib/models/services.ts`.
- Dört durum: model listeleri ve kurum ayarları birlikte beklenir (iskelet); biri hata verirse hata + "Tekrar dene"
  (üçünü de yeniden ister); model yoksa "Kurumunda açık model yok; operatör açınca burada görünür."

### Koleksiyonlar
Kart görünümü: ad, doküman sayısı, toplam boyut, erişim grupları, son güncelleme.

Detay: doküman tablosu (ad, tip, sayfa, durum, tarih), sürükle-bırak yükleme,
durum rozeti (`pending` → `processing` → `ready` | `failed`).
Başarısız dokümanda hata sebebi görünür olmalı — "işlenemedi" yetmez.

Erişim grupları buradan yönetilir. Boş liste = kiracıdaki herkes.

**Kademeler ve silme (YT3).** Koleksiyon formunda dört grup seçici: **Kullananlar** (soru sorar, asistanlarda
kullanır; dokümanları görmez; boş = herkes) · **Görenler** (doküman listesi ve içeriği) · **Düzenleyenler** (yükler,
Silinenler'e taşır, arşivler) · **Silebilenler** (arşivdekini kalıcı siler; "seyrek ver"). Her seçicide "alt grupları da
kapsar" notu; erişim ve API ayarını yalnızca koleksiyon yöneticisi (`knowledge.collections.manage`) değiştirir,
diğerine salt okunur. Düğmeler ve sekmeler kişinin kademesinden (`access`), rol adına bakılmaz: Dokümanlar ve
**Silinenler** sekmeleri görür ve üstüne; Silinenler'de silinme tarihi, kalan gün, **Geri al** (düzenler) ve **Hemen
sil** (yalnızca `knowledge.collections.delete`; KVKK notuyla onay). Doküman silme "Silinenler'e taşı" (geri alınır).
**Arşivle** (düzenler): onay penceresi etkileri listeler (bağlı asistanlar, doküman ve Silinenler sayısı; işlenen
doküman varken düğme kapalı); arşivdeki koleksiyonda uyarı satırı, **Arşivden çıkar** ve kalıcı silme
(`knowledge.collections.delete` ya da siler kademesi): koleksiyonun adını yazarak onay (`type-to-confirm`); kurumda
dört göz açıkken kademeyle silme "onaya gönderildi" der. Listede arşivdekiler gizli, kutuyla görünür.

Uygulama (1.3): `/collections` kart ızgarası, `/collections/$id` detay. Yükleme
sürükle-bırak + dosya seç, birden çok dosya **sırayla** (ilerleme çubuğu; desteklenmeyen tür
istemcide reddedilir, sunucu yine denetler). İşlenen doküman varken liste 2 sn'de bir yenilenir;
`pending` iken sıradaki yer, `failed` iken Türkçe sebep (`lib/errors.ts`, doküman hata kodları).
Dar ekranda tablo yerine kart listesi. Onboarding 2. adımı: hazır dokümanı olan koleksiyon.

### Katalog
Ortak göz atma düzeni (`components/shared/browse`, aşağıda **Göz atma**), SGT: yalnızca vitrindeki şablonlar (`listed:
false` olan yerleşik şablon ızgarada görünmez ama silinmez: ondan kurulmuş asistan, görev önerisi, sohbet örnek
soruları ve `?template=` derin bağlantısı çalışır; "Şablonda vN var" uyarısı çıkmaz, SOS), ad sırasıyla. Resimsiz
kart: kategori simgesi, ad, kategori, **Önizleme** / **Doğrulanmış** ve operatör şablonunda **Yeni** rozeti, üç satır
açıklama, en çok 4 yetenek çipi ("+N"), altta hazırlık ipucu ("Önerilen bağlantı: Jira" / "Bağlantı gerekmez"). Son
hücre kesik kenarlı **Yakında** kartı (tek şablonun yanında iki sütun; yöneticiye "Sıfırdan asistan oluştur"). Arama
ve kategori çipleri yalnızca 6'dan çok şablonda; azken araç çubuğu yok. Karta tıklayınca sağdan panel: tam açıklama,
**Nasıl çalışır** (şablonun `how_it_works` satırları; isteğe bağlı adım ayrı tonlu), **Hangi verilerle çalışır**
(belge türleri + `data_note`), yetenekler ve araçlar, bütün örnek sorular, değerlendirme, yöneticiye **Kurumunda
hazırlık**; eylemler altta sabit, doğrulanmamış şablonda "Önizleme" notu. X, Esc ve dışına tıklama kapatır; odak
panelde kalır, kapanınca karta döner. Operatör konsolu önizlemesi aynı ayrıntıyı eylemsiz gösterir.

**Göz atma (genişleyebilir düzen):** üstte arama (Türkçe harf ve aksan duyarsız, `lib/text-search`), veriden üretilen
süzgeç çipleri (sayılarıyla; yeni kategori ya da tür gelince kod değişmez), sıralama; kart ızgarası (3 / 2 / 1 sütun),
24'erli "Daha fazla göster", boş sonuçta "Süzgeci temizle"; ayrıntı sağdan çekmecede. Skill'ler, Katalog ve Araçlar › Hazır
sistemler bunu kullanır; yeni içerik türleri de buna taşınır. Skill'ler yalnız ızgarayı alır (bölüm başına bir kez); araç
çubuğu sayfanın kendi satırıdır.

"Bu şablonla başla" → çatallama modalı:
1. Asistana ad ver
2. Bağlanacak koleksiyonları seç (çoklu)
3. Oluştur

Üç tıkta çalışan asistan. Prompt düzenleme opsiyonel, varsayılan gizli.

Katalogda yerleşik şablonlar ve operatörün kuruma yayımladıkları (SK) aynı kartla; operatör şablonu ilk 14 gün
**Yeni** rozetli. Vitrindeki şablonun yeni sürümü yayımlanınca (gizli şablonda uyarı yok, SOS) Asistanlar listesinde
"Şablonda vN var" rozeti, asistan sayfasında şerit (yalnızca owner/admin): **Farkı gör** → sürüm farkı görünümü
(talimat satır farkı, araçlar, ayarlar) → **Taslağa uygula** (kaydedilmemiş değişiklik varken kapalı; uygulanınca form
yeni taslakla yenilenir) ya da **Şimdilik değil** (o sürüm için kapanır, daha yenisinde yeniden çıkar).

### Operatör konsolu › Kokpit (ADR-087)
`ops.<alan adı>/ops/overview`, operatörün girişi (katalog editörü şablonlara). Yukarıdan aşağı: **seni bekleyenler**
(kurum başvurusu, MCP onayı, SSO onayı; ilgili listeye bağlantı), **son 30 gün** (etkin kurum, token, kurumun ödediği
harcama, hata oranı, eşik aşan asistan → Asistan sağlığı), **kurumlar** (durum, kullanıcı, son etkinlik, token,
aylık bütçe çubuğu, sorunlu asistan rozeti; kurum kokpitine), **canlı kapasite** (`GET /ops/capacity`, 10 sn: kapıda
çalışan / sınır, sırada bekleyen kırmızı) ve **hızlı bağlantılar** (Araçlar). Kenar çubuğu gruplu: Genel (Kokpit),
Onaylar (sayılı), Kurumlar, İzleme, Katalog. Yalnızca sayılar, müşteri içeriği yok (ADR-029).

**Kurum kokpiti** (`/ops/tenants/<kurum>?tab=overview|health|settings|billing`): sekmeler Özet (sayılar, kullanım trendi, modeller, kurumun canlı kapasitesi) · Sağlık · Ayarlar · Faturalama (etkin ya da askıdaki kurumda); açık sekme adreste. Eski Türkçe değerler (`?tab=ozet` …) bir kez varsayılan sekmeye düşer (DZ5, TL 2026-11-22; geçiş kodu yok).

**Kurum ayarları (kısıtlar):** en üstte Kapasite kartı (eşzamanlı asistan, sırada bekleme, kurum ve görev dakikada
token / istek, açık sandbox, aynı anda çalışan kod ve kod sırasında bekleme), sonra grup kartları; ad, anahtar,
ipucu ve grupta arama, "yalnızca kuruma özel" süzgeci. Her satırda
ipucu (limits.toml satır yorumu, `hint`), bu kurumun ve önerilen değer, "Kuruma özel" rozeti, "Önerilene dön".

### Operatör konsolu › Modeller (ADR-026 eki)
`ops.<alan adı>/ops/models`, salt okunur (durum `infra/models.toml`'da değişir): model adı ve kullanım (müşteriye açık /
iç), durum rozeti (Etkin / Beklemede / Emekli), tür, takma adlar, GPU payı, bağlam, emeklilik (tarih ve yerine geçen
ad); dar ekranda kart. Rol adı (`strong`, `medium` …) bu tabloda ve portalda görünmez, her yerde modelin adı görünür
(MAY); asistan içeride rolü saklar. Model listesi yüklenirken ad boş kalır, rol kurumda yoksa "Kullanılamayan model".
Üstte **Koruma modeli** kartı (KS, `/ops/guard/model`; katalogdan ayrı yüklenir, kendi dört durumu): sağlık rozeti
(Sağlıklı / Sağlıksız / Kapalı), servis ya da model sağlıksızsa Koruma sayfasıyla ortak uyarı şeridi, model seçimi
(kayıtlı ve açık sohbet modelleri + "Kapalı — yalnızca kural katmanı"), son değişiklik (zaman ve operatör) ve Kaydet;
`guard_model_not_available` seçim alanına yazılır. Değişiklik 30 sn içinde bütün kurumlarda geçerli.

### Operatör konsolu › Şablonlar (SK, ADR-080)
`ops.<alan adı>/ops/templates`; `platform-operator` ve `catalog-editor` (katalog editörü menüde yalnızca bunu
görür, konsol girişi onu buraya yönlendirir). Liste: konsol şablonları önce (durum Taslak / Yayında / Geri çekildi,
son sürüm, hedef, kullanan kurum ve asistan sayısı — yalnızca sayı), yerleşikler salt okunur; mobilde kart. **Yeni
şablon**: YAML dosyası yükle / yapıştır (kurumun "Şablon olarak dışa aktar" dosyası olduğu gibi) ya da form. Ayrıntı:
taslak (Form: ad, açıklama, kategori, örnek sorular, talimat; model, araç, skill YAML sekmesinden), kurumun göreceği
kart önizlemesi (portal kataloğunun bileşeni), **Yayımla** (yeni sürüm; hedef bütün kurumlar ya da kısa adla seçili
kurumlar), **Hedefi değiştir**, **Geri çek** (gerekçeyle), geçmiş (kim, ne zaman, sürüm, hedef). Kural hatasında
iletiye neden eklenir ("Neden: Bilinmeyen araç: rm").

### Asistanlar
Sihirbazın ve skill düzenleyicinin sınırları (talimat, araç, skill, bağlı sistem, alt asistan, skill gövdesi ve ek
dosya) kurumdan: `useTenantLimits()` (`/tenants/me` limits; yüklenene kadar `lib/tenant-limits/defaults.ts`), şema
fabrikası `wizardSchemaFor(limits)` / `skillSchemaFor(limits)`. Ad 80, açıklama 500, koleksiyon 20 ürün sabiti.
Liste ekranı; başlıkta (owner/admin) **Asistan ayarları** bağlantısı → Ayarlar › Asistanlar (MA): kurumdaki bütün
asistanlar için geçerli Kurum talimatı, Yayın kuralları (dört göz dahil) ve Genel asistan kartları. Eski adres
`?tab=settings` oraya yönlenir.

Liste (SAS, sade kart): avatar, ad, kalite rozeti (**doğrulanmış şablon** / **özel asistan**) ve tek durum rozeti
(Arşivde / Yayınlanmadı / vN · değişiklik var / vN), iki satır açıklama, bilgi satırı (şablon, model, koleksiyon
sayısı, grup kısıtı: kilitli "<gruplar> grubuna açık"), varsa uyarı satırı (uyarı sayısı, şablonda yeni sürüm);
altta İstatistik (yönetici) ya da güncellenme tarihi. Sesli asistanda ses işareti. Liste yalnızca
tanımını görebildiği (görür ve üstü) asistanları gösterir; yalnızca kullanabildiği asistan sayısı notla ("Sohbet
ekranından kullanırsın"). Yalnızca kullanan asistan ayrıntısına girerse doğrudan sohbete yönlenir (YT3 K7).
**Erişim paneli** (YT3; asistan başlığında "Erişim", yalnızca `studio.assistants.manage`): dört grup seçici —
**Kullananlar** (sohbet, sesli görüşme, görev; ayarları görmez; boş = herkes) · **Görenler** (talimat, ayarlar,
sürümler salt okunur) · **Düzenleyenler** (taslak, deneme, yayın, arşiv) · **Silebilenler** (arşivdekini kalıcı siler);
yayın beklemeden geçerli, "alt grupları da kapsar" notu. Sihirbazdaki serbest metin "Kimler kullanabilir" alanı
kalktı: erişim oluşturduktan sonra bu panelden. Düğmeler kademeden: düzenleme ve arşiv düzenler; **Yayınla**, teste
yayınla, üretime al, Sürümler sekmesi ve "Bu sürüme dön" düzenler ya da `studio.assistants.publish` (K8); görür
yalnızca son adımda dener ve okur. Bağımlılık şeridi görür ve üstüne; asistandan dar gruba açık bağlantı ya da ses
için uyarı (engel değil, grup adı yazmaz).

**Yeni asistan** (`/assistants/new`, SGT): **tek başlangıç ekranı** — üstte "Sıfırdan başla" kartı (`?from=blank`),
altında katalogla aynı hazır asistan ızgarası (aşağıda **Katalog**); karta tıklayınca aynı sağ panel, panelde tek eylem
"Bu şablonla devam et" (`?template=<slug>`, sihirbaz şablonla açılır; derin bağlantı gizli şablonda da çalışır). Eski
`?from=template` bağlantısı bu ekrana düşer. Sihirbazın ilk adımında başlangıç özeti ("<ad> şablonu" / "Sıfırdan") ve
"Değiştir" (başlangıç ekranına döner).
**Katalog** (`/assistants/catalog`) aynı şablon tarayıcısını kullanır; panelde "Bu şablonla başla" (ad + koleksiyonla
hızlı oluştur) ve "Adım adım özelleştir" (sihirbaz şablonla açılır); üye yalnızca inceler ("Asistanı kurum yöneticisi
oluşturur."). **Hazırlık:** ikisi de panelde şablonun
ihtiyaçlarını gösterir: belge türleri, önerilen bağlantılar (şablonun skill'leri × MCP kartının `skills`'i; aynı işi gören
kartlardan biri yeter; bağlı değilse "Bağla", onay bekliyorsa durumu), internet erişimi listesi (tarayıcı açıksa) ve kod
çalıştırma ("Kurumunda hazırlık", yöneticiye). "Bu şablonla başla"da bağlı bağlantılar "Asistana ekle" ile seçilir (varsayılan hepsi; onaylı yazma aracı varsa yazma
açık, her yazma yine onay ister). Şablondan kurulup yayınlanmamış asistanın sayfasında "Hazırlık" şeridi kalan işleri
gösterir.

Düzenleme ekranı — **form, akış tasarımcısı değil** (ADR-006):

| Alan | Kontrol |
|---|---|
| Ad, açıklama | Metin |
| Model | Seçim (strong / medium) |
| Sistem promptu | Çok satırlı, şablondan gelen değer önceden dolu |
| Bilgi tabanları | **Çoklu seçim — her zaman değiştirilebilir** |
| Araçlar | Kutucuk listesi, kiracı havuzundan |
| Çıktı formatı | Seçim |

Sağ panelde canlı test sohbeti. Değişiklik kaydedilmeden denenebilir.
Yanıtta kaynak referansları gösterilir — hangi dokümanın hangi sayfasından geldiği.

Uygulama (1.6): `/assistants` liste, `/assistants/catalog` şablon kartları + çatallama diyaloğu,
`/assistants/$id` düzenleme. Formda talimat varsayılan gizli ("Talimatı düzenle"), "Şablondaki
talimata dön". Sağda "Dene" paneli: form kirliyse taslakla (owner/admin), değilse kayıtlıyla; altında
"Uygulamandan kullan" (`assistant:<slug>` + curl). Çıktı formatı seçimi 1.7'ye kaldı (şimdilik
markdown). Üye listeyi görür ve sohbet eder, düzenleyemez. Onboarding 3. adımı: en az bir asistan.

Adım adım form (1.10.4): oluşturma (`/assistants/new?template=`, katalogda "Adım adım özelleştir") ve düzenleme
(`/assistants/$id`) aynı altı adımlı form — ① Temel (başlangıç isteğe bağlı: "Boş asistan" varsayılan, ya da bir şablon; ad, açıklama) ② Bilgi tabanı (koleksiyonlar; altında "Belgeleri nasıl kullansın?": belge araçları ve arama kipi, ATA) ③ Yetenekler
(açık Araçlar kartı, ARC; katlı Skill'ler, Alt asistanlar, Sesli görüşme; ATA) ④ Davranış (açıkta model — ekranda modelin adı —, yanında düşünme (RE, modelin yeteneği varsa), çıktı biçimi ve talimat; altında katlı **Plan** (PY: plan modu Kapalı / Gerektiğinde / Her zaman, yeni asistanda Kapalı; "Planı önce bana sor" Kapalı modda pasif ve tanıma gitmez; iş akışı satırları "zorunlu" işaretiyle, yukarı / aşağı sıralanır, satır ≤ 200 karakter, satır sayısı kurumun `plan_steps_per_run` kısıtı; Kapalı modda satırlar formda kalır ama kaydedilmez), **Çalışma biçimi** (akış, iki bellek; "İşi alt görevlere böl" Yetenekler › Alt asistanlar'da, ATA) ve **Gelişmiş** (yaratıcılık, araç turu sınırı, özet payı, örnekleme); kat başlığında güncel özet, değer girilmiş ya da hatalı alanı olan kat açık gelir; sonda **Koruma**: "Koruma profili" seçimi ve "Anlamsal denetim" anahtarı, 1.10.6)
⑤ Değerlendir ⑥ Dene ve yayınla. Adım URL'de (`?adim=`);
ileri gitmek aradaki adımları doğrular, Enter bir sonraki adıma geçer. Form adımlarında sağda canlı özet.
③ **Yetenekler** (ATA, ARC): üstte açık **Araçlar** kartı, altında katlı **Skill'ler** · **Alt asistanlar** · **Sesli
görüşme** (başlıkta seçilenlerin adı, yoksa "Seçilmedi"; hatalı bölüm açılır). Araçlar kartında tek arama (ad, işlem) ve iki
grup; satır: simge, ad, kısa açıklama, sağda anahtar; açılınca uzun açıklama ve satırın kendi ayarları. **Bağlı sistemler**:
onaylı ve açık işlemi olan seçilir; onay bekleyen ya da "Açık işlem yok" olan pasif görünür, reddedilen yalnızca seçili
kalmışsa. Yazan işlemi olan seçili sistemin altında **Yazma işlemlerine izin ver** (sistem başına, yeni eklenende kapalı; ARC
öncesi asistanda dokunulana kadar hepsi açık okunur, ilk değişiklikte eskiler açık kalır). Yazması kapanan sistemin araçları
"Listede otomatik"ten düşer. Ulaşılamayan ya da kimliği geçersiz sistem rozetli. **Yeni araç bağla** (`connections.manage`)
ekleme panelini formun üstünde açar, form kaybolmaz; REST API kaydolunca uçları aynı yerde eklenir. **Yerleşik**: Hesapla, Kod
çalıştırma, İnternette ara, Web tarayıcısı, Sunum hazırla.
Kurulumda ya da kurumda kapalı araç satırında "Kurulumda kapalı" / "Kurumda kapalı" rozeti ve nedeni altında;
seçilebilirlik aracın kendi kuralıyla (Kod çalıştırma ve Web tarayıcısı kurulumda kapalıyken pasif; İnternette ara
kurulumda kapalıyken pasif, kurumda kapalıyken seçilebilir; Sunum hazırla kapalıyken pasif; seçili kalmış olan
kapatılabilir; aşağıdaki paragraflar). Belge araçları (Dokümanlarda ara / listele / baştan sona oku) ve arama kipi
② Bilgi tabanı › **Belgeleri nasıl kullansın?**'da; araç sınırı belge araçlarını da sayar, sınır hatası
(`tool_limit_reached`) Yetenekler › Araçlar'da ve Bilgi tabanı bölümünde de görünür. Sağ özette (ATA) yalnızca
dolu satırlar: Bilgi tabanı (koleksiyonlar; belge araçları "Belgeleri kullanma"), Model, Skill'ler, Alt asistanlar (adıyla,
"İşi alt görevlere böler"). **Seçilen araçlar (N)** her zaman (ARC): bağlı sistemler "Okur, onayla yazar" / "Yalnızca okur"
ile, sonra yerleşikler; hiç yoksa "Asistan yalnızca konuşur; araç kullanmaz.". Sesli görüşme özette satır değil.
⑤ **Değerlendir** adımı (SAS): üstte kurumun yayın kurallarının durumu (son skor, "Değerlendirme zorunlu", "Asgari
değerlendirme skoru"; yayın penceresindeki kutunun aynısı, salt okunur, yalnızca yayınlayabilene; değerlendirme koşusu
bitince kendiliğinden tazelenir), altında değerlendirme paneli (soru seti, koşu, rapor, adaylar; düzenleyebilene).
Başlat düğmesinin altında uyarı (DAK): asistanda ya da doğrudan alt asistanında "İnternete çıkabilir" açıksa
"Değerlendirmede kod internete çıkmaz; internetten veri isteyen sorular geçmeyebilir."; "İnternette ara" asistanda ya da
doğrudan alt asistanında seçili ve kurulumda açıksa "Web aramaları gerçek yapılır ve aylık haktan düşer.". Alt asistanın
ayarı asistan listesindeki taslağından okunur: tanımını göremeyen kişiye ve daha derindeki alt asistan için uyarı çıkmaz;
ağ sunucuda yine kapalıdır.
**Karşılaştır** sekmesi (IAK): biten iki koşu seçilir (varsayılan son iki; seçim ve sekme URL'de `tab`, `base` eski,
`other` yeni). Ölçüt tablosu: kesin kontroller, genel puan (yargıç doğrulanana kadar karar yok), cevap süresi (koşular
farklı zamanda yapıldığı için karar yok), token. Fark ve karar sunucudan gelir (`eval/compare`), ekran hesap yapmaz;
şanstan ayırt edilemeyen fark "Fark belirsiz", karar yoksa nedeni satırda. Hesaba girmeyen sorular, ortak tekrar, az
kesin kontrol ve aynı ayar (yalnız puan satırları) üstte yazılır. Altta soru soru geçen sayısı: farklı sonuç verenler
önce, renksiz. Sonuçlar'da önceki biten koşuya göre yalnız kesin kontrollerin rozeti ("Kesin kontrollerde: fark
belirsiz"; karar yoksa çıkmaz) ve "Karşılaştır" düğmesi; soru satırında "düzeldi / bozuldu" yazılmaz.
Aynı sekmede üstte **iki ayarı birlikte koşturma** (IAK Aşama 2): eski taraf yayındaki sürüm (varsayılan), kayıtlı
taslak ya da test sürümü; yeni taraf her zaman formdaki ayarlar. Değişen ayarların adı yazılır; "önce → sonra" değeri
yalnız model, düşünme, yaratıcılık ve açık / kapalı ayarlarda, öteki her alanda (talimat, sonuç şeması, ses, alt
asistan, sonradan eklenen alan) yalnız ad. Taban okunamazsa fark satırı çıkmaz. Başlatmadan önce soru, tekrar, tahmini
süre ve token (önceki koşulardan; yoksa "Tahmin yok") ve günlük hak (karşılaştırma 2 hak kullanır); uyarılar: az
soru (tekrara göre 1 kez 60, 2 kez 40, 3 kez 30, 5 kez 25 sorunun altında; DKD), birden çok ayar, web araması, tarayıcı.
Az soru eşikleri iki ayar arasında 20 puanlık fark içindir; daha küçük fark bu sayıda soruyla da çoğu zaman görülmez.
İki taraf aynıysa, hak yetmiyorsa ya da başka koşu sürüyorsa düğme kapalı.
Koşu arka planda rolün yetkisiyle sürer: izinleri yalnız özel rolden gelen kişi yan yana koşu başlatamaz
(`eval_role_insufficient`). İlerleme koşu çubuğunda iki tarafın toplamıdır; Durdur ikisini birden durdurur, puanlar ikisi
de bitince görünür. Sonuçta değişen ayarların adı ve süre kararı ("Yeni daha yavaş") vardır; skill içeriğindeki
değişiklik ayar sayılmaz. **Geçmiş**'te çift art arda iki satırdır: "Yan yana · yeni", "Yan yana · eski"; her satırda
tarih, kaynak (Taslak, Yayındaki vN, Test vN) ve tekrar.
⑥ sekmeli: **Önizleme** (gerçek gömülü pencere; harcama uyarısı) · **Sesli dene** · **API ile kullan**
(model adı, curl — anahtar `FABREON_API_KEY` değişkeninden; Playground bağlantısı) · **Sitene göm** · **Sürümler**. Ayrı
deneme sohbeti yok; önizleme yerini aldı. Kaydedilmemiş asistanda ⑤ ve ⑥ yalnızca "oluşturduktan sonra
açılır" der. ⑤ ve ⑥'da dış form ve sağ özet yok; İleri form göndermez, adım değiştirir. Önizleme kayıtlı
taslakla, API yayındaki sürümle, değerlendirme kirli formda form değerleriyle çalışır. Düzenlemede her adımda
üst şeritteki "Taslağı kaydet" (Yaşam döngüsü). Üye doğrudan ⑥'ya düşer, alanlar kilitli, yalnızca API sekmesi. Hızlı yol "Bu şablonla başla" diyaloğu korunur.

**Davranış › Gelişmiş (MAY, SAS):** katlı bölüm (başlıkta "Yaratıcılık 0,2 · 8 araç turu" ve örnekleme ayarı sayısı ya da "model önerisiyle"; örnekleme değeri girilmişse ya da bir alanı hatalıysa açık gelir); örnekleme alanları seçili modelin
parametreleri (`GET /models` `sampling`, kaynağı `infra/models.toml`; ör. top_p, top_k, min_p, presence_penalty). Her
alanda Türkçe ad ve teknik ad, kısa açıklama, modelin aralığı, yer tutucuda "Önerilen: <değer>"; dolu alanda
"Önerilene dön" alanı boşaltır. Boş alan modele gönderilmez, model kendi önerisiyle çalışır (K2). Aralık dışı değer
alanda hata verir (`{{min}} ile {{max}} arasında …`; sunucunun `sampling.<ad>` 422'si de alana yazılır). Model
değişince yeni modelde olmayan ya da aralık dışı kalan değer düşer; kayıtta yalnızca seçili modelin şemasına uyan
değerler gider (model listesi yüklenmediyse dolu değerler olduğu gibi gider, sunucu denetler). Parametresi olmayan
modelde "Bu model için ayarlanabilir parametre yok."; liste yüklenirken iskelet, alınamazsa hata ve "Tekrar dene".
Şablondan başlayan ya da yeni asistanda bölüm boş gelir (şablon gelişmiş ayar taşımaz). Sürüm farkında
"Gelişmiş · top_k: 20 → 40" (boş değer "Önerilen").

**Davranış › Model › resim (GR):** Model alanının yardım satırında bağlam ("Bağlam: … token") ve seçili model resim
görüyorsa (`GET /models` `vision`) "Resim okuyabilir" rozeti; kurumun kataloğunda görme modeli varsa yardım metni
"Resim okuyabilen bir model seçersen kişiler bu asistana resim ekleyebilir (kurumda sohbette resim açıksa). Metin
modelinde ek düğmesi yalnız dosya kabul eder." (`wizard/model-help.tsx`). Sohbetteki karar yayın sürümünün modelinden.

**Davranış › Düşünme (RE, ADR-026 eki):** Model alanının yanında, aynı ızgarada "Düşünme" seçimi (Gelişmiş'te ve
Yetenekler adımında değil). Seçenekler seçili modelin yeteneğinden (`GET /models` `reasoning.levels`, kaynağı
`infra/models.toml`; `lib/models/reasoning`): ilk seçenek "Model varsayılanı (<`reasoning.default`>)", ardından
seviyeler (Kapalı · En az · Düşük · Orta · Yüksek · Çok yüksek · En yüksek; yalnızca modelin listesindekiler);
yardım "Yüksek seviye daha uzun sürer ve daha çok jeton harcar.". Yeteneği olmayan modelde ve liste yüklenirken alan
yok. Boş seçim tanıma gitmez (sunucu varsayılanı); kayıtlı asistan boş açılır, yeni asistan model listesi gelince
modelin önerisini (`reasoning.suggested`) alır (K1; taslaktan dönen dolu seçim korunur; şablon seviye taşımaz).
Model değişince listede olmayan seçim yeni modelin önerisine döner, yeteneği olmayan modelde boşalır (yeni asistanda
boş seçim de öneriyi alır); kayıtta listede olmayan seviye gitmez. Sunucunun alanlı 422'si (`reasoning_effort` /
`voice.reasoning_effort`) alanın altında "Bu model bu düşünme seviyesini desteklemiyor". Sürüm farkında tek satır
"Düşünme: <önce> → <sonra>" (boş değer "Model varsayılanı").

**Yaşam döngüsü (H3, ADR-043):** form **taslağı** kaydeder: yeni asistanda son adımda
"Taslak olarak oluştur", düzenlemede şeritteki **Taslağı kaydet** (tek yer, TPD). Başlığın altındaki şerit sayfa kayınca
uygulama başlığının altında durur: "Yayında: v3 · tarih" ya da "Yayınlanmadı" (+ "Sohbet, API ve gömülü pencerede
kapalı"), "Kaydedilmemiş değişiklik var." ya da "Yayınlanmamış değişiklik var" rozeti, Taslağı kaydet (düzenleyebilene),
Teste yayınla ve **Yayınla** (yayınlayabilene; form kirliyken kapalı). Mavi düğme sıradaki iştir: kirliyken Taslağı
kaydet, temizken Yayınla. Alana bağlı olmayan kayıt hatası şeritte yazar. Yayın penceresi:
son değerlendirme (bu taslakla mı, skor), kurumun kuralları (geçti / geçmedi + neden), yayındakine göre fark
(araç / skill / bağlantı / koleksiyon rozetleri, ayar değişiklikleri, talimat satır farkı), zorunlu sürüm notu. ⑥'da
**Sürümler** sekmesi: solda sürüm listesi (not, kim, ne zaman, "Yayında" rozeti), sağda seçilen sürüm → şimdiki
taslak farkı ve "Bu sürüme dön" (satır içi onay). Asistan kartlarında "v3" / "v3 · değişiklik var" / "Yayınlanmadı";
Sohbet ve Playground hedef seçicisi yalnızca yayındakileri listeler. Ayarlar › Asistanlar'da Kurum talimatı kartının
yanında **Yayın kuralları** (değerlendirme zorunlu, asgari skor eşiği; ikisi de isteğe bağlı) ve **Dört göz**
bölümü (H12, ADR-052: yayın / üretime alma, onaylı yazmayı açma, kurum skill'i, kurum kuralları anahtarları; açıklama:
en az iki yönetici, açıkken bu ayar da onaya gider, acil geri dönüş muaf). Bayrak açıkken yayın ve üretime alma
düğmesi "Onaya gönder"; işlemler 202 dönünce "Onaya gönderildi…" bildirimi. Kenar çubuğunda Kurum › **Onay istekleri**
(başkalarının bekleyen isteği sayısı rozetle): Bekleyen / Geçmiş; kart: tür · hedef, durum rozeti, "Senin isteğin",
isteyen ve tarih, son gün, not, değişiklik tablosu (alan, önce, sonra), gerekçe; Onayla ve uygula / Reddet (gerekçe
alanı) / kendi isteğinde Geri çek. **Asistan işlemi (ikinci onay, KK-B):** değişiklik tablosu yerine işlemin kendisi,
sohbetteki onay kartıyla aynı görünümde (okunur alanlar, biçimli açıklama, teknik alanlar katlı), salt okunur.
Fark listesi (yayın, üretime alma, şablon güncelleme, Sürümler) korumayı, anlamsal denetimi, belleği ve alt görevi "önce →
sonra" ile; koruma profili, sesli görüşme ve görüşme sonucunu yalnız "… değişti" olarak yazar (IAK).

**Dört gözlü onay kartı (KK-B):** kurum kuralı "İkinci kişi onaylar" eşleşince sohbetteki ve görev onay kutusundaki
kart: "Kurum kuralı: bu işlemi başka bir yönetici de onaylamalı. Onaylayabilecekler: …"; **İkinci onaya gönder**
(isteğe bağlı not) / Notsuz gönder / Vazgeç; Düzenle ve Not düş yok. Bekleyen istek 10 sn'de bir yenilenir ("İkinci
onay bekleniyor"); onaylanınca "X onayladı" + **Çalıştır** / Vazgeç, reddedilince gerekçe ve yeniden gönder. Görevde
onaydan sonra iş kendiliğinden sürer; kart birkaç dakika sonra hâlâ duruyorsa sahibi Çalıştır'a basar ya da vazgeçer
(KDT). Görev kartında karar bu arada verilmişse "Bu işlem için karar zaten verilmiş; sonucu koşuda gör." ve liste
yenilenir. Kural formunda sonuç seçeneği **İkinci kişi onaylar** ve "Kim onaylar?" (kurumun owner/admin'leri; seçilmezse
isteyen dışındaki herhangi biri).

**Uygulamana göm** (1.10.7, ADR-020): asistan formunun son adımında, owner/admin. "Gömmeye izin ver" anahtarı,
izinli adresler (satır başına bir), kaydet; altında iki adım: ① sunucunda belirteç al (curl / Python / Node.js,
API anahtarı ortam değişkeninden) ② sayfana pencereyi koy (SDK ya da iframe). Gömülü pencere portaldan
bağımsız, kendi başına bir sayfa (vtron renkleri, açık/koyu, kaynak numaralı cevap).
**Önizleme** (⑥'nın ilk sekmesi): örnek bir müşteri sayfasının (adres çubuğunda ilk izinli adres) sağında gerçek pencere —
açık / koyu tema, yenile; içinden soru sorulabilir. 10 dakikalık oturum, yalnızca portalda çerçevelenir; gömme
kapalıyken de görülür. Üstünde uyarı: sorular model kullanır, kurumun harcamasına yazılır. Kayıtlı tanımda ya da
doğrudan alt asistanında "İnternete çıkabilir" açıksa not (KGD): "Önizlemede kod internete çıkmaz; internetten veri isteyen
cevaplar eksik kalabilir. İnternetle denemek için asistanı test ortamına yayınla."; tanımını göremeyen kişiye alt asistan
için not çıkmaz (Değerlendir'deki kural). Portal CSP'si yalnızca kendi API kökünü `frame-src` ile çerçeveler (derlemede yazılır).

**Bilgi tabanı yeniden bağlama** birinci sınıf işlem. Müşteri bugün hukuk
koleksiyonuna bağlar, yarın İK'yı da ekler, ertesi gün hukuku çıkarır.
Tek kaydetmeyle olur, asistan yeniden oluşturulmaz.

### Sohbet (ADR-037)
`/chat?assistant=genel|<asistanId>|collection:<id>&conversation=<konuşmaId>` — herkes için; **üyeler girişte buraya düşer**
(Panel ve Playground yalnızca yönetici). Kişisel projeler kendi adresinde (PJY): `/projects` (Tüm projeler),
`/projects/<projeId>` (proje sayfası), `/projects/<projeId>?conversation=<konuşmaId>` (proje sohbeti). Eski adresler
(`/chat?view=projects`, `/chat?project=<projeId>` ve sohbetli hâli) yönlenir; geri tuşu eski adrese dönmez.
- **Cevabın adımları (KAY):** cevap kartının başında "5 adım · 41 sn" düğmesi; açılınca her adım bir satır: ne yaptı, sonucu,
  süresi, girdisi (arama ifadesi, komut, bağlı sisteme giden bilgi, alt görevin işi) ve tıklayınca **Sonuç** ya da doküman
  aramasında **Bulunanlar** (yalnız ad ve başlık). Web aramasında yalnız kayıt sayısı; alt görevin toplu cevabı ve tarayıcı
  sayfasının metni yok. Eski sohbette aynı satırlar tıklanınca gelir (yükleniyor, hata, dolu) ve altında "Yalnız sen
  görürsün. Konuşmayı silince adımlar da silinir." yazar; adımı saklanmamış cevapta düğme yok. Bağlı sistem uyarı şeridi ve
  "hesabını bağla" yalnız canlı cevapta. Playground'un çalışma paneli ve değerlendirme sonucu eski adım listesini kullanır.
- **Kaldığı yer (SSD):** parametresiz `/chat` (menü, Panel, girişteki yönlendirme) sekmede en son ekranda olanı açar:
  konuşma ya da "Yeni sohbet" / asistan seçimiyle kalan boş sohbet. Adreste asistan ya da konuşma varsa adres geçerlidir.
  Sohbet açıkken menüde Sohbet'e basmak açık olanda kalır, geri tuşuna kayıt eklemez. Hatırlanan konuşma silinmişse
  (404) hata değil boş sohbet açılır; aynı konuşmaya bağlantıyla gelen hatayı görür, öteki hatalarda "Tekrar dene" çıkar
  ve hatırlanan silinmez. Hatırlanan asistan artık yoksa varsayılan asistanın boş sohbeti açılır; koleksiyon hedefi de
  öyle, ama konuşması duruyorsa konuşma okunur. Hatırlanan yalnız kimliklerdir; sekme kapanınca, çıkışta ve sekmede
  başka kullanıcı girince silinir.
- **Asistanın adı (IKK):** kurum genel asistana ad ve simge verdiyse ("/tenants/me") ekranda onlar: boş sohbette simge,
  "Merhaba, ben <ad>" ve "Sana nasıl yardım edebilirim?"; kiminle seçicisi, "<ad> yazıyor…", sesli görüşme başlığı,
  analitik ve koşu süzgeçleri de o adla. Verilmemişse "Genel asistan" ve yerleşik simge. Erişilebilir ad yapay zekâ
  olduğunu söylemeye devam eder.
- **Düzen (GSA Kabul 1):** boş sohbette ortada karşılama ("Merhaba, bugün ne yapalım?"), hedefin giriş cümlesi (genel asistanda yok, SBN), yazma
  alanı ve altında örnek sorular; ilk iletiden sonra (ya da geçmişten açılan konuşmada) yazışma ortalı sütunda akar,
  yazma alanı alta yapışır. Yazma alanı çerçeveli kutu; içinde yalnızca ekle, mikrofon, sesli görüşme ve gönder.
  Kutunun hemen altındaki satırda (GDS) solda aranabilir **kiminle seçicisi**, genel hedefte yanında **düşünme
  seçicisi**, sağda "Verilerin nasıl saklanır" simgesi. Kiminle seçicisi (açık hedef avatar ve adla, liste yukarı açılır; önce **Genel asistan** — kurum açıksa; belge araması
  kurumda açıksa ipucu "kurum belge bağladıysa erişebildiklerinde de arar" (bağ boşsa ya da kişi bağlı koleksiyonu
  göremiyorsa araç verilmez; metin iki durumda da doğru), değilse dokümansız —, sonra kişinin asistanları; geçmişten
  açılan koleksiyon sohbeti de seçenek; ↑ ↓ Enter Esc). Bu düzen yalnızca Sohbet ekranında (`ChatConversation`
  `welcome` seçeneği); Dene ve koleksiyon sohbeti bugünkü düzende.
- **Düşünme seçicisi (GDS):** genel sohbette (kişisel ve paylaşılan proje sohbetleri dahil) kişi modelin cevaptan önce ne
  kadar düşüneceğini seçer. Seçenekler genel sohbetin rolünün modelinden, başta "Kurumun seçimi (<seviye>)" (Ayarlar ›
  Genel asistan'daki değer, boşsa modelin varsayılanı); menüde "Yüksek seviye daha uzun sürer ve daha çok jeton
  harcar.". Seçim kişiye kalır (`GET/PUT /chat-preferences`, `null` = kurumun seçimi), kaydedildikten sonraki iletiden uygulanır.
  Hemen görünür; kaydedilemezse eski seçim döner, nedeni düğmenin altında (422'de "Bu model bu düşünme seviyesini
  desteklemiyor"). Tercih okunamazsa hata ve "Tekrar dene". Asistan ve koleksiyon hedefinde, yeteneği olmayan modelde ve
  kurum ayarı okunamadığında yok. Dar ekranda "Düşünme" yazısı gizli, erişilebilir ad tam. Liste yukarı açılır; Esc
  yalnız listeyi kapatır.
- **Geçmiş paneli (GSA Kabul 2, K1):** varsayılan kapalı; başlık satırındaki **Geçmiş** düğmesiyle açılır, paneldeki
  "Geçmişi kapat" ile kapanır (`aria-expanded`, `aria-controls`; kapanınca odak Geçmiş düğmesine döner). Açık / kapalı
  durumu sekmede hatırlanır (`STORAGE_KEYS.chatHistoryOpen`), yeni oturumda kapalı. Panelde **Yeni sohbet**, geçmişte
  arama ve kişinin **bütün** konuşmaları (Bugün / Dün / Son 7 gün / Daha eski), hedef adıyla; sil, hepsini sil.
  Başlık satırında açık konuşmanın başlığı (yoksa "Yeni sohbet"). Geniş ekranda panel kapalıyken başlıkta Geçmiş'in
  yanında **+ Yeni sohbet** (SBN): açık sohbet yoksa pasif (ilk cevap sürerken de), panelde ve
  çekmecede aynı kural; panel açıkken başlıkta yok (panelde var). Yazma alanında
  Yeni sohbet düğmesi yok; Dene ve koleksiyon sohbetinde çubuktaki Yeni sohbet. Mobilde geçmiş düğmesi ("Geçmişi aç")
  çekmeceyi açar, başlık satırında ayrıca Yeni sohbet ("+"; açık sohbet yoksa o da pasif).
  Sohbetleri yalnızca kişi görür (ADR-032).
- **Kişisel projeler (KPA, ADR-110; yeri PJY):** ana menüde Sohbet'in altında **Projeler** girişi (klasör simgesi). Giriş
  kişinin sohbet izni varken, kurumda genel asistan açık ve proje sınırı 0'dan büyükken görünür; kurum yüklenene kadar
  yok (`useProjectsEnabled`, süzgeç `routes/-app/app-layout.tsx`; yaptırım sunucuda). Proje sayfalarında ve proje
  sohbetinde Projeler seçili. **Tüm projeler** sayfası üç sekmeli (PPY; adreste `tab=shared|org`, sayıları
  sekmede): **Projelerim** (kart: ad, talimatın ilk satırı ya da "Talimat yok", kimler görüyor, sohbet sayın, tarih;
  "N / M proje"), **Benimle paylaşılanlar** ve **Kuruma açık** (`GET /projects/shared?scope=`; kart: yetkin, sahibinin
  adı, tarih; sohbet sayısı yok). Kuruma açtığın kendi projen "Kuruma açık"ta da görünür ("Senin projen"). Liste
  kesildiyse (`truncated`) kaçının göründüğü yazılır. Paylaşım kurumda kapalıysa
  (`project_shares_max = 0`) sekmeler ve "Paylaş" yok, paylaşım listeleri istenmez. Yeni proje her sekmede;
  her sekmede dört durum. **Proje sayfası:** ad, kimler görüyor
  (sahibe "Sen, 2 kişi ve 1 departman görüyor" / "Yalnızca sen görürsün", ötekilere yetkisi, sahibi ve yalnızca
  sayılar) ve yetkiye göre düğmeler (`project-access.ts`; yaptırım sunucuda): **sahip** Paylaş, Düzenle ve Sil, **düzenleyen**
  Düzenle, **görüntüleyen** hiçbiri (talimat ve prompt'lar salt okunur, boşsa kimin ekleyeceği yazılı). **Projeden
  ayrıl** yalnızca doğrudan eklenen kişide (`can_leave`); ayrılınca Benimle paylaşılanlar açılır. Yazma alanı (altındaki satırda asistan seçicinin yerinde "Proje: <ad>" çipi, yanında düşünme seçicisi; proje sohbeti yalnızca genel
  asistanla), altında "Bu projedeki sohbetlerin" (`GET /conversations?project_id=`; yalnızca
  kişinin kendi sohbetleri, "Proje sahibi ve paylaşılan kişiler sohbetlerini görmez."), yanda hazır prompt'lar
  (aşağıda; dar ekranda yazma alanının hemen altında) ve talimat kartı (dar ekranda en altta): saklanan metin (kayıtta
  maskelendiyse maskeli hâli; ekranda ayrıca not yok), "N / M karakter", uzunsa **Tümünü oku** (metnin tamamı geniş,
  içinde kayan pencerede; PPY), talimat yoksa ne yazılacağı. İlk iletiyle başlık ve kart
  kalkar, yazışma düzenine geçilir (akan cevap kesilmez); proje sohbetinin üstünde
  "<ad> projesinde · proje talimatıyla", başlık satırında konum "Projeler › <ad>" / "<ad> › <sohbet>" (parçalar
  tıklanır) ve **Yeni sohbet** (aynı projede; dar ekranda "+"; açık sohbet yoksa ikisi de pasif). Proje sayfasında Geçmiş
  paneli yok; saklama notları genel sohbetle aynı (`ChatSurface`). Yeni sohbet `project_id` ile açılır; devamda yalnızca
  `conversation_id` gider (proje sunucuda konuşmadan). Sohbet ekranının geçmişinde proje sohbeti proje adıyla, basınca
  proje sayfasında açılır. **Form** (yeni ve düzenle tek diyalog; react-hook-form + zod): ad 1–80, talimat isteğe
  bağlı, sınırı ve sayacı kurumdan (`project_instructions_chars`); `POST` `Idempotency-Key`, düzenlemede yalnızca
  değişen alan. Pencere geniş, talimat kutusu kendi içinde kayar; sınır aşılınca metin kesilmez, sayaç kaç karakter fazla
  olduğunu söyler ve Kaydet kapanır (PPY; sınır sonradan düştüyse değişmeyen talimat adı değiştirmeyi engellemez).
  Kayıtta koruma engeli talimatın altında talimata özgü metinle (`errorMessage(error, "instructions")`), sınır dolu /
  koruma servisi yok formun altında. **Silme onayı** kendi sohbet sayınla (`conversation_count`): "Projeyi ve N
  sohbetimi sil"; hazır prompt'ların da silindiğini, paylaşılmışsa ötekilerin sohbetlerinin geçmişlerinde kaldığını
  söyler (sayıları yazılmaz). Silinen projenin sohbeti ötekilerin geçmişinde sıradan sohbettir, not taşımaz.
  **404** `project_not_found`: "Proje bulunamadı" (silinmiş ile paylaşılmayan projeyi ayırmaz; kurum yöneticiliğinin tek
  başına yetmediğini söyler). **Çakışma** (409 `project_conflict`; proje ve prompt formu, PPY Kabul 6): kayıt açılan
  `version` ile gider; araya değişiklik girdiyse yazılan durur, dokunulmayan alan güncel değeri alır, uyarı neyin
  değiştiğini iddia etmez. "Güncel hâli yükle" ile "Değişikliklerime dön" arasında geçilir; yeniden Kaydet güncel sürümle
  tek adım.
  **Kurumda kapalı** (`projects_per_user = 0`): Projeler girişi yok, proje adresleri "Projeler kurumunda kapalı" ekranı
  (403 `projects_disabled` de aynı ekran; projelerin silinmediğini söyler), eski proje sohbeti talimatsız sürer ve yazma
  alanının üstünde bunu söyleyen şerit; geçmişte proje adı yerine hedef adı. **Genel asistan kapalıysa** da giriş
  yok; proje adresleri nedeni o olan "Genel sohbet kurumunda kapalı" ekranı ("Sohbete dön" kurumun ilk asistanına),
  proje şeridi yok. Panelde "Proje talimatı (karakter; 0 = talimat yazılamaz)", 0 "kapalı" görünür.
- **Paylaşılan projede sohbet (PPY):** görüntüleyen de projede kendi sohbetini açar; geçmişte ad `ConversationOut`'taki
  `project_name`. **Erişim kalkınca** (`project_lost`) sohbet sürer: geçmişte hedef adıyla, Sohbet ekranında açılır ve
  yazma alanının üstündeki şerit projeye artık erişimin olmadığını, yeni cevaplara talimat eklenmediğini söyler (proje
  adı yazılmaz; yeniden paylaşılınca kalkar). Proje sayfasında yazışırken kalkarsa ileti bitip geçmiş tazelenince aynı
  şerit; proje adı ve prompt'ları kalkar, "Yeni sohbet" genel sohbeti açar. Cevap sürerken silinen kendi projende akış
  hatayla biter, soru ekranda kalır.
- **Paylaş penceresi (PPY; yalnızca sahip):** başlıktaki Paylaş ya da "kimler görüyor" bağlantısı açar; liste her açılışta
  sunucudan okunur (`GET /projects/{id}/shares`). **Arama** (kişi ve departman, `POST /projects/share-candidates`): en az
  2 harf, yazma 300 ms durunca; pencere açılınca odak buradadır, kapanınca açan düğmeye döner; ↑ ↓ Enter ile eklenir, Esc önce aramayı temizler; listede olanlar çıkmaz; metin adrese
  yazılmaz. Yeni eklenen "Görüntüleyebilir" başlar. **Tüm kurum** anahtarı yalnızca görüntüleme verir;
  `conversations.projects.share_org` izni olmayan açamaz (nedeni yazılı), açık projeyi kapatabilir. Değişiklikler
  taslakta, Kaydet'le tek istekte (`PUT`, `version`) gider. Erişim kaldırılıyor ya da kurum kapatılıyorsa önce **onay**:
  açılmış sohbetlerin kaldığını ve başka yoldan erişimin sürdüğünü söyler; vazgeçince taslak durur. Çakışmada
  yalnızca kişinin değişikliği güncel listeye taşınır (bu sırada ayrılan geri eklenmez). Paylaşım pencere
  açıkken kapatıldıysa (403) pencerede nedeni.
- **Projenin hazır prompt'ları (PPY):** proje sayfasında "Hazır prompt'lar" kartı (`GET /projects/{id}/prompts`): ad ve
  metnin başı; projeyi düzenleyebilende Ekle, Düzenle, Sil; dört durum. Satıra ya da "+" menüsünde ada basınca metin yazma kutusuna gelir:
  yazılmış metin silinmez (sonuna, boş satırla eklenir), gönderilmez, odak yazma alanına geçer. **Form** (yeni ve düzenle
  tek diyalog): ad 1–80, metin en çok tek iletinin sınırı kadar (`chat_message_max_chars`); aşılınca metin kesilmez,
  Kaydet kapanır; düzenlemede yalnızca değişen alan gider. Sayı sınırı (`project_prompts_max`, önerilen 20) dolunca Ekle
  pasif ve nedeni yazılı; 0 ise yenisi eklenmez, var olanlar kullanılır. Silme onayı, açılmış sohbetlerin etkilenmediğini
  söyler.
- Ekran yüksekliğine sabit: geçmiş ve yazışma ayrı kaydırılır, başlık satırı yerinde kalır.
- Geçmişte arama (başlık ve hedef adı; Türkçe harf ve aksan duyarsız). Sekme arkadayken koşu biterse ya da onay beklemeye
  geçerse başlık "● Tamamlandı · …" / "● Onayını bekliyor · …"; sekmeye dönünce kalkar (Playground'da da).
- Durum URL'de: konuşma paylaşılabilir, geri tuşu çalışır. 👍/👎 her cevapta; paylaşım yalnızca asistanlarda.
- **Uzun ileti (GSA Kabul 6):** bir iletinin sınırı kurumdan (`chat_message_max_chars`, `useTenantLimits`; yüklenene
  kadar önerilen varsayılan 60.000; panelde "Sohbette bir iletinin uzunluğu"). Portaldaki bütün sohbet alanlarında
  aynı (Sohbet, Dene, koleksiyon sohbeti; gömülü pencere 4.000 sabit). Yazma alanı yazdıkça büyür, ekranın yaklaşık
  yarısından sonra içinde kayar; `maxLength` yok, yapıştırılan metin kesilmez. Sınır baş / sondaki boşluk olmadan
  sayılır. Sınırın %90'ından sonra alt çubukta "Kalan N karakter", aşınca "N karakter fazla", yazma alanının üstünde
  uyarı ("İleti en çok N karakter olabilir. Metni kısalt ya da dosya olarak ekle."; ek yoksa yalnız "Metni kısalt."),
  kutu kırmızı çerçeveli, alan `aria-invalid`; Gönder pasif, Enter göndermez. Sayaç canlı bölgede (`aria-live`).
  Sohbet ekranında dar ekranda sayaç alt çubuğun üstünde kendi satırında, Gönder yalnız simge (ad ekran okuyucuda).
  İçerik denetimi (kurum yöneticisi için): 6.000 karakteri aşan iletide anlam denetimi iletinin başından ve sonundan
  toplam 6.000 karaktere bakar; kural denetimi (kişisel veri maskesi, yasak ifade) iletinin tamamına uygulanır.
- Genel asistan ayarı Ayarlar › Asistanlar'da (GY, ADR-037 eki; react-hook-form + zod): aç/kapat, **ad ve simge**
  (IKK; 40 hazır simgeden biri, "Simgeyi değiştir" diyaloğunda; boş ad "Genel asistan" yazar; yalnız değişen gönderilir),
  **Talimat** (kimlik, görev ve üslup burada; ad değişince eski adın talimatta kalabileceği hatırlatılır) ve
  genel sohbet yetenekleri — **Kod çalıştırma**, **Dosya ekleme**, **Belge araması**, **Kişisel bellek**, **Planlama** (varsayılan
  açık; çok adımlı işte gerektiğinde plan çıkarıp adım adım yürütür, kapalıyken genel asistan plan yapmaz),
  **İnternette arama** (varsayılan kapalı), **Grafik** ve **Sunum** (GY 9c, varsayılan açık), **Sesli görüşme**
  (GSA K2, varsayılan kapalı; yardım metni: sesli görüşme belge araması ve öteki yetenek anahtarları olmadan çalışır,
  yazısı denetim için saklanır, ses saklanmaz); her biri kurum anahtarı, yanıtta alan yoksa varsayılan. **Görüşme
  sesi** (GSS Kabul 2–3): Sesli görüşme açıkken anahtarın altında paylaşılan ses seçici (`VoicePicker`, radio-group;
  hazır sesler ve kurum sesleri ayrı grup, Duru "Önerilen"); hazır sesler `GET /voice/voices`'tan (örneksiz "default"
  listede yok, Duru her zaman; ses kayıt defteri kapalı kurulumda tek seçenek), kurum sesleri `GET /voice/library`'den
  yalnızca onaylı ve bir gruba kısıtlanmamış olanlar (`/voice/voices` grup üyesine gruplu sesi de verir; kütüphane
  okunamazsa "yalnızca hazır sesler" notu). Seçilmemişse Duru seçili görünür; ses PUT'a yalnızca değiştiyse gider; anahtar kapalıyken seçici gizli, seçim saklanır. Yanıtta `voice_available === false` ve seçim
  değişmemişse uyarı "Seçili ses kullanılamıyor; görüşmede Duru kullanılıyor."; `null` ya da listede örnekli ses
  yoksa "ses modelleri kapalı" notu. Sunucu reddi (422 `validation_error`, `field: voice`) seçicinin altında, nedeni
  söylenmeden. İzinsiz kullanıcı seçili sesi salt okunur görür (`can`, listeye bağlı değil); liste okunamazsa
  (ör. `voice.use` yok) seçici yerine bilgi satırı ve "Tekrar dene", öteki alanlar kayıtlı sesle kaydedilir.
  Her kartta **Dinle** (Kabul 5; yalnızca `voice.use` izniyle, "default"ta yok; seçimi değiştirmez):
  `POST /voice/voices/{id}/preview` Blob olarak çalınır, aynı anda tek ses (yeni dinleme öncekini durdurur, ikinci
  basış "Durdur"), yüklenirken dönen simge (`prefers-reduced-motion`'da durağan); nesne adresi bitince, durunca ve
  ekrandan çıkınca bırakılır. Hata bildirimle; 429 `rate_limited` "Saatlik dinleme sınırına ulaştın…".
  İnternette arama açıkken yurt dışı aktarım notu
  (`lib/web-search/transfer-note`); belge araması ya da dosya ekleme de açıksa "belge ve dosya içeriğinden parçalar
  arama sorgusuna girebilir" uyarısı; kurulumda ya da kurumda (Koruma › İnternette arama) kapalıysa not. Sunum açıkken
  kurulumda (`features.presentations`) kapalıysa kurulum notu, kurumda (`limits.presentations_allowed`) kapalıysa
  not: `docgen.templates.manage` izinliye Ayarlar › Sunum şablonları bağlantısı, öbürüne "kurum yöneticisi açınca
  genel asistan sunum hazırlar". Sunum kapalı ve Kod çalıştırma açıksa "genel asistan kodla dosya (.pptx dahil)
  üretebilir; onu Kod çalıştırma anahtarı kapatır" notu. **Genel sohbette düşünme** (RE): tek seçim, seçenekler genel
  sohbetin rolünün (`strong`) modelinden, varsayılan "Model varsayılanı (Kapalı)" (K1); yeteneği olmayan modelde ya
  da liste yüklenmemişken alan yok ve PUT'a anahtar gitmez (kayıtlı değer değişmez); görünürken boş seçim `null`
  (boşaltır); 422 alanın altında; yardım metni kişilerin sohbette kendilerinin değiştirebildiğini, bu seçimin onların
  başlangıç değeri olduğunu söyler (GDS). **Genel sohbetin arayacağı koleksiyonlar** (`CollectionPicker`) yalnızca
  `studio.assistants.manage` izniyle görünür ve değişir; açıklama genel sohbete göre: her çalışan yalnızca kendi
  gruplarının gördüğünde arar, API anahtarı ve görevlerde genel asistan belge aramaz. Koleksiyon seçilmemişse
  yönlendiren not. İzinsiz kullanıcı anahtarları salt okunur görür, koleksiyonları görmez (istek de atılmaz). Kayıtta
  önce koleksiyon bağı (404 / 409 alanın altına), sonra ayar.
- **"+" menüsü (GSA Kabul 3):** Sohbet ekranında ataç yerine "+" (Radix menü; klavye, Esc, odak); satırı "Dosya veya
  resim ekle" (resim kapalıysa "Dosya ekle"), türler satırın altında, sınır doluysa satır pasif ve "En çok N dosya";
  altında "sürükleyip bırakabilirsin de" notu. Kabul listesi, sınır ve kurum anahtarları ek düğmesiyle aynı (GR kuralı
  aynen). Projede (sayfası ve sohbeti) altında **Hazır prompt'lar** (PPY; yükleniyor, hata ve tekrar dene, boş, dolu).
  Dosya ekleme kapalıysa menüde yalnızca prompt'lar; proje dışında o durumda "+" yok. Dene ve koleksiyon sohbetinde ataç
  düğmesi aynen.
- **Mikrofonla yazdırma (GSA Kabul 4):** alt çubukta "Konuşarak yaz" (mikrofon); yalnızca `voice.use` izni olan ve
  konuşma tanıma kurulumda açıkken (`GET /voice/availability` `stt`), tarayıcı kaydı destekliyorsa. Kayıtta yazı
  kutusunun üstünde şerit: süre, "Dinliyorum… bitince yazıya dökülüp buraya eklenir, kendiliğinden gönderilmez"
  (canlı bölge; süre duyurulmaz), İptal / Bitir; en çok 3 dakika. Döküm (`POST /voice/transcriptions`, arayüz dili)
  yazma alanındaki metnin sonuna eklenir, gönderilmez; ses sunucuda saklanmaz. Döküm yazılan metinle aynı davranır:
  gönderilene kadar sekme taslağında (sessionStorage) durur, sekme kapanınca gider; kayıt sürerken ekrandan çıkılırsa
  kayıt atılır, yazıya dökülmez. Mikrofon izni reddedilirse ne
  yapılacağını söyleyen mesaj; 503 `speech_disabled` / 413 `audio_too_large` `errors.ts` metniyle.
- **Genel sohbette sesli görüşme (GSA Kabul 5):** Ayarlar'daki **Sesli görüşme** anahtarı açık ve kişinin `voice.use`
  izni varsa alt çubukta "Sesli görüşme başlat" (dalga simgesi; Sohbet ekranında asistanlarda da bu simge ve ad).
  Bilet `POST /voice/agent/sessions` `{general: true}`; not: genel sohbetin sesli görüşmesi belge araması ve öteki
  yetenekler olmadan çalışır, bu sohbete yazılmaz, yazısı `voice_call_retention_days` saklanır ve kurumda görüşme
  kayıtlarını görme yetkisi olanlar (`voice.calls.view`) okuyabilir, ses saklanmaz. **İki adımda başlar (GDS Kabul 1b;
  Sohbet ekranında asistan hedefinde ve proje sayfasında da):** düğme yalnız sesli görünümü açar, not tam metniyle
  görünür, mikrofon ve bağlantı kapalıdır; "Görüşmeyi başlat"a basınca mikrofon açılır ve bilet istenir. Not bağlanırken,
  görüşmede ve bitince de durur. Aynı saklama bilgisi yazma alanının altındaki "i" simgesinin penceresinde de var. Ayarlar'daki anahtarı kapatmak yeni görüşmeleri engeller; o anda açık
  görüşme kurumun görüşme süresi dolana kadar sürer.
- **Geçmişin gizlilik cümlesi:** geçmiş çekmecesinde ve konuşma çubuğunun panelinde "Sohbetlerini yalnızca sen görürsün;
  kurum yöneticisi sorularını ve cevaplarını göremez." Koşu ayrıntısı kaydı açıkken "Sohbetlerini yalnızca sen görürsün." ve ardından saklama
  notunun cümlesi (KAY, `useHistoryPrivacy`): komut, arama ve sonuçları maskelenerek saklanır, soru ve cevap gösterilmez,
  sohbet silinse de kayıt süresi dolana kadar kalır. Konuşma çubuğunun paneli iki durumda da "Sohbetlerin bir süre sonra
  otomatik silinir." ile biter.
- **Verilerin nasıl saklanır (SBN, GDS):** Sohbet ekranında ve proje sayfasında yazma kutusunun altındaki satırın
  sağında yalnız "i" simgesi (erişilebilir adı ve ipucu "Verilerin nasıl saklanır"; asistan hedefinde ve düşünme
  seçicisi yokken de). Dene'de ve koleksiyon sohbetinde "i" simgesi ve görünür "Verilerin nasıl saklanır" etiketli düğme.
  İkisi de her genişlikte, koşu sürerken de açılır; tıklamayla açılan pencerede (Popover) o sohbette geçerli
  notlar madde madde: soru konuları (ADR-033), koşu ayrıntısı kaydı (KAY; `/tenants/me` `run_detail` açıkken her
  hedefte, kaydedilmemiş ayarla denemede yok), genel sohbette sesli görüşme, dosya, resim. Not yoksa düğme yok. Esc
  ya da dışarı tıklama kapatır, Esc'te odak düğmeye döner; pencere açıkken Esc süren cevabı durdurmaz. Üç
  yüzey aynı bileşeni kullanır.
- Sohbette genel hedefte dosya ekleme kapalıysa dosya satırı ve sürükle-bırak yok (sunucu da `general_attachments_disabled`
  ile reddeder); kod çalıştırma ve dosya ekleme ikisi de açıksa ek ham hâliyle de yüklenir (`raw=true`, 24 saat).
  Kurum ayarı okunamazsa genel hedefte ek düğmesi gösterilmez.
- **Dosya ekleme (ADR-038):** 📎 ya da sürükle-bırak; ileti başına en çok 3 (kurum kısıtı). Çip: okunuyor /
  karakter sayısı ("sınırda kırpıldı") / hata (taranmış PDF, parolalı vb. ne yapılacağıyla). Gönderilen iletide
  ek çipleri; geçmişten açılınca da görünür. Not: "dosyanın metni bu sohbetle saklanır; dosyanın kendisi
  saklanmaz". Yalnızca Sohbet ekranında (asistan, genel asistan ve geçmişten açılan koleksiyon sohbeti).
- **Resim eki (GR, K4–K6):** seçicide PNG, JPEG, WebP yalnızca hedef resim görüyorsa (asistanın yayın sürümünün modeli
  ya da genel sohbetin modeli: vitrin / genel asistan `image_input`), kurumda "Sohbette resim" açıksa (`/tenants/me` ›
  `limits.image_input_allowed`; kısıt gelmezse kapalı) ve genel hedefte dosya ekleme açıksa; düğme "Dosya veya resim
  ekle". Kural `lib/chat/images.ts`, önce hedefin görmesi sonra kurum anahtarı; koleksiyon sohbeti resim almaz.
  Playground'da (Dene) hedef denenen modeldir (`GET /models` `vision`; kaydedilmemiş model seçimi de), kurum anahtarı
  aynı. Resim almayan hedefe resim (sürükle-bırak ya da "bütün dosyalar") yüklenmez; çipte `errors.ts` metni, ne
  yapılacağıyla: "Bu asistan resim okuyamıyor. Resmi kaldır ya da resim okuyabilen bir asistan seç." / "Kurumunuzda
  sohbette resim kapalı. Kurum yöneticisi Ayarlar › Kurum bölümünden açabilir." Hazır resim çipi tarayıcıda okunan
  `data:` önizleme (`FileReader`, CSP `img-src 'self' data:`; sunucu resmi hiçbir yanıtta döndürmez), ad, boyut ve
  "gönderirken küçültülür, konum ve EXIF bilgisi silinir", kaldır. Gönderilen iletide ve geçmişte resmin kendisi
  değil, resim simgeli ad çipi (`AttachmentOut.image`). Resim açıkken not: "Eklediğin resim bu sohbetle saklanır,
  sohbet silinince silinir." Asıl yaptırım sunucuda (403 `image_input_not_allowed`, 422 `image_input_unsupported`,
  `ErrorState`). Asistan Dene ekranı (Playground) resim kararı vermez: seçici yalnız dosya, karar sunucuda.

### Ekran durumu (sayfa değişince kaybolmaz)
Sunucuda kaydı olan durum adreste: Playground ve Sohbet'te açık konuşma (`?conversation=`). Kaydedilmemiş taslak sekme
belleğinde (`lib/session-state`, sessionStorage; sekme kapanınca gider): gönderilmemiş mesaj, Playground deneme ayarları,
yeni asistan sihirbazı formu, liste arama kutuları (asistanlar, katalog, koleksiyonlar); koleksiyon sohbetinde açık konuşma.
Taslak anahtarı oturum sahibiyle (kurum + e-posta) önek alır: aynı sekmede başka kullanıcı girerse (çıkış yapılmadan süresi
dolan oturum dahil) öncekinin taslağını görmez, öncekinin taslakları silinir; çıkışta bütün taslaklar silinir (DZ3 B6). Süren koşu sekmede tutulur (`use-chat-run`; depo
uygulama kökündeki `ChatRunProvider` bağlamında, modül globali yok): sohbetin ilk iletisinde de sonrakilerde de başka
sayfaya gidip dönünce soru, canlı adımlar ve metin kaldığı yerden; kimse bakmazken bittiyse konuşma açılır, sonraki
ileti aynı konuşmaya gider. Kimse bakmazken hata aldıysa dönünce soru, hata ve (yazmadan sonra ve girdi engelinde değilse)
"Tekrar dene" bir kez görünür; soru metni sekme belleğine yazılmaz, yenilemede gider. Cevap sürerken yeni sohbete ya da
başka konuşmaya geçildiyse geç gelen cevap ekranı değiştirmez, kendi konuşmasına yazılır; yeni sohbetin
ilk cevabı da öyledir: "Yeni sohbet" boş açılır, biten konuşma geçmişte görünür (SSD).
Asistan düzenlerken kaydedilmemiş değişiklikle başka sayfaya geçmek ya da sekmeyi kapatmak sorar (`UnsavedGuard`). Taslak denemesinin turları sekmede kalır, yenilemede gider.
Bütün depolama anahtarları `lib/storage.ts` `STORAGE_KEYS`'te (`hisar.<alan>.<ad>`, İngilizce; local ve session tek
kayıt); kalıcı tercih `readLocal` / `writeLocal` (tema, dil, son e-posta, kılavuzu gizle). Anahtar adı değişince tercih bir
kez varsayılana döner (DZ5, TL 2026-11-22; geçiş kodu yok): eski anahtarlar okunmaz, silinmez.

**Kaldığı yer (SSD):** Sohbet ve Playground son asistanı ve açık konuşmayı sekmede hatırlar (yalnız kimlikler;
`lib/chat/last-selection`); adreste seçim yokken rota oraya yönlendirir. Ayrıntı: Sohbet.

### Playground (1.10.5)
`/playground?asistan=<id>` — **yalnızca yönetici** (üyeye "Sohbete git" boş durumu). Yalnızca yayındaki asistanlar.
Üstte asistan çubuğu (seçici, rozetler, Ayarlar, Kodu al), solda sohbet, sağda **çalışma paneli**: durum ve süre, plan,
canlı adımlar, kaynaklar, dosyalar. Plan ve adımlar cevapta tekrarlanmaz. Ayarlar sağdan açılan çekmecede.
**Koşu ayrıntısı:** Adımlar başlığındaki "Ayrıntılar" geniş çekmece açar: süre, adım, hata, jeton özeti; her adım bir satır
(tür ikonu, sonuç rozeti, süre ve en yavaşa göre çubuk); satır açılınca hata nedeni, girdiler, kod ve sonuç (kopyalanır),
alt görevin adımları iç içe. Süzgeç: yalnız hatalar, plan güncellemeleri. Canlı koşuda adımlar geldikçe dolar.
**Durdur:** koşu sürerken Gönder'in yerinde (Esc de durdurur; Sohbet'te de). Yazı kutusu ekranın altına yapışık; cevap
uzasa da Durdur görünür. Kullanıcı yukarıda okuyorsa sayfa kaymaz, "En alta in" çıkar; mobilde düğmeler 44 px. Akış kesilir, agent-service koşuyu iptal eder
(tarayıcı ve sandbox oturumu kapanır); yarım metin "Durdurdun" notuyla kalır, soru ve ekler kutuya döner, tur konuşmaya
kaydedilmez. Onaylanıp yapılmış yazma geri alınmaz. Koşu özeti `cancelled` (Analitik › Koşular: "Durduruldu").
**Yazmadan sonra hata (CY2 Y8):** hata ayrıntısında `write` satırı varsa (`done` işlem yapıldı, `no_reply` cevap gelmedi)
hata iletisinin altında uyarı satırı çıkar; "Tekrar dene" ve iletideki yeniden deneme önerisi çıkmaz. Tanınmayan değer yok sayılır.
**Okunur adlar:** bağlı sistem adımı ve onay kartı başlığı katalogdan (`catalog/mcp/catalog.yaml › labels`,
`GET /mcp/tool-labels`, kabukta bir kez; ADR-023 eki); kartta etiket yoksa sunucunun araç adı (MCP title), o da yoksa
"sistem · araç". Yeni sistem için kod değişmez: karta `labels` eklenir, portal-api yeniden başlar. Onay kartında başlık alanı (summary, title) öne, açıklama biçimli,
bilinen alanlar okunur adla, iç içe ek alanlar ayrı satırda, teknik alanlar (katalogdaki `technical`) "Teknik ayrıntılar"da.
Cevapta başlık, tablo ve kod bloğu çizilir (Sohbet'te de). **Özet kartları:** cevapta ya da kod çıktısında `hisar-summary` bloğu
(skill `result-summary`) varsa renkli kart; aynı adlı tablo hücresi rozet olur. Betik çıktısından gelen kartta "betik saydı" yazar. **Sonraki adımlar:** `hisar-next` bloğu yazı kutusunun
üstünde düğme olur, tıklanınca mesaj gider; onay beklerken ve koşu sürerken çıkmaz.
**Grafik:** `hisar-chart` bloğu (`ChartSpec` sürüm 1, skill `chart`) cevapta Recharts grafiği olur: başlık ve birim,
iki ve daha çok seride lejant, üzerine gelince değer, ekran okuyucu için veri tablosu; renkler tema paletinden. Bozuk ya da
tavanı aşan blok kartsız düşer, akışta yarım blok görünmez. Tavanlar sözleşmeyle aynı (ortak örnek kümesi, SM).
- **Asistan:** asistan seç; yönetici model, yaratıcılık ve "Aramayı daralt" (bağlı koleksiyonlardan)
  ayarlarını kaydetmeden dener ("Kaydedilmemiş ayar" rozeti, "Kayıtlı ayarlara dön", "Asistanı düzenle").
  Üye kayıtlı ayarları salt okunur görür. Örnek sorular şablondan. Asistan yoksa boş durum → katalog ve Sohbet.
- **Düz model kipi yok** (UX1, 2026-10-16): günlük sohbet Sohbet ekranında genel asistanla; eski `?mod=model`
  bağlantısı asistan kipini açar.
- Her cevabın altında süre ve token. **Kodu al:** o anki ayarla curl / Python / TypeScript (asistanda
  `assistant:<slug>`; kaydedilmemiş ayar varsa "API kayıtlı ayarlarla çalışır" uyarısı). Gömme 1.10.7'de.
- Giriş noktaları: kenar çubuğu (Asistanlar › Playground), panelde hızlı erişim, asistan formunun son
  adımında "Playground'da aç".

### Ayarlar (MA)
`/settings` (kenar çubuğunda Kurum › **Ayarlar**; herkes açar, bölümler role göre): kurumun ayarları tek sayfada.
Bölümler **Asistanlar** (owner/admin: Kurum talimatı, Yayın ve dört göz kuralları; Genel asistan tam genişlikte, altta; Bekleme ifadeleri; Araç kullanım sınırları), **Görevler** (Tam
otonomi, Görev ayarları; üye salt okunur), **Güvenlik** (Koruma kuralları — üye salt okunur; İnternet erişimi —
owner/admin), **Kurum** (Kurum logosu — IKK, PNG / JPEG / WebP, seçilince hemen yüklenir, sınırı `tenant_logo_max_bytes`; Saat dilimi ve Sohbette resim — üçü de `platform.settings.manage`, aşağıda; Koşu ayrıntısı kaydı — `analytics.run_detail.settings`, aşağıda; Kurumsal giriş — owner/admin; Sunum şablonları — `docgen.templates.manage`, aşağıda; Kullanıcılar ve Onay istekleri bağlantı kartı), **Roller** ve
**Gruplar** (YT2; aşağıda), **Entegrasyon**
(Araçlar, API anahtarları ve webhook'lar bağlantı kartı). Geniş ekranda solda bölüm listesi (yapışkan), dar ekranda üstte
seçici; bölüm URL'de (`?section=`). Üstte **arama** (Ctrl/⌘+K ile odak, `aria-keyshortcuts`; `?q=`): ayar dizini `app/settings-index.ts` (ad,
açıklama, anahtar sözcükler; iki dilde, Türkçe harf ve aksan duyarsız); asistana ve göreve özgü ayarlar (Web tarayıcısı,
Kod çalıştırma, Soru içgörüleri) da çıkar, bağlantıyla. Sonuca tıklayınca bölüm açılır, ayara kayar ve kısa süre
vurgulanır (`#<id>`, `data-highlight`); sonuç yoksa önerilen sözcükler. Eski adresler yönlenir: `/guardrails` → Güvenlik, `/sso`
→ Kurum, `/assistants?tab=settings` → Asistanlar. Görevler sayfasının başlığında "Görev ayarları" bağlantısı.

**Sohbette resim (GR, K4):** Kurum bölümünde, Saat diliminin altında tek anahtar; kurumun bütün yollarında (portal,
asistan API'si, doğrudan model API'si) resmi açar ya da kapatır (varsayılan açık). Değer `/tenants/me` ›
`limits.image_input_allowed`, yazma `PUT /tenants/me/image-input` (`{allowed, reason?}`); yalnızca
`platform.settings.manage` görür ve değiştirir (izinsiz kişide bölümde yok; bileşen izinsiz kullanılırsa salt okunur ve
"kurum ayarlarını yönetme izni olan kişi değiştirir"). Sunum hazırlama anahtarıyla aynı form
(`components/shared/setting-switch-form`, şema `lib/flag-setting`): anahtar değişince isteğe bağlı gerekçe (en çok 300,
denetim kaydına), Kaydet / Vazgeç, onaysız; kaydedince `/tenants/me` yenilenir (sohbetin ek düğmesi aynı değeri
okur). Dört durum: iskelet, hata + Tekrar dene, dolu (açık / kapalı açıklaması; kısıt gelmezse kapalı). Her zaman
görünen not: "Kapatınca resim hiçbir yoldan modele gitmez: portal, asistan API'si ve doğrudan model API'si. Eski
konuşmalardaki resimler yalnız adıyla görünür. Değişiklik denetim kaydına yazılır." Ayar dizininde "Sohbette resim".

**Koşu ayrıntısı kaydı (KAY, ADR-112):** Kurum bölümünde kart; `GET` / `PUT /settings/run-detail`, yalnız
`analytics.run_detail.settings` iznine (başta kurum sahibi). Kapalıyken yalnız anahtar ve neyin saklandığı. Anahtar
açılınca, kaydetmeden önce: saklama süresi (gün; aralık yanıttaki `retention_min` / `retention_max`), kim görebilir,
"Açmadan önce" uyarısı, kapatınca ne olacağı, sohbet silinse de kaydın süresine kadar kaldığı ve görev koşularının süresi
(`limits.api_run_retention_days`). Kaydet / Vazgeç
değişiklik varken görünür; kaydedince `/tenants/me` yenilenir (sohbet notu). Kurulumda kapalıysa (`features.run_detail`)
kart görünür ve söyler, açılamaz; önceden açılmış kayıt kapatılabilir. Dört durum: iskelet, hata + Tekrar dene, kapalı, açık.

### Ayarlar › Roller ve Gruplar (YT2, ADR-092)
Kaynak Keycloak (kurum realm'i); ekranlar `features/access/`. Her değişiklikte "en geç 5 dakikada etkinleşir" notu
(K5: oturuma belirteç yenilenince, yeni girişte hemen).
- **Roller** (`platform.roles.view`; düzenleme yalnızca `platform.roles.manage`, sahip): liste — sistem rolleri
  (Sahip, Yönetici, Üye) kilitli rozetle, kurum rolleri ad, açıklama, izin sayısı ve atama sayısı ("1 kişi, 1 grup").
  Oluştur / düzenle çekmecesi: anahtar (değişmez), görünen ad, açıklama, izinler modüle göre gruplu onay kutuları,
  aranabilir (Türkçe harf duyarsız); kişinin taşımadığı izin devre dışı ve gerekçeli (K4). Atamalar çekmecesi: rolü
  kişiye ver / al (`platform.users.manage`), rolün verildiği gruplar. Silmede kullanılan rol için sayılar ve ikinci onay
  (K8).
- **Gruplar** (`platform.users.view`; yazma `platform.groups.manage`): **ağaç** (YT3 K4; ad, roller, girintili alt
  gruplar), grup aç, satırda **Alt grup** ("üst grubun rollerini ve erişimini devralır"; yol `üst/ad`, yeniden
  adlandırma / taşıma yok; en alt düzeyde `group_depth_max` — kurumun `/tenants/me` sınırı — gerekçesiyle kapalı),
  sil: ağacın kullanımı sayılarla (üye, rol, alt grup, asistan, koleksiyon, bağlantı, kurulu ajan, ses) ikinci onay;
  grup bir kaynağın tek "Kullananlar" grubuysa silinmez, nedeni ve kaynağa bağlantı yazılı. Grup çekmecesi:
  **Üyeler** (ekle / çıkar; grubun izinlerini taşımayan ve kendi üyeliği için devre dışı, gerekçeli), **Roller**
  (kurum rolleri onay kutusu, tek kaydet; üyesi olduğun grupta kilitli), **SSO kuralı** (`platform.sso.view` görür,
  `platform.sso.groups` + `platform.groups.manage` yazar; YT3 K5): kurallar VEYA, kuraldaki koşullar (öznitelik +
  değer) VE; öznitelik serbest (onaylı grup talebi etikette, `department`, `title` gibi başkaları da), değerde `*`
  joker; "kurallardan birine uyan SSO girişinde gruba girer, hiçbirine uymayan çıkar" notu; kural ve koşul sınırı
  sunucudan. Kurumun canlı SSO'su yoksa alan devre dışı ve nedeni yazılı. Kurumsal giriş kartında Ayarlar › Gruplar
  bağlantısı.
- **Kişinin Erişim sekmesi** (Kullanıcılar › kişi ayrıntısı, `platform.roles.view`): her izin ve kaynağı — doğrudan
  rol, grup üzerinden (grup adıyla) ya da realm'in varsayılan rolü; kapsanan izinde kapsayan izin. **Kaynaklar**
  (YT3): grupları üzerinden açılmış asistan, koleksiyon, kurulu ajan, bağlantı ve ses; kademe (kullanır / görür /
  düzenler / siler) ve "<grup> grubu üzerinden". Herkese açık kaynaklar ve modül izniyle gelen erişim listelenmez.
- **Erişim geçmişi** (EG; Ayarlar › Erişim geçmişi ve kişinin **Geçmiş** sekmesi, `platform.roles.view`): rol ve
  yetki olayları yeniden eskiye, okunur cümleyle ("Ayşe, Mehmet kişisine Asistan tasarımcısı rolünü verdi"), sağda
  "+N izin / −M izin"; **Ayrıntı** kazanılan / kaybedilen izin, grup ve rol adlarını açar. Süzgeç kişi, rol, grup,
  başlangıç tarihi (sayfa içi durum); "Daha fazla" imleçli. Erişim farkı satırında neden (rol verildi, girişte fark,
  kurumsal girişte fark, eşitleme …). Ortak bileşen `components/shared/access-history-list.tsx`, veri
  `lib/access-history/`.
- **Grup seçici** (`components/shared/group-picker.tsx`, bütün kademe alanlarında): kurumun gruplarından seç ya da
  yolu yaz; Ayarlar › Gruplar'da olmayan yol için "grup açılana kadar kimseyi kapsamaz" uyarısı; liste başına sınır
  kurumun `resource_groups_max`'ı (`/tenants/me`).
Dört durum (yükleniyor / boş / hata / dolu), hata kodları Türkçe (`lib/errors.ts`), dar ekranda kart listesi.

### Koruma (1.10.6, KS)
Ana menüde **Koruma** (`/guardrails`; ayarlardan çıktı, eski `/settings?section=security` buraya yönlenir, çapa
korunur). Üstte durum ucu (`GET /guardrails/status`) servis ya da koruma modeli sağlıksız diyorsa uyarı şeridi
("Koruma servisine ulaşılamıyor; istekler denetimsiz geçiyor" / "Koruma modeli yanıt vermiyor; istekler anlamsal
denetimsiz geçiyor", son hata zamanı; `components/shared/guard-health-strip.tsx`, operatör kartıyla ortak). Kurum
anahtarı kapalıysa (`GET /guardrails/status.protection_off`, KYR) en üstte herkese "Koruma kurum genelinde kapalı.
Hiçbir kural uygulanmıyor." şeridi; `platform.guardrails.floor` iznine şeritte **Korumayı aç** (onaysız). Dört sekme,
açık sekme adreste (`?tab=profiles|floor|try|activity`):
- **Profiller:** TanStack Table (ad, kip rozeti İzle / Uygula, "Kurum varsayılanı", kullanan asistan sayısı; sayı
  asistan listesinden rota katmanında birleşir, listeyi göremeyene "—"); dar ekranda kart. Satırda Düzenle (üyede
  Gör), Varsayılan yap, Sil (onaylı; kullanılan profil `guard_profile_in_use`, varsayılan silinmez). "Yeni profil"
  kurumun `guard_profiles_per_tenant` sınırında kapanır ("En fazla {{max}} profil."). **Düzenleyici** (`?profile=<kimlik>|new`,
  react-hook-form + zod): ad, kip (yeni profil izle kipinde), içerik kategorileri ızgarası (kullanıcı mesajı / asistan
  cevabı: Kapalı / İşaretle / Engelle), KVKK varlıkları (Kapalı / Maskele / Engelle), yasak konular (doğal dille ad +
  tanım, taraf, eylem Kapalı / İşaretle / Yönlendir / Engelle; sınır `guard_topics_per_profile`; **Yönlendir** (KYR)
  yalnızca profilde: taraf "Kullanıcı mesajı"na kilitlenir, "Asistana talimat" 10–500 karakter istenir, satırda
  talimat görünür; kayıtlı konu yalnızca talimatlı ve yalnızca kullanıcı mesajındaysa Yönlendir'e geçer), kelime /
  kalıp kuralları (`#` rakam, `?` harf, canlı örnek; sınır `guardrail_rules_per_tenant`), kapsam (doküman parçaları,
  model cevapları), **Engel metinleri** (KYR K1: "Mesaj engellendiğinde gösterilecek metin" `refusal` ve "Cevap
  engellendiğinde gösterilecek metin" `refusal_output`; cevap boşsa mesaj metni, ikisi de boşsa genel engel iletisi;
  sohbette, gömülü pencerede, seste ve dış API'de gösterilir). Tabandaki kural kilit
  simgesi ve "Tabandan" etiketiyle, tabanın altındaki seçenek kapalı; tabandaki konu ve kurallar salt okunur satır.
  Yapışkan alt çubukta "uygulanacak" özeti (uygula kipinde taban ∪ profil, izle kipinde yalnızca taban) ve Kaydet. Sağda
  (dar ekranda altta) **Bu taslağı dene**: kaydetmeden formdaki ayarlarla.
- **Taban:** aynı ızgara (konularda Yönlendir yok); yalnızca `platform.guardrails.floor` (kurum sahibi, izin etiketi
  "Kurum koruma tabanını düzenle ve korumayı tamamen kapat") kaydeder, diğerleri salt okur. Aynı izne ızgaranın üstünde
  **Korumayı tamamen kapat** anahtarı (KYR, `PUT /guardrails/protection`): kapatmak onay diyaloğu ister ("Koruma
  tamamen kapatılsın mı?" → **Korumayı kapat**), açmak istemez; kapatma ve açma denetim kaydına (panelin son
  etkinliklerinde "Koruma kurum genelinde kapatıldı / açıldı").
- **Dene** (yalnızca `platform.guardrails.manage`): profil seçimi, Kullanıcı mesajı / Asistan cevabı, metin (sınır
  `guard_check_max_chars`). Sonuç: Güvenli / Güvenli değil rozeti (izle kipinde "uygulansaydı engellenirdi"), kategori
  kırılımı (kural adı, tür, eşleşme, sonuç rozeti), yönlendirmede "Mesaj engellenmez; asistana şu talimat eklenir:
  <talimat>", maskelenmiş metin ya da engelde tarafa göre ret metni (yoksa "bu taraf için ret metni yazılmamış"), koruma
  modeli durumu (denetlenmedi / kapalı), "Kodu göster" (`POST /v1/guard/check` curl). Metin saklanmaz, loglanmaz,
  sayılmaz. Kurum anahtarı kapalıyken de çalışır (TL K5), üstte "Dene sonucu, koruma açılınca uygulanacak kuralları
  gösterir" uyarısıyla.
- **Etkinlik:** 7 / 30 gün (`?days=`); engellenen, işaretlenen, maskelenen, yönlendirilen (KYR), "uygulansaydı" (izle
  kipi) ve denetlenemeyen toplamları; profil ve kurala göre tablo (dar ekranda kart). Yalnızca sayı. Boşsa profillere
  yönlendiren boş durum. Kurum anahtarı kapalıyken "Koruma kapalıyken sayım yapılmaz." notu.

Üye salt okunur görür (profil Gör, taban salt okunur, Dene yok). Asistan formunun Davranış adımının sonunda **Koruma**
bölümü (rota katmanı `guard` yuvasıyla `GuardProfileField`'ı verir; SAS, ayrı Koruma adımı yok): **Koruma profili**
seçimi ("Kurum varsayılanı (<ad> · <kip>)" = boş, `guard_profile: null`; ardından öteki profiller; sonda **Koruma
kapalı**, KYR: `guard_enabled: false`, profil boşalır, "Bu asistanda profil kuralları uygulanmaz. Kurum tabanı yine
uygulanır."; kartta "Koruma kapalı" rozeti; kurum anahtarı kapalıysa üstte "bu asistanın seçimi şu an etkisiz"),
seçili profilin kip rozeti ve yeni sekmede "Koruma sayfasında düzenle"; altında (koruma açıkken) **Anlamsal denetim**
anahtarı ("Kapalıyken yargıç modeli
çağrılmaz, maliyet oluşmaz; KVKK ve kelime kuralları sürer"). Taban anlamsal kategori zorluyorsa
(`/guardrails/status.floor_semantic`) anahtar kilitli ve açık, altında "Kurum tabanı anlamsal denetim istiyor:
<kategoriler>"; sunucunun `guard_semantic_required` / `guard_profile_not_found` hatası ilgili alana yazılır.

Altında (yalnızca owner/admin) **İnternet erişimi** (ADR-053, ADR-081; kod çalıştırma ve web tarayıcısı aynı kural):
açıklama (yalnızca HTTPS, iç ağ her durumda kapalı, asistanda ayrıca açılmalı, sonraki çalıştırmadan geçerli); **Kural**
seçimi: İzin listesi (varsayılan, "Önerilen") ya da Bütün internet — açık kipe geçişte riski yazan onay penceresi
(okuma onaysız, adres satırıyla veri taşınabilir; yazanlar onaylı; iç ağ kapalı; kayıt), geri dönüş onaysız. Kipe göre
izinli ya da engellenen alan adları listesi (alan adı, not, tarih; satırda Kaldır → onay); boşsa izin listesinde
"Liste boş: hiçbir yere bağlanamaz", açık kipte "Engel yok"; öteki listede saklananların sayısı. Ekleme formu (Alan adı
+ joker örneği, Not) ve **Toplu ekle** penceresi (yapıştırma ya da .txt / .csv, sayaç, sonuçta eklenen ve atlananlar
nedeniyle; IE).
Asistan formunun Yetenekler › Araçlar'ında Kod çalıştırma satırı seçiliyken altında **İnternete çıkabilir** anahtarı; gözden
geçirmede rozet; sürüm farkında ayar olarak görünür.

### Araçlar (1.10.8; ARC)
`/tools` (Entegrasyon › Araçlar, owner/admin; eski `/mcp` adresi arama parametreleriyle buraya yönlenir). Sekmeler:
**Araçlar (N)**, **Hazır sistemler** (`?tab=catalog`) ve **Kurallar**; sağ üstte **Araç ekle**. Liste iki kart: **Bağladıkların**
ve **Yerleşik** (belge araçları, hesapla, kod çalıştırma, internette ara, web tarayıcısı, sunum). Üstte arama (ad, açıklama,
adres, işlem adı) ve tür süzgeci (`?type=catalog|mcp|api|builtin`). Satır: simge ya da logo, ad, tür rozeti (bulutta "Bulut"),
açıklama, durum, kaç asistanın kullandığı (kişinin tanımını görebildiği, arşivde olmayan asistanlar). Yerleşik araçta durum
**Kullanıma açık** / **Kurumda kapalı** / **Kurulumda kapalı**; ayarı okunamayan araçta rozet yok. Satır sağdan **ayrıntı panelini**
açar: durum, kimler kullanabilir, bağlam, açık işlemler (REST API'de bütün uçlar, açılmamış olan "Kapalı"), kullanan
asistanlar ve eylemler; yerleşik araçta nereden açıldığı ve işlemleri.
**Sağlık** (ARC): onaylı bağlantının durumu Çalışıyor / Yavaş / Ulaşılamıyor / Kimlik bilgisi geçersiz / Henüz denenmedi,
altında ölçüm zamanı ve süresi; ucu olmayan API'de "Uç yok", kişisel hesaplı bağlantıda sağlık yerine "Kişisel hesapla
çalışır". Kart başlığında sayılı özet ve **Şimdi denetle** (listedeki kurum hesaplı bağlantıların hepsi); ayrıntı panelinde
nedeni, tek bağlantı için **Şimdi denetle** ve denenmeyen uçların nedeni. Yazan uç denetim için çağrılmaz.
**Araç ekle** sağdan panelde: tür seçimi — **Hazır sistem** (bağlanabilir sistemlerin listesi, bağlı olan işaretli), **MCP
sunucusu** (adres + belirteç), **REST API** — sonra o türün formu; geri düğmesi bir önceki adıma döner.
**Hazır sistemler** göz atma düzeninde: arama, kategori / barındırma (Kurum içi, Bulut) / durum (Bağlı, Bağlanabilir,
Yakında) süzgeci; kart: logo, ad, satıcı · kategori, barındırma rozeti, bağlıysa "Bağlı", bulutta "Veri dışarı çıkar";
ızgaranın başında "Sistemin listede yok mu?" (kendi sunucun, REST API). Önizleme: açıklama, kimlik türü, veri uyarısı,
bağlanırken istenen bilgi, önerilen skill'ler, kurumdaki bağlantı sayısı; **Bağla** o kartın formunu açar (formdan
"Hazır sistemler"e geri). Katalogdaki "kendi MCP sunucusu" kartı listede tekrar edilmez, "Kendi MCP sunucun" seçeneğidir.
**Bağlantı ayrıntısı** (durum rozeti: Onay bekliyor / Onaylandı / Reddedildi + gerekçe; açık işlemler ve onaylı yazma
işlemleri; **İşlemleri düzenle**, **Kimler kullanabilir** (YT3 K9, `connections.manage`: grup seçici; grubu dışındakinin sohbet, görev ve
sesli görüşmesinde araçlar asistana verilmez, API anahtarıyla kullanılmaz; panelde "Kullananlar: …"), Sil). Bağla penceresi: ad, adres (karttaysa sabit), kimlik türü, belirteç (parola alanı;
`basic` kartında e-posta + API anahtarı, örn. Atlassian Cloud), bulutta açık onay kutusu. İşlemler penceresi iki
grup: **Okuma araçları** ve **Onaylı yazma araçları** (uyarı notuyla; yıkıcı araçlar kilitli ve gerekçeli); her
aracın yaklaşık token boyutu ve seçilenlerin toplamı. Bağla ve İşlemler pencerelerinde **Bağlam** alanı (kartın
etiketiyle, örn. Atlassian'da "Site adresi ve varsayılan proje", zorunlu): bağlantıyı kullanan asistanlara verilir.
Asistan formunda seçimi ve sistem başına yazma izni: ③ Yetenekler › Araçlar. Cevap adımlarında "Bağlı
sistemi sorguladı" / "Onayını istedi".

**Kod çalıştırma (H5, ADR-042):** asistan formu ③ Yetenekler › Araçlar › Yerleşik'te "Kod çalıştırma (sandbox)"
satırı (anahtar + kısa açıklama; seçilince ne yaptığı, ağsız / yalıtılmış olduğu, hangi kanallarda çalıştığı); betikli
skill seçili ama satır seçili değilse uyarı. Özetin "Seçilen araçlar"ında "Kod çalıştırma". Sohbette adım "Kod çalıştırdı (python)" — açılınca kod ve
çıktı; cevabın altında **dosya kartları** (ad, boyut, indir). Kod çalıştırması açık asistana eklenen dosyada not
"dosyanın kendisi 24 saat saklanır".

**Şablon olarak dışa aktar (SD):** asistan sayfasının başlığında "Arşivle"nin yanında (owner / admin, arşivde değilken);
yayındaki sürümü (yoksa taslağı) katalog YAML'ı olarak indirir; bildirim neyin dosyaya girmediğini söyler.

**Web tarayıcısı (TA, ADR-078):** ③ Yetenekler › Araçlar › Yerleşik'te "Web tarayıcısı" satırı (anahtar + kısa
açıklama; seçilince ne yaptığı, yazanların onaylı olduğu, giriş gerektiren sitelerin olmadığı). Platform kapalıyken
(`features.browser`) devre dışı, "Kurulumda kapalı" rozeti ve açıklama; açık ve ağ kapalıysa (izin listesi kipinde liste boş) uyarı + Koruma › İnternet erişimi bağlantısı. Özetin
"Seçilen araçlar"ında "Web tarayıcısı". Sohbette adım "mcp:Web tarayıcısı/browser_…"; tıklama ve form onay kartında.

**Sunum hazırla (SM, ADR-108):** ③ Yetenekler › Araçlar › Yerleşik'te "Sunum hazırla" satırı: seçilince
`tools`'a `create_presentation` girer (araç sayısına dahil). Kurulumda sunum motoru kapalıysa
(`/auth/me` › `features.presentations`) satır pasif, "Kurulumda kapalı" rozeti ve not; seçili kalmışsa kapatılabilir. Açıkken Ayarlar › Sunum
şablonları bağlantısı. Kurumda sunum hazırlama kapalıysa (GY 9c; `/tenants/me` › `limits.presentations_allowed`,
`useTenantLimits`) satır yine pasif, "Kurumda kapalı" rozeti ve not; seçim silinmez, kurum açınca geri gelir. Notta `docgen.templates.manage`
izinliye Ayarlar › Sunum şablonları bağlantısı, öbürüne "kurum yöneticisi açınca asistan sunum hazırlar" (izin
sihirbaza `canManagePresentations` propuyla rotadan gelir). Sohbette adım "Sunum hazırladı: “<başlık>”".

**Kurumda sunum hazırlama (GY 9c, ADR-108 GY eki):** Sunum şablonları bölümünün başında tek anahtar; kurumun bütün
asistanlarında ve genel sohbette sunumu açar ya da kapatır (varsayılan açık, K4). Değer `/tenants/me` ›
`limits.presentations_allowed`, yazma `PUT /tenants/me/presentations` (`{allowed, reason?}`); yalnızca
`docgen.templates.manage` değiştirir (K5). react-hook-form + zod: anahtar değişince isteğe bağlı gerekçe (en çok 300,
denetim kaydına) ve Kaydet / Vazgeç; açma ve kapama onaysız (veri binadan çıkmaz); kaydedince `/tenants/me` yenilenir.
Dört durum: iskelet, hata + Tekrar dene, dolu (açık / kapalı açıklaması). Kurulumda sunum motoru kapalıyken pasif,
kurulum notuna bağlı. Her zaman görünen not: "Bu anahtar kodla üretilen dosyaları kapsamaz: kod çalıştırma açık
asistanlar kodla dosya (.pptx dahil) üretebilir; onu kod çalıştırma anahtarı kapatır." (kayıt §23). Şablon listesi
anahtardan bağımsız. Kurum kısıtları özetinde "Asistanlar sunum hazırlayabilir: açık / kapalı".

**Sunum şablonları (SM):** Ayarlar › Kurum'da; dört durum (iskelet; boşta Hisar şablonunun kullanıldığını söyleyen
cümle + "İlk şablonunu yükle"; hata + Tekrar dene; tablo). Sürükle-bırak alanı (.pptx / .potx, boyut ve sayı sınırı
kurumdan, `useTenantLimits`); tür ve boyut ön denetimi istemcide, red nedeni (makro, dış bağlantı, slayt, yerleşim)
hata kutusunda Türkçe (`lib/errors-docgen.ts`). Tablo: şablon, yerleşimler ("12 / 12" ya da eksik yerleşimlerin Türkçe adı), yükleyen, tarih, logo, boyut (dar ekranda gizli), durum (Varsayılan rozeti);
satır işlemleri Varsayılan yap / kaldır, Yeniden adlandır, Logo yükle / değiştir / kaldır (PNG / JPEG), Sil (onaylı).

**Arama kipi (RM):** ② Bilgi tabanı › Belgeleri nasıl kullansın?'da (ATA K1) **Dokümanlarda ara** seçiliyken altında "Arama kipi" kartı (radyo grubu,
`components/ui/radio-group.tsx`; ok tuşlarıyla seçilir): **Model karar versin** (`auto`, "Önerilen" rozeti, AKK K4) —
"Model aramaya kendisi karar verir. Güçlü modelde hızlıdır; küçük modelde aramadan cevap verebilir."; **Her soruda ara**
(`always`) — "Her soruda önce dokümanlarda arar; selamlaşmada da."
Boş sihirbazla kurulan yeni asistan `auto` ile başlar (AKK K2; ön yüzde `NEW_ASSISTANT_RETRIEVAL_MODE`); şablonla
kurulan asistan şablonun kipini alır. Anahtarsız saklı tanımın kipi `always` kalır (ön yüzde tek sabit
`DEFAULT_RETRIEVAL_MODE`, `openapi.json` varsayılanıyla testte eşit): mevcut asistanlar değişmez, göç yok; şablonda ya
da saklı tanımda anahtarı olmayan asistan ve araç seçili değilken tanım bu kipi taşır. Kart açıklaması: "Yeni asistan
“Model karar versin” ile başlar. Küçük modelde “Her soruda ara” daha güvenlidir." Yaşam döngüsü farkında "Arama kipi"
satırı (anahtar yok = `always`). Üçüncü kip "Gerektiğinde ara" (`routed`) kalktı (AHD, ADR-111): eskiden seçilmişse
"Model karar versin" olarak açılır.

**API ve gömülü pencerede yazma (H6, ADR-046):** en az bir sistemde yazma izni açıkken ③ Yetenekler › Araçlar › Bağlı sistemler'in altında "API'de
yazma" seçimi — Kapalı (varsayılan) / Onaylı / Listede otomatik (yazma araçlarından çoklu seçim + uyarı); sürüm
farkında görünür. ⑥ › API ile kullan: `/v1/runs` örneği (senkron, onay döngüsü). ⑥ › Sitene göm: "Yazmaya izin
ver" anahtarı (yalnızca asistanda onaylı yazma açıkken; ziyaretçi kimliği şartı anlatılır), oturum örneklerinde
`user`. Pencerede onay kartı (araç, alanlar, Onayla / Vazgeç) ve üretilen dosya bağlantıları.

**Ajan değerlendirmesi, alt asistan, ortamlar (H7, ADR-047):** Sihirbaz › Değerlendir › Soru seti'nde her sorunun altında
açılır "Ajan beklentileri" (beklenen araçlar + girdi örüntüsü, yasak araçlar, davranış, adım / token sınırı, kayıtlı
yanıtlar); üstte "Bağlı sistemden kaydet" (soru bir kez çalışır, önerilen senaryo düzenleyiciye eklenir; "Okuma
işlemleri gerçek sistemde çalışır." uyarısıyla, DAK; asistan tarayıcı kullanıyorsa ayrıca (alt asistana tarayıcı
verilmez) "Tarayıcı kullanan soruların yanıtını elle yazman gerekir."). Sonuç
ayrıntısında ajan kontrolleri rozet olarak ve adım listesi. Koşu çubuğunda hedef (Taslak / Test vN / Üretim vN)
ve **Tekrar** (1 / 2 / 3 / 5 kez, DG): sonuçta soru başına "2/3" ve "kararsız" rozeti, deneme numarası, ajan
katmanının yakaladığı sorunlar; özet satırında "Kararsız soru". Adaylar'da **Senaryo olarak kaydet** (soru "Bağlı
sistemden kaydet" alanına gelir). Asistan sağlığında **Güvenilirlik** kartı (yeniden denenen model hataları,
nedene göre). Argüman örüntüsünde tip önekleri: `sayı:` `metin:` `dizi:` `nesne:` `mantıksal:` (ör. `sayı:=2`).
③ Yetenekler › **Alt asistanlar** (ATA): "Başka asistana sor" — yayınlanmış, kendisi olmayan asistanlar; ad ve
açıklamada arama (seçili olan aramada da görünür; açılıştaki seçim üstte); seçilince "Ne zaman sorulsun?"; seçim sınırı
kurumdan (`delegates_per_assistant`), dolunca seçilmeyen satırda "Sınır doldu"; sunucunun `delegate_cycle` (iki yönlü
bağ) ve `delegate_invalid` hatası bu bölümde, kayıtta adım buraya döner (döngü önceden tahmin edilmez, K3). Aynı
bölümde "Alt görevler" › **İşi alt görevlere böl** (K2). Yaşam döngüsü
şeridinde "Teste yayınla", test sürümü üretimden farklıysa "Testte: vN" rozeti ve "Üretime al" (kurallar ve
üretime göre fark); Sürümler'de "Testte" rozeti; gömme panelinde ortam seçimi; API sekmesinde `@test` notu. Sohbet
adımında "Asistana sordu: <ad> — “soru”" ve altında alt asistanın adımları (H14: iki seviye). H14 (ADR-054): "Alt
asistanlar" açıklaması (iş verebilir, birden çok asistana aynı anda, yazma onaya gelir, en çok iki seviye); her
seçenekte alt asistanın bilgisi ("Onaylı yazma açık: yazma işlemleri onayına gelir", "Kendi alt asistanları: …").
Onay kartında öneriyi alt asistan yaptıysa "Alt asistan <ad> bunu yapmak istiyor" (gömülü pencerede de).

**Ölçek (H8, ADR-048):** ③ Yetenekler › Bağlı sistemler 6'dan fazla bağlantıda arama kutusu, seçilenler üstte; "asistan
yalnızca ilgili araçları görür" notu. Sohbet adımında "Araç aradı: “…” — N araç bulundu". API anahtarları sayfasında
(owner/admin) **Webhook bildirimleri**: adres + olaylar, sır bir kez (Kopyala, "Kaydettim"), satırda durum rozeti,
son teslim, Deneme gönder / Sırrı yenile / Son teslimler / Sil, askıdaysa Etkinleştir.

**REST API (H11, ADR-051; ARC):** Araç ekle › REST API: ad → temel adres (sonradan değişmez) → kimlik (yok / bearer /
başlıkta ya da sorguda API anahtarı / basic) → **Uçlar**: "Kendim ekleyeceğim" (varsayılan; API uçsuz kaydolur ve ayrıntı
paneli açılır) ya da "OpenAPI belgem var" (adres / dosya / metin → "İşlemleri göster": ad, yöntem + yol, açıklama, sınıf
rozeti Okuma / Yazma · onaylı / Yıkıcı · açılamaz, yalnızca daraltan sınıf seçimi; yıkıcılar seçilmez) → bağlantı bilgisi → Bağla.
**Uç formu** (ayrıntı panelinde "Uç ekle" ya da uç satırı; aynı panelde açılır): yöntem ve yol (yoldaki `{ad}` parametre
olur), Ne yapar? (≥ 40), parametreler (tür, zorunlu, açıklama, denetim için örnek değer), gövde (**JSON**: örnek ya da JSON
Şeması, alanlar çıkarılır ve değerler atılır; düz gövdede **Alan alan**), sınıf, **Asistanlara aç** (onaylı bağlantıda; yazan
uçta kapalı başlar). Yanında asistanın göreceği araç. **cURL'den doldur** metni tarayıcıda okur, sonra siler; anahtar ve
değerler alınmaz. Ucun ne yaptığını değiştiren düzenleme kaydetmeden önce söylenir: uç yeni ad alır ve kapanır; kaydedince
eski ve yeni ad, bağlı kurallar ve uyarılar gösterilir. **Ucu sil** onay ister, bağlı kuralları yazar. Ayrıntı panelinde
onaylıysa **Dene** (okuma işlemi seç, JSON girdi, Çalıştır; yanıtın başı), kimlik yenileme.

**Yönetişim (H9, ADR-049):** Araçlar sayfasında üçüncü sekme **Kurallar** (owner/admin): üstte "yukarıdan aşağı denenir,
ilk eşleşen karar verir; yalnızca daraltır" notu ve "Kural ekle"; sıralı liste (numara, ad, sonuç rozeti — Engelle /
Onay iste / İzin ver (istisna), kapalıysa "Kapalı"; bağlantı / araç; koşul özeti ve kapsam), satırda yukarı / aşağı,
etkin anahtarı, Düzenle, Sil. Boş durumda örnekli açıklama ve "İlk kuralı ekle" (onaylı bağlantı yoksa nedenini
söyler). Düzenleyici pencere: ad → bağlantı → araç (katalogdan ya da "Bütün araçlar") → koşullar (alan önerisi aracın
şemasından, işlem, değer; sayı işlemlerinde sayı denetimi) → sonuç (okuma aracında "Onay iste" kapalı ve nedeni) →
mesaj → kapsam (asistanlar, kanallar) → **Dene** (JSON girdi, kanal, asistan → hangi kural, hangi sonuç). Kaydetmede
şema uyarısı bildirimle. Sohbette engellenen adım "<sistem>: kurum kuralı bu işlemi engelledi · Kural: <ad>: <mesaj>".
Bağımlılık: asistan kartında "N uyarı" rozeti; asistan sayfasının üstünde açılır şerit (sorun, yer — Taslak / Üretim
vN / Test vN / Değerlendirme, "Yeteneklere git" / "Değerlendirmeye git" (Değerlendir adımı) / "Bağlantılara git"); yayın ve üretime alma
penceresinde "Bağımlılık uyarıları" bölümü (engellemez); panelde "Dikkat isteyen asistanlar" kartı (sorun yoksa
görünmez); bağlantı silme, araç kapatma (araç penceresinde bir aracın işareti kalkınca) ve skill silme onayında
"Etkilenecek asistanlar".

**Skill'ler (H4, ADR-045):** kenar çubuğunda Asistanlar grubunda "Skill'ler" (`/skills`, owner/admin). Sayfa
**Hepsi** ile açılır, iki bölüm: üstte **Kurumunun skill'leri**, altta **Hazır skill'ler**; ikisi de ada göre, "Daha fazla
göster" bölüm başına. Arama, kaynak sekmeleri (Hepsi / Kurumun / Platform, sayılarıyla), kategori ve tür listeleri ikisini
birlikte süzer; sonucu olmayan bölüm görünmez. Durum adreste (`?q=&source=&kind=&category=`; Hepsi yazılmaz, eski `?tab=`
çalışır); kaynak değişince kategori sıfırlanır. Kart: kategori simgesi, ad, "kategori · tür", açıklama, dosya sayısı; kurum
skill'inde yayın durumu ve doğrudan **Düzenle**. Kartın geri kalanı önizleme çekmecesini açar: kurum skill'inde üstte
"Düzenle", sonra dosyalar, önerilen bağlantılar, biçimli yönerge. **"Kendi skill'ini yaz"** başlıkta; kurumun hiç skill'i
yokken (süzgeç boş, kaynak Platform değil) bölümün yerinde açıklamasıyla da. Eşleşme yoksa "Süzgeci temizle" (kaynağa
dokunmaz). Düzenleyici (`/skills/new`, `/skills/$slug`): ad → kısa ad
önerisi, tür seçimi (Görev / Biçim, açıklamalı), açıklama ("model bu metne bakıp ne zaman kullanacağına karar
verir"), yönerge (karakter sayacı), ek dosyalar (görevde), yaşam döngüsü şeridi + Yayınla penceresi (istem
enjeksiyonu uyarıları, yayındakine göre fark, sürüm notu), Sürümler (fark + "Bu sürüme dön"), Kullanan asistanlar,
Sil. **Ek dosyalar (DYS):** metin dosyaları sürüklenip bırakılır ya da "Dosya seç" ile çoklu seçilir; "Boş dosya yaz"
elle yazılacak satır açar. Yol addan üretilir (betikler `scripts/`, ötekiler `references/`; Türkçe harf karşılığına,
öteki karakter tireye döner) ve satırda değiştirilir. Satır: boyut, satır sayısı, İçerik, Değiştir (yol korunur), kaldır.
Aynı yol var olan satırın yerine geçer ("Yeni içerikle değişti"). Metin olmayan, UTF-8 olmayan, sayıyı
(`skill_files_max`) ya da toplam boyutu (`skill_total_max_bytes`, sunucuyla aynı sayım) aşan, `SKILL.md` adlı ya da aynı
seçimde ikinci kez aynı yola düşen dosya adı ve nedeniyle reddedilir, ötekiler eklenir. Yönergede adı geçen
`scripts/…` / `references/…` dosyası ekli değilse sarı uyarı çıkar; kaydı engellemez, modele gitmez. İçeriği boş (yalnız boşluk dahil) dosya
kaydedilmez: satırında "Dosya boş, içeriğini ekle ya da kaldır" (içerik kapalıyken de; TPD). Asistan formu ③ Yetenekler › Skill'ler **Görev** ve **Biçim** gruplarında, tek satır; ad, açıklama ve kategoride
arama ("N sonuç", eşleşme yoksa yönlendiren metin); açılıştaki seçili ve bağlantının önerdiği üstte, sonra ada göre
(sıra tıklamayla kaymaz); kategori rozeti; kurum skill'inde "Kurum · vN",
seçili bağlantının önerdiğinde "Önerilen" rozeti; silinmiş skill seçiliyse uyarı + "Seçimden çıkar". Yayın
penceresi skill güncellemelerini listeler ("Skill güncellendi: X v1 → v2"); sohbet adımında "Skill yüklendi: X".

**Kurum talimatı (H1):** Ayarlar › Asistanlar'da, Genel asistan kartının yanında "Kurum talimatı" kartı (owner/admin):
kurumun bütün asistanlarına uygulanan dil / hitap / üslup kuralları. Genel asistanın kendi talimatı
kendi kartındaki "Talimat" alanındadır. **Adımlar:** bağlı sistem adımında girdiler (ör. JQL) tanım listesi olarak,
sonuç özeti ("4 kayıt" / "sonuç boş"); boş sonuç adımlar kapalıyken de küçük notla görünür.

**Araç kullanım sınırları (DYS):** Ayarlar › Asistanlar'da, en altta; `/tenants/me/tool-limits`. İki satır: bir cevapta
toplam araç çağrısı ve aynı aracın çağrısı. Değer, varsayılan, aralık ve düzenleme izni sunucudan. Kartı
`studio.assistants.manage` izni olan görür, `harness.tasks.limits` izni olan değiştirir; yalnız ikinci izni taşıyan özel
rol kartı göremez. Aynı aracın sınırı toplamı geçemez: geçecek değer ve geçirecek "Varsayılana dön" istek gitmeden
satırda söylenir, önce hangi sınırın değişeceği yazar. Operatör sırayı bozmuşsa değer olduğu gibi görünür, kurum yalnız
sırayı düzelten değeri yazar. Rozetler: "Kurum değiştirdi" (yalnız bunda "Varsayılana dön" var) ve "Operatör ayarladı".
Operatör sınırı kaldırmışsa (0) "Sınırsız" yazar, kutu boştur, geçerli sayı yazılınca Kaydet açılır; aralık dışındaki
operatör değerinde satır, kurumun o değere kendisi dönemeyeceğini söyler. Satır `components/shared/limit-row.tsx`
(görev ayarları ve kişi bütçesiyle ortak).

**Onay kartı (ADR-040):** asistan yazma aracını çağırınca cevabın altında kart: "Onayın gerekiyor · <sistem> ›
<araç>", alanlar tanım listesi (uzun değer katlanır), geri sayım, **Onayla** / **Vazgeç**. Karar kullanıcının
iletisi olarak gider ("Onaylıyorum." / "Vazgeçtim, yapma."); kart kilitlenir (Onaylandı ve çalıştırıldı /
Vazgeçildi / Süresi doldu / Sistem tamamlayamadı). Konuşma yeniden açılınca kart durumuyla görünür. Yalnızca
Sohbet ve Playground'ın kayıtlı asistan sohbetinde düğmeli; başka yerde yalnızca okunur.

### Akış (ADR-022)
Tüm sohbet bileşenleri (koleksiyon, asistan formu, playground) akış ucunu kullanır: önce son adım ("Dokümanlarda
aradı…", "Bağlı sistemi sorguladı…"), metin gelmeye başlayınca imleçli "Asistan yazıyor…" balonu, `done` ile
kaynaklar ve ölçü satırı. Hareket azaltma tercihinde imleç yanıp sönmez. Asistan formunun Davranış › Çalışma biçimi
bölümünde "Cevabı yazıldıkça göster (akış)" anahtarı.
Metinden sonra çalışan araç cevabın altında tek satırda görünür (kurumun bekleme ifadesi, "Kod çalıştırıyor…"); yeni
metin gelince ya da araç bitince kalkar. **Kod çalıştırma sırası (CAK):** `queued` olayı `reason: "code"` ile gelince
aynı satırda "Kod çalıştırma sırasındasın (3. sıra). Sıran gelince kendiliğinden başlar."; metin yokken bekleme
etiketinin yerinde. `position: 0` yazıyı kaldırır, çalışan araç görünür. `reason` yoksa ya da tanınmıyorsa asistan
sırasının yazısı. Çalışma panelinde rozet "Sırada · 3. sıra"; koşu başlamış olduğundan süre sayılmaya devam eder.

### Ses Stüdyosu (SES S2, ADR-088)

Kenar menüde "Ses › Ses Stüdyosu" (`/voice`), herkes. İki sekme, magenta ses vurgusuyla (DNA › voice; yalnızca Ses
ekranları):
- **Yazıdan sese:** metin (4000 karakter), altında canlı **okunuş önizlemesi** (Türkçe metin düzeltme; değişen
  parçalar vurgulu, üzerine gelince yazılışı), ses (etiketli), hız, "Türkçe okunuş" anahtarı; "Seslendir" → oynatıcı
  + indir. Ton ayarı modelde yok, ekranda yazılı.
- **Sesten yazıya:** dil, yazım ipucu; mikrofon (tarayıcıda 16 kHz WAV'a çevrilir) ya da dosya; sonuç metin +
  segment zamanları + güven (Whisper'ın segment log-olasılığı). Kelime zamanı ve konuşmacı ayrımı yok (vLLM / S5).
- Her sekmede **"Kodu göster"**: aynı ayarların genel ses API'sindeki curl, Python ve TypeScript karşılığı; modelin
  gerçek adıyla (rol adı değil; ad görülemiyorsa `<model>`), anahtar `FABREON_API_KEY` ortam değişkeninden.
- Durumlar: ses rolü yoksa boş durum (operatör açınca çalışır), yükleniyor iskeleti, hata (Türkçe + tekrar dene).
- Çağrılar portal-api `/api/voice/*` → voice modülü, kullanıcının kısa ömürlü portal anahtarıyla (harcama kuruma).

### Ses sözlüğü (SES S3)

"Ses › Sözlük" (`/voice/lexicon`): iki sekme — **Telaffuz** (yazılış → okunuş, isteğe bağlı harf duyarlılığı, not;
"Dinle" okunuşu o anda seslendirir) ve **Tanınacak kelimeler** (Whisper ipucu). Ekleme formu üstte, liste altta; satırda
düzenle / sil (silmede satır içi onay, odak "Vazgeç"te). Okuma herkes, yazma owner/admin (üye boş durumda "yöneticin
ekleyebilir"). Değişiklik API, stüdyo ve ses ajanında en geç bir dakikada geçerli; ekranda yazılı. Yaygın kısaltma ve
okunuşlar (KDV, POS, Dr., Mah., vb.) merkezi sözlükten gelir (ADR-088 ek, operatör konsolu); kuruma
gösterilmez, kurum aynı yazılışı girerse kendi okunuşu geçerli. Telaffuz sekmesinde ipuçları (model üzerinde
öğrenilenler): harf harf okunacak kısaltma büyük harf ve boşlukla ("E F T"), "c" sesi "dj" ile ("rica" → "ridja"),
okunuşu kaydetmeden önce "Dinle".

### Bekleme ifadeleri (göç 0096)

Asistan araç kullanırken yazı modunda durum satırı, sesli görüşmede ara cümle; seste ayrıca uzun bekleme, kullanıcı
sessiz kalınca ve veda cümleleri. Ortak satır düzenleyicisi (`components/shared/wait-phrases`): tür adı ve ne zaman
kullanıldığı, "Yalnızca ses" ve "Kurumun ifadesi" rozetleri, görünümde "Yazı: …" ve "Ses: “…” · “…”", düzenlemede durum
satırı (araç türlerinde) ve her satıra bir cümle (en çok 10).
- **Operatör konsolu › Katalog › Bekleme ifadeleri** (`/ops/wait-phrases`; platform-operator ve catalog-editor):
  merkezi varsayılanlar, araç türünde durum satırı zorunlu.
- **Ayarlar › Asistanlar › Bekleme ifadeleri** (kurum): varsayılan yer tutucu olarak görünür, boş alan varsayılanı
  kullanır, "Varsayılana dön"; herkes görür, owner/admin değiştirir.
- **Sohbet ve Playground:** araç çalışırken canlı cevabın durum satırı bekleme ifadesinden ("Belgelerde arıyor…"),
  araç bitince son adımın etiketi; gömülü pencerede de aynı satır.
- **Sihirbaz › Ses kanalı:** "Beklerken ara cümle söyle" ve "Sessizlikte sor" anahtarları (varsayılan açık), cümlelerin
  bekleme ifadelerinden geldiği notu; ara cümle açıkken "Ara cümle gecikmesi (sn)" (varsayılan 2, 0–10, 0,5 adım);
  "Sessizlik süresi (sn)" hem sorma hem kapanma için.

### Operatör konsolu › Ses › Merkezi sözlük (ADR-088 ek)

`/ops/voice-lexicon` (platform-operator ve catalog-editor): üstte ipuçları (kurum görmez ve kendi kaydı ezer; önce bir
kurumun sözlüğünde dinle; harf harf kısaltma "E F T"; "c" sesi "dj"; kök çekimli biçimleri de düzeltir), ekleme formu
(yazılış, okunuş, alan; büyük / küçük harf varsayılan açık, kök), altta arama (yazılış ya da okunuş) ve alan süzgeci
ile liste; satırda alan, "Harf duyarlı" ve "Kök" rozetleri, düzenle / sil (satır içi onay). Boş liste ve süzgeçte
sonuç yok durumları ayrı. "Dinle" yok (operatörün kurum bağlamı yok).

### Ses kütüphanesi ve rıza sayfası (SES S4a)

"Ses › Kütüphane" (`/voice/library`): kurum sesleri kart listesi — ad, durum rozeti (Taslak / Rıza bekliyor / Onay
bekliyor / Onaylı / Askıda / Geri çekildi), ses sahibi, durum cümlesi (bağlantının bitişi, örnek süresi, onay / geri
çekme tarihi), izinli API anahtarları. "Yeni ses" formu (ad, ses sahibi, açıklama, izinli anahtarlar — kurumun
anahtarlarından onay kutuları; boşsa bütün anahtarlar, portal üyeleri her zaman) → oluşturunca rıza bağlantısı
penceresi: adres bir kez gösterilir, kopyala, bitiş tarihi; kaybolursa yeni bağlantı (eskisi geçersiz). Onay bekleyen
seste deneme cümlesi + "Dinle" (önizleme) ve "Onayla"; sesi oluşturan yöneticiye düğme yerine "başka bir yönetici
onaylamalı". Askıya al / Sürdür, Geri çek (satır içi onay: "her yerde hemen kapanır, örnek silinir"), Sil (taslak,
rıza bekleyen, geri çekilmiş). Kartta **Kullananlar** (YT3 K9, `voice.library.manage`: grup seçici; grubu
dışındaki bu sesle seslendiremez, sesi kullanan sesli asistanla görüşemez, varsayılan sese düşülmez). Rıza bekleyen
ses varken liste 10 sn'de bir yenilenir. Okuma kullanabildiği sesler, yazma owner/admin.
Stüdyonun ses seçicisinde onaylı kurum sesleri "(kurum sesi)" etiketiyle.

Rıza sayfası (`/voice-consent#<sır>`, GİRİŞSİZ; sır # kısmında, API'ye `X-Voice-Consent` başlığıyla): kurum adı,
"Merhaba <ses sahibi>", üç adım — **Rıza** (sürümlü rıza metni, onay kutusu, Devam) → **Doğrulama** (rastgele cümleyi
sesli oku; duyulan metin, kalan deneme) → **Örnek kayıt** (okunacak düz metin, süre sayacı, kayıttan sonra dinle +
seviye uyarısı: sessiz / bozuk / iyi; en kısa süre dolmadan gönderilmez) → teşekkür. Her adımda "Rıza vermiyorum".

### Ses kanalı (SES S6)

Sihirbazın "Yetenekler" adımında **Sesli görüşme** bölümünde **Ses kanalı** kartı (ATA): açma anahtarı; açıkken ses seçici
(hazır sesler + "(kurum sesi)"; örneksiz "Varsayılan" listede yok, yeni kanalda Duru seçili; ses rolü ya da kayıt
defteri yoksa tek seçenek Duru ve "ayar saklanır" notu — GSS Kabul 4; tanımı `default` olan eski asistan sihirbazda
Duru seçili açılır ve kaydedilince tanıma `duru` yazılır: görüşmede zaten Duru konuşuyordu, ama tanım değiştiği için
kurumda yayın kuralı (`require_eval` / `min_eval_score`) varsa yayın yeniden değerlendirme ister, ADR-043),
"Kullanıcı söze girince asistan
sussun", **Seste düşünme** (RE; asistanın modelinin seviyeleri, varsayılan "Model varsayılanı (Kapalı)", yeni
asistanda da öneri almaz; yardım "Açmak cevabı geciktirir; seste Kapalı önerilir."; model değişince listede olmayan
seçim boşalır; yeteneği olmayan modelde yok), karşılama cümlesi, sessizlikte kapanma (sn), en uzun görüşme (dk), insana
aktarma cümlesi (santrale aktarma telefon kanalıyla). Açıklama: görüşmede asistan işlem yapmaz. Analitik ve araç kurallarında kanal adı "Sesli görüşme".

**Sesli dene:** ses kanalı açık asistanın "Dene ve yayınla" adımında sekme (erişimi olan herkes; yayındaki sürümle).
Yayınlanmamışsa düğme kapalı ve "önce yayınla" cümlesi. "Görüşmeyi başlat" → mikrofon izni (yankı engelleme, gürültü
bastırma açık) → durum satırı (Bağlanıyor… · Konuşabilirsin · Seni dinliyor · Asistan konuşuyor · Görüşme bitti;
`aria-live`), araya girme sayısı, son turun süreleri (Yazıya dökme · Yanıtın ilk parçası · İlk ses, ms), canlı yazı
(kullanıcı sağda, asistan solda; son 40 satır). Hatalar ne yapılacağını söyler: mikrofon izni / mikrofon yok / bilet
süresi doldu (4401) / kurum sınırı dolu (4429) / servis dolu (4503) / bağlantı kesildi. Görüşme metni denetim için
saklanır (S6b), ses saklanmaz.

**Sesli sohbet (Playground, Sohbet):** ses kanalı açık, yayındaki asistanda yazı kutusunda mikrofon düğmesi ("Sesli
konuş"; Sohbet ekranında "Sesli görüşme başlat"; genel asistanda kurum anahtarıyla (GSA), doküman asistanında yok). Basınca sohbetin yerine sesli görünüm; odak
görünüme geçer. Dene'de görüşme hemen başlar; Sohbet ekranında iki adım: önce ortalanmış başlangıç ekranı (dalga simgesi, başlık
"Genel asistanla sesli görüşme" / "<asistan adı> ile sesli görüşme", "Görüşmeyi başlat", "Yazılı sohbete dön", tam saklama
notu alt alta; mikrofon hatası başlığın altında; eski görüşmenin yazısı ya da hatası yok), mikrofon ve bağlantı "Görüşmeyi başlat"ta
(GDS). Görüşmede ortada küre (asistanın
avatarıyla), durum satırı, canlı yazı; "Görüşmeyi bitir", bitince "Yeniden başlat" / "Yazılı sohbete dön". Yazılı turlar
arkada korunur; sesli görüşme sohbete yazılmaz, ses saklanmaz, yayındaki sürümle yapılır (Playground'da kaydedilmemiş
ayarlar sese yansımaz; not satırı söyler). Görüşmenin yazısı denetim için `voice_call_retention_days` saklanır
(S6b). Her iki yolda da başlangıç tıklamadır (tarayıcı sesi kullanıcı hareketi ister). Bağlanırken bitirilen görüşme, mikrofon
izni sonradan verilse de başlamaz. Playground'da sesli görüşmede de çalışma
paneli dolar (canlı adımlar, cevabın kaynakları; voice-agent'ın `hisar-run` sunucu mesajı).

**Konuşma animasyonu (küre):** asistan konuşunca ses rengiyle (magenta) sesinin seviyesine göre nabız atar, kullanıcı
konuşunca birincil renkle onun sesine göre büyür, beklerken nefes alır, bağlanırken kesik çizgili halka döner, bitince
söner. Seviye taşıyıcıdan (mikrofon parçaları, çalan sesin çözümleyicisi; client-js `onLocalAudioLevel` /
`onRemoteAudioLevel`), her karede CSS değişkeninde; React yeniden çizilmez. Azaltılmış harekette küre durur, durum renk
ve yazıyla. Sihirbazın "Sesli dene"sinde de aynı küre (ortada mikrofon simgesi).

### Görüşme sonucu (GS, ADR-100)

- **Sihirbaz › Yetenekler › Sesli görüşme:** ses kanalı açıkken kartın altında **Görüşme sonucu** kartı (K13). "Görüşme sonucunu
  kaydet" anahtarı (varsayılan kapalı), şema adı (kısa ad), alan satırları (ad, tür: tam sayı · seçim · evet / hayır ·
  metin · tarih · tarih ve saat · tutar; açıklama; türe göre kural: en az / en çok, seçenekler, en çok karakter, gün
  aralığı, mesai, para birimi; en çok 20 alan) ve **kayıt koşulu** (seçim, evet / hayır ya da tam sayı alanı + değer;
  yoksa her görüşmede). Kurallar tarayıcıda sunucuyla aynı; sunucunun doğrulama hatası formun altında (K16). Kurumda
  görüşme analizi kapalıysa kartta uyarı (K3). Ses kanalı kapatılınca kart gizlenir, şema tanımda korunur.
- **Görüşme detayı:** sonuç varsa **Görüşme sonucu** bölümü: şema adı ve sürüm, her alan için değer, durum rozeti
  (Kaydedildi · Görüşmede geçmedi · Kural dışı), kural dışında neden (reddedilen değer yok), "transkriptte gör" (metin
  silinmişse gizli).
- **Görüşme listesi:** "Sonuçları indir (CSV)" — asistan süzgeci seçiliyken indirme; değilken pasif ve açıklamalı
  (K12). Biçim portalın tek CSV biçimi.

### Analitik › Sesli görüşmeler (SES S6b; yeniden tasarım 2026-11-10)

Analitik'in bölüm gezintisinden (Ses menüsünde değil). Yalnızca yönetici. `/analytics/calls?range&assistant` (seviye 1):
- **Bu dönem ne oldu?** hedefin (%90) altındaki en zayıf kontrol maddesi → uymayan görüşmeler; hata oranı (≥ %3) ve
  baskın aşama → hatalı görüşmeler; gecikme hedefi (2,5 sn; TL 2026-11-16); olumsuz tonun haftalık seyri.
- Göstergeler: çağrı, ortalama süre ve soru-cevap, hata oranı (aşama kırılımı), kalite puanı.
- **Görüşme hunisi** (başladı → kullanıcı konuştu → cevap aldı → hatasız bitti → olumlu tonla bitti; en büyük düşüş
  amber), **gecikme bütçesi** (yazıya dökme / yanıt üretimi / seslendirme payları, p50 ve p95 — ⓘ ile sade açıklama,
  2,5 sn hedef çizgisi; altında aşama tablosu: sesi yazıya dökme · cevabın ilk parçası · ilk ses · seslendirmenin tamamı
  (beklemeye girmez; yalnızca görüşme başına toplam) · toplam bekleme için ortalama, p50, p95 ve görüşme başına ortalama
  toplam; ilk sesin ve beklemenin görüşme başına toplamı "—", bekleme aşama toplamı değildir — GA),
  **günlük sonuç** (tamamlandı / kullanıcı kapattı / hata), **haftalık ton**, **kalite kontrol listesi** (sıra en
  zayıftan, hedef %90 çizgisi; maddeye tıklayınca uymayanlar), **arama nedenleri** (konu blokları).
- `/analytics/calls/list?range&assistant&check&check_result&errors&sentiment&reason&page&call` (seviye 2–3): süzgeç
  çipleri, madde süzgecinde konu kırılımı; solda liste, sağda seçilen görüşmenin transkripti (Sanal temsilci /
  Kullanıcı, an, sözü kesildi, kanıt cümlesi vurgulu), analizi, kontrol listesi sonucu ve **Konuşma ölçüleri**
  (konuşma: soru-cevap, araya girme, kullanıcı / asistan / sessizlik payı çubuğu; hız: ortalama bekleme hedefe göre,
  aşama payı çubuğu — kırılım varsa bekleme parçalarından, yoksa servis sürelerinden ve etiketiyle; **Servis süreleri**
  tablosu — ortalama, en uzun, bu görüşmedeki toplam; "İlk ses" ile "Seslendirmenin tamamı" (beklemeye girmez) ayrı
  satır; "Bekleme" satırı yalnızca ortalama; eski görüşmede toplam yok; **Bekleme nereye gidiyor**: Pipecat kırılımıyla susmayı bekleme, yazıya dökme, söz sırası kararı, ilk parça, ilk cümleyi
  bekleme, ilk ses, iletim, diğer — cevap başına ortalama ms ve pay, en büyük pay cümlede; sıfır parça gösterilmez,
  eski görüşmede bölüm yok); "Tam sayfa" →
  `/analytics/calls/{id}`. Açmak denetim kaydına yazılır.

Sihirbazın Ses kanalı kartında **Kalite kontrol listesi** (satır başına bir madde, en çok 10) ve karşılama cümlesinin
altında kayıt bilgisi önerisi. Sesli görünümün notu saklama süresini söyler.

### Ses tasarlama (SES)

"Ses › Kütüphane"de iki düğme: **Ses tasarla** ve **Kişinin sesini ekle** (S4a rıza akışı). Ses tasarla: kısa açıklama
(yapay ses, rıza gerekmez), isteğe bağlı "Nasıl bir ses? (deneysel)" kutusu (örnek metinli; altında "model tarife şu
an her zaman uymuyor, dinleyerek seç"), "Aday üret" → 3 aday (her biri seçim düğmesi + oynatıcı; "Yeni adaylar üret"), birini
seçince ad, tını (Kadın / Erkek), açıklama → "Kaydet ve onaya gönder". Kartta "Tasarlanmış ses · Kadın", durum
cümlesi "Tasarlanmış ses; dinleyip onayla"; onay, askı, geri çekme kurum sesleriyle aynı. Yalnızca yönetici.

### Ses doğrulama ve kullanım geçmişi (SES S4b)

"Ses › Doğrulama" (`/voice/detect`): "Bu ses bizde mi üretildi?" — dosya bırakma alanı + "Dosya seç" (WAV, MP3, FLAC,
OGG; en az 2 sn). Sonuç rozeti ve cümlesi: **Kurumunuzda üretildi** (kurumun koduyla eşleşiyor; altında "Süresi yakın
seslendirmeler": zaman, ses, kanal, kim, süre, karakter), **Başka bir kurumda üretildi**, **Filigran var, kurum
okunamadı** (kayıt kısa; daha uzun parça yükle), **Filigran bulunamadı**. İzli payı ve kayıt süresi. Altta sınır
notu: filigran kanıt değil iz; sıkıştırma ve telefon hattından geçer, ağır işlenmiş seste kaybolabilir, 16 bitlik kod
nadiren çakışabilir. Kurum üyesi kullanır.

Kütüphane kartında (yönetici; onay bekleyen, onaylı, askıda, geri çekilmiş ses) "Kullanım geçmişi" açılır: son 50
seslendirme (zaman, kanal, kim, süre, karakter); hiç kullanılmadıysa tek cümle.

### Toplu transkripsiyon (SES S5)

"Ses › Toplu" (`/voice/batches`): iş kartları — ad, durum rozeti (Taslak / Gece bekliyor / Sırada / İşleniyor / Bitti /
Durdu / İptal edildi), açan kişi ve tarih, ilerleme çubuğu ("7 / 10 kayıt işlendi, 1 başarısız"); boş durumda
ne işe yaradığı + "İlk toplu işini oluştur". "Yeni toplu iş" formu: ad, konuşma dili (Türkçe / İngilizce / algıla),
her satıra bir soru (en çok 5), "Gece işle" → oluşturunca işin sayfasına.

İşin sayfası (`/voice/batches/$batchId`, süzgeç adreste: `?sentiment=&topic=`): durum, gece başlama zamanı, durma
nedeni, sorular, ilerleme; taslakta "Kayıt ekle" (çoklu seçim, dosyalar tek tek yüklenir, "3 / 10 kayıt
yükleniyor…") ve "Başlat" (gece işaretliyse "Gece işlenmek üzere başlat"). İşlenirken sayfa 5 sn'de bir yenilenir,
ekran kilitlenmez. Kayıt satırı: dosya, durum, duygu rozeti, süre, özet, konu etiketleri; "Cevaplar ve transkript"
açılır (soru → cevap, zaman damgalı transkript, uzun kayıtta kesme notu). Duygu ve konu süzgeci, "CSV indir", "İptal
et", "Sil" (satır içi onay, odak Vazgeç'te). Okuma kurum üyesi; kayıt ekleme, başlatma, iptal ve silme işi açan ya
da yönetici (arayüz kolaylığı; yetki backend'de).
Geçersiz bağlantıda tek ve aynı açıklama. Mikrofon izni yoksa ne yapılacağı yazılı.

### Kullanım
Dönem seçici, anahtar/model/asistan bazında kırılım, token ve istek grafiği,
CSV dışa aktarma. Veri LiteLLM `/spend/logs`'tan gelir.

### Kullanıcılar
Tablo: e-posta, rol, gruplar, son giriş. Ekleme ve grup atama (admin). Kişi ayrıntısında Özet ve **Erişim** sekmesi
(neden yetkili; yukarıda, Ayarlar › Roller ve Gruplar).
(1.2'de son giriş yok — bkz. docs/09. Kişi kendini çıkaramaz; dar ekranda tablo yerine kart listesi.)
Gruplar asistan, koleksiyon, bağlantı ve ses erişimini belirler (YT3; kişinin Erişim › Kaynaklar'ı).
Pazaryeri kurulu ajanının erişimi yalnızca API'de (`PUT /marketplace/installations/{slug}/access`), portal ekranı yok.

## Tasarım kuralları

1. **Anahtar bir kez gösterilir.** Sonra maskeli. Kullanıcıya açıkça söyle.
2. **Uzun işler engellemez.** Yükleme sonrası durum pollanır, ekran kilitlenmez.
3. **Hata kodu → mesaj.** Eşleme `lib/errors.ts` kayıt defterinde (seçili dile çevrilir), alan mesajları `lib/errors-*.ts`;
   ayrıntıdan ileti kuran kodlar `code → (ayrıntı) => ileti` kaydıyla (`lib/error-details.ts`, alan dosyaları kendi kaydını katar).
   Ham kod gösterilmez.
4. **Boş durumlar yönlendirir.** "Koleksiyon yok" değil, "İlk koleksiyonunu
   oluştur" + buton + ne işe yaradığının bir cümlelik açıklaması.
5. **Doğrulanmış / özel ayrımı görünür.** Rozet ile; sorumluluk sınırını çizer.
6. **Sürükle-bırak akış tasarımcısı YOK.** Gerekçe: ADR-006.
7. **Arayüz dili Türkçe (varsayılan) ve İngilizce** (ADR-023). Metin `t("…")` içinde, Türkçe metin anahtar;
   İngilizcesi `src/locales/en/`. Tarih/sayı seçili dile göre (`tr-TR` / `en-US`), elle `Intl` yazılmaz: biçim
   `lib/format` (`formatNumber`, `formatPercent` — %10 altı 1, üstü 0 ondalık —, `formatSeconds`, `formatClock`,
   `lowerTr`) ve `lib/dates` (`toLocalIsoDate`, `daysBetween`) yardımcılarıyla; indirme `lib/download` (`downloadBlob`,
   CSV için `lib/csv` `downloadCsv`).
8. **Satır içi hata `InlineError`, onay `ConfirmDialog`; hata durumu boş durum gibi görünmez** (DZ5 adım 3).
   `InlineError` (`components/shared/inline-error.tsx`) kodu çeviriyle gösterir, hata yoksa çizmez. `ConfirmDialog`
   istek sürerken kapanmaz, kapanınca mutasyonu sıfırlar. Yan panel `SidePanel` (form iskeleti ya da `plain`).
   Sorgu hatası "kayıt yok" metnine düşmez, ayrı dal alır. Uygulama içi başlık `PageHeader`; giriş / durum sayfaları
   `AuthHeading`.

## Yapılmayacaklar

- LiteLLM admin arayüzünü müşteriye açmak
- Portalda kendi anahtar tablosu tutmak (tek kaynak LiteLLM)
- Görsel ajan akış tasarımcısı

## Kod standardı (ANAYASA §4.1, §4.2 › Kod standardı, ADR-094; DZ2)

Ön yüz kuralları makineyle denetlenir: katman kuralları `src/architecture.test.ts` (kural işlevleri
`src/test/rules/layers.ts`), kod standardı `src/code-standard.test.ts` (`src/test/rules/style.ts`, `structure.ts`).
Tespit `typescript` derleyici API'siyle (`ts.createSourceFile`); dize ve şablon içi sayılmaz. `npx vitest run` ile
koşar (iki dosya yerelde ~2–3 sn).

**Taban listesi (ANAYASA §15).** Bugünkü ihlaller `src/baselines/<kural>.json`'da (`{"dosya": {"öğe": sayı}}`,
anahtarlar sıralı; karşılaştırıcı `src/baselines/check.ts`). Bulunan küme tabanla **tam eşit** olmalı:
- `yeni: …` satırı yeni ihlaldir — kodu düzelt; tabana satır eklemek kuralı görünmez kılmaktır (§1.1 madde 5).
- `eskimiş, tabandan sil: …` satırı giderilmiş ihlaldir — JSON'dan sil (taban yalnızca küçülür; boşalan dosya
  silinir, kural tam yasak olur).
- Her kural ayrıca geçici dizinde ihlalli bir örnekle kırmızıyı ölçer (`src/test/rules/sample.ts`).
- Tabanı boşaltan adımlar ANAYASA §15.32'de (DZ5 adımları).

**İzin listesi** kuralın parçasıdır, taban değildir: girdi gerekçesiyle test dosyasında, kural başına tavanı ADR-094
ekinde; tavanı test denetler. Ekleme ya da tavan büyütme ADR eki + TL onayıyla (§4.2 › İzin listesi).

### Katman kuralları (`architecture.test.ts`)

| Kural | Gerekçe | Taban |
|---|---|---|
| `components/shared` → `@/features`, `@/routes` yasak | §4.1 madde 1: paylaşılan katman özelliğe bağımlı olmaz | yok (tam yasak) |
| İnce rota: `routes/**` (`-<ad>/` bölümleri hariç) en çok `ROUTE_MAX_LINES = 120` satır ve `ROUTE_MAX_HOOKS = 8` hook çağrısı; dosya anahtarlı | §4.1: rota yalnızca özellik bileşenlerini birleştirir | `thick-routes` |
| Ham `fetch` yalnızca `lib/api-client.ts` (dize içindeki kod örneği sayılmaz) | §4.1 madde 4 | yok |
| Tek tuş kısayolu yok: `keydown` dinleyicisinde değiştirici denetimsiz tek karakter (`components/ui` hariç) | §4.1 madde 6, WCAG 2.1.4 | `single-key-shortcuts` |
| Satır içi `queryKey: [` yok (S14); anahtar `<alan>Keys` fabrikasından | sorgu anahtarı tek yerde, geçersiz kılma tutarlı | `inline-query-keys` |
| İzin denetimi yalnızca `can()` / `hasPerm` (ham `includes("platform.…")` yok) | ANAYASA §7.18: izin tek yoldan | `raw-permission-checks` |
| Elle yazılmış API tipi yok: `api.<fiil><{…}>` satır içi tip ya da yerel `interface` / `type T = {` | §4.1 madde 4: tipler `npm run gen:api` ile üretilir | `handwritten-api-types` |
| `react-hooks/exhaustive-deps` bastırması `--` açıklamalı; eslint `linterOptions.reportUnusedDisableDirectives: "error"` | gerekçesiz bastırma kuralı görünmez kılar | `exhaustive-deps` |
| `cn` yalnızca `"cn"` adından içe aktarılır (Vite takma adı yapılandırılmış `createCn`'e yönlendirir) | tek içe aktarma yolu | `cn-imports` |
| Rol adı değişmezine (`"owner"`, `"admin"`, `"member"`) karşılaştırma yalnızca `features/users/roles.ts`'te | ANAYASA §7.18: kod aktörün rol adıyla karar vermez; hedef kaydın rolü veri olarak tek yerde | yok; izin listesi 1 dosya |

### Kod standardı (`code-standard.test.ts`)

| Kural | Gerekçe | Taban |
|---|---|---|
| **S1** keyfi yazı boyutu (`text-[\d`) yok; `components/ui`, `features/landing` hariç | design-dna › Tipografi: boyut tema tokeninden | `s1-text-sizes` |
| **S2** renk değişmezi (`#hex`, `rgb(`, `oklch(`, `hsl(`) yalnızca `index.css`, landing CSS dosyaları, `brand-theme.css`, `app/auth-layout.css` (ADR-090 Ek 5) ve izinli logo (`components/ui` hariç) | renk tema tokeninden; açık / koyu tema tek yerde | `s2-color-literals`; izin listesi `components/shared/fabreon-mark.tsx` (tavan 1) |
| **S3** ham Tailwind paleti (`bg-slate-900`, `text-white` …) yok; `components/ui`, `features/landing` hariç | anlamsal renk tokenleri | `s3-raw-palette` |
| **S4** `role="alert"` yalnızca `components/shared` (satır içi hata `InlineError`) | tek erişilebilir hata bileşeni | `s4-alert-roles` |
| **S5** `@/components/ui/alert-dialog` yalnızca `confirm-dialog`, `@/components/ui/sheet` yalnızca `side-panel` | onay ve panel davranışı tek iskelette | `s5-dialog-imports`; izin listesi (tavan 3): `unsaved-guard`, `components/shared/playground/layout.tsx`, `run-details.tsx` |
| **S6** `Intl`, `toLocaleString` / `toLocaleDateString` …, `"tr-TR"`, `createObjectURL` yalnızca `lib/format|dates|download` | Tasarım kuralı 7: tarih / sayı seçili dile göre, elle `Intl` yazılmaz. Harf katlama (`toLocaleLowerCase` / `toLocaleUpperCase`) kural dışı; sabit `"tr-TR"` sayılır | `s6-format-helpers` |
| **S7** `refetchInterval` / `staleTime` / `setTimeout` / `setInterval` sayı değişmezi almaz (0 hariç) | süreler adlı sabitten | `s7-timing-literals` |
| **S8** `localStorage` / `sessionStorage` yalnızca `lib/storage.ts`, `lib/session-state.ts`; anahtar `STORAGE_KEYS`'ten | anahtar adı tek yerde, çakışmaz | `s8-storage` |
| **S9** durum / etiket / ton haritası `Record<string,` olamaz | anahtar üretilmiş union ya da `as const` kaynağından; eksik durum derleyicide yakalanır. Üretilen kümeye anahtarlı harita `enumMap(xValues)<V>({…})` (`lib/enum-map`, S18); `satisfies Record<…>` yalnızca yerel `as const` kümelerde; serbest (`string`) anahtarlı harita (sunucu kodu, MIME, kısıt adı) `as const` + `lib/lookup` (bilinmeyen anahtar yedeğe düşer), `lookup` yalnızca `string` anahtarda. Satır içi `(…) | null` kümesinde (`*AnyOf0Values`) `enumMap` null satırı istemez ve null ile indekslenemez; form ve seçenek listesi `nonNullValues(xValues)` (tip yüklemli süzgeç, `as` yok); alanın tipi null'ı taşır, boş durum kullanım yerinde derleyicinin zorladığı denetimle (`alan ? MAP[alan] : …`; `MAP[alan!]` / `as` ile arama yok, EN2 K10). Ton tipi `StatusTone` (`status-badge`), izin `hasPerm` / `can` (DZ5 adım 5) | `s9-status-maps` |
| **S10** `status` / `state` / `kind` / `tone` / `role` alanı çıplak `string` olamaz | değer kümesi tipli | `s10-status-fields` |
| **S11** kısıt mesajında sayı gömülmez (otomatik kısım): `t("…")` / zod mesajında "en fazla / en çok / en az <sayı>" yasak, yer tutucu `{{max}}`; `schemas.ts`'te `.max(<sayı>)` taban listeli. `.min(0)` / `.min(1)` ve kısıtla ilgisiz rakamlı metin ("Son 30 gün") kural dışı | ANAYASA §7.10: kısıt yapılandırmadan; anlamsal kısım aşağıdaki inceleme listesinde | `s11-limit-numbers` |
| **S12** tek bileşenli `.tsx` dosyasının ana dışa aktarımı = dosya adının PascalCase'i; çok bileşenli dosya `*-parts.tsx`, `*-sections.tsx`, `*-fields.tsx` | dosya adından bileşen bulunur | `s12-file-components`; §1.1 izinli girdiler (aşağıda) |
| **S13** `features/<x>/` kök adları: `api.ts`, `hooks.ts` ya da `hooks/use-*.ts` (ikisi birden değil), `schemas.ts`, `types.ts`, `components/`; `schema.ts`, `*-schema.ts`, `form.ts` yasak; `components/` altında bileşen olmayan `.ts` yasak (`use-*.ts` hook dosyası hariç) | §4.1 özellik düzeni tek kalıp | `s13-feature-layout` |
| **S15** JSON / katalogdan gelen anahtarlı haritalar `Record<(typeof x)[number], …>` | eksik ya da fazla anahtar `tsc` (strict) ile yakalanır | belge kuralı (test yok; `tsc -b`) |
| **S16** `lib/` ve `components/shared` dışa aktarımı üretim kodunda başka dosyada içe aktarılır (yalnızca testte kullanılan sayılmaz) | ölü kod yok (§4.2.8) | `s16-unused-exports` |
| **S17** kopya blok: normalleştirilmiş 8 satırlık pencere 3 ya da daha çok yerde | üçlü kuralı (§4.2.7); TSX'te öznitelik satırları kısa olduğu için backend'in 6 satırının üstünde | `s17-duplicate-blocks` |
| Veri girişi formu: `<form` öğesi olup `useForm` import etmeyen dosya (alt bileşene `onSubmit=` geçiren sayılmaz) | Yığın › Form: react-hook-form + zod (TL 2026-11-22) | `forms`; izin listesi (tavan 3 dosya + `ActionNote`): `search-panel` (tek alanlı arama), `record-panel` (tek soru alanı), `chat-conversation` (sohbet girişi), `action-edit.tsx` › `ActionNote` (tek alanlı not) |
| `!` yok, güvensiz tip dönüşümü yok (ürün kodu): `@typescript-eslint/no-non-null-assertion` ve tip bilgili (`projectService`) `@typescript-eslint/no-unsafe-type-assertion` `error`; test dosyaları (`*.test.*`, `src/test/**`, `e2e/**`) hariç. ESLint denetler; `code-standard.test.ts` yapılandırmayı `calculateConfigForFile` ile ölçer | boş alan daraltma, erken dönüş ya da `?.` ile ele alınır; değer kümesinde arama `lookup` ile (ADR-094 ek 9) | `frontend/eslint-suppressions.json` (yalnızca güvensiz tip dönüşümü; ESLint toplu bastırma, tam eşitlik, yalnızca küçülür) |
| Saat dilimi değişmezi (`Europe/Istanbul`) ön yüzde yok | saat dilimi kurum / kurulum ayarından | yok (tam yasak) |
| Elle sıralanan tablo: `<table>` / `<Table` + `.sort(` + başlıkta tıklama olup `@tanstack/react-table` import etmeyen dosya | Yığın › Tablo: TanStack Table | `sorted-tables` |

S14 (satır içi `queryKey`) katman tablosunda. S1–S16 numaraları kaynak tanımdan
(`docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md`); S2 logo, S5 playground, S6 harf katlama, S11 ve S12 kalıpları
kaynak tanıma dönüştür (ADR-094 ek 2, ek 3).

**S12 izin girdileri kalktı** (DZ5 adım 11): `voice-chart-parts.tsx` ve karşılama bölümleri `*-sections.tsx` /
`kit-parts.tsx` kaynak ad kalıbında; S12 izin listesi ve YAMA işaretleri yok (ANAYASA §15.34 kapandı).

### Üretilen değer kümesi tüketimi (`enum-maps.test.ts`)

| Kural | Gerekçe | Taban |
|---|---|---|
| **S18a** ekleme denemesi: iki `*.gen.ts`'teki her çok değerli dize birleşimine, tek değerli adlı şemaya ve karşılık gelen `<ad>Values` dizisine bellekte `"zz__"` eklenir; `tsconfig.app.json` ve `tsconfig.test.json` programlarında (test dosyaları dahil) çıkan tanı yalnızca bir `enumMap(…)(rows)` satır argümanında olabilir. Anahtar dosya + kapsayan tanım + tanı kodu | yeni enum değerinin kırabileceği tek yer `enumMap` satırı (ADR-098 ek 3); tespit sözdizimiyle değil tür denetleyicisiyle (`typescript` derleyici API'si), bu yüzden yeni değerde derlemeyi kıran tüketici (`Record`, `satisfies`, `as const` indeksleme, form `z.enum`, dar parametre, elle kopya tip) biçimden bağımsız yakalanır. Yeni değerde derlemeyi kırmayan elle kopya değer listesini (değişmez dizi, ikili üçlü ifade) S18a görmez: değer listeleri `<ad>Values`'tan türetilir (S9 / S18 deseni; EN2 3i), kalan elle kopyalar EN2 › İleride'de kural adayıdır | taban yok (EN2 3a–3g'de boşalıp silindi); her bulgu ihlal |
| **S18b** bekleyen raporu: `enumMap(values)<…>({…})` çağrısında değer kümesinde olmayan satır anahtarı `it.todo("bekleyen: …")`, çıkış 0. Test dosyaları `scan.ts` hariç tutmalarıyla dışarıda; testteki bekleyen satır kaldırma planının iş listesinde | fazla (eski değerin) satırı görünür kalır; teslim kapısında bekleyen 0 ya da planda değer adıyla ve gerekçeyle yazılı (K4) | yok (rapor) |

Deneme iki tam program kurar (≈ `tsc -b` süresi), bu yüzden `code-standard.test.ts`'ten ayrı dosyada, adlı zaman aşımı
sabitiyle koşar. Enum değeri kaldıran plan iş listesini `npm run enum-trial -- --remove <Şema>=<değer>` ile çıkarır
(kural değil, planlayıcı aracı): aynı sunucu kümesinin api ve ops kopyaları birlikte daralır.

### S11 inceleme listesi (reviewer ve denetmen teslim kapısı)

Bir sayının kısıt kaynaklı olup olmadığı anlamsaldır; testle değil incelemede bakılır:
1. Sayı kurumdan kuruma değişebiliyor ya da operatör ayarlıyorsa kısıttır (ANAYASA §7.10 ölçütü): değer
   `useTenantLimits()`'ten gelir, şema fabrikasına (`<ad>SchemaFor(limits)`) parametreyle girer.
2. Doğrulama ve yardım metni sayıyı gömmez: `{{max}}` yer tutucusu, değer çeviri parametresiyle.
3. Kısıt yüklenmeden form gönderilmez ya da sunucu sınırı (422 → `applyServerError`) alanın altında gösterilir.
4. Güvenlik ve ürün sabiti (dosya biçimi sınırı gibi) kısıt değildir: adlandırılmış sabittir ve belgelenir.
5. Arka uçta aynı sınır `limits.toml` anahtarıyla uygulanıyor; ön yüz değeri o anahtarın kopyası değil, ondan okunur.

## Kullanıcı başına hesap (ADR-072, KK2–KK3)

- **Bağlantı formu:** "Kimin hesabıyla çalışsın" (Kurum hesabı / Her kullanıcı kendi hesabı / Karma). Kullanıcı
  kipinde belirteç alanı yok; "OAuth istemci bilgisi (isteğe bağlı)" açılır bölümü (sistem otomatik kaydı
  desteklemiyorsa).
- **Bağlantı listesi:** "Kişisel hesap" / "Karma hesap" rozeti, "N kişi kendi hesabını bağladı", "Hesabımı bağla",
  "Herkesin hesabını kaldır" (onay penceresi). Kullanıcı kipinde "Kimlik bilgisi" yok.
- **Sohbet:** `auth_required` adımında "<Sistem> hesabını bağla" kartı; dönüşte bildirim ("Hesabın bağlandı…"). Dönüş sorgusu
  `account=connected` | `account=error&code=…`; bildirimden sonra sorgudan silinir (`lib/account-link`).
- **Bağlı hesaplarım** (`/accounts`, kullanıcı menüsünden, her rol): bağlantı, durum (Bağlı / Bağlı değil, tarih),
  Bağla / Kaldır. Belirteç ve süresi görünmez.

## Görevler (ADR-073, OT O1–O2; herkes kendi görevleri, yönetici hepsi)

- **Liste** (`/tasks`): ad, asistan, zamanlama (okunur: "Hafta içi 08:30"), durum (Etkin / Durdu + neden), son
  çalışma ve son koşunun rozeti (Sırada / Çalışıyor / Tamamlandı / Başarısız / Onay bekliyor; sürerken 5 sn'de bir
  yenilenir), sahibine "Sonucu gör" (o koşu açık ayrıntı); satırda "Şimdi çalıştır", "Görev geçmişi", "Durdur" /
  "Başlat"; üstte "Görev ekle", "Tümünü durdur" (onay penceresi).
- **Görevin sağlığı:** üst üste hatada satırda ve ayrıntıda "Üst üste n hata; m hata daha olursa görev durur" + son
  hatanın açıklaması. Sınır hataları (`quota_exceeded`, `budget_exceeded`, `user_budget_exceeded`, `context_too_long`)
  kimin neyi değiştireceğini söyler (operatör Kısıtlar, kurum sahibi Analitik › Kullanıcılar, talimatı kısalt).
  Kendiliğinden duran görevde ayrıntının başında neden, son hata ve **Sorunu çözdüm, yeniden dene** (açar, hata
  serisini sıfırlar, hemen çalıştırır). Hata serisi son açılış / düzenlemeden beri sayılır: "Başlat" eski hataları
  sıfırlar.
- **Şimdi çalıştır:** ayrıntıya geçer (`?after=<önceki son koşu>`); Geçmiş'in başında "Görev başlıyor" satırı, yeni koşu
  gelince adres `?run=<id>` olur, koşu açılır ve görünür (yenileyince de açık). 60 sn'de gelmezse bekleme biter, neden
  söylenir (görev durduysa nedeni yukarıda).
- **Form:** ad, yayındaki asistan, talimat, "Ne zaman çalışsın" (hafta içi / her gün / haftada bir / birkaç saatte bir /
  özel cron), e-posta bildirimi. Açıklama: görev oluşturanın hesabıyla çalışır, yalnızca okur.
- **Ayrıntı** (`/tasks/<id>`, e-postadaki bağlantı): bilgi, düzenle / sil, geçmiş (durum, süre, adım sayısı, "Sonucu
  göster", koşu ayrıntısına bağlantı). Boş geçmişte ve süren koşuda 5 sn'de bir yenilenir. Koşunun sonucu Playground
  görünümüyle, yeni bileşen yok: solda sohbetin cevap bileşeni (biçimli metin, özet kartları, atıflar, dosyalar) ve
  onay kartı, yanda Playground'un çalışma paneli (plan, canlı adımlar, kaynaklar). İçerik yalnızca sahibine; başkası
  cevap metnini görür.
- **O2:** menü herkese açık; üye kendi görevlerini görür, yönetici hepsini ("Başka bir kullanıcının" etiketi; düzenle
  yalnızca sahibine, "Tümünü durdur" yalnızca yöneticiye). Formda **Yazma** seçimi: "Yalnızca okur" / "Önerir, yazmaz" /
  "Benim onayımla yazar" (yardım metni kademeyi anlatır).
- **Onayını bekleyenler** (sayfanın başında, sayaçlı; yoksa görünmez): sohbetteki onay kartıyla aynı bileşen — bağlantı ›
  araç, argümanlar, kalan süre (90 dk'dan uzunsa saat), Onayla / Vazgeç. 15 sn'de bir yenilenir.
- **Olayla tetikle** (ayrıntıda, sahibi ya da yönetici): "İmzalı tetiği aç" / "İmza sırrını yenile", yönetici için "Gizli
  adres oluştur", "Tetiği kapat". Adres ve sır yalnızca bir kez, kopyala düğmesiyle; imza biçimi altında.
- **OT O4:** Görevler sayfasında kurum satırı — son 7 günde kendisi yaptığı işlem, **Tam otonomiye izin ver**
  (yalnızca owner), **Tam otonomiyi durdur (n görev)** (yönetici). Görev ayrıntısında hedef kademe (3 ya da 4) şartları,
  kademe 4'te "Kademe 4'te kalma şartları"; **Görev belleği** listesi (sil). Onay kartında **Düzenle** (alanlar
  türüne göre) ve **Not düş**. Asistan sihirbazı › Davranış › **Plan** (plan modu; her kanalda, ses hariç; sohbette plan kartı: maddeler, durum, "n/m tamam", "Zorunlu" rozeti, biten adımın sonucu (kısmen / yapılamadı / senden bilgi gerekiyor; yapılamayan adım üstü çizilmez), özel becerinin kısa adı ve varsayımlar; plan onayı kartında aynı kart ve "zorunlu adım çıkarılamaz" notu; netleştirme turu adımlarda "Netleştirme için n soru sordu" ve soruların önerilen varsayılanlarıyla; Durdur koşuyu keser), Görev belleği ayrı anahtar değil (ADR-086): Davranış › Çalışma biçimi › **Asistan belleği** açıksa görevden çalışınca o görevin önceki koşularındaki notlar (her görev koşusu temiz başlar, AM2).
- **Koşu dökümü (GK):** geçmiş satırında "Adımları göster" (yalnızca görevin sahibi; süren koşuda açık gelir): plan kartı,
  adımlar (alt görevler iç içe), onay kartı, cevap. Koşu sürerken 3 sn'de bir yenilenir, üstte "Çalışıyor: <son adım>".
  Onay bölümünde "Koşuyu aç" (`/tasks/<id>?run=<koşu>`), kenar çubuğunda bekleyen onay sayısı. Görev formunda alan
  "Görevin işi"; asistan seçilince şablonun önerdiği metinle dolar.
- **Görev ayarları** (OT O4 §10, Görevler sayfasında açılır bölüm): Kademe 3 şartları, Kademe 4 şartları, Koruma
  sınırları ve salt okunur Platform (operatör). Her satırda değer, aralık, varsayılan; owner sayı alanı + **Kaydet**
  (aralık dışında kapalı), kurumun koyduğu değerde **Kurum değiştirdi** rozeti ve **Varsayılana dön**; operatörün
  koyduğunda **Operatör ayarladı**. Kademe 3–4'te görev varsa sıkılaşan şartın tetikte indireceği uyarısı.
- **Kendisi yapsın** (OT O3, ayrıntıda, sahibi ya da yönetici; kademe ≥ 2): kapının dört şartı (Kural, Ölçüm, Araç
  başına soru, Kullanıcı kimliği) ✓ / ✗ ve ayrıntısıyla; hepsi tutarsa sahibine not alanı + **Onaya gönder** (indiyse
  **Yeniden iste** ve iniş nedeni). Açıkken "Açık" rozeti ve açıklama. Geçmişte **Kendisi yaptı** rozeti ve araç adları.
  Kural düzenleyicide **Görevde kendisi yapsın** sonucu (yalnızca tek onaylı yazma aracında; kanal "Otonom görev"e
  kilitli). Onay istekleri'nde tür "Görev kendisi yapsın (kademe 3)".
- **Öneriler** (kademe 1): geçmiş satırında "n önerilen yazma işlemi (yapılmadı)" ve araç adları; sahibine **Uygula**
  (görevi bu kez onaylı çalıştırır, işlemler onay kutusuna düşer).

## Bildirim zili

- Üst çubukta, hesap menüsünün yanında; bekleyen varsa sayı (9'dan çoksa "9+"). Liste ("Seni bekleyenler"):
  **kendiliğinden duran görevlerin** (elle durdurulan değil; tıklayınca görev), **onayını bekleyen görev işlemleri** (herkes kendi görevlerinin; görev adı, bağlantı · işlem, ne zamandan beri) ve yöneticiye **başkalarının
  Onay istekleri** (dört göz). Tıklayınca görev koşusu (`/tasks/<id>?run=<koşu>`, kart orada) ya da Onay istekleri.
  Kenar çubuğu sayaçlarıyla aynı sorgular; yeni tablo, okundu kaydı yok — onay verilince madde düşer.
- **Tarayıcı bildirimi:** zilin altında "Tarayıcı bildirimlerini aç" (izin tarayıcının penceresiyle, yalnızca kullanıcı
  isteyince); açık / engelli durumu yazılır. Portal sekmesi açıkken (arka planda da) yeni bekleyen masaüstüne düşer;
  sayfa açılırken var olanlar için bildirim yok, aynı onay bir kez (sekmeler arasında `tag`). Metinde yalnızca ne
  beklediği ve görevin / isteğin adı, içerik yok. Web Push yok: bildirimi tarayıcı üreticisinin sunucusundan geçirir
  (veri binadan çıkar); sekme kapalıyken e-posta bildirimi.

## Asistan arşivi (ADR-074)

- Asistan ayrıntısında "Sil" yerine **"Arşivle"**: onay penceresi etkileri listeler (görevler, alt asistan olarak
  kullananlar, gömme, API çağrıları); süren iş varsa "İptal edip arşivle" kutusu işaretlenmeden düğme kapalı.
- Arşivdeki asistanda uyarı satırı, **"Arşivden çıkar"** ve **"Kalıcı sil"** (YT3: `studio.assistants.delete` ya da
  siler kademesi); engeller pencerede listelenir, onay asistanın adını yazarak; kurumda dört göz açıkken kademeyle
  silme onaya gider. Arşiv düğmeleri düzenler kademesine.
- Listede arşivdekiler gizli; **"Arşivdekileri göster (n)"** ile görünür, kartta "Arşivde" rozeti.

## Bellek (AM5)

Ayarlar › **Belleğim**: bütün asistanlardaki notlar (asistan adıyla), düzelt, sil, tümünü sil, "Asistanlar benim için not tutabilir" anahtarı. Kurum genel asistanı ve genel sohbette kişisel belleği açmışsa "Genel sohbette hatırla" anahtarı (kişi başına, varsayılan kapalı; ana anahtar kapalıyken devre dışı, nedeniyle); her yazım yalnızca değişen alanı gönderir (`{off}` ya da `{off, general_chat}`), öbürü korunur (GY). Asistan sayfasında,
asistan belleği açıksa ve kullanıcı yöneticiyse **Asistan belleği**. Sihirbaz › Davranış › Çalışma biçimi: "Kullanıcı belleği", "Asistan
belleği" (varsayılan kapalı). Sohbette kaydedilen not adım olarak görünür, geri alma Belleğim'den.

