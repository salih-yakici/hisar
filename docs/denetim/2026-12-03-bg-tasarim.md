PLAN SÜRÜMÜ: `07a156f65fde71277c16a17a42bd07eb2259dca3` — `docs/planlar/BG.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Mimari yön doğru. İş harness modülünün içinde kalıyor. Çerçevenin `ContextEdit` ve `before_model` mekanizmaları ile `ToolRuntime` kullanılıyor. deepagents'tan yalnızca desen alınıyor, kütüphane alınmıyor; yeni bağımlılık, göç ve dış şema değişikliği yok. Yetenek iddiaları kurulu kaynakla doğrulandı. Buna karşılık etki haritasında dört eksik var: K3 ile anlamı genişleyen kısıt anahtarı, K4 ile her koşuda değişen araç listesi, `run_chat`'in bir tüketicisi ve sayfa temizliğiyle etkileşim. Ayrıca ölçümün önce/sonra aynı biçimde nasıl tespit edeceği, checkpoint'e giren yeni alanın dağıtım uyumu ve adım 5 kapı kaydının biçimi tanımsız. Bunlar plana işlenmeden kod izni yok.

Birincil kaynakla doğrulananlar (backend/.venv: langchain 1.4.4, langgraph 1.2.12, langgraph-prebuilt 1.1.0):
- `langchain/agents/middleware/context_editing.py:270–274` ve `:296–300`: düzenleme `deepcopy` üzerinde yapılıyor ve yalnızca istek değişiyor (`request.override`). Tam içerik durumda kalıyor.
- `ClearToolUsesEdit` (`:58–155`): yer tutucu sabit metin. Kesilen iletiye `response_metadata["context_editing"]["cleared"]` işareti konuyor. `clear_at_least` yalnızca bir alt sınır.
- `summarization.py:465–487` `abefore_model`: `RemoveMessage(REMOVE_ALL_MESSAGES)` ile durumdan siliyor. `__init__` parametreleri arasında saklama seçeneği yok.
- `factory.py:1834–1852`: `before_model` kancaları ara katman listesinin sırasıyla zincirleniyor. Planın "özetten önce koşar" sırası kurulabilir.
- `langgraph/prebuilt/tool_node.py:1663` `ToolRuntime`: `state` ve `tool_call_id` taşıyor.
- `thread_service.py:91–101` `state_out` ve `history`: dışarıya yalnızca `messages` veriliyor. Mühürlü asistanda `_conversation_only` araç iletilerini çıkarıyor.
- `run_layers.py:189` akıştaki `values` ham olarak dışarı verilmiyor.
- Langfuse grafiğe geri çağırma ile bağlı değil; yalnızca LiteLLM üzerinden çalışıyor.
- Saklama süpürmesi (`workflows/retention.py:84`) ve thread silme olayı var.
- deepagents §14 / ADR-059 ile kaldırılmış ve geri gelmiyor.

BULGULAR (önem sırasıyla):

1. [ANAYASA §10 Etki haritası, ADR-101 — kısıt anahtarının davranışı değişiyor] BG.md:373–376 (K3), :174. Etki haritasında satırı yok.
   - Sorun: K3 ile `document_result_chars` `read_tool_result` penceresini de belirleyecek. Bu, var olan bir kısıt anahtarının davranış değişikliğidir. Anahtarın bugünkü bütün tüketicileri onu yalnızca `get_document` için tanımlıyor.
   - Kanıt (`git grep -n "document_result_chars" -- frontend backend docs ':!docs/planlar'`):
     - `backend/hisar_core/limits/catalog.py:113` "get_document sonucunun modele giden metni" (platform-engineer)
     - `frontend/src/lib/limits/labels.ts:54` panel etiketi "Doküman okumasının modele giden metni (karakter)" (frontend-engineer)
     - `docs/11-kisitlar.md:115`
     - `infra/limits.toml:103` yorumu (devops)
     - `backend/modules/harness/services/toolbox.py:102` docstring
   - Etki: kurum panelde yalnızca doküman okumasını değiştirdiğini sanırken araç sonucu okumasını da değiştirir.
   - Düzeltme: etki haritasına bu tüketiciler için bir satır yazılır; her tüketici için güncelleyen sahip ve adım ya da "değişmez, çünkü …" belirtilir. Başka sahipli olanlar (platform-engineer, frontend-engineer, devops) iş bölümüne adım olarak girer. Ya da TL K3'ün alternatifini (yeni anahtar) seçer; plan sürümü değişir.

2. [ANAYASA §10 Etki haritası, ADR-101 — K4 ile araç listesi her koşuda değişiyor] BG.md:121, :182–183. Tüketiciler eksik.
   - Kanıt: modele giden araç listesini birebir ya da sayıyla doğrulayan testler (`git grep -n '\["tools"\]' -- backend/tests`):
     - `test_agent_runner.py:928` `names == ["ik-sistemi__izin_bakiyesi"]`
     - `:968` `first == [..., "search_tools"]`
     - `:1218` `{...} == {"calculate"}`
     - `:1266–1267` `offered = len(names) - 1`
   - Ölçüm ajanının tüketicileri (`git grep -n "build_harness_agent\|run_scenario(" -- evals backend`): planda "okuma aracı da eklenir" denen `dependencies.py:164`'ü `evals/harness/run_eval.py:114` ve `evals/patterns/run_eval.py:210` kullanıyor. Haritada yalnızca patterns'in uzun görev satırı var.
   - Ayrıca `engine_bench.run_scenario` ile koşan ai-quality ölçümlerinde (eval-tools, eval-tool-catalog, eval-fabrication) araç listesi değişir. Haritada bunlar için "değişmez, çünkü" satırı da yok.
   - Plan araçsız koşuyu tanımlamıyor. Araç şeması da ön araması da olmayan bir asistanda okunacak araç sonucu oluşamaz. "Her koşuda" kuralı böyle bir asistana anlamsız bir araç ekler ve davranışını ölçümsüz değiştirir.
   - Düzeltme: bu tüketiciler sahip, adım ve beklenti değişikliğiyle haritaya yazılır. Değerlendirme setlerine etkisi ai-quality ile planda belirtilir. Araçsız koşuda ne olacağı açıkça yazılır ve test edilir. Önerilen biçim: "koşunun araç listesi boş değilse, koşu başında sabit"; böylece önek korunur.

3. [ANAYASA §9, TL'nin "önce/sonra aynı set" ilkesi — ölçüm tespiti tanımsız] BG.md:207–221, :233–237.
   - Sorun: Planda sayılan üç değerin kaynağı tanımlı değil:
     - geçerlilik koşulundaki "kesme ya da özet sayısı > 0";
     - K6 (b)'deki "kesme olan çağrılar";
     - "`read_tool_result` çağrısı".
   - Kanıt:
     - `run_scenario` (`evals/engine_bench.py:160–180`) özet ve kesme sayısı dönmüyor.
     - Kesme yalnızca `agent.tool_results_compacted` logunda görünüyor.
     - `read_tool_result` adım yazmayan iç araç olarak tasarlanmış (BG.md:178), bu yüzden `metadata.steps`'te görünmez.
     - Yer tutucu metni adım 3'te değişiyor. Adım 1'de yazılan betik metin eşitliğine dayanırsa "önce" ile "sonra" farklı ölçülür.
   - Düzeltme: üç değer de yakalanan istek gövdelerinden, yer tutucu metnine bağlı olmadan tespit edilir:
     - kesme: araç iletisinin içeriği sahte aracın döndürdüğünden farklı;
     - özet: özet iletisi ya da ileti listesinin kısalması;
     - okuma: sonraki istekteki `tool_calls` adı.
   - Bu, adım 1'in kodu ve testi (`test_eval_compaction.py`) olarak plana yazılır.

4. [ANAYASA §4.2.12 kalıcı ad cümlesi, §10 — checkpoint'e giren yeni alan] BG.md:121, :141–144.
   - Sorun: `hisar_tool_results` checkpoint'te saklanan yeni bir kanal. Plan şunları yazmıyor:
     - dağıtımdan önce oluşmuş checkpoint'ten devam eden koşuda (onay bekleyen ya da kurtarılan) `abefore_agent` koşmaz ve alan yoktur; araç ve katman bunu nasıl karşılar;
     - geri alımda alanın durumu.
   - "Koşudaki her `ToolMessage`" ifadesi de tanımsız. Thread kipinde durumda önceki koşuların iletileri de var. "Uzun görev thread'inde birikmez" iddiası kopyanın yalnızca bu koşunun girdisinden sonraki iletileri kapsamasına bağlı.
   - Düzeltme: kalıcı ad cümlesi ve uyum notu yazılır:
     - alan `NotRequired`;
     - alan yoksa okuma `messages`'a düşer;
     - kapsam: son koşu girdisinden sonraki `ToolMessage`'lar.
   - Testler: alansız eski checkpoint'ten devam, thread'de önceki koşunun çıktısının kopyalanmaması.

5. [ANAYASA §10 Etki haritası — page_cleanup ile etkileşim] BG.md:119, :128.
   - Sorun: Planda "zaten kesildi" denetimi çerçevenin `context_editing.cleared` işaretine geçiyor. Aynı işareti `page_cleanup` (`ClearToolUsesEdit`, `run_layers.py:49–53`) da koyuyor.
   - Kanıt: `ContextEditingMiddleware` her çağrıda durumun yeni bir `deepcopy`'si üzerinde çalışıyor. Bu yüzden durumda hiç işaretli ileti olmuyor; işaret yalnızca aynı geçişte sayfa temizliğinin kestiği iletide görülür.
   - Bugün `BudgetEdit` `PAGE_CLEARED` metnini `COMPACTED` ile değiştiriyor. Yeni tasarımda o iletiyi atlayacak. Bu bir davranış değişikliği, ama plan sayfa temizliğini "Değişmeyenler" arasında sayıyor.
   - Düzeltme: etkileşim davranış satırı olarak yazılır. Sayfa temizliğinin kestiği çıktı `read_tool_result` listesinde görünecek mi, karar verilir. `PAGE_CLEARED` "adresi yeniden aç" diyor; iki yol çelişmemeli. "İşaretli ileti yeniden kesilmez" testi bu etkileşim üzerinden tanımlanır.

6. [ANAYASA §10 Kayıt, `docs/denetim/README.md` adlandırma] BG.md:323.
   - Sorun: `docs/denetim/<tarih>-bg-adim5-kapi.md` tanımlı bir kayıt türü değil. Adım 5'in yazılıp yazılmayacağı kabul ölçütü ve kapsam kararıdır; ADR-098 ek 5 madde 1 (c) gereği yönetici kapanış kararına girmez.
   - Düzeltme: TL'nin sözüyle `<tarih>-tl-karar-bg-adim5-kapi.md`. Kayıt sunucu ölçüm çıktısını ve K6 (a)/(b) değerlerini içerir.

7. [ANAYASA §10 Etki haritası, ADR-101] BG.md:125.
   - `run_chat` satırında arama komutu `backend/tests`'i kapsıyor, ama `backend/tests/test_eval_patterns.py:296` (`engine_bench.run_chat(None, ...)`) tüketici olarak yazılmamış.
   - Bu çağrı `http=None` geçiyor. İstek yakalama `run_chat` içinde kurulursa kırılır.
   - Düzeltme: satıra eklenir ve "değişmez, çünkü yakalama çağıranda kurulur" ya da güncelleyen sahip ve adım yazılır.

8. [ANAYASA §4.2 tek kaynak; yalnızca adım 5 yazılırsa] BG.md:244–245.
   - Sorun: kademe `room × (100 − context_summary_trigger_pct)/100` formülüyle türetiliyor. Oysa özet kipinde gerçek eşik `min(trigger, history_cap)` (`context_summary.py:120–121`); pay o kipte yanlış hesaplanır.
   - "Özet kapalıysa (0) kademe yok" ayrıca bir yüzde dalı gerektiriyor.
   - Düzeltme: kademe `summary_layer`'ın kullandığı etkin eşikten türetilir (`run_graph` ikisini de biliyor). Özet katmanı yoksa kademe yoktur; yüzdeye özel bir dal yazılmaz.

9. [DÜŞÜK, §10] BG.md:257: Dosyalar tablosunda adım 2 satırında docs/08 yok, adım metninde (:286) var. Eşitlenmeli.

Şartların durumu (önceki kayıt varsa): ilk tasarım kapısı kaydı, önceki kayıt yok.

Plana işlenecek şartlar (yeni plan sürümü, TL'ye gösterilir, yeniden çağrılırım):
- Ş1: Bulgu 1: kısıt anahtarı tüketicileri sahip ve adımla haritada, ya da TL K3 alternatifini seçer.
- Ş2: Bulgu 2: araç listesi tüketicileri (test_agent_runner satırları, build_harness_agent tüketicileri, engine_bench ile koşan setler) haritada; araçsız koşunun kuralı ve testi yazılı.
- Ş3: Bulgu 3: ölçüm tespiti yer tutucudan bağımsız tanımlı ve adım 1'in testinde.
- Ş4: Bulgu 4: kalıcı ad cümlesi, eski checkpoint uyumu, kopyanın kapsamı ve testleri.
- Ş5: Bulgu 5: sayfa temizliği etkileşimi davranış satırı ve test tanımı.
- Ş6: Bulgu 6: adım 5 kapı kaydı TL kararı kaydı biçiminde.
- Ş7: Bulgu 7: `test_eval_patterns.py:296` satırı haritada.
- Ş8: Bulgu 8: kademe etkin eşikten (adım 5 için).

ÖNERİLER (karar etkilemez):
- `read_tool_result`'ın kendi sonuçları `hisar_tool_results`'a kopyalanmasın ve liste kipinde görünmesin. İç içe başvuru ve iki kat saklama önlenir.
- Katman durum güncellemesini yalnızca yeni araç iletisi olduğunda dönsün. Postgres checkpointer değişen her kanal sürümü için tam değeri yazar; her model çağrısında güncelleme dönülürse depolama gereksiz büyür.
- Adım 5'teki talimat sırası değişikliği bir istem şablonu değişikliğidir. ai-quality "danışma" yerine commit başına onay versin; set ve eşik zaten var.
- Adım 4'te "yedi başlık metinde var" testi sabiti kopyalıyor. Davranış testi `str.format` güvenliği ve çerçevenin `{messages}` ile biçimlemesidir; asıl ölçüt eval-compaction'dır.
- `--enable-prompt-tokens-details` (K6'daki alternatif) ileride istek başına önbellek ölçümü için ayrı bir devops planı olabilir.

Koşulan testler: koşulmadı. Tasarım kapısında kod yok. Ölçümler `git show`, `git grep`, `sed` ile yapıldı; kurulu paket kaynağı backend/.venv'den okundu. Git durumu değiştirilmedi, `infra/.env` okunmadı.
Doğrulanamayan risk: vLLM v0.30.0'da hibrit (Mamba) model için önek önbelleği davranışı ve metrik adları yerelde doğrulanamaz. Plan bunu doğru biçimde adım 2'de sunucu ölçümüne ve K6 kapısına bağlıyor.
