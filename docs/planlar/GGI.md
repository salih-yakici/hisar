# GGI — Gecelik güvenlik taramasında kendi imajlarımızı yeşile çekmek

**Durum: sürüm 1 (2026-12-04).** TL onayı: 2026-12-04 — K1 "Girmesin, ayrı plan (Önerilen)" / K2 "Tarih sabitli güncelleme (Önerilen)" / K3 "Evet, bitiş tarihli (Önerilen)". Tasarım kapısı bekliyor.

## Sayfa 1 — TL için

**TL isteği (2026-12-04):** gecelik güvenlik taraması kırmızısı için "ikisini ayrı ayrı planlayıp yapalım". Bu plan
güvenlik taramasıdır; CI hızı ayrı plandır.

**Ne:** Kendi derlediğimiz üç imaj (filigran, sandbox, sandbox tarayıcısı) gecelik taramada temiz çıksın:
1. Filigran ve sandbox imajlarında işletim sistemi paketleri derleme sırasında güncellenir. Debian'ın kendi
   tarih sabitleme yeteneği kullanılır: güncellemeler en az iki hafta önceki arşivden gelir, derleme tekrarlanabilir.
2. Sandbox'taki görüntü kütüphanesi (Pillow) arka uçta zaten kullandığımız sürüme çıkar (12.3 → 13.0). 29 bulgunun
   kaynağı bu; 10-28'de "sonra, ayrı kararla" denmişti, bu planın onayı o kararı da verir.
3. Tarayıcı imajı, en az iki haftalık bir üst sürüme geçer (Playwright MCP 0.0.83 → 0.0.86). Üretici altyapıyı
   Debian 12'den Ubuntu 24.04'e taşıdı; sunucuda tarayıcı denetimiyle doğrulanır.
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

**Kararlar:**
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
sonrası iki denetim de temiz (açıksa). K3 evetse istisna dosyasındaki her satırın gerekçesi ve bitiş tarihi var.

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Filigran imajı: güvenlik güncellemesi, sürüm 2 | devops (danışılan voice-engineer) |
| 2 | Sandbox imajı: güvenlik güncellemesi + Pillow 13, sürüm 3 | devops (veto security) |
| 3 | Sandbox servisinin varsayılan imaj adı → sürüm 3 | agent-engineer |
| 4 | Tarayıcı imajı: Playwright MCP 0.0.86 + güvenlik güncellemesi, sürüm 2 | devops (veto security) |
| 5 | (K3 evetse) Trivy istisna dosyası + test + belge | devops |
| 6 | Dal üzerinde elle tarama; sunucuda güncelleme | yönetici (push ve tetikleme sizin onayınızla), sunucu: TL |

**Risk:** Tarayıcı imajının altyapısı değişti (Ubuntu). Sunucuda gVisor altında tarayıcı denetimi geçmezse tarayıcı
kapalı tutulur, mevcut davranış korunur. Pillow ana sürüm atlaması sandbox'taki grafik ve PDF üretimini etkileyebilir,
sandbox denetimiyle denenir. Yeni bir Debian / Ubuntu düzeltmesi yayımlandıkça tarama yeniden kırmızıya dönebilir; bu
taramanın doğası. Düzeltme iki haftayı doldurana kadar K3 istisnası kullanılır.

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
| Ubuntu paket düzeltmeleri (tarayıcı) | Taban v0.0.86'nın kendisi; aynı `-S` (noble apt 2.7+, snapshot.ubuntu.com) | Önce taban, sonra aynı `-S` deseni. Noble'da `-S` uygulamada denenir; çalışmazsa dur, TL'ye seçenek (yama yok). |
| Sandbox Pillow | 13.0.0 (PyPI 2026-10-16, arka uçta kurulu) | `requirements.in`'e `pillow==13.0.0` (güvenlik tabanı, gerekçeli yorum) + yeniden üretim. Yeni bağımlılık değil, §8 tablosundaki Pillow. |
| Tarayıcı tabanı | v0.0.84 (MCR'de imaj yok), v0.0.85 (11-09), v0.0.86 (11-18) | v0.0.86: iki haftalık en yeni. Yayın notu uygulamada okunur (§7.14). |
| Trivy istisnası | `.trivyignore` (`exp:` sözdizimi), `.trivyignore.yaml` (`expired_at`, `statement`, `paths` / `purls`; Trivy v0.75.0 `pkg/result/ignore.go:46,135`, süresi geçen satır uygulanmaz), VEX | K3 evetse `.trivyignore.yaml`: gerekçe alanı ve kapsam daraltma var. VEX bu iş için ağır. |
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
  `ARG DEBIAN_SNAPSHOT=<YYYYMMDDTHHMMSSZ>` (iki hafta önceki tarih; ilk değer `20261125T120000Z`, 2026-12-09
  12:00 UTC'den sonra geçerli), ardından
  `RUN apt-get -S "$DEBIAN_SNAPSHOT" update && apt-get -S "$DEBIAN_SNAPSHOT" -y upgrade && rm -rf /var/lib/apt/lists/*`.
  Filigranda yalnızca son aşamaya (derleme aşaması gönderilmez). Sandbox'ta mevcut `RUN`'dan önce. Tarayıcıda
  `USER root` → güncelleme → `USER 10001:10001`.
- **Yama değildir, çünkü:** güncelleme Debian / Ubuntu'nun kendi paket deposundan, apt'nin kendi tarih sabitleme
  seçeneğiyle gelir; imzalı, tekrarlanabilir, iki hafta kuralına uygun. Kurala uymayan sabitsiz güncelleme seçilmedi.
- **K3 (evetse):** `infra/security/trivyignore.yaml` (`vulnerabilities: [{id, paths|purls, statement, expired_at}]`).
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
4. **devops — tarayıcı (veto security).** `infra/sandbox/browser/Dockerfile`: v0.0.86 dizin özeti, desen, `LABEL`
   2. Etki haritasındaki satırlar. Yayın notları 0.0.84–0.0.86 okunur, commit iletisine özet yazılır. Test: iki test,
   `make sandbox-image`, `make sandbox-browser-check` (yerel). Belge: `docs/08-dagitim.md:213`, "Playwright MCP
   0.0.86, Ubuntu 24.04".
5. **devops — (K3 evetse) istisna dosyası.** `infra/security/trivyignore.yaml`, gecelik iş, `scan.sh`,
   `test_pip_audit_ignore.py`, docs/08 › Gecelik Trivy paragrafı. ADR-079 eki taslağını planner yazar, yürürlük TL
   onayıyla.
6. **Doğrulama:** yönetici TL onayıyla dalı push'lar,
   `gh workflow run security-nightly.yml --ref <dal>` ile tarar. `own-images` yeşil olmalı. Kırmızı kalan bulgu
   varsa: düzeltme iki haftalıksa sonraki anlık görüntü tarihiyle ilgili adım yinelenir, değilse (K3) istisna
   satırı yazılır. Sunucu: TL `update.sh`, beklenen çıktı `sandbox-check` / `sandbox-browser-check` temiz.

### Anayasa / ADR etkisi

Anayasa metni değişmez. K3 evetse ADR-079 eki (Trivy istisna dosyası, pip-audit eşi) taslak olarak planner'dan,
yürürlük TL onayıyla.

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
| İstisna mekanizması | K3, adım 5 |
| Doğrulama ve kabul | Kabul ölçütü, adım 6 |
| Sahip, sandbox alanı, etki haritası, sunucu | Adım tablosu, Etki haritası |

### Sürüm geçmişi

- Sürüm 1 (2026-12-04): ilk taslak.
