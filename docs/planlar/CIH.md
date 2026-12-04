# CIH — CI hızı: backend testleri paralel parçalarda, yalnızca belge değişen PR'da hafif koşu

**Durum: sürüm 1 (2026-12-04).** TL onayı: 2026-12-04 — K1 "Evet, atlansın (Önerilen)" / K2 "Actions'ın kendi iş koşulu (Önerilen)" / K3 "Evet, iki parça (Önerilen)". Güvenlik taraması ayrı plan (bu planın kapsamı dışında).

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
2. Yalnızca belge değişen PR'da (plan, kayıt, ADR, anayasa, `.claude`) ağır testler koşmaz; belgeleri denetleyen
   testler (≈ 15 sn) ve kapı kaydı yine koşar. **`main`'e her push'ta tam takım koşar** (değişmez).

**Kapsam dışı:** güvenlik taraması (ayrı plan); test içeriği, eşik ya da kapsam değişikliği; yeni kütüphane.

**TL soruları:**
- **K1 — Belge PR'ında ağır testler atlansın mı?** Öneri: evet; belge testleri ve kapı kaydı koşar, `main`'e push
  her zaman tam takım. Bunun için anayasa §9'daki "CI her zaman tam takımı koşar" cümlesi değişir (taslak teknik ekte).
  Alternatif: atlama yok, yalnızca bölme (belge PR'ı da ≈ 3 dk).
- **K2 — Atlama nasıl yapılsın?** Öneri: GitHub Actions'ın kendi iş koşuluyla (`needs` + `if`) ve küçük kendi
  betiğimizle (değişen dosya listesi `git diff`); atlanan iş "atlandı" görünür, GitHub bunu geçti sayar, ileride
  zorunlu kontrol açılırsa PR beklemede kalmaz. Alternatif a: iş akışı düzeyi `paths-ignore` (daha az satır, ama
  zorunlu kontrol açılırsa belge PR'ı sonsuza dek bekler; kapı kaydı ayrı dosyaya taşınmak zorunda). Alternatif b:
  `dorny/paths-filter` eylemi (yığında yok, yeni teknoloji; kazancı yok).
- **K3 — Ön yüz de bölünsün mü?** Öneri: evet; kurulu vitest'in kendi `--shard` seçeneğiyle iki test parçası, tür
  denetimi / lint ayrı iş (yeni kütüphane yok). Bölmezsek ön yüz 3 dk 57 sn ile tek başına 4 dk sınırında kalır.
  Alternatif: ön yüz değişmez, kabul ölçütü ≤ 4 dk 30 sn.

**Kabul ölçütü:**
- Kod değişen PR'da CI duvar süresi **≤ 4 dk** (bugün 7 dk 20 sn), ardışık üç koşuda.
- Yalnızca belge değişen PR'da **≤ 1 dk**.
- Toplanan backend testi bölmeden önce ve sonra **aynı: 4165** (45 canlı test hariç); bölüm denetimi her koşuda
  birleşim = tam liste, kesişim = boş.
- `main`'e push'ta tam takım (backend üç parça, ön yüz, servisler, altyapı, güvenlik) koşar.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| A0 | Anayasa §9 cümlesi + ADR-103 + `devops.md` iş listesi (yalnızca K1 evetse) | TL onaylı taslak, yönetici commit'ler |
| 1 | Bölüm ve kapsam betiği + birim testi | devops |
| 2 | `ci.yml` (parçalar, kapsam işi, belge işi, K3'e göre ön yüz) + docs/08 CI bölümü | devops |
| 3 | Ölçüm: PR'da bir kod, bir belge koşusu (push TL isteyince) | yönetici, TL |

**Risk:** yeni bir test ileride belge listesinde olmayan bir belgeyi okursa belge PR'ında koşmaz; `main`'e push'taki
tam takım bunu yakalar (geç ama sessiz değil). Her parça kendi Postgres konteynerini kurar (≈ 15 sn ek, ölçüme dahil).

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
- Belgeyi okuyan testler (`git grep` ile `backend/tests` ve `frontend/src` tarandı): `test_agent_docs.py` (`.claude/`,
  `docs/ANAYASA.md`, `ci.yml`), `test_modules.py` (`docs/ANAYASA.md`), `test_english_code.py` (`.claude`, `.github`),
  `test_update_plan.py` (`docs/16-uretim-gecisi.md`), `test_tl_approval_check.py` (kapı betiği); `docs/03` okuyanlar
  `test_code_standard.py`, `test_error_codes.py`, `frontend/src/lib/errors.test.ts`, `frontend/src/lib/rag-examples.test.ts`;
  `docs/demo/veri/` okuyan `tests/modules/studio/test_skill_fortios_summary.py`. İlk beşinin yerel süresi toplam 12,7 sn.
- `backend/tests/test_agent_docs.py::gate_steps` ci.yml'deki her kapı adımını (`pytest`, `vitest` …) gates skill'lerinde
  arar; `_normalize` `$` ile başlayan jetonları atar. `backend/tests/test_pip_audit_ignore.py` `jobs["security"]`'i okur.
- Postgres fikstürü oturum kapsamlı (`backend/tests/fixtures/db.py::pg`): her parça kendi konteynerini kurar.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Backend testini paralel koşmak | pytest-xdist, pytest-split (§8'de ve `backend/pyproject.toml`'da yok); GitHub Actions `strategy.matrix` (§8 "GitHub Actions" yürürlükte) | Matrix + pytest'in kendi yol / `--ignore` seçimi; yeni bağımlılık yok. xdist tek iş içinde de paralel koşardı ama oturum fikstürlerini (Postgres, DBOS) işçi başına ayırmak ister; TL isterse ayrı soru |
| Parçaların eksiksiz olduğunu doğrulamak | pytest-split (yok); pytest `--collect-only -q` (kurulu) | Kendi betiğimiz `--collect-only` çıktılarını karşılaştırır (≈ 40 satır); başka eşdeğer yok |
| Belge PR'ını tanımak | `on.pull_request.paths-ignore` (yerleşik, iş akışı düzeyi), `dorny/paths-filter` (yığında yok), iş çıktısı + `if` (yerleşik) | İş çıktısı + `if` (K2): atlanan iş "skipped", zorunlu kontrolü bekletmez; `paths-ignore` kapı kaydını da atlatır |
| Ön yüz testlerini bölmek (K3) | vitest `--shard <index>/<count>` (kurulu vitest 5.0.3: `node_modules/vitest/dist/chunks/*.js` › `shard: { description: "Test suite shard to execute in a format of <index>/<count>" }`; dosyaları parçalara vitest dağıtır) | vitest'in kendi seçeneği; ek denetim gerekmez |
| Kendi kodumuz (§6 madde 0) | `.github/scripts/tl_approval.py` (değişen dosya sınıflaması `needs_record`, `_typo_only`) | Belge tanımı farklı (alan belgesi `docs/03` testlerce okunur); paylaşılmaz, betik değişmez |

### Etki haritası (§10)

| Değişen ad | Tüketici | Sahip / adım |
|---|---|---|
| ci.yml `backend` işi → matrix (iş adı "Backend testleri (n/3)"), yeni işler `scope`, `backend-check`, `docs`, K3'te `frontend-test` | `test_agent_docs.py::gate_steps` (kapı adımları skill'de; yeni satırlar `$ARGS` ile yazılır, normalleşince `uv run --frozen pytest -q` / `npx vitest run` olur, skill değişmez); `test_pip_audit_ignore.py` (`security` iş kimliği değişmez); `docs/08-dagitim.md` › CI tablosu; `.claude/agents/devops.md:181` iş listesi | devops adım 2; `devops.md` A0 (TL) |
| Dal koruması kontrol adları | yok (koruma yok, ölçüldü) | — |
| `tl_approval.py`, "Kapı kaydı" işi | değişmez, çünkü `approval` işi her PR'da ve push'ta koşar, kod alanı sınıflaması aynı | — |
| §9 "CI her zaman tam takımı koşar" | `docs/ANAYASA.md` §9, `backend-gates` (komutlar aynı, değişmez) | A0 |

Arama: `git grep -n "ci.yml\|Backend testleri" -- . ':!docs/denetim' ':!docs/planlar'`.

### Tasarım

- **`.github/scripts/ci_parts.py`** (yeni, devops): tek kaynak.
  - `PARTS`: `1` = `tests/db`, `tests/modules` (87,0 sn); `2` = `tests/portal_api`, `tests/core`, `tests/agent_service`,
    `tests/conformance` (81,3 sn); `3` = `tests` eksi öteki parçaların yolları (`--ignore=`; kök dosyalar + `tests/contracts`
    + ileride eklenen her dizin; 97,7 sn). Tahmini CI parça süresi ≤ 3 dk 10 sn.
  - `args <n>` pytest argümanlarını basar; `check` tam ve parça `--collect-only -q` kimlik kümelerini karşılaştırır
    (eksik / fazla / iki parçada olan kimliği adıyla basar, çıkış 1); `scope <taban> <uç>` değişen dosyalar
    yalnızca belgeyse `docs_only=true` basar; `docs-tests` belge testi listesini basar.
  - Belge: `docs/**` (hariç `docs/03-api-sozlesmesi.md`, `docs/demo/**`: testlerce okunur, kod sayılır), `.claude/**`,
    `CLAUDE.md`, `README.md`. Belge testleri: `test_agent_docs.py`, `test_modules.py`, `test_english_code.py`,
    `test_update_plan.py`, `test_tl_approval_check.py`.
- **`ci.yml`:** `scope` işi (PR'da `scope "$BASE" "$HEAD"`, push'ta her zaman `false`; çıktı `docs_only`). Ağır işler
  (`backend` matrix, `backend-check`, `services`, `infra`, `frontend`, K3'te `frontend-test`) `needs: scope`,
  `if: needs.scope.outputs.docs_only != 'true'`. `docs` işi tersi koşulla (`fetch-depth: 0`, `uv sync`,
  `uv run --frozen pytest -q $DOCS`). `approval` ve `security` koşulsuz. `backend` matrix adımı:
  `ARGS=$(python3 ../.github/scripts/ci_parts.py args "$PART")` ardından `uv run --frozen pytest -q $ARGS`.
  `backend-check`: ruff (iki komut, `backend`'den taşınır) + `ci_parts.py check`. K3: `frontend` işi vitest'siz;
  `frontend-test` matrix `npx vitest run $SHARD` (`SHARD=--shard=n/2`).
- Yama değildir, çünkü: bölme ve atlama Actions'ın kendi mekanizması (matrix, `needs`, `if`) ve pytest / vitest'in kendi
  seçim seçenekleriyle; betik yalnızca seçimi tek yerde tutar ve eksiksizliği doğrular.

### Adımlar (adım başı commit)

- **A0 (yalnızca K1 evet; TL onaylı metin, yönetici):** `docs/ANAYASA.md` §9 cümlesi, `docs/adr/README.md` ADR-103,
  `.claude/agents/devops.md:181`. Taslak aşağıda. Adım 2'den önce.
- **Adım 1 — devops:** `.github/scripts/ci_parts.py`, `backend/tests/test_ci_parts.py` (testi değişikliği yapan yazar).
  Test: saf fonksiyonlar — eksik kimlik, iki parçada kimlik, iç içe yol kırmızı; belge sınıflaması (`docs/03`,
  `docs/demo/x`, `backend/x` → kod; `docs/planlar/X.md`, `.claude/x` → belge); gerçek ağaçta `check` yeşil (bir kez,
  ≈ 40 sn). Hedefli: `pytest -q tests/test_ci_parts.py tests/test_agent_docs.py`.
- **Adım 2 — devops:** `.github/workflows/ci.yml`, `docs/08-dagitim.md` › Sürekli tümleştirme (CI) tablosu. Test:
  `pytest -q tests/test_agent_docs.py tests/test_pip_audit_ignore.py tests/test_tl_approval_check.py
  tests/test_update_plan.py tests/test_ci_parts.py`; `python3 .github/scripts/ci_parts.py check` yerelde.
- **Adım 3 — ölçüm (TL push isteyince):** bir kod PR'ı ve bir belge PR'ında süreler `gh run view --json jobs` ile; parça
  sayıları toplamı 4165. Kabul ölçütünü karşılamazsa parça sınırı `PARTS`'ta yeniden dengelenir (A kararı, yeni ölçümle).

### Anayasa / ADR etkisi (K1 evetse; taslak)

- §9, "CI her zaman tam takımı koşar;" → "CI kod değişen her PR'da ve `main`'e her push'ta tam takımı koşar; yalnızca
  belge değişen PR'da belge testlerini ve kapı kaydını koşar (`.github/scripts/ci_parts.py`, ADR-103);"
- ADR-103 — CI kapsamı: backend takımı dizin listesiyle parçalara bölünür, eksiksizlik her koşuda denetlenir; belge
  tanımı ve belge testleri tek yerde (`ci_parts.py`); `main`'e push tam takım. Gerekçe: koşu 47291474255 ölçümü.
- `.claude/agents/devops.md:181` iş listesine "Kapsam, Backend (3 parça), Backend denetimi, Belge testleri" (K3'te
  "Ön yüz testleri (2 parça)").

### Doğrulama

`backend-gates` kapıları (ruff iki komut, hedefli pytest yukarıda; tam koşu teslim kapısından önce bir kez),
`python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına. Görsel doğrulama yok. Kabul ölçümü adım 3.

### İzleme

| İstek | Madde |
|---|---|
| "CI neden bu kadar uzun" | Bugün (ölçüldü), Neden |
| "her iş için bu kadar uzun sürmesi normal değil" | Ne değişir 1–2, K1–K3, kabul ölçütü |
| "ikisini ayrı ayrı planlayıp yapalım" | Kapsam dışı: güvenlik taraması ayrı plan |

### Sürüm geçmişi

- Sürüm 1 (2026-12-04): ilk taslak.
