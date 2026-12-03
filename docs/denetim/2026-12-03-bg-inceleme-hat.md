Sonuç: DÜZELTİLMELİ (1 YÜKSEK var)

BG hattında (d11c0db4..66b14974) bir YÜKSEK, bir ORTA, bir DÜŞÜK bulgu var. YÜKSEK bulgu düzeltilmeden hat geçmez; ikisi de agent-engineer'ın dosyasında.

[YÜKSEK] Başvurulu yer tutucu kısa araç çıktısını büyütüyor; eskiden sığan bağlam şimdi `context_too_long` ile bitiyor
Dosya: backend/modules/harness/services/token_budget.py:400-416 (`compact_tool_results`), backend/modules/harness/domain/context.py:66-74 (`compacted`)
Sorun: Kesme, çıktının boyuna bakmadan en eski çıktıdan başlıyor. Yeni yer tutucu yaklaşık 170 karakter (≈ 57 token); eski `COMPACTED` ≈ 15 token'dı. "ok", kısa hata ya da yazma onayı gibi yer tutucudan kısa çıktılar kesilince toplam azalmıyor, artıyor. `total -= before - after` farkı eksi çıkıyor, döngü sürüyor ve sonunda `BudgetEdit` reddediyor. Bu yanlış davranış (§4.2, ADR-032 "sığana kadar"). Kademeli kipte (`step`) hedef baştaki toplamdan hesaplandığı için etki daha da büyüyor. Kendi koşturduğum betikle ölçtüm: önce 5 × "ok", sonra 900 ve 300 karakterlik iki çıktı, bütçe = toplam − 50.
- Taban d11c0db4: 840 → 630 token, bütçeye (790) sığıyor.
- HEAD: 840 → 906 token, sığmıyor; `BudgetEdit` `context_too_long` atar.

Ayrıca bu kısa çıktılar modelden gereksiz yere gizleniyor, okumak için ek bir `read_tool_result` turu gerekiyor. Bu durumu yakalayan test yok.
Çözüm: Yer tutucu ileti, özgününden kısa değilse o ileti atlansın. Örneğin döngüde yeni iletinin token sayısını `before` ile karşılaştırıp `>=` ise `continue`. Bu karar belirlenimci, önek kararlılığı bozulmaz. `test_context_budget.py`'ye regresyon testi eklensin: kısa çıktılar ve ardından büyük bir çıktı; kısa olanlar aynen kalır, bütçe tutulur. Kademeli kipte (`step > 0`) aynı senaryo da teste girsin.

[ORTA] Mühürlü asistanda ve testte okuma adımının etiketi yanlış
Dosya: frontend/src/components/shared/chat/steps.tsx:318-321; frontend/src/components/shared/chat/plan-card.test.tsx:49-55; backend/modules/harness/domain/run_trail.py:49-56 (`seal_step`)
Sorun: Etiket `a.ref` varlığına göre seçiliyor. `seal_step` mühürlü asistanda argümanları boşaltıyor, bu yüzden mühürlü koşudaki her okuma (başarısız olan dahil) "Yeniden okunabilir araç sonuçlarını listeledi" diye görünüyor. Kullanıcı yanlış bilgi görüyor. Arka uçta liste kipi hiç başarısız olmaz: `ok=False` yalnızca ref'li okumada, bilinmeyen ya da tarayıcı başvurusunda çıkar. Testin ikinci olgusu ("listeledi — başarısız") arka ucun üretemeyeceği bir durumu sabitliyor; gerçek olası durum (ref'li başarısız okuma) test edilmiyor (§9: testler davranışı ölçer).
Çözüm: frontend-engineer testi gerçek durumlara çeksin (ref'li başarısız okuma → "okudu — başarısız"). Mühürlü adım için ayrım arka uçtan gelmeli; örneğin `seal_step` ref'i değil yalnızca "ref verildi mi" bilgisini taşısın. Bu ikinci kısım bir yüzey değişikliği olabilir, karar planlayıcı ve TL'nin. En azından tarafsız bir etiket kullanılabilir: "Önceki araç sonuçlarına başvurdu".

[DÜŞÜK] "Kalıcı biçim" testi yalnızca sabitin metnini karşılaştırıyor
Dosya: backend/tests/modules/harness/test_tool_results.py:252-254
Sorun: `test_stored_value_shape_is_the_persistent_contract` adında biçim (`{tool_call_id: {"tool", "text"}}`) iddiası var, ama yalnızca `RESULTS_KEY == "hisar_tool_results"` denetleniyor. Biçimi asıl `test_store_returns_no_update_without_new_tool_messages` ve `test_output_dropped_by_summary_is_read_back_from_the_copy` ölçüyor.
Çözüm: Ya adı ve açıklama gerçek iddiaya indirilsin ya da testte gerçek bir koşudan sonra checkpoint'teki `channel_values[RESULTS_KEY]` biçimi denetlensin.

Denetmene (auditor):
- 66b14974 tek commit'te birkaç sahibin dosyasını taşıyor: agent-engineer kodu, ai-quality'nin `backend/tests/test_eval_compaction.py` değişikliği ve yöneticinin `docs/denetim/2026-12-03-bg-ai-quality-veto-2.md` kaydı. Commit'te ayrıca `Bağlı dosya:` ya da istisna satırı yok. Plan sürüm 9 test dosyasını "agent-engineer, 5; ai-quality, 5" olarak yazıyor. Sahiplik ve commit ayrımı uygun mu, karar senin kapında.

İstenen odak noktalarında sorun bulmadım:
- **Kopyalama sınırı:** `this_run` yalnızca durumdaki HumanMessage'lara bakıyor. Enjekte zaman ve ipucu iletileri yalnızca istekte, durumda değiller. Geçmiş ve önceki özet `INJECTED_PREFIX` kimlikli. Ön arama çağrı kimliği koşuya özgü (`prefetch-<uuid>`).
- **Özetin sildiği çıktı:** Çerçevenin özet iletisi kimliksiz bir HumanMessage ve özetten sonra sınır o oluyor. Ama özet ara katmanından önce sıralanan `ToolResultStore` silinenleri zaten kopyalamış, bu yüzden geri okuma çalışıyor. Bu, kopyanın özetten önce alındığına dayanıyor; ayrıca testi yok.
- **Eski checkpoint uyumu:** Kurtarma ve onaydan devam `before_agent`'tan geçmiyor; alanı olmayan checkpoint'te okuma `messages`'tan yapılıyor.
- **Bütçe kesmesi durumu değiştirmiyor:** `ContextEditingMiddleware` derin kopya üzerinde çalışıyor, durumdaki iletide tam içerik kalıyor.
- **Paralel çağrı:** `_merged` indirgeyicisiyle paralel güncellemeler birleşiyor; kesilmiş çıktı ya aynen okunuyor ya açık `context_too_long` ile bitiyor.
- **Kademe sınır durumları:** `step` 0, aşımın tam kat olması ve toplamın bütçeden küçük olması doğru davranıyor (YÜKSEK bulgu hariç).
- **Gizlilik ve kiracı:** Kopya yalnızca checkpoint'te. Checkpoint'in `channel_values`'ını okuyan iki yer var: `thread_service.state_out` ve `task_transcript`; ikisi de yalnızca `messages`'ı alıyor. `agent.tool_result_read` logu yalnızca `chars` ve `found` taşıyor. Adım girdisi yalnızca ref.

Koşulan testler:
- `cd backend && uv run --frozen ruff check .` → 0
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `uv run --frozen pytest -q tests/modules/harness tests/contracts/harness tests/test_eval_compaction.py tests/test_evals_import.py tests/test_architecture.py tests/test_modules.py tests/test_type_checking.py tests/test_code_standard.py` → 0, "811 passed, 11 skipped" (pyright dahil)
- `cd frontend && npx vitest run src/components/shared/chat src/i18n-keys.test.ts` → 0, 47 passed
- İki değişen ön yüz dosyasında `npx prettier --check` → 0
- YÜKSEK bulgu için karşılaştırma betiği: HEAD ve d11c0db4 (geçici worktree, sonra kaldırıldı) → yukarıdaki sayılar. Betik: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/t2.py
- Koşulmayanlar: tam backend takımı, `npx tsc -b --noEmit`, ön yüz lint ve E2E (hat sonu tam koşusu teslim kapısından önce yapılır; E2E istenmedi).

Doğrulanamayan risk:
- (1) Özet kipinde `chat_history_tokens` küçük olursa etkin eşik o olur, kademe (`room − eşik`) neredeyse `room` kadar çıkar. O zaman herhangi bir aşım, sonuncusu dışındaki bütün eski araç çıktılarını keser. Tasarım bu ve ai-quality veto-2 sunucuda eval-compaction / eval-skills r=3 ölçümünü şart koşuyor; yerelde ölçülemez.
- (2) Kopya, checkpoint'te araç çıktılarının ikinci bir kopyası. Saklama ve silme thread checkpoint'iyle aynı yoldan gidiyor, ama büyük çıktılı uzun koşularda depolama artışı ölçülmedi.
- (3) Okuma iletileri özet eşiğinin üstünde kaldıkça "oku → özetle → oku" döngüsü yalnızca `agent_calls_per_tool` sınırıyla kesiliyor (testi var). Gerçek modelle davranışı sunucu ölçümüne kalıyor.
