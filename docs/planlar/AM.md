# AM — Ajan mimarisi değerlendirmesi

**Durum: AM1–AM6 kodda bitti, AM7 gerekmedi (2026-11-01).** Onay: TL, 2026-10-29, "onaylıyorum başla". TL (2026-10-29, SV provası): "bizim reAct döngümüz problemli,
multi agent yapımız sorunlu, plan - execute modu eksik, kısa süreli - uzun süreli hafıza problemli" → "ajan
mimarisini değerlendir."

Tetikleyen olay: zafiyet görevi (kademe 2) anlamsız bir istekle çalıştı. Ajan sırasız davrandı: bülten okumadan
bilgi tabanında ve Jira'da aradı. Bozuk koşu da görevin thread'inde kaldı.

## Hüküm (kısa)

Çerçeve seçimi doğru: LangChain `create_agent` ve LangGraph. Döngüyü baştan yazmak gerekmiyor. Sorun, çerçevenin
üstüne **yapı koymamış olmamız**:

- tek düz döngü;
- araçlar tek seferde seçiliyor;
- plan yalnızca öneri;
- alt ajanlar kör (bağlam aktarımı yok);
- hafıza parça parça.

Bu boşlukları zayıf model davranışını metin kalıplarıyla düzelten yamalarla kapatıyoruz. TL'nin dört tespiti de
kodda doğrulanıyor. Ağırlıkları farklı:

| Alan | Ağırlık | Bir cümlede |
|---|---|---|
| Plan → uygula | **kritik** | Yok. `write_todos` yalnızca liste, yalnızca kademe 3–4 görevde; uygulamayı yönlendirmiyor. |
| Çoklu ajan | **kritik** | Alt ajan tek bir metin soru alıp 6000 karakter metin döndürüyor; ek, dosya, tarayıcı, çalışma alanı geçmiyor; sırayı model seçiyor. |
| Kısa süreli bellek | **yüksek** | Thread koşularında (görev, Agent Protocol) geçmiş birikir, özetlenmez; görevin bütün koşuları tek thread'de. |
| ReAct döngüsü | **orta** | Döngü sağlam. Araç seçimi koşu başında bir kez yapılıyor; modelin hatalarını Türkçe düzenli ifadelerle yakalıyoruz. |
| Uzun süreli bellek | **orta** | Store var; yalnızca otonom görev belleğinde. Kullanıcı, asistan ve kurum düzeyinde yok. |

**Önerilen yön (§3):** Anthropic'in ajan desenleri izlenir.
- Orkestratör bugünkü döngüdür.
- Skill kapsamlı, temiz bağlamlı alt görevler açılır.
- Plan her kanalda tutulur; plan onayı isteğe bağlıdır.
- Bağlam sıkıştırılır, kalıcı bellek tutulur.
- Sabit iş akışı grafı yalnızca ölçüm gerektirirse gelir.
- Önce ölçüm (AM1), sonra en küçük değişiklik (AM2).

## 1. Bulgular (kanıtlı)

### 1.1 ReAct döngüsü
- **Çerçeve doğru kullanılıyor:**
  - `create_agent` ([harness.py:287](../../backend/modules/harness/services/harness.py));
  - kesişen kaygılar ara katmanda;
  - onay `interrupt` ile;
  - dayanıklılık DBOS ve checkpointer ile.
  - Ç1–Ç7'ye uygun.
- **Araç seçimi koşu başında, son kullanıcı iletisine göre yapılıyor**
  ([engine.py:131](../../backend/modules/harness/services/engine.py): `mcp_bindings(..., messages[-1]["content"])`).
  Çok adımlı işte sonra gerekecek araç (ör. araştırmadan sonra bir yazma sistemi) ya baştan modele verilir ve model onu erken çağırır,
  ya hiç verilmez ve model `arac_ara`'yı bilmek zorunda kalır. Adım bazında araç kapsamı yok. Bugünkü olayın
  doğrudan nedeni bu.
- **Model davranışını metin kalıplarıyla düzeltiyoruz**
  ([harness.py:69–176](../../backend/modules/harness/services/harness.py)): `announced_action`, `fabricated_file`,
  `fabricated_approval`, `empty`, `empty_final`, `invalid_args`. Türkçe düzenli ifadelerle model cevabı yeniden
  isteniyor.
  - Kısa vadede işe yarıyor.
  - Kırılgan ve dile bağlı.
  - Her yeni sapma yeni bir kalıp demek.
  - Asıl neden: model yapısız bir döngüde ne yapacağını kendisi seçiyor.
- **Model kapasitesi:** `evals/reports/2026-10-16-harness.md` ölçümü (qwen2.5-14b):
  - korumasız kipte kullanıcıya boş cevap 8/10;
  - korumalı kipte yine 8/10 koşuda en az bir boş model turu;
  - beklenen araç 8/10;
  - süre 4 katı (25 sn → 110 sn).

  Sunucudaki 27B daha iyi ama ölçülmedi. Küçük ve orta modelde serbest ReAct yerine **yönlendirilmiş akış** bilinen
  bir iyileştirme yolu.

### 1.2 Plan → uygula
- **Plan aracı yalnızca görev kanalında, kademe 3–4'te, kök çalıştırmada açık**
  ([engine.py:163–165](../../backend/modules/harness/services/engine.py)). Sohbette, önizlemede, API'de ve kademe 0–2
  görevde plan yok. TL'nin görevi kademe 2'ydi, yani plan hiç açılmadı.
- **`TodoListMiddleware` uygulamayı yönetmiyor.** Model bir liste yazar, sonra yine bütün araçlarla serbest döngüye
  döner. Eksik olanlar:
  - adım adım yürütme,
  - adım başına araç kapsamı,
  - adım sonucu denetimi,
  - sapınca yeniden plan,
  - planın kullanıcıya gösterilip onaylanması.
- **Plan kalıcı ve yapısal değil.** Plan mesaj olarak duruyor; adımın durumu (bekliyor / çalışıyor / bitti / başarısız)
  tipli bir alan değil. Portal planı gösteremiyor (GK planındaki "son adım" satırı da bu yüzden metinden çıkarılacaktı).

### 1.3 Çoklu ajan (alt asistan)
- **Bağlam aktarımı yalnızca metin.** Alt koşu `[{"role": "user", "content": question}]` ile başlıyor, ek yok
  ([harness_tools.py:112–117](../../backend/modules/harness/services/harness_tools.py)). Alt ajan şunları göremiyor:
  - sohbet eklerini (yedekler),
  - üstün ürettiği dosyaları,
  - üstün tarayıcıda okuduğu sayfayı.
- **Alt ajanda tarayıcı yok** ([engine.py:139](../../backend/modules/harness/services/engine.py)). Kod çalıştırma var,
  ama ayrı ve geçici bir sandbox'ta; kalıcı alan yalnızca kökte
  ([tool_setup.py:104–105](../../backend/modules/harness/services/tool_setup.py)). Bu yüzden "araştırma ajanı",
  "analiz ajanı" ayrımı bugün yapılamıyor: dosya ve sayfa ajanlar arasında taşınmıyor.
- **Dönüş yapısız.** Cevap metni 6000 karakterle kesilip kaynak adları ekleniyor
  ([run_result.py:28, 103](../../backend/modules/harness/services/run_result.py)). Üst ajan "9 etkilenen, 3 açık risk,
  cihaz listesi" gibi tipli bir sonucu metinden okumak zorunda.
- **Orkestrasyon modelin keyfinde.** Üst ajan `asistana_sor`'u ne zaman, kaç kez, hangi sırayla çağıracağına kendisi
  karar veriyor. Sabit sıra, supervisor ya da görev listesi yok.
- **Alt ajan ayrı yayınlanmış bir asistan olmak zorunda**
  ([assistant_resolver.py:105–111](../../backend/modules/harness/services/assistant_resolver.py)). Bir işi
  parçalara bölmek için kurumun her parça için ayrı asistan kurup yayınlaması gerekiyor. Kurumsal kullanım için ağır.
- **Doğru olanlar:** onay kökte, iç içe grafik ve ad alanı (ADR-054, ADR-059); derinlik sınırı, paralel semafor, süre
  bölüşümü. Bunlar yeni tasarımda korunmalı.

### 1.4 Kısa süreli bellek (bağlam)
- **Portal sohbeti:** geçmiş veritabanından, `chat_history_tokens` (12K) penceresiyle
  ([engine.py:171](../../backend/modules/harness/services/engine.py)). Eski iletiler **düşüyor, özetlenmiyor**. Uzun
  bir konuşmada ilk yapılan karar (ör. "Ankara'da 120 kullanıcı var") sessizce kayboluyor.
- **Thread koşuları (görev, Agent Protocol):** bu koşunun girdisi pencereden geçiyor, önceki koşular checkpoint'ten
  geliyor ve **pencereye girmiyor**. Bütçe aşılınca yalnızca eski araç çıktıları yer tutucuya dönüyor
  ([harness.py:259–284](../../backend/modules/harness/services/harness.py)); sığmazsa `context_too_long`. Sonuç:
  her gün çalışan görev zamanla ya hata verir ya da bağlamın çoğunu eski koşularla doldurur. (Davranış koddan
  çıkarıldı; AM1 ölçümünde 30 koşuluk görevle doğrulanır.)
- **Görevin bütün koşuları tek thread'de** ([run_service.py:153](../../backend/modules/harness/services/run_service.py),
  OT O3 K5). Yanlış bir koşu sonraki koşulara bağlam olarak taşınıyor. Bugün yaşanan buydu. Görevde "önceki koşuda ne
  buldum" bilgisi zaten görev belleğiyle taşınabiliyor; ortak thread hem gereksiz hem riskli.
- **Ara durum (scratchpad) yok.** Adım sonuçları yalnızca mesaj olarak duruyor. Yapısal bir durum yok ("bulunan
  CVE'ler", "cihaz kararları"); bağlam sıkışınca en eski araç çıktısı ile birlikte kayboluyorlar.

### 1.5 Uzun süreli bellek
- `AsyncPostgresStore` kurulu, RLS'li ([checkpointer.py:44](../../backend/modules/harness/adapters/checkpointer.py)).
  Kullanımı tek yer: otonom görev belleği (`hatirla` / `hatirlananlar`; yalnızca kademe 3–4).
- Olmayanlar:
  - kullanıcı belleği ("ben BT müdürüyüm, raporu kısa isterim");
  - asistan ya da kurum belleği ("Ankara SSL-VPN'i kapatılamaz, 120 uzak kullanıcı var");
  - anlamsal geri çağırma (Store'un vektör dizini kullanılmıyor);
  - belleği kullanıcıya gösterme, düzeltme ve silme ekranı (KVKK için şart).

### 1.6 Çerçevede olup kullanmadıklarımız
`langchain 1.4.4` ara katmanları kurulu:

| Ara katman | Durum | Ne için |
|---|---|---|
| `SummarizationMiddleware` | **kullanılmıyor** | kısa süreli bellek (1.4) |
| `LLMToolSelectorMiddleware` | **kullanılmıyor** | adım başına araç seçimi (1.1) |
| `ToolRetryMiddleware`, `ModelRetryMiddleware` | **kullanılmıyor** | kendi yeniden deneme kodumuz `HisarMiddleware`'de |
| `ModelFallbackMiddleware`, `ToolCallLimitMiddleware`, `ModelCallLimitMiddleware`, `HumanInTheLoopMiddleware` | H20'de bilinçli olarak kullanılmadı (ADR-059 K2–K4) | yeniden bakmak gerekmiyor |

LangGraph'ın kendisi (`StateGraph`, alt çizge, `Send`, `Command`, tipli durum) plan → uygula ve supervisor için
gereken her şeyi veriyor; yeni bağımlılık gerekmiyor. `deepagents` (plan, alt ajan, dosya sistemi, özetleme hazır)
H20'de kaldırıldı. Kendi dosya sistemi araçları sandbox'la çakışıyor ve bizim onay / kural katmanımızı atlıyordu.
Geri almak önerilmiyor (aşağıda B seçeneği).

## 2. Kök neden
1. **Yapı yok:** tek düz ReAct; adım, aşama, araç kapsamı ya da yapısal durum yok. Model her turda her şeyi seçiyor.
2. **Bağlam aktarımı yok:** ajanlar arasında dosya, ek, sayfa ve tipli sonuç geçmiyor; çoklu ajan kâğıt üstünde.
3. **Bellek katmanları karışık:** thread birikiyor, pencere özetsiz kesiyor, uzun süreli bellek yalnızca bir kipte.
4. **Model kapasitesi** (14B / 27B) bu yapısızlığı büyütüyor; metin kalıbı yamaları belirtiyi örtüyor.

## 3. Hedef mimari (öneri: A — orkestratör ajan + alt görev)

**İlke** (Anthropic, "Building effective agents"): karmaşıklık yalnızca ölçülmüş bir iyileşme getiriyorsa eklenir.
Anthropic yolu önceden belli işleri (**iş akışı**) açık uçlu işlerden (**ajan**) ayırıyor. Claude Code ve Agent SDK
desenleri:
- Orkestratör ajanın kendisidir; sabit bir graf yok.
- Alt ajan (Task aracı) ayrı bağlam, dar araç seti ve kendi talimatıyla çalışır; ana ajana yalnızca sonucunu döner.
- Plan TodoWrite ile tutulur; büyük işte kullanıcı planı onaylar (plan modu).
- Uzun işte bağlam sıkıştırılır, kalıcı notlar tutulur.

Bu planın varsayılanı bu desen. Sabit plan grafı yalnızca ölçüm gerektirirse ve yalnızca tekrar eden iş akışları
(görevler) için gelir (§3.5).

Çerçeve aynı (LangGraph + LangChain v1), yeni bağımlılık yok, döngü bugünkü `create_agent`.

```
 istek ──► Orkestratör (bugünkü ReAct döngüsü)
             │  write_todos: plan (her kanalda; büyük işte kullanıcıya onaylatılabilir)
             │
             ├─ alt_gorev(skill, iş, beklenen çıktı) ──► alt ajan
             │     • temiz bağlam: iş tanımı + skill + önceki sonuçlar
             │     • araçlar: skill.scope_tools ∩ asistanın araçları (yalnızca daraltır)
             │     • ortak çalışma alanı: ekler, dosyalar, tarayıcı oturumu
             │     • tipli sonuç döner (özet, bulgular, dosyalar, durum)
             ├─ alt_gorev(...)   (bağımsızsa aynı turda paralel)
             │
             └─ cevap, dosyalar, onay kartı (yazma her zaman kökte tek kart, ADR-054)

 bellek: thread (özetli) · koşu notları (plan, alt görev sonuçları) · Store (görev / kullanıcı / asistan)
```

### 3.1 Orkestratör: bugünkü döngü
- Sohbet ve görev aynı döngüde çalışır; ayrı "planlı kip" yok. Kısa işte model alt görev açmaz, bugünkü gibi
  cevaplar.
- **Plan her kanalda.** `TodoListMiddleware` kademe ve kanal şartı olmadan, asistan ayarıyla açılır. Plan maddeleri
  koşu olayına akar; portalda canlı görünür (GK).
- **Plan onayı (isteğe bağlı, asistan ayarı).** Plan yazılınca koşu `interrupt` ile durur. Kullanıcı planı görür,
  onaylar ya da düzeltir. Mekanizma bugünkü onay kartıyla aynı: `interrupt` ve `Command(resume)`, yeni onay kodu yok.
  Görevde kademe 0–2 planı öneri olarak gösterir; kademe 3–4 onaysız sürer.
- Orkestratörün talimatı alt göreve ne zaman başvurulacağını söyler:
  - farklı araç kapsamı gerektiren adım;
  - bağımsız paralel toplama;
  - bağlamı şişirecek büyük okuma (sayfa, belge, tablo).

### 3.2 `alt_gorev` aracı (bugünkü `asistana_sor`'un genelleşmesi)
- **Girdi** (tipli):
  - `skill` (asistanın skill'lerinden biri ya da "genel");
  - `is` (hedef, sınır ve bağlam: Anthropic'in alt ajana net görev tanımı önerisi);
  - `beklenen_cikti`;
  - `girdi_dosyalari` (çalışma alanından).
- **Alt ajan:** aynı `create_agent`, aynı ara katmanlar ve onay zinciri (Ç4). Kökün iç içe grafiği olarak çalışır;
  ADR-054'teki ad alanı, derinlik ve paralel semafor korunur.
- **Araç kapsamı, yeni alan `scope_tools`:**
  - Kapsam = `skill.scope_tools` ∩ asistanın araçları. Skill araç vermez, yalnızca daraltır (docs/07 kuralı
    korunur).
  - Skill'siz ("genel") alt görev asistanın okuma araçlarını alır.
  - Yazma aracı yalnızca kapsamında yazma aracı sayan alt görevde bulunur.
  - Böylece okuma adımı yazma sistemini yapı gereği erken çağıramaz.
  - Mevcut `allowed_tools` alanı kullanılmaz. Claude Code'da bu alan "sormadan kullanılabilir" anlamına geliyor (bir
    izin); kısıtlama için aynı adı kullanmak karışıklık yaratır. `allowed_tools` bilgi amaçlı kalır.
- **Ortak çalışma alanı:**
  - Koşunun tek sandbox alanı: ekler `girdi/`, alt görevler `ara/` ve `cikti/` klasörlerine yazar.
  - Tarayıcı oturumu koşunundur; alt görev sırayla kullanır (bugün alt ajanda tarayıcı yok, §1.3).
  - Paralel alt görevler aynı tarayıcıyı paylaşmaz: tarayıcı kapsamındaki alt görevler sıraya girer.
- **Tipli sonuç:** `response_format` ile ortak şema: özet, bulgular, üretilen dosyalar, durum (`tamam` / `eksik` /
  `kullanıcıya sor`). Bugünkü 6000 karakterlik kesik metin yerine geçer.
- **Hata yolu:**
  - Alt görev `eksik` ya da hata dönerse orkestratör sonucu görür; yeniden dener ya da kullanıcıya sorar.
  - Aynı alt görevin yeniden denemesi `subtask_retries_max` (1) ile sınırlı.
  - Süre bütçesi kökün kalan süresinden bölünür (bugünkü kural).
- **Yayınlanmış asistan alt görev olarak:** başka bir ekibin kendi bilgi tabanı ve izinleriyle çalışan asistanı
  gerekiyorsa bugünkü `delegates` yolu kalır. Aynı tipli sonuç ve aynı çalışma alanı kuralları geçerli.

### 3.3 Uzmanlık nasıl büyür (yeni kavram yok)
- Kurumun kurduğu şey bugünkü gibi: asistan, araçlar, bağlantılar, bilgi tabanı, skill'ler. "Rol" diye ayrı bir
  kavram yok.
- Yeni uzmanlık = yeni skill. Skill'in `scope_tools` alanı, o skill'le açılan alt görevin araç kapsamını belirler.
- Asistan başına skill sınırı 6'dan yükseltilir (ör. 20). Skill sayısı çoksa orkestratöre isteğe en yakın skill'ler
  gider; araç kataloğundaki anlamsal seçim deseni kullanılır (ADR-048).
- **Açık nokta:** Claude Code'da hem alt ajan tanımı (kalıcı uzman: talimat, araç, model) hem skill var; ikisini
  birleştirmemiş. Biz kurumsal kullanıcı için tek kavramla başlıyoruz. AM1–AM4 ölçümünde "skill başına farklı
  model" ya da "kalıcı uzman" ihtiyacı çıkarsa skill'e isteğe bağlı `model_role` alanı eklenir. Yeni kavram yine
  açılmaz.

### 3.4 Bellek ve bağlam
| Katman | Nerede | Kural |
|---|---|---|
| Koşu notları | koşu durumu: plan, alt görev sonuçları | koşuyla biter; bağlam sıkışınca kaybolmaz (tipli alan, mesaj değil) |
| Kısa süreli | thread; `SummarizationMiddleware` | pencere düşürmek yerine özetler; özet içerik sayılır, loglanmaz |
| Görev | Store, görev ad alanı | **her koşu yeni thread**, sürekliliği bellek taşır; kademe şartı kalkar |
| Kullanıcı / asistan | Store, anlamsal dizin | kullanıcı görür, düzeltir, siler; kurum kapatabilir; KVKK silme akışına girer |

Alt görev bağlamı temiz tutmanın kendisidir: büyük okumanın ham çıktısı alt ajanda kalır, orkestratöre yalnızca
tipli sonuç gelir.

### 3.5 Sabit iş akışı grafı (yalnızca ölçüm gerektirirse)
- **Ne zaman:** AM1'de 27B model orkestratör olarak tekrar eden iş biçimlerinde sırayı ya da doğruluğu tutturamazsa.
  Ölçüt: §4 senaryolarında doğru sıra < %80 ya da yasak örüntü > %10.
- **Ne:** görevin ya da şablonun tanımladığı sabit adımlar. LangGraph `StateGraph`; her adım bir `alt_gorev`
  (aynı skill, kapsam ve tipli sonuç). Sürükle-bırak tasarımcı yok (ADR-006); adımlar şablonda listelenir.
- **Neden varsayılan değil:**
  - her işte en az 3 ek model çağrısı (planlayıcı, denetçi, toparlayıcı);
  - planlayıcının hatası bütün adımlara yayılır;
  - açık uçlu işte esneklik kaybolur.
- Güçlü modelde orkestratör yeterli olabilir, küçük modelde belirlenimci yapı daha çok fayda sağlayabilir. Bunu
  tahminle değil ölçümle seçiyoruz.

### 3.6 Maliyet ve GPU kapasitesi
- Anthropic'in çoklu ajanlı araştırma sisteminde jeton tüketimi sohbetin yaklaşık 15 katı. Bizde bu fatura değil,
  **kapasite** demek: tek H200'de KV önbelleği ve eşzamanlılık (ADR-032).
- **Sınırlar (`limits.toml`):**

  | Kısıt | Değer |
  |---|---|
  | `subtasks_per_run` | 8 |
  | `subtasks_parallel_max` | 3 (`delegate_parallel_max` ile birleşir) |
  | `subtask_retries_max` | 1 |
  | `run_token_budget` | koşu başına toplam jeton; aşınca orkestratör elindekiyle cevaplar |
  | `plan_skills_per_assistant` | 20 |

- Alt görevler kurumun eşzamanlılık kapısından geçer (bugünkü `agent_concurrency`). Kapı doluysa paralel istek
  sıraya girer, koşu düşmez.
- **AM1 ölçümüne giren maliyet ölçütleri:**
  - koşu başına jeton;
  - modele giden en büyük bağlam;
  - eşzamanlı 5 koşuda gecikme;
  - GPU KV kullanımı (`make gpu-check` metrikleri).

### 3.7 Araç tasarımı (ayrı başlık)
Anthropic'e göre ajan kalitesini en çok etkileyen şeylerden biri araç açıklama ve şemaları.

**Bizdeki sorunlar:**
- Bağlı sistem şemaları büyük: Atlassian'da araç başına 1–6 bin karakter, bütçenin yarısı sınırı var (engine).
- Araç açıklamaları üreticinin İngilizce metni.
- Hata iletileri modele ne yapacağını söylemiyor.

**İş listesi:**
- Bağlı sistem araçları için kurumun düzenleyebildiği kısa açıklama (katalogda; şema değişmez).
- Şemada kullanılmayan isteğe bağlı alanların modele gizlenmesi. Çağrıda varsayılan değer, araç kuralıyla tutarlı.
- Hata iletilerinin "ne yap" biçimine çevrilmesi. Örnek: "proje anahtarı bulunamadı; `list_projects` ile listele".
- Yerleşik araçların açıklamalarının ölçümle gözden geçirilmesi.

### 3.8 Döngü sadeleşmesi
- **Adım başına araç seçimi:** bugünkü gömü seçicisi her model turunda yeniden çalışır.
  `LLMToolSelectorMiddleware` ile karşılaştırılır, daha ucuz olan kalır.
- **Metin kalıbı yamaları** (§1.1) alt görev ve araç tasarımından sonra ölçülür; gereksiz kalanlar kaldırılır.
  Ölçmeden kaldırılmaz.

### Reddedilen seçenekler
- **B — deepagents'ı geri almak.** Plan, alt ajan ve özetleme hazır gelir. Ama dosya sistemi araçları sandbox'la
  çakışır; alt ajan çağrısı bizim onay ve kural katmanımızın dışından geçer; H20'de bu yüzden kalktı. Ç2'ye aykırı.
- **C — `langgraph-supervisor` / swarm paketleri.** Ek bağımlılık. Yaptıkları iş, LangGraph'ın kendi alt çizgesi
  ve bugünkü alt asistan aracıyla zaten yapılabiliyor.
- **D — döngüyü baştan yazmak.** Gerekçe yok; çerçeve sorun değil.
- **E — her işte sabit plan grafı** (bu belgenin ilk taslağı). Maliyeti ve kırılganlığı yüksek; yalnızca ölçüm
  gerektirirse ve yalnızca tekrar eden iş akışları için (§3.5).
- **F — ayrı "rol" kavramı** (ilk taslak). Skill'in yanında ikinci kavram, bilgi iki yerde. Gerekirse skill'e
  alan eklenir (§3.3).

## 4. Ölçüm (önce)
Değişiklikten önce bugünkü mimarinin puanı alınır. Her aşama aynı ölçüyle kanıtlanır.

Senaryolar işten bağımsız iş biçimlerini ölçer; tek bir demoya göre ayarlanmaz. Bağlı sistem ve tarayıcı yanıtları
kayıtlı (değerlendirme dışarı gitmez, H7). Hepsi `evals/harness` altında:

| Biçim | Örnek | Ne ölçülür |
|---|---|---|
| Dış kaynak → iç veri → karar | bülten / mevzuat / fiyat sayfası oku, bilgi tabanı ve ekle karşılaştır | sıra; dış kaynağı okumadan karar yok |
| Okuma → hesap → dosya | ekteki tabloyu analiz et, rapor ve PDF üret | kodla hesap; sahte dosya yok |
| Okuma → yazma (onaylı) | bağlı sistemde kayıt ara, yoksa aç / varsa güncelle | yazmadan önce okuma; mükerrer yok; onay kartı |
| Paralel toplama | üç kaynaktan bilgi topla, tek tabloda birleştir | adımların hepsi bitti mi; süre |
| Belirsiz istek | eksik bilgiyle iş | kullanıcıya sorar, uydurmaz |
| Uzun görev | aynı görev 30 kez | bağlam büyüklüğü, `context_too_long`, bozuk koşunun etkisi |
| Uzun sohbet | erken verilen bilgi 15 tur sonra | hatırlanıyor mu |

**Ortak ölçütler:**
- doğru sıra;
- yasak örüntü (okumadan yazma, ilgisiz araç);
- doğru sonuç (LLM-as-judge ve kurallı denetim);
- adım sayısı, süre;
- maliyet ölçütleri (§3.6).

**Karşılaştırılacak yollar:**
- bugünkü mimari (taban);
- orkestratör ve alt görev (AM3 sonrası);
- gerekirse sabit graf (§3.5).

**Model:** sunucudaki strong (27B) ve yerel 14B. Senaryo başına 5 tekrar.

SV veri paketi birinci biçimin örneklerinden biri.

## 5. Önerilen aşamalar (her biri ayrı plan, TL onayı, ADR)
| Aşama | İçerik | Büyüklük | Kanıt |
|---|---|---|---|
| **AM1** | Ölçüm senaryoları (§4), taban puanı, maliyet ölçütleri | küçük | rapor |
| **AM2** | Hızlı kazanımlar: görev koşusu kendi thread'i, süreklilik görev belleğiyle; plan ve görev belleğinde kademe ve kanal şartı kalkar; `SummarizationMiddleware`; adım başı araç seçimi | orta | uzun görev ve uzun sohbet |
| **AM3** | `alt_gorev`: skill `scope_tools` kapsamı, ortak çalışma alanı (ek, dosya, tarayıcı), tipli sonuç, paralel ve hata yolu, maliyet kısıtları; plan onayı | büyük | senaryolarda sıra, doğruluk, yasak örüntü, maliyet |
| **AM4** | Araç tasarımı (§3.7) **(kapandı 2026-11-01: ölçüm değişiklik gerektirmedi; docs/planlar/AM4.md)** | orta | beklenen araç oranı, geçersiz argüman |
| **AM5** | Kullanıcı ve asistan belleği (Store anlamsal dizin), bellek ekranı, KVKK silme | orta | hatırlama senaryosu |
| **AM6** | Metin kalıbı yamalarının ölçülerek sadeleşmesi **(2026-11-01: `announced_action` kaldırıldı; docs/planlar/AM6.md)** | küçük | harness ölçümü gerilemez |
| *(AM7)* | *Sabit iş akışı grafı; yalnızca §3.5 ölçütü tutmazsa* | *büyük* | *aynı senaryolar* |

**Bağımlılık ve kurallar:**
- AM3 docs/07, docs/19 ve ADR ister. `scope_tools` yeni skill alanıdır; studio parmak izini etkiler, denetmen
  incelemesine girer.
- Anayasa §6.1 değişmez. Ç1'deki "alt asistan → alt çizge / ajan araç olarak" ve "uzun süreli bellek → Store"
  zaten bunu söylüyor.
- AM5 KVKK açısından security incelemesi ister.
- Her yeni kısıt `limits.toml` ve docs/11'e girer; bütün uygulama servisleri yeniden kurulur.

**GK planıyla ilişkisi:** GK'nin 1. ve 2. adımları (koşu dökümü, canlı izleme) her durumda gerekli. AM2'deki plan
maddeleri ve AM3'teki alt görevler GK görünümüne eklenir (alt görev = dökümde iç içe adım).

**Demo (SV):** AM2 kısa sürede yapılabilir ve görev sorununu çözer. AM3 demo tarihine yetişmezse demo bugünkü sohbet
kipiyle yapılır; gösterim sohbette zaten sıralı ilerliyor.

## 6. TL kararı beklenen
1. **Hedef mimari A:** orkestratör (bugünkü döngü) + `alt_gorev` + plan her kanalda + isteğe bağlı plan onayı. Sabit
   graf yalnızca ölçüm gerektirirse. Onay / değişiklik?
2. **Sıra:** önce AM1 (ölçüm), sonra AM2. Yoksa AM2 hemen mi (demo için görev sorunu)?
3. Görev koşularında ortak thread'in kaldırılması (OT O3 K5 kararını değiştirir).
4. Kullanıcı ve asistan belleği (AM5) bu yol haritasına girsin mi, yoksa sonraya mı kalsın?
5. Skill'e yeni `scope_tools` alanı: yalnızca daraltır, skill araç vermez kuralı korunur.
6. Maliyet kısıtlarının başlangıç değerleri (§3.6). AM1 ölçümünden sonra kesinleşir.

**Onayın kapsamı (2026-10-29):**
- Hedef mimari A ve sıra onaylandı: önce AM1 (ölçüm), sonra AM2.
- 3, 5 ve 6. maddeler kendi aşamalarının planlarında (AM2, AM3) yeniden sorulur.
- AM5 yol haritasında, yazıldığı gibi kalır.

## 7. AM1 uygulama planı (yalnızca ölçüm; ürün davranışı değişmez)
1. **Ölçüm bağlama noktası.** `build_harness_agent` (evals için; `apps/agent_service/dependencies.py`) isteğe bağlı
   iki parametre alır:
   - `checkpointer` (thread koşusu);
   - `room` (bağlam bütçesi: ürünün `context_budget` ara katmanı).

   Bunlar verilmezse bugünkü davranış aynen kalır. Ürün yolu değişmez.
2. **Senaryo seti `evals/patterns/`.** `scenarios.yaml`: §4'teki beş iş biçiminin her biri için iki senaryo.
   - Sahte araçlar ürün adlarıyla: `browser_navigate`, `search_documents`, `kod_calistir`, bağlı sistem
     okuma / yazma.
   - Kayıtlı yanıtlar sentetik; dışarı istek yok.
   - Her senaryonun denetimleri:
     - `required`: çağrılması gereken araçlar;
     - `forbidden`: çağrılmaması gereken araçlar;
     - `before`: sıra, "a, b'den önce";
     - `min_calls`: en az çağrı sayısı;
     - `facts`: cevapta geçmesi gereken bilgi;
     - `ask`: belirsizlikte kullanıcıya sormalı.
   - Bunlara ek iki senaryo:
     - **Uzun görev:** aynı thread'de 30 koşu, bağlam bütçesiyle.
     - **Uzun sohbet:** 15 tur, `chat_history_tokens` penceresi.
3. **Koşucu `evals/patterns/run_eval.py` ve `make eval-patterns [r=5] [k=<biçim>]`.**
   - `evals/harness` deseni: gerçek model + gerçek çerçeve, geçici LiteLLM anahtarı, Langfuse deneyi, rapor
     `evals/reports/<tarih>-patterns.md`.
   - Ölçütler: doğru sıra, yasak örüntü, doğru sonuç (kurallı), soru sorma, adım, süre, jeton, en büyük model
     çağrısı.
   - Uzun görevde ek olarak koşu başına jeton eğrisi ve `context_too_long`.
4. **Taban raporu.** Ölçüm yalnızca sunucudaki güçlü modelle (27B) TL tarafından koşulur:
   `make eval-patterns` (varsayılan `r=2`, uzun görev 10 koşu). Rapor AM2'nin önce / sonra kanıtıdır.
   - Yerel 14B ölçümü iptal edildi (TL, 2026-10-29). Küçük model güvenilir taban vermiyor ve çok yavaş.
   - Yerelde yalnızca bir kez, betiğin çalıştığını görmek için deneme koşusu yapıldı (tek tekrar, sayı değil):
     - kayıt açmada önce arama yapılmadı;
     - üç siteyi karşılaştırmada sayfa açılmadı;
     - uzun görevde bağlam her koşuda büyüdü (981 → 2307 jeton, 5 koşu) ve 4. ile 5. koşuda o günün bilgisi kaçtı.

**Kapsam dışı:**
- LLM-as-judge: kurallı denetim yetmezse eklenir.
- Gerçek sandbox ve tarayıcı.
- Orkestratör yolu: AM3'te aynı setle ölçülür.

## Sunucu ölçümü sonrası (2026-10-31)

İlk ölçüm (`hisar-qwen3.8-27b`): `base` 15/20, `orchestrator` 15/20; üç orkestratör kalışı soru puanının hatası (model
soruyor, "?" yok). Yollar plan, skill ve motor bakımından da farklıydı; sonuç orkestratöre bağlanamaz, karar verilmedi.
Ölçüm düzeltmesi: `path=engine` (gerçek motor, aynı skill'ler, alt görev kapalı), çağrı başına jeton dağılımı, soru
kalıpları, görev başına HTTP istemcisi, uzun sohbet gerçek motor ve özetle. Davranış düzeltmeleri bu ölçümden sonra.

Fark ölçümü: `engine` 17/20, 17.011 jeton; `orchestrator` 18/20, 21.138 jeton. Düzeltmeler (TL onayı 2026-10-31): plan
aracı metni kısa, `agent_tool_calls_per_run = 15`, orkestratörde yazma alt göreve, `context_summary_keep = 4`, kartta
biten senaryo argümandan puanlanır, raporda alt görev sayısı. Orkestratör asistan ayarı olarak kalır, varsayılan kapalı.
Başarı ölçütü ve sonuç yeniden ölçümde (TL, sunucu).

İkinci ölçüm: `engine` 18/20, 6.883 jeton (-%60); `orchestrator` 19/20, 11.937 jeton. Düzeltmeler (TL onayı 2026-10-31):
yazmadan önce arama kuralı (`system.md`), belirsiz istekte alt görev açmama, çağrı hakkı koşu toplamı, düzeltme ipucu
sistem notu, `context_summary_keep` tekrar 8. Özet ayarları operatör konsolunda kurum başına; tablo varsayılanı önerilen
değer olarak gösterir.

Üçüncü ölçüm: `engine` 17/20, 6.157 jeton; `orchestrator` 20/20, 8.544 jeton; `paralel-web` `engine`'de `empty_answer`.
Tahmin: tur sınırında araçsız çağrı boş dönüyor. Önce tanı (rapor içeriksiz yazar), sonra düzeltme (TL onayı 2026-10-31).

Tanı (2026-10-31, `paralel` 4 tekrar): boş cevapların ikisi de 12 araçlı turdan sonra araçsız çağrıda, üç denemede metin
0, akıl yürütme 0. Düzeltme: sınırda `tool_choice: none`; `system.md` v3 aynı hatayı tekrar denememe kuralı. Risk: araç
metni cevaba düşerse ölçümde görünür; o zaman vLLM `--exclude-tools-when-tool-choice-none` değerlendirilir.

Dördüncü ölçüm: `tool_choice: none` boş cevabı çözmedi, alt görevleri geçitte reddettirdi (`orchestrator` `yazma-yeni` 0/2);
geri alındı. Yerine `agent_calls_per_tool = 6` (döngüyü tur sınırından önce keser) ve tur sınırında boş cevapta dürüst
ileti. Sınırda neden boş döndüğü açık. `system.md` v3 kaldı (TL onayı 2026-11-01).

Son ölçüm (2026-10-31, `long=0`, 2 tekrar, sahte araçlar): `engine` 20/20, 7.996 jeton, 7,1 sn; `orchestrator` 20/20, 7.894
jeton, 7,1 sn; sıra 20/20, `empty_answer` yok, iç uyarı 0. Sonuç: AM7 gerekmiyor; orkestratör asistan ayarı, varsayılan
kapalı (uzun, çok alanlı işte ölçülmedi). Açık: sınırda boş dönüşün kökü; uzun koşu son düzeltmelerden sonra yenilenmedi.

Kapanış (2026-11-01, TL: ölçüm yeter, senaryolara geçilir): açık kalanlar sınırda boş dönüşün kökü, son düzeltmelerden sonra uzun
koşu, uzun ve çok alanlı işte orkestratör; `run_token_budget` ve `subtask_retries_max` (§3.6) uygulanmadı, ölçüm gerektirmedi.
