# CIH — CI hızı: backend testleri paralel parçalarda, yalnızca belge değişen PR'da hafif koşu

**Durum: sürüm 5 (2026-12-04). TL onayı (sürüm 1): 2026-12-04 — "Evet, atlansın (Önerilen)" / "Actions'ın kendi iş
koşulu (Önerilen)" / "Evet, iki parça (Önerilen)". TL onayı (sürüm 2): 2026-12-04 — "Evet, sürüm 2 (Önerilen)". TL onayı (sürüm 3): 2026-12-04 — "Devam, sürüm 3 (Önerilen)". TL onayı (sürüm 4): 2026-12-04 — "Evet, listeye ekle
(Önerilen)" / "Evet, ekle (Önerilen)". TL onayı (sürüm 5): 2026-12-04 — "Devam, sürüm 5 (Önerilen)".**
Sürüm 1 @ ee595c44 ŞARTLI UYGUN (`docs/denetim/2026-12-04-cih-tasarim.md`); dört şart (§ "Şart → madde (sürüm 1
kaydı)") işlendi; sürüm 3 @ 09dd385a UYGUN (`docs/denetim/2026-12-04-cih-tasarim-3.md`); A0, adım 1–2 uygulandı. Sürüm 4: hat
sonu incelemesinin iki ORTA bulgusu (§ "Şart → madde", hat sonu satırı); sürüm 4 @ a068ebe4 ŞARTLI (`docs/denetim/2026-12-04-cih-tasarim-4.md`): A1 metninde `.claude` ters tırnaksız (eşitlik testi ayrıştırıcısı); sürüm 5 denetmen tasarım kapısı bekliyor. Güvenlik taraması ayrı plan. Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-04):** "CI neden bu kadar uzun, her iş için bu kadar uzun sürmesi normal değil." —
"ikisini ayrı ayrı planlayıp yapalım" (bu plan: CI hızı).

**Neden (ölçüldü, koşu 47291474255):** CI 7 dk 20 sn sürüyor. Altı iş zaten paralel; süreyi tek bir adım belirliyor:
backend testleri tek süreçte 7 dk 1 sn (4165 test). Ön yüz 3 dk 57 sn (testler 2 dk 20 sn, tür denetimi 37 sn, lint
28 sn). Öteki dört iş 30 sn'nin altında; kurulumlar birkaç saniye. Yalnızca plan ya da kayıt değişen PR da aynı 7 dk'yı
bekliyor.

**Ne değişir:**
1. Backend testleri üç paralel işe bölünür (dizin listesiyle, yeni kütüphane yok). Hiçbir test dışarıda kalmaz:
   üçüncü parça "geri kalan her şey"dir ve ayrı bir denetim, üç parçadaki testlerin birleşiminin tam listeye eşit
   olduğunu ve hiçbir testin iki kez koşmadığını her koşuda doğrular.
2. Ön yüz testleri vitest'in kendi `--shard` seçeneğiyle iki parça; tür denetimi ve lint ayrı işte.
3. Yalnızca belge değişen PR'da (plan, kayıt, ADR, anayasa, `.claude`) ağır testler koşmaz; belgeleri denetleyen
   testler (≈ 15 sn) ve kapı kaydı yine koşar. **`main`'e her push'ta tam takım koşar** (değişmez). Belge tanımı ve
   belge testi listesi anayasada (ADR-103) sabit; değiştirmek anayasa değişikliğidir.
4. Her zaman koşan tek bir "CI sonucu" işi bütün işlerin sonucunu toplar (ileride zorunlu kontrol buna bağlanır).

**Kapsam dışı:** güvenlik taraması (ayrı plan); test içeriği, eşik ya da kapsam değişikliği; yeni kütüphane.

**TL kararları:**

| No | Konu | Karar (reddedilenler) |
|---|---|---|
| K1 | Belge PR'ında ağır testler atlansın mı | Evet; `main` push tam takım (yalnızca bölme reddedildi) |
| K2 | Atlama mekanizması | Actions'ın kendi iş koşulu (`needs` + `if`) (`paths-ignore`, `dorny/paths-filter` reddedildi) |
| K3 | Ön yüz bölünsün mü | Evet, vitest `--shard` iki parça (ölçütü 4 dk 30 sn'ye gevşetmek reddedildi) |

**Kabul ölçütü:**
- Kod değişen PR'da CI duvar süresi **≤ 4 dk** (bugün 7 dk 20 sn), ardışık üç koşuda.
- Yalnızca belge değişen PR'da **≤ 1 dk**.
- Üç backend parçasında toplanan testlerin birleşimi **aynı commit'in tam `--collect-only` listesine eşit**, kesişim
  boş (bugün 4165; `backend-check` işi her koşuda denetler).
- `main`'e push'ta tam takım (backend üç parça, ön yüz, servisler, altyapı, güvenlik) koşar.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| A0 | Anayasa §9 cümlesi + ADR-103 + `devops.md` iş listesi (metin aşağıda, harfiyen) | yönetici commit'ler (TL onaylı metin) |
| 1 | Bölüm ve kapsam betiği + birim testi | devops |
| 2 | `ci.yml` (parçalar, kapsam, belge, ön yüz parçaları, CI sonucu) + docs/08 CI bölümü | devops |
| 3 | Ölçüm: PR'da bir kod, bir belge koşusu (push TL isteyince) | yönetici, TL |

**Risk:** yeni bir test ileride belge listesinde olmayan bir belgeyi okursa belge PR'ında koşmaz; `main`'e push'taki
tam takım bunu yakalar (geç ama sessiz değil; ADR-103 geri dönüş koşulu). Her parça kendi Postgres konteynerini kurar
(≈ 15 sn ek, ölçüme dahil).

## Teknik ek — denetmen için

### Bugün (ölçüldü)

- `.github/workflows/ci.yml`: altı iş (`approval` "Kapı kaydı (TL onayı)", `backend` "Backend testleri", `services`,
  `security`, `frontend` "Ön yüz denetimleri", `infra`); `on: push [main]` ve `pull_request`, filtresiz. `backend`
  işi: `uv sync --frozen`, `npm ci --prefix ../tools/pyright`, ruff (iki komut), `uv run --frozen pytest -q`.
- Koşu 47291474255 adım süreleri: backend pytest 07:43:28 → 07:50:29 (7:01); ön yüz `vitest run` 2:20, `tsc -b` 0:37,
  `lint` 0:28, `npm ci` 0:10; öteki işler toplam 14–24 sn.
- Yerel tam koşu (`pytest -q --junitxml`, 2026-12-04): 4154 passed, 11 skipped, 45 deselected, 275 sn (CI ≈ 1,53 ×).
  `--collect-only -q`: 4165/4210 (45 deselected), 8 sn. Dizin başı süre (junit toplamı 266 sn):

  | Dizin | Süre | Test |
  |---|---|---|
  | `tests/db` | 72,6 sn | 372 |
  | `tests/portal_api` | 71,1 sn | 475 |
  | kök `tests/test_*.py` | 70,0 sn | 794 |
  | `tests/contracts` | 27,7 sn | 483 |
  | `tests/modules` | 14,4 sn | 1734 |
  | `tests/core` | 7,3 sn | 222 |
  | `tests/agent_service` | 2,7 sn | 66 |
  | `tests/conformance` | 0,2 sn | 19 |

- Dal koruması: `gh api repos/salih-yakici/hisar/branches/main/protection` → 404 "Branch not protected";
  `rulesets` → `[]`. Bugün zorunlu kontrol yok. Depo herkese açık (Actions dakikası ücretsiz).
- Belgeyi okuyan testler (`git grep` ile `backend/tests` ve `frontend/src`; denetmen aynı listeyi doğruladı):
  `test_agent_docs.py` (`.claude/`, `docs/ANAYASA.md`, `ci.yml`), `test_modules.py:19` (`docs/ANAYASA.md`),
  `test_update_plan.py:343` (`docs/16-uretim-gecisi.md`); kapı betiğinin testi `test_tl_approval_check.py`. `docs/03`
  okuyanlar `test_code_standard.py:18`, `test_error_codes.py:20`, `frontend/src/lib/errors.test.ts:15`; `docs/demo/veri/`
  okuyan `tests/modules/studio/test_skill_fortios_summary.py:74,89`. `test_english_code.py::test_file_names_are_english`
  `.claude` altındaki izlenen dosya adlarını denetler (`_tracked(..., ".claude", ...)`); sürüm 2–3'te "belge okumuyor"
  diye listeden çıkarılmıştı, bu yanlıştı (hat sonu incelemesi); sürüm 4'te belge testlerine girer (ADR-103 ek 1).
- `backend/tests/test_agent_docs.py::gate_steps` ci.yml'deki her kapı adımını (`GATE_TOOL`: `pytest`, `vitest` …) gates
  skill'lerinde arar; `_normalize` `$` ile başlayan jetonları atar. `backend/tests/test_pip_audit_ignore.py:41`
  `jobs["security"]`'i okur.
- Postgres fikstürü oturum kapsamlı (`backend/tests/fixtures/db.py::pg`): her parça kendi konteynerini kurar.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Backend testini paralel koşmak | pytest-xdist, pytest-split (§8'de ve `backend/pyproject.toml`'da yok); GitHub Actions `strategy.matrix` (§8 "GitHub Actions" yürürlükte) | Matrix + pytest'in kendi yol / `--ignore` seçimi; yeni bağımlılık yok |
| Parçaların eksiksiz olduğunu doğrulamak | pytest-split (yok); pytest `--collect-only -q` (kurulu) | Kendi betiğimiz `--collect-only` kümelerini karşılaştırır (≈ 40 satır) |
| Belge PR'ını tanımak | `on.pull_request.paths-ignore`, `dorny/paths-filter` (yığında yok), iş çıktısı + `if` (yerleşik) | İş çıktısı + `if` (K2); iş düzeyi `if` ile atlanan iş "Success" raporlar (GitHub Docs, denetmen doğruladı) |
| Ön yüz testlerini bölmek | vitest `--shard <index>/<count>` (kurulu vitest 5.0.3, `node_modules/vitest/dist/chunks/*.js` › `shard: { description: "Test suite shard to execute in a format of <index>/<count>" }`) | vitest'in kendi seçeneği; dosyaları parçalara vitest dağıtır |
| Tek zorunlu kontrol adı | Actions `needs` + `if: always()` özet iş (yerleşik) | Ucuz (≈ 10 satır): matrix atlanınca açılan genişletilmemiş adlar yerine tek ad |
| Kendi kodumuz (§6 madde 0) | `.github/scripts/tl_approval.py` (`needs_record`, `_typo_only`) | Belge tanımı farklı (`docs/03` testlerce okunur); paylaşılmaz, betik değişmez |

### Etki haritası (§10)

| Değişen ad | Tüketici | Sahip / adım |
|---|---|---|
| ci.yml `backend` işi → matrix ("Backend testleri (n/3)"); yeni işler `scope`, `backend-check`, `docs`, `frontend-test`, `result` | `test_agent_docs.py::gate_steps` (yeni kapı satırları `$X` biçiminde, skill değişmez; aşağıda şart); `test_pip_audit_ignore.py:41` (`security` kimliği değişmez); `docs/08-dagitim.md` › CI tablosu; `.claude/agents/devops.md:181` iş listesi | devops adım 2; `devops.md` A0 |
| Dal koruması kontrol adları | yok (koruma yok, ölçüldü) | — |
| `ci_parts.DOCS_TESTS` (sürüm 4: + `backend/tests/test_english_code.py`) | `ci.yml` `docs` işi (`docs-tests` çıktısını okur, değişmez); `test_ci_parts.py::test_docs_lists_equal_adr103` (ADR-103 madde 3 listesini okur; A1 listeyi günceller); `docs/08-dagitim.md` (liste yazmıyor; `git grep -n "test_english_code" docs/08-dagitim.md` boş olmalı, değilse adım 4) | yönetici A1, devops adım 4 |
| `ci.yml` backend matrix `part:` ↔ `ci_parts.PARTS` | yeni test `test_ci_parts.py` (ikisinin eşitliği); değişen ad yok | devops adım 4 |
| `tl_approval.py`, "Kapı kaydı" işi | değişmez, çünkü `approval` işi koşulsuz (`needs` / `if` yok), sınıflama aynı | — |
| §9 "CI her zaman tam takımı koşar" | `docs/ANAYASA.md` §9; ADR-101 › Reddedilenler ve ADR-102 › Gerekçe ("CI tam takımı yakalar", `docs/adr/README.md:5124`, `:5213`): kod PR'ında geçerli kalır, ADR-103'te yazılı; `backend-gates` (komutlar aynı) | A0 |

Arama: `git grep -n "ci.yml\|Backend testleri\|tam takım" -- . ':!docs/denetim' ':!docs/planlar'`.

### Tasarım

- **`.github/scripts/ci_parts.py`** (yeni, devops): tek kaynak.
  - `PARTS`: `1` = `tests/db`, `tests/modules` (87,0 sn); `2` = `tests/portal_api`, `tests/core`, `tests/agent_service`,
    `tests/conformance` (81,3 sn); `3` = `tests` eksi öteki parçaların yolları (`--ignore=`; kök dosyalar +
    `tests/contracts` + ileride eklenen her dizin; 97,7 sn). Tahmini CI parça süresi ≤ 3 dk 10 sn.
  - `DOCS_PATHS`, `DOCS_EXCLUDED`, `DOCS_TESTS`: ADR-103 madde 3'teki listeyle harfiyen aynı (eşitlik testi adım 1); `DOCS_TESTS` `test_ci_parts.py`'yi de içerir.
  - Saf fonksiyonlar: `partition_problems(full, parts) -> list[str]` (eksik, fazla, iki parçada olan kimlik adıyla),
    `is_docs_only(files) -> bool` (boş liste → `False`), `args(part) -> list[str]`.
  - Alt komutlar: `args <n>`; `docs-tests`; `check` (tam ve parça `uv run --frozen pytest --collect-only -q` kimlik
    kümeleri → `partition_problems`, sorun varsa basar ve çıkış 1); `scope <taban> <uç>`: değişen dosyalar
    `git diff --name-only BASE...HEAD` (üç nokta, birleşme tabanı) ile; fark boşsa ya da `git` hata verirse
    `docs_only=false` (tam koşu), yalnızca bütün dosyalar belgeyse `docs_only=true`.
- **`ci.yml`:**
  - `scope` (`fetch-depth: 0`): PR'da `ci_parts.py scope "$BASE" "$HEAD"` (`$BASE` = `pull_request.base.sha`,
    `$HEAD` = `pull_request.head.sha`), push'ta her zaman `false`; çıktı `docs_only`.
  - Ağır işler `needs: scope`, `if: needs.scope.outputs.docs_only != 'true'` (çıktı yoksa da koşar): `backend` matrix
    (`part: [1, 2, 3]`), `backend-check` (ruff iki komut `backend`'den taşınır + `ci_parts.py check`; gerçek ağaç
    denetimi yalnızca burada), `services`, `infra`, `frontend` (gen:types + diff, `tsc -b`, lint, prettier; vitest'siz),
    `frontend-test` matrix (`shard: [1, 2]`).
  - `docs` (tersi koşul; `fetch-depth: 0`, `uv sync`): `DOCS=$(python3 ../.github/scripts/ci_parts.py docs-tests)` ve
    `uv run --frozen pytest -q $DOCS`.
  - `approval`, `security`: koşulsuz, değişmez.
  - `result` "CI sonucu": `needs:` bütün işler, `if: always()`; herhangi bir `needs.*.result` `failure` ya da
    `cancelled` ise çıkış 1 (`skipped` geçer). İleride zorunlu kontrol yalnızca bu işe bağlanır.
- **Kapı adımı yazımı (şart, `gate_steps`):** pytest / vitest satırlarındaki değişken argümanlar yalnızca `$X`
  biçiminde: `uv run --frozen pytest -q $ARGS`, `uv run --frozen pytest -q $DOCS`, `npx vitest run $SHARD`
  (`SHARD` adım `env:`'inde `--shard=${{ matrix.shard }}/2`). Satır içi `--shard=${{ matrix.shard }}/2` ya da
  `$(...)` yazımı `_normalize` eşleşmesini bozar, `test_ci_gate_steps_are_in_gates_skills` kırılır.
- Yama değildir, çünkü: bölme ve atlama Actions'ın kendi mekanizması (matrix, `needs`, `if`) ve pytest / vitest'in kendi
  seçim seçenekleriyle; betik seçimi tek yerde tutar ve eksiksizliği doğrular.

### Adımlar (adım başı commit)

- **A0 — yönetici (TL onaylı metin, harfiyen):** `docs/ANAYASA.md` §9 cümlesi, `docs/adr/README.md` ADR-103,
  `.claude/agents/devops.md:181`. Metin "Anayasa / ADR etkisi"nde. Adım 1'den önce (adım 1'in eşitlik testi ADR-103'ü
  okur).
- **Adım 1 — devops:** `.github/scripts/ci_parts.py`, `backend/tests/test_ci_parts.py` (testi değişikliği yapan yazar;
  emsal `test_tl_approval_check.py`). Test (saf fonksiyonlar, sahte kimlik kümeleriyle; gerçek ağaçta `--collect-only`
  koşmaz):
  - `partition_problems`: eksik kimlik, iki parçada kimlik, fazla kimlik kırmızı; tam ve ayrık küme yeşil;
  - `is_docs_only`: `docs/planlar/X.md`, `.claude/x`, `CLAUDE.md` → belge; `docs/03-api-sozlesmesi.md`,
    `docs/demo/x`, `backend/x`, karışık liste, boş liste → kod;
  - `args`: parça 3, öteki parçaların her yolunu `--ignore=` ile içerir;
  - eşitlik: `DOCS_PATHS`, `DOCS_EXCLUDED`, `DOCS_TESTS`, `docs/adr/README.md` › ADR-103 madde 3'teki listelerle aynı; bu test belge testleri listesinde olduğu için ADR-103'ü
    değiştiren belge PR'ında da koşar.
  Hedefli: `pytest -q tests/test_ci_parts.py tests/test_agent_docs.py`; yerelde bir kez `ci_parts.py check` (çıkış 0).
- **Adım 2 — devops:** `.github/workflows/ci.yml`, `docs/08-dagitim.md` › Sürekli tümleştirme (CI) tablosu. Test:
  `pytest -q tests/test_agent_docs.py tests/test_pip_audit_ignore.py tests/test_tl_approval_check.py
  tests/test_update_plan.py tests/test_ci_parts.py`.
- **A1 — yönetici (sürüm 4; TL onaylı metin, harfiyen):** `docs/adr/README.md` › ADR-103: madde 3 "Belge testleri"
  listesine `backend/tests/test_english_code.py` eklenir ve ADR-103'ün sonuna "Ek 1" paragrafı yazılır (metin aşağıda).
  Liste yerinde güncellenir, çünkü eşitlik testi madde 3'ü okur ve ADR-103 tek listeyi doğruluk kaynağı sayar; ek
  değişikliğin kaydıdır (ADR-069 ek 1, ADR-089 Ek 2 deseni). Adım 4'ten önce.
- **Adım 4 — devops (sürüm 4):** `.github/scripts/ci_parts.py` (`DOCS_TESTS`'e `backend/tests/test_english_code.py`,
  ADR-103 madde 3 sırasıyla), `backend/tests/test_ci_parts.py`:
  - eşitlik testi (`test_docs_lists_equal_adr103`) değişmeden yeni listeyle yeşil;
  - yeni test: `.github/workflows/ci.yml` YAML olarak okunur (`yaml.safe_load`, `test_pip_audit_ignore.py:40` deseni),
    `jobs["backend"]["strategy"]["matrix"]["part"] == sorted(ci_parts.PARTS)`; yeniden dengelemede parça eklenir ya da
    çıkarılırsa ve matrix güncellenmezse kırmızı;
  - yeni test (DÜŞÜK bulgu, ucuz): `ci_parts.scope("0" * 40, "f" * 40)` (depoda olmayan SHA'lar, `git diff` hata verir)
    `"docs_only=false"` döner; geçici depo gerekmez, `ROOT` gerçek depo.
  Hedefli: `pytest -q tests/test_ci_parts.py tests/test_english_code.py tests/test_agent_docs.py`; ruff;
  `python3 .github/scripts/ci_parts.py docs-tests` çıktısında `tests/test_english_code.py`.
- **Adım 3 — ölçüm (TL push isteyince):** bir kod PR'ı ve bir belge PR'ında süreler `gh run view --json jobs` ile;
  `backend-check` yeşil. Ölçütü karşılamazsa `PARTS` sınırı yeniden dengelenir (uygulama kararı, yeni ölçümle; `PARTS`
  eksiksizliğini `check` denetler).

### Anayasa / ADR etkisi (A0 metni, harfiyen)

**§9**, "CI her zaman tam takımı koşar;" yerine:

> CI kod değişen her PR'da ve `main`'e her push'ta tam takımı koşar; yalnızca belge değişen PR'da belge testlerini ve
> kapı kaydını koşar (belge tanımı ve belge testleri ADR-103 madde 3). `.github/scripts/ci_parts.py`'deki belge
> tanımını ya da belge testi listesini değiştirmek anayasa değişikliğidir (`PARTS` hariç: eksiksizliğini `check`
> denetler);

**ADR-103 — CI kapsamı: parçalı tam takım, belge PR'ında belge testleri (CIH, 2026-12-04)**

> **Bağlam.** CI 7 dk 20 sn sürüyordu (koşu 47291474255); backend testleri tek süreçte 7 dk 1 sn, ön yüz 3 dk 57 sn.
> Yalnızca plan ya da kayıt değişen PR da aynı süreyi bekliyordu.
>
> **Karar.**
> 1. Backend takımı GitHub Actions matrix ile üç parçada koşar; parçalar `.github/scripts/ci_parts.py` › `PARTS`'ta
>    dizin listesiyle, son parça "geri kalan her şey"dir (`--ignore=`). `backend-check` işi her koşuda parçaların
>    `--collect-only` kimliklerinin birleşiminin aynı commit'in tam listesine eşit, kesişimin boş olduğunu denetler.
> 2. Ön yüz testleri vitest'in kendi `--shard` seçeneğiyle iki parçada; tür denetimi, lint, biçim ve üretilen tip
>    denetimi ayrı işte.
> 3. Yalnızca belge değişen PR'da ağır işler (backend parçaları, `backend-check`, ön yüz, servisler, altyapı) atlanır;
>    kapı kaydı, güvenlik taraması ve belge testleri koşar. Fark `git diff --name-only BASE...HEAD` (birleşme tabanı);
>    boş fark ya da hata tam koşudur. `main`'e her push tam takımdır.
>    - Belge: `docs/**`, `.claude/**`, `CLAUDE.md`, `README.md`.
>    - Belge sayılmayan: `docs/03-api-sozlesmesi.md`, `docs/demo/**` (testlerce okunur).
>    - Belge testleri: `backend/tests/test_agent_docs.py`, `backend/tests/test_modules.py`,
>      `backend/tests/test_update_plan.py`, `backend/tests/test_tl_approval_check.py`, `backend/tests/test_ci_parts.py`
>      (ADR-103 metnini okuyan eşitlik testi; bu listeyi değiştiren belge PR'ında da koşar).
>
>    Bu listeler `ci_parts.py`'de harfiyen aynıdır (`backend/tests/test_ci_parts.py` eşitlik testi); değiştirmek
>    anayasa değişikliğidir (`PARTS` hariç).
> 4. Atlama Actions'ın iş koşuluyla (`needs` + `if`); atlanan iş "Success" raporlar. Her zaman koşan "CI sonucu" işi
>    bütün işlerin sonucunu toplar; zorunlu kontrol açılırsa yalnızca ona bağlanır.
>
> **ADR-101 / ADR-102 ile ilişki.** "Kaçan tüketiciyi CI tam takımı yakalar" gerekçesi (ADR-101 › Reddedilenler,
> ADR-102 › Gerekçe) kod değişen her PR'da ve `main` push'unda geçerli kalır: kod değişen PR hiçbir testi atlamaz.
>
> **Reddedilenler.**
> - İş akışı düzeyi `paths-ignore`: kapı kaydını da atlatır; zorunlu kontrol açılırsa belge PR'ı beklemede kalır.
> - `dorny/paths-filter`: yığında yok (§8), yerleşik iş koşulu aynı işi görür.
> - pytest-xdist: yığında yok; oturum fikstürlerini (Postgres, DBOS) işçi başına ayırmak ister.
> - pytest-split: yığında yok; dizin listesi ve `--collect-only` denetimi yeterli.
> - Yalnızca bölme (atlama yok): belge PR'ı ≈ 3 dk beklerdi; TL atlamayı seçti.
>
> **Geri dönüş koşulu.** Belge listesi dışında bir belgeyi okuyan test `main` push'unda kırılırsa belge tanımı ya da
> belge testi listesi anayasa değişikliğiyle güncellenir; aynı durum tekrarlarsa belge atlaması kaldırılır (madde 3).

**`.claude/agents/devops.md:181`**, iş listesi: "Kapı kaydı, Kapsam, Backend (3 parça), Backend denetimi, Belge testleri,
Ayrı servisler, Güvenlik taraması, Ön yüz, Ön yüz testleri (2 parça), Altyapı, CI sonucu".

### ADR-103 ek 1 (A1 metni, harfiyen; sürüm 4)

Madde 3 "Belge testleri" satırı şöyle olur:

>    - Belge testleri: `backend/tests/test_agent_docs.py`, `backend/tests/test_modules.py`,
>      `backend/tests/test_update_plan.py`, `backend/tests/test_tl_approval_check.py`, `backend/tests/test_ci_parts.py`
>      (ADR-103 metnini okuyan eşitlik testi; bu listeyi değiştiren belge PR'ında da koşar),
>      `backend/tests/test_english_code.py` (.claude altındaki dosya adlarını denetler; ek 1).

ADR-103'ün sonuna:

> **Ek 1 (2026-12-04, CIH sürüm 4; TL: "Evet, listeye ekle (Önerilen)").** Madde 3 belge testleri listesine
> `backend/tests/test_english_code.py` eklendi. Test `.claude` altındaki izlenen dosya adlarını denetler
> (`test_file_names_are_english`); plan onu "belge okumuyor" diye listeden çıkarmıştı ve belge PR'ında `.claude`'a
> eklenen Türkçe adlı dosya ancak `main` push'unda kırmızı verirdi (hat sonu incelemesi, ORTA). `ci_parts.py` ›
> `DOCS_TESTS` aynı değişiklikle güncellendi; eşitlik testi değişmedi. Aynı incelemeyle `test_ci_parts.py`, `ci.yml`
> backend matrix `part:` listesinin `sorted(PARTS)`'a eşit olduğunu da denetler (yeniden dengelemede parça sessizce
> düşmez).

### Doğrulama

`backend-gates` kapıları (ruff iki komut, hedefli pytest yukarıda; tam koşu teslim kapısından önce bir kez),
`python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına. Görsel doğrulama yok. Kabul ölçümü adım 3.

### İzleme

| İstek | Madde |
|---|---|
| "CI neden bu kadar uzun" | Bugün (ölçüldü), Neden |
| "her iş için bu kadar uzun sürmesi normal değil" | Ne değişir 1–4, TL kararları, kabul ölçütü |
| "ikisini ayrı ayrı planlayıp yapalım" | Kapsam dışı: güvenlik taraması ayrı plan |

### Şart → madde (sürüm 1 kaydı)

| Şart | Madde |
|---|---|
| 1 — belge tanımı ve test listesi ADR-103'e harfiyen; değişikliği anayasa değişikliği | ADR-103 madde 3 (listeler + cümle), §9 cümlesi, adım 1 eşitlik testi (ikisi birden); `test_english_code.py` listeden çıktı |
| 2 — ADR-103 tam metin | ADR-103: kalemler 1–4, Reddedilenler (beş seçenek), Geri dönüş koşulu, ADR-101 / 102 ilişkisi |
| 3 — gerçek ağaç denetimi yalnızca `backend-check` | Tasarım › `backend-check`; adım 1 testi saf fonksiyonlar, sahte kimlik kümeleri |
| 4 — fark birleşme tabanıyla; boş / hata → tam koşu | Tasarım › `scope`; ADR-103 madde 3 |
| Öneri — tek kontrol adı | `result` "CI sonucu" işi (ucuz, eklendi); ADR-103 madde 4 |
| Not — sabit 4165 yerine aynı commit'in tam sayısı | Kabul ölçütü 3. madde |
| Not — `$X` yazımı (`gate_steps`) | Tasarım › Kapı adımı yazımı |
| 2. tur (`docs/denetim/2026-12-04-cih-tasarim-2.md`) bulgu 1 — eşitlik testi belge PR'ında koşmuyordu | ADR-103 madde 3 "Belge testleri"ne `backend/tests/test_ci_parts.py`; Tasarım › `DOCS_TESTS`; adım 1 eşitlik testi |
| Hat sonu inceleme (reviewer) ORTA — belge PR'ında `test_english_code.py` koşmuyor | TL "Evet, listeye ekle (Önerilen)": A1 (ADR-103 madde 3 + ek 1), adım 4 `DOCS_TESTS`; Bugün (ölçüldü) yanlış cümle düzeltildi; etki haritası satırı |
| Hat sonu inceleme ORTA — matrix `part:` ile `PARTS` eşitliği denetlenmiyor | TL "Evet, ekle (Önerilen)": adım 4 YAML eşitlik testi |
| Hat sonu inceleme DÜŞÜK — `scope` hata yolunun testi yok | Adım 4: var olmayan SHA → `docs_only=false` testi |
| Öneri — belge okuyan yeni testi otomatik yakalama | Eklenmedi (TL isteğini aşar, ADR-102 madde 5); risk satırı ve ADR-103 geri dönüş koşulu |

### Sürüm geçmişi

- Sürüm 1 (2026-12-04, ee595c44): ilk taslak; TL K1–K3 önerileri onayladı.
- Sürüm 2 (2026-12-04): tasarım kaydının dört şartı; ADR-103 tam metin, eşitlik testi, `result` işi, kabul ölçütü
  aynı commit'in tam sayısıyla.
- Sürüm 3 (2026-12-04): 2. tur bulgu 1; ADR-103 madde 3 belge testlerine `backend/tests/test_ci_parts.py` eklendi.
- Sürüm 4 (2026-12-04): hat sonu incelemesi; ADR-103 ek 1 (`test_english_code.py` belge testlerine), matrix `part:` ↔
  `PARTS` eşitlik testi, `scope` hata yolu testi; A1 ve adım 4.
