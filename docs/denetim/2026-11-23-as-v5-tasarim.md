PLAN SÜRÜMÜ: `3a69dc0992b7e4f2fd8cf6c3ea46ea3e3b007465` — `docs/planlar/AS.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Sürüm 4 kaydının (`docs/denetim/2026-11-23-as-v4-tasarim.md`) dört şartı da karşılanmış: kırık atıf taramasında tarihçe dizinleri dışarıda, E2E ve katalog sahipliği tekleşmiş, portal / ops ortak dosyaları atanmış, kurulu olmayan kilit eşlemesi ve kapı adımı tanımı yazılmış. Sürüm 3 ve sürüm 4 kayıtlarındaki öteki kararlar (14 ajan, önyüklemeli ortak skill'ler, dış API onay yetkisi, bağımsızlık maddesi, deneme turunun ayrı plan olması, talimat düzeyinde araç kısıtı) değişmeden korunmuş. Plan commit'inde TL onay satırı var (§10). Adım 0, adım 1'den önce ayrıca anayasa değişikliği incelemesinden geçer (plan adım 0; §12).

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (sürüm 4 kaydı):
1. Kırık atıf: karşılandı. AS.md adım 7'de tarama dışı dizinler `docs/denetim/`, `docs/planlar/`, `docs/adr/` ve `evals/reports/`. İhlalli örnek bu dizinlerin dışında. Bugün `git grep` ile bulunan iki eşleşme (v3 kaydının 35. satırı, AS.md'nin kendisi) bu dizinlerde kalıyor.
2a. E2E: karşılandı. `frontend/e2e/` tek sahipli (`test-engineer`, danışılan `frontend-engineer`). `frontend-engineer` satırında açıkça hariç tutulmuş. Anayasa etkisi madde 4 E2E bakımının ai-quality'den test-engineer'a geçişini yazıyor.
2b. Kök şablonlar: karşılandı. `catalog/*.yaml` ve `catalog/README.md` `platform-engineer`'a verilmiş (danışılan ve veto `ai-quality`). Okuyan kod studio'da (`modules/studio/adapters/catalog_files.py`), bu atama onunla tutarlı.
2c. `catalog/guardrails`: karşılandı. `platform-engineer`'a verilmiş (danışılan `ai-quality`). Okuyan kod `modules/platform/adapters/guardrail_pack.py`, bu atama onunla tutarlı.
3. Portal / ops ortak dosyaları: karşılandı. `wiring/{events,jobs,transaction,views}`, `api/{health,schemas,uploads}`, `api/views/*` (`embed.py` hariç) ve `ops_api/{api,commands,views}` `platform-engineer`'da. Matris testi `apps/portal_api` ve `apps/ops_api` içinde dosya düzeyine inmiş.
4a. Kurulu olmayan kilit: karşılandı. Eşleme `pyproject.toml` bağımlılık adıyla yapılıyor: PEP 503 normalleştirmesi, önek eşleşmesi (`pipecat-ai` → `pipecat`) ve gerekçeli açık tablo.
4b. Kapı adımı: karşılandı. Kapı adımı araç listesiyle tanımlanmış (`pytest`, `ruff`, `pyright`, `tsc`, `vitest`, `eslint`, `prettier`, `tl_approval.py`, `pip-audit`, `npm audit`). Kurulum adımları kapsam dışı.

ÖNERİLER (karar etkilemez):
- Sahiplik matrisinin "bir yolun iki sahibi olamaz" kuralı iç içe yollar için çözüm kuralı yazmıyor. Örnekler: `frontend/` (frontend-engineer) ile `frontend/src/test/` (test-engineer); `backend/tests/` ortak dosyaları (test-engineer) ile `backend/tests/modules/<m>` (modül sahibi). Testte ve `team-workflow`'da "en özgül yol kazanır" kuralı açıkça yazılsın, ihlalli örnek gerçek bir çift atamayı göstersin.
- `docs/planlar/AS-envanter.md` planın eki olarak TL onay satırıyla commit edilecek. Teslim kapısında `git diff 3a69dc09 -- docs/planlar/AS.md` boş olmalı. Envanter ayrı dosya olduğu için bu denetimi etkilemez, ama envanter commit'i AS.md'ye dokunmamalı.
- AS-D planında `evals/engine_bench.py` işi için yazma izni ya da sahtenin taşınması kararı (AS.md › AS sonrası) plan aşamasında açıkça seçilsin.

Denetlenen ve sorun bulunmayan konular: §8 dışı teknoloji yok (pytest ve stdlib). ECC'den metin, hook ya da betik alınmıyor. auditor, security ve ai-quality vetoları korunuyor. `public-api-engineer` dış sözleşme onayı §11 Yetki sütununa yazılıyor. Bağımsızlık maddesi planner, security ve test-engineer'ı adıyla kapsıyor. §10 adım 2 ve Kayıt değişiklikleri tutarlı. §11 `rag-engineer` satırındaki eskimiş ifade siliniyor. ADR-098'de reddedilenler ve geri dönüş koşulu var. Göç başı kuralı ve tek aşama atfı yazılmış. İzleme tablosu TL isteklerini ve dört TL kararını karşılıyor.

Okunan: `git show 3a69dc09` (commit iletisi ve `git diff 778860d9 3a69dc09 -- docs/planlar/AS.md`), `docs/denetim/2026-11-23-as-v4-tasarim.md`, `docs/ANAYASA.md` (§10–§12).
