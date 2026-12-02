Sonuç: GEÇER

Üç commit'te KRİTİK, YÜKSEK ya da ORTA bulgu yok. Değişiklik planın kapsamında kalıyor (AKD sürüm 1, 5c08f85a), ürün koduna dokunulmamış. Diff'te yalnızca beş dosya var: `evals/team_bench.py`, `evals/team_eval.py`, `evals/patterns/run_eval.py`, `backend/tests/test_team_eval.py`, `infra/Makefile`. Adım 3'ün commit'i (bd66145a) yalnızca `infra/Makefile`'a dokunuyor.

**Bulgular**

[DÜŞÜK] auto kipinde bölüm başlığının metni değişti
Dosya: `/Users/salihyakici/Documents/hisar/evals/team_eval.py:239`
Sorun: Başlık artık her kipte `## Yol: <yol> · arama kipi: <kip>`. auto'da önceden `## Yol: single` yazıyordu. Dosya adı (`<tarih>-sef-alt-asistan.md`) ve ayrıştırılan işaret (`<!-- yol: single -->`) değişmedi. `git grep "## Yol:"` bu başlığı okuyan bir tüketici göstermedi. Plan §3 yalnızca always örneği veriyor; "raporda kip etiketi" isteğiyle tutarlı, sözleşme kırılmıyor.
Çözüm: Bırakılabilir. Eski raporlarla birebir aynı başlık isteniyorsa auto'da kip eki atlanır, `test_report_sections_by_mode_side_by_side_in_one_file` beklentisi de buna göre güncellenir.

**Özellikle istenen noktalar (dosyada doğrulandı)**

- **`stalled` / `search_trail` adım adları ürünle uyumlu:**
  - Ön arama adımı `Step("search_documents", …, empty=…)` olarak yazılıyor (`tool_setup.py:262`).
  - Alt asistan adımı `assistant:<slug>` (`harness_tools.py:107`), alt adımları `step_out` içinde `steps` anahtarında iç içe (`run_result.py:51`, `:72`).
  - Bağlantı adımı `mcp:<bağlantı>/<araç>` (`toolbox.py:92`).
- **`stalled` mantığı:** Her düzeyde ilk adım boş `search_documents` ise ve o düzeyde hiç `mcp:` adımı yoksa doğru döner; `assistant:` adımlarında özyinelemeli iner. Testlerin kapsadığı durumlar:
  - kök düzeyi, mcp ile ve mcpsiz;
  - ilk adım arama değil;
  - boş liste;
  - arama dolu;
  - alt asistan düzeyi;
  - iki kat iç içe uzman.
- **Hatalı koşu paydada değil:** `traced = [r for r in rows if not r["error"]]` (`team_eval.py:238`). Hatalı koşu sayısı özet satırında ayrıca yazılıyor. Test, `stalled=True` olan hatalı satırla `1/1 (100%)` ve `hatalı 1` bekliyor; dışlamayı gerçekten ölçüyor. Tasarım kapısının birinci önerisi uygulanmış.
- **auto'da eski adlar korunuyor:**
  - `run_label` auto'da `f"{path}-{rep}"` üretiyor; eski `f"{args.path}-{rep + 1}"` ile aynı. Testi var.
  - Bölüm anahtarı auto'da `<yol>`, diğer kiplerde `<yol>_<kip>`. Bu ad `\w+` işaretine uyuyor.
  - Sıralama anahtarı eski `single` / `delegate` bölümlerini korur, auto yenilemesi always bölümünü silmez. Test ediliyor.
  - Make'te `mode=` verilmezse komut satırı aynı kalıyor (`make -n` ile doğrulandı).
- **single / delegate dışında auto dışı kip hata veriyor:** `chosen_mode` `ap.error` çağırıyor. base, engine ve orchestrator yollarında always `SystemExit` veriyor; bilinmeyen kip argparse `choices` ile reddediliyor. Testi var.
- **Uçtan uca test imzayı gerçekten ölçüyor:** Gerçek `AgentRunner` ve `httpx.MockTransport` kullanılıyor, sahte model araç çağırmadan metin yazıyor. Testin denetledikleri:
  - `row["tools"] == []`;
  - izin ilk öğesi `search_documents(boş)`;
  - `stalled`;
  - `not_found`.
  auto kipinde ön arama adımı olmazdı, `search_trail[0]` kırılır; yani test kipe duyarlı. Harness'in iç sabiti `NOT_FOUND_ANSWER` yerine ürün çıktısı `metadata.not_found` denetleniyor (tasarım kapısının ikinci önerisi).
- **İçerik loglanmıyor:** `search_trail` yalnızca araç adını ve `(boş)` işaretini yazıyor; argüman ve sorgu yok. Testte gizli soru metninin (`S-11873`) izde olmadığı denetleniyor. Yeni print ya da log yok (`test_logging` geçti).
- **Satır sınırları:**
  - `run_eval.py` 398 satır (≤ 400, planda en çok 3 satır eklenecekti, 1 satır eklendi).
  - `team_eval.py` 299, `team_bench.py` 221 satır.
- **Commit satırları:** Üç commit'te de `TL onayı:` ve `Denetim: docs/denetim/2026-12-02-akd-tasarim.md @ 5c08f85a…` var. Sahiplik planın iş bölümüyle uyumlu; test dosyasını değişikliğin sahibi yazmış, danışılan test-engineer.

**Denetmene:** yok.

**Koşulan testler**
- `uv run --frozen pytest -q tests/test_team_eval.py tests/test_eval_patterns.py tests/test_evals_import.py tests/test_logging.py tests/test_agent_docs.py` → çıkış 0, "93 passed".
- `uv run --frozen ruff check .` → 0.
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0.
- `make -n eval-patterns path=single mode=always` → 0, komut satırında `--path single --mode always` var. `mode=` verilmeden komut eskisiyle aynı.
- `make help | grep eval-patterns` → yardım satırında `[mode=auto|routed|always] (single/delegate)` var.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, "5 commit denetlendi, 0 sorunlu".
- Koşulmayanlar: tam takım koşulmadı; tam koşu teslim kapısından önce yapılacak (§9, TL 2026-11-25). E2E ve ölçüm koşulmadı; kapsam dışı, ölçüm TL'nin sunucusunda yapılacak.

**Doğrulanamayan risk**
- `stalled` tanımı plana göre: ilk adım boş ve bağlantı adımı yok. Model sonra ikinci, dolu bir `search_documents` yapıp belgeden cevap verirse koşu yine `stalled` sayılır. Hedef altı senaryo (y02, b01, b02, c02, h02, w02) bağlantı gerektirdiği için oran yanıltmaz. y03 gibi bağlantı gerektirmeyen senaryolarda sayı "hata" diye okunmamalı; TL raporu yorumlarken bunu bilmeli.
- Delegate yolunda satır düzeyindeki `stalled`, uzmanlardan biri takılınca doğru olur; öteki uzman başarılı olsa da sonuç değişmez. Bu planın kararı (uzman düzeyinde imza); senaryo başına ayrıntı yalnızca "Arama izi (ilk koşu)" sütununda görünür.
