# PYV — Yeni asistanda plan modu varsayılanı Kapalı; genel sohbet Gerektiğinde kalır

**Durum: sürüm 1 (2026-12-19), TL onaylı ("Asistanlarda kapalı olsun. Genel de açık kalsın."); K1 yönetici ara kararı: öneri (ayrım kalkar). Tasarım kapısı bekliyor.** Girdi: TL kararı 2026-12-19 (aşağıda aynen), PY sunucu ölçümü
(A0.1, kabul 8 geçmedi). PY kapandı (kayıt `docs/denetim/2026-12-18-py.md` §7, teslim UYGUN); `docs/planlar/PY.md`
tarihçedir, değiştirilmez. Bu plan PY kabul 1'deki "Yeni asistanda varsayılan Gerektiğinde" cümlesinin yerine geçer.
Kayıt: `docs/denetim/2026-12-19-pyv.md` (yönetici açar).

## Sayfa 1 — TL için

- **TL isteği (2026-12-19, aynen):** "Asistanlarda kapalı olsun. Genel de açık kalsın."
- **Amaç:** Yeni asistan oluşturulurken plan modu Kapalı başlar. Sahip isterse sihirbazda Gerektiğinde ya da Her
  zaman'ı seçer. Genel sohbet bugünkü gibi Gerektiğinde çalışır.
- **Kabul:**
  1. Boş sihirbazda ve plan modunu belirtmeyen şablondan açılan sihirbazda plan modu Kapalı gelir.
  2. Plan modunu açıkça yazan şablon kendi değeriyle gelir: zafiyet şablonu Gerektiğinde (iş akışıyla), memnuniyet
     anketi Kapalı.
  3. Kayıtlı asistanlar ve yayımlanmış sürümler değişmez, göç yok. Genel sohbet Gerektiğinde kalır, kurumun "plan
     modu" anahtarı aynen çalışır.
  4. API ile, pazaryeri paketinden ve değerlendirme kurulumundan oluşan asistan bugün de Kapalı başlıyor (ölçüldü);
     değişmez.
- **Riskli alanlar:** modüller arası sözleşme (yalnızca K1 "kaldır" seçilirse: studio şablon kaydından bir iç alan
  kalkar, tüketicisi yalnızca portal ve operatör kartı). Güvenlik, kiracı, veri, dış API, kalite veto: yok.
- **Kapsam dışı:** PY ölçüm bulguları (adım bağlamı, erken yükseltme, plan adımında yazma, tek turlu sette
  netleştirme sayımı) ayrı iştir. Kayıtlı asistanların modunu toplu değiştirmek. Katalog şablonlarına mod yazmak.
- **K1 — Şablon kartındaki "mod belirtilmedi" ayrımı kalksın mı?** Bugün sunucu, modu yazmayan şablonda modu boş
  gönderiyor ki ön yüz yeni asistana Gerektiğinde koysun. Varsayılan Kapalı olunca boş ile Kapalı aynı anlama gelir.
  Öneri: kalksın (kart Kapalı gönderir, ön yüzdeki ayrı "yeni asistan varsayılanı" sabiti de kalkar; ölü ayrım
  kalmaz). Alternatif: ayrım kalsın, yalnızca ön yüz sabiti Kapalı olsun (en az dokunuş, ileride varsayılan yine
  ayrışırsa hazır).
- **Adım → sahip:** 0 yönetici (ADR-109 eki, plan commit'iyle) · 1 frontend-engineer (sihirbaz varsayılanı, testler,
  docs/07, docs/10) · 2 platform-engineer (yalnızca K1 öneri: şablon kartı ayrımının kaldırılması, testler, docs/03).
- **Risk:** düşük. Etkisi yeni oluşturulan asistanlarla sınırlı. PY'nin sunucuya çıkışından bu yana sihirbazla
  oluşturulmuş asistanlar Gerektiğinde kalır (TL: kayıtlı değişmez); sahibi isterse sihirbazdan Kapalı yapar.

## Teknik ek

### Bugün (ölçüldü, main 39f50a5a)

- **Sunucu tarafında varsayılan zaten `off`:** `backend/modules/studio/contract/plan_mode.py:26`
  `DEFAULT_PLAN_MODE = PlanMode.OFF`; `Definition.plan_mode` varsayılanı bu (`contract/definition.py:134`); saklı
  tanımda anahtar yok → `off` (`plan_mode.py:43-49` `stored_plan_mode`, eski `planning: true` → `when_needed`).
  docs/03:632 "`plan_mode` gönderilmezse `off`".
- **API ile oluşturma:** `services/definitions.py:126-141` `create` — tanımsızsa `template.definition` (şablon modu
  yazmıyorsa `off`), tanımlıysa gelen tanım (`plan_mode` yoksa `off`). Portal `api/studio/assistants.py:140`, operatör
  değerlendirme kurulumu `apps/ops_api/views/eval_setup_service.py:70` aynı yoldan → bugün `off`. Ayrı dış (`/v1`)
  asistan oluşturma ucu yok (`git grep "/v1/assistants" -- backend/apps` boş).
- **Pazaryeri paketi:** `modules/marketplace/domain/package.py:160` `Definition.from_dict` → `stored_plan_mode` →
  paket modu yazmıyorsa `off`. Değişmez.
- **`when_needed`'i yeni asistana koyan tek yer ön yüz:** `frontend/src/features/assistants/plan-mode.ts:15`
  `NEW_ASSISTANT_PLAN_MODE = "when_needed"`; tüketicileri `wizard-values.ts:206` (`fromTemplate`, `d.plan_mode ??`)
  ve `wizard-values.ts:227` (`newAssistantValues` boş taban). `DEFAULT_PLAN_MODE = "off"` (`plan-mode.ts:13`),
  `storedPlanMode` (`:49`) saklı tanım için.
- **Şablon kartı ayrımı (PY kabul 1 için eklendi):** `modules/studio/contract/templates.py:34-36`
  `Template.plan_mode_given`; dolduran `modules/studio/domain/template_rules.py:81`; okuyan
  `apps/shared/api/templates.py:143-149` `template_out` (modu vermeyen şablonda `definition.plan_mode = None`);
  `template_out` tüketicileri `apps/portal_api/api/studio/assistants.py:107` (`GET /catalog/assistants`) ve
  `apps/ops_api/api/templates.py:99` (operatör taslak kartı; ön yüzde `plan_mode` okuyan ops ekranı yok).
- **Katalog:** `catalog/vulnerability-impact-analysis.yaml:28` `plan_mode: when_needed` (+ iş akışı),
  `catalog/satisfaction-survey.yaml:15` `plan_mode: "off"`; diğer 7 üst düzey şablon modu yazmıyor (bugün sihirbazda
  Gerektiğinde, sonra Kapalı).
- **Genel sohbet:** `modules/harness/domain/assistant.py:192` `GENERAL_ASSISTANT` `plan_mode=PlanMode.WHEN_NEEDED`,
  `:266` kurum `plan_mode_allowed` kapalıysa `OFF`. Değişmez.
- **Ölçüm etkilenmez:** `evals/planning/run_planning.py:126` `matrix` modu öğeye açıkça yazar (`--plan`);
  `evals/engine_bench.py:85` `DEFAULT_PLAN = WHEN_NEEDED` tezgâhın kendi varsayılanı, tanıma açıkça geçer
  (`:93`, `:100`); `evals/compaction/run_eval.py:275,291` `PlanMode.OFF` açık; değerlendirme kurulumu sunucu yolundan
  (yukarıda, değişmez). Ön yüz varsayılanını okuyan eval yok.
- **E2E:** `git grep -n -i "plan_mode\|write_todos\|Gerektiğinde" -- frontend/e2e` boş.
- **Belgeler:** ADR-109 madde 1 (`docs/adr/README.md:6301` "Yeni asistanda varsayılan `when_needed`");
  docs/10:399 "yeni asistanda Gerektiğinde"; docs/03:637-639 (şablon kartında `null`); docs/07:620-623 yeni asistan
  varsayılanını söylemiyor (genel asistanın `when_needed` olduğunu söylüyor).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yeni asistanın plan modu Kapalı | Ön yüzde ayrı sabit (`NEW_ASSISTANT_PLAN_MODE`); mevcut `DEFAULT_PLAN_MODE` (ön yüz `plan-mode.ts:13`, sunucu `plan_mode.py:26`) | Mevcut `DEFAULT_PLAN_MODE` / `storedPlanMode` kullanılır; ayrı sabit değeri eşitlendiği için kalkar (ikinci kopya yok). Yeni kod yok. |
| Şablon kartında "mod belirtilmedi" | `plan_mode_given` + `template_out` ayrımı; `TemplateOut.model_validate` düz çıktısı (`DefinitionIO.plan_mode` zaten `PlanMode \| None`) | K1 öneri: düz çıktı; ayrım yalnızca iki varsayılan farklıyken anlamlıydı. Şema değişmez. |

### Modül ve sözleşme (§2)

- studio (platform-engineer): K1 öneride `Template.plan_mode_given` sözleşme alanı kalkar (tüketicisi yalnızca
  `apps/shared`). `DefinitionIO.plan_mode: PlanMode | None = None` girişte kalır (gönderilmezse `off`); üretilen şema
  değişmez — adım 2 commit'inde `npm run gen:api` farkı boş olmalı. `GET /catalog/assistants` ve operatör taslak
  kartında modu yazmayan şablon `null` yerine `"off"` döner (değer kümesi içinde; portal iç uçları).
- harness, marketplace, evals: değişiklik yok.

### Etki haritası (§10, ADR-102 madde 4)

| Değişen | Tüketici (dosya:satır) | Adım |
|---|---|---|
| `NEW_ASSISTANT_PLAN_MODE` silinir (`plan-mode.ts:15`, yorum `:9-11`) | `wizard-values.ts:8` (import), `:206`, `:227` | 1 |
| `newAssistantValues` / `fromTemplate` davranışı (`off`) | `components/assistant-wizard.tsx:132`; `wizard-values.test.ts:233-250`; `schemas.test.ts:327-333` (iş akışı sınırı testi açık mod varsayıyor; modu açıkça `when_needed` verecek, beklenti aynı) | 1 |
| Sihirbaz › Plan katı başta Kapalı (özet ve "değer girilmiş kat açık gelir") | `components/wizard/plan-settings.tsx:22-23`, `step-behavior.tsx:81,168`; `plan-settings.test.tsx` (modu açıkça veriyor, etkilenmez — HEAD'de doğrula) | 1 |
| docs/10:399, docs/07:620-623 | belge | 1 |
| `Template.plan_mode_given` silinir (K1 öneri) | `contract/templates.py:34-36`, `domain/template_rules.py:81`, `apps/shared/api/templates.py:143-149`; `tests/modules/studio/test_plan_mode.py:120-124` | 2 |
| `template_out` davranışı (`null` → `"off"`, K1 öneri) | `portal_api/api/studio/assistants.py:107`, `ops_api/api/templates.py:99`; `tests/portal_api/api/test_assistants_api.py:41-47`; ön yüz `fromTemplate` (`?? ` / `storedPlanMode` ikisini de karşılar) | 2 |
| docs/03:637-639 | belge | 2 |
| ADR-109 madde 1 | `PYV-ekler.md` E1 | 0 |

`template_out` adı ayrıca `portal_api/api/docgen/schemas.py:46`'da başka bir fonksiyon olarak var (ilgisiz, dokunulmaz).

### Adımlar

0. **Yönetici** — `PYV-ekler.md` E1'i (ADR-109 Ek 1) TL onaylı plan commit'iyle `docs/adr/README.md`'ye işler
   (anayasa değişikliği incelemesi, §10). Kod yok.
1. **frontend-engineer** — `frontend/src/features/assistants/{plan-mode.ts,wizard-values.ts}`: yeni asistan ve modu
   yazmayan şablon `DEFAULT_PLAN_MODE` / `storedPlanMode`; ayrı sabit kalkar. Testler
   `wizard-values.test.ts` (kırmızı örnek: `newAssistantValues().plan_mode` ve `fromTemplate(template({})).plan_mode`
   `"off"` beklenir — bugünkü kodda `"when_needed"` döner, kırmızı), `schemas.test.ts:327` modu açıkça verir; açık modlu
   şablon (`always`, `off`) beklentileri aynen kalır. Belge: docs/10:399 "yeni asistanda Kapalı", docs/07 › Plan modu
   satırına "yeni asistanda `off`; genel asistan `when_needed`". Test seviyesi (§9): birim (vitest) —
   `npx vitest run src/features/assistants`, kural testleri, `npx tsc -b --noEmit`, lint, prettier.
2. **platform-engineer** (yalnızca K1 öneri) — studio şablon kaydından `plan_mode_given` ve
   `apps/shared/api/templates.py::template_out` ayrımı kalkar (kart düz `TemplateOut`). Testler:
   `test_assistants_api.py` katalog testi `general-document` için `"off"` bekler (bugünkü kodda `None`, kırmızı);
   `test_plan_mode.py:120-124` parametreli test silinmez, alan kalktığı için şablonun açık modu (`off`, `always`, eski
   `planning`) ve modsuz şablonun `off` okunduğu beklentisine çevrilir. docs/03:637-639 "modu yazmayan şablonda `off`".
   Test seviyesi: birim + API (`tests/modules/studio`, `tests/contracts/studio`, `tests/portal_api/api/test_assistants_api.py`,
   `tests/portal_api/api/test_ops_api.py` taslak kartı testi — `plan_mode` beklemiyor, koşulur), `test_architecture.py`, `test_modules.py`; `npm run gen:api` farkı
   boş, ön yüz `tsc -b` ve `i18n-keys` / `enum-maps` yeşil (ADR-098 ek 2).

Sıra: adım 1 davranışı tek başına teslim eder; adım 2 ön yüzü kırmaz (`fromTemplate` hem `null` hem `"off"`'u Kapalı
okur), bu yüzden 1 → 2. Aynı aşama, dosyalar ayrık; paralel de olabilir.

### Doğrulama

- Kapılar: adım 1 `frontend-gates`, adım 2 `backend-gates` (hedefli), teslim öncesi tek tam koşu.
- Elle (frontend-engineer, tarayıcı): yeni asistan → Davranış › Plan Kapalı; zafiyet şablonundan → Gerektiğinde ve iş
  akışı satırları; İK şablonundan → Kapalı.
- Ölçüm yok (davranış ürün varsayılanı; PY setleri modu açıkça verir). E2E yok (TL istemedikçe).

### İzleme

| İstek | Madde |
|---|---|
| "Asistanlarda kapalı olsun." | Kabul 1, 2, 4; adım 1; K1 / adım 2; ADR-109 Ek 1 |
| "Genel de açık kalsın." | Kabul 3; Bugün › Genel sohbet (`assistant.py:192,266` değişmez) |
| Kayıtlı asistan ve sürüm değişmez, göç yok (görev kapsamı) | Kabul 3; Risk |
| Ölçüm etkilenmez (görev kapsamı) | Bugün › Ölçüm etkilenmez |

## Ekler

`docs/planlar/PYV-ekler.md` — E1: ADR-109 Ek 1 harfiyen metni (K1 iki seçeneğiyle).
