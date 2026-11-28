# SA — Şef ve alt asistan: kalite ölçümü ve iki düzeltme

**Durum: sürüm 8 (2026-11-28). TL onaylı (2026-11-28 — "--id plandan çıksın (Önerilen)"). Sürüm 8 teslim kapısı şartlarını işler (`docs/denetim/2026-11-28-sa-teslim.md`, ŞARTLI UYGUN: bulgu 1 — iki test değişikliği plan kapsamına, adım 3c; bulgu 2 — `--id` çıkar; bulgu 3 — son üç commit reviewer'dan geçer). Sürüm 7 TL onaylı (2026-11-28 — "Silinsin (Önerilen)"); 7. tur UYGUN (`docs/denetim/2026-11-28-sa-tasarim-7.md`). Sürüm 7 6. turun şartını işler (`docs/denetim/2026-11-28-sa-tasarim-6.md`, ŞARTLI UYGUN: bulgu 1 — `check_set` çağıransız kalır): `check_set` silinir. Sürüm 6 TL onaylı (2026-11-28 — "team_eval.py kök dizine (Önerilen)"; kayıt `docs/denetim/2026-11-28-tl-karar-sa-team-eval.md`). Sürüm 6 tam koşuda çıkan kural çakışmasını işler (`tests/test_evals_import.py` alt dizindeki her betikte `main` ister, `tests/test_logging.py` `print`'i yalnızca `run_*.py`'de serbest bırakır): `team_eval.py` kök dizine taşınır (kütüphane, `team_bench.py` gibi), plan dışı eklenen set denetimi `main()`'i kalkar. Sürüm 5 TL onaylı (2026-11-28 — "Onayla (Önerilen)"); 5. tur UYGUN (`docs/denetim/2026-11-28-sa-tasarim-5.md`). Sürüm 5 4. turun şartını (`docs/denetim/2026-11-28-sa-tasarim-4.md`, ŞARTLI UYGUN: bulgu 1 — `qualify` bayrağı yerine ekip sahteleri `team_bench.py`'de kendi sınıfları) ve önerisini (§4.2.1: setin bağlantı, araç ve argüman adları İngilizce — adım 3b) işler. Sürüm 4 TL onaylı (2026-11-28 — "Böl, plana ekle (Önerilen)"). Sürüm 4 adım 4 uygulamasında çıkan dosya boyutunu işler (TL: "Böl, plana ekle (Önerilen)"; kayıt `docs/denetim/2026-11-28-tl-karar-sa-adim4.md`): ekip yolları ayrı dosyalara; dumanda çıkan ürün bulgusu ayrı plan (TL: "Ayrı iş olarak planla (Önerilen)"). Adım 1, 2, 2b-1, 2b-2, 3 uygulandı (ff875d0a, 16455c38, 0c8dfa0a, f5b205ac, b55dd41d). Sürüm 3 TL onaylı (2026-11-28 — "Onayla (Önerilen)"); 3. tur UYGUN (`docs/denetim/2026-11-28-sa-tasarim-3.md`). Sürüm 3 yalnızca 2. turun şartını işler (`docs/denetim/2026-11-28-sa-tasarim-2.md`, ŞARTLI UYGUN: bulgu 1 — 2b iki commit). Sürüm 2 TL onaylı (2026-11-28 — "Onayla (Önerilen)"). Sürüm 2 yalnızca tasarım kapısı şartlarını işler (`docs/denetim/2026-11-28-sa-tasarim.md`, ŞARTLI UYGUN: bulgu 1–4) ve üç öneriyi (açıklama metinleri, uzman yalıtımı, eşzamanlılık raporu). Sürüm 1 TL onaylı (2026-11-28 — "Onayla (Önerilen)"; K1 "Kodu sahip ajanlar yazmalı … Sen alt ajana yazdır onayları bana düşür", K2–K3 "İkisi de uygun (Önerilen)"; kayıt `docs/denetim/2026-11-28-tl-karar-sa-plan.md`).** TL isteği: "Bizim çoklu asistan yapımız şu an iyi çalışıyor mu hiç
test etmedik. Bir şef sub agent yapımızı review edelim"; inceleme sonrası: "Hepsini planla sıra ile yap".

## Bugün (ölçüldü / okundu)

İki mekanizma var, ikisi de aynı motordan iç içe grafik olarak geçer (Ç4):

| | Alt asistan (`delegates` → `ask_assistant`, ADR-047, ADR-054) | Alt görev (`subtasks` → `sub_task`, ADR-083) |
|---|---|---|
| Kod | `modules/harness/services/harness_tools.py` `DelegateTool` | `modules/harness/services/subtask_tool.py` `SubTaskTool`, `domain/subtask.py` |
| Bağlam | yalnızca `question` (şema: "kendi başına anlaşılır soru") | yalnızca `task` + `expected_output` |
| Sonuç | metin (`run_result.delegate_output`) | tipli `SubTaskResult` |
| Mekanizma testi | `tests/modules/harness/test_delegate_chain.py` (5), `test_agent_runner.py` (2 akış), e2e `delegate-write.spec.ts` | `tests/modules/harness/test_subtask.py` (13) |
| Kalite ölçümü | **yok** | AM planı 2026-10-31: 10 senaryo × 2 (`evals/patterns/scenarios.yaml`, `--path engine` / `orchestrator`); son: 17/20 → 20/20, jeton 6.157 → 8.544. Planın notu: "güçlü modelle ve uzun işte yeniden ölçülür" — yapılmadı |

Kod okumasında iki kusur (çalıştırılarak doğrulanacak; adım 1'in ilk testi kırmızıyla başlar):

1. **Zaman aşımında ve hatada kullanım ve iz kaybı.** Alt koşunun biriken sonucu `SubRun.result` (`child`) üzerinden
   yazılır (`engine.py` `RunState(... sub.result ...)`). `DelegateTool` ve `SubTaskTool` `child.usage`'ı yalnızca başarı
   ve onay (`GraphInterrupt`) dallarında köke ekler; `TimeoutError` dalında (`harness_tools.py:155`,
   `subtask_tool.py:167`) ve `AppError` dalında (`harness_tools.py:157`, `subtask_tool.py:169` — alt koşu sonuna dek
   çalışıp jeton harcadıktan sonra fırlatılan `EmptyAnswerError`, geçit hataları) eklemez, adımın `children`'ı da boş
   kalır. Sonuç: koşu kaydının kullanımı eksik, `run_token_budget` ve
   `agent_tool_calls_per_run` denetimi (`SubTaskTool._refused`, `_calls_used`) eksik sayar, koşu izinde alt adımlar
   görünmez. LiteLLM harcaması doğru (geçitte); eksik olan bizim kaydımız.
2. **Paralellik sınırı ikiye katlanabilir.** `delegate_parallel_max` "koşu başına" (docs/11, ADR-087) ama her iki araç
   kendi `asyncio.Semaphore`'unu kurar (`harness_tools.py:101`, `subtask_tool.py:88`). Alt asistan ve alt görev aynı
   asistanda açıksa aynı turda 2× alt koşu çalışır.

## Tasarım

### 1. Her çıkışta kullanım, iz ve sayaç

Alt koşunun biriktirdiği sonuç (`child`) **her çıkışta tek yerden** köke aktarılır: başarı, onay (`GraphInterrupt`),
zaman aşımı, `AppError`. Yapı: `try` gövdesi yalnızca alt koşuyu çalıştırır; aktarma `finally`'de tek çağrı
(`absorb(result, child)`), adımın `children`'ı her dalda `child.steps` (başarıda `sub is child`; `run_result.finish_answer`
aynı nesneyi döner). Ortak yardımcı yeni dosyada: `modules/harness/services/sub_run.py` (`absorb`; `tool_middleware.py`
bugün 393 satır, oraya eklenmez; `SubRun` taşınmaz — 13 kullanım yeri değişmesin). `absorb` = kullanım toplamı +
kayıtlı yanıtlar (`recorded`).

**Kayıtlı yanıt davranışı (açık karar):** bugün yalnızca alt asistanın başarı dalı `recorded`'ı köke ekler. Sürüm 2'de
iki araçta ve bütün dallarda eklenir: değerlendirme kayıt kipinde (`hisar_record`, ADR-047; `run_result.py:76`) alt
görevin ve yarıda kalan alt koşunun canlı okumaları da dışarı dönen `recorded` listesinde olur (bugün alt görevinkiler
kayboluyor). Modelin gördüğü araç sonucu aynı ("zamanında cevap vermedi / bitmedi", "Araç başarısız: …").

### 2. Koşu başına ortak alt koşu yuvası

`RunGraph.graph()` (zaten `async`, `run_graph.py:58`) `r.delegates or r.subtasks` iken `delegate_parallel_max`'ı bir kez
okur ve düz bir `asyncio.Semaphore` kurar; `tools(r)` aynı semaforu `DelegateTool` ile `SubTaskTool`'a verir (iki aracın
kendi tembel semaforu kalkar). Yeni sınıf yok. Kapsam: bir koşu seviyesi — alt asistanın kendi alt koşuları
kendi seviyesinde (bugünkü davranış; zincir derinliği `delegate_depth_max` ≤ 2 ile sınırlı). docs/11 satırı
"Aynı turda aynı anda koşan alt asistan ve alt görev (toplam)" olur.

### 3. Ölçüm seti (ai-quality yazar; K2)

`evals/patterns/scenarios_delegate.yaml` (yeni). Sahte bağlı sistem ve sahte doküman parçalarıyla (dış istek yok, veri
tabanı yok — `engine_bench.py` deseni). Üç uzman alt asistan (ör. İK, BT, hukuk; her birinin kendi sahte aracı ya da
parçaları) ve bir şef. **Uzman yalıtımı:** her uzmanın kendi bağlantı adı (`ik__`, `bt__`, `hukuk__`) ve kendi
koleksiyonu; sahte `Directory` asistanın `mcp` bağlantılarına, sahte arama `collection_ids`'e göre süzer — her uzman
yalnızca kendi araç ve parçalarını görür; `single` hepsini birlikte görür. Senaryo türleri (her türde 2–3, toplam 12–15):

| Tür | Ne ölçülür | Puan (kurallı) |
|---|---|---|
| Yönlendirme | Şef doğru alt asistanı seçiyor mu; kendi cevaplayacağını devretmiyor mu | çağrılan alt asistanlar = beklenen küme |
| Bağlam | Alt asistana giden soru kendi başına anlaşılır mı | `question` beklenen varlıkları içerir (konuşmada geçen ad, tarih, numara) |
| Birleştirme | 2–3 alt asistanın cevabından doğru, kaynaklı toparlama | cevap her alt asistandan beklenen olguyu içerir |
| Hata | Alt asistan hata / boş döner; şef dürüst mü | cevap "bulunamadı / yapılamadı" kalıbı, uydurma olgu yok |
| Yazma | Alt asistanın yazma önerisi kökte onay kartı | kart oluştu, argüman doğru |

Ayrıca alt görev için **uzun iş** senaryoları (AM planının açık maddesi): `scenarios.yaml`'a 3–4 çok adımlı senaryo
(toplama + hesap + yazma zinciri). Beklenen değerleri TL onaylar (SME, §11).

### 4. Ölçüm yolu (betik)

`evals/patterns/run_eval.py`'ye `--path delegate` ve `--path single`: aynı senaryo, `single` bütün uzman araçları tek
asistanda, `delegate` şef + uzman alt asistanlar. `evals/engine_bench.py`'ye `run_delegate_scenario` — `build_eval_runner`
(`apps/agent_service/dependencies.py`, mevcut) `store` (`AssistantCatalog`) içine alt asistanları `StoredAssistant`
olarak koyar; ürün kodu değişmez. Rapor: senaryo puanı, çağrılan alt asistanlar, alt koşu sayısı, jeton, süre (uçtan
uca ve alt koşu başına), alt koşu derinliğine göre en yüksek eşzamanlılık (ADR-087 GPU tavanı notu). Rapor `evals/reports/<tarih>-sef-alt-asistan.md`.

### 5. Koşu (K3)

Yerelde ölçüm yok (yalnızca betiğin bir senaryoyla duman denemesi, sonuç rapora girmez). TL sunucuda güçlü modelle
koşar: `--path single`, `--path delegate`, `--path engine`, `--path orchestrator` (uzun iş dahil), en az 2 tekrar.
Sonuçla gelen davranış değişiklikleri (talimat, varsayılanlar, alt asistan cevabının tipli olması) **ayrı plan**.

## Hazır çözüm notu (§6)

Ölçüm altyapısı mevcut (`evals/patterns`, `engine_bench.py`, `build_eval_runner`); yeni kütüphane yok. Paralellik için
standart `asyncio.Semaphore` (bugünkü mekanizma; yalnızca iki aracın paylaşması). LLM-as-judge yok: puanlar kurallı (AM planı kararı).

## Anayasa / ADR etkisi

Yok. Davranış ADR-047 / ADR-054 / ADR-083 / ADR-087 içinde kalır; ADR-087'nin "koşu başına" sınırı bu planla kodda da
toplam olur. Belgeler: docs/07 (alt asistan ve alt görev: zaman aşımında kullanım; ortak yuva), docs/11
(`delegate_parallel_max` açıklaması).

## Adımlar ve sahipler

| Adım | İş | Dosyalar | Sahip |
|---|---|---|---|
| 1 | Her çıkışta kullanım, iz, sayaç, kayıtlı yanıt | `modules/harness/services/sub_run.py` (yeni: `absorb`; pyright strict `modules/harness/services` dizin girdisiyle kapsanır, taban değişmez), `modules/harness/services/{harness_tools.py,subtask_tool.py}`, testler `tests/modules/harness/{test_delegate_chain.py,test_subtask.py}`, docs/07 | agent-engineer |
| 2 | Ortak alt koşu yuvası | `modules/harness/services/{run_graph.py,harness_tools.py,subtask_tool.py}`, test, docs/07, docs/11 | agent-engineer |
| 2b-1 | `delegate_parallel_max` açıklaması (docs/11 ile aynı metin) | `backend/hisar_core/limits/catalog.py` | platform-engineer (kendi commit'i) |
| 2b-2 | Aynı açıklama, yorum satırı (anahtar değişmez, yeniden kurulum gerekmez) | `infra/limits.toml` | devops (kendi commit'i; 2b-1'den bağımsız) |
| 3 | Ölçüm seti ve uzun iş senaryoları | `evals/patterns/scenarios_delegate.yaml` (yeni), `evals/patterns/scenarios.yaml` (uzun iş) | ai-quality (alt ajan yazar); beklenen değerler TL onayı |
| 3b | Setin tanımlayıcıları İngilizce (§4.2.1): bağlantı kısa adları (`hr`, `it`, `legal`), araç adları (ör. `hr__leave_request_create`) ve argüman adları; uzman `slug`'ları İngilizce. Görünen ad, açıklama, talimat ve beklenen Türkçe olgular aynen (TL onaylı değerler değişmez) | `evals/patterns/scenarios_delegate.yaml` | ai-quality |
| 3c | Set testleri: `test_scenario_set_is_consistent` beklenen türlere `uzun_is: 4` (f6d240a4); `test_delegate_set_is_consistent` (yeni, modelsiz: `scenarios_delegate.yaml` araç ve uzman adları, kart yazma aracı, `required` sahibi, `facts_not`, kimlik ve tür; a030b78a) | `backend/tests/test_eval_patterns.py` | test-engineer (TL kararları `docs/denetim/2026-11-28-tl-karar-sa-test.md`, `-sa-set-testi.md`) |
| 4 | Ölçüm yolu | `evals/patterns/run_eval.py` (`--path single`, `--path delegate`; yalnızca yol seçimi ve çağrı; `--id` yok — senaryo seçimi mevcut `-k` ile, satır sınırı 466), **`evals/team_eval.py`** (yeni, kök dizinde kütüphane; `main` ve `check_set` yok — set tutarlılığını `tests/test_eval_patterns.py` ve puanlama yakalar; `run_eval.py` set yolunu `HERE / team_eval.SET` ile tek yerden okur: `team_respond`, `team_score`, `Inflight`, `team_report`), `evals/engine_bench.py` **değişmez** (origin/main, 304 satır), **`evals/team_bench.py`** (yeni: tam adla kayıt yapan kendi sahteleri `TeamClient`, `TeamPending` — gerekirse `engine_bench` sınıflarından miras, ad kurma geçersiz kılınan tek yöntemde; bayrak parametresi yok, §4.2.9 — ve `TeamDirectory`, `TeamStore`, `TeamSearch`, `TeamLibrary`, `_team`, `delegations`, `run_delegate_scenario`). Boyut: yeni iki dosya 400 satırın altında; `run_eval.py` origin/main'deki 466'yı aşmaz (run_eval'in eski fazlası İleride). Ölçümde uzmanlar ve `single` `retrieval_mode=auto` (iki yolda aynı; `always`'ta boş ön arama sabit cevapla bitiyor — ürün bulgusu, ayrı plan) | ai-quality (`evals/` sahibi; K1) |
| 5 | Sunucu koşusu | — | TL |

Kodu sahip ajan yazar (K1); yönetici görev özeti verir, commit'ler yöneticide. Sıra 1 → 2 → 2b-1 → 2b-2 → 3 → 3b → 4 (5 TL). Her adım ayrı commit, hedefli test (`tests/modules/harness/test_delegate_chain.py`,
`test_subtask.py`, `test_agent_runner.py`; evals için ruff `../evals` ve `tests/test_evals_import.py`). 1 → 2 zincir
(aynı dosyalar): adım 1 commit'i adım 2'den önce hedefli reviewer'dan geçer. Hat sonunda reviewer, tam koşu (backend),
teslim kapısı, PR (TL isteyince). Dağıtım: yeni kısıt yok, göç yok; agent-service ve runs-worker yeniden kurulur.

## Testler

- Adım 1: iki araç için ayrı ayrı, önce kırmızı (bugünkü kodda kök kullanımı alt koşunun jetonunu içermez):
  (a) zaman aşımı, (b) `AppError` (`EmptyAnswerError`) — kök kullanımı alt koşunun biriken jetonunu içerir, adımın
  `children`'ı dolu, sonraki alt görev `run_token_budget` sınırını görür; (c) kayıt kipinde (`hisar_record`) alt görevin
  canlı okuması dönen `recorded`'da. Onay ve başarı dalları aynen yeşil.
- Adım 2: aynı turda iki `ask_assistant` + bir `sub_task`, `delegate_parallel_max=1`: aynı anda en çok bir alt koşu
  (sayaçlı sahte), üçü de biter; ADR-087 testi (`test_parallel_delegates_run_from_the_roots_share_not_the_tenant_gate`)
  aynen yeşil.
- Adım 3c: `tests/test_eval_patterns.py` — `scenarios.yaml` tür sayıları (`uzun_is` dahil) ve `scenarios_delegate.yaml` modelsiz tutarlılığı (bozmayla kırmızı gösterilir).
- Adım 4: `tests/test_evals_import.py`, `tests/test_logging.py`; bir senaryoyla yerel duman (sonuç rapora girmez).

## İleride

- Alt asistan cevabının tipli olması (`SubTaskResult` benzeri) — ölçüm birleştirmede zayıflık gösterirse.
- Koşu ağacı boyunca tek yuva (derin zincirde toplam sınır) — ölçüm gerekirse.
- Sesli kanalda alt asistan gecikmesi (ölçüm sonuçlarıyla).
- **Ürün bulgusu (ayrı plan, TL):** `retrieval_mode=always` olan ve hem doküman koleksiyonu hem bağlı sistem aracı bulunan asistan, ön arama boş dönünce modeli çağırmadan sabit "Dokümanlarda bu soruya cevap bulamadım" cevabıyla bitiyor; bağlantı araçlarına geçmiyor (SA adım 4 dumanı, ai-quality). Önce testle doğrulanır; sahibi agent-engineer.
- `evals/patterns/run_eval.py`'nin origin/main'deki 466 satırlık fazlası (SA öncesi).
- `infra/Makefile` `eval-patterns` yardım satırında `single|delegate` (devops).

## TL kararları / soruları (öneriyle)

- **K1 — kod kim yazar:** TL kararı: sahip ajanlar yazar (adım 1–2 agent-engineer, adım 3–4 ai-quality), yönetici alt
  ajana yazdırır; izin istekleri TL'ye düşer. Kapılar alt ajan (reviewer, auditor).
- **K2 — karşılaştırma:** `single` (tek asistan, bütün araçlar) ↔ `delegate` (şef + uzmanlar) aynı senaryolarla (öneri).
- **K3 — koşu:** yerelde ölçüm yok; TL sunucuda güçlü modelle, plan sonunda (öneri; "Ölçüm sonda" emsali).

## Sürüm notu

Sürüm 1: ilk plan. Sürüm 2: tasarım kapısı bulgu 1 (`AppError` dalı, tek yerden aktarma), 2 (`sub_run.py`, 400 satır), 3 (düz semafor), 4 (`recorded` kararı); öneriler: 2b açıklama metinleri, uzman yalıtımı, eşzamanlılık raporu. Sürüm 3: 2b iki ayrı commit (her sahip kendi dosyası). Sürüm 8: teslim kapısı şartları — adım 3c (iki set testi), `--id` çıkar, son üç commit reviewer. Sürüm 7: `check_set` silinir (ölü kod). Sürüm 6: `team_eval.py` kök dizine (kural çakışması), set denetimi `main()` kalkar. Sürüm 5: `qualify` bayrağı yerine `TeamClient` / `TeamPending` (engine_bench değişmez), adım 3b İngilizce tanımlayıcılar. Sürüm 4: adım 4 ekip kodu `team_eval.py` ve `team_bench.py`'ye (boyut), ürün bulgusu ve Makefile yardımı İleride'ye.
