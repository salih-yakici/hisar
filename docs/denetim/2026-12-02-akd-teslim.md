PLAN SÜRÜMÜ: `5c08f85ac251bd475186fe8ed4793adfffe2ac0f` — `docs/planlar/AKD.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Teslim kapısı, dal `claude/akd`, HEAD `1f36f8b6992454e901644f810c776a7ac9373001`, kapsam origin/main..HEAD. Üç kod commit'i (62c85610, c964a7ab, bd66145a) planın üç adımıyla birebir örtüşüyor; yalnızca ölçüm aracına ve Makefile'a dokunuyor. Ürün kodu, şema ve dış yüzey değişmedi. Kapı komutlarını kendim koştum, hepsi yeşil. Anayasa ihlali bulmadım.

BULGULAR (önem sırasıyla):
Yok. Doğrulanan noktalar:
1. [§10 Teslim kapısı ön koşulları]
   - Tasarım kaydı `docs/denetim/2026-12-02-akd-tasarim.md` var: KARAR UYGUN, PLAN SÜRÜMÜ 5c08f85a.
   - `git diff 5c08f85a -- docs/planlar/AKD.md` boş, yani plan onaylandığı sürümden beri değişmemiş.
   - İnceleme kaydı `docs/denetim/2026-12-02-akd-inceleme-hat.md` GEÇER.
   - `python3 .github/scripts/tl_approval.py origin/main HEAD` → çıkış 0, "6 commit denetlendi, 0 sorunlu".
2. [§10 Kapsam, teslim 1] `git diff --stat origin/main..HEAD` kod tarafında yalnızca beş dosya gösteriyor: `evals/team_bench.py`, `evals/team_eval.py`, `evals/patterns/run_eval.py`, `backend/tests/test_team_eval.py`, `infra/Makefile`. Geri kalanlar plan ve iki kayıt.
   - Adım 1: `_single_root`, `_team`, `run_delegate_scenario`, `team_scenario` artık kip alıyor; `add_mode_option`, `chosen_mode` ve `Bench.run` eklendi; Langfuse adı `run_label` ile üretiliyor.
   - Adım 2: dönüşe `steps` / `not_found` eklendi; `search_trail` ve `stalled` saf işlevler; rapor başlığında kip, özet satırı, "Arama izi" sütunu var; bölüm anahtarı auto'da `<yol>`, diğer kiplerde `<yol>_<kip>`.
   - Adım 3: Makefile'a `$(if $(mode),--mode $(mode),)` ve yardım satırı eklendi.
   - Planda olmayan iş ya da eksik kalan adım yok.
3. [§10 Etki haritası, ADR-101; teslim 12] Planın aramalarını HEAD'de kendim yeniden koştum (`_single_root`, `_team(`, `run_delegate_scenario`, `team_scenario(`, `team_report(`, `write_team_report`, `eval-patterns`). Çıkan tüketiciler haritayla aynı:
   - `team_bench.py:164`, `:204`
   - `team_eval.py:219`, `:290`
   - `run_eval.py:210`, `:361`, `:388`
   - `test_team_eval.py:83`, `:223`
   - Yalnızca adı anan, değişmeyen belgeler: `.claude/agents/ai-quality.md:33`, `docs/19:193–196`, `docs/adr/README.md:3439,3453,3484`.
   Haritada olmayan tüketici yok. Taşıma, yeniden dışa aktarım ya da kalıcı ad değişikliği yok.
4. [team-workflow sahiplik, teslim 10]
   - 62c85610 ve c964a7ab yalnızca `evals/` ile `backend/tests/test_team_eval.py`'ye dokunuyor; sahip ai-quality. Kök test dosyası test-engineer'ın, ama "Testi kim yazar" kuralı uygulanmış ve planda test-engineer danışılan olarak yazılı.
   - bd66145a yalnızca `infra/Makefile`'a dokunuyor; sahip devops.
   - Üç kod commit'inde de `TL onayı: 2026-12-02 — "Onayla (Önerilen)"` ve `Denetim: docs/denetim/2026-12-02-akd-tasarim.md @ 5c08f85a…` satırları var.
   - Bağlı dosya, TL istisnası ya da göç yok.
5. [§4.2 boyut ve temiz kod]
   - Satır sayıları: `run_eval.py` 398 (≤ 400; plan en çok 3 satır izin veriyordu, 1 eklendi), `team_eval.py` 299, `team_bench.py` 221.
   - Bayrak parametresi, yutulan hata, ölü kod ya da sihirli değer yok.
   - Kip değer kümesi sözleşmedeki `RetrievalMode` (§6 madde 0). auto dışı bir kip ekip dışı yolda verilirse `ap.error` ile açık hata dönüyor, sessizce yok sayılmıyor.
6. [§7.7 içerik] `search_trail` yalnızca araç adını ve `(boş)` işaretini yazıyor. Testte gizli soru metninin (`S-11873`) izde olmadığı denetleniyor. Yeni log ya da print yok (`test_logging` yeşil).
7. [§1.1 yama] Yok. Ürün davranışına dokunulmuyor. İz ve "bulunamadı" bilgisi ürünün kendi `metadata.steps` / `metadata.not_found` çıktısından okunuyor.
8. [§9 test, teslim 9] Testler davranışı ölçüyor:
   - Kip her uzmana ve single köküne ulaşıyor; varsayılan auto.
   - CLI hata yolları test ediliyor.
   - `stalled` sekiz durumla sınanıyor; alt asistan ve iki kat iç içe düzey dahil.
   - Hatalı koşu oranın paydasına girmiyor.
   - auto yenilemesi always bölümünü silmiyor.
   - Uçtan uca test gerçek `AgentRunner` ve `httpx.MockTransport` ile always + y02 senaryosunu koşuyor.
   Plandan tek ayrılış: uçtan uca testte cevabı `NOT_FOUND_ANSWER` sabitiyle karşılaştırmak yerine ürün çıktısı `row["not_found"]` denetleniyor. Bu, tasarım kaydının ikinci önerisinin uygulanması; ölçülen davranış aynı, iç sabite bağımlılık kalkıyor. Kabul ölçütünü daraltmıyor.
9. [§13 bitti tanımı]
   - Belge gerekmiyor (plan: "Belge: yok", docstring'ler güncel).
   - Ön yüz değişmedi; tsc ve vitest gerekmiyor.
   - Bağımlılık değişmedi; pip-audit ve voice-agent kapısı etkilenmiyor.

Koşulan kapılar (kendim, çıkış kodlarını okudum):
- `cd backend && uv run pytest -q -p no:cacheprovider` → 0, "4027 passed, 11 skipped, 45 deselected, 1 warning in 264.31s"
- `uv run --frozen pytest -q tests/test_team_eval.py tests/test_eval_patterns.py tests/test_evals_import.py tests/test_logging.py tests/test_agent_docs.py` → 0, "93 passed"
- `uv run --frozen ruff check .` → 0
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0
- `make -n eval-patterns path=single mode=always` → `--mode always` geçiyor; `mode=` verilmezse `--mode` yok, yani komut eskisiyle aynı
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0

Şartların durumu: Tasarım kaydı UYGUN, şart yoktu. Önerilerin durumu:
- Öneri 1 (hatalı koşu paydada değil): uygulandı, `team_eval.py:238`.
- Öneri 2 (ürün çıktısı `not_found` denetimi): uygulandı.
- Öneri 3 (`run_label` yardımcısı): uygulandı.
- Öneri 4 (`search_trail` / `delegations` ortak gezgin): uygulanmadı. Karar etkilemez; iki işlev farklı çıktı üretiyor.

ÖNERİLER (karar etkilemez):
- İnceleme kaydındaki DÜŞÜK bulgu (auto bölüm başlığına `· arama kipi: auto` eki eklendi) tüketicisiz. `git grep "## Yol:"` başlığı okuyan kod göstermedi. Olduğu gibi kalabilir.
- Açık risk TL'nin sunucu ölçümünde:
  - `stalled`, ilk adım boş ve o düzeyde bağlantı adımı yoksa doğru döner. Model ikinci, dolu bir aramayla belgeden cevap verse de koşu `stalled` sayılır. y03 gibi bağlantı gerektirmeyen senaryolarda bu oran "hata" diye okunmamalı.
  - K3 eşiği (yarıdan çoğu) yalnızca altı hedef senaryoya (y02, b01, b02, c02, h02, w02) uygulanmalı.
  - Delegate'te satır düzeyindeki `stalled` uzmanlardan biri takılınca doğru olur; senaryo ayrıntısı "Arama izi (ilk koşu)" sütunundadır.
- Düzeltme bu planın kapsamında değil; ölçüm sonucuna göre ayrı plan açılacak (planın "Sonraki plan" bölümü).

İlgili dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/AKD.md, /Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akd-tasarim.md, /Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akd-inceleme-hat.md, /Users/salihyakici/Documents/hisar/evals/team_eval.py, /Users/salihyakici/Documents/hisar/evals/team_bench.py, /Users/salihyakici/Documents/hisar/evals/patterns/run_eval.py, /Users/salihyakici/Documents/hisar/backend/tests/test_team_eval.py, /Users/salihyakici/Documents/hisar/infra/Makefile
