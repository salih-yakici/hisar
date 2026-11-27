PLAN SÜRÜMÜ: `a2f65fca7f3027623ce97195b4e131cacd6cf211` — `docs/planlar/GS.md` (sürüm 14)
KARAR: ŞARTLI UYGUN
ÖZET: GS Faz 2'de (adım 4, 5a, 5b, 6a, 6b ve hat sonu düzeltmeleri) planın kapsamı yapılmış. Tam koşuyu kendim yeniden yaptım, hepsi yeşil. Taban, kural dosyası, bağımlılık ve göç değişmemiş. Kapanmayan tek açık §13 › Ekran: ekranın son hâli (d94abbdf) tarayıcıda 1440×900 ve 390×844 genişlikte görülmemiş, klavyeyle de denenmemiş. Plan 5b bu doğrulamayı açıkça istiyor. Bu teslim şart karşılanmadan UYGUN olmaz ve push izni değildir.

BULGULAR (önem sırasıyla):
1. [ANAYASA §13 Ekran; teslim kapısı bak 1 (plan 5b son madde)] frontend/src/features/assistants/components/wizard/{step-capabilities.tsx,outcome-card.tsx}, frontend/src/features/analytics/components/{call-outcome.tsx,calls-list.tsx} — ekranın son hâli tarayıcıda doğrulanmamış.
   Kanıt: yöneticinin notuna göre 5b'nin ilk hâli TL girişiyle görüldü; hat sonu düzeltmeleri yalnızca bileşen testinde denendi. İlk görmede iki genişliğe ve klavyeye bakıldığına dair kayıt da yok. d94abbdf görünür yeni durumlar ekliyor:
   - ses kanalı kapalıyken şema hatası için `InlineError` (step-capabilities.tsx);
   - "Kapalı: alanlar saklanır" durumunda kapalı ama alanlı kart (outcome-card.tsx);
   - kayıt koşulunda tam sayı değeri girişi.
   Plan 5b'nin istediği: "tarayıcıda doğrulama (1440 ve 390 genişlik, dört durum, klavye)".
   Düzeltme: yerel demo kurumunda (docs/04) d94abbdf'nin ön yüzünü tarayıcıda aç ve şunları 1440×900 ile 390×844'te gör, ekran görüntüsü al:
   - sihirbaz › Yetenekler: ses açık/kapalı, sonuç açık/kapalı, kapalı ama alanlı kart, analiz kapalı uyarısı, alan ekleme/silme, kayıt koşulu (seçim, evet/hayır, tam sayı), sunucu 422'sinin formun altında görünmesi;
   - görüşme detayında sonuç bölümü: sonuç yok, dolu, metni silinmiş görüşme (tur bağlantısı gizli);
   - listede CSV düğmesi: asistan seçili ve seçili değil.
   Hepsini klavyeyle gez (odak görünür olmalı). Sonucu yönetici kaydına yaz. Kod değişirse teslim kapısı yeniden çağrılır. Değişmezse yalnızca bu şartın kanıtıyla yeniden çağrılırım.

Yöneticinin iki sorusu (bulgu değil, karar):
- `schemas.ts` 398 satır: 400 sınırının altında, ihlal yok (§4). S13 (`frontend/src/test/rules/structure.ts:65-81`) yalnızca özellik kökünü (`features/x/<dosya>`, `parts.length === 3`) denetliyor. `features/assistants/schemas/` alt klasörü mekanik olarak geçer, ama S13'ün amacı ("zod şeması `schemas.ts`'te") ile uyuşup uyuşmadığını yorumla genişletmem. Bu bir anayasa boşluğu, TL karar verir. Kural değişikliği ya da istisna §4.2 › Kod standardı gereği ADR eki ister (tasarım kapısı bak 10). `schemas.ts`'e dokunacak bir sonraki planın bölme biçimini TL kararıyla yazması gerekir.
- `apps/portal_api/api/voice/calls.py` voice'un domain'ini (`outcome_fields`) ve services'ini (`CallOutcomeExport`) içe aktarıyor. Bu ihlal değil. `apps/portal_api/api/<m>/` modülün kendi portal API katmanı (sahibi voice-engineer). origin/main'de aynı desen yerleşik: `api/harness/tasks.py:35-40` harness domain ve services, `api/platform/api_keys.py:10-11` ve `auth.py:17-19` platform domain ve services içe aktarıyor. Başka modülden yalnızca `modules.studio.contract` alınıyor. Plan 5a bunu öngörüyor, mimari testler yeşil.

Doğrulanan (kanıtla, kısa):
- Kapı girdileri:
  - tasarım kaydı `2026-11-27-gs-tasarim-14.md`: KARAR UYGUN, PLAN SÜRÜMÜ a2f65fca;
  - plan commit'inde `TL onayı: 2026-11-27 — "Onayla (Önerilen)"` satırı var;
  - `git diff a2f65fca -- docs/planlar/GS.md` boş;
  - `python3 .github/scripts/tl_approval.py origin/main HEAD` → "12 commit denetlendi, 0 sorunlu", çıkış 0.
- Kapsam (`git diff --stat origin/main..HEAD`, 62 dosya), planın Faz 2 dosya tablosuyla aynı. Plan dışı üç dosya (`assistant-wizard.tsx`, `analytics/api.ts`, `tests/contracts/world.py`) TL kaydıyla giriyor: `tl-karar-gs-5b-dosyalar.md` ve iletide `TL istisnası:` satırı. Kodun ana oturumda yazılması `tl-karar-gs-ana-oturum.md`'ye dayanıyor ve her commit'te atıf var. `infra/Makefile` için `TL istisnası:` var (plan 6a).
- Sıra:
  - 5a'nın hedefli inceleme kaydı (5a-2, GEÇER) 5a commit'inde, 5b'den önce;
  - ai-quality 6 VETO → 6-2 ONAY, ikisi de 6a/6b'den önce;
  - set onayı TL'den (`tl-karar-gs-olcum-seti.md`);
  - hat sonu inceleme kaydı faz2-2: GEÇER.
- Taban ve kurallar: `backend/tests/baselines`, `frontend/src/baselines`, `arch_rules.py`, mimari ve kod standardı testleri, `pyproject.toml`, `package.json`, göçler, `.claude`, `CLAUDE.md`, ANAYASA ve ADR değişmemiş. `alembic heads` → tek baş, 0114.
- 5a, plana uyuyor:
  - CSV rotası `/{call_id}`'den önce tanımlı ve `access_map.py` satırı var;
  - `principal.require(Perm.VOICE_CALLS_VIEW)`;
  - denetim kaydı `outcome_schemas`'ta, `StreamingResponse` kurulmadan önce, değersiz, `by: viewer` ile;
  - `outcome_rows` anahtar kümeli, `(c.created_at, c.id)` sırasında, kısa transaction'larda;
  - `StoredOutcome`, `ExportedOutcome` ve `OutcomePosition` sözleşmede; `OutcomeSchema` yalnızca `TYPE_CHECKING` altında; domain'de `Position` adı kalmamış;
  - `csv_cell` kuralları (bool önce, `100.0` → `100`, ondalık virgül, formül kaçışı tırnaklı) birim testte var;
  - K18 gün dönümü testi (22:30Z → `2026-11-28 01:30`) var;
  - dört uç testi var: mutlu yol parçalı, 422 asistan yok ve aralık aşımı, 403 üye, çapraz kiracı;
  - sözleşme testi sahte ve Postgres parametreleriyle koşuyor (postgres atlanmadı, 18 test geçti);
  - detay alanı `CallOutcomeOut | None = None` (ADR-098 ek 2).
- 5b:
  - `TenantLimitsOut.voice_call_analysis` ve `defaults.ts` aynı commit'te (plan K3);
  - `enumMap` aramalarında `!` ya da `as` yok;
  - S18 `enum-maps.test.ts` 5 test geçti, bekleyen (todo) yok;
  - zod kayıt koşulu sunucuyla aynı (`studio/contract/outcome.py:329`: seçim, evet/hayır, tam sayı).
- 6a/6b:
  - `run_outcome.py` backend'i içe aktarmıyor; anahtar ve set stdin'den gidiyor;
  - şablon `verified: false`;
  - yükleme testi şablonun şemasının `cases.json` şemasıyla aynı olduğunu ölçüyor.
- Dosya boyutları: en büyük `schemas.ts` 398, `ports/core.py` 331, `api/voice/calls.py` 280. 400'ü aşan yeni dosya yok.

Şartların durumu (önceki kayıt varsa): Faz 2 için önceki teslim kaydı yok.

ÖNERİLER (karar etkilemez):
- `Bağlı dosya:` satırları (1b3def67, 7929f4b6) team-workflow biçimindeki `(sahip: <rol>, danışıldı)` parçasını taşımıyor. Faz 1'de de aynıydı ve betik denetlemiyor. Sonraki commit'lerde biçime uyulmalı.
- `wizard-values.ts` `outcomeOf`: tam sayı koşulunda `?? 0` var. zod boş değeri önceden reddettiği için bu dala ulaşılmıyor, ama "eksik veri varsayılanla örtülmez" ilkesine (§4.2.6) ters okunuyor. Kaldırılması düşünülebilir.
- Ertelenen DÜŞÜK'ler TL listesine taşınmalı:
  - CSV başlığında ayrılmış adlarla (`call_id`, `tarih`, `asistan_surumu`, `<x>_durum`) sütun çakışması: alan adı deseni bunlara izin veriyor; şema kuralı TL kararı.
  - `run_outcome.py` süre boyunca kesintisiz 429/5xx alırsa "sonuç yok" diyor; bu, `expect_record: false` dökümlerini yanlışlıkla doğru sayar. Raporda "geçici hata" ayrı sayılmalı.
  - `DISTINCT ON (assistant_version)` sürümü NULL olan görüşmeleri teke indiriyor. Gerçek yolda bilet yalnızca yayın sürümüyle şema verdiği için (`views/voice_ticket_service.py:67-71`), bu yalnızca iç uca sürümsüz gövdeyle ulaşılabilir.
  - Akış ortasında veritabanı hatası olursa yarım CSV iner.
- `schemas.ts` için bölme biçimi (yukarıda): `schemas.ts`'e dokunacak bir sonraki plandan önce TL kararı.

Koşulan testler (bu oturumda, HEAD d94abbdf, çalışma ağacı temiz; izlenmeyen iki yol kapsam dışı):
- backend `uv run --frozen ruff check .` → 0; `ruff check --config pyproject.toml ../evals ../infra` → 0.
- backend `uv run --frozen pytest -q` → çıkış 0; 3983 passed, 11 skipped, 45 deselected (5:48).
- GS'ye hedefli: `tests/contracts/voice/test_call_insights.py tests/modules/voice/test_call_outcome.py tests/portal_api/api/test_voice_calls_api.py -rs` → 18 passed, atlanan yok.
- frontend:
  - `npm run gen:types` + `git diff --exit-code` iki `*.gen.ts` → 0;
  - `npx tsc -b --noEmit` → 0;
  - `npm run lint` → 0;
  - `npx prettier --check src e2e` → 0;
  - `npx vitest run` → 0;
  - `src/enum-maps.test.ts` → 5 passed.
- infra/voice-agent: `ruff check .` → 0; `pytest -q` → 59 passed.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, 12 commit, 0 sorunlu.
- `uv run alembic heads` → 0114 (tek baş).
- Koşulmayanlar:
  - pip-audit ve npm audit: bağımlılık değişmedi.
  - E2E: TL istemedi.
  - `make eval-voice-outcome`: K7, sunucuda güçlü modelle sonda.

Doğrulanamayan risk:
- 5a commit'inin kendi anında ön yüz `tsc -b`'nin yeşil olduğunu (ADR-098 ek 2) ayrıca ölçmedim; git durumunu değiştirmemek için checkout yapmadım. Eklenen alan isteğe bağlı olduğu ve HEAD'de tsc yeşil olduğu için kırılma beklenmez.
- Ölçüm koşulmadığı için şablonun ve analiz isteminin kalitesi K7 eşiği gelene dek doğrulanmış değil (`verified: false` ile tutarlı).

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/GS.md
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-27-gs-tasarim-14.md
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/step-capabilities.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/outcome-card.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/analytics/components/call-outcome.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/analytics/components/calls-list.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/schemas.ts
- /Users/salihyakici/Documents/hisar/frontend/src/test/rules/structure.ts
- /Users/salihyakici/Documents/hisar/backend/apps/portal_api/api/voice/calls.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/adapters/pg_call_insights.py
- /Users/salihyakici/Documents/hisar/evals/voice_outcome/run_outcome.py