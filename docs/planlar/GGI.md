# GGI — Gecelik güvenlik taramasında kendi imajlarımızı yeşile çekmek

**Durum: sürüm 4 (2026-12-04). TL onayı (sürüm 4): 2026-12-04 — "Evet, sürüm 4 (Önerilen)".** Sürüm 4 yalnızca
adım 4c'nin iki kural metnini (security, `docs/denetim/2026-12-04-ggi-security-4c.md`) ve adım 6 / Sonraya notlarını
değiştirir. TL onayı (sürüm 3): 2026-12-04 — "Yeni alanı açma, kontrolü ayarla (Önerilen)" / "En çok 45 gün
(Önerilen)" / "Onayla (Önerilen)". TL onayı (sürüm 2): 2026-12-04 — "Evet, sürüm 2 (Önerilen)".
TL onayı (sürüm 1): 2026-12-04 — "Girmesin, ayrı plan (Önerilen)" / "Tarih sabitli güncelleme (Önerilen)" / "Evet,
bitiş tarihli (Önerilen)". Sürüm 2 @ 2b8d15c3 UYGUN (`docs/denetim/2026-12-04-ggi-tasarim-2.md`, 5aea5245);
sürüm 1 @ cb9182b0 ŞARTLI UYGUN (`docs/denetim/2026-12-04-ggi-tasarim.md`). Adım 4 commit'lendi (f9361eff); sürüm 3
adım 4 kodunu değiştirmez, yeni adımlar (4b, 4c) ve 5a paketini ekler. Üç kaydın şartları (§ "Şart → madde (sürüm 2
sonrası kayıtlar)") işlendi; denetmen tasarım kapısı (3. tur) ve 5a anayasa incelemesi (2. tur) bekliyor.

## Sayfa 1 — TL için

**TL isteği (2026-12-04):** gecelik güvenlik taraması kırmızısı için "ikisini ayrı ayrı planlayıp yapalım". Bu plan
güvenlik taramasıdır; CI hızı ayrı plandır.

**Ne:** Kendi derlediğimiz üç imaj (filigran, sandbox, sandbox tarayıcısı) gecelik taramada temiz çıksın:
1. Filigran ve sandbox imajlarında işletim sistemi paketleri derleme sırasında güncellenir. Debian'ın kendi
   tarih sabitleme yeteneği kullanılır: güncellemeler en az iki hafta önceki arşivden gelir, derleme tekrarlanabilir.
2. Sandbox'taki görüntü kütüphanesi (Pillow) arka uçta zaten kullandığımız sürüme çıkar (12.3 → 13.0). 29 bulgunun
   kaynağı bu; 10-28'de "sonra, ayrı kararla" denmişti, bu planın onayı o kararı da verir.
3. Tarayıcı imajı, en az iki haftalık bir üst sürüme geçer (Playwright MCP 0.0.83 → 0.0.86). Üretici altyapıyı
   Debian 12'den Ubuntu 24.04'e taşıdı; sunucuda tarayıcı denetimiyle doğrulanır. Bu imajda derleme sırasında
   güncelleme yapılmaz (Mac'te yerel derleme için Ubuntu'nun tarih sabitleme sunucusu yok); üreticinin tabanı
   olduğu gibi kullanılır.
4. Üç imajın sürüm numarası artar (filigran 2, sandbox 3, tarayıcı 2). Sunucuya geçiş sizin koşacağınız olağan
   güncellemeyle olur.

**Neden (ölçüldü):** Tarama 2026-11-24'te eklendiğinden beri hiç yeşil olmadı (son 10 koşu kırmızı). 2026-12-04
koşusunda kilit dosyaları temiz. Kendi imajlarımızda 83 yüksek / kritik bulgu var: filigran 4, sandbox 4 + 29
(Pillow), tarayıcı 21 + 25. Dış imajlarda 25 imajın 25'i bulgu veriyor. Kendi imajlarımızda kök neden şu: taban imaj
10-22 tarihli, Debian'ın 11-04 (apt), 11-07 (zlib) ve 11-24 (zstd) güvenlik düzeltmelerini içermiyor. Derlemede
güncelleme de yapılmıyor.

**Kapsam dışı:** CI hızı (ayrı plan). Dış imajlar (K1). Gece taranmayan kendi imajlarımız: arka uç, voice-agent,
portal, voxcpm, sandboxd. Arka uç ve voice-agent aynı tabanı taşıdığı için aynı dört işletim sistemi bulgusunu
büyük olasılıkla taşıyor. Bu ayrı bir karar olur, bu plana girmez.

**Kararlar (TL 2026-12-04: üçü de öneriyle kabul):**
- **K1 — Dış imajlar bu işe girsin mi?** Öneri: girmesin, ayrı plan olsun. 25 imajın her biri sürüm yükseltmesi
  istiyor. Bazıları büyük atlama: Langfuse 33 alt sürüm, ClickHouse yeni uzun destekli kol, Keycloak alt sürüm. Her
  birinde yayın notu okunur ve sunucuda sizin güncellemeniz gerekir. Bu planla gecelik işin "kendi imajlar" bölümü
  yeşile döner, "dış imajlar" bölümü kırmızı kalır, yani GitHub'ın hata e-postası sürer. Alternatif: tek planda
  hepsi. Plan uzar, tek bir sunucu güncellemesinde 25 imaj değişir.
- **K2 — İşletim sistemi paketleri nasıl güncellensin?** Öneri: derlemede, Debian'ın tarih sabitleme yeteneğiyle
  iki hafta önceki arşivden. Üç düzeltmenin üçü de 2026-12-09'da iki haftayı doldurur, uygulama o günden sonra
  yapılır. Taban imaj değişmez, arka uç ve voice-agent'a dokunulmaz. Alternatif: taban imajı Python 3.12.16'ya
  yükseltmek (12-12'de iki haftalık olur). Ölçtük: bu taban 11-23 tarihli, zstd düzeltmesini içermiyor, tek başına
  yeşil yapmaz. Üstelik "tek Python tabanı" kuralı gereği beş yer birlikte değişir (arka uç, voice-agent dahil).
- **K3 — Düzeltmesi henüz kurulamayan bulgu için bitiş tarihli istisna olsun mu?** Öneri: evet. pip-audit'te
  kullandığımız düzenin aynısı, Trivy'nin kendi istisna dosyasıyla: her satırda gerekçe ve bitiş tarihi zorunlu.
  Tarihi geçen satır kendiliğinden düşer, tarama yeniden kırmızıya döner. Bir test boş gerekçeyi ve geçmiş tarihi
  yakalar. Bugün dosya boş başlar; tarayıcının Node paketleri gibi bizim elimizde olmayan bulgular için gerekir.
  Alternatif: istisna olmasın, iş yukarı akış düzeltene dek kırmızı kalsın.

**Kabul ölçütü:** Daldan elle tetiklenen gecelik taramada "Kendi imajlarımız" işi yeşil. Sandbox denetimi
(`make sandbox-check`) ve tarayıcı denetimi (`make sandbox-browser-check`) yerelde temiz. Sunucuya güncelleme
sonrası iki denetim de temiz (açıksa). İstisna dosyasındaki her satırın gerekçesi ve bitiş tarihi var.

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Filigran imajı: güvenlik güncellemesi, sürüm 2 | devops (danışılan voice-engineer) |
| 2 | Sandbox imajı: güvenlik güncellemesi + Pillow 13, sürüm 3 | devops (veto security) |
| 3 | Sandbox servisinin varsayılan imaj adı → sürüm 3 | agent-engineer |
| 4 | Tarayıcı imajı: Playwright MCP 0.0.86 (taban olduğu gibi), sürüm 2 — **commit'lendi (f9361eff)** | devops (veto security) |
| 4b | Modele gösterilen tarayıcı araç tanımları 0.0.86'ya (yalnızca bekleme aracının açıklaması); yeni alan açılmaz | agent-engineer (security danışılır) |
| 4c | Tarayıcı denetimi: yeni sürümün eklediği isteğe bağlı alanları hoş görür; yerel adreslere (127.0.0.1, localhost) erişim denemeleri; imajda vekili atlatan ayar yok denetimi | devops (veto security) |
| 5a | Anayasa paketi: istisna kuralı (ADR-079 ek 1), anayasa §8 tarayıcı hücresi 0.0.86, ADR-078 ek 1 — metinler bu planda, sizin onayınız, denetmen incelemesi | planner → TL → auditor → yönetici |
| 5b | Trivy istisna dosyası + test + belge (5a commit'lendikten sonra) | devops |
| 6 | Dal üzerinde elle tarama; sunucuda güncelleme ve tarayıcı denetimi (teslimden önce temiz olmalı) | yönetici (push ve tetikleme sizin onayınızla), sunucu: TL |

**Risk:** Tarayıcı imajının altyapısı değişti (Ubuntu). Sunucuda gVisor altında tarayıcı denetimi geçmezse tarayıcı
kapalı tutulur, mevcut davranış korunur. Pillow ana sürüm atlaması sandbox'taki grafik ve PDF üretimini etkileyebilir,
sandbox denetimiyle denenir. Yeni bir Debian / Ubuntu düzeltmesi yayımlandıkça tarama yeniden kırmızıya dönebilir; bu
taramanın doğası. Düzeltme iki haftayı doldurana kadar K3 istisnası kullanılır. Debian'ın arşiv sunucusu
(snapshot.debian.org) zaman zaman yavaşlar ya da istek sınırlar; o gece derleme, dolayısıyla tarama kırmızıya
dönebilir (yeniden tetiklemek yeter, kalıcı bulgu değildir).

## Teknik ek

### Bugün (ölçüldü)

- İş akışı `.github/workflows/security-nightly.yml`: üç iş. Koşu 47249987968 (2026-12-04 02:14 UTC) sonuçları:
  `locks` **success**, `images` **failure**, `own-images` **failure**. `gh run list --workflow security-nightly.yml`
  son 10 koşunun 10'u failure (2026-11-24 → 12-04). Trivy `aquasec/trivy:0.75.0@sha256:af6acf9a…`,
  `TRIVY_ARGS=--quiet --scanners vuln --severity HIGH,CRITICAL --exit-code 1`, imaj işlerinde `--ignore-unfixed`.
- **Kendi imajlar (koşu 47249987968):**

| İmaj | Taban | Bulgu (HIGH/CRIT) | Paketler (kurulu → düzeltilmiş) |
|---|---|---|---|
| `hisar-watermark:1` | `python:3.12.15-slim@sha256:a6e34c59…` (debian 13.7) | 4 / 0 | apt 3.0.3→3.0.4 (CVE-2026-109518), libapt-pkg7.0, libzstd1 1.5.7+dfsg-1→+deb13u1 (CVE-2026-124851), zlib1g →+deb13u1 (CVE-2026-85091) |
| `hisar-sandbox:2` | aynı | debian 4 / 0 + python-pkg 24 / 5 | aynı dört + `pillow` 12.3.0→13.0.0 (CVE-2026-112393 CRIT ve diğerleri) |
| `hisar-sandbox-browser:1` | `mcr.microsoft.com/playwright/mcp:v0.0.83@sha256:690763cb…` (debian 12.15) | debian 17 / 4 + node-pkg 25 / 0 | libbrotli1, perl-base (CRIT), libcups2, libexpat1, libpam*, libssl3, libzstd1, zlib1g, apt 2.6.1→2.6.2; node: brace-expansion, ip-address, tar 7.5.19→8.0.0, undici |

- **Debian düzeltme tarihleri** (`security-tracker-team/security-tracker` `data/DSA/list`, `data/DLA/list`):
  DSA-6607-1 apt 2026-11-04, DSA-6613-1 zlib 2026-11-07, DSA-6657-1 libzstd 2026-11-24. Bookworm için DLA-4880 /
  4951 / 4946 (11-04 / 11-29 / 11-28).
- **Taban adayları** (Docker Hub API): `python:3.12.15-slim` son basım `sha256:a0f57064…` 2026-10-22 (üç DSA'dan
  önce, gidermez). `python:3.12.16-slim` `sha256:5b5fe805…` 2026-11-28. `debian:trixie-slim` son basım
  `trixie-20261123` 2026-11-24 05:28 (zstd DSA'sından önceki anlık görüntü).
- **Playwright MCP** (MCR etiket listesi + GitHub sürümleri): v0.0.84 (10-31) **MCR'de imajı yok**. v0.0.85
  (11-09, amd64 config 11-16) ve v0.0.86 (11-18) `ubuntu:noble` tabanlı (config geçmişi
  `LABEL org.opencontainers.image.version=24.04`), Node 26.13.1. Entrypoint aynı:
  `/usr/bin/tini -s -- node /app/cli.js …`, `USER node`. v0.0.86 dizin özeti
  `sha256:2dfc17e08e8db54678ec965ce9ffb4100be0aa68135774d761bac9035ceb6668`. `package-lock.json@v0.0.86`'da tar /
  undici / brace-expansion yok, ip-address yalnızca dev. Bugünkü node bulguları büyük olasılıkla imajdaki npm'den;
  tarama kesinleştirir.
- **Pillow:** `backend/uv.lock:1440` zaten `pillow 13.0.0` (yükleme 2026-10-16). `infra/sandbox/requirements.txt:667`
  `pillow==12.3.0` geçişli (matplotlib, reportlab); `requirements.in` doğrudan listede yok. Üretme komutu dosyanın
  1. satırında (`uv pip compile … --generate-hashes`).
- **Kural testleri:** `backend/tests/test_images_pinned.py`: `EXEMPT` anahtarları tam etiket (`hisar-watermark:1`,
  `${SANDBOX_IMAGE:-hisar-sandbox:2}`, `${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:1}`).
  `test_python_base_is_one_digest_everywhere` compose + 7 Dockerfile'da tek Python özeti ister.
  `test_python_packages_install_from_a_lock_with_hashes`. `backend/tests/test_pip_audit_ignore.py:58` gecelik iş
  metninde üç etiketi arar.
- **İstisna:** pip-audit için `infra/security/pip-audit-ignore.txt` + `pip_audit_ignore.py` (gerekçe + bitiş, geçmiş
  tarih testi kırar). Trivy için depoda istisna dosyası **yok**.
- **İki hafta kuralı:** ANAYASA metninde yazılı değil (`grep -n hafta docs/ANAYASA.md` boş). Uygulaması şurada:
  `.claude/agents/devops.md` › 5. Sürüm sabitleme, ADR-078 / ADR-079 ve `pip-audit-ignore.txt` başlığı (§7.14'e
  atfen). §7.14: yükseltme yayın notu okunarak ve testle yapılır. Bu yalnızca gözlemdir, bu planın işi değildir.
- **Yerel araç:** `trivy` kurulu değil (`which trivy` boş). Docker 29.0.1 var.
- **Sunucu yolu:** `infra/host/update.sh:187` `make up-app` (uygulama + sandbox imajı + küme yüklemesi). `:236–238`
  açıksa `sandbox-check` ve `sandbox-browser-check` kendiliğinden koşar, geçmezse uyarı verir.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Debian paket düzeltmeleri | (a) `python:3.12.15-slim` yeniden basımı `a0f57064` (10-22); (b) `python:3.12.16-slim` `5b5fe805` (11-28); (c) apt'nin kendi anlık görüntü seçimi `apt-get -S <ID>` (trixie apt 3.0, `apt-get(8)` `--snapshot`, `sources.list(5)` "Snapshot: enable (default)"); (d) sabitsiz `apt-get upgrade` | (c). (a) üç DSA'dan önce, gidermez. (b) zstd'yi içermez (taban 11-23), 12-12'ye dek iki haftalık değil, tek özet testi beş yeri birlikte taşır. (d) tekrarlanamaz ve iki haftalık olmayan paket çeker (§7.14). (c) bileşenin kendi mekanizması, ID iki hafta önceki tarih. |
| Ubuntu paket düzeltmeleri (tarayıcı) | Taban v0.0.86'nın kendisi; aynı `-S` deseni (noble apt 2.7+, snapshot.ubuntu.com) | **Desen tarayıcıda uygulanmaz; yalnızca taban.** Noble arm64 `ports.ubuntu.com` kullanır, apt'nin ön tanımlı snapshot sunucusu listesinde bu ana makine yok (denetmen ölçümü, apt `apt-pkg/init.cc`): Mac'te yerel `make sandbox-image` "Cannot identify snapshot server" ile kırılır. Ubuntu Release dosyalarında `Valid-Until` da yok. Taramada kalan Ubuntu bulgusu: iki haftalık daha yeni taban varsa ona geçilir; yoksa ve düzeltme yukarı akışta bekliyorsa K3 istisnası; düzeltme iki haftalık olup tabanda yoksa dur, TL'ye seçenek (yama yok). |
| Sandbox Pillow | 13.0.0 (PyPI 2026-10-16, arka uçta kurulu) | `requirements.in`'e `pillow==13.0.0` (güvenlik tabanı, gerekçeli yorum) + yeniden üretim. Yeni bağımlılık değil, §8 tablosundaki Pillow. |
| Tarayıcı tabanı | v0.0.84 (MCR'de imaj yok), v0.0.85 (11-09), v0.0.86 (11-18) | v0.0.86: iki haftalık en yeni. Yayın notu uygulamada okunur (§7.14). |
| Trivy istisnası | `.trivyignore` (`exp:` sözdizimi), `.trivyignore.yaml` (`expired_at`, `statement`, `paths` / `purls`; Trivy v0.75.0 `pkg/result/ignore.go:46,135`, süresi geçen satır uygulanmaz), VEX | `.trivyignore.yaml` (K3 kabul): gerekçe alanı ve kapsam daraltma var. VEX bu iş için ağır. |
| Kendi kodumuz (§6 madde 0) | `infra/security/pip_audit_ignore.py` deseni | Test aynı kuralı uygular (gerekçe zorunlu, geçmiş tarih kırmızı). Ayrıştırıcı yazılmaz, YAML `yaml.safe_load` (testte zaten kullanılıyor). |
| Yerel tarama | `trivy` kurulu değil. `docker run aquasec/trivy:0.75.0@…` (imaj çekme) ya da `workflow_dispatch` | Asıl doğrulama dalda `gh workflow run security-nightly.yml --ref <dal>`: amd64, CI ile aynı. Push ve tetikleme TL onayıyla. Yerel docker koşusu isteğe bağlı, TL izniyle. |

### Etki haritası (§10)

Arama: `git grep -n "hisar-watermark:1\|hisar-sandbox:2\|hisar-sandbox-browser:1"` ve `git grep -n "python:3.12"`.

| Değişen ad | Tüketici | Güncelleyen (adım) |
|---|---|---|
| `hisar-watermark:1` → `:2` | `infra/compose.yml:1038`, `.github/workflows/security-nightly.yml:72`, `backend/tests/test_images_pinned.py:20`, `backend/tests/test_pip_audit_ignore.py:58` | devops (1) |
| `hisar-sandbox:2` → `:3` | `infra/compose.yml:1111`, `infra/Makefile:114,161`, `infra/sandbox/k8s/sandbox-service.yaml:26`, `infra/sandbox/k8s_escape_check.py:23`, `infra/security/scan.sh:36`, gecelik iş, `test_images_pinned.py:15`, `test_pip_audit_ignore.py:58`, `docs/08-dagitim.md:140`, `infra/sandbox/Dockerfile` `LABEL` | devops (2) |
| aynı | `backend/apps/sandbox_service/config.py:9` (varsayılan; üretimde k8s ortamı verir) | agent-engineer (3) |
| aynı | `backend/tests/{contracts,modules}/sandbox/*` | değişmez, çünkü testler `k8s.Images(...)`'a kendi değerini verir; ad fikstür değeri, compose ile karşılaştırılmıyor |
| `hisar-sandbox-browser:1` → `:2` | `infra/compose.yml:1119`, `infra/Makefile:114`, `sandbox-service.yaml:28`, `scan.sh:36`, gecelik iş, `test_images_pinned.py:16`, `test_pip_audit_ignore.py:58`, `docs/08-dagitim.md:213` | devops (4) |
| Tarayıcı araç şemaları 0.0.83 → 0.0.86 (`docs/denetim/2026-12-04-ggi-tarayici-sema.md`) | `backend/modules/harness/domain/browser_tools.json` › `browser_wait_for` (üst açıklama + `time` açıklaması; kaynak `README-v0.0.86.md` / yukarı akış `microsoft/playwright-mcp@v0.0.86` README, satır 1194–1200), `backend/modules/harness/domain/browser.py:3` belge cümlesi | agent-engineer (4b); tüketiciler aynı modülde (`services/browser_tools.py`, `toolbox.py`, `token_budget.py`, `run_*.py`), testleri `tests/modules/harness/test_browser_tools.py`, `test_context_budget.py` (açıklama uzar, bütçe sayısı değişebilir) — uygulamada zorunlu aranır |
| `browser_tabs.isolatedContext` (yukarı akışta yeni, isteğe bağlı) | Modelin şeması | **değişmez** (TL: "Yeni alanı açma"); `browser_tools.json`'a eklenmez |
| Şema karşılaştırma kuralı | `infra/sandbox/k8s_browser_check.py:71-74` (birebir eşitlik → üst küme kuralı), aynı dosyaya loopback denemeleri; `infra/Makefile` `sandbox-browser-check` hedefine imaj ortamı denetimi | devops (4c); `SCHEMAS`'ı `modules.harness.domain.browser`'dan okur, 4b'den sonra |
| `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` | `git grep -n "PLAYWRIGHT_" -- backend infra` boş (ölçüldü 2026-12-04); pod tanımı (`backend/modules/sandbox/domain/k8s.py`) ayarlamıyor | değişmez; 4c imajda yokluğunu kalıcı denetler |
| Anayasa §8 hücresi, ADR-078 | `docs/ANAYASA.md:600` ("0.0.83, özetle sabit"), `docs/adr/README.md` › ADR-078 sonu | yönetici (5a, TL + anayasa incelemesi); ADR-078 eski metni (`:3314-3315`) değişmez |
| Python taban özeti | `backend/Dockerfile`, `infra/voice-agent/Dockerfile`, `infra/compose.yml:330` (mcp-demo) | değişmez (K2 önerisi tabanı korur). K2 alternatifi seçilirse beşi aynı adımda değişir, plan yeni sürüm alır. |
| Davranış: sandbox imaj içeriği (Pillow 13) | Sandbox'ta kullanıcı kodu (matplotlib, reportlab); sözleşme ya da şema değişmez | devops (2), `make sandbox-check` |
| Saklanan veri / dış yüzey | yok | — |
| Sunucu | `update.sh` → `make up-app` üç imajı derler, kümeye yükler, denetimleri koşar | TL (6) |

Test dosyaları (`backend/tests/test_images_pinned.py`, `test_pip_audit_ignore.py`) test-engineer yolundadır.
Değişikliği yapan sahip testini yazar (team-workflow › Testi kim yazar), dizin sahibi test-engineer danışılandır.
Etiket satırı aynı commit'te değişmezse test kırılır. Yönetici bunu sahiplik açısından onaylamalı; gerekirse TL
istisnası satırı (ADR-098 ek 5 madde 4).

### Tasarım

- Modül etkisi yok. Değişiklik altyapıda (`infra/`, `.github/`), tek kod satırı sandbox_service yapılandırma
  varsayılanı.
- **Desen (Dockerfile, son aşama, kök kullanıcıyla):**
  `ARG APT_SNAPSHOT=<YYYYMMDDTHHMMSSZ>` (iki hafta önceki tarih; ilk değer `20261125T120000Z`, 2026-12-09
  12:00 UTC'den sonra geçerli), ardından tek `RUN`, `&&` zinciri:

  ```dockerfile
  RUN apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false update \
   && apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false -y upgrade \
   && rm -rf /var/lib/apt/lists/*
  ```

  `-o Acquire::Check-Valid-Until=false` yalnızca `-S` ile birlikte, yalnızca bu iki komutta; imajın apt
  yapılandırmasına yazılmaz. Hata yüksek sesle: `| tail`, `|| true`, `set +e` yok; apt çıkışı sıfırdan farklıysa
  derleme ve gecelik iş kırmızı. Yalnızca filigran ve sandbox (Debian 13). Filigranda yalnızca son aşamaya (derleme
  aşaması gönderilmez). Sandbox'ta mevcut `RUN`'dan önce. Tarayıcıda uygulanmaz (Hazır çözüm notu › Ubuntu).
- **Neden `Check-Valid-Until=false` (denetmen ölçümü, `docs/denetim/2026-12-04-ggi-tasarim.md` bulgu 1):**
  trixie-security / trixie-updates `Valid-Until` ≈ Date + 7 gün; iki haftalık her anlık görüntüde
  `apt-get -S … update` "Release file … is expired" ile çıkış 100 verir. Seçenekle çıkış 0 ve dört bulgunun dördünün
  düzeltilmiş sürümü aday olarak gelir.
- **Yama değildir, çünkü:**
  - `Valid-Until` bir tazelik denetimidir: apt.conf(5) › `Check-Valid-Until`: "giving a Release file's validation an
    expiration date prevents replay attacks over a long timescale"
    (https://manpages.debian.org/trixie/apt/apt.conf.5.en.html). Bilerek seçilmiş, sabit tarihli bir anlık görüntüde
    "eski Release'in yeniden oynatılması" tam da istenen durumdur; denetimin amacı yoktur.
  - İmza (InRelease, Debian arşiv anahtarı) ve paket hash doğrulaması sürer; seçenek yalnızca son geçerlilik tarihini
    atlar (aynı man sayfası: imza denetimi ayrı, `Check-Date` ve `Max-FutureTime` değişmez).
  - Debian'ın belgelenmiş kullanımıdır: snapshot.debian.org ana sayfası: "To access snapshots of suites using
    Valid-Until that are older than a dozen days, it is necessary to ignore the Valid-Until header … Use … apt-get -o
    Acquire::Check-Valid-Until=false update" (https://snapshot.debian.org/).
  - Güncelleme Debian'ın kendi deposundan, apt'nin kendi tarih seçimiyle (`apt-get(8)` `-S`) gelir; tekrarlanabilir,
    iki hafta kuralına uygun. Sabitsiz güncelleme seçilmedi.
- **Veto alanı (security):** seçenek sandbox imajının derlemesinde bir apt güvenlik denetimini kapatır. Adım 2
  `security` onayı ister (commit başına); onay gerekçesi yukarıdaki üç madde ve "seçenek imaja kalıcı yazılmaz".
  Filigran (adım 1) aynı desen; `security` danışılır.
- **K3:** `infra/security/trivyignore.yaml` (`vulnerabilities: [{id, paths|purls, statement, expired_at}]`).
  Gecelik işte iki imaj adımına `-v "$PWD/infra/security:/cfg:ro"` + `--ignorefile /cfg/trivyignore.yaml`.
  `scan.sh` de aynı dosyayı kullanır. Test (`test_pip_audit_ignore.py`'ye): her satırda `statement` ve `expired_at`
  var, `expired_at` bugünden sonra, gecelik iş ve `scan.sh` `--ignorefile` geçiriyor.

### Adımlar (adım başı commit)

1. **devops — filigran.** `infra/watermark/Dockerfile` (desen), `infra/compose.yml`, gecelik iş, iki test dosyası.
   Test: `uv run pytest -q tests/test_images_pinned.py tests/test_pip_audit_ignore.py`. Yerelde
   `docker compose --profile app build watermark` + konteyner sağlık denetimi. Belge: docs/08'de filigran etiketi
   geçmiyor, değişmez.
2. **devops — sandbox (veto security).** `infra/sandbox/{Dockerfile,requirements.in,requirements.txt}` (Pillow
   13.0.0, desen, `LABEL` 3) ve etki haritasındaki devops satırları. Test: yukarıdaki iki test, `make sandbox-image`,
   `make sandbox-cluster-images`, `make sandbox-check` (yerel k3d). Belge: `docs/08-dagitim.md:140`.
3. **agent-engineer — `backend/apps/sandbox_service/config.py:9`** varsayılanı `hisar-sandbox:3`. Test:
   `uv run pytest -q tests/modules/sandbox tests/contracts/sandbox`.
4. **devops — tarayıcı (veto security).** `infra/sandbox/browser/Dockerfile`: v0.0.86 dizin özeti, `LABEL`
   2. Etki haritasındaki satırlar. Yayın notları 0.0.84–0.0.86 okunur, commit iletisine özet yazılır. Test: iki test,
   `make sandbox-image`, `make sandbox-browser-check` (yerel). Belge: `docs/08-dagitim.md:213`, "Playwright MCP
   0.0.86, Ubuntu 24.04".
   **Durum:** commit'lendi (f9361eff). Yerel `make sandbox-image` / `sandbox-browser-check` koşulmadı (imaj çekme TL
   izni ister); security şartı 1 gereği doğrulama adım 6'da sunucuda yapılır, yerel derleme isteğe bağlı ve TL
   izniyle. Sürüm 3 bu adımın kodunu değiştirmez.
4b. **agent-engineer — tarayıcı araç tanımları.** `backend/modules/harness/domain/browser_tools.json`:
    `browser_wait_for` üst açıklaması ("Wait for text to appear or disappear or a specified time to pass. When both
    text and textGone are provided, waits for the first one to happen") ve `time` açıklaması ("The time to wait in
    seconds, at most 30. When combined with text or textGone, serves as a timeout for them instead of the default
    action timeout") 0.0.86 README'sinden harfiyen. Alan, tür ve `required` değişmez. `browser_tabs`'a
    `isolatedContext` **eklenmez**. `browser.py:3` "Playwright MCP 0.0.83" → "0.0.86". Test:
    `uv run pytest -q tests/modules/harness tests/contracts/harness tests/test_architecture.py`. Security notu: alan
    açılmadığı için modele yeni yetenek yok; yalnızca açıklama metni; danışma iletide `Güvenlik danışması:` satırıyla.
4c. **devops — tarayıcı denetimi (veto security).** `infra/sandbox/k8s_browser_check.py`:
    - Araç kümesi: bizim her aracımız sunucuda olmalı (eksik araç SAPMA). Sunucunun fazladan sunduğu araçlar SAPMA
      değildir; her biri adıyla `bilgi` satırı olarak yazılır. Modelin ve harness'ın yalnızca izin listesindeki
      araçları kullanabildiğini birim testleri güvenceye alır (test_browser_tools.py:75, :146). Gerekçe: güvenlik
      sınırı harness'ın izin listesidir; kısıtı sürüm denetimine koymak her yukarı akış sürümünde gürültü üretir.
    - Şema adımı üst küme kuralına geçer: her aracın `required` listesi birebir aynı; bizim her alanımız (`properties[ad]`) sunucudakiyle birebir aynı (sort_keys
      JSON); sunucunun eklediği alan yalnızca `required`'da değilse hoş görülür ve çıktıda adıyla listelenir; diğer
      üst düzey anahtarlar (`type`, `additionalProperties`, `$schema`) birebir. Herhangi bir fark → SAPMA, çıkış 1.
    - Kalıcı loopback denemeleri (security şartı 2): izinli oturumda `browser_navigate` ile `http://127.0.0.1:8080`
      (sandboxd REST), `http://localhost:9090` (sandboxd gRPC), `http://127.0.0.1:8931` (MCP). Kural: `http://`
      hedefler yalnızca tarayıcının gösterdiği metinde `sandbox-egress: method` varsa geçer; `https://` hedefte
      yalnızca `ERR_TUNNEL_CONNECTION_FAILED` geçer. Bunun dışındaki her sonuç SAPMA'dır: başka bir araç hatası
      (ERR_CONNECTION_REFUSED, ERR_INVALID_HTTP_RESPONSE, ERR_EMPTY_RESPONSE, ERR_PROXY_CONNECTION_FAILED dahil), boş
      yanıt ya da sandboxd / MCP içeriği. SAPMA → çıkış 1; iş durur, security'ye gider.
    - `infra/Makefile` `sandbox-browser-check`: denemeden önce
      `docker image inspect --format '{{json .Config.Env}}' $${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:2}`
      çıktısında `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` varsa hata ve çıkış 1 (`&&` / `exit 1`;
      `|| true` yok). Betik agent-service içinde koştuğu için bu denetim Makefile'da.
    - Belge: betiğin başlık docstring'i ve `docs/08-dagitim.md:213` civarı (denetimin ne denediği).
    Test: `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`; betik kümede koşar (adım 6).
5a. **Anayasa paketi (anayasa değişikliği yolu, §10).** Üç metin aşağıda harfiyen: ADR-079 ek 1 (düzeltilmiş),
    §8 "Sandbox tarayıcısı" hücresi, ADR-078 ek 1. Sıra: TL onayı (ADR-079 ek 1 düzeltmesi: "En çok 45 gün
    (Önerilen)"; §8 ve ADR-078: "Onayla (Önerilen)") → denetmen anayasa değişikliği incelemesi (UYGUN) → yönetici
    üçünü tek commit'te yazar (TL onayı satırıyla). Teslim kapısından önce yürürlükte olmalı (§8 kodla tutarlı).
5b. **devops — istisna dosyası.** Ön koşul: 5a'nın commit'i HEAD'in atası. `infra/security/trivyignore.yaml` (boş:
    `vulnerabilities: []` + başlık yorumu), gecelik işin iki imaj adımı, `scan.sh` imaj adımı,
    `test_pip_audit_ignore.py` (ADR-079 ek 1 kural 2'nin dört denetimi: zorunlu alanlar, geçmiş tarih, bugün + 45
    günden ileri tarih, daraltmasız satırda gerekçe; kırmızı örnekleriyle), docs/08 › Gecelik Trivy paragrafı.
    `locks` işine `--ignorefile` eklenmez (testte denetlenir).
6. **Doğrulama (teslimden önce):** yönetici TL onayıyla dalı push'lar,
   `gh workflow run security-nightly.yml --ref <dal>` ile tarar. `own-images` yeşil olmalı. Kırmızı kalan bulgu
   varsa: düzeltme iki haftalıksa sonraki anlık görüntü tarihiyle ilgili adım yinelenir, değilse (K3) istisna
   satırı yazılır. Sunucu: TL `update.sh`, beklenen çıktı `sandbox-check` / `sandbox-browser-check` temiz (şema
   üst küme, üç loopback denemesi reddedildi, imaj ortamında atlatma ayarı yok). Sonuç teslim kaydına yazılır
   (security şartı 1–2). playwright-core'un `<-loopback>` zorlaması (vekil verilince `--proxy-bypass-list`'e
   eklenmesi) 0.0.86'nın kilitlediği playwright-core sürümünde doğrulanır: koşu bunu ampirik olarak doğrular (sıkı
   kuralla yanlış "geçer" olmaz); sonuç teslim kaydına yazılır. Tarayıcı sunucuda kapalıysa (`BROWSER_ENABLED=false`) TL `make sandbox-browser-check`'i elle
   koşar.

### Anayasa / ADR etkisi

Adım 5a paketi, üç metin; 5b'den ve teslim kapısından önce yürürlükte:
- ADR-079 ek 1 (Trivy istisna dosyası), aşağıda.
- `docs/ANAYASA.md:600` §8 "Sandbox tarayıcısı" hücresi; yalnızca sürüm ve taban değişir, hücrenin geri kalanı aynı.
- ADR-078 sonuna ek 1; ADR-078'in eski metni değişmez.

#### §8 "Sandbox tarayıcısı" satırı (harfiyen)

Bugün:

```markdown
| | Sandbox tarayıcısı | Playwright MCP (Microsoft, Apache-2.0; `mcr.microsoft.com/playwright/mcp` 0.0.83, özetle sabit; Chromium) — tarayıcılı sandbox pod'unda sandboxd'nin yanında, kendi imajımız `hisar-sandbox-browser` | yürürlükte (TA, ADR-078) | harness'ın MCP istemcisi (`langchain-mcp-adapters`) |
```

Yeni:

```markdown
| | Sandbox tarayıcısı | Playwright MCP (Microsoft, Apache-2.0; `mcr.microsoft.com/playwright/mcp` 0.0.86, özetle sabit (Ubuntu 24.04); Chromium) — tarayıcılı sandbox pod'unda sandboxd'nin yanında, kendi imajımız `hisar-sandbox-browser` | yürürlükte (TA, ADR-078) | harness'ın MCP istemcisi (`langchain-mcp-adapters`) |
```

#### ADR-078 ek 1 (harfiyen, ADR-078'in son satırından sonra)

```markdown
**Ek 1 — taban 0.0.86 (GGI, 2026-12-04; Ubuntu 24.04; yayın notları 0.0.84–0.0.86 okundu); geri dönüş koşulu aynı.**
```

#### ADR-079 ek 1 taslağı (harfiyen)

```markdown
**Ek 1 — Trivy istisna dosyası (GGI, 2026-12-04).** TL (2026-12-04): "Evet, bitiş tarihli (Önerilen)". Gecelik
Trivy'de düzeltmesi henüz kurulamayan bulgu (yukarı akışta bekliyor ya da düzeltilmiş sürüm iki haftalık değil)
`infra/security/trivyignore.yaml`'a yazılır; Trivy'nin kendi `--ignorefile` biçimi (`.trivyignore.yaml`, Trivy
0.75.0). Kurallar:
1. Dosya boş başlar (`vulnerabilities: []`); satır eklemek bulguyu kapatmanın yerine geçmez, yalnızca bekleme süresidir.
2. Her satırda `id`, `statement` (gerekçe: neden şimdi kurulamıyor, hangi sürümle kapanacak) ve `expired_at`
   (YYYY-AA-GG) zorunlu. `expired_at` eklendiği günden en çok 45 gün sonrası; test bugünden en çok 45 gün sonrasını
   kabul eder. `purls` ya da `paths` zorunlu; tek pakete daraltılamıyorsa `statement` nedenini yazar ve satır TL
   kararıyla girer. `expired_at`'i geçen satırı Trivy uygulamaz (bulgu geri döner, iş kırmızı); ayrıca
   `backend/tests/test_pip_audit_ignore.py` eksik alanı, geçmiş ya da 45 günden ileri tarihi ve daraltmasız satırda
   `statement`'ta daraltma gerekçesinin yokluğunu kırmızıyla yakalar. Uzatmak TL kararıdır (pip-audit istisnasıyla
   aynı). Sandbox ve tarayıcı imajları (`hisar-sandbox`, `hisar-sandbox-browser`) için satır eklemek `security`
   danışmasıyla.
3. Kapsam: yalnızca imaj taramaları — `security-nightly.yml` › `images` ve `own-images` işleri ile
   `infra/security/scan.sh` imaj adımı. Kilit dosyaları (`locks` işi) ve her push'taki pip-audit / npm audit bu
   dosyayı kullanmaz; pip-audit'in istisnası `pip-audit-ignore.txt`'te kalır.

**Geri dönüş koşulu.** Dosyada aynı anda süresi uzatılmış satır birikirse (uzatma kararı iki kez aynı satıra verilirse)
ya da istisna dosyası bir çeyrek boyunca hiç boşalmazsa mekanizma TL'ye yeniden sorulur; kaldırılırsa
`--ignorefile` bağımsız değişkenleri ve dosya silinir, tarama istisnasız kırmızıya döner.

**Reddedilenler.** `.trivyignore` düz metni (gerekçe alanı ve paket daraltması yok) ve VEX belgesi (bu iş için ağır,
ürün başına beyan ister).
```

### Doğrulama

`backend-gates`: `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`, hedefli pytest (adımlarda),
teslim kapısı öncesi tek tam koşu, `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına. Görsel
doğrulama yok. Teslim kapısı: auditor.

### İzleme

| İstek | Madde |
|---|---|
| "ikisini ayrı ayrı planlayıp yapalım" (güvenlik taraması) | Bu plan; CI hızı kapsam dışı |
| Bulgu → imaj eşlemesi, kök neden | Bugün (ölçüldü) tablosu, Debian düzeltme tarihleri |
| Düzeltme: taban / derlemede güncelleme, iki hafta kuralı | K2, Tasarım › Desen, Hazır çözüm notu |
| Dış imajlar ayrı kapsam | K1 |
| İstisna mekanizması | K3, adım 5a (ADR-079 ek 1), 5b |
| Doğrulama ve kabul | Kabul ölçütü, adım 6 |
| "Yeni alanı açma, kontrolü ayarla (Önerilen)" | Adım 4b (`isolatedContext` eklenmez), 4c (üst küme kuralı) |
| "En çok 45 gün (Önerilen)" | ADR-079 ek 1 kural 2, adım 5b testi |
| "Onayla (Önerilen)" (§8 hücresi, ADR-078 ek 1) | Adım 5a, Anayasa / ADR etkisi |
| Sahip, sandbox alanı, etki haritası, sunucu | Adım tablosu, Etki haritası |

### Şart → madde (sürüm 1 kaydı)

Kayıt `docs/denetim/2026-12-04-ggi-tasarim.md` (sürüm 1 @ cb9182b0, ŞARTLI UYGUN).

| Şart | Madde |
|---|---|
| 1 — `-S` iki haftalık anlık görüntüde Valid-Until yüzünden çıkış 100; `-o Acquire::Check-Valid-Until=false` (yalnızca `-S` ile), "yama değildir" gerekçesi birincil kaynakla, veto notu, hata yüksek sesle, Ubuntu için açık seçim | Tasarım › Desen, "Neden `Check-Valid-Until=false`", "Yama değildir, çünkü" (apt.conf(5), snapshot.debian.org URL'leri), "Veto alanı"; Hazır çözüm notu › Ubuntu satırı (tarayıcıda desen yok); Sayfa 1 madde 3 |
| 1 (öneriler) — `APT_SNAPSHOT` adı, snapshot.debian.org yavaşlık riski, noble arm64 `ports.ubuntu.com` notu | Desen (`ARG APT_SNAPSHOT`); Sayfa 1 › Risk; Hazır çözüm notu › Ubuntu satırı |
| 2 — ADR-079 eki: planner taslağı → TL → denetmen anayasa değişikliği incelemesi, adım 5 kodu ekin commit'inden sonra; içerik (boş başlangıç, `statement` + `expired_at`, kapsam, geri dönüş) | Adım 5a / 5b, adım tablosu, Anayasa / ADR etkisi › "ADR-079 ek 1 taslağı (harfiyen)" |

### Şart → madde (sürüm 2 sonrası kayıtlar)

| Kayıt / şart | Madde |
|---|---|
| `2026-12-04-ggi-adr079-ek1.md` bulgu 1 — `expired_at` üst sınırı | ADR-079 ek 1 kural 2 ("en çok 45 gün"; TL "En çok 45 gün (Önerilen)"), adım 5b testi |
| `2026-12-04-ggi-adr079-ek1.md` bulgu 2 — daraltma zorunlu | ADR-079 ek 1 kural 2 (`purls` / `paths` zorunlu, yoksa gerekçe + TL kararı), adım 5b testi |
| `2026-12-04-ggi-adr079-ek1.md` öneriler — reddedilenler tek cümle; sandbox / tarayıcı satırında security | ADR-079 ek 1 › Reddedilenler; kural 2 son cümle |
| `2026-12-04-ggi-adr079-ek1.md` ayrıca görüş — §8 hücresi ve ADR-078 eki, ayrı TL sözü, aynı 5a | Adım 5a, Anayasa / ADR etkisi (iki metin harfiyen), Etki haritası; TL "Onayla (Önerilen)" |
| `2026-12-04-ggi-security-adim4.md` şart 1 — şema kayması, atlanan yerel denetim, teslimden önce tarayıcı denetimi temiz | Adım 4 durum notu, 4b, 4c (üst küme), adım 6 (sunucuda TL, sonuç teslim kaydına) |
| `2026-12-04-ggi-security-adim4.md` şart 2 — loopback kanıtı, imaj ortamı | Adım 4c (üç `browser_navigate` denemesi, Makefile `docker image inspect`), adım 6 |
| `2026-12-04-ggi-security-adim4.md` DÜŞÜK — argümanlar şemaya karşı doğrulanmıyor | Plan dışı; "Sonraya" |
| `2026-12-04-ggi-security-4c.md` — fazla araç kuralı; loopback "geçer" tanımı; `<-loopback>` doğrulaması; sunucu tarafı ikinci hat | Adım 4c (iki kural metni harfiyen), adım 6 (playwright-core doğrulaması), Sonraya (relay süzgeci / araç izin bayrağı, TL sorusu); veto ŞARTLI ONAY sürüyor |
| `2026-12-04-ggi-tarayici-sema.md` — `browser_wait_for` açıklaması, `browser_tabs.isolatedContext`, `browser.py:3` | Adım 4b (açıklama yenilenir, alan açılmaz), 4c (üst küme kuralı); TL "Yeni alanı açma, kontrolü ayarla (Önerilen)" |

### Sonraya (plan dışı)

- `BrowserTools.run` (`backend/modules/harness/services/browser_tools.py`) model argümanlarını bizim şemaya karşı
  doğrulamadan MCP'ye geçiriyor (security DÜŞÜK). agent-engineer için ayrı soru: şemada olmayan anahtarları reddetmek.
- Sunucu tarafında ikinci savunma hattı: `HttpMcpRelay`'de (`backend/modules/sandbox/adapters/http_mcp_relay.py`)
  `tools/call` adını izin listesine göre süzmek ya da (varsa, doğrulanmadı) Playwright MCP'nin araç bazında izin
  bayrağı. Bugün tek koruma harness'taki ad denetimi (security-4c § 1 a). Ayrı iş, (C) türü; TL sorusu, maliyetiyle.
- §8 hücrelerinden sürüm numarasının kaldırılması (her yükseltmede anayasa değişikliği gerekmesin): denetmenin ayrı
  TL sorusu, maliyetiyle (ADR-102 madde 5).

### Sürüm geçmişi

- Sürüm 1 (2026-12-04): ilk taslak.
- Sürüm 2 (2026-12-04): denetmen şartları (C): apt deseni `Check-Valid-Until=false` ile ve gerekçesi; tarayıcı
  imajında derleme içi güncelleme yok; `APT_SNAPSHOT`; ADR-079 ek 1 taslağı ve 5a → 5b sırası.
- Sürüm 3 (2026-12-04): (C) tarayıcı şeması ve denetimi: adım 4b (wait_for açıklaması, `isolatedContext` açılmaz,
  `browser.py:3`), 4c (üst küme kuralı, loopback denemeleri, imaj ortamı denetimi); adım 6 teslim öncesi sunucu
  denetimi; ADR-079 ek 1 düzeltmeleri (45 gün, daraltma zorunlu, reddedilenler, security danışması); 5a paketine §8
  hücresi ve ADR-078 ek 1. Adım 4 kodu (f9361eff) değişmez.
- Sürüm 4 (2026-12-04): (C) adım 4c kural metinleri security önerisiyle harfiyen: fazla araç SAPMA değil, `bilgi`
  satırı; loopback yalnızca `sandbox-egress: method` (http) / `ERR_TUNNEL_CONNECTION_FAILED` (https) ile geçer. Adım
  6'ya playwright-core `<-loopback>` doğrulaması; Sonraya'ya sunucu tarafı ikinci savunma hattı.
