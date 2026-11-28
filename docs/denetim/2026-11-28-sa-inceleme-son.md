Sonuç: GEÇER

Üç commit'te KRİTİK, YÜKSEK ya da ORTA bulgu yok. Aşağıdaki üç DÜŞÜK bulgu yazanın takdirine bırakılır.

Bakılan commit'ler: f6d240a4, a5dfe88f, a030b78a. Kapsamı planla karşılaştırdım: docs/planlar/SA.md sürüm 8, adım 3c ve adım 4. TL kayıtları:
- docs/denetim/2026-11-28-tl-karar-sa-test.md
- docs/denetim/2026-11-28-tl-karar-sa-set-testi.md

Kapsam dışı değişiklik yok. Sahiplik doğru:
- test_eval_patterns.py'yi test-engineer yazdı; commit iletisinde `TL istisnası:` satırı var.
- evals/ değişikliğini ai-quality yazdı.

Taşıma (a5dfe88f) davranışı değiştirmemiş, kendim doğruladım:
- evals/team_eval.py'de `print`, `main`, `check_set`, `__file__`, `sys` ve `yaml` yok. Silinen `main()` yolu `Path(__file__).parent / SET` taşımadan sonra yanlış dizini gösterirdi; silinmesi doğru.
- Set dosyasının adı tek yerde (`team_eval.SET`). Ölçümde yolu `run_eval.py:410` `HERE / team_eval.SET` kuruyor.
- `infra/Makefile:19` `EVAL_PY = PYTHONPATH=.:../evals ...` olduğu için kök dizindeki `import team_eval` çözülüyor. `run_eval.py --help` Makefile ile aynı PYTHONPATH'le çıkış 0.
- Depoda `patterns.team_eval` ya da `check_set` başvurusu kalmamış (`git grep`).

f6d240a4: `uzun_is: 4` beklentisi setle tutarlı; test yeşil.

a030b78a: yeni test silinen `check_set`'in kurallarının hepsini taşıyor. Ek olarak kart aracının adını, `card_via` slug'ını, tekil kimlikleri ve tür başına en az iki senaryoyu da denetliyor. `required` sahibi denetiminde `tools[n]` için KeyError riski yok, çünkü önce adların kümede olduğu doğrulanıyor.

Kırmızı kanıtını kendim de ürettim (bellekte, depoya dokunmadan; betik /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/mut.py). Şu bozmalarda test kırmızı:
- kart aracı okuma aracı oldu
- bilinmeyen `card_via`
- yinelenen kimlik
- derlenmeyen `facts_not`
- `required` sahibi beklenen kümede değil
- `before` içinde bilinmeyen araç
- tür adında yazım hatası

[DÜŞÜK] `before` çiftlerinde `__answer__` gözcüsü dışlanmıyor; geçerli bir sette test yanlışlıkla kırmızı olur
Dosya: backend/tests/test_eval_patterns.py:155
Sorun: evals/patterns/scenarios_delegate.yaml:50-51'deki tanıma göre `check.before`, `run_eval.score` ile aynı anlamı taşıyor. `run_eval.py:51,115` `__answer__`'ı "cevaptan önce" anlamında kabul ediyor. Yeni test bu gözcüyü bilinmeyen araç sayıyor. Bellekte `["it__ticket_search", "__answer__"]` ekleyince test kırmızı oldu. Bugünkü sette `__answer__` geçmiyor ve hata sessiz değil, gürültülü. Ama setin tanımıyla çelişiyor; aynı dosyadaki `test_scenario_set_is_consistent` (satır 127) bu durumu `t != patterns.ANSWER` ile ele alıyor.
Çözüm: `*(n for pair in check.get("before", []) for n in pair if n != patterns.ANSWER)`.

[DÜŞÜK] `check.args` anahtarları denetlenmiyor; belge "geçen her araç adı" diyor
Dosya: backend/tests/test_eval_patterns.py:154-155 (belge satır 135)
Sorun: Setin tanımı `check.args`'ın anahtarlarını tam araç adı olarak veriyor (yaml:50 ve 64). Bellekte `args: {"it__nope": [["x"]]}` ekledim, test yeşil kaldı. Böyle bir hata ölçümde modelin hatası gibi görünür; TL kararının gerekçesi tam olarak bu risk. Bugünkü set `check.args` kullanmıyor ve silinen `check_set` de bunu denetlemiyordu, yani gerileme yok.
Çözüm: `names` kümesine `*(check.get("args") or {})` eklenmeli; kardeş test satır 126 bunu böyle yapıyor.

[DÜŞÜK] Fonksiyon içinde standart kütüphaneden `import re`; set dizini testte ikinci kez yazılmış
Dosya: backend/tests/test_eval_patterns.py:138, 143
Sorun: Dosyada fonksiyon içi import deseni ağır `evals` modülleri için var (`engine_bench`, `httpx`). Standart kütüphaneden `re` için gerek yok; modül başına alınabilir (§4.2 okunabilirlik). Ayrıca `EVALS / "patterns"` dizin bilgisi `run_eval.HERE` ile ikinci yerde tekrarlanıyor. Dosya adı tek yerde, ama dizin değişirse test hata verir; sessiz değil.
Çözüm: `import re` modül başına taşınmalı. Dizin için `Path(patterns.__file__).parent / team_eval.SET` kullanılabilir (isteğe bağlı).

Denetmene: not yok.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/test_eval_patterns.py tests/test_evals_import.py tests/test_logging.py tests/test_eval_retrieval.py` → çıkış 0, 76 passed in 3.84s.
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → çıkış 0.
- `uv run --frozen ruff check tests/test_eval_patterns.py` → çıkış 0.
- `PYTHONPATH=.:../evals uv run --frozen python ../evals/patterns/run_eval.py --help` → çıkış 0.
- Yukarıdaki betikle bellekte 9 bozma denendi: 7'si beklendiği gibi kırmızı. `__answer__` geçerli olduğu hâlde kırmızı oldu (bulgu 1); bilinmeyen `args` anahtarı yeşil kaldı (bulgu 2).
- Tam takım koşulmadı (görev gereği).

Doğrulanamayan risk: `make eval-patterns path=delegate` ile gerçek ölçüm koşusu yapılmadı; model ve LiteLLM gerekiyor, ölçüm sunucuda TL'de. Taşımanın ölçüm yolunu yalnızca import ve `--help` düzeyinde doğruladım.