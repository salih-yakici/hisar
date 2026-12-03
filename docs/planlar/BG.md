# BG — Bağlam yönetimi: kayıpsız araç çıktısı, başlıklı özet ve ölçümü, önek önbelleğine uygun kesme

**Durum: sürüm 10 (2026-12-03). Dal `claude/bg` (main d11c0db4'ten).**

- Sürüm 1 @ 07a156f6: TL onayı 2026-12-03 — "denetmene gönder" (K1–K7 önerileriyle). Denetmen kararı ŞARTLI UYGUN
  (`docs/denetim/2026-12-03-bg-tasarim.md`, commit 4e33fc49).
- Sürüm 2 @ e2e5a652: Ş1–Ş8 ve öneriler işlendi. TL onayı 2026-12-03 — "Onayla, denetmene gönder" (K3′, K4′, K5′
  dahil). Denetmen 2. tur kararı ŞARTLI UYGUN (`docs/denetim/2026-12-03-bg-tasarim-2.md`, commit f188d398).
- Sürüm 3'te yalnızca Ş9, Ş10 ve Ş11 işlendi; ayrıntısı § "Şart → madde (sürüm 2 kaydı)" tablosunda. Kapsam
  değişmedi.
- **K3′'nün gerekçesi düzeltildi (Ş11); önerinin kendisi değişmedi.** TL K3′'yü düzeltilmiş gerekçeyle yeniden görür.
- Sürüm 3 @ 6a3f5913: TL onayı 2026-12-03 — "Evet, denetmene gönder" (K3′: tamamıyla geri çağrılır, yer gerekirse
  mevcut özet ve kesme açar, ayrı okuma sınırı yok). Denetmen 3. tur kararı ŞARTLI UYGUN
  (`docs/denetim/2026-12-03-bg-tasarim-3.md`).
- Sürüm 4'te yalnızca Ş12 işlendi (Bugün › 1 fiilî sınır tabloları) ve denetmenin bir önerisi alındı: adım 3'te
  ai-quality onayı.
- Sürüm 4 @ 58874a82: TL onayı 2026-12-03 — "Evet, gönder".
- TL kararları (sürüm 4 üstüne):
  - adım 4 kapsamdan çıktı, K7 düştü (`docs/denetim/2026-12-03-tl-karar-bg-adim4-cikar.md`);
  - adım 5 yapılacak, K6 kapısı tuttu (`docs/denetim/2026-12-03-tl-karar-bg-adim5-kapi.md`).
- Sürüm 5: adım 3 uygulanırken iki plan dışı tüketici çıktı; agent-engineer durdu, kod commit edilmedi. Sürüm 5'te
  şunlar işlendi:
  - `backend/tests/test_eval_compaction.py:124–139` için yeni adım 3a;
  - `ToolTrace`'in adım yazmayan araca "failed" yazması (adım 3'e eklendi, K8);
  - iki TL kararı.
- Sürüm 5 @ 8064a38a: TL onayı 2026-12-03 — "Sonuca göre başarılı/başarısız (Önerilen)" (K8 B). Denetmen 5. tur
  kararı ŞARTLI UYGUN (`docs/denetim/2026-12-03-bg-tasarim-5.md`; tek şart Ş13).
- Sürüm 6 @ ef690d7e ve sürüm 7: K8 (a) "hata işaretli ileti" kuralı ve onun `WriteGate` / bellek / `ToolTrace` ekleri
  (Ş13, Ş14). TL onayları: 2026-12-03 — "(a) Hata işaretli ileti (Önerilen)" ve "Evet, gönder (Önerilen)". Denetmen
  kayıtları `docs/denetim/2026-12-03-bg-tasarim-5.md` ve `-6.md`. **Bunların hepsi sürüm 8'de TL kararıyla kalktı**
  (aşağıda).
- **Sürüm 8, sadeleştirme (TL, 2026-12-03):**
  - TL'nin sözleri: "Yazma onayı katmanında reddedilen ya da not düşülen işlemlerin iletileri de hata işaretli dönecek.
    bu böyle olmamalı, reddedildi şeklinde yönetilmeli." ve "çok fazla mı tur ekledik? Daha sade mi olmalı?"
  - Seçim: "Okuma kendi adımını yazsın (Önerilen)".
  - K8 ve sürüm 6–7'nin getirdikleri kalktı.
  - `read_tool_result` `search_tools` gibi kendi adımını yazıyor; ön yüz etiketi için küçük adım 3b eklendi.
  - Adım 3a aynen kalıyor.
- Sürüm 8: TL onayı 2026-12-03 — "Evet, gönder (Önerilen)".
- **Sürüm 9:** adım 5 uygulanırken iki plan dışı tüketici çıktı (kod çalışma ağacında, commit yok). TL önceden onayladı:
  2026-12-03 — "Onayla, sürüm 9 (Önerilen)". Sürüm 9'da yalnızca şunlar değişti:
  - `test_eval_compaction.py` beklentisi;
  - docs/19 §3.1 bölüm sırası;
  - denetmen 8. tur DÜŞÜK bulgusu ("ön yüz değişmiyor" → 3b ile tutarlı);
  - Sonraya'ya bir cümle.

- Sürüm 9: TL onayı 2026-12-03 — "Onayla, sürüm 9 (Önerilen)".
- **Sürüm 10:** yalnızca teslim kapısının Ş15'i işlendi (`docs/denetim/2026-12-03-bg-teslim.md`). Gerçekleşen iki
  uygulama ayrıntısı plana bağlandı:
  - adım 3b tek etiket (a7128f56);
  - özet tespiti (afa68944).
  - Ayrıca adım 5 test satırı gerçekleşene eşitlendi (66b14974).
  - Ş16 gereği bu ikisi yönetici kapanış kararı olarak değil, plan sürümüyle bağlanır. Yetki kaydı:
    `docs/denetim/2026-12-03-tl-karar-bg-kapanis.md`, TL 2026-12-03 — "İkisini de onayla (Önerilen)".

TL onayı (sürüm 10): 2026-12-03 — "İkisini de onayla (Önerilen)".

- **Kaynak (TL, 2026-12-03):** Hisar harness'ı Claude Agent SDK, OpenAI Codex, AWS AgentCore, Vertex Agent Engine /
  ADK, OpenHands, opencode, deepagents ve Letta ile karşılaştırıldı; TL "plan çıkart" dedi. Kapsam yöneticinin önerdiği
  ilk üç iş: (1) kayıpsız araç çıktısı boşaltma, (2) başlıklı özet ve ölçümü, (3) önek önbelleğine uygun bağlam
  düzenleme. Küçük tutulacak.
- **Boyut:** küçük-orta. Adımlar 1, 2, 3a, 3, 3b ve 5. Adım 4 TL kararıyla çıkarıldı; adım 5'in kapısı tuttu.
  - Yeni bağımlılık, göç ve yeni kısıt anahtarı yok.
  - Var olan kısıt anahtarlarının anlamı değişmiyor.
  - Dış şema değişmiyor. Ön yüzde yalnızca okuma adımının etiketi eklenecek (adım 3b).
- **Sıra ve çakışma:**
  - BB (main'de @ 4ea05fb8, kapalı) ile dosya ortaklığı yok.
  - AM2 (`docs/planlar/AM2.md`, özet), ADR-032 (bütçe), H20 adım 4 (`BudgetEdit`) ve TA (`page_cleanup`) kapanmış
    planlardır, tarihçedir. Açık plan yok.
  - Uygulamada her adım etki haritasını güncel HEAD'de yeniden ölçer. Fark çıkarsa durur ve yöneticiye bildirir.

## Bugün (ölçüldü, HEAD d11c0db4)

**1. Araç çıktısının kaybı: iki ayrı yol var**

- **Bütçe kesmesi.** `backend/modules/harness/services/harness.py:251–267` `BudgetEdit`, bütçe (`room`) aşılınca
  `token_budget.py:24–38` `compact_tool_results` ile en eski araç çıktılarını sabit yer tutucuya çeviriyor (sonuncusu
  hariç).
  - Yer tutucu `domain/context.py:11` `COMPACTED`. Başvuru taşımıyor, geri okuma aracı da yok.
  - **Çerçevenin kaynağından:** LangChain 1.4.4 `langchain/agents/middleware/context_editing.py`, `:270–274` (akışsız)
    ve `:296–300` (akışlı). Düzenleme her çağrıda durumun yeni bir `deepcopy`'sinde yapılıyor ve yalnızca istek
    değişiyor (`request.override(messages=…)`).
  - Yani **tam içerik koşunun durumunda (`state["messages"]`) duruyor.** Checkpoint'li koşuda kalıcı, checkpoint'sizde
    koşu boyunca bellekte. Model yalnızca görmüyor ve geri dönemiyor.
  - Aynı nedenle durumda hiçbir zaman "kesildi" işaretli ileti olmuyor. İşaret yalnızca aynı geçişte önceki bir
    düzenlemenin kestiği iletide görülür.
- **Özet.** `context_summary.py:50–60` `SummarizationMiddleware`. Kaynak: `summarization.py:448–487` `abefore_model`.
  - Eşik aşılınca durumu `RemoveMessage(REMOVE_ALL_MESSAGES)` + özet + son `keep` ileti ile değiştiriyor.
  - **Özetlenen araç çıktıları durumdan da siliniyor.** Kayıp kalıcı; bilgi yalnızca özetin içinde kalıyor.
- **Hangisi daha sık (kaynaktan çıkarım; adım 1 ölçümüyle doğrulanır).** Özet daha sık siliyor olmalı:
  - Özet bütçenin %70'inde tetikleniyor (`infra/limits.toml:84` `context_summary_trigger_pct = 70`) ve her model
    çağrısından önce bakılıyor. `BudgetEdit` ise %100'de tetikleniyor.
  - Özetten sonra son 8 ileti kalıyor (`context_summary_keep = 8`).
  - Tek araç çıktısı kaynağında sınırlı:
    - `browser_result_chars = 12000`, `document_result_chars = 8000`, `code_output_chars = 6000`
      (`infra/limits.toml:100–104`);
    - MCP için `TOOL_OUTPUT_LIMIT = 8000` karakter (`modules/connections/contract/__init__.py:71`; kesme
      `harness/adapters/litellm_mcp.py:78`).
  - Bu sınırlarla son 8 ileti bütçeyi (≈ 65536 − 8000 − 1024 − sabit kısım) nadiren aşar.
  - **Risk (ölçülecek):** `keep=("messages", 8)` ileti sayısına göre. Özetten sonra kalan 8 ileti eşiği hâlâ aşıyorsa
    sonraki çağrıda yeniden özetlenir (`summarization.py:626–667`). Bu, araç yoğun koşuda art arda özet demektir.
- **Saklanan çıktıyı aynen okumanın güvencesi (ölçüldü; Ş11 ile düzeltildi).**
  - `compact_tool_results` yalnızca **bütün iletilerdeki son** araç iletisini korur (`token_budget.py:26,29`,
    `tool_positions[:-1]`).
  - Paralel araç çağrılarında sonuncu olmayan çıktılar ilk model çağrısında kesilmiş olabilir. Yani modele hiç tek
    başına sığmamış olabilirler. Örnek `test_context_budget.py:29–33`: ardışık t2 ve t3'te t2 ilk geçişte kesiliyor.
  - Bu yüzden sürüm 2'deki "her çıktı bir kez tek başına sığmıştır" önermesi yanlıştı.
  - **Doğru güvence:**
    - Aynen okuma, özgün aracı aynı argümanlarla yeniden çağırmakla aynı bütçe etkisini taşır. Okuma sonucu en son
      araç iletisidir ve korunur; öteki çıktılar gerekirse kesilir.
    - Yine sığmazsa koşu açık `context_too_long` ile biter (`harness.py:262–263`).
    - Sessiz kayıp ya da kırpma olmaz. Kesilmiş büyük bir çıktıyı okumak, süren bir koşuyu bu hataya düşürebilir; bu
      risk bugün aynı aracı yeniden çağırmakla aynıdır.
  - **Kaynağında karakter tavanı olan araçlar:**

    | Araç | Tavan | Kaynak |
    |---|---|---|
    | Tarayıcı | `browser_result_chars = 12000` | `infra/limits.toml:100` |
    | `get_document` | `document_result_chars = 8000` | `infra/limits.toml:103` |
    | Kod | `code_output_chars = 6000` | `infra/limits.toml:104` |
    | MCP | `TOOL_OUTPUT_LIMIT = 8000` | `connections/contract/__init__.py:71` |
    | `ask_assistant` | `DELEGATE_ANSWER_MAX = 6000` karakter + en çok 8 kaynak adı | `run_result.py:31,118–120` |
    | `sub_task` | `subtask_output_chars = 6000` | `infra/limits.toml:95`, `subtask_tool.py:65,167` |

  - **Kaynağında karakter tavanı olmayan harness araçları ve fiilî sınırları (ölçüldü):**

    | Araç | Fiilî sınır | Kaynak |
    |---|---|---|
    | `search_documents` | En çok 8 parça; parça boyu bilgi modülünün parçalama ayarı | `toolbox.py:23` `SEARCH_TOP_K_MAX = 8`, `:239` |
    | `list_documents` | Asistanın koleksiyonlarındaki doküman sayısı kadar satır; dolaylı sınır `documents_per_collection` | `toolbox.py:253–258` |
    | `read_skill` | Gövde `skill_body_max_chars = 20000`; ek dosyalar `skill_files_max = 10` dosya ve toplam `skill_total_max_bytes = 262144`. Tek dosyanın karakter tavanı yok: tek ek dosya bütçeyi aşabilir ve koşu bugün de `context_too_long` ile bitebilir | `infra/limits.toml:50–52`, `toolbox.py:200–214` |
    | `recall` | `memory_recall_top_k` (5) × `memory_note_chars` (500) | `long_memory.py:115–135` |
    | `search_tools` | `search_tools_results` (5) × açıklama 1000 karakter | `run_graph.py:112` |
    | `calculate` | kısa | — |
- **Tarayıcı sayfaları.** `run_layers.py:49–53` `page_cleanup`, çerçevenin hazır `ClearToolUsesEdit`'i:
  `trigger = browser_history_tokens` (30000), `keep = 3`, sabit `PAGE_CLEARED` ("gerekiyorsa adresi yeniden aç",
  `domain/browser.py:26`).
  - Aynı `ContextEditingMiddleware` içinde `BudgetEdit`'ten önce koşuyor (`harness.py:273`).
  - Bugün `BudgetEdit`, aynı geçişte `PAGE_CLEARED` yapılmış iletinin metnini `COMPACTED` ile değiştiriyor. Nedeni:
    yalnızca metin eşitliğine bakıyor (`token_budget.py:32`).
- **docs/19 §3.3 (`docs/19-ajan-harness.md:76–77`) ile kod uyuşmuyor.** Belge "büyük çıktı sandbox dosyasına yazılır,
  modele özet + yol gider" diyor; kodda bu yok.
  - Sandbox her kanalda yok. Kalıcı çalışma alanı yalnızca portal sohbetinde (`infra/limits.toml:108`, H13).
  - Kod çalıştırma kapalı asistanda sandbox açılmıyor (`run_prepare.py:79–80`).
- **Dış yüzeye sızma yolu yok.** Agent Protocol thread durumu dışarıya yalnızca `messages`'ı veriyor
  (`thread_service.py:91–101` `state_out`; mühürlü asistanda `_conversation_only`).
- **Checkpoint yükleme.** LangGraph `pregel/_checkpoint.py:229–249` `channels_from_checkpoint` kanalları grafiğin
  tanımından kuruyor:
  - checkpoint'te olup grafikte olmayan kanal yok sayılıyor;
  - grafikte olup checkpoint'te olmayan kanal boş başlıyor (Ş4 uyumu).
- **Ön arama** yalnızca asistanın araçlarında `search_documents` varken koşuyor (`run_prepare.py:148`). Araç listesi
  boş bir koşuda durumda araç çıktısı oluşamaz (Ş2).

**2. Özet istemi bugün de başlıklı, konuşma özeti de aynı istemi kullanıyor**

- `context_summary.py:23–47` `SUMMARY_PROMPT` dört başlık taşıyor: AMAÇ, ÖZET, ÜRETİLENLER, SIRADAKİ.
  - "Kullanıcının verdiği bilgileri olduğu gibi koru" cümlesi ÖZET başlığının içinde.
  - Ayrı başlığı olmayanlar: sözlü kısıt / tercih, kararlar, kaynaklar, açık işler.
- **Konuşma özeti (`conversation_summaries`) aynı istemi kullanıyor.** Ayrı istem yok. Yol:
  - portal özet kipinde `run_graph.py:87–88` `summary_layer(…, history_cap)` aynı `SummarizationMiddleware`'i kuruyor;
  - özet `run_resume.py:92` `new_summary` ile `metadata.context.summary`'ye yazılıyor;
  - oradan `conversations.py:214–215` `set_summary` → `pg_conversations.py:113–117`.
- **Etkin özet eşiği.** `context_summary.py:117–121`: özet kipinde `min(bütçe × %trigger, chat_history_tokens)`, öteki
  durumlarda `bütçe × %trigger`. Eşik 0 ise özet katmanı yok (`:56–57`).
- **İstem metnine bağlı test yok.** `test_agent_runner.py:1663` yalnızca betikli cevapta "## AMAÇ" taşıyor.
- **Bugünkü ölçüm.** `make eval-patterns` uzun sohbet tek olgu ve tek soruyla ölçüyor (`evals/patterns/run_eval.py:314–330`,
  `scenarios.yaml:429–446`; gerçek motor `evals/engine_bench.py:183–209` `run_chat`).
  - `run_scenario` (`engine_bench.py:160–180`) özet, kesme ve iç araç sayısı dönmüyor.
  - `client.calls` yalnızca sahte bağlı sisteme giden çağrıları içeriyor.

**3. Önek (prefix) kararlılığı**

- **Model sunucusu.** vLLM `v0.30.0` (`infra/models.toml:33`), `--enable-prefix-caching` (`:60`). Model hibrit (Mamba)
  (`:57–58`).
  - Önek önbelleğinin bu modelde nasıl davrandığı yerelde doğrulanamıyor; birincil kaynak sunucudaki `/metrics`
    (adım 2).
- **Pano.** Grafana GPU panosunda ilk token süresi p95 (`build_dashboards.py:196–199`) ve KV doluluğu (`:194`) var.
  Önek önbelleği isabet paneli yok (`git grep -n "prefix_cache" -- infra/observability` → 0).
- **Zaten önek dostu olanlar.** Saat notu her çağrının sonuna ekleniyor, duruma yazılmıyor (`domain/prompt.py:100–104`,
  `harness.py:179–180`). Düzeltme ipucu da sona ekleniyor.
- **Bölüm sırası** (`domain/prompt.py:160–173` `compose`): Platform → Kurum → Asistan → **Ortam** → **Skill'ler**.
  - Ortam günün tarihini, seçilen bağlantıları, ipuçlarını ve soruya göre getirilen bellek notlarını taşıyor
    (`run_prepare.py:99`, `long_memory.py:267–274`).
  - Asistan başına sabit olan Skill dizini, değişken Ortam'ın arkasında kalıyor.
- **Araç listesi** `run_prepare.py:107–109`'da kuruluyor.
  - MCP araçları soruya göre seçiliyor (`:68–70`, ADR-048). `search_tools` koşu içinde araç açabiliyor
    (`harness.py:174`).
  - Sonuç: liste turlar arasında değişiyor, koşu içinde de ender olarak değişiyor.
- **`BudgetEdit` her çağrıda baştan hesaplanıyor** ve "sığacak kadar" kesiyor.
  - Konuşma büyüdükçe her çağrıda bir eski çıktı daha kesilebilir; önek o noktadan bozulur.
  - Kaynak ölçüsüne göre bu yol nadiren tetikleniyor (madde 1).
- **Özetin etkisi.** Özet konuşmanın başını yeniden yazar ve önek o an bozulur. Özet art arda tetikleniyorsa önek her
  çağrıda bozulur.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Eski araç çıktısını modelden kaldırmak | LangChain 1.4.4 `ContextEditingMiddleware` + `ClearToolUsesEdit` (`context_editing.py:57–155`: `trigger`, `clear_at_least`, `keep`, `clear_tool_inputs`, `exclude_tools`, `placeholder`). Yer tutucusu **sabit metin**, başvuru taşımıyor. Kestiği iletiye `context_editing.cleared` işareti koyuyor | Çerçevenin `ContextEdit` protokolü kalıyor; `BudgetEdit` onun uygulaması (H20 adım 4). Değişen yalnızca yer tutucu: iletiye özgü başvuru taşıyacak. Aynı geçişteki işaret, sayfa temizliğiyle uyum için okunacak |
| Büyük ya da düşen çıktıyı boşaltıp geri okutmak | deepagents 0.7.23 `FilesystemMiddleware`. Yığında yok; kaynağı yerel uv önbelleğinde incelendi (`deepagents/middleware/filesystem.py:1731–1872`): `tool_token_limit_before_evict = 20000`, `/large_tool_results/<id>`, `StateBackend`. H20 adım 1'de kaldırılmıştı (ANAYASA §14, ADR-059) | **Desen alınıyor, kütüphane alınmıyor:** başvurulu yer tutucu, okuma aracı, saklama grafik durumunda. Kütüphaneyi geri almak çakışan bir araç setini (`ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep`) getirir ve §14 değişikliği ister (K1-D) |
| Araç içinden koşunun durumunu okumak | LangGraph `ToolRuntime` (`langgraph/prebuilt/tool_node.py:1663`; `state` ve `tool_call_id` taşıyor), harness'ta zaten içe aktarılıyor (`tool_middleware.py:27`) | Hazır mekanizma kullanılıyor. Ayrı depo ya da kiracı süzgeci gerekmiyor |
| Özetin sildiği araç çıktısını korumak | Çerçevenin `SummarizationMiddleware`'inde saklama seçeneği yok (`summarization.py:262–405`). deepagents'ın özet katmanı geçmişi dosyaya boşaltıyor ama yığında yok | Kendi küçük katmanımız (§6 madde 3): `before_model` kancası, durum alanı (`HisarState` deseni, §6.1 Ç3). Kancalar liste sırasıyla zincirleniyor (`langchain/agents/factory.py:1834–1852`, denetmen doğruladı); bu katman özetten önce koşar. Özet sınıfı değişmiyor, alt sınıf yazılmıyor |
| Okuma tavanı | Yeni anahtar; `document_result_chars`'ı yeniden kullanmak; saklanan metni aynen döndürmek | **Aynen döndürmek (K3′).** Okuma, özgün aracı yeniden çağırmakla aynı bütçe etkisini taşır. Sığmazsa koşu açık `context_too_long` ile biter; sessiz kayıp yok (Bugün › 1, Ş11). Yeni anahtar gerekmiyor, var olan anahtarların anlamı değişmiyor |
| Başlıklı özet | `SummarizationMiddleware(summary_prompt=…)` | Yalnızca istem metni değişiyor |
| Ölçüm | `engine_bench.run_chat` / `run_scenario`, `experiments.py`; `httpx.AsyncClient(event_hooks=…)` (yığında) | §6 madde 0: yeniden kullanılıyor. Yakalama çağıranın verdiği istemcide (Ş7) |
| Önek önbelleği ölçümü | vLLM Prometheus sayaçları (kazınıyor). İstek başına `cached_tokens` (`--enable-prompt-tokens-details`; v0.30'da varlığı sunucuda doğrulanmalı). İstemci tarafında ortak önek oranı | Pano (adım 2) ve istemci tarafı oran (adım 1). `cached_tokens` ileride ayrı bir devops planı (Sonraya) |
| Toplu kesme | `ClearToolUsesEdit.clear_at_least`: yalnızca alt sınır; durum her çağrıda tam geldiğinden kestiği küme büyümüyor, bütçeyi garanti etmiyor | `BudgetEdit`'e kademe ekleniyor. Kademe özetin etkin eşiğinden türetiliyor (K5, Ş8) |

Yeni bağımlılık yok (§8).

## Etki haritası (§10, ADR-101)

| Değişen ad / davranış | Arama | Tüketiciler | Güncelleyen / adım |
|---|---|---|---|
| `COMPACTED` sabiti iletiye özgü yer tutucuya dönüşür (`compacted(ref, araç, karakter)`). "Kesildi mi" denetimi metin eşitliğinden çerçevenin işaretine geçer | `git grep -n "COMPACTED" -- backend evals` | `token_budget.py:18,32,35`; `test_context_budget.py:4,33,34,53`; `test_harness.py:178,194` (agent-engineer, 3). **Sürüm 5 (plan dışı çıkan tüketici):** `backend/tests/test_eval_compaction.py:124,134,139` `COMPACTED`'i içe aktarıyor ve gövdede metnini bekliyor; adım 3'te `ImportError` verir. Kaldırmada önce tüketici (§7.9), yani adım 3a, adım 3'ten önce | ai-quality, 3a; agent-engineer, 3 |
| **`read_tool_result` kendi adımını yazar (sürüm 8, TL sadeleştirmesi; K8 kaldırıldı)** | `git grep -n "add_step(\|Step(" -- backend/modules/harness/services` | `search_tools` deseni: `harness_tools.py:59` `run.add_step(Step(SEARCH_TOOLS, …))`. Okuma aracı `run.add_step(Step(READ_TOOL_RESULT, {"ref": ref}, ok, error))` yazar. Liste kipinde argüman `{}`. Adım girdisinde içerik yok, yalnızca başvuru var; `count` ve `empty` verilmez. Başarılı okuma `ok=True`; bilinmeyen ya da tarayıcı başvurusu `ok=False, error="failed"`, modele açık hata metni gider. Adım `ToolRun.add_step` (`tool_middleware.py:140–147`) üzerinden yazılır: mühürlü asistanda `seal_step` uygulanır ve adım akışa yayılır. **Koşu izi:** adım yazıldığı için `ToolTrace` (`tool_middleware.py:229`) izi adımdan kurar; adım yazmayan araçlar için "failed" yolu bu araçta hiç işlemez. `ToolTrace`, `hisar_tool`, bellek araçları ve `WriteGate` **değişmez** | agent-engineer, 3 |
| **Davranış — okuma adımının tüketicileri** | `git grep -n "result\.steps\|DOCUMENT_READS\|GROUNDED_WITHOUT_SOURCES\|GROUNDED_PREFIXES" -- backend/modules/harness` | **Kaynak koruması:** `domain/grounding.py:18,20,21` (`DOCUMENT_READS` = `search_documents`, `get_document`; `GROUNDED_WITHOUT_SOURCES` = `list_documents`, `calculate`; `GROUNDED_PREFIXES` = `mcp:`, `assistant:`, alt görev). `read_tool_result` hiçbirinde yok; `searched`, `_anchored`, `ungrounded` ve `undecided` sonucu değişmez (`run_layers.py:168,173`, `run_result.py:147`, `retrieval_router.py:102`). **Değişmez.** **Alt görev çağrı hakkı:** `subtask_tool.py:97` `_calls_used` adımları sayar; okuma da bir çağrı sayılır (`search_tools` gibi). Kod değişmez. **Koşu özeti:** `agent_runner.py:277,290` adımlar `runs.tool_calls`'a yazılır; `pg_run_stats.py:117–118` yalnızca `mcp:` adımlarını sayar. **Değişmez.** **Yanıt:** `run_result.py:66–75` `metadata.steps`'te yeni bir `tool` değeri. Alan serbest metin, dış şema değişmez. **Kurtarma:** `run_trail.pack`/`unpack` adımı olduğu gibi taşır. **Değişmez.** **Tur ve araç başına sınır:** adım değil, çağrı sayılır; davranış satırı aynı | — |
| **Ön yüz adım etiketi (sürüm 8)** | `git grep -n "search_tools" -- frontend/src/components/shared/chat/steps.tsx` | `frontend/src/components/shared/chat/steps.tsx:313` `stepLabel` `case "search_tools"` deseni: `case "read_tool_result"` tek ve tarafsız bir etiket verir: "Önceki araç sonuçlarına yeniden baktı" (İngilizcesi "Looked back at earlier tool results"). `ref`'e göre dal yoktur (sürüm 10, Ş15). Gerekçe: `seal_step` mühürlü asistanda argümanları boşaltıyor, iki etiket orada yanlış etiketi gösteriyordu. Karşılıkları `frontend/src/locales/en/chat.json`'a eklenir. **"sonuç boş" eki (`:113`) ve "{{count}} kayıt" eki (`:114–118`) uygun değil.** Adım `empty` ve `count` taşımadığı için ikisi de kendiliğinden görünmez; `search_tools` gibi ad dışlaması gerekmez. Başarısızlıkta `:111` `failureLabel(s.error)` "failed" etiketini gösterir. Etiket olmadan da kırılma olmaz: araç adı serbest metindir, `enumMap` değildir; `default` dalı adı gösterir | frontend-engineer, 3b |
| `compact_tool_results` / `BudgetEdit` / `context_budget` (yer tutucu; imza ekleme ile) | `git grep -n "compact_tool_results\|BudgetEdit\|context_budget(" -- backend evals` | `harness.py:251–274`; `run_graph.py:91`; `apps/agent_service/dependencies.py:164`; `test_context_budget.py`; `test_harness.py:177–194` | agent-engineer, 3 |
| **Davranış — sayfa temizliğiyle etkileşim (Ş5).** Aynı geçişte `page_cleanup`'ın işaretlediği ileti artık yeniden kesilmez; `PAGE_CLEARED` kalır. Bugün `COMPACTED`'e dönüyordu; iki metin de kısa, bütçe farkı önemsiz. Tarayıcı araçlarının çıktısı (`domain/browser.py:29` `SCHEMAS` adları) okuma aracının dışında kalır ve katman onları kopyalamaz. Gerekçe: sayfa güncel hâliyle yeniden açılır, `PAGE_CLEARED` ile çelişki olmaz. `BudgetEdit` tarayıcı çıktısını keserse `PAGE_CLEARED` koyar | `git grep -n "PAGE_CLEARED\|page_cleanup" -- backend` | `run_layers.py:26,49–53`; `run_graph.py:89,91`; `test_browser_tools.py:10,197` (yalnızca `page_cleanup`, **değişmez**) | agent-engineer, 3 |
| Yeni durum alanı `hisar_tool_results` (bkz. Kalıcı ad) ve yeni `ToolResultStore` katmanı | `git grep -n "hisar_opened\|HisarState" -- backend` | `harness.py:125–133` (`HisarState`, değişmez; yeni katmanın kendi `state_schema`'sı); `run_graph.py:90–93` katman listesi; `dependencies.py:164`; thread dışa veri `thread_service.py:91–101` yalnızca `messages` döndürür, **değişmez** | agent-engineer, 3 |
| Yeni araç `read_tool_result`: yalnızca koşunun araç listesi boş değilse eklenir ve koşu başında sabittir (K4, Ş2) | `git grep -n "harness_tools=\|SEARCH_TOOLS_SCHEMA\|r.tool_schemas" -- backend` | `run_prepare.py:107–110` (şema, `r.fixed`), `:144` `harness_tools` kümesi; `run_graph.py:71` `allowed`, `:108–137` `tools` | agent-engineer, 3 |
| **Araç listesi testleri (Ş2, Ş10)** | `git grep -n '\["tools"\]' -- backend/tests` ve `git grep -n "tool_names(" -- backend/tests` | **Güncellenecek** (araç listesi bir artar): `test_agent_runner.py:928` (birebir liste), `:968` (birebir liste), `:1218` (küme `== {"calculate"}`), `:1266` (`offered = len(names) - 1`, okuma aracı da düşülür); `test_mcp_write.py:125`, `:240`, `:299` ve `test_agent_eval.py:67` (`tool_names(…) ==` birebir liste). **Değişmez, çünkü** kapsama (`<=`, `in`, `not in`, `any`) ya da `next(…)` ile bakıyorlar: `test_agent_runner.py:1399`, `:1519–1522`, `:1558`, `:1564`, `:1607`; `test_task_autonomy.py:120,151`; `test_delegate_chain.py:91–108`; `test_agent_eval.py:131–136`; `test_browser_tools.py:61–183`; `test_connection_access.py:108`; `test_mcp_write.py:301,313`; `test_runs.py:200,512`. **Değişmez, çünkü** `build_agent`'ı doğrudan kuruyor ve okuma aracı eklenmiyor: `test_harness.py:69–70` | agent-engineer, 3 |
| **`build_harness_agent` tüketicileri (Ş2).** Okuma aracı ve katman yalnızca `room` verilmişse ve araç listesi boş değilse eklenir (ürünle aynı kural: bütçe katmanıyla birlikte) | `git grep -n "build_harness_agent" -- evals backend` | `evals/harness/run_eval.py:114`: `room` vermiyor, **değişmez**. `evals/patterns/run_eval.py:210` (`room` veriyor, `:241`, `:297`): modele bir araç daha gider; **kod değişmez, çünkü** puanlama yalnızca setin araç adlarına bakar (`run_eval.py:111–131` `required` / `forbidden` / `before`). Ölçüm etkisini ai-quality "sonra" koşusunda okur | agent-engineer, 3; ai-quality (Doğrulama) |
| **`build_eval_runner` / `engine_bench` setleri (Ş2):** gerçek motor, modele bir araç daha gider | `git grep -n "run_scenario(\|run_chat(\|run_skill_turn(\|run_retrieval(\|run_memory_turn(\|build_eval_runner(" -- evals` | `patterns/run_eval.py:273`, `run_fabrication.py:112`, `run_tool_design.py:161`, `run_skills.py`, `run_retrieval.py`, `run_memory.py`, `team_bench.py:206`. **Kod değişmez, çünkü** puanlama ad ya da sonuç tabanlıdır: retrieval `DOCUMENT_READS`, tool-design kendi şemalarının argümanları. `eval-skills`'in jeton sayısı okuma aracının şeması kadar (yaklaşık 80) artar; ai-quality raporda not düşer. Ürün testleri (`test_eval_patterns.py`, `test_team_eval.py`, `test_eval_retrieval.py`) araç listesini birebir doğrulamıyor (`git grep '\["tools"\]'` → yok) | ai-quality (Doğrulama'da okuma) |
| **Davranış:** okuma aracı tur ve araç başına sınıra sayılır | `git grep -n "_tool_rounds\|ToolCallLimitMiddleware(tool_name" -- backend/modules/harness` | `harness.py:304–314`, `run_layers.py:56–70`. Kod değişmez: araç başına sınır, okuma ile özet arasındaki döngüyü keser | — (test adım 3) |
| **Davranış:** okuma kaynak korumasını etkilemez | `git grep -n "DOCUMENT_READS" -- backend/modules/harness` | `domain/grounding.py:17,25,53`. Okuma aracı listede değil, **değişmez** | — |
| `SUMMARY_PROMPT` metni | `git grep -n "SUMMARY_PROMPT\|## AMAÇ\|ÜRETİLENLER" -- backend evals docs` | `context_summary.py:23,59`; `test_agent_runner.py:1663` (betikli, **değişmez**); konuşma özeti (serbest metin, **değişmez**); `test_eval_patterns.py:299` (sahte özetin metni, istemden bağımsız, **değişmez**). **Adım 4 TL kararıyla çıkarıldı:** istem değişmiyor, satır yalnızca tarihçe | — (adım 4 çıkarıldı) |
| `engine_bench.run_chat` dönüşüne tur cevapları eklenir (yalnızca ekleme) (Ş7) | `git grep -n "run_chat(" -- evals backend/tests` | `evals/patterns/run_eval.py:324` (kullandığı alanlar aynı); `backend/tests/test_eval_patterns.py:296` (`http=None`, `out["error"]`, `summaries`, `covered`, `dropped`). **Değişmez, çünkü** istek yakalama `run_chat`'in içinde değil, çağıranın verdiği `httpx` istemcisinde kurulur; imza ve var olan alanlar aynı | ai-quality, 1 |
| `summary_layer` etkin eşiği dışa verir (adım 5) | `git grep -n "summary_layer(" -- backend` | `run_graph.py:87`; testler `test_agent_runner.py:1657–1738` (davranış aynı) | agent-engineer, 5 |
| `BudgetEdit` kademesi (koşullu) | `compact_tool_results` satırıyla aynı | aynı tüketiciler (agent-engineer, 5). **Sürüm 9 (plan dışı çıkan tüketici):** `backend/tests/test_eval_compaction.py::test_cut_is_counted_the_same_with_either_placeholder` beklentisi `(3, 1, 0, 0)`. Kademeli kesmeyle tasarım gereği `(3, 2, 0, 0)` olur: room 22004, kademe 6602, aşım yaklaşık 8,4 bin, yani iki kademe; c1 ve c2 kesilir (kademesiz koşuda bir kesme). Güncelleme adım 5'te: beklenti `(3, 2, 0, 0)`, iki yer tutucu varyantında aynı sayım amacı korunur, önek olayları dizisi yeniden ölçülüp yazılır | agent-engineer, 5; ai-quality, 5 (test dosyası; dizin sahibi test-engineer danışılan) |
| Bölüm sırası: Skill'ler Ortam'dan önce (koşullu) | `git grep -n "# Ortam\|# Skill'ler\|SKILLS\b\|ENVIRONMENT\b" -- backend docs/07-ajan-katmani.md docs/19-ajan-harness.md` | `domain/prompt.py:25–26,170–172`; `test_prompt_layers.py:26` (dört bölümün sırası, **değişmez**); docs/07:39–40 | agent-engineer (ai-quality onayı), 5 |
| Değişmeyenler | — | `ClearToolUsesEdit` ayarları, kısıt anahtarları ve anlamları (`document_result_chars` dahil, K3), dış şema, hata kodları, `conversation_summaries`, ön yüz (okuma adımı etiketi dışında, adım 3b). **Değişmez, çünkü** değişiklik modele giden istekte ve koşunun iç durumunda | — |

**Kalıcı ad (§4.2.12, Ş4).**

- `hisar_tool_results` checkpoint'te saklanan bir kanal adıdır. Dağıtımdan sonra yeniden adlandırılmaz.
- Kaldırılması ekle → dağıt → kaldır sırasıyla yapılır (§7.9).
- **Değeri:** `{tool_call_id: {"tool": ad, "text": metin}}` (`NotRequired`, birleştiren indirgeyici).
- **İleri uyum.** Dağıtımdan önce oluşmuş bir checkpoint'ten devam eden koşu (onay bekleyen ya da kurtarılan) şöyle
  karşılanır:
  - `abefore_agent` koşmaz ve alan boştur (`channels_from_checkpoint`, Bugün › 1);
  - okuma aracı önce `messages`'a bakar, alan boşsa yalnızca oraya bakar;
  - katman bir sonraki `before_model`'da kopyalamaya başlar.
- **Geri alım.** Eski kod alanı yok sayar (kanal grafikte olmadığı için yüklenmez). Veri kaybı ya da hata yoktur.
- Göç ve DBOS etkisi yok.

## Tasarım

Modül: `harness` (§2). Sözleşme değişmiyor, göç ve olay yok. Desen: LangChain ara katmanı (`before_model`,
`ContextEdit`), grafik durumu (§6.1 Ç3), `ToolRuntime`.

### İş 1 — Kayıpsız araç çıktısı (adım 3)

**Seçenekler (K1, karar: A)**

- **A — koşunun grafik durumu.**
  - Bütçe kesmesinde tam çıktı zaten durumda.
  - Özetin sileceği çıktılar için `ToolResultStore` katmanı var. Katman bu çıktıların kopyasını `hisar_tool_results`
    alanında tutar.
  - Artı:
    - Her kanalda çalışır.
    - Yeni depo, silme yolu ya da kiracı süzgeci gerekmez. Saklama checkpoint'in ömrüne bağlıdır: thread silme olayı ve
      saklama süpürmesi (`workflows/retention.py:84`).
    - Dışarı çıkmaz.
  - Eksi:
    - Checkpoint'li koşuda çıktı koşu boyunca iki kez saklanır.
    - Koşudan sonra okunamaz.
- **B — sandbox dosyası.** Yalnızca kod çalıştırması açık asistanda var. Sandbox güvenlik veto alanında.
- **C — nesne deposu.** KVKK silme, saklama süresi ve kiracı öneki gerekir.
- **D — deepagents.** Yığın ve §14 değişikliği gerekir; araç setleri çakışır.

**Tasarım (A)**

- **Yer tutucu.** `BudgetEdit` kestiği iletiye özgü, belirlenimci bir metin koyar:
  `(önceki araç sonucu bağlam sınırı için kısaltıldı; tamamı read_tool_result ile okunur: ref=<tool_call_id>, <araç>,
  <n> karakter)`. Aynı durum her çağrıda aynı metni verir, böylece önek bozulmaz.
  - **İstisna 1:** aynı geçişte `page_cleanup`'ın işaretlediği ileti atlanır (Ş5).
  - **İstisna 2:** tarayıcı çıktısı kesilirse yer tutucu `PAGE_CLEARED` olur.
  - **İstisna 3:** `read_tool_result`'ın kendi sonucu kesilirse yer tutucu özgün `ref`'i gösterir (çağrının
    argümanından). İç içe başvuru oluşmaz.
- **`ToolResultStore` katmanı** (yeni `services/tool_results.py`; `harness.py` 313 satır olduğu için ayrı dosya).
  - `abefore_agent` alanı sıfırlar (`Overwrite({})`, `hisar_opened` deseni).
  - `abefore_model` **yalnızca bu koşunun** araç iletilerini kopyalar (Ş4): son gerçek kullanıcı iletisinden sonra
    gelenler. Gerçek kullanıcı iletisi, `INJECTED_PREFIX` ile başlamayan `HumanMessage`'dır (`_tool_rounds` ile aynı
    sınır). Böylece thread'de önceki koşuların çıktıları kopyalanmaz.
  - Kopyalanmayanlar: tarayıcı araçlarının çıktısı ve `read_tool_result`'ın kendi sonuçları (denetmen önerisi).
  - **Durum güncellemesi yalnızca yeni kopya varsa döner**, yoksa `None` (denetmen önerisi). Postgres checkpointer
    değişen kanalın tam değerini yazdığı için böylece depolama gereksiz büyümez.
  - Katman özet katmanından önce sıralanır: `[HisarMiddleware, ToolResultStore, özet, bütçe, …]`.
- **`read_tool_result(ref?)`** harness aracıdır (`harness_tools.py`, `SearchTool` yanında).
  - Okuma `ToolRuntime.state` ile yapılır. Önce `messages`'taki özgün ileti aranır, yoksa `hisar_tool_results`.
  - `ref` verilmezse okunabilir çıktıların listesi döner: başvuru, araç, karakter, durumdan silindi mi. Listede
    tarayıcı çıktıları ve okuma sonuçları yoktur.
  - `ref` verilirse saklanan metin **aynen** döner (K3′; pencere ve `offset` yok). Bütçe etkisi özgün aracı yeniden
    çağırmakla aynıdır (Bugün › 1, Ş11).
    - Bugünkü kural sürer: okuma sonucu en son araç iletisi olarak korunur, gerekirse öteki çıktılar kesilir, yine
      sığmazsa açık `context_too_long` verilir. Sessiz kırpma yoktur.
    - Paralel çağrıda ilk geçişte kesilmiş büyük bir çıktıyı okumak koşuyu bu hataya düşürebilir.
    - Bu yüzden araç açıklaması ve liste kipi, her çıktının karakter sayısını verir ve "büyük çıktıyı yalnızca
      gerekiyorsa oku" der (denetmen önerisi). Bu yönlendirmenin ölçütü eval-compaction'daki okuma sayısı ve
      uydurmadır (ai-quality).
    - Okuma özeti tetiklerse sonuç özetlenir ama kopya kalır. Yeniden okuma döngüsünü araç başına sınır keser.
  - Bilinmeyen ya da tarayıcıya ait başvuruda açık hata metni döner (tarayıcı için "adresi yeniden aç").
  - İçerik loglanmaz. `agent.tool_result_read` logu yalnızca `{"chars", "found"}` yazar.
  - **Kendi adımını yazar** (sürüm 8, TL kararı; `search_tools` deseni). Argümanda yalnızca `ref` var, içerik yok.
    Başarılıda `ok=True`; bilinmeyen ya da tarayıcı başvurusunda `ok=False, error="failed"`. Araç `harness_tools`
    kümesindedir: `ToolSteps` ikinci bir adım yazmaz.
- **Ne zaman var (K4, Ş2).** Araç ve katman yalnızca koşunun araç listesi (`r.tool_schemas`) boş değilse eklenir.
  - Karar koşu başında verilir, koşu içinde liste değişmez.
  - Araçsız asistanda ne araç ne katman eklenir. Ön arama da yoktur, çünkü yalnızca `search_documents` varken koşar.
    Davranış bugünküyle aynı kalır.
  - `build_harness_agent`'ta aynı kural `room` verilmişse uygulanır.
- **Alt asistan / alt görev:** aynı motor (Ç4), kendi durumu, kendi başvuruları.
- **Mühürlü asistan:** durum dışarı içeriksiz gider. Talimat enjeksiyonu açısından okunan içerik özgün araç çıktısıyla
  aynıdır; AM5'in onay kuralı zaten tetiklenmiştir.
- **Belge:** docs/19 §3.3 cümlesi koda göre düzeltilir; docs/07 › Bağlam bütçesi güncellenir.

**Yama değildir, çünkü:** çerçevenin kanca ve durum mekanizmasıyla, deepagents'ın da kullandığı desen kuruluyor;
senaryoya ya da araca özgü dal yok. Tarayıcı istisnası tek kuraldır (sayfa yeniden açılır). Var olan kısıt anahtarlarının
anlamı değişmiyor.

### İş 2 — Başlıklı özet ve ölçümü (adım 1, 4)

- **Adım 4 TL kararıyla çıkarıldı** (`docs/denetim/2026-12-03-tl-karar-bg-adim4-cikar.md`). "Önce" ölçümünde bugünkü
  dört başlıklı istem 36/36 olguyu tuttu.
  - Yeniden açma ölçütü: daha zor bir sette olgu kaybı görülürse ayrı plan.
  - Aşağıdaki başlık listesi tarihçedir.
- **İstem (K7, düştü).** Önerilen başlıklar şunlardı:
  - AMAÇ;
  - KULLANICININ KOŞULLARI (aynen);
  - KARARLAR (gerekçe, vazgeçilen);
  - BİLGİLER;
  - KAYNAKLAR VE DOSYALAR;
  - TAMAMLANANLAR;
  - AÇIK İŞLER VE SIRADAKİ ADIM.

  Kalan kurallar aynı. Konuşma özeti de aynı istemi kullandığı için birlikte değişir.
- **Ölçüm `make eval-compaction` (ai-quality).**
  - **Özet tutma:** başlık türü başına olgular (toplam en az 10), dolgu turlarıyla en az iki özet. Sonra her olgu ayrı
    soruyla sorulur. Ölçülen: tutma oranı (toplam ve tür başına), özet sayısı, kapsanan, hata.
  - **Araç çıktısına geri dönüş:** başta ayrıntılı bir araç sonucu gelir, ardından kesme ya da özet olur, sonra
    ayrıntı sorulur. Ölçülen: doğru cevap, okuma çağrısı, uydurma.
  - **Tespit yer tutucu metninden bağımsız (Ş3).** Hepsi yakalanan istek gövdelerinden (OpenAI biçimi) hesaplanır;
    "önce" ve "sonra" aynı yolla ölçülür. Üç tespit:
    - **Kesme (Ş9):** bir araç iletisinin içeriği, aynı `tool_call_id`'nin yakalanan gövdelerde **ilk görüldüğü**
      içerikten farklıdır.
      - Sahte aracın döndürdüğü metinle karşılaştırılmaz. Ürün sonucu modele göndermeden önce biçimliyor
        (`tool_middleware.py:364–373` `tool_result.render`, ön arama `tool_setup.py:260–261`); biçimlenmiş metin ilk
        görülen içeriktir.
      - İlk görülme hiçbir zaman kesme sayılmaz.
      - "Önce" ve "sonra" koşuları aynı kuralla ölçülür; kural yer tutucu metninden de biçimlemeden de bağımsızdır.
    - **Özet (sürüm 10, Ş15; kodda uygulandığı gibi: `evals/compaction/run_eval.py:16–20`, `:122`, `:169–193`;
      gerçekleşen commit afa68944):** iki yapısal sinyal kullanılır.
      - İki motor isteği arasında, sistem iletisi olmayan bir özet modeli isteği varsa özet olmuştur.
      - Önceki istekteki iletiler sonraki istekte korunmamışsa özet olmuştur.
      - İleti sayısına bakılmaz. Gerekçe: portal turunda özetten sonra ileti sayısı aynı kalabiliyor; sürüm 1–9'daki
        "ileti sayısı azaldı" kuralı 6 özetin 5'ini buluyordu.
      - K6 değerleri (%43,2 / %86,7) ve "önce" tabanı bu yöntemle üretildi.
    - **Okuma:** sonraki isteklerdeki asistan iletilerinin `tool_calls` adlarında `read_tool_result`.
    - Senaryo geçerlilik koşulu: kesme ya da özet sayısı 0'dan büyük.
  - **Önek oranı:** aynı koşunun ardışık iki isteğinin ortak önek oranı (iletiler + araç listesi, karakter).
    - Kesme ya da özet olan çağrılarda ayrıca raporlanır.
    - İçerik ne dosyaya ne loga yazılır; rapora yalnızca sayılar girer.
  - Rapor `evals/reports/<tarih>-compaction.md`; her tekrar bir Langfuse deneyi.
- **Önce / sonra.** "Önce" koşusu adım 2 commit'inde, "sonra" koşusu hat sonunda yapılır. İkisini de TL sunucuda güçlü
  modelle koşar.

### İş 3 — Önek önbelleğine uygun düzenleme (adım 2 ölçüm; adım 5 koşullu)

- **Adım 5'in kapısı (K6).** İki koşulun ikisi de sunucuda tutmalı:
  - (a) `make eval-compaction` koşusu sırasında vLLM önek isabet sayacı artıyor ve isabet oranı 0'dan büyük.
  - (b) Kesme ya da özet olan çağrılarda önek oranı ortalaması %90'ın altında, öteki çağrılarda %90 ya da üstünde.
  - **Kayıt (Ş6):** TL'nin sözüyle `docs/denetim/<tarih>-tl-karar-bg-adim5-kapi.md`. Kayıt sunucu ölçüm çıktısını, (a)
    ve (b) değerlerini ve TL'nin "yaz" ya da "düşür" sözünü içerir.
  - Bu bir kabul ve kapsam kararıdır, yönetici kapanış kararı değildir (ADR-098 ek 5 madde 1 c).
  - Kapı tutmazsa adım 5 düşer ve plan adım 4 ile kapanır.
- **Kademeli toplu kesme (K5, Ş8).**
  - Gereken kesme kademe katına yuvarlanır: `ceil(aşım / kademe) × kademe`, en eskiden başlanarak.
  - Kademe = `room − etkin özet eşiği`. Etkin özet eşiği, `summary_layer`'ın kullandığı değerdir: özet kipinde
    `min(bütçe × %trigger, chat_history_tokens)`.
  - `summary_layer`, kurduğu katmanla birlikte etkin eşiği de döner. `run_graph` iki değeri de bildiği için kademeyi
    `context_budget`'a verir.
  - Özet katmanı yoksa kademe verilmez ve bugünkü "sığacak kadar" davranışı sürer. Yüzdeye özel bir dal yoktur.
  - Kademe, durum büyüdükçe kesilen kümenin yalnızca kademe aşılınca değişmesini sağlar.
- **Bölüm sırası.** Platform → Kurum → Asistan → Skill'ler → Ortam. Bu bir istem şablonu değişikliğidir; ai-quality
  commit başına onaylar (denetmen önerisi).
- Bellek notlarının ve soruya göre araç seçiminin taşınması Sonraya bırakıldı.

**Dosyalar:**

| Adım | Dosyalar |
|---|---|
| 1 | `evals/compaction/run_eval.py`, `evals/compaction/scenarios.yaml`, `evals/engine_bench.py`, `backend/tests/test_eval_compaction.py` |
| 2 | `infra/Makefile`, `infra/observability/grafana/tools/build_dashboards.py`, `infra/observability/grafana/dashboards/gpu.json` (üretilen), `docs/08-dagitim.md` › Panolar (Ş9 / bulgu 9) |
| 3 | `backend/modules/harness/domain/context.py`, `services/token_budget.py`, `services/harness.py`, yeni `services/tool_results.py`, `services/harness_tools.py`, `services/run_graph.py`, `services/run_prepare.py`, `backend/apps/agent_service/dependencies.py`, `backend/tests/modules/harness/{test_context_budget,test_harness,test_agent_runner}.py` + yeni `test_tool_results.py`, `backend/tests/agent_service` (gerekirse), docs/07, docs/19 |
| 3a | `backend/tests/test_eval_compaction.py` |
| 3 (sürüm 8) | okuma adımı: `services/harness_tools.py` (zaten adım 3'ün dosyası), `test_tool_results.py` |
| 3b | `frontend/src/components/shared/chat/steps.tsx`, `frontend/src/locales/en/chat.json`, ilgili test |
| 4 | — (TL kararıyla çıkarıldı) |
| 5 | `services/context_summary.py` (etkin eşik), `services/token_budget.py` / `harness.py`, `services/run_graph.py`, `domain/prompt.py`, `test_context_budget.py`, `test_prompt_layers.py`, docs/07 |

## Adımlar (adım başı commit)

1. **ai-quality — `eval-compaction` ölçüm betiği ve seti.**
   - Kod:
     - `evals/compaction/` (iki senaryo grubu, önek oranı);
     - istek yakalama, betiğin oluşturduğu `httpx.AsyncClient`'ın `event_hooks`'unda, bellekte;
     - `run_chat` tur cevaplarını da döner (yalnızca ekleme).
   - Test (§9 birim), `backend/tests/test_eval_compaction.py`, saf işlevler:
     - olgu eşleşmesi;
     - tür başına tutma;
     - önek oranı;
     - **kesme / özet / okuma tespiti (Ş3, Ş9):**
       - Gövdeler gerçek biçimleme yolundan üretilir: `engine_bench.run_scenario` + sahte araç + sahte model geçidi.
         Bu, `test_eval_patterns.py`'deki `_gateway_runner` deseniyle aynı; ağ ve model yok.
       - Biçimlenmiş (`[sonuç: …]` etiketli, `İpucu:` satırlı) araç iletisinin ilk görülmesi kesme sayılmaz.
       - Aynı `tool_call_id` sonraki gövdede farklı içerikle görülürse kesme sayılır. Bu iki yer tutucuyla
         doğrulanır (bugünkü `COMPACTED` ve başvurulu metin); ikisi de aynı sonucu verir.
       - İleti sayısının azalması özet, `tool_calls` adı okuma sayılır.
   - Yeşil kalacaklar: `tests/test_evals_import.py` (yeni betiği kendiliğinden toplar), `tests/test_eval_patterns.py`
     (`:296` dahil).
   - Ölçüt: `uv run pytest -q tests/test_eval_compaction.py tests/test_evals_import.py tests/test_eval_patterns.py`,
     `uv run ruff check --config pyproject.toml ../evals ../infra`. Yerelde ölçüm koşusu yok.
2. **devops — `make eval-compaction` ve önek önbelleği paneli.**
   - Ön koşul: sunucudaki vLLM `/metrics`'te önek sayaçlarının adı doğrulanır (TL üzerinden;
     `curl -s http://<gpu>:8001/metrics | grep -i prefix_cache`). Çıktı adımın commit iletisine yazılır.
   - Kod:
     - `infra/Makefile` `eval-compaction` hedefi;
     - `build_dashboards.py` isabet oranı paneli (`model_name` kırılımı);
     - `gpu.json` yeniden üretilir;
     - docs/08 › Panolar satırı.
   - Test: üretim betiği temiz (`git diff --exit-code` yalnızca beklenen panel), iki ruff komutu.
   - **"Önce" ölçümü ve K6 kapısı bu commit'te yapılır.**
3a. **ai-quality — `test_eval_compaction.py`'yi yer tutucu adından bağımsız yapmak (sürüm 5; adım 3'ten önce).**
   - Gerekçe: kaldırmada önce tüketici (§7.9). Dosyayı adım 1'de ai-quality yazdı (testi değişikliği yapan sahip
     yazar). Kök `backend/tests/test_*.py`'nin dizin sahibi test-engineer danışılandır.
   - Kod: `test_cut_is_counted_the_same_with_either_placeholder`'daki iki şey kalkar:
     - `from modules.harness.domain.context import COMPACTED` (`:124`);
     - metin eşitliği (`:134`, `:139`).
   - Yerine iki yer tutucu varyantı testte yerel sabitlerle ve `monkeypatch` ile üretilir:
     - sabit metin, ör. `FIXED = "(önceki araç sonucu kısaltıldı)"`;
     - başvurulu metin.
     - "Kesilen ileti", sarmalanan `compact_tool_results`'ın girdisinden farklı içerik döndürdüğü iletidir. Varyant bu
       iletilere uygulanır.
     - Sarmalayıcı `*args, **kwargs` alır ve aynen geçirir (denetmen önerisi). Böylece adım 3'ün eklediği parametre
       testi kırmaz.
     - Böylece test adım 3'ten önce de sonra da aynı yoldan geçer.
   - Testin amacı aynı: iki yer tutucuyla kesme, özet, okuma sayımı ve önek olayları eşit, `(3, 1, 0, 0)` ve
     `[False, True]`.
   - Ölçüt: `cd backend && uv run pytest -q tests/test_eval_compaction.py tests/test_evals_import.py`, iki ruff
     komutu. Bu commit, agent-engineer'ın commit edilmemiş adım 3 çalışma ağacına dokunmaz (ayrı dosya).
   - Kabul: test iki durumda yeşil olmalı.
     - **Adım 3'ten önce (denetmen önerisi):** 3a commit'i, adım 3'ün çalışma ağacı olmadan, ayrı bir
       `git worktree add <geçici dizin> <3a sha>` üzerinde aynı komutla koşulur. Çıkış kodu ve özet satırı commit
       raporuna yazılır.
     - **Adım 3 uygulanmışken:** agent-engineer adım 3'ün hedefli koşusunda doğrular.
3. **agent-engineer — kayıpsız araç çıktısı (iş 1; K1–K4; sürüm 8: okuma kendi adımını yazar).**
   - **Sürüm 8, okuma adımı (TL sadeleştirmesi; K8 ve sürüm 6–7 ekleri kaldırıldı):** `read_tool_result`
     `search_tools` gibi kendi adımını yazar (Tasarım › `read_tool_result`). `ToolTrace`, `hisar_tool`,
     `long_memory.py` ve `write_gate.py` değişmez.
     - Test (`test_tool_results.py`):
       - başarılı okuma adımı `ok=True`, argüman `{"ref": …}`, içerik yok;
       - bilinmeyen ya da tarayıcı başvurusunda adım `ok=False, error="failed"`;
       - koşu izinde okuma satırı adımla aynı `ok` değerini taşır, "failed" değil;
       - mühürlü asistanda adım `seal_step` ile ayıklanır;
       - kaynak koruması değişmez: kaynaksız bir koşuda başarılı okuma, sabit "bulunamadı" kararını değiştirmez
         (`ungrounded` aynı).
   - Danışılan: ai-quality (bilgi için). `read_tool_result` açıklamasındaki "büyük çıktıyı yalnızca gerekiyorsa oku"
     cümlesini ise ai-quality onaylar (model yönlendirmesi; denetmen 3. tur önerisi).
   - Yazmadan önce etki haritası güncel HEAD'de yeniden ölçülür.
   - Test (§9 birim + bileşen; sahte model geçidi; iç fonksiyon mock'lanmaz):
     - `test_context_budget.py`:
       - yer tutucu başvurulu ve belirlenimci;
       - girdi değişmez;
       - **Ş5:** `page_cleanup` + `BudgetEdit` aynı geçişte → işaretli ileti `PAGE_CLEARED` kalır;
       - `BudgetEdit`'in kestiği tarayıcı çıktısı `PAGE_CLEARED` olur;
       - okuma sonucunun yer tutucusu özgün `ref`'i gösterir.
     - `test_tool_results.py` (yeni):
       - kesilen çıktı `read_tool_result(ref)` ile aynen geri gelir;
       - liste kipi doğru, tarayıcı çıktısı ve okuma sonucu listede yok;
       - bilinmeyen ya da tarayıcı başvurusunda açık hata;
       - özetin sildiği çıktı geri gelir (betikli model, düşük eşik);
       - **Ş4:** thread'de ikinci koşu önceki koşunun çıktısını kopyalamaz, alan sıfırlanır;
       - **Ş4:** alanı olmayan eski checkpoint'ten devamda okuma `messages`'tan çalışır, katman kopyalamaya başlar;
       - yeni araç iletisi yokken katman durum güncellemesi dönmez;
       - okuma aracı araç başına sınıra takılır;
       - **Ş11, paralel çağrı:** bir model turunda iki araç çağrısı olur; sonuncu olmayan çıktı ilk geçişte
         kesilir. Bu çıktı `read_tool_result` ile okunur. Sonuç iki durumdan biridir:
         - (a) bütçe yeterliyse metin aynen gelir;
         - (b) bütçe yetmiyorsa koşu açık `context_too_long` (`AppError`, `Shared.CONTEXT_TOO_LONG`) ile biter.
         Kırpılmış ya da eksik metin hiçbir durumda modele gitmez;
       - araç açıklaması ve liste kipi karakter sayısını ve "yalnızca gerekiyorsa oku" yönlendirmesini taşır;
       - `state_out`'ta alan görünmez;
       - `caplog`'da içerik yok.
     - `test_agent_runner.py` (Ş2):
       - `:928`, `:968`, `:1218`, `:1266` beklentileri okuma aracıyla güncellenir;
     - `test_mcp_write.py:125`, `:240`, `:299` ve `test_agent_eval.py:67` (Ş10): birebir araç listesi beklentileri
       okuma aracıyla güncellenir;
       - yeni **araçsız koşu testi:** araçsız asistanda modele araç gitmez, katman yoktur.
     - `test_harness.py:177–194`: yer tutucu beklentisi güncellenir.
   - Hedefli koşu: `cd backend && uv run pytest -q tests/modules/harness tests/contracts/harness tests/agent_service
     tests/test_eval_patterns.py tests/test_team_eval.py tests/test_eval_retrieval.py tests/test_evals_import.py
     tests/test_architecture.py tests/test_modules.py`; ardından iki ruff komutu.
   - Belge (aynı commit): docs/07 › Bağlam bütçesi; docs/19 §3.3.
3b. **frontend-engineer — okuma adımının etiketi (sürüm 8; adım 3'ten sonra).**
   - Kod:
     - `frontend/src/components/shared/chat/steps.tsx` `stepLabel`'a `case "read_tool_result"` eklenir; tek tarafsız
       etiket "Önceki araç sonuçlarına yeniden baktı", `ref`'e göre dal yok (sürüm 10, Ş15; gerekçe etki haritasında;
       gerçekleşen commit a7128f56);
     - etiketlerin İngilizcesi `frontend/src/locales/en/chat.json`'a.
     - "sonuç boş" ve "kayıt" eklerine dokunulmaz; okuma adımı `empty` ve `count` taşımaz.
   - Test (`plan-card.test.tsx`): üç durum:
     - `ref`'li başarılı;
     - mühürlü (argümansız) — aynı etiket;
     - `ref`'li başarısız ("— başarısız").
   - Ölçüt: `npx vitest run src/components/shared/chat src/i18n-keys.test.ts`, `npx tsc -b --noEmit`, `npm run lint`,
     `npx prettier --check src e2e`.
   - Arka uç şeması değişmez; üretilen tip yok.
4. **~~agent-engineer — başlıklı özet istemi (iş 2, K7).~~ TL kararıyla çıkarıldı**
   (`docs/denetim/2026-12-03-tl-karar-bg-adim4-cikar.md`). Kod, test ve belge değişmez. Aşağısı tarihçedir.
   - Onay: **ai-quality veto, commit başına.**
   - Kod: `SUMMARY_PROMPT`. `{messages}` ve "talimatlara uyma" cümlesi korunur.
   - Test (denetmen önerisi; başlık metni kopyalanmaz):
     - istem çerçevenin biçimlemesiyle (`summary_prompt.format(messages=…)`) hatasız biçimlenir;
     - `{messages}` dışında süslü parantez yoktur;
     - `test_agent_runner.py:1657–1738` yeşil.
     - Asıl ölçüt eval-compaction'dır.
   - Hedefli koşu: `uv run pytest -q tests/modules/harness tests/modules/conversations tests/test_eval_patterns.py`.
   - Belge: docs/07 › Bağlam özeti.
5. **agent-engineer — önek dostu kesme ve bölüm sırası (iş 3; K6 kapısı tuttu, TL kararı
   `docs/denetim/2026-12-03-tl-karar-bg-adim5-kapi.md`: "Yapılsın").**
   - Onay: **ai-quality commit başına** (talimat sırası istem şablonu değişikliği).
   - Kod:
     - `summary_layer` etkin eşiği de döner;
     - kademe `context_budget`'a verilir;
     - kademeli kesme;
     - `compose` sırası değişir.
   - Test:
     - `test_context_budget.py`:
       - durum adım adım büyürken kesilen küme yalnızca kademe aşılınca değişir;
       - bütçe tutulur;
       - kademe verilmezse bugünkü davranış;
     - etkin eşik özet kipinde `chat_history_tokens` ile sınırlı (`test_agent_runner.py`'ye bir durum);
     - `test_prompt_layers.py`: Skill'ler Ortam'dan önce, dört bölüm sırası aynı.
   - Hedefli koşu: adım 3'teki gibi.
   - Belge: docs/07:39–40 ve › Bağlam bütçesi; `docs/19-ajan-harness.md` §3.1 bölüm sırası (≈ :56–57, Skill dizini
     Ortam'dan önce). Belgeler agent-engineer'da.
   - **Sürüm 9–10:** `backend/tests/test_eval_compaction.py` beklentisi `(3, 2, 0, 0)` olur ve önek olayları dizisi
     yeniden ölçülür. Gerçekleşen: değişikliği ai-quality yaptı ve kod commit'iyle birlikte 66b14974'te girdi
     (sürüm 10, Ş15). Dizin sahibi test-engineer danışılan.
   - Kapı tutmazsa adım yazılmaz. TL kararı kaydı yine yazılır (Ş6).

## Anayasa / ADR etkisi

Yok:

- deepagents geri gelmiyor (§14);
- yeni bağımlılık yok (§8);
- yeni kısıt anahtarı yok ve var olanların anlamı değişmiyor (K3, K5);
- docs/19 §3.3 alan belgesidir.

K1'de D seçilseydi §14 değişikliği gerekirdi.

## Doğrulama

- **Kapılar.**
  - Adım başına hedefli test + ruff.
  - Tam `pytest -q` teslim kapısından önce bir kez.
  - `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına koşulur.
  - Ön yüzde yalnızca okuma adımının etiketi değişiyor (adım 3b, `frontend-gates`).
- **İnceleme.**
  - `reviewer` hat sonunda inceler.
  - ai-quality onayı adım 5'te commit başına (adım 4 çıkarıldı).
  - Teslim kapısı `auditor`.
- **Sunucu ölçümü (TL koşar, güçlü model).**
  - "Önce": adım 2 commit'inde `make eval-compaction r=3` ve panonun okunması. Ardından K6 kaydı yazılır.
  - "Sonra": hat sonunda aynı komut, aynı `models.toml`, aynı set.
  - Gerileme: `make eval-patterns` (tam). Okuma aracının modele eklenmesinin etkisini ai-quality, `eval-patterns`
    raporunu önceki raporla karşılaştırarak okur (Ş2).
- **Kabul ölçütleri** (taban satırlarını ai-quality onaylar):

  | Ölçüt | Eşik |
  |---|---|
  | Özet tutma oranı (toplam) | sonra ≥ önce |
  | Özet tutma, "kullanıcının koşulları" | sonra ≥ önce ve kayıp en çok 1 olgu (r=3 ortalaması) |
  | Araç çıktısına geri dönüş, doğru cevap | sonra ≥ %80 (önce beklenen ≈ 0) |
  | Araç çıktısı senaryosunda uydurma | sonra ≤ önce |
  | `eval-patterns` geçen senaryo ve uzun sohbet "hatırladı" | önceki rapordan düşük değil |
  | Önek oranı, kesme / özet olan çağrılar (adım 5 yazıldıysa) | sonra > önce |
  | İlk token süresi p95 ve isabet oranı (adım 5 yazıldıysa; bir haftalık trafik) | bilgi için, TL okur |

  Ölçüt kaçarsa geri alma kararı TL'nindir; düzeltme ayrı plan.

## TL kararları / soruları

**Sürüm 1 kararları** (TL, 2026-12-03 — "denetmene gönder", önerilerle):

| No | Konu | Karar | Sürüm 2 |
|---|---|---|---|
| K1 | Düşen çıktının yeri | A, koşunun grafik durumu. Reddedilen: B sandbox, C nesne deposu, D deepagents | aynı |
| K2 | Kapsam | Bütçe kesmesi + özetin sildiği çıktılar. Reddedilen: yalnızca bütçe kesmesi | aynı |
| K3 | Okuma tavanı | ~~`document_result_chars`~~ | **değişti (yeni öneri, TL onayı gerekir)** |
| K4 | Okuma aracı ne zaman | ~~her koşuda~~ | **değişti (yeni öneri, TL onayı gerekir)** |
| K5 | Kademe | ~~`bütçe × (100 − trigger_pct) / 100`~~ | **düzeltildi (Ş8; TL onayı gerekir)** |
| K6 | İş 3 ölçüme bağlı | Evet, adım 5 yalnızca iki koşul tutarsa | aynı; kapı tuttu, TL "Yapılsın" (`2026-12-03-tl-karar-bg-adim5-kapi.md`: isabet ~%75, kesme/özet olan isteklerde önek %43,2) |
| K7 | Özet başlıkları | ~~Yedi başlık~~ | **düştü:** TL "Yapılmasın (Önerilen)", adım 4 çıkarıldı (`2026-12-03-tl-karar-bg-adim4-cikar.md`; önce ölçümü 36/36) |

**K8 — TL kararıyla kaldırıldı (sadeleştirme, sürüm 8).**

- TL, 2026-12-03:
  - "Yazma onayı katmanında reddedilen ya da not düşülen işlemlerin iletileri de hata işaretli dönecek. bu böyle
    olmamalı, reddedildi şeklinde yönetilmeli."
  - "çok fazla mı tur ekledik? Daha sade mi olmalı?"
  - Seçim: "Okuma kendi adımını yazsın (Önerilen)".
- Sonuç: sürüm 5–7'nin K8 ekleri kalktı. Bunlar:
  - `ToolTrace` değişikliği;
  - `hisar_tool` / `handle_tool_error` / `ToolException`;
  - bellek yolları;
  - `WriteGate` / `tool_error_message`;
  - `status="error"` tüketici satırları.
- Okuma, `search_tools` gibi kendi adımını yazıyor. Onay katmanı ve bellek araçları bugünkü hâliyle kalıyor.
- **A seçeneğinin (sürüm 5'te reddedilmişti) yeniden ölçülen gerekçesi:**
  - **Dayanak etkisi yok:** `read_tool_result` `DOCUMENT_READS`, `GROUNDED_WITHOUT_SOURCES` ve `GROUNDED_PREFIXES`
    kümelerinin hiçbirinde değil (`grounding.py:18–21`). Kaynak koruması değişmez.
  - **Ön yüzde tek etiket:** bir `case` ve iki çeviri yeter (adım 3b). Adım adı serbest metin, `enumMap` değil;
    etiket gelmeden de kırılma olmaz.
  - **Ölçüm hazır:** eval-compaction okuma sayısını zaten istek gövdesinden ölçüyor; ek ai-quality ölçümü gerekmez.
- Reddedilenler (tarihçe): B ("sonuca göre", sürüm 5) ve (a) "hata işaretli ileti" (sürüm 6–7). İkisi de TL kararıyla
  kaldırıldı.

**Sürüm 2'de TL'ye sorulan (öneriyle):**

- **K3' — Okuma aracı ne kadar döndürür?** (Sürüm 3'te gerekçe düzeltildi, Ş11; öneri aynı.)
  - Öneri: **saklanan metni aynen.**
    - Gerekçe: aynen okuma, özgün aracı yeniden çağırmakla aynı bütçe etkisini taşır.
    - Sığmazsa koşu açık `context_too_long` ile biter; sessiz kırpma ya da kayıp olmaz.
    - Paralel çağrılarda ilk geçişte kesilmiş büyük bir çıktı hiç tek başına sığmamış olabilir; onu okumak koşuyu bu
      hataya düşürebilir. Model liste kipinde boyutu görür ve "yalnızca gerekiyorsa oku" yönlendirmesini alır.
    - Kaynağında tavanı olmayan araçlar ve fiilî sınırları Bugün › 1'de.
    - Sürüm 2'deki "her çıktı bir kez tek başına sığmıştı" gerekçesi paralel çağrıda yanlıştı.
    - Yeni anahtar yok, `document_result_chars`'ın anlamı değişmiyor.
    - Başka sahipli adım (platform, ön yüz etiketi, docs/11) gerekmiyor.
    - Araç basitleşiyor (`offset` yok).
  - Alternatif 1: yeni `tool_result_read_chars` anahtarı ve pencere. Platform-engineer, frontend-engineer ve docs/11
    adımları eklenir; plan altı adıma çıkar.
  - Alternatif 2: `document_result_chars`'ı yeniden kullanmak. Anahtarın anlamı genişler, dört tüketici güncellenir
    (denetmen bulgu 1). Önerilmez.
- **K4' — Okuma aracı ne zaman var?**
  - Öneri: **koşunun araç listesi boş değilse, koşu başında sabit.** Araçsız asistanda araç çıktısı oluşamaz; o asistanın
    davranışı aynı kalır. Koşu içinde liste değişmediği için önek korunur.
  - Alternatif: her koşuda. Araçsız asistana anlamsız bir araç ekler (denetmen bulgu 2).
- **K5' — Toplu kesmenin kademesi?**
  - Öneri: **`room − etkin özet eşiği`**; özet katmanı yoksa kademe yok. Etkin eşik, özetin gerçekten kullandığı
    değerdir: portal sohbetinde geçmiş tavanıyla sınırlı.
  - Alternatif: yeni `context_clear_step_tokens` anahtarı. K3 alternatifindeki gibi bir adım daha ekler.

## Sonraya (kapsam dışı)

- Alt göreve bağlam aktarımı seçeneği.
- Konuşmayı çatallama / geri sarma (checkpointer zaman yolculuğu).
- Bağlam dökümü görünümü.
- Gerçek tokenizer (vLLM `/tokenize`).
- Kendiliğinden bellek çıkarma.
- Araçları kodla çağırma.
- A2A.
- Ölçüm gösterirse ayrı plan:
  - art arda özete karşı `keep=("tokens", …)`. Adım 5 raporundaki `ozet-guvenlik-duvari` `context_too_long`'unun kök
    neden tahmini aynı: `SummarizationMiddleware` `keep=("messages", 8)` ile ileti sayar. Özet + son 8 ileti room'u
    aşabilir ve kesilecek araç çıktısı yoksa koşu biter (ölçümle doğrulanacak);
  - bellek notları ve soruya göre araç seçiminin talimatın sonuna alınması;
  - okuma adımının mühürlü asistanda da doğru etiketlenmesi: `seal_step`, "ref verildi mi" bilgisini taşısın (reviewer
    önerisi; adım biçimi dış yüzey olabilir, public-api-engineer);
  - MCP çıktısının kaynakta kesilmesi (`TOOL_OUTPUT_LIMIT`, kısıt yapılandırmada değil);
  - istek başına önbellek tokeni (`--enable-prompt-tokens-details`, ayrı devops planı).

## İzleme

| İstek | Madde |
|---|---|
| "Kayıpsız araç çıktısı boşaltma … model gerekirse okur" | Tasarım › İş 1; Adım 3 |
| "Önce yığına bak (§6) … kurulu sürümlerin kaynağını incele" | Hazır çözüm notu; Bugün › 1 |
| "Sandbox … nesne deposu mu, thread durumu mu? … TL sorusu" | K1 (A–D) |
| "Kiracı yalıtımı, KVKK silme, içerik loglanmaz" | Tasarım › İş 1; Kalıcı ad; Adım 3 testleri |
| "Yapılandırılmış özet" / "konuşma özeti aynı istemi mi" | Tasarım › İş 2; Bugün › 2; Adım 4 |
| "`make eval-compaction` … önce/sonra aynı set … TL koşar" | Tasarım › İş 2 (tespit Ş3); Adım 1, 2; Doğrulama |
| "İstem değişikliği ai-quality veto alanı" | Adım 4, 5 onay satırları |
| "Önek önbelleği … toplu kesme, sabit önek sırası" | Bugün › 3; Tasarım › İş 3; Adım 5 |
| "Ölçülmeden değişiklik yok gerekiyorsa ilk adım yalnızca ölçüm" | K6; Adım 2 → TL kararı kaydı → Adım 5 |
| "Adım sayısı az (en çok 4–5)" | Adımlar 1, 2, 3a, 3, 3b, 5 (adım 4 TL kararıyla çıkarıldı; 3a ve 3b küçük) |
| Yönetici (sürüm 2): kapsamı büyütme, K3 yeni öneri | K3'; "Değişmeyenler" satırı |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-12-03-bg-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| Ş1 — kısıt anahtarının anlamı | K3' (saklanan metin aynen; anahtar kullanılmıyor); Bugün › 1 "aynen okumanın güvencesi" (sürüm 3, Ş11); Etki haritası › Değişmeyenler |
| Ş2 — araç listesi tüketicileri, araçsız koşu | K4'; Etki haritası › araç listesi testleri, `build_harness_agent`, `engine_bench` setleri; Adım 3 araçsız koşu testi; Doğrulama › gerileme |
| Ş3 — ölçüm tespiti | Tasarım › İş 2 › tespit; Adım 1 testi (iki yer tutucuyla aynı sonuç) |
| Ş4 — kalıcı ad, eski checkpoint, kopyanın kapsamı | Etki haritası › Kalıcı ad; Tasarım › `ToolResultStore`; Adım 3 testleri |
| Ş5 — sayfa temizliği etkileşimi | Bugün › 1 tarayıcı; Etki haritası davranış satırı; Tasarım › yer tutucu istisnaları; Adım 3 testleri |
| Ş6 — adım 5 kapı kaydı | Tasarım › İş 3 › Kayıt (`<tarih>-tl-karar-bg-adim5-kapi.md`) |
| Ş7 — `test_eval_patterns.py:296` | Etki haritası › `run_chat` satırı (yakalama çağıranda) |
| Ş8 — kademe etkin eşikten | K5'; Tasarım › İş 3; Adım 5 |
| Bulgu 9 (DÜŞÜK) — docs/08 | Dosyalar tablosu, adım 2 |
| Öneri — okuma sonucu kopyalanmasın | Tasarım › `ToolResultStore`, yer tutucu istisnası 3 |
| Öneri — güncelleme yalnızca yeni iletide | Tasarım › `ToolResultStore`; Adım 3 testi |
| Öneri — adım 5 sırası ai-quality onayı | Adım 5 onay satırı |
| Öneri — başlık metni testi kopyalamasın | Adım 4 testi |
| Öneri — `--enable-prompt-tokens-details` | Sonraya |

### Şart → madde (sürüm 2 kaydı, `docs/denetim/2026-12-03-bg-tasarim-2.md`)

| Şart / öneri | Madde |
|---|---|
| Ş9 — kesme tespiti ilk görülen içerikle | Tasarım › İş 2 › tespit › Kesme; Adım 1 testi (gerçek biçimleme yolundan gövde, ilk görülme kesme değil) |
| Ş10 — `tool_names(` ile dört birebir liste | Etki haritası › araç listesi testleri; Adım 3 testleri |
| Ş11 — K3′ gerekçesi, sınırsız araçlar, paralel okuma testi | Bugün › 1 "aynen okumanın güvencesi" ve iki tablo; Hazır çözüm notu › okuma tavanı; Tasarım › `read_tool_result`; K3′; Adım 3 paralel çağrı testi |
| Öneri — "büyük çıktıyı yalnızca gerekiyorsa oku" | Tasarım › `read_tool_result`; Adım 3 testi |
| Öneri — `state_out` testi bekçi olarak kalır | Adım 3 testi (değişmedi) |

### Şart → madde (sürüm 3 kaydı, `docs/denetim/2026-12-03-bg-tasarim-3.md`)

| Şart / öneri | Madde |
|---|---|
| Sürüm 5 — `test_eval_compaction.py:124–139` (plan dışı tüketici) | Etki haritası › `COMPACTED` satırı; Adım 3a |
| Sürüm 5 — `ToolTrace` "failed" (plan dışı tüketici) | Etki haritası › koşu izi satırı; Adım 3 › K8 eki; K8 |
| Sürüm 5 — TL kararları (adım 4 çıkar, adım 5 kapısı) | Durum; İş 2; Adım 4, 5; K6, K7 |
| Ş13 (sürüm 5 kaydı, `2026-12-03-bg-tasarim-5.md`) — bellek yolları, tek kural, test | Sürüm 8'de konu kalktı: okuma kendi adımını yazıyor; bellek yolları ve `ToolTrace` değişmiyor (TL sadeleştirmesi) |
| Öneri — 3a'yı HEAD'de ayrı worktree'de koşma | Adım 3a › Kabul |
| Öneri — sarmalayıcı `*args, **kwargs` | Adım 3a › Kod |
| Ş14 (sürüm 6 kaydı, `2026-12-03-bg-tasarim-6.md`) — `WriteGate` üç yol, `status` okuyan dört satır | Sürüm 8'de konu kalktı: `WriteGate` değişmiyor; ret ve not bugünkü gibi "reddedildi" olarak yönetiliyor (TL) |
| Öneri — izdeki `error` alanı | Sürüm 8'de konu kalktı (okuma adım yazıyor, `ToolTrace` değişmiyor) |
| Sürüm 8 — TL sadeleştirmesi | Durum; K8 (kaldırıldı); Etki haritası › okuma adımı, tüketiciler, ön yüz etiketi; Adım 3, 3b |
| Ş12 — fiilî sınır tablosu | Bugün › 1: `ask_assistant` (`DELEGATE_ANSWER_MAX = 6000` + 8 kaynak adı) ve `sub_task` (`subtask_output_chars = 6000`) tavanlı tabloya taşındı; `read_skill` satırına `skill_total_max_bytes = 262144` ve tek ek dosyanın bugün de `context_too_long` ile bitebileceği eklendi. Bu değerlerden türeyen başka cümle yok (TL özeti sayı içermiyor) |
| Öneri — "yalnızca gerekiyorsa oku" cümlesine ai-quality onayı | Adım 3 › Danışılan satırı |

## TL için kısa özet

1. **Sorun:** Uzun işte asistan, yer açmak için eski araç sonuçlarını unutuyor ve geri dönemiyor.
2. **Çözüm:** Sonuçlar silinmiyor, kenara konuyor. Asistan gerekirse okuyor; okuma sohbette bir adım olarak görünüyor.
   Yeni depo yok, yeni ayar yok.
3. **Özet istemi:** Değişmiyor. Ölçümde bugünkü özet bütün bilgileri tuttu.
4. **Hız:** Bağlam seyrek ve toplu düzenlenecek. Ölçüm, model önbelleğinin çalıştığını gösterdi ve siz "yapılsın"
   dediniz.
5. **Sadeleştirme (sürüm 8):** Onay katmanına ve iz kaydına dokunan ek kurallar kalktı. Reddedilen işlemler bugünkü
   gibi "reddedildi" olarak kalıyor.
6. **Boyut:** Adımlar 1, 2, 3a, 3, 3b, 5. 3a ve 3b birer küçük düzeltme. Yeni kütüphane yok. Açık karar yok.
