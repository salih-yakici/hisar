PLAN SÜRÜMÜ: `46ac130187681aa781d1aeb05356f975458acf74` — `docs/planlar/SON.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: TL onay satırı var ("Onaylıyorum (Önerilen)"). Şu iddiaları kendim ölçtüm ve doğru buldum: DTZ 37 yer (backend 14, evals/infra 23); `as` tabanı 107 girdi / 75 dosya; RHF 7.89 `useWatch` `compute` aşırı yüklemesi; ruff F401'in `X as X` biçimini kabul etmesi; 0081 ve 0036 emsalleri; `components/ui` dışlama emsali.
Planın bütünü uygun. Ancak dört eksik kod iznini engelliyor:
- DZ6'da değişmez sürüm tablosunun kendi parmak izi sütunu ve ona bağlı özetler ölçülmemiş.
- T1 bir mimari kuralın kapsamını ADR'siz değiştiriyor.
- V3 `.claude` yol çapasını kırıyor; bu planda listelenmemiş.
- Hat sonu reviewer, DZ6'nın sahipler arası zincirinde geç kalıyor.

BULGULAR (önem sırasıyla):

1. [ANAYASA §7.9, §13 Göç; §12 kanıt; BK dersi "kapanış ölçümü"] `docs/planlar/SON.md:53–58` (Bugün § 1 "Parmak izi etkisi"), `:240–245` (D1.4), `:342` (P5) — DZ6 göçünün parmak izi kapsamı eksik.
   - Sorun 1 (parmak izi sütunu): plan `assistant_versions.definition`'ı yeniden yazıyor, ama aynı satırdaki `fingerprint` sütununu (göç 0036: `fingerprint text NOT NULL`, "tanım + koleksiyon sha256'sı") hiç anmıyor.
     - Bu sütun yeniden hesaplanmazsa saklı özet tanımla tutarsız kalır. `modules/studio/contract/records.py:68` (`published_fingerprint != draft_fingerprint`) ses kanallı her yayındaki asistanı "yayınlanmamış değişiklik var" gösterir. Bu, kullanıcıya görünen bir davranış değişikliğidir.
     - Sütun yeniden hesaplanırsa iki sonuç doğar:
       - `modules/harness/services/task_gate.py:56,66` (`latest_done_matching(published_fingerprint)` ve `frozen["version"]`) değişir;
       - bekleyen `TASK_AUTONOMY` dört göz istekleri `task_autonomy.py:85`'te `change_request_stale` (409) olur. Bekleyen `ASSISTANT_PUBLISH` istekleri de aynı durumda olabilir.
   - Sorun 2 (ölçülmemiş öteki kopyalar):
     - `evaluation_service.py:151` (`version_fingerprint`);
     - `eval_runs.draft` JSON kopyası;
     - `catalog_template_versions`: P5'te "adımın ilk işi ölçmek" diye uygulamaya bırakılmış. BK dersi bu ölçümün plan zamanında yapılmasıydı.
   - Kanıt: `backend/migrations/versions/0036_assistant_versions.py` (sütun tanımı); `modules/studio/adapters/pg_assistants.py:20` (`pv.fingerprint AS published_fingerprint`).
   - Düzeltme:
     - Bugün § 1'e bu sütunun ve okuyucularının ölçümü eklenmeli: `records.py:68`, `task_gate.py`, `evaluation_service.py:151`, `change_requests` türleri, `eval_runs.draft`, `catalog_template_versions`.
     - P5 `assistant_versions.fingerprint`'i, saklı değer eski tanımdan hesaplanana tam eşitse yeniden hesaplamalı. Bekleyen dört göz isteklerinin akıbeti (bayatlar mı, özet yeniden mi hesaplanır) K1 kapsamında TL'ye sorulup plana yazılmalı.
     - P5'in kabul ölçütüne şu iki test eklenmeli: (i) yayındaki ses kanallı asistanda göçten sonra `has_unpublished_changes` False kalır; (ii) görev otonomi kapısı göçten önce ve sonra aynı değerlendirmeyi bulur.

2. [ANAYASA §4 (`docs/ANAYASA.md:245–246`), §4.2 › Kod standardı; denetmen tasarım kapısı madde 10] `SON.md:280–287` (D4), `:373` (T1) — mimari kuralın kapsamı ADR'siz daralıyor.
   - Anayasa metni: "`apps/shared` … SQL yasaktır (`tests/test_architecture.py`)". Bugünkü algılayıcı her `text(` / `SELECT ` geçişini yakalıyor. Bugünkü kırmızı örnek (`test_architecture.py:383`, `text("SELECT 1")`) de tam bunu ölçüyor.
   - `tables_in` (`test_modules.py:82,122`) ise yalnızca kayıtlı bir tablo adını (`FROM|JOIN|INTO|UPDATE <ad>`) görür. Tablosuz SQL ve kayıt dışı tablo artık yakalanmaz. Kural "SQL yok"tan "tablo yok"a dönüşüyor ve test dosyası değişiyor.
   - Plandaki "Kural metni … değişmez" cümlesi yanlış.
   - Not (§12): bu yöntemi BK v5 tasarım kaydında (`docs/denetim/2026-11-25-bk-v5-tasarim.md:26`) ben önerdim ve ADR gerektiğini yazmadım. Öneri eksikti.
   - Düzeltme, ikisinden biri:
     - (a) `SON-anayasa.md`'ye ADR eki (ADR-069 ya da ADR-094 eki) ve §4 :245–246 metin değişikliği eklenir: kural "tablo yok (`tests/test_modules.py::tables_in`)" olur, tablosuz SQL'in neden serbest kaldığı gerekçeyle yazılır;
     - (b) T1 plandan çıkarılır.

3. [ADR-098 ek 5 madde 5 / BK A1 eki § 0 (K19); BK dersi "`.claude` çapaları"] `SON.md:359` (V3) — `catalog/voices/varsayilan.yaml` → `default.yaml` yeniden adlandırması `.claude/agents/public-api-engineer.md:163` satırındaki ters tırnaklı yolu kırar.
   - `test_agent_docs::test_paths_exist` kök önekli her yolu (`catalog/` dahil) denetler. V3 commit'i kırmızı olur.
   - Plan "tarama sonucu her adımda" diyerek ölçümü uygulamaya bırakmış.
   - Düzeltme: V3 dosya listesine `.claude/agents/public-api-engineer.md` girmeli; yalnızca yol değişir (ek 5 madde 5, A1'den sonra), iletide `Anayasa metni:` satırı bulunur. Ayrıca `.claude/agents/voice-engineer.md:126` ("DZ6 planı olmadan değiştirme") DZ6 sonrası eskiyor; bu satır A2'ye eklenmeli.

4. [ADR-098 ek 5 madde 2 (taslak); ANAYASA §10 adım 7] `SON.md:416, 452` — DZ6 zinciri sahipler arası ilerliyor: V3 → P5 → F2 → V4 → F3.
   - Hat sonu toplu incelemede V3 ve P5'in reviewer bulgusu ancak V4'ten (hat V'nin sonu) sonra görülür. O noktada P5 göçü ve F2, bulgulu kodun üzerine kurulmuş olur.
   - Düzeltme: başka sahibin adımının girdisi olan adımda reviewer o adım bitince, bağımlı adım başlamadan incelemeli. SON için V3'ten sonra (P5 ve F2'den önce) ve P5'ten sonra (F2'den önce). Bu, plana ve A1 tanımına yazılmalı (anayasa kaydı bulgu 6).

5. [team-workflow › Sahiplik matrisi, Testi kim yazar; BK dersi "tüketici taraması sahibiyle"] `SON.md:32, 359, 342` — Bugün § 1 tüketici taraması backend testlerini sahibiyle saymıyor.
   - `git grep -l varsayilan` öteki sahiplerde şunları gösteriyor:
     - `backend/tests/fixtures/db.py:233` (test-engineer, ortak fikstür);
     - `backend/tests/modules/studio/test_dependencies.py:105` ve `backend/tests/portal_api/api/test_assistant_levels_api.py:210` (platform-engineer).
   - V3'ün dosya listesi bunları "voice testleri" diye kapsayamaz. Kapanış ölçümü ("Türkçe dış değer 0") de bunları içerir.
   - Düzeltme: her dosya, sahibi ve adımıyla Bugün § 1'e ve ilgili adıma yazılmalı (fikstür satırı test-engineer adımı ya da danışması).

6. [ADR-098 ek 5 madde 1 (taslak) (e); ANAYASA §10] `SON.md:10–11, 570–572` — yönetici kapanış yetkisinin kaynağı ve kapsamı.
   - (a) Yetki plan metninde "Yönetici notu (aynen aktarılan kurallar)" olarak duruyor; TL'nin tırnaklı sözü olarak durmuyor. Taslak madde 1 ise "plan Durum satırında ya da `docs/denetim/` kaydında TL'nin sözüyle" istiyor. Düzeltme: SON için yetki TL'nin sözüyle ya Durum satırına ya da `docs/denetim/<tarih>-tl-karar-son-kapanis.md` kaydına yazılmalı.
   - (b) Bırakılanlar listesinde `lib/roles.ts` ve `webhooks.py` var. İkisi plan tasarımında sabit adlar; `lib/roles.ts` ayrıca onaylanacak anayasa ve `.claude` metninde geçiyor (taslak § 8c, § 10e, § 10f). Yöneticinin bu adları değiştirmesi plan ve anayasa metnini değiştirmek olur. Düzeltme: iki ad listeden çıkarılmalı.

7. [ANAYASA §10 "A1 önce gelir" (plan İlke)] `SON.md:381, 411–416, 455` — F0 tabloda "A1'den sonra" diye yazılı, ama sıra şemasında tasarım kapısından doğrudan başlıyor. "A1 öncesi" listesi de (G1, F4a, P6, V3) F0'ı saymıyor. Düzeltme: F0, A1'e bağlı adımlar listesine ve şemaya eklenmeli.

8. [ADR-094 ek 10 madde 1 (taslak); DÜŞÜK] `SON.md:296, 389` — "boş (`{}`) ya da silinir" iki yola açık; ADR taslağı ise "silinir" diyor. Ayrıca A2'de §15 giriş paragrafı (`docs/ANAYASA.md:874`) ve `frontend/eslint.config.js:32–33` yorumu bu dosyayı anıyor. Düzeltme: tek yol ("silinir") seçilmeli; §15 giriş cümlesi A2 metnine, yorum F4e'ye eklenmeli.

Şartların durumu: SON için önceki kayıt yok. Bu kararın şartları: bulgu 1–7 plana işlenecek, A1 taslağı anayasa inceleme kaydına göre düzeltilecek, TL'ye gösterilecek, yeni TL onaylı commit atılacak, yeniden denetim yapılacak.

ÖNERİLER (karar etkilemez):
- `catalog/skills/pdf-report/scripts/report.py:108` DTZ011 taşıyor (ölçüldü). G2 bu dosyaya dokunuyor; ek 11 kapsamı dışında olsa da aynı adımda `datetime.now(UTC).date()` yapılabilir.
- Göç 0036 emsalinde göç uygulama kodunu (`fingerprint`) içe aktarıyor. VoiceChannel varsayılanı "default" olunca, saklı JSON'unda `voice` anahtarı olmayan tanımın "eski" özeti uygulama koduyla yeniden üretilemez. P5 testine anahtarsız tanım örneği eklenmeli (bugün `to_dict` anahtarı hep yazıyor; risk düşük).
- BK'de yöneticinin verdiği kapanış kararları (adım 10 taşıma, `PARAM_LOCATIONS`, `min-w-0`, alan dosya adları) plan içi uygulama ayrıntısıydı. BK teslim kaydımda (`docs/denetim/2026-11-25-bk-teslim.md`) bunların §10 "yetki devri yoktur" cümlesiyle ilişkisini yazmadım. BK'nin UYGUN kararını düşürmüyorum, çünkü kararlar plan dışına çıkmıyor ve davranış değiştirmiyor. Kuralı A1 bağlıyor.

Koşulan testler / ölçümler:
- `git show 46ac1301` → TL onay satırı var.
- `uv run --frozen ruff check --select DTZ --statistics .` → 14 (11 DTZ011, 3 DTZ001); `../evals ../infra` → 23; `../catalog` → 1.
- `eslint-suppressions.json` → 75 dosya, 107 sayım, `components/ui` 2 dosya (3 sayım).
- `node_modules/react-hook-form` 7.89.0 `useWatch.d.ts:21–27` `compute` aşırı yüklemesi var.
- ruff F401 `X as X` → yeniden dışa aktarma sayılıyor (geçici dizinde denendi).
- `test_agent_docs.py` PREFIXES → `catalog/` yolu denetleniyor.
- 0036 / 0081 okundu.
- Tam takım koşulmadı (tasarım kapısı).

Doğrulanamayan risk: `tests/db` + `tests/contracts/conversations` birlikte koşunca çıkan 2 başarısız test yeniden üretilmedi (Postgres takımı). Plandaki kök neden iddiası T2'nin kabul ölçütüyle sınanacak.
