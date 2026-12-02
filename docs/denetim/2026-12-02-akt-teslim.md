PLAN SÜRÜMÜ: `ba55a76b120c70abb5535a282712d0580e60855f` — `docs/planlar/AKT.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Teslim kapısı, origin/main (0123bc7a) ile HEAD (8d56851a) arası. Tek kod commit'i 9e3ccb8c, planın adım 1'inde sayılan 6 dosyaya dokunuyor; kapsamın fazlası ya da eksiği yok. Tasarım kaydı UYGUN (`docs/denetim/2026-12-02-akt-tasarim-2.md`). `git diff ba55a76b -- docs/planlar/AKT.md` boş. Etki haritasını HEAD'de kendim yeniden ölçtüm, harita eksiksiz. Kapıları kendim koştum, hepsi yeşil.
BULGULAR (önem sırasıyla):
Yok. Hat sonu incelemesindeki üç DÜŞÜK bulguyu (`docs/denetim/2026-12-02-akt-inceleme-hat.md`) dosyada doğruladım. Hiçbiri anayasa ihlali değil.
- `evals/retrieval_scoring.py:136-139`: verdict değerindeki `reason` kırılımı EVET kararlarını da sayıyor. Test bu biçimi sabitliyor (`test_eval_retrieval_guard.py:89`, `"1 (model 2)"`). Okunabilirlik sorunu.
- `evals/retrieval_scoring.py:113-123`: `GROUPS` dışındaki grup toplam `n`'ye giriyor ama tabloya girmiyor. Bu yalnızca test yardımcısının varsayılanında oluyor; `row()` her satıra geçerli grup veriyor.
- `evals/patterns/run_retrieval.py:127-129`: kayıtta `search` alanı yoksa karar EVET sayılıyor. Bu, yönlendiricideki mevcut desenin aynısı. Plan K3'e göre AKK sürüm 5'teki bağlama testi bu riski kapatacak.

Ölçülen (worktree `/Users/salihyakici/Documents/hisar/.worktrees/akt`):
- Tam koşu: `cd backend && uv run --frozen pytest -q -p no:cacheprovider` çıkış 0 verdi: "4034 passed, 11 skipped, 45 deselected". `tools/pyright/node_modules` kurulu olduğu için pyright kapısı da bu koşunun içinde.
- `uv run --frozen ruff check .` çıkış 0. `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` çıkış 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` çıkış 0: "6 commit denetlendi, 0 sorunlu".
- `PYTHONPATH=.:../evals uv run python ../evals/patterns/run_retrieval.py --dry-run` çıkış 0. Sonuç 37 senaryo, 45 tur, 252 öğe. Gruplar: chat 10, fact 7, follow 4, trap·parçalı 7, trap·boş 7, trap·takip 2. Plandaki "37 senaryo, öğe 252" ile tutuyor.
- Ön yüz değişmedi, `frontend-gates` uygulanmaz.

Plan ile uygulama:
- **Set:** 6 `trap-bos-*` ve 2 `trap-takip-*` senaryosunun kimlikleri, soru metinleri ve parça başvuruları plandaki TL onaylı tabloyla birebir aynı. Başlık yorumuna iki satır eklenmiş; `accept.guard_no_max: 0` (K2).
- **Puanlama:** `GUARD_EVENT`, `group()`, `GROUPS`, `guard_summary`, `_guard_verdict` Tasarım 2'ye uyuyor. Ayrıntı:
  - Always koşmadıysa sonuç "—".
  - Always koştu ama hiç karar yoksa sonuç `None` ve "0 (bekçi karar logu yok)"; boşken GEÇTİ basmıyor.
  - Risk fact + follow + trap'ten hesaplanıyor; chat bilgi satırı olarak kalıyor.
- **Koşucu:** `RouteLog` iki olayı ayrı alanlara yazıyor (`last`, `guard`); `turn()` ikisini de sıfırlıyor. `task()` üç dönüş yolunun hepsinde `guard` taşıyor. `row()` `guard` ve `group` ekliyor. `_dry_run` grup sayılarını basıyor.
- **Rapor:** başlıkta set bileşimi var. Bekçi bölümünün sütunları planla aynı. Karar yokken not basılıyor ve sayılar 0 yazılıyor.
- **Testler:** (a)–(f) kalemlerinin hepsi `backend/tests/test_eval_retrieval_guard.py`'de. Yeni dosya `_load`'u kopyalamıyor, `tests.test_eval_retrieval`'dan import ediyor. `test_eval_retrieval.py` yalnızca `_row` yardımcısında değişti.
- **Satır sınırı (400):** scoring 195, rapor 135, koşucu 279, eski test 341, yeni test 104, YAML 211.
- **İçerik loglanmıyor (§4.3.6):** yeni log yok; `RouteLog` yalnızca `search` ve `reason` alanlarını okuyor.

Etki haritası (§10, ADR-101), HEAD'de yeniden ölçüldü:
- `grounding_route` yalnızca AKT'nin kendi dosyalarında geçiyor.
- `RouteLog` tüketicileri: `run_retrieval.py:111,189,192,202,203,233` ve `test_eval_retrieval.py:152–190`. Testlerdeki bölüm yalnızca `last` ve `turn` kullanıyor, değişmedi.
- `r["guard"]` / `r["group"]` yalnızca `retrieval_scoring.py:116-120`'de okunuyor.
- `verdicts(` tüketicileri: `retrieval_report.py:125`, `test_eval_retrieval.py:206,243` ve yeni test.
- `accept` alanını yalnızca `verdicts` ve `load_set` (`run_retrieval.py:93`) okuyor.
- `scenarios_retrieval|eval-retrieval` docs'ta (planlar ve denetim kayıtları hariç) geçmiyor; belge güncellemesi gerekmiyor. `evals/assistants/README.md:38` aynı yolu gösteriyor. `infra/Makefile:203` değişmedi.
- Haritada olmayan tüketici bulunmadı. Ad taşıma ya da silme yok.

Commit satırları ve kayıtlar:
- 6 commit'in hepsinde `TL onayı: 2026-12-02 — "Onayla (Önerilen)"` var.
- 9e3ccb8c'de `Denetim: docs/denetim/2026-12-02-akt-tasarim-2.md @ ba55a76b…` satırı var; kayıttaki KARAR UYGUN, PLAN SÜRÜMÜ SHA'sı tutuyor.
- Sahiplik: `evals/` ai-quality'nin. Kök test dosyalarına ai-quality kendi değişikliğinin testi olarak dokunmuş (team-workflow › Testi kim yazar); iletide "test-engineer danışılan" yazılı.
- Taban dosyalarında değişiklik yok; göç, sözleşme, ön yüz ve ürün kodu da değişmedi.
- Kayıt zinciri tam: tasarım ŞARTLI → tasarım-2 UYGUN → hat sonu GEÇER.

Şartların durumu: tasarım-2 kaydında şart yok. Sürüm 1 kaydının şartları tasarım-2'de karşılandı olarak kayıtlı.

ÖNERİLER (karar etkilemez):
- Bekçi tablosu bütün always satırlarını sayıyor, `template_v2` chat satırları dahil (`retrieval_report.py:47` `guard_summary(rows)`). Verdict ise yalnızca `accept.instructions` kapsamındaki satırları (`scoped`) sayıyor. `template_v2` yalnızca chat koştuğu için risk sayısı ikisinde aynı çıkıyor; tablodaki "karar X/N" paydası ise verdict'ten farklı olabilir. TL rapor okurken bunu bilmeli.
- Açık riskler:
  - Önce / sonra ölçümü sunucuda, TL'nin işi (plan › Doğrulama › Ölçüm 1–5: aynı gün, aynı `models.toml`, aynı `r`).
  - AKK yeniden tabanlandığında `claude/akk:docs/planlar/AKK.md` 133, 140 ve 147. satırları sürüm 5'te güncellenmeli. Bunu doğruladım: 133. satır hâlâ "`RouteLog` yalnızca `agent.retrieval_route` okur → ayrı ad bilerek" diyor, AKT sonrası artık yanlış.
  - K3 bağlama testi AKK adım 7'nin kalemi olarak girmeli; üçüncü DÜŞÜK bulgu da onunla kapanır. AKK sürüm 5 tasarım kapısında aranmalı.

Dosyalar:
- /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/retrieval_scoring.py
- /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/retrieval_report.py
- /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/patterns/run_retrieval.py
- /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/patterns/scenarios_retrieval.yaml
- /Users/salihyakici/Documents/hisar/.worktrees/akt/backend/tests/test_eval_retrieval_guard.py
- /Users/salihyakici/Documents/hisar/.worktrees/akt/backend/tests/test_eval_retrieval.py
