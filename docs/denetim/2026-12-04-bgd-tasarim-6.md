PLAN SÜRÜMÜ: `e70a86f52072961acb157698f0a316a5da6f759c` — `docs/planlar/BGD.md` (sürüm 6)
KARAR: UYGUN
ÖZET: Sürüm 6'nın tek maddesi doğrulandı. `read_tool_result` sonucu temizlenmiyor; `ToolResultStore` savunması bugünkü yollarda davranışsız; `<` eşiği özetin tetiğiyle tutarlı. Yama, sınır ihlali, yeni bağımlılık ya da yeni kısıt yok. Eksiklerin her biri tek doğru çözümlü; teslim notu (A) olarak yazıldı.

BULGULAR (önem sırasıyla): yok (kapıyı etkileyen bulgu yok).

Kanıt (kendim ölçtüm):
- TL onayı: e70a86f5 iletisinde `TL onayı: 2026-12-04 — "Onaylıyorum, push dahil (Önerilen)"` satırı var. HEAD = e70a86f5, yani plan o sürümden beri değişmedi. `python3 .github/scripts/tl_approval.py origin/main HEAD` sonucu: 29 commit denetlendi, 0 sorunlu, çıkış kodu 0.
- Okuma sonucu istisnası (§1.1, §6) — `backend/modules/harness/services/token_budget.py:91`: `tool_name(message, calls) == READ_TOOL_RESULT` → continue. Sürüm 6'nın "Değişen" maddesiyle birebir aynı. `exclude_tools` deseni birincil kaynakta da var: kurulu langchain 1.4.4, `langchain/agents/middleware/context_editing.py:73` `ClearToolUsesEdit.exclude_tools`. Bütçe kesmesi (`compact_tool_results`, :38–75) okuma sonuçlarını da kesmeye devam ediyor; okuma sonucu için yer tutucu dalı :127–130'da. "Bağlam taşmaz" iddiası tutuyor. docs/07:180–182 istisnayı zaten yazıyor.
- Savunmanın bugünkü yollarda davranışsız olduğu (§4.2.12; plan "Savunma") doğrulandı:
  - `ResultClearing` yalnızca `messages[start:last_ai]` aralığını temizliyor (:88). Bu aralıktaki her araç iletisinden sonra en az bir model çağrısı yapılmış. Her model çağrısında `ToolResultStore.abefore_model` aynı koşu içinde, temizlemeden önce çalışıyor (`run_graph.py:100` sırası: store → clearing → summary). Bu yüzden okunabilir her temizlenmiş ileti temizlenmeden önce zaten `saved` içinde bulunuyor (`tool_results.py:103`: `m.tool_call_id not in saved` önce bakılıyor).
  - Çerçevenin istek düzenlemesi durumu değiştirmiyor: `context_editing.py:296` `deepcopy(list(request.messages))`. Durumda işaretli ileti yalnızca `ResultClearing`'den gelebiliyor.
  - Ölçüm ajanında (`agent_service/dependencies.py:171`) `ResultClearing` yok, temizlenmiş ileti oluşmuyor.
  - Sıfırlanan kopyayla aynı `this_run`'ın birlikte görüldüğü tek yol, gerçek kullanıcı iletisi içermeyen yeni girdi. Bugün bu yolu bulamadım: `run_graph.py:153` girdisi `{"messages": history}`, `harness.py:185` ipucu iletisi yalnızca isteğe ekleniyor. O yolda değişiklik sessiz hatayı (yer tutucunun `found=True` ile dönmesi) açık `UNKNOWN_REF`'e çeviriyor. Bu bir düzeltme, yama değil.
- Eşik (§4.2; hat-3 DÜŞÜK) — langchain `summarization.py:641` `total_tokens < threshold_tokens` ise tetiklenmiyor, yani `>=` olunca tetikleniyor. `ResultClearing` de aynı eşiği (`run_graph.py:99`, `threshold`) ve aynı sayıcıyı (`context_summary.py:61` `TOKEN_COUNTER`) kullanıyor. `token_budget.py:114`'te `<=` yerine `<` gelince sıra eşitlikte de "önce temizleme" oluyor. Plandaki gerekçe doğru.
- Etki haritası (§10, ADR-102 madde 4), `git grep` ile yeniden ölçtüm:
  - `ResultClearing` / `ToolResultStore` tüketicileri: `run_graph.py:47,50,97,99`, `agent_service/dependencies.py:60,171` (değişmez), `tests/modules/harness/test_tool_results.py`, docs/07:174–190, docs/19:79.
  - Ad, imza ve kalıcı ad (`hisar_tool_results`) değişmiyor; dış yüzey ve şema değişmiyor.
- Hedefli test: `uv run --frozen pytest -q tests/modules/harness/test_tool_results.py` → 24 passed (HEAD e70a86f5, değişiklikten önce).
- Süreç notu (§10, §12): istisna 47512422'de kapıdan önce koda girmişti. Hat-3 incelemesinin önerdiği çare (plan sürümü + tasarım kapısı) bu kayıtla uygulanmış oluyor. Eski yönetici kararı kaydı değişmez; (A) olarak değil, bu kapıyla bağlanmış sayılır.

Şartların durumu (önceki kayıt varsa): tasarım-5'te şart yoktu. Hat-3 YÜKSEK (tür sınıflaması) bu sürümle karşılandı. Hat-3'ün iki ORTA ve iki DÜŞÜK test bulgusu planın "Testler" maddesinde var; teslimde doğrulanacak (aşağıda).

TESLİM NOTLARI (teslimde doğrulanır):
1. `backend/tests/modules/harness/test_tool_results.py:410` — `ResultClearing(trigger=total, …) is None` assert'i bugünkü `<=` sınırını kodluyor; `<` ile kırılacak. Planlanan davranıştan türeyen beklenti şöyle değişir:
   - `trigger=total` artık temizler (eşitlikte önce temizleme);
   - "eşik altı dokunmaz" `trigger=total + 1` ile korunur.
   Commit iletisinde `Tüketici:` satırı yazılır. Assert sayısı azalmaz.
2. Savunmanın testi — plan "Testler"de yok, §9/§13 gereği. `ToolResultStore.abefore_model`'a, `this_run` içinde olup `saved`'da olmayan `context_editing.cleared` işaretli bir ileti verilir. Beklenen sonuç:
   - güncelleme dönmez (ya da o kimlik yoktur);
   - `read_result(state, ref)` → `(UNKNOWN_REF.format(ref=…), False)`;
   - `_listing` o kimliği göstermez.
   Kırmızı örnek: `not cleared(m)` koşulu kaldırılınca test düşmeli.
3. Belge tüketicileri:
   - docs/07:187 ("`ToolResultStore` … bu koşunun araç çıktılarını … kopyalar") ve `tool_results.py:9` modül açıklamasına "temizlenmiş ileti kopyalanmaz" eklenir;
   - `token_budget.py:114` sınırı docs/07:175'teki "eşiğini aşınca" cümlesiyle çelişmemeli: "eşiğine ulaşınca" ya da "özetle aynı sınır".
   Aynı sahibin yolu; `Tüketici:` satırı yazılır.
4. Hat-3 ORTA test maddeleri ölçülerek karşılanır:
   - (a) `test_clearing_layer_acts_only_above_trigger_and_skips_cleared`: büyük çıktı (yer tutucu sayısı belirgin kısalacak boy, ör. 300000), `count == 0` ve yeniden temizlemede `None`. Kırmızı örnek: `cleared()` koruması kaldırılınca hem :91 hem :68'de test düşmeli.
   - (b) Gerçek koşu testinde `artifact`'lı çıktı; `first.id` ve `first.artifact` `saver.aget_tuple(config)` checkpoint'inden okunup özgün değerlerle eşleşmeli; c1 durumda tek kez geçmeli.
   - (c) Tarayıcı iletisi temizlenince `PAGE_CLEARED`, okununca `(BROWSER_REF, False)`.
5. Kayıt ve TL tablosu (ADR-102 madde 2):
   - Sürüm 6 commit'lerinde `Denetim: docs/denetim/<bu kayıt> @ e70a86f5…` satırı bulunur.
   - İş sonu TL tablosunda 47512422'deki okuma sonucu istisnası (A) olarak değil, "sürüm 6, tasarım-6 UYGUN" diye görünür.
   - Hat-3 DÜŞÜK (teslim notu 7 ve 10'un gerekçe satırları) aynı tabloda tek satırla kapanır.

ÖNERİLER (karar etkilemez):
- Thread / koşu API'sinin gerçek kullanıcı iletisi içermeyen girdiyi kabul edip etmediği bir sözleşme testiyle sabitlenebilir; savunmanın "bugün yok" varsayımı o zaman testle korunur.
- Benzetim betiği (`scratchpad/bg-teshis/bgd_v5_sim.py`) depoda değil; kabul yine sunucu ölçümüne (adım 11) bağlı. Önceki koşudan kalan değer kaybı ölçüm raporunda ayrı satırla izlenmeli (tasarım-5 önerisi duruyor).

Koşulan testler: `uv run --frozen pytest -q tests/modules/harness/test_tool_results.py` → 0, 24 passed; `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, "29 commit denetlendi, 0 sorunlu". Tam takım ve E2E koşulmadı: tasarım kapısında gerekmiyor, E2E'yi TL istemedi.
Doğrulanamayan risk: Gerçek kullanıcı iletisi içermeyen thread girdisi bugünkü bütün dış giriş noktalarında taranmadı. Savunma o yolu zaten açık hataya çeviriyor.

Dosyalar (worktree /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd):
- backend/modules/harness/services/token_budget.py
- backend/modules/harness/services/tool_results.py
- backend/modules/harness/services/run_graph.py
- backend/tests/modules/harness/test_tool_results.py
- docs/07-ajan-katmani.md
- docs/denetim/2026-12-04-bgd-inceleme-hat-3.md
- docs/denetim/2026-12-04-yonetici-karar-BGD-okuma-sonucu.md
