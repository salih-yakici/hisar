# TDK2 — `Pending.root` zorunlu; trailer denetimi git ortamına karşı sertleşir

**Durum: sürüm 1 (2026-12-22); TL onayı 2026-12-22 "Onay, (1)+(2) (Recommended)".** Dal `claude/tdk2-pending-root`, TDK dalının (`802512f9`) üstünde;
TDK main'e girmeden bu dal main'e girmez.

## Sayfa 1 — TL için

- **İstek (2026-12-22, TDK takibi, `docs/denetim/2026-12-22-tdk.md` §4–§5):** (1) `Pending.root`'un cwd varsayılanı
  kalksın, alan zorunlu olsun (reviewer DÜŞÜK, §4.2.5). (2) `GIT_LITERAL_PATHSPECS=1` ve `diff.relative=true`
  durumlarına karşı sertleştirme gerekli mi, gerekirse nasıl: öneri bu planda.
- **(1):** tek kurucu `pending_main` `root=`'u zaten veriyor; davranış değişmez. Varsayılansız alan varsayılanlı
  `worktree`'den önce gelir.
- **(2) Ölçüm (git 2.51, deneme deposu, `backend/`'den):**
  - `GIT_LITERAL_PATHSPECS=1`: `:(top)docs/x.md` düz metin sayılır, `git log` boş döner. `_versions` → **yanlış
    kırmızı** "kayıt bu commit'te yok"; `_plan_problem`'in `diff --quiet` → plan değişse de **yanlış yeşil**.
  - `diff.relative=true`: `diff --quiet A B -- :(top)<plan>` plan değişmişken 0 döner (**yanlış yeşil**);
    `diff --name-only` / `--cached` yalnızca cwd altını göreli verir (`--pending` dosya listesi eksik;
    `agent_hooks.py` `-a` yolu yanlış `:(top)` yolu kurar). `diff-tree` (plumbing) etkilenmez.
  - İki durum da git'in kendi bayraklarıyla kapanır: `git --no-literal-pathspecs` ortamı ezer; `-c diff.relative=false`
    kullanıcı ayarını ezer. İkisi de ölçüldü.
- **Öneri: sertleştir.** Yanlış yeşil kapı denetiminde sessiz hatadır; CI temiz ortamda kökten koştuğu için son bekçi
  sağlam, ama yerel hook'lar (commit denetimi, SubagentStop) yanlış karar verir. Maliyet: iki dosyada git çağrısının
  tek noktadaki öneki + testler.
- **Kabul 1:** `Pending` `root`'suz kurulamaz; mevcut testler değişmeden yeşil.
- **Kabul 2:** `GIT_LITERAL_PATHSPECS=1` ortamında ve `diff.relative=true` ayarıyla alt dizinden `main` ve `--pending`
  kökten temiz ortamdaki koşuyla aynı sonucu verir; plan sonradan değişince karar yine düşer.
- **Kabul 3:** `agent_hooks.py` `git commit -a` denetimi `diff.relative=true` ile alt dizinden doğru (kök göreli) yolları
  verir.
- **Kabul 4:** yeni testler bugünkü kodda kırmızı, düzeltmeyle yeşil.
- **Riskli alanlar:** yok (güvenlik, kiracı, veri, göç, sözleşme, dış API, kalite veto alanı değmez). Değişen yalnız kapı
  denetiminin doğruluğu.
- **Kapsam dışı:** diğer pathspec ortamları (`GIT_GLOB_PATHSPECS`, `GIT_NOGLOB_PATHSPECS`, `GIT_ICASE_PATHSPECS`: `:(top)`
  büyüsünü bozmaz, ölçülmedi) · `ci.yml` (temiz ortam, kökten) · eski commit'lerin yeniden denetimi.
- **TL sorusu:** (2) sertleştirilsin mi? Öneri: evet, aşağıdaki biçimde. Hayır dersen plan yalnız (1) ve sertleştirme
  maddesi kapsam dışına yazılır.
- **Adım → sahip:** 1 devops (betik + hook + test) · 2 yönetici (teslim kapısı) · 3 TL (push).
- **Risk:** düşük.

## Teknik ek

### Hazır çözüm notu (§6)

| İhtiyaç | Seçenekler | Karar |
|---|---|---|
| Pathspec büyüsü ortamdan bağımsız | (a) `git --no-literal-pathspecs` (git'in genel bayrağı); (b) `env`'den `GIT_LITERAL_PATHSPECS`'i silmek; (c) `:(top)` yerine `cwd=<kök>` | (a). Git'in kendi mekanizması, ortamı açıkça ezer; (b) aynı işi kendi kodumuzla yapar; (c) TDK'da `--pending` cwd göreli yolları bozduğu için reddedildi. |
| `diff` çıktısı kök göreli | (a) `git -c diff.relative=false` (tek önek, bütün çağrılar); (b) her `diff` çağrısına `--no-relative` | (a). Tek noktada; yeni `diff` çağrısı da kendiliğinden korunur. |

Yama şüphesi (§1.1): yok; özel durum dalı yok, git'in kendi bayrakları tek önekte.

### Değişiklik

- `.github/scripts/tl_approval.py`:
  - `Pending`: `root: Path` zorunlu (`files`, `root`, `worktree` sırası); `field` içe aktarımı kalkar.
  - `GIT = ("git", "--no-literal-pathspecs", "-c", "diff.relative=false")` sabiti; `_git`, `_git_ok`, `_succeeds`
    `["git", …]` yerine `[*GIT, …]`. Modül belgesine bir cümle: git çağrıları pathspec ortamından ve `diff.relative`
    ayarından bağımsızdır.
  - Not: `--pending` kullanıcı yolları da `--no-literal-pathspecs` ile glob olarak çözülür; `git commit` literal
    ortamda düz metin sayar. Fark yalnız adında glob karakteri olan yolda; kapsam dışı, raporda yazılır.
- `.github/scripts/agent_hooks.py`: `_git_lines` aynı öneki kullanır (`-a` yolundaki `diff --name-only`); betiği
  alt süreçle çağırdığı için `tl_approval.py`'ye ortam aynen geçer, o taraf betikte kapanır. Diğer git çağrıları
  (`rev-parse --show-toplevel`, `config --get pull.rebase`) pathspec / diff kullanmaz, değişmez.
- Etki haritası (§10, ADR-102): ad taşınmaz / silinmez. Davranış yalnız bu ortam / ayarda değişir. Tüketiciler:
  `ci.yml:30` (değişmez), `agent_hooks.py` (commit denetimi, SubagentStop; düzelir), `ci_parts.py` ve
  `test_agent_docs.py` (betiğe başvurur, değişmez), `test_tl_approval_check.py`, `test_agent_hooks.py` (yeni testler).
  Belge: `docs/denetim/README.md` / ANAYASA §10 değişmez.

### Adımlar

1. **devops** — betik, hook ve testler:
   - `test_tl_approval_check.py`: `GIT_LITERAL_PATHSPECS=1` (`monkeypatch.setenv`) ve ayrı testte
     `git config diff.relative true` ile, `backend/`'den: `main` kabul edilen kayıtta 0 sorun ve kökle aynı çıktı; plan
     sonradan değişince karar düşer; `--pending` kök dışı plan / kayıt değişikliğini görür (Kabul 2). `Pending`'in
     `root`'suz kurulamadığı (`TypeError`) testi (Kabul 1).
   - `test_agent_hooks.py`: `diff.relative=true` ile alt dizinden `git commit -a` denetimi kök dışı dosyayı kök göreli
     yolla görür (Kabul 3).
   - Kırmızı kanıtı (Kabul 4) commit iletisinde. Hedefli: `uv run pytest -q tests/test_tl_approval_check.py
     tests/test_agent_hooks.py tests/test_agent_docs.py`; ruff backend ve `../evals ../infra ../.github/scripts`; elle
     `backend/`'den `GIT_LITERAL_PATHSPECS=1 python3 ../.github/scripts/tl_approval.py origin/main~30 origin/main` →
     kökten koşuyla aynı.
2. **Yönetici** — teslim kapısı: reviewer + auditor; tam koşu bir kez.
3. **TL** — push.

### İzleme

| İstek | Madde |
|---|---|
| `Pending.root` zorunlu | Sayfa 1 › (1); Kabul 1 |
| sertleştirme gerekli mi, nasıl | Sayfa 1 › (2) Ölçüm, Öneri, TL sorusu; Hazır çözüm notu |
| testler `test_tl_approval_check.py`'de | Adım 1; Kabul 4 |
