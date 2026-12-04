# BGD sürüm 5 hat sonu inceleme — 2026-12-04 / Reviewer. Kod 47512422, plan 7484a2bd. Ajanın raporu aynen:

Sonuç: DÜZELTİLMELİ (YÜKSEK var). İstediğin biçimde GEÇMEZ.

Kod tarafında KRİTİK bulgu yok. İncelediğim her yolda doğruluk, checkpoint / onaydan devam davranışı ve ToolMessage tüketicileri sağlam. Geçirmeyen tek konu süreç: yönetici kararının türü yanlış (1). Yanında iki ORTA test eksiği ve birkaç DÜŞÜK not var.

İnceleme: commit 47512422, worktree /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd. Plan docs/planlar/BGD.md sürüm 5 @ 7484a2bd, tasarım kaydı docs/denetim/2026-12-04-bgd-tasarim-5.md.

## Bulgular

[YÜKSEK] "Okuma sonucu temizlenmez" davranış değişikliği; (A) uygulama kararı olarak kaydedilmiş, ama (A) kapsamına girmiyor
Dosya: docs/denetim/2026-12-04-yonetici-karar-BGD-okuma-sonucu.md; backend/modules/harness/services/token_budget.py:91
Sorun: Plan sürüm 5 madde 1 "bu koşunun son turdan önceki araç iletileri" diyor ve okuma sonuçlarını dışarıda bırakmıyor. Kod `read_tool_result` sonuçlarını temizlemenin dışında tutuyor. Kayıt bunu kendisi "davranışın sınırlı bir ayrıntısı" diye anlatıyor. ANAYASA §10 (satır 700–708) ve ADR-102 madde 2 (A)'ya göre (A) yalnızca "plan metniyle gerçekleşen arasındaki davranışsız fark"ı kapsar. "Tür belirsizse (C)" kuralı da var. Etkisi: okuma sonuçları durumda kalıyor. Bu yüzden temizleme hedefe inemeyebilir ve özet, tasarım kapısının değerlendirdiğinden farklı koşullarda tetiklenebilir. Bu fark denetmenin UYGUN'unun kapsamında değil. TL'nin "tam otonom yetki" sözü bunu karşılamıyor: §10'a göre yetki devri yok ve (A) istisnası dışındaki işler kapıdan geçer.
Çözüm: İki yol var. Ya plan sürüm 6 yazılır (tek madde: okuma sonucu temizlenmez, gerekçe ve benzetim sonucuyla), TL onayından ve tasarım kapısından geçer. Ya da kod plan metnine döndürülür. Karar TL'nin. Teslim kapısı bu kaydı (A) olarak kabul etmemeli.

[ORTA] "Temizlenmiş iletiyi yeniden kesmez / temizlemez" testi bu davranışı gerçekte ölçmüyor
Dosya: backend/tests/modules/harness/test_tool_results.py (`test_clearing_layer_acts_only_above_trigger_and_skips_cleared`)
Sorun: Testte çıktılar 6000 karakter. Bu boyda yer tutucunun yer tutucusu kısalmıyor (`saved <= 0`), yani ileti koruma olmasa da atlanıyor. Mutasyonla ölçtüm: `cleared()` koruması kaldırılınca hem "yeniden yok" hem "bütçe kesmesi de atlar" assert'leri yine geçiyor. 300000 karakterde koruma kaldırılınca iki ileti yeniden temizleniyor, bütçe kesmesi de iki ileti kesiyor (count=2). O zaman yer tutucudaki karakter sayısı bozuluyor ve kesme fazla sayılıyor. `count` değişkeni de hiç assert edilmiyor. Plandaki "BudgetEdit temizlenmişi kesmez" testi bu yüzden davranışı ölçmüyor (§9).
Çözüm: Çıktı boyunu büyütün (ör. 300000 karakter, ya da yer tutucudaki sayının basamağı belirgin kısalacak bir boy). `count == 0` ve yeniden temizlemenin `None` döndüğü assert edilsin.

[ORTA] Teslim notu 2 kısmen karşılanmış: gerçek koşu testinde `artifact` ve kimlik assert'i yok
Dosya: backend/tests/modules/harness/test_tool_results.py (`test_clearing_runs_before_summary_so_read_value_stays_and_no_summary_in_run`)
Sorun: Not, `InMemorySaver`'lı gerçek koşu testine "temizlenen iletinin artifact'ı ve kimliği korunuyor" assert'inin eklenmesini istiyordu. Testin açıklaması "checkpoint'teki ileti kimliği ve adı korunur" diyor, ama yalnızca `content` ve `name` assert ediliyor. Kimlik ve `artifact` yalnızca saf fonksiyon testinde (`clear_tool_results`) doğrulanıyor. Kimlikle yerinde değiştirme dolaylı olarak doğrulanıyor: ilk c1 iletisi temizlenmiş. Ama kurtarma ve görev adımlarının okuduğu `artifact` gerçek grafik yolunda ölçülmüyor.
Çözüm: Gerçek koşuda `artifact`'lı bir araç çıktısı kullanılsın. `first.id` temizlemeden önceki kimliğe, `first.artifact` da özgün değere eşit olsun; c1 iletisinin durumda tek kez geçtiği de assert edilsin. Değerler `saver.aget_tuple(config)` checkpoint'inden okunsun.

[DÜŞÜK] Eşik sınırında tutarsızlık
Dosya: backend/modules/harness/services/token_budget.py:114
Sorun: `ResultClearing` `TOKEN_COUNTER(messages) <= trigger` iken hiçbir şey yapmıyor. Özet ise `total_tokens >= trigger` olduğunda tetikleniyor (langchain `summarization.py:641`). Toplam tam eşiğe eşitse temizleme atlanır, özet çalışır. Bu, "önce kayıpsız temizleme" sırasını bozar.
Çözüm: `< self.trigger` kullanın.

[DÜŞÜK] Tarayıcı iletisinin temizlenme yolu test edilmemiş
Dosya: backend/modules/harness/services/tool_results.py:122-129
Sorun: Tarayıcı iletisi temizlenince `PAGE_CLEARED` olur, kopyası yoktur ve okununca `BROWSER_REF` dönmesi gerekir. Teslim notu 3 bu yolu sayıyor; kod doğru, ama testi yok.
Çözüm: Bir assert ekleyin.

[DÜŞÜK] Teslim notu 7 ve 10'un gerekçe satırları eksik
Dosya: commit 47512422 iletisi
Sorun: "Dış yüzey değişmez" (not 7) ve "dependencies.py değişmez" (not 10) gerekçeleri commit iletisinde yok. docs/07'deki /state–/history cümlesi var.
Çözüm: Teslim notunda ya da TL tablosunda bir satır yeterli.

## Teslim notlarının durumu (tasarım-5)

1. Karşılandı. Katman, `run_graph.py:99`'daki `store and summary` koşuluyla yalnızca okuma aracı ve özet varken kuruluyor. Test `test_engine_adds_clearing_only_with_read_tool_and_summary` üç durumu ve sırayı denetliyor.
2. Kısmen (ORTA). Tüketicileri kendim kontrol ettim; hiçbiri `content` okumuyor. `restore_trail` ve `task_transcript._steps` `artifact` okuyor. `answer_checks:106,117` `name`, `status` ve `additional_kwargs` okuyor. `write_gate:57` `name` okuyor (`content`'i yalnızca HumanMessage için okuyor). `_in_flight` `tool_call_id` okuyor. `model_copy` bunların hepsini koruyor. Yer tutucu bu tüketicilerde sorun çıkarmıyor. Eksik olan, gerçek koşu assert'i.
3. Karşılandı. Temizlenmiş iletide okuma kopyadan geliyor, kopya yoksa `UNKNOWN_REF` dönüyor, listede "bağlamdan çıktı" görünüyor; üçünün de testi var. Tarayıcı yolunun testi yok (DÜŞÜK).
4. Karşılandı. Ayrı fonksiyon, bayrak yok; `_placeholder` ortak; sayım `TOKEN_COUNTER` ile, tetik eşikte, hedef kalan kısımda. Sınır tutarsızlığı DÜŞÜK olarak yukarıda.
5. Karşılandı. test_eval_compaction'da assert'ler aynen duruyor, yalnızca senaryo değişti ve `Tüketici:` satırı var. Değişikliği zayıflatma saymıyorum: senaryo hâlâ koşu içi özetle ileti düşürüyor ve `cuts == 0`, özet isteğinin sayılmaması gibi asıl iddiaları ölçüyor. "Kesme sayımı durum temizlemesini de içerir" cümlesi adım 11 raporunda yazılmak üzere bekliyor.
6. Karşılandı. docs/07 173–193 ve docs/19:79 güncellendi, test_tool_results:301'in açıklaması düzeltildi. test_agent_runner'daki ilgili test yalnızca özet yolunu kuruyor ve "üründeki gibi" demiyor; değişiklik gerekmiyor.
7. Belge cümlesi var. Etki haritası ya da ileti satırı yok (DÜŞÜK).
8. Karşılandı. `git diff c56e0707^ HEAD` iki dosyada da boş: `context_summary.py` ve `harness_tools.py` bayt bayt aynı. Kalkan yalnızca O1 testi ve O2 assert'leri; önceki tur açık hata testleri duruyor.
9. Karşılandı. Log `agent.tool_results_cleared`, `extra={"count"}` ile; içerik yok (§7.7).
10. Karşılandı: dosyaya dokunulmamış. Gerekçe satırı yok (DÜŞÜK).

## Odak sorularına cevaplar

- **`add_messages` ile değiştirme:** Aynı kimlikli `model_copy` dönüyor. Gerçek koşu testinde ilk c1 iletisinin temizlenmiş olması, yerinde değiştirildiğini gösteriyor: ekleme olsaydı ilk ileti özgün kalırdı.
- **`this_run` / `last_ai` dilimi:** `messages[start:max(start, last_ai)]` doğru. Son turu ve önceki koşuyu dışarıda tutuyor, `last_ai` önceki koşudaysa boş kalıyor.
- **Hedef:** `summary.keep[1]`. Yani özetin kalan kısmı; plandaki gibi.
- **Önceki koşu:** Temizlenmiş ileti sonraki turda `UNKNOWN_REF` veriyor; docs/07'de yazılı. Denetmenin önerisi duruyor: tur arası değer kaybı ölçümde ayrı satırla izlenmeli.
- **Interrupt / resume ve kurtarma:** `Command(resume)` ve `graph_input=None` `before_agent`'tan geçmiyor, kopya korunuyor. `restore_trail` `artifact`'ı okuyor, o da korunuyor.
- **pyright strict:** `test_type_checking` geçti.

## Denetmene

Mimari şüphe yok. Bulgu 1'deki tür sınıflaması, teslim kapısında (A) kaydının kabulüne doğrudan bağlı.

Sapmalar: Okuma sonucunun temizlenmemesi plan metninin dışında (bulgu 1). Bunun dışında kapsam dışı değişiklik yok.

Koşulan testler:
- `uv run --frozen ruff check .` → 0
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `uv run --frozen pytest -q tests/modules/harness tests/test_eval_compaction.py tests/test_architecture.py tests/test_modules.py tests/test_type_checking.py tests/agent_service` → 0, 781 passed, 10 skipped
- `uv run --frozen pytest -q tests/test_evals_import.py tests/test_eval_patterns.py tests/test_agent_docs.py` → 0, 64 passed
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, "28 commit denetlendi, 0 sorunlu"
- Mutasyon denetimi (scratchpad `mut.py`, `mut2.py`): `cleared()` koruması kaldırılınca mevcut test 6000 karakterde yine geçiyor; 300000 karakterde yeniden temizleme ve 2 bütçe kesmesi oluyor.
- Koşulmadı: tam takım (teslim kapısından önce yapılacak), ön yüz kapıları (ön yüz değişmedi), E2E (TL istemedi).

Doğrulanamayan risk:
- **Kopyasız temizlenmiş ileti:** `ToolResultStore.abefore_model` (`tool_results.py:102-104`) temizlenmiş iletiyi de, kopyası yoksa, yer tutucu metniyle "kopya" diye saklar. Yeni girdi gerçek bir kullanıcı iletisi içermeden `before_agent`'tan geçerse (kopya sıfırlanır ama `this_run` aynı kalır), okuma yer tutucuyu `found=True` ile döndürür; bu sessiz bir hata olur. Bugünkü çağrı yollarında böyle bir girdi bulamadım. Bu yolu kapatmak için ucuz bir savunma var: kopyalamada `not cleared(m)` koşulu eklemek.
- **Kabul ölçütü:** Benzetim betiği bu worktree'de yok; kabul sunucu ölçümüne bağlı.
