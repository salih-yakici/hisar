# AKB — API kullanım bilgisinin toparlanması

**Durum: sürüm 2 (2026-12-08). TL onayı 2026-12-08 (sürüm 1 kararları + sürüm 2'de bulgu 1 "Yönetme iznine bağla",
bulgu 2 "Asistanlar yönlendirmesinde bir satır"); denetmen 2. tur bekliyor.** Sürüm 1 @ ad34e555 ŞARTLI UYGUN
(`docs/denetim/2026-12-08-akb-tasarim.md`); üç bulgu (§ "Şart → madde (sürüm 1 kaydı)") işlendi. Dal `claude/akb`
(origin/main @ 690a4c5c, MH main'de). Maket: https://claude.ai/artifact/EsFUZ6oVB6DKhtmELbMp68. Sürüm geçmişi sonda.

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
1. **Modeller sayfası yalnızca modelleri gösterir:** Sohbet, Vektör gömme, Ses tanıma, Seslendirme.
   - Asistan ve Bilgi tabanı kartları kalkar.
   - Kalan kartlar, örnekler ve "Gelişmiş parametrelerle" anahtarı aynen kalır.
   - Yeniden sıralama modelinin adı Vektör gömme panelinde tek satır olarak görünür: "Arama sonuçları şu modelle
     sıralanır: <ad>" (K1).
2. **Asistanın API'si asistan sayfasında, bilgi tabanının API'si koleksiyon sayfasında kalır.** İkisi de değişmez.
3. **API anahtarları sayfası tek başlangıç noktası olur.** Anahtar tablosunun altındaki "Başlangıç kılavuzu" şunları
   içerir:
   - "Her anahtar tüm hizmetlerde çalışır; hizmet başına ayrı anahtar gerekmez." cümlesi ve adres;
   - "Nereden başlamalı?" başlığı altında üç yönlendirme. Her yönlendirme yalnızca gittiği yeri görebilen kullanıcıya
     çıkar:

     | Yönlendirme | Ne söyler | Kime görünür |
     |---|---|---|
     | Modeller | Sohbet, vektör gömme, ses tanıma ve seslendirme; örnekler ve gelişmiş parametreler. | Modelleri görebilen |
     | Asistanlar | Kendi asistanın: asistanı aç › Dene ve yayınla › API ile kullan. Yerleşik doküman asistanı için model: `assistant:document-assistant`. | Asistanları görebilen |
     | Koleksiyonlar | Dokümanlarında ara ya da doküman yükle: koleksiyonu aç › API sekmesi. | Koleksiyonları yönetebilen; API sekmesi yalnızca ona görünüyor (B1) |
4. **Anahtar oluşturuldu penceresi MH öncesindeki gibi sadeleşir.**
   - Anahtar bir kez gösterilir; "Kopyaladım, kapat" düğmesi kalır.
   - Seçim ve örnek kalkar.
   - Yerine tek satır gelir: "Bu anahtar tüm hizmetlerde çalışır. Nereden başlayacağın bu sayfadaki Başlangıç
     kılavuzunda." Bağlantı yok (K2).
5. **Değişmeyenler:** Playground "Kodu al" ve Ses stüdyosu "Kodu göster" (ekrandaki ayarın kodu). Örneklerin tek kaynağı
   korunur. Kullanılmayan üç dilli arama örneği silinir; ölü kod kalmaz.

**Kapsam dışı:** arka uç, API, şema; asistan ve koleksiyon sayfalarının içeriği; Playground ve Ses stüdyosu; Modeller
sayfasının kalan kartları.

**TL kararları:**

| No | Konu | Karar |
|---|---|---|
| K1 | Yeniden sıralama modelinin adı | "Modeller › Vektör gömme panelinde (Önerilen)". Metin maketteki gibi: "Sıralama" başlığı altında "Arama sonuçları şu modelle sıralanır: <ad>". (Reddedilen: koleksiyon API sekmesinde satır; hiç gösterilmemesi) |
| K2 | Anahtar penceresinde bağlantı | "Bağlantı yok (Önerilen)"; satır kılavuza işaret eder. (Reddedilen: Modeller'e yeni sekmede "Kullanım örnekleri") |
| K3 | Maket | "Evet, kısa maket (Önerilen)"; maket gösterildi (adım 0 tamam), ardından plan "Onaylı (Önerilen)" |
| B1 | Koleksiyonlar yönlendirmesinin izni (denetmen bulgusu 1) | "Yönetme iznine bağla (Önerilen)": `knowledge.collections.manage`. Bu izin API sekmesinin görünme koşuluyla aynıdır. Gömme panelindeki cümle de buna göre: "koleksiyonları yönetiyorsan …". (Reddedilen: görme izni + sekmeyi görmeyene uygun metin) |
| B2 | Yerleşik doküman asistanının API bilgisi (denetmen bulgusu 2) | "Asistanlar yönlendirmesinde bir satır (Önerilen)". (Reddedilen: kaybı kabul etmek, yani bilginin yalnızca docs/03'te kalması; koleksiyon API paneline örnek eklemek) |

**Kabul ölçütü:**
- **Modeller sayfası:**
  - en çok dört kart var (kurumda açık modeller);
  - `?model=assistant` ve `?model=knowledge` paneli açmaz, adresten düşer;
  - kalan kartların panelleri ve örnekleri değişmez;
  - sıralama modeli rolü açıksa Vektör gömme panelinde "Arama sonuçları şu modelle sıralanır: <ad>" satırı var;
  - gömme açıklaması koleksiyon API sekmesine "koleksiyonları yönetiyorsan" koşuluyla işaret eder.
- **API anahtarları sayfası:** kılavuzda "tüm hizmetlerde çalışır" cümlesi ve adres var. "Nereden başlamalı?"
  altındaki yönlendirmeler izne göre çıkar; hiç izin yoksa bölüm görünmez:

  | Yönlendirme | Gidilen sayfa | Gereken izin |
  |---|---|---|
  | Modeller | `/models` | `platform.catalog.view` |
  | Asistanlar | `/assistants` | `studio.assistants.view` |
  | Koleksiyonlar | `/collections` | `knowledge.collections.manage` (API sekmesinin koşulu) |

  Koleksiyonları görebilen ama yönetemeyen kullanıcı Koleksiyonlar yönlendirmesini görmez. Asistanlar yönlendirmesi
  yerleşik doküman asistanının model adını (`assistant:document-assistant`) taşır.
- **Anahtar penceresi:**
  - başlık, uyarı, anahtar, K2 satırı ve "Kopyaladım, kapat" var;
  - bağlantı, seçim ve kod örneği yok;
  - pencere MH öncesi genişlikte ve kaymıyor;
  - Esc, anahtar gösterilirken pencereyi kapatmaz.
- **Görünüm ve klavye:** 1440 ve 390 genişlikte yatay kayma yok. Klavyeyle bütün bağlantılara ve düğmelere Tab ile
  ulaşılır.
- **E2E seçicileri değişmez:** `api-keys.spec.ts:14` "Başlangıç kılavuzu", `:35` anahtar kod bloğu, `i18n.spec.ts:21`
  "Quick start".

**Adım → sahip:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | Maket (tamamlandı, TL gördü) | yönetici |
| 1 | Anahtar penceresi sade; seçim bileşeni silinir | frontend-engineer |
| 2 | Modeller sayfasından Asistan ve Bilgi tabanı kartları kalkar; sıralama satırı gömme paneline | frontend-engineer |
| 3 | Başlangıç kılavuzu: cümle ve "Nereden başlamalı?" | frontend-engineer |

**Risk:** düşük.
- Değişiklik yalnızca ön yüzde.
- Eski `?model=assistant` bağlantısı hata vermez, sayfayı panelsiz açar.
- Bilgi kaybı değerlendirmesi:
  - Kurum asistanlarının ve koleksiyonların API anlatımı kendi sayfasında kalır.
  - Yerleşik doküman asistanının API'den çağrılma bilgisi bugün yalnızca silinecek Asistan kartında. Bu bilgi Asistanlar
    yönlendirmesine taşınır (B2), yani asistanları görme izni olmayan kullanıcı onu portalda görmez; docs/03'te kalır.
  - Asistan kartındaki "API anahtarıyla gelen istekler yalnızca erişim grubu olmayan koleksiyonlarda arar" notunun
    karşılığı koleksiyon API panelinde zaten var ("API anahtarları gruplu koleksiyonu göremez").
  - Bilgi tabanı kartındaki kısıt değerleri Kurum özetinde görünmeye devam eder (`tenant-summary.tsx:52`).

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
- `api-keys-panel.tsx`: `canSeeModels` özelliğini `CreateKeyDialog`'a geçirir. `api-keys-panel.test.tsx` `ApiKeysPanel
  canManage` ile çizer, izin vermez, katalog uçlarını saplamaz.

**Başlangıç kılavuzu**
- `frontend/src/features/api-keys/components/quickstart.tsx` (29 satır) `Quickstart({ canSeeModels })`: başlık,
  "API OpenAI uyumludur; …" cümlesi, `CodeBlock` `base_url`, izinle "Modeller ve örnekler" düğmesi.
- Testi `quickstart.test.tsx` (2 test, `renderRoute`).
- Tüketicisi `routes/_app/api-keys.tsx:39`; aynı dosyada satır 28 `canSeeModels = can(me, "platform.catalog.view")`.
- Sayfa izinleri `frontend/src/app/navigation.ts` (tip `Perm`, `@/lib/permissions`):
  - `/collections` için `knowledge.collections.view` (satır 103);
  - `/assistants` için `studio.assistants.view` (satır 108);
  - `/models` için `platform.catalog.view` (satır 134).
- Koleksiyon API sekmesi (denetmen ölçümü, sürüm 1 kaydı bulgu 1):
  - `features/collections/components/collection-detail.tsx:155` `{level.changeAccess && <TabsTrigger value="api">`;
  - `features/collections/access.ts:13` `changeAccess: c.view_groups != null`;
  - arka uçta `view_groups` yalnızca `principal.can(Perm.COLLECTIONS_MANAGE)` iken dolu
    (`backend/modules/knowledge/contract/records.py:144-146`, `backend/apps/portal_api/api/knowledge/collections.py:38-39`).

  Sonuç: API sekmesini yalnızca `knowledge.collections.manage` sahibi görür.
- Asistan "API ile kullan" sekmesi yönetme izni olmayana da görünüyor (`step-try.tsx:66-70`, denetmen ölçümü).
- `features/api-keys` `features/auth`'u içe aktaramaz (özellikler birbirini içe aktarmaz); izinleri rota hesaplar.

**Hizmet kataloğu ve Modeller sayfası**
- `frontend/src/lib/models/services.ts` (303 satır):
  - `SERVICE_IDS = ["chat", "embedding", "transcription", "speech", "assistant", "knowledge"]`;
  - asistan kartı satır 259–279: `ASSISTANT_MODEL`, `chatExample(... sources: true)` ve "Yerleşik doküman asistanı …
    Kendi asistanın için model alanına assistant:<kısa ad> yaz …" metni;
  - bilgi tabanı kartı satır 282–301, koşulsuz: `SEARCH_ENDPOINT`, `COLLECTION_PLACEHOLDER`, `searchExample`,
    `limitRows(["search_per_minute", "document_max_bytes", "upload_per_hour"])`, `reranker: byRole("reranker")?.name`;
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
- `routes/_app/models.tsx`:
  - satır 11: `z.enum(SERVICE_IDS).optional().catch(undefined)`;
  - satır 10'daki yorum: "anahtar penceresinden doğrudan karta gidilir".
  - Denetmen ölçümüne göre (router-core 1.171.34, `Transitioner.js:28-41`) geçersiz değer adresten düşer:
    `/models?model=knowledge` kanonik adresi `/models` olur.
- `SERVICE_IDS` ön yüz sabitidir, üretilen değer kümesi değildir. Bu yüzden enum kaldırmadaki üç adım kuralı (ADR-098
  ek 3) uygulanmaz; tüketici önce gelir (adım 1 → 2).
- Testler:
  - `lib/models/services.test.ts`: satır 63–64, 82, 127–132, 135–140, 180–181 asistan / bilgi tabanı beklentileri;
  - `routes/_app/-models/models-page.test.tsx`: satır 77–79'da beş kart, satır 74, 98, 125'te "Modeller ve hizmetler";
    satır 122'deki `?model=xyz` testi adresten düşmeyi denetlemiyor.

**Örnek üreticileri**
- `lib/api-examples/chat.ts:11` `ASSISTANT_MODEL = "assistant:document-assistant"`: tüketicileri `services.ts` ve
  `chat.test.ts:3,42`. `chatExample` `sources` seçeneği Playground'da kullanılır
  (`components/shared/playground/controls-parts.tsx:87`), kalır.
- `lib/api-examples/knowledge.ts:37` `searchExample`: tüketicileri `services.ts` ve `knowledge.test.ts:28` (bir test).
  - `ragExamples` koleksiyon API panelinde kullanılır (`features/collections/components/api-panel.tsx:8`), kalır.
  - `ragExamples` JSDoc'u "başlangıç kılavuzu ve koleksiyonun API sekmesi" diyor; kılavuz artık kullanmıyor.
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
| Yerleşik asistanın model adı | `lib/api-examples/chat.ts::ASSISTANT_MODEL` | Aynı sabit Asistanlar yönlendirmesinde kullanılır. Ad metne gömülmez, `{{model}}` yer tutucusuyla verilir |
| Yönlendirme bağlantıları ve izin | TanStack `Link`, `can()` (`lib/permissions.ts`), `navigation.ts` izinleri, koleksiyon sekme koşulu | İzin adları tipli `Perm`. Koleksiyonlar sekme koşuluyla aynı izin (B1). Rol adı yok (§7.18) |
| Yönlendirme listesinin biçimi | (a) `Quickstart`'a üç boolean (sürüm 1); (b) rotada izinle süzülmüş liste (denetmen önerisi 1) | (b) seçildi. Liste özellikte tek dizi olur (hedef, başlık, açıklama, izin); rota `can()` ile süzer, bileşen yalnızca çizer. Yeni yönlendirme tek satırla eklenir; izin ile hedef aynı satırda durduğu için kopmaları görmek kolay |
| Yönlendirme görünümü | `components/shared/browse/browse.tsx::BrowseCard`, shadcn `Card`, düz liste | Kılavuzun içinde `ul`; her satırda `Link` başlığı ve tek satır açıklama. Kart ızgarası gerekmiyor; yeni bileşen yok |
| Biçimli açıklama (model adı mono) | `react-i18next` `Trans` (`service-panel.tsx` deseni) | Açıklamalar `Trans` ile çizilir, `values={{ model }}` ve `components={{ code }}` verilir. Etiketsiz açıklama düz metin çıkar |
| Sıralama satırı (K1) | `service-panel.tsx` "Sıralama" bölümü | Bölüm gömme panelinde gösterilir; `reranker` alanı gömme hizmetine taşınır. Yeni sorgu yok |

Yeni bağımlılık yok.

### Etki haritası (§10)

| Ad | Değişiklik | Arama | Tüketici → adım |
|---|---|---|---|
| `KeyUsage` (`key-usage.tsx`) | silinir | `git grep -n "KeyUsage\|key-usage" -- frontend docs ':!docs/planlar' ':!docs/denetim'` | `create-key-dialog.tsx` → adım 1. `key-usage.test.tsx` silinir; yerine `create-key-dialog.test.tsx` → adım 1 |
| `CreateKeyDialog` / `ApiKeysPanel` `canSeeModels` | silinir (K2: pencerede izne bağlı içerik kalmaz) | `git grep -n "canSeeModels\|Kopyaladım, kapat" -- frontend/src frontend/e2e` | `api-keys-panel.tsx`, `routes/_app/api-keys.tsx` (`ApiKeysPanel` özelliği) → adım 1. Rotadaki yerel `canSeeModels` adım 3'e kadar `Quickstart`'ı besler. `api-keys-panel.test.tsx` değişmez. `api-keys.spec.ts:35,44` değişmez |
| `SERVICE_IDS` / `ServiceId` | daralır (`assistant`, `knowledge` çıkar) | `git grep -n "SERVICE_IDS\|ServiceId" -- frontend/src` | `routes/_app/models.tsx`, `service-card.tsx` (`SERVICE_ICONS` iki satır kaybeder), `models-page.tsx`, `services.test.ts` → adım 2. `key-usage.tsx` adım 1'de silinmiş olmalı. Rota tipi değiştiği için önce `npx vite build`, sonra `npx tsc -b --noEmit` |
| `apiServices` | davranış: iki kart çıkar; K1 | `git grep -n "apiServices\|useApiServices" -- frontend/src` | `hooks.ts` (imza aynı), `models-page.tsx`, `services.test.ts`, `models-page.test.tsx` → adım 2 |
| `ApiService.reranker` | gömme hizmetine taşınır | `git grep -n "reranker" -- frontend/src ':!frontend/src/lib/api-types.gen.ts' ':!frontend/src/lib/openapi.json'` | `service-panel.tsx` (metin K1), `services.test.ts` → adım 2 |
| `ASSISTANT_MODEL` (`chat.ts`) | kalır; tüketicisi değişir (B2) | `git grep -n "ASSISTANT_MODEL" -- frontend/src` | `services.ts` kullanımı adım 2'de kalkar. Kılavuz yönlendirmesi (`features/api-keys`) adım 3'te kullanır. `chat.test.ts` değişmez. Adım 2 ile 3 arasında yalnızca test kullanır; sabit silinmez |
| `searchExample` (`knowledge.ts`) | silinir | `git grep -n "searchExample" -- frontend/src` | `services.ts`, `knowledge.test.ts` (üç dilli arama testi üreticiyle birlikte kalkar; `ragExamples` testleri aynen) → adım 2. `ragExamples` JSDoc'u düzelir |
| `Quickstart` | imza: `canSeeModels` yerine `links: StartLink[]`; davranış: cümle ve yönlendirmeler | `git grep -n "Quickstart\|Başlangıç kılavuzu\|Quick start\|Modeller ve örnekler" -- frontend/src frontend/e2e` | `routes/_app/api-keys.tsx`, `quickstart.test.tsx` → adım 3. `api-keys.spec.ts:14`, `i18n.spec.ts:21` değişmez (başlık aynı) |
| Çeviri anahtarları (kalkan) | adım 1, 2, 3'te, aşağıdaki listeye göre | Her metin için `git grep -nF '"<metin>"' -- frontend/src ':!frontend/src/locales'`; başka kullanıcısı olan kalır | `locales/en/{api-keys,models,collections}.json` → ilgili adım. `i18n-keys.test.ts` |
| Çeviri anahtarları (eklenen) | adım 1, 2, 3'te, aşağıdaki listeye göre | — | ilgili adım |
| docs/10 | metin | — | › API anahtarları → adım 1 (pencere) ve adım 3 (kılavuz); › Modeller (MH) → adım 2 |

**Kalkan çeviri anahtarları:**
- Adım 1: "Ne için kullanacaksın?", "Örnekler şu an yüklenemedi; Modeller sayfasına bak.", "Tüm modeller", "yeni
  sekmede açılır".
- Adım 2: asistan ve bilgi tabanı kartının başlık / rozet / kullanım / ayrıntı metinleri, "Arama başarısız", "Modeller
  ve hizmetler", eski sayfa açıklaması, eski gömme ayrıntısı, eski sıralama `Trans` anahtarı.
- Adım 3: "Modeller ve örnekler".
- Başka kullanıcısı olduğu için ölçülüp kalacaklar: "Bilgi tabanı" (asistan sihirbazı), "Doküman arama" (landing),
  "Yıllık izin kaç gün?" (`ragExamples`), "Sıralama" (`common.json`).

**Eklenen çeviri anahtarları:**
- Adım 1: pencere satırı.
- Adım 2: yeni sayfa açıklaması, liste etiketi "Modeller", yeni gömme ayrıntısı, K1 satırı "Arama sonuçları şu
  modelle sıralanır: <name>{{name}}</name>".
- Adım 3: kılavuz cümlesi, "Nereden başlamalı?", üç başlık ve üç açıklama (Asistanlar açıklaması `{{model}}` yer
  tutuculu).

**Dış yüzey, şema, veri:** üretilen şema, saklanan veri, başka modül ve süreç değişmez, çünkü değişiklik yalnızca ön
yüz bileşenlerinde ve ön yüz sabitinde. Arka uçtaki `reranker` rolü ve `/playground/models` yanıtı aynı kalır.

**Başka sahipli tüketici:** yok. E2E değişmediği için test-engineer adımı yok. Koleksiyon sayfası değişmez (B2'de
reddedilen (c) seçeneği `api-panel.tsx`'i kapsama alacaktı).

### Tasarım

**Adım 1 — `CreatedView`**
- Sıra: `DialogHeader` (aynen), anahtar `CodeBlock` (aynen), `<p className="text-label">` satırı, `DialogFooter`
  (aynen).
- Satır: "Bu anahtar tüm hizmetlerde çalışır. Nereden başlayacağın bu sayfadaki Başlangıç kılavuzunda." `replayed`
  hâlinde de görünür.
- `DialogContent` `className` kalkar.
- `canSeeModels` özelliği `CreateKeyDialog` ve `ApiKeysPanel`'den kalkar; rota bu özelliği geçirmez.

**Adım 2 — hizmet kataloğu**
- `SERVICE_IDS = ["chat", "embedding", "transcription", "speech"]`.
- `apiServices()` asistan ve bilgi tabanı bloklarını kaldırır. Sohbet, gömme, ses blokları aynen kalır.
- Sıralama satırı (K1):
  - gömme hizmetine `reranker: byRole("reranker")?.name` girer;
  - `service-panel.tsx` "Sıralama" bölümü (başlık aynı) metni "Arama sonuçları şu modelle sıralanır:
    <name>{{name}}</name>" olur (`Trans`, ad mono ve `translate="no"`);
  - rol yoksa bölüm çizilmez.
- Gömme `detail` metninin son cümlesi (B1): "Kurumunun bilgi tabanı aynı modeli kullanır; koleksiyonları yönetiyorsan
  dokümanlarında aramak için Koleksiyonlar › koleksiyon › API sekmesine bak."
- `ModelsPage` açıklaması "Kurumunda açık modeller; her birinin API'den kullanımı." olur, liste etiketi "Modeller".
- `SERVICE_ICONS` iki satır kaybeder; `BotIcon` ve `LibraryIcon` içe aktarımları kalkar.
- `routes/_app/models.tsx` yorumu güncellenir. Şema aynı ifade (`z.enum(SERVICE_IDS)`); eski değer `catch` ile düşer
  ve adresten silinir.
- `services.ts` baş yorumu güncellenir. Bilgi tabanı sabitleri (`COLLECTION_PLACEHOLDER`, `SEARCH_ENDPOINT`) ve
  `ASSISTANT_MODEL` / `searchExample` içe aktarımları silinir.
- Boş durum: bugün model yokken de bilgi tabanı kartı çıkıyordu. Artık kurumda model yoksa "Kurumunda açık model yok"
  görünür (doğru davranış). `playground` ve `available` boşken dönen boş liste kuralı aynen kalır.

**Adım 3 — yönlendirme listesi ve `Quickstart({ links })` (denetmen önerisi 1)**
- Yeni `features/api-keys/start-links.ts`:
  - `interface StartLink { to: "/models" | "/assistants" | "/collections"; title: string; description: string; perm:
    Perm }`;
  - `START_LINKS: readonly StartLink[]` sırası Modeller, Asistanlar, Koleksiyonlar; metinler `k("…")`;
  - Koleksiyonlar satırında `perm: "knowledge.collections.manage"` ve yorum: "API sekmesinin görünme koşuluyla aynı
    izin (`collections/access.ts::changeAccess`, arka uçta `COLLECTIONS_MANAGE`); sekme koşulu değişirse bu da
    değişir."
- Rota: `links={START_LINKS.filter((l) => can(me, l.perm))}`. Yerel `canSeeModels` kalkar.
- `Quickstart({ links }: { links: readonly StartLink[] })` içerik sırası:
  - başlık "Başlangıç kılavuzu";
  - "API OpenAI uyumludur; …" cümlesi;
  - "Her anahtar tüm hizmetlerde çalışır; hizmet başına ayrı anahtar gerekmez.";
  - `base_url` `CodeBlock`;
  - `links` boş değilse `h3` "Nereden başlamalı?" ve `ul`. Her `li` içinde `Link` (`to`, aynı sekme; sayfada
    gösterilen gizli değer yok) ve altında `text-muted-foreground` açıklama:
    `<Trans i18nKey={l.description} values={{ model: ASSISTANT_MODEL }} components={{ code: <span
    className="font-mono" translate="no" /> }} />`.
- Asistanlar açıklaması: "Kendi asistanın: asistanı aç › Dene ve yayınla › API ile kullan. Yerleşik doküman asistanı
  için model: <code>{{model}}</code>." Model adı `lib/api-examples/chat.ts::ASSISTANT_MODEL`'den gelir.
- Düzen: 1440'ta üç sütun (`sm:grid-cols-3`), 390'da alt alta; uzun model adı `break-all`.

**Dört durum:** pencere ve kılavuzda veri sorgusu kalmaz; `KeyUsage`'ın üç sorgusu kalkar. Modeller sayfasının dört
durumu aynen kalır (testler değişmez, yalnızca kart sayısı ve etiket).

**Yama değildir, çünkü:**
- model olmayan iki kart katalogdan kaldırılıyor;
- bilgi, sahibi olan sayfada tek yerde kalıyor; yönlendirme izni hedefin görünme koşuluyla aynı;
- pencere MH öncesindeki bilinen biçimine dönüyor;
- yeni mekanizma ya da kopya yok.

### Adımlar (adım başı commit)

Kapı komutları her adımda (`frontend-gates`):
- `npx vitest run src/features/api-keys src/features/models src/routes/_app/-models src/lib/models src/lib/api-examples
  src/i18n-keys.test.ts src/architecture.test.ts src/code-standard.test.ts`;
- `npx tsc -b --noEmit` (adım 2'de önce `npx vite build`);
- `npm run lint`;
- `npx prettier --check src e2e`.

0. **Maket** — yönetici. Tamamlandı (https://claude.ai/artifact/EsFUZ6oVB6DKhtmELbMp68). TL gördü ve plan "Onaylı
   (Önerilen)".
1. **Anahtar penceresi sade** — frontend-engineer.
   - Dosyalar:
     - `create-key-dialog.tsx`;
     - `key-usage.tsx` ve `key-usage.test.tsx` silinir;
     - yeni `create-key-dialog.test.tsx`;
     - `api-keys-panel.tsx`, `routes/_app/api-keys.tsx`;
     - `locales/en/api-keys.json`;
     - `docs/10` › API anahtarları (pencere cümlesi).
   - Test (rota, `renderRoute`, `key-usage.test.tsx` saplama deseni):
     - anahtar `pre[aria-label="API anahtarı"] code` içinde;
     - satır metni görünür;
     - `platform.catalog.view` verilse de pencerede bağlantı, `radiogroup` ve `pre[aria-label="Terminal"]` yok;
     - "Kopyaladım, kapat" var;
     - `replayed` hâlinde satır ve "Tamam" düğmesi var;
     - Esc kapatmaz.
   - `api-keys-panel.test.tsx` değişmeden geçer.
2. **Modeller yalnızca modeller** — frontend-engineer.
   - Dosyalar:
     - `lib/models/services.ts`, `features/models/components/{service-card,service-panel,models-page}.tsx`;
     - `routes/_app/models.tsx`;
     - `lib/api-examples/knowledge.ts`;
     - testler `lib/models/services.test.ts`, `routes/_app/-models/models-page.test.tsx`,
       `lib/api-examples/knowledge.test.ts`;
     - `locales/en/{models,collections}.json`;
     - `docs/10` › Modeller (MH).
   - Test:
     - `services.test.ts`:
       - kimlik listeleri `["chat", "embedding", "transcription", "speech"]`, yerelde `["chat", "embedding"]`;
       - model yokken boş liste;
       - `reranker` gömmede: rol varken adı var, yokken yok;
       - gömme ayrıntısı "koleksiyonları yönetiyorsan" içerir;
       - asistan ve bilgi tabanı beklentileri kalkar;
     - `models-page.test.tsx`:
       - üç kart (Sohbet, Vektör gömme, Seslendirme); liste etiketi "Modeller";
       - yeni test: "`?model=knowledge` paneli açmaz, adresten düşer" (`router.state.location.search` içinde `model`
         yok);
       - `?model=embedding` panelinde "Arama sonuçları şu modelle sıralanır:" ve sıralama modeli adı (saplamaya
         `reranker` rolü eklenir);
     - `knowledge.test.ts`: `ragExamples` testleri aynen; `chat.test.ts` değişmez.
3. **Başlangıç kılavuzu tek başlangıç noktası** — frontend-engineer.
   - Dosyalar: yeni `features/api-keys/start-links.ts`, `quickstart.tsx`, `quickstart.test.tsx`,
     `routes/_app/api-keys.tsx`, `locales/en/api-keys.json`, `docs/10` › API anahtarları (kılavuz).
   - Test (`renderRoute`):
     - üç izinle (`platform.catalog.view`, `studio.assistants.view`, `knowledge.collections.manage`): cümle, adres, üç
       bağlantı (`/models`, `/assistants`, `/collections`); Asistanlar açıklamasında `assistant:document-assistant`;
     - yalnızca `platform.api_keys.view` ile cümle ve adres var, "Nereden başlamalı?" yok;
     - `knowledge.collections.view` var, `knowledge.collections.manage` yok: Koleksiyonlar yönlendirmesi yok. Testte
       yorum: "sekme koşuluyla aynı izin" (denetmen önerisi 2);
     - yalnızca `knowledge.collections.manage`: yalnızca Koleksiyonlar.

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
| K1 "Modeller › Vektör gömme panelinde (Önerilen)" + maket metni | Ne değişir 1; Tasarım › adım 2; adım 2 testi |
| K2 "Bağlantı yok (Önerilen)" | Ne değişir 4; Tasarım › adım 1; adım 1 testi |
| K3 "Evet, kısa maket (Önerilen)" | Adım 0 (tamam) |
| B1 "Yönetme iznine bağla (Önerilen)" | Ne değişir 3 tablosu; kabul ölçütü; Tasarım › adım 2 (gömme cümlesi), adım 3 (`START_LINKS` izni ve yorumu); adım 3 testi |
| B2 "Asistanlar yönlendirmesinde bir satır (Önerilen)" | Ne değişir 3 tablosu; Risk; etki haritası `ASSISTANT_MODEL`; Tasarım › adım 3; adım 3 testi |

### Şart → madde (sürüm 1 kaydı)

`docs/denetim/2026-12-08-akb-tasarim.md`, sürüm 1 @ ad34e555, ŞARTLI UYGUN.

| Bulgu / öneri | Madde |
|---|---|
| 1 — Koleksiyonlar yönlendirmesi göremeyeceği sekmeye gönderiyor; gömme cümlesi de aynı | TL kararı B1; Bugün › Koleksiyon API sekmesi; kabul tablosu `knowledge.collections.manage`; Tasarım › adım 2 gömme cümlesi, adım 3 `START_LINKS`; adım 3 testi (görüp yönetemeyen) |
| 2 — Yerleşik doküman asistanının API bilgisi kayboluyor | TL kararı B2; Ne değişir 3 Asistanlar açıklaması; Risk (bilgi kaybı değerlendirmesi); etki haritası `ASSISTANT_MODEL` kalır; Tasarım › adım 3; adım 3 testi |
| 3 — K1 metni durum satırı ile gövde arasında çelişiyor | Durum satırındaki not kalktı; K1, Ne değişir 1, Tasarım › adım 2 ve adım 2 testi maket metniyle ("Arama sonuçları şu modelle sıralanır: <ad>") |
| Öneri 1 — rotada süzülmüş yönlendirme listesi | Hazır çözüm notu (biçim satırı); Tasarım › adım 3 `START_LINKS` + rota süzgeci |
| Öneri 2 — yönlendirme izninin sekme koşuluyla aynı olduğu yorumla belirtilsin | Tasarım › adım 3 (`start-links.ts` yorumu); adım 3 testi yorumu |

### Sürüm geçmişi

- **Sürüm 1 (2026-12-08):** ilk sürüm. Commit'siz taslak iki kez daraltılıp genişletildi: önce kılavuza sekmeli örnek,
  sonra yalnızca pencere ve Modeller'e yönlendirme, en son "her şey kendi yerinde". Bunlar sürüm sayılmadı, çünkü
  hiçbiri TL'ye sunulmadı ve commit'lenmedi. TL K1–K3'ü önerilen yönde verdi, maket gösterildi, plan onaylandı.
  Denetmen ŞARTLI UYGUN (üç bulgu).
- **Sürüm 2 (2026-12-08):** bulgular işlendi.
  - Koleksiyonlar yönlendirmesi `knowledge.collections.manage` iznine bağlandı ve gömme cümlesi buna göre yazıldı (B1).
  - Asistanlar yönlendirmesine yerleşik doküman asistanının model adı girdi; `ASSISTANT_MODEL` silinmiyor, Risk metni
    düzeldi (B2).
  - K1 metni maketle tekleşti.
  - Denetmen önerisi 1 benimsendi: rotada süzülen `START_LINKS`. Öneri 2 de benimsendi: izin yorumu.
  - Kararlar tabloya dönüştü; K2 ve K3'e bağlı koşullu ifadeler kalktı.
