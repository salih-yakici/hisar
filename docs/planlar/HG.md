# HG — Hızlı geliştirme: risk kademesi, niyet planı, önce dene, iş başına tek kayıt, ajan hook'ları

**Durum: sürüm 1 (2026-12-14), TL'ye sunuldu; TL onayı ve denetmen tasarım kapısı bekliyor.** Kademe: tam yol (CI kapı
betiği ve anayasa değişir). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

1. **TL isteği (aynen):** "ADR taslağı hazırla ayrıca standrt şeyler için hooks'ta kullanalım. Daha hızlı geliştirme istiyorum."
2. **Ne:** ADR-105 (taslak aşağıda) + standart denetimleri otomatik yapan Claude Code hook'ları. Hiçbir güvenlik, kiracı ya da değişmez kuralı gevşemez; yalnızca süreç değişir.
3. **Neden (ölçüm):** ADR-102'den sonraki 18 işin 9'u "en çok 2 tasarım turu" hedefini aştı: KS 7, GGI 7, BGD 6, KYR 5, Q4 5, CIH 5. Son 8 işte iş başına ortalama 19 kayıt dosyası var; her kod commit'ine yaklaşık 1 kayıt ya da plan commit'i düşüyor. Plan "sayfa 1" bölümleri 87–308 satır.
4. **Nereden geliyor:** Turların bir kısmı gerçek bulgu ve onlar kalıyor. Ötekiler başka nedenlerden çıkıyor: koşulmamış doğrulama (GGI 1., 7. tur), harfiyen yazılmış metin (CIH 2., 4.), kayıt yeri (GGI 6.), yeniden yazılan SHA (KS 3.) ve 10 gün bekleyen plan (GGI 5.).
5. **Önerilenler:** (a) hafif / tam risk kademesi; (b) plan yalnızca niyet, kabul ölçütü ve etki haritası; (c) altyapı işinde plandan önce bir kez gerçek denetim; (d) iş başına tek kayıt dosyası; (e) denetmen kaydın biçimine ya da yerine bulgu yazmaz; (f) kabul ölçütünü değiştirmeyen kod / test şartı teslimde doğrulanır.
6. **Hook'lar:** `infra/.env` okumasını, zorla push'u ve rebase'i engeller; eksik trailer'lı commit'i durdurur; düzenlenen dosyada ruff, prettier ve eslint çalıştırır; alt ajan bitince kapı kaydını denetler. Ölçülen süre çağrı başına 2,4 saniyenin altında.
7. **Kapsam dışı:** Kapılar kalkmaz, ŞARTLI UYGUN kod izni olmaz, CI değişmeden kalır (hook yalnızca erken uyarı verir). Sahiplik yollarının hook'la zorlanması bu planda yok.
8. **K1 — Kademeyi kim belirler?** Öneri: planner değişen yol listesinden önerir, denetmen tasarım kapısında doğrular; TL bir işi her zaman tam yola çıkarabilir. Alternatif: kademeyi her planda TL seçer.
9. **K2 — İş başına tek kayıt dosyası olsun mu?** Bunun için CI kapı betiği "yalnızca sona ekleme" denetimine geçer. Öneri: evet, eski kayıtlar da geçerli kalır. Alternatif: kararlar ayrı dosyalarda kalır, yalnızca yönetici kararları commit iletisine taşınır; CI değişmez.
10. **K3 — Hook ihlali engellesin mi?** Öneri: güvenlik ve geçmişle ilgili dört kural engellesin (`.env`, zorla push, rebase, eksik trailer); biçim denetimi yalnızca geri bildirim versin. Alternatif: hepsi yalnızca uyarı versin.
11. **Kabul ölçütü:** ADR-105 ve anayasa metinleri yürürlükte. Hook'lar deneme oturumunda altı kuralın her birini bir kırmızı, bir yeşil örnekle gösteriyor. Ardından gelen üç işte madde 13'teki hedefler ölçülüyor.
12. **Adım → sahip:** 1 `tl_approval.py` + test → devops · 2 hook betiği + test → devops · 3 ADR-105, anayasa, `.claude` ve `settings.json` → yönetici (TL commit'i) · 4 deneme oturumu → yönetici · 5 üç iş sonra ölçüm → yönetici.
13. **Hedefler (sonraki 3 iş):** hafif yolda 1, tam yolda en çok 2 tasarım turu; iş başına tek kayıt dosyası (bugün medyan 19); kayıt/plan commit'inin kod commit'ine oranı ≤ 0,5 (bugün medyan 1,0); sayfa 1 ≤ 15 satır; iş başına en çok 2 TL kararı kaydı.
14. **Risk:** Hafif yol, tam yol işini kaçırabilir; bunu denetmen doğrulaması ve teslim kapısı yakalar, geri dönüş koşulu ADR'de. Hook yanlış pozitif verebilir; bu durumda kural `settings.json`'dan kapatılır, CI yine bağlayıcıdır.
15. **Uyarı:** Tek kayıt dosyası ve `--pending` kipi CI betiğine dokunur, bu yüzden bu plan tam yoldadır.

## Teknik ek

### Bugün (ölçüldü)

Ölçüm betikleri depo dışında, oturumun geçici dizininde koşuldu (`scratchpad/olc.py`, `olc2.py`; commit edilmedi).
Yöntem: iş = commit başlığının ilk sözcüğü (`KYR`, `KYR:`); "kod" commit'i = `tl_approval.needs_record` doğru olan
(kod alanı ya da alan belgesi); "kayıt/plan" = yalnızca `docs/planlar/`, `docs/denetim/`; anayasa / ADR / `.claude`
ayrı sayıldı. Kayıt dosyası = `docs/denetim/` adındaki iş belirteci (büyük / küçük harf duyarsız; `ks` ≠ `ksd`).
Süre = işin ilk plan commit'inin yazar tarihi → son teslim kaydı commit'i. Plan sürüm 1'in commit'ten önceki taslak
ve TL bekleme süresi git'te görünmez; ölçülemedi.

**Son 8 iş (main 3e66e69b; GGI `claude/ggi` 875e8636):**

| İş | Tasarım turu | Teslim turu | Kayıt dosyası | Plan satırı (sayfa 1) | Plan sürüm commit'i | İlk plan → son teslim | Kod öncesi | Kayıt+plan : kod commit |
|---|---|---|---|---|---|---|---|---|
| KYR | 5 | 2 | 24 | 1393 (179) | 7 | 6,1 sa | 2,6 sa | 29 : 23 (1,26) |
| KSD2 | 2 | 1 | 6 | 607 (159) | 2 | 1,7 sa | 0,4 sa | 8 : 14 (0,57) |
| KSD | 3 | 3 | 16 | 489 (96) | 3 | 1,8 sa | 0,3 sa | 17 : 22 (0,77) |
| KS | 7 | 2 | 32 | 1466 (308) | 6 | 7,7 sa | 0,4 sa | 49 : 46 (1,07) |
| SAS | 1 | 2 | 5 | 380 (87) | 1 | 1,0 sa | 0,2 sa | 5 : 11 (0,45) |
| MH | 2 | 2 | 7 | 700 (167) | 2 | 1,8 sa | 0,5 sa | 11 : 12 (0,92) |
| Q4 | 5 | 2 | 23 | 527 (194) | 6 | 51 sa | 0,3 sa | 21 : 18 (1,17) |
| GGI | 7 | 1 (ŞARTLI) | 22 | 668 (111) | 7 | 10,1 gün, main'de değil | 0,5 sa | 27 : 13 (2,08) |
| **Medyan** | **4** | **2** | **19** | **614 (163)** | **4,5** | — | — | **1,0** |

GGI'de yöneticinin örnek ölçümü (25 : 14) ile bu tablo (27 : 13) arasındaki fark sınıflamadan gelir: bu tablo `GGI 5a`
anayasa commit'ini ayrı sayar, birleştirme commit'ini dışarıda bırakır ve `docs/` alan belgesine dokunan commit'i kod
sayar. Sonuç değişmez: kayıt ve plan commit'i kod commit'inin yaklaşık iki katı.

**ADR-102 hedefi (≤ 2 tasarım turu), 2026-12-04 00:46 (`89a632bd`) sonrası başlayan 18 iş:**

- Toplam 60 tasarım turu; ortalama 3,3, medyan 2,5.
- Hedefi tutan 9 iş: VS 1, MAY 1, SAS 1, AKS 1, DTS 1, MH 2, B1M 2, AKB 2, KSD2 2. Hepsi küçük ya da orta iş.
- Hedefi aşan 9 iş: KS 7, GGI 7, BGD 6, KYR 5, Q4 5, MY 5 (filelock dahil), CIH 5, GD 4, KSD 3. Hepsi büyük ya da
  altyapı / dış bileşen işi.
- Üçüncü turdan önce "böl / daralt / devam" sorusu soruldu, ama soru turu azaltmadı (GGI 5. tur: TL "devam").
- Kayıt dosyası türleri: 53 `yonetici-karar-*` ve 60 `tl-karar-*` dosyası var (bütün zamanlar). 2026-12-04'ten bu
  yana 189 kayıt dosyası yazıldı.

**Okunan tur nedenleri (kayıtların ÖZET satırı):**

| Tur | Neden | Bu planla |
|---|---|---|
| KS 1, KS 5, KYR 1, KYR 2, BGD 3 | Gerçek (C) bulgusu: güvenlik kapısı, yetki, kabulü bozan bellek kapsamı | kalır |
| KS 4, KS 7, KYR 4, KYR 5, BGD 2 | TL kararı ya da güvenlik danışmanı sonrası kapsam ekleme | kalır (kapsam) |
| GGI 1 | apt `Valid-Until`: derleme koşulsaydı plandan önce görülürdü | önce dene (madde 4) |
| GGI 7, GGI teslim | Tarayıcı denetimi plan boyunca hiç koşulmadı, teslimde SAPMA | önce dene (madde 4) |
| CIH 2, CIH 4 | Harfiyen ADR metni eşitlik testini kırdı | önce dene (madde 4) |
| GGI 5 | Plan 12-04'te yazıldı, 12-14'te yeniden ölçüldü (yeni CVE, yeni kapsam) | bayat plan (madde 5) |
| GGI 6 | Yalnızca kayıt yeri ("teslim kaydına ek satır" yasak) | tek kayıt + esasa bakar (madde 6, 7) |
| KS 3 | SHA yeniden yazıldı, aynı ağaç yeniden denetlendi | rebase hook'u (madde 10) |

**Kayıt ve CI (bugün):**

- `.github/scripts/tl_approval.py` (144 satır).
  - `_one_record`, kaydın eklendiği commit'ten sonra değişmediğini denetler:
    `len(git log commit -- path) != 1` → "karar düştü".
  - `DECISION` ve `PLAN_VERSION` dosyanın tamamında ilk eşleşmeyi okur.
  - `main(base, head)` yalnızca var olan commit aralığını denetler; commit'ten önce ileti denetleyen bir kip yok.
- `docs/denetim/README.md`: "ŞARTLI UYGUN'dan sonraki yeniden denetim yeni dosyadır … önceki dosya değiştirilmez".
- `.github/scripts/ci_parts.py`:
  - `DOCS_PATHS = ("docs/**", ".claude/**", "CLAUDE.md", "README.md")`: `.claude/` altındaki betik, belge PR'ında
    ruff'a ve backend testlerine girmez.
  - `DOCS_TESTS`, ADR-103 madde 3 ile harfiyen aynı (`backend/tests/test_ci_parts.py`).
- `.claude/settings.json` yok; `.claude/` altında `README.md`, `agents`, `skills`, `launch.json` var. Hook yok.
- Çalışma kopyalarında (`wt-hg`) `backend/.venv` ve `frontend/node_modules` yok. Ana kopyada ikisi de var.

**Hook komut süreleri** (ana kopya, ısınmış önbellek, `/usr/bin/time -p`):

| Komut | Süre |
|---|---|
| `uv run --frozen ruff check <tek dosya>` (backend) | 0,13 sn |
| `uv run --frozen ruff check --config pyproject.toml ../evals/<tek dosya>` | 0,02 sn |
| `npx prettier --check src/lib/format.ts` | 0,70 sn |
| `npx eslint <tek .ts / .tsx>` | 1,6–2,4 sn |
| `python3 .github/scripts/tl_approval.py origin/main HEAD` (0 commit / 41 commit) | 0,07 / 2,15 sn |
| `npx tsc -b --noEmit` | 16,0 sn: her durmada çok pahalı, hook'a girmez |

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Ajanın araç çağrısından önce / sonra otomatik denetim | Claude Code hooks (`.claude/settings.json` › `hooks`); git `pre-commit` / `commit-msg` kancası; pre-commit çerçevesi | **Claude Code hooks.** Ekip zaten Claude Code ile çalışıyor (ADR-098), bu yüzden yeni teknoloji yok. Git kancası ADR-093'te reddedildi ("yerelde atlanabilir"); hook da atlanabilir ama CI bağlayıcı kalır, hook yalnızca erken uyarı. pre-commit çerçevesi yığında yok (§8). |
| Commit öncesi trailer ve kayıt denetimi | `tl_approval.py` içindeki `problem()` / `record_problem()`; hook'ta yeni bir ayrıştırıcı | **Kendi kodumuz (§6 madde 0):** `tl_approval.py`'ye `--pending <ileti> [yol …]` kipi eklenir ve var olan `problem(message, files, "HEAD")` çağrılır. İkinci kopya yok. |
| Biçim / lint | CI komutları (`backend-gates`, `frontend-gates`) | Aynı araç, aynı yapılandırma, yalnızca değişen dosyada. Düzeltme kipi (`--fix`, `--write`) yok: hook başkasının dosyasına yazmaz. |
| İş başına tek kayıt | Bugünkü dosya başına karar; tek dosya + ekleme-yalnızca denetimi | K2: tek dosya. Gerekçe: KS'nin 32, KYR'nin 24 kayıt dosyası var ve yönetici kararlarının çoğu ayrı commit. Denetim gücü değişmez: önceki bölüm değişirse karar düşer. |
| Hook biçimi | Resmi belge "Claude Code › Hooks reference" (https://docs.claude.com/en/docs/claude-code/hooks) | Bu oturumda belge çekme aracı yoktu ve `claude` ikilisi kurulu değildi; aşağıdaki biçim bilinen belge sürümüne göre yazıldı ve **doğrulanmadı** olarak işaretli. Adım 2'de devops, adım 4'te yönetici belgeyle karşılaştırır. Fark çıkarsa yalnızca biçimdir (A). Engelleme anlamı değişirse (C). |

### Etki haritası (§10)

| Ad | Değişiklik | Tüketiciler (arama) | Güncelleyen |
|---|---|---|---|
| `tl_approval.py::_one_record` | Davranış: kayıt "değişmemiş" → "yalnızca sona eklenmiş"; karar dosyanın tamamından değil, plan SHA'sının son tasarım bölümünden okunur | `git grep -n "tl_approval" -- ':!docs/denetim' ':!docs/planlar'` → `.github/workflows/ci.yml` (approval işi), `backend/tests/test_tl_approval_check.py`, `backend/tests/test_agent_docs.py:57,586,615` (kapı aracı adı; değişmez, çünkü komut aynı), `.claude/skills/{team-workflow,backend-gates}`, `.claude/agents/auditor.md`, `docs/ANAYASA.md` §10, `docs/denetim/README.md` | ci.yml: değişmez, çünkü çağrı biçimi aynı; test: devops adım 1; anayasa / `.claude` / README metni: yönetici adım 3 |
| `tl_approval.py` CLI | Ekleme: `--pending` kipi | yok (yalnızca ekleme) | — |
| `ci_parts.py::DOCS_TESTS` | Ekleme: `backend/tests/test_agent_hooks.py` (test `.claude/settings.json`'u okur; CIH dersi) | `backend/tests/test_ci_parts.py` (ADR-103 metniyle eşitlik) | ADR-103 metni ve `DOCS_TESTS` aynı commit'te değişmelidir, yoksa eşitlik testi kırılır. Adım 2 `DOCS_TESTS`'e dokunmaz; ADR metni 3a'da, `DOCS_TESTS` hemen ardından 3b'de (CIH emsali, Adımlar › Sıra notları) |
| Kayıt adlandırma (`docs/denetim/README.md`) | Davranış: yeni işler `<tarih>-<iş>.md` | `tl_approval.py::RECORD_PATH` (`docs/denetim/[\w.-]+\.md`, ad biçimini zorlamaz; değişmez); `.claude/skills/team-workflow`, `.claude/agents/auditor.md` | yönetici adım 3 |
| Saklanan veri | Eski kayıtlar | Geçmiş değişmez. Eski tek kararlı dosyada bölüm başlığı yok, bütün dosya tek tasarım bölümü sayılır (bugünkü davranış) | — |

### Tasarım

**Modül:** modül kodu yok. `.github/scripts/` (devops), `.claude/` ve anayasa (TL), `docs/denetim/README.md` (yönetici).

**1. `tl_approval.py` (adım 1, devops).**
- (a) **Bölüm okuma.** Kayıt `^## ` başlıklarıyla bölümlere ayrılır.
  - Başlıksız eski dosya tek bölümdür ve tasarım bölümü sayılır (bugünkü davranış).
  - Tasarım bölümü `^## \d+\. Tasarım kapısı\b` başlıklıdır.
  - `Denetim: <kayıt> @ <sha>` için `PLAN SÜRÜMÜ` satırındaki ilk SHA'sı `sha` olan **son** tasarım bölümü okunur.
    Onun `KARAR:` satırı UYGUN olmalı (bugünkü `DECISION` düzenli ifadesi aynen kullanılır).
  - Teslim, inceleme, veto, TL ve yönetici bölümleri koda izin vermez, almaz da.
  - Denetmenin kendi hatası (§12) aynı SHA için yeni tasarım bölümü olarak gelir; son bölüm kazanır.
- (b) **Yalnızca sona ekleme.** Kaydı değiştiren her sonraki commit `c` için `git show c^:<kayıt>`, `git show c:<kayıt>`
  içeriğinin önekidir. Değilse "kayıt değişti; karar düştü". Eski dosyalar hiç değişmediği için bugünkü sonuç aynı kalır.
- (c) **`--pending <ileti-dosyası> [yol …]` kipi.**
  - Dosya listesi verilen yollardır; yoksa `git diff --cached --name-only` kullanılır.
  - Dönüş değeri `problem(message, files, "HEAD")`'dir.
  - Ek kural: dosya listesinde atıf yapılan plan varsa sorun bildirilir (plan değişirse karar düşer).
  - Kayıt HEAD'de olmalıdır. Aynı commit'te sona eklenen yönetici bölümü, HEAD'deki tasarım bölümünü değiştirmez.
- Test: `backend/tests/test_tl_approval_check.py`'deki gerçek git deposu deseni (`tmp_path`) kullanılır. Her kurala bir
  kırmızı, bir yeşil örnek: bölümlü dosyada son tasarım bölümü ŞARTLI; teslim bölümü ŞARTLI ama tasarım UYGUN (geçer);
  ortadaki bölüm değişti (düşer); eski tek kararlı dosya (bugünkü gibi); `--pending` ile eksik `TL onayı:`, eksik
  `Denetim:` ve plan dosyasını içeren commit.

**2. `.github/scripts/agent_hooks.py` (adım 2, devops; yalnızca standart kütüphane).** Kip başına tek giriş; stdin'den
hook JSON'u okur. Engellemede çıkış 2 ve stderr'de neden ile CI'daki komut; geri bildirimde çıkış 2 (PostToolUse
dosyayı geri almaz). Depo kökü, girdideki `cwd` alanından ya da komuttaki `cd <dizin> &&` / `git -C <dizin>`
önekinden `git rev-parse --show-toplevel` ile bulunur; bu sayede çalışma kopyasının kendi dosyası denetlenir.

| Kip | Olay / eşleştirici | Ne yapar | Komut (CI ile aynı) | Ölçülen süre |
|---|---|---|---|---|
| `pre-file` | PreToolUse `Read\|Grep\|Glob\|Edit\|Write` | Yol `.env` ya da `.env.*` ise (`.env.example`, `.env.gpu.example` hariç) engeller | — | < 0,1 sn |
| `pre-bash` (.env) | PreToolUse `Bash` | Komutta `.env` dosya yolu okuyan araç (`cat`, `less`, `head`, `tail`, `grep`, `rg`, `sed`, `awk`, `cp`) ya da `infra` üzerinde özyinelemeli `grep -r` / `rg` varsa engeller. Uyarıda `git grep` önerir (bellek dersi) | — | < 0,1 sn |
| `pre-bash` (geçmiş) | PreToolUse `Bash` | `git push` için `--force`, `-f`, `--force-with-lease` ya da `+<ref>` engellenir; `git rebase` engellenir (denetimli dalda Denetim SHA ataları kırılır, KS 3. tur). Uyarı: "main'e yetiştirme trailer'lı merge commit'le" | — | < 0,1 sn |
| `pre-bash` (commit) | PreToolUse `Bash` | `git commit` `-F <ileti>` olmadan gelirse engeller (`team-workflow`: `git commit -F <ileti> -- <yollar>`). Varsa `python3 .github/scripts/tl_approval.py --pending <ileti> <yollar>` koşar; sorun varsa engeller | `tl_approval.py` (tek kaynak) | ≈ 0,1–0,3 sn (tek commit; 41 commit 2,15 sn ölçüldü) |
| `post-edit` | PostToolUse `Edit\|Write\|MultiEdit` | `backend/**.py`: `cd backend && uv run --frozen ruff check <yol>`. `evals/`, `infra/` (voice-agent hariç): `cd backend && uv run --frozen ruff check --config pyproject.toml <yol>`. `infra/voice-agent/**`: `cd infra/voice-agent && uv run --frozen ruff check <yol>`. `infra/watermark/**`: `uv run --frozen --project ../voice-agent ruff check --config ../../backend/pyproject.toml <yol>`. `frontend/{src,e2e}/**.{ts,tsx}`: `npx --no-install prettier --check <yol> && npx --no-install eslint <yol>`. Ortam yoksa (`.venv` / `node_modules`) denetim atlanır ve bir satır uyarı verilir: hook kurulum yapmaz, paket indirmez | `backend-gates` / `frontend-gates` komutlarının tek dosya biçimi | ruff 0,02–0,13 sn; prettier 0,7 sn; eslint 1,6–2,4 sn |
| `subagent-stop` | SubagentStop | `python3 .github/scripts/tl_approval.py origin/main HEAD` sıfır dönmezse durmayı bir kez engeller ve nedeni ajana verir (`stop_hook_active` doğruysa engellemez; döngü yok). Kod alanında commit'lenmemiş değişiklik varsa uyarı verir, engellemez | `tl_approval.py` | 0,07–2,15 sn |

Önerilmeyen: Stop / SubagentStop'ta test, `tsc -b` ya da tam takım. `tsc -b` 16 sn sürüyor; hedefli test seçimi adıma
özgü ve görev özetindeki kapı satırında kalıyor. Hook'lar yalnızca bugün elle yapılan denetimleri koşar. Hiçbir kural
gevşemez, CI olduğu gibi kalır.

**`.claude/settings.json` önerisi** (adım 3, TL onaylı commit; biçim "doğrulanmadı" işaretli, bkz. Hazır çözüm notu):

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" pre-bash", "timeout": 30 }]
      },
      {
        "matcher": "Read|Grep|Glob|Edit|Write",
        "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" pre-file", "timeout": 5 }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" post-edit", "timeout": 60 }]
      }
    ],
    "SubagentStop": [
      {
        "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.github/scripts/agent_hooks.py\" subagent-stop", "timeout": 30 }]
      }
    ]
  }
}
```

Biçim varsayımları (adım 2'de belgeyle doğrulanacak):
- Olay → `[{matcher, hooks: [{type: "command", command, timeout}]}]`; `timeout` saniye cinsinden.
- stdin JSON'da `cwd`, `tool_name`, `tool_input` (`command`, `file_path`, `path`) ve Stop olaylarında
  `stop_hook_active` alanları var.
- Çıkış 2 engeller ve stderr modele gider.
- SubagentStop'ta `{"decision": "block", "reason": …}` durmayı engeller.
- `$CLAUDE_PROJECT_DIR` proje kökünü verir.
- Hook'lar alt ajan araç çağrılarında da çalışır.

Son madde ve `/private/tmp` çalışma kopyalarında hangi `settings.json`'un okunduğu adım 4'te ölçülür. Çalışma kopyası
oturumu kendi `settings.json`'unu okumuyorsa, hook ana kopyadaki betiği çağırır ve depo kökünü girdiden bulur (yukarıda).

**`backend/tests/test_agent_hooks.py` (adım 2, devops).** Her kip için stdin JSON → çıkış kodu, bir kırmızı ve bir yeşil
örnekle, gerçek git deposu `tmp_path`'te. Ayrıca `.claude/settings.json`'daki her `command` var olan bir kipe karşılık
gelir ve her kipin olayı tablodakiyle aynıdır. Test `.claude/settings.json`'u okuduğu için `DOCS_TESTS`'e girer (adım 3b).

**Yama değildir, çünkü** hook'lar Claude Code'un kendi mekanizması, betik var olan kapı betiğini çağırıyor. CI'daki
kapı aynen kalıyor; hiçbir denetim yerinden oynamıyor ya da atlatılmıyor.

### ADR-105 taslağı (harfiyen)

> Yürürlük: TL onaylı commit'le `docs/adr/README.md`'nin sonuna (ADR-104'ten sonra, `---` ayırıcısıyla) eklenir (adım 3).

```markdown
## ADR-105 — Hızlı geliştirme: risk kademesi, niyet planı, önce dene, iş başına tek kayıt, ajan hook'ları (HG, 2026-12-14)

**Durum:** taslak (TL isteği 2026-12-14: "ADR taslağı hazırla ayrıca standrt şeyler için hooks'ta kullanalım. Daha
hızlı geliştirme istiyorum."). Plan `docs/planlar/HG.md`.

**Bağlam.** ADR-102 hedefi plan başına en çok iki tasarım turuydu. 2026-12-04'ten sonra başlayan 18 işin 9'u bu
hedefi aştı (KS 7, GGI 7, BGD 6, KYR 5, Q4 5, MY 5, CIH 5, GD 4, KSD 3); aşanların hepsi büyük ya da altyapı işi,
tutanların hepsi küçük ya da orta iş. Son 8 işte iş başına kayıt dosyası medyanı 19 (KS 32, KYR 24), kayıt ve plan
commit'lerinin kod commit'lerine oranı medyanı 1,0 (GGI 2,08), plan "sayfa 1" bölümü 87–308 satır. Turların bir
kısmı gerçek bulgudur (KS 1 ve 5, KYR 1 ve 2, BGD 3) ve kalır. Bir kısmı ise süreçten çıktı: hiç koşulmamış doğrulama
(GGI 1 ve 7: apt `Valid-Until` ve tarayıcı denetimi plan boyunca hiç koşulmadı), harfiyen metnin testi kırması (CIH 2,
4), yalnızca kayıt yeri (GGI 6), yeniden yazılan SHA (KS 3), 10 gün bekleyen planın yeniden ölçülmesi (GGI 5). Ajanlar
standart denetimleri (ruff, prettier, eslint, trailer, `.env` yasağı, rebase yasağı) elle ve tutarsız koşuyor.

**Karar.**
1. **Risk kademesi.** Her plan bir kademe taşır.
   - **Tam yol:** değişiklik şunlardan birine dokunur: kiracı süzgeci / RLS / `hisar_app` rolü; yetki ve izin (`Perm`,
     `can`); dış yüzey (public-api-engineer onayı isteyen router, şema, hata kodu, HTTP durumu); veri modeli, göç ya da
     saklanan ad (DBOS satırı, checkpoint); `security` veto alanı (yazma aracı, yeni dış erişim, loglama, kimlik
     doğrulama); ajan katmanı davranışı (`modules/harness`, `apps/agent_service`, `catalog/` istem / skill / şablon);
     `ai-quality` veto alanı (set, eşik); kısıt gevşetme; yeni bağımlılık ya da §8 değişikliği; CI kapı mantığı;
     anayasa ya da kural kapsamı.
   - **Hafif yol:** geri kalan her şey. Örnekler: belge; tam yol ölçütüne girmeyen imaj ya da sürüm yükseltmesi; iç
     araç ya da betik; yalnızca test; davranışsız düzeltme ya da taşıma (§4.2.12).
   - **Kim belirler:** planner değişen yol listesinden önerir ve planın Durum satırına yazar. Denetmen tasarım
     kapısında doğrular; tam yol ölçütüne giren iş hafif yolda planlanmışsa bu (C) bulgusudur. TL bir işi her zaman
     tam yola çıkarabilir. Uygulamada tam yol alanına dokunmak gerekirse ADR-102 madde 2 (C) uygulanır.
   - **Hafif yolda:** plan sayfa 1'den (niyet, kabul ölçütü, risk), ölçümden (madde 4) ve etki haritasından oluşur;
     hedef tek tasarım turudur. İkinci tur gerekirse yönetici TL'ye "tam yola geç / daralt" sorar. Kod, hat sonu incelemesi (reviewer)
     ve teslim kapısı aynı anda çağrılır; ikisi de ayrı karardır (§11 bağımsızlık).
   - **İki yolda da** sıra aynıdır: plan → TL onayı → denetmen UYGUN → kod → teslim kapısı → TL onayıyla push (§10).
     "Bir satır dahil" ilkesi, veto, değişmezler (§7) ve kiracı izolasyonu değişmez.
2. **Niyet planı.**
   - Plan niyet, kabul ölçütü, kapsam (adım → sahip) ve etki haritasıdır. Sayfa 1 en çok 15 satırdır.
   - Plan uygulama ayrıntısını (iç ad, dosya içi yapı, kod ya da test metni) sabitlemez. Bunlar sahip ajanındır ve
     ADR-102 madde 2 (A) olarak teslimde raporlanır.
   - Harfiyen metin yalnızca TL'nin onayladığı anayasa, ADR, `.claude` ve kullanıcıya görünen metin için yazılır.
   - Bu maddeyle ADR-102 madde 2 (C)'deki "planın sabitlediği ad ve yol" kalemi "planın sabitlediği dış ya da
     saklanan ad ve yol" olarak daralır.
   - (C) listesinin geri kalanı aynen geçerlidir: amaç ve iş listesi, kabul ölçütü, kullanıcıya görünen davranış, dış
     yüzey, veri / göç / saklanan ad, güvenlik / kiracı / yetki, veto alanı, bağımlılık / §6 / yama, sahiplik, kural
     kapsamı, anayasa ve `.claude` metnindeki ad ve yol.
3. **Uygulama kararı genişler (ADR-102 madde 2'yi değiştirir).** (A) listesine şunlar eklenir:
   - kaydın yeri ve biçimi;
   - kabul ölçütü aynı kalırken doğrulama ya da ölçüm komutunun ayrıntısı (veto alanında eşik / set / ölçüm tabanı
     hariç);
   - teste ekleme (bugün (B)).
   (B)'de kullanıcıya görünen metin ve kabul ölçütünü değiştirmeyen ölçüm ayrıntısının veto alanındaki kısmı kalır.
4. **Önce dene.**
   - Altyapı, imaj, sürüm yükseltmesi ve dış bileşen (tarayıcı, model, dış API, LiteLLM, k8s) işinde planın kabul
     ölçütünü sınayan gerçek denetim ya da derleme plandan önce bir kez koşulur. Bu deneme oturumun geçici dizinindeki
     ayrı çalışma kopyasında yapılır, commit edilmez (§10 › Kanıt için deneme).
   - Çıktı planın "Bugün (ölçüldü)" bölümüne yazılır. Koşulamıyorsa nedeni ve hangi adımda koşulacağı yazılır;
     denetmen bunu tasarım kapısında arar.
   - Plan, sınayan bir testin ayrıştırdığı harfiyen metin taşıyorsa (ADR listesi, eşitlik testi) metin plandan önce o
     testten geçirilir.
5. **Bayat plan.** TL onayıyla uygulamanın başlaması arasında 3 günden çok geçmişse sahip ajan yazmadan önce iki şeyi
   güncel HEAD'de yeniden koşar: "Bugün (ölçüldü)" ve madde 4 denemesi. Sonuç kabul ölçütünü ya da kapsamı bozuyorsa
   (C), bozmuyorsa (A).
6. **İş başına tek kayıt.**
   - Her işin tek kayıt dosyası vardır: `docs/denetim/<ilk tarih>-<iş>.md`.
   - Her kapı kararı, TL kararı ve yönetici kararı bu dosyanın sonuna numaralı bir bölüm olarak eklenir:
     `## <n>. Tasarım kapısı`, `## <n>. Teslim kapısı`, `## <n>. İnceleme`, `## <n>. Veto (<rol>)`,
     `## <n>. TL kararı`, `## <n>. Yönetici kararı`.
   - Denetmen çıktısı bölümün içinde değiştirilmeden durur. Önceki bölümler değişmez; değişirse karar düşer.
   - `tl_approval.py` iki şeyi denetler: kayda yalnızca sona eklendiğini; `Denetim: <kayıt> @ <sha>` satırı için de
     o SHA'nın son tasarım bölümünün `KARAR: UYGUN` olduğunu.
   - Yönetici kararı bölümü, onu uygulayan commit'le aynı commit'te eklenebilir.
   - Eski kayıtlar geçerli kalır: bölümsüz dosya tek tasarım bölümüdür.
7. **Denetmen esasa bakar.** Kaydın biçimi ve yeri, plan metninin yazımı ve üslubu bulgu değildir; en çok öneridir.
   - Teslim notu ölçütü genişler. Bir şart yalnızca kod, test, belge ya da kayıt değişikliği istiyorsa ve planın kabul
     ölçütünü, kapsamını, test seviyesini ya da ADR-102 madde 2 (C) listesindeki bir konuyu değiştirmiyorsa karar
     `UYGUN` olur ve şart `TESLİM NOTLARI`'na girer; birden çok yolu olsa bile. Seçilen yol (A) olarak raporlanır,
     teslim kapısı her notu tek tek doğrular.
   - ŞARTLI UYGUN kod izni değildir (değişmedi).
8. **Ajan bağlamı.** Aynı sahibin ardışık adımları tek görev özetiyle tek ajan çağrısına verilir. Adım başı commit ve
   hedefli test değişmez.
9. **TL'ye soru.** Uygulama boyunca TL'ye yalnızca (B) ve (C) soruları gider; madde 3 (B) kümesini daraltır.
   Plan onayı, push ve sunucu işi TL'de kalır.
10. **Ajan hook'ları (Claude Code, `.claude/settings.json`).**
    - Betik `.github/scripts/agent_hooks.py`'dir. Hook'lar ajanların bugün elle yaptığı denetimleri CI ile aynı
      komutlarla otomatik koşar.
    - Engelleyenler: `infra/.env` ve `.env.*` okuma / tarama; `git push --force` ve türevleri; `git rebase`; `-F`
      dışı ya da `tl_approval.py --pending`'den geçmeyen `git commit`.
    - Geri bildirim verenler: düzenlenen `.py` dosyasında ruff; `.ts` / `.tsx` dosyasında prettier ve eslint.
    - Alt ajan bitişinde `tl_approval.py origin/main HEAD` koşar.
    - Hook kuralı gevşetmez; CI bağlayıcı kapı olarak kalır (ADR-093).
    - `.claude/settings.json` değişikliği anayasa değişikliği gibi işlem görür (§10 › Kapsam).
11. **Ölçüm.** Sonraki üç işte yönetici şunları ölçüp TL'ye tek tabloyla raporlar: tasarım ve teslim turu; plan →
    main süresi; kayıt+plan commit'inin kod commit'ine oranı; kayıt dosyası sayısı; sayfa 1 satırı; TL kararı sayısı.
    Hedefler: hafif yolda 1, tam yolda en çok 2 tasarım turu; iş başına 1 kayıt dosyası; oran ≤ 0,5; sayfa 1 ≤ 15
    satır; iş başına en çok 2 TL kararı kaydı.

**Gerekçe.** Kapı sayısı ve kapıların bağlayıcılığı değişmez. Değişen, kapıya ne zaman ve hangi girdiyle gelindiğidir:
doğrulama plandan önce yapılır, plan uygulama ayrıntısı taşımaz, kayıt tek dosyada toplanır. Tasarım kapısı bugün
kod incelemesinin işini planda yapıyor; bu karar ayrıntıyı teslim kapısına bırakır. Teslim kapısı (A) kararlarını
kayıttan ve commit iletisinden bulur (ADR-102). Gerçek (C) bulgusu (güvenlik, yetki, kabul) yine tasarımda yakalanır,
çünkü tam yol ölçütü bu alanları kapsar.

**Reddedilenler.**
- ŞARTLI UYGUN'u kod izni yapmak: ADR-102'de reddedildi, gerekçe aynı.
- Hafif yolda tasarım kapısını atlamak: §10 "bir satır dahil" ilkesini boşaltır.
- Kademeyi yalnızca TL'nin seçmesi: her plana bir TL sorusu ekler; denetmen doğrulaması aynı güvenceyi verir.
- Kayıtları yönetici özetiyle tek dosyada toplamak: denetmen metninin değiştirilmeden yazılması ilkesini bozar.
- Git `commit-msg` kancası: ADR-093'te reddedildi; Claude Code hook'u aynı erken uyarıyı verir ve ajan araç
  çağrısına bağlıdır.
- Stop ya da SubagentStop'ta test, `tsc -b` ya da tam takım: `tsc -b` 16 sn ölçüldü; hedefli test adıma özgüdür.
- Hook'un dosyayı düzeltmesi (`--fix`, `--write`): başka sahibin dosyasına yazabilir.

**Geri dönüş koşulu.**
- Sonraki üç işte hafif yoldaki bir iş teslimde, CI'da ya da sunucuda tam yol türünde bir kırık verirse o tür madde 1
  tam yol listesine eklenir (ek ile).
- Madde 7 kapsamındaki bir teslim notu teslimde karşılanmamış ya da (C) çıkarsa o not türü ŞARTLI UYGUN'a döner
  (ADR-102 › Geri dönüş).
- Tek kayıt dosyası bir karar düşmesini kaçırırsa (önceki bölümde değişiklik CI'dan geçerse) madde 6 geri alınır,
  dosya başına karara dönülür.
- Bir hook kuralı yanlış pozitifle işi engellerse o kural TL onaylı `settings.json` commit'iyle kapatılır; CI
  denetimi kalır.
- Üç işin sonunda madde 11 hedefleri tutmazsa TL kalan maddeleri değerlendirir.
```

### Eski → yeni (harfiyen; yürürlük adım 3)

**E1 — `docs/ANAYASA.md` §10 sıra bloğu, adım 2.**

Eski:
```text
2. Plan         (planner)   → sayfa 1 TL için (ne, neden, en çok 3 karar sorusu, kabul ölçütü, adım → sahip, risk);
                              teknik ek: modül(ler), sözleşme taslağı (docs/03, docs/02, contract.py), etki haritası
                              (§10), hazır çözüm notu (§6), yama şüphesi varsa "Yama değildir, çünkü …" (§1.1), test
                              planı (§9). docs/ altında (ADR-102).
```
Yeni:
```text
2. Plan         (planner)   → kademe (hafif / tam, ADR-105); sayfa 1 TL için en çok 15 satır (niyet, kabul ölçütü,
                              kapsam dışı, en çok 3 karar sorusu, adım → sahip, risk); teknik ek: ölçüm (altyapı ve
                              dış bileşen işinde plandan önce koşulan denetim ya da derleme), modül(ler), sözleşme
                              taslağı (docs/03, docs/02, contract.py), etki haritası (§10), hazır çözüm notu (§6), yama
                              şüphesi varsa "Yama değildir, çünkü …" (§1.1), test planı (§9). Plan uygulama ayrıntısını
                              (iç ad, dosya içi yapı, kod ya da test metni) sabitlemez. docs/ altında (ADR-102, ADR-105).
```

**E2 — §10 Kurallar, "Aşama = …" maddesinden sonra yeni madde.**

Eski: (yok)

Yeni:
```text
- **Risk kademesi (ADR-105 madde 1).** Kiracı süzgeci / RLS, yetki, dış yüzey, veri modeli / göç / saklanan ad,
  `security` ya da `ai-quality` veto alanı, ajan katmanı davranışı, kısıt gevşetme, bağımlılık / §8, CI kapı mantığı,
  anayasa ya da kural kapsamına dokunan iş tam yoldur; geri kalanı hafif yoldur. Planner önerir, denetmen tasarım
  kapısında doğrular, TL her zaman tam yola çıkarabilir. Hafif yolda plan sayfa 1, ölçüm ve etki haritasıdır, hedef
  tek tasarım turudur; hat sonu incelemesi ve teslim kapısı aynı anda çağrılır. Sıra ve kapılar iki yolda da aynıdır.
```

**E3 — §10 "Karar plan sürümüne bağlıdır." maddesinin son iki cümlesi.**

Eski:
```text
  girer, plan metni değişmez. Hedef plan başına en çok iki sürüm ve iki tasarım turudur. Üçüncü tur gerekirse yönetici
  TL'ye önce "böl / daralt / devam" sorar.
```
Yeni:
```text
  girer, plan metni değişmez. Hedef tam yolda plan başına en çok iki sürüm ve iki tasarım turu, hafif yolda tek
  turdur. Tam yolda üçüncü tur gerekirse yönetici TL'ye önce "böl / daralt / devam", hafif yolda ikinci tur gerekirse
  "tam yola geç / daralt" sorar. TL onayıyla uygulamanın başlaması arasında 3 günden çok geçmişse sahip ajan yazmadan
  önce "Bugün (ölçüldü)" ve ön denemeyi güncel HEAD'de yeniden koşar; sonuç kabul ölçütünü ya da kapsamı bozuyorsa
  (C), bozmuyorsa (A) (ADR-105 madde 5).
```

**E4 — §10 "ŞARTLI UYGUN kod izni değildir." maddesi, ikinci ve üçüncü cümle.**

Eski:
```text
  karşılandığını doğrulayıp UYGUN verir; ancak ondan sonra kod yazılır. Yalnızca ADR-102 madde 2 (A) / (B) türünde
  kalan bulgular için karar `UYGUN` olur ve kayıtta `TESLİM NOTLARI` yazılır (eksik test, belge ya da tablo satırı,
  gerekçe). Ölçüt: notun karşılanması tek yol bırakır; planın davranış, kabul ölçütü, test seviyesi ya da etki
  haritasının zorunlu tür cümlesini değiştirmez; değiştiriyorsa ŞARTLI UYGUN. Notları sahip ajan uygulamada karşılar,
  teslim kapısı her notu tek tek doğrular (ADR-102 madde 3).
```
Yeni:
```text
  karşılandığını doğrulayıp UYGUN verir; ancak ondan sonra kod yazılır. Yalnızca ADR-102 madde 2 (A) / (B) türünde
  kalan bulgular için karar `UYGUN` olur ve kayıtta `TESLİM NOTLARI` yazılır (eksik test, belge ya da tablo satırı,
  gerekçe). Ölçüt: not yalnızca kod, test, belge ya da kayıt değişikliği ister; planın kabul ölçütünü, kapsamını, test
  seviyesini, etki haritasının zorunlu tür cümlesini ya da ADR-102 madde 2 (C) listesindeki bir konuyu değiştirmez;
  birden çok yolu olabilir, seçilen yol (A) olarak raporlanır. Değiştiriyorsa ŞARTLI UYGUN. Notları sahip ajan
  uygulamada karşılar, teslim kapısı her notu tek tek doğrular (ADR-102 madde 3, ADR-105 madde 7).
```

**E5 — §10 "Kayıt:" maddesi.**

Eski:
```text
- **Kayıt:** her denetmen kararı `docs/denetim/` altına bir dosya olarak yazılır (adlandırma `docs/denetim/README.md`): plan sürümü (commit SHA'sı),
  karar, bulgular, şartların durumu. Denetmen dosya yazmadığı için kaydı yönetici (ana oturum), denetmen
  çıktısını **değiştirmeden** yazar ve commit'ler. Uygulama commit'i bu kayda atıf verir. Teslim kapısı kaydın varlığını ve
  kapsamın kayıtla aynı olduğunu denetler.
```
Yeni:
```text
- **Kayıt:** her işin `docs/denetim/` altında tek kayıt dosyası vardır (adlandırma `docs/denetim/README.md`, ADR-105
  madde 6). Her denetmen kararı (plan sürümü (commit SHA'sı), karar, bulgular, şartların durumu), TL kararı ve
  yönetici kararı bu dosyanın sonuna numaralı bölüm olarak eklenir; önceki bölümler değişmez, değişirse karar düşer
  (CI denetler). Denetmen dosya yazmadığı için kaydı yönetici (ana oturum), denetmen çıktısını **değiştirmeden** yazar
  ve commit'ler. Uygulama commit'i bu kayda atıf verir. Teslim kapısı kaydın varlığını ve kapsamın kayıtla aynı
  olduğunu denetler. ADR-105'ten önceki dosya başına kayıtlar geçerlidir.
```

**E6 — §10 Otomatik denetim maddesi, kayıt cümlesi.**

Eski:
```text
  değişmediğini (`git diff <sha> <commit> -- <plan>` boş) denetler; kayıt da eklendiği commit'ten beri değişmemiş
  olmalıdır (değiştiyse karar düşer; ŞARTLI UYGUN sonrası yeniden denetim yeni dosyadır). SHA, `PLAN SÜRÜMÜ`
  satırındaki ilk SHA'dır. Muaf: yalnızca anayasa / ADR / `CLAUDE.md` /
```
Yeni:
```text
  değişmediğini (`git diff <sha> <commit> -- <plan>` boş) denetler; kayda eklendiği commit'ten beri yalnızca sona
  eklenmiş olmalıdır (önceki bölüm değiştiyse karar düşer; ŞARTLI UYGUN sonrası yeniden denetim aynı dosyada yeni
  bölümdür). Karar, `PLAN SÜRÜMÜ` satırındaki ilk SHA'sı atıftaki SHA olan son tasarım kapısı bölümünden okunur;
  bölümsüz eski kayıt tek tasarım bölümüdür (ADR-105 madde 6). Commit'ten önce aynı denetim
  `tl_approval.py --pending <ileti> [yol …]` ile koşulur (ajan hook'u, ADR-105 madde 10). Muaf: yalnızca anayasa / ADR / `CLAUDE.md` /
```

**E7 — §10 "Kanıt için deneme:" maddesi.**

Eski:
```text
- **Kanıt için deneme:** bir yetenek iddiasını (§6) doğrulamak için depo dışında, oturumun geçici dizininde,
  commit edilmeyen ve depoya kopyalanmayan deneme yapılabilir. Deneme kodu üretim koduna taşınmaz; sonucu plana kanıt
  olarak yazılır.
```
Yeni:
```text
- **Kanıt için deneme:** bir yetenek iddiasını (§6) doğrulamak için depo dışında, oturumun geçici dizininde (ayrı
  çalışma kopyası dahil), commit edilmeyen ve depoya kopyalanmayan deneme yapılabilir. Deneme kodu üretim koduna
  taşınmaz; sonucu plana kanıt olarak yazılır. Altyapı, imaj, sürüm yükseltmesi ve dış bileşen işinde planın kabul
  ölçütünü sınayan denetim ya da derleme plandan önce bir kez koşulur; koşulamıyorsa nedeni ve koşulacağı adım planda
  yazılır (ADR-105 madde 4).
```

**E8 — §12 "Neye bakar:" paragrafının son satırı.**

Eski:
```text
planlanan amaçtan sapma, gereksiz karmaşıklık ve teknik borç.
```
Yeni:
```text
planlanan amaçtan sapma, gereksiz karmaşıklık ve teknik borç; planın kademesi (ADR-105 madde 1: tam yol ölçütüne
giren iş hafif yolda planlanmışsa (C)) ve altyapı işinde ön denemenin koşulup koşulmadığı. Kaydın biçimi ve yeri,
plan metninin yazımı ve üslubu bulgu değildir, en çok öneridir (ADR-105 madde 7).
```

**E9 — ADR-102 madde 2 ve ADR-103 madde 3 (işaret notu; metin değişmez, ADR-101 / ADR-102 emsali).**

- ADR-102 madde 2 (C), `docs/adr/README.md:5305` "- anayasa ya da `.claude` metninde geçen ad ve yol; planın
  sabitlediği ad ve yol." satırının sonuna eklenir: `[**ADR-105 madde 2 ile daraldı:** planın sabitlediği dış ya da
  saklanan ad ve yol.]`
- ADR-102 madde 2 (B), "`<tarih>-tl-karar-<plan>-<konu>.md` kaydına yazılır. Plan değişmez, tasarım kapısı
  tekrarlanmaz; teslim kapısı kaydı denetler." cümlesinin sonuna eklenir: `[**ADR-105 madde 3 ve 6 ile değişti:**
  teste ekleme ve veto alanı dışındaki ölçüm ayrıntısı (A)'dır; kayıt işin kayıt dosyasında bölümdür.]`
- ADR-102 madde 3, `docs/adr/README.md:5310` ile başlayan alt maddenin sonuna eklenir: `[**ADR-105 madde 7 ile
  genişledi:** "tek yol" şartı kalktı.]`
- ADR-102 madde 2 (A) kayıt kuralı, "`docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md` kaydıyla" geçen alt
  maddenin sonuna eklenir: `[**ADR-105 madde 6 ile değişti:** kayıt işin kayıt dosyasında bölümdür.]`
- ADR-103 madde 3 "Belge testleri" listesine `backend/tests/test_agent_hooks.py` (`.claude/settings.json`'u okur;
  ADR-105 madde 10) eklenir. Bu ADR-103 ek 2 olarak yazılır ve `ci_parts.py` › `DOCS_TESTS` ile aynı commit'e girer
  (adım 3b).

**E10 — `docs/denetim/README.md`.**

Eski:
```text
- Dosya adı: `<YYYY-MM-DD>-<aşama>-<tasarim|teslim>[-n].md`
```
Yeni:
```text
- Dosya adı: `<YYYY-MM-DD>-<iş>.md` (işin ilk kaydının tarihi; ADR-105 madde 6). Her karar dosyanın sonuna numaralı
  bölüm olarak eklenir: `## <n>. Tasarım kapısı — <tarih>`, `## <n>. Teslim kapısı — <tarih>`, `## <n>. İnceleme`,
  `## <n>. Veto (<rol>)`, `## <n>. TL kararı`, `## <n>. Yönetici kararı`. Önceki bölümler değişmez. ADR-105'ten
  önceki `<YYYY-MM-DD>-<aşama>-<tasarim|teslim>[-n].md` dosyaları geçerlidir.
```

Eski:
```text
- ŞARTLI UYGUN'dan sonraki yeniden denetim yeni dosyadır (`-2`, `-3`); önceki dosya değiştirilmez ve yeniden adlandırılmaz
  (CI kaydın değişmediğini yol geçmişiyle denetler).
```
Yeni:
```text
- ŞARTLI UYGUN'dan sonraki yeniden denetim aynı dosyada yeni bölümdür; önceki bölüm değiştirilmez, dosya yeniden
  adlandırılmaz (CI kayda yalnızca sona eklendiğini yol geçmişiyle denetler).
```

Eski:
```text
- TL kararı (tek seferlik istisna, vazgeçme, ADR-102 madde 2 (B) tek soru): `<tarih>-tl-karar-<plan>-<konu>.md` (TL'nin
  sözü aynen, kapsam). `TL istisnası:` bu kayda atıf verir (ADR-098 ek 5 madde 4).
```
Yeni:
```text
- TL kararı (tek seferlik istisna, vazgeçme, ADR-102 madde 2 (B) tek soru): işin kayıt dosyasında `## <n>. TL kararı`
  bölümü (TL'nin sözü aynen, kapsam). `TL istisnası:` bu kayda atıf verir (ADR-098 ek 5 madde 4).
```

Eski:
```text
- Yönetici uygulama kararı (ADR-102 madde 2 A; başka sahipli tüketici ya da plan metni farkı):
  `<tarih>-yonetici-karar-<plan>-<konu>.md` (konu, seçenekler, karar, gerekçe, madde 2 (C) dışında olduğunun
  gerekçesi); uygulayan commit `Yönetici kararı:` satırıyla atıf verir. Aynı sahibin kendi yolundaki tüketici kayıtsız,
  iletide `Tüketici:` satırıyla.
```
Yeni:
```text
- Yönetici uygulama kararı (ADR-102 madde 2 A, ADR-105 madde 3; başka sahipli tüketici ya da plan metni farkı): işin
  kayıt dosyasında `## <n>. Yönetici kararı` bölümü (konu, seçenekler, karar, gerekçe, madde 2 (C) dışında olduğunun
  gerekçesi); bölüm onu uygulayan commit'le aynı commit'te eklenebilir, commit `Yönetici kararı: <kayıt> § <n>`
  satırıyla atıf verir. Aynı sahibin kendi yolundaki tüketici kayıtsız, iletide `Tüketici:` satırıyla.
```

**E11 — `.claude/skills/team-workflow/SKILL.md`.**

Akış madde 2:

Eski:
```text
2. **Plan** — `planner` `docs/planlar/` altında yazar: sayfa 1 TL için (en çok 3 karar sorusu), teknik ek (modül,
   sözleşme, hazır çözüm notu §6, yama şüphesi §1.1, test planı §9, iş bölümü). **Dur:** TL'ye sunulur.
```
Yeni:
```text
2. **Plan** — `planner` `docs/planlar/` altında yazar: kademe (hafif / tam, ADR-105 madde 1), sayfa 1 TL için (en çok
   15 satır, en çok 3 karar sorusu), teknik ek (ön deneme ölçümü, modül, sözleşme, hazır çözüm notu §6, yama şüphesi
   §1.1, test planı §9, iş bölümü). Uygulama ayrıntısı planda sabitlenmez. **Dur:** TL'ye sunulur.
```

(A) kapsamına, "plan metniyle gerçekleşen arasındaki davranışsız fark." satırından sonra eklenir:

Eski: (yok)

Yeni:
```text
  - kaydın yeri ve biçimi; kabul ölçütü aynıyken doğrulama ya da ölçüm komutunun ayrıntısı (veto alanında eşik / set /
    ölçüm tabanı hariç); teste ekleme (ADR-105 madde 3).
```

(A) kayıt kuralı:

Eski:
```text
  - Başka sahipliyse ya da plan metni farkıysa karar `docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md`'ye
    yazılır, iletide `Yönetici kararı: docs/denetim/<kayıt>.md` bulunur ve iş o sahibin adımıdır.
```
Yeni:
```text
  - Başka sahipliyse ya da plan metni farkıysa karar işin kayıt dosyasına `## <n>. Yönetici kararı` bölümü olarak
    eklenir (uygulayan commit'le aynı commit'te olabilir), iletide `Yönetici kararı: docs/denetim/<kayıt>.md § <n>`
    bulunur ve iş o sahibin adımıdır.
```

(B) örnekleri:

Eski:
```text
- **(B) TL'ye tek soru, plan sürümü yok.** Örnek konular: kullanıcıya görünen metin; kabul ölçütünü ve veto alanındaki
  eşiği / seti değiştirmeyen ölçüm ayrıntısı; teste ekleme. Kayıt `<tarih>-tl-karar-<plan>-<konu>.md`.
```
Yeni:
```text
- **(B) TL'ye tek soru, plan sürümü yok.** Örnek konular: kullanıcıya görünen metin; veto alanında kabul ölçütünü ve
  eşiği / seti değiştirmeyen ölçüm ayrıntısı. Kayıt işin kayıt dosyasında `## <n>. TL kararı` bölümü.
```

(C) son kalemi:

Eski:
```text
  - anayasa / `.claude` metnindeki ad ve yol; planın sabitlediği ad ve yol.
```
Yeni:
```text
  - anayasa / `.claude` metnindeki ad ve yol; planın sabitlediği dış ya da saklanan ad ve yol (ADR-105 madde 2).
```

Kayıt ve trailer bölümü:

Eski:
```text
- **Yönetici kararı (ADR-102 madde 2 A):** başka sahipli tüketiciyi ya da plan metni farkını uygulayan commit'te
  `Yönetici kararı: docs/denetim/<kayıt>.md`; aynı sahibin kendi yolundaki uygulama tüketicisinde
```
Yeni:
```text
- **Yönetici kararı (ADR-102 madde 2 A):** başka sahipli tüketiciyi ya da plan metni farkını uygulayan commit'te
  `Yönetici kararı: docs/denetim/<kayıt>.md § <n>`; aynı sahibin kendi yolundaki uygulama tüketicisinde
```

Eski:
```text
- Commit'ten önce `python3 .github/scripts/tl_approval.py origin/main HEAD` **tek başına** koşulur, çıkış kodu okunur
  (`| tail` ile zincirlenmez).
```
Yeni:
```text
- Commit'ten önce `python3 .github/scripts/tl_approval.py origin/main HEAD` **tek başına** koşulur, çıkış kodu okunur
  (`| tail` ile zincirlenmez). Ajan hook'u (`.claude/settings.json`, ADR-105 madde 10) her `git commit -F` öncesinde
  `tl_approval.py --pending`'i, alt ajan bitişinde aralık denetimini kendisi koşar; `.env` okumasını, zorla push'u ve
  rebase'i engeller, düzenlenen dosyada ruff / prettier / eslint geri bildirimi verir. Hook CI'nin yerini tutmaz.
```

Görev özeti / yönetici paragrafına eklenir (Akış'tan sonraki "Yönetici (ana oturum):" paragrafının sonuna):

Eski: (yok)

Yeni:
```text
Aynı sahibin ardışık adımları tek görev özetiyle tek ajan çağrısına verilir; adım başı commit ve hedefli test
değişmez (ADR-105 madde 8).
```

**E12 — `.claude/agents/planner.md` › Plan iskeleti.**

Eski:
```text
## Sayfa 1 — TL için         TL isteği (aynen) · ne · neden (ölçümle) · kapsam dışı · kararlar (en çok 3, her biri
                             öneri + alternatif) · kabul ölçütü · adım → sahip tablosu · risk; teknik terim yok
```
Yeni:
```text
## Sayfa 1 — TL için         en çok 15 satır: kademe (hafif / tam, ADR-105 madde 1) · TL isteği (aynen) · niyet ·
                             neden (ölçümle) · kapsam dışı · kararlar (en çok 3, her biri öneri + alternatif) · kabul
                             ölçütü · adım → sahip · risk; teknik terim yok. Hafif yolda teknik ek yalnızca ölçüm ve
                             etki haritası
```

Eski:
```text
### Bugün (ölçüldü)         dosya / sembol / sayı
```
Yeni:
```text
### Bugün (ölçüldü)         dosya / sembol / sayı; altyapı ve dış bileşen işinde plandan önce koşulan denetim ya da
                             derlemenin çıktısı (ADR-105 madde 4); plan uygulama ayrıntısını sabitlemez (madde 2)
```

**E13 — `.claude/agents/auditor.md` › Karar (§10), UYGUN maddesi.**

Eski:
```text
  olarak yazılır (teslimde tek tek doğrularsın). Ölçüt: notun karşılanması tek yol bırakır; planın davranış, kabul
  ölçütü, test seviyesi ya da etki haritasının zorunlu tür cümlesini değiştirmez; değiştiriyorsa ŞARTLI UYGUN. (C) türü
  bulgu ŞARTLI UYGUN ya da UYGUN DEĞİL'dir; tür belirsizse (C).
```
Yeni:
```text
  olarak yazılır (teslimde tek tek doğrularsın). Ölçüt: not yalnızca kod, test, belge ya da kayıt değişikliği ister;
  planın kabul ölçütünü, kapsamını, test seviyesini, etki haritasının zorunlu tür cümlesini ya da ADR-102 madde 2 (C)
  listesindeki bir konuyu değiştirmez (birden çok yolu olabilir; ADR-105 madde 7); değiştiriyorsa ŞARTLI UYGUN. (C)
  türü bulgu ŞARTLI UYGUN ya da UYGUN DEĞİL'dir; tür belirsizse (C). Kaydın biçimi ve yeri, plan metninin yazımı bulgu
  değildir, en çok öneridir. Planın kademesini doğrularsın: tam yol ölçütüne giren iş hafif yolda ise (C).
```

`CLAUDE.md` değişmez, çünkü özetteki sıra ("plan → TL onayı → denetmen UYGUN → kod → teslim kapısı → TL onayıyla
commit") iki kademede de aynıdır.

### Adımlar (adım başı commit)

| Adım | Sahip | Dosyalar | Test (§9) | Belge |
|---|---|---|---|---|
| 1 | devops | `.github/scripts/tl_approval.py` (bölüm okuma, yalnızca sona ekleme, `--pending`) | `backend/tests/test_tl_approval_check.py`: kırmızı ve yeşil örnekler (Tasarım › 1); `python3 .github/scripts/tl_approval.py origin/main HEAD` bugünkü geçmişte 0 | betik docstring'i |
| 2 | devops | `.github/scripts/agent_hooks.py` (yeni); resmi hook belgesiyle biçim karşılaştırması rapora yazılır | `backend/tests/test_agent_hooks.py` (yeni): her kip için kırmızı ve yeşil; `settings.json` taslağı test fikstüründe (dosya adım 3'te gelir) | betik docstring'i |
| 3a | yönetici (TL onaylı commit; anayasa değişikliği incelemesi denetmende) | `docs/adr/README.md` (ADR-105 harfiyen; E9 işaret notları; ADR-103 ek 2), `docs/ANAYASA.md` (E1–E8), `docs/denetim/README.md` (E10), `.claude/skills/team-workflow/SKILL.md` (E11), `.claude/agents/planner.md` (E12), `.claude/agents/auditor.md` (E13), `.claude/settings.json` (öneri, adım 2 raporundaki biçim düzeltmesiyle) | `cd backend && uv run pytest -q tests/test_agent_docs.py tests/test_tl_approval_check.py tests/test_english_code.py` (`test_ci_parts.py` 3b'de yeşile döner) | — |
| 3b | devops | `.github/scripts/ci_parts.py` › `DOCS_TESTS` + `backend/tests/test_agent_hooks.py` `settings.json` okuması gerçek dosyaya bağlanır | `tests/test_ci_parts.py`, `tests/test_agent_hooks.py` | — |
| 4 | yönetici | Deneme oturumu (commit yok): altı kuralın her biri için kırmızı ve yeşil örnek; ana kopyada ve `/private/tmp` çalışma kopyasında alt ajanla; süreler | — | sonuç işin kayıt dosyasına bölüm olarak |
| 5 | yönetici | Sonraki üç iş sonunda ölçüm tablosu (ADR-105 madde 11) | — | TL'ye tek tablo |

Sıra notları:
- 3a'daki ADR-103 ek 2 metni ve 3b'deki `DOCS_TESTS` CIH emsaliyle sıralanır (ADR metni önce, `6ce112f0`
  devops commit'i hemen sonra). İki commit arasındaki tek yerel commit'te `test_ci_parts.py` eşitlik testi kırmızıdır;
  3b, 3a'dan hemen sonra gelir ve push ikisini birlikte taşır. Sahiplik istisnası gerekmez.
- Tek kayıt dosyası (madde 6) ancak adım 1 main'e girdikten sonra kullanılır. HG'nin kendi kayıtları bugünkü dosya
  başına biçimdedir.
- `.claude/settings.json` adım 2'den önce girmez; girerse hook'lar var olmayan betiği çağırır.

### Anayasa / ADR etkisi

ADR-105 (yeni). ANAYASA §10 (E1–E7) ve §12 (E8) değişir. ADR-102 madde 2 ve 3'e, ADR-103 madde 3'e işaret notu (E9);
ADR-103 ek 2. `.claude` (E11–E13 ve yeni `settings.json`) anayasa değişikliği gibi işlem görür. §7, §8, §11 değişmez:
yeni teknoloji yok, Claude Code ekip aracı (ADR-098). Roller ve veto aynı.

### Doğrulama

- Adım 1–3: `backend-gates` › kapı komutlarından `uv run --frozen ruff check .`, hedefli pytest (adım tablosu),
  `python3 .github/scripts/tl_approval.py origin/main HEAD` (tek başına, çıkış kodu).
- Adım 4: deneme oturumu. Altı kural kırmızı ve yeşil verir, hook süreleri tablodaki ölçümlerle karşılaştırılır,
  çalışma kopyası ve alt ajan davranışı yazılır.
- Teslim kapısı: aşama sonunda, push'tan önce. E2E yok.

### İzleme

| İstek | Madde |
|---|---|
| "ADR taslağı hazırla" | ADR-105 taslağı (harfiyen), E1–E13, adım 3a |
| "standrt şeyler için hooks'ta kullanalım" | Tasarım › 2, `settings.json` önerisi, ADR-105 madde 10, adım 1–4 |
| "Daha hızlı geliştirme istiyorum." | ADR-105 madde 1–9, ölçüm ve hedefler (madde 11), adım 5 |
| Yönetici: risk kademesi ve kim belirler | ADR-105 madde 1, K1 |
| Yönetici: niyet planı, yeni sürüm yalnızca kabul / kapsam | madde 2, 3 (güvenlik / dış yüzey / veri (C)'de kalır: karşı öneri) |
| Yönetici: önce dene | madde 4, E7 |
| Yönetici: tek kayıt dosyası, §10 › Kayıt ile çelişmesin | madde 6, E5, E6, E10, adım 1, K2 |
| Yönetici: denetmen esasa bakar | madde 7, E8, E13 |
| Yönetici: ŞARTLI UYGUN'da şart teslimde | madde 7 (karşı öneri: etiket UYGUN + teslim notu olur, ŞARTLI kod izni olmaz; `tl_approval.py` kararı aynen okur) |
| Yönetici: bayat plan, bağlam, TL soruları | madde 5, 8, 9 |
| Yönetici: ölçüm ve hedefler | Bugün (ölçüldü), madde 11, sayfa 1 madde 13 |

### Sürüm geçmişi

- Sürüm 1 (2026-12-14): ilk taslak.
