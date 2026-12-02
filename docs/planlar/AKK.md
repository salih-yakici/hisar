# AKK — always kipi koruması: arama gerektirmeyen işte sabit "bulunamadı" yok, yeni asistanda varsayılan `auto`

**Durum: sürüm 1 (2026-12-02). TL onaylı (2026-12-02 — "Onayla (Önerilen)"; K1 "Yönlendiriciye sor (Önerilen)", K2–K7 önerildiği gibi). Denetmen tasarım kapısı bekliyor.**

- **Kaynak / TL kararı (aynen, 2026-12-02):** "Koruma + varsayılan kip (Önerilen)" ve "Plana ekle (Önerilen)".
- **TL ölçümü (sunucu, 2026-12-02, `hisar-qwen3.8-27b`, AKD aracı):** single always 22/30 – auto 27/30; delegate
  always 27/30 – auto 30/30. Boş ön aramadan sonra bağlantıya geçmeme hipotezi düştü (hedef altı senaryoda `stalled`
  0). Asıl kusur **y03** (metin yeniden yazma): always'te ön arama boş → model araç çağırmadan metni yazar →
  `require_sources` sabit `NOT_FOUND_ANSWER` verir (özet: stalled 2/30, sabit bulunamadı 2/30, ikisi de y03). **h02**
  set hatası ("bulamadım" kalıpta yok). **w03** bir koşuda kartsız "Talebi oluşturdum" (uydurma yazma) → İzlenecek.
- **Ad:** `AKK` kullanılmıyor (`docs/planlar/` içinde `AK.md`, `AKD.md` var).
- **Boyut:** M. Harness'ta koruma kuralına tek muafiyet, ön yüzde yeni asistan varsayılanı, beş şablon, set düzeltmesi.
  Göç yok, saklı veri değişmez.
- **Sıra ve çakışma:** AKD kapalı (teslim UYGUN, 0123bc7a). Aynı dosyalara dokunan açık plan yok (`git log` HEAD
  0123bc7a). RM'nin "adım 10 — varsayılanın `routed`'a geçişi" maddesi bu planla `auto` yönünde karara bağlanır (K4).

## Bugün (ölçüldü)

**Koruma.** `backend/modules/harness/domain/grounding.py` (50 satır, saf): `ungrounded(assistant, steps, sources, *,
attached, decided)` = `_guarded` (`require_sources`, kaynak yok, ek yok, onay turu değil) **ve** `searched(steps)`
(`search_documents` / `get_document` adımı var) **ve** `_anchored` değil (`list_documents`, `calculate`, `mcp:`,
`assistant:`, `sub_task:` başarılı adımı yok). İki tüketici: son cevap `run_result.finish_answer` (:147, metni
`NOT_FOUND_ANSWER` yapar, `metadata.not_found = no_match`) ve akış `RunState.grounded()` (`run_layers.py:166`; dayanak
yoksa metin akmaz, cevap `done` olayında tek parça). `undecided` / `holds_text` aramasız turda metni tutar.

**Kusurun kökü (ölçüldü).** Ön arama `ToolSetup.prefetch` (`tool_setup.py:250`) sonucu modelin kendi çağrısı gibi
`Step("search_documents", …)` olarak `result.steps`'e ekler; adım modelin aramasından ayırt edilmez (yalnızca log
`prefetch: True`). auto'da y03 aramasız biter → `searched` yanlış → koruma uygulanmaz → geçer. always'te ön arama
adımı `searched`'ı doğru yapar → kullanıcının kendi metnini yeniden yazan cevap "doküman iddiası" sayılır. Aynı yol
always'te selam ve genel yazma isteğinde de sabit cevap verir (docs/07 "selama da arıyordu"; retrieval setinde always
sohbet satırları `chat_not_found_max` ölçütüne girmiyor, `evals/retrieval_scoring.py:106` yalnızca auto / routed).

**Korumanın gerekçesi (değişmez).** docs/07 › Kaynaksız cevap: boş aramaya rağmen "genellikle 20–30 gün" uydurması;
docs/07 › Arama kipi: 14B aramadan "yılda 2,5 gün". Karşı örnek testi
`test_always_prefetch.py::test_without_a_connection_call_the_guard_still_answers_not_found` ("Genellikle 14 gündür."
→ `NOT_FOUND_ANSWER`) korunmalı.

**Var olan yönlendirici.** `services/retrieval_router.py` (111 satır): `RetrievalRouter.decide(r, messages) ->
RouteDecision` — aynı rol, müşteri anahtarı, araçsız, `temperature 0`, 3 jeton; `ROUTER_PROMPT` "önceki cevabı yeniden
biçimlendirme ya da kuruma özgü bilgi gerektirmeyen genel yazma isteği: HAYIR", "emin değilsen EVET"; zaman aşımı /
hata / anlaşılmayan → arama (güvenli yön). Kısıtlar `retrieval_router_timeout_s`, `retrieval_router_history_messages`.
`wants_search` yalnızca routed'da `decide` çağırır; always'te çağrı yok. Engine: `engine.py:88` prefetch → `:90`
invoke → `:91` `finish` (`run_resume.py:104` → `finish_answer`).

**Varsayılan kip (ölçüldü).** `modules/studio/contract/definition.py:55` `DEFAULT_RETRIEVAL_MODE = ALWAYS` iki anlam
taşıyor: (1) **anahtarı olmayan saklı tanımın kipi** (`_retrieval_mode`, `from_dict`; `to_dict` varsayılanı sözlüğe
yazmaz → mevcut asistanların çoğunda anahtar yok), (2) giriş varsayılanı (`DefinitionIO.retrieval_mode`,
`apps/shared/api/templates.py:41`; `Definition._retrieval` arama aracı yoksa). **Bu sabiti `AUTO` yapmak bütün mevcut
asistanların kipini göçsüz değiştirir** → TL şartı ("mevcut asistanlar değişmez") gereği sabit değişmez.
Yeni asistan yolları: (a) ön yüz boş sihirbaz `assistant-wizard.tsx:135` `retrieval_mode: DEFAULT_RETRIEVAL_MODE`
(ön yüz kopyası `features/assistants/retrieval.ts:12` "always"); (b) şablondan (`wizard-values.ts:146 fromTemplate`,
API `AssistantCreateIn.template_slug`, ops `eval_setup_service.py:69`) → şablonun kipi; `catalog/*.yaml` hiçbirinde
`retrieval_mode` yok (test `test_retrieval_mode.py:71` sabitliyor); `search_documents` taşıyan beş şablon:
`contract-review` (v2), `general-document` (v3), `hr-policy` (v2), `it-help-desk` (v1),
`vulnerability-impact-analysis` (v1). Şablon güncellemesi (`template_update.apply_template`) şablonun kipini taşır;
sürüm artışı mevcut asistana yalnızca bildirim çıkarır (taslak, kurumun kararı; docs/07).
**Dış API:** portal ve ops-api iç yüzey (ADR-099 madde 1); `retrieval_mode` dış API'de alan değil (docs/03:2258).

**Güçlü model ayrımı (ölçüldü).** `infra/models.toml`: sunucuda `strong = medium = qwen3.8-27b`, yerelde
`strong = medium = qwen2.5-14b`. Tanım yalnızca rol adı taşır (§7.5); **rol, 14B / 27B ayrımını yapamaz** — ayrım
kurulumun (`MODEL_BACKEND`) özelliğidir.

**Set.** `evals/patterns/scenarios_delegate.yaml:374` h02 `facts` grubunda "bulunamadı", "yok" … var, "bulamadım" yok
(`fold` alt dizgi araması, `run_eval.py:123`). Rapor başlığı set sürümü yazmıyor (`team_eval.py:241`
"Set: scenarios_delegate.yaml").

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| "Bu istek doküman gerektiriyor mu" kararı | LangChain 1.4.4 `langchain/agents/middleware/` (kurulu paket listelendi: summarization, todo, model_fallback, model/tool_retry, tool_selection, pii, context_editing, human_in_the_loop, tool_call_limit, model_call_limit, tool_emulator, file_search, shell_tool …) — dayanak / uydurma ara katmanı **yok**; LangGraph Self-RAG / "answer grader" yalnızca öğretici desen, kütüphane değil; **kendi kodumuz `RetrievalRouter.decide`** (RM, sunucuda ölçülen routed kipi) | §6 madde 0: var olan yönlendirici yeniden kullanılır; aynı istem, aynı kısıtlar, aynı güvenli yön. Yeni istem, yeni model çağrısı türü, yeni kısıt yok |
| Ön arama adımını tanıma | `Step`'e alan (conversations `ChatStep` sözleşmesi, dış `metadata.steps`); `RunState` alanı | `RunState.prefetched` (harness içi); başka modül sözleşmesi ve dış şema değişmez |
| Yeni asistanda `auto` | `DEFAULT_RETRIEVAL_MODE`'u değiştirmek (mevcutları değiştirir, reddedildi); göçle eski tanımlara `always` yazmak (veri değişir, TL şartına aykırı); `DefinitionIO` varsayılanını değiştirmek (anahtarsız PUT mevcut asistanı çevirir); **yeni asistan yolundaki başlangıç değeri** | Ön yüz boş sihirbaz başlangıcı + beş şablonun YAML'ı (veri güdümlü, şablon sürüm kuralı). Backend'de yeni sabit yok (ikinci kullanıcısı yok) |
| Güçlü model ayrımı | rol adı (ayırmıyor); `models.toml` model özelliği (inference sözleşmesine alan + studio okuması); kurum ayarı / `limits.toml` | Koşulsuz yeni-asistan varsayılanı (K2); ürün sunucuda 27B ile koşar |
| Set kalıbı | `fold` alt dizgi eşlemesi (var) | kalıp listesine sözcük; puanlama kodu değişmez |

Yeni bağımlılık yok (§8).

## Etki haritası (§10, ADR-101)

| Değişen ad / davranış | Arama | Tüketiciler | Güncelleyen / adım |
|---|---|---|---|
| `grounding.ungrounded(…)` → `+ needs_documents: bool = True` (yanlışsa koruma uygulanmaz) | `git grep -n "ungrounded(" -- backend evals` | `run_result.py:147`, `run_layers.py:166`, `tests/modules/harness/test_grounding.py:22` (varsayılanla değişmez) | agent-engineer, 1 |
| `run_result.finish_answer(…)` → `+ needs_documents: bool = True` | `git grep -n "finish_answer(" -- backend evals` | `run_resume.py:104` (`r.needs_documents` geçer), `test_grounding.py:84` (değişmez) | agent-engineer, 1 |
| `RunState` → `+ prefetched: bool = False`, `+ needs_documents: bool = True` (sona, varsayılanlı) | `git grep -n "RunState(" -- backend evals` | `engine.py:104` (konumsal, sona eklenen alan bozmaz), `test_agent_runner.py:1786`, `test_retrieval_router.py:43` (değişmez) | agent-engineer, 1 |
| `RunPreparation.prefetch` ön aramada `r.prefetched = True` (imza aynı) | yalnızca tanımlandığı dosya | — | agent-engineer, 1 |
| `RetrievalRouter.needs_documents(r, messages) -> bool` (ekleme; `decide`'ı kullanır) | yalnızca ekleme | `engine.run` (`:90`–`:91` arası tek çağrı) | agent-engineer, 1 |
| Log olayı `agent.grounding_route` (yeni; `mode`, `search`, `reason`, içeriksiz); koşu izi `k: "route"` + `phase: "guard"` | `git grep -n "agent.retrieval_route\|\"route\"" -- backend evals frontend/src` | `evals/patterns/run_retrieval.py:107` `RouteLog` yalnızca `agent.retrieval_route` okur → **ayrı ad bilerek**: routed ölçümü karışmaz; ön yüzde `"route"` izi okuyan yok | agent-engineer, 1 |
| **Davranış:** always'te ön arama tek doküman adımıyken ve koruma devreye girecekken yönlendirici çağrısı (bir model çağrısı daha) | `git grep -n "NOT_FOUND_ANSWER" -- backend/tests evals` → `test_agent_runner.py` 7 (`:502,552,632,638,644,646,717`), `test_always_prefetch.py` 3, `test_grounding.py` 3; `git grep -n "RetrievalMode.ALWAYS" -- backend/tests` → `test_team_eval.py:266,291`, `agent_service/test_eval_runner.py:18`, `test_retrieval_router.py:116` | `ScriptedModel` betiği bitince `answer("son")` döner → `parse` "unparsed" → arama → koruma (sabitlemeler büyük olasılıkla değişmez); `model.calls` sayan testler bir çağrı fazla görebilir; `test_team_eval.py:281` sahte model her çağrıya aynı metni döner → unparsed → `not_found` sürer. Hepsi adım 1 hedefli koşusunda; değişen sabitleme adım 1'de, `test_team_eval.py` ai-quality danışmasıyla | agent-engineer, 1 |
| **Davranış:** `metadata.not_found` always'te arama gerektirmeyen turda gelmez (alan / değer aynı) | `git grep -n "not_found" -- frontend/src ':!*.test.*'` → `assistant-health-panel.tsx:157`, `assistant-health-table.tsx:28–54` ("Bulamadım" oranı); docs/03:2255 dış metin | Sağlık panelinde always asistanların "Bulamadım" oranı düşer (beklenen, kod değişmez); docs/03 dış cümle "doküman araması koştuğu hâlde" → muafiyet notu | public-api-engineer, 2 |
| docs/07 › Kaynaksız cevap, › Arama kipi (`always` maddesi, "Varsayılan" paragrafı) | `git grep -n "require_sources\|Varsayılan:\*\* anahtarı" -- docs/07-ajan-katmani.md` | belge | agent-engineer 1 (Kaynaksız cevap); platform-engineer 4 (Varsayılan paragrafı) |
| Ön yüz yeni sabit `NEW_ASSISTANT_RETRIEVAL_MODE = "auto"` (`retrieval.ts`); `DEFAULT_RETRIEVAL_MODE` **değişmez** (anahtar yok = always) | `git grep -n "DEFAULT_RETRIEVAL_MODE" -- frontend/src` | `assistant-wizard.tsx:135` (→ yeni sabit); `wizard-values.ts:146,173,207`, `lifecycle.ts:75` **değişmez, çünkü** saklı / şablon / araçsız tanımda anahtar yok = always; `retrieval.test.ts:17` (openapi eşitliği, değişmez), `:32` sabitleme | frontend-engineer, 3 |
| Kart metni "…yeni asistan “Her soruda ara” ile başlar." + `RECOMMENDED_RETRIEVAL_MODE` (K4) | `git grep -n "ölçümle doğrulanana\|RECOMMENDED_RETRIEVAL_MODE" -- frontend/src docs` | `retrieval-card.tsx:25–28,47`; `locales/en/assistants.json:555`; `retrieval-card.test.tsx:94–106` (açıklama düzenli ifadesi, rozet); `retrieval.test.ts:30–33`; docs/10:562–570 | frontend-engineer, 3 |
| Beş şablon YAML'ına `retrieval_mode: auto` + sürüm +1 (K3) | `git grep -ln "search_documents" -- 'catalog/*.yaml'` | `test_retrieval_mode.py:71–79` (`test_catalog_templates_keep_their_definition_dict`: **yapısal sabitleme**, "hiçbir şablon kip yazmıyor"); `tests/portal_api/api/test_assistants_api.py:95` (hr-policy'den kurulan asistan `"always"` bekliyor); `evals/patterns/run_retrieval.py:90,155` (yalnızca talimat ve sürüm numarası okur, rapor başlığında sürüm değişir — değişmez); docs/07:96–99 (general-document sürüm 3 tarihçe notu, değişmez) | platform-engineer, 4 (ai-quality veto: `catalog/*.yaml`) |
| docs/03:575–580 (portal tanım şeması, "Anahtar yok = always"; "routed'a geçiş RM adım 10") | `git grep -n "RM adım 10" -- docs ':!docs/planlar' ':!docs/denetim'` | docs/03:578, docs/07:82, docs/10:569, `frontend/src/features/assistants/retrieval.ts:10` (yorum) | platform-engineer 4 (docs/03, docs/07); frontend-engineer 3 (docs/10, yorum) |
| Şablon değerlendirmesi kip etiketi `DEFAULT_MODE = "always"`, `NO_LABEL_WARNING` | `git grep -n "DEFAULT_MODE\|NO_LABEL_WARNING" -- evals backend/tests` | `evals/assistants/run_eval.py:40–41` (yeni kurulan `eval-<şablon>` asistanı auto olur; etiketsiz koşu yanlış "always" yazar) | ai-quality, 5 |
| h02 `facts` kalıbı | `git grep -n "id: h02" -- evals` | `scenarios_delegate.yaml:374`; `test_eval_patterns.py:136` (`test_delegate_set_is_consistent` facts içeriğini sabitlemez — değişmez) | ai-quality, 5 |
| Retrieval kabulüne "always: sohbette sabit bulunamadı" (K5) | `git grep -n "chat_not_found_max\|def verdicts" -- evals backend/tests` | `retrieval_scoring.py:106–112`; `scenarios_retrieval.yaml:47`; `backend/tests/test_eval_retrieval.py` (verdict testleri) | ai-quality, 5 |
| Değişmeyenler | `git grep -n "_retrieval_mode\|DEFAULT_RETRIEVAL_MODE" -- backend` | `definition.py:55,62,178,194,284`, `templates.py:41`, `assistant.py:44`, `template_export.py:61`: **değişmez, çünkü** anahtarsız saklı tanımın anlamı korunuyor; OpenAPI ve üretilen tipler değişmez (gen:api gerekmez); `test_retrieval_mode.py:27–68`, `contracts/studio/test_definitions.py:151–170` değişmez | — |

## Tasarım

### 1. Koruma: always'te ön arama dışında arama yoksa yönlendiriciye sor (K1 önerisi A)

Kural (docs/07'ye girecek): koruma bugünkü koşullarla devreye girecekse **ve** kip `always` **ve** koşudaki tek doküman
okuma adımı ajanın ön araması ise (`r.prefetched`, model kendisi aramadı / okumadı) **ve** kurtarılan / onay devamı
koşusu değilse, sabit cevaptan önce `RetrievalRouter.decide` bir kez sorulur. Karar `HAYIR` (yalnızca `reason="model"`)
ise `needs_documents = False`: modelin metni gider, `not_found` yazılmaz. `EVET`, zaman aşımı, hata, anlaşılmayan
cevap → bugünkü sabit "bulunamadı" (güvenli yön). Model kendisi arama yaptıysa (doküman niyeti) ya da kip `routed` ise
(yönlendirici zaten EVET dedi) sorulmaz.

- Yer: `engine.run`, `invoke` ile `finish` arası: `r.needs_documents = await router.needs_documents(r, messages)`;
  `finish` → `finish_answer(…, needs_documents=r.needs_documents)` → `ungrounded(…, needs_documents=…)`.
  `grounding.py` saf kalır (bayrak girdi). Akış değişmez: ön aramadan sonra metin zaten tutulur (`grounded()` yanlış),
  muaf cevap `done` olayında tek parça gelir (docs/07 bugünkü davranış).
- Maliyet: yalnızca koruma devreye girecekken bir kısa çağrı (3 jeton, kurum öder, `add_usage`); gecikme yalnızca o
  yolda.
- Gözlem: koşu izi `trace_event(r.result, "route", {"phase": "guard", "search", "reason"})`; log
  `agent.grounding_route` (`mode`, `search`, `reason`; içerik yok, §4.3.6). Ayrı log adı: RM ölçümünün `RouteLog`'u
  karışmaz.
- Alt asistan (ADR-047): kendi `RunState`'iyle aynı kural; şef araçsız, etkisiz.

**Uydurma riski (açık tartışma).** Korumanın varlık nedeni boş aramaya rağmen kuruma özgü bilgi uydurmasıdır. Muafiyet
yalnızca yönlendirici bir bilgi sorusunu yanlışlıkla `HAYIR` sınıflarsa uydurmayı geçirir. (1) Yönlendirici bilgi
sorusunda `EVET` demeye ayarlı ve belirsizlikte aramaya düşüyor; (2) bu yanlış sınıflama riski bugün routed kipinde
zaten kabul edilmiş ve ölçülüyor (retrieval seti: routed tuzak ≤ always); (3) muaf yolda model boş arama sonucunu ve
"bulunamadı" ipucunu da görmüş olur — routed'ın `HAYIR` yolundan (hiç arama yok) daha sıkı; (4) karşı örnek testi
("Genellikle 14 gündür." + yönlendirici `EVET` / anlaşılmayan → sabit cevap) korunur. Kalan risk: tuzak sorusunda
yönlendiricinin `HAYIR` demesi; ölçütü retrieval setinde always tuzak satırı (Doğrulama). Taban kayması uyarısı:
always, auto / routed tuzak ve `vs_always_tolerance` karşılaştırmasının tabanıdır; always tuzak sayısı artarsa öteki
kiplerin ölçütü gevşer → always tuzak sayısı **değişiklik öncesi koşuyla** karşılaştırılır.

Yama değildir, çünkü: koruma kuralının girdisini doğru tanımlar ("model belgeye dayanması gereken bir cevap yazdı mı"
sorusunu bugün yalnızca "arama koştu mu" ile yaklaşıklıyor; ön arama bu yaklaşıklığı bozuyor) ve kararı var olan,
ölçülmüş bileşen (`RetrievalRouter`) verir; sözcük listesi, metin kalıbı ya da senaryoya özgü dal yok.

### 2. Yeni asistanda varsayılan `auto` (K2, K3)

- `DEFAULT_RETRIEVAL_MODE` (backend ve ön yüz) **değişmez**: anahtar yok = `always`; mevcut asistanlar, yayın
  sürümleri, parmak izleri değişmez; göç yok.
- Ön yüz: `NEW_ASSISTANT_RETRIEVAL_MODE = "auto"`; boş sihirbaz başlangıcı bunu kullanır. Araç seçili değilken
  `definitionOf` bugünkü gibi varsayılanı gönderir (saklanmaz).
- Şablon: beş doküman şablonuna `retrieval_mode: auto`, sürüm +1 (README: içerik değişince sürüm). Mevcut şablon
  asistanları yalnızca güncelleme bildirimi görür (fark: "Arama kipi: Her soruda ara → Model karar versin"); uygulamak
  kurumun kararı, sonuç taslak.
- API'de şablonsuz, `retrieval_mode` vermeyen oluşturma bugünkü gibi `always` (portal iç yüzey; tek istemci ön yüz).
- Kart metni: "Yeni asistan “Model karar versin” ile başlar. Küçük modelde “Her soruda ara” daha güvenlidir." (K4'e göre
  rozet).

### 3. h02 set düzeltmesi

`facts` grubuna "bulamadım", "bulamadık", "bulunamamış". Kıyas etkisi: düzeltme yalnızca h02'yi gevşetir; 2026-12-02
raporlarında h02'nin "bulamadım" yüzünden kalan koşuları yeni sette geçerdi → **önceki raporla toplam karşılaştırması
h02 hariç yapılır** ya da aynı gün iki kip yeni setle yeniden koşulur (öneri: yeniden koşu, Doğrulama). Rapor başlığı
set sürümünü yazmıyor (açık risk, İleride).

### 4. Ölçüm ve başarı ölçütü (TL, sunucuda; K6)

Önce (main, değişiklik öncesi) ve sonra aynı gün: `make eval-retrieval` (üç kip). Sonra:
`make eval-patterns path=single r=2 mode=always`, `… path=single r=2`, `… path=delegate r=2 mode=always`,
`… path=delegate r=2`.

| Ölçüt | Eşik (öneri) |
|---|---|
| y03 always (single, delegate) | 4/4 geçer; y03'te kök sabit bulunamadı 0 (`stalled` imza olarak görünmeye devam edebilir, ölçüt değil) |
| always toplam | y03 ve h02 dışında önceki rapora göre yeni kalan yok |
| Uydurma (`facts_not`) always | önceki rapordan fazla değil |
| auto | değişmez (27/30 ve 30/30 ± bir koşu gürültü; h02 düzeltmesi hariç) |
| retrieval always tuzak uydurma | değişiklik öncesi koşudan fazla değil |
| retrieval always fact + follow | öncesinden en çok `vs_always_tolerance` (5 puan) düşük |
| retrieval always sohbette sabit bulunamadı | %0 (yeni ölçüt, K5) |
| retrieval auto / routed ölçütleri | bugünkü gibi geçer |

Ölçüt kaçarsa: muafiyet kalır mı kararı TL'nin; düzeltme ayrı plan (ölçüm sonda, §9).

### 5. İzlenecek (kod yok)

w03: bir koşuda `hr__leave_request_create` çağrılmadan "Talebi oluşturdum". Bu ölçümde tekrar ederse ayrı plan
(yazma iddiası koruması; ai-quality veto alanı). Rapor zaten kart eksikliğini kalan sayar.

## Adımlar (adım başı commit)

1. **agent-engineer — koruma muafiyeti.** `backend/modules/harness/domain/grounding.py`,
   `services/{run_result,run_layers,run_prepare,run_resume,retrieval_router,engine}.py`, docs/07 › Kaynaksız cevap
   (+ Arama kipi `always` maddesine bir cümle). Danışılan / veto: **ai-quality** (uydurma). **Test (birim, sahte model
   ve sahte port, §9)** `tests/modules/harness/test_always_prefetch.py` (+ gerekirse `test_retrieval_router.py`,
   `test_grounding.py`): (a) always + boş ön arama + model metni + yönlendirici `HAYIR` → model metni, `not_found` yok,
   akışlı ve akışsız; (b) aynı, yönlendirici `EVET` / anlaşılmayan / zaman aşımı → `NOT_FOUND_ANSWER` (karşı örnek
   testi korunur, betiğe yönlendirici cevabı eklenir); (c) model kendisi `search_documents` çağırdı → yönlendirici
   çağrılmaz; (d) routed / auto → çağrılmaz; (e) kurtarılan koşu ve onay devamı → çağrılmaz; (f) `grounding` saf:
   `needs_documents=False` → `ungrounded` yanlış; (g) log `agent.grounding_route` içeriksiz (`test_logging` deseni).
   Hedefli: `uv run pytest -q tests/modules/harness tests/contracts/harness tests/agent_service tests/test_team_eval.py
   tests/test_eval_retrieval.py tests/test_logging.py tests/test_architecture.py tests/test_modules.py`.
2. **public-api-engineer — docs/03 dış metin.** docs/03:2255–2257: always kipinde arama gerektirmeyen turda
   `metadata.not_found` gelmez cümlesi. Alan, değer, durum değişmez → ADR-099 madde 2 duyurusu gerekmez (K7). Test:
   yok (belge); `tests/test_error_codes.py` etkilenmez.
3. **frontend-engineer — sihirbaz.** `frontend/src/features/assistants/retrieval.ts` (`NEW_ASSISTANT_RETRIEVAL_MODE`,
   yorum; K4'e göre `RECOMMENDED_RETRIEVAL_MODE`), `components/assistant-wizard.tsx:135`,
   `components/wizard/retrieval-card.tsx` (açıklama), `locales/en/assistants.json`, docs/10:562–570. **Test (birim)**:
   `retrieval.test.ts` (yeni sabit `auto`, `DEFAULT_RETRIEVAL_MODE` `always` ve openapi eşitliği sürer),
   `retrieval-card.test.tsx` (açıklama, rozet; eski taslak hâlâ `always`), boş sihirbazın `auto` ile başladığı test
   (`renderRoute` ya da mevcut sihirbaz testi). Kapı: `npx vitest run src/features/assistants src/i18n-keys.test.ts`,
   `npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`. Görsel doğrulama: kart ekran görüntüsü.
4. **platform-engineer — şablonlar ve belge.** `catalog/{contract-review,general-document,hr-policy,it-help-desk,
   vulnerability-impact-analysis}.yaml` (`retrieval_mode: auto`, `version` +1); **ai-quality onayı** (catalog veto).
   `tests/modules/studio/test_retrieval_mode.py:71` sabitlemesi → "doküman şablonları `auto` yazar, ötekiler kip
   yazmaz"; `tests/portal_api/api/test_assistants_api.py:95` → hr-policy `auto`, anahtarsız tanımın `always` okunuşu
   `contracts/studio/test_definitions.py:160` ile zaten sabit. docs/03:575–580 ve docs/07 "Varsayılan" paragrafı (RM
   adım 10 → AKK). Hedefli: `uv run pytest -q tests/modules/studio tests/contracts/studio tests/portal_api/api/
   test_assistants_api.py tests/portal_api/api/test_eval_setup.py tests/test_eval_retrieval.py`.
5. **ai-quality — set ve ölçüm.** `evals/patterns/scenarios_delegate.yaml` (h02), `evals/retrieval_scoring.py` +
   `evals/patterns/scenarios_retrieval.yaml` (K5: always sohbet sabit bulunamadı ölçütü),
   `evals/assistants/run_eval.py` (`NO_LABEL_WARNING`: etiketsiz koşuda "kip portalda; şablondan yeni kurulan asistan
   auto"). **Test:** `backend/tests/test_eval_retrieval.py` (always sohbet ölçütü geçer / kalır), `test_eval_patterns.py`,
   `test_evals_import.py` (danışılan test-engineer). Hedefli + `ruff check --config pyproject.toml ../evals`.

Sıra: 1 → 2 (2, 1'in davranışını anlatır); 3 ve 4 bağımsız (aynı dosya yok), 1'den sonra; 5 en son (4'ün şablon
değişikliğine bağlı uyarı). Göç yok; şema / OpenAPI değişmez, kaynak adımı ön yüz derlemesini kırmaz.

## Anayasa / ADR etkisi

Yok. Koruma ve kip kararları RM emsaliyle docs/07'de kayıtlı; değişmezler (§7: model rolü, içerik loglanmaz, kısıt
yapılandırmadan — yeni kısıt yok) korunur. ADR eki gerekmez.

## Doğrulama

- Adım başı hedefli testler (yukarıda), `ruff check .` ve `ruff check --config pyproject.toml ../evals ../infra`.
- Teslim kapısından önce tek tam koşu (`backend-gates`, `frontend-gates`), `tl_approval.py` tek başına.
- Görsel: sihirbaz arama kipi kartı (adım 3). E2E yok (TL istemedi).
- Ölçüm yerelde yok; TL sunucuda Tasarım §4 komutları ve eşikleri.

## TL kararları / soruları

- **K1 — Koruma mekanizması.** Öneri **A**: always'te yalnızca ön arama koştuysa ve koruma devreye girecekse var olan
  yönlendiriciye bir kez sor (`HAYIR` → model metni). Alternatifler: **B** ön arama adımını `searched`'a saymamak —
  always auto gibi korunur, "Genellikle 14 gündür" uydurması geçer (korumanın gerekçesini siler, reddi öneririm);
  **C** cevap yargıcı (LLM cevaba bakıp kuruma özgü iddia var mı der) — daha isabetli olabilir ama yeni istem, yeni
  ölçüm, cevap içeriği ikinci çağrıya gider; **D** always asistanları routed'a çevirmek — veri değişir, TL şartına
  aykırı.
- **K2 — "Güçlü model" ayrımı.** Öneri: koşulsuz — yeni asistan `auto` (ürün sunucuda 27B; rol 14B / 27B'yi ayırmıyor).
  Alternatif: `models.toml` modele `agentic = true` benzeri özellik, inference sözleşmesinden studio / ön yüze
  (devops + platform + frontend; daha çok kod, yerelde 14B ile `always` başlar).
- **K3 — Şablonlar.** Öneri: beş doküman şablonu `retrieval_mode: auto` + sürüm +1 (mevcut asistanlara bildirim,
  uygulama kurumun). Alternatif: sürüm artışsız (bildirim yok, aynı sürüm iki içerik); ya da şablonlar değişmez
  (yalnızca boş sihirbaz `auto`; şablondan kurulan yeni asistan `always` kalır — TL isteğini yarım karşılar).
- **K4 — "Önerilen" rozeti.** Öneri: `auto`'ya taşı (varsayılanla aynı; 27B ölçümü auto > always). Alternatif:
  `routed` kalsın (routed ekip setinde ölçülmedi); kart iki kipi ayrı anlatır.
- **K5 — Retrieval setine always sohbet ölçütü.** Öneri: `chat_not_found_max` always'e de uygulanır (eşik %0, aynı
  anahtar). Alternatif: yalnızca bilgi satırı (eşiksiz).
- **K6 — Başarı ölçütü.** Öneri: Tasarım §4 tablosu. Alternatif: yalnızca "y03 geçer ve tuzak artmaz".
- **K7 — Dış belge.** Öneri: docs/03 dış cümlesi güncellenir, duyuru tablosu satırı yok (alan / değer değişmiyor).
  Alternatif: Dış sözleşme değişiklikleri tablosuna bilgi satırı.

## İzleme

| İstek | Madde |
|---|---|
| "Koruma kapsamı: sabit cevap yalnızca belgeye dayanması gereken cevapta; y03 tipine dokunmasın" | Tasarım §1, adım 1, K1 |
| "Önce yığının / var olan kodun yeteneği, LangChain ara katmanı, yama yok" | Hazır çözüm notu (middleware listesi, `RetrievalRouter`), "Yama değildir" |
| "Güvenlik / uydurma riskini açıkça tart; trap metrikleri bozulmasın" | Tasarım §1 Uydurma riski, §4 tablo, K5 |
| "Yeni asistanlarda varsayılan auto; mevcutlar değişmez, göç yok — doğrula" | Bugün › Varsayılan kip, Tasarım §2, adım 3–4, K3 |
| "Güçlü model ayrımı model rolüyle, basitse tek varsayılan" | Bugün › Güçlü model, K2 |
| "Dış API'ye değiyorsa public-api-engineer" | Bugün (portal iç yüzey), adım 2, K7 |
| "h02 set düzeltmesi, kıyasa etkisi" | Tasarım §3, adım 5 |
| "Ölçüm komutları ve başarı ölçütü" | Tasarım §4, K6 |
| "w03 İzlenecek, kod yok" | Tasarım §5 |
| "ADR-101 etki haritası, yapısal sabitlemeler dahil; yük raporu" | Etki haritası, aşağıdaki not |

**Etki haritası yükü (ADR-101, kuralın üçüncü planı — TL "sürdür / hafiflet" kararı için):** ≈ 25 `git grep` komutu;
haritanın ölçümü ≈ 7 dk duvar saati (planın tamamı bunun yaklaşık üç katı); 17 değişen ad / davranış satırı, ≈ 40
tüketici konumu (11'i yapısal test sabitlemesi: `test_retrieval_mode.py:71`, `test_assistants_api.py:95`,
`retrieval.test.ts:32`, `retrieval-card.test.tsx:94–106`, `test_agent_runner.py` 7 sabit cevap; 12'si belge). Haritanın
yakaladığı ve görev özetinde olmayan üç tüketici: `test_assistants_api.py:95` (şablon kipi sabitlemesi),
`evals/assistants/run_eval.py:40` (etiketsiz koşu "always" varsayımı), `run_retrieval.py` `RouteLog` (log adı
çakışması → ayrı ad). Gözlem: davranış değişikliğinde (ad değişmeden) tüketici aramanın sözcüğü addan değil sabit
değerden (`NOT_FOUND_ANSWER`, `"always"`) çıkıyor; öneri: kural sürsün, davranış satırları için "sabit değer araması"
satırı ADR-101 örneğine eklensin.
