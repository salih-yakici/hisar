# Ajan harness mimarisi

> Durum: **onaylandı (2026-10-10)**, uygulama aşamalı (§9). Kararlar: ADR-041 (harness), ADR-042 (yalıtılmış
> çalışma ortamı), ADR-043 (asistan yaşam döngüsü). `docs/07-ajan-katmani.md`'nin yerini H0 ile alır.
> Kararlar (2026-10-10, kullanıcı): hazır harness kullanılır; sandbox baştan tam tasarlanır; API'de yazma asistan
> ayarıyla açılır; gömülü pencerede kurum açabilir (önce denenir); asistanların sürüm + yayın yaşam döngüsü olur;
> platform skill deposu + kurumun kendi skill'leri; model sorunu ayrı (büyük model geliyor), kurgu sağlam olsun.

## 1. Neden

Bugünkü ajan katmanı doküman asistanı için yazıldı; MCP ve onaylı yazma sonradan eklendi. Jira denemesindeki
sorunların (kaynak koruması, doküman biçimi skill'leri, düzeltmesiz döngü, bağlamı dolduran araç şemaları, görünmeyen
araç girdileri, yalnızca portalda onay) ortak kökü bu. Hedef: **Hisar bir ajan platformu**; doküman araması
yeteneklerden biri. Her asistan aynı harness'te, sürümlü, test edilip yayınlanarak, portaldan ve API'den çalışır.

## 2. Temel: hazır harness, bizim politikamız

> **Kısmen geçersiz — ANAYASA §6, §14, ADR-055.** Deep Agents'ın araçlarını ve ara katmanlarını kapatıp kendi
> yürütücüsünü yazma yaklaşımı geçersizdir; harness LangChain `create_agent` + kendi ara katmanlarımız üzerine taşındı
> (**H20, ADR-059**; güncel yapı docs/07). Aşağıdaki tarihçe olduğu gibi kalır.

**Seçim: LangChain Deep Agents** (MIT; LangChain `create_agent` + middleware + LangGraph üzerinde). Claude Code /
Claude Agent SDK'nın kalıplarını izler; ihtiyacımızın çoğu kutudan çıkar:

| İhtiyaç | Deep Agents / LangChain'de | Bizim eklediğimiz |
|---|---|---|
| Döngü (model ⇄ araç) | `create_agent` / `create_deep_agent` | — |
| Planlama | yapılacaklar aracı (todo) | — |
| Skill'ler (`SKILL.md`, aşamalı yükleme) | skill middleware / ayrıştırıcı | depo (platform + kurum), sürüm, onay |
| İnsan onayı | `interrupt_on` + checkpointer + `Command(resume=…)` | kanal politikası, onay kartı, API `requires_action` |
| Bağlam özetleme | Summarization middleware | bütçe kısıtları (`limits.toml`) |
| Araç seçimi (çok araç) | araç seçme middleware'i | MCP araç dizini |
| Dosya sistemi / betik | backend arayüzü (sandbox) | **kendi sandbox backend'imiz** (§5) |
| Alt ajan | `task` aracı | izin profili alt ajana da geçer |
| Model | LangChain sohbet modeli | LiteLLM'e (OpenAI uyumlu) müşterinin anahtarıyla (ADR-009) |

Bizim yazdığımız **middleware**'ler (harness'i değiştirmeden takılır):
- **Kiracı ve kimlik**: her çağrı kiracı süzgeçli; model ve MCP çağrıları müşterinin anahtarıyla.
- **İzin politikası**: her araç çağrısından önce izinli / onay gerekli / yasak (§4).
- **Doküman dayanağı**: doküman araçları kullanıldıysa atıf denetimi (bugünkü kaynak koruması, yalnızca orada).
- **Araç sonucu biçimi**: boş sonuç ve hata modele açık metin + ipucu (bağlantı kartından / skill'den).
- **Olaylar**: delta, araç başladı/bitti (girdi özeti dahil), onay gerekli, bitti — portal ve API aynı olaylar.
- **Koruma (ADR-019)** ve **koşu özeti (ADR-031)**: bugünkü gibi, içeriksiz.

Bağımlılık değişikliği (onay gerekli): `deepagents`, `langchain`, `langchain-openai` eklenir; docs/07'deki
"LangChain model sarmalayıcısı kullanılmaz" kararı kalkar. Ayrıntılar (Python API'sinde skill ve sandbox
parametreleri) uygulamadan önce sürüm sabitlenip doğrulanır.

## 3. Talimat, skill ve araçlar

### 3.1 Sistem talimatı katmanları
1. **Harness talimatı** (platformun, sürümlü): araç kullanımı, belirsizlikte sor, boş sonuç / hatada yeniden dene
   ya da açıkça söyle, yazmada öner-onay, uydurmama.
2. **Kurum talimatı** (tüm asistanlara: dil, hitap).
3. **Asistan talimatı** (görev).
4. **Skill dizini**: yalnızca ad + açıklama (gövde gerekince yüklenir).
5. **Ortam**: tarih, kanal, kullanıcı (portalda), bağlantılar ve bağlantı bilgileri (site, proje). En sonda (BG):
   istekten isteğe değişir; önündeki sabit bölümler önek önbelleğinde ortak kalır.

### 3.2 Skill deposu
- **Biçim**: Agent Skills standardı — klasör, `SKILL.md` (ön bilgi: `name`, `description`, `version`,
  isteğe bağlı `allowed-tools`) + gövde + ek dosyalar (şablon, örnek, referans, **betik**). Betikler yalnızca
  sandbox'ta çalışır (§5).
- **Platform deposu** (`catalog/skills/`, sürümlü, bizim; başlangıç: `jql-writing`, `jira-issue-management`,
  `contract-review`, `excel-report`, `formal-correspondence`, `document-summary`; bugünkü 6 biçim skill'i burada "biçim"
  türü olarak kalır).
- **Kurum deposu**: kurum yöneticisi yazar ya da içe aktarır (zip / git adresi). Kurum skill'i taslak → kurum
  yöneticisi onayı → yayınlanmış sürüm. İçerik ve betik kurumundur; denetim kaydı içeriksiz.
- **Güvenlik**: skill araç izni vermez (yalnızca `allowed-tools` ile daraltır); betik her zaman sandbox'ta;
  içe aktarılan skill'de istem enjeksiyonu riski kullanıcıya gösterilir.
- **Bağlantı kartları skill önerir**: Atlassian bağlanınca `jql-writing` önerilir.

### 3.3 Araçlar
- **Kaynaklar**: yerleşik (doküman ara/oku, hesap, dosya oluştur…), MCP (bağlantılar, LiteLLM üzerinden),
  sandbox (dosya sistemi, betik çalıştırma), harness (todo, alt ajan, kullanıcıya sor).
- **Çok araç**: araç dizini + araç seçimi middleware'i; şemalar ihtiyaç anında. Kırpma kalkar.
- **Sonuç sözleşmesi**: `{durum: ok|bos|hata, ozet, veri, ipucu?}`. Bağlam için kısaltılan ya da özetle düşen
  çıktı koşunun grafik durumunda kalır (her kanalda; sandbox dosyası yok); modele başvurulu yer tutucu gider, tamamı
  `read_tool_result(ref)` ile aynen okunur (BG). Koşu içinde önce eski çıktılar durumda kayıpsız temizlenir, özet
  ancak sonra (BGD sürüm 5; docs/07 › Bağlam bütçesi).
- **Şeffaflık**: kullanıcı kendi sohbetinde her adımın aracını, **girdisini** (ör. JQL) ve sonuç özetini görür.

## 4. İzin katmanı ve kanallar

Her araç çağrısı: **izinli · onay gerekli · yasak**. Girdiler: aracın türü (okuma / yazma / yıkıcı / betik),
kurum izni, asistan izni, **kanal politikası**, kurum kuralları (kanca: "SCRUM dışına yazma yok" gibi).

| Kanal | Okuma | Yazma | Onaylayan |
|---|---|---|---|
| Portal sohbeti | izinli | onay gerekli | sohbetteki kullanıcı |
| API | izinli | **asistan ayarı**: kapalı (varsayılan) / onay gerekli / izinli listede otomatik | çağıran uygulama: `requires_action` → `POST /v1/runs/{id}/actions/{aid}` |
| Gömülü pencere | izinli | **kurum açabilir**: kapalı (varsayılan) / onay gerekli | penceredeki son kullanıcı (pencerede onay kartı) |
| Taslak önizleme | izinli | **kuru çalıştırma** (varsayılan) | deneyen yönetici |
| Değerlendirme | izinli (kayıtlı yanıtlar) | yasak, "onay istendi" olarak puanlanır | — |

- Onayda çalıştırma **durur** (LangGraph interrupt), durum Postgres checkpointer'da (RLS); karar gelince
  **kaldığı yerden** sürer (bugünkü "yeni tur" yaklaşımı kalkar).
- **Kuru çalıştırma (dry-run)**: yazma aracı çağrılmış gibi gösterilir, gerçek sisteme gitmez; taslak
  önizlemede ve değerlendirmede varsayılan. Görünür olmak zorunda: önizlemenin üstünde kalıcı not ("Kuru
  çalıştırma: yazma işlemleri gerçek sisteme gitmez"), onay kartında ve adımda **KURU** rozeti, modele giden
  sonuçta "kuru çalıştırma, işlem yapılmadı" ibaresi (model "oluşturuldu" demesin). Böylece gömülü penceredeki
  yazma üretime açılmadan denenir.
- Otonomi kademeleri (docs/07) bu katmanda: salt okunur → taslak → onaylı → izinli listede otomatik.

## 5. Yalıtılmış çalışma ortamı (sandbox) — baştan

Skill betikleri, veri dönüştürme, dosya üretme (Excel, PDF), kod yorumlama burada çalışır. **Veri binadan
çıkmaz**: bulut sandbox'ları (Modal, Daytona, E2B bulut) kullanılmaz.

- **Servis**: `sandbox-service` (Compose'ta ayrı konteyner, aynı sunucu — başka sunucu yok). agent-service ona
  Deep Agents'ın sandbox backend arayüzüyle bağlanır: `execute(komut)`, dosya oku/yaz/listele. Ayrı makine / VM
  olursa yalnızca adres değişir.
- **Yalıtım**: her çalıştırma (ya da konuşma) için kısa ömürlü **gVisor (runsc)** konteyneri; ileride daha sıkı
  gerekirse Firecracker / Kata. Konteyner: root değil, salt okunur kök, `tmpfs` çalışma alanı, seccomp, CPU /
  bellek / süre / disk / süreç sayısı sınırı (`limits.toml`), ağ **kapalı**.
- **Ağ**: varsayılan yok. Skill ağ isterse yalnızca çıkış vekilinden (ADR-021'deki gibi) ve izinli adreslere.
  İç ağ (Postgres, Redis, LiteLLM, Keycloak) hiçbir koşulda erişilemez.
- **Dosyalar**: girdi dosyaları (sohbet ekleri, koleksiyon belgeleri) yalnızca çağrının yetkisiyle kopyalanır;
  çıktılar kurumun nesne deposuna (RustFS, kiracı öneki) ve sohbete "indir" olarak. Çalışma alanı çalıştırma
  bitince silinir.
- **İmaj**: sürümlü, sabitlenmiş temel imaj (Python + yaygın kütüphaneler: pandas, openpyxl, reportlab…);
  kurum paket kuramaz (ilk sürüm), ek paket ihtiyacı imaj sürümüyle gelir.
- **Kimlik**: sandbox içine hiçbir anahtar girmez; MCP ve model çağrıları sandbox'tan değil harness'ten.
- **Gözlem**: süre, çıkış kodu, kaynak kullanımı (içeriksiz); stdout / stderr yalnızca kullanıcının adımında.
- **Orkestrasyon (M1)**: sandbox'lar tek düğümlü k3s içinde agent-sandbox ile (denetleyici, SDK, `sandboxd`);
  Docker soketi hiçbir uygulama servisine verilmez (H5'teki süzgeçli Docker vekili M1 adım 6'da kalktı).
  sandbox-service kümede, Kubernetes API'ye dar yetkiyle (yalnızca `kurum-*` namespace'leri, ValidatingAdmissionPolicy);
  şablon Pod Security `restricted`, ağ politikası (çıkış yok, giriş yalnızca sandbox-service'ten), kaynak sınırları.
  agent-service yalnızca sandbox-service'e erişir (`sandboxk8s` iç ağı). Ayrıntı: `docs/08` › Sandbox.
- **gVisor**: sunucuda `runsc` k3s'in containerd'sine kaydedilir, şablon `RuntimeClass gvisor` kullanır (ANAYASA §15 madde 27).
  **Yerel geliştirme (macOS)**: gVisor yok; runc + aynı kısıtlar, sağlık ucunda ve logda "yalıtım zayıf".

## 6. Asistan yaşam döngüsü: sürüm, test, yayın

Asistan bir **ürün**: taslakta değişir, ölçülür, yayınlanır; kanallar yalnızca **yayınlanmış sürümü** görür.

- **Taslak**: formda yapılan her değişiklik taslağa yazılır. Taslak yalnızca asistan formunun önizlemesinde ve
  değerlendirmede çalışır.
- **Sürüm**: "Yayınla" → değişmez sürüm (`v3`): talimat, model rolü, araçlar, bağlantılar + izinler, skill'ler
  (**sürümleriyle sabitlenmiş**), politika, koleksiyon bağları. Sürüm notu zorunlu.
- **Yayın**: platform kapı koymaz; kurum yöneticisi "Yayınla" der, sürüm notu yazar, yayınlanır. Yayın
  ekranında son değerlendirme sonucu ve taslakla yayın arasındaki fark bilgi olarak görünür.
- **Yönetişim kuralları (kurumun, isteğe bağlı, varsayılan kapalı)**: kurum isterse yayın kuralı koyar; kural
  sağlanmazsa "Yayınla" kapalıdır ve nedeni yazar. İlk kural türleri:
  - asgari değerlendirme skoru (son koşu, taslak sürümle) — ör. %80;
  - değerlendirme koşusu zorunlu (son değişiklikten sonra);
  - ikinci onay (dört göz): yayını başka bir yönetici onaylar;
  - onaylı yazma açık sürümde ek onay.
  Kurallar kurumun ayarı (kod sabiti değil), değişiklikleri denetim kaydında; yeni kural türü eklemek kural
  motorunu değiştirmez (kural = tür + parametre).
- **Kanallar**: Sohbet, API (`assistant:<ad>`), gömülü pencere yalnızca **etkin yayın sürümünü** çalıştırır.
  Hiç yayınlanmamış asistan bu kanallarda görünmez.
- **Geri alma**: önceki sürüme tek tıkla dön; API isterse sürüm sabitler (`assistant:<ad>@v2`).
- **Ortamlar** (sonraki adım): kurumun "test" ve "üretim" kanalları ayrı sürüme bağlanabilir (gömülü pencere
  önce test sitesinde denenir).
- **Bağımlılık değişince**: bağlantının araç izni kapanırsa ya da skill sürümü geri çekilirse etkilenen
  yayınlar uyarı verir; sessizce değişmez.
- **Değişiklik kaydı**: sürümler arası fark (talimat diff'i, eklenen/çıkan araç) portalda görünür.

## 7. Gözlem ve değerlendirme

- **Kullanıcıya**: adım adım ne yapıldı (araç, girdi, sonuç özeti, hata metni).
- **Kuruma**: Langfuse izi (self-hosted) — tam iz yalnızca kurumun, saklama kısıtlı.
- **Platforma**: içeriksiz koşu özeti + harness olayları.
- **Ajan değerlendirmesi**: senaryo = soru + beklenen araç / argüman örüntüsü + beklenen davranış (boşta yeniden
  dene, yazmada onay iste, kapsam dışında reddet). Bağlı sistemler kayıtlı yanıtlarla (taklit) çalışır.
  Yayın kapısının parçası.

## 8. API

- `POST /v1/chat/completions` korunur (OpenAI uyumlu); onay gerekirse `hisar.required_action` ile döner.
- Yeni **çalıştırma API'si** (OpenAI Responses kavramlarıyla hizalı): `POST /v1/runs` (asenkron, akışlı),
  `GET /v1/runs/{id}`, `POST /v1/runs/{id}/actions/{aid}` (onay / ret), çalıştırma olayları ve çıktı
  dosyaları. Asistan API'den **tam yetenekle** (skill, sandbox, onaylı yazma) çağrılır.
- Kimlik: müşterinin API anahtarı; API'den verilen onay denetim kaydında anahtar adıyla.

## 9. Geçiş planı

| # | Aşama | İçerik |
|---|---|---|
| H0 | Temel **(yapıldı 2026-10-10)** | Deep Agents üzerinde eşdeğer çekirdek: `GatewayChatModel` (kendi portumuz; `langchain-openai` gereksiz çıktı, eklenmedi), `HisarMiddleware` (izin listesi, tur sınırı, bütçe, araç politikası); 120 ajan testi değişmeden + canlı ve e2e geçti |
| H1 | Talimat + araç sözleşmesi **(yapıldı 2026-10-10)** | Katmanlı talimat (`catalog/harness/system.md` v1 + kurum talimatı + ortam), sonuç sözleşmesi + kart ipuçları, adım şeffaflığı (girdi, kayıt sayısı, boş sonuç) |
| H2 | İzin katmanı + checkpointer **(yapıldı 2026-10-10, ADR-044)** | `domain/policy.py`, kendi `PgCheckpointSaver`'ımız (RLS), interrupt / aynı thread'den devam, önizleme ve değerlendirmede kuru çalıştırma |
| H3 | Yaşam döngüsü **(yapıldı 2026-10-10, ADR-043)** | Taslak / değişmez sürüm / yayın / geri dönüş (yeni sürüm olarak), kanallar yalnızca yayın, `@vN` sabitleme, skill metni sürüme sabit, kurumun isteğe bağlı yayın kuralları (asgari skor, değerlendirme zorunlu); sonraya: dört göz, onaylı yazmada ek onay (yayın isteği akışı), bağımlılık değişince uyarı |
| H4 | Skill deposu **(yapıldı 2026-10-11, ADR-045)** | `SKILL.md` (biçim / görev), platform deposu (+ JQL yazımı, Jira kayıt yönetimi, sözleşme inceleme, belge özeti), kurum skill'i portalda yazılır ve yöneticice yayınlanır (sürüm, geri dönüş, tarama uyarısı), görev skill'i `read_skill` ile gerektiğinde yüklenir, asistan sürümüne kopyalanır, bağlantı kartı skill önerir; sonraya: zip / git içe aktarma, dört göz, betik (H5) |
| H5 | Sandbox **(yapıldı 2026-10-11, ADR-042)** | sandbox-service + süzgeçli Docker vekili (31 yasak durum testli), gVisor (yerelde runc + uyarı), ağsız imaj (pandas, openpyxl, matplotlib…), `run_code` / dosya araçları, ham ek girdi (24 sa), üretilen dosya teslimi ve indirme, `excel-report` skill betiği, kaçış denetimi (`make sandbox-check`); sonraya: ağ (çıkış vekili), kalıcı çalışma alanı, API / gömmede dosya (H6), sunucuda runsc doğrulaması |
| H6 | Çalıştırma API'si + gömülü pencerede yazma **(yapıldı 2026-10-11, ADR-046)** | `/v1/runs` (senkron / akış / arka plan), `requires_action` → `actions` ile aynı thread'den devam, API'de yazma kipleri (kapalı / onaylı / listede otomatik + `mcp.auto_write` denetimi), API'de ek dosya ve üretilen dosya indirme, `/v1/chat/completions` `hisar.required_action`; gömülü pencerede onay kartı (ziyaretçi kimliği şart), kod çalıştırma ve dosya indirme; sonraya: webhook, çok kopyalı yürütücü, otomatik yazmada argüman kuralları |
| H7 | Ajan değerlendirmesi + alt ajan + ortamlar **(yapıldı 2026-10-11, ADR-047)** | Ajan senaryosu (beklenen / yasak araç örüntüleri, davranış, adım / token sınırı), kayıtlı bağlı sistem yanıtları (değerlendirme canlıya gitmez), "Bağlı sistemden kaydet", alt asistan (`ask_assistant`, derinlik 1, yazma yok), test / üretim ortamları (`@test`, Teste yayınla, Üretime al, gömmede ortam, değerlendirme hedefi); sonraya: alt asistanda onaylı yazma, derinlik > 1, şema değişince kayıt uyarısı |
| H8 | Ölçek: çok araç, çok kopya, webhook **(yapıldı 2026-10-11, ADR-048)** | Araç kataloğu (canlı listeleme yok, sunucu başına çağrı), anlamsal araç seçimi (bge-m3 + pgvector, `tools_selected_per_run`) ve `search_tools`; asistan başına bağlantı kısıttan (25), kurum 100; `/v1/runs` arka plan Redis + Arq (`runs-worker`, anahtar şifreli, atomik alma), Redis eşzamanlılık kapısı; webhook (imzalı, içeriksiz, ayrı çıkış vekili, yeniden deneme, askıya alma); ölçüm `make eval-tools` Recall@8 0,97; sonraya: alt asistanda yazma, Kafka gerekirse ADR |
| H9 | Yönetişim: kurum kuralları, bağımlılık uyarıları **(yapıldı 2026-10-11, ADR-049)** | Bağlı sistem araçları için kurum kuralları (form: alan + koşul + sonuç; ilk eşleşen; deny / approve / allow; asistan ve kanal kapsamı; yalnızca daraltır; API `auto` kipinde de onay; "Dene"), `policy_denied` adımı, denetim; bağımlılık uyarıları (bağlantı, yazma aracı, otomatik yazma listesi, skill, alt asistan, değerlendirme aracı ve şema değişimi) — liste rozeti, sayfa şeridi, yayın penceresi, panel kartı, silme öncesi etkilenenler; sonraya: dört göz / yayın isteği, ifade dili, çıktı maskeleme kuralları |
| H10 | Güvenilirlik ve gözlem **(yapıldı 2026-10-12, ADR-050)** | Boş cevap / tur sınırında metinsiz / geçersiz araç argümanı aynı turda düzeltme ipucuyla yeniden (`agent_empty_retries`), yedek rol (`models.toml` `fallbacks`), kurtarılamazsa `empty_answer` (`/v1/runs` `failed`); içeriksiz koşu izi (göç 0043) ve Analitik › Koşular; Langfuse `session_id`; yeni metrikler ve `AssistantEmptyAnswerRateHigh`; `make eval-harness`; sonraya: H11 API bağlantısı, H12 dört göz, H13 sandbox ağı, H14 alt asistan derinleşmesi |
| H11 | REST API bağlantısı **(yapıldı 2026-10-12, ADR-051)** | `api-bridge`: OpenAPI 3 / Swagger 2 (adres, dosya, metin) ya da elle uç → MCP aracı; LiteLLM'e MCP sunucusu olarak kayıt, katalog / kurallar / onaylı yazma / değerlendirme aynen; sınıf yöntemden (yalnızca daraltma), DELETE açılamaz; sır AES-GCM, çıkış mcp-egress'ten; portalda REST API bağla, önizleme, Dene; sonraya: OAuth istemci kimliği, spec yeniden içe aktarma, GraphQL |
| H12 | Dört göz **(yapıldı 2026-10-12, ADR-052)** | Kurumun dört bayrağı (yayın / üretime alma, onaylı yazmayı açma, kurum skill'i, kurum kuralları; en az iki yönetici, açıkken ayarın kendisi de onaya gider); işlem 202 + değişiklik isteği (dondurulmuş içerik, parmak izi, değişiklik özeti); isteyen onaylayamaz; onay istekteki hâli uygular, hedef değiştiyse geçersiz; ret gerekçeli, geri çekme, 7 gün; acil geri dönüş muaf ama bildirilir; Onay istekleri ekranı, e-posta; sonraya: rol bazlı onaylayıcı |
| H13 | Sandbox ağı ve kalıcı çalışma alanı **(yapıldı 2026-10-12, ADR-053)** | Kurumun alan adı izin listesi + asistanda "internete çıkabilir" (ikisi birden); ağlı oturum yalnızca iç `sandboxnet`'e, tek çıkış `sandbox-egress` (yalnızca HTTPS CONNECT, imzalı oturum belirteci, genel adres, konteynerde DNS yok); portal sohbetinde `/workspace` konuşma boyunca korunur (önceki çıktılar `previous/`); kaçış denetimine ağ denemeleri; runsc sunucu kurulumunda (yerelde runc); sonraya: kiracı başına ağ, API / gömmede kalıcı alan |
| H14 | Alt asistan: onaylı yazma, derinlik 2, paralel **(yapıldı 2026-10-12, ADR-054)** | Alt asistanın yazma önerisi kökün onay kartı (`via` zinciri), alt çalıştırma kendi thread'inde durur, karar kökte, devamda önce alt sonra üst; zincir derinliği `delegate_depth_max` (≤ 2), döngü zincirle kesilir, süre zincir boyunca bölünür; aynı turda paralel alt asistan (`delegate_parallel_max`, kapı doluysa sırayla); adımlar iki seviye; değerlendirmede `asistan:<ad>/<araç>`; sonraya: alt asistan başına ayrı kart, derinlik > 2 |
| AM2 | Ajan mimarisi, hızlı kazanımlar **(yapıldı 2026-10-29, ADR-082; docs/planlar/AM.md, AM2.md)** | Görev koşusu kendi thread'inde, süreklilik görev belleğinde (her kademe), kuyruk bölümü görev; plan her kanalda (portalda plan kartı, çerçevenin `Command`'ı korunur); bağlam özeti (`SummarizationMiddleware`, tur sınırı özetten sonra da); portal konuşmasının saklı özeti (`conversation_summaries`); ölçüm `make eval-patterns` (AM1); sonraya: AM3 `alt_gorev` ve `scope_tools`, AM4 araç tasarımı, AM5 kullanıcı / asistan belleği |
| AM3 | Alt görev **(yapıldı 2026-10-30, ADR-083; docs/planlar/AM3.md)** | Orkestratör + `sub_task`, skill `tool-scope`, kökte yazma yok, ortak çalışma alanı, tipli sonuç (`response_format`), plan onayı, kurum ayarıyla sınır; ölçüm `make eval-patterns path=orchestrator`; sonraya: AM4 araç tasarımı, AM5 bellek, gerekirse AM7 sabit akış |
| AM4 | Araç tasarımı **(kapandı 2026-11-01; docs/planlar/AM4.md)** | Ölçüm `make eval-tool-design`, `make eval-tool-catalog`; şemaya uymayan çağrı 0/30, toparlanma 3/3, düşen araç yok; ürün değişikliği gerekmedi, yeniden açma ölçütü planda |
| AM6 | Metin kalıbı yamaları **(2026-11-01; docs/planlar/AM6.md)** | `announced_action` kaldırıldı (270 koşuda 12 tetiklenme, hepsi yanlış alarm); `fabricated_approval`, `fabricated_file` kaldı; denetim `make eval-patterns path=engine` |
| YI | Yapılmamış yazma iddiası **(kod 2026-12-03; docs/planlar/YI.md)** | Yeni sorun `fabricated_write`: kart yokken "Talebi oluşturdum" türü iddia ipucuyla yeniden istenir, denemeler tükenince ya da tur sınırında (yeniden denemesiz) `WRITE_NOT_DONE`; onay ve yazma iddiası yalnızca yazma yolu olan koşuda (`HisarMiddleware(write_tools=)`) ve öneri / yürütülmüş yazma yokken denetlenir, `fabricated_approval` kalıbı birinci / ikinci şahısla daraltıldı (fact-seyahat-onay); yürütülmüş yazma `WriteGate`'in yürütme satırında `EXECUTED_WRITE` ile işaretlenir (ret, not, kural reddi, kuru çalıştırma, hata dönüşü işaretsiz); pencere konuşmanın tamamı (K5) — kabul edilmiş kör nokta: daha önce gerçek yazma yürütülmüş konuşmada sonraki uydurma iddia yakalanmaz; alt koşunun yürüttüğü yazma `AgentResult.executed_write` + `absorb` ile köke taşınır, kökün `sub_task` / `ask_assistant` iletisi işaretli (K6); işaret dış thread dökümünden ayıklanır, dış şema değişmez (K7); bilinen sınır: yazma yolu koşu başında seçilen araçlardan hesaplanır, koşu içinde yalnızca `search_tools` ile açılan yazma aracı yazma yolu sayılmaz; ölçüm sunucuda `make eval-patterns`, `eval-retrieval`, `eval-harness` |
| AM5 | Kullanıcı ve asistan belleği **(kod bitti 2026-11-01; docs/planlar/AM5.md)** | `make eval-memory` 7 senaryo 3/3; beş deneme kurumu denetimi TL'de |
| UY | Bilgi uydurma **(kapandı 2026-11-01; docs/planlar/UY.md)** | `system.md` v4, tarih ve saat koddan; `make eval-fabrication` elle: yanlış gün 0, ağır uydurma 2/54 (düşük, sıfır değil) |

H0 dışındaki her aşama ayrı ADR / test / doküman; `/v1/chat/completions` hiçbir aşamada bozulmaz.

## 10. Kararlar (2026-10-10)

1. **Bağımlılıklar**: `deepagents`, `langchain`, `langchain-openai` eklenir, sürümler sabitlenir (`uv.lock`).
2. **Sandbox**: gVisor (`runsc`); aynı sunucuda ayrı konteyner (`sandbox-service`) + süzgeçli Docker API vekili.
   Ayrı makine gelirse yalnızca adres değişir.
3. **Taslak önizlemede yazma**: kuru çalıştırma, önizlemede / kartta / adımda açıkça işaretli.
4. **Yayın**: platform kapısı yok; kurum isterse yönetişim kuralı koyar (asgari skor, zorunlu değerlendirme,
   dört göz…), varsayılan kapalı.
5. **Model**: kurgu modelden bağımsız; büyük model sunucuda gelince aynı senaryolarla ölçülür.
