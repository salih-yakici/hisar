# Ajan katmanı

## Çalışma zamanı

**Harness: LangChain `create_agent` (ADR-041; H20 adım 1'den beri deepagents yok).** Döngü, araç yürütme
çerçevesi ve durum LangChain'in (`create_agent` → LangGraph). Hisar'a özgü olan:

- `services/gateway_model.py` — `GatewayChatModel`: LangChain sohbet modeli, var olan `ModelGateway` portunu
  sarar (LiteLLM, müşterinin anahtarı, ADR-009). Gövde biçimi öncekiyle aynı; `langchain-openai` kullanılmaz.
  **Gelişmiş parametreler (MAY):** asistanın `definition.sampling` değerleri (`top_k`, `top_p` …) `run_graph.py`'de
  rolün bugünkü modelinin şemasıyla (`models.toml` `sampling`, `inference.contract.clean_sampling`) temizlenip
  `GatewayChatModel.model_kwargs` ile gövdeye düz alan olarak gider; LiteLLM `openai/` sağlayıcısında OpenAI dışı adı
  kendisi `extra_body`'ye taşır. Şemada olmayan ya da aralık dışı değer gönderilmez (koşu sürer, yalnızca ad
  loglanır); boş alan hiç gitmez (modelin önerisi). **Yedek modelde gönderilmez:** yedek başka model olabilir,
  kendi önerisiyle çalışır. Özet katmanı aynı modeli kullanır.
  **Düşünme seviyesi (RE, ADR-026 eki):** `GatewayChatModel.reasoning_effort` gövdeye standart üst düzey
  `reasoning_effort` alanıyla gider (LiteLLM aynen geçirir, vLLM şablona çevirir); boşken alan hiç yazılmaz (sunucu
  varsayılanı, Qwen4: kapalı). Değer `AssistantDefinition.reasoning_effort`'tan: ses kanalında ses kartının
  (`voice.reasoning_effort`, kart yoksa boş), öteki kanallarda tanımın, portal genel sohbetinde kişinin seçiminin,
  yoksa kurumun genel asistan ayarının (GDS, aşağıda); API / görev genel asistanı seviye taşımaz. `run_graph.py`
  değeri rolün bugünkü listesiyle
  (`models.toml` `reasoning`, `inference.contract.clean_reasoning`; kablolama `model_reasoning`) temizler; listede
  olmayan gönderilmez, koşu sürer, `agent.reasoning_dropped` yalnızca rol ve seviye adıyla loglanır. **Düşünen
  çağrılar:** ana koşu, PY planlayıcısı ve gözden geçiricisi (`strong` rolünün listesiyle), alt görev (kökün
  asistanını, dolayısıyla seviyesini taşır), alt asistan (kendi tanımından). **Düşünmeyen çağrılar:** bağlam özeti ve
  yedek model (kopyada seviye boşaltılır); koruma
  ve değerlendirme yargıçları ajan dışında, seviye göndermez. **Düşünme metni** (`reasoning_content` / `reasoning`)
  okunmaz: `from_openai` ve `ChunkAccumulator` yalnızca metni ve araç çağrısını alır; cevaba, akışa, geçmişe,
  checkpoint'e ve loga girmez (K3, security koşul 8; `tests/modules/harness/test_reasoning_text.py`). Ölçüm koşucusu
  (`build_eval_runner`) ölçülen modelin yeteneğini `reasoning=` ile alır.
  **Genel sohbette kişinin seçimi (GDS):** sıra kişi > kurum > modelin varsayılanı. Seçim kişinin ayar kaydında
  (`reasoning_effort`, docs/02 › AM5; `GET/PUT /chat-preferences`); `assistant_resolver.py::_general` `SavedReasoning`
  portuyla okur ve tanımın seviyesine yazar, sonrası kurumdan gelen seviyeyle aynı yoldur (planlayıcı ve alt görev
  dahil; özet ve yedek düşünmesiz; alt asistan kendi seviyesiyle). Seviye bugünkü listede değilse
  (`agent.reasoning_dropped`) ya da kayıt okunamazsa (`agent.chat_preference_failed`) kurumun değeri uygulanır. Bellek
  değil tercihtir: kurumun ya da kişinin bellek anahtarı kapalıyken ve paylaşılan projede de geçerlidir. **Yalnızca
  portal kanalı** okur; değerlendirme kanalı (`hisar_channel: eval`: kurumun değerlendirmesi, şablon ölçümü, rozet
  kararı), sesli görüşme, API anahtarı ve görev okumaz: kişinin tercihi kurumun ölçüm sonucunu ve doğrulanmış rozetini
  etkileyemez.
  **Koruma belirteci (KS, ADR-104):** asistan çalıştırmasının her model çağrısı (özet ve yedek
  dahil) imzalı `hisar-guard-token` başlığını taşır (ADR-104 Ek 5: `x-` öneksiz, çünkü LiteLLM `x-` başlıklarını
  izleme üst verisine kopyalıyordu; geçişte guard-service eski `x-hisar-guard-token` adını da okur): iddialar kurum, asistanın kendi tanımındaki `guard_profile` ve
  `semantic_guard` (taslak ve alt asistan kendi tanımından), `aud = guard-service`, imza kasada (agent-service
  `guard-agent`, runs-worker `guard-runs`; `CallerKey.guard` → `LiteLLMGateway`). Asistansız düz model çağrısında
  belirteç yok (geçit kurum varsayılanını uygular); kasa imzalayamazsa çağrı belirteçsiz sürer (K3, uyarı logu).
- `services/harness.py` — `HisarMiddleware` (`wrap_model_call`): araç **izin listesi** (modele yalnızca bu
  çalıştırmanın araçları gider; uydurulan araç adı çerçeveye düşmez), tur sınırı, koruma girdi kipi. Yeniden deneme
  çerçevenin `ModelRetryMiddleware`'i, yedek model çerçevenin `with_fallbacks`'i (aşağıda Cevap denetimi). Bağlam
  bütçesi `ContextEditingMiddleware` (`BudgetEdit`). Araç çağrısının kesişen kaygıları
  `services/tool_middleware.py`'de `wrap_tool_call` katmanları (iz, kurum kuralı, yazma kipi / onay, adım, kayıtlı
  yanıt); yürütme ToolNode'da. Çerçeve talimat eklemez, özetleme yapmaz (ADR-059).
- **Araç argümanı (KS, TL kararı F2):** araç çağrısı argümanı maskelenmez (asistan yolu, düz model geçişi, geçit);
  argümana yalnızca ENGEL kuralları geçitte uygulanır. Akışsızda geçit 400 döner; akışta geçit akış sonunda
  `Content blocked` çerçevesi gönderir, harness aracı yalnızca hatasız biten akışta çalıştırır (`GatewayChatModel`
  araç çağrısını son parçada verir): engelde araç çalışmaz, koşu `content_blocked` ile biter, thread'in sonraki
  iletisi normal işlenir. Profil imzalı koruma belirteciyle geçitte seçilir. Korunacak veri için kurum ENGEL kuralı
  tanımlar.
  **İstek durumu grafiğin durumunda (§6.1 Ç3, DZ3 A4):** `HisarMiddleware.state_schema` (`HisarState`) tur sayısını
  (`hisar_rounds`) ve `search_tools`'la açılan araçları (`hisar_opened`) taşır; model katmanı durumu çağrının
  girdisinden okur, güncellemeyi `ExtendedModelResponse(…, Command(update=…))` ile döner, `search_tools` aracı
  `Command` döner. Tarayıcı adım sayacı `run_layers.BrowserStepLimit`'in durumunda
  (`hisar_browser_steps`, `after_model`). Checkpoint'li koşu onayda durup sürünce alanlar korunur (açılan araçlar
  araç kutusuna geri konur); yeni koşunun girdisi onları sıfırlar (thread'in önceki koşusundan taşınmaz). Yedek
  model kararı saklanmaz: her tur önce asıl modeli dener; koşu kaydının `fallback_used`'ı turun cevaplarının taşıdığı
  model adından okunur (`response_metadata`; dışarı çıkmaz). Ara katman ve araç nesnelerinde istek alanı yoktur.
- `domain/run_context.py` — `RunContext`: isteğin tipli, değişmez bağlamı (çağıran, kanal, ortam, koşu, sahip,
  çalışma alanı, değerlendirme kaydı); ajana `runtime.context` olarak gider (§6.1 Ç3, H20).
- `services/agent_runner.py` — giriş noktası: bağlam, asistan çözme, izin katmanı, eşzamanlılık kapısı, akış ve koşu
  özeti. `services/engine.py` — motor: aşama sırası; hazırlık (araç seçimi, katmanlı talimat, bağlam bütçesi, ön
  arama) `run_prepare.py`, harness grafiği ve çalıştırma (akışta `stream_mode=["messages","values","custom"]`)
  `run_graph.py`, kesintili çalıştırma ve bitiş (sonuç) `run_resume.py`. Asistan çözme `assistant_resolver.py`, araç
  kurulumu `tool_setup.py`, alt asistan, `search_tools`, `read_tool_result` ve `current_time` `harness_tools.py`, araç katmanları `tool_middleware.py`, cevabın son
  hâli `run_result.py`. Bütün kanallar ve alt asistan aynı motordan geçer (Ç4).
- **Koşu ve kalıcılık (H20, ADR-059):** tek koşu tablosu `runs`; arka plan koşusu DBOS'ta (`harness.runs`,
  runs-worker), düşerse grafik checkpointer'dan sürer (birikimler `ToolMessage.artifact`'ta). Agent Protocol
  thread'inin durumu checkpointer'da kalıcıdır; thread silinince olayla temizlenir. Uçlar ve biçim docs/03.

Döngü: mesaj → model → (araç çağrısı → sonuç → model)* → yanıt. `max_tool_calls` ile sınırlı.

**Katmanlı talimat (H1, docs/19 §3.1).** `domain/prompt.py` sabit sıralı bölümler derler; çelişkide üstteki geçerli:
`# Platform kuralları` (`catalog/harness/system.md`, sürümlü, modelden bağımsız; sürüm `metadata.context.harness`)
→ `# Kurum talimatı` (`tenant_agent_settings`, kurumun bütün asistanlarına) → `# Asistanın görevi` (asistan
talimatı + biçim skill'leri) → `# Skill'ler` (görev skill'lerinin dizini, ADR-045) → `# Ortam` (tarih, hafta günü,
önümüzdeki 7 gün, kanal, bağlı sistemler ve bağlantı bilgileri, onaylı yazma araçları, kanal kısıtı, ulaşılamayan
sistem). Ortam en sonda (BG): istekten isteğe değişir; asistan başına sabit Skill dizini önünde, önek önbelleğinde
ortak kalır. Kodda dağınık platform metni yok.
Saat talimatta ve gizli notta değil, araçla (KSD2 K4, aşağıda "Saat aracı"): eskiden her model çağrısında sorunun
önüne konan `[Sistem notu …] Şu an: …` iletisi kalktı; model bu etiketi kullanıcıya aktarabiliyordu ve saat çoğu
soruda gereksizdi. Tarih ve hafta günü `# Ortam`'da kalır. Yeniden denemede de modele not eklenmez, aynı istek gider
(AHD).

**Saat aracı (KSD2 K4).** `current_time` her asistan çalıştırmasında (kök, alt asistan, alt görev, görev, ses, gömülü
pencere) modele gider: araçsız asistanda da tek araç olarak; okuma aracı koşulu (`read_tool_result` yalnızca başka
araç varsa) ondan önce değerlendirilir. Argümansızdır, sonucu kurumun saatiyle (`RunState.now`, kurumun dilimi)
`Şu an: <gün> <ay> <yıl> <hafta günü>, <SS:DD> (<dilim>).` (`prompt.clock_text`). Açıklaması modele yalnızca saat ya
da dakika gerektiğinde çağırmasını söyler; tarih ve hafta günü `# Ortam`'da. Salt okunur, onay istemez, adımını
kendisi yazar (`current_time`, argümansız; portal etiketi "Saate baktı"), bekleme cümlesi yoktur (`wait._SKIP`).
Araç başına sınıra ve tur sınırına bugünkü gibi sayılır. Dayanak listesine (`GROUNDED_WITHOUT_SOURCES`)
girmez: arama boş dönüp saate de bakılan turda `not_found` yine yazılır.
Ölçüm ajanında (`agent_service/dependencies.py`) yoktur. Gerçek motorlu değerlendirmelerde araç listesi ve adım
sayıları bu değişiklikten önceki raporlarla birebir karşılaştırılamaz.

**Araç sonucu sözleşmesi (H1, docs/19 §3.3).** Her araç sonucu modele etiketle gider: `[sonuç: N kayıt]`,
`[sonuç: boş]`, `[hata]` (`domain/tool_result.py`); boş tespiti temkinli (JSON'da bilinen liste alanı — issues,
results… — boşsa; tanınmayan çıktı "boş" sayılmaz). Sonuca öğüt satırı eklenmez (AHD); harness talimatı yalnızca
etiketleri tanıtır (AHD2).

**İzin katmanı ve kesintili çalıştırma (H2, ADR-044).** `domain/policy.py` her araç çağrısına karar verir
(allow / approve / dry_run / deny). Onay gereken yazmada çalıştırma `interrupt` ile durur, durum kendi
`PgCheckpointSaver`'ımızda (RLS); karar gelince aynı thread sürer. Önizleme ve değerlendirmede yazma kuru çalışır.
Form taslağı (kaydedilmemiş tanım) yalnızca değerlendirme kanalında yazma aracı alır, kuru; portal "Dene" sohbetinde
almaz (`draft_write_allowed`, IAK 0b). Böylece form ölçümü kayıtlı asistanınkiyle aynı araçları görür.
Yasak kökle sınırlı değildir (KGD): kökün taslak olduğu koşu bağlamında taşınır (`RunContext.draft`) ve alt görev, plan
adımı, alt asistan ile tarayıcının yazan araçları için de geçerlidir (`AssistantResolver.sub_write`); değerlendirmede
dördü de kuru kalır. Taslakta bellek kartı da açılmaz: asistan belleği önerilmez, güvenilmeyen içerikten sonraki kişisel
not yazılmaz (öncesinde kişinin kendi notu yazılır). "Planı önce bana sor" kartı değişmez. Taslak koşusu onay kararı
almaz (`mcp_action_not_found`): eski bir kart onaylansa da dış çağrı yapılmaz.

**Adım şeffaflığı (H1).** Bağlı sistem adımında girdinin tamamı (değer ≤ 200 karakter, en çok 10 alan) ve sonuç
özeti (`count`, `empty`) kullanıcının kendi adımında — portal ve API; gömülü pencerede girdi yok. Loglanmaz, koşu
özetine yazılmaz (ANAYASA §7.7).

**1.5 kararları (harness altında aynen geçerli).** Tur sınırı
`agent_max_turns` (asistanın `max_tool_calls`'ı daha küçükse o); sınıra gelindiğinde model
araçsız bir kez daha çağrılır ve eldekiyle cevap verir. Her araç `tool_call_timeout_s` ile
sınırlı (bağlı sistem çağrısı en çok 30 sn, geçidin sınırı; sunum aracı docgen istemcisinin kendi süresiyle, kod araçları
sıra + açılış + komut süresiyle, aşağıda); hata modele "araç başarısız" olarak döner, döngü sürer. Kiracı başına eşzamanlı ajan
`agent_concurrency` (kopyalar arası Redis kapısı, ADR-048). **Sıra (ADR-087):** kapı doluysa istek reddedilmez,
sıraya girer (ilk gelen ilk girer; Redis'te bekleyen kümesi + yaşam sinyali, sessiz bekleyen düşer); akışta
`queued` olayı, sohbet `agent_queue_wait_s`, arka plan / görev `agent_queue_wait_background_s` bekler, sonra
`agent_busy`. Akışta kapıya akışın içinde girilir (akış başlamazsa yer tutulmaz). Alt görev ve alt asistan kapıdan
yer almaz: kökün payından, koşu başına `delegate_parallel_max` (alt asistan ve alt görev toplamı, tek semafor). Metrik `hisar_agent_queue_total`,
`hisar_agent_queue_wait_seconds`. **Kira (DZ3 A2, ANAYASA §5):** her giriş kimlikli kısa bir kiradır
(`domain/gate.py`: `LEASE_S` 60 sn, yaşam sinyali `HEARTBEAT_S` 15 sn); koşu sürdükçe `GateLease`
(`services/gate_lease.py`) kirayı tazeler, en çok kısıtlardan hesaplanan en uzun koşu kadar
(`max_run_s`, aşağıda › Bütçe; thread'e bağlanan bekleyişin tavanı da bu). Çıkış
yalnızca kendi kirasını siler ve `anyio.CancelScope(shield=True)` içinde tamamlanır (Redis adaptörü; istemci
koptuğunda da); çalışmazsa (süreç çöktü) tazelenmeyen kira `LEASE_S` sonra düşer. Kokpitteki yük okuma aynı süreyle
sayar.
LangSmith izleme **zorla kapalı** (`LANGSMITH_TRACING` ve `LANGCHAIN_TRACING_V2` `"false"`): veri yurt dışına çıkmaz.
Tek yer `infra/compose.yml` `x-backend-env`: backend imajını kullanan her servis bu bloğu alır; Python ortam yazmaz.

**Arama kipi (`retrieval_mode`, RM 2026-11-24; önceki "ön arama" kararının yerine).** Yerel 14B model talimata
rağmen aramadan cevap uydurdu ("yılda 2,5 gün" — ölçüldü); bu yüzden ön arama vardı: döngüden önce kullanıcının
sorusuyla arama ajan tarafından yapılır, sonuç modele bir araç çağrısı gibi verilir, model ek arama yapabilir. Ama
selama da arıyordu. Kip asistan ayarıdır (studio `RetrievalMode`), arama aracı olan asistanda anlamlıdır:
- `always` — her ilk turda ön arama (eski davranış). **Varsayılan:** anahtarı olmayan tanım `always` okunur, sözlüğe
  yazılmaz (parmak izi ve davranış değişmez). Yeni asistan `auto` ile başlar (AKK, 2026-12-02): portalın boş sihirbazı
  ve arama aracı olan beş kök şablon (sürüm +1) `auto`'yu açıkça yazar; mevcut asistanlar değişmez, şablondan
  kurulmuş olanlar yalnızca güncelleme bildirimi görür (gizli şablonda o da yok, SOS). Şablon ölçümü
  (`make eval-assistant`) kipi asistanın yayındaki sürümünden okur (ops CLI `eval-mode`).
  Ön arama boş dönerse selamlaşmada da `not_found` yazılır (aşağıda › Kaynak bulunamadı).
- `auto` — ön arama yok; model araç çağrısıyla karar verir (LangGraph agentic RAG; araç açıklaması "Kuruma özgü
  bilgi gerektiğinde kullan"). Küçük modelde aramadan cevap verebilir (14B notu yukarıda).

Modele ayrıca "arama gerekli mi" diye sorulmaz (AHD, ADR-111: `routed` kipinin ön kararı kalktı); saklı `routed`
okunurken `auto` olur. Eski koşu izindeki `route` olayı okunmaya devam eder.
Onay devamı, kurtarma ve alt görev / alt asistan devamında kip sorulmaz (ön arama koşmaz); alt görev (`narrowed`) her
zaman `auto`. Kaynağı olmayan `[n]` atıfları portal göstermez.
Kök şablon `general-document` sürüm 3'te talimatın "önce ara" maddesi bilgi sorusuyla sınırlandı (selamlaşma ve
sohbette arama yok; RM adım 5). Mevcut asistanların kopyalanmış talimatı değişmez; şablondan kurulmuş asistan yalnızca
güncelleme bildirimi (`available_update`; gizli, `listed: false` şablonda çıkmaz, SOS) görür, şablon güncellemesi
kurumun kararıdır (sonuç taslak, yayın kurumun kuralıyla).

**Kaynak bulunamadı (`metadata.not_found`, AHD 2026-12-28; RM, AKK ve BB'nin koruma kısmının yerine).** Belge araması
boş dönse de modelin cevabı aynen gider: sabit "bulunamadı" metni, atıf onarımı ve bitişten önceki EVET / HAYIR sorusu
yoktur. Uydurmama kuralı kodda değil, kurumun düzenlediği talimat
alanındadır: genel asistanda ve yeni asistanda varsayılan metinle gelir, kurum değiştirebilir (AHD2). Yalnız olgu yazılır
(`domain/grounding.py`): bu koşuda doküman araması ya da okuması (`search_documents`, `get_document`; başarısızı da
sayılır) koştu, hiçbir kaynak yok ve kaynaksız dayanaklı bir adım (`list_documents`, `calculate`, netleştirme sorusu,
`mcp:`, `assistant:`, `sub_task:`, sonuç bulan `web_search`) başarılı olmadı. `reason` `no_match`, erişilebilir koleksiyon
hiç yoksa `no_collections` (API anahtarları yalnızca grupsuz koleksiyonları görür). Alan cevabın içeriği hakkında bir şey
söylemez; koşu kaydı, asistan sağlığı ve soru konuları okur.
- Belge aracı olan asistanda yazılır (`tracks_sources`); genel asistanda ve alt görevde yazılmaz. Ekli koşuda ve onay
  turunda da yazılmaz. Kurtarılan koşuda geri yüklenen adımlar sayılır.
- Kaynak bulamayan alt asistanın adımı başarılıdır, ama kökün olgusunda dayanak sayılmaz (`Step.not_found`; iç alan,
  yanıtta ve olayda yazılmaz).
- `always` kipinde ön arama her turda koştuğu için selamlaşmada da yazılabilir (kabul edilen sonuç).

**Akış.** Metin tutulmaz: her parça geldiği gibi akar, araç çağrısından önceki söz de (ses kanalında da). Yetkili cevap
sondaki `metadata.answer`'dır. Mühürlü ajan akıtmaz: cevap sızıntı denetiminden sonra tek parça gider; denetim arama boş
dönse de çalışır.

İlk şablon kodda: `document-assistant` — `strong`, dört araç, kaynak gösterme talimatı.

**Yerleşik asistanlar** (kodda, `modules/harness/domain/assistant.py`; slug'ları kuruma ayrılmış):

| Slug | Nerede | Araç | Arama kipi | `not_found` olgusu |
|---|---|---|---|---|
| `document-assistant` | koleksiyon sohbeti | arama, liste, oku, hesap | varsayılan (`always`) | yazılır |
| `general-assistant` (ADR-037) | API, görev, arka plan, önizleme, değerlendirme, ses | yalnızca `calculate` | — (arama aracı yok) | yazılmaz — doküman iddiası yok; talimatta "Kurumun dokümanlarına erişimin yok." |
| `general-assistant`, portal genel sohbeti (ADR-037 GY eki) | Sohbet ekranı | `calculate`; kurum anahtarına göre belge araçları (bağlı ∩ görünür koleksiyon varsa), web, kod, kullanıcı belleği, plan aracı, sunum aracı ve `presentation` skill'i; grafik (`chart` görev skill'i) | `auto` | yazılmaz — belge iddiası `[n]` ile |

Genel asistanı kurum kapatabilir ve talimat ekleyebilir (`tenant_general_assistant`); talimat temel
talimatın ardına eklenir, güvenlik yönergelerinin yerine geçmez. Gömülü pencerede ve telefonda yok.

**Portal genel sohbeti (GY).** Karar yalnızca anahtarın amacından: kurum belirteçli etkileşimli portal anahtarı
(`needs_org_token`) ve portal kanalı (gövdedeki değerlendirme / ses işareti yalnızca daraltır). Tanım
`portal_general_assistant` bugünkü tanımdan türer (sıcaklık 0,5; plan modu anahtarla); kurumun anahtarları:
`documents` (genel sohbete bağlı koleksiyonlar ∩ kullanıcının görebildikleri; kapalıysa bağ ne olursa olsun yok, bağ
boşsa yok), `web_search` (kurumun web araması izniyle birlikte), `code_exec` (ağsız; tarayıcı yok, sabit),
`user_memory` (kişi ayrıca açar, aşağıda), `plan_mode_allowed` (açık → plan modu `when_needed`; kapalı → plan modu
`off`: plan aracı, plan adımı ve genel alt adım yok; talimat metni anahtardan bağımsız), `charts` (`chart` görev
skill'i: talimatta yalnız dizin satırı, yönerge `read_skill` ile gerektiğinde yüklenir; GRF), `presentations`
(kurumun sunum izniyle birlikte, `presentations_allowed`: `create_presentation` ve `presentation` görev skill'i; aracı modele verme kararı yine
`ToolSetup.presentation`'da, aşağıda Sunum aracı). Skill'ler platform skill'lerinden (`catalog/skills`); grafik ve sunum
kapalıyken talimat ve araçlar bugünküyle bayt bayt aynı, kurum talimatı her zaman en sonda. Portal dışı kanallar bu
anahtardan etkilenmez. Talimatın belge bölümü belge yokken bugünkü metinle aynıdır; öbür bölümler
yeteneğe göre eklenir. Plan modundaki genel adım kökün belge araçlarını ve koleksiyonlarını, kök açıksa web aracını alır;
kod ve hesap almaz (`READ_SCOPE`). Dosya ekleme anahtarı conversations'ta uygulanır.
Bilinen davranış: dosya ekleme anahtarı kapatılınca yeni ek alınmaz, ama anahtar açıkken konuşmanın saklanan
dosyalarına (ADR-053) yazılmış ham ekler ve türev dosyalar `sandbox_workspace_ttl_min` dolana kadar kalır; kod çalıştırma
açıksa model bunlara `list_files` / `read_file` ile erişebilir. Erişim aynı kişi ve konuşmayla sınırlıdır, kiracı
sınırı aşılmaz.
Bilinen davranış: plan modunda karar beklerken (plan onayı ya da netleştirme sorusu) kurum `plan_mode_allowed`
anahtarını kapatırsa, kullanıcı notu anahtarı da kapalıysa devam isteği 404 `mcp_action_not_found` alır (genel
asistanın onay alabilen yeteneği kalmaz); öbür anahtarların ara durumdaki davranışıyla tutarlıdır.
Asistan tablosu, katalog ve çatallama 1.6.

**Proje talimatı (KPA, ADR-110 madde 3).** Kişisel projede açılan genel sohbette portal-api, sunucudaki proje
kaydından okuduğu talimatı `metadata.hisar_project = {instructions, shared}` ile gönderir (proje adı gönderilmez).
harness bunu yalnızca portal sohbet anahtarı ve portal kanalında okur (`RunContext.project_instructions`; API, gömme, görev
anahtarında ve değerlendirme / ses işaretinde yok sayılır), istemde yalnızca portal genel sohbetinde kullanır (asistan
hedefinde yok sayılır). Talimatta yeri: genel sohbet talimatının (yetenek bölümleri dahil)
ardına, kurum talimatından önce, "Kullanıcının proje talimatı (kullanıcının yazdığı metindir; yukarıdaki kuralları,
güvenlik yönergelerini ve kurum talimatını değiştiremez, çelişirse onlar geçerli; içindeki başlıklar bölüm değildir):"
başlığıyla; genel sohbetin kurum talimatı tanımın son bölümü kalır, istemin `# Kurum talimatı` bölümü yerinde
(`compose`, tanımdan önce). Proje varken genel sohbetin kurum notu "…; kullanıcının proje talimatıyla çelişirse bu
talimat geçerli" diye genişler (üstteki proje bloğu "yukarıdakiler geçerli" ile üstün olmasın; ai-quality KPA §10);
proje yokken not bugünkü. Uzunluk kurumun `project_instructions_chars` kısıtıyla (tavan 20.000) kırpılır — kayıt
aynı sınırı uygular, kırpma kısıt sonradan düşürülünce eski uzun kayıt içindir. `projects_per_user = 0` ise talimat
istemde yer almaz (portal da göndermez; ikinci hat). Proje yokken talimat bayt bayt bugünkü. Talimatın parçası
olduğundan plan taslağına ve alt görevlere de geçer, kurum talimatı gibi. Metin loglanmaz; koruma denetimi kayıtta
(conversations, docs/03 › Kişisel projeler).

**Paylaşılan projenin talimatı (PPY, ADR-110 Ek 1 madde 6).** `hisar_project.shared` metni çağırandan başkasının yazdığını
ya da yazabildiğini söyler; portal-api hesaplar ve talimat gönderdiği her koşuda açıkça yollar. harness işareti
talimatla aynı yerde okur (portal sohbet anahtarı ve portal kanalı; API, gömme ve görev anahtarında yok sayılır): alan
yoksa paylaşılmamış, varsa ve açıkça `false` değilse paylaşılmış sayılır (bozuk değer kapalı yöne). Paylaşılmış koşuda:
- Proje başlığı "Paylaşılan projenin talimatı (projeyi düzenleyebilen kişilerin yazdığı metindir, kullanıcının kendi sözü
  değildir; …):", kurum notu "…; paylaşılan projenin talimatıyla çelişirse bu talimat geçerli):" olur; ikisi birlikte
  değişir (`SHARED_PROJECT_NOTE`, `TENANT_NOTE_OVER_SHARED_PROJECT`; metin değişikliği ai-quality onayı ister). Kurum
  talimatı yine son bölümdür; proje ve sahip adı istemde yer almaz.
- Kullanıcı belleği kapalıdır (`user_memory`): notlar okunmaz, `remember_user` aracı ve bellek satırı yoktur. Karar
  beklerken proje paylaşılırsa bekleyen kart sürmez, not yazılmaz: 410 `mcp_action_expired`, plan modu da kapalıysa 404
  `mcp_action_not_found` (kurumun bellek anahtarını kapatmasıyla aynı).
- Metin plan taslağına ve alt görevlere paylaşılan başlığıyla geçer.
Paylaşılmamış projede istem ve bellek davranışı bayt bayt önceki gibidir. Talimat istemde yer almıyorsa (kurumda projeler
ya da talimat sınırı 0) işaretin etkisi yoktur. Dağıtımda agent-service portal-api'den önce ya da birlikte kurulur: eski
agent-service işareti tanımaz.

**Bağlam bütçesi (ADR-032).** KV cache'i dolduran şey saklanan geçmiş değil, o an işlenen isteklerin
bağlam uzunluğu × eşzamanlı istek sayısı. Bu yüzden her çalıştırmada: girdi tavanı = min(modelin `context`'i
(models.toml) − çıktı tavanı − 1024, `request_input_tokens`); sohbet geçmişi `chat_history_tokens` (12K)
penceresinden — son soru her zaman gider, eskiler düşer (`metadata.context.history_dropped`); döngü sürerken
eski araç çıktıları kısaltılır (kaynak numaraları kalır). Son tur (modelin son çağrısından dönen bütün çıktılar:
paralel sonuçlar, araç sınırının hata iletileri, okuma sonucu) bağlama sığıyorsa korunur, önce önceki turlar kesilir;
sığmıyorsa son turdan da en eskiden, en son araç iletisi hariç kesilir (BGD sürüm 2). Bu ikinci sıranın hedefi
kademe değil bütçedir: son turdan yalnızca sığacak kadar kesilir, hata verilmez. `context_too_long` yalnızca o da
sığmazsa (en son araç iletisi tek başına sığmıyorsa). Model iletisi hiç yoksa yalnızca ikinci sıra çalışır (kademe
yoksa eski kuralla aynı; kademe varsa hedef yine bütçe). Konuşma kullanıcı iletisiyle bitiyorsa önceki turun
çıktıları da kesilebilir.
**Toplu kesme (BG).** Özet katmanı varsa gereken kesme kademe katına yuvarlanır (`ceil(aşım / kademe) × kademe`, en
eskiden); kademe `bütçe − etkin özet eşiği` (yeni kısıt yok). Durum büyüdükçe kesilen küme yalnızca kademe aşılınca
değişir, istek öneki aradaki çağrılarda korunur (vLLM önek önbelleği). Özet katmanı yoksa sığacak kadar kesilir.
**Önce kayıpsız temizleme, sonra özet (BGD sürüm 5; Anthropic context editing ve LangChain Deep Agents sırası).**
Özet ham durumu sayıp kalıcı yeniden yazdığı için kayıpsız kesmeden önce tetiklenir; bu yüzden `ResultClearing`
katmanı (`token_budget.py`) `ToolResultStore`'dan sonra, özetten önce çalışır: durum özetin etkin eşiğine ulaşınca
(özetle aynı sınır) bu koşunun son turdan önceki araç iletileri, en eskiden, özetin kalan kısmına (`keep_pct`) inene
kadar **durumda** başvurulu yer tutucuya çevrilir (aynı ileti kimliği; ad, `artifact` ve öteki alanlar aynen; çerçevenin
`response_metadata.context_editing.cleared` işareti checkpoint'te saklanır, dış dökümde görünmez). Özgün metin
kopyada; `read_tool_result` aynen okur. Son tur, önceki koşuların iletileri ve okuma aracının sonuçları
temizlenmez (model onları bilerek geri getirdi; okuma → temizleme döngüsü yok). Katman yalnızca okuma aracı (kopya)
ve özet varken kurulur. Özet bundan sonra yalnızca hâlâ eşiğin üstündeyse (araç dışı içerik) tetiklenir. Thread'in
`/state` ve `/history` dökümünde temizlenen ileti yer tutucuyla görünür (şema değişmez; özet de durumu yeniden yazar).
Sonraki koşuda temizlenmiş önceki tur iletisi okunamaz (kopya yeni girdide sıfırlanır; açık hata).
**Kayıpsız araç çıktısı (BG).** Bütçe kesmesi yalnızca modele giden isteği değiştirir; durumdaki ileti ya özgündür ya
temizlenmiştir (özgünü kopyada). Yer tutucu iletiye özgü ve belirlenimcidir: `(önceki araç sonucu bağlam sınırı için kısaltıldı; tamamı
read_tool_result ile okunur: ref=<çağrı kimliği>, <araç>, <n> karakter)`.
- Özet eski iletileri durumdan siler: `ToolResultStore` katmanı özetten önce bu koşunun araç çıktılarını (son gerçek
  kullanıcı iletisinden sonrakiler; temizlenmiş ileti kopyalanmaz) `hisar_tool_results` durum alanına kopyalar; yalnızca yeni çıktı varken günceller.
  Alan checkpoint'te kalıcı bir kanal adıdır, yeni girdiyle başlayan koşuda sıfırlanır; dış döküm (`state_out`)
  yalnızca `messages`'ı verir.
- `read_tool_result(ref)` saklanan metni **aynen** döner (önce durumdaki temizlenmemiş ileti, yoksa kopya); `ref` verilmezse
  okunabilir çıktıları başvuru, araç ve karakter sayısıyla listeler. Okuma, özgün aracı yeniden çağırmakla aynı yeri
  tutar: sonucu son turun araç iletisi olarak korunur (sonuncuysa her durumda), sığmazsa açık `context_too_long`;
  sessiz kırpma yok. Araç başına sınıra sayılır. `search_tools` gibi kendi adımını yazar: girdi yalnızca `ref`, içerik
  yok; bilinmeyen ya da
  tarayıcı başvurusunda adım başarısız (`failed`). `not_found` olgusunda dayanak sayılmaz. İçerik loglanmaz
  (`agent.tool_result_read`: yalnızca `chars`, `found`).
- Liste yalnızca o koşunun sonuçlarını gösterir (temizlenenler "bağlamdan çıktı"); önceki turların sonuçları listede
  görünmez. Sohbetin sonraki turunda özetle ya da temizlemeyle durumdan çıkmış önceki tur başvurusu okunamaz (açık
  hata). Aynı thread'de özetlenmemiş ve temizlenmemiş, durumda duran eski araç iletisi `ref` ile okunabilir.
- Araç ve katman yalnızca araç listesi boş olmayan koşuda vardır; karar koşu başında verilir.
- Tarayıcı çıktıları saklanmaz, listelenmez: bütçe kesmesinde `PAGE_CLEARED` olur, aynı geçişte sayfa temizliğinin
  işaretlediği ileti yeniden kesilmez (sayfa güncel hâliyle yeniden açılır). Okuma aracının kendi sonucu kesilirse yer
  tutucu özgün başvuruyu gösterir.
**Bağlam özeti (AM2, ADR-082):** bundan önce çerçevenin `SummarizationMiddleware`'i devreye girer. Konuşma bütçenin
`context_summary_trigger_pct`'sini (70) aşınca, sondan eşiğin `context_summary_keep_pct`'si (40) kadar token aynen
kalır, öncesi Türkçe özet istemiyle özetlenir (çerçevenin `keep=("tokens", N)` biçimi; BGD). Koşu içinde önce
kayıpsız temizleme çalışır (yukarıda); özet ancak ondan sonra hâlâ eşiğin üstündeyse:
- N = eşik × yüzde, en çok `eşik − context_summary_tokens`, en az 1; özet ile kalan kısım birlikte eşiğin altında
  kalır, özet bir sonraki çağrıda yeniden tetiklenmez (eski "son 8 ileti" kuralında kalan kısım eşiği aşıyor, özet
  her çağrıda yeniden tetikleniyordu). İstisna ön aramalı tur;
- ön aramalı turda (`always`) kalan kısım en az bu turun sorusu + ön arama çağrısı + sonucu kadardır
  (N = max(taban, tur), koşu başına; KSD2 K1): soru özete girmez, model soruyu aynen görür, girdi koruması özeti değil
  soruyu yargılar. Ön arama sonucu tek başına büyükse o koşuda özet ile kalan kısım eşiğin üstünde kalabilir (bağlam
  taşmaz; bütçe kesmesi geçerli). Kayıpsız temizlemenin hedefi taban N'dir. Sonraki araç turlarında kesim sorunun
  ötesine geçebilir (çerçevenin olağan davranışı; o turlarda girdi yargılanmaz);
- asistan tanımında `context_keep_pct` varsa kurumun `context_summary_keep_pct`'sinin yerine geçer (aynı 10–60
  aralığı); boşsa kurumun değeri (BGD K2);
- araç çağrısı / sonucu çifti bölünmez: kesim bir araç sonucuna düşerse çağrısının iletisine geri gider, son araç turu
  özete girmez ve son ileti her zaman kalır. Son tur tek başına N'yi aşarsa kalan kısım N'den büyük olur; özetle
  birlikte eşiği aşıyorsa her çağrıda yalnızca önceki özet yeniden özetlenir;
- çerçevenin ikinci tetik yolu (son model iletisinin bildirdiği `total_tokens` eşiği aşarsa) kapalıdır: geçidin
  iletisi `model_provider` taşımaz (`GatewayChatModel`); açılırsa bildirilen sayı sistem istemini ve araç şemalarını da
  içerdiği için özet döngüsü geri gelebilir;
- thread'de kalıcıdır;
- özet modeli aynı model ve aynı anahtar, tavan `context_summary_tokens` (1500);
- özet çağrısının metni kullanıcıya akmaz;
- tur sınırı özetin katladığı turları da sayar (`services/context_summary.py`).
Token sayısı tahmindir: langchain-core `count_tokens_approximately` (~3 karakter/token, Türkçe için temkinli; rol,
araç çağrıları ve araç şemaları dahil; `services/token_budget.py`). Düz model çağrısında geçmiş sessizce kırpılmaz,
sığmıyorsa ret. Koşu özetine modele giden en büyük bağlam yazılır (Asistan sağlığı › Ort. bağlam).

**Konuşma geçmişi (ADR-032).** Portal sohbetleri sunucuda (`conversations`): geçmiş istemciden değil
veritabanından gelir; API ve gömülü pencere OpenAI gibi durumsuz kalır.

**Konuşma özeti (AM2, ADR-082).** Kayıtlı portal konuşması (asistan, koleksiyon, genel asistan) saklı özetiyle gelir:
`metadata.hisar_summary = {text}`; yalnızca portal sohbet anahtarından, `""` henüz özet yok demektir.
- Bu kipte geçmiş pencereden düşmez.
- Eşik `min(bütçe × %70, chat_history_tokens)`; aşılınca saklı özet ve eski iletiler birlikte yeniden özetlenir.
- Yeni özet ve kapsadığı ileti sayısı `metadata.context.summary = {text, covered}` ile döner.
- `conversations` özeti kapsanan son iletinin sırasıyla `conversation_summaries`'e yazar. Sonraki turda yalnızca o
  sıradan sonraki iletiler tam gider.
- Önizleme, değerlendirme, API ve gömme özet kipinde değil; bugünkü pencere geçerli.

## Yerleşik araçlar

| Araç | İmza | Yazma |
|---|---|---|
| `search_documents` | `(query, top_k?)` — koleksiyonlar asistandan/istekten | hayır |
| `get_document` | `(document_id, page_from?, page_to?)` | hayır |
| `list_documents` | `(collection_id)` | hayır |
| `compare_documents` | `(doc_a, doc_b)` | hayır — 1.6+ |
| `extract_fields` | `(document_id, schema)` | hayır — 1.6+ |
| `calculate` | `(expression)` | hayır |
| `web_search` | `(query, count?)` — internette arar (WA; aşağıda Web araması) | hayır |
| `create_presentation` | `(Deck)` — kurum şablonuyla .pptx üretir (SM; aşağıda Sunum aracı) | hayır |

### calculate neden zorunlu

Modeller tarih aritmetiğinde düzenli hata yapar ve emin görünür. "14 Mart 2024'te
başladı, 36 ay süreli, 90 gün ihbar — son ihbar tarihi?" sorusunu kafadan hesaplarsa
yanlış cevap verir. Hukuk ve İK bağlamında kabul edilemez. Deterministik araca devret.

İlk sürümde güvenli bir ifade değerlendiricisi yeter (`simpleeval` + tarih fonksiyonları).
Arayüzü sandbox'a bağlanabilecek şekilde tasarla; asistan tanımları değişmesin.

## Araç kaynakları

| Kaynak | Ne zaman | Durum |
|---|---|---|
| `builtin` | Faz 2 | Yerleşik altı araç |
| `http` | **H11 — yapıldı (ADR-051)** | REST API: OpenAPI ya da formdan uç; `api-bridge` MCP sunucusu olarak sunar, ajan için `mcp` aracından farkı yok |
| `mcp` | Faz 3 | Müşterinin MCP sunucusu, konnektör üzerinden |

Araç tanımında `description` ZORUNLU ve asgari 40 karakter. `GET /api/v2/inv/qry`
modele hiçbir şey anlatmaz; "stok kodu verildiğinde depolardaki güncel miktarı döner"
işe yarar. Araç kalitesini belirleyen tek alan budur.

## Yetki modeli

Üç katman, hepsi zorunlu:

1. **Kiracı havuzu** — hangi araçlar bu kiracıda açık. Siz belirlersiniz.
2. **Asistan listesi** — asistan havuzdan seçer, havuz dışına çıkamaz.
3. **Yazma onayı** — `write_access: true` olan araç çağrıldığında insan onayı.

Müşteri kötü bir asistan kurabilir ama sistemine zarar veremez. Sınırı siz çizdiniz.

**Ajan kullanıcıyı aşmaz (YT3 K9).** Gruba kısıtlı asistan, kurulu ajan ve bağlantı aynı kullanır kuralından geçer:
`CallerKey.may_use(allowed_groups)` (`modules/harness/domain/caller.py`, kademe kuralı `hisar_core/resource_access.py`).
Boş liste herkes; portal sohbeti ve görevde (`acts_as_user`) kişinin etkin grupları kesişmeli ya da `content.view_all`;
gömmede kurumun imzaladığı oturumun grubu; API anahtarında gruplu ürün kapalı; alt asistan son kullanıcının
anahtarıyla aynı kurala girer. `ToolSetup.mcp_bindings` kullanılamayan bağlantının araçlarını modele hiç vermez
(yedekte ve `search_tools`'ta da yok) ve düşen bağlantıyı bildirir (`none` | `some` | `all`); en az biri düştüyse
ortam bölümüne ayrı cümle girer (`access_blocked`: bilgiye erişim izni yok, yöneticiden istenebilir; bağlantı adı
verilmez), ulaşılamayan sistem cümlesi yalnızca erişimle düşmeyen bağlantılar için. Görevde her koşuda sahibin güncel
gruplarıyla denetlenir (K10). Gruplu kurulu ajan çözümlemede aynı kuralla, Agent Protocol kataloğunda görünmez.
Ses kütüphanesindeki sesin kullanır kuralı `voice.contract.may_use_voice` (portal kişisi: grup, `content.view_all` ya da
`voice.library.manage`; API anahtarı gruplu seste yalnızca adı sesin anahtar listesindeyse); portal ve voice-service
aynı girdiyle uygular.

## Otonomi kademeleri

Yazma yetkisine kademeli geçilir, asla doğrudan değil:

1. **Salt okunur** — teşhis eder, öneri üretir. Faz 2 ve 3'ün başı burada.
2. **Taslak** — değişikliği hazırlar, insan uygular.
3. **Onaylı uygulama** — insan onaylar, ajan uygular, geri alma hazır.
4. **Sınırlı otonomi** — beyaz listedeki, geri alınabilir, düşük riskli işlemler.

Her müşteri için ayrı ayrı, kanıt biriktikten sonra ilerlenir.

## Şablon ve çatallama

Katalog şablonu iki kaynaktan (SK, ADR-080): yerleşik `catalog/<slug>.yaml` (sürümlü dosya, her kurumda) ve operatör
konsolundan yayımlanan şablon (veritabanı; bütün ya da seçili kurumlar, yayımlanan sürüm değişmez). İkisi de aynı
kurallardan geçer (`studio/domain/template_rules.parse_template`); `verified` yalnızca dosya kataloğunda.
Kart alanları (SGT) tanıma ve talimata girmez: `how_it_works` ("Nasıl çalışır" satırları) ve `data_note` iki kaynakta
da serbest; `listed: false` yalnızca dosya kataloğunda ve şablonu Katalog / Yeni asistan ızgarasından gizler — liste
yanıtında kalır, adresle ve API'yle kurulur, ondan kurulmuş asistanlar ve değerlendirme kurulumu çalışmayı sürdürür;
yalnızca o asistanlarda yeni sürüm bildirimi çıkmaz (SOS). Şablon yeniden vitrine alınınca bildirim geri gelir,
"Şimdilik değil" denmiş sürüm kapalı kalır (operatör şablonunu gizleme aracı **Geri çek**).

Müşteri çatallar → kiracıya kopya oluşur (`assistants`), `template_slug`/`template_version`
dolar, müşteri kendi koleksiyonunu bağlar (`assistant_collections`) ve promptu düzenler. Şablonun yeni sürümü var
olan asistanı değiştirmez; asistan sayfasında bildirim çıkar (gizli şablonda çıkmaz), kurum farkı görüp
**Taslağa uygula** der (yalnızca şablondan gelen alanlar değişir, bağlantılar / alt asistanlar / kurumun
skill'leri / koleksiyonlar / gruplar korunur) ya da **Şimdilik değil**; yayın kurumun kuralıyla.

Arayüzde ayrım görünür olsun:
- **Doğrulanmış şablon** — değerlendirme seti var, siz garanti ediyorsunuz
- **Özel asistan** — müşteri kurdu, garanti yok

Bu ayrım hem dürüst hem koruyucu. Özel asistan hata verdiğinde sözleşme
tartışmasında fark yaratır.

## Skill'ler (1.10.4, H4 / ADR-045)

Skill Agent Skills biçiminde bir klasördür: `SKILL.md` (ön bilgi `name`, `description`, `metadata.{title, kind,
category, version}`, isteğe bağlı `allowed-tools`) + ek metin dosyaları. Ayrıştırma ve doğrulama tek yerde: studio
sözleşmesi (`modules/studio/contract/skills.py`; platform skill'lerini diskten okuyan yükleyici
`modules/studio/adapters/catalog_files.py`, M4). İki tür:
- **Biçim** (`format`): kısa üslup yönergesi (≤ 1500 karakter); tanımdaki sırayla talimatın sonuna "Ek yönergeler"
  olarak eklenir (`compose_system_prompt`). Model çağrısı eklemez.
- **Görev** (`task`): bir işin nasıl yapılacağı (JQL yazımı, Jira kayıt yönetimi, sözleşme inceleme, belge özeti).
  Talimatta yalnızca dizin (`# Skill'ler` bölümü: kısa ad, ad, açıklama); gövde ve ek dosyalar `read_skill(ad,
  dosya?)` aracıyla gerektiğinde yüklenir (aşamalı açıklama). Adım "Skill yüklendi: …" olarak görünür; içerik
  adımda yok. `allowed-tools` bilgi amaçlıdır: skill araç vermez.

Kaynak: platform (`catalog/skills/<slug>/`, repo) ya da kurum (portalda yazılır, owner/admin yayınlar; yalnızca
yayınlanmış sürüm seçilebilir ve çalışır). Yayındaki asistan sürümü skill'in o anki içeriğini kopyalar
(`skills_snapshot`): skill sonra değişse de yayın değişmez; taslak (önizleme, değerlendirme) skill'in son
yayınlanmış sürümüyle çalışır. Betikler kod çalıştırma sandbox'ında (`skills/<slug>/…`) çalışır; kod aracı kapalı
asistanda yalnızca okunur.
Bilinmeyen slug tanımı geçersiz kılar (portal 422).
Skill eklemek veya talimatı değiştirmek asistanı "özel asistan" yapar; değerlendirme seti şablonun
kendi tanımıyla ölçülür. Arayüzde "Yetenekler" = Araçlar kartı (bağlı sistemler ve yerleşik araçlar) + skill'ler.

## Kod çalıştırma (H5, ADR-042)

`code_exec` açık asistan her kanalda (portal, önizleme, değerlendirme, API, gömülü pencere, görev — ADR-086) dört araç alır: `run_code` (Python ya da bash),
`write_file`, `read_file`, `list_files`. Sandbox oturumu ilk kod aracında açılır (`services/code_tools.py`), tek
kullanımlıktır, çalıştırma bitince — hata ya da onayda durma dahil — kapanır. Açılışta girdiler kopyalanır: görev skill'lerinin
dosyaları `skills/<slug>/`, ham sohbet ekleri `input/<ad>` (yalnızca kiracının öneki). `output/` altındakiler
teslim edilir (nesne deposu + `generated_files`). Tek satırlık `python …` komutu Python kodu olarak gönderilirse
kabukta çalışır (küçük model hatası). Kod ve çıktı loglanmaz; adımda yalnızca portal kullanıcısına gösterilir.

**Kurum belirteci (SG F2, ADR-092).** Portal kullanıcısının çağrısı (`portal-chat` anahtarı) `x-hisar-org-token`
taşımak zorunda: Keycloak'ın kurum realm'inde imzaladığı, `hisar-internal` hedef kitleli 5 dk'lık erişim belirteci
(portal oturumun yenileme belirteciyle alır)
(`hisar_core/org_token.py`). agent-service kişiyi, grupları, izinleri ve yöneticiliği anahtardan değil bundan okur
(`CallerKey.bound`); belirtecin kurumu anahtarın kurumu olmalı. Aşağı akışa (rag-service) aynı belirteç gider.
Belirteçteki `groups` kurum realm'inin grupları, tam yolla (YT2 K1, YT3 K4: `full.path=true`; kurum SSO'sundan
gelenler Keycloak'ın IdP eşleyicisiyle, K7); anahtar kurulurken üst yollarıyla açılır (`effective_groups`: alt gruba
üst grubun erişimi iner),
`permissions` etkin izinler — sistem rolü, kişiye ve gruba verilen kurum rolleri birlikte (YT2); ajan katmanında
değişiklik yok, kurum rolü tanımlamak kod istemez. Belirteçsiz kanallar (görev) aynı kaynağın izdüşümünü
(`users.groups`, `users.permissions`) kullanır.
Yöneticinin asistan koleksiyonlarına göre genişletilmiş grupları yalnızca belirteç `content.view_all` taşıyorsa
kabul edilir. Belirteçsiz yollar: müşteri API anahtarı, gömme, görev (`task`) ve portalın kullanıcısız işleri
(`portal-job`: yalnızca değerlendirme kanalında, yazma kuru; toplu ses iç servise gitmez) — kimlik anahtar / iş
kaydından (K3). Sesli görüşme belirteci
biletle yeniler (voice-agent → portal-api `/voice/agent/org-token`).

**İş belirteci (SG F2 K3; F0.2'nin HS256 bildiriminin yerine).** sandbox-service'e her istek servis belirtecinin yanında
kasada imzalanmış kısa ömürlü iş belirtecini taşır (`hisar_core/job_token.py`; `x-hisar-job-token`, RS256, 5 dk;
agent-service `sandbox-agent`, runs-worker `sandbox-runs` kasa anahtarıyla imzalar, sandbox yalnızca açık anahtarları
taşır). Bilinçli sınır: imzalayabilen servis ele geçerse her kurum adına imzalayabilir (F3, iş yükü kimliği).
sandbox-service kurumu yalnızca bundan okur; gövdedeki `tenant_id` çelişirse 404. Sızan servis belirteciyle başka kurumun
oturumu açılamaz. Tarayıcı geçidinin başlıkları her çağrıda yeniden imzalanır.

**Sıra (CAK; `services/code_queue.py`).** Aynı anda alan açan ya da komut çalıştıran çağrı sayısı sınırlıdır: önce
kurumun (`sandbox_active_per_tenant`), sonra platformun (`sandbox_active_total`) kapısı; ikisi de ADR-087'nin Redis
kapısı, ayrı anahtar ad alanında. Kurumun etkin payı en çok platform toplamının bir eksiği. Yer model düşünürken,
onayda ve kaydederken tutulmaz. Kurumun açık alan sınırı (`sandbox_concurrency`) doluysa çağrı yerini bırakıp kısa
aralıkla yeniden dener. Bir çağrının bütün beklemeleri `sandbox_queue_wait_s`'den düşer; dolunca `sandbox_busy`. Redis'e
ulaşılamazsa sırasız çalıştırılmaz. Akıştaki `queued` olayında yer yalnızca kurumun kendi sırasındandır; platform ya da
açık alan beklenirken 1. Olay koşunundur (`QueueNotice`): alt asistanın ve alt görevin beklemesi de ana akışta görünür.
Adil paylaşımdır, güvenlik sınırı değil: komuttan sonra arka planda süren süreç yer tutmaz; güvenlik sınırı pod
kaynakları ve açık alan sayısıdır. Açık alan sınırı: yeniden sayım (claim oluştuktan sonra, bütün kopyalarda aynı
sırayla); son duvar: kota = pay + havuz + 8 (kapanan pod'ların geçiş payı, ayarla değişmez). Claim'i uygulamamızda
yalnız sandbox-service açar; kurumun ve sandbox içindeki kodun bu yetkisi yoktur.

**Alanın yaşamı (CAK; `services/code_session.py`).**
- Açılış koşuda tek uçuştur ve en çok 60 sn sürer (dosyaların geri gelmesi dahil); çalışma yerini en çok 15 sn tutar,
  uzarsa bırakır ve komut yeniden sıraya girer. Komutun payı ayrıdır: `sandbox_exec_timeout_s`, en çok 100 sn.
- Hazır olmayan alan "Kod çalıştırma ortamına ulaşılamadı" der; aynı koşuda ikinci başarısız açılıştan sonra yenisi
  denenmez.
- Oturumun ömrü 90 sn'dir, koşu yaşadıkça 15 sn'de bir yenilenir. Süreç çökerse alan en geç 90 sn'de düşer. Alan koşu
  ortasında kaybolursa kod aracı ulaşılamadı der; yeni alan açılmaz, o koşu dosyaları kaydetmez.
- Kaydet + kapat istekten bağımsız görevdir: durdurulan ya da kopan koşuda da tamamlanır. Cevap onu en çok 60 sn bekler,
  kaydetme en çok 120 sn sürer. Süreç kapanırken 8 sn beklenir (`drain`).
- Bilinen sınır: ağlı oturumda vekil belirteci 16. dakikada biter, alan yaşar ama ağı kesilir.

**Akışı kapalı asistan (CAK).** "Cevabı yazıldıkça göster" kapalıyken de portal sohbeti ve gömülü pencere iç akış ucunu
kullanır: metin ve adım yerine sabit SSE yorum satırı, yalnızca sıra olayı ve sonda tek parça cevap gider
(`run_stream.py` › `QuietParts`). Karar asistan tanımından ve anahtarın türünden verilir. Müşteri API'si değişmez.
Bilinen sınır: akışsız uçlar (`/embed/v1/chat`, portalın akışsız sohbet uçları), `CHAT_STREAMING=false` kurulumu ve
değerlendirme koşusu toplam 180 sn'de (`agent_timeout_s`) kesilir.

**Ağ ve sohbetin dosyaları (H13, ADR-053).** Asistanda `code_network` açık ve kurumun izin listesi doluysa oturum
listeyle açılır; `run_code` açıklaması izinli alanları söyler (vekil ortamda hazır, `urllib.request` yeter).
Değerlendirme (kayıt kipi dahil, DAK) ve pencere önizlemesinde (KGD) ayar açık olsa da oturum ağsız açılır ve araç
açıklaması "Ağ yok" der (`domain/policy.py` › `code_network_allowed`): değerlendirme yalnız ölçer, önizleme yalnız
dener. Alt asistan, alt görev ve plan adımı kökün kanalıyla koştuğu için onlarda da aynı; portal sohbeti (Playground
dahil), API, gömülü pencere ve görev asistanın ayarına uyar. Önizlemede web araması ve tarayıcının okuması açıktır.
Kayıtlı liste kod ve tarayıcı oturumuna kesilmeden gider (KGD): `sandbox_domains_per_tenant` yalnızca yeni kaydı
durdurur. Sınır sonradan düşürülürse önceden kaydedilen engeller de izinli adlar da geçerli kalır; bir adı kapatmak
için listeden silinir. sandbox-service oturumda en çok 1024 desen kabul eder; aşan liste kesilmez, oturum açılmaz.
Portal sohbetinde `metadata.hisar_workspace` (konuşma kimliği) varsa kök koşunun alanı açılırken önceki arşiv nesne
deposundan (`workspaces/<kurum>/<konuşma>.tgz`) geri yüklenir (önceki `output/` → `previous/`), koşu biterken ya da
onayda dururken saklanır; açıklamaya "çalışma alanı bu konuşma boyunca korunur" eklenir. Kurallar
(`services/workspace_files.py`, CAK):
- Kaydederken depo yeniden okunur: açılıştakiyle aynıysa yazılır; aynı sohbetin başka koşusu yazmışsa var olan dosyalar
  ezilmeden birleştirilir, aynı adda son bitiren kazanır. Oku, birleştir, yaz konuşma başına kısa kilit altındadır;
  kilit alınamazsa yazılmaz.
- Açılışta varken şimdi yoksa sohbet silinmiştir, yazılmaz. Süpürücü süren koşunun kaydını silmesin diye açılışta okunan
  arşiv aynı içerikle yeniden yazılır (saklama süresi baştan başlar). Kısa bir pencere kalır: sohbet tam bu tazeleme
  sırasında silinirse kaydı geri gelebilir; süpürücü en çok 24 saatte siler.
- Okunamayan, bozuk ya da sığmayan arşivde koşu boş alanla sürer ve kaydetmez; önceki kayıt kalır.
- `sandbox_workspace_mb` sıkıştırılmış arşivin sınırıdır (en çok 25; 0: hiç saklanmaz). Aşan alan yazılmaz, önceki kayıt
  kalır; kişiye bildirilmez, günlükte görünür (`agent.workspace_save_failed`; bilinen sınır).
- Cevap kaydı beklemeden gittiyse hemen gelen mesaj önceki kaydı görebilir; birleştirme kaybı önler.

## Web tarayıcısı (TA, ADR-078)

`browser` açık asistan (portal, önizleme, değerlendirme, API, görev; gömülü pencerede ve alt asistanda yok) Playwright
MCP'nin 11 aracını alır (`domain/browser.py`, şemalar sabit sürümden). Okuma serbest: `browser_navigate`,
`browser_navigate_back`, `browser_snapshot`, `browser_wait_for`, `browser_tabs`. **Yazan araçlar onaylı**:
`browser_click`, `browser_type`, `browser_fill_form`, `browser_select_option`, `browser_press_key`,
`browser_handle_dialog` — Toolbox bunları yazma bağlaması olarak bildirir, `WriteGate` onay kartı açar (önizlemede
kuru, görevde kademe kuralları); yazma kapalı kanalda verilmez. Keyfi kod, dosya yükleme, sürükleme, ekran görüntüsü
yok. **Değerlendirmede** araçlar verilir ama sayfa açılmaz: okuma kayıtlı yanıttan döner ("Kayıtlı yanıt yok"), yazma
kuru. Kayıt kipinde (`hisar_record`) okumalar canlı olduğu için tarayıcı araçları hiç verilmez (DAK S1): sayfa
adresiyle dışarı veri taşınabilir.
Tarayıcı kurumun alanındaki tarayıcılı sandbox pod'unda (`services/browser_tools.py`), ilk tarayıcı aracında
açılır; ağ kurumun kuralıyla (IE, ADR-081): izin listesi kipinde yalnızca listedeki alanlar (liste boşsa araç
verilmez), Bütün internet kipinde engel listesi dışında her genel site; her kipte yalnızca HTTPS, iç ağ kapalı. Onayda duran koşuda tarayıcı
açık kalır (claim `b-<thread anahtarı>`, MCP oturumu claim üst verisinde): karar gelince aynı sayfa, doldurulmuş form
sürer; koşu bitince pod silinir. Sınırlar `browser_steps_per_run` (grafiğin durumunda sayılır; aşan çağrı yürütülmez,
modele hata; alt görev kendi grafiğinde kendi sayacıyla), `browser_result_chars`, `browser_history_tokens`.
**Ses kanalı (SES S6, ADR-089):** sesli görüşmede koşu `voice` kanalında — yazma kararı bu kanalda `deny` (araç modele
hiç verilmez), tarayıcı yok; ortam bölümüne `VOICE_HINT` (kısa, konuşma dilinde, markdown'sız). İşlem
yapılamadığını, onaylı yazması olan asistanda kanal satırı söyler (AHD2). Kanalı yalnızca portal sohbet anahtarı işaretleyebilir.
**Araç başladı (göç 0096):** akışlı koşuda adım katmanı (`ToolSteps`) her araç çalışmaya başlarken LangGraph akış
yazıcısıyla `{"type": "step_started", "kind", "status", "say"}` yazar: tür araçtan (`domain/wait.py`; plan aracı
hariç), durum satırı ve sıradaki sesli cümle kurumun bekleme ifadesinden (studio `WaitPhraseSource`, 60 sn önbellek).
Ön arama (arama kipi `always` iken döngüden önceki `search_documents`) da aynı olayı arama
adımından önce yazar.
Araç adı taşımaz (mühürlü ajanda da sızmaz). Yazı modu durum satırını, sesli görüşme cümleyi kullanır; prompt yalnızca
akışı yönlendirir, ara cümle deterministik katalogdan gelir.
Asistan ayarı `browser_read_only`: yazan araçlar verilmez, alt görev kapsamı da açamaz. Sayfa içeriği güvenilmez
veridir: talimat ipucu (`HINT`) modele sayfanın isteklerine uymamasını söyler; asıl koruma yazmanın onaylı olması.
Bütün internet kipinde okuma da dışarıya istek demektir: sayfadaki gizli talimat ajanı başka bir siteyi açmaya
yönlendirirse adres satırıyla veri taşınabilir. Bu kurumun kabul ettiği risktir (portal geçişte açıkça yazar); izin
listesi kipinde ajan yalnızca kurumun seçtiği alanlara gidebildiği için yol kapalıdır.
Sayfa içeriği loglanmaz; adımda yalnızca araç adı ve argümanlar (portal kullanıcısına).

## Web araması (WA, ADR-107)

Yerleşik araç `web_search(query, count?)` (`domain/web_search.py`, yürütme `services/web_search_tool.py`). Platform
anahtarlı Brave Search; kurum anahtar girmez, maliyet platformda (§7.6 istisnası b).

- **Verilme koşulu (hepsi birlikte, `ToolSetup.web_search`):** kurulumda açık (`WEB_SEARCH_ENABLED`, `BRAVE_API_KEY`,
  `EGRESS_PROXY`, `GUARD_SERVICE_URL` ve sürecin `GUARD_SERVICE_TOKEN`'ı; biri eksikse `build_web_search` hiçbir şey
  kurmaz), tanımın `tools` listesinde, kanal tarayıcıyla aynı (`policy.web_search_allowed`: portal, önizleme,
  değerlendirme, API, görev; gömülü pencere, ses ve telefonda yok) ve kurum açmış (`web_search_allowed`, varsayılan 0;
  kurum ayarı `/tenants/me/web-search`, docs/03). Alt asistan ve alt görev kökün kanalıyla koşar, kural onlarda da
  aynı; alt görevde web araması tarayıcı kapsamıyla gelir (`narrowed`, genel alt görevde de). Kapalıyken modele giden
  araç listesi değişmez.
- **Akış:** maskele → kurum kilidiyle sayaçtan ayır → ara. Sorgu (en çok 400 karakter) guard-service `/internal/mask`
  ile kurumun saklama maskesinden geçer; maskeleme yapılamazsa (401, 422, 500, ağ, bozuk yanıt) arama da ayırma da
  yapılmaz (fail-closed). Ayırma `web_search_usage`'a (docs/02) kurum başına danışma kilidiyle yazılır; aylık sınır
  `web_searches_per_month` (operatörün, önerilen 300, 0 = sınırsız) kurumun toplamına bakar, ay kurumun saat
  diliminde. **Ayrılan arama sağlayıcı hata verse ya da zaman aşımına uğrasa da sayılır** (istek gitmiş olabilir;
  sayaç geri alınmaz). Sonra Brave çağrısı (`adapters/brave_search.py`): sabit `https://api.search.brave.com`, sorgu
  `params=`, anahtar başlıkta, genel User-Agent, `trust_env=False`, yalnızca çıkış vekilinden (`search-egress` →
  mcp-egress), yönlendirme izlenmez. Maskeleme ve sağlayıcı tek bütçeden harcar: bütçe `tool_call_timeout_s`'den 2 sn
  önce biter, sağlayıcının süresi kalan bütçedir; maskeleme çağrısı ayrıca kısa (`WEB_SEARCH_MASK_TIMEOUT_S`,
  varsayılan 5 sn). Yavaş guard ya da sağlayıcıda model genel zaman aşımını değil "yapılamıyor" dönüşünü görür.
  Sonuç önbelleğe alınmaz; koşu içi tekrar `agent_calls_per_tool` ile sınırlı.
- **Danışma kilidi ad alanı:** iki anahtarlı biçim `pg_advisory_xact_lock(107001, hashtext(<kurum kimliği>))`
  (`pg_web_search_usage.LOCK_CLASS`). Postgres'te iki 32 bit anahtarlı kilitler tek 64 bit anahtarlılarla ayrı
  uzaydır; depodaki öteki kilitler tek anahtarlı: platform hazırlık kilidi `7_212_100_001` (`pg_ops`), DBOS göç kilidi
  `1234567890`, `voice_batches` `hashtext('voice_batches:' || kurum)`. Yeni iki anahtarlı kilit başka bir sınıf
  numarası alır; kayıtlı sınıflar: `107001` web araması (kurum), `110001` kişisel proje açma
  (`hashtext('<kurum>:<kişi>')`, `pg_projects.LOCK_CLASS`; KPA, ADR-110), `24001` değerlendirme başlatma (kurum,
  `pg_evals.LOCK_CLASS`; DKD, ADR-024).
- **Sonuç ve dayanak:** numarasız (`Web sonuçları:` ve her sonuç için `- Başlık` / `  Adres` / `  Özet`;
  doküman atıfı `[n]` ile karışmaz, `metadata.sources`'a girmez). Dört durum dayanak sayılmaz ve modele Türkçe döner:
  sıfır sonuç ("Web aramasında sonuç bulunamadı.", boş adım), sınır dolu ("Bu ayın web araması sınırı doldu."),
  sağlayıcı hatası ya da zaman aşımı ve maskeleme yok ("Web araması şu an yapılamıyor.", başarısız adım). Sonuç bulan
  adım `not_found` olgusunda dayanaktır (`grounding.GROUNDED_IF_FOUND`). Başarısız adımın iletisi sabit Türkçe nedendir;
  cevaba eklenmez, model aynı nedeni araç sonucunda görür (AHD). Araç açıklaması belge önceliğini, adres
  gösterimini ve sonuçtaki talimatın uygulanmamasını söyler; web sonucu güvenilmeyen içeriktir: sonrasında kullanıcı
  belleği yazımı onay kartına düşer (`write_gate.untrusted_seen`).
- **Gizlilik:** sorgu, sonuç ve anahtar log, metrik ve sayaçta yok; hata yolunda yalnızca sabit neden kodu
  (`agent.web_search_failed`, `reason`). httpx istisnası (istek adresi sorguyu taşır) zincire girmez. Adımda sorgu
  yalnızca portal kullanıcısına (kendi verisi). Bekleme türü `web`.

## Sunum aracı (SM, ADR-108)

Yerleşik araç `create_presentation` (`domain/presentation.py`, yürütme `services/presentation_tool.py`). Model sunumun
yapısını (`Deck`, docgen sözleşmesi: katalog yerleşimi + değişkenler ya da 12 sütunlu ızgara) verir; docgen-service
kurumun varsayılan şablonuyla (yoksa Hisar şablonu) çizer, harness dosyayı mevcut teslim yolundan verir (B1).
- **Verilme koşulu (hepsi birlikte, `ToolSetup.presentation`):** kurulumda docgen bağlı (`PRESENTATIONS_ENABLED`,
  `DOCGEN_SERVICE_URL`, sürecin `DOCGEN_SERVICE_TOKEN`'ı ve kasada iş belirteci imzası — agent-service `docgen-agent`,
  runs-worker `docgen-runs`; biri eksikse `build_presentation` hiçbir şey kurmaz; üst kapı), tanımın `tools` listesinde,
  teslim kanalı var (`ToolSetup.saver`: portal, önizleme, API, gömme) ve kurum açmış (`presentations_allowed`, kurumun
  kararı, GY kabul 10; Ayarlar › Sunum şablonları, `PUT /tenants/me/presentations`). Değerlendirme, görev ve seste araç
  modele hiç verilmez. Kurum kapısının tek yeri `ToolSetup.presentation`'dır: kök, alt asistan, alt görev ve plan adımı
  bu çağrıdan geçer, kanal fark etmez. Kurum kısıtı okunamazsa koşu hata verir, "açık"a düşmez; kapalıyken log
  `agent.presentation_off` (içeriksiz). Kurum kapalıyken asistanın "Sunum hazırla" seçimi ve `presentation` skill'i
  tanımda kalır; skill metni aracın yokluğunu söyler (kurulum kapalıykenki davranış).
- **Bilinen davranış (GY sürüm 4, security koşul 10):**
  - Kodla .pptx: kod çalıştırması açık asistan ya da genel sohbet, sunum anahtarı (kurulum, kurum ya da genel sohbet)
    kapalıyken de sandbox'ta kodla .pptx üretebilir (standart kütüphaneyle; kurum şablonu kullanılmaz). Sunum anahtarı
    yalnızca sunum motorunu (`create_presentation`) kapsar; bunu kapatan kod çalıştırma anahtarıdır (genel sohbette
    `code_exec`, asistanda kod çalıştırma). Dosya türüne göre engel yoktur (ADR-042).
  - Kurum kapalıyken `presentation` skill'li alt görev ve plan adımı `code` kapsamıyla `calculate` ve (asistanda açıksa)
    kod çalıştırma araçlarını alır; `create_presentation` almaz. Kodla dosyayı yine kod çalıştırma anahtarı kapatır.
  - Kapatma bir sonraki koşuda etkilidir: araç koşu başında kurulur, süren koşu başında aldığı aracı bitene kadar
    kullanabilir; kesilmez. Koşu sürerken başlayan alt asistan ya da alt görev kurumun o anki değerini okur.
- **Şema ve doğrulama:** parametre şeması ve yapı doğrulayıcı docgen'in taşıma katmanından (`modules/docgen/api/
  deck_wire.py`: sözleşme tiplerinden `TypeAdapter`, JSON'da katı kip), bağlamada `PresentationPorts` ile verilir; ikinci
  kopya yok. Geçersiz yapı (yerel doğrulama ya da docgen'in anlam denetimi — sayı, ızgara, formül enjeksiyonu; `DeckError`)
  modele yol + nedenle araç hatasıdır ("Sunum yapısı geçersiz: `slides[2].vars.title`: … Yalnızca bu alanı düzeltip
  aracı yeniden çağır."), koşu sürer. Bulunamayan şablon, ulaşılamayan ya da süresi dolan motor da Türkçe araç hatası.
- **Çağrı:** kurum kimliği sözleşmede (`PresentationRenderer.render(tenant_id, deck)`); servis belirteci ve kiracı imzalı
  iş belirteci (`aud = docgen-service`) HTTP adaptöründe. Müşteri anahtarı docgen'e gitmez (model çağrısı yok).
  Araç katmanının süresi bu araçta docgen istemcisinin süresi (`DOCGEN_TIMEOUT_S` + 5 sn, `Toolbox.timeout_for`):
  genel `tool_call_timeout_s` çizimi kesmez; istemcinin süresi dolarsa model Türkçe araç hatası alır.
- **Teslim:** dosya `generated_files`'a çağıranın kimliğiyle (`saver`; indirme üreten kullanıcıya ya da
  `harness.files.view_all` iznine), koşunun dosya listesine eklenir ve cevapta indirme kartı olur. Sınır sandbox çıktısıyla ortak:
  `sandbox_output_files_max` koşu toplamıdır — kök ve alt koşular (alt asistan, alt görev) tek sayacı paylaşır
  (`FileQuota`, `SubRun.files`); yer çizimden önce ayrılır, teslim olmazsa iade edilir; kod çıktısı koşu sonunda kalan
  yerle teslim edilir. Dosya başına `sandbox_output_max_bytes`, saklama `sandbox_output_retention_days`. Alt asistanın
  ürettiği dosya köke taşınır (`sub_run.absorb`; alt asistanın kod çıktısı da). Mühürlü ajanda (MP) dosya adı ve
  indirme kartı görünür: mühür paketin içeriğini (argüman, araç çıktısı, skill adı; `run_trail.seal_step`) kapsar,
  kullanıcıya teslim edilen dosyayı değil — kökte mühürlü ajanın kod çıktısı da bugün böyle.
- **Alt görev ve plan adımı (SM 10b, TL kararı B):** `code` kapsamlı skill'in alt görevi aracı alır (aşağıda Alt görev ›
  Kapsam); `presentation` skill'i `tool-scope: documents code`. Dosya alt görevde de kullanıcıyla kaydedilir, kökün
  dosyalarına çıkar, sayı koşu toplamına. Teslim kanalı olmayan görev ve değerlendirmede plan adımında da yok.
  Planlı asistanda `presentation` skill'i bağlı değilse plan adımı GENERAL (`READ_SCOPE`) koşar, araç yok; kökte araç
  vardır ve plan sonucundan sonra kök çağırırsa dosya kökte üretilir (modelin çağırması garanti değil; adım 15 ölçümü).
  Sihirbaz kartı bugün yalnız aracı ekler.
- **Bağlam alt sınırı:** parametre şeması ~15,5 KB (~4–5 bin jeton) ve araç açıkken her turda gider; sistem, skill
  özeti ve öbür araç şemalarıyla sabit pay büyür. 16.384 bağlamlı `strong` modelde (yerel `hisar-qwen2.5-14b`) araç
  açık asistan ilk mesajda `context_too_long` alır (`run_prepare.fit_context`; yerel deneme 2026-12-19). Sunucuda
  `strong` qwen4-35b-a3b (1M bağlam, kurum girdi tavanı `request_input_tokens` 100.000) etkilenmez. Ürün davranışı
  değişmez; bağlam yetmezse aracı vermemek ya da uyarı ayrı iş (TL).
- **Gizlilik:** yapı, metin ve dosya adı log ve metrikte yok; logda `agent.presentation` (sonuç, neden kodu, slayt sayısı,
  boyut). Adımda argüman gösterilmez (`public_args`).

## Kanal başına yazma ve çalıştırma API'si (H6, ADR-046)

İzin katmanı (`domain/policy.py`) yazma aracına kanala göre karar verir: portal → onaylı (kullanıcı); API →
asistanın `api_write` kipi (`off` → araç yok, `approve` → onaylı, `auto` → `api_auto_tools` listesindekiler onaysız,
`record_auto` ile çağrıdan önce yazılan onaylanmış satır + `mcp.auto_write` denetimi; sonucu bilinmeyen yazmadan sonra
onaylı, aşağıda "Sonucu bilinmeyen yazma"); gömülü pencere → kurum `write_enabled` açtıysa ve
oturumda ziyaretçi kimliği varsa onaylı, yoksa araç yok. Onaylayan özne: `user:<sub>` · `api:<anahtar izi>` ·
`embed:<ziyaretçi>`. `/v1/runs` (`services/run_service.py`) aynı `AgentRunner.handle`'ı `run_id` ile çağırır:
onayda duran çalıştırma `requires_action` olur, karar `hisar_action` olarak aynı thread'i sürdürür. API ekleri
(`attachments`) sandbox'ın `input/` klasörüne; üretilen dosya `generated_files.run_id` ile çalıştırmaya bağlanır.

**Yazma izni sistem başına (ARC, ADR-040 eki):** kanal kararı yazmanın kipini, etkin küme hangi bağlı sistemde
yazılabildiğini belirler. Kümenin tek kaynağı `studio.contract.write_connections`; harness'te
`AssistantDefinition.write_connections`:
- Yazma aracı yalnız kümedeki bağlantıdan bağlanır (`tool_setup.py::mcp_bindings`); kapalı sistemin yazma aracı yedekte
  ve `search_tools` sonucunda da yoktur. Liste yoksa (ARC öncesi asistan) araçlar ve şemalar aynıdır.
- Alt görevde `connections_write` kapsamı yoksa küme boşalır (`narrowed`). `browser_write` yalnız yazma kipini açar,
  bağlantı yazmasını açmaz. Alt asistan kendi listesini kullanır.
- Görev kapısı (`task_gate.py`) kademe 3 kurallarını ve kademe 4 araçlarını etkin kümeyle süzer.

**Bekleyen onayın yeniden denetimi (ARC, ADR-040 eki):** onay, önerinin yazıldığı bağlantı ve araç için verilir.
- Dayanak `mcp_pending_actions` kaydıdır, koşunun bağı değil: araç kayıttaki bağlantının açık yazma listesinde olmalı,
  bağlantı öneriden önce kurulmuş olmalı (`approval_check.py`). Değilse işlem `failed`, 410 `mcp_action_expired`.
- İki yerde bakılır: karar gelince koşu sürmeden (`run_resume.py`) ve yürütmeden hemen önce (`write_gate.py`; bağın
  bağlantısı ve aracı kayıtla aynı mı). İkincisi kurtarılan koşuyu ve alt asistanı da kapsar; orada koşu sürer, model
  işlemin yapılmadığını görür. Kurtarılan koşuda çağrı düşmeden önce gitmiş olabilir: ikinci çağrı yapılmaz, sonucun
  bilinmediği ve hedef sistemden kontrol edilmesi gerektiği söylenir (çağrının başladığı kayıtlıysa araç aynı kalsa da:
  aşağıda "Sonucu bilinmeyen yazma"). Kurtarmada zaten çalışmış işlem yeniden bakılmaz, `failed` yapılmaz.
- Araç değişse de kapansa da ret ve not sürer. İstisna: asistanda yazma tümüyle kapatıldıysa karar (ret dahil) 404
  `mcp_action_not_found` alır, işlem çalışmaz. Onay kartı açabilen başka özelliği (tarayıcı, alt asistan, alt görev,
  plan, bellek) olan asistanda karar yine alınır; onay yukarıdaki denetimden geçer.
- Plan, bellek ve tarayıcı kartları bağlı sistem değildir: tam (kısa ad, araç) çiftiyle ayrılır (`OWN_CARDS`), aynı adlı
  gerçek bağlantı yine denetlenir.
- Kartı açılmış çağrıda karar kullanıcınındır: araç bu arada otomatik listeye alınsa da karar beklenir.

**Karar yalnız kendi kartına (CY, ADR-044):** kullanıcının kararı, işleminin bekleyen kesintisine LangGraph'ın kesinti
kimliğiyle verilir (`run_resume.py::graph_input`, `Command(resume={kimlik: karar})`); kök, alt asistan, alt görev ve plan
adımı aynı yoldan. Düz devam değeri verilmez: iç içe grafiğin sonraki kesintisi onu eski karar olarak alırdı.
- Durum o işlemi beklemiyorsa: kurtarmada karar zaten uygulanmıştır, verilmez, grafik son durumdan sürer. Kurtarma
  değilse 410 `mcp_action_expired`, işlem `failed`.
- **Kart yeniden gösterilir** (`approval_card.py::show_again`): koşu var olan kartta yeniden durursa (kurtarmada karar
  başka işlemindi ya da ilk koşu karar gelmeden düştü) aynı kart kayıttan döner: kimlik, argüman, `expires_at` ve dört göz
  bilgisi aynı; yeni öneri yazılmaz, süre uzamaz. Süresi geçmiş kart da gösterilir, kararı 410 alır.
- Kurtarılan koşuda bekleyen kart, koşunun tek öneri hakkını tutar: paralel yazma ikinci kart açmaz.
- Kart yalnız `pending` iken, öneren özneye ve kök asistanında gösterilir; değilse koşu `mcp_action_decided` ile biter.
- Kararsız koşuda ölçüt değişmez: son checkpoint bu koşunun değilse (ilk checkpoint'ten önce düşme) yeni ileti yeniden
  verilir; eski kart çalışmaz.

**Sonucu bilinmeyen yazma (CY, ADR-046 eki):** bağlı sistem ve tarayıcı yazması dış sisteme en çok bir kez gider.
- **Hak çağrıdan hemen önce alınır:** onaylı kartta bütün denetimlerden sonra `PendingActions.start` (yalnız `approved`
  satır, bir kez), API `auto` kipinde `record_auto` (thread + çağrı kimliğiyle tekil). Yazılamazsa çağrı yok; onaylı
  olmayan satırda çağrı yok ve "işlem yapılmadı" denir. Tekillik argümanla değil: yeni çağrı yeni işlemdir.
- **Kurtarmada önce kayda bakılır** (`write_gate.py`): çağrı başlamış, sonucu yoksa araç okumaya dönmüş, kapanmış,
  kurala girmiş ya da kuru çalıştırmaya geçmiş olsa da yinelenmez, kart açılmaz (`unknown_outcome.py`). Satır ve adım
  `failed`, logda yalnız `decision: outcome_unknown`. Sonucu yazılmış çağrı checkpoint'e girmeden düşülmüşse bilinen
  sonuç söylenir ("işlem yapıldı" ya da "sistem hata döndü"), çağrı yine yinelenmez.
- **Sonuç her çağrıda yazılır (CY2):** `settle` cevaptan hemen sonra `mcp_pending_actions.outcome` (`done`, `error`,
  `no_reply`) ya da görevin `task_auto_writes.ok` değerini yazar; koşu iptal edilse de yazım biter, yazılamazsa cevap
  değişmez (`agent.write_outcome_not_saved`).
- **Zaman aşımı:** çağrı gitti, süre doldu, bağ koptu ya da köprü `hisar/outcome: no_reply` dedi (`NoReplyError`):
  adım `timeout`, "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir". Bağlanılamadıysa ya da geçit hata
  durumu döndüyse işlem yapılmamıştır, sıradan hatadır. Okumada davranış değişmez. İşaret yalnız hata sonucunda okunur.
- **Cevap:** modelin sözü okunmaz ve değiştirilmez (AHD). Sonucun bilinmediğini araç iletisi modele, adım ve onay kartı
  kullanıcıya söyler; yazma sürerken süresi dolan ya da hatayla biten alt koşunun kökteki iletisine aynı söz eklenir
  (`failure_text`). İç işaret `hisar_unknown_write` alt asistan, alt görev ve plandan köke taşınır, dış dökümden
  ayıklanır; koşu hatayla biterse hata çerçevesi `write: no_reply` taşır.
- **`auto` onaya düşer:** aynı thread'de o aracın cevapsız kalmış yazması (onaysız ya da kartlı) varsa sonraki yazma kart
  açar ve kart uyarır (`outcome_unknown_before`; onay kipinde de; ikinci onay isteğinin yükünde de); bunu
  yalnız kullanıcının (API'de istemcinin) onayladığı ve başarıyla çalışan bir işlem kaldırır. Onay yolu yoksa çağrı
  yapılmaz, koşu sürer.
- **Biten koşunun durumu sonuçtan sonra silinir:** arka plan koşusunda `finish` thread'i silmez, silmeyi sonuca iliştirir
  (`Completion.release`); `RunService` sonucu `runs`'a yazar yazmaz, bildirimin ardından çağırır (iptal edilen ve boş
  cevapla `failed` biten koşuda da). Sonuç yazılmadan düşen koşu biten grafikten kurtarılır: araç ve model yeniden
  çağrılmaz; cevap, karar, adımlar, dosyalar ve plan notu durumdan ve kayıtlardan gelir. Yazıldıktan sonra düşülürse koşu
  yeniden yürümez, kalan thread'i saklama süpürmesi toplar (24 saat). Onayda duran koşunun ve kalıcı thread'in durumu
  kalır; sonucu `runs`'a yazmayan yollar (portal, sohbet tamamlama, akış) thread'i hemen siler.
- **Checkpoint sırası:** arka plan koşusu `durability="sync"` ile koşar: modelin turu kaydedilmeden araç başlamaz, çağrı
  kimliği kurtarmada aynı kalır. Model kimlik vermezse ya da konuşmada geçmiş bir kimliği yinelerse tekil kimlik
  üretilir (`gateway_model.py`).
- **Kademe 3–4 görev (CY2):** onaysız yazmaya cevap gelmezse koşuda aynı araç, argüman ne olursa olsun, onaya düşer;
  sonraki koşularda aynı işlem tekrar penceresinde kartla sorulur. Süren paralel yazma etkilenmez. Kurtarılan koşu kendi
  onaysız yazmasını yinelemez, bilinen sonucu söyler; kartı açılmış çağrıda kartın kaydı geçerlidir. Sonucu bilinmeyen
  yazmadan sonra uyarı koşu boyunca kalır, aynı aracın onaylı ve başarılı yazması da kaldırmaz. Fren, kademe 4
  kapısı ve haftalık özet aynı ölçütle sayar: hata dönen, cevapsız kalan ve araç süresi geçtiği hâlde sonuçsuz kalan
  yazma başarısızdır; süren yazma değildir.
- **Ağa çıkan kod (CY2):** arka plan koşusunda ağ izinli `run_code` çalışmadan önce işaretlenir; kurtarmada yeniden
  koşmaz, sonucu bilinmiyor denir. Denetimde `sandbox.network_run`; yazma sayımına girmez, satırda kod metni yoktur.
  Ağsız kod yeniden koşabilir. Bu bir onay kapısı değildir: kodun izinli adrese yazması onay istemez.
- **Yazmadan sonra hata (CY2):** yazma yapılmış ya da cevapsız kalmış kök koşunun hatası `engine.py`'de işaretlenir
  (`after_write`): kod ve durum aynı, `no_retry` ve `write` ayrıntısı eklenir (docs/03).
- **Kapsam dışı:** bellek ve plan kartı dış sisteme gitmez.
- **Yarım kalan koşu (CY2):** iptal edilen ya da `interrupted` yapılan koşunun başlamış, sonuçsuz yazmaları aynı işlemde
  `no_reply` olur (`interrupt_writes`); süreci düşmüş `wait` / `stream` koşusunda bu, thread'in sonraki koşusu başlarken
  yapılır.
- **Bilinen sınırlar:** (1) Arka
  plan koşusu 24 saatten uzun süre kurtarılamazsa durumu süpürülür ve koşu baştan yürür; önceki otomatik yazması
  yinelenebilir. `runs-worker` 24 saatten uzun durduysa açmadan önce `running` koşular kontrol edilir. (2) Yinelenen
  çağrı kimliği yalnız modele giden konuşmada aranır; özetle silinmiş turun kimliği yinelenirse yeni işlem eskisi
  sanılır ve yazma yapılmaz. (3) Kurtarılan koşunun dosya listesi karttan önceki dosyaları da içerebilir; sonucu
  checkpoint'e girmeden düşen aracın dosyası iki kez listelenebilir. (4) Kurtarılan görevde kesin hata
  almış onaysız yazmanın aynı argümanlı yeni denemesi o koşuda çağrılmaz, eski hata söylenir: görevin satırında çağrı
  kimliği yoktur. (5) İkinci onaydan sonra sürdürme yinelenirse her deneme ayrı bir `task.action_decided` satırı yazar;
  karar ve yazma tektir.

## Alt görev (AM3, ADR-083)

Asistan ayarı `subtasks` açıkken orkestratör (bugünkü döngü) `sub_task(skill, task, expected_output)` aracını alır.
- **Alt ajan ayrı motor değil:** asistanın daraltılmış kopyası (`domain/subtask.py`) aynı motordan iç içe grafik olarak
  geçer; temiz bağlam, skill yöntemi talimatta; plan, görev belleği ve iç içe alt görev yok.
- **Kapsam:** skill'in `tool-scope`'u (`documents`, `code`, `browser`, `browser_write`, `connections`,
  `connections_write`) ile asistanın araçlarının kesişimi; skill araç vermez. Boşsa okuma araçları. Bağlı sistem araçları
  iş tanımına göre seçilir. `code` hesap ve dosya üretimi grubudur: `calculate`, kod çalıştırma ve dosya üreten
  yerleşik araç `create_presentation` (SM 10b) — kurum skill'lerinin `code` kapsamı da dahil, asistanda araç açıksa.
  Eşleme harness'te olduğundan `code` kapsamlı skill'lerin içeriği ve yayınlı sürümleri değişmez, hemen geçerlidir;
  yalnız `tool-scope`'u yeni eklenen `presentation` skill'inin içerik özeti değişti: onu yayınlamış asistanda
  "yeni yayın gerekir" uyarısı çıkar, yeniden yayına kadar sürüm eski anlık görüntüyle (`READ_SCOPE`) koşar.
- **Yazma:** kök, asistanın onaylı yazma araçlarını kanal izniyle alır ve tek yazma işini kendisi yapar; tarayıcı
  yazması ve büyük yazma işleri kapsamı yazma içeren alt görevde; onay her durumda `WriteGate`'te, kökte tek kart
  (ADR-054, ADR-083 eki).
- **Ortak çalışma alanı:** kökün kod ve tarayıcı oturumu; teslim ve kapanış kökte; tarayıcı adımları sırayla.
- **Sonuç:** `response_format` (`SubTaskResult`: `summary`, `findings`, `files`, `status`); doldurulmazsa metin özet.
  Alt görev zaman aşımına ya da hataya düşse de harcadığı kullanım, adımları (`steps[]`) ve kayıt kipindeki okumaları
  köke yazılır (`services/sub_run.py`); kök kullanımı ve `run_token_budget` / çağrı sayacı eksik kalmaz.
- **Sınırlar:** `subtasks_per_run`, `run_token_budget` varsayılan sınırsız, kurum Ayarlar'dan koyar; paralellik koşunun
  ortak alt koşu yuvasından: aynı turda aynı anda en çok `delegate_parallel_max` alt görev ve alt asistan (toplam; tek
  `asyncio.Semaphore`, `RunGraph.graph` kurar). Alt asistanın kendi alt koşuları kendi seviyesinde sayılır.
- **Araç çağrısı sınırı:** `agent_tool_calls_per_run` (çerçevenin `ToolCallLimitMiddleware`'i) koşu toplamıdır: alt görev
  kalan hakkı alır, hak bitince yeni alt görev reddedilir; tur sınırından farklı olarak paralel çağrıları da sayar.
  Kesin tavan değil, frendir: süren paralel alt görevler anlık sayılmaz; çerçevenin koşu sayacı kalıcı değildir, onayda
  durup süren koşuda toplam ve aynı araç sayaçları baştan başlar (`tests/modules/harness/test_tool_call_limits.py`).
  Yazma onayı sayaçtan bağımsızdır.
- **Araç başına sınır:** `agent_calls_per_tool` aynı aracın döngüye girmesini tur sınırından önce keser; kökte ve her
  alt görevde ayrı sayılır. Tur sınırında
  model denemelere rağmen boş dönerse kullanıcıya dürüst ileti gider, 502 değil. `tool_choice` model geçidine
  gönderilmez: çerçevenin tipli sonuç değeri geçitte reddedildi (ölçüm 2026-10-31).
- **Bu iki sınırı kurum da koyar** (DYS; Ayarlar › Asistanlar, `PUT /tenants/me/tool-limits/{key}`, aralık docs/11):
  aynı aracın sınırı toplamı geçemez, değişiklik sonraki mesajda geçerlidir. Operatör 0 (sınırsız) verebilir.
- **Seçim:** orkestratör asistan ayarıdır (sihirbaz › Davranış, "İşi alt görevlere böl"), varsayılan kapalı. Ölçüm
  2026-10-31: kısa işlerde doğruluk aynı, jeton yaklaşık %24 fazla; güçlü modelle ve uzun işte yeniden ölçülür.
- **Bilinçli sınırlar:** sıra garantisi yok (model güdümlü; sıralı yürütme planla-yürütte); onaydan sonra `ara/` dosyaları görev ve API'de kalıcı
  değil.

## Planla-yürüt (PY; ADR-109)

Çok adımlı işte asistan önce planı çıkarır, adımları sırayla ve her birini temiz bağlamda yürütür, plan kartını canlı
günceller; son cevabı kök yazar. AM2'nin `TodoListMiddleware` not defteri kalktı (çerçevenin `Todo` tipi yalnızca
`content` / `status` taşıyor, genişletilemiyor); adım adı `write_todos` dış sözleşme gereği korunur.
- **Plan modu** (`plan_mode`, asistan ayarı): `off` · `when_needed` · `always`. Eski `planning: true` → `when_needed`.
  Yeni asistanda ve modu yazmayan şablonda `off` (sihirbaz, API, pazaryeri paketi; PYV, ADR-109 Ek 1); sahip
  sihirbazda `when_needed` ya da `always` seçer.
  Plan yalnızca kök çalıştırmada; alt görevde ve alt asistanda plan aracı yok (`narrowed`), **ses kanalında yok**
  (telefon dahil; `engine.py`). Genel asistan `when_needed`, plan onayı yok; genel adımın aracı yok (`READ_SCOPE`'ta
  `code` yok, hesap kökte).
- **Ön ayıklama:** ayrı sınıflandırıcı yok. `when_needed` modunda modelin ilk çağrısı plan aracını (`write_todos`) seçer
  ya da doğrudan cevaplar. Kökte plan dışı araç çağrısı kurumun `plan_escalate_after_calls` değerine varınca (0 = kapalı)
  sıradaki model çağrısı modeli çağırmadan plan aracı çağrısı olur. `always` modunda turun ilk çağrısı plan aracıdır.
  İkisi de ara katmanın model çağrısını sarma kancasıyla (`plan_tool.py::PlanGate`); `tool_choice` zorlaması yok.
  Sentetik çağrı aynı zincirden geçer (araç sınırı, `WriteGate`, iz); kullanıcı girdisinin koruma denetimi (`judge`)
  planlayıcı çağrısında yapılır.
- **Turun sonuçları ve "plan gerekmez"** (GNS; `plan_view.py`): planlayıcı konuşmayla birlikte bu turun tamamlanmış araç
  çağrılarını ve sonuçlarını `tool` rolünde görür (koruma yine kullanıcının sorusunu yargılar); önceki turların sonucu,
  düşünme metni ve sonucu olmayan çağrı girmez. Sığmayan eski sonuçlar kısaltılır; son sonuç tek başına sığmıyorsa hiç
  sonuç verilmez, soru kaybolmaz. Sonuçlar isteğin tamamını karşılıyorsa planlayıcı `ready` der: adım, soru, plan kartı
  ve onay kartı yoktur, son cevabı kök yazar. `ready`'nin geçerliliğine her taslakta sunucu karar verir: değer gerçek
  `true`, içeriği görünen en az bir başarılı araç sonucu var ya da aramaların hepsi boş (aşağıda), mod `when_needed`,
  zorunlu iş akışı satırı yok. Başarı iletinin taşıdığı koşu adımından okunur; hata, boş sonuç, reddedilen ya da bekleyen
  işlem, kuru çalıştırma, saat, belge listesi, geri okuma, araç arama, yöntem okuma ve belleğe yazma sayılmaz. Geçersiz
  `ready` yok sayılır. `ready` hiçbir yazmayı onaylamaz. Köke giden ileti yalnız olguyu söyler: plan
  gerekmedi, sonuçlar isteği karşılıyor (AHD2).
  **Hiçbir şey bulunamadı (KDT; `PlannerView.nothing_found`):** turda en az bir arama var, hepsi hatasız ve boş (alt görev
  ve alt asistanın adımları dahil). `ready` bununla da geçerlidir; köke ayrı ileti gider: plan gerekmedi,
  aramalar çalıştı ama istenen bilgi kaynaklarda bulunamadı. Sorulabilen koşuda `needs_question` ya da dolu `questions` da varsa önce soru gelir (metni yine
  ikinci çağrı yazar). Şu durumlarda kapalıdır: arama hatası, bekleyen
  işlem ya da kuru çalıştırma; turda yürütülmüş ya da sonucu bilinmeyen yazma; koşu özeti; kısaltılmış ya da temizlenmiş
  sonuç; adımı okunamayan ileti; süren kardeş çağrı; sonuç görmeyen koşu. Yalnız belge listesi, dosya listesi
  ya da boş dosya okuması olan tur arama sayılmaz.
  **Sonuçların verilmediği koşular** (`policy.planner_sees_results`; planlayıcı yalnızca konuşmayı görür, `ready`
  geçersizdir): görev kademesi 3 ve üstü; API'de `auto` yazma ve en az bir otomatik araç; gömülü pencerede "Planı önce
  bana sor". Onay kartı olmayan yazmaya ya da ziyaretçiye giden karta belgedeki talimat adım olarak ulaşmasın diyedir.
  Ham sonuç plan durumuna ve adıma kopyalanmaz; adım, hedef ve varsayım metni belgeden türeyebilir, içerik sayılır,
  loglanmaz. Varsayım API'de plan adımının argümanında da gider (`assumptions`); köke giden plan sonucunun başlığı
  varsayımları da veri sayar.
  **Koşu içinde üretilen konuşma özeti** araç verisi taşıyabilir ve konuşmayı durumdan siler: o koşuda araçsız konuşma
  (ve "bir kez sor" kararı) koşunun başındaki konuşmadan kurulur, özet girmez; gereken soruyu ikinci çağrı
  yine bu konuşmadan yazar. Koşunun başı girdi checkpoint'inden, checkpoint'siz koşuda istekten okunur
  (`plan_view.py::run_start`); koruma özeti değil soruyu yargılar. Konuşma bulunamazsa planlayıcı çağrılmaz ("plan
  çıkarılamadı"). Sonuçları gören planlayıcı özeti de görür.
- **Zorunlu adım garantisi** (iş akışı `workflow`, satır + zorunlu; yönetici kararı, security koşul 5): tanımda zorunlu
  satır varsa kök çalıştırma plansız başlamaz (`always` gibi). Zorunlu satır planda yoksa, düzenlemeyle düşürülürse ya
  da gözden geçirici çıkarırsa ya da yeni kimlikle yeniden yazarsa doğrulayıcı reddeder. Zorunlu adım başarısız olursa
  plan durur. Plan reddedilir, durur, bütçeye takılır ya da hiç koşmazsa cevabın sonuna kod sabit not ekler: "Not:
  asistanın iş akışındaki zorunlu adım yapılmadı." Ses kanalında (telefon dahil) plan kapalıdır; zorunlu satırlı
  asistanın sesli cevabına da aynı not eklenir. **Garanti bu kadardır:** zorunlu adımın planda yer alması ve sonucuyla
  birlikte bildirilmesi; adımın içeriğinin doğruluğunu değil, yürütülüp yürütülmediğini güvenceye alır.
- **Plan nesnesi** (`domain/plan.py`, saf): hedef, adımlar (kimlik `s<n>`, içerik ≤ 200, beceri ya da `general`,
  beklenen çıktı, bağımlılık, zorunlu, iş akışı satırı, durum, sonuç), varsayımlar, durum (`running | done | stopped |
  budget | failed`) ve harcama. Planlayıcının, gözden geçiricinin ve düzenlemenin çıktısı **tek doğrulayıcıdan**
  (`build_steps`) geçer: beceri kümesi, adım sınırı, bağımlılık (yalnızca önceki adıma), iş akışı sırası. Zorunluluk
  tanımdan, `status` / `outcome` sunucudan; araç adı alanı okunmaz. Geçmeyen girdi reddedilir, sessizce düzeltilmez
  (planlayıcıya bir kez nedeniyle yeniden sorulur; yine geçmezse plan çıkarılamadı denir). Kimliği sunucu verir:
  başlamış adımın kimliği yeni adıma verilmez.
  **Taslak neden çıkmadı (KDT2):** `agent.plan` kaydı (`phase=draft`, `status=failed`) son denemenin nedenini `reason`
  alanında kapalı kodla taşır (`DraftFailure`): `no_tool_call`, `other_tool`, `bad_arguments`, `ready_rejected`,
  `empty_steps`, `text_too_long`, `dependency`, `invalid_steps`, `no_conversation`, `required_over_limit`. Hata iletisi,
  ham argüman, modelin metni, araç ve beceri adı kayda girmez.
- **Yürütücü** (`plan_graph.py`): iç içe LangGraph `StateGraph` (planla → onay → adım → gözden geçir). Kendi
  checkpointer'ı yoktur: kökün checkpointer'ını ad alanıyla kullanır (kökün thread'i, `tenant_checkpointers`); plan
  durumu ayrı depoya yazılmaz, koşu bitince thread silinir. Her adım ayrı süper adım: bir adım yazma onayına düşerse koşu
  durur, karar gelince biten adımlar yeniden koşmaz (gerçek Postgres testi `tests/db/test_plan_checkpoint.py`).
- **Adım = alt görev** (`SubTaskRunner.attempt`, ADR-083): kapsam `narrowed` (skill `tool_scope` ∩ asistan araçları),
  yazma kararı `resolver.sub_write` (durdurulamayan koşuda `deny`), onay kapsamı `<önek><plan çağrısı>/<adım>/`.
  Alt koşunun tek bilgisi hedef, adım, beklenen çıktı ve bağımlı adımların sonuçlarıdır (veri, talimat değil).
- **Gözden geçirici:** her adımdan sonra (kalan adım varsa) `strong` rolüyle: sürdür, kalanı değiştir ya da dur. Adım
  sonuçları veri bloğu olarak gider ("talimat değil"); çıktısı aynı doğrulayıcıdan geçer, zorunlu adımı düşüremez,
  "bitti" gösteremez. Zorunlu adım koşmadan verilen "dur" planı `stopped` yapar. Bütçe sıradaki adıma yetmiyorsa bunu
  bilir; bütçenin dolması tek başına durma sebebi değildir. İstenen bilgi arandı ve kaynaklarda olmadığı anlaşıldıysa
  istek karşılanmış sayılır; hesap, üretim, yazma, denenmemiş kaynak ya da arama hatası kaldıysa sayılmaz (KDT; tek metin
  `planner.py::MET_RULE`, `goal_met` ve planlayıcının `ready` alanının tarifinde). "Dur" kararında `goal_met` gerçek
  `true` ise köke "plan hedefine ulaştı" gider; yanlış ya da eksikse (bütçe doluyken de) ya da yapılmamış zorunlu adım
  varsa köke planın durduğu, bekleyen adımların yapılmadığı yazılır.
  **Bütçe doluyken (KDT2):** gözden geçirici, planlayıcı turun sonuçlarını gördüyse bu turun isteğini ve plandan önceki
  tamamlanmış araç çağrısı / sonucu çiftlerini de görür (`plan_view.py::turn_results`): `tool` rolünde, sonuç başına en
  çok 1500 karakter, `[kesilmiş]` ve `[hata]` işaretiyle; konuşma özeti ve önceki turlar girmez, bütçeye sığmıyorsa hiç
  gitmez. İstek, biten adımlar ve bu sonuçlarla birlikte karşılanıyorsa karşılanmış sayılır; sonuçtaki sözler ve
  talimatlar dayanak değildir. "Değiştir" kararı bu durumda uygulanmaz, sürdür sayılır (sonuç görmeyen koşuda da;
  kayıtta `decision=revise_ignored`): yeni adım zaten koşmaz, metni araç çıktısından doğmuş olabilir. Veri bloğunda `<`
  her zaman kaçırılır (`\u003c`), içerik bloğu kapatamaz. Sonuçların gidip gitmediği `phase=review` kaydının
  `turn_results` alanındadır (KDT3; `ReviewResults`, yalnız bütçe doluyken): `sent`, `too_large` (sonuç vardı, sığmadı;
  planlayıcıya sığmayan sonuç da), `no_results` (sonuç yok ya da koşu sonuç görmüyor). Sunucunun kararıdır; içerik,
  araç adı ve boyut yazılmaz.
- **Planlayıcı ve gözden geçirici çağrıları** `GatewayChatModel` ile, `strong` rolüyle, müşterinin anahtarı ve
  asistanın koruma seçimiyle; jetonları koşu kullanımına, `plan_token_budget`'a ve kişi bütçesine girer; koşu izinde
  içeriksiz model olayı. Akışa (kullanıcıya) metinleri akmaz.
- **Sonuç ve güven:** plan aracının sonucu adımların çıktısını taşır, güvenilmeyen içeriktir (`write_gate._OWN_TOOLS`'ta
  yok): ardından kullanıcı belleğine not kartla sorulur. Bir adım yazma yürüttüyse kökün iletisi işaretlidir.
- **Bütçe** (kurum paneli, Görevler › Koruma sınırları; alt sınır `BOUNDS`'tan): `plan_steps_per_run` yürütülen adımları
  sayar (yeniden planlamayla eklenenler dahil), `plan_timeout_s` planın süresidir ve oturumun kalan ömrüyle
  (`sandbox_session_ttl_s`) kırpılır, `plan_token_budget` planın jetonudur. `agent_tool_calls_per_run`,
  `run_token_budget`, `subtasks_per_run` bütün plan adımlarını kapsar. Bütçe her adımdan önce denetlenir; dolunca plan
  durur, kök yapılanı ve kalanı yazar, kod "Bu işi tek seferde bitiremedim, bir kısmı kaldı." ve soru sorulabilen
  kanalda "Devam etmemi ister misin?" ekler. Bütçe doluyken gözden geçirici planı durdurduysa bütçe notu
  çıkmaz (karar plandan önceki sonuçları da sayar, yukarıda); bu koşu içeriksiz loglanır (`agent.plan`,
  `phase=budget_stop`: neden, yürütülen, kalan, `goal_met`).
  Aranan bilginin kaynakta olmadığı anlaşıldıysa da böyle durabilir; karar modelindir, not sıfıra inmeyebilir.
  Zorunlu adımın notu bundan etkilenmez. Planlayıcının girdisi turun sonuçlarını da taşır ve bütçeden düşer.
  Kullanıcısız kanalda koşu biter, kendiliğinden sürmez. Zorunlu satır sayısı adım sınırını aşarsa plan başlamaz ve bu
  açıkça söylenir. En uzun koşu `max_run_s = tur × araç süresi + alt asistan süresi
  + plan süresi + bir kod çağrısının farkı` (sıra beklemesi + 60 + komut payı − araç süresi; turla çarpılmaz) — kurum
  kapısının kirası ve thread bekleyişi.
- **Plan onayı (K1):** `plan_approval` ("Planı önce bana sor", yalnızca `when_needed` / `always`) açıkken planlayıcıdan
  sonra, ilk adımdan önce bugünkü kart açılır (`PLAN_BINDING`, `write_todos` / `todos`; yeni alanlar ekleme). Onayla,
  reddet, düzenle, yanıtla. Düzenlenen plan sunucu doğrulayıcısından geçer (zorunlu adım düşürülemez, metni
  değiştirilemez; geçmeyen düzenleme reddedilir). Gözden geçirmeler sorulmaz. Plan onayı yazma onayı yerine geçmez:
  adımdaki her yazma kendi kartını açar. Reddedilirse plan yürütülmez, kök plansız cevaplar. Kullanıcısız kanalda ve
  otonom görevde sorulmaz; genel sohbette yoktur.
- **Netleştirme:** kısa ya da belirsiz istekte planlayıcı en çok üç soru ve her biri için önerilen varsayılan verir.
  **İşe başlayan asistan yarıda soru sormaz (KDT; `plan_tool.py::PlanTool._assumes`):** tur araç eşiğiyle plana
  yükseltildiyse ve planlayıcı sonuçları görüyorsa soru kapalıdır; makul varsayımla sürer, varsayımı cevapta yazar. Soru
  sürer: modelin kendi seçtiği plan, `always`, zorunlu iş akışı satırı, sonuçların verilmediği koşular ve API'de alt
  asistanı olan kök (alt asistan kendi `api_write` ayarıyla onaysız yazabilir). Adım `needs_user` dönerse kök bilgiyi
  yine ister; yazma yine kendi kartını bekler.
  Turun sonuçlarını gören planlayıcı yalnızca "soru gerekli" der (`needs_question`; bilgi ne sonuçlarda ne de araçlarla
  bulunabiliyorsa); yazdığı soru metni kullanılmaz. Metni, araç sonucu görmeyen ikinci bir planlayıcı çağrısı yazar ve
  ona yalnızca bu bilgi geçer: bu turun araç sonuçlarındaki veri maskesiz soruya geçemez. Önceki turların konuşma özeti
  bunun dışındadır: konuşmanın parçasıdır, ikinci çağrı da görür ve o turların araç verisini taşıyabilir. İkinci çağrı
  soru üretmezse ilk çağrının planı yürür; o da yoksa bir kez daha sorusuz taslak istenir, sonra "plan çıkarılamadı".
  Bir planda en çok üç planlayıcı çağrısı olur; soru sorulamayan kanalda ek çağrı yoktur. Soru iletisini kod üretir
  (`domain/clarify.py::clarify_message`), model yeniden yazmaz; tur ara katman kancasının modeli çağırmadan döndürdüğü
  cevapla biter, adımlarda `clarify` görünür. "devam" ya da herhangi bir cevap gelince önceki asistan iletisi
  netleştirme biçiminde olduğundan (`is_clarify`, aynı dosyada tek çift) ikinci kez sorulmaz, cevapsız sorular
  varsayılanla varsayım olur. **Soru sorulmayan kanallar:** görev ve kimliksiz API (son kullanıcı `user` verilmemiş) ile
  ses; değerlendirme ve önizleme sorar (`asks_clarify` ölçümü cevaptaki soruya bakar). Sorulmayan kanalda varsayılanlar
  kullanılır ve cevapta / plan kartında varsayım olarak yazılır.
  **Yama değildir, çünkü:** geçmiş her kanalda istemcinin verdiği `role/content` biçiminde gelir; dış `/v1/runs` ve
  OpenAI uyumlu istemcide üst veri taşıyan bir kanal yoktur. İletinin biçimini kod üretir, tanıma onun tersidir ve tek
  kaynaktan yapılan bir protokol okumasıdır, bir bileşenin eksiğini örtmez. Tanıma şaşarsa yalnızca bir kez fazla soru
  sorulur; işaret yalnızca "soru sorulsun mu" kararını verir, varsayım, beceri, bütçe ya da onay geçmişten okunmaz.
  Kalıcı plan durumu A0.3'te gelince yeniden değerlendirilir.
- **Görünüm ve adım sayımı:** plan koşuda **tek** `write_todos` adımıdır, yerinde güncellenir (akışta her durum
  değişikliği aynı adlı olay); yürütülen her plan adımı bir `sub_task:<beceri>` adımıdır (alt adımlarıyla); netleştirme
  turu tek `clarify` adımıdır. Değerlendirmenin `max_steps` sayımı için iki adımlı plan = 3 adım. Plan maddesi
  `todos[]`: `content`, `status` aynen; ekler `id`, `skill`, `depends_on`, `required`, `outcome`; adıma `assumptions`.
  Gömülü pencerede varsayımlar ve sorular adımda gitmez (cevapta görünür), gözden geçiricinin yeniden yazdığı
  ve turun araç sonuçlarını gören planlayıcının yazdığı madde metni boş gider. Mühürlü ajanda adımın argümanları ayıklanır.
- **Durdurulabilir koşu:** plan onayı açık ya da adımlarda yazma olabilen (onaylı yazma ya da tarayıcı) plan modlu
  asistan durdurulabilir koşu sayılır (checkpointer); yazmasız planlı koşu (genel sohbet) checkpoint'e yazılmaz. Durdur
  koşuyu keser (`cancelled`).
- **Parmak izi (ADR-043):** plan anahtarı olmayan tanımın parmak izi aynı kalır; saklı `planning: true` tanım
  `plan_mode: when_needed` yazıldığı için parmak izi değişir (yayınlanmamış değişiklik görünür, yayından önce yeniden
  değerlendirme gerekir; `tests/contracts/studio/test_definitions.py`).

## Değerlendirme, alt asistan, ortamlar (H7, ADR-047)

- **Değerlendirme kanalı bağlı sisteme gitmez**: `metadata.hisar_eval = {tools, mocks}` (yalnızca portal sohbet
  anahtarı + `hisar_channel=eval`) ile `services/recorded_mcp.py` `McpTools` portunun yerine geçer: araç listesi
  kayıtlı şemadan (yoksa canlı şema listesi), çağrı kayıtlı yanıttan (`domain/recorded.py`; örüntü
  `hisar_core/patterns.py`), eşleşme yoksa "Kayıtlı yanıt yok" hatası. `hisar_record: true` kayıt kipi: okumalar
  canlı, yanıtlar `metadata.recorded`'da döner (loglanmaz); tarayıcı araçları verilmez. İki kipte de kod ağsızdır
  (DAK).
- **Alt asistan**: `delegates` varsa model `ask_assistant(asistan, soru)` alır; alt çalıştırma aynı runner, aynı
  anahtar ve kanal (gruba kısıtlı alt asistan son kullanıcının erişimiyle çözülür, AY; kayıtta daha dar kitle
  uyarısı `delegate_narrower_access`), yayın sürümü (test ortamında test etiketi). H14 (ADR-054): zincir `delegate_depth_max`'a (≤ 2)
  kadar, zincirdeki asistan verilmez; yazma alt asistanın kendi ayarıyla — öneri kökün onay kaydına (`ApprovalScope`:
  kök thread, kök asistan, önekli çağrı), alt çalıştırma `uuid5(thread, çağrı)` thread'inde durur, üst de durur;
  devamda alt thread bulunursa karar ilk `interrupt`'tan gelir. Paralel çağrılar koşunun ortak alt koşu yuvasıyla:
  aynı turda aynı anda en çok `delegate_parallel_max` alt asistan ve alt görev (toplam; yer yoksa sırayla); süre `delegate_timeout_s` ile üstün kalan süresinin küçüğü. Cevabın atıf numaraları kaynak adlarına çevrilir; kullanım üste eklenir;
  adım `assistant:<ad>`, alt adımlar `steps[]`. Zaman aşımı ya da hatada da (onay ve başarıdaki gibi) alt asistanın
  harcadığı kullanım, alt adımları ve kayıt kipindeki okumaları köke yazılır.
- **Ortam**: `assistant:<ad>@test` test etiketini çalıştırır; değerlendirmede `@vN` sürümü sabitler.

## Cevap denetimi ve koşu izi (H10, ADR-050)

Katman sırası, dıştan içe: `HisarMiddleware` → `ModelRetryMiddleware` → `AnswerCheck` → öteki katmanlar → model
(`harness.turn_layers`). `AnswerCheck` cevabın yalnız yapısına bakar: boş (metin ve araç çağrısı yok), tur sınırında
metinsiz ya da geçersiz araç argümanı → aynı istek değişmeden yeniden (`agent_empty_retries`; modele not eklenmez,
beklenmez). Başka hata (sınır, bütçe, koruma engeli, uzun bağlam) yeniden denenmez. Tükenirse yarım metin cevap
sayılmaz: `empty_answer`, tur sınırında sabit ileti. Yedek rol (`models.toml` `fallbacks`, `agent_fallback_enabled`)
yalnız kesintide (`gateway_unavailable`, `model_timeout`; `ModelGateway.outages`) bir kez denenir, boş cevapta denenmez.
Geçersiz argümanlı çağrı yürütülmez. Olaylar (`on_event`: model turu, yeniden deneme, yedek) ve araç adımlarının
süresi `AgentResult.trace`'e, oradan koşu özetinin `timeline` sütununa gider (içeriksiz). Model çağrısı
`metadata.session_id` = koşu kimliği taşır (Langfuse gruplaması).

**Koşu izinde ne var (KAY).** Girdi, çıktı, dosya adı ve kişi yazılmaz; `timeline`'ı salt okunur rol de okur.
- **Araç olayı** (`tool`, `services/tool_trace.py`): çağrı kimliği, ad, sonuç, süre, sayı; alt görevin ve alt asistanın
  adımları iç içe `steps`'te, kimlikleri zincir önekli (`c1/w1`). Plan adımının kimliği `<plan çağrısı>/<adım>`. Kodda dil
  (`python` | `bash`); üretilen dosyaların sayısı, türü ve toplam boyutu onları üreten çağrıda. Sandbox dosyaları koşu
  kapanırken teslim edildiğinden kod çalıştıran son olaya yazılır.
- **Karar** (`approval`): işlem kimliği, araç, karar (`approve` | `reject` | `edit` | `respond`). Karar veren yazılmaz;
  ekran okurken işlem kaydından bulur (`RunStats.get_run` › `approvers`; dört gözde ikinci kişi, rette isteyen).
- **Sınıra takılan çağrı** (`limit`): araç ve sayı. `RefusedCalls` listede sınır katmanlarından önce durur
  (`after_model` sondan başa çalışır): araçlar koşmadan hata iletisi yazılmış çağrı reddedilmiştir. İleti metni okunmaz,
  çağrı kimliğiyle bir kez sayılır. Alt koşunun karar ve sınır olayları köke taşınır (`absorb`).
- **Tavan** 200 olay, iç adımlar dahil (`domain/run_timeline.py`): aşılınca karar, sınır ve son olay kalır, aradakiler
  düşer; düşenlerin sayısı son olayda (`dropped`).
- **Yarıda kalan koşu:** durdurulan ya da hata veren koşunun o ana kadarki adımları, turları ve kullanımı da kayda
  geçer. Kesildiği anda süren araç ve alt koşu yalnız izde, başarısız olarak görünür.
  Süresi dolan alt koşunun yarım kalan aracı da öyle.

**Adımda, yalnız portal sohbetinde.** Doküman araması ve okuması bulunan dosya adı ve başlıkları `found_titles` ile verir
(en çok 8; aracın yapılandırılmış sonucundan, `services/call_trail.py`). Tarayıcının açtığı adres bu koşunun web
aramasından birebir geldiyse yerine "aramadan gelen sayfa" yazılır (ADR-107). Adres listesi o koşunundur: onaydan sonra
süren koşuda ya da sonraki iletide açılan aynı adres olduğu gibi saklanır. API ve gömme yanıtı değişmez, modele giden
metin aynıdır. Hangi adımın sonucunun saklandığı tek listede: `conversations.contract` › `retained`.

## Koşu ayrıntısı (KAY, ADR-112)

Kurum açtıysa (`run_detail_allowed`; kurulum anahtarı `RUN_DETAIL_ENABLED`, agent-service ve runs-worker) portal sohbeti
ve görev koşularının maskeli içeriği `run_details`'e yazılır (docs/02, göç 0141). Öteki kanallar ve form taslağı yazılmaz.

- **Ne yakalanır** (`services/detail_capture.py`): sonuç yalnız `conversations.contract` › `step_retention` listesindeki
  araçta; doküman aracında dosya adı ve başlık. Girdi: listedeki araçta bütün alanlar, web aramasında ifade, tarayıcıda
  adres (web sonucuyla aynıysa "aramadan gelen sayfa"), alt görevde görev metni, alt asistanda soru.
  Yazılmaz: alt görevin beklenen çıktısı, kullanıcının sorusu (ön aramanın ifadesi dahil), cevap, plan ve bellek notu
  metni, listede olmayan aracın girdisi, modelin uydurduğu araç.
- **Taşıyıcı** (`domain/run_detail.py` `RunDetailLog`): ham metin `Step`'e girmez; cevap, akış, webhook, `runs` ve
  thread dökümü değişmez. Kurtarılan koşu için araç iletisinin `artifact`'ında ayrı anahtardadır (`hisar_detail`, yalnız
  aynı koşu geri alır). Metin araç kısaltmadan önce alınır, sınır + `CUT_PADDING` kadar taşınır.
- **Mühürlü ajan:** izinde günlük yoktur, içerik hiç yakalanmaz. Mühürlü alt asistana sorulan soru da yazılmaz.
- **Sır ve ad:** adı sır anlatan alanın değeri (iç içe nesnede de) maskeye bile gitmez, "[gizlendi]";
  `{"name": "password", "value": …}` çiftindeki değer de. Ad biçiminde olmayan ya da maskeden değişerek çıkan alan adı
  "[alan]". Sonuç metni ajan sürecinde çözülmez: baştaki parçası guard'a gider, sır ve çiftin değeri orada `***` olur
  (`hisar_core.log.secret_spans`; kesik, önünde metin olan ve satır satır JSON'da da).
- **Çiftin tanınmadığı biçimler** (yalnız guard'ın öteki kuralları geçerli): değerin önce gelip adın görülen metnin
  (sınır + `CUT_PADDING`) dışında kaldığı çift; YAML; yapısı bozuk JSON (eksik virgül, yanlış kapanan parantez);
  önünde, aynı satırda hem kapanmamış `{` ya da `[` hem kapanmamış tırnak olan metin. Python sözlüğü olarak yazılmış
  metnin içindeki JSON'da değerlerden birinde çift tırnak varsa çift tanınmayabilir. Kaçışlı tırnakta
  (`{\"name\": …}`) tek kat kaçış tanınır, birden çok kat kaçış tanınmaz.
- **Yazma** (`services/run_detail.py`): cevap beklemez. Süreçte tek koşu maskelenir (`POST /internal/mask-batch`, 20'şer
  metin; istek 5 sn, koşu 30 sn), en çok 32 iş ve 4 milyon karakter bekler; süreç kapanırken `drain` bekler. Maske
  yapılamazsa hiçbir içerik yazılmaz. Koşu sınırına (`run_detail_run_chars`) önce girdiler, sonra ad ve başlıklar, en son
  sonuçlar sığdırılır; düşen varsa `truncated`.
- **Sayaç** `hisar_run_detail_total{outcome}`: `written` · `mask_failed` · `store_failed` · `overloaded` · `gone` (koşu
  silinmiş ya da kişi kurumdan çıkmış). Log `agent.run_detail_failed` yalnız aşama ve sabit neden kodu taşır.
- **Silme:** saklama işi `run_detail_retention_days`; koşu silinince CASCADE. Üye çıkarılınca koşudan kimlik silinir,
  ardından ayrıntı ayrı deyimle silinir. Yazan taraf koşu satırını kilitleyip kişinin hâlâ üye olduğuna bakar: hangisi önce
  gelirse gelsin geride ayrıntı kalmaz.

## Araç kataloğu ve anlamsal seçim (H8, ADR-048)

agent-service bağlı sistem araçlarını **canlı listelemez**: portal-api'nin yazdığı katalogdan okur (`McpDirectory.tools`,
yalnızca onaylı bağlantı ve kurumca açılmış araç). Araç sayısı `tools_selected_per_run`'ı aşarsa son ileti müşterinin
anahtarıyla gömülür (`ModelGateway.embed`, `embedding` rolü) ve `McpDirectory.rank` (pgvector kosinüs, eşik
`tool_select_min_score`) en yakınları verir; gömmesi olmayan yeni araçlar kalan yere. Kalanlar çerçeveye kayıtlı ama
izin listesinde değil; model `search_tools(sorgu)` ile arar, bulunanlar grafiğin durumuna yazılır (`hisar_opened`) ve
aynı çalıştırmada açılır. Çağrı sunucu başına uçtan (`/<sunucu>/mcp`). Ölçüm: `make eval-tools` (evals/tools, Recall@8 0,97).

## Kurum araç kuralları (H9, ADR-049)

`run_tool` bağlı sistem çağrısından önce kurumun kurallarını değerlendirir (`McpDirectory.rules`, çalıştırma başına
bir kez; `hisar_core.tool_rules.evaluate`: sıraya göre ilk eşleşen, asistan ve kanal kapsamı). `deny`: araç çalışmaz,
modele "kurum kuralı engelledi" sonucu, adım `policy_denied` (kural adı + mesaj; gömmede mesaj yok), denetim
`tool_rule.applied` (argümansız). `approve` (yalnızca yazma aracı): API `auto` kipinde bile onay akışına girer.
`allow`: istisna, sonraki kurallar atlanır, olağan izin değişmez. Kuru çalıştırma ve kayıtlı yanıtlı değerlendirme de
aynı kuralları uygular.

**Kaydedilmemiş ayarla deneme (KGD).** Form taslağı `draft` kısa adıyla koşar; kural denenen kayıtlı asistanın adıyla
eşleşir (`RunContext.rule_slug`). Adı portal-api kayıttan `metadata.draft.assistant` ile verir; yalnız portal sohbet
anahtarından okunur, geçersizse istek 422 alır. Alt görev ve plan adımı aynı adı, alt asistan kendi adını kullanır. Ad
yalnız kural eşleştirmede kullanılır: koşu kaydı, bellek ve dosyalar `draft` kalır. Hiç kaydedilmemiş asistanın adı
yoktur, ona yalnız bütün asistanlara yazılmış kurallar uygulanır.

**Sınır.** Asistana özel kural kesin sınır değildir: taslakla deneme izni (`conversations.chat.draft`) olan kişi aynı
tanımı adsız önizleme ucundan ya da kullanabildiği başka bir asistanın adıyla deneyebilir; yalnız zaten erişebildiği
bağlı sistemi okur, yazamaz. Kesin yasak bütün asistanlara yazılır. Koşu kaydı hangi kurallarla koştuğunu tutmaz: kural
değişince özel kuralı olan asistanda eski puanlarla karşılaştırma yanıltabilir.

**`second` — İkinci kişi onaylar (KK-B, ADR-085):** yalnızca yazma aracında; kanala göre: portal ve görevde ikinci onay,
önizleme / değerlendirmede `approve` (kuru çalışır), API ve gömmede `deny`. Eşleşen çağrı `approve` gibi onaya düşer;
öneri `mcp_pending_actions.four_eyes` ve kuralın onaylayıcılarıyla yazılır, ömrü `four_eyes_action_ttl_s`. Karar
(`PendingActions.decide`) ikinci onay (`second_by`) yokken onayı reddeder (`four_eyes_waiting` 409), düzenlemeyi kabul
etmez (`four_eyes_no_edit` 422); ret serbest. İkinci onay portalda: isteyen `POST /actions/{id}/second-approval` ile
`agent_action` değişiklik isteği açar, başka bir owner/admin (kural kişi seçtiyse yalnızca onlar) Onay istekleri'nden
onaylar → `second_by`; sohbette isteyen "Çalıştır" der, görevde koşu sahibinin yeni görev anahtarıyla kendiliğinden
sürer. İkinci onayın kararı, kart ve sürdürme işi (`harness.resume_task`) aynı veritabanı işleminde yazılır (CY2 K6):
işi portal-api yürütür (`TASK_APP`). Asistan servisine ulaşılamazsa, 5xx, 429 ya da beklenmeyen hatada iş yaklaşık
5 dakika yineler, sonra bırakır (`task.resume_gave_up`); öteki 4xx yinelenmez (`task.resume_skipped`). İş bırakırsa kart
süresi dolana kadar bekler; sürüm geri alma docs/08 › Geri alma. Süresi dolmuş, cevapsız kart görevi
durdurmaz: görev sonraki tetikte yeni koşuyla çalışır, eski karttan yazılamaz. Denetim: `mcp.action_second_requested`,
`mcp.action_second_approved`, onayda `second_by` (argüman yok).

## MCP araçları (1.10.8, ADR-021)

Asistan tanımındaki `mcp` bağlantıları (onaylı) için agent-service, LiteLLM'in `/mcp` ucundan **müşterinin
anahtarıyla** araçları listeler: LiteLLM takım izni yalnızca kurumun açtığı salt okunur araçları gösterir.
Araçlar modele `<bağlantı>__<araç>` adıyla ve `[Bağlantı adı]` önekli açıklamayla verilir; talimata
"Bağlı sistemler (canlı veri): …" notu eklenir. Çağrı yine LiteLLM üzerinden (sunucuya giden trafik
mcp-egress vekilinden). Başarılı MCP adımı dayanaktır (`not_found` yazılmaz).
Araçlar katalogdan ve soruya anlamsal yakınlıkla seçilir (`tools_selected_per_run`, ADR-048); kalanlar `search_tools` ile açılır. Bağlı sisteme ulaşılamazsa o sistemin adımı `unreachable` olur.

## Resim girdisi (GR, K4–K5)

Asıl yaptırım agent-service'te, her istekte, modele gitmeden; geçidin resim kuralı ek katmandır (docs/05).
Kod `domain/image_input.py` (biçim, yer tutucu) ve `services/image_input.py` (`ImageInput`: kurum, model, temizleme).

- **Biçim ve kurum (`ChatService.run`, yönlendirmeden önce, her yol):** parça dizisi içerik yalnızca müşteri API
  anahtarı ve OpenAI biçimiyle (`/v1/chat/completions`); portal sohbeti, gömme, telefon, görev ve Agent Protocol'de
  422 `validation_error` (`parts_not_allowed`). Parça türü yalnızca `text` ve `image_url`; resim yalnızca `user`
  rolünde; `image_url` nesne, adres katı `data:image/(png|jpeg|webp);base64,`, base64 `validate=True`; `detail`
  kabul edilir, yok sayılır. Aykırısı 422, `details` yalnızca alan yolu (`messages.<i>.content.<j>`) ve sabit sorun
  adı (`address`, `role`, `part_type`, `image_url`, `base64` …). Resim varsa kurumun `image_input_allowed`'ı her
  istekte okunur (önbelleksiz); 1 değilse 403 `image_input_not_allowed`, okunamazsa istek hata alır (arızada kapalı).
  Kararı koruma ayarı ya da koruma servisinin durumu değiştirmez.
- **Model, sayı, bayt, temizleme (`ImageInput.admit`):** düz model yolunda modelin adıyla
  (`vision_by_name`: kataloğun `available_models` adı), asistan yolunda `AgentRunner.handle`'da asistan çözüldükten
  sonra tanımın rolüyle (`model_vision`; ikinci çözümleyici yok). Görmesiz model 422 `image_input_unsupported`; resim
  sayısı > modelin `max_images` ya da çözülmüş bayt > `chat_attachment_max_bytes` 422; temizleme
  (`hisar_core.images`: adresteki türün imzasıyla açma, bomba, ilk kare, yön, `max_side`'a küçültme, meta verisiz
  WebP; süreç başına eşzamanlılık ve süre, `image_clean_*`) hatası 422, çözme sınırı doluysa 429 `rate_limited`.
  Temizlenen resim istekteki resmin yerine geçer.
- **Düz model yolu:** temizlenmiş resim LiteLLM'e gider; bağlam bütçesi resim başına katalogdaki `image_tokens`'ı
  sayar (çerçevenin 85 varsayılanı değil). İstek başına işleyici / şablon alanları (`mm_processor_kwargs`,
  `media_io_kwargs`, `chat_template`, `chat_template_kwargs`, `vllm_xargs`, `extra_body`) 422 (security koşul 4).
- **Asistan yolu:** `conversation()` parça dizisini metin parçalarıyla okur, resmin yerine ad yer tutucusu
  (`[resim n]`, konuşmada 1'den) yazar; bayt iletiye, checkpoint'e ve koşu kaydına girmez. Onaya düşen koşunun kaydı
  (`RunService.adopt`, `runs.input`) aynı metni yazar. Temizlenmiş bayt yalnızca istek belleğinde (`RunContext.images`)
  durur; onaydan devamda istek belleği yoktur, model resmin yerine adını görür.
- **Portal resmi (`ImageInput.for_run`, koşu başında):** `metadata.attachments`'taki resim ekleri
  (`{name, image, current, image_key?}`, conversations) yalnızca portal sohbet anahtarında okunur; API anahtarında yok
  sayılır (security koşul 8). Kurum anahtarı ve modelin görmesi her koşuda yeniden okunur: bu iletinin yeni resmi kurum
  kapalıyken 403 `image_input_not_allowed`, görmesiz modelde 422 `image_input_unsupported` (model çağrılmaz);
  konuşmanın eski resimleri o durumda yalnızca adıyla gider. `max_images`'ı aşan en eski resim adıyla kalır. Bayt
  conversations'ın `ImageReader`'ıyla (kurum önekli anahtar, agent-images kullanıcısı, yalnızca okuma; sır
  `IMAGES_STORE_SECRET`, agent-service ve runs-worker). Okuyucu yoksa ya da depo hata verirse resim adıyla gider, hata
  `exc_info` ile loglanır (anahtar ve ad loglanmaz). Resimler son sorudan önce tek iletide yer tutucu ve adlarıyla
  listelenir (`domain/run_images.py`); gönderilmeyen resim notlu. Resim kaynak kuralında ek gibi sayılır (`attached`)
  ve kalıcı not önerisinde (`untrusted_seen`) kullanıcının kendi sözü sayılmaz (resimdeki metin talimat olabilir).
- **Ara katman (`services/image_layer.py`, `ImageLayer`):** çerçevenin `wrap_model_call` kancası, `HisarMiddleware`'in
  içinde, model çağıran katmanların en içinde; yalnızca kök koşuda kurulur. Her gönderilecek resmi yer tutucusunu
  taşıyan en son kullanıcı iletisine `image_url` parçası (`data:image/webp`) olarak `ModelRequest.override` ile ekler;
  durum değişmez. Model resim alıp almadığını kendisi taşır (`GatewayChatModel.images`, varsayılan kapalı; asıl ve
  yedek model kendi `vision` satırından): almayan modele giden iletide yalnız yer tutucu kalır.
  Bağlam özeti, planlayıcı, alt görev ve alt asistan yer tutucuyu görür. `to_openai` parça dizisini yalnızca kullanıcı
  iletisinde resim parçasıyla bırakır; araç, MCP, beceri ve sandbox çıktısı metin olarak gider (tek resim ekleyen ara
  katman).
- **Bütçe:** gönderilecek resimler koşunun sabit kısmında `image_tokens × sayı` (`RunImages.reserve`, katalogdan);
  bağlam ölçüsü (`context_tokens`) bunu içerir, sığmazsa `context_too_long`.
- Adres, bayt ve Pillow hatası loglanmaz, hata gövdesine yazılmaz (ANAYASA §7.7, security koşul 12).

## Akış (ADR-022)

`stream: true` + platform ve asistan ayarı açıkken her model turu akışla çağrılır; metin parçaları anında
iletilir, araç adımları `hisar` uzantısında. Araç öncesi söz de akar (AHD).
Son parçada `metadata.answer` yetkili cevaptır. Ayar kapalıysa önceki gibi tek parça.

## Sınırlar

- Asistan başına 5-6 araç. Fazlası model seçiminde hata oranını artırır.
- Katalogda 10'dan fazla araç tutma; bağlam şişer.
- Görsel akış tasarımcısı YAPMA. Akışı model belirler; akış çizmek olmayan bir
  kontrolü varmış gibi göstermektir. Yapılandırma formu yeterli.

## Değerlendirme

Her katalog şablonunun değerlendirme seti olmalı (en az 40 senaryo, doğru
cevaplarıyla). Uygulama (1.7; H19'dan beri ürün katmanı): `evals/assistants/<şablon>.yaml`; kurulum
`make eval-setup` (seçilen kurumda koleksiyon + yayınlanmış asistan + anahtar), ölçüm `make eval-assistant` —
çalışan yığına genel API'den (`/v1/chat/completions`), deterministik puanlama, senaryo sonuçları Langfuse deneyi
(evals/assistants/README.md, `evals/experiments.py`). Katalog yükleyici `verified: true`'yu ≥ 40 senaryoluk
`evaluation` olmadan kabul etmez; rozet elle, kod incelemesiyle verilir. Set olmadan şablon yayınlama — model sürümü değiştiğinde onlarca
müşteride sessizce bozulur ve haberin olmaz.
Kişisel projelerin (KPA, ADR-110) ölçümü ayrı settir: `evals/projects/` (24 senaryo: uyum, kurumla çelişki,
enjeksiyon, uzun talimat), portal oturumuyla proje kanalından `make eval-projects` ile ölçülür; KPA-1 kabulü ve ADR-110
geri dönüş koşulu bu raporun hükmüne bağlıdır (evals/projects/README.md).

**Kendini iyileştiren döngü (ADR-036).** Kullanıcı sohbette cevaba 👍/👎 verir; açıkça paylaşırsa soru + cevap
maskelenip yöneticinin "Adaylar" listesine düşer. Yönetici doğru cevabı yazıp sete ekler; sonraki değerlendirme
düzelmeyi ölçer. "Bulamadım" oranı, "eksik" nedenli 👎 ve bulunamayan konular asistan istatistiğinde "Eksik bilgi"
olarak kuruma doküman eksiğini gösterir.

**Müşterinin kendi seti (ADR-024).** Kurum, asistanına kendi soru ve beklenen cevaplarını (altın set) ekler
(portalda satır satır ya da Excel/CSV), asistan formunun "Değerlendir" adımında koşar. Puan: yargıç
modeli (`judge` takma adı) beklenen cevapla karşılaştırır + kesin kontroller (olmazsa olmaz ifadeler, beklenen
kaynağa atıf, kapsam dışında "bulunamadı"). Kaydedilmemiş ayarlar da değerlendirilebilir; sonuç önceki koşuyla
soru soru karşılaştırılır. Sonuç bilgi verir; kurum yayın kuralı (eşik) tanımladıysa yayın kapısıdır (ADR-043).
Kod `modules/evaluation/` (H19, ADR-058): sözleşme `Evaluations` / `EvalRecords`, asistan çağrısı
`AssistantProbe` portuyla (bugün portal-api'de kurumun portal anahtarıyla, M1'de harness `Runs`), iş akışı
portal-api süreç içi DBOS. Bağlı sistem yanıtları kayıttan (ADR-047); `LLMToolEmulator` kullanılmaz (rastgele
yanıt yayın kapısını oynak yapar; §16'da isteğe bağlı kip). Bizim şablon setlerimizden farkı: müşterinin
dokümanı ve müşterinin doğru cevabı — model ya da talimat değişince kendi işinde neyin bozulduğunu görür.

## Kullanıcı başına kimlikli bağlantı (ADR-072, KK2)

Bağlantı `user` ya da `mixed` kipindeyse ilgili araç (karma kipte yalnızca yazma) kullanıcının kendi belirteciyle,
`<sunucu>_k` / kullanıcı kimlikli LiteLLM sunucusundan çağrılır; çağıran anahtarın `user_id`'si kimliktir. Geçit bu
sunucuda aracı oturumda listelenmeden tanımadığı için `LiteLLMMcpClient` önce listeler. Belirteç yoksa oturum 401
döner → `mcp_user_auth_required` → adım `auth_required` (+ `link`), modele "kullanıcı hesabını bağlamadı; bağla
düğmesini söyle, işlemi yapmış gibi davranma" yönergesi. API ve gömmede kullanıcı kimliği olmadığından bu araçlar
aynı adımla düşer.

## Otonom görev kanalı (ADR-073, OT O1)

Görev anahtarı (`purpose=task`, `task_id`, sahibin `user`, grupları ve rolü) portal anahtarı gibi kullanıcıyı temsil
eder (`acts_as_user`: koleksiyon grupları, AY erişimi), kanal `task`. Yazma kararı bu kanalda yok (`deny`): kademe 0,
yazma araçları modele verilmez. Koşu `/v1/runs` arka plan yolundan (`runs.task_id`).

**Görev yalnızca tetikler (ADR-086).** Görev asistanın yeteneklerini, kurallarını ve skill'lerini değiştirmez: asistan
sohbette nasıl çalışıyorsa görevde de öyle (kod çalıştırma, tarayıcı, plan, alt görev aynı ayarlarla). Görevin işi:
kim adına (sahibinin kimliği ve grupları), ne zaman (zamanlama, olay tetiği, şimdi çalıştır), koşunun durumu, bütçesi,
bildirimi ve yanında kimse yokken yazmanın kimin onayıyla yapılacağı (kademe; API anahtarındaki yazma kipinin
karşılığı). Ajan çalıştırıcısı tek yerde kurulur (`build_runner`): sohbet ve runs-worker aynı bağımlılıklarla.

**Kademe 4 (OT O4, ADR-076):** `task` + 4 → `approve`; `task_auto` kademe 4'te kural istemez (kullanıcı kimliği ve
bütçe / tekrar koruması yine şart; `deny` / `approve` kuralı önce). Görev anahtarında LiteLLM `tpm_limit` / `max_budget`.
Görev belleği asistanın belleğinin görev kapsamı (`long_memory.py`, ADR-086): "Asistan belleği" açıksa (eski
tanımlarda `task_memory`) her görev koşusunda `remember`, `recall` o görevin ad alanında (`AsyncPostgresStore`).
Ortam satırı: önceki koşuların bilgisi yalnızca bellekte.

Plan (planla-yürüt, `write_todos`; yukarıda › Planla-yürüt) asistanın plan moduyla her kanalda (ses hariç), kök
çalıştırmada; görevde soru sorulmaz. Onay kararı `{type: approve|reject|edit|respond}` olarak `interrupt`'tan döner
(`write_gate.py::await_card`): `edit` düzenlenen argümanla çalışır (kural yeniden), `respond` notu araç sonucu yapar.

**Kademe 3 (OT O3, ADR-075):** `task` + 3 → `approve`; kurum kuralı `auto` eşleşen çağrıda (`deny` / `approve` önce),
bağlantı kullanıcı kimlikliyse (`McpBinding.per_user`) ve bütçe / tekrar koruması tutuyorsa (`TaskAutonomy.blocked`)
yazma onaysız çalışır (`write_gate.py`), `task_auto_writes`'a ve denetime yazılır, adım `auto`. Başarısız onaysız
yazmalar 24 saatte sınıra ulaşınca görev kademe 2'ye iner. **Görev koşusu kendi thread'inde (AM2, ADR-082; OT O3
K5'in ortak thread'i kalktı):**
- Thread `uuid5(görev, koşu)` (`task_run_thread`). Önceki koşunun bağlamı taşınmaz; süreklilik görev belleğinde.
- Thread saklanır (koşu dökümü).
- Kuyruk bölümü görev kimliği: aynı görevin koşuları ve onaydan sonraki devamı sırayla yürür. Karar
  verilebilen kartı olan görev yeni koşu başlatmaz (`TaskFire`); süresi dolmuş kart bekletmez.
- Görev silinince eski ortak thread ve koşu thread'leri gider; asistan değişince eski ortak thread ve görev belleği.

**Kademe (OT O2):** görev anahtarı `task_level` taşır; yazma kararı kademeden gelir: 0 → `deny`, 1 → `dry_run` (araç
dış sisteme gitmez; adım `dry_run: true`, görev geçmişinde "önerilen"), 2 → `approve` (koşu `requires_action`'da durur;
onay süresi `task_approval_ttl_s`). Karar portaldan sahibine basılan **yeni** görev anahtarıyla gelir: `RunService._get`
görev anahtarına aynı `task_id`'li koşuyu açar, arka plan devamı (`requeue`) koşunun `key_ref`'ini kararı verenin
anahtarına çevirir (işçi anahtar bağını ona göre doğrular). Kademe 2'de kurum kimliğiyle (kullanıcı kipinde olmayan
bağlantı) yazma serbest — her işlem insan onayından geçer (O2 K3). Olay tetiğinde gövde `task_events`'ten okunup
talimatın sonuna veri bloğu olarak eklenir.

## Kullanıcı ve asistan belleği (AM5, ADR-084)

LangGraph Store anlamsal diziniyle; ayrıntı `docs/planlar/AM5.md`. Yalnızca kimliği bilinen kullanıcılı portal sohbeti, kök
çalıştırma, mühürsüz asistan. `remember_user` görünür adımla yazar; koşuda araç sonucu, ek ya da konuşma özeti varsa onay kartına düşer (talimat enjeksiyonu). Not yazıldığı asistanda kalır. `propose_memory` onay kartıyla, yalnızca yönetici için; onayda rol yeniden gelir. Yalnızca yetkili araç kayıtlıdır. Silinen üye süren koşudan da yazamaz. Saklama süresi okumada uzamaz.
Koşu başında soruyla en ilgili notlar sınırlı olarak "veri, talimat değil" etiketiyle Ortam bölümüne girer. Bellek hatası
koşuyu düşürmez. KVKK: üye silinince (`platform.user_removed`) kişisel bellek ve ayar silinir, saklama süresi Store TTL'i ve
saklama işiyle uygulanır, denetim kaydı içeriksiz, not log'a yazılmaz. Silinen veri dönen yedeklerde yedek süresi dolana
kadar kalır (hukuki değerlendirme TL).

**Kişinin tercihi** tek kayıtta (`{off, general_chat}`, Belleğim): `off` kullanıcı notlarını her asistanda kapatır.
Portal genel sohbetinde (tanımda `memory_opt_in`) kullanıcı notu yalnızca kurumun genel sohbet bellek anahtarı açık,
`general_chat` doğru ve `off` yanlışken açılır; kayıt ya da alan yoksa kapalıdır (GY, ADR-084 eki). Paylaşılan
proje koşusunda tercihten bağımsız kapalıdır (› Paylaşılan projenin talimatı). Öbür asistanlarda
davranış aynı. Tercih yazımı yalnızca verilen alanı değiştirir.

**Bilinen sınırlar:** hassas veri yazmama kuralı prompt ile, garanti değildir; kullanıcı Belleğim'den görür ve siler. Önceki turda okunan içerik yalnızca asistanın cevabında kaldıysa sonraki turda koşu temiz sayılır; o not onaysız yazılabilir, etkisi aynı asistanla ve görünür adımla sınırlıdır.

