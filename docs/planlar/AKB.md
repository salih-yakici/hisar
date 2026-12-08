# AKB — API kullanım bilgisinin toparlanması

**Durum: sürüm 1 (2026-12-08). TL onayı 2026-12-08: K1 "Modeller › Vektör gömme panelinde (Önerilen)", K2 "Bağlantı yok (Önerilen)", K3 "Evet, kısa maket (Önerilen)"; maket (https://claude.ai/artifact/EsFUZ6oVB6DKhtmELbMp68) sonrası plan "Onaylı (Önerilen)". Yönetici kararı (maket bulgusu): K1 satır metni TL'nin gördüğü maketteki gibi "Arama sonuçları şu modelle sıralanır: <ad>"; plan gövdesindeki eski metnin yerine geçer. Denetmen tasarım kapısı bekliyor.** Dal `claude/akb` (origin/main
@ 690a4c5c, MH main'de). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-08, aynen):**
- "Evet bu yanlış anlaışmaya açık, anahtar oluşturmak basit olsun, oluştrsun geçsin. Altta başlangıç klavuzunda sekmeler
  olsun, ses, asistan vb anahtarın kod kullanım örneklerini gelişmiş paramterelerve versen daha iyi olabilir."
- "ya drirek model kullanım sayfasına koymuşsıun oraya yönlendir"
- "model sayfafında bilgi tabanı da model gibi verilmiş asistan da çok kafa karıştırıcı, ayrıca knowlde altında da api
  kullanımı verilmiş. Aynı bilgi benzer yerlrde başka bilgiler aynı yerde karıştı biraz bence bunu komple toparlamak
  lazım ya"
- Yön kararı: "Her şey kendi yerinde (Önerilen)".

**Neden (ölçüldü):**
- Modeller sayfasında altı kart var. Dördü model: Sohbet, Vektör gömme, Ses tanıma, Seslendirme. İkisi model değil:
  Asistan ve Bilgi tabanı. Bu iki işin API kullanımı zaten kendi sayfasında anlatılıyor:
  - asistan: asistan sayfası › Dene ve yayınla › "API ile kullan";
  - bilgi tabanı: koleksiyon › API sekmesi.

  Aynı bilgi iki yerde, model olmayan iş de model gibi görünüyor.
- Anahtar oluşturuldu penceresindeki "Ne için kullanacaksın?" seçimi, anahtarın yalnızca seçilen hizmete bağlandığı
  izlenimini veriyor. Gerçekte anahtar kurumda açık bütün hizmetlerde çalışır. Pencere bu yüzden genişledi, kayıyor ve
  açılınca üç sorgu atıyor.
- API anahtarları sayfasındaki kılavuz yalnızca Modeller'e yönlendiriyor. Asistanı ya da koleksiyonu API'den kullanmak
  isteyen nereye bakacağını bulamıyor.

**Ne değişir ("her şey kendi yerinde"):**
1. **Modeller sayfası yalnızca modelleri gösterir:** Sohbet, Vektör gömme, Ses tanıma, Seslendirme. Asistan ve Bilgi
   tabanı kartları kalkar. Kalan kartlar, örnekler ve "Gelişmiş parametrelerle" anahtarı aynen kalır.
2. **Asistanın API'si asistan sayfasında, bilgi tabanının API'si koleksiyon sayfasında kalır.** İkisi de değişmez.
3. **API anahtarları sayfası tek başlangıç noktası olur.** Anahtar tablosunun altındaki "Başlangıç kılavuzu" şunları
   içerir:
   - "Her anahtar tüm hizmetlerde çalışır; hizmet başına ayrı anahtar gerekmez." cümlesi ve adres;
   - "Nereden başlamalı?" başlığı altında üç yönlendirme. Kullanıcı yalnızca görme izni olduğu sayfanın yönlendirmesini
     görür:

     | Yönlendirme | Ne söyler |
     |---|---|
     | Modeller | Sohbet, vektör gömme, ses tanıma ve seslendirme; örnekler ve gelişmiş parametreler |
     | Asistanlar | Bir asistanı API'den çağır: asistanı aç › Dene ve yayınla › API ile kullan |
     | Koleksiyonlar | Dokümanlarında ara ya da doküman yükle: koleksiyonu aç › API sekmesi |
4. **Anahtar oluşturuldu penceresi MH öncesindeki gibi sadeleşir.** Anahtar bir kez gösterilir, "Kopyaladım, kapat"
   düğmesi kalır, seçim ve örnek kalkar. Yerine tek satır gelir: "Bu anahtar tüm hizmetlerde çalışır." Bağlantı
   konusu K2'de.
5. **Değişmeyenler:** Playground "Kodu al" ve Ses stüdyosu "Kodu göster" (ekrandaki ayarın kodu). Örneklerin tek kaynağı
   korunur. Kullanılmayan iki örnek üreticisi (asistan sabiti, üç dilli arama örneği) silinir; ölü kod kalmaz.

**Kapsam dışı:** arka uç, API, şema; asistan ve koleksiyon sayfalarının içeriği; Playground ve Ses stüdyosu; Modeller
sayfasının kalan kartları.

**Kararlar (TL):**
- **K1 — Yeniden sıralama modelinin adı nerede görünsün?** Bugün Bilgi tabanı kartında "Sıralama" satırında (MH K3).
  Öneri: Modeller sayfasında **Vektör gömme panelinde tek satır** ("Doküman aramasında sonuçları <ad> yeniden sıralar;
  doğrudan çağrılmaz."). Gerekçe: sıralama modeli bir model, Modeller sayfasına uyar. Ad sayfanın zaten okuduğu
  listeden gelir, izin aynıdır, yeni sorgu gerekmez.
  - Alternatif A: koleksiyonun API sekmesinde tek satır. Eksisi: koleksiyon sayfası model listesini okumuyor; yeni sorgu
    gerekir. Bu sorgu "modelleri görme" izni ister, koleksiyonu görüp bu izni olmayan kullanıcıda satır gizlenir.
  - Alternatif B: ad hiçbir yerde gösterilmez.
- **K2 — Anahtar penceresinde bağlantı olsun mu?** Öneri: **bağlantı yok.** Satır şöyle olur: "Bu anahtar tüm
  hizmetlerde çalışır. Nereden başlayacağın bu sayfadaki Başlangıç kılavuzunda." Gerekçe: pencere zaten API anahtarları
  sayfasında açılıyor; kapanınca kılavuz hemen altında. "Oluştursun geçsin" isteğine en yakın seçenek bu.
  - Alternatif: modelleri görebilene "Kullanım örnekleri" bağlantısı. Modeller sayfasını yeni sekmede açar; pencere
    kapanmadığı için anahtar kaybolmaz (MH S2).
- **K3 — Maket görmek ister misin?** Öneri: **evet, kısa maket (adım 0).** Kod yazılmaz. Maket üç ekranı gösterir:
  - API anahtarları sayfası (tablo, kılavuz, üç yönlendirme);
  - dört kartlı Modeller sayfası;
  - sade anahtar penceresi.

  Gerekçe: şikâyet bilgi düzeninden; yeni düzeni tek bakışta görmek, kod sonrası tura göre ucuz.
  - Alternatif: maketsiz. Değişen yerleşim yalnızca kılavuzdaki üç yönlendirme; öteki ekranlar ya bugünkü ya MH
    öncesindeki biçimine döner.

**Kabul ölçütü:**
- Modeller sayfasında en çok dört kart var (kurumda açık modeller). `?model=assistant` ve `?model=knowledge` paneli
  açmaz, adresten düşer. Kalan kartların panelleri ve örnekleri değişmez.
- K1 kararı uygulanır.
- API anahtarları sayfasında kılavuzda "tüm hizmetlerde çalışır" cümlesi ve adres var. "Nereden başlamalı?" altındaki
  yönlendirmeler izne göre çıkar; hiç izin yoksa bölüm görünmez:

  | Yönlendirme | Gidilen sayfa | Gereken izin |
  |---|---|---|
  | Modeller | `/models` | `platform.catalog.view` |
  | Asistanlar | `/assistants` | `studio.assistants.view` |
  | Koleksiyonlar | `/collections` | `knowledge.collections.view` |
- Anahtar penceresinde başlık, uyarı, anahtar, "tüm hizmetlerde çalışır" satırı (K2'ye göre bağlantı) ve "Kopyaladım,
  kapat" var. Seçim ve kod örneği yok; pencere MH öncesi genişlikte ve kaymıyor. Esc, anahtar gösterilirken pencereyi
  kapatmaz.
- 1440 ve 390 genişlikte yatay kayma yok. Klavyeyle bütün bağlantılara ve düğmelere Tab ile ulaşılır.
- E2E seçicileri değişmez: `api-keys.spec.ts:14` "Başlangıç kılavuzu", `:35` anahtar kod bloğu,
  `i18n.spec.ts:21` "Quick start".

**Adım → sahip:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | (K3 evetse) maket: üç ekran, depo dışı, kod yok | yönetici |
| 1 | Anahtar penceresi sade; seçim bileşeni silinir | frontend-engineer |
| 2 | Modeller sayfasından Asistan ve Bilgi tabanı kartları kalkar; K1 | frontend-engineer |
| 3 | Başlangıç kılavuzu: cümle ve "Nereden başlamalı?" | frontend-engineer |

**Risk:** düşük. Değişiklik yalnızca ön yüzde. Eski `?model=assistant` bağlantısı hata vermez, sayfayı panelsiz açar.
Asistan ve koleksiyon API anlatımı yerinde olduğu için bilgi kaybolmaz.

## Teknik ek

### Bugün (ölçüldü)

**Anahtar penceresi**
- `frontend/src/features/api-keys/components/create-key-dialog.tsx` (192 satır), `ea869c7d` (MH adım 6) ile değişti:
  - `import { KeyUsage } from "./key-usage"` (satır 24);
  - `DialogContent` `className`, `created && canSeeModels` iken `max-h-(--dialog-max-height) overflow-y-auto
    sm:max-w-2xl` (satır 86); MH öncesinde `className` yoktu;
  - `CreatedView` içinde `{canSeeModels && <KeyUsage />}` (satır 186).
- `frontend/src/features/api-keys/components/key-usage.tsx` (90 satır) `KeyUsage`:
  - içerik: `useApiServices()` (üç sorgu), `RadioGroup` "Ne için kullanacaksın?", `ApiExampleTabs`, "Tüm modeller"
    `Link to="/models" search={{ model }} target="_blank"`;
  - `USAGE_ORDER: ServiceId[]` içinde `"assistant"` ve `"knowledge"` var;
  - tek tüketicisi `create-key-dialog.tsx`;
  - testi `key-usage.test.tsx` (129 satır, 6 test).
- `api-keys-panel.tsx`: `canSeeModels` özelliği `CreateKeyDialog`'a geçer. `api-keys-panel.test.tsx` `ApiKeysPanel
  canManage` ile çizer, izin vermez, katalog uçlarını saplamaz.

**Başlangıç kılavuzu**
- `frontend/src/features/api-keys/components/quickstart.tsx` (29 satır) `Quickstart({ canSeeModels })`: başlık,
  "API OpenAI uyumludur; …" cümlesi, `CodeBlock` `base_url`, izinle "Modeller ve örnekler" düğmesi.
- Testi `quickstart.test.tsx` (2 test, `renderRoute`).
- Tüketicisi `routes/_app/api-keys.tsx:39`; aynı dosyada satır 28 `canSeeModels = can(me, "platform.catalog.view")`.
- Sayfa izinleri `frontend/src/app/navigation.ts`:
  - `/collections` için `knowledge.collections.view` (satır 103);
  - `/assistants` için `studio.assistants.view` (satır 108);
  - `/models` için `platform.catalog.view` (satır 134).
- `features/api-keys` `features/auth`'u içe aktaramaz (özellikler birbirini içe aktarmaz); izinleri rota hesaplar.

**Hizmet kataloğu ve Modeller sayfası**
- `frontend/src/lib/models/services.ts` (303 satır):
  - `SERVICE_IDS = ["chat", "embedding", "transcription", "speech", "assistant", "knowledge"]`;
  - `apiServices()` asistan kartını satır 259–279'da kurar (`ASSISTANT_MODEL`, `chatExample(... sources: true)`);
  - bilgi tabanı kartını satır 282–301'de koşulsuz kurar (`SEARCH_ENDPOINT`, `COLLECTION_PLACEHOLDER`,
    `searchExample`, `limitRows(["search_per_minute", "document_max_bytes", "upload_per_hour"])`,
    `reranker: byRole("reranker")?.name`);
  - `ApiService.reranker?` alanı var;
  - gömme `detail` metninde "dokümanlarında aramak için Bilgi tabanı kartına bak" geçiyor;
  - baş yorumunda "Modeller sayfası ve anahtar penceresi" yazıyor.
- `useApiServices` (`lib/models/hooks.ts:40`) tüketicileri: `features/models/components/models-page.tsx:26` ve
  `key-usage.tsx:21`.
- `features/models/components/service-card.tsx:15` `SERVICE_ICONS: Record<ServiceId, LucideIcon>` içinde `assistant:
  BotIcon` ve `knowledge: LibraryIcon` var.
- `service-panel.tsx:98-111`: "Sıralama" bölümü (`service.reranker`). Kullandığı `Trans` anahtarı
  `locales/en/models.json:9`'da.
- `models-page.tsx`: açıklama "Kurumunda açık modeller ve hizmetler; …", liste etiketi "Modeller ve hizmetler".
- `routes/_app/models.tsx:11` `z.enum(SERVICE_IDS).optional().catch(undefined)`; satır 10'daki yorum "anahtar
  penceresinden doğrudan karta gidilir".
- `SERVICE_IDS` ön yüz sabitidir, üretilen değer kümesi değildir. Bu yüzden enum kaldırmadaki üç adım kuralı (ADR-098
  ek 3) uygulanmaz; tüketici önce gelir (adım 1 → 2).
- Testler:
  - `lib/models/services.test.ts`: satır 63–64, 82, 127–132, 135–140, 180–181 asistan / bilgi tabanı beklentileri;
  - `routes/_app/-models/models-page.test.tsx`: satır 77–79'da beş kart, satır 74, 98, 125'te "Modeller ve hizmetler".

**Örnek üreticileri**
- `lib/api-examples/chat.ts:11` `ASSISTANT_MODEL`: tüketicileri `services.ts` ve `chat.test.ts:3,42`. `chatExample`
  `sources` seçeneği Playground'da kullanılır (`components/shared/playground/controls-parts.tsx:87`), kalır.
- `lib/api-examples/knowledge.ts:37` `searchExample`: tüketicileri `services.ts` ve `knowledge.test.ts:28` (bir test).
  `ragExamples` koleksiyon API panelinde kullanılır (`features/collections/components/api-panel.tsx:8`), kalır.
  `ragExamples` JSDoc'u "başlangıç kılavuzu ve koleksiyonun API sekmesi" diyor; kılavuz artık kullanmıyor.
- "Arama başarısız" çevirisi (`locales/en/collections.json:147`) yalnızca `searchExample`'da kullanılıyor.

**Değişmeyen sayfalar**
- Asistan sayfası: `features/assistants/components/wizard/step-try.tsx` "API ile kullan" sekmesi.
- Koleksiyon API paneli: `features/collections/components/api-panel.tsx`.
- Playground ve Ses stüdyosu (`controls-parts.tsx`, `features/voice/components/{tts,stt}-panel.tsx`) katalogdan
  bağımsız; değişmez.

**E2E ve belge**
- E2E: `frontend/e2e/api-keys.spec.ts:14`, `:35`, `:44` ve `i18n.spec.ts:21` seçime ve katalog kartlarına dayanmıyor.
  `frontend/e2e` altında Modeller sayfası senaryosu yok (`git grep -ln "/models\|Modeller" -- frontend/e2e` boş).
- `docs/10-portal-tasarim.md`:
  - › API anahtarları, satır 224–228;
  - › Modeller (MH), satır 230–247 (asistan ve bilgi tabanı kartları, "Sıralama" satırı).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Model örnekleri | `lib/api-examples/*`, `lib/models/services.ts`, `ApiExampleTabs` (MH tek kaynağı) | Aynen. Yalnızca iki kart çıkar; ikinci kopya yok |
| Asistan / koleksiyon API anlatımı | `step-try.tsx` "API ile kullan", `collections/components/api-panel.tsx` | Yerinde kalır. API anahtarları sayfası buralara yönlendirir, içerik kopyalanmaz |
| Yönlendirme bağlantıları | TanStack `Link`, `can()` (`lib/permissions.ts`), `navigation.ts` izinleri | Aynı izin adlarıyla. Rol adı yok (§7.18) |
| Yönlendirme kartı görünümü | `components/shared/browse/browse.tsx::BrowseCard` (Modeller kartları), shadcn `Card`, düz liste | Kılavuzun içinde üç satırlık `ul` ve `Link`, başlık ve tek satır açıklama. Kart ızgarası gerekmiyor; yeni bileşen yok |
| Yeni sekme bağlantısı (K2 alternatifi seçilirse) | silinen `KeyUsage` deseni (MH S2), `ops/components/tools-panel.tsx:75` `sr-only` | Aynı desen: `target="_blank" rel="noopener"`, `sr-only` "(yeni sekmede açılır)" ve görünür "yeni sekmede açılır" (ikisinin çevirisi mevcut) |
| Sıralama satırı (K1 önerisi) | `service-panel.tsx` "Sıralama" bölümü | Bölüm gömme panelinde gösterilir; `reranker` alanı gömme hizmetine taşınır. Yeni sorgu yok |

Yeni bağımlılık yok.

### Etki haritası (§10)

| Ad | Değişiklik | Arama | Tüketici → adım |
|---|---|---|---|
| `KeyUsage` (`key-usage.tsx`) | silinir | `git grep -n "KeyUsage\|key-usage" -- frontend docs ':!docs/planlar' ':!docs/denetim'` | `create-key-dialog.tsx` → adım 1. `key-usage.test.tsx` silinir; yerine `create-key-dialog.test.tsx` → adım 1 |
| `CreateKeyDialog` / `CreatedView` | davranış: seçim yerine satır (K2) | `git grep -n "canSeeModels\|Kopyaladım, kapat" -- frontend/src frontend/e2e` | K2 önerisinde `canSeeModels` kalkar: `api-keys-panel.tsx`, `routes/_app/api-keys.tsx` → adım 1. `api-keys-panel.test.tsx` değişmez. `api-keys.spec.ts:35,44` değişmez |
| `SERVICE_IDS` / `ServiceId` | daralır (`assistant`, `knowledge` çıkar) | `git grep -n "SERVICE_IDS\|ServiceId" -- frontend/src` | `routes/_app/models.tsx`, `service-card.tsx` (`SERVICE_IDS` daraldığı için `SERVICE_ICONS` iki satır kaybeder), `models-page.tsx`, `services.test.ts` → adım 2. `key-usage.tsx` adım 1'de silinmiş olmalı. Rota tipi değiştiği için önce `npx vite build`, sonra `npx tsc -b --noEmit` |
| `apiServices` | davranış: iki kart çıkar; K1 | `git grep -n "apiServices\|useApiServices" -- frontend/src` | `hooks.ts` (imza aynı), `models-page.tsx`, `services.test.ts`, `models-page.test.tsx` → adım 2 |
| `ApiService.reranker` | K1 önerisinde gömme hizmetine taşınır; B'de silinir | `git grep -n "reranker" -- frontend/src ':!frontend/src/lib/api-types.gen.ts' ':!frontend/src/lib/openapi.json'` | `service-panel.tsx`, `services.test.ts` → adım 2 |
| `ASSISTANT_MODEL` (`chat.ts`) | silinir | `git grep -n "ASSISTANT_MODEL" -- frontend/src` | `services.ts` → adım 2. `chat.test.ts` asistan örneği testi değişmez değeri (`"assistant:document-assistant"`) doğrudan yazar; beklenti aynı kalır → adım 2 |
| `searchExample` (`knowledge.ts`) | silinir | `git grep -n "searchExample" -- frontend/src` | `services.ts`, `knowledge.test.ts` (üç dilli arama testi üretici ile birlikte kalkar; `ragExamples` testleri aynen) → adım 2. `ragExamples` JSDoc'u düzelir |
| `Quickstart` | imza: `canSeeModels` yerine `links: { models, assistants, collections }`; davranış: cümle ve yönlendirmeler | `git grep -n "Quickstart\|Başlangıç kılavuzu\|Quick start\|Modeller ve örnekler" -- frontend/src frontend/e2e` | `routes/_app/api-keys.tsx`, `quickstart.test.tsx` → adım 3. `api-keys.spec.ts:14`, `i18n.spec.ts:21` değişmez (başlık aynı) |
| Çeviri anahtarları (kalkan) | adım 1: "Ne için kullanacaksın?", "Örnekler şu an yüklenemedi; Modeller sayfasına bak.", "Tüm modeller", "yeni sekmede açılır" (K2 önerisinde). Adım 2: asistan ve bilgi tabanı kartının başlık / rozet / kullanım / ayrıntı metinleri, "Arama başarısız", "Modeller ve hizmetler", eski sayfa açıklaması, eski gömme ayrıntısı, K1'e göre sıralama `Trans` anahtarı. Adım 3: "Modeller ve örnekler" | Her metin için `git grep -nF '"<metin>"' -- frontend/src ':!frontend/src/locales'`; başka kullanıcısı olan kalır ("Bilgi tabanı" asistan sihirbazında, "Doküman arama" landing'de, "Yıllık izin kaç gün?" `ragExamples`'ta, "Sıralama" `common.json`'da ölçülür) | `locales/en/{api-keys,models,collections}.json` → ilgili adım. `i18n-keys.test.ts` |
| Çeviri anahtarları (eklenen) | adım 1: pencere satırı (K2). Adım 2: yeni sayfa açıklaması, liste etiketi "Modeller", yeni gömme ayrıntısı, K1 satırı. Adım 3: kılavuz cümlesi, "Nereden başlamalı?", üç başlık ve açıklama | — | ilgili adım |
| docs/10 | metin | — | › API anahtarları → adım 1 (pencere) ve adım 3 (kılavuz); › Modeller (MH) → adım 2 |

**Dış yüzey, şema, veri:** üretilen şema, saklanan veri, başka modül ve süreç değişmez, çünkü değişiklik yalnızca ön
yüz bileşenlerinde ve ön yüz sabitinde. Arka uçtaki `reranker` rolü ve `/playground/models` yanıtı aynı kalır.

**Başka sahipli tüketici:** yok. E2E değişmediği için test-engineer adımı yok.

K1 alternatif A seçilirse ek tüketici `features/collections/components/api-panel.tsx` (adım 2, aynı sahip) olur ve
yeni plan sürümünde yazılır.

### Tasarım

**Adım 1 — `CreatedView`**
- Sıra: `DialogHeader` (aynen), anahtar `CodeBlock` (aynen), `<p className="text-label">` satırı, `DialogFooter`
  (aynen).
- Satır K2 önerisinde "Bu anahtar tüm hizmetlerde çalışır. Nereden başlayacağın bu sayfadaki Başlangıç kılavuzunda."
  olur. `replayed` hâlinde de görünür.
- `DialogContent` `className` kalkar.
- K2 önerisinde `canSeeModels` özelliği `CreateKeyDialog`, `ApiKeysPanel` ve rotadan kalkar (artık kullanıcısı yok).
  Alternatifte özellik kalır ve bağlantı yeni sekme deseniyle `/models`'e gider.

**Adım 2 — hizmet kataloğu**
- `SERVICE_IDS = ["chat", "embedding", "transcription", "speech"]`.
- `apiServices()` asistan ve bilgi tabanı bloklarını kaldırır. Sohbet, gömme, ses blokları aynen kalır.
- K1 önerisi: gömme hizmetine `reranker: byRole("reranker")?.name` girer. `service-panel.tsx` "Sıralama" bölümü aynı
  yerde kalır ve metni "Doküman aramasında sonuçları <name>{{name}}</name> yeniden sıralar; doğrudan çağrılmaz." olur.
  K1 B seçilirse alan ve bölüm silinir.
- Gömme `detail` metninin son cümlesi: "Kurumunun bilgi tabanı aynı modeli kullanır; dokümanlarında aramak için
  Koleksiyonlar › koleksiyon › API sekmesine bak."
- `ModelsPage` açıklaması "Kurumunda açık modeller; her birinin API'den kullanımı." olur, liste etiketi "Modeller".
- `SERVICE_ICONS` iki satır kaybeder; `BotIcon` ve `LibraryIcon` içe aktarımları kalkar.
- `routes/_app/models.tsx` yorumu güncellenir. Şema aynı ifade (`z.enum(SERVICE_IDS)`), eski değer `catch` ile düşer.
- `services.ts` baş yorumu ve `RATE_NOTE` dışındaki bilgi tabanı sabitleri (`COLLECTION_PLACEHOLDER`,
  `SEARCH_ENDPOINT`) silinir.
- Boş durum: bugün model yokken de bilgi tabanı kartı çıkıyordu. Artık kurumda model yoksa "Kurumunda açık model yok"
  görünür (doğru davranış). `playground` ve `available` boşken dönen boş liste kuralı aynen kalır.

**Adım 3 — `Quickstart({ links })`**
- `links: { models: boolean; assistants: boolean; collections: boolean }`; rota `can(me, …)` ile üç izni hesaplar.
- İçerik sırası:
  - başlık "Başlangıç kılavuzu";
  - "API OpenAI uyumludur; …" cümlesi;
  - "Her anahtar tüm hizmetlerde çalışır; hizmet başına ayrı anahtar gerekmez.";
  - `base_url` `CodeBlock`;
  - en az bir izin varsa `h3` "Nereden başlamalı?" ve `ul`. Her `li` içinde `Link` başlığı ve altında
    `text-muted-foreground` tek satır açıklama (metinler Sayfa 1 tablosu). Hedefler `/models`, `/assistants`,
    `/collections`; aynı sekme (sayfada gösterilen gizli değer yok).
- Düzen: 1440'ta üç sütun (`sm:grid-cols-3`), 390'da alt alta.

**Dört durum:** pencere ve kılavuzda veri sorgusu kalmaz; `KeyUsage`'ın üç sorgusu kalkar. Modeller sayfasının dört
durumu aynen kalır (testler değişmez, yalnızca kart sayısı ve etiket).

**Yama değildir, çünkü:**
- model olmayan iki kart katalogdan kaldırılıyor;
- bilgi, sahibi olan sayfada tek yerde kalıyor;
- pencere MH öncesindeki bilinen biçimine dönüyor;
- yeni mekanizma ya da kopya yok.

### Adımlar (adım başı commit)

Kapı komutları her adımda (`frontend-gates`):
- `npx vitest run src/features/api-keys src/features/models src/routes/_app/-models src/lib/models src/lib/api-examples
  src/i18n-keys.test.ts src/architecture.test.ts src/code-standard.test.ts`;
- `npx tsc -b --noEmit` (adım 2'de önce `npx vite build`);
- `npm run lint`;
- `npx prettier --check src e2e`.

0. **(K3 evetse) Maket** — yönetici. Üç ekran, 1440 ve 390, depo dışı, kod yok:
   - API anahtarları sayfası: tablo, kılavuz, üç yönlendirme;
   - Modeller sayfası: dört kart;
   - sade anahtar penceresi.

   TL yorumu davranış değiştirirse (C) yeni plan sürümü.
1. **Anahtar penceresi sade** — frontend-engineer.
   - Dosyalar:
     - `create-key-dialog.tsx`;
     - `key-usage.tsx` ve `key-usage.test.tsx` silinir;
     - yeni `create-key-dialog.test.tsx`;
     - K2'ye göre `api-keys-panel.tsx` ve `routes/_app/api-keys.tsx`;
     - `locales/en/api-keys.json`;
     - `docs/10` › API anahtarları (pencere cümlesi).
   - Test (rota, `renderRoute`, `key-usage.test.tsx` saplama deseni):
     - anahtar `pre[aria-label="API anahtarı"] code` içinde;
     - satır metni görünür;
     - `radiogroup` ve `pre[aria-label="Terminal"]` yok;
     - "Kopyaladım, kapat" var;
     - `replayed` hâlinde satır ve "Tamam" düğmesi var;
     - Esc kapatmaz;
     - K2 alternatifinde ayrıca bağlantının `href="/models"` ve `target="_blank"` olması ve izinsizken bağlantı
       olmaması.
   - `api-keys-panel.test.tsx` değişmeden geçer.
2. **Modeller yalnızca modeller** — frontend-engineer.
   - Dosyalar:
     - `lib/models/services.ts`, `features/models/components/{service-card,service-panel,models-page}.tsx`;
     - `routes/_app/models.tsx`;
     - `lib/api-examples/{chat,knowledge}.ts`;
     - testler `lib/models/services.test.ts`, `routes/_app/-models/models-page.test.tsx`,
       `lib/api-examples/{chat,knowledge}.test.ts`;
     - `locales/en/{models,collections}.json`;
     - `docs/10` › Modeller (MH).
   - Test:
     - `services.test.ts`: kimlik listeleri `["chat", "embedding", "transcription", "speech"]`, yerelde `["chat",
       "embedding"]`; model yokken boş liste; K1'e göre `reranker` gömmede (rol varken adı var, yokken yok); asistan
       ve bilgi tabanı beklentileri kalkar;
     - `models-page.test.tsx`: üç kart (Sohbet, Vektör gömme, Seslendirme); liste etiketi "Modeller"; yeni test
       "`?model=knowledge` paneli açmaz, adresten düşer"; K1 önerisinde `?model=embedding` panelinde sıralama satırı;
     - `chat.test.ts`: asistan örneği değişmez değerle, beklentiler aynı;
     - `knowledge.test.ts`: `ragExamples` testleri aynen.
3. **Başlangıç kılavuzu tek başlangıç noktası** — frontend-engineer.
   - Dosyalar: `quickstart.tsx`, `quickstart.test.tsx`, `routes/_app/api-keys.tsx`, `locales/en/api-keys.json`,
     `docs/10` › API anahtarları (kılavuz).
   - Test:
     - üç izinle cümle, adres ve üç bağlantı (`/models`, `/assistants`, `/collections`);
     - yalnızca `platform.api_keys.view` ile cümle ve adres var, "Nereden başlamalı?" yok;
     - tek izinle (ör. `knowledge.collections.view`) yalnızca Koleksiyonlar.

**Görsel doğrulama** (adım 3 sonunda, tarayıcıda): 1440 ve 390 genişlik.
- Ekranlar: API anahtarları sayfası (yönetici ve yalnızca görüntüleyen), anahtar penceresi, Modeller sayfası ve gömme
  paneli.
- Klavye: Tab sırası ve odak halkası.
- Ekran görüntüleri teslim raporuna girer.

### Anayasa / ADR etkisi

Yok.

### Doğrulama

- Teslim kapısından önce `frontend-gates` tam listesi bir kez koşulur (`npx vitest run` dahil). E2E koşulmaz (TL
  istemedi).
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına koşulur, çıkış kodu 0 olmalı.
- İnceleme `reviewer`, hat sonunda; teslim kapısı `auditor`.

### İzleme

| İstek | Madde |
|---|---|
| "anahtar oluşturmak basit olsun, oluştursun geçsin" | Ne değişir 4; K2; adım 1 |
| "direkt model kullanım sayfasına koymuşsun oraya yönlendir" | Ne değişir 3 (Modeller yönlendirmesi); adım 3 |
| "model sayfasında bilgi tabanı da model gibi verilmiş, asistan da çok kafa karıştırıcı" | Ne değişir 1; adım 2 |
| "knowledge altında da API kullanımı verilmiş" (aynı bilgi iki yerde) | Ne değişir 2 (koleksiyon sayfası tek yer); `searchExample` silinir; adım 2 |
| "komple toparlamak lazım"; yön "Her şey kendi yerinde (Önerilen)" | Ne değişir 1–3; adım 2, 3 |
| Yönetici özeti: "tüm hizmetlerde çalışır" bilgisi, izinlere göre yönlendirme, Playground / Ses stüdyosu değişmez, tek kaynak | Ne değişir 3–5; Tasarım; kabul ölçütü |
| Yönetici: yeniden sıralama satırı için TL sorusu; maket önerisi | K1, K3; adım 0 |

### Sürüm geçmişi

- **Sürüm 1 (2026-12-08):** ilk sürüm. Commit'siz taslak iki kez daraltılıp genişletildi: önce kılavuza sekmeli örnek,
  sonra yalnızca pencere ve Modeller'e yönlendirme, en son "her şey kendi yerinde". Bunlar sürüm sayılmadı, çünkü
  hiçbiri TL'ye sunulmadı ve commit'lenmedi.
