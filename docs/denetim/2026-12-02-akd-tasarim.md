PLAN SÜRÜMÜ: `5c08f85ac251bd475186fe8ed4793adfffe2ac0f` — `docs/planlar/AKD.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Plan yalnızca ölçüm aracına dokunuyor (`evals/`, `infra/Makefile`); ürün kodu değişmiyor. Kip seçeneği ürünün kendi `Definition.retrieval_mode` alanını ve yanıttaki `metadata.steps` / `metadata.not_found` çıktısını kullanıyor. Etki haritasını HEAD'de (5c08f85a) kendim yeniden ölçtüm; eksik tüketici yok. Anayasa ihlali bulmadım.

BULGULAR (önem sırasıyla):
Yok. Doğrulanan noktalar:
1. [§10 Tasarım kapısı] TL onayı var. Commit iletisinde şu satır bulunuyor: `TL onayı: 2026-12-02 — "Onayla (Önerilen)"`. Plan dosyası onay commit'inden beri değişmemiş.
2. [§1.1, §6 madde 0] Plandaki yetenek iddialarını kaynaktan doğruladım:
   - `RetrievalMode` (`backend/modules/studio/contract/definition.py:46`) auto / routed / always değerlerini taşıyor.
   - Uzmanın kipi saklı tanımından geliyor: `assistant.py:81` `retrieval=d.retrieval_mode`, `DelegateTool` ise `resolver.resolve` çağırıyor.
   - `sub_task` her zaman AUTO kullanıyor (`subtask.py:41`).
   - Ön arama `Step("search_documents", …, empty=…)` adımını `result.steps`'e yazıyor (`tool_setup.py:261–263`). Sorgu `current_question(messages)[-500:]`.
   - Bağlantı adımlarının adı `mcp:` önekiyle başlıyor (`toolbox.py:92`).
   - Alt koşunun adımları `step_out` → `steps` ile, kök düzeyde `not_found.reason` ile çıktıya giriyor (`run_result.py`).
   - Senaryo tablosunu depo dışında bir geçici betikle yeniden hesapladım. Boş ön aramalı senaryolar: y02, y03, b01, b02, c02, h02, w02. Ön araması dolu olanlar: y01, b03, c01, c03, h01, h03, w01, w03. Planla birebir aynı.
   Yeni bağımlılık yok. argparse `choices` ve make deyimi (`eval-retrieval`, `infra/Makefile:203`) zaten var olan yetenekler.
3. [§10 Etki haritası, ADR-101] `_single_root`, `_team(`, `run_delegate_scenario`, `team_scenario`, `team_report`, `write_team_report`, `bench.run`, `team_eval.`, `team_bench.` ve `eval-patterns` adlarını `git grep` ile aradım. Bulunan tüketiciler planın listesiyle aynı:
   - `evals/team_bench.py:164`, `:202`
   - `evals/team_eval.py:175`, `:235`
   - `evals/patterns/run_eval.py:210`, `:362`, `:387`
   - `backend/tests/test_team_eval.py:80`, `:175`
   - `backend/tests/test_eval_patterns.py:71` (yalnızca `Bench(...)` kurucusu) ve `:139–167` (yalnızca set denetimi)
   - `evals/patterns_report.py:6` yalnızca `rate` kullanıyor; değişmiyor.
   - `backend/tests/test_agent_docs.py:506` belgelerdeki `make <hedef>` adlarını denetliyor. Hedef adı değişmediği için etkilenmiyor.
   - Bölüm işareti `^<!-- yol: (\w+) -->$` `single_always` biçimini okuyor. Sıralama anahtarı `(p not in TEAM_PATHS, p)` eski bölümleri koruyor.
   KY'de kaçan türden bir yapısal sabitleme bu planda yok.
4. [§4.2 dosya boyutu] `run_eval.py` 397 satır. Satır sınırının makinece zorlanmadığı iddiası doğru: `test_modules.py:143` `code_roots` evals'i kapsamıyor. Ölçümüme göre en çok iki yeni satır gerekiyor (`add_mode_option`, `chosen_mode`). Diğer değişiklikler var olan satırlara sığıyor; `:211` satırı `, mode=mode` eklenince 119 karakter olur, ruff sınırı 120. Planda sığmazsa durma koşulu ve `wc -l` denetimi var. `team_eval.py` 243 ve `team_bench.py` 218 satır; eklemelerle de 400'ün altında kalıyorlar.
5. [§4.3, test kuralları]
   - `test_logging.py`: print yalnızca `evals/.+/run_\w+\.py` dosyalarında serbest. Plan saf işlevleri `team_eval`'e koyuyor ve orada print yok. `ap.error` argparse'ın kendi çıkışı.
   - `test_evals_import.py`: kök `team_eval.py` için `main` aranmıyor (`path.parent == EVALS`).
6. [§9] Testler birim düzeyinde ve modelsiz. Model taşıyıcısı olarak var olan `_model` deseni (`httpx.MockTransport`) kullanılıyor. E2E yok. Hedefli koşu listesi ve tam koşu `backend-gates` ile teslim kapısından önce planlı.
7. [team-workflow sahiplik]
   - `evals/` ai-quality'nin (adım 1–2), `infra/Makefile` devops'un (adım 3). Kaynak önce, tüketici sonra.
   - `backend/tests/test_team_eval.py` kök test dosyası, sahibi test-engineer. "Testi kim yazar" kuralına göre değişikliği yapan sahip testini yazar; emsal SA2 5b (14b43c69). Planda test-engineer danışılan olarak yazılı.
8. [§8, §16] Yeni teknoloji yok. Ürün davranışı, şema ve dış yüzey değişmiyor. Kural kapsamı ve taban dosyalarına dokunulmuyor (tasarım kapısı madde 10–11 uygulanmıyor).

Şartların durumu: Önceki kayıt yok (ilk tasarım kapısı).

ÖNERİLER (karar etkilemez):
- `run_delegate_scenario` AppError dalında `meta = {}` kalıyor. Bu dalda `steps` ve `not_found` boş döner, `stalled` yanlış (false) sayılır. Hatalı koşuların bu oranın paydasına girdiği raporda bir cümleyle belirtilebilir, ya da `stalled` oranı hatasız koşular üzerinden verilebilir.
- Adım 2'deki uçtan uca testte cevabı `NOT_FOUND_ANSWER` ile karşılaştırmak yerine satırdaki `not_found` alanı (ürün çıktısı) denetlenebilir. Böylece kök testi harness iç sabitine bağlanmaz. Mevcut emsaller `tests/modules/harness` altında, kök testte değil.
- Langfuse koşu adındaki kip ekini (`single-always-1`) `team_eval`'deki bir yardımcıda üretmek `run_eval.py` satır bütçesini korur.
- `search_trail` adımları özyinelemeli geziyor, `team_bench.delegations` de aynısını yapıyor. İkinci bir gezgin yazmak yerine, adım ağacı üzerinde iki işlevin ortak bir iç döngüde birleştirilmesi değerlendirilebilir.

İlgili dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/AKD.md, /Users/salihyakici/Documents/hisar/evals/team_bench.py, /Users/salihyakici/Documents/hisar/evals/team_eval.py, /Users/salihyakici/Documents/hisar/evals/patterns/run_eval.py, /Users/salihyakici/Documents/hisar/backend/tests/test_team_eval.py, /Users/salihyakici/Documents/hisar/infra/Makefile
