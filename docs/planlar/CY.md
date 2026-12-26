# CY — Çöken arka plan koşusu dış sisteme aynı kaydı ikinci kez yazmasın

**Durum: sürüm 1, TL onaylı (2026-12-26, "Uygundur"; Soru 1 ve 2 önerilerle), tasarım kapısı bekliyor.** Dal `claude/cift-yazma` (main 2c742dc3). Göç 0133 (var olan tabloya bir sütun), yeni bağımlılık yok, ANAYASA değişikliği yok; ADR-046'ya kısa ek (sonda).

## Sayfa 1 — TL için

- **Sorun:** Arka planda çalışan asistan dış sisteme "kayıt aç" dedikten hemen sonra süreç kapanırsa (çökme, sunucu güncellemesi), iş yeniden başlarken aynı kaydı bir daha açıyor. Tek onayla iki talep, iki ödeme oluşabilir. Denedik: onaylı yazmada da onaysız (otomatik) yazmada da oluyor.
- **TL isteği:** ARC'taki C2 bulgusunun kapatılması ("Okey yaz").
- **Ne yapıyoruz:** Dış sisteme gitmeden hemen önce kalıcı "başladı" işareti koyuyoruz. İş yeniden başladığında işaret var ama sonuç yoksa çağrı tekrarlanmıyor.
- **Kullanıcı ne görür:** Normalde hiçbir fark yok. Yalnız bu kesintide koşu sürer ve cevapta şu söylenir: "İşlem sırasında kesinti oldu, sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol et." Kesinti çağrı çıkmadan hemen önce olduysa da aynı söz söylenir; ikisini ayırt edemeyiz.
- **Kabul 1:** Çağrıdan sonra kesilip kurtarılan koşu, onaylı ve otomatik yazmada, alt asistan ve plan adımında dahil, dış sisteme toplam bir kez gider.
- **Kabul 2:** Bu durumda "yapıldı" ya da "yapılmadı" denmez, yukarıdaki uyarı verilir.
- **Kabul 3:** Sonucu kaydedilmiş yazmada uyarı çıkmaz. Aynı bilgiyle bilerek istenen ikinci yazma ve kesin hatadan sonraki yeniden deneme çalışır.
- **Kabul 4:** İşlemin içeriği ne loglanır ne yeni bir yerde saklanır.
- **Riskli alanlar:** güvenlik ve yetki (yazma onayı, `security` bakar), veri (göç), dış API (biçim değişmez, davranış notu).
- **Kapsam dışı:** otonom görevlerin onaysız yazması, e-posta tekrarı, dış sisteme tekil işlem numarası; ayrı iş olarak B2 (otomatik liste yalnız araç adını tutuyor) ve açık araç listesinde sürüm denetiminin olmaması.
- **Soru 1 — Sonucu bilinmeyen otomatik yazmayı asistan aynı işte kendisi yeniden denerse?** Öneri: o araç için onay istensin; yoksa çift kayıt bu yoldan yine oluşur. Bedeli: yalnız otomatik yazma kullanan müşteri bu nadir durumda onay isteği alır. Alternatif: asistana yalnız "yeniden deneme" denir, garanti olmaz.
- **Soru 2 — Kesinti yokken dış sistem süresinde cevap vermezse?** Bugün "başarısız" deniyor ve asistan yeniden deneyebiliyor; kayıt açılmış olabilir. Öneri: ayrı iş, bu plana girmesin. Alternatif: buraya eklenir, plan büyür.
- **Adım → sahip:** hepsi `agent-engineer`; dış API notunu `public-api-engineer` onaylar. **Risk:** düşük–orta; en olası yan etki gereksiz uyarı, o da yalnız kesintide.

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

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Çağrıdan önce kalıcı işaret | (a) `mcp_pending_actions`'a `started_at`; (b) göçsüz: kurtarmada "karar zaten yazılmış" = başlamış; (c) `task_auto_writes`; (d) yeni tablo; (e) çağrıyı ayrı DBOS adımı ya da LangGraph `task` yapmak | **(a).** İki yolun da satırı zaten burada; thread + çağrı tekilliği hazır. (b) karardan çağrıya kadarki her kesintide gereksiz uyarı verir ve `recovering` bayrağına dayanır, tek seferlik kilit sağlamaz. (c) yukarıda. (d) ikinci kopya. (e) adım sonucu da çağrıdan sonra yazılır, aynı pencere kalır |
| Çağrı kimliğinin sabit kalması | LangGraph `durability="sync"`; kendi kimliğimizi üretmek | **`sync`**, çerçevenin kendi seçeneği, yalnız arka plan koşusunda. Bedeli adım başına bir checkpoint yazımını beklemek |
| Dış sisteme tekil işlem numarası | MCP `call_tool(meta=…)` (mcp 1.30.0'da var), REST başlığı | **Kapsam dışı.** Hedef sistem desteklemiyorsa etkisi yok; LiteLLM'in `meta`'yı taşıdığı doğrulanmadı; köprü ve bağlantı ayarı değişir. İşaret bunsuz da yeterli |

### Çözüm

1. **Göç 0133:** `mcp_pending_actions.started_at timestamptz NULL`. Tablonun RLS + FORCE kuralı, harness rolünün tablo yetkisi ve `hisar_ro` yasağı geçerli kalır; yeni yetki yok. Geri alma sütunu düşürür. Eski satırlara değer yazılmaz.
2. **Tek seferlik kilit (`PendingActions` portu, modül içi):**
   - Onaylı: çağrıdan hemen önce `started_at` boşsa tek `UPDATE` ile doldurulur; satır dönmezse çağrı daha önce başlamıştır.
   - Otomatik: `record_auto` thread ve önekli çağrı kimliğiyle, `started_at` dolu ekler; tekillik çakışırsa çağrı daha önce başlamıştır, ikinci denetim kaydı yazılmaz. Checkpointer'sız koşuda (thread yok) bugünkü gibi anahtarsız.
   - Yazılamazsa çağrı yapılmaz. Kilit; kural, düzenleme ve `still_open` denetimlerinden sonra, `handler`'dan hemen öncedir.
   - Anahtar argüman değildir: yeni çağrı kimliği her zaman yeni işlemdir.
3. **Daha önce başlamışsa:** çağrı yok; satır `failed` (otomatikte de; değer raporu çalıştırılmış saymaz), adım hatası bugünkü `failed` koduyla, `EXECUTED_WRITE` işareti yok, logda yalnız `decision: outcome_unknown`. Adım iletisi `is_embed`'de bugünkü gibi boş. Modele: sonucu bilinmiyor, yapıldı ya da yapılmadı deme, kullanıcı istemeden yeniden çağırma. Kullanıcı metni: "İşlem sırasında kesinti oldu, sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol et". `_stale` ve metni aynı kalır.
4. **`_asked` ayrımı:** otomatik satır artık thread ve kimlik taşıdığı için kart sanılabilir. Başlamış otomatik satır karta düşmez, madde 3'e gider; aracı bu arada kapanmış koşuda da.
5. **Otomatik yeniden deneme (Soru 1, öneri):** aynı thread'de o bağlantı ve aracın sonucu bilinmeyen otomatik satırı varsa ve ondan sonra onaylanmış işlemi yoksa yeni yazma onaya düşer (`forced`). Kalıcı kayıttan okunur: ikinci çökmede ve alt asistanda da geçerli. Başka thread ve araç etkilenmez.
6. **`durability="sync"`** arka plan koşusunun grafiğinde; alt grafikler yapılandırmadan devralır. Portal, senkron ve akış koşuları değişmez.
7. **Yedek çağrı kimliği tekil olur** (`from_openai`); checkpoint'e girdiği için kurtarmada sabittir. Yoksa kimliksiz modelde ikinci meşru yazma yanlışlıkla durur.

**Bilinen kalanlar**
- Çağrı bitti, sonucu checkpoint'e girmeden süreç düştü: iş yapılmış olsa da "bilinmiyor" denir (dar pencere; doğru ama temkinli).
- Kesin hata kaydedildikten hemen sonra düşerse kurtarma bugünkü gibi `mcp_action_decided` ile biter; ikinci çağrı yok.
- İlk dağıtım anında eski kodla süren çağrının işareti yoktur; dağıtım bakım penceresinde, kuyruk boşken yapılır.
- Kademe 3–4 görevin otomatik yazması kapsam dışı; kendi tekrar koruması kurtarmada onaya düşürür, kullanıcı onaylarsa ikinci kez gidebilir. Görevin **onaylı** yazması kapsamda.

### Etki haritası

Komutlar: `git grep -n "record_auto\|pending.find\|PendingAction(\|mcp_pending_actions" -- backend frontend docs`, `git grep -n "durability" -- backend`.

| Ad | Tüketici | Adım |
|---|---|---|
| `PendingActions` portu (`ports/core.py`), `pg_pending_actions.py` | `write_gate.py` (`awrap_tool_call`, `_asked`, `await_card`), `run_resume.py`; sahteler `tests/modules/harness/test_mcp_write.py::Pending` ve `test_runs.py` | 2, 3 |
| `mcp_pending_actions` satırı | `pg_action_approvals.py` (dört göz; `write_counts` yalnız `approved` sayar), `workflows/events.py` (yalnız `pending` siler): kod değişmez; `tests/contracts/harness/test_tables.py` koşulur | 2 |
| Kurtarma davranışı | `test_stale_approval.py`, `test_runs.py`, `test_agent_runner.py`, `test_always_prefetch.py`, `test_plan.py`; docs/02, 03, 07 | 3, 4 |

Başka modülün kodu, üretilen şema ve ön yüz değişmez. Modül: yalnız `harness` (§2).

### Adımlar (sahip: agent-engineer)

1. **Kırmızı test.** Kurtarılan koşuda ikinci çağrı: onaylı ve otomatik; gerçek Postgres onay deposu ve checkpointer'la (`tests/contracts/harness`). Güncel HEAD'de düştüğü çıktı kayda girer. **Düşmezse iş durur, TL'ye dönülür.** Yeşil olduğu adımla commit'lenir.
2. **Göç 0133, port ve adaptör.** DB testi: kilit iki eşzamanlı istekte bir kez verilir, başka kiracı göremez ve kilitleyemez, argüman saklanmaz. docs/02 aynı commit'te.
3. **`WriteGate`, `durability`, yedek kimlik.** Modül testleri:
   - Tekrar yok: kök, alt asistan, plan adımı; paralelde biten yinelenmez, yarım kalan "bilinmiyor"; checkpoint yazımı yavaşken de tek çağrı; ikinci ve üçüncü kurtarmada da.
   - Engel yok: sonucu kaydedilmiş yazmada uyarı yok; aynı argümanla ikinci yazma, kesin hatadan sonra yeni kimlikle deneme ve model kimlik vermediğinde iki yazma çalışır.
   - Sınır: karar yazıldı ama çağrı başlamadan düştü → kurtarmada bir kez çağrılır; bilinmeyenden sonra otomatik deneme onay ister; araç kapandıysa otomatik satır karta düşmez; logda argüman yok.
4. **Belge ve ADR eki.** docs/07 "Bekleyen onayın yeniden denetimi" yanına; docs/03 `auto` kipi ve arka plan maddesi (`public-api-engineer` onayı); ADR-046 eki.

### Doğrulama

Hedefli testler (harness modül, sözleşme, DB; mimari), `alembic heads` tek baş, ruff; tek tam koşu teslim kapısından önce. Ölçüm ve E2E yok. Teslimde `reviewer`, `auditor`, `security`, `public-api-engineer`. **Geri dönüş:** kod geri alınır, sütun zararsız kalır.

### Denenmeden kalan

Gerçek süreç öldürme (DBOS + `kill -9`); Postgres checkpointer'la ikinci çağrı (adım 1); plan yürütücüsünde kurtarma (adım 3); sunucudaki modelin her çağrıya tekil kimlik verdiği; `sync`'in sunucudaki süre etkisi.

### İzleme

| İstek | Madde |
|---|---|
| C2: "başladı" işareti, kurtarmada çağırma, "bilinmiyor" de | Çözüm 1–3, Kabul 1–2 |
| Önce canlandıran test, canlanmazsa dur | Adım 1 |
| Meşru ikinci yazma ve yeniden deneme engellenmesin | Çözüm 2 ve 7, Kabul 3 |
| İçerik loglanmaz, saklanmaz | Kabul 4, adım 2–3 testleri |

### ADR-046 eki (taslak; TL onayıyla)

> **Ek (CY, 2026-12):** Arka plan koşusunda yazma çağrısı, `mcp_pending_actions.started_at` tek seferlik doldurulduktan sonra yapılır. Kurtarılan koşu başlamış çağrıyı yinelemez; işlemin sonucunun bilinmediği söylenir. `auto` kipinde sonucu bilinmeyen aracın aynı thread'deki sonraki yazması, araya onaylanmış bir işlem girene kadar onay ister.
