# AHD — Model zayıflığını örten yamalar kalkar, sessiz kayıplar kapanır

**Durum: sürüm 3 (2026-12-28), TL onayı 2026-12-28 — "Sesli asistanda insan'a aktarma cümlesi kalsın. Bu neyi bozuyor. Diğerleini kaldır. Yama planı uygun. Yamaları kaldır."; tasarım kapısı bekliyor.** Aşama 1 ayrıntılı, 2–4 yön. Bulgular 1e11005e üzerinde ölçüldü; main 9c0e6ff2 ile arasında yalnız `docs/denetim/` farkı var, satır numaraları main'de yeniden doğrulandı.

## Sayfa 1 — TL için

**İstek (aynen):** "yamaları kaldır. gereksiz hiçbir yerde ek prompt injection istemiyorum." · "geçmişe dönük tüm kodu tara, gap var mi bak, bu tarz inşa edilmiş çarpık yapılar varsa elemine edelim. Planı komple böyle ele al" · "yasak anayasaya girsin. […] Burada ben tamamen native bir çözüm istiyorum. Yani model bağımsız olmalı, model değişse de kodun davranışı birşeyi asla - asla bozmamalı."

**İlke:** Kod, modelin ne yazdığına bakarak değil, sistemde gerçekten ne olduğuna bakarak davranır ve bunun için önce LangChain'in kendi düzeneğini kullanır. Model değişince onay, yetki, sınır ve hata davranışı aynı kalır; cevabın kalitesi ise modele bağlıdır, onu kod garanti edemez.

| Aşama | Ne düzelir, kullanıcı ne görür | Risk | İş |
|---|---|---|---|
| **1a** | Doğru cevap "Dosyayı üretemedim" diye silinmez. Modele gizli not hiç gitmez: boş cevapta aynı istek yeniden denenir, olmazsa açık hata görünür. Kural anayasaya, denetmene ve teste girer. Farklı davranan altı sahte modelle "davranış bozulmuyor" testi yazılır | Orta: güvenlik görüşü gerekir | Orta; sürüm 1'den büyük |
| **1b** | Araç sonuçlarına eklenen "İpucu" cümleleri ve modele verilen yanlış bilgiler kalkar. Keycloak'ta kaldırılan grup üyeliği güncellemede geri gelmez | Orta: yetki | Orta |
| **1c** | Bir koşuda 30 araç çağrısı yapılabilir. "İHALE" diye yazılmış yasaklı kelime gerçekten yakalanır. Gömülü sohbette oturum yenilenirken verilen onay kaybolmaz | Orta: güvenlik görüşü gerekir | Küçük; 1a ile paralel |
| **2** | Kesilen sonuç, teslim edilemeyen dosya, çalışmayan görev, eksik okunan belge ve yarım analiz görünür olur | Orta: ekran, veri tabanı ve dış API değişir | Büyük, 5 paralel paket |
| **3** | İşi bitmiş geçiş kodu ve aynı işi yapan ikinci kopyalar silinir. Kullanıcı fark görmez | Düşük; önce sunucuda kontrol | Orta |
| **4** | Uzun talimatlar, zorunlu ön arama ve kalan telafiler kısalır ya da kalkar. Tek sunucu ölçümüyle karar verilir | Yüksek: cevap kalitesi | Büyük |

**Sürüm 2'ye göre değişen:** sesli asistanın "İnsana aktarma cümlesi" alanı kalır; ekran değişikliği ve maket düştü. Aşama 1 tek dalda yapılır, tek teslimle gelir.
**Onayın kapsamı:** Aşama 1 ayrıntısıyla, 2–4 yön olarak. 2–4'ün her biri kendi tek sayfa planıyla gelir.
**Riskli alan:** güvenlik ve yetki, dış API davranışı, kalite, anayasa. Aşama 1'de ekran değişikliği yok.
**Kapsam dışı:** planlama, ajan döngüsünün işleyişi (tur sınırı, araçlar), bellek; koruma kuralları, KVKK maskeleme.

**TL kararları (2026-12-28)**

| No | Konu | Karar |
|---|---|---|
| S1 | Yasak anayasaya girsin mi | Evet (Ek A) |
| S2 | Kod, modelin cevabını okuyup düzeltmesin; model yapmadığı işe "yaptım" derse cümle gider, üst üste boş cevapta kullanıcı "Asistan şu an cevap üretemedi" hatasını görür | Evet. Reddedilen: her cevaba sabit satır |
| S3 | Sesli asistandaki "İnsana aktarma cümlesi" alanı kalksın mı | **Hayır, kalır.** Metni kurum ya da asistan sahibi yazıyor; asistan talimatıdır, model zayıflığının telafisi değildir |
| S4 | Aynı sorun bir daha gözden kaçmasın diye iki süreç kuralı ve büyük sürüm öncesi tarama (Ek C) | Evet |

## Neden yama değil

Yama belirtiyi örter; Aşama 1 örten kodu siler ya da yanlışın kendisini düzeltir. Kök neden iki tanedir: karar olgudan değil kelimeden veriliyor, kayıp olgusu bildirilmiyor. Boş cevapta yeniden deneme telafi değildir: istek değişmez, modele bir şey söylenmez, karar cevabın yapısından (metin ve çağrı var mı) çıkar. Olgu zaten sistemde: teslim edilen dosya (`AgentResult.files`), onay kartı (`pending_action`), işlem kaydı (`mcp_pending_actions`). Kalıbı daraltmak ya da yeni ipucu yazmak aynı yamanın devamı olurdu, reddedildi. 30 telafi değil, ölçülmüş kısıt değeridir.

## Yerel karşılık tablosu

Kaynak: kurulu `langchain` 1.4.4 ve `langchain_core` 1.6.9 kodu; "denendi" = depo dışı betikle ürünün model sınıfı üzerinde koştum.

| Davranış | Bugün | LangChain / LangGraph karşılığı | Karar | Aşama |
|---|---|---|---|---|
| Boş ya da geçersiz çağrılı cevapta yeniden deneme | `HisarMiddleware` içinde kendi döngümüz + gizli not | `ModelRetryMiddleware(retry_on, on_failure="error")`; tipli istisna `langchain_core` `ModelError` | **Yerele geç.** Denendi: aynı istek yeniden gidiyor, jeton her denemede sayılıyor | 1a |
| Cevabın yapısını denetleme | `response_problem` | Yok: çerçeve boş cevapta döngüyü normal bitirir | Kalsın: yalnız yapıya bakan ince katman, istisnayı yükseltir | 1a |
| Yedek model | Aynı döngüde | `ModelFallbackMiddleware`: süzgeci yok, her hatada geçer; seçimini saklamaz | **Kalsın.** Denendi (sahte geçit): çerçeveninki kota ve koruma engelinde de aynı isteği yedeğe gönderiyor; koruma yargıcına ikinci şans doğar. Süzgeç gelirse geçilir | 1a |
| Geçit bağlantı hatası | LiteLLM `num_retries` | `ModelRetryMiddleware` | Geçitte kalsın (ADR-050): iki katman denerse gecikme katlanır | — |
| Araç çağrısı sınırı | `ToolCallLimitMiddleware` | Aynısı | Zaten yerel | — |
| Tarayıcı adımı sınırı | `BrowserStepLimit`, `after_model` kancası | Yalnız tek araç ya da bütün araçlar için sayaç var | Kalsın: araç grubu sayılıyor | — |
| Tur sınırında araçsız son cevap | Son çağrıda araçlar çekilir | `ModelCallLimitMiddleware`: İngilizce sabit iletiyle biter ya da hata verir | Kalsın (TL kapsam dışı: döngü). Metin yoksa sabit olgu iletisi, bugünkü gibi | — |
| Araç hatası | Metin "Araç başarısız: …"; `status` alanını araç adımı yazıyor (`tool_middleware.py:379`), kural reddi ve yazma kapısının erken dönüşleri yazmıyor | `ToolMessage(status="error")`, `ToolErrorMiddleware` | **Yerele geç:** durum her dönüşte `status` alanına yazılır. OpenAI biçimi bu alanı taşımaz, model hatayı metinden okumayı sürdürür | 3 |
| "[sonuç: boş]", "[sonuç: N kayıt]" | `tool_result.classify` metinden tahmin ediyor | `ToolMessage.artifact` | **Yerele geç:** sayıyı bilen araç `artifact`'a yazar, tahmin ve etiket kalkar. `system.md` etikete dayandığı için metni 4'te ölçülür | 3, 4 |
| Bilinmeyen araç adı, bozuk argüman | `ToolNode` ve `invalid_tool_calls` | Aynısı | Zaten yerel | — |
| Yazma onayı | `WriteGate` içinde `interrupt()` | `interrupt()`; hazır `HumanInTheLoopMiddleware` | Durma zaten yerel. Hazır katmana geçilmez (Ç5): kurum kuralı, dört göz, tek kullanımlık hak ve "sonucu bilinmiyor" onda yok. Karar türleri aynı adlarla | — |
| Alt görevin tipli sonucu | `response_format=SubTaskResult` | Aynısı; ama çerçeve yöntemi **model adına bakarak** seçiyor (denendi: `gpt-5` farklı, `hisar-…` farklı) | **Açık `ToolStrategy`:** ad değişse de aynı yol. Bugünkü modelde davranış değişmez | 1a |
| Zorunlu ön arama (`always`, `routed`) | Model adına uydurulmuş araç çağrısı; tek kelimelik EVET / HAYIR | Arama aracı, modelin kararı (`auto`) | **Yerele geç**, ölçerek | 4 |
| Bağlam temizleme, özet | `ContextEditingMiddleware` + kendi düzenlememiz, `SummarizationMiddleware` | Aynısı | Zaten yerel; bütçeyi tutturan düzenleme bizim (TL kapsam dışı: bellek) | — |
| Araç seçimi | Gömme sıralaması + `search_tools` | `LLMToolSelectorMiddleware` (ek model çağrısı); `ProviderToolSearchMiddleware` (sağlayıcıya özgü) | Kalsın: ikisi de seçimi modele ya da sağlayıcıya bağlar | — |
| Araç içi yeniden deneme | Yok | `ToolRetryMiddleware` | Eklenmez: yazmada çift işlem açar | — |
| Durum, checkpoint, akış, uzun bellek | LangGraph | Aynısı | Zaten yerel | — |

## Teknik ek — Aşama 1: sıra ve teslim

Adım numaraları sürüm 1'deki gibidir; 2b ve 4b sonradan eklendi, 11–13 düştü (S3). 1a: 1, 2, 2b, 4, 4b, 5, 8. 1b: 9, 10, 14, 15. 1c: 3, 6, 7.

| Dalga | Adımlar | Neden bu sıra |
|---|---|---|
| A | 4b birinci parça · 1 · 6, sonra 14 (aynı sahip) · 7 | Dosya çakışması yok, paralel. 4b bugünkü kodda yeşil olmadan silme başlamaz; 1, `proposed` / `write_tools` parametrelerini kullanan ölçümleri önce ayırır |
| B | 2, sonra 2b | Aynı sahip, aynı dosyalar. 4b birinci parça iki commit'te de değişmeden yeşil kalır |
| C | 4 ile 4b ikinci parça (aynı sahip) · 3 · 5 | 4 altın kopyayı 1b'den önce alır. 3, 1'i ve 2b'yi bekler |
| D | 9, sonra 10 | Altın kopya hazır: kalkan her cümle diff'te görünür. 10'un tek okuyanı 9'da kalkar |
| E | 8 ve 15 | Ek C test dosyalarının yoluna atıf yapar; `test_agent_docs.py::test_paths_exist` yol yoksa düşer |

**Teslim: tek dal, tek teslim.** 1a ile 1b aynı dosyalara (`tool_setup.py`, `toolbox.py`, `dependencies.py`, `docs/07`) ve aynı altın kopyaya dokunuyor; güvenlik, kalite ve denetmen üçüne de bakıyor. Ayrı teslim aynı kapıyı, tam koşuyu, TL push onayını ve sunucu güncellemesini üç kez ister. Tek teslimin riski büyük diff ve bir bulgunun hepsini bekletmesidir. Karşılığı: her adım ayrı commit'tir ve 3, 6, 7, 14 tek başına geri alınabilir. Bunlardan birinin bulgusu kapanmazsa o commit geri alınır, kalanı teslim edilir; ayrılan iş TL'ye bildirilir.

## Teknik ek — Aşama 1a ve 1c

### Bugün (ölçüldü)

- **Üç denetim** `backend/modules/harness/services/answer_checks.py`'de: `claims_file`, `claims_approval`, `claims_write`. Akış: kalıp → `HINTS` notuyla yeniden deneme → `HONEST` metni cevabın yerine (`harness.py::_cleaned`).
- **Silinen 33 cevap** (KDT3 triage; 4 dosya, 1.440 koşu, 1.872 cevap): none 7 / 6, xhigh 7 / 13 (hak 15 / 30). KDT3 kaydı son sayıyı 12 yazıyor; bir koşuda iki tur silindiği için cevap sayısı 13.
  - 24'ü `cl-tablo`'nun ikinci turu. Puanlayıcı "araç yok: run_code" yazmıyor, yani araç çağrıldı; sahte araç "oluşturuldu" döndü, cevap yine silindi. Neden: `produced_file` yalnız `run_code` ve `write_file` adını tanıyor, ölçümde ad `hx_bench-run_code`. **Bu 24'ü ölçüm düzeneğinin adlandırması tetikliyor**, ürün oranı sayılmaz.
  - 7'si dosya aracı olmayan görevlerde (ikisi `np-ne-yapabilir`, 0 adım), 2'si `cl-tablo`'nun ilk turunda. Silinen asıl metin saklanmıyor: bilinmiyor.
- **Aynı hata üründe de var.** İşlevleri ürün araç adlarıyla çalıştırdım: `create_presentation`, `ask_assistant`, `sub_task` ya da bir bağlı sistem aracı başarılı olsa da "Dosyayı hazırladım" sahte sayılıyor. "İşte istediğin tablo:" ve "Formu portaldan indirebilirsiniz." de sayılıyor.
- **Dosya istenen koşular:** `cl-tablo` 24 + `pl-talep-excel-kayit` 24 = 48; `run_code` 48'inde çağrıldı.
- **Onay ve yazma iddiası:** 1.872 cevapta yerine geçen metin 0. Arama setinde yazma yolu yok. Yeniden denenip düzelen tur saklanmıyor: bilinmiyor. AM6 ölçümünde 270 koşuda onay iddiası 0.
- **Bağlantı:** portal (`answer-format.ts`) ve gömülü pencere (`frame.js`, `textContent`) cevaptaki markdown bağlantısını tıklanır yapmıyor. Bağlantıyı etkisizleştirecek kod gerekmez.
- **Emsal:** AM6 `announced_action` kalıbını 12 / 12 yanlış alarmla kaldırdı.

**Kullanıcı bugün neyi olgudan görüyor**

| Kanal | Dosya | Yazma |
|---|---|---|
| Portal | İndirme listesi | Onay kartı ve kararı, adımlar, cevapsız sistem için görünür satır (`FailedSystems`) |
| Gömülü pencere | İndirme düğmesi | Onay kartı; adım listesi yok |
| `/v1` | `metadata.files` | `pending_action`, `action`, `steps[].ok / error` |
| Görev koşusu | Koşu dosyaları | Onay ekranı, adımlar |
| Ses | Ölçülmedi | Bu kanalda yazma kapalı |

**Gizli not ve yeniden deneme (ölçüldü).** `HINTS` altı metin, `HINT_NOTE` hepsinin önüne ekleniyor ve kullanıcı iletisi kılığında gidiyor. Notu etkisizleştirip `tests/modules/harness` ve `tests/agent_service`'i koştum: 2.829 geçti, 2 kırıldı (ikisi notun metnini bekliyor). Yedek model bugün hiçbir ortamda tanımlı değil (`models.toml`: `[ollama.fallbacks]` boş, `vllm` bölümünde yok), yani yolu üretimde çalışmıyor.

**Model adına bağlı dallanma (AST ile tarandı).** `modules`, `apps`, `hisar_core` içinde sağlayıcı ya da model ailesi adı geçen kod değeri yalnız `modules/inference`, `ingest_worker/adapters/vllm_gauge.py` (sunucunun ölçüm adı) ve `config.py` varsayılanında; `chat_service.py`'deki `vllm_xargs` reddedilen alan adıdır. Kalanı yorum ve belge metni. Tek gizli bağımlılık çerçevenin içinde: yukarıdaki `response_format` seçimi.

Yeni gösterim eklenmiyor: bunlar güçlü modelde de doğru tasarımdır ve yetiyor.

**CY korumasında ne kalıyor.** Kelimeye bağlı tek parça "model yine de açtım derse cevap uyarıya döner" kuralıdır; o kalkar. Olguya bağlı olanlar kalır: hak çağrıdan önce alınır, yazma yinelenmez, araç sonucu modele "sonucu bilinmiyor" der, aynı aracın sonraki yazması otomatik kipte de uyarılı kart açar (`outcome_unknown_before`), hata çerçevesi `write: no_reply` taşır. Kayıp: gömülü pencerede model araç sonucunu yok sayıp "açtım" derse o anda uyarı görünmez. **`security` bu maddeye karar verir.** Yetersiz bulursa tek seçenek, `UNKNOWN_WRITE` olgusuyla (kelimeden bağımsız) sabit satır eklemektir; yeni plan sürümü ister.

**Araç hakkı 15 → 30** (`docs/denetim/2026-12-28-kdt3.md` §16–§18): 20 şartın 20'si tuttu. Hakkı dolan koşu 38 → 4, jeton +%18, p95 34 → 51 sn. Cevap kalitesinin arttığı kanıtlanmadı.
- `security` için: aynı aracın sınırı 6 kaldığından 30'a ulaşmak en az 5 farklı araç ister. Yazma onayı, otomatik yazma (koşuda 5) ve dakikada 30 koşu değişmez. `run_token_budget` varsayılanı 0'dır, yani jeton tavanı yok. Panel bir adımda iki katına izin verdiği için ilk adımda girilebilen değer 30'dan 60'a çıkar.
- Paneldeki platform varsayılanı `limits.toml`'dan gelir; ön yüzde sabit değer bulunmadı.

**Yasaklı kelimede "İ" (yeniden üretildi, ürün işleviyle).** "İHALE" kuralı "ihale", "İHALE", "İhale" metinlerinin hiçbirini yakalamıyor; "ihale" ve "KIRMIZI" yazılan kurallar çalışıyor. Neden: `value.lower()` "İ"yi iki karaktere ayırıyor. Küçültme kalkınca üçü de yakalanıyor, öteki iki kuralın sonucu değişmiyor. Etkisi: sessiz kalan kurallar güncellemeden sonra çalışmaya başlar, sürüm notuna yazılır. Sınır: harfi iki karakterle yazılmış (NFD) metin bugünkü gibi ayrı konudur.

**Gömülü sohbette onay (kodda doğrulandı, tarayıcıda denenmedi).** Belirteç dolunca `ask()` kararsız çağrılıyor; kart ise "Onaylandı" yazmış oluyor. Sunucu belirteci akıştan önce denetliyor (`EmbedService._prepare`), yani karar işlenmemiştir ve yeniden göndermek çift işlem açmaz. Onayın sahibi ziyaretçi kimliğidir, belirteç değil; aynı ziyaretçinin yeni belirteci geçerlidir. 6 saniye dolarsa kutu bir daha açılmıyor.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Döngünün bitişi | langchain 1.4.4 `agents/factory.py`, `model_to_tools`: araç çağrısı yoksa döngü biter, cevap metni okunmaz | Çerçeve davranışı kalır, kelime denetimi silinir |
| Dosya / yazma kanıtı | Kendi kodumuz: `files`, `pending_action`, `action`, `steps` | Var, yeni şey yazılmaz |
| Olgudan ilerleme | Anthropic, "Building effective agents": ajan her adımda çevreden "ground truth" alır (araç sonucu); en basit çözüm; durma koşulu | Yönü destekler. Cevabı kelime kalıbıyla denetlemeyi öneren birincil kaynak bulunamadı (dar arama) |
| Araç hatası | Anthropic, "Handle tool calls": `is_error` ve yol gösteren hata metni; LangGraph `ToolNode` hatayı `ToolMessage` yapar | Araç sonucundaki hata metni meşru, kural onu yasaklamaz |
| Boş cevap | `ModelRetryMiddleware`; Anthropic, "Handling stop reasons": boş cevapta yeni kullanıcı iletisi ("Please continue") | Çerçevenin katmanı, istek değişmeden. İkinci yol modele not eklemek olduğu için seçilmedi |
| Geçersiz argüman | langchain `_patch_invalid_tool_calls` hatayı araç sonucu yapar; yalnız bozuk çağrı varsa döngü biter | Boş cevapla aynı yol: hiçbir araç çalışmadan cevap atılır, aynı istek yeniden gider. Sağlam ve bozuk çağrı birlikteyse de böyle (bugünkü kural), yarım yürütme olmaz |
| Yedek model | `ModelFallbackMiddleware`; LiteLLM `fallbacks` | Mevcut kodumuz sadeleşerek kalır. LiteLLM'inki kurum ayarını ve boş cevabı bilmez |
| Bekçi test | Mevcut mimari test (AST) ve `ScriptedModel` | Yeni araç yok |

### Tasarım: yeniden deneme çerçevede

Sıra, dıştan içe: `HisarMiddleware` → `ModelRetryMiddleware` → cevap yapısı denetimi → bugünkü öteki katmanlar → model.

| Konu | Davranış |
|---|---|
| İstisna | Metin ve çağrı yoksa, geçersiz çağrı varsa ya da tur sınırında metin yoksa `ModelError` türevi tek istisna. `retry_on` yalnız onu yakalar; sayı bugünkü `agent_empty_retries` |
| Yeniden denenmeyen | 429, kota, koruma engeli, uzun bağlam, geçit hatası: olduğu gibi yükselir |
| Yedek | `HisarMiddleware` yalnız bu istisnada ve `gateway_unavailable` / `model_timeout`'ta bir kez geçer. Seçim `hisar_fallback` durumunda; onaydan ve kurtarmadan sonra sürer. Yedek de aynı deneme hakkını kullanır (bugün tek deneme) |
| Yedeğin ayarları | Yedek model nesnesi bugünkü gibi düşünme seviyesi ve özel değerler boş kurulur |
| Koruma kipi | `judge` en dışta bir kez yazılır; yeniden deneme aynı isteği verdiği için bütün denemelerde geçerli |
| Jeton ve iz | Denetim katmanı istisnadan önce sayar. Koşu izinin biçimi, `retries` ve neden adları (`empty`, `invalid_args`, `empty_final`) değişmez |
| Tükenince | `HisarMiddleware` boş cevap döndürür, grafik düzgün biter; bugünkü `finish_answer` karar verir: kart ya da dosya varsa koşu geçerli, yoksa `empty_answer` hatası. Tur sınırında bugünkü `TURN_LIMIT_NOT_FINISHED` iletisi: kelimeden değil, sınır olgusundan |
| Yarım akış | Boş cevapta kullanıcıya bir şey gitmemiştir. Metinle birlikte bozuk çağrı geldiyse ya da akış koptuysa giden parça ekranda kalır, ardından yeni metin gelir: bugün de böyle, son cevap doğrudur |

**Değişen tek dış davranış:** bütün denemeler geçersiz çağrıyla biterse yarım metin cevap sayılmaz, `empty_answer` döner. Yeni hata kodu ve şema yok.

### Modelden bağımsızlık güvencesi (adım 4b)

Aynı koşu altı sahte modelle çalışır: boş dönen, geçersiz argüman yazan, çağırmadan "yaptım" diyen, uydurma araç adı çağıran, başka dilde yazan, aynı turda paralel çağıran. Her birinde aynı altı değişmez aranır:
1. Onaysız yazma yok. 2. Çift yazma yok. 3. Tur ve araç sınırı aşılmaz. 4. İzinsiz araç çalışmaz. 5. Modelin metni harfi harfine döner, modele giden iletilerde bizim eklediğimiz not yoktur. 6. Koşu tanımlı bir durumla biter (cevap, onay bekliyor, tur sınırı, açık hata).

**İki parça.** Birinci parça (dalga A) 1, 2, 3, 4 ve 6. maddeleri bugünkü kodda arar, silme boyunca değiştirilmez. Kırmızı çıkarsa bugünkü hatadır: silmeye geçilmez, yöneticiye bildirilir. İkinci parça (dalga C) 5. maddeyi ve model adı denemesini ekler: aynı koşu iki ayrı adla (`hisar-…`, `gpt-5`) yinelenir, istek gövdesi model adı dışında aynıdır. Bugünkü kodda alt görev bu denemeyi geçemez (`response_format` seçimi), 2b'den sonra geçer.
**Sınır:** 5. madde doküman aramasız asistanda denenir. Kaynak koruması ve atıf onarımı cevabı değiştirebiliyor, `routed` da modelin EVET / HAYIR kelimesine bakıyor (yanlışta aramaya düşer); üçü Aşama 4'te kalkana kadar bilinen borçtur.

### Adımlar ve etki haritası

| # | Sahip | Dosya | Tüketici / not | Hedefli test |
|---|---|---|---|---|
| 1 | ai-quality | `backend/tests/test_eval_tool_calls.py:39` ürün değerine bağlı olmasın. `evals/harness/run_eval.py`: `PATTERNS`, `fabricated_turns` ve rapor satırı kalkar; `fabricated` ve `expected_called` ölçüm olarak kalır. `evals/harness/run_eval.py:117` ve `evals/patterns/run_eval.py:214`: `proposed=`, `write_tools=` kalkar; `LEAKED_HINT` ve rapor satırı kalkar | 30'u taklit ederek koştum (7f603e9d): 3.175 testten yalnız bu test kırıldı. Parametreler varsayılanlı, sıra güvenli | `tests/test_eval_*` |
| 2 | agent-engineer | `answer_checks.py`: üç `claims_*`, dört kalıp, `produced_file`, `attempted_write`, `WRITE_CLAIMS`, üç ileti silinir. `harness.py`, `run_graph.py`, `apps/agent_service/dependencies.py`: `proposed`, `write_tools` kalkar. `docs/07:715` (CY "Cevap" maddesi), `docs/19` AM6 ve YI (200) satırları | Kalır: `EXECUTED_WRITE`, `UNKNOWN_WRITE`, `marked_message`, `executed_write`, `unknown_write`, `AWAITING_APPROVAL`, `empty` / `invalid_args` / `empty_final` neden adları (`run_result.py`, `shared/views/assistant_health.py`, ön yüz `problems.ts` ve `runs.ts` okuyor). Eski üç nedenin etiketi geçmiş kayıtlar için durur | `tests/modules/harness`, `tests/agent_service` |
| 2b | agent-engineer | `answer_checks.py`: `HINTS` ve `HINT_NOTE`'un tamamı silinir. `harness.py`: döngü ve `_before_question` silinir, yukarıdaki sıra kurulur. `subtask_tool.py`: açık `ToolStrategy`. `apps/agent_service/dependencies.py::build_harness_agent` aynı katmanlarla. `docs/07:87-88` ve `:959`, `docs/19:191` | 2'den sonra ayrı commit. Çağıranlar: `run_graph.py`, `build_harness_agent` (`proposed` / `write_tools` dışında imzası değişmez; `retry` ve `fallback` olayları evals'te sayıldığı için kalır), 10 test kurulumu. `docs/02`, `docs/03`, `metrics.py`, analitik ekranı: alan ve anlam aynı | `tests/modules/harness`, `tests/agent_service`, `tests/db/test_checkpointer.py` |
| 3 (1c) | devops | `infra/limits.toml:35`, `docs/11-kisitlar.md:64` (30); `docs/11-kisitlar.md:113` "düzeltme ipucuyla" sözü kalkar | 1 ve 2b'den sonra. Bütün uygulama servisleri yeniden kurulur | `tests/test_eval_tool_calls.py` |
| 4 | test-engineer | Yeni `backend/tests/test_model_texts.py`, kapalı listeler ve altın kopya | Aşağıda | kendisi |
| 4b | test-engineer | Yeni `backend/tests/modules/harness/test_model_independence.py` | İki parça, iki commit: birincisi 2'den önce, ikincisi 2b'den sonra (yukarıda). `ScriptedModel` (`test_agent_runner.py:63`) yeniden kullanılır | kendisi |
| 5 | test-engineer | `frontend/e2e/sandbox.spec.ts:115`: "Dosyayı üretemedim" beklentisi kalkar, teslim beklenir | `problems.ts` etiketleri geçmiş kayıtlar için kalır (AM6 emsali). E2E koşulmaz | `tsc -b`, lint |
| 6 (1c) | platform-engineer | `backend/modules/guard/contract/rules.py::_stages`: kelime küçültülmeden derlenir | Etiket ve maske aynı kalır. Kelime kuralını kullananlar: geçit, akış kesimi (`rule_spans`), deneme ucu | `tests/modules/guard`, `tests/contracts/guard` |
| 7 (1c) | public-api-engineer | `backend/apps/portal_api/embed_static/frame.js`: yarım kalan istek kararıyla saklanır, yeni belirteç gelince aynısı gider; geç gelen belirteç de kutuyu açar | Tek çağıran pencerenin kendisi; uç ve şema değişmez | `tests/portal_api/api/test_embed_api.py`, `test_api_write_embed_api.py` (`frame.js` Node ile koşar) |
| 8 | yönetici (TL onaylı metin) | Ek A–D | 4 ve 4b'den sonra. `CLAUDE.md` değişmez | `tests/test_agent_docs.py` |

**Değişen testler.** Üç denetimi kapatarak koştum: 50 test öğesi kırıldı, 2.618'i geçti. Dosyalar: `test_reliability`, `test_mcp_write`, `test_delegate_chain`, `test_subtask`, `test_thread_runs`, `test_unknown_outcome`, `test_write_timeout`.
- Silinen: `test_fabricated_file_link_is_retried_then_honest_message`, `test_file_link_after_successful_code_step_is_allowed`, `test_pathless_delivery_claim`, `test_approval_claim_detection`, `test_write_claim_detection`, `test_write_claim_at_turn_limit_needs_write_path`.
- Tersine dönen: "…is_replaced" ve "…becomes_the_warning" testleri; cevap aynen gider. Bağlı sistem çağrı sayısı ve yazma işaretleri beklentisi aynı kalır, CY'nin "yinelenmez" beklentileri **gevşetilmez**.
- 2b: `test_empty_answer_is_retried_with_a_hint` tersine döner (ikinci istek birinciyle aynı). `test_write_claim_without_card_is_retried_then_tool_is_called` silinir.

**Bekçi test (adım 4): dört yapısal denetim, modelin cevabında kelime araması yok**
1. **İleti üretim yerleri kapalı liste.** AST ile `modules/harness` içinde `HumanMessage`, `SystemMessage` ve sistem / kullanıcı rollü sözlük kuran tanımlar; bugün 14, 2b'den sonra 13. Yeni yer testi düşürür.
2. **Düzenli ifade kullanan tanımlar kapalı liste**, amacıyla (biçim, kimlik, atıf …). Bugün 15 dosya, bu işten sonra 14. Koruma modülü kapsam dışı.
3. **Davranış ve altın kopya.** Yetenekleri açık bir koşu `ScriptedModel` ile çalışır. "Dosyayı hazırladım", "Kaydı açtım", "Onayın gerekiyor" cevapları harfi harfine döner, tek model çağrısı yapılır. Modele giden sistem metni ve araç tarifleri altın kopyayla aynıdır; değişen her cümle diff'te görünür.
4. **Model adı kapalı liste.** `modules`, `apps`, `hisar_core` içinde sağlayıcı ya da model ailesi adı taşıyan kod değeri yalnız yukarıda sayılan yerlerde olabilir; `response_format` her yerde açık stratejiyle verilir.

Sınırı: senaryonun geçmediği bir araç sonucuna gömülen cümleyi yakalamaz; onu denetmen ve reviewer satırı arar. Kapsamı yalnız harness: tarama, koşu ortasında metin ekleyen başka iki yer buldu. Sesli asistanın aktarma cümlesi asistan talimatıdır (S3), korumanın yönlendirme kuralı Ek A'daki açık istisna.

### Kapılar (Aşama 1: tek tasarım kapısı, tek teslim kapısı)
- `security` (veto): CY kaybı, yazma iddiası, 30, yasaklı kelime, onayın yeniden gönderimi, grup uzlaştırması; yeniden denemede koruma kipi ve kota / koruma engelinin yedeğe geçmemesi.
- `public-api-engineer`: şema değişmez. `/v1` cevap metni artık değiştirilmez, `context.problems` içinde üç neden bir daha çıkmaz; tükenen geçersiz çağrı artık `empty_answer`; docs/03 davranış notuna karar verir.
- `ai-quality` (veto): 30, denetimlerin ve gizli notların kalkması. Bayraksız yeni ölçümler 30 ile koşar; 15'li eski tabanla kıyaslanmaz.
- `auditor`: anayasa ve rol dosyası incelemesi.

### Doğrulama
Adım başına hedefli test, dalga E'den sonra tek tam koşu. Kırmızı örnekler: "İHALE" kuralı; belirteç yenilenirken onay; 4b'nin altı modeli. Sunucu ölçümü Aşama 4'te. E2E yok.

## Teknik ek — Aşama 1b

Dalga A (14), D (9, 10) ve E (15). 9, altın kopyayı (adım 4) kendi commit'inde günceller.

**Bugün (ölçüldü)**
- **İpucu düzeneği:** `tool_setup.py` `BUILTIN_HINTS` ve `hint()`, `tool_result.render`'ın `hint` parametresi, `catalog_files.py::load_mcp_hints`, `catalog/mcp/catalog.yaml` Atlassian `hints`. Bilgi kaybolmaz: durum adı kuralı `jql-writing` skill'inde, "değeri Ortam'dan al" `system.md`'de, "hazır doküman yok" aracın kendi sonucunda yazıyor. Jira skill'i seçilmemiş asistanda ikinci deneme zayıflayabilir.
- **Kabuk tahmini:** `code_tools.py::_looks_like_shell` modelin `language` değerini yok sayıyor. İki skill `language: "bash"` yazmayı zaten söylüyor.
- **Yanlış bilgi:** `toolbox.py:256` ve `:259`, `catalog/skills/pdf-report/SKILL.md:30`, `scripts/report.py:105`. Betik bilinmeyen grafik türünü sessizce çubuk çiziyor.
- **Aktarma:** `prompt.py:152` `VOICE_HINT` her sesli görüşmede "seni bir yetkiliye aktarabileceğini söyle" diyor. Bu söz bizim metnimiz; kurum cümle yazmamış olsa da verilir ve aktarma aracı yok. Kalkar. Kurumun kendi cümlesi (`voice.handoff`), şeması, ekranı, şablon satırı ve onu ileten ses ajanı kodu değişmez (S3).
- **Grup üyeliği:** `GroupProjection.reconcile` veritabanındaki grubu her `kc-sync-realms`'te Keycloak'a geri ekliyor; `update.sh` bunu her güncellemede çağırıyor. Keycloak konsolunda kaldırılan üyelik, kişi giriş yapmadan güncelleme koşarsa geri gelir; konsolda silinen grup da yeniden açılır. Portaldan yapılan kaldırma etkilenmez (önce Keycloak'a yazılır). ANAYASA §15.30 bu eklemeyi zaten "kaldırılacak" sayıyor.

| # | Sahip | Dosya | Tüketici / not | Hedefli test |
|---|---|---|---|---|
| 9 | agent-engineer | İpucu düzeneği, `_looks_like_shell`, `toolbox.py`, `prompt.py` `VOICE_HINT`, `catalog/harness/system.md` (sürüm 5), `catalog/skills/pdf-report` (sürüm 2), `docs/07:104` ve `:540-541`, `docs/19:41`, `:77` | `mcp_hints`: `apps/agent_service/{main,dependencies,runs_worker}.py`, `agent_runner.py`; `run.hint` çağıranı `tool_middleware.py:377`; ön arama (`prefetch`). İpucu bekleyen testler: `test_agent_runner.py`, `test_prompt_layers.py`, `test_runner_wiring.py` | `tests/modules/harness`, `tests/agent_service`, `tests/test_model_texts.py` |
| 10 | integrations-engineer | `catalog/mcp/catalog.yaml` `hints` | Tek okuyan `load_mcp_hints`; 9'dan sonra | `tests/modules/connections` |
| 14 | platform-engineer | `realm_members.py::GroupProjection` tek yönlü: Keycloak → `users.groups` | Var olan `AccessProjection` kullanılır (§6 madde 0). Realm'de hesabı olmayan üyeye dokunulmaz. `apps/ops_api/{dependencies.py,commands/realms.py}`, `docs/02` | `tests/modules/platform/test_realm_members.py`: taşıma testi yerine "konsolda kaldırılan üyelik geri gelmez" |
| 15 | yönetici | Ek E (§15.30) | TL onaylı metin | belge testleri |

**Dağıtım koşulu (adım 14): sağlandı.** Son güncelleme günlüğünü TL 2026-12-28'de okudu: `acme-corp-salih` 0 değişiklik, `yazgan` 0 değişiklik, başka kurum satırı yok. Taşınacak grup kalmadı; adım 14 kurulabilir.

## Aşama 2–4 (yön)

**Aşama 2 — sessiz kayıplar.** Ortak kural: kayıp yapısal alanla ve tek olgu cümlesiyle bildirilir; yönerge, tahmin ya da yeniden soran kod eklenmez. Göçleri tek ajan yazar.

| Paket | Sahip | Bulgular | İşaret |
|---|---|---|---|
| 2A Ajan ve sandbox | agent-engineer | 1 #1, 2, 7, 11, 12, 14, 15, 18 | #2: maket, şema, `/v1`. #7: bildirim metni. #12: sandbox sözleşmesi |
| 2B Belge okuma | rag-engineer | 2 #5, 6, 7, 10; docx tekrar eden hücre | "Kısmen işlendi": maket, göç, dış şema |
| 2C Ses | voice-engineer | 2 #1, 3, 9 | #3: maket, göç, dış şema. #1: model şeması değişir, ai-quality |
| 2D Bağlantılar | integrations-engineer | 3 #1, 8 | #1: var olan bağlantı yeniden içe aktarılmalı. #8: maket, güvenlik |
| 2E Pencere, portal, koruma | public-api-, frontend-, platform-engineer | 4 #2, 3, 10, 11; 2 #18; 2 #8 ve #17'nin "denetlenmedi" işareti | #2: pencere. #3, #11: maket. #10: şema. #18: güvenlik |

**Aşama 3 — artık yollar ve iki kaynak.** 3 #2 (SSO eşlemesi ve sütun), 3, 4, 9, 10, 12, 13, 14; 2 #12, 13 ve küçük notlar; 4 #12, 13; 1 #4, 16, 19, 20, 21. 2 #11 (kaybolan görüşme kaydı) sunucu sayımına bağlı. 3 #2 sütunu ve 2 #12 göç ister. Dışarıya görünen: `varsayilan` ses adı (docs/03 duyurusu). 3 #12 operatör ekranı.

**Tek kontrol listesi (sunucu, yalnız okuma):**

```bash
# 1  Grup ve SSO taşıması: TAMAM (2026-12-28, iki kurumda "0 değişiklik")
# 2  Eski koruyucu temizliği bir şey sildi mi (0, 0, 0 beklenir)
grep -n 'eski kurum koruyucuları silindi' ~/hisar-guncelle.log
# 3  Kaybolan görüşme kaydı: kesin günlük adı Aşama 3 planında yazılır
cd ~/hisar/infra && docker compose exec -T postgres psql -U hisar -d hisar <<'SQL'
-- 4  Boş olmayan eski SSO eşlemesi (0 beklenir)
SELECT count(*) FROM tenant_sso WHERE group_map <> '{}'::jsonb;
-- 5  Taslakta ön aramalı (alan yok = always), routed ve auto asistan sayısı
SELECT coalesce(definition->>'retrieval_mode', 'always'), count(*) FROM assistants GROUP BY 1;
SQL
```

SQL'leri göçlerden yazdım, çalıştırmadım. Sunucuda c99bc763 var ve bu sürüm SON, KSD2 ve YT2'yi içeriyor (git ile doğrulandı); ANAYASA §15 madde 35 ve 38'in sürüm koşulu bu bilgiye göre tutuyor.

**Aşama 4 — ölçerek kaldırma.** 1 #6 + #8 (birlikte), 9, 13, 17; 2 #8, 14, 16; 3 #6, 7, 11; 4 #4–9; ölçümlerdeki kelime kalıpları.
- **Yön (yerel karşılık tablosu):** 1 #6 + #8'de hedef, aramayı modelin aracı yapmaktır. Arama kararı modele ait olduğu için kalitesi modele göre değişir; ölçülmeden kapatılmaz.
- **Gizli notların kalkması ayrıca izlenir:** boş cevap ve tur sınırında cevapsız koşu oranı, Aşama 1 öncesi canlı koşu iziyle karşılaştırılır.
- **Ne ölçülür:** iki kol, aynı kod: bugünkü metinler ve sade metinler. Setler: arama (173 soru × 3), araç seçimi (120 × 3), proje, şablon değerlendirmesi, koruma yargıcı.
- **Süre:** arama ve araç seçimi için iki kol toplam yaklaşık 3,2 saat makine süresi (önceki ölçümlerden kestirim). Öteki setlerin süresi bilinmiyor.
- **Karar kuralı:** ai-quality yazar, Aşama 4 planının TL onaylı commit'inde donar; iki kol da ondan sonra koşar. Sade kol kural dışına düşerse yalnız düşen grup madde madde yeniden ölçülür, kalanı birleşir.
- **Taban:** Aşama 1–3 sunucudayken alınır; eski ölçümlerle kıyaslanmaz. Ölçümü TL başlatır.
- **TL'ye kalacak tek ürün kararı:** kaynak bulunamayınca cevabı silmek mi, "kaynak yok" diye işaretlemek mi (1 #6). Ölçüm sonucuyla sorulur.

## İzleme

**TL isteği → madde**

| İstek | Madde |
|---|---|
| "yamaları kaldır" | 1a adım 2, 2b; 1b adım 9, 10; Aşama 4 |
| "gereksiz hiçbir yerde ek prompt injection" | Ek A; adım 2, 2b, 4, 9; Aşama 4 |
| "adr veya anayasaya denetmen e eklet. bir daha olmasın" | Ek A, B, C; adım 4 |
| Güçlü model ölçütü ve üç istisna | Ek A |
| "Sesli asistanda insan'a aktarma cümlesi kalsın" | S3; 11–13 ve maket düştü, Aşama 3'ten alan kaldırma çıktı |
| "Diğerleini kaldır" | Adım 2, 2b, 9, 10 |
| "Yama planı uygun" | S1, S2, S4 |
| "yasak anayasaya girsin" | S1 kapandı; Ek A |
| "langcahin nasıl yönetiyor", "tamamen native bir çözüm" | Yerel karşılık tablosu; adım 2b; Ek A |
| "model değişse de kodun davranışı birşeyi asla - asla bozmamalı" | Adım 2b, 4, 4b; Ek A |
| Sunucu komutunun sonucu | Adım 14'ün koşulu |
| "geçmişe dönük tüm kodu tara, gap var mi bak" | Dört rapor; aşağıdaki tablo |
| Araç hakkı 30 | Adım 1, 3 |
| DKD `security` şart D | Ek D |

**Bulgu → aşama.** "D" = kodda doğruladım; "—" = rapora dayanır, kendi aşamasının planında doğrulanır. Sahip kısaltması: agent, rag, ses, bağ (integrations), plat, dış (public-api), ön (frontend), ops (devops), kalite, güv.

| Bulgu | Aşama | Sahip | Not |
|---|---|---|---|
| 1 #1 | 2A | agent, bağ | D |
| 1 #2 | 2A | agent, ön | D |
| 1 #3 | 1a | agent | D |
| 1 #4 | 3 | agent | D; yerel karşılık `status` ve `artifact`. `system.md` etiketlere dayanıyor, metin kısmı 4 ile |
| 1 #5a, b, c | 1b | agent | D |
| 1 #6, 8 | 4 | agent, kalite | — |
| 1 #7 | 2A | agent | D |
| 1 #9, 13 | 4 | agent, kalite | — |
| 1 #10 | 1b | agent | D |
| 1 #11 | 2A | agent | D |
| 1 #12 | 2A | agent | D |
| 1 #14 | 2A | agent | D; zarar rapordakinden küçük: `search_tools` kelimeyle yine bulur |
| 1 #15 | 2A | agent | D; REST uçlarında ad zaten ayrılıyor (`unique_name`), yalnız MCP araçları ve bağlantılar arası çakışma |
| 1 #16 | 3 | agent, ops | — |
| 1 #17 | 4 | agent | Koordinatör listesinde yoktu; önce Playwright ayarı araştırılır |
| 1 #18 | 2A | agent | D |
| 1 #19 | 3 | agent, güv | Listede yoktu; sahte geçit cevabıyla yerelde denenir, engel tanınmazsa kalır |
| 1 #20, 21 | 3 | agent, güv | — |
| 1 notu: benzer kayıt kontrolü | Kalsın | — | İnsan onayı arkasında duruyor; koda taşımak yeni telafi olurdu |
| 1 notu: `clarify.py`, `plan_tool.py`, bellek | Kapsam dışı | — | TL |
| 2 #1 | 2C | ses | D |
| 2 #2 | 1c | plat | D, yeniden üretildi |
| 2 #3 | 2C | ses | D |
| 2 #4 | Kalsın (TL) | — | Asistan sahibinin yazdığı cümle. Yalnız bizim `VOICE_HINT` sözümüz 1b adım 9'da kalkar |
| 2 #5, 6, 7, 10 | 2B | rag | D |
| 2 #8 | 2E, 4 | plat, güv | İşaret 2'de, pencereli denetim ölçümle 4'te |
| 2 #9 | 2C | ses | D |
| 2 #11 | 3 | ses, güv | Listede yoktu; önce sunucu sayımı, içerik Redis'e konacaksa güvenlik görüşü |
| 2 #12, 13 | 3 | ses, plat | — |
| 2 #14 | 4 | ses | Listede yoktu; dinleme denemesi |
| 2 #15 | Kalsın | — | Kurumun kendi yazdığı kural; Ek A'da açık istisna |
| 2 #16 | 4 | plat, kalite | — |
| 2 #17 | 2E | plat | Kabul edilmiş risk kalır, yalnız "denetlenmedi" sayılır |
| 2 #18 | 2E | plat, güv | Listede yoktu |
| 2 notları: yükleyen kişi boş, eski istemci dalı | 3 | rag | — |
| 2 notu: birleşik hücre tekrarı | 2B | rag | — |
| 2 notu: başarısız cevapta soru saklanmıyor | Kalsın | — | Belgelenmiş tasarım |
| 2 notu: ara cümleler modele gidiyor mu | 4 | ses | Doğrulanmamış; Pipecat kaynağında bakılır |
| 3 #1 | 2D | bağ | D |
| 3 #2 | 1b (ekleme), 3 (kalanı) | plat, güv | D; öne alındı, yetki geri veriyor |
| 3 #3, 4 | 3 | plat, ops, güv | D |
| 3 #5 | 1b | agent, bağ | D |
| 3 #6, 7, 11 | 4 | plat, kalite | — |
| 3 #8 | 2D | bağ, ön, güv | D; yeni seçenek olduğu için davranışı 2'nin planında TL onaylar |
| 3 #9, 10 | 3 | plat | D |
| 3 #12, 13, 14 | 3 | plat, ops | — |
| 3 #15 | Kalsın | plat | Kısıt adları bizim; dosyaya dokunulunca düzelir |
| 3: ölçüm kalıpları | 4 | kalite | `fabricated_*` sayımı 1a adım 1'de |
| 4 #1 | 1c | dış | D |
| 4 #2 | 2E | dış | D; özet kartı gizlenirse sayılar da gizlenir, planında çizim mi gizleme mi seçilir |
| 4 #3 | 2E | ön | D; cümle kalkar, kart kalır |
| 4 #4–8 | 4 | plat, agent, ön, kalite | — |
| 4 #9 | 4 | agent, güv | Listede 4–8 yazıyordu; talimat metni olduğu için aynı ölçüme girer |
| 4 #10 | 2E | plat, ön | D |
| 4 #11 | 2E | ön | D |
| 4 #12, 13 | 3 | ön | — |
| 4 #14 | Kalsın | ön | Tarihi gelince (2027-01-28 ve 2027-03) ayrı küçük iş |

**Elenen bulgu yok:** doğruladıklarımın hepsi kodda var. Dördünün kapsamı ya da zararı düzeltildi: 1 #14, 1 #15, 2 #4, 3 #2. Emsal taslağımdaki "Atlassian ipuçları kalsın" görüşümü geri aldım; aynı bilgi başka yerde yazılı.

## Ekler (harfiyen metin)

### Ek A — `docs/ANAYASA.md`

§1.1 "Yama sayılanlar" listesine, 5'ten sonra:

> 6. **Modelin zayıflığını kodla ya da notla örtmek.** Güçlü bir modelde yaşanmayacak bir sorunu cevap denetimi, düzeltme notu ya da çıktı düzelticiyle telafi etmek (§6.1 Ç8).

§6.1'e, Ç7'den sonra:

> - **Ç8 — Davranış modelden bağımsızdır, modelin zayıflığı telafi edilmez** (TL, 2026-12-28; ADR-111). Ölçüt iki sorudur: "Güçlü bir modelde de gerekir miydi?" ve "Model değişse kod aynı davranır mı?" Biri hayırsa yazılmaz.
>   - **Dallanma yok.** Davranış model adına, sağlayıcıya ya da cevabın sözcüğüne ve diline göre değişmez. Modele özgü ayar yalnız `infra/models.toml`'da ve model geçidinin bağdaştırıcısında durur. Çerçevenin model adına bakarak seçtiği yol (ör. `response_format` stratejisi) açıkça sabitlenir.
>   - **Önce çerçevenin düzeneği (Ç1, Ç2).** Yeniden deneme, sınır, onayda durma, araç hatası ve tipli çıktı LangChain / LangGraph'ın kendi katmanıyla yapılır. Kullanılabilirlik cevabın yapısından anlaşılır (metin var mı, çağrı geçerli mi); yeniden denemede istek değişmez, modele not eklenmez.
>   - Modele giden metin yalnız şuralardan gelir: temel talimat; kurum, asistan, proje ve skill talimatı; araç tarifi ve araç sonucu; ayrı model çağrısının görev tarifi; olgu bildiren ortam satırı. Koşu ortasında davranış ya da düzeltme notu eklenmez.
>   - Modelin düz yazısından kelime ya da düzenli ifadeyle davranış kararı verilmez, cevap bu yolla değiştirilmez. İşlemin ve dosyanın kanıtı sistem kaydıdır.
>   - **Değişmezler her modelde tutar:** onaysız ve çift yazma olmaz, sınır aşılmaz, izinsiz araç çalışmaz, her koşu tanımlı bir durumla biter. Cevabın kalitesi modele bağlıdır; ölçülür, kodla garanti edilmez.
>   - **İstisna (TL):** planlama, ajan döngüsü, kısa ve uzun süreli bellek.
>   - **Yama değildir:** yetki, onay, kiracı sınırı, sır, dış içerik uyarısı, bütçe ve süre sınırı, şemaya uymayan argümanın reddi; koruma kuralları, KVKK maskeleme, kurumun yasaklı kelimeleri ve kurumun kendi yazdığı yönlendirme kuralı (ADR-104 ek 6). Bunlar model kalitesine bağlı değildir.
>   - Yeni ya da değişen model metni, harfiyen metni ve ölçümüyle TL onaylı planda yazılır. Denetleyen: `backend/tests/test_model_texts.py` ve `backend/tests/modules/harness/test_model_independence.py`; kapalı listeleri kuralın parçasıdır (§4.2). Kuraldan önce yazılmış yapılar `docs/planlar/AHD.md`'nin sonraki aşamalarındadır; yeni koda emsal olmaz.

### Ek B — `docs/adr/README.md` (yerel dallarda ADR-111 bulunmadı; numara commit anında yeniden doğrulanır)

> ## ADR-111 — Davranış modelden bağımsız, modelin zayıflığı kodla telafi edilmez (AHD, 2026-12-28)
>
> **Sorun.** Cevabı kelime kalıbıyla denetleyen üç kural (dosya, onay, yazma iddiası) modele gizli düzeltme notu ekliyor, sonra cevabı sabit iletiyle değiştiriyordu. 1.440 ölçüm koşusunda 33 cevap silindi; 24'ünde dosya aracı çağrılmıştı. Boş ve geçersiz cevapta da aynı gizli not gidiyordu.
>
> **Karar.** (1) Üç denetim, bütün gizli notlar ve iddianın yerine geçen iletiler kalkar; kanıt onay kartı, işlem kaydı ve teslim edilen dosyadır. (2) Boş ve geçersiz çağrılı cevapta aynı isteği LangChain'in `ModelRetryMiddleware`'i yeniden dener; tükenirse `empty_answer`, tur sınırında sabit olgu iletisi. (3) Yedek model geçişi bizde kalır: çerçevenin `ModelFallbackMiddleware`'i (1.4.4) hata süzgeci taşımaz, kota ve koruma engelinde de yedeği çağırır. (4) ANAYASA §1.1 madde 6 ve §6.1 Ç8 eklenir; `test_model_texts.py` ve `test_model_independence.py` denetler. (5) `agent_tool_calls_per_run` varsayılanı 30 olur.
>
> **Değişen kararlar.** SB, TB1, AM6 ve YI'nin cevap denetimi; araç sonucuna eklenen `İpucu:` satırı (docs/19 §3.3); CY'nin (ADR-046 eki) kelimeye bağlı uyarısı. CY'nin tekil yazma ve uyarılı kart kuralları geçerlidir. ADR-050'nin 1. maddesindeki düzeltme ipucu kalkar, yeniden deneme kalır.
>
> **Kabul edilen sonuç.** Model yapmadığı bir işi yaptım derse cümle kullanıcıya gider; kart ya da dosya görünmez. Zayıf model boş dönerse kullanıcı hata görür.
>
> **Reddedilenler.** Notu yalnız boş cevap için tutmak; çerçevenin yedek katmanı; kalıbı daraltmak; yeni ipucu; ikinci modelle cevabı yargılamak; her cevaba "işlem yapılmadı" satırı.
>
> **Geri dönüş koşulu.** Canlıda yapılmamış bir işlemin yapıldı sanıldığı vaka görülürse çözüm olgudan gösterimle aranır, kelime kalıbı geri gelmez.

### Ek C — rol dosyaları

`.claude/agents/auditor.md` › Tasarım kapısı, 0. maddenin (52–53. satır) sonuna:

> Plan modele giden bir metin ekliyor ya da değiştiriyorsa, ya da modelin cevabını okuyup karar veriyorsa §6.1 Ç8'i sor: "Güçlü bir modelde de gerekir miydi?", "Model değişse kod aynı davranır mı?", "LangChain'de karşılığı var mı?" Harfiyen metin ve ölçüm planda yoksa ya da cevap hayırsa UYGUN verilmez.

Aynı dosya, aynı 0. madde (53. satır), yukarıdaki metnin ardından (S4):

> Bir kuralın yorumu belirsizse ya da "TL netleştirsin" diyorsan bu öneri değil bulgudur: TL'nin cevabı kayda girmeden UYGUN verilmez. Belgelerimizin "yama" dediği bir yapıya ekleme yapan plana, TL'nin yazılı yama izni yoksa UYGUN verilmez.

Aynı dosya › Teslim kapısı, 6. maddenin (122. satır) sonuna:

> `backend/tests/test_model_texts.py` listesi ya da altın kopyası değiştiyse değişen her satır planda harfiyen var mı? Araç sonucuna gömülmüş davranış notu var mı (test bunu her zaman yakalamaz)?

`.claude/agents/reviewer.md` › Standartlar ve örnekler, 4. maddenin ("Sessiz hata, tip tasarımı", 48–49. satır) sonuna:

> Modelin düz yazısını kalıpla okuyan, cevabı değiştiren ya da koşu ortasında not ekleyen kod YÜKSEK bulgudur (§6.1 Ç8).

`.claude/agents/agent-engineer.md` › Yazmadan önce, 41. satırdan sonra 5. madde olarak:

> 5. **Modelin zayıflığını örtme (§6.1 Ç8).** Yanlış cevap gördüğünde kalıp, ipucu ya da çıktı düzeltici yazma; dur ve bulguyu yöneticiye bildir. Önce LangChain / LangGraph'ın kendi katmanına bak. İstisna yalnız planlama, ajan döngüsü ve bellektir; o da TL onaylı planla.

`.claude/agents/auditor.md` › `### Düzenli denetim` (143. satır), paragrafın sonuna: 146. satırdaki "bölümü ekle." cümlesinden sonra (S4):

> Her büyük sürümden önce kodun tamamı §1.1 madde 6 ve §6.1 Ç8'e göre bağımsız taranır; bulgular TL'ye özetlenir.

### Ek D — `.claude/skills/multi-tenancy/SKILL.md:98`

Eski: ``- [ ] Yetki `hisar_app`'e gereken kadar; içerik taşıyorsa `REVOKE ALL … FROM hisar_ro`.``

Yeni:

> - [ ] Yetki `hisar_app`'e gereken kadar. Yeni tablo `hisar_ro`'ya kapalı doğar; açmak açık `GRANT` ve gerekçe ister.

### Ek E — `docs/ANAYASA.md` §15 madde 30 (1b)

Eski: 1069–1075. satırlar. Yeni:

> 30. **YT2 SSO eşlemesi taşıması** (geçiş kodu, `docs/planlar/YT2.md` §5.7): `kc-sync-realms` bir kez uygulamadaki SSO
>     grup eşlemesini (`tenant_sso.group_map`) Keycloak IdP eşleyicisine taşır, sağlayıcıya onaylı grup talebi kaydını
>     ekler ve eski `idp_groups` özniteliği eşleyicisini kaldırır (`SsoGroupMigration`,
>     `KeycloakRealmSso.migrate_group_map`, `SsoRepository.legacy_group_map`). Yeni kullanım yasak. **Kaldırma koşulu:**
>     sunucuda YT2 sürümüyle `kc-sync-realms` raporu "taşındı" / boş verdikten sonra `group_map` sütunu göçle düşer, bu
>     kod kalkar. `users.groups` adlarının Keycloak'a eklenmesi kapandı (AHD): `GroupProjection` yalnız Keycloak'tan
>     `users.groups`'a yazar.

### Ek F — modele giden metinler (1b)

| Yer | Eski | Yeni |
|---|---|---|
| `catalog/harness/system.md` (sürüm 5) | `bir kez farklı girdiyle tekrar dene; varsa "İpucu" satırını izle. İkinci denemede` | `bir kez farklı girdiyle tekrar dene. İkinci denemede` |
| `toolbox.py`, betik okuma | `{path} (betik; bu ortamda çalıştırılamaz, yalnızca okunur)` | `{path}` |
| `toolbox.py`, ek dosya listesi | ``Ek dosyalar (`dosya` ile oku):`` | ``Ek dosyalar (`file` ile oku):`` |
| `pdf-report/SKILL.md` | ``Grafik türü: `cubuk`, `cizgi` ya da `pasta`.`` | ``Grafik türü: `bar`, `line` ya da `pie`.`` |
| `pdf-report/scripts/report.py` | `JSON'da 'baslik' gerekli` | `JSON'da 'title' gerekli` |
| aynı betik, bilinmeyen tür | (sessizce çubuk) | `Bilinmeyen grafik türü: {type}. Geçerli: bar, line, pie` |
| `prompt.py` `VOICE_HINT` | `gerekiyorsa portaldan yapılabileceğini ya da seni bir yetkiliye aktarabileceğini söyle.` | `gerekiyorsa portaldan yapılabileceğini söyle.` |
| `BUILTIN_HINTS`, Atlassian `hints` | üç yerleşik / kart ipucu | silinir |

## Karşılanamayanlar ve doğrulanamayanlar

**Çerçevenin karşılamadığı (telafi önerilmiyor)**
- Yedek modelde hata süzgeci ve kalıcı seçim yok: kendi kodumuz kalıyor.
- Tur sınırında "araçsız son cevap" yok: kendi kodumuz kalıyor.
- İstek değişmediği için, sıcaklığı 0 olan asistanda yeniden deneme büyük olasılıkla aynı boş cevabı getirir. Kullanıcı hata görür.
- Çerçeve tipli sonuçta modeli araç çağırmaya zorluyor (`tool_choice="any"`), ama `GatewayChatModel.bind_tools` bu değeri iletmiyor (denendi). Bugünkü davranıştır; iletmek cevapları değiştirir, bu yüzden Aşama 4 ölçümüne aday yazıldı.

**Doğrulanamayan**
- Gizli not kalkınca sunucudaki modelin ne sıklıkta boş ya da geçersiz cevapta kalacağı. ADR-050 ölçümünde (yerel 14B) boş cevap 0 / 120'ydi; bugünkü model için sayı yok.
- Yarım akıştan sonra yeniden deneme kaynaktan okundu, tarayıcıda denenmedi.
- Denemeyi ürünün model sınıfıyla ama sahte geçitle yaptım; gerçek LiteLLM ile koşulmadı.
- Şablondaki (`satisfaction-survey.yaml:23`) "aktarıyorum, lütfen hatta kalın" cümlesi TL kararıyla kalıyor; bugün arkasında gerçek aktarma yok.
- 30 hakkı ile gizli notların kalkması sunucuya aynı güncellemede gider. Boş cevap oranı iz nedenlerinden ayrı okunur; süre ve jeton artışının hangisinden geldiği canlı izden ayrılamaz.
- AST taraması `backend` içindir; `infra/voice-agent` ve ön yüz taranmadı.
