# CY — Çöken arka plan koşusu dış sisteme aynı kaydı ikinci kez yazmasın

**Durum: sürüm 2 (2026-12-26), TL onayı 2026-12-26 "Evet devam et kodu yaz bitir", tasarım kapısı bekliyor.** Sürüm 2'nin eklediği: karar yalnız kendi kartına uygulanır (security B1) ve üç görüşün notları; kayıt `docs/denetim/2026-12-26-cy.md` §2–§4. Dal `claude/cift-yazma` (main 2c742dc3). Göç 0133 (var olan tabloya tek sütun), yeni bağımlılık yok, ANAYASA değişikliği yok; ADR-046 eki sonda.

## Sayfa 1 — TL için

- **Sorun 1 — çift kayıt:** Arka planda çalışan asistan dış sisteme "kayıt aç" dedikten hemen sonra süreç kapanırsa (çökme, sunucu güncellemesi), iş yeniden başlarken aynı kaydı bir daha açıyor. Tek onayla iki talep, iki ödeme oluşabilir.
- **Sorun 2 — onaysız kayıt:** Birinci işlemi onayladın, yapıldı, asistan ikinci bir işlem için onay kartı açtı. Tam o anda süreç kapanırsa birinci onay ikinci karta da uygulanıyor; ikinci işlem sana sorulmadan yapılıyor. İkisini de denedik, ikisi de bugün oluyor.
- **TL isteği:** ARC'taki C2 bulgusunun kapatılması ("Okey yaz"); Sorun 2 aynı işe girdi ("Evet devam et kodu yaz bitir").
- **Ne yapıyoruz:** Dış sisteme gitmeden hemen önce kalıcı "başladı" işareti koyuyoruz. İş yeniden başladığında işaret var ama sonuç yoksa çağrı tekrarlanmıyor. Onay da yalnız ait olduğu karta uygulanıyor.
- **Kullanıcı ne görür:** Normalde hiçbir fark yok. Yarım kalan işlemde cevapta şu söylenir: "İşlem sırasında kesinti oldu, sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol et." Kesinti çağrı çıkmadan hemen önce olduysa da aynı söz söylenir; ikisini ayırt edemeyiz. Kesinti sırasında bekleyen bir kart varsa aynı kart, aynı son kullanma saatiyle yeniden gelir.
- **Kabul 1:** Çağrıdan sonra kesilip kurtarılan koşu, onaylı ve otomatik yazmada, alt asistan ve plan adımında dahil, dış sisteme toplam bir kez gider.
- **Kabul 2:** Bu durumda "yapıldı" ya da "yapılmadı" denmez, yukarıdaki uyarı verilir.
- **Kabul 3:** Sonucu kaydedilmiş yazmada uyarı çıkmaz. Aynı bilgiyle bilerek istenen ikinci yazma ve kesin hatadan sonraki yeniden deneme çalışır.
- **Kabul 4:** İşlemin içeriği ne loglanır ne yeni bir yerde saklanır.
- **Kabul 5:** Kurtarılan koşuda hiçbir onay, düzenleme, ret ya da not başka karta uygulanmaz (işlem, plan, bellek). Bekleyen kart kullanıcıya yeniden gösterilir; o onaylamadan işlem yapılmaz.
- **Riskli alanlar:** güvenlik ve yetki (yazma onayı, `security` bakar), veri (göç), dış API (biçim değişmez, davranış notu).
- **Kapsam dışı:** otonom görevlerin onaysız yazması, e-posta tekrarı, dış sisteme tekil işlem numarası; ayrı iş olarak B2 (otomatik liste yalnız araç adını tutuyor) ve açık araç listesinde sürüm denetiminin olmaması.
- **Karar 1 (TL):** Sonucu bilinmeyen otomatik yazmayı asistan aynı işte yeniden denerse o araç için onay istenir. Yalnız otomatik yazma kullanan müşteri bu nadir durumda onay isteği alır.
- **Karar 2 (TL):** Kesinti yokken dış sistemin geç cevap vermesi ayrı iştir. Açık soru yok.
- **Adım → sahip:** hepsi `agent-engineer`; dış API notunu `public-api-engineer` onaylar. **Risk:** orta; her onayın geçtiği yola dokunuluyor, var olan onay testlerinin tamamı bekçidir.

## Teknik ek

### Bugün (ölçüldü, 2c742dc3)

Deneme depo dışında, `test_stale_approval.py` dünyasıyla koşuldu (gerçek grafik ve ara katmanlar; sahte model, araç ve onay deposu; bellek içi checkpointer; düşme `CancelledError` ile).

| Durum | Dış çağrı | Çağrı kimliği |
|---|---|---|
| Onaylı, kök | **2** | aynı |
| Onaylı, alt asistan | **2** | aynı |
| API otomatik, kök ve alt asistan | **2** | aynı (`w1`; alt asistanda önek `d1/` de aynı) |
| Otomatik, paralel iki çağrı, biri bitmişken düşme | biten 1, yarım kalan **2** | aynı |
| Otomatik, checkpoint yazımı düşmeden önce yetişmedi | **2** | **farklı** (`w1` → `w2`, model yeniden çağrıldı) |
| Sonuncusu, `durability="sync"` ile | 2 | aynı (`w1`) |

- **Son iki satır önemli:** LangGraph 1.2.12'nin varsayılanı `durability="async"` (`pregel/main.py`: "persisted asynchronously while the next step executes"). Araç, modelin turu checkpoint'e girmeden başlayabilir; düşünce model yeniden çağrılır, yeni kimlik gelir ve kimliğe bağlı işaret tutmaz. Depoda `durability` hiç verilmiyor. Alt asistanda da aynı kayıp görüldü, `sync` ile kapandı.
- **Kurtarma sık olabilir:** `run_background` en çok 3 kez kurtarılır (`RECOVERY_MAX`); `runs-worker` için `stop_grace_period` tanımlı değil, dağıtımda süren çağrı da kesilebilir.
- **Onaylı yol:** `mcp_pending_actions` satırı (kiracı, thread, çağrı kimliği) ile tekil (göç 0035). `decide` kararı çağrıdan önce yazar; kurtarmada `again=True` aynı kararı yeniden kabul eder, `WriteGate` çağrıyı yineler. `_stale` / `OUTCOME_UNKNOWN` yalnız araç da değiştiyse devreye girer ve metni "Araç değişti ve…" diye başlar.
- **Otomatik yol:** `record_auto` çağrıdan **önce** satır yazar ama thread ve çağrı kimliği koymaz; kurtarmada ikinci satır açılır.
- **`task_auto_writes`:** otonom görevin bütçe ve benzerlik kaydı. Göreve yabancı anahtarlı, tekrar ölçütü argüman özeti; aynı girdili ikinci meşru yazmayı durdurur. Burada kullanılamaz.
- **Tarayıcının yazan araçları** `WriteGate`'in aynı yolundan geçer. Bellek (`_card_approval`) ve plan onayı (`plan_graph.py`) dış sisteme gitmez, ayrı yoldan döner.
- **Yedek çağrı kimliği:** `gateway_model.py::from_openai`, model kimlik vermezse `call_<sıra>` koyar; her turda yinelenir.
- **Portal sohbeti ve senkron `/v1/runs`:** otomatik kurtarma yok. Onaydan sonra çökerse kart yeniden onaylanamaz: portalda 409 `mcp_action_decided`; `/v1/runs`'ta 409 `run_not_waiting`, koşu sonra `interrupted` olur. İkinci çağrı gitmez. Kullanıcı işi baştan isterse yeni kart açılır; bu onun kararıdır. Değiştirilmez.

### Karar eşleşmesi (ölçüldü)

`run_graph.py::invoke` kararı `Command(resume=<karar>)` ile, hangi kesinti beklerse ona verir. Aynı dünyada düzeltmenin denemesiyle birlikte (dış çağrı sayısı, w1 kararıyla kurtarma):

| w1'den sonra bekleyen | Bugün | Kesinti kimliğiyle |
|---|---|---|
| İkinci yazma: kök, alt asistan; onay ve düzenle | 1 → **2** (düzenlede w1'in argümanıyla) | 1 → 1, aynı kart döner; onaylanınca 2 |
| Plan kartından sonra adımın yazması | 0 → **1** | 0 → 0, aynı kart |
| Bir plan adımının yazmasından sonra ötekinin yazması | 1 → **2** | 1 → 1, aynı kart |
| Yazmadan sonra plan kartı | plan onaysız başlar | aynı plan kartı döner |
| Karar yok, ilk kart açıkken düşme | kart kaybolur, koşu `empty_answer` ile düşer | aynı kart döner |

- **Yalnız "eşleşmezse verme" yetmez.** Düz karar kökün checkpoint'ine genel devam değeri olarak yazılır; alt asistanın sonraki kesintisi onu oradan alır. Eşleşme denetimi olup karar düz verilince alt asistanda çağrı yine 1 → 2 oldu. Kimlikli karar bu genel değeri yazmaz.
- **`r.recovered` yeterli işaret değil:** son checkpoint'i yazan koşuya bakar. Kararı yeni koşu kimliğiyle süren thread'de ilk süper adım bitmeden düşülürse kurtarma olduğu hâlde yanlış çıkar. Ölçüt `ctx.recovering`.
- **Normal yol ve portal güvenli, aynı koddan geçer:** `decide` işlemin sahibini, `pending` durumunu ve süresini sınar; kartın thread'i satırdan gelir; bir koşuda tek kart açılır; portalda otomatik kurtarma yok. Yine de aynı eşleşme onlarda da uygulanır, ikinci yol kalmaz.
- Deneme kopyasında harness testlerinin tamamı geçti (2299).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Çağrıdan önce kalıcı işaret | (a) `mcp_pending_actions`'a `started_at`; (b) göçsüz: kurtarmada "karar zaten yazılmış" = başlamış; (c) `task_auto_writes`; (d) yeni tablo; (e) çağrıyı ayrı DBOS adımı ya da LangGraph `task` yapmak | **(a).** İki yolun da satırı zaten burada; thread + çağrı tekilliği hazır. (b) karardan çağrıya kadarki her kesintide gereksiz uyarı verir ve `recovering` bayrağına dayanır, tek seferlik kilit sağlamaz. (c) yukarıda. (d) ikinci kopya. (e) adım sonucu da çağrıdan sonra yazılır, aynı pencere kalır |
| Çağrı kimliğinin sabit kalması | LangGraph `durability="sync"`; kendi kimliğimizi üretmek | **`sync`**, çerçevenin kendi seçeneği, yalnız arka plan koşusunda. Bedeli adım başına bir checkpoint yazımını beklemek |
| Kararı kendi kartına vermek | LangGraph `Command(resume={kesinti kimliği: değer})`; karara `action_id` koyup kendimiz karşılaştırmak; kurtarmada `None` ile sürmek | **Kesinti kimliği**, çerçevenin kendi yolu; iç içe grafikte de çalışır. Ötekiler genel devam değerini bırakır (yukarıda) |
| Dış sisteme tekil işlem numarası | MCP `call_tool(meta=…)` (mcp 1.30.0'da var), REST başlığı | **Kapsam dışı.** Hedef sistem desteklemiyorsa etkisi yok; LiteLLM'in `meta`'yı taşıdığı doğrulanmadı; köprü ve bağlantı ayarı değişir. İşaret bunsuz da yeterli |

### Çözüm

1. **Göç 0133:** `mcp_pending_actions.started_at timestamptz NULL`; başka sütun yok, gerekirse iş durur. RLS + FORCE, harness rolünün yetkisi ve `hisar_ro` yasağı geçerli kalır; yeni yetki yok. Eski satıra değer yazılmaz; geri alma sütunu düşürür.
2. **Karar eşleşmesi.** Kararın `action_id`'si, son durumun bekleyen kesintilerinde aranır; bulunursa yalnız o kesintinin kimliğiyle verilir. Girdi tek yerde (`invoke`) kurulur; akışlı ve akışsız yol, alt asistan ve plan adımı aynı değeri alır.
   - Kurtarmada bulunamazsa karar verilmez, grafik son durumdan sürer. Kurtarma değilse bugünkü `mcp_action_expired` 410; işlem `failed`.
   - **Kart yeniden gösterilir:** `await_card` var olan kayıtta yeniden durursa kartı kayıttan kurar (aynı kimlik, argüman, `expires_at`, dört göz bilgisi; alt asistan zinciri bugünkü yoldan). Koşu `requires_action` olur. Kart `pending` değilse gösterilmez, koşu `mcp_action_decided` ile biter.
   - **Sahiplik, dört göz, süre:** yeni öneri yazılmaz, süre uzamaz, ikinci onay kaydı korunur. Kararı yine yalnız sahibi verir. Süresi dolmuş kart da gösterilir; karar bugünkü gibi 410 alır.
3. **Tek seferlik kilit (`PendingActions`, modül içi).**
   - Onaylı: `handler`'dan hemen önce, kural, düzenleme ve `still_open` denetimlerinden sonra tek `UPDATE`: `tenant_id`, `id`, `status='approved'`, `started_at IS NULL`. Satır dönmezse çağrı yok: `started_at` doluysa "bilinmiyor"; satır `pending` ise "işlem yapılmadı".
   - Otomatik: `record_auto` thread ve önekli çağrı kimliğiyle, `started_at` dolu ekler. Çakışmada `started_at` okunur: doluysa "bilinmiyor", boşsa satır karttır ve kart yoluna gider. İkinci denetim kaydı yok. Thread'siz koşuda bugünkü gibi anahtarsız.
   - Yazılamazsa çağrı yapılmaz. Anahtar argüman değildir: yeni çağrı kimliği yeni işlemdir.
   - **Otomatik satırın ölçütü:** `created_at = decided_at` (karar verilmiş doğar, ikisi aynı işlemin `now()`'ı); adaptörde tek yerde, adıyla.
4. **Kurtarmada önce kayda bakılır.** `ctx.recovering` ise yazma / okuma / kuru / zorunlu onay / kapanmış araç ayrımından önce: başlamış kayıt varsa hepsinde çağrı yok ve "bilinmiyor". Başlamış otomatik satır karta düşmez.
5. **"Bilinmiyor" sonucu.** Satır `failed`; adım hatası bugünkü `failed` kodu (`is_embed` ve mühürlüde ileti yok); logda yalnız `decision: outcome_unknown`. Modele: yapıldı ya da yapılmadı deme, kullanıcı istemeden yeniden çağırma. Kullanıcı metni: "İşlem sırasında kesinti oldu, sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol et". `_stale` aynı kalır.
   - **Cevap denetimi:** `EXECUTED_WRITE` konmaz; ayrı iç işaret. Model yine de "oluşturdum" derse yeniden çağırma ipucu gitmez, sabit metin yukarıdaki uyarı olur. İşaret alt asistan, alt görev ve plandan köke taşınır; `thread_service.py::message_out` onu da ayıklar.
6. **İkinci kurtarma.** `decide(again=True)` aynı onay kararında `failed` satırı da kabul eder, yalnız `started_at` doluysa; kilit dolu olduğundan çağrı doğmaz, koşu uyarıyla biter. Kesin hata kaydedildikten hemen sonra düşen koşu da "bilinmiyor" der (`Keşif:` satırıyla).
7. **Otomatik yeniden deneme (Karar 1).** Aynı thread'de o bağlantı ve aracın sonucu bilinmeyen **otomatik** satırı varsa yeni yazma onaya düşer; bunu yalnız sonradan insanın onayladığı kart kaldırır, başka otomatik satır kaldırmaz. Kalıcı kayıttan okunur. Kullanıcı ya da onay yolu yoksa çağrı yapılmaz, "bilinmiyor" denir; koşu düşmez.
8. **`durability="sync"`** yalnız `ctx.durable` kök koşuda, iki çağrı yerinde de (`run_graph.py` `ainvoke`, `run_layers.py` `astream`); alt grafikler devralır.
9. **Yedek çağrı kimliği tekil:** `_astream` ve `from_openai` aynı yardımcıdan alır.

**Bilinen kalanlar**
- Çağrı bitti, sonucu checkpoint'e girmeden süreç düştü: iş yapılmış olsa da "bilinmiyor" denir (dar pencere; doğru ama temkinli).
- Kurtarma sırasında yeni bir `deny` kuralı girerse `ToolRules` önce "yapılamadı" der; çağrı gitmez, söz yanlış olabilir (DÜŞÜK).
- Kurtarma hakkı (3) biterse otomatik satır `approved` kalır; madde 7 aynı thread'in sonraki koşusunda onu görmez (DÜŞÜK).
- İlk dağıtım anında eski kodla süren çağrının işareti yoktur; dağıtım bakım penceresinde, kuyruk boşken yapılır. Eski kodun thread'de bıraktığı genel devam değerini de kilit durdurur: onaylanmamış satır çalışmaz.
- Kademe 3–4 görevin otomatik yazması kapsam dışı; kendi tekrar koruması kurtarmada onaya düşürür, kullanıcı onaylarsa ikinci kez gidebilir. Görevin **onaylı** yazması kapsamda.

### Etki haritası

Komutlar: `git grep -n "record_auto\|pending.find\|PendingAction(\|mcp_pending_actions" -- backend frontend docs`, `git grep -n "durability" -- backend`.

| Ad | Tüketici | Adım |
|---|---|---|
| `PendingActions` portu (`ports/core.py`), `pg_pending_actions.py` | `write_gate.py` (`awrap_tool_call`, `_asked`, `await_card`), `run_resume.py`; sahteler `tests/modules/harness/test_mcp_write.py::Pending` ve `test_runs.py` | 2, 3 |
| `mcp_pending_actions` satırı | `pg_action_approvals.py` (dört göz; `write_counts` yalnız `approved` sayar), `workflows/events.py` (yalnız `pending` siler): kod değişmez; `tests/contracts/harness/test_tables.py` koşulur | 2 |
| `decide(again=True)`, karar girdisi | `run_resume.py` (`resume_thread`, `checkpoint`), `run_graph.py::invoke`, `run_layers.py::stream_graph`; kart: `plan_graph.py`, `harness_tools.py` / `subtask_tool.py` (duran kartı yukarı taşır), `thread_service.py` (`_interrupts`, `message_out`) | 3, 4 |
| `EXECUTED_WRITE` yanına iç işaret | `answer_checks.py`, `harness.py::_observe`, `sub_run.py`, `harness_tools.py`, `subtask_tool.py`, `plan_tool.py` | 4 |
| Testler (hedefli koşu) | `tests/modules/harness` (sahte `Pending`'i içe aktaranlar dahil), `tests/contracts/harness`, `tests/db/{test_mcp_pending_actions,test_assistant_runs,test_plan_checkpoint,test_recovery}.py`, `tests/agent_service` | 2–4 |
| Eval sahteleri | `evals/engine_bench.py`, `evals/team_bench.py`: kart açılınca durur, değişmez; HEAD'de yeniden ölçülür, farklıysa `ai-quality` adımı | 4 |

Başka modülün kodu, üretilen şema ve ön yüz değişmez. Modül: yalnız `harness` (§2).

### Adımlar (sahip: agent-engineer)

1. **Kırmızı testler.** Gerçek Postgres onay deposu ve checkpointer'la (`tests/contracts/harness`): kurtarmada ikinci çağrı (onaylı, otomatik) ve w1 kararının w2'ye uygulanması (onay, düzenle). HEAD'de düştükleri çıktı kayda girer. **C2 testi düşmezse iş durur, TL'ye dönülür.** Yeşil oldukları adımla commit'lenirler.
2. **Göç 0133, port, adaptör** (Çözüm 1, 3, 6 ve otomatik satır ölçütü) + docs/02.
3. **Karar eşleşmesi ve kartın yeniden gösterilmesi** (Çözüm 2) + docs/07 ve docs/03 (kurtarılan koşu bekleyen kartla `requires_action` döner, işlem kimliği aynı).
4. **`WriteGate`, `durability`, cevap denetimi, yedek kimlik** (Çözüm 3–5, 7–9) + docs/07 (`record_auto` satırı ve "Bekleyen onayın yeniden denetimi" dahil) ve docs/03 (kayıt §4'teki beş metin; ikinci düşme kapandığı için `mcp_action_decided` cümlesi olmadan; "Dış sözleşme değişiklikleri" satırı).

ADR-046 ekini yönetici ayrı commit'ler; anayasa değişikliği incelemesi teslimle birlikte.

### Not ve şartların kapanışı

D: denetmen notu, G: güvenlik şartı, P: dış sözleşme şartı.

| Not | Adım | Kapatan test |
|---|---|---|
| G1 / B1 kilit yalnız `approved` | 2 | DB: `pending` satır kilit almaz; iki eşzamanlı istekte bir kez |
| B1 kökü (ayrı karar) | 3 | w1 kararıyla kurtarma: onay, düzenle, ret, not × kök, alt asistan, plan adımı; bekleyen yazma, plan ve bellek kartı; akışlı ve akışsız; yeni koşu kimliğiyle süren thread; kararsız ilk koşu; süresi dolmuş ve dört gözlü kart |
| D4, G2 otomatik satır ölçütü | 2, 4 | DB: ölçüt kartı ve otomatik satırı ayırır; w1 bilinmiyor, paralel w2 başarılı, w3 onay ister; onaylı kartın kesin hatası otomatik aracı onaya düşürmez |
| D1, G6, P5 ikinci kurtarma | 2, 4 | "bilinmiyor"dan sonra, checkpoint'ten önce ve sonra düşme: koşu uyarıyla biter; `started_at` boş `failed` satırda 409 kalır |
| G3 / B3 yol seçilmeden kayda bakma | 4 | araç okumaya döndü; onay kuralı girdi; kuru çalıştırmaya döndü; araç kapandı |
| D2, G4 cevap denetimi | 4 | "Talebi açtım" diyen model: yeniden çağırma ipucu ve "yapılmadı" yok; kök, alt asistan, plan; dış dökümde iç işaret yok |
| D3, G5 yedek kimlik | 4 | kimlik vermeyen modelle ardışık iki yazma; akışlı ve akışsız |
| D5 onay yolu yoksa | 4 | kullanıcısız çağrıda bilinmeyenden sonraki deneme: koşu düşmez, çağrı yok |
| D6 `sync` iki yerde | 4 | checkpoint yazımı yavaşken tek çağrı, akışlı ve akışsız; checkpointer'sız koşuda uyarı yok |
| D7 test tüketicileri | 2–4 | etki haritasındaki liste |
| D8 ADR eki · D9, P1–P3 belgeler | ayrı commit · 3, 4 | teslimde okunur |
| G7 içerik ve kiracı | 2, 4 | DB: başka kiracı kilitleyemez ve göremez, otomatik satırda `arguments` boş; logda argüman yok |
| P4 dış sözleşme | 3, 4 | `/v1/runs` `requires_action` biçimi ve onayla sürme; bilinmeyen adımda yeni anahtar yok, mühürlüde `message` yok; aynı thread'de `wait` → `__interrupt__`; OpenAPI farkı yok |

Planın kendi testleri (adım 4): paralelde biten yazma yinelenmez; sonucu kaydedilmiş yazmada uyarı yok; aynı argümanla ikinci yazma ve kesin hatadan sonra yeniden deneme çalışır; karar yazıldı ama çağrı başlamadan düştüyse bir kez çağrılır.

### Doğrulama

Hedefli testler (harness modül, sözleşme, DB; mimari), `alembic heads` tek baş, ruff; tek tam koşu teslim kapısından önce. Ölçüm ve E2E yok. Teslimde `reviewer`, `auditor`, `security`, `public-api-engineer`. **Geri dönüş:** kod geri alınır, sütun zararsız kalır.

### Denenmeden kalan

Gerçek süreç öldürme (DBOS + `kill -9`); Postgres checkpointer'la iki hata (adım 1); bekleyen bellek kartı ve akışlı yolda karar eşleşmesi (adım 3); sunucudaki modelin her çağrıya tekil kimlik verdiği; `sync`'in sunucudaki süre etkisi.

### İzleme

| İstek | Madde |
|---|---|
| C2: "başladı" işareti, kurtarmada çağırma, "bilinmiyor" de | Çözüm 1, 3–6, Kabul 1–2 |
| B1'in kökü aynı işte | Çözüm 2, Kabul 5 |
| Önce canlandıran test, canlanmazsa dur | Adım 1 |
| Meşru ikinci yazma ve yeniden deneme engellenmesin | Çözüm 3 ve 9, Kabul 3 |
| İçerik loglanmaz, saklanmaz | Kabul 4, G7 |

### ADR-046 eki (taslak; yönetici ayrı commit'ler)

> **Ek (CY, 2026-12-26).** Arka plan koşusunda yazma çağrısı, `mcp_pending_actions.started_at` tek seferlik doldurulduktan sonra yapılır; koşunun checkpoint'i sonraki adımdan önce yazılır (`durability="sync"`). Kurtarılan koşu başlamış çağrıyı yinelemez, sonucun bilinmediğini söyler. `auto` kipinde sonucu bilinmeyen aracın aynı thread'deki sonraki yazması, araya kullanıcının onayladığı bir işlem girene kadar onay ister. Onay kararı yalnız kendi kartının kesintisine, kesinti kimliğiyle verilir (ADR-044); kurtarmada bekleyen başka kart yeniden gösterilir.
>
> **Reddedilenler.** Göçsüz yol (karar yazılmışsa başlamış say): gereksiz uyarı verir, kilit sağlamaz. `task_auto_writes`: göreve bağlı, argüman özetiyle meşru ikinci yazmayı durdurur. Ayrı tablo: ikinci kopya. Dış sisteme tekil işlem numarası: hedefin desteğine bağlı. Kararı düz verip yalnız eşleşmeyi denetlemek: alt asistanın kesintisi eski kararı yine alır.
>
> **Geri dönüş koşulu.** Bağlı sistemler tekil işlem numarasını yaygın destekler ve geçit bunu taşırsa "bilinmiyor" yerine güvenli yineleme değerlendirilir. `sync` koşu süresini ölçülür biçimde uzatırsa kip yeniden ele alınır; kilit kalır.
