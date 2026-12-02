PLAN SÜRÜMÜ: `3b74e026f44a3d5b50a02ca6f44b3dc81c18b858` — `docs/planlar/AKK.md` (sürüm 5)
KARAR: UYGUN
ÖZET: AKK teslim kapısı. Kapsam `origin/main..HEAD`, b4b9249c merge commit'i hariç. Dokuz kod commit'i planın 1–7 adımlarını karşılıyor: fazla ya da eksik iş yok, plan dışı dosya yok. Etki haritasını HEAD'de yeniden ölçtüm, eksik tüketici çıkmadı. Kayıtlar, `Denetim:` SHA'ları, `Bağlı dosya:` satırları, veto ve dış yüzey onayları yerinde. Ölçtüğüm kapılar yeşil. Açık kalan riskler ölçüm işi; planda K6 olarak yazılı, aşamanın kod kapsamında değiller.

BULGULAR (önem sırasıyla):
Yok.

Ölçümler ve değerlendirme:

1. Kayıt ön koşulları (§10):
   - Tasarım kaydı `docs/denetim/2026-12-02-akk-tasarim-5.md`: KARAR UYGUN, PLAN SÜRÜMÜ 3b74e026.
   - `git diff 3b74e026 -- docs/planlar/AKK.md` boş (0 satır).
   - `python3 .github/scripts/tl_approval.py origin/main HEAD` → çıkış 0, "21 commit denetlendi, 0 sorunlu".

2. Commit satırları:
   - Adım 1–6 ve adım 7'nin retrieval dışı kısmı (ec78e3ff, 8128f685, ca545425, 6ae2f6c3, 6e5da8ec, 9c325537, 24beb510, f340a367): `Denetim: …-akk-tasarim-4.md @ 77fb6c4e`. Bu commit'ler sürüm 4 UYGUN kaydı yürürlükteyken atıldı; betik her commit'i kendi atıf SHA'sına göre denetliyor ve 0 sorun verdi.
   - Adım 7 kalanı (97fd84e0): `Denetim: …-akk-tasarim-5.md @ 3b74e026`. Tasarım-5 kaydının önerisi karşılandı.
   - Her commit'te `TL onayı: 2026-12-02 — "Onayla (Önerilen)"` satırı var.

3. Plan–uygulama eşleşmesi (her adımı kodda okudum):
   - Adım 1 (`schemas.py`: `k` += route, `search` / `phase` alanları `T | None = None`; docs/03:1248; gen:api): ara inceleme GEÇER kaydı (a753b214), adım 2'den önce. Sahipler arası zincir kuralı tuttu (ek 5 madde 2).
   - Adım 3: `needs_documents` `ungrounded` ve `finish_answer`'da anahtar sözcüklü ve varsayılansız. İki üretim çağıranı değeri açıkça geçiyor (`run_layers.py:168`, `run_resume.py:104`). Tek `self._router` var (`engine.py:65`); `git grep "RetrievalRouter("` sonucu: üretimde 1 örnek, testte 1 örnek. `prefetched` yalnızca `run_prepare.prefetch` sonunda doğru oluyor. Muafiyeti yalnızca açık HAYIR veriyor; `decide` zaman aşımında ve `AppError`'da `search=True` döner. Log `agent.grounding_route` yalnızca `mode`, `search`, `reason` taşıyor. docs/07 › Kaynaksız cevap güncellendi.
   - Adım 2: `EVENTS = enumMap(runEventOutKValues)`. Plandaki amaç ("derleme anında kesin karşılıklılık") S18 mekanizmasıyla sağlanıyor, eski `default` dalı kalktı. Diğer değişiklikler: `NEW_ASSISTANT_RETRIEVAL_MODE = "auto"`, `RECOMMENDED_RETRIEVAL_MODE = "auto"`; `DEFAULT_RETRIEVAL_MODE` `always` olarak kaldı; docs/10:108 ve :562–570 güncellendi. Çeviri `locales/en/runs.json`'a yazıldı (planda `analytics.json` geçiyor). Bileşen `runs` ad alanını kullanıyor ve plan metin dosyasının seçimini frontend-engineer'a bırakmıştı; i18n-keys testi yeşil.
   - Adım 4: docs/03:2256–2262 dış cümlesi. public-api-engineer onayı ve ADR-099 madde 2 gerekçesi kendi sözüyle iletide (K7).
   - Adım 5a: `--color-moved=dimmed-zebra` ile baktım. Gövde aynen taşınmış. İç `finally` sırası (bucket, redis, jobs) ve `engine.dispose()` en sonda. Kurum yoksa `None` dönüşü aynı. Tek dosya, test değişmemiş. Kurulum `_opened`'ın `try`'ından önce düşerse motor artık kapanıyor; bu sapma iletide ve plan › Yapılanlar'da yazılı, tasarım-5 kaydında kabul edilmiş. `get_ops_settings()` çağrısının yeri kaymış; davranış etkisi yok.
   - Adım 5b:
     - Beş şablonda `retrieval_mode: auto` ve sürüm +1: contract-review 3, general-document 4, hr-policy 3, it-help-desk 2, vulnerability-impact-analysis 2. Beşi de `verified: false`.
     - `definition.py:53` yorumu güncellendi.
     - `EvalSetupService.mode` kipi yayındaki sürümden okuyor (`publishing.version`).
     - Hatalar: asistan yok → `Shared.NOT_FOUND`; yayında değil → var olan `assistant_not_published` (409). CLI ikisinde de çıkış 1 veriyor; plan "çıkış 1" diyordu.
     - Bağlama: `eval_mode_service` → `LiteLLMApiKeys(http, PgTenantGuard(sessions))`, `base_url=s.litellm_base_url`, master anahtar yok. Anahtar stdin'den okunuyor.
   - Adım 6: `EVAL_COMPOSE="$(COMPOSE)"` öneki. Emsal `eval-voice-outcome` ile aynı biçim.
   - Adım 7:
     - h02 kalıbına üç sözcük eklendi.
     - `run_eval.py` kipi `eval-mode`'dan okuyor. `DEFAULT_MODE`, `NO_LABEL_WARNING`, `--mode` ve `mode_labelled` kalktı; depoda artık başvurusu yok (`git grep`).
     - K5: always kipinde yalnızca not_found ölçütü uygulanıyor, `searched` ölçütü uygulanmıyor. AKT'nin `_guard_verdict` / `guard_no_max` yapısına dokunulmamış.
     - K3 bağlama testi `test_eval_retrieval.py:195`'te.

4. Sıra sapması: commit sırası 1 → 3 → 2 → 6 → 4 → 5a → 5b → 7. Planın bağımlılıkları tuttu: 1, 3'ten önce; docs/03 için 1 → 4 → 5b; docs/07 için 3 → 5b; `eval-mode` (5b), onu tüketen 7'den önce. Sürüm 5 › Yapılanlar sırayı kaydediyor ve TL onaylı. Karar etkilemez.

5. Etki haritası, HEAD'de yeniden ölçüldü (`git grep`):
   - `ungrounded(`: 5 konum. `finish_answer(`: 3 konum. `RetrievalRouter(`: 2 konum. `RunEventOut|runEventOutKValues`: kodda `schemas.py:212,232`, `usage.py:17,146`, `run-timeline.tsx:7,24`, `types.ts:12`.
   - `RM adım 10`: docs, backend, frontend/src ve evals'te kalıntı yok.
   - `grounding_route|GUARD_EVENT`: ürün `retrieval_router.py:106` → ölçüm `retrieval_scoring.py:16`, `run_retrieval.py:127`, `retrieval_report.py`; bağlama testi var.
   - Hepsi plandaki satırlarla aynı. Haritada olmayan dokunulmuş tüketici yok. Rapor adı ve Langfuse koşu adındaki `-<kip>` eki Tasarım §4'te yazılı. `catalog/hr-policy.yaml:15` eski rapor yolunu taşıyor; yükleyici bu yolu ayrıştırmıyor.

6. Sahiplik ve bağlı dosya:
   - Kod commit'leri sahibinin yollarında. Kod yollarında plan dışı dosya yok. Kayıt dosyası istisnası için Öneri 1'e bakın.
   - ec78e3ff'te iki `Bağlı dosya:` satırı var (`openapi.json`, `api-types.gen.ts`; kapalı liste).
   - `npm run gen:types` sonrası `git diff --exit-code` 0: üretilen tipler güncel.
   - Taban dosyalarında, `arch_rules.py` / `code_standard_rules.py`'de ve `pyproject.toml`'da değişiklik yok. Göç yok; `alembic heads` tek baş (0114).

7. Veto ve dış yüzey:
   - Adım 3: ai-quality veto kaydı ŞARTLI ONAY. Şartları ölçüm tarafında; sürüm 5 › Şart → madde tablosunda AKT seti ve K6 satırlarıyla karşılanmış.
   - Adım 5b: ai-quality katalog kaydı ŞARTLI ONAY. Rozet `false` kalmış; şartlar K6 tablosunda.
   - Adım 4: public-api-engineer onayı iletide.
   - Portal ve ops-api iç yüzey (ADR-099 madde 1).

8. Bitti tanımı (§13):
   - docs/03 (1248, 575–582, 2256–2262), docs/07 (Arama kipi, Kaynaksız cevap) ve docs/10 (108, 562–575) güncel. `evals/assistants/README.md` ve `cli.py` docstring'i güncel.
   - S18: `enum-maps.test.ts` 5 passed, todo 0.
   - Yeni ya da değişen dosyalarda 400 satırı aşan yok.
   - Yeni `if/elif` tür dalı, yutulan hata ya da yeni bağımlılık yok.

9. Yama (§1.1): muafiyet kararını var olan `RetrievalRouter.decide` veriyor (§6 madde 0). Sözcük listesi ya da senaryoya özgü dal yok; set kalıbındaki sözcük ekleme ölçüm setinin verisi. Yama yok.

Şartların durumu (önceki kayıt):
- Tasarım-5 bulgu yok.
- Öneri "adım 7 kalanı tasarım-5 @ 3b74e026'ya atıf verir" → karşılandı (97fd84e0).
- Öneri "hr-policy blok güncellemesi bu aşamanın teslim kapsamında değil" → doğru: `catalog/hr-policy.yaml` `verified: false`, değerlendirme bloğu değişmemiş. Eksik iş sayılmadı.

ÖNERİLER (karar etkilemez):
1. Kayıt dosyası kod commit'inde: iki veto kaydı (`…-akk-ai-quality-veto.md`, `…-akk-ai-quality-katalog.md`) yetki verdikleri kod commit'lerine (8128f685, 24beb510) eklenmiş. `docs/denetim/` yöneticinin yolu (team-workflow "Ajan dışı"); "yalnızca kendi yolların" kuralı katı okunursa kayıt ayrı commit olmalı. Emsal var (SA2: 019271a2, db6745aa), kayıt metni ve `tl_approval` etkilenmiyor. Ancak kuralın bu durumu (veto kaydının, yetki verdiği kod commit'iyle birlikte girmesi) açıkça düzenlemediği bir anayasa boşluğu var; TL karar verirse team-workflow'a bir cümle girer.
2. `backend/tests/test_eval_retrieval.py` tam 400 satır (§4.2 sınırı). Bir sonraki eklemede bölünmesi gerekecek. Aynı dosyanın `tests.modules.harness.test_retrieval_router`'dan yardımcı alması (hat incelemesi DÜŞÜK) ile birlikte ortak fikstüre taşıma test-engineer'a İleride olarak verilebilir.
3. `run-timeline.tsx:17,58`: guard olayında "karar verilemedi, arandı" metni plana uygun, ama sonuç "koruma uygulandı"dır (hat incelemesi DÜŞÜK). İleride listesine girmeli.
4. `evals/assistants/run_eval.py:47–50`: `MODES` satırından sonra üç boş satır var (ruff geçiyor). Yazım düzeltmesi bir sonraki dokunuşta yapılabilir.
5. Açık riskler (ölçüm, TL, sunucu; aşamanın kod kapsamı dışında, plan K6'da yazılı):
   - (a) K6: "önce" ve "sonra" koşuları aynı gün, aynı `models.toml` ve aynı r ile, genişletilmiş AKT setiyle yapılmalı. Bekçi HAYIR = 0 (en çok 1). Always tuzak toplamı ve trap·boş / trap·takip alt satırı değişiklik öncesinden fazla olmamalı. Bunlar sağlanmadan "uydurma artmadı" denemez (ai-quality veto kaydı).
   - (b) hr-policy rozeti: sunucuda `make eval-setup` + `make eval-assistant t=hr-policy`; rapor `-auto` ile bitmeli. Eşik geçilirse blok ayrı planla güncellenir.
   - (c) Zafiyet demosu: vulnerability-impact-analysis sürüm 2 (auto) ile kurulan asistanın koşu detayında envanter `search_documents` adımı görülmeli. Görülmezse kurum o asistanda kipi always yapar (veri ayarı). Alt görevin kipi orkestratörden alıp almadığı doğrulanmadı (ai-quality katalog kaydı, doğrulanamayan risk).
   - (d) Sunucuda routed asistanların koşu detayı dağıtıma kadar 500 vermeye devam eder (RM hatası; adım 1 kapatıyor).
   - (e) Sunucuda `litellm_base_url` üzerinden `/key/info` erişimi yerelde doğrulanamaz; ilk `make eval-assistant` koşusunda görülür.

Koşulan ölçümler:
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → çıkış 0, "21 commit denetlendi, 0 sorunlu".
- `cd backend && uv run --frozen ruff check .` → 0. `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0. `uv run alembic heads` → tek baş 0114.
- `uv run --frozen pytest -q -p no:cacheprovider tests/test_openapi_contract.py tests/portal_api/api/test_run_trace_api.py tests/modules/harness/test_always_prefetch.py tests/modules/harness/test_retrieval_router.py tests/modules/harness/test_grounding.py tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py tests/portal_api/api/test_eval_setup.py tests/portal_api/api/test_ops_cli_eval_mode.py tests/modules/studio/test_retrieval_mode.py tests/test_architecture.py tests/test_code_standard.py` → 0, "252 passed, 10 skipped".
- `cd frontend && npm run gen:types` → 0; `git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts` → 0.
- `npx vitest run src/enum-maps.test.ts src/features/analytics src/features/assistants src/i18n-keys.test.ts` → 0, "33 files, 106 tests passed". `enum-maps` verbose: 5 passed, todo yok.
- Tam takımı (backend 4073 passed; frontend tsc -b, vitest 681, prettier, eslint) ben yeniden koşmadım. Yöneticinin bildirdiği çıkış kodlarına dayanıyor; benim hedefli koşum ve `tl_approval` bunlarla tutarlı.
- Okunanlar:
  - Plan sürüm 5'in tamamı.
  - Kayıtlar: tasarım-5, inceleme-hat, ai-quality-veto, ai-quality-katalog.
  - Dokuz commit'in iletisi ve diff'i; 9c325537 ayrıca `--color-moved` ile.
  - docs/03, docs/07, docs/10 farkları.
  - `retrieval_router.py:93–139`, katalog sürüm ve `verified` satırları.
- Kod yazılmadı, git durumu değişmedi. E2E koşulmadı.

İlgili dosyalar:
/Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
/Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akk-tasarim-5.md
/Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
/Users/salihyakici/Documents/hisar/backend/modules/harness/services/engine.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/wiring/eval_setup.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/views/eval_setup_service.py
/Users/salihyakici/Documents/hisar/frontend/src/features/analytics/components/run-timeline.tsx
/Users/salihyakici/Documents/hisar/evals/assistants/run_eval.py
/Users/salihyakici/Documents/hisar/evals/retrieval_scoring.py
/Users/salihyakici/Documents/hisar/backend/tests/test_eval_retrieval.py
