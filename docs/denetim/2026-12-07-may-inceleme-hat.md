# İnceleme — MAY hat sonu

Tarih: 2026-12-07 · İnceleyen: reviewer · Aralık: origin/main..6f212a71 · Plan: docs/planlar/MAY.md @ 277460f5addd214656878ceb581ef1c000bb12f4

Yönetici kararları ((A), aynı sahip, davranışsız görünüm düzeltmeleri): iki DÜŞÜK frontend-engineer'a şimdi — sayaç cleanSampling sonucundan; useModelLabel hata durumunda 'Kullanılamayan model'. Frontend raporundaki 'Önerilene dön' düğmesi (44 px altı, tıklayınca odak kaybı) aynı commit'te. build_eval_runner sampling göndermez → takip (ölçüm/ürün farkı), teslim raporunda.

Sonuç: GEÇER

MAY hat sonu incelemesi: origin/main..6f212a71 aralığında 12 commit var. Bu tur adım 3, 4a, 4b-hazırlık, 4b, 5a ve 6'ya baktım. KRİTİK, YÜKSEK ya da ORTA bulgu yok, iki DÜŞÜK bulgu var. Kod planın kapsamında kalmış (docs/planlar/MAY.md @ 277460f5). Planda adı geçmeyen dosyalar için commit iletilerinde gerekçeli `Tüketici:` satırı var: engine.py (adım 3), format.ts, hooks.ts, step-try.tsx, assistant-mode.tsx, retrieval-card.test.tsx (4b) ve 4b-hazırlıktaki içe aktarma yolları. Dokunulan yollar sahibinin. Dış yüzey (`/v1`, Agent Protocol) değişmemiş. Yeni bağımlılık ve göç yok.

**Bulgular**

[DÜŞÜK] Gelişmiş başlığındaki "N ayar değiştirildi" sayısı, ekranda görünmeyen eski değerleri de sayıyor
Dosya: frontend/src/features/assistants/components/wizard/sampling-card.tsx:22
Sorun: `set = Object.values(values).filter(number)` formdaki bütün `sampling` anahtarlarını sayıyor. Rolün modeli değişmiş eski bir asistan açıldığında (`fromAssistant`, `d.sampling`), yeni şemada olmayan değerler alan olarak gösterilmiyor ama sayıya giriyor. Kullanıcı "· 2 ayar değiştirildi" yazısını görüyor, altında alan yok ya da daha az alan var. Kayıtta bu değerler zaten düşüyor (`definitionOf` → `cleanSampling`), yani yalnızca görünüm tutarsız.
Çözüm: sayı `cleanSampling(values, params ?? [])` sonucundan alınsın. `params === null` iken bugünkü davranış kalabilir.

[DÜŞÜK] `useModelLabel`, liste alınamazsa sürekli boş metin döndürüyor
Dosya: frontend/src/lib/models/hooks.ts (`if (!data) return ""`)
Sorun: Plan "yüklenirken boş" diyor ve uygulama bunu karşılıyor. Ama sorgu hata verince de `data` yok, bu yüzden asistan listesi, sürüm farkı ve Dene adımındaki model hücresi hata belirtmeden boş kalıyor (§4.2.6, hata durumu görünmüyor). Etkisi küçük: sorgu yeniden denenir ve aynı ekranlarda başka hata durumları da gösteriliyor.
Çözüm: `isError` durumunda "Kullanılamayan model" ya da "—" döndürülsün, ya da yazana bırakılsın.

**İstenen noktalar, doğrulananlar**
- **b8123525 düzeltmeleri yerinde:**
  - `DefinitionIO.sampling: dict[SamplingName, StrictFloat | StrictInt]`. API testi `{"top_k": true}`, `{"top_k": "20"}` ve `{"temperature": 0.5}` için 422 bekliyor.
  - `Definition.sampling` `hash=False` ile tanımlı.
  - `apply_template` değeri `dict(current.sampling)` ile kopyalıyor.
  - `get_assistants_service`, `Depends(get_model_catalog)` kullanıyor. Test `dependency_overrides` ile yazılmış, monkeypatch kalmamış.
  - docs/03 rozet cümlesi eklenmiş.
- **Adım 3 (5399089a):**
  - `clean_sampling` iki yerde aynı tek kural olarak kullanılıyor: `RunGraph.sampling` içinde, rolün bugünkü şemasıyla (`model_sampling(role)`).
  - Düşen değerler yalnızca adıyla loglanıyor: `log.info("agent.sampling_dropped", extra={role, names})`. Adlar kapalı `SamplingName` listesinden geliyor, içerik loga girmiyor (§7.7).
  - `_body` içinde `body.update(model_kwargs)` var. Kapalı ad listesi `model`, `temperature` ve `metadata`'yı ezemez; test temperature'ın korunduğunu doğruluyor.
  - Yedek modelde `model_copy(update={"model_name": …, "model_kwargs": {}})` kullanılıyor ve bunun testi var.
  - Tamsayı adda gövdeye `int` gidiyor; gerçek `LiteLLMGateway` ve MockTransport ile ölçülmüş.
  - agent-service bağlaması `available_models(None)` şemasını kullanıyor; studio'nun denetlediği liste de bu. Asistana kapalı rolde sonuç boş, bunun testi var.
  - Sohbet ve kuyruk işçisi aynı `build_runner`'ı kullanıyor.
  - Öteki `GatewayChatModel` yapıcıları (`retrieval_router.py`, `build_harness_agent`) varsayılan boş alanla değişmeden kalıyor; planın etki haritasıyla uyumlu.
- **Adım 4a (317b8d0b):**
  - Rol metni yedeği kaldırılmış.
  - Playground ve sihirbazın boş liste yedeği `modelLabel` kullanıyor.
  - Konsolda "Roller" sütunu ve kart satırı kalkmış; `OpsModelOut.roles` şemada duruyor (planda böyle).
- **Adım 4b-hazırlık (831dd530):** Silinen blokla eklenen bloğu karşılaştırdım. Fark yalnızca içe aktarma satırları; taşıma davranışsız (§4.2.12). Testlerde yalnızca içe aktarma yolu değişmiş.
- **Adım 4b (ac097b3a):**
  - Model değişince `samplingForModel` çalışıyor; liste yüklenmemişse (`params === null`) değerlere dokunulmuyor, yüklenince temizleme yapılıyor.
  - Kayıtta `definitionOf(v, samplingParamsFor(...))` yalnızca geçerli değeri gönderiyor, boş alan gitmiyor. Böylece inceleme 1'deki "rolün modeli değişince 422" riski kapanmış.
  - `superRefine` ikinci parametresindeki `when`, zod 4.6.7'de `$ZodSuperRefineParams.when` olarak tanımlı ve gerçekten uygulanıyor; başka adımdaki bir hata Gelişmiş denetimini atlatmıyor.
  - 422'deki `sampling.<ad>` alanı `SERVER_FIELDS` ile forma yazılıyor; ilk hatalı adım `sampling` alanından bulunuyor.
  - Formda `noValidate` var, bu yüzden tarayıcının `step` uyuşmazlığı kaydı engellemiyor.
  - Oturum taslağı `draftOver` ile `sampling: {}` tabanına birleşiyor; eski taslakta da çökme yok.
  - Sürüm farkı `{}` ile anahtarsız tanımı fark olarak göstermiyor.
  - Çeviriler `enumMap(samplingNameValues)` ile eksiksiz.
- **Adım 5a (de12f8e1):**
  - Ollama tablosunda yalnızca top_p, top_k ve min_p var; tasarım kaydının 1. teslim notu karşılanmış.
  - Kaynaklar yorumda yazılı.
  - vLLM'deki "Önerilen" değerleri generation_config kaynaklı; yönetici kararıyla uyumlu.
  - Değerler ayrıştırıcının sınırları içinde; gerçek katalog testi yeşil.
- **Adım 6 (6f212a71):** ADR-026 eki plandaki taslakla aynı.

**Denetmene**
Not yok.

**Koşulan testler**
- `uv run --frozen pytest -q tests/modules/{harness,inference,studio} tests/contracts/{inference,studio} tests/agent_service tests/portal_api/api/test_assistants_api.py tests/portal_api/api/test_playground_models_api.py tests/test_architecture.py tests/test_modules.py tests/test_openapi_contract.py tests/test_type_checking.py tests/test_code_standard.py tests/test_gpu_model_states.py tests/test_gpu_targets.py tests/test_update_plan.py` → 0, `1325 passed, 10 skipped, 11 deselected`. İlk denemede yanlış bir dosya adı (`test_gpu_compose.py`) yüzünden çıkış kodu 4 aldım; adı düzeltip yeniden koştum.
- `uv run --frozen ruff check .` → 0; `ruff check --config pyproject.toml ../evals ../infra` → 0
- `npx tsc -b --noEmit` → 0; `npm run lint` → 0; `npx prettier --check src e2e` → 0
- `npm run gen:types` + `git diff --exit-code` (iki `*.gen.ts`) → 0
- `npx vitest run src/features/assistants src/lib/models src/features/ops src/components/shared/playground src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts` → 0, `35 dosya, 205 test geçti`
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, `12 commit denetlendi, 0 sorunlu`
- Koşulmayanlar: tam backend takımı, tam vitest, E2E (talimat gereği); `pip-audit` (bağımlılık değişmedi). Görsel doğrulamayı yapmadım.

**Doğrulanamayan risk**
- vLLM 0.30.0 sunucusunda boş alanın gerçekten `generation_config` değerine düştüğü (top_p 0.95, top_k 20) ancak sunucu açılış logundaki "default sampling parameters" satırıyla doğrulanabilir; yerelde ölçülemez.
- `build_eval_runner` sampling göndermiyor. Bu bilinen bir takip; ölçüm ajanıyla ürün arasında asistan değeri farkı olabilir.

Worktree: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ma
