# TDK — Trailer denetimi alt dizinden de aynı sonucu verir (`tl_approval.py` yol kökü)

**Durum: sürüm 1 (2026-12-22); TL onayı 2026-12-22 "Approved".**

## Sayfa 1 — TL için

- **İstek (2026-12-22, TSB işinden):** `tl_approval.py origin/main HEAD` `backend/`'den koşunca kaydı bulamıyor ("kayıt bu commit'te yok"); SubagentStop hook'u alt ajanın çalışma dizininden çağırdığı için doğru commit'leri engelliyor. Betik hangi dizinden koşarsa koşsun aynı sonucu vermeli; bunun testi olmalı.
- **Kök neden (ölçüldü):** betik iki yerde git yol belirtecini (`-- <yol>`) depo köküne göre yazıp cwd'ye bırakıyor; git yol belirtecini cwd'ye göre çözer. `backend/`'den `docs/denetim/x.md` → `backend/docs/denetim/x.md` olur.
  1. `_versions`: `git log … -- <kayıt>` boş döner → **yanlış kırmızı** "kayıt bu commit'te yok".
  2. `_plan_problem`: `git diff --quiet <plan-sha> <commit> -- <plan>` hep "değişmedi" der → plan sonradan değişse bile **karar düşmez (yanlış yeşil)**. Kırmızı olan 1. hata, sessiz olan 2. hata; ikisi aynı kök.
  - `git show <sha>:<yol>` ve `:<yol>` köke göredir (git kuralı), sorun yok. `--pending`'e verilen kullanıcı yolları `git commit -- <yol>` gibi cwd'ye göredir ve öyle kalmalı.
- **Ölçüm:** `origin/main~30..origin/main` kökten 130 commit / 0 sorun; `backend/`'den 130 / 70 sorun.
- **Kabul 1:** aynı aralık ve aynı `--pending` ileti / yollarla kökten ve alt dizinden çıkış kodu ve bulgular aynı.
- **Kabul 2:** alt dizinden koşuda plan sonradan değişince karar yine düşer (yanlış yeşil kapanır).
- **Kabul 3:** testler bugünkü kodda kırmızı, düzeltmeyle yeşil.
- **Riskli alanlar:** yok (güvenlik, kiracı, veri, göç, sözleşme, dış API, kalite veto alanı değmez). Değişen yalnız kapı denetiminin doğruluğu; hook kodu değişmez.
- **Kapsam dışı:** `agent_hooks.py` (betiği doğru cwd'de çağırıyor; sorun betikte) · `diff.relative` gibi kullanıcı git ayarlarına karşı sertleştirme · eski commit'lerin yeniden denetimi.
- **TL sorusu:** yok.
- **Adım → sahip:** 1 devops (betik + test) · 2 yönetici (teslim kapısı) · 3 TL (push).
- **Risk:** düşük; iki satır yol belirteci.

## Teknik ek

### Hazır çözüm notu (§6)

| İhtiyaç | Seçenekler | Karar |
|---|---|---|
| Kök göreli yol belirteci | (a) git'in `:(top)` yol büyüsü; (b) bütün `_git*` çağrılarına `cwd=<kök>`; (c) betik başında `os.chdir(kök)` | (a). Git'in kendi mekanizması; `agent_hooks.py` `-a` yolunda zaten `:(top)` kullanıyor (tek desen). (b) / (c) `--pending`'in cwd göreli kullanıcı yollarını bozar. |

Yama şüphesi (§1.1): yok; kök nedenin düzeltmesi, dal ya da istisna yok.

### Değişiklik

- `.github/scripts/tl_approval.py`: `_versions` → `git log … -- :(top)<kayıt>`; `_plan_problem` → `git diff --quiet … -- :(top)<plan>`. Modül belgesine bir cümle: denetim yolları depo köküne göredir, `--pending` yolları cwd'ye.
- Etki haritası (§10, ADR-102): davranış yalnız alt dizinden koşuda değişir; tüketiciler `ci.yml` (kökten koşar, değişmez), `agent_hooks.py` SubagentStop ve commit denetimi (düzelir), `backend/tests/test_tl_approval_check.py`, `test_agent_hooks.py` (değişmez, koşulur). Belge: `docs/denetim/README.md` / ANAYASA §10 betiğin cwd'sinden söz etmiyor (değişmez). `worktree-pyright-and-hook-cwd` notundaki tuzak kapanır.

### Adımlar

1. **devops** — betik değişikliği ve `backend/tests/test_tl_approval_check.py` testleri:
   - `main` alt dizinden (`monkeypatch.chdir(path/"backend")`): kabul edilen kayıt 0 sorun, kökle aynı çıktı (Kabul 1, 3);
   - alt dizinden plan sonradan değişince karar düşer (Kabul 2);
   - `--pending` alt dizinden: kayıt ve plan bulunur; cwd göreli kullanıcı yolu (`a.py` ← `backend/a.py`) yine commit'e girer.
   - Hedefli: `uv run pytest -q tests/test_tl_approval_check.py tests/test_agent_hooks.py`; ruff backend; elle `backend/`'den `python3 ../.github/scripts/tl_approval.py origin/main~30 origin/main` → 0 sorun.
2. **Yönetici** — teslim kapısı: reviewer + auditor; tam koşu bir kez.
3. **TL** — push.

### İzleme

| İstek | Madde |
|---|---|
| kök nedeni bul | Sayfa 1 › Kök neden |
| hangi dizinden koşarsa aynı sonuç | Kabul 1, 2; adım 1 |
| bunun testi | Kabul 3; adım 1 testleri |
