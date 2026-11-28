PLAN SÜRÜMÜ: `5ea27ad1f66faa414799fb45b983545a26297924` — `docs/planlar/SA.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Planın iki kusur iddiası kodda doğrulandı ve modül, sahiplik, §6 ile §9 açısından plan doğru yerde. Ancak düzeltme 1, aynı kaybın yaşandığı `AppError` dalını kapsamıyor. Planlanan yer de `tool_middleware.py`'yi 400 satır sınırının üstüne çıkarıyor. `SubRunSlots` gereksiz bir soyutlama, alt görevin kayıtlı yanıt davranışındaki değişiklik ise planda açıkça yazılmamış. Şartlar plana işlenip TL'ye gösterilmeden kod yazılmaz.

Doğrulananlar (kanıt):
- `engine.py:104-105`: `RunState(..., sub.result if sub.result is not None else AgentResult(...))`. Alt koşu `child` nesnesine yazıyor. `run_result.finish_answer` aynı nesneyi döndürüyor (`return result`), dolayısıyla başarı dalında `sub is child`.
- Zaman aşımı dalları `harness_tools.py:155-156` ve `subtask_tool.py:167-168` yalnızca çıktıyı ve hatayı atıyor. Kullanım köke eklenmiyor; `sub` None kaldığı için `children=()` oluyor. Kullanım yalnızca başarı dalında (`:138-139` / `:150-151`) ve `GraphInterrupt` dalında (`:146-147` / `:158-159`) ekleniyor. Plan iddiası doğru.
- İki ayrı semafor var: `harness_tools.py:101,108` ve `subtask_tool.py:88,112`. `run_graph.py:110-119` iki aracı ayrı nesne olarak kuruyor. `run_prepare.py:87-88` derinlik 0'da `delegates` ile `subtasks` birlikte açılabildiği için toplam 2× alt koşu mümkün. Plan iddiası doğru. `subtask.narrowed` `delegates=()` verdiği için ortak yuvada kilitlenme riski yok.
- ADR-087 testi `tests/modules/harness/test_delegate_chain.py:120` var. Test sayıları doğru (5 ve 13).
- §6 için kurulu LangGraph'a baktım: `langgraph/prebuilt/tool_node.py:858` `asyncio.gather(*coros)`. Eşzamanlılık sınırı yok, olsa da tüm araçlara uygulanırdı. Yalnızca iki aracı sınırlamak için `asyncio.Semaphore` yerinde bir seçim.
- `evals/engine_bench.py` `build_eval_runner(... Store(stored) ...)`: alt asistan `AssistantResolver._studio(delegate=True)` → `sources.resolve(tenant, slug, None)` yoluyla çözülüyor. Çoklu kayıtlı sahte `Store` ile ürün kodu değişmeden yapılabilir.
- Sahiplik doğru (team-workflow): `modules/harness` ile `tests/modules/harness` agent-engineer'ın, `evals/` ai-quality'nin. docs/07 ve docs/11 değişen kodun sahibinde. Yeni tablo, göç, dış yüzey, sözleşme, bağımlılık, kural kapsamı ya da şema değişikliği yok. E2E planlanmamış.

BULGULAR (önem sırasıyla):
1. [ANAYASA §4.2 (sessiz hata / eksik kayıt), §1.1 (belirtiyi tek dalda kapatma)] `docs/planlar/SA.md:33-37`, `harness_tools.py:157-158`, `subtask_tool.py:169-170` — Plan kullanım ve iz kaybını yalnızca zaman aşımı dalında görüyor; `absorb` "onay, zaman aşımı ve başarı dallarında" çağrılıyor. Oysa `except AppError` dalı da aynı kaybı yaşıyor: kullanım köke eklenmiyor, `children=()` kalıyor. Bu dala düşen bir durum, alt koşu sonuna kadar çalışıp jeton harcadıktan sonra fırlatılıyor: `run_result.py:34,161` `EmptyAnswerError(AppError)`. Geçit hataları da bu yoldan geliyor. Kanıt: dalın tüm gövdesi `output, ok, error = f"Araç başarısız: {exc.message}", False, "failed"`. Ayrıca planın "Hata" senaryo türü (alt asistan hata döner) tam bu dala düşüyor; adım 4'ün single ↔ delegate jeton karşılaştırması bu durumda eksik sayar. Düzeltme: `absorb` her çıkışta tek yerden çalışsın. Örnek: `try` gövdesinde `child` ne olursa olsun yerde biriksin, ardından tek çağrı, ya da onay dalı dışındakiler için `finally`. Adımın `children`'ı her dalda `child.steps` olsun. Adım 1 test listesine `AppError` (`EmptyAnswerError`) dalı için de "önce kırmızı" testi eklensin; iki araç için ayrı ayrı.
2. [ANAYASA §4 › Dosya boyutu (`docs/ANAYASA.md:215`, "400 satır sınırdır (test)")] `docs/planlar/SA.md:35,43,93-94` — `absorb` ile `SubRunSlots` `services/tool_middleware.py`'ye konuyor. Dosya bugün 393 satır (`wc -l`); iki ekleme sınırı aşar ve boyut testi kırılır. Plan bölmeyi ya da başka bir yeri öngörmüyor. Düzeltme: iki yardımcı yeni bir dosyaya alınsın (ör. `services/sub_run.py`; `SubRun` de oraya taşınabilir). Dosya adı adım tablosuna yazılsın; taşınan tanım varsa pyright `strict` listesi ile taban taşıma etkisi (§15 madde 32) belirtilsin.
3. [ANAYASA §4.2 (erken soyutlama); tasarım kapısı madde 7, daha basit eşdeğer yol] `docs/planlar/SA.md:41-43` — `SubRunSlots` "tembel `asyncio.Semaphore`, ilk çağrıda kurumdan okunur" diye tanımlanmış. Tembellik eşzamansız okuma gerektiği için yazılıyor. Ama `RunGraph.graph()` zaten `async` (`run_graph.py:58`) ve `self.tools(r)`'yi orada çağırıyor (`:76`). Sınır `graph()` içinde `r.delegates or r.subtasks` koşuluyla bir kez okunup düz bir `asyncio.Semaphore` iki araca verilebilir; yeni bir sınıfa gerek yok. Düzeltme: düz semafor kullanılsın ya da sınıfın gerekliliği planda gerekçelendirilsin.
4. [ANAYASA §10 (planlanan iş = yapılan iş), §13] `docs/planlar/SA.md:35-37` — `absorb` "kullanım + kayıtlı yanıt" olarak tanımlanmış ve "başarı dallarında aynı çağrı" deniyor. Bugün `SubTaskTool` başarı dalı `recorded` eklemiyor (yalnızca `harness_tools.py:141`). Ortak çağrı, alt görevin kayıt kipinde (ADR-047, `run_result.py:76`) dışarıya dönen `recorded` listesini değiştirir. Yani "değişen yalnızca kayıt ve sayaçlar" cümlesinin ötesinde bir davranış değişikliği bu. Düzeltme: alt görevde ve onay dalında `recorded`'ın köke eklenip eklenmeyeceği planda açıkça yazılsın; ekleniyorsa test listesine kayıt kipinde alt görev testi girsin.

Şartların durumu (önceki kayıt varsa): önceki kayıt yok.

ÖNERİLER (karar etkilemez):
- `delegate_parallel_max` açıklaması başka sahipli iki dosyada da "alt asistan" diyor: `infra/limits.toml:73` (devops) ve `backend/hisar_core/limits/catalog.py:80` (platform-engineer). docs/11 satırıyla tutarlı kalsın diye ilgili sahiplere iş açılsın; aynı adımda yapılacaksa TL istisnası gerekir.
- ADR-087 (`docs/adr/README.md:3534`) "GPU'da en çok `agent_concurrency` × (1 + 3) akış" diyor. Seviye başına yuvayla derinlik 2'de bu tavan aşılabilir. Plan bunu "İleride" bölümüne koymuş; ölçüm raporunda alt koşu derinliğine göre eşzamanlılık da gösterilsin.
- Adım 4: `engine_bench` tek `Directory` / `Client` ve tek bağlantıyla (`bench`) çalışıyor. Uzmanların araç ve parça yalıtımı (ayrı bağlantı adı ya da `collection_ids`'e göre sahte arama) planda tanımlansın. Her uzman bütün araçları görürse single ↔ delegate karşılaştırması bozulur.
- Zaman aşımı testleri `max(1.0, …)` alt sınırı yüzünden en az 1 sn bekler (`harness_tools.py:126`). Mevcut desen kabul edilebilir (`test_agent_runner.py:253`), ama test sayısı artarken süre göz önünde tutulsun.

İlgili dosyalar (hepsi `/Users/salihyakici/Documents/hisar/` altında):
- `docs/planlar/SA.md` (5ea27ad1 commit'inde)
- `docs/denetim/2026-11-28-tl-karar-sa-plan.md`
- `backend/modules/harness/services/harness_tools.py`
- `backend/modules/harness/services/subtask_tool.py`
- `backend/modules/harness/services/tool_middleware.py`
- `backend/modules/harness/services/run_graph.py`
- `backend/modules/harness/services/engine.py`
- `backend/modules/harness/services/run_result.py`
- `evals/engine_bench.py`
- `evals/patterns/run_eval.py`