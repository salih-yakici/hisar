PLAN SÜRÜMÜ: `7484a2bdfae13ab71226c0e11fe34d71768b7201` — `docs/planlar/BGD.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Sürüm 5'in bütün yetenek iddiaları kurulu paketlerin kaynağında doğrulandı: LangChain 1.4.4, langgraph 1.2.12, langchain-core 1.6.9. Durum düzeyinde temizleme çerçevenin `before_model` sözleşmesiyle ve `add_messages`'ın kimlikle değiştirme kuralıyla kuruluyor. Yama, yeni bağımlılık ya da kural kapsamı değişikliği yok. Eksikler tek doğru çözümü olan (A) türü kalemler, aşağıda teslim notu olarak yazıldı.

Plan commit iletisinde `TL onayı: 2026-12-04 — "best practice'e hizala, …"` satırı var. Kodu ana oturumun yazması TL kararıdır, sahiplik bulgusu olarak yazılmadı.

DOĞRULANAN İDDİALAR (birincil kaynak: `backend/.venv` kurulu paketler):
1. Katman sırası ve durumun sonraki katmana görünmesi. Kanıt: `langchain/agents/factory.py:1834-1852`. Her `before_model` ayrı bir grafik düğümü ve düğümler `pairwise` kenarla zincirleniyor. Bir düğümün durum güncellemesi bir sonraki düğüm (`SummarizationMiddleware.before_model`) çalışmadan işleniyor. `run_graph.py:98` listesindeki sıra (store → temizleme → özet → bütçe) düğüm sırasını belirliyor.
2. `add_messages` aynı kimlikli iletiyi yerinde değiştiriyor. Kanıt: `langgraph/graph/message.py:203-225`, satır 225 `merged[existing_idx] = m`. Kimliği olmayan iletiye ekleme sırasında uuid atanıyor (satır 205-208), yani durumdaki her `ToolMessage`'ın kimliği var.
3. Özet durumu sayıyor, bağlam düzenleme yalnızca isteği değiştiriyor.
   - Özet: `summarization.py:448-487`; `token_counter(state["messages"])` sayıyor, `REMOVE_ALL` ile yeniden yazıyor.
   - Bağlam düzenleme: `context_editing.py:250-300`; `wrap_model_call` içinde `request.override(messages=…)`.
   - `ClearToolUsesEdit`'in `keep`'i ileti sayısı, `placeholder`'ı sabit metin. Koşu kapsamı yok. Kendi ara katmanımızı yazma gerekçesi (§6) doğru. Kurulu `langchain/agents/middleware/` altında durum düzeyinde temizleme yapan bir katman yok.
4. Çerçevenin ikinci tetik yolu kapalı (son `AIMessage`'ın bildirdiği `total_tokens`, `summarization.py:604-624`). Bu yol `response_metadata.model_provider` ister. Ölçtüm: `GatewayChatModel`'in hem `ainvoke` hem `astream` yolunda `response_metadata` boş (`{}`). Bu yüzden temizlemeden sonra özet bildirilen sayıyla tetiklenmez; plan madde 3 tutuyor. Mevcut test de bunu kilitliyor: `test_agent_runner.py:1817`.
5. Kopya aynı adımda önce yazılıyor. `ToolResultStore.abefore_model` (`tool_results.py:92-100`) her `before_model`'da bu koşunun okunabilir ve henüz kopyalanmamış bütün araç iletilerini kopyalıyor. Temizleme ayrı ve sonraki bir düğüm olduğu için temizlenen her okunabilir iletinin kopyası var. Okunabilir olmayan iletiler kopyasız ama yer tutucuları doğru yeri gösteriyor: tarayıcıda `PAGE_CLEARED`, okuma sonucunda özgün başvuru.
6. Önceki koşu ve thread davranışı. `abefore_agent` kopyaları yeni girdide sıfırlıyor (`tool_results.py:88-90`). Bu yüzden önceki koşuda temizlenmiş ileti sonraki turda `UNKNOWN_REF` ile açık hata veriyor. Plan madde 2 bunu açıkça yazıyor.
7. Checkpoint ve önek. Durum küçülüyor. İstek öneki yalnızca temizleme olayında ve ilk temizlenen iletiden itibaren değişiyor; özet ise öneki baştan değiştirir. Eski checkpoint'ler (`/history`) özgün içeriği taşımaya devam ediyor. `hisar_tool_results` kanal adı değişmiyor.

BULGULAR (önem sırasıyla): karar etkileyen bulgu yok. Aşağıdaki kalemlerin hepsi ADR-102 madde 2 (A) türünde, teslim notudur.

Şartların durumu (önceki kayıt varsa): sürüm 5 için ilk tur; önceki şart yok.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır):
1. `run_graph.py:96-98` — `ResultClearing` yalnızca hem `ToolResultStore` (okuma aracı) hem özet katmanı varken eklenir. Plan madde 1 yalnızca özet koşulunu yazıyor. Okuma aracı yokken temizleme, kopyası ve okuma yolu olmayan geri dönüşsüz kayıp olur (§1.1; plan "kayıpsız" diyor). Hedefli test: araçsız koşuda ve eşik 0'da katman yok (`test_tool_results.py:217-231` deseni).
2. `tool_middleware.py:251-259` (`restore_trail`), `task_transcript.py:23-28` (`live_steps`), `answer_checks.py:106,117`, `write_gate.py:57` — bu tüketiciler durumdaki `ToolMessage`'ın `artifact`, `name`, `status` ve `additional_kwargs` alanlarını okuyor. Temizleme yalnızca `content`'i ve çerçeve işaretini değiştirir; kimlik ve öteki alanlar aynen kalır (`model_copy(update=…)`, `compact_tool_results` deseni). Planlanan gerçek koşu testine (`InMemorySaver`) bir assert eklenir: temizlenen iletinin `artifact`'ı ve kimliği korunuyor. Böylece kurtarma ve görev adımları kırılmaz.
3. `tool_results.py:111-119` (`read_result`), `:122-134` (`_listing`) — durumda duran ama temizlenmiş iletinin `message.text`'i yer tutucudur. Okumada işaretli iletide kopyaya gidilir. Kopya yoksa: tarayıcıda `BROWSER_REF`, öteki iletilerde `UNKNOWN_REF`. Listede işaretli ileti "bağlamdan çıktı" görünür. Bu plan madde 2'nin uygulamasıdır; yer tutucu metnin model tarafından "özgün sonuç" diye okunmadığı testle ölçülür.
4. `token_budget.py:27-67` — temizleme, `compact_tool_results`'ın ikinci sırasına girmeden son turu ve önceki koşuları korur. Bayrak parametresiyle değil, ayrı fonksiyonla ya da girdiyi daraltarak yapılır (§4.2, bayrak parametresi yok). `_placeholder` ortak kalır (§6 madde 0). Sayım özetle aynı `TOKEN_COUNTER` ile, tetik `trigger_tokens`'ta, hedef `summary_keep_tokens`'ta yapılır.
5. `backend/tests/test_eval_compaction.py:187-197` (`test_summary_in_run_drops_messages_and_summary_request_is_not_counted`) — senaryo (6 × 9000 karakter ardışık araç) sürüm 5'te temizlemeye düşer ve özet tetiklenmez; bu yüzden test kırılır. Testin assert'leri aynen kalır: `summaries >= 1`, `cuts == 0`, ileti sayısının azalması, önek olayı. Değişebilecek tek şey koşu içi özet yolunu yeniden çalıştıran senaryo ya da fikstürdür; commit iletisinde `Tüketici:` satırıyla, gerekçesiyle yazılır. `:200-222` (`cuts == 0`, tur başına özet) ölçülür, beklentisi gevşetilmez. Raporun "kesme" sayımı artık durum temizlemesini de içerir (analiz yalnızca istekleri görür). Adım 11 raporunda bu tek cümleyle yazılır; kabul ölçütü değişmez.
6. Belge tüketicileri. Plan yalnızca docs/07'yi listeliyor; ölçtüklerim:
   - `docs/07-ajan-katmani.md:173-174`: "Kesme yalnızca modele giden isteği değiştirir; tam çıktı koşunun grafik durumunda kalır" — artık doğru değil.
   - `docs/07-ajan-katmani.md:176-178`: katman sırasına temizleme girer.
   - `docs/07-ajan-katmani.md:186-193`: O2 cümlesi kalkar. "Aynı thread'de özetlenmemiş eski ileti ref ile okunabilir" cümlesi, temizlenmiş eski tur iletisinin okunamadığını söyleyecek biçimde düzeltilir.
   - `docs/19-ajan-harness.md:77-79`: planda yok, güncellenir.
   - Test açıklamasında "katman sırası üründeki gibi (kopya → özet → bütçe)" yazan iki yer ürün sırasıyla hizalanır ya da açıklama düzeltilir: `test_tool_results.py:301-316` ve `test_agent_runner.py:1806-1810`.
7. Dış yüzey ve saklanan veri. `thread_service.py:91-101` (`state_out`), `/threads/{id}/state` ve `/history` dökümlerinde temizlenen araç iletisi yer tutucuyla görünecek. Şema ve kod değişmiyor; `_HIDDEN` (satır 28) `response_metadata`'yı dışarı vermiyor, işaret dışarı sızmıyor. docs/03 (satır ~2111) "LangGraph dökümü" diyor; içerik sözü yok, bugün özet de durumu yeniden yazıyor. Etki haritasına "dış yüzey: değişmez, gerekçe bu" satırı ve docs/07'ye bir cümle yazılır. Çerçeve işareti (`response_metadata.context_editing.cleared`) checkpoint'te saklanır; bu da docs/07'de ve katmanın açıklamasında, `hisar_tool_results` cümlesinin yanında belirtilir.
8. O1/O2 geri alma. `SUMMARY_PROMPT` (`context_summary.py:22-50`) ve `READ_TOOL_RESULT_SCHEMA` metni `git show c56e0707^:<yol>` ile bayt bayt aynı olur. Silinen assert'ler yalnızca kaldırılan O1/O2 metnine ait olanlardır. Önceki tur davranış testleri (açık hata) aynen kalır (`test_tool_results.py:143-171`).
9. §7.7 — yeni katman içerik loglamaz. Loglanırsa yalnızca sayı (temizlenen ileti sayısı, jeton) ve sabit olay adı kullanılır (`test_read_logs_no_content` deseni).
10. `apps/agent_service/dependencies.py:171` — ölçüm ajanında özet yok, bu yüzden temizleme de yok. Planın "yalnızca imza" ifadesine karşın burada değişiklik gerekmiyor; dokunulmazsa haritada gerekçe "değişmez" olarak yazılır.

ÖNERİLER (karar etkilemez):
- Temizleme, durum düzeyinde olduğu için yalnızca koşu içinde kayıpsız. Sonraki turda temizlenmiş araç değeri ne okunabiliyor ne özete giriyor; sürüm 4'te özet bu değeri metne yazabiliyordu. Anthropic'in context editing'i isteği düzenler, istemci geçmişi tam kalır; buradaki durum yeniden yazımı bu yönden farklı. Çok turlu ölçümde (özet tutma 72/72, geri dönüş) tur arası araç değeri kaybı ayrı satırla izlenmeli. Gerekirse, temizlenen iletilerin kopyalarını thread boyunca tutmak TL'ye ayrı soru olarak götürülmeli (saklanan veri büyür).
- Geçit iletisi ileride `model_provider` taşırsa (sağlayıcı değişimi) özetin ikinci tetik yolu açılır. Temizlemeden hemen sonraki çağrıda özet, önceki isteğin bildirdiği sayıyla tetiklenir. `test_agent_runner.py:1817` bu varsayımı kilitliyor; varsayım docs/07'de de yazılmalı.

Koşulan testler: pytest koşulmadı (tasarım kapısı). Yalnızca ölçüm için `GatewayChatModel`'in `ainvoke` ve `astream` çıktısında `response_metadata` incelendi (`PYTHONPATH=. uv run python …/scratchpad/prov.py` → `invoke {}` / `stream {}`, çıkış 0).

Doğrulanamayan risk: plandaki benzetim (`scratchpad/bg-teshis/bgd_v5_sim.py`, 0/4 → 4/4) bu çalışma alanında yok, doğrulanamadı. Kabul, sunucu ölçümüne bağlı.

Başvurulan dosyalar (worktree `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd`):
- `backend/modules/harness/services/{tool_results,token_budget,run_graph,context_summary,tool_middleware,task_transcript,thread_service}.py`
- `backend/apps/agent_service/dependencies.py`
- `backend/tests/test_eval_compaction.py`
- `backend/tests/modules/harness/{test_tool_results,test_agent_runner}.py`
- `docs/07-ajan-katmani.md`, `docs/19-ajan-harness.md`, `docs/03-api-sozlesmesi.md`
- `backend/.venv/lib/python3.12/site-packages/{langchain/agents/factory.py,langchain/agents/middleware/summarization.py,langchain/agents/middleware/context_editing.py,langgraph/graph/message.py}`
