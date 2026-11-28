# SA — Şef ve alt asistan: kalite ölçümü ve iki düzeltme

**Durum: sürüm 1 (2026-11-28). TL onaylı (2026-11-28 — "Onayla (Önerilen)"; K1 "Kodu sahip ajanlar yazmalı … Sen alt ajana yazdır onayları bana düşür", K2–K3 "İkisi de uygun (Önerilen)"; kayıt `docs/denetim/2026-11-28-tl-karar-sa-plan.md`); denetmen bekliyor.** TL isteği: "Bizim çoklu asistan yapımız şu an iyi çalışıyor mu hiç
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

1. **Zaman aşımında kullanım ve iz kaybı.** Alt koşunun biriken sonucu `SubRun.result` (`child`) üzerinden yazılır
   (`engine.py` `RunState(... sub.result ...)`). `DelegateTool` ve `SubTaskTool` `child.usage`'ı yalnızca onay
   (`GraphInterrupt`) dalında köke ekler; `TimeoutError` dalında (`harness_tools.py:155`, `subtask_tool.py:167`)
   eklemez, adımın `children`'ı da boş kalır. Sonuç: koşu kaydının kullanımı eksik, `run_token_budget` ve
   `agent_tool_calls_per_run` denetimi (`SubTaskTool._refused`, `_calls_used`) eksik sayar, koşu izinde alt adımlar
   görünmez. LiteLLM harcaması doğru (geçitte); eksik olan bizim kaydımız.
2. **Paralellik sınırı ikiye katlanabilir.** `delegate_parallel_max` "koşu başına" (docs/11, ADR-087) ama her iki araç
   kendi `asyncio.Semaphore`'unu kurar (`harness_tools.py:101`, `subtask_tool.py:88`). Alt asistan ve alt görev aynı
   asistanda açıksa aynı turda 2× alt koşu çalışır.

## Tasarım

### 1. Zaman aşımında kullanım, iz ve sayaç

`TimeoutError` dalı onay dalıyla aynı kuralı izler: `child.usage` köke eklenir, adımın `children`'ı `child.steps`,
`recorded` köke eklenir (alt asistan). Ortak yardımcı: `services/tool_middleware.py`'de `absorb(result, child)` (kullanım
+ kayıtlı yanıt; onay, zaman aşımı ve başarı dallarında aynı çağrı — üç kopya tek yere). Davranış: modelin gördüğü
araç sonucu aynı ("zamanında cevap vermedi / bitmedi"); değişen yalnızca kayıt ve sayaçlar.

### 2. Koşu başına ortak alt koşu yuvası

`run_graph.tools()` bir `SubRunSlots` nesnesi kurar (tembel `asyncio.Semaphore`, sınır `delegate_parallel_max`, ilk
çağrıda kurumdan okunur) ve `DelegateTool` ile `SubTaskTool`'a aynı nesneyi verir. Yer: `services/tool_middleware.py`
(`SubRun` ile aynı dosya; iki aracın ortak bağımlılığı). Kapsam: bir koşu seviyesi — alt asistanın kendi alt koşuları
kendi seviyesinde (bugünkü davranış; zincir derinliği `delegate_depth_max` ≤ 2 ile sınırlı). docs/11 satırı
"Aynı turda aynı anda koşan alt asistan ve alt görev (toplam)" olur.

### 3. Ölçüm seti (ai-quality yazar; K2)

`evals/patterns/scenarios_delegate.yaml` (yeni). Sahte bağlı sistem ve sahte doküman parçalarıyla (dış istek yok, veri
tabanı yok — `engine_bench.py` deseni). Üç uzman alt asistan (ör. İK, BT, hukuk; her birinin kendi sahte aracı ya da
parçaları) ve bir şef. Senaryo türleri (her türde 2–3, toplam 12–15):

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
uca ve alt koşu başına). Rapor `evals/reports/<tarih>-sef-alt-asistan.md`.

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
| 1 | Zaman aşımında kullanım, iz, sayaç | `modules/harness/services/{tool_middleware.py (absorb),harness_tools.py,subtask_tool.py}`, testler `tests/modules/harness/{test_delegate_chain.py,test_subtask.py}` (zaman aşımı: kök kullanımı alt koşunun biriken jetonunu içerir, adımın `children`'ı dolu, sonraki alt görev bütçe sınırını görür), docs/07 | agent-engineer |
| 2 | Ortak alt koşu yuvası | `modules/harness/services/{tool_middleware.py (SubRunSlots),run_graph.py,harness_tools.py,subtask_tool.py}`, test (alt asistan + alt görev aynı turda, `delegate_parallel_max=1` → en çok bir alt koşu aynı anda; sayaçlı sahte alt koşu), docs/07, docs/11 | agent-engineer |
| 3 | Ölçüm seti ve uzun iş senaryoları | `evals/patterns/scenarios_delegate.yaml` (yeni), `evals/patterns/scenarios.yaml` (uzun iş) | ai-quality (alt ajan yazar); beklenen değerler TL onayı |
| 4 | Ölçüm yolu | `evals/patterns/run_eval.py` (`--path single`, `--path delegate`, rapor sütunları), `evals/engine_bench.py` (`run_delegate_scenario`) | ai-quality (`evals/` sahibi; K1) |
| 5 | Sunucu koşusu | — | TL |

Kodu sahip ajan yazar (K1); yönetici görev özeti verir, commit'ler yöneticide. Sıra 1 → 2 → 3 → 4 (5 TL). Her adım ayrı commit, hedefli test (`tests/modules/harness/test_delegate_chain.py`,
`test_subtask.py`, `test_agent_runner.py`; evals için ruff `../evals` ve `tests/test_evals_import.py`). 1 → 2 zincir
(aynı dosyalar): adım 1 commit'i adım 2'den önce hedefli reviewer'dan geçer. Hat sonunda reviewer, tam koşu (backend),
teslim kapısı, PR (TL isteyince). Dağıtım: yeni kısıt yok, göç yok; agent-service ve runs-worker yeniden kurulur.

## Testler

- Adım 1: zaman aşımı testi önce kırmızı (bugünkü kodda kök kullanımı alt koşunun jetonunu içermez) — kusurun
  varlığını ölçer; sonra yeşil. İki araç için ayrı test. Onay ve başarı dalları aynen yeşil kalır.
- Adım 2: aynı turda iki `ask_assistant` + bir `sub_task`, `delegate_parallel_max=1`: aynı anda en çok bir alt koşu
  (sayaçlı sahte), üçü de biter; ADR-087 testi (`test_parallel_delegates_run_from_the_roots_share_not_the_tenant_gate`)
  aynen yeşil.
- Adım 4: `tests/test_evals_import.py`; bir senaryoyla yerel duman (sonuç rapora girmez).

## İleride

- Alt asistan cevabının tipli olması (`SubTaskResult` benzeri) — ölçüm birleştirmede zayıflık gösterirse.
- Koşu ağacı boyunca tek yuva (derin zincirde toplam sınır) — ölçüm gerekirse.
- Sesli kanalda alt asistan gecikmesi (ölçüm sonuçlarıyla).

## TL kararları / soruları (öneriyle)

- **K1 — kod kim yazar:** TL kararı: sahip ajanlar yazar (adım 1–2 agent-engineer, adım 3–4 ai-quality), yönetici alt
  ajana yazdırır; izin istekleri TL'ye düşer. Kapılar alt ajan (reviewer, auditor).
- **K2 — karşılaştırma:** `single` (tek asistan, bütün araçlar) ↔ `delegate` (şef + uzmanlar) aynı senaryolarla (öneri).
- **K3 — koşu:** yerelde ölçüm yok; TL sunucuda güçlü modelle, plan sonunda (öneri; "Ölçüm sonda" emsali).

## Sürüm notu

Sürüm 1: ilk plan.
