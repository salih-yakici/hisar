# MH — Model hub: her model ve hizmet için tek sayfa, tek örnek kaynağı

**Durum: sürüm 4 (2026-12-08). TL onayı 2026-12-08 ("Onaylı (Önerilen)", sürüm 4); denetmen 2. tur bekliyor.** Sürüm
3 @ 01e922c5 ŞARTLI UYGUN (`docs/denetim/2026-12-08-mh-tasarim.md`); yedi şart (§ "Şart → madde (sürüm 3 kaydı)")
işlendi. B1 TL kararı ve yönetici yorumuyla kapandı (aşağıda). Sürüm sayısı 4: ADR-102 madde 5'teki iki sürüm hedefini
aşıyor, yönetici TL'ye raporlar. Sürüm 3: TL onayı 2026-12-08 ("Onaylı (Önerilen)"), K1–K4, maket
(https://claude.ai/artifact/TmNp8ECXk2Eadq15t4txPY), S3–S7, K5 (`FABREON_API_KEY`). Dal `claude/mh` (origin/main @
15288130). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-08, aynen):** "anahtar oluşturmada ses, doküman, sonra modellerin (ses, llm, gelişmiş
parametrelerle birlikte nasıl kullanım örnekleri olacağını daha rafine ve tekil vermek lazım, hem model hub mantığına
uymalı, hemde daha efektif olur". Yöneticinin sorusuna cevap: (1) "Ayrı 'Modeller' sayfası (Önerilen)", (2) "Model seç →
tek örnek (Önerilen)".

**Neden (ölçüldü):**
- API anahtarları sayfasındaki başlangıç kılavuzunda curl, Python ve TypeScript sekmelerinin üçü de aynı "Merhaba"
  sohbetini gösteriyor. Gömme, ses tanıma ve seslendirme için örnek yok, gelişmiş parametre (top_p, top_k …) örneği de
  yok. Model listesinde yalnızca sohbet ve gömme modelleri var.
- Örnekler dört ayrı dosyada üretiliyor: başlangıç kılavuzu, koleksiyonların API sekmesi, Ses stüdyosunun "Kodu göster"
  penceresi ve Playground'un "Kodu al" penceresi. Aynı sohbet örneği iki kez yazılmış.
- Ses örneklerinde model adı yerine `"tts"` / `"stt"` yazıyor. Bunlar iç rol adları, ekranda görünmemeli. Python
  örneğinde de anahtar tanımsız bir değişkenden okunuyor (`api_key=HISAR_API_KEY`); örnek kopyalanınca çalışmaz.
- Anahtar oluşturulunca açılan pencerede yalnızca anahtar var; "şimdi ne yapacağım" sorusunun cevabı yok.
- Portalın model listesi ses modellerini döndürmüyor. Ekranda ses modelinin gerçek adı ancak küçük bir arka uç
  eklemesiyle gösterilebilir (K1).

**Ne değişir:**
1. **Yeni menü sayfası: Entegrasyon › Modeller.** Kurumda açık her model ve hizmet için bir kart: sohbet modeli, vektör
   gömme, ses tanıma, seslendirme, asistan, bilgi tabanı araması. Kartta gerçek ad (ör. `hisar-qwen4-35b-a3b`), tek satırda ne
   işe yaradığı ve tür rozeti görünür. Karta tıklanınca sağdan ayrıntı paneli açılır:
   - ne işe yarar;
   - sınırlar: bağlam, istek başına girdi / çıktı, seslendirme metni, ses dosyası boyutu, arama sınırı ve model
     kullanan kartlarda kurum geneli hız sınırı (dakikada istek, dakikada token). Değerler kurumun kendi kısıtlarından
     ve model kataloğundan okunur. Sohbet kartında iki satır: "Girdi" (kurum sınırı ile model bağlamından küçük
     olanı) ve "Çıktı"; model bağlamı kartın çipinde (B1);
   - sohbet modelinde ayarlanabilen parametreler: ad, ne işe yaradığı, aralık ve önerilen değer, modelin kendi
     şemasından;
   - o modele özel tek örnek, curl / Python / TypeScript sekmeli. "Gelişmiş parametrelerle" anahtarı aynı örneğin
     parametreli hâlini gösterir.
2. **Tek örnek kaynağı.** Bütün örnekler tek yerden üretilir. Ses stüdyosu, Playground, koleksiyonun API sekmesi,
   anahtar penceresi ve Modeller aynı kaynağı kullanır. Ses örneklerinde de gerçek ad görünür ve TypeScript sekmesi
   eklenir.
3. **Anahtar oluşturuldu penceresi.** Anahtarın altında "Ne için kullanacaksın?" seçimi: Sohbet · Asistan · Doküman
   arama · Vektör gömme · Seslendirme · Ses tanıma (kurumda açık olanlar). Seçilen hizmetin tek örneği görünür. Anahtar örneğe
   yazılmaz, her örnek `$FABREON_API_KEY`'den okur. Altta "Tüm modeller" bağlantısı Modeller'de o kartı açar. Bağlantı yeni
   sekmede açılır; böylece anahtar bir kez gösterildiği pencere kapanmaz.
4. **API anahtarları sayfası.** Başlangıç kılavuzu kısalır: adres (`base_url`), bir cümle ve "Modeller ve örnekler"
   bağlantısı. Uzun sekmeler ve model listesi Modeller sayfasına geçer.

**Kapsam dışı:** fiyat gösterimi; ses parametrelerinin sayısal aralığı (sunucu bu bilgiyi vermiyor; aralık dışı istek
açık hatayla döner, ekranda yalnızca açıklama); asistan seçici (asistan kartı yerleşik doküman asistanıyla ve
`assistant:<ad>` kalıbıyla örnek verir); asistanın koşu API'si ve sitene göm örnekleri (`step-try.tsx`,
`embed-snippets.ts`: başka uçlar, ikinci kopya değil); dış API'de değişiklik; E2E koşusu (TL istemedi, kırılacak tek
seçici adım 5'te güncellenir).

**TL kararları (2026-12-08):**

| No | Konu | Karar (reddedilen) |
|---|---|---|
| K1 | Ses modellerinin gerçek adı | "Evet, iç uç genişlesin (Önerilen)": `GET /api/playground/models` listesine kurumda açık ses modelleri (`stt`, `tts`) ve `context`, `dimensions` alanları eklenir. Yalnızca portalın iç ucu değişir, dış sözleşme değişmez; adım 1, platform-engineer. Ölçüm: başka hiçbir portal ucu ses modelinin adını, gömmenin bağlamını ve vektör boyunu vermiyor (`/voice/availability` yalnızca açık / kapalı söylüyor). (Reddedilen: arka uç değişmesin; ses kartlarında `<model>` yer tutucusu, gömmede sabit "1024 boyut" metni) |
| K2 | Modeller sayfasını kim görür | "Modelleri görebilen herkes (Önerilen)": `platform.catalog.view` (varsayılan olarak sahip, yönetici, üye). İznin açıklaması "Şablon ve skill kataloğunu, modelleri gör"; sayfanın okuduğu iki model ucu da bu izni istiyor. (Reddedilen: yalnızca API anahtarlarını görenler, `platform.api_keys.view`) |
| K3 | Yeniden sıralama modeli | "Ayrı kart yok (Önerilen)": model genel API'de çağrılamıyor (`api.*` altında `/v1/rerank` yolu yok). Bilgi tabanı kartında "Sıralama" satırı: yeniden sıralama modelinin gerçek adı ve "aramada kullanılır, doğrudan çağrılmaz" (ad K1 genişlemesinden, S4). (Reddedilen: örneksiz bilgi kartı) |
| K4 | Gömme kartının adı | "Vektör gömme (Önerilen)": kartta ve anahtar penceresindeki seçimde aynı ad. (Reddedilen: "Gömme") |
| K5 | Anahtarın görünen adı | "Key'in adı da Hisar API key olmasın, fabreon api key olsun" (2026-12-08): müşteriye görünen her örnekte ortam değişkeni `HISAR_API_KEY` → `FABREON_API_KEY`; örnek bağlamında anahtarı anan metinler "Fabreon API anahtarı". docs/10:142–143 marka kuralı: kamuya açık ad Fabreon; teknik adlar (API başlıkları `X-Hisar-Model`, `x-hisar-*`, kod içi adlar, realm) Hisar kalır. Tek kaynağa girmeyen tüketiciler de değişir (adım 7, 8). Menü ve sayfa adı "API anahtarları" ile anahtar penceresindeki kod bloğunun etiketi "API anahtarı" değişmez (portal zaten Fabreon; e2e seçicisi `pre[aria-label="API anahtarı"]`). (Reddedilen: `HISAR_API_KEY` kalsın) |
| — | Plan | "Onaylı (Önerilen)" (2026-12-08) |

**Yönetici kararları (ADR-102 madde 2 A; teslimde TL'ye raporlanır):**

| No | Konu | Karar (reddedilen) |
|---|---|---|
| S1 | Kart ayrıntısı | Sağdan panel, adres `?model=<hizmet>`. Tasarım rehberinin Göz atma deseni ("ayrıntı sağdan çekmecede"; ortak `BrowseCard`, `SidePanel`). Anahtar penceresinden doğrudan karta gidilir, bağlantı paylaşılabilir, geri tuşu çalışır. (Reddedilen: her kart için ayrı rota `/models/<hizmet>`) |
| S2 | Anahtar penceresindeki "Tüm modeller" bağlantısı | Yeni sekmede açılır, yanında "yeni sekmede açılır" bilgisi görünür. Aynı sekmede gidilirse pencere kapanır ve anahtar bir daha gösterilmez. (Reddedilen: aynı sekmede gitmek) |
| S3 | TypeScript'te OpenAI dışı parametre (maket bulgusu) | Ayrı değişkende tutulur ve yayılır: `const vllm = { top_k: 20, min_p: 0 }` … `create({ model, messages, top_p, ...vllm })`. `// @ts-expect-error` yazılmaz: değişkenden yayılan nesnede fazla alan denetimi yapılmaz, örnek derlenir ve müşteri koduna bastırma satırı taşınmaz; openai-node istek gövdesini çalışma anında olduğu gibi gönderir (README, Bugün). (Reddedilen: `// @ts-expect-error` satırı) |
| S4 | Yeniden sıralama modelinin adı (maket bulgusu) | K1 genişlemesine `reranker` rolü de girer (yalnızca ad ve tür; örnek yok); Bilgi tabanı kartında "Sıralama" satırında görünür (K3). (Reddedilen: adsız açıklama satırı) |
| S5 | `search_per_minute` kapsamı (maket bulgusu) | Koddan ölçüldü: kova kurum başına, portal araması ve RAG API'si aynı kovayı kullanır (Bugün › Kısıtlar). Panel metni "Dakikada arama (kurum geneli; portal ve API birlikte)". `infra/limits.toml:143` yorumu "anahtar başına" yanlış → adım 9 (devops). docs/03:1682 ("kurum başına") ve docs/11:140 (`tenant`) doğru, değişmez. (Reddedilen: limits.toml yorumuna uyup "anahtar başına" yazmak) |
| S6 | Ses parametre aralıkları (maket bulgusu) | Eklenmez; parametre adı + açıklama yeter. Ön yüzde sözleşme sayılarının kopyası olmaz (aralık sunucu şemasında yok, aralık dışı istek açık hatayla döner). (Reddedilen: docs/03 aralıklarını ön yüz metnine yazmak) |
| S7 | Anahtar yer tutucusu (maket bulgusu) | Örnekte ya da notta anahtar değeri gerektiğinde yer tutucu `sk-…`'dir (ör. `export FABREON_API_KEY="sk-…"`); "hisar" ya da harf / rakam dizisi içermez (makette `sk-hisar-ornek-0000…` vardı). Ortam değişkeninin adı `FABREON_API_KEY` (K5; TL kararı (2) `$…_API_KEY` deseni). (Reddedilen: örnek görünümlü sahte anahtar) |

**Sürüm 3'ten bu yana değişenler (TL için; 3. sürümün onayından sonra işlenenler dahil):**
- **K5 (TL'nin sözü):** müşteriye görünen örneklerde ortam değişkeni `FABREON_API_KEY`; API başlıkları ve kod içi adlar
  Hisar kalır. Tek kaynak dışındaki sitene göm ve koşu API'si örnekleri (adım 7) ile docs/03 örnekleri (adım 8) de
  değişir.
- **S3:** TypeScript örneklerinde OpenAI dışı parametreler ayrı değişkende tutulup yayılır; bastırma satırı yok.
- **S4:** yeniden sıralama modelinin adı da iç uçtan gelir; Bilgi tabanı kartında "Sıralama" satırında görünür.
- **S5:** arama sınırı kurum başına ölçüldü (portal ve API aynı kova). Etiket her ekranda "Dakikada arama (kurum geneli;
  portal ve API birlikte)" olur: Modeller'de, kurum ayarlarında ve operatör konsolunda. `limits.toml` yorumu (adım 9) ve
  docs/11 satırı (adım 10) düzelir.
- **S6:** ses parametrelerinde sayısal aralık gösterilmez. **S7:** anahtar yer tutucusu `sk-…`.
- **Denetmen şartları (sürüm 3 kaydı):**
  - Asistan kartı API'de uygulanmayan "dakikada asistan çağrısı (portal)" sınırını göstermez. Model kullanan her
    kartta (sohbet, vektör gömme, ses tanıma, seslendirme, asistan) API'de gerçekten uygulanan kurum geneli hız sınırı
    görünür: dakikada istek ve dakikada token, kurumun bütün anahtarları birlikte. Anahtarın kendi sınırı varsa o da
    uygulanır (not satırı).
  - Hangi modelin listede görüneceği kuralı arka uçta router'da değil, model kataloğunda tek yerde.
  - Sınırlar kurum ayarları yüklenmeden çizilmez: sayfa üç sorgunun hepsini bekler, biri hata verirse hata durumu ve
    "Tekrar dene" üçünü de yeniden ister.
  - Arama etiketi tek yerde değişir (S5, yukarıda).
  - Sitene göm ve koşu API'si örnekleri de anahtar adını ve yer tutucuyu tek kaynaktan alır.
  - Sınır satırları mevcut yardımcıyla kurulur, yenisi yazılmaz.
  - docs/11'de arama sınırını uygulayanlar arasına RAG API'si yazılır.

**B1 — Sohbet kartında sınır metni (TL kararı + yönetici yorumu, 2026-12-08):**
- **TL (aynen):** "Ya çok mu kafa karıştırır bu emin olamadım, işte girdi 1 milyon, çıktı şu kadar diyip geçelim".
- **Yönetici yorumu (ADR-102 A; TL'ye raporlanır):** TL sade iki satır istiyor. Ancak "girdi 1 milyon" yazmak, şart
  1'deki gibi uygulanmayan bir sınır göstermek olur, çünkü kurum girdi sınırı (`request_input_tokens`) bugün 100.000.
  Bu yüzden sohbet kartında iki satır var:
  - "Girdi: <min(kurum `request_input_tokens`, model bağlamı)> token";
  - "Çıktı: <`request_output_tokens`> token".

  Model bağlamı sınır olarak değil, ayrı bir özellik olarak kartın çipinde ve panel başlığında görünür ("Bağlam:
  <context> token"). Not satırı yok. Sürüm 4'teki "Girdi + çıktı ≤ bağlam" önerisi ve sürüm 3'teki nedenli satır kalktı.

**Ayrı işler (bu planın kapsamı dışında):**
- TL Qwen4 bağlamını 1M'e açmak istiyor; ayrı plan, sahibi devops (`infra/models.toml`). MH bağlamı sunucudan okuduğu
  için değişmez: bağlam değişince kart çipi ve "Girdi" satırı kendiliğinden güncellenir.
- TL model adı önekinin (`hisar-`) kaldırılmasını istiyor. Bu ayrı bir plandır ve dış sözleşmeyi değiştirir: müşteri
  kodundaki model adı değişir, docs/03 › Dış sözleşme değişiklikleri duyurusu (ADR-099) ve public-api-engineer onayı
  gerekir. MH adları sunucudan okuduğu için değişmez; önek değişince kartlar ve örnekler kendiliğinden güncellenir.

**Kabul ölçütü:**
- Menüde Entegrasyon › Modeller (`platform.catalog.view`, K2). Sunucu kataloğunda 6 kart görünür: sohbet modeli tek kart (güçlü ve
  hızlı rolü aynı modele gidiyor), vektör gömme, ses tanıma, seslendirme, asistan, bilgi tabanı. Yerel katalogda ses rolü
  olmadığından 4 kart görünür. Yeniden sıralama modeli kart değildir, Bilgi tabanı kartında "Sıralama" satırıdır (K3,
  S4).
- Sohbet kartında iki sınır satırı: "Girdi: <min(kurum `request_input_tokens`, model bağlamı)> token" ve "Çıktı:
  <`request_output_tokens`> token"; not satırı yok. Model bağlamı kart çipinde ve panel başlığında ("Bağlam: <context>
  token"), sınır listesinde değil (B1). Sayılar sunucudan ve kurumdan, ön yüzde sabit yok (birim testi iki yönde
  gösterir).
- Model kullanan her kartta (sohbet, vektör gömme, ses tanıma, seslendirme, asistan) kurum geneli hız sınırı
  (`team_rpm`, `team_tpm`) görünür; `agent_calls_per_minute` hiçbir kartta yok (denetmen şart 1).
- Kurum ayarları (`/tenants/me`) yüklenirken sayfa iskelet, hata verirse hata durumu gösterir; sınır bölümü sessizce
  boşalmaz (şart 3).
- Her kartta sunucudan gelen gerçek ad görünür. Sınırlar kurum kısıtından ve model kataloğundan, sohbet modelinin
  parametre tablosu (aralık + önerilen) modelin şemasından gelir. Ön yüz kodunda model adı, bağlam, vektör boyu ya da
  parametre aralığı sabiti yoktur (birim testi sunucu yanıtını değiştirince ekranın değiştiğini gösterir).
- Her ayrıntıda o hizmete özel tek örnek curl / Python / TypeScript sekmeli; sohbet, ses tanıma ve seslendirmede
  "Gelişmiş parametrelerle" hâli de var. Örneklerde rol adı (`strong`, `tts`, `stt` …) ve anahtar yok; anahtar
  `$FABREON_API_KEY` ortam değişkeninden okunur (K5; ön yüzde ve docs/03 / docs/10'da `HISAR_API_KEY` kalmaz, API
  başlıkları Hisar kalır); Python örnekleri kendi başına çalışır (`import os`).
- Örnekler tek kaynaktan, `frontend/src/lib/api-examples/` altından üretilir. `features/api-keys/quickstart.ts`,
  `lib/rag-examples.ts`, `features/voice/examples.ts` ve `lib/playground-snippets.ts` silinmiştir (`git grep` boş). Ses
  stüdyosu, Playground "Kodu al", koleksiyon API sekmesi, anahtar penceresi ve Modeller aynı üreticiyi çağırır.
- Anahtar penceresi: seçim değişince örnek değişir; "Tüm modeller" `/models?model=<hizmet>` adresini yeni sekmede açar.
  "Kopyaladım, kapat" ve anahtarın bir kez gösterilmesi aynen kalır.
- API anahtarları sayfasında "Başlangıç kılavuzu" başlığı kalır; içerik adres + Modeller bağlantısıdır.
- Dört durum (yükleniyor, hata + tekrar dene, boş, dolu); 1440×900 ve 390×844 ekran görüntüsü; yatay taşma yok; panel
  ve sekmeler klavyeyle açılır, odak görünür.
- Kapılar yeşil: `frontend-gates`; adım 1 için `backend-gates` hedefli testleri ve OpenAPI sözleşme testi.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| 0 | TL'ye maket (kart ızgarası, ayrıntı paneli, anahtar penceresindeki seçim); depo dışı, kod yok | yönetici |
| 1 | Model kataloğunda "API'de görünen modeller" yöntemi; portalın model listesi bunu döndürür (ses ve yeniden sıralama modelleri, bağlam, vektör boyu; K1, S4) | platform-engineer |
| 2 | Dört örnek dosyasını tek klasöre taşı (görünüm aynı) | frontend-engineer |
| 3 | Tek kaynak: birleşik üreticiler, yeni ve gelişmiş örnekler, ortak sekme bileşeni; Ses stüdyosu ve Playground bunu kullanır | frontend-engineer (danışılan public-api-engineer) |
| 4 | Hizmet kataloğu ve Modeller sayfası, menü | frontend-engineer |
| 5 | Uçtan uca anahtar senaryosundaki anahtar seçicisi (koşulmaz) | test-engineer |
| 6 | API anahtarları: kısa kılavuz ve anahtar penceresinde "Ne için kullanacaksın?" | frontend-engineer |
| 7 | Tek kaynak dışındaki örneklerde (sitene göm, koşu API'si) `FABREON_API_KEY`, docs/10 | frontend-engineer |
| 8 | docs/03 örneklerinde `FABREON_API_KEY` | public-api-engineer (danışılan voice-engineer) |
| 9 | `infra/limits.toml` `search_per_minute` yorumunu düzelt ("kurum başına") | devops |
| 10 | docs/11:140 arama sınırını uygulayanlara RAG API'si | rag-engineer |
| — | Hat sonu: inceleme, tek tam koşu, teslim kapısı | reviewer, auditor |

**Risk:**
- Anahtar penceresi uzar. Pencere kendi içinde kayar; seçim ve örnek anahtarın altında durur.
- Bağlantıyla sayfadan çıkılırsa anahtar kaybolur. Önlem S2: bağlantı yeni sekmede açılır.
- Ses editörü rolünde "modelleri gör" izni yok. Bu kullanıcıda Ses stüdyosu örneğinde model adı `<model>` olarak
  görünür; ses API'si model alanını zaten yok saydığı için örnek yine çalışır.
- E2E koşulmadığından, değişen seçicinin kırıldığı ancak TL koşunca görülür. Seçiciler plan zamanında ölçüldü (Etki
  haritası).

## Teknik ek — denetmen için

### Bugün (ölçüldü)

Worktree @ 15288130; aramalar `git grep` ile depo kökünden.

- **Başlangıç kılavuzu.** `frontend/src/features/api-keys/quickstart.ts` (56 satır):
  - `MODEL_ROLES = ["strong","medium","embedding"]`, `MODEL_USES` (gömme metninde sabit "1024 boyut"),
    `ASSISTANT_USE`, `ASSISTANT_MODEL = "assistant:document-assistant"`;
  - `quickstartExamples(baseUrl, model)` → `{curl, python, typescript, assistant}`; üç dil aynı "Merhaba" sohbeti.

  `features/api-keys/components/quickstart.tsx::Quickstart` (88 satır):
  - `useModelNames()` kullanır; sekmeler curl · Python · TypeScript · Asistan · Bilgi tabanı (`ragExamples`
    `list`+`search`);
  - "Modeller ve asistanlar" listesi; aynı adlı satırı tekilleştirme kodu `distinctModels`'in ikinci kopyası;
  - tek tüketicisi `routes/_app/api-keys.tsx:36`, testi `features/api-keys/quickstart.test.ts`.
- **RAG örnekleri.** `frontend/src/lib/rag-examples.ts::ragExamples(baseUrl, collectionId)` → `{list, search, upload,
  status}`, yalnızca curl. Tüketicileri `quickstart.tsx:7`, `features/collections/components/api-panel.tsx:8`; testi
  `lib/rag-examples.test.ts`.
- **Ses örnekleri.** `frontend/src/features/voice/examples.ts::speechExamples(base, settings)` ve
  `transcriptionExamples(base, language, prompt)` → `{curl, python}`:
  - model adı yerine `model="tts"` / `model="stt"` yazar; bu rol adları docs/10:225'teki "rol adı görünmez" kuralıyla
    çelişir;
  - Python örneği `api_key=HISAR_API_KEY` yazar (tanımsız değişken);
  - tüketicileri `voice/components/tts-panel.tsx:125`, `stt-panel.tsx:108` → `voice/components/code-dialog.tsx::CodeDialog`
    (curl · Python sekmeleri); testi `voice/examples.test.ts`.
- **Playground örnekleri.** `frontend/src/lib/playground-snippets.ts::playgroundSnippets(baseUrl, {kind:"assistant",
  modelName})` → `{curl, python, typescript}`. `quickstartExamples` ile aynı sohbet örneğinin ikinci kopyası; kaynak
  satırı da ekler. Tüketicisi `components/shared/playground/controls-parts.tsx::CodeDialog` (sekmeler curl · Python ·
  TypeScript, pencere adı "Uygulamandan çağır"); bunu da `features/assistants/components/assistant-mode.tsx` kullanır.
  Testi `lib/playground-snippets.test.ts`.
- **Portal model uçları.**
  - `backend/apps/portal_api/api/conversations/playground.py`: `GET /playground/models` → `CUSTOMER_ROLES = ("strong",
    "medium","embedding")`, şeması `conversations/schemas.py::ModelOut` (`role: Literal["strong","medium","embedding"]`,
    `name`, `kind: Literal["chat","embedding"]`).
  - `backend/apps/portal_api/api/inference/models.py`: `GET /models` → `ModelCatalog.available_models` (yalnızca
    `ASSISTANT_ROLES = ("strong","medium")`) → `AvailableModelOut {role, name, context, sampling}`.
  - İki uç da `platform.catalog.view` ister (`backend/apps/portal_api/api/platform/access_map.py:170,172`). İznin
    tanımı: `hisar_core/permissions.py:121` "Şablon ve skill kataloğunu, modelleri gör", `_M` (owner, admin, member).
  - Ses modelleri (`stt` → `whisper-large-v3-turbo`, `tts` → `voxcpm2`, `infra/models.toml` `[vllm.roles]`) ve
    yeniden sıralama modeli (`reranker`) portalın hiçbir model ucunda yok.
  - `GET /voice/availability` (`portal_api/api/voice/studio.py:72`) yalnızca `{stt: bool, tts: bool}` döner ve
    `voice.use` ister.
  - Dış `/v1/models` LiteLLM'in ucudur, müşteri anahtarı ister (`infra/traefik/dynamic.yml:197-199`); portal oturumu
    bunu çağıramaz.
- **Dış yollar.** `infra/traefik/dynamic.yml:159-215` `api.*` altında: `/v1/chat/completions`, `/v1/embeddings`,
  `/v1/collections|documents|search`, `/v1/audio/*`. `/v1/rerank` yok, yani yeniden sıralama modeli genel API'de
  çağrılamaz (K3).
- **Ses API'si `model`.** `backend/modules/voice/api/public.py:1-4` ve docs/03:1696-1698: "`model` alanı kabul edilir
  ama yok sayılır; kullanılan model `X-Hisar-Model` başlığında".
- **Düz model adı.** docs/03:2036: "Düz model adı (`hisar-qwen4-35b-a3b` gibi, `GET /playground/models`; rol adı değil)
  LiteLLM'e aynen geçirilir". Gövde LiteLLM'e aynen gider:
  `backend/modules/harness/services/chat_service.py::_passthrough`. OpenAI dışı parametre (`top_k`, `min_p`,
  `repetition_penalty`) LiteLLM `openai/` sağlayıcısında `extra_body`'ye taşınıp vLLM'e ulaşır; birincil kaynak ölçümü
  `docs/planlar/MAY.md` › Bugün (LiteLLM `utils.py:4898`, vLLM protocol.py).
- **Örnekleme şeması.** `frontend/src/lib/models/sampling.ts::SAMPLING` (ad → etiket ve açıklama, `enumMap`) ve
  `SamplingParam` (low, high, default, step, integer); kaynağı `GET /models` `sampling`.
- **Arama kısıtının kapsamı.** `backend/modules/knowledge/contract/core.py:32` `SEARCH_BUCKET = RateBucket("search",
  PER_MINUTE, "search_per_minute")`; kova anahtarı `SEARCH_BUCKET.key(tenant_id)` hem portal aramasında
  (`knowledge/services/collection_search.py:25`, `actor.tenant_id`) hem RAG API'sinde (`knowledge/services/public_api.py:75`,
  `identity.tenant_id`) → **kurum başına, portal ve API ortak kova**. `infra/limits.toml:143` yorumu "RAG API'sinde
  dakikada arama (anahtar başına)" yanlış; docs/03:1682 "`search_per_minute` (kurum başına)" ve docs/11:140 `tenant`
  doğru.
- **Girdi bütçesi.** `backend/modules/harness/domain/context.py:27` `input_budget(context, output_cap, request_input_cap)
  = max(0, min(context - output_cap - SAFETY_TOKENS, request_input_cap))`: düz model çağrısında geçerli girdi sınırı kurum
  sınırı ile bağlamdan (çıktı payı ve güvenlik payı düşülerek) küçük olanıdır.
- **Kısıtlar.** `GET /tenants/me` `limits` kurumun bütün etkin kısıtlarını taşır (`TenantLimitsOut`, `extra="allow"`;
  üretilen tipte `[key: string]: number`) ve `MEMBER` erişimlidir (`access_map.py:234`). İlgili anahtarlar:
  `request_input_tokens`, `request_output_tokens`, `stt_file_max_bytes`, `tts_input_chars`, `search_per_minute`,
  `document_max_bytes`, `upload_per_hour`, `team_rpm`, `team_tpm`. Okunur ad ve biçim:
  `frontend/src/lib/limits/labels.ts::limitLabel`, `formatLimit`; satır kurucu `customerLimits(limits)` (`:185`, sabit
  `CUSTOMER_LIMITS` listesi; yanıtta olmayan anahtar düşer). Tüketicisi `features/tenant/components/tenant-summary.tsx:52`,
  testi `labels.test.ts:15`.
- **API'de uygulanan hız sınırları.**
  - `team_tpm` / `team_rpm`: LiteLLM takım sınırı, kurumun bütün anahtarları
    (`hisar_core/limits/catalog.py:155-156`, docs/11:138-139 "uygulanıyor", `provisioning.py:145`). Sohbet, gömme,
    asistan ve ses çağrıları kurum anahtarıyla LiteLLM'den geçer (docs/03:1698 ses: "hız sınırı (takım RPM / TPM)").
  - `agent_calls_per_minute`: yalnızca portal "Asistana sor" ve gömme oturumunda uygulanır
    (`platform/adapters/call_keys.py:56`, `portal_api/views/embed_service.py:224`; docs/11:141); etiketi
    `labels.ts:38` "Dakikada asistan çağrısı (portal)". API'de anahtarın kendi `rpm_limit`'i geçerlidir.
- **Durum ve varsayılan.** `useTenantLimits()` (`lib/tenant-limits/hooks.ts:8-11`) yüklenene kadar ve hata olunca
  `TENANT_LIMITS_DEFAULT` döner; bu varsayılanda `request_input_tokens`, `search_per_minute`, `stt_file_max_bytes`,
  `team_*` yok (`defaults.ts`).
- **Arama etiketi tüketicileri.** `LIMIT_LABELS.search_per_minute` "Dakikada arama" (`labels.ts:39`) →
  `limitLabel` / `customerLimits` ile `features/ops/components/limit-dialog.tsx:52`, `tenant-limits.tsx:56,173`,
  `features/tenant/components/tenant-summary.tsx:52`; çevirisi `locales/en/ops.json:160`; e2e ve docs'ta metin yok
  (`git grep -n "Dakikada arama"`).
- **Model listesi kuralı.** `ModelCatalog.available_models` (`modules/inference/contract.py:209-213`) rol süzgeci +
  `customer` + bağlamı sözleşmede kurar; `customer_names` (`:215`) aynı türden. Router yalnızca eşler
  (`portal_api/api/inference/models.py:17`).
- **Anahtar penceresi.** `features/api-keys/components/create-key-dialog.tsx::CreatedView` (177 satırlık dosya):
  `CodeBlock label="API anahtarı"` + "Kopyaladım, kapat". Testi `api-keys-panel.test.tsx:60-127`.
- **Menü.** `frontend/src/app/navigation.ts:130-135` Entegrasyon: MCP (`connections.view`), API anahtarları
  (`platform.api_keys.view`). `NavItem.to` birleşim tipinde `/models` yok. Operatör konsolundaki `/ops/models`
  (`CpuIcon`) ayrı bir şeydir.
- **E2E (koşulmadı, ölçüldü).**
  - `frontend/e2e/api-keys.spec.ts:14`: başlık "Başlangıç kılavuzu".
  - `api-keys.spec.ts:35`: `dialog.locator("pre code")` ile anahtarı okur. Pencereye örnek kod blokları gelince bu
    seçici birden çok öğe bulur ve Playwright'ın katı kipi hata verir. Adım 5 bunu düzeltir.
  - `api-keys.spec.ts:44`: "Kopyaladım, kapat".
  - `i18n.spec.ts:21`: "Quick start".
  - `playground.spec.ts:50-54`: düğme "Kodu al", pencere "Uygulamandan çağır", `pre[aria-label=Terminal]` içinde
    `"model": "assistant:<slug>"`, sekme "Python", `pre[aria-label=Python]` içinde `model="assistant:<slug>"`.
  - "Kodu göster" ve "Modeller" seçicisi e2e'de yok.
- **`HISAR_API_KEY` geçen yerler** (`git grep -n "HISAR_API_KEY\|Hisar API" -- . ':!docs/planlar' ':!docs/denetim'`;
  "Hisar API" görünen metni yok):
  - tek kaynağa girenler: `features/api-keys/quickstart.ts:20,30,39,47`, `features/voice/examples.ts:16,24,48,55`,
    `lib/playground-snippets.ts:36,43,54`, `lib/rag-examples.ts:6`; testleri `quickstart.test.ts:13`,
    `voice/examples.test.ts:12`, `rag-examples.test.ts:11`;
  - tek kaynağa girmeyenler: `features/assistants/embed-snippets.ts:27,45,60` (testi `embed-snippets.test.ts:14,18,19`),
    `features/assistants/components/wizard/step-try.tsx:125,128,136,143,147` (`export HISAR_API_KEY="sk-..."` dahil),
    `components/shared/playground/controls-parts.tsx:102` (`Trans` anahtarı) ve `locales/en/assistants.json:91`;
  - belgeler: docs/03:1722, :1725, :1731, :1854, :1856, :1857 (Ses API'si ve görüşme sonucu örnekleri); docs/10:374;
  - ajan dışı: `.claude/agents/public-api-engineer.md:132` (TL onaylı ayrı commit; bu planın adımı değil).
  - Marka kuralı: docs/10:142–143 "teknik adlar (API başlıkları, kod, realm kimliği) Hisar kalır (ADR-090 ek 3)".
- **OpenAI SDK (birincil kaynak, depo dışında incelendi).**
  - openai-node 7.71.0 README › "Undocumented request params": "This library doesn't validate at runtime that the
    request matches the type, so any extra values you send will be sent as-is" (README'nin örneği `// @ts-expect-error`;
    S3 bunun yerine ayrı değişkenden yayma kullanır: TypeScript fazla alan denetimini yalnızca nesne değişmezinde yapar).
  - openai-python 3.66.0 README: "explicitly send an extra param … with the `extra_body` … request options".
  - openai-node `resources/audio/speech.d.ts:54,65`: `model: (string & {}) | SpeechModel`, `voice: string | …`; yani
    `"default"` sesi ve gerçek model adı tipe uyar.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kart ızgarası + ayrıntı | `components/shared/browse/browse.tsx::BrowseCard`, `components/shared/side-panel.tsx::SidePanel` (`plain`, `wide`), ayrı rota | `BrowseCard` + `SidePanel` (design-dna › Göz atma deseni). `Browse` ızgarasının arama ve süzgeci 6 kartta gereksiz, yalnızca kart bileşeni kullanılır |
| Ayrıntının adresi | TanStack Router `validateSearch` + zod (`skills/index.tsx` emsali), `nuqs` | Router arama parametresi `?model=` (`nuqs` yığında yok, §8) |
| Model adı, bağlam, örnekleme | `lib/models/api.ts` `modelsQueryOptions` (`/playground/models`), `availableModelsQueryOptions` (`/models`), `lib/models/distinct.ts::distinctModels`, `lib/models/sampling.ts::SAMPLING` | Hepsi aynen kullanılır; yeni sorgu yok. Aynı ada giden rolleri tekilleştirmek için `distinctModels` (Quickstart'taki ikinci kopya kalkar) |
| Ses ve yeniden sıralama modeli adı, gömme boyu ve bağlamı | `/voice/availability` (yalnızca bool), dış `/v1/models` (müşteri anahtarı ister), `/ops/models` (operatör), sabit metin | Yok → K1: `/playground/models` genişler (portalın iç ucu) |
| Sınırlar | `lib/tenant-limits/api.ts::tenantQueryOptions` / `useTenantLimits`, `lib/limits/labels.ts::customerLimits`, `limitLabel`, `formatLimit` | `customerLimits(limits, keys = CUSTOMER_LIMITS)` olarak genelleşir (ikinci parametre isteğe bağlı, bugünkü çağrı aynen); hizmet kartları kendi anahtar listesiyle çağırır; yeni satır kurucu yok (şart 6). Arama etiketi `LIMIT_LABELS`'ta değişir, özel dal yok (şart 4, yol a). Sayfa durumu `tenantQueryOptions` sorgusunu da sayar (şart 3) |
| Müşteriye gösterilen model listesi kuralı | `ModelCatalog.available_models` emsali, router'da süzgeç | `ModelCatalog.api_models(tenant_id)` sözleşmede (şart 2); router yalnızca `ModelOut.of` eşlemesi |
| Kod bloğu ve sekmeler | `components/shared/code-block.tsx::CodeBlock`, `components/ui/tabs`; iki ayrı `CodeDialog` aynı sekme düzenini kopyalıyor | Yeni (prop yalnızca `Snippets`; adım 3'ten sonra iki dilli tüketici kalmadığından `{curl; python}` birleşimi yok, denetmen önerisi 3) `components/shared/api-example/api-example-tabs.tsx::ApiExampleTabs` (curl · Python · TypeScript; üç kullanıcı: Modeller, anahtar penceresi, iki `CodeDialog`); iki `CodeDialog` bunu kullanır |
| Örnek üretimi | dört dosya (Bugün) | Tek klasör `lib/api-examples/` (§6 madde 0, ikinci kopya yok). Taşıma ayrı ve davranışsız adım (§4.2.12) |
| OpenAI dışı parametre | openai-python `extra_body`, openai-node `// @ts-expect-error` (README), ayrı değişkenden yayma, elle HTTP | Python `extra_body`; TypeScript ayrı değişken + yayma (S3): bastırma satırı yok, SDK gövdeyi olduğu gibi gönderir |
| Seçim (anahtar penceresi) | `components/ui/radio-group`, `Tabs` | `RadioGroup` (tek seçim, etiketli grup "Ne için kullanacaksın?") |
| Yeni bağımlılık | — | Yok |

### Etki haritası (§10, ADR-101, ADR-102 madde 4)

| Ad | Değişiklik | Arama | Tüketiciler → adım |
|---|---|---|---|
| `ModelCatalog.api_models` (yeni, `modules/inference/contract.py`), `ApiModel` (yeni frozen veri tipi), `API_ROLES` | yalnızca ekleme (sözleşme) | `git grep -n "available_models\|API_ROLES\|ApiModel" -- backend` | tüketicisi `playground.py` → adım 1; birim testi `backend/tests/modules/inference/test_api_models.py` (yeni) → adım 1; sahte katalog / sözleşme fikstürü değişmez (yöntem `ModelCatalog` dataclass'ında, port değil) |
| `ModelOut` (`portal_api/api/conversations/schemas.py`), `GET /playground/models` | `role` Literal'e `stt`, `tts`, `reranker`; `kind` Literal'e `transcription`, `speech`, `rerank`; yeni `context: int \| None = None`, `dimensions: int \| None = None` (varsayılan değersiz, üretilen tipte `?:`). Ses ve yeniden sıralama rolü yalnızca katalogda varsa ve `customer = true` ise döner | `git grep -n "playground/models\|ModelOut\b\|modelOutRoleValues\|modelOutKindValues\|ModelRole\b" -- . ':!frontend/src/lib/openapi.json' ':!frontend/src/lib/api-types.gen.ts' ':!docs/planlar' ':!docs/denetim'` | `test_playground_models_api.py:13-21` → adım 1; docs/03:532 → adım 1; `openapi.json`, `api-types.gen.ts` → adım 1 (bağlı dosya). `lib/models/api.ts::ModelRole` ve `hooks.ts::useModelNames` (`Partial<Record<ModelRole,string>>`) genişlemeden kırılmaz. `modelOutRoleValues` / `modelOutKindValues` için `enumMap` kullanımı yok (arama boş) → ön yüz ön adımı gerekmez; ölçüt kaynak commit'inde `tsc -b` + `i18n-keys` + `enum-maps`. `step-behavior.test.tsx:46` saplaması `[]` (değişmez). docs/05:14, ADR-026 (docs/adr:1029, :1527) tarihçe, değişmez. `access_map.py:172` değişmez. Daraltılmayacak, çünkü alanlar ses ve sohbet modelinde gerçekten yok (`None` anlamlı) |
| `quickstartExamples`, `MODEL_ROLES`, `MODEL_USES`, `ASSISTANT_USE`, `ASSISTANT_MODEL` (`features/api-keys/quickstart.ts`) | adım 2: örnek işlevi `lib/api-examples/chat.ts`'e taşınır; adım 3: sohbet üreticisiyle birleşir; adım 4: kullanım metinleri `lib/models/services.ts`'e; adım 6: dosya silinir | `git grep -n "quickstartExamples\|MODEL_ROLES\|MODEL_USES\|ASSISTANT_USE\|ASSISTANT_MODEL\|api-keys/quickstart" -- frontend/src` | `quickstart.tsx` → adım 2, 6; `quickstart.test.ts` → adım 2'de `lib/api-examples/chat.test.ts`'e |
| `ragExamples` (`lib/rag-examples.ts`) | adım 2: `lib/api-examples/knowledge.ts`'e taşınır; adım 3: `search` Python / TypeScript karşılığı eklenir (curl metinleri aynı) | `git grep -n "ragExamples\|rag-examples" -- frontend/src docs ':!docs/planlar' ':!docs/denetim'` | `quickstart.tsx` → adım 2; `collections/components/api-panel.tsx` → adım 2 (yalnızca içe aktarma yolu); testi → `lib/api-examples/knowledge.test.ts` |
| `speechExamples`, `transcriptionExamples` (`features/voice/examples.ts`) | adım 2: `lib/api-examples/audio.ts`'e taşınır; adım 3: imzaya `model` parametresi, TypeScript, `os.environ` | `git grep -n "speechExamples\|transcriptionExamples\|voice/examples\|\"../examples\"" -- frontend/src` | `tts-panel.tsx:12,125`, `stt-panel.tsx:12,108` → adım 2 (yol), adım 3 (`useModelNames().tts ?? "<model>"`); testi → `lib/api-examples/audio.test.ts` |
| `playgroundSnippets`, `SnippetTarget` (`lib/playground-snippets.ts`) | adım 2: `lib/api-examples/chat.ts`'e taşınır; adım 3: tek sohbet üreticisi olur. Çıktı biçimi korunur: curl'de `"model": "<ad>"`, Python'da `model="<ad>"` | `git grep -n "playgroundSnippets\|SnippetTarget\|playground-snippets" -- frontend/src frontend/e2e` | `controls-parts.tsx:21-22,88` → adım 2, 3; `playground.spec.ts:52-54` (metin biçimi ve `pre` etiketleri korunur, kırılmaz); testi → `chat.test.ts` |
| `CodeDialog` (`voice/components/code-dialog.tsx`), `CodeDialog` (`components/shared/playground/controls-parts.tsx`) | iç sekmeler `ApiExampleTabs`'a geçer; ses penceresine TypeScript sekmesi gelir; pencere adları ve `pre` etiketleri ("Terminal", "Python", "TypeScript") aynı | `git grep -n "CodeDialog" -- frontend/src frontend/e2e` | `tts-panel.tsx`, `stt-panel.tsx`, `assistant-mode.tsx` (prop'lar aynı) → adım 3; `playground.spec.ts:50-54` kırılmaz |
| `Quickstart` (`features/api-keys/components/quickstart.tsx`) | içerik kısalır, başlık "Başlangıç kılavuzu" kalır | `git grep -n "Quickstart\|Başlangıç kılavuzu\|Quick start" -- frontend/src frontend/e2e` | `routes/_app/api-keys.tsx` (değişmez); `api-keys.spec.ts:14`, `i18n.spec.ts:21` kırılmaz → adım 6 |
| `CreatedView` (`create-key-dialog.tsx`) | anahtarın altına yeni `KeyUsage` bileşeni gelir | `git grep -n "CreatedView\|pre code\|Kopyaladım, kapat" -- frontend/src frontend/e2e` | `api-keys.spec.ts:35` (`pre code` → birden çok öğe) → adım 5 (test-engineer): `pre[aria-label="API anahtarı"] code`; `api-keys-panel.test.tsx` saplamasına `/playground/models`, `/models`, `/tenants/me` → adım 6 |
| `NAV_GROUPS`, `NavItem.to` (`app/navigation.ts`) | Entegrasyon'a `/models` | `git grep -n "NAV_GROUPS\|NAV_ITEMS\|NavItem\b" -- frontend/src` | `app-shell.tsx`, `routes/ops.tsx` (değişmez); rota ağacı `vite build` → adım 4 |
| `useModelNames`, `distinctModels`, `SAMPLING`, `useTenantLimits`, `limitLabel`, `formatLimit` | yeni kullanıcılar, davranış aynı | `git grep -n "useModelNames\|distinctModels\|SAMPLING\b\|limitLabel\|formatLimit" -- frontend/src` | mevcut kullanıcıları değişmez; adım 3, 4 |
| Çeviri anahtarları | eklenen: kart ve panel metinleri, hizmet kullanım metinleri, parametre açıklamaları (ses), "Ne için kullanacaksın?", "Tüm modeller", "Gelişmiş parametrelerle", "Modeller"; kalkan: Quickstart'ın sekme notları ve "Modeller ve asistanlar" (adım 6'da tek kullanıcı ölçülür); taşınan metinler aynı anahtarla kalır | `git grep -nF '"<metin>"' -- frontend/src ':!frontend/src/locales'` | `locales/en/models.json` (yeni) adım 4; `api-keys.json`, `voice.json`, mevcut dosyalar ilgili adımda; `i18n-keys.test.ts` farklı liste raporlarsa dur |
| `LIMIT_LABELS.search_per_minute` etiketi (`lib/limits/labels.ts:39`) | "Dakikada arama" → "Dakikada arama (kurum geneli; portal ve API birlikte)" (şart 4, yol a; kullanıcıya görünen metin her ekranda) | `git grep -n "Dakikada arama\|search_per_minute\|limitLabel\|customerLimits" -- frontend/src frontend/e2e` | kurum ayarları `tenant-summary.tsx`, operatör `limit-dialog.tsx`, `tenant-limits.tsx` (kod değişmez, metin değişir); `locales/en/ops.json:160` → adım 4; `labels.test.ts`'e etiket beklentisi → adım 4; e2e'de metin yok |
| `customerLimits(limits)` | `customerLimits(limits, keys = CUSTOMER_LIMITS)` (isteğe bağlı parametre; bugünkü çağrı aynı sonucu verir) | aynı arama | `tenant-summary.tsx:52` değişmez; `labels.test.ts:15` aynen + yeni anahtar listesi testi → adım 4 |
| `infra/limits.toml` `search_per_minute` yorumu | "anahtar başına" → "kurum başına" (yalnızca yorum) | `git grep -n "search_per_minute" -- infra docs ':!docs/planlar' ':!docs/denetim'` | docs/03:354, :1682 değişmez (doğru) → adım 9 (devops); docs/11:140 uygulayan sütununa RAG API'si → adım 10 (rag-engineer, şart 7); değer okunuşu ve kod değişmez |
| Ortam değişkeni `HISAR_API_KEY` (müşteriye görünen örnek metni; dış sözleşme değil) | → `FABREON_API_KEY` (K5) | Bugün › `HISAR_API_KEY` geçen yerler satırındaki arama | tek kaynak (`lib/api-examples/*` ve testleri) → adım 3; `controls-parts.tsx:102` `Trans` anahtarı ve `locales/en/assistants.json:91` → adım 3; `embed-snippets.ts`, `embed-snippets.test.ts`, `step-try.tsx:125-147` (`"sk-..."` → `"sk-…"`, S7; ad ve yer tutucu `lib/api-examples/snippet.ts`'ten içe aktarılır, şart 5) ve docs/10:374 → adım 7 (frontend-engineer); docs/03:1722, :1725, :1731, :1854, :1856, :1857 → adım 8 (public-api-engineer; :1731'deki tanımsız `api_key=HISAR_API_KEY` de `os.environ["FABREON_API_KEY"]` olur); `.claude/agents/public-api-engineer.md:132` ajan dışı, yönetici TL'ye ayrı commit olarak sunar. `X-Hisar-Model`, `x-hisar-*` başlıkları, kod içi adlar değişmez. E2E'de `HISAR_API_KEY` yok (arama boş) |
| Belgeler | | yukarıdaki satırlar | docs/03:532 → adım 1; docs/10:688 ("curl ve Python" → "curl, Python ve TypeScript; gerçek model adı") → adım 3; docs/10 yeni "### Modeller" bölümü ve design-dna › Ekran kalıpları satırı → adım 4; docs/10:218-225 → adım 6 |

Saklanan veri, göç, dış sözleşme (`api.*` uçları), başka modül sözleşmesi: **değişmez**. Değişen tek arka uç yüzeyi,
portalın iç ucu `GET /api/playground/models`'tir (K1); public-api-engineer onayı gerekmez, docs/03 › Dış sözleşme
değişiklikleri duyurusu gerekmez.

### Tasarım

**Model adı kuralı (karar ve gerekçe).** Müşteriye gösterilen örnekte modelin dışarıya görünen gerçek adı yazılır
(`hisar-…`), rol adı yazılmaz:
- docs/03:2036 düz model çağrısında gerçek adı ister. Rol adı (`strong`) LiteLLM takım izninde yoktur, çağrı başarısız
  olur.
- ANAYASA §7.5 "Model adı koda gömülmez" kuralı ön yüz kodu için de geçerlidir ve karşılanır: ad kodda sabit değildir,
  çalışma anında sunucudan (`models.toml` → uç) gelir.
- Ses API'si `model` alanını yok sayar (docs/03:1697). Örnekte yine aynı gerçek ad yazılır; bu ad yanıtın
  `X-Hisar-Model` başlığındaki adla aynıdır ve docs/10:225 ("rol adı görünmez") karşılanır.
- Ad yüklenmemişse ya da erişilemiyorsa `<model>` yer tutucusu kullanılır (bugünkü `quickstart.tsx:13` deseni).

**Adım 1 — arka uç (K1, şart 2).** Kural sözleşmede, `available_models` emsaliyle (`modules/inference/contract.py`):
```python
API_ROLES = ("strong", "medium", "embedding", "stt", "tts", "reranker")   # müşteriye gösterilen roller; reranker yalnızca ad (aramada kullanılır, /v1/rerank yolu yok)

@dataclass(frozen=True)
class ApiModel:
    """Müşterinin API'de gördüğü model (portal model sayfası, MH): rol, dışarıya görünen ad, tür, bağlam, vektör boyu."""
    role: str
    name: str
    kind: ModelKind
    context: int | None         # ses türlerinde (AUDIO_KINDS) None
    dimensions: int | None      # yalnızca gömme modelinde

def api_models(self, tenant_id: object) -> list[ApiModel]:   # ModelCatalog yöntemi
    """API_ROLES içinden katalogda olan ve `customer = true` roller; kiracı parametresi available_models gibi (§16, b)."""
```
Router (`playground.py`) yalnızca eşler: `[ModelOut.of(m) for m in catalog.api_models(principal.tenant_id)]`.

Kesin değer kümeleri ve alanlar:
- `role: Literal["strong","medium","embedding","stt","tts","reranker"]`;
- `kind: Literal["chat","embedding","transcription","speech","rerank"]`;
- `context: int | None = None`, `dimensions: int | None = None`.

Erişim haritası aynı kalır (`platform.catalog.view`).

**Tek örnek kaynağı — `frontend/src/lib/api-examples/`** (her dosya < 300 satır; saf işlevler, `translate` dışında
bağımlılık yok):

| Dosya | İçerik |
|---|---|
| `snippet.ts` | `type Snippets = { curl; python; typescript }`, `str` (JSON dizge değişmezi), `shellQuote`, `pyClient(base)` / `tsClient(base)` başlık satırları (`os.environ["FABREON_API_KEY"]`, `process.env.FABREON_API_KEY`), `KEY_ENV = "FABREON_API_KEY"`, `KEY_PLACEHOLDER = "sk-…"` (S7, K5); `embed-snippets.ts` ve `step-try.tsx` de bu ikisini buradan içe aktarır (şart 5) |
| `chat.ts` | `chatExample(base, { model, message, sampling?, sources? })`: düz model, asistan (`assistant:<ad>`, `sources` ile kaynak satırı) ve Playground. `sampling` verilince curl JSON'una girer. Python'da `top_p`, `presence_penalty`, `frequency_penalty` doğrudan argümandır; `top_k`, `min_p`, `repetition_penalty` `extra_body={…}` içine gider. TypeScript'te OpenAI dışı adlar ayrı değişkende tutulup yayılır (`const vllm = { top_k: …, min_p: … }` → `create({ …, ...vllm })`, S3); `// @ts-expect-error` yok. Anahtar değeri gerekirse yer tutucu `sk-…` (S7). Değerler modelin `default`'ları ("önerilen değerlerle") |
| `embedding.ts` | `embeddingExample(base, model)`: `input` dizisi; basit hâli tek metin, gelişmiş hâli toplu metin |
| `audio.ts` | `speechExample(base, model, settings)`, `transcriptionExample(base, model, { language, prompt, verbose })`; üç dil; ses stüdyosunun ayarları (hız, Türkçe okunuş) aynen; gelişmiş hâl: seslendirmede `response_format`, `speed`, `instructions`, `normalize`; tanımada `language`, `prompt`, `response_format: "verbose_json"`, `timestamp_granularities[]`. Parametre tablosunda yalnızca ad ve açıklama, sayısal aralık yok (S6) |
| `knowledge.ts` | `ragExamples` (`list`, `search`, `upload`, `status`; curl aynı) + `searchExample(base, collectionId)` üç dilde (Python `httpx` değil, standart `urllib.request`; TypeScript `fetch`): örnekte ek paket kurulumu gerekmez |

Örnek değerleri (`"Merhaba"`, `"tr"`, `"mp3"` …) üreticide adlı sabitlerdir; kısıt sayısı ya da model bilgisi
değildir.

**Hizmet kataloğu — `frontend/src/lib/models/services.ts`** (saf işlev) ve `lib/models/hooks.ts::useApiServices()`:
```ts
type ServiceId = "chat" | "embedding" | "transcription" | "speech" | "assistant" | "knowledge"
interface ApiService { id: ServiceId; title: string; use: string; models: ServiceModel[]; limits: LimitKey[]; example: (variant) => Snippets }
apiServices(playground: ModelOut[], available: AvailableModel[], limits: TenantLimits, baseUrl): ApiService[]
```
- **Ortak hız sınırı (şart 1).** Model kullanan her hizmetin (sohbet, vektör gömme, ses tanıma, seslendirme, asistan)
  anahtar listesine `team_rpm`, `team_tpm` girer (etiketler mevcut "Dakikada istek (kurum)", "Dakikada token (kurum)");
  not satırı "Kurumun bütün anahtarları birlikte; anahtarın kendi hız sınırı varsa o da uygulanır".
  `agent_calls_per_minute` hiçbir hizmette yok.
- **Sohbet.** `available` modelleri `distinctModels` ile tekilleşir; sunucuda tek kart çıkar, iki ayrı ad varsa panelde
  model seçici görünür. Bağlam ve `sampling` `/models`'ten gelir. Sınır satırları (B1):
  - "Girdi: <değer> token": `inputLimit(context, limits.request_input_tokens) = min(ikisi)` (`services.ts`'te saf işlev;
    biçim `formatLimit("request_input_tokens", değer)`; `request_input_tokens` 0 = sınırsız ise bağlam);
  - "Çıktı: <değer> token": `request_output_tokens`;
  - ardından `customerLimits(limits, ["team_rpm", "team_tpm"])`.

  Not satırı yok. Model bağlamı sınır değil özellik: kart çipi ve panel başlığı "Bağlam: <context> token". Sayılar
  sunucudan, ön yüzde sabit yok; Qwen4 bağlamı ya da kurum sınırı değişince kendiliğinden güncellenir.
- **Vektör gömme** (kart ve seçim adı, K4). Ad, bağlam ve boyut `/playground/models`'ten gelir (kullanım metni `{{dimensions}}` yer tutuculu).
- **Ses tanıma / seslendirme.** Yalnızca rol dönmüşse kart çıkar; sınırlar `stt_file_max_bytes` / `tts_input_chars` +
  ortak hız sınırı.
- **Asistan.** `assistant:document-assistant` + `assistant:<ad>` notu; sınır yalnızca ortak hız sınırı (`team_rpm`,
  `team_tpm`; şart 1).
- **Bilgi tabanı.** `searchExample`; sınırlar `search_per_minute` (etiket "Dakikada arama (kurum geneli; portal ve API
  birlikte)", S5), `document_max_bytes`, `upload_per_hour`; "Sıralama" satırı: `reranker` rolünün adı + "aramada
  kullanılır, doğrudan çağrılmaz" (rol dönmezse satır yok; K3, S4).
- Sınır satırları `customerLimits(limits, keys)` ile kurulur (yanıtta olmayan anahtar düşer, şart 6). Kurum ayarları
  sorgusu hatadaysa satırlar varsayılandan çizilmez; sayfa hata durumuna geçer (aşağıda).

Durum (şart 3): üç sorgu (`modelsQueryOptions`, `availableModelsQueryOptions`, `tenantQueryOptions`) toplanır. Biri
bekliyorsa yükleniyor, biri hatalıysa `ErrorState` ve "Tekrar dene" üçünü de yeniden ister. `useApiServices` sınırları
`useTenantLimits()` yerine doğrudan `tenantQueryOptions` verisinden okur (varsayılana düşmez). Anahtar penceresinde
(`KeyUsage`) aynı toplam kullanılır. Boş durum:
model listeleri boşsa (kurumda açık model yok), "Kurumunda açık model yok; operatör açınca burada görünür".

**Ortak bileşen — `components/shared/api-example/api-example-tabs.tsx::ApiExampleTabs`** `({ examples: Snippets,
advanced?: { checked; onChange } })` (adım 3'ten sonra her tüketici üç dilli):
- sekmeler curl · Python · TypeScript, `CodeBlock` etiketleri "Terminal", "Python", "TypeScript";
- `advanced` verilirse sekmelerin üstünde `Switch` "Gelişmiş parametrelerle".

İki `CodeDialog` ve yeni ekranlar bunu kullanır.

**Modeller sayfası.**
- Rota `frontend/src/routes/_app/models.tsx`; `validateSearch: z.object({ model: z.enum(SERVICE_IDS).optional()
  .catch(undefined) })`.
- Sayfa başlığı "Modeller", açıklaması "Kurumunda açık modeller ve hizmetler; her birinin API'den kullanımı."
- Üstte `base_url` `CodeBlock`; ızgarada `BrowseCard`.
- Panel `SidePanel plain wide`, `?model` ile açılır ve kapanır (`navigate({ search, replace: true })`). Panel sırası:
  1. başlık ve tür rozeti;
  2. gerçek ad (`CopyButton`, `translate="no"`);
  3. ne işe yarar;
  4. Sınırlar (`dl`);
  5. Parametreler tablosu (sohbet: `SAMPLING` etiketi ve açıklaması, aralık `formatDecimal(low)`–`formatDecimal(high)`,
     önerilen `formatDecimal(default)`; ses: ad + açıklama);
  6. Örnek (`ApiExampleTabs`, gelişmiş anahtarı);
  7. not: "Anahtarını `FABREON_API_KEY` ortam değişkenine koy" + `can(me, "platform.api_keys.view")` ise API anahtarları
     bağlantısı.
- Bileşenler `features/models/components/` altında: `models-page.tsx`, `service-card.tsx`, `service-panel.tsx`,
  `param-table.tsx`; her biri < 200 satır.
- Menü: Entegrasyon'da API anahtarlarının önünde `{ to: "/models", label: k("Modeller"), icon: BoxesIcon, perm:
  "platform.catalog.view" }` (K2). `CpuIcon` operatör konsolunda olduğu için farklı ikon seçildi.

**Anahtar penceresi — `features/api-keys/components/key-usage.tsx::KeyUsage`.**
- `CreatedView` içinde, anahtarın altında yer alır; yalnızca `can(me, "platform.catalog.view")` ise çizilir.
- `RadioGroup` (etiket "Ne için kullanacaksın?") `useApiServices()`'ten kurumda açık hizmetleri listeler; varsayılan
  Sohbet.
- Altında seçilen hizmetin basit örneği (`ApiExampleTabs`, gelişmiş anahtarı yok).
- "Tüm modeller" `<Link to="/models" search={{ model }} target="_blank" rel="noopener">` + görünür "yeni sekmede açılır"
  ikonu ve ekran okuyucu metni.
- Pencere `max-h-(--dialog-max-height) overflow-y-auto sm:max-w-2xl`. Model listesi yüklenirken `LoadingSkeleton
  rows={2}`; hata durumunda seçim yerine tek satır "Örnekler şu an yüklenemedi; Modeller sayfasına bak." (anahtar
  gösterimi etkilenmez).

**Kısa başlangıç kılavuzu.** `Quickstart` şunları içerir: başlık "Başlangıç kılavuzu", "API OpenAI uyumludur; mevcut
SDK'nda yalnızca adresi ve anahtarı değiştir." cümlesi, `base_url` `CodeBlock` ve `can(me, "platform.catalog.view")`
ise "Modeller ve örnekler" bağlantısı.

**Yama değildir, çünkü:** örnekler tek kaynaktan üretilir ve sunucu verisiyle doldurulur. OpenAI dışı parametreler
SDK'ların belgelenmiş yollarıyla verilir. Arka uç eklemesi var olan uca alan ekler, katalogdaki veriyi aynen döndürür
(`ModelCatalog.model/name/dimensions`). Hiçbir çerçeve atlatılmaz.

### Adımlar (adım başı commit)

Ön yüz adımlarında her commit'te: `npx tsc -b --noEmit`, `npx eslint <değişen dosyalar>`, `npx prettier --check src
e2e`, `npx vitest run <adımın dizinleri> src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts`.

0. **yönetici — TL'ye maket.** Kart ızgarası (1440 ve 390), açık panel (sohbet, gelişmiş anahtarı açık), anahtar
   penceresi (seçim + örnek). Depo dışında, kod yok. TL'nin maket yorumu yeni plan sürümü gerektiriyorsa (C) plan
   sürümü açılır; gerektirmiyorsa uygulamaya not olarak geçer.
1. **platform-engineer — `/playground/models` genişler (K1, S4).**
   - Dosyalar: `modules/inference/contract.py` (`API_ROLES`, `ApiModel`, `ModelCatalog.api_models`), `playground.py`
     (yalnızca eşleme), `conversations/schemas.py::ModelOut`, `test_playground_models_api.py`, yeni
     `tests/modules/inference/test_api_models.py`, docs/03:532
     (`[{role: strong|medium|embedding|stt|tts|reranker, name, kind: chat|embedding|transcription|speech|rerank, context?,
     dimensions?}]`; ses ve yeniden sıralama rolü yalnızca katalogda açıksa; reranker yalnızca adı için, genel API'de
     çağrılmaz).
   - `cd frontend && npm run gen:api`; bağlı dosyalar `openapi.json`, `api-types.gen.ts` (iletide `Bağlı dosya:`
     satırları).
   - Birim testi (`tests/modules/inference/test_api_models.py`, `parse` ile iki arka uç): aşağıdaki kurallar
     `ModelCatalog.api_models` üzerinde; `customer = false` model (guard) ve `API_ROLES` dışı rol (judge) listede yok.
   - HTTP testi (bugünkü dosya): yanıt `api_models` ile birebir, erişim `platform.catalog.view`. Kurallar:
     - vllm kataloğunda `stt` (`transcription`, `context: null`) ve `tts` (`speech`) döner;
     - gömmede `dimensions == catalog.dimensions()`, `context == 8192`;
     - sohbette `context` modelinkine eşit;
     - ollama kataloğunda ses rolü yok ve listede de yok;
     - vllm kataloğunda `reranker` (`rerank`, `context` modelinki) döner; ollama kataloğunda yok;
     - `guard` ve `judge` hiçbir katalogda listede değil.
   - Kapı: `uv run pytest -q tests/portal_api/api/test_playground_models_api.py tests/test_openapi_contract.py
     tests/test_access_map.py tests/test_architecture.py tests/modules/inference tests/contracts/inference`, iki ruff; ön yüz `npx tsc -b --noEmit && npx vitest run
     src/i18n-keys.test.ts src/enum-maps.test.ts src/lib/models`.
2. **frontend-engineer — taşıma (davranışsız, §4.2.12).**
   - Taşınanlar: `lib/rag-examples.ts` → `lib/api-examples/knowledge.ts`; `features/voice/examples.ts` →
     `lib/api-examples/audio.ts`; `lib/playground-snippets.ts` ve `quickstartExamples` → `lib/api-examples/chat.ts`.
   - Her biri kendi testiyle; test gövdeleri ve beklentileri aynen, yalnızca içe aktarma yolu değişir.
   - Tüketicilerin içe aktarma yolları güncellenir: `quickstart.tsx`, `api-panel.tsx`, `tts-panel.tsx`, `stt-panel.tsx`,
     `controls-parts.tsx`.
   - `quickstart.ts`'te yalnızca `MODEL_*` / `ASSISTANT_*` kalır.
   - Test: taşınan testler aynen yeşil; `npx vitest run src/lib/api-examples src/features/api-keys src/features/voice
     src/features/collections src/components/shared/playground src/features/assistants/components`.
3. **frontend-engineer — tek kaynak ve yeni örnekler (danışılan public-api-engineer: örnek metni dış sözleşmeye uygun
   mu).**
   - Tasarım › Tek örnek kaynağı uygulanır: `snippet.ts`, birleşik `chatExample`, `embedding.ts`, `audio.ts` (model
     parametresi, TypeScript, `os.environ`), `knowledge.ts::searchExample`; `ApiExampleTabs`.
   - İki `CodeDialog` `ApiExampleTabs`'a geçer; ses panelleri `useModelNames().tts / .stt ?? "<model>"` ile adı verir.
   - Ortam değişkeni `FABREON_API_KEY` (K5): `snippet.ts` tek yerde; `controls-parts.tsx:102` `Trans` metni "… ve
     <code>FABREON_API_KEY</code> ortam değişkenine koy" ve `locales/en/assistants.json` karşılığı.
   - docs/10:688 güncellenir.
   - Testler (birim, `lib/api-examples/*.test.ts`):
     - her örnekte base URL ve verilen ad var; `FABREON_API_KEY` var; `sk-` ardından harf / rakam yok (`/sk-[A-Za-z0-9]/`),
       yer tutucu varsa `sk-…` ve "hisar" içermez (S7); `FABREON_API_KEY` var, `HISAR_API_KEY` yok (K5); `"strong"`, `"tts"`, `"stt"` yok;
     - Python örnekleri `import os` ile başlar;
     - curl gövdesi `JSON.parse` ile geçerli;
     - gelişmiş sohbet: Python'da `top_k` `extra_body` içinde, `top_p` doğrudan argüman; TypeScript'te `top_k` ayrı
       `const vllm = {…}` değişkeninde ve çağrıda `...vllm`, `@ts-expect-error` yok (S3); üretilen TypeScript örneği
       openai-node tipleriyle derlenir (adımda scratchpad'de bir kez `tsc --noEmit`, sonucu commit iletisine);
     - Playground çıktısı `"model": "assistant:ik"` ve `model="assistant:ik"` biçiminde (e2e sözleşmesi);
     - seslendirmede `normalize: false` Python'da `extra_body`'de; tanımada TypeScript `fs.createReadStream`;
     - taşınan testler aynen.
   - Bileşen: `ApiExampleTabs` sekme ve `pre` etiketleri; anahtar değişince örnek gelişmiş hâle geçer; ses
     `CodeDialog`'da gerçek ad görünür, ad yokken `<model>` görünür.
   - Görsel: Ses stüdyosu "Kodu göster", Playground "Kodu al" (1440, 390).
4. **frontend-engineer — hizmet kataloğu ve Modeller sayfası.**
   - Dosyalar: `lib/models/services.ts`, `useApiServices`, `features/models/components/*`, `routes/_app/models.tsx`,
     menü, `locales/en/models.json`, `lib/limits/labels.ts` (`search_per_minute` etiketi, `customerLimits` anahtar
     parametresi), `locales/en/ops.json`.
   - docs/10 yeni "### Modeller" bölümü (Entegrasyon menüsünde, izin, kartlar, panel, `?model=`, dört durum).
   - `docs/design-dna.md` › Ekran kalıpları'na satır: "**Model kataloğu** | Modeller | kart ızgarası (ad, tür rozeti,
     gerçek ad mono, tek satır kullanım), ayrıntı sağdan panelde (sınırlar, parametreler, örnek)".
   - `npx vite build`, sonra `tsc`.
   - Testler:
     - `services.test.ts` (saf):
       - sunucu benzeri girdide 6 hizmet;
       - aynı ada giden `strong` / `medium` tek sohbet kartı, iki ayrı adda iki model;
       - ses rolü yoksa ses kartı yok;
       - kart adı "Vektör gömme"; metin sunucudaki `dimensions`'ı gösterir (1024 dışı değerle);
       - sohbet sınırları (B1): kurum `request_input_tokens` < bağlam → "Girdi" kurum değeri; bağlam < kurum sınırı →
         "Girdi" bağlam; `request_input_tokens` 0 → bağlam; "Çıktı" `request_output_tokens`; bağlam yalnızca çipte
         ("Bağlam: … token"), sınır satırlarında yok; not satırı yok (iki farklı değer setiyle; sabit yok);
       - model kullanan beş hizmette `team_rpm` ve `team_tpm` satırı var, Asistan dahil hiçbir hizmette
         `agent_calls_per_minute` yok (şart 1);
       - Bilgi tabanında `reranker` dönünce "Sıralama" satırı adıyla, dönmeyince satır yok;
       - arama sınırı etiketi "kurum geneli" der;
       - ses hizmetlerinde parametre satırlarında sayı yok (S6);
       - sınır satırı yanıttaki değerle, yanıtta olmayan anahtar satırsız;
       - parametre aralığı sunucu şemasından (farklı low / high ile).
     - `routes/_app/models.test.tsx` (`renderRoute`):
       - yükleniyor iskeleti;
       - hata + "Tekrar dene" üç sorguyu (iki model + `/tenants/me`) yeniden ister;
       - yalnızca `/tenants/me` hatada → hata durumu (sınır bölümü varsayılanla çizilmez; şart 3);
       - boş durum;
       - dolu ızgara;
       - `?model=speech` paneli "Seslendirme" başlığıyla açar;
       - `?model=xyz` paneli açmaz;
       - panel kapanınca adresten `model` düşer;
       - sohbet panelinde "0,05 – 1" ve önerilen "0,95";
       - gelişmiş anahtarı örneği değiştirir.
     - Menü: `platform.catalog.view` yokken "Modeller" görünmez (app-shell / app-layout testi).
     - `labels.test.ts`: `limitLabel("search_per_minute")` yeni etiket; `customerLimits(limits)` bugünkü sonucu verir,
       `customerLimits(limits, ["team_rpm"])` yalnızca o satırı (şart 4, 6).
     - `locales/en/ops.json:160` yeni etiketin İngilizcesi; `npx vitest run src/lib/limits src/features/ops
       src/features/tenant` da.
     - `npx vitest run src/lib/models src/features/models src/routes src/app`.
   - Görsel: dört durum, panel (sohbet, ses), 1440×900 ve 390×844, klavye ve odak.
5. **test-engineer — e2e anahtar seçicisi (koşulmaz).** `api-keys.spec.ts:35` `dialog.locator("pre code")` →
   `dialog.locator('pre[aria-label="API anahtarı"] code')`. Kapı: `npx prettier --check src e2e`, `npx tsc -b
   --noEmit`. Danışılan: frontend-engineer. Bu seçici bugünkü pencerede de tek öğe bulur, adım 6'dan önce gelir.
6. **frontend-engineer — API anahtarları.**
   - `Quickstart` kısalır; `KeyUsage` eklenir; `features/api-keys/quickstart.ts` ve testi silinir; kalkan çeviriler
     silinir; docs/10:218-225 güncellenir ("Yanında kısa başlangıç kılavuzu: `base_url` ve Modeller bağlantısı.
     Anahtar bir kez gösterilirken 'Ne için kullanacaksın?' seçimi ve seçilen hizmetin tek örneği; 'Tüm modeller' yeni
     sekmede").
   - Testler (`api-keys-panel.test.tsx`; saplamaya model ve kurum uçları eklenir):
     - oluşturulunca radyo grubu "Ne için kullanacaksın?" görünür, Sohbet seçilidir;
     - örnekte sunucu adı ve `$FABREON_API_KEY` var, anahtar (`sk-gizli-123`) örnekte yok;
     - "Seslendirme" seçilince `/audio/speech`; "Vektör gömme" seçilince `/embeddings`;
     - "Tüm modeller" `href="/models?model=speech"`, `target="_blank"`;
     - izin yokken seçim yok; tekrar edilen istekte (`key: null`) seçim var;
     - mevcut dört test aynen yeşil.
   - Yeni `quickstart.test.tsx`: adres ve bağlantı görünür; izin yokken bağlantı yok.
   - Görsel: API anahtarları sayfası ve anahtar penceresi (1440, 390; pencere içi kayma).
7. **frontend-engineer — tek kaynak dışındaki örneklerde Fabreon anahtarı (K5).** `features/assistants/embed-snippets.ts`
   (üç dil), `wizard/step-try.tsx:125-147` (`export FABREON_API_KEY="sk-…"`, S7); ikisi de `KEY_ENV` ve
   `KEY_PLACEHOLDER`'ı `lib/api-examples/snippet.ts`'ten içe aktarır (şart 5); docs/10:374 ("anahtar
   `FABREON_API_KEY` değişkeninden"). Test: `embed-snippets.test.ts:14,18,19` beklentileri `FABREON_API_KEY`'e geçer ve
   `HISAR_API_KEY` geçmediği eklenir (beklenti daralmaz); `step-try.tsx`'in testi yok (ölçüldü) → yeni
   `wizard/step-try.test.tsx` (bileşen): API sekmesindeki kodda `FABREON_API_KEY` var, `HISAR_API_KEY` ve `sk-` + harf / rakam
   yok. `npx vitest run src/features/assistants`. Sonra `git grep -n "HISAR_API_KEY" -- frontend` boş.
8. **public-api-engineer — docs/03 örneklerinde Fabreon anahtarı (K5).** docs/03:1722, :1725, :1731, :1854, :1856,
   :1857: `$HISAR_API_KEY` → `$FABREON_API_KEY`; :1731 Python `api_key=os.environ["FABREON_API_KEY"]` (`import os`
   ile). Sahiplik: docs/03 dış API bölümleri ve örnek istemciler public-api-engineer'ın (team-workflow matrisi);
   danışılan yüzeyin sahibi voice-engineer. Ayrı dış sözleşme onayı ve docs/03 › Dış sözleşme değişiklikleri duyurusu
   (ADR-099) gerekmez: değişen yalnızca istemci tarafındaki örnek değişken adı; uç, başlık, alan, hata kodu aynı.
   Kapı: `git grep -n "HISAR_API_KEY" -- docs/03-api-sozlesmesi.md docs/10-portal-tasarim.md` boş; belge yazımı.
9. **devops — `infra/limits.toml:143` yorumu (S5).** "RAG API'sinde dakikada arama (anahtar başına)" → "dakikada arama
   (kurum başına; portal araması ve RAG API'si aynı kova)". Yalnızca yorum; değer ve anahtar aynı, yeniden kurulum
   gerekmez. Kapı: `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` (değişmez), `git diff` yalnızca
   yorum satırı. Belge tüketicisi: docs/03:1682 doğru; docs/11:140 adım 10'da.
10. **rag-engineer — docs/11:140 (şart 7).** `search_per_minute` uygulayan sütunu: "portal-api arama denemesi ve RAG
    API'si `POST /v1/search` (kurum başına tek kova: `knowledge/services/collection_search.py:25`,
    `public_api.py:75`)". Sahip: kısıtı uygulayan kod knowledge modülünde (alan belgesi değişen / uygulayan kodun
    sahibi). Yalnızca belge; kapı: belge yazımı.
11. **Hat sonu.** `reviewer`; tek tam koşu (`frontend-gates`: `npm run gen:types` + `git diff --exit-code`, `tsc -b`,
   `lint`, `prettier --check src e2e`, `vitest run`, `vite build`; `backend-gates` tam koşusu);
   teslim kapısı (`auditor`); TL onayıyla push. E2E yok.

### Anayasa / ADR etkisi

Yok. Yeni bağımlılık yok. `.claude/agents/public-api-engineer.md:132` örneğindeki `$HISAR_API_KEY` ajan dışıdır;
yönetici TL'ye ayrı commit olarak sunar (bu planın adımı değil). Portalın iç ucuna alan eklenir (docs/03 aynı commit'te); dış sözleşme ve kural kapsamı
değişmez. `docs/design-dna.md` alan belgesi olarak adım 4'te güncellenir.

### Doğrulama

- Kapılar: `frontend-gates`; adım 1'de `backend-gates` hedefli testleri ve ön yüz tüketici ölçütü (`tsc -b`,
  `i18n-keys`, `enum-maps`).
- Görsel: `.claude/agents/frontend-engineer.md` › Görsel doğrulama; 1440×900 ve 390×844; dört durum; klavye, odak,
  yatay taşma; anahtar penceresinde iç kayma; Vercel kontrol listesi adım 6 sonunda.
- Elle kontrol (yerel, sunucu yok): örneklerin Python'u `python3 -c "import ast; ast.parse(...)"` ile, TypeScript'i
  `tsc --noEmit` ile sözdizimi düzeyinde denetlenebilir; birim testi curl JSON'unu doğrular. Gerçek çağrıyla deneme TL
  isterse sunucuda.
- Teslim kapısı: `auditor`, push'tan önce.

### İzleme

| TL isteği | Madde |
|---|---|
| "anahtar oluşturmada ses, doküman, sonra modellerin … kullanım örnekleri" | Ne değişir 3; Tasarım › Anahtar penceresi; adım 6 |
| "(ses, llm, gelişmiş parametrelerle birlikte …)" | Ne değişir 1; Tasarım › Tek örnek kaynağı (`chat.ts` sampling, `audio.ts` gelişmiş); adım 3, 4 |
| "daha rafine ve tekil vermek lazım" | Model seç → tek örnek; hizmet başına tek örnek; Kabul ölçütü 3 |
| "model hub mantığına uymalı" | Modeller sayfası; adım 4 |
| "hemde daha efektif olur" | Tek kaynak (dört dosya → bir klasör); kısa başlangıç kılavuzu; adım 2, 3, 6 |
| TL kararı (1) ayrı Modeller sayfası; başlangıç kılavuzu ve anahtar penceresi yönlendirir; ses stüdyosu ve koleksiyon API sekmesi aynı kaynağı kullanır | Ne değişir 1, 2, 4; adım 2–4, 6 |
| TL kararı (2) model seç → tek örnek, "Tüm modeller" bağlantısı, anahtar koda gömülmez | Ne değişir 3; S2; adım 6 testleri |
| (yönetici) `GET /models` ses, reranker, roller döndürüyor mu; tercih arka uç değişmeden | Bugün › Portal model uçları; K1; K3; adım 1 |
| TL kararı K1 "Evet, iç uç genişlesin (Önerilen)" | TL kararları; Tasarım › Adım 1; adım 1 |
| TL kararı K2 "Modelleri görebilen herkes (Önerilen)" | TL kararları; Tasarım › Modeller sayfası (menü izni) ve Anahtar penceresi (`KeyUsage` izni); adım 4 menü testi, adım 6 izin testleri |
| TL kararı K3 "Ayrı kart yok (Önerilen)" | TL kararları; Tasarım › Hizmet kataloğu (Bilgi tabanı satırı); adım 1 testi (reranker listede yok), adım 4 `services.test.ts` |
| TL "Onaylı (Önerilen)"; K4 "Vektör gömme (Önerilen)" | Durum satırı; TL kararları; Tasarım › Hizmet kataloğu; adım 4, 6 testleri |
| B1 TL (aynen) "… girdi 1 milyon, çıktı şu kadar diyip geçelim" + yönetici yorumu | Sayfa 1 › B1; Kabul ölçütü; Tasarım › Hizmet kataloğu (Sohbet); adım 4 testi |
| TL: model adı öneki `hisar-` kalksın (ayrı iş, dış sözleşme) | Sayfa 1 › Ayrı işler; kapsam dışı |
| Yönetici kararları S3–S7 (maket bulguları) | Yönetici kararları tablosu; Bugün › Arama kısıtının kapsamı; Tasarım (`chat.ts`, `snippet.ts`, `audio.ts`, Bilgi tabanı); adım 1, 3, 4, 9 |
| "Key'in adı da Hisar API key olmasın, fabreon api key olsun" | K5; Bugün › `HISAR_API_KEY` geçen yerler; Etki haritası; adım 3, 7, 8 |
| TL: Qwen4 bağlamı 1M (ayrı iş) | Sayfa 1 › Ayrı işler; kapsam dışı |
| Yönetici kararları S1, S2 | Yönetici kararları tablosu; adım 4 (`?model=`), adım 6 (`target="_blank"`) |
| (yönetici) gerçek ad mı rol mü, docs/03 ve ADR-026 | Tasarım › Model adı kuralı |
| (yönetici) docs/10 menüsü, design-dna, dört durum, 1440 / 390 | Adım 4, 6; Doğrulama |
| (yönetici) e2e seçicileri etki haritasında | Bugün › E2E; Etki haritası; adım 5 |
| (yönetici) maket adım 0 | Adım 0 |

#### Şart → madde (sürüm 3 kaydı, `docs/denetim/2026-12-08-mh-tasarim.md`)

| Şart | Madde |
|---|---|
| 1 [YÜKSEK] Asistan kartında `agent_calls_per_minute` yok; API'de uygulanan `team_rpm` / `team_tpm` | Bugün › API'de uygulanan hız sınırları; Tasarım › Ortak hız sınırı, Asistan; Kabul ölçütü; adım 4 `services.test.ts` |
| 2 Rol seçimi ve alan kuralı `ModelCatalog`'da, router yalnızca eşler | Tasarım › Adım 1 (`api_models`, `ApiModel`); Etki haritası ilk satır; adım 1 (birim testi `tests/modules/inference/`) |
| 3 `tenantQueryOptions` dört durum toplamında, "Tekrar dene" üçünü | Tasarım › Durum; Kabul ölçütü; adım 4 `models.test.tsx` |
| 4 Arama etiketi yolu (a), etkilenen ekranlar | Hazır çözüm notu › Sınırlar; Etki haritası (`LIMIT_LABELS` satırı); adım 4 (`labels.ts`, `ops.json`, `labels.test.ts`) |
| 5 `embed-snippets.ts`, `step-try.tsx` `snippet.ts`'ten içe aktarır | Tasarım › `snippet.ts`; Etki haritası; adım 7 |
| 6 `customerLimits` yeniden kullanılır / genelleşir | Hazır çözüm notu; Tasarım › Hizmet kataloğu; Etki haritası; adım 4 testi |
| 7 docs/11:140'a RAG API'si | Etki haritası; adım 10 |
| Öneri 1 (girdi satırı metni) | Sayfa 1 › B1 (TL kararı + yönetici yorumu) |
| Öneri 3 (`ApiExampleTabs` birleşimi) | Hazır çözüm notu; Tasarım › Ortak bileşen (birleşim kalktı) |
| Öneri 2 (model öneki `hisar-`) | Plana girmez; TL ayrı iş olarak istedi (Sayfa 1 › Ayrı işler) |
| Öneri 4, 5 (sürüm sayısı, adım 9 kapsamı) | Durum satırı; yönetici teslim raporu |

### Sürüm geçmişi

- **Sürüm 1 (2026-12-08):** ilk sürüm (TL'ye sunuldu, commit edilmedi).
- **Sürüm 2 (2026-12-08):** TL kararları K1 (iç uç genişler), K2 (`platform.catalog.view`) ve K3 (yeniden sıralama için
  ayrı kart yok) öneri yönünde işlendi, alternatifler reddedildi. Sayfa 1'deki soru bölümü "TL kararları" tablosuna,
  S1 ve S2 "Yönetici kararları" tablosuna dönüştü. Adım 1 koşulsuz oldu ("K1 evetse" ve yer tutucu yolu kalktı).
  İzleme tablosuna karar satırları eklendi. Durum: maket (adım 0) sonrası TL plan onayı bekliyor.
- **Sürüm 3 (2026-12-08):** maket gösterildi; TL planı onayladı ("Onaylı (Önerilen)") ve kart adını "Vektör gömme"
  seçti (K4). Sohbet kartında geçerli girdi (min(kurum sınırı, model bağlamı) + neden, bağlam ayrı satır). Maket
  bulguları yönetici kararı S3–S7: TypeScript'te ayrı değişkenden yayma (`@ts-expect-error` yok), K1 genişlemesine
  `reranker` adı (Bilgi tabanında "Sıralama"), `search_per_minute` kurum başına ölçüldü ve `limits.toml` yorumu için
  adım 9 (devops), ses aralıkları eklenmez, anahtar yer tutucusu `sk-…`. Qwen4 1M bağlam ayrı iş olarak not edildi.
  TL ek isteği K5: ortam değişkeni `FABREON_API_KEY` (tek kaynak adım 3; sitene göm ve koşu API'si adım 7; docs/03
  adım 8, public-api-engineer); API başlıkları ve kod içi adlar Hisar kalır.
- **Sürüm 4 (2026-12-08):** sürüm 3 @ 01e922c5 ŞARTLI UYGUN; yedi şart işlendi (şart tablosu). Asistan kartından
  `agent_calls_per_minute` kalktı, model kullanan kartlara `team_rpm` / `team_tpm`; `ModelCatalog.api_models` +
  `ApiModel` (router yalnızca eşler); sayfa durumu üç sorgu; arama etiketi `LIMIT_LABELS`'ta (yol a);
  `customerLimits(limits, keys)`; `snippet.ts` dışa aktarımları adım 7'de; docs/11:140 adım 10 (rag-engineer), hat sonu
  11. `ApiExampleTabs` birleşim tipi kalktı (öneri 3). Sohbet sınır metni TL'ye B1 sorusu. Sayfa 1'e "Sürüm 3'ten bu
  yana değişenler". TL onayı 2026-12-08 ("Onaylı (Önerilen)"). B1 kapandı (TL kararı + yönetici yorumu, B türü,
  sürüm açmaz): sohbet kartında "Girdi: min(kurum, bağlam)" ve "Çıktı" iki satır, bağlam çipte, not yok; alternatif
  tanımı kaldırıldı. Ayrı işler notuna `hisar-` önekinin kaldırılması eklendi (dış sözleşme, kapsam dışı).
