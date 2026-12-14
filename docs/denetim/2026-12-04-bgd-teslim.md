PLAN SÜRÜMÜ: `451a59e10d0815046e9f60c77280011b6b90b9cf` — `docs/planlar/BGD.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Kod (f05ef26f … 419e3482), plan sürüm 2 ile birebir. Sürüm 2 ayrıca sürüm 1'e göre commit'lenmiş adım 1, 2, 3 ve 5'i değiştirmediğini yazıyor. Tasarım kayıtlarındaki 11 teslim notundan 10'u kodda, testte ve belgede karşılanmış. Kalan not (sürüm 2 not 4, %60 penceresi) adım 8'e, yani sunucu ölçümüne bağlı. Trailer'lar, sahiplik ve kayıtlar düzgün; `git diff 451a59e1 HEAD -- docs/planlar/BGD.md` boş. Kabul ölçütü adım 8'deki sunucu ölçümüne bağlı ve açık. Bu karar adım 1–7'nin kodunu kapsar. Kod dışı iki konu TL'ye gider: zincir incelemesinin yapılmaması ve ORTA bulgunun ertelenmesi (ÖNERİLER 1–2).
BULGULAR (önem sırasıyla): yok.

Doğrulananlar (kanıt):
- Kayıt zinciri:
  - Tasarım-1 UYGUN @ 52c051f7, tasarım-2 UYGUN @ 451a59e1, TL istisna kaydı 52a8b59e, hat sonu inceleme GEÇER (fa2266e0).
  - Kayıt dosyaları eklendikleri commit'ten beri değişmemiş.
  - `python3 .github/scripts/tl_approval.py origin/main HEAD` → çıkış 0, "14 commit denetlendi, 0 sorunlu".
- Kod–plan birebirliği:
  - A: `context_summary.py:116–119` `summary_keep_tokens = max(1, min(eşik×pct//100, eşik−özet tavanı))`, `keep=("tokens", N)`. `keep_pct` anahtar kelimeli ve zorunlu. Asistan değeri `None` değilse kurumun değerinin yerine geçiyor (K2). `run_graph.py:91` `assistant.context_keep_pct`'yi geçiriyor.
  - B: `token_budget.py` iki sıra kullanıyor: `(earlier, target)` ve `(last_turn[:-1], budget)`. `last_ai` yoksa -1 oluyor. `BudgetEdit` yalnızca docstring'de değişmiş; `context_too_long` dalı aynen duruyor.
  - Tanım alanı:
    - `definition.py`: alan sonda ve varsayılanlı; `None` sözlüğe yazılmıyor. `from_dict`'te tamsayı olmayan değer `None` oluyor (`type(v) is int`, `bool` dışlanıyor). `validated` aralık dışında 422 veriyor, `field: context_keep_pct`.
    - Aralığın tek kaynağı `BOUNDS`; aynı değer `DefinitionIO` `ge`/`le`'ye gidiyor.
  - Kısıt:
    - Adım 1'de katalog, `BOUNDS (10,60)`, "chat" grubu, toml satırı ve docs/11 aynı commit'te.
    - Adım 7'de eski anahtar katalog, grup, toml ve docs/11'den kalkmış.
    - `git grep "context_summary_keep\b|CONTEXT_SUMMARY_KEEP\b"` yalnızca tarihçe belgelerini, kayıtları ve `labels.test.ts:64`'ü gösteriyor. Bu sonuncusu eski anahtarın etiketi olmadığını ölçen bir assert.
  - Ön yüz: alan Davranış adımında; `WIZARD_STEPS`, `SETTINGS`, değişiklik görünümünde "Kurum ayarı", konsol etiketi ve `en` karşılıkları var. `KEEP_PCT` ile `openapi.json` eşitliği testle denetleniyor (`schemas.test.ts`).
  - Dosya boyları: `schemas.ts` 400 (sınırı aşmıyor), `step-behavior.tsx` 271, `definition.py` 364, `token_budget.py` 77.
- Teslim notları (tasarım-1):
  - Not 1: `template_rules.py:29–32` tamsayı olmayan değerde `template_invalid` veriyor. Test: `test_context_keep_pct.py::test_parse_template_rejects_out_of_range_or_not_whole` (`"40%"`, `"40"`, `40.0`, `True`, `None`, `[40]` ve aralık dışı).
  - Not 2: `assistant-wizard.tsx:145` `context_keep_pct: null` ve `wizard-values.ts` `BLANK`. `schemas.test.ts` fikstürü `Tüketici:` satırıyla girmiş.
  - Not 3: `token_budget.py` docstring'i ve `harness.py` `BudgetEdit` docstring'i sürüm 2 kuralını yazıyor.
  - Not 4: `test_compact_tool_results_spares_latest` diff'te yok (özgün beklenti `n == 2`).
  - Not 5: istisna kaydı (52a8b59e) adım 7'den (419e3482) önce eklenmiş; iletide `TL istisnası: … — infra/limits.toml (sahip: devops, danışıldı; kayıt docs/denetim/2026-12-04-tl-karar-bgd-limits-istisna.md)` satırı var.
  - Not 6: K2 cümlesi docs/11:125, docs/03:583–591 ve docs/07:195–196'da var.
- Teslim notları (tasarım-2):
  - Not 1: docs/07:463–465 "ikinci sıranın hedefi kademe değil bütçedir" diyor. `test_last_turn_that_does_not_fit_falls_back_to_the_old_rule` `step` 0 ve 3000 ile koşuyor. Kendim ölçtüm: toplam 8132, kademe hedefi 2132; ikinci sıradan sonra 4230. Hedef kademe olsaydı p2 de kesilirdi, yani test ayırt edici.
  - Not 2: `last_ai = -1` durumu `test_without_ai_message_second_queue_spares_only_the_last_output` ile test ediliyor (`step` 0 ve 3000). Docstring ve docs/07:465–466 kademe farkını yazıyor.
  - Not 3: karşılanmış (yukarıda).
  - Not 4: adım 8'e ait, kodda karşılığı yok. Doğrulaması adım 8 raporunda: `git diff --exit-code infra/limits.toml` çıkış kodu ve iki değerin koşu zamanları.
  - Not 5: `test_eval_compaction.py::_without_summary` dosyayı koşu anında `LIMITS`'ten regex ile türetiyor ve `n == 1` assert'i var. `FIXED`, `ref=c1`, `a == b` ve önek assert'leri aynen duruyor. Tek değişen `(3,2,0,0)` → `(3,1,0,0)`, planlı ve ölçülmüş değer.
- Sahiplik ve trailer'lar:
  - platform-engineer: adım 1 (`hisar_core`; `tests/core` → platform), adım 3 (`studio`, `apps/shared`, `tests/{modules,contracts}/studio`), adım 7.
  - test-engineer: adım 2 ve 6 (`tests/contracts/world.py`), adım 3a (kök `test_eval_compaction.py`).
  - agent-engineer: adım 4 (`modules/harness`, `tests/modules/harness`, docs/07).
  - frontend-engineer: adım 5 (yalnızca `frontend/`).
  - `Bağlı dosya:` satırları: adım 1'de `limits.toml` yeni satırı, adım 3'te dört üretilen dosya; ikisi de kapalı listede.
  - `Tüketici:` satırları adım 3'te (`contract/__init__.py`, `template_rules.py`), adım 4'te (Ş11, pencere testi) ve adım 5'te (`schemas.test.ts`, `schemas.ts` `intRange`) var. `intRange` birleştirmesinin davranışsız olduğunu kodda doğruladım: ifade aynı.
  - ai-quality onay satırı e3342481 (adım 3a) ve c0a43462 (adım 4) iletilerinde var.
  - Göç ve dış API yüzeyi yok (docs/03:2263). `public-api-engineer` onayı gerekmiyor.
- Uygulama kararları: hepsi aynı sahibin yolunda ve `Tüketici:` satırıyla, ADR-102 madde 2 (A) kapsamında. `Yönetici kararı:` gerektiren başka sahipli tüketici ya da plan metni farkı yok. (C) türünde karar yok.
- Testlerde zayıflatma yok:
  - Ş11 (c) sürüm 2 kuralının özgün ilk yarısına dönüyor; `check` değişmezi duruyor.
  - `test_long_history_is_windowed_and_reported` testinin assert'leri aynı; yalnızca `trigger_pct=0` eklendi (plan adım 4).
  - Satır 1666, 1697 ve 1717'deki `keep=2` → `keep_pct=10` dönüşümü planlı.

Şartların durumu (önceki kayıt varsa): iki tasarım kaydında da şart yoktu. Teslim notlarının durumu yukarıda.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok. Adım 8'in maddeleri (kabul tablosu, %40 ve %60, sürüm 2 not 4, `limits` satır sayısı, `make up-app`) bu kararın dışında; ai-quality raporunda (`evals/reports/<tarih>-bgd.md`) doğrulanır.

ÖNERİLER (karar etkilemez):
1. **Sahipler arası zincir incelemesi yapılmadı; anayasa boşluğu, TL karar verir (ADR-098 ek 5 madde 2; §12 düzeltme).**
   - Zincir noktaları: adım 1 → 2 (`Limit.CONTEXT_SUMMARY_KEEP_PCT`), adım 3 → 4 ve 5 (`Definition.context_keep_pct`, üretilen tipler), adım 4 → 6 ve adım 6 → 7.
   - `docs/denetim/`'de bu noktalarda ara inceleme kaydı yok; yalnızca hat sonu incelemesi (13 commit, GEÇER) var.
   - Plan zincir noktalarını yazmamış. İki tasarım kaydım da bunu yakalamadı; bu benim eksiğim.
   - Hat incelemesi bütün girdi commit'lerini kapsıyor ve KRİTİK / YÜKSEK bulgu yok. ORTA bulgu, bağımlı adımların kullanmadığı pazaryeri yolunda. Bu yüzden sapma sonucu değiştirmedi ve geriye dönük düzeltilecek kod yok.
   - Anayasa, zincir incelemesi atlanıp hat incelemesi her şeyi kapsadığında teslim kapısının ne yapacağını yazmıyor. TL'ye raporlanmalı.
   - İleride planner adım tablosunda zincir noktalarını yazmalı; tasarım kapısı bunu madde olarak aramalı.
2. **ORTA bulgu (pazaryeri paketinde bozuk `context_keep_pct` sessizce `None` oluyor), yönetici kararıyla Sonraya.**
   - Bu planda düzeltmemek doğru: düzeltme `marketplace/domain/package.py`'ye dokunur, bu plan dışıdır ve (C) türündedir.
   - Ancak erteleme ADR-102 madde 2 (A) listesinde yok. `review-format` ORTA satırına göre erteleme kararı TL'nindir. İş sonu tablosunda kapanmış karar olarak değil, TL sorusu olarak sunulmalı.
   - §12 düzeltme: tasarım-1'de pazaryeri yolunun alanı "kendiliğinden taşıdığını" yazdım. Paket YAML'ı da şablon gibi yazar girdisidir; teslim notu 1 onu da kapsamalıydı. Bulgu yeni değil: `retrieval_mode` aynı açığı taşıyor. İkisi tek küçük işte birlikte kapanabilir.
3. Adım 8'den sonra varsayılan 40'tan değişirse `backend/tests/core/test_limits_defaults.py:59`'daki sabit 40 aynı commit'te güncellenmeli (`Tüketici:` satırıyla).
4. Plan dosyasının Durum satırı hâlâ "TL kararı bekleniyor" diyor; bağlayıcı kanıt commit iletisi, karar etkilemez.

Koşulan testler:
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → çıkış 0, "14 commit denetlendi, 0 sorunlu".
- `git diff 451a59e1 HEAD -- docs/planlar/BGD.md` → boş.
- `uv run pytest -q tests/modules/harness/test_context_budget.py tests/modules/studio/test_context_keep_pct.py tests/test_eval_compaction.py tests/modules/harness/test_tool_results.py tests/core/test_limits_defaults.py` → çıkış 0, "89 passed".
- Ayırt edicilik sondası (`scratchpad/bgd_probe.py`) → çıkış 0 (toplam 8132, hedef 2132, sonrası 4230).
- Tam takım yöneticinin koşusu (ruff 0, pytest 4191 passed, tsc -b 0, vitest 692, eslint 0, prettier 0); kendim yeniden koşmadım.

Doğrulanamayan risk:
- Kabul ölçütleri (doğru ≥ %80, uydurma ≤ 5/12, önek > %43,2) ve %40 ile %60 arasındaki seçim yalnızca adım 8'deki sunucu ölçümüyle doğrulanabilir. Modelsiz "thorough" benzetimi %40'ta doğru 0/4 gösteriyor.
- Dağıtımda yeni kısıt anahtarı olduğu için `make up-app` gerekir.

İlgili dosyalar (worktree `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd`):
- `docs/planlar/BGD.md`
- `docs/denetim/2026-12-04-bgd-tasarim.md`
- `docs/denetim/2026-12-04-bgd-tasarim-2.md`
- `docs/denetim/2026-12-04-bgd-inceleme-hat.md`
- `docs/denetim/2026-12-04-tl-karar-bgd-limits-istisna.md`
- `backend/modules/harness/services/token_budget.py`
- `backend/modules/harness/services/context_summary.py`
- `backend/modules/studio/contract/definition.py`
- `backend/modules/studio/domain/template_rules.py`
- `backend/modules/marketplace/domain/package.py` (ÖNERİ 2)
- `backend/tests/test_eval_compaction.py`
- `backend/tests/modules/harness/test_context_budget.py`

Sonda betiği: `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/bgd_probe.py`
