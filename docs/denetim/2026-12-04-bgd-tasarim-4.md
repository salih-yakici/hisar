PLAN SÜRÜMÜ: 25d4844e53d799d69521fcfda19816f03084ae55 — docs/planlar/BGD.md (sürüm 4)
KARAR: UYGUN
ÖZET: Sürüm 3 kaydındaki üç şart ve üç önerinin hepsi plana işlendi, kodda tek tek doğrulandı. Yeni eklenen kısımlarda (özet uzunluğu sütunu, `run_chat` dönüşü, 110 jetonluk O2 metni, sonraki tur testleri) ihlal yok. Kalan tek eksik bir test assert'inin hangi dosya ve testte olacağı. Bunun tek doğru yeri var, teslim notu (A) olarak verildi.

BULGULAR (önem sırasıyla):
Yok. Tek (A) türü kalem TESLİM NOTLARI'nda.

Şartların durumu (kayıt: docs/denetim/2026-12-04-bgd-tasarim-3.md, @ 4bcc24dd):
- Bulgu 1 (YÜKSEK, sonraki turda okunamayan ref): karşılandı. TL seçeneği s4 ile (a) ve (b) birlikte uygulandı.
  - O2 taslağı koşullu: "listede varsa … yeniden oku …; listede yoksa … özetteki değeri ver".
  - O1 ÜRETİLENLER'e "yalnızca bu koşuda" cümlesi eklendi.
  - Etki haritasında iki "saklanan veri" satırı (portal saklı özeti ve thread) ile "sonraki tur" satırı var. Riskler'e "Sonraki turda önceki değer" eklendi. Adım 10'da iki yeni test var.
  - Testlerin yapılabilir olduğunu kodda doğruladım:
    - Önceki özet `PREVIOUS_SUMMARY_ID` ile geliyor (`INJECTED_PREFIX` kimlikli). Bu yüzden `this_run` yeni `HumanMessage`'dan sonrasını alır.
    - `read_result(state,"c1")` → ileti yok, kopya boş → `UNKNOWN_REF.format(ref="c1")`, `False` (tool_results.py:107–122).
    - `read_result(state,"")` → satır yok → `(NOTHING_SAVED, True)` (:131–132).
    - Thread testi mevcut iki testi birleştiriyor (test_tool_results.py:110–136); `abefore_agent` kopyayı sıfırlıyor (:89–91).
- Bulgu 2 (YÜKSEK, eval-patterns engine yolu): karşılandı.
  - `infra/Makefile` `$(if $(path),--path $(path),)` bayrağı geçiriyor.
  - Rapor adı `-patterns-{args.path}.md` (evals/patterns/run_eval.py:401), engine için team yolu yok. Plandaki `path=engine` (`long=0` olmadan) doğru.
  - Kopya betiğin bastığı yoldan alınıyor. Üç betik de `HERE = Path(__file__).resolve().parent` kullanıyor (compaction/run_eval.py:58, patterns/run_eval.py:43, run_skills.py:22). Basılan yol mutlak olduğu için `infra/`'dan `cp` doğru dosyayı bulur. `pipefail` ile başarısız koşuda kopya yapılmaz.
- Bulgu 3 (ORTA, uydurma hedefinin sunumu): karşılandı.
  - Kabul tablosu ve Hazır çözüm notu, uydurmanın doğru hedefinden türediğini ve bilgi amaçlı olduğunu yazıyor.
  - "Yanlış, tuzaksız" `not correct and not fabricated` olarak satırlardan türetiliyor. `score_recall` ve `_evaluate` değişmiyor.
- Öneri, sabit `D`: karşılandı (adım 11, `tee` + `tail -n 1`).
- Öneri, ölçüm sonrası `main`'e dönüş: karşılandı (adım 11 son madde).
- Öneri, özet uzunluğu: karşılandı (adım 9, `summary_chars`).
  - `run_chat`'in tüketicilerini `git grep` ile yeniden ölçtüm: evals/compaction/run_eval.py:249, evals/patterns/run_eval.py:323, backend/tests/test_eval_compaction.py:202, backend/tests/test_eval_patterns.py:296. Hepsi haritada. Değişiklik yalnızca anahtar ekliyor; okuyanların hiçbiri sözlüğün tamamını karşılaştırmıyor.
  - Saklanan metin `new_summary` içinde önekten arındırılıp strip ediliyor (context_summary.py:93–104). Bu yüzden testteki "`summary_chars` sahte özet metninin uzunluğuna eşit" assert'i tutar ("ÖZET: 120" → 9).
  - Sayı yalnızca uzunluk, içerik değil (§7.7).
- O2 bütçesi: taslağı `TOKEN_COUNTER` ile ölçtüm. 332 karakter tuttu. Tek `SystemMessage` sarmalıyla 117 jeton çıktı; plandaki ≈110 ileti sarmalı hariç. `room` farkı birkaç jeton. Sabit kısmı sayan testler hedefli koşuda, "beklenti değişirse dur (C), gevşetme yok" kuralı yerinde (§9, ADR-102 madde 2).

TESLİM NOTLARI (teslimde doğrulanır):
1. docs/planlar/BGD.md adım 9, rapor assert'i: plan ":281 `test_evaluator_scores_have_no_content` deseni" diyor. Ama o test `_evaluate` skorlarını ölçer, `report` çıktısını ölçmez (backend/tests/test_eval_compaction.py:280–285). `report` çıktısını üreten ve içerik taşımadığını ölçen test `test_bench_rows_and_report_carry_numbers_and_ids_only` (:287). Yeni assert'ler ("Yanlış, tuzaksız" sütunu, özet uzunluğu sütunu, içerik yok) bu teste ya da onun desenindeki bir teste girer. Karşılayan: ai-quality, adım 9; danışılan test-engineer.

ÖNERİLER (karar etkilemez):
- Adım 11: `tail -n 1`, betiğin son satırının yol olduğunu varsayıyor. Kapanışta bir SDK satırı basılırsa `cp` açık hata verir; yanlış dosya kopyalanmaz. Daha dayanıklısı `grep -E '\.md$' "$L/c.log" | tail -n 1`.
- Plandaki "`docs/planlar/KY.md:7`" başvurusu yanlış satırı gösteriyor; `path=engine` 28/28 bulgusu :16'da.
- "Adım → sahip (sürüm 3)" başlığı sürüm 4'te güncellenmemiş (yalnızca başlık).

Koşulan testler: koşulmadı (tasarım kapısı, kod değişikliği yok). Ölçüm komutları:
- `git show 25d4844e` (iletide TL onayı satırı var) ve `git diff 4bcc24dd 25d4844e -- docs/planlar/BGD.md`
- tool_results.py, context_summary.py, engine_bench.py, üç eval betiği ve Makefile'ın ilgili satırları okundu
- `run_chat` tüketicileri `git grep` ile tarandı
- O2 taslağı `uv run python` + `TOKEN_COUNTER` ile ölçüldü (332 karakter / 117 jeton, ileti sarmalı dahil)
- `git diff 25d4844e HEAD` boş

Doğrulanamayan risk: modelin O2'nin ikinci yarısına uyması birim testiyle ölçülmüyor; plan bunu Riskler'de açıkça yazıyor. Sunucuda kapanışta ek log satırı olup olmadığı yerelde doğrulanamadı.

Dosyalar:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/docs/planlar/BGD.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/modules/harness/services/tool_results.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/modules/harness/services/context_summary.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/evals/engine_bench.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/tests/test_eval_compaction.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/tests/modules/harness/test_tool_results.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/infra/Makefile
