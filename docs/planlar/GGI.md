# GGI — Gecelik güvenlik taramasında kendi imajlarımızı yeşile çekmek

**Durum: sürüm 6 (2026-12-14). TL onayı (sürüm 6): 2026-12-14 — "Önce birleştir, sonra sunucu (Önerilen)".** Sürüm 6
aşama 1 teslim kapısının (`docs/denetim/2026-12-14-ggi-teslim.md`, sürüm 5 @ 840af37d ŞARTLI UYGUN) bulgu 1–2'sini
işler: adım 6b ikiye bölünür (6b yerel tarayıcı denetimi teslimden önce, 6c sunucu doğrulaması birleştirmeden sonra),
kabul ölçütü ve risk tarihi buna göre düzelir. Kod değiştirmez. Denetmen tasarım kapısı (6. tur) bekliyor. Sürüm 5
@ 840af37d tasarımda UYGUN (`docs/denetim/2026-12-14-ggi-tasarim-5.md`). Önceki sürümler ve TL sözleri: § Sürüm
geçmişi.

## Sayfa 1 — TL için

**TL isteği (2026-12-04):** gecelik güvenlik taraması kırmızısı için "ikisini ayrı ayrı planlayıp yapalım" (bu plan
güvenlik taraması). **2026-12-14:** "Şimdi yap + süreli istisna (Önerilen)". **2026-12-14 (sürüm 6):** "Önce
birleştir, sonra sunucu (Önerilen)" ve yerel tarayıcı denetimi için "Evet, yerelde koş (Önerilen)".

**Sürüm 6'da değişen (yalnızca bu):**
- Adım 6b ikiye bölündü. **6b (teslimden önce):** tarayıcı denetimi yerelde, yeni tarayıcı imajıyla koşulur; sonuç
  teslim kaydına girer, security kendi iki şartına bu sonuçla karar verir. Sorun çıkarsa iş durur. **6c (yeni,
  birleştirmeden sonra):** siz sunucuda güncellemeyi ve iki denetimi koşarsınız; sonuç teslim kaydına ek satır olur.
  Sorun çıkarsa düzeltme ana dalda, yeni bir kapıyla.
- Kabul ölçütünde "sunucuda temiz" 6c'ye geçti.
- Risk tarihi düzeldi: istisna satırları 12-30 sonuna kadar geçerli; adım 7 ve S2 için son gün 12-30.
- Adım 7a: yalnızca Debian satırları silinir, tarayıcının Ubuntu glibc satırı S2 planınındır.

**Ne:** Kendi derlediğimiz üç imaj (filigran, sandbox, sandbox tarayıcısı) gecelik taramada temiz çıksın.
- **Yapıldı:** tarayıcı imajı Playwright MCP 0.0.86 (adım 4, 4b, 4c), istisna kuralı ve dosyası (5a, 5b).
- **Kalan:** filigran ve sandbox imajında işletim sistemi paketleri derlemede iki hafta önceki Debian arşivinden
  güncellenir (anlık görüntü 2026-11-25). Sandbox'ta Pillow 12.3 → 13.0. İmaj sürümleri: filigran 2, sandbox 3.
- **Yeni (sürüm 5):** anlık görüntünün getiremediği bulgular bitiş tarihli istisna dosyasına girer. Hepsinin bitişi
  2026-12-31. Takipte (adım 7) anlık görüntü ileri alınır ve Debian istisnaları silinir.

**Neden (ölçüldü, 2026-12-13 gecelik koşusu):** filigran ve sandbox imajlarının her birinde 12 yüksek bulgu var.
Planın gidereceği 4 paket bulgusunun yanında bu kez glibc (12-08) ve OpenSSL (12-04) düzeltmeleri de çıktı. Bunlar
iki haftalık değil: OpenSSL 12-18'de, glibc 12-22'de dolduruyor. Sandbox'taki 29 Python bulgusunun 29'u da Pillow'dan
geliyor. Tarayıcının yeni imajı gece henüz taranmadı, çünkü gece ana dalı tarıyor. Yukarı akış kayıtlarından tahmin:
1 glibc bulgusu ve imajdaki npm aracının kendi paketlerinden yaklaşık 24 bulgu. Kesin liste daldaki ilk taramada
çıkar. 2026-12-14 ölçümünde 6 yüksek bulgulu Ubuntu imajı tarayıcı değil, Grafana Alloy (dış imaj).

**Kapsam dışı:** CI hızı (ayrı plan). Dış imajlar (K1). Gece taranmayan kendi imajlarımız (arka uç, voice-agent,
portal, voxcpm, sandboxd).

**Kararlar:** K1–K3 (2026-12-04) öneriyle kabul edildi: dış imajlar ayrı plan, tarih sabitli güncelleme, bitiş
tarihli istisna. **K4 (2026-12-14), "Şimdi yap + süreli istisna (Önerilen)":** adım 1–3 2026-11-25 anlık
görüntüsüyle şimdi yapılır. Kalan bulgular gerekçeli, pakete daraltılmış ve 2026-12-31 bitişli istisnaya girer.

**Açık sorular:**
- **S1 — Takip (anlık görüntüyü ileri alıp istisnaları silmek) nerede yapılsın?** Öneri: bu planın adım 7'si
  olsun, ayrı aşama ve ayrı teslim. 2026-12-23'ten sonra yapılır. Tasarımı bu sürümle onaylanır, yeniden plan ve
  tasarım turu gerekmez. Alternatif: "Sonraya" ya da yeni plan. Bu yol bir plan, bir onay ve bir tasarım turu daha
  ister; 12-31'e yetişme riski büyür.
- **S2 — Tarayıcı imajının istisnaları 12-31'de bitince ne olsun?** Bu bulgular Debian anlık görüntüsüyle kapanmaz.
  glibc düzeltmesi Playwright MCP 0.0.87'de var, ama o sürüm 12-24'te iki haftalık olur. npm aracının `tar`
  bulguları 0.0.87'de de sürüyor. Öneri: tarayıcıya da K4 uygulansın (12-31 bitişli istisna). 12-24'ten sonra ayrı
  bir plan açılsın: 0.0.87 tabanı (anayasa §8 hücresi değişir) ve imajdan kullanılmayan npm'nin kaldırılması. O plan
  12-31'e yetişmezse yalnızca tarayıcı satırlarının uzatılması sizin kararınız olur. Alternatif: npm kaldırmayı şimdi
  bu plana almak (yeni adım, security onayı, plan sürüm 6). Böylece tarayıcı istisnası yaklaşık 25 satırdan 1 satıra
  iner.

**Kabul ölçütü:** Daldan elle tetiklenen gecelik taramada "Kendi imajlarımız" işi yeşil. İstisna dosyasındaki her
satırın gerekçesi, paket daraltması ve 2026-12-31 bitişi var, testi yeşil. Teslimden önce tarayıcı denetimi yerelde
yeni tarayıcı imajıyla temiz, sonucu teslim kaydında ve security şartları kararlı (6b). Birleştirmeden sonra sandbox
denetimi ve tarayıcı denetimi sunucuda temiz (açıksa), sonucu teslim kaydında ek satır (6c). Aşama 2 (adım 7) sonunda
Debian satırları dosyada yok, tarama yine yeşil.

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Filigran imajı: tarih sabitli güncelleme, sürüm 2 | devops (danışılan voice-engineer, security) |
| 2 | Sandbox imajı: tarih sabitli güncelleme + Pillow 13, sürüm 3 | devops (veto security) |
| 3 | Sandbox servisinin varsayılan imaj adı → sürüm 3 | agent-engineer |
| 4, 4b, 4c | Tarayıcı imajı 0.0.86, araç tanımları, tarayıcı denetimi — **yapıldı** (f9361eff, bffd01dd, 552bbf26) | — |
| 5a, 5b | İstisna kuralı (ADR-079 ek 1) ve boş istisna dosyası — **yapıldı** (f5406bd2, 202b88c3) | — |
| 5c | İstisna: filigran ve sandbox'ın Debian bulguları (glibc, OpenSSL; 3 satır, 12-31) | devops (security danışılır) |
| 6a | Dalda elle tarama: Debian temiz mi, tarayıcının bulguları ne | yönetici (push ve tetikleme sizin onayınızla) |
| 5d | İstisna: tarayıcının ölçülen bulguları (12-31) | devops (security danışılır) |
| 6b | Dalda yeniden tarama yeşil; yerelde tarayıcı denetimi (yeni imaj), security kararı — teslimden önce | yönetici; yerel denetim: devops; karar: security |
| 6c | Birleştirmeden sonra sunucuda güncelleme ve iki denetim; sonuç teslim kaydına ek satır | TL; kayıt: yönetici |
| 7 (aşama 2) | 12-23'ten sonra anlık görüntü ileri, Debian satırları silinir, filigran 3 / sandbox 4 (S1'e bağlı) | devops (veto security), agent-engineer |

**Risk:**
- İstisna dosyası tek: aynı paket ve bulgu, dış imajlar taramasında da 12-31'e kadar gizlenir. O iş zaten kırmızı
  (K1).
- İstisna satırları 2026-12-30 sonuna kadar geçerli. 12-31'de dosyada satır kalırsa yalnızca gecelik iş değil, her
  push'taki kural testi de kırmızı olur (testte bitiş günü "geçmiş" sayılır). Bu bilinçli bir zorlama: adım 7 ve
  tarayıcı kararı (S2) için fiilî son gün 2026-12-30.
- Trivy bitiş gününü gece yarısı UTC'den sayar: 12-31 gecelik koşusu bu satırları artık uygulamaz.
- Sunucu doğrulaması (6c) birleştirmeden sonra: gVisor'a özgü bir sorun ana dalda görülür, düzeltme yeni kapıyla
  gelir. Yerel denetim (6b) aynı denemeleri runc ile önceden koşar.
- Yeni Debian / Ubuntu düzeltmesi yayımlandıkça tarama yeniden kırmızıya dönebilir. Aynı kuralla (anlık görüntü
  getiremiyorsa 12-31 bitişli satır) kapanır.
- Pillow ana sürüm atlaması sandbox'ta grafik ve PDF üretimini etkileyebilir; sandbox denetimiyle denenir.
- snapshot.debian.org yavaşlarsa o gece derleme kırmızıya dönebilir. Yeniden tetiklemek yeter.

## Teknik ek

### Bugün (ölçüldü, 2026-12-14; main 3e66e69b dala birleştirildi, dal HEAD 57b6a7ab)

- **Gecelik koşu 49123066641 (2026-12-13, `main` @ 4a10d2dd):** `own-images` ("Kendi imajlarımız (watermark,
  sandbox)") kırmızı, `##[error]Process completed with exit code 1`. Gece `main`'i tarar. `main`'de GGI yok, bu yüzden
  taranan tarayıcı imajı eski `hisar-sandbox-browser:1` (debian 12.15). Ham kayıt yöneticinin geçici dizininde
  (`own.log`, "Kendi" satırları).

| İmaj (koşuda) | Taban | Bulgu (HIGH / CRIT) | Paketler (kurulu → düzeltilmiş), kaynak |
|---|---|---|---|
| `hisar-watermark:1` | `python:3.12.15-slim@sha256:a6e34c59…` (debian 13.7) | debian 12 / 0; python-pkg 0 | apt, libapt-pkg7.0 3.0.3→3.0.4 (CVE-2026-109518, DSA-6607-1, 11-04); zlib1g →1:1.3.dfsg+really1.3.1-1+deb13u1 (CVE-2026-85091, DSA-6613-1, 11-07); libzstd1 →1.5.7+dfsg-1+deb13u1 (CVE-2026-124851, DSA-6657-1, 11-24); **libc-bin, libc6** 2.41-12+deb13u4→+deb13u6 (CVE-2026-136270, DSA-6693-1, 12-08); **libssl3t64, openssl, openssl-provider-legacy** 3.5.7-1~deb13u3→3.5.10-1~deb13u1 (CVE-2026-107494 ve CVE-2026-124709, ikisi de DSA-6682-1, 12-04) |
| `hisar-sandbox:2` | aynı | debian 12 / 0 (aynı 12); python-pkg 24 / 5 | `pillow` 12.3.0→13.0.0 (29 bulgu, `usr/local/lib/python3.12/site-packages/pillow-12.3.0.dist-info/METADATA`). **Pillow dışında bulgulu Python paketi yok** (23 Python hedefinin 22'si 0). |
| `hisar-sandbox-browser:1` (eski, `main`) | Playwright MCP 0.0.83 (debian 12.15) | debian 28 / 4; node-pkg 28 / 0 | adım 4 bu imajı değiştirdi; dalda `:2` |

- **OpenSSL'de iki CVE var** (yönetici notunda bir tane geçiyordu): CVE-2026-107494 ve CVE-2026-124709. Üç paketin
  üçünde de ikisi birden çıkıyor.
- **Debian tarihleri** (`salsa.debian.org/security-tracker-team/security-tracker` `data/DSA/list`, 2026-12-14):
  DSA-6693-1 glibc `[08 Dec 2026]` trixie 2.41-12+deb13u6. DSA-6682-1 openssl `[04 Dec 2026]` trixie
  3.5.10-1~deb13u1. İki hafta: OpenSSL 12-18, glibc 12-22. `APT_SNAPSHOT=20261125T120000Z` ikisini de getirmez.
  Apt, zlib ve zstd düzeltmelerini getirir (11-04, 11-07, 11-24 ≤ 11-25).
- **`hisar-sandbox-browser:2` (Playwright MCP v0.0.86) tahmini.** İmaj çekilmeden yalnızca kayıtlardan ölçüldü:
  - MCR yapılandırma geçmişi (`/v2/playwright/mcp/manifests/v0.0.86-amd64` → config blob): `ubuntu:noble` tabanı
    2026-11-10, imaj 2026-11-18T19:32Z. Yukarı akış `RUN` adımı derlemede `apt-get update && apt-get upgrade -y`
    yapıyor, yani Ubuntu paketleri 11-18 durumunda. `NODE_VERSION=26.13.1`.
  - Launchpad `getPublishedSources` (noble, primary):
    - apt 2.8.4ubuntu0.1 Security 2026-11-04: düzeltilmiş.
    - glibc 2.39-0ubuntu8.12 (11-12) kurulu, 8.13 Security 2026-12-08: CVE-2026-136270 bu sürümün changelog'unda.
      **Bulgu kalır** (libc-bin, libc6).
    - openssl 3.0.13-0ubuntu3.16 (09-29) kurulu: CVE-2026-84782 düzeltilmiş. 3.18 (12-02) CVE-2026-107493 / 107496 /
      121482 / 84786'yı düzeltiyor. Bunlar Debian taramasında HIGH çıkmadı, Ubuntu önceliği tarama ile kesinleşir.
      CVE-2026-107494 / 124709 QUIC'e ait; 3.0'da QUIC yok.
  - Node 26.13.1 içindeki npm 11.20.0 (`nodejs.org/dist/index.json`). `npm/cli@v11.20.0` `package-lock.json`:
    tar 7.5.22, undici 6.28.0, brace-expansion 5.0.9, ip-address 10.5.0. `:1` koşusundaki düzeltilmiş sürümlere göre
    kalan bulgular: **tar 18** (CVE-2026-73566 hariç hepsi; 8.0.0 / 8.0.2 / 7.5.24 ister), **undici 4**
    (CVE-2026-109383, -109869, -19534, -87018), **brace-expansion 2** (CVE-2026-102276, -102278). ip-address 0. Yol
    `usr/local/lib/node_modules/npm/node_modules/<paket>/package.json`. npm çalışma anında kullanılmıyor:
    `infra/sandbox/browser/start.mjs` yalnızca `node /app/cli.js` başlatıyor, izin listesi 11 araç
    (`browser_tools.json`).
  - **Tahmin: 1 + 24 = 25 satır.** Kesin liste adım 6a taramasından gelir.
  - Yönetici notundaki Ubuntu imajı (apt 2.8.3, libc-bin 2.39-0ubuntu8.9, libssl3t64 3.0.13-0ubuntu3.15; 6 HIGH)
    `grafana/alloy:v1.20.1@sha256:2aa2099a…` (dış imaj, aynı koşunun `images` işi). v0.0.86 değil. Diğer Ubuntu dış
    imajı `ubuntu/squid:6.6-24.04_edge` (8 HIGH).
  - Yukarı akışta v0.0.87 (MCR etiketi var): imaj 2026-12-10T23:34Z, taban noble 11-23, `apt-get upgrade`, Node
    26.15.0 (npm 11.21.3: tar 7.5.22, undici 6.29.1, brace-expansion 5.0.12). 12-24'te iki haftalık. glibc 8.13
    yayımı (12-08) imajdan önce, yani glibc düzeltilmiş. tar 18 bulgusu sürüyor.
- **Trivy istisna eşlemesi (v0.75.0 kaynağı):**
  - `pkg/result/ignore.go:88-95`: `Match`, satır `id` + `paths` + `purls` üçü birden tutunca uygulanır (VE).
  - `:104-116`: `paths` doublestar kalıbı, imaj içi paket yolu.
  - `:118-128` ve `pkg/purl/purl.go:270-295`: purl'de tür / ad alanı / ad birebir. Sürüm boşsa her sürüm tutar.
  - `:131-140`: `expired_at` `clock.Now`'dan önceyse satır düşer.
- **İstisna dosyası bugün:** `infra/security/trivyignore.yaml` `vulnerabilities: []` (202b88c3); başlıkta kurallar ve
  `Daraltılamaz: ` öneki. Test `backend/tests/test_pip_audit_ignore.py`:
  - `:66-81` `_end_date_problems`: bitiş < bugün → "geçmiş"; > bugün + 45 → kırmızı. YAML tarihi `date` ya da
    ISO metin olabilir.
  - `:85-106` `trivy_ignore_problems`.
  - `:109-112` `test_trivy_ignore_file_follows_adr079_annex1`: canlı dosyayı bugünün tarihiyle denetler.
  - `:122-136` kırmızı örnekler; `:139-151` kapsam.
- **Kural metni yürürlükte:** ADR-079 ek 1 `docs/adr/README.md:3448`; §8 tarayıcı hücresi `docs/ANAYASA.md:602`
  (0.0.86); ADR-078 ek 1 `docs/adr/README.md:3428`.
- **Main birleştirmesinden sonra yeniden ölçülen atıflar** (`git grep -n "hisar-watermark:\|hisar-sandbox:[0-9]\|hisar-sandbox-browser:[0-9]"`,
  `git grep -n "python:3.12" -- ':!docs/planlar' ':!docs/denetim'`):
  - `infra/compose.yml:1087` `hisar-watermark:1`, `:1160` `${SANDBOX_IMAGE:-hisar-sandbox:2}`, `:1168` tarayıcı `:2`,
    `:332` mcp-demo Python özeti.
  - `.github/workflows/security-nightly.yml:74` üç etiket, `:55-56` ve `:77-78` `--ignorefile`.
  - `infra/Makefile:114` (sandbox + tarayıcı), `:147` (tarayıcı denetimi), `:167` (`k8s_escape_check.py` sandbox).
  - `infra/sandbox/k8s/sandbox-service.yaml:26,28`; `infra/sandbox/k8s_escape_check.py:23`;
    `infra/security/scan.sh:36`.
  - `backend/apps/sandbox_service/config.py:9`.
  - `backend/tests/test_images_pinned.py:15,16,20`; `backend/tests/test_pip_audit_ignore.py:58`.
  - `docs/08-dagitim.md:154` (`hisar-sandbox:2`), `:227` (tarayıcı `:2`), `:704-716` Gecelik Trivy paragrafı.
  - `infra/sandbox/Dockerfile:5` taban, `:19` `LABEL hisar-sandbox.image="2"`.
- **Python taban özeti değişmedi:** `a6e34c598f24…` sekiz yerde aynı: `backend/Dockerfile:6,17`,
  `infra/voice-agent/Dockerfile:6,23`, `infra/watermark/Dockerfile:6,21`, `infra/sandbox/Dockerfile:5`,
  `infra/compose.yml:332`. `test_python_base_is_one_digest_everywhere` (`test_images_pinned.py:109`): compose +
  `DOCKERFILES` (`:77-78`, yedi dosya, voxcpm dahil). Plan bu tabanı esas alır.
- **Fikstür değerleri değişmez:** `backend/tests/contracts/sandbox/test_sandboxes.py:46`,
  `backend/tests/modules/sandbox/test_agent_sandbox.py:18,273,281` (`hisar-sandbox:2`, `hisar-sandbox-browser:1`)
  `k8s.Images(...)`'a test kendi değerini verir; compose ile karşılaştırılmaz.
- **Pillow:** `backend/uv.lock:1439-1440` `pillow 13.0.0`; `infra/sandbox/requirements.txt:667` `pillow==12.3.0`
  (geçişli). `requirements.in`'de Pillow yok. Üretme komutu `requirements.txt` 1. satırda.
- **Sunucu:** `infra/host/update.sh:187` `make up-app`; `:245` `sandbox-check`, `:247` `sandbox-browser-check`
  (açıksa).
- **Sandbox imaj adı ve `.env` (sürüm 6, HEAD 00792b81):** `infra/compose.yml:1160` `${SANDBOX_IMAGE:-hisar-sandbox:3}`,
  `infra/Makefile:114,167` aynı varsayılan. `.env`'de `SANDBOX_IMAGE` yazılıysa varsayılanı ezer; sunucuda eski `:2`
  kalmışsa 6c yeni imajı denemez.
- **Aşama 1 teslim kapısı (sürüm 6 kaydı):** `docs/denetim/2026-12-14-ggi-teslim.md` ŞARTLI UYGUN. Bulgu 1: 6b
  sırası plan sürümü ister. Bulgu 2: security şart 1–2 (`2026-12-04-ggi-security-adim4.md`,
  `2026-12-04-ggi-security-4c.md` §2) için `:2` ile tarayıcı denetimi koşulmadı. TL kararı
  `2026-12-14-tl-karar-GGI-6b.md`. Canlı kural testi (ORTA-1 sonrası) bitiş günü `end <= today` için "geçmiş" der.
- **Yerel araç:** `trivy` kurulu değil. Asıl ölçüm dalda `workflow_dispatch` ile (`security-nightly.yml:13`).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Debian paket düzeltmeleri | (a) `python:3.12.15-slim` yeniden basımı (10-22); (b) `python:3.12.16-slim` (11-28); (c) apt'nin kendi anlık görüntü seçimi `apt-get -S <ID>`; (d) sabitsiz `apt-get upgrade` | (c), değişmedi (sürüm 2 gerekçesi; § Tasarım). |
| Anlık görüntünün getiremediği Debian düzeltmeleri (glibc 12-08, OpenSSL 12-04) | (a) anlık görüntüyü bugün ileri almak; (b) K3 / ADR-079 ek 1 istisnası; (c) bekleyip adım 1–3'ü 12-23'ten sonra yapmak | (b) + takip (adım 7). TL K4. (a) iki hafta kuralını (§7.14) çiğner. (c) Pillow'un 5 kritik bulgusunu ve apt / zlib / zstd'yi 10 gün daha bekletir. |
| Tarayıcı (Ubuntu) düzeltmeleri | Taban 0.0.86 olduğu gibi; 0.0.87 (12-10, 12-24'te iki haftalık); derlemede `-S` (noble arm64 `ports.ubuntu.com` snapshot sunucusunda yok; sürüm 2 denetmen ölçümü) | 0.0.86 + istisna (S2 önerisi). 0.0.87 iki haftalık değil, ayrıca §8 hücresini değiştirir. |
| Tarayıcıdaki npm'nin kendi paketleri | 0.0.87 (npm 11.21.3 de tar 7.5.22); istisna; imajdan npm'yi silmek | Bu sürümde istisna (TL K4). npm'yi silmek kalıcı ama yeni tasarım: S2 sorusu (ADR-102 madde 5). |
| Sandbox Pillow | 13.0.0 (arka uçta kurulu) | `requirements.in`'e `pillow==13.0.0` (gerekçeli yorum) + yeniden üretim. Yeni bağımlılık değil. |
| İstisna daraltma | `purls` (sürümsüz / sürümlü), `paths`, `Daraltılamaz:` | Debian ve Ubuntu satırı: sürümsüz `purls` (`pkg:deb/<distro>/<ikili paket>`). Sürümlü purl seçilmedi: anlık görüntü ara sürüm kurarsa satır tutmaz. npm satırı: `paths` (tam `package.json` yolu) + `purls` `pkg:npm/<ad>` (ikisi VE). `Daraltılamaz:` gerekmez. |
| Kendi kodumuz (§6 madde 0) | `trivy_ignore_problems` (5b) | Test aynen kullanılır. Yeni yardımcı ya da ayrıştırıcı yok. |
| Yerel tarama | `trivy` kurulu değil; `docker run aquasec/trivy:0.75.0@…`; `workflow_dispatch` | Dalda `gh workflow run security-nightly.yml --ref claude/ggi`. amd64, CI ile aynı. Push ve tetikleme TL onayıyla. |

### Etki haritası (§10)

Arama: § Bugün'deki iki `git grep` ile `git grep -n "trivyignore" -- . ':!docs/planlar' ':!docs/denetim'`.

| Değişen ad | Tüketici | Güncelleyen (adım) |
|---|---|---|
| `hisar-watermark:1` → `:2` | `infra/compose.yml:1087`, `security-nightly.yml:74`, `test_images_pinned.py:20`, `test_pip_audit_ignore.py:58` | devops (1) |
| `hisar-sandbox:2` → `:3` | `infra/compose.yml:1160`, `infra/Makefile:114,167`, `sandbox-service.yaml:26`, `k8s_escape_check.py:23`, `scan.sh:36`, `security-nightly.yml:74`, `test_images_pinned.py:15`, `test_pip_audit_ignore.py:58`, `docs/08-dagitim.md:154`, `infra/sandbox/Dockerfile:19` `LABEL` | devops (2) |
| aynı | `backend/apps/sandbox_service/config.py:9` | agent-engineer (3) |
| aynı | sandbox test fikstürleri (§ Bugün) | değişmez, çünkü değer testin kendisinin |
| `docs/adr/README.md:2415` "imaj `hisar-sandbox:2`" | ADR-042 tarihçesi | değişmez (tarihsel kayıt) |
| `infra/security/trivyignore.yaml` satırları (davranış: o paket + bulgu imaj taramalarında 12-31'e dek yok sayılır) | `security-nightly.yml` `images` ve `own-images`, `scan.sh` imaj adımı (aynı dosyayı okur; dış imajlarda da aynı paket + bulgu gizlenir); `test_pip_audit_ignore.py:109-112` (canlı dosya, bugünün tarihi) | devops (5c, 5d; silme 7a). docs/08 `:704-716` değişmez, çünkü genel kural paragrafı, satır listesi yok. ADR-079 ek 1 değişmez: kural 1–3'e uygun. |
| `APT_SNAPSHOT` `20261125T120000Z` → ≥ `20261208…` | `infra/watermark/Dockerfile`, `infra/sandbox/Dockerfile` (adım 1–2'nin `ARG`'ı) | devops (7a) |
| `hisar-watermark:2` → `:3`, `hisar-sandbox:3` → `:4` | adım 1–2 satırlarıyla aynı tüketiciler; `config.py:9` | devops (7a), agent-engineer (7b) |
| Python taban özeti | § Bugün, sekiz yer | değişmez (K2 tabanı korur) |
| Davranış: sandbox imaj içeriği (Pillow 13) | sandbox'ta kullanıcı kodu (matplotlib, reportlab); sözleşme ya da şema yok | devops (2), `make sandbox-check` |
| Saklanan veri / dış yüzey | yok | — |
| Sunucu | `update.sh:187` `make up-app` imajları derler, kümeye yükler, `:245,247` denetimleri koşar | TL (6c; aşama 2'de yeniden) |

Test dosyaları (`test_images_pinned.py`, `test_pip_audit_ignore.py`) test-engineer yolundadır. Etiketi değiştiren
sahip aynı commit'te testini günceller (team-workflow › Testi kim yazar). Etiket aynı commit'te değişmezse test
kırılır. Adım 4 ve 5b'deki sahiplik kararı aynen uygulanır.

### Tasarım

- Modül etkisi yok. Değişiklik altyapıda (`infra/`, `.github/`). Tek kod satırı `sandbox_service` yapılandırma
  varsayılanı.
- **Desen (Dockerfile, son aşama, kök kullanıcıyla; sürüm 2'den aynen):**
  `ARG APT_SNAPSHOT=20261125T120000Z`, ardından tek `RUN`, `&&` zinciri:

  ```dockerfile
  RUN apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false update \
   && apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false -y upgrade \
   && rm -rf /var/lib/apt/lists/*
  ```

  - `Check-Valid-Until=false` yalnızca `-S` ile, yalnızca bu iki komutta kullanılır; imajın apt yapılandırmasına
    yazılmaz.
  - Hata yüksek sesle: `| tail`, `|| true` ya da `set +e` yok.
  - Desen yalnızca filigran (son aşama) ve sandbox'ta (mevcut `RUN`'dan önce); tarayıcıda yok.
  - Yama değildir; gerekçe (apt.conf(5) `Check-Valid-Until`, snapshot.debian.org belgesi, imza ve hash doğrulaması
    sürer) sürüm 2'den aynen geçerli.
  - Veto: adım 2 (ve 7a) `security` onayı ister; adım 1'de `security` danışılır.
- **İstisna satırları (5c, harfiyen; `infra/security/trivyignore.yaml`, `vulnerabilities: []` yerine).** Statement
  ADR-079 ek 1 kural 2'yi karşılar: neden şimdi kurulamıyor, hangi sürümle kapanacak.

  ```yaml
  vulnerabilities:
    - id: CVE-2026-136270
      purls: [pkg:deb/debian/libc-bin, pkg:deb/debian/libc6]
      statement: >-
        glibc 2.41-12+deb13u6 (DSA-6693-1, 2026-12-08) iki haftalık değil (§7.14); APT_SNAPSHOT 20261125T120000Z
        getirmez. hisar-watermark ve hisar-sandbox; GGI adım 7 (anlık görüntü >= 20261208, 2026-12-22 sonrası) kapatır.
      expired_at: 2026-12-31
    - id: CVE-2026-107494
      purls: [pkg:deb/debian/libssl3t64, pkg:deb/debian/openssl, pkg:deb/debian/openssl-provider-legacy]
      statement: >-
        openssl 3.5.10-1~deb13u1 (DSA-6682-1, 2026-12-04) iki haftalık değil (§7.14); APT_SNAPSHOT 20261125T120000Z
        getirmez. hisar-watermark ve hisar-sandbox; GGI adım 7 kapatır.
      expired_at: 2026-12-31
    - id: CVE-2026-124709
      purls: [pkg:deb/debian/libssl3t64, pkg:deb/debian/openssl, pkg:deb/debian/openssl-provider-legacy]
      statement: >-
        openssl 3.5.10-1~deb13u1 (DSA-6682-1, 2026-12-04) iki haftalık değil (§7.14); APT_SNAPSHOT 20261125T120000Z
        getirmez. hisar-watermark ve hisar-sandbox; GGI adım 7 kapatır.
      expired_at: 2026-12-31
  ```

- **Tarayıcı satırları (5d, kalıp; liste adım 6a'dan).** S2 öneriyle kabul edilirse yazılır. Bir bulgu = bir satır
  (Trivy `id` başına eşler).
  - Ubuntu paketi:
    `{id, purls: [pkg:deb/ubuntu/<ikili paket>, …], statement: "<paket> <düzeltilmiş> (<USN / Launchpad tarihi>)
    Playwright MCP 0.0.86 tabanında yok; iki haftalık taban yok (0.0.87 2026-12-24). hisar-sandbox-browser; S2
    planı kapatır.", expired_at: 2026-12-31}`.
  - npm paketi:
    `{id, paths: [usr/local/lib/node_modules/npm/node_modules/<paket>/package.json], purls: [pkg:npm/<paket>],
    statement: "Playwright MCP 0.0.86 imajındaki npm 11.20.0'ın kendi bağımlılığı (<paket> <kurulu>, düzeltme
    <sürüm>); çalışma anında kullanılmaz (start.mjs yalnızca node /app/cli.js); yukarı akış npm'i güncellemedi.
    hisar-sandbox-browser; S2 planı kapatır.", expired_at: 2026-12-31}`.
- **Yazılmayacak satır:** tarayıcıda düzeltmesi iki haftalık bir tabanda bulunan bulgu. Yapılacak: o tabana geçiş,
  TL sorusu (sürüm 2 kuralı). Debian'da düzeltmesi 20261125 anlık görüntüsünde bulunan bulgu da yazılmaz: desen onu
  zaten kurar. Kurmuyorsa dur, devops yöneticiye bildirir.
- **Adım 7 anlık görüntü seçimi.** ID, glibc 2.41-12+deb13u6'yı ve openssl 3.5.10-1~deb13u1'i içeren en erken anlık
  görüntü olur; commit günü en az 14 günlük olmalı. Öneri `20261209T000000Z` (DSA-6693 yayımından sonra kesin;
  2026-12-23 00:00 UTC'den sonra geçerli). devops şu komutla doğrular: `python:3.12.15-slim@…` tabanında
  `apt-get -S <ID> -o Acquire::Check-Valid-Until=false update && apt-cache policy libc6 libssl3t64` (yerel taban
  zaten var, yeni imaj çekilmez).

### Adımlar (adım başı commit)

**Aşama 1 (şimdi).**

1. **devops — filigran.**
   - Dosyalar: `infra/watermark/Dockerfile` (desen, `ARG APT_SNAPSHOT=20261125T120000Z`, son aşama),
     `infra/compose.yml:1087`, `security-nightly.yml:74`, `test_images_pinned.py:20`, `test_pip_audit_ignore.py:58`.
   - Test: `cd backend && uv run pytest -q tests/test_images_pinned.py tests/test_pip_audit_ignore.py`;
     `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`.
   - Yerel: `docker compose --profile app build watermark` + konteyner sağlık denetimi. Derleme günlüğünde
     `apt-get upgrade` apt 3.0.4, zlib1g +deb13u1, libzstd1 +deb13u1 kurmalı.
   - Belge: docs/08'de filigran etiketi geçmiyor, değişmez.
   - İleti: `Güvenlik danışması:` satırı.
2. **devops — sandbox (veto security).**
   - Dosyalar: `infra/sandbox/{Dockerfile,requirements.in,requirements.txt}` (Pillow 13.0.0, desen, `LABEL` 3) ve etki
     haritasındaki devops satırları.
   - Test: adım 1'in iki testi; `make sandbox-image`, `make sandbox-cluster-images`, `make sandbox-check` (yerel k3d).
   - Belge: `docs/08-dagitim.md:154`.
   - security onayı commit başına.
3. **agent-engineer — `backend/apps/sandbox_service/config.py:9`** → `hisar-sandbox:3`.
   - Test: `cd backend && uv run pytest -q tests/modules/sandbox tests/contracts/sandbox tests/test_architecture.py`.
5c. **devops — Debian istisnaları (security danışılır).**
   - Dosya: `infra/security/trivyignore.yaml`, § Tasarım'daki üç satır harfiyen. Başlık yorumu değişmez.
   - Test (§9 kural testi; yeni test yazılmaz, 5b'nin testi canlı dosyayı denetler):
     `uv run pytest -q tests/test_pip_audit_ignore.py`. Üç satırın gerekçesi, daraltması ve 12-31 bitişi yeşil.
   - Elle kırmızı deneme: bir satırda `expired_at: 2026-12-01` → `test_trivy_ignore_file_follows_adr079_annex1`
     kırmızı, sonra geri alınır; sonuç iletide.
   - Önkoşul: adım 1–2 commit'lendi (satırlar o imajları anar).
   - İleti: `Güvenlik danışması:` (sandbox satırı, ADR-079 ek 1 kural 2).
6a. **Yönetici — dalda tarama 1.**
   - TL onayıyla `claude/ggi` push edilir, `gh workflow run security-nightly.yml --ref claude/ggi`.
   - Beklenen: `hisar-watermark:2` ve `hisar-sandbox:3` için 0 HIGH / CRIT. Debian satırları uygulanır, Pillow 13.
   - Tarayıcı `:2` bulgu listesi koşu kaydından çıkarılır ve § Bugün'deki tahminle karşılaştırılır. Fark varsa
     5d'nin görev özetine yazılır.
   - Filigran / sandbox'ta beklenmeyen bulgu: anlık görüntü getiremiyorsa aynı kalıpla 5c'ye satır eklenir
     (security). Getirebiliyorsa dur (desen kurmadı).
5d. **devops — tarayıcı istisnaları (security danışılır; S2 kabulüne bağlı).**
   - Dosya: `trivyignore.yaml`, 6a listesindeki her bulgu için § Tasarım kalıbıyla bir satır.
   - Test: `uv run pytest -q tests/test_pip_audit_ignore.py`.
   - İleti: satır sayısı ve koşu numarası.
6b. **Doğrulama (teslimden önce).**
   - TL onayıyla push, `gh workflow run … --ref claude/ggi`. `own-images` yeşil olmalı.
   - **Yerel tarayıcı denetimi (devops; TL: "Evet, yerelde koş (Önerilen)").** Yerel k3d (runc),
     `hisar-sandbox-browser:2` ile `make sandbox-browser-check`.
   - Tam çıktı teslim kaydına girer (yönetici yazar):
     - şema üst küme satırı;
     - her `bilgi` satırı (sürüm 4 teslim notu 4);
     - üç loopback denemesinin sonucu;
     - düz HTTP denemesinin sonucu (`2026-12-04-tl-karar-ggi-duz-http.md`);
     - "imaj ortamında loopback atlatma ayarı yok" satırı.
   - Security bu çıktıyla şart 1–2'ye karar verir. Aynı kayıtta gVisor / sunucu doğrulamasının 6c'ye kalmasını kabul
     eder ya da reddeder. Karar `Güvenlik onayı:` ile teslim kaydına girer.
   - Sürüm 4 teslim notu 3'ün yerel kısmı (kümede SAPMA işi durdurur) bu koşuyla doğrulanır.
   - **SAPMA ya da erişilebilir loopback çıkarsa iş durur.** Kural gevşetilmez; devops yöneticiye bildirir, düzeltme
     yeni plan sürümüyle.
   - Aşama 1 teslim kapısı (auditor) → TL onayıyla birleştirme.
6c. **Sunucu doğrulaması (birleştirmeden sonra; TL: "Önce birleştir, sonra sunucu (Önerilen)").**
   - Dağıtımdan önce TL, `.env`'de `SANDBOX_IMAGE`'ın açıkça yazılı olup olmadığına değeri basmadan bakar:
     `grep -c '^SANDBOX_IMAGE=' infra/.env` (0 beklenir). 1 ise `grep -c '^SANDBOX_IMAGE=hisar-sandbox:2$' infra/.env`
     ile eski etiket mi bakılır. Eski etiketse satır kaldırılır ya da `:3` yapılır, sonra dağıtım.
   - TL `update.sh` koşar, ardından `make sandbox-check` ve `make sandbox-browser-check` (gVisor). Tarayıcı sunucuda
     kapalıysa (`BROWSER_ENABLED=false`) `make sandbox-browser-check` elle koşulur.
   - Beklenen: iki denetim temiz (şema üst küme, üç loopback denemesi reddedildi, düz HTTP reddedildi, imaj ortamında
     atlatma ayarı yok).
   - Sonuç teslim kaydına ek satır olarak girer (yönetici yazar): `<-loopback>` ampirik doğrulaması gVisor'da,
     sürüm 4 teslim notu 3'ün sunucu kısmı.
   - **SAPMA çıkarsa** kural gevşetilmez; düzeltme main'de, yeni plan sürümü ya da yeni plan ve yeni kapıyla.

**Aşama 2 (S1 öneriyle kabul edilirse; en erken 2026-12-23, en geç 2026-12-30).**

7a. **devops (veto security).**
   - `infra/watermark/Dockerfile` ve `infra/sandbox/Dockerfile`'da `APT_SNAPSHOT` → § Tasarım › Adım 7 ID.
   - Sürüm: filigran `:3`, sandbox `:4` (`LABEL 4`). Tüketiciler etki haritasındaki adım 1–2 satırlarıyla aynı.
   - `trivyignore.yaml`'dan üç Debian satırı silinir: yalnızca `pkg:deb/debian/` purl'lü satırlar. Tarayıcı
     satırları S2 planının işi; Ubuntu glibc satırı (`pkg:deb/ubuntu/…`) Debian satırıyla aynı `id`'yi
     (CVE-2026-136270) taşısa da silinmez, S2 planınındır (teslim önerisi).
   - Test: adım 1–2 ile aynı; `make sandbox-check` yerel.
   - Belge: `docs/08-dagitim.md:154`.
7b. **agent-engineer.** `config.py:9` → `hisar-sandbox:4`. Test: adım 3 ile aynı.
7c. **Yönetici.** Dalda tarama yeşil (Debian satırları olmadan), sunucuda `update.sh`, aşama 2 teslim kapısı.

### Anayasa / ADR etkisi

Yok. ADR-079 ek 1, §8 tarayıcı hücresi ve ADR-078 ek 1 yürürlükte (5a, f5406bd2). Sürüm 5'in satırları ek 1'in kural
1–3'üne uyar: 2026-12-14 + 17 gün ≤ 45; daraltmalı; yalnızca imaj taramaları. S2'nin ayrı planı (0.0.87) §8
hücresini ve ADR-078'i değiştirir. Bu planın işi değildir.

### Doğrulama

- `backend-gates`: `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` ve adımlardaki hedefli
  pytest.
- Teslim kapısı öncesi tek tam koşu (`uv run --frozen pytest -q`).
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış koduyla.
- Dalda `workflow_dispatch` (6a, 6b; aşama 2'de 7c). Yerel `make sandbox-browser-check` (6b), sunucuda iki denetim
  (6c; aşama 2'de 7c). Görsel doğrulama yok. Teslim kapısı: auditor, aşama başına.

### İzleme

| İstek | Madde |
|---|---|
| "ikisini ayrı ayrı planlayıp yapalım" (güvenlik taraması) | Bu plan; CI hızı kapsam dışı |
| Bulgu → imaj eşlemesi, kök neden | § Bugün (koşu 49123066641 tablosu), Debian tarihleri |
| Düzeltme: derlemede tarih sabitli güncelleme, iki hafta kuralı | K2, § Tasarım › Desen |
| Dış imajlar ayrı kapsam | K1 |
| İstisna mekanizması | K3, 5a, 5b (yapıldı) |
| "Yeni alanı açma, kontrolü ayarla" / "En çok 45 gün" / "Onayla" (2026-12-04) | 4b, 4c, 5a, 5b (yapıldı) |
| "Şimdi yap + süreli istisna (Önerilen)" (2026-12-14) — adım 1–3 20261125 anlık görüntüsüyle şimdi | K4, adım 1–3 (`APT_SNAPSHOT=20261125T120000Z`) |
| — kalan bulgular `trivyignore.yaml`'a, ADR-079 ek 1'e harfiyen, gerekçeli, daraltılmış, `expired_at` 2026-12-31 | § Tasarım › İstisna satırları, adım 5c / 5d, Anayasa / ADR etkisi |
| — gecelik tarama yeşil, dalda `workflow_dispatch` ile doğrulama adım 6'da | Kabul ölçütü, adım 6a / 6b |
| — takip: 12-22 sonrası `APT_SNAPSHOT` ≥ 20261208, istisnalar silinir; daha az iş olan yer | S1, adım 7 (aşama 2), § Tasarım › Adım 7 |
| Yönetici: Pillow dışında Python paketi var mı | § Bugün (yok) |
| Yönetici: Ubuntu 6 HIGH imajı v0.0.86 mı | § Bugün (değil, `grafana/alloy`); tarayıcı tahmini; S2 |
| Yönetici: main birleştirmesinden sonra atıfları yeniden ölç; taban özeti | § Bugün (atıflar, Python özeti değişmedi), Etki haritası |
| "Önce birleştir, sonra sunucu (Önerilen)" (2026-12-14) | Adım 6c, kabul ölçütü, risk |
| "Evet, yerelde koş (Önerilen)" (2026-12-14) | Adım 6b yerel tarayıcı denetimi |

### Şart ve teslim notu → madde

Sürüm 1–4 kayıtlarının şartları sürüm 4'te işlendi (git: d1d48421 § Şart tabloları). Sürüm 4 kaydında şart yok.
Teslim notları:

| Not (`2026-12-04-ggi-tasarim-4.md`) | Durum / madde |
|---|---|
| 1 — 5b daraltmasız satır öneki, kırmızı örnekler | yapıldı (202b88c3); 5c ve 5d aynı testle denetlenir |
| 2 — 4b beklenti yeni metinden | yapıldı (bffd01dd) |
| 3 — 4c üst küme, iç içe şema birebir; adım 6 SAPMA işi durdurur | yerel kısmı 6b, sunucu kısmı 6c |
| 4 — fazla araçların `bilgi` satırları teslim kaydına | 6b |

Aşama 1 teslim kaydı (`2026-12-14-ggi-teslim.md`, sürüm 5 @ 840af37d, ŞARTLI UYGUN):

| Bulgu / öneri | Madde |
|---|---|
| 1 — 6b sırası ve kabul ölçütü plan sürümü ister | sürüm 6: 6b / 6c bölünmesi, kabul ölçütü |
| 2 — security şart 1–2: `:2` ile tarayıcı denetimi, tam çıktı teslim kaydına | 6b yerel tarayıcı denetimi, security kararı |
| Öneri — Risk'teki "2027-01-01"; son gün 12-30 | Risk |
| Öneri — 7a yalnızca `pkg:deb/debian/` satırlarını siler, Ubuntu satırı S2'nin | 7a |
| Öneri — `Güvenlik danışması:` satır biçimi (tarih, rol öneki) | sonraki commit'lerde `d22b8a8f` biçimi (plan metni değişmez) |

### Sonraya (plan dışı)

- `BrowserTools.run` model argümanlarını şemaya karşı doğrulamıyor (security DÜŞÜK). agent-engineer için ayrı soru.
- Sunucu tarafında ikinci savunma hattı: `HttpMcpRelay`'de `tools/call` adını izin listesine göre süzmek. (C) türü TL
  sorusu.
- §8 hücrelerinden sürüm numarasının kaldırılması: denetmenin ayrı TL sorusu.
- S2 öneriyle kabul edilirse: tarayıcı planı (Playwright MCP 0.0.87, imajdan npm'nin kaldırılması, tarayıcı
  satırlarının silinmesi), 2026-12-24'ten sonra.

### Sürüm geçmişi

- Sürüm 1 (2026-12-04) @ cb9182b0: ilk taslak. ŞARTLI UYGUN. TL: "Girmesin, ayrı plan (Önerilen)" / "Tarih sabitli
  güncelleme (Önerilen)" / "Evet, bitiş tarihli (Önerilen)".
- Sürüm 2 (2026-12-04) @ 2b8d15c3: (C) denetmen şartları: `Check-Valid-Until=false` ve gerekçesi; tarayıcıda derleme
  içi güncelleme yok; `APT_SNAPSHOT`; ADR-079 ek 1 taslağı. UYGUN. TL: "Evet, sürüm 2 (Önerilen)".
- Sürüm 3 (2026-12-04) @ 25d78647: (C) 4b, 4c; adım 6 sunucu denetimi; ADR-079 ek 1 düzeltmeleri; 5a paketi. UYGUN.
  TL: "Yeni alanı açma, kontrolü ayarla (Önerilen)" / "En çok 45 gün (Önerilen)" / "Onayla (Önerilen)".
- Sürüm 4 (2026-12-04) @ d1d48421: (C) 4c kural metinleri security görüşüyle; adım 6'ya `<-loopback>` doğrulaması.
  UYGUN. TL: "Evet, sürüm 4 (Önerilen)".
- Sürüm 5 (2026-12-14) @ 840af37d: (C) koşu 49123066641 ölçümü. Kalan adımlar ve 5c / 5d (glibc, OpenSSL ve tarayıcı bulguları
  için 2026-12-31 bitişli istisna; TL K4) eklendi. Adım 6, 6a / 6b'ye bölündü. Aşama 2 (adım 7: anlık görüntü ileri,
  Debian satırları silinir, filigran 3 / sandbox 4) eklendi. Main birleştirmesi sonrası atıflar yeniden ölçüldü
  (Python taban özeti değişmedi). Yapılmış adımların metni kısaltıldı (kod ve kayıtlar git'te). Açık sorular S1, S2.
  Tasarımda UYGUN; aşama 1 teslim kapısı ŞARTLI UYGUN (`2026-12-14-ggi-teslim.md`).
- Sürüm 6 (2026-12-14): (C) teslim kapısı bulgu 1–2. 6b ikiye bölündü: yerel tarayıcı denetimi `:2` ile teslimden
  önce (security şart 1–2), yeni 6c sunucu doğrulaması birleştirmeden sonra (`.env` `SANDBOX_IMAGE` denetimi dahil).
  Kabul ölçütü buna göre; Risk tarihi 12-30; 7a yalnızca `pkg:deb/debian/` satırları. TL: "Önce birleştir, sonra
  sunucu (Önerilen)" / "Evet, yerelde koş (Önerilen)".
