# BGD sürüm 3–4 hat sonu inceleme — 2026-12-04 / Reviewer. Kod 0f4ccba3..c56e0707, plan 25d4844e. Ajanın raporu aynen:

Sonuç: GEÇER (KRİTİK ya da YÜKSEK bulgu yok; bir ORTA, iki DÜŞÜK bulgu var)

Kapsam: `git diff 25d4844e c56e0707`. İki commit incelendi: 0f4ccba3 (adım 9, ai-quality) ve c56e0707 (adım 10, agent-engineer). Plan docs/planlar/BGD.md sürüm 4 @ 25d4844e, kayıt docs/denetim/2026-12-04-bgd-tasarim-4.md (UYGUN, teslim notu 1).

Bulgular

[ORTA] docs/07 sonraki turu fazla genelliyor: aynı thread'de özetlenmemiş önceki tur başvurusu okunabiliyor
Dosya: docs/07-ajan-katmani.md:187–190
Sorun: Belge "aynı thread'in sonraki koşusunda önceki turun başvurusu okunamaz (açık hata, liste boş)" diyor. Koda göre bu yalnızca özetle durumdan silinmiş başvurular için doğru.
- `read_result` (backend/modules/harness/services/tool_results.py:115) başvuruyu `this_run` içinde değil, bütün `state["messages"]` içinde arıyor.
- Aynı thread'de özetlenmemiş önceki ToolMessage durumda kalıyor. Bunu mevcut `test_new_run_in_thread_starts_with_an_empty_copy` da sabitliyor: "thread'de duruyor".
- Kendim ölçtüm: durum [Human "bir", AI(c1), Tool c1, AI "ilk", Human "iki"] iken `read_result(st, "c1")` bulundu=True dönüyor. Aynı durumda liste `NOTHING_SAVED` dönüyor.
- Sonuç: listede görünmeyen ama ref ile okunabilen bir başvuru var. Belge yanlış (§13 belge güncel, §4.2).
- O1 istemi ve O2 açıklaması bununla çelişmiyor: koşul "değer yalnızca özette", yani ileti durumdan silinmiş.
Çözüm (agent-engineer): cümleyi daraltın, ör. "özetle durumdan çıkmış önceki turun başvurusu okunamaz (açık hata); önceki turun sonuçları listede görünmez". Thread'de özetlenmemiş eski iletinin ref ile okunabildiği ayrıca yazılsın.

[DÜŞÜK] Rapor testinde özet yolu hiç koşmuyor; içerik yok assert'i boşa düşüyor, `summary_tokens`'ın sayı dalı test edilmiyor
Dosya: backend/tests/test_eval_compaction.py:312–317
Sorun: `test_bench_rows_and_report_carry_numbers_and_ids_only` içindeki retention koşusunda özet oluşmuyor. Kendim ölçtüm: `summary_chars=0`, `stored=0`, sütun "—".
- Bu yüzden `"AMAÇ: arama" not in text/rows` ve `isinstance(..., int)` assert'leri özet hiç oluşmadan geçiyor.
- `summary_tokens`'ın sayı üreten dalı ("ort / en büyük", `CHARS_PER_TOKEN` bölmesi) hiçbir testte koşmuyor.
- Gizlilik riski yapısal olarak yok, çünkü satırda yalnızca `len` var (§7.7 sağlam). Eksik olan, türetilen sütunun doğruluğu (§9).
Çözüm (ai-quality, danışılan test-engineer): saf fonksiyon assert'i eklenebilir, ör. `summary_tokens([{"summary_chars": 300}, {"summary_chars": 0}, {"summary_chars": 600}]) == "150 / 200"`. Ya da bench testi özeti tetikleyecek küçük bağlamla koşturulabilir.

[DÜŞÜK] Thread testi hata metnini yalnızca önekle denetliyor
Dosya: backend/tests/modules/harness/test_tool_results.py:167
Sorun: `startswith("Araç başarısız")`, `BROWSER_REF` için de doğru dönüyor. Portal testinde tam eşitlik var, burada yok.
Çözüm: `read.content == UNKNOWN_REF.format(ref="c1")`.

Doğruladığım ve sorun bulmadığım noktalar:
- **Uydurma tanımı:** plandaki sözde kodla aynı (`fabricated = not correct and any(expect_not)`).
- **Türetilen sütunlar:** "Yanlış, tuzaksız" satırlardan türüyor. `score_recall` dönüş anahtarları ve `_evaluate` / Langfuse anahtarları değişmedi. `valid` alt kümesi `wrong_untrapped` sonrasında alınıyor.
- **Eski assert'ler:** mevcut üç `score_recall` assert'i, `test_description_and_listing...` testindeki dört assert ve `run_chat` testindeki assert'ler aynen duruyor. Gevşetme, skip ya da xfail yok.
- **`summary_chars` hesabı:** `run_chat` içinde yalnızca kabul edilen saklı özette `max(len)` alınıyor; hata turunda güncellenmiyor. Dönen yalnızca sayı, metin dönmüyor (§7.7).
- **Özet tavanı:** `SUMMARY_CAP` `infra/limits.toml`'dan okunuyor (§7.10).
- **`str.format` güvenliği:** `SUMMARY_PROMPT`'ta `{messages}` dışında süslü parantez yok. "Özetlenecek iletiler" ve `<messages>` bloğu aynen duruyor.
- **Metin onayı:** O1 ve O2 metinleri plan taslağıyla birebir aynı.
- **O2 ve kod gerçeği:** `UNKNOWN_REF` ve `NOTHING_SAVED` metinleri değişmedi. Portal testindeki beklentiler (`UNKNOWN_REF.format(ref="c1")`, False) ve (`NOTHING_SAVED`, True) koddan çıkıyor.
- **Sessiz hata:** yeni kodda yok. `next(...)` eşleşme olmazsa StopIteration ile açıkça kırmızı olur.
- **Sürüm 2 koduyla etkileşim:** `summary_keep_tokens` ve `context_summary` imzası değişmedi. Sabit kısım beklentileri hedefli koşuda yeşil.
- **Teslim notu 1:** karşılandı. Yeni rapor assert'leri `test_bench_rows_and_report_carry_numbers_and_ids_only` içinde.

Denetmene (teslim kapısı için):
- **Yönetici kararı kaydı:** 0f4ccba3 iletisindeki "Yönetici kararı (A): … tavan yapılandırmadan, ortalama yalnızca özetli koşulardan" serbest metin. `docs/denetim/` altında kayıt dosyası yok.
  - Kapsam: ilk ikisi iç ad, kendi yolunda.
  - Son ikisi plan metnine yakın; davranışsız ya da ölçüm ayrıntısı.
  - Karar: ADR-102 madde 2 A'daki "plan metni farkı → kayıt dosyası" kuralının bunlara uygulanıp uygulanmayacağı teslim kapısının kararı.
- **Biçim:** harness_tools.py:91'de `"yerindeki notta ref, "` ayrı satıra düşmüş. Yalnızca biçim; metin aynı.

Koşulan testler:
- `uv run --frozen pytest -q tests/modules/harness tests/contracts/harness tests/test_eval_compaction.py tests/test_eval_patterns.py tests/test_evals_import.py tests/test_agent_docs.py tests/test_english_code.py tests/test_architecture.py tests/test_modules.py tests/test_type_checking.py` → çıkış 0, 836 passed, 11 skipped.
- `uv run --frozen ruff check .` → 0.
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0.
- `python3 .github/scripts/tl_approval.py 25d4844e c56e0707` → 0 ("3 commit denetlendi, 0 sorunlu").
- Sondalar:
  - thread durumunda `read_result` (bulundu=True, liste `NOTHING_SAVED`);
  - bench retention koşusunda `summary_chars=0`. Bu sonda için geçici bir test dosyası koşulup silindi; çalışma ağacı temiz.
- Koşulmadı: tam takım (hat sonu; teslim kapısından önce tek tam koşu), `tests/contracts/sandbox`, pip-audit. Bağımlılık değişmedi.

Doğrulanamayan risk:
- Modelin O2'nin geri dönüş yoluna uyması birim testle ölçülmüyor; plan Riskler bölümünde yazıyor.
- Aynı thread'de özetlenmemiş eski başvuru listede görünmediği için model O2'ye uyup özetteki değeri verebilir. Oysa yeniden okuma mümkün olurdu. Bu yalnızca bir verim kaybı; ölçüm setinde bu yol yok.
- Özetin uzunluk tavanına dayanması adım 11'in sunucu ölçümünde görünecek.

Dosyalar:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/docs/07-ajan-katmani.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/modules/harness/services/tool_results.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/tests/test_eval_compaction.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/tests/modules/harness/test_tool_results.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/evals/compaction/run_eval.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/evals/engine_bench.py

Rapor (team-workflow):
Yapılan: hat sonu kod incelemesi (adım 9–10).
Commit'ler: 0f4ccba3, c56e0707.
Kapılar: hedefli pytest 0; iki ruff 0; tl_approval 0.
Sapmalar: kapsam dışı değişiklik yok. Bütün dosyalar plandaki adım 9 ve 10 listelerinde.
Açık kalanlar:
- ORTA belge bulgusu (agent-engineer).
- İki DÜŞÜK test bulgusu (ai-quality, agent-engineer).
- Yönetici kararının kayıt biçimi (denetmene).


## Yönetici kararı (ADR-102 A)
ORTA (docs/07 sonraki tur cümlesi) ve iki DÜŞÜK (summary_tokens sayı dalı assert'i; thread testinde tam eşitlik) bu hatta sahiplerine düzelttirilir: belge koda uydurulur, testler güçlenir, davranış değişmez.
