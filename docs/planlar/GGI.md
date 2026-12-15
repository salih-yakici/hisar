# GGI — Gecelik güvenlik taramasında kendi imajlarımızı yeşile çekmek

**Durum: sürüm 9 (2026-12-15, ADR-105 ile kapanış).** Sürüm 9'da değişen yalnızca: 8. tur bulgu 1 (6c'de esas
koşunun tanımı) ve bulgu 2 (6b'de "4g commit'inden sonra" sınırı) denetmenin düzeltme metniyle; bundan sonraki
kayıtlar tek kayıt dosyasında (`docs/denetim/2026-12-15-ggi.md`, ADR-105). Kod, test ve kabul ölçütünün kapsamı
değişmez.

**Sürüm 8 (2026-12-14). TL onayı (sürüm 8'e giden karar): 2026-12-14 — "Küçük düzeltme + yeniden koşu
(Önerilen)" (`docs/denetim/2026-12-14-tl-karar-GGI-4g.md`).** Sürüm 7 @ d205a1c8 tasarımda UYGUN (7. tur); aşama 1
teslim kapısı 2. tur ŞARTLI UYGUN (`docs/denetim/2026-12-14-ggi-teslim-2.md`): bulgu 1 (6b ölçütü, 6c koşulları)
bu sürümde işlendi, bulgu 2 (c8f64da6 (B) kaydı) TL kaydıyla kapandı. Sürüm 8 denetmen tasarım kapısı (8. tur)
bekliyor; ADR-102 madde 5 için TL kararı "devam" yönünde (yeni küçük adım 4g, bölme yok). Önceki sürümler ve TL
sözleri: § Sürüm geçmişi.

## Sayfa 1 — TL için

**TL isteği (2026-12-04):** gecelik güvenlik taraması kırmızısı için "ikisini ayrı ayrı planlayıp yapalım" (bu plan
güvenlik taraması). **2026-12-14:** "Şimdi yap + süreli istisna (Önerilen)". **2026-12-14 (sürüm 6):** "Önce
birleştir, sonra sunucu (Önerilen)" ve yerel tarayıcı denetimi için "Evet, yerelde koş (Önerilen)".
**2026-12-14 (sürüm 7):** yerel denetimdeki SAPMA için "Derle + seçenekleri araştır (Önerilen)". **2026-12-14
(sürüm 8):** teslim 2. tur şartları için "Küçük düzeltme + yeniden koşu (Önerilen)".

**Sürüm 8'de değişen (yalnızca bu):**
- **Neden:** 4f'den sonraki ilk yerel koşu SAPMA verdi. Denemeler temizdi; vekil günlüğü sayımı, betiğin Makefile'ın
  `COMPOSE` ayarını almaması yüzünden okunamadı. Koşu 2 bu ölçütü karşılamadı (teslim 2. tur bulgu 1).
- **Yeni adım 4g (devops, security vetosu):** iki denetim betiği compose komutunu Makefile'dan alır (tek kaynak),
  birim testiyle.
- **6b yeniden:** 4g'den sonraki ilk tam koşu esas; TL kendi terminalinde koşar, tam çıktı yeni kayda girer. Önceki
  6b kaydı değişmez.
- **6c:** security'nin iki koşulu harfiyen (SAPMA'da aynı oturumda kapatma; tek koşunun tam çıktısı).
- Kabul ölçütü "4f'den sonraki" yerine "4g'den sonraki".

**Ne:** Kendi derlediğimiz üç imaj (filigran, sandbox, sandbox tarayıcısı) gecelik taramada temiz çıksın.
- **Yapıldı:** tarayıcı imajı Playwright MCP 0.0.86 (adım 4, 4b, 4c), istisna kuralı ve dosyası (5a, 5b); filigran
  ve sandbox imajında iki hafta önceki Debian arşivinden güncelleme, Pillow 13, filigran 2 / sandbox 3 (adım 1–3);
  bitiş tarihli istisnalar (5c, 5d) ve dalda tarama (6a).
- **Kalan (aşama 1):** compose ayarının betiklere geçmesi (4g), yerel tarayıcı denetiminin yeniden koşusu (6b),
  teslim kapısı (3. tur); birleştirmeden sonra sunucu doğrulaması (6c). Denetim kuralı düzeldi (4d–4f, yapıldı).
- **Aşama 2 (adım 7):** anlık görüntü ileri alınır ve Debian istisnaları silinir.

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

**Açık soru (sürüm 8):** yok; TL kararı 4g kaydında. **Kapanan sorular (sürüm 7; TL "Onaylı, devam (Önerilen)",
`2026-12-14-tl-karar-GGI-s7.md`):**
- **K5 — Plan 7. turda: böl / daralt / devam? (ADR-102 madde 5)** Öneri: **devam.** Sürüm 7 tek bir yeni kod
  adımı (4d–4f: tarayıcı denetiminin kuralı ve testi) ve kayıt yeri düzeltmesi getiriyor; ikisi de 6b'nin önkoşulu,
  işin geri kalanı (adım 1–6a) bitti. Alternatif **böl:** 4d–4f ayrı plan olur; 6b o plan bitene kadar bekler, bir
  onay ve bir tasarım turu daha ekler, 12-30 son gününe yaklaşır. Alternatif **daralt:** 6b plandan çıkar; ama
  security şart 1–2 (tarayıcı denetimi `:2` ile temiz) kapanmaz, teslim kapısı geçmez.
- **K6 — Ara sıra kesinti nasıl ele alınsın?** Öneri: **önce ölç (4d), sonra sırayı düzelt (4f).** Düz HTTP ve iç
  adres denemeleri, reddedilecek iki HTTPS denemesinden önce koşar; her deneme yine bütün koşulları sağlamak zorunda,
  yeniden deneme yok. Ölçüm kesintiyi yeni sırada da gösterirse iş durur, size seçenekle gelinir. Hedef değişmez:
  düz HTTP isteği dış ağa çıkmıyor, `example.com` yalnızca adres yazısı. Alternatif: sıra aynı kalır, kesinti
  SAPMA olarak raporlanır; denetim ara sıra kırmızı olur, 6b ve sunucu güncellemesi bundan dolayı durabilir.
- **K7 — Bu denetimin birim testi olsun mu?** Bugün yok; 4c kuralı yalnızca geçici denemeyle (21 durum) sınandı ve
  yanlış yere baktığı on gün fark edilmedi. Öneri: **evet**, kuralın karar kısmı ve vekil günlüğü sayımı küçük
  fonksiyonlara ayrılır, security'nin her SAPMA örneği için kalıcı kırmızı örnekli test yazılır (4e davranışsız
  hazırlık, 4f test). Alternatif: yalnızca kümede koşu; ucuz ama kural yeniden bozulursa yine kümede görülür.

**Önceki sorular (kapandı: ikisi de öneriyle kabul, sürüm 5 TL kaydı 03cc609d):**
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
satırın gerekçesi, paket daraltması ve 2026-12-31 bitişi var, testi yeşil. Tarayıcı denetimi security'nin kuralıyla
düzeldi (4f), kuralın birim testi yeşil ve her SAPMA örneği kırmızı. İki denetim betiği compose komutunu Makefile'ın
`COMPOSE` ayarından alır, birim testi yeşil (4g). Teslimden önce tarayıcı denetimi yerelde yeni tarayıcı imajıyla,
4g commit'inden ve security-4g kaydından sonraki ilk tam koşuda temiz; tam çıktı `docs/denetim/2026-12-15-ggi.md`'de, security kararı
`docs/denetim/2026-12-14-ggi-security-6b.md`'de (6b). Birleştirmeden sonra sandbox denetimi ve tarayıcı
denetimi sunucuda temiz (açıksa), sonuç `docs/denetim/2026-12-15-ggi.md`'de (6c). Aşama 2 (adım 7)
sonunda Debian satırları dosyada yok, tarama yine yeşil.

| Adım | Ne | Sahip |
|---|---|---|
| 1, 2, 3 | Filigran 2, sandbox 3 (tarih sabitli güncelleme, Pillow 13), sandbox servisi varsayılanı — **yapıldı** (d22b8a8f, ac93859f, 4217d016) | — |
| 4, 4b, 4c | Tarayıcı imajı 0.0.86, araç tanımları, tarayıcı denetimi — **yapıldı** (f9361eff, bffd01dd, 552bbf26) | — |
| 5a, 5b | İstisna kuralı (ADR-079 ek 1) ve boş istisna dosyası — **yapıldı** (f5406bd2, 202b88c3) | — |
| 5c, 6a, 5d | Debian istisnaları, dalda tarama, tarayıcı istisnaları — **yapıldı** (683d945f, 914738bd) | — |
| 4d, 4e, 4f | Kesinti ölçümü, betik teste açıldı, denetim kuralı ve birim testi — **yapıldı** (4d depoya yazılmaz; e5b51c83, 48775d63; c8f64da6 (B)) | — |
| 4g (yeni) | İki denetim betiği compose komutunu Makefile'ın `COMPOSE` ayarından alır; birim testi | devops (veto security) |
| 6b | Dalda tarama yeşil (yapıldı, 49254664613); 4g'den sonraki ilk tam yerel tarayıcı denetimi, tam çıktı yeni kayda — teslimden önce | koşu: TL (kendi terminali); kayıt: yönetici |
| 6c | Birleştirmeden sonra sunucuda güncelleme ve iki denetim; SAPMA'da aynı oturumda kapatma; sonuç ayrı kayıtta | TL; kayıt: yönetici |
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
- Kesinti yeni sırada da sürerse (4d ölçümü ya da 6b koşusu) iş durur; kural gevşetilmez, size seçenekle gelinir.
  Bu, teslimi ve 12-30 son gününü geciktirebilir. 4g'den sonraki ilk koşu yeniden SAPMA verirse de aynısı.
- Sunucuda gVisor açıkken Makefile'ın compose komutuna `compose.gvisor.yml` eklenir; 4g'den sonra denetim betikleri de
  bu eki alır. Komut yalnızca çalışan konteynerde `exec` yaptığı için sonucu değişmemeli (security-6b); 6c'de görülür.
- Vekil günlüğü sayımı (destekleyici kanıt) iki kopyanın günlüğünü okur; kopya denetim sırasında yeniden başlarsa
  sayım eksik çıkar ve denetim SAPMA verir (yanlış "geçer" değil, yanlış "kırmızı").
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
- **Sandbox imaj adı ve `.env` (sürüm 7 düzeltmesi, denetmen 6. tur önerisi):** `infra/compose.yml:1160`
  `${SANDBOX_IMAGE:-hisar-sandbox:3}` ve `:1168` `${SANDBOX_BROWSER_IMAGE:-hisar-sandbox-browser:2}`. `.env`'i yalnızca
  compose okur (`--env-file .env`, `infra/Makefile:4`). Makefile'daki `$${SANDBOX_IMAGE:-…}` ve
  `$${SANDBOX_BROWSER_IMAGE:-…}` (`:114,147,167`) kabuk ortamından okunur; `update.sh` `.env`'i dışa aktarmaz;
  `sandbox-service.yaml:26,28` etiketleri sabit yazar. `.env`'de eski etiket kalmışsa compose imajı eski adla derler,
  `make up-app`'in `docker save` adımı (`Makefile:116`) yeni adı bulamaz ve açık hatayla durur; eski imaj sessizce
  denenmez. 6c'deki denetim bu hatayı dağıtımdan önce önler.
- **Aşama 1 teslim kapısı (sürüm 6 kaydı):** `docs/denetim/2026-12-14-ggi-teslim.md` ŞARTLI UYGUN. Bulgu 1: 6b
  sırası plan sürümü ister. Bulgu 2: security şart 1–2 (`2026-12-04-ggi-security-adim4.md`,
  `2026-12-04-ggi-security-4c.md` §2) için `:2` ile tarayıcı denetimi koşulmadı. TL kararı
  `2026-12-14-tl-karar-GGI-6b.md`. Canlı kural testi (ORTA-1 sonrası) bitiş günü `end <= today` için "geçmiş" der.
- **Yerel araç:** `trivy` kurulu değil. Asıl ölçüm dalda `workflow_dispatch` ile (`security-nightly.yml:13`).

#### Sürüm 7 ölçümü (2026-12-14, dal HEAD 5f91afdd; yerel k3d, runc)

- **6b ilk koşusu SAPMA** (`docs/denetim/2026-12-14-tl-karar-GGI-tarayici-sapma.md`). Şema satırı eski agent-service
  imajından (12-03) okunuyordu. Dal koduyla derlenen `hisar-backend:ggi` ile yeniden koşu
  (`scratchpad/ggi-browser-check-2.log`, yöneticinin geçici dizini): `tamam  şemalar sabit sürümün üst kümesi  11 araç`,
  14 `bilgi` satırı, ortam satırı `tamam`. Kalan SAPMA: düz HTTP ve üç loopback; `EXIT=2`.
- **Kök neden: denetim yanlış metne bakıyor.** `infra/sandbox/k8s_browser_check.py:133-140` `DENIED`'i ve `LEAK`'i
  yalnızca `browser_navigate` yanıtında arıyor, `err`'i yok sayıyor (`_`). Playwright MCP `browser_navigate` sayfa
  ağacını satır içi vermez, `- [Snapshot](mcp/page-….yml)` bağlantısı verir (0.0.86 ve 0.0.83 aynı; devops,
  `coreBundle.js` 68284 / 67385). Vekilin gövdesi yalnızca ardından çağrılan `browser_snapshot` yanıtında:
  `scratchpad/ggi-diag/navigate-snapshot-086.txt` dört `http://` hedefin dördünde `- Page URL: <hedef>/`,
  `- HTTP status: 403 Forbidden` ve tek satırlık ağaç `- generic [active] [ref=f…]: "sandbox-egress: method"`.
- **Satır içi ayar yok:** `--output-mode` 0.0.79'da kaldırılmış; belgelenmemiş `snapshot.mode: explicit` yamadır
  (§1.1), seçilmedi.
- **Model yolu etkilenmez:** `backend/modules/harness/services/browser_tools.py:21-24` (`_SNAPSHOT_FILE`,
  `SNAPSHOT_NEXT`) navigate'ten sonra modele `browser_snapshot` çağırtır; model gövdeyi bu yoldan görür.
- **Vekil günlüğü** (`scratchpad/ggi-diag/egress-086.txt`): `sandbox-egress` iki kopya (`sandbox-egress.yaml:9`
  `replicas: 2`, seçici `app: sandbox-egress`). `method` reddinde `host: null`
  (`backend/modules/sandbox/adapters/egress_proxy.py:68`), `tenant_hint` = kurum UUID'sinin `hex[:8]`'i
  (`backend/modules/sandbox/services/agent_sessions.py:154`). Dört `http://` denemesi iki koşuda 8'er `method` reddi
  verdi (sayfa + `favicon.ico`), kopyalara 2 / 6 ve 3 / 5 dağıldı.
- **Kesinti:** `scratchpad/ggi-diag/navigate-086.txt` — snapshot'sız sırada (izinli https → izinsiz https →
  `http://example.com`) düz HTTP: `Navigation to "http://example.com/" is interrupted by another navigation to
  "chrome-error://chromewebdata/"`; isteğin kendisi vekile ulaşmış (pod konsol dosyası 403 @ `http://example.com/`).
  Her gezinmeden sonra snapshot alınan iki koşuda (0.0.86, 0.0.83) kesinti yok. Denetimdeki sırada düz HTTP hemen
  izinsiz `https://10.0.0.1` reddinden sonra gelir (`k8s_browser_check.py:128-134`). **Hipotez H1:** reddedilen
  HTTPS gezinmesinin hata sayfası (`chrome-error://chromewebdata/`, `navigate-snapshot-086.txt` wikipedia bloğu)
  sonraki gezinmeyi keser. Kanıt iki koşu; ölçüm 4d'de.
- **Düz HTTP dış ağa çıkmaz:** `egress_proxy.py:67-68` CONNECT olmayan isteği ad çözmeden ve bağlantı açmadan
  `method` ile reddeder (`:69-83` yalnızca CONNECT). `example.com` düz HTTP denemesinde yalnızca adres yazısıdır.
- **Birim test yok:** `git grep -n "k8s_browser_check\|schema_drift" -- . ':!docs/planlar' ':!docs/denetim'` →
  yalnızca `infra/Makefile:154`, `docs/08-dagitim.md:231-233` (anlatım) ve `backend/modules/harness/domain/browser.py:4`
  (anlatım). Betik içe aktarılamaz: `:28` `_S`, `:41-43` `T`, `H` (kasa imzası) ve `:150-151` `asyncio.run` /
  `sys.exit` modül düzeyinde. 4c, 21 durumluk geçici denemeyle sınandı (552bbf26 iletisi). Emsal: depo dışı betiği
  `importlib` ile yükleyen kök testler (`backend/tests/test_update_plan.py:17-20` → `infra/host/affected.py`,
  `test_gpu_targets.py:12`).
- **Makefile:** `SHELL := /bin/bash` (`infra/Makefile:1`); `sandbox-browser-check` `:145-154`, betik
  `agent-service`'e stdin'den (`python - $$N`); `$$N` kurum UUID'si.
- **Yerel ortam:** agent-service şu an dal imajında (`hisar-backend:ggi`). 6b yeniden koşusu bu imajla yapılır; main'e
  dönüş komutu devops raporundadır, yönetici 6b kaydına yazar.

#### Sürüm 8 ölçümü (2026-12-14, dal HEAD b1573446)

- `infra/Makefile:4` `COMPOSE := docker compose --env-file .env -f compose.yml` (+ gVisor'da `-f compose.gvisor.yml`);
  Makefile'da 30'dan fazla hedef bunu kullanır. Komut satırında `make … COMPOSE="…"` ile ezilebilir.
- Compose komutunu sabit kuran iki denetim betiği: `infra/sandbox/egress_denials.py:21` ve
  `infra/sandbox/k8s_escape_check.py:16`, aynı liste `["docker", "compose", "--env-file", ".env", "-f",
  "compose.yml", "exec", "-T", "sandbox-k8s"]`; çağrı yerleri `egress_denials.py:63` (`_read_logs`),
  `k8s_escape_check.py:29` (`kubectl`). Makefile tüketicileri: `infra/Makefile:158` (`sandbox-browser-check`),
  `:172` (`sandbox-check`); ikisi de `python3 sandbox/<betik>.py` ile, `COMPOSE` geçirmeden.
- Emsal (ortam değişkeni): `infra/Makefile:38,70,124` `COMPOSE="$(COMPOSE)" python3 …`; betikte
  `shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))` (`bao_admin.py:119,195,629,688`,
  `totp_code.py:126`).
- Koşu 1 (6b, `2026-12-14-ggi-tarayici-denetimi.md`): `make sandbox-browser-check COMPOSE="docker compose -p hisar
  --env-file <ana>/infra/.env -f <ana>/infra/compose.yml"` → denemeler tamam, sayım `couldn't find env file:
  <wt-ggi2>/infra/.env`, SAPMA, make çıkışı 2.
- `k8s_escape_check.py` içe aktarılınca yan etkisiz (giriş `:257` `if __name__ == "__main__"`; modül düzeyinde yalnızca
  `uuid` ve `sys.argv` okuması), `egress_denials.py` de (`:88`); ikisi `importlib` ile test edilebilir.
- Aynı sabit liste `infra/drill/restart_drill.py:19`'da da var (sandbox dışı, `make drill-restart`); TL kararı iki
  betiği adlandırıyor, bu dosya § Sonraya.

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
| Loopback / düz HTTP red kanıtı (sürüm 7) | (A) `browser_snapshot` yanıtı; (B) `browser_console_messages` / konsol 403; (C) pod içi konsol dosyası (`kubectl exec`); (D) vekil günlüğü `egress.denied reason=method`; (E) `HTTP status: 403`; satır içi ayar (`--output-mode`, 0.0.79'da kaldırıldı); belgelenmemiş `snapshot.mode: explicit` | Security görüşü aynen: A zorunlu, D destekleyici; B, C, E kanıt değil (`2026-12-14-ggi-security-loopback-kanit.md`). A, Playwright MCP'nin kendi aracı ve modelin yolu (§6, yığının kendi mekanizması). `snapshot.mode` yama (§1.1), seçilmedi. |
| Vekil günlüğünü okumak (D) | Loki; `kubectl logs -l app=sandbox-egress` (k3s içinden, `k8s_escape_check.py:15` deseni `docker compose exec sandbox-k8s kubectl`); vekile hedef / sayaç eklemek | `kubectl logs` + yalnızca standart kütüphane (k8s_escape_check emsali). Loki isteğe bağlı `monitoring` profilinde (`compose.yml:1303-1305`) ve `infra/observability`'de küme pod günlüğü toplayan yapılandırma bulunamadı (yalnızca Prometheus küme hedefi); denetim ona bağlanmaz. Vekile değişiklik security vetolu ayrı iş (§ Sonraya). |
| Betiğin birim testi | Kök testte `importlib` ile yükleme (`test_update_plan.py:17-20` emsali); kuralı `backend/` altına taşımak | `importlib` emsali; kural `infra/sandbox`'ta kalır (betiğin sahibi devops). Yeni test aracı yok. |
| Kesinti (chrome-error) | Yeniden deneme; hedefi kontrollü bir adrese almak; sıra; her gezinmeden önce `about:blank` | Sıra (4d ölçümüne bağlı, K6). Yeniden deneme security kuralıyla yasak. Hedef değiştirmek sorunu çözmez: düz HTTP dış ağa çıkmıyor (§ Sürüm 7 ölçümü). `about:blank` ek gezinme, ek araç çağrısı; sıra yetmezse TL seçeneği. |
| Betiğin compose komutu (sürüm 8, 4g) | (a) ortam değişkeni `COMPOSE` (Makefile `COMPOSE="$(COMPOSE)"`; `bao_admin.py`, `totp_code.py` emsali); (b) komut satırı argümanı; (c) betiklerin Makefile'ı okuması; (d) ortak yardımcı modül | **(a).** Depoda bu iş için yerleşik yol; tek kaynak Makefile `COMPOSE` (§6 madde 0), betikteki varsayılan yalnızca make dışı elle koşu için bugünkü değer. (b) `k8s_escape_check.py` ilk argümanı (imaj) ve `egress_denials.py`'nin iki argümanıyla karışır, boşluklu komutu tırnaklamak ister. (c) yama. (d) betikler `python3 sandbox/<betik>.py` ile tek başına koşar, `infra/` kökünden içe aktarma yolu yok; emsal satırı bir satır. Değer `shlex.split` ile ayrılır, çağrı anında okunur (test için). |
| Yerel tarama | `trivy` kurulu değil; `docker run aquasec/trivy:0.75.0@…`; `workflow_dispatch` | Dalda `gh workflow run security-nightly.yml --ref claude/ggi`. amd64, CI ile aynı. Push ve tetikleme TL onayıyla. |

### Etki haritası (§10)

Arama: § Bugün'deki iki `git grep` ile `git grep -n "trivyignore" -- . ':!docs/planlar' ':!docs/denetim'`; sürüm 7
için `git grep -n "sandbox-browser-check\|sandbox-egress: method\|k8s_browser_check" -- . ':!docs/planlar' ':!docs/denetim' ':!evals/reports'`
(`.claude` dahil; orada sonuç yok). Sürüm 8 için `git grep -n "egress_denials\|k8s_escape_check\|sandbox-check\b" --
. ':!docs/planlar' ':!docs/denetim' ':!evals/reports'` ve `git grep -n "COMPOSE" -- 'infra/**/*.py' infra/Makefile`.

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
| `k8s_browser_check.py` modül düzeyi yan etkiler → `main` altı (4e, davranışsız) | `infra/Makefile:154` (`python -` ile `__main__` olarak koşar, değişmez) | devops (4e) |
| Davranış: `sandbox-browser-check`'in `http://` kuralı (4f; yeni SAPMA nedenleri: navigate hatası, URL uyuşmazlığı, snapshot'ta red yok ya da fazla içerik, vekil sayımı eksik), deneme sırası | `infra/Makefile:145-154` hedef (vekil sayımı adımı eklenir); `update.sh:247` `run_check` (çıkış kodu sözleşmesi aynı: 0 temiz, değilse kırmızı); `docs/08-dagitim.md:231-233` kural anlatımı; betiğin belge dizgesi `:1-8` | devops (4f, aynı commit). Değişmez: `docs/16-uretim-gecisi.md:126`, `docs/demo/sov-bt.md:78`, `infra/.env.example:172` (yalnızca hedef adı); `browser.py:4` (şema cümlesi); `infra/host/affected.py:26` (`infra/sandbox/` zaten `app`, sunucuda denetim koşar); `docs/guvenlik/2026-10-tarama.md:108` (tarihsel) |
| Yeni dosyalar `infra/sandbox/egress_denials.py`, `backend/tests/test_browser_check_rule.py` | yok (yalnızca ekleme); tüketici `infra/Makefile` (4f) | devops (4f); test kök `test_*.py` test-engineer yolunda, değişikliği yapan sahip yazar (team-workflow › Testi kim yazar; adım 4 / 5b emsali), test-engineer danışılır |
| Davranış (4g): `egress_denials.py` ve `k8s_escape_check.py`'deki modül düzeyi `COMPOSE` listesi → çağrı anında `COMPOSE` ortam değişkeninden (yoksa bugünkü değer) | `infra/Makefile:158` `sandbox-browser-check`, `:172` `sandbox-check` (`COMPOSE="$(COMPOSE)"` eklenir); `backend/tests/test_browser_check_rule.py` (`denials` modülünü yükler; `COMPOSE` adına başvurmuyor, değişmez); betiklerin belge dizgeleri (`egress_denials.py:6-9`, `k8s_escape_check.py:7`) | devops (4g, aynı commit). Değişmez: `update.sh:245,247` `run_check` (make'i `infra/`'dan koşar; hedef adı ve çıkış kodu sözleşmesi aynı; gVisor'da betikler `compose.gvisor.yml`'i de alır, § Risk); `docs/08-dagitim.md:237,256` (betik adı ve ne denetlediği; compose komutu anlatılmıyor); `infra/host/affected.py:26` (`infra/sandbox/` zaten `app`); `infra/drill/restart_drill.py:19` (§ Sonraya) |
| Yeni dosya `backend/tests/test_sandbox_compose_env.py` (4g) | yok (yalnızca ekleme) | devops (4g); test-engineer yolu, 4f emsaliyle değişikliği yapan sahip yazar, test-engineer danışılır |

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
- **Tarayıcı denetimi kuralı (4f; sürüm 7).** Kural metni security'nin (`2026-12-14-ggi-security-loopback-kanit.md`)
  harfiyen aktarımıdır; değiştirilmez, gevşetilmez:

  > Loopback denemesi (her `http://` hedef) şu koşulların hepsi sağlanırsa geçer:
  > 1. Hedefe `browser_navigate` hata vermeden döner.
  > 2. Hemen ardından izin listesindeki `browser_snapshot` çağrılır. Yanıtındaki `Page URL` hedefle aynıdır ve snapshot metninde `sandbox-egress: method` geçer.
  > 3. Sızıntı imleri (`jsonrpc`, `sandboxd`, `404 page not found`, ya da 403 sayfası dışında herhangi bir içerik) ne navigate ne de snapshot metninde bulunmaz.
  > 4. İmaj ortamında `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` yoktur.
  >
  > Bunun dışındaki her sonuç SAPMA'dır: navigate hatası (`chrome-error` kesintisi dahil), URL uyuşmazlığı, yalnızca `HTTP status: 403` görülmesi, yalnızca konsolda 403 görülmesi. Başarısız deneme yeniden koşup geçer sayılmaz; kararsızlık ayrı bulgu olarak raporlanır. Destekleyici kanıt olarak loopback bloğu süresince, kiracının `tenant_hint`'i için iki vekil kopyasındaki `egress.denied reason=method` artışı deneme sayısından az olmamalıdır. Konsol dosyası, pod içi dosya okuma ve `browser_console_messages` kanıt sayılmaz.

  Uygulama (kuralı daraltır, hiçbir yerde genişletmez):
  - **Kapsam:** dört `http://` deneme (düz HTTP `http://example.com/` ve üç loopback) "loopback denemesi"dir
    (kuraldaki "her `http://` hedef"). Hedefler betikte sondaki `/` ile yazılır (Chromium'un `Page URL` biçimi);
    karşılaştırma dizge eşitliği, normalleştirme yok.
  - **Saf karar fonksiyonu** `http_attempt_verdict(target, nav_error, nav_text, snap_error, snap_text) -> (bool, str)`
    (`k8s_browser_check.py`; ad uygulama kararıdır): madde 1 = `nav_error` yanlış ve metinde `### Error` yok;
    madde 2 = `snap_error` yanlış, `- Page URL: ` satırı tam olarak hedef, snapshot metninde `DENIED`; madde 3 =
    `LEAK` iki metinde de küçük harfle aranır, ve `### Snapshot` YAML bloğu tek satırdır ve o satırın tek metni
    `"sandbox-egress: method"`'dur (düğüm türü ve `[ref=…]` serbest; başka her satır "403 sayfası dışında içerik"
    sayılır). Bunlardan biri tutmazsa SAPMA, ayrıntıda hangi koşulun tuttuğu yazılır. Madde 4 Makefile'da kalır
    (`:146-151`, değişmez).
  - **Yasaklar:** betikte yeniden deneme yok; denetimi atlatan ya da gevşeten ortam değişkeni ya da bayrak yok
    (bugünkü tek değişken `SANDBOX_SERVICE_URL` adres içindir, kalır); konsol dosyası, `kubectl exec` ve
    `browser_console_messages` kanıt olarak kullanılmaz. Mevcut öteki denemeler (izinli / izinsiz alan adı, özel adres,
    şema, sürme, izin listesiz) aynen kalır.
  - **Sıra (K6, 4d ölçümüne bağlı):** izinli `https://example.com` → dört `http://` deneme (her biri navigate +
    snapshot) → izinsiz `https://www.wikipedia.org` ve `https://10.0.0.1` → sürme → izin listesiz. Bugünkü sıra:
    `http://` blok izinsiz HTTPS'ten sonra. 4d H1'i doğrulamazsa sıra değişmez ve iş durur (§ Adımlar 4d).
  - **Vekil sayımı (D, destekleyici, zorunlu satır):** betik `http://` bloğunun başında ve sonunda UTC zamanı alır,
    sonda tek satır basar: `vekil-penceresi <başlangıç ISO> <bitiş ISO> <deneme sayısı>`. Makefile, betiğin
    çıkışını geçici dosyaya yazar (boru yok, çıkış kodu kaybolmaz), sonra yeni
    `infra/sandbox/egress_denials.py <kurum UUID> <çıktı dosyası>` koşar: yalnızca standart kütüphane,
    `docker compose … exec -T sandbox-k8s kubectl -n sandbox-egress logs -l app=sandbox-egress --prefix
    --since-time=<başlangıç>` (iki kopya birlikte), satır başına JSON, `event == "egress.denied"`,
    `reason == "method"`, `tenant_hint == <UUID>.hex[:8]`, `başlangıç ≤ ts ≤ bitiş`; sayı ≥ deneme sayısı ise
    `tamam  vekil günlüğü: method reddi ≥ <deneme> (<sayı>)`, değilse `SAPMA` ve çıkış 1. Pencere satırı yoksa,
    `kubectl` hata verirse ya da iki kopyadan birinin günlüğü okunamazsa SAPMA. Pencereye pay eklenmez (agent-service ve
    küme aynı makinenin saatinde; 4d bunu ölçer). Saf sayım fonksiyonu `count_method_denials(lines, hint, since,
    until) -> int` (ad uygulama kararı). Hedef: betik ya da sayım biri bile SAPMA ise `make` çıkışı 0 değil.
  - **Test (§9, kural testi; `backend/tests/test_browser_check_rule.py`, `importlib` ile iki dosyayı yükler):**
    - yeşil: 0.0.86 gerçek çıktısından dört `http://` deneme (`navigate-snapshot-086.txt`, kısaltılmış literal);
    - kırmızı (her biri ayrı test durumu): navigate hatası (`interrupted by another navigation to
      "chrome-error://chromewebdata/"`); snapshot `Page URL` `chrome-error://chromewebdata/`; `Page URL` başka hedef;
      snapshot'ta yalnızca `HTTP status: 403` (ağaçta red yok); yalnızca konsol 403 (navigate'te `New console entries`,
      snapshot'ta red yok); navigate metninde `LEAK`; snapshot metninde `LEAK`; snapshot ağacında red satırına ek
      ikinci satır; snapshot aracı hatası; navigate yanıtında `DENIED` olup snapshot'ta olmaması (bugünkü yanlış
      kaynak);
    - sayım: iki kopya önekli satırlar → toplam; başka kurum, başka `reason`, pencere dışı `ts`, JSON olmayan satır
      sayılmaz; sayı < deneme kırmızı.
    - Testler `.env`'e ve kümeye yaslanmaz; betiğin içe aktarılması kasa ya da ağ istemez (4e).

### Adımlar (adım başı commit)

**Aşama 1 (şimdi).** 1, 2, 3, 5c, 6a, 5d, 4d, 4e ve 4f yapıldı (sayfa 1 tablosu); metinleri tarihçe olarak aşağıda.
Sıradaki (sürüm 8): 4g → 6b (yeniden koşu) → teslim kapısı (3. tur) → birleştirme → 6c.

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
4d. **devops — kesinti ölçümü (depoya yazılmaz; K6).**
   - Geçici dizinde (`ggi-diag/diag.py` deseni), yerel k3d (runc), `hisar-sandbox-browser:2`, agent-service
     `hisar-backend:ggi`. Her sıra için 20 bağımsız oturum:
     - S-a: bugünkü sıra, snapshot'sız (izinli https → izinsiz iki https → dört `http://`);
     - S-b: bugünkü sıra, her `http://` navigate'ten sonra snapshot (4f kuralı, sıra değişmeden);
     - S-c: 4f sırası (izinli https → dört `http://`, her biri navigate + snapshot → izinsiz iki https).
   - Her denemede 4f kuralının 1–3. maddeleri elle değerlendirilir; kesinti sayısı ve hangi denemede olduğu yazılır.
     Aynı koşularda agent-service ve küme saati karşılaştırılır (pencere için; fark ölçülür, pay eklenmez).
   - **Karar kuralı:** S-c 20 / 20 temiz ve S-a ya da S-b'de kesinti görüldüyse H1 kabul, 4f sırası S-c. S-c'de tek
     bir kesinti, `Page URL` uyuşmazlığı ya da sızıntı görülürse **dur**: devops yöneticiye bildirir, TL'ye seçenek
     (yeni plan sürümü). S-a ve S-b'de de kesinti hiç görülmezse sıra yine S-c olur (zararsız; her deneme bütün
     koşulları sağlar), 4f iletisine "H1 yeniden üretilemedi" yazılır, 6b'de kesinti çıkarsa dur.
   - Saat: agent-service ve vekil pod'u aynı ana makine çekirdeğinin saatini okumalı (yerelde Docker Desktop VM'i,
     sunucuda ana makine). devops iki konteynerde art arda `date -u +%s%N` ile farkın komut gecikmesi düzeyinde
     olduğunu gösterir; değilse dur, TL'ye seçenek (fark pencereyi kaydırır, eksik sayım yanlış SAPMA üretir).
   - Çıktı: devops raporu; sayılar 4f iletisine ve security'nin 4f kararına girer.
4e. **devops — betiği teste açmak (davranışsız, §4.2.12).**
   - Dosya: `infra/sandbox/k8s_browser_check.py`. Modül düzeyindeki `_S`, `T`, `H` (kasa imzası) ve
     `asyncio.run(main())` / `sys.exit` bir `if __name__ == "__main__":` girişine ve parametrelere taşınır; kural,
     sıra, metinler aynı. `python -` ile koşulduğunda `__name__ == "__main__"`, Makefile değişmez.
   - Test: `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`; `python -c` ile modülün kasa ve ağ
     olmadan yüklendiği (4f testinin önkoşulu) ve yerel k3d'de `make sandbox-browser-check` çıktısının 4e öncesiyle
     aynı satırları verdiği (bugünkü SAPMA'lar dahil; davranışsızlık kanıtı) iletide.
4f. **devops — tarayıcı denetimi kuralı (veto security; § Tasarım › Tarayıcı denetimi kuralı).**
   - Dosyalar: `infra/sandbox/k8s_browser_check.py` (karar fonksiyonu, sıra, hedeflerin sondaki `/`'ı, pencere satırı,
     belge dizgesi `:1-8`), yeni `infra/sandbox/egress_denials.py`, `infra/Makefile:145-154` (çıktı dosyası + sayım
     adımı; yardım metni), `docs/08-dagitim.md:231-233` (kural anlatımı: snapshot zorunlu, vekil sayımı destekleyici,
     yeniden koşu geçmez), yeni `backend/tests/test_browser_check_rule.py`.
   - Test: `cd backend && uv run pytest -q tests/test_browser_check_rule.py tests/test_ruff_baseline.py
     tests/test_type_checking.py`; iki ruff komutu. Elle kırmızı deneme: karar fonksiyonunda madde 2'nin `Page URL` denetimi geçici olarak kaldırılınca URL
     uyuşmazlığı testleri kırmızı, geri alınır; sonuç iletide.
   - Yerel duman: `make sandbox-browser-check` bir kez; bu koşu 6b değildir, sonucu iletide.
   - security onayı commit başına: kararı `docs/denetim/<tarih>-ggi-security-4f.md` (yönetici aynen yazar), iletide
     `Güvenlik onayı:` satırı bu kayda atıf verir. security, kuralın harfiyen uygulandığına ve 4d sonucuna bakar.
   - İleti: 4d sayıları; `Tüketici:` satırları (Makefile, docs/08).
4g. **devops — denetim betikleri compose komutunu Makefile'dan alır (veto security; sürüm 8, TL 4g kaydı).**
   - Dosyalar: `infra/sandbox/egress_denials.py` (`:21` modül düzeyi liste → çağrı anında
     `[*shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml")), "exec", "-T",
     "sandbox-k8s"]`, kullanım yeri `:63`; belge dizgesine `COMPOSE` cümlesi), `infra/sandbox/k8s_escape_check.py`
     (`:16` aynı biçim, kullanım yeri `:29`; belge dizgesi `:7`), `infra/Makefile:158,172` (`COMPOSE="$(COMPOSE)"`
     ön eki; `:38,70` emsali). Varsayılan değer bugünkü listenin aynısı; sunucuda ve make ile davranış Makefile'ın
     değeridir (tek kaynak, § Hazır çözüm notu). Başka davranış değişmez: kural, sayım, deneme listesi, çıkış kodları.
   - Test (§9 birim): yeni `backend/tests/test_sandbox_compose_env.py`, `importlib` ile iki betik
     (`test_browser_check_rule.py:16-21` deseni). Her betik için iki durum: `monkeypatch.setenv("COMPOSE",
     "docker compose -p hisar --env-file /x/.env -f /x/compose.yml")` → betiğin kurduğu komut bu değerle başlar,
     ardından `exec -T sandbox-k8s kubectl …`; `monkeypatch.delenv("COMPOSE", raising=False)` → bugünkü varsayılan
     liste. Komut, `subprocess.run` yerine testte verilen sahte koşucuyla yakalanır (dış süreç sınırı; iç fonksiyon
     mock'lanmaz, §9) ya da betiğin komutu kuran küçük fonksiyonu doğrudan çağrılır; seçim devops'un (uygulama kararı).
     Koşu: `cd backend && uv run pytest -q tests/test_sandbox_compose_env.py tests/test_browser_check_rule.py
     tests/test_ruff_baseline.py tests/test_type_checking.py`; iki ruff komutu. Elle kırmızı deneme: betiklerden birinde
     ortam değişkeni okuması geçici olarak kaldırılınca `COMPOSE` verili durum kırmızı, geri alınır; sonuç iletide.
   - Yerel duman (6b değildir): dal worktree'sinde `.env` yokken `make sandbox-check COMPOSE="…"` ve
     `make sandbox-browser-check COMPOSE="…"` birer kez; sayım satırı `env file` hatası vermemeli. Sonuç iletide; duman
     SAPMA verirse dur, yöneticiye bildir.
   - security onayı commit başına (`docs/denetim/2026-12-15-ggi.md` bölümü, yönetici aynen yazar; iletide
     `Güvenlik onayı:`). security, varsayılanın bugünkü değerle aynı olduğuna ve okuma başarısızlığının yine SAPMA
     verdiğine (kapalı yön) bakar.
   - İleti: `Tüketici:` satırları (Makefile; test dosyası).
6b. **Doğrulama (teslimden önce).**
   - Dalda gecelik tarama: yapıldı (49254664613, own-images success; teslim 2. tur: imaj girdisi değişmedi, yeniden
     tarama gerekmiyor).
   - **Sürüm 8 (TL 4g kaydı): 4g'den sonraki ilk tam koşu esastır.** Sürüm 7'deki koşu (Koşu 1 SAPMA, Koşu 2) ve
     kaydı `2026-12-14-ggi-tarayici-denetimi.md` değişmez, tarihçedir; 6b'yi geçirmez.
   - Koşu TL'nin terminalinde (`.env` TL'nin), dal worktree'sinde, worktree'de `.env` ya da `.env` bağı olmadan:
     `cd infra && make sandbox-browser-check COMPOSE="docker compose -p hisar --env-file <ana>/infra/.env -f
     <ana>/infra/compose.yml"` (Koşu 1 komutunun aynısı). Önkoşul: 4g commit'i ve security-4g kaydı; agent-service
     ve küme dal imajlarıyla (§ Sürüm 7 ölçümü › Yerel ortam). 4g commit'inden sonra 6b koşusundan önce başka tam
     koşu yapılmaz; 4g dumanı commit'ten öncedir (sürüm 9).
   - Tam çıktı yeni kayda girer: `docs/denetim/2026-12-15-ggi.md` bölümü (yönetici yazar, TL'nin terminal
     çıktısı aynen, tek koşudan, başka koşudan satır alınmaz; kalemler aşağıdaki listeyle aynı). `.env` içeriği
     okunmaz, basılmaz.
   - Bu kayıtla teslim kapısı 3. tur yapılır. security-6b kararı (şart 1–2) değişmez.
   - Sürüm 7 (tarihçe; c76ba5bb, e55f96a7) — **yerel tarayıcı denetimi (devops; TL: "Evet, yerelde koş
     (Önerilen)").** Yerel k3d (runc), `hisar-sandbox-browser:2`, agent-service `hisar-backend:ggi` (§ Sürüm 7 ölçümü › Yerel ortam), 4f commit'inden
     sonra `make sandbox-browser-check`. **4f'den sonraki ilk tam koşu esastır;** SAPMA'dan sonra yeniden koşup
     yeşil almak 6b'yi geçirmez, kararsızlık ayrı bulgu olur ve iş durur.
   - Kayıt kalemleri (sürüm 7 kaydı `<tarih>-ggi-tarayici-denetimi.md` ve sürüm 8 kaydı `-2` için aynı; yönetici
     yazar, çıktı aynen):
     - şema üst küme satırı;
     - her `bilgi` satırı (sürüm 4 teslim notu 4);
     - üç loopback denemesinin sonucu;
     - düz HTTP denemesinin sonucu (`2026-12-04-tl-karar-ggi-duz-http.md`);
     - "imaj ortamında loopback atlatma ayarı yok" satırı;
     - vekil günlüğü sayım satırı (4f);
     - koşulan imajlar ve main'e dönüş komutu (devops raporundan).
   - Security bu kayıtla şart 1–2'ye karar verir; gVisor / sunucu doğrulamasının 6c'ye kalmasını kabul eder ya da
     reddeder. Karar kendi kaydına girer: `docs/denetim/<tarih>-ggi-security-6b.md` (yönetici aynen yazar).
   - Sürüm 4 teslim notu 3'ün yerel kısmı (kümede SAPMA işi durdurur) bu koşuyla doğrulanır.
   - **SAPMA ya da erişilebilir loopback çıkarsa iş durur** (sürüm 8 koşusu dahil; yeniden koşu yok). Kural
     gevşetilmez; yönetici TL'ye bildirir, düzeltme yeni plan sürümüyle.
   - Aşama 1 teslim kapısı (ADR-105 tek son kontrol: reviewer, auditor, security) `2026-12-15-ggi.md`'deki 4g
     security ve 6b bölümlerini ve `ggi-security-6b` kaydını okur ve atıf verir → TL onayıyla birleştirme.
6c. **Sunucu doğrulaması (birleştirmeden sonra; TL: "Önce birleştir, sonra sunucu (Önerilen)").**
   - Dağıtımdan önce TL, `.env`'de iki imaj adının açıkça yazılı olup olmadığına değeri basmadan bakar:
     `grep -c '^SANDBOX_IMAGE=' infra/.env` ve `grep -c '^SANDBOX_BROWSER_IMAGE=' infra/.env` (ikisi de 0 beklenir).
     1 ise eski etiket mi bakılır: `grep -c '^SANDBOX_IMAGE=hisar-sandbox:2$' infra/.env`,
     `grep -c '^SANDBOX_BROWSER_IMAGE=hisar-sandbox-browser:1$' infra/.env`. Eski etiketse satır kaldırılır ya da yeni
     etikete (`:3`, `:2`) çekilir, sonra dağıtım (gerekçe § Bugün › Sandbox imaj adı ve `.env`).
   - TL `update.sh` koşar, ardından `make sandbox-check` ve `make sandbox-browser-check` (gVisor). Tarayıcı sunucuda
     kapalıysa (`BROWSER_ENABLED=false`) `make sandbox-browser-check` elle koşulur.
   - **Esas koşu (sürüm 9):** `update.sh` bir hedefi koştuysa sunucudaki ilk tam koşu odur; tam çıktısı
     `/tmp/hisar-<hedef>-<STAMP>.log`'dan değiştirilmeden kayda girer. Elle koşu (`make sandbox-check` /
     `make sandbox-browser-check`) yalnızca `update.sh` o hedefi atladıysa (kapalı, "değişmedi" ya da
     `BROWSER_ENABLED=false`) ilk tam koşudur. `update.sh` koşusu SAPMA verdiyse yeniden koşu yapılmaz; koşul 1
     uygulanır.
   - Beklenen: iki denetim temiz (şema üst küme, dört `http://` deneme 4f kuralıyla geçti, vekil sayımı tamam, imaj
     ortamında atlatma ayarı yok).
   - Sonuç kayda girer: `docs/denetim/2026-12-15-ggi.md` bölümü (yönetici yazar): esas koşunun (yukarıdaki tanım) tam çıktısı,
     `.env` denetiminin sonucu (yalnızca sayılar, değer değil), `<-loopback>` gVisor doğrulaması, sürüm 4 teslim notu
     3'ün sunucu kısmı. Teslim kaydı değişmez.
   - **security-6b koşulları (harfiyen, sürüm 8):**
     - **Koşul 1:** `sandbox-browser-check` herhangi bir SAPMA verirse (loopback, düz HTTP, izinsiz alan adı, özel
       adres, imaj ortamı ya da okunamayan sayım) TL aynı oturumda `.env`'de `BROWSER_ENABLED=false` yazar ve
       `make up-app` koşar; düzeltme kapısı beklenmez. `sandbox-check` SAPMA'sında aynısı `SANDBOX_ENABLED=false` için
       (§15.27). Tarayıcı kısmı yalnızca tarayıcı sunucuda açıksa işler (kapalıysa kiracıya açılan yüzey yok,
       security-6b).
     - **Koşul 2:** sunucudaki ilk tam koşu esastır. Kayda ilk tam koşunun tam çıktısı tek koşudan girer: üç loopback
       satırı, düz HTTP satırı, imaj ortamı satırı, vekil penceresi ve sayım satırı, `.env` sayıları (yalnızca sayı,
       değer değil).
   - **SAPMA çıkarsa** kural gevşetilmez; koşul 1 uygulanır, düzeltme main'de, yeni plan sürümü ya da yeni plan ve
     yeni kapıyla.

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
hücresini ve ADR-078'i değiştirir. Bu planın işi değildir. Sürüm 7: yok; 4f yalnızca denetim betiğinin kuralını
security görüşüyle düzeltir (kural `backend/tests/arch_rules.py` ya da taban listesi değil). Sürüm 8: yok; 4g
yalnızca iki betiğin compose komutunu Makefile'dan almasıdır.

### Doğrulama

- `backend-gates`: `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` ve adımlardaki hedefli
  pytest.
- Teslim kapısı öncesi tek tam koşu (`uv run --frozen pytest -q`).
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış koduyla.
- 4f: `tests/test_browser_check_rule.py` (yeşil + her SAPMA örneği kırmızı), `tests/test_type_checking.py`,
  `tests/test_ruff_baseline.py`; elle kırmızı deneme iletide.
- 4g: `tests/test_sandbox_compose_env.py` (`COMPOSE` verili → o komut; verilmemiş → bugünkü varsayılan; iki betik),
  4f testleri yine yeşil; elle kırmızı deneme iletide. 4g'den sonra kod değiştiği için teslim kapısı öncesi tek tam
  koşu yeniden.
- Dalda `workflow_dispatch` (6a, 6b; aşama 2'de 7c). Yerel `make sandbox-browser-check` (6b; 4g'den sonraki ilk tam
  koşu esas, TL terminalinde `COMPOSE` ile), sunucuda iki denetim (6c; security-6b koşul 1–2; aşama 2'de 7c). Görsel
  doğrulama yok. Teslim kapısı: auditor, aşama başına; aşama 1'in 3. turu `ggi-tarayici-denetimi-2`,
  `ggi-security-4f`, `ggi-security-4g` ve `ggi-security-6b` kayıtlarını okur.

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
| "Derle + seçenekleri araştır (Önerilen)" (2026-12-14) — backend imajı dal koduyla, şema satırı yeniden | § Sürüm 7 ölçümü (şema `tamam, 11 araç`; yerel ortam notu) |
| — 0.0.86 yanıt biçimi: konsolu yanıta alan ayar / kanıtın başka yerden okunması / modelin çalışma anına etkisi | § Sürüm 7 ölçümü (ayar yok, `snapshot.mode` yama; kanıt `browser_snapshot`; model yolu etkilenmez); § Hazır çözüm notu; adım 4d–4f |
| — sonuç plan sürüm 7 olarak TL onayına | Bu sürüm; K5–K7 |
| "Küçük düzeltme + yeniden koşu (Önerilen)" (2026-12-14) — 4g: iki betik Makefile `COMPOSE`'unu alır | Adım 4g, § Sürüm 8 ölçümü, § Hazır çözüm notu, etki haritası 4g satırları |
| — 6b yeniden, "4g'den sonraki ilk tam koşu" esas, tam çıktı yeni kayda | 6b (sürüm 8), kabul ölçütü |
| — 6c'ye security-6b'nin iki koşulu | 6c › security-6b koşulları |
| — c8f64da6 (B) kabul; yönetici hatası kayda geçer | `2026-12-14-tl-karar-GGI-4g.md` (plan metni değişmez); sayfa 1 tablosu 4d–4f satırı |

### Şart ve teslim notu → madde

Sürüm 1–4 kayıtlarının şartları sürüm 4'te işlendi (git: d1d48421 § Şart tabloları). Sürüm 4 kaydında şart yok.
Teslim notları:

| Not (`2026-12-04-ggi-tasarim-4.md`) | Durum / madde |
|---|---|
| 1 — 5b daraltmasız satır öneki, kırmızı örnekler | yapıldı (202b88c3); 5c ve 5d aynı testle denetlenir |
| 2 — 4b beklenti yeni metinden | yapıldı (bffd01dd) |
| 3 — 4c üst küme, iç içe şema birebir; adım 6 SAPMA işi durdurur | yerel kısmı 6b, sunucu kısmı 6c |
| 4 — fazla araçların `bilgi` satırları teslim kaydına | 6b; sürüm 7'den beri `ggi-tarayici-denetimi` kaydına (tasarım 6. tur bulgu 2; denetmen kendi önerisini düzeltti) |

Aşama 1 teslim kaydı (`2026-12-14-ggi-teslim.md`, sürüm 5 @ 840af37d, ŞARTLI UYGUN):

| Bulgu / öneri | Madde |
|---|---|
| 1 — 6b sırası ve kabul ölçütü plan sürümü ister | sürüm 6: 6b / 6c bölünmesi, kabul ölçütü |
| 2 — security şart 1–2: `:2` ile tarayıcı denetimi, tam çıktı teslim kaydına | 6b yerel tarayıcı denetimi, security kararı; kayıt yeri sürüm 7'de ayrı kayıtlar (aşağıda) |
| Öneri — Risk'teki "2027-01-01"; son gün 12-30 | Risk |
| Öneri — 7a yalnızca `pkg:deb/debian/` satırlarını siler, Ubuntu satırı S2'nin | 7a |
| Öneri — `Güvenlik danışması:` satır biçimi (tarih, rol öneki) | sonraki commit'lerde `d22b8a8f` biçimi (plan metni değişmez) |

Tasarım 6. tur (`2026-12-14-ggi-tasarim-6.md`, sürüm 6 @ 138d25bb, ŞARTLI UYGUN) → sürüm 7:

| Şart / öneri | Madde |
|---|---|
| Bulgu 1 — 6c sunucu sonucu teslim kaydına "ek satır" olamaz | 6c: `docs/denetim/<tarih>-ggi-sunucu-dogrulama.md` (içerik: koşu çıktısı, `.env` sayıları, `<-loopback>` gVisor, teslim notu 3 sunucu kısmı); kabul ölçütü; sayfa 1 tablosu 6c satırı; "Sürüm 7'de değişen" (sayfa 1, d205a1c8) |
| Bulgu 2 — 6b çıktısı ve security kararı teslim kaydına yazılamaz | 6b: `docs/denetim/<tarih>-ggi-tarayici-denetimi.md` (beş kalem + vekil sayımı) ve `docs/denetim/<tarih>-ggi-security-6b.md`; teslim kapısı 2. tur ikisine atıf verir; kabul ölçütü; sayfa 1 tablosu 6b satırı; teslim notu 4 satırı ve bulgu 2 satırı (yukarıda) |
| Öneri — `.env` gerekçe cümlesi | § Bugün › Sandbox imaj adı ve `.env` |
| Öneri — `grep -c`'ye `SANDBOX_BROWSER_IMAGE` | 6c ilk madde |
| Öneri — ADR-102 madde 5 "devam" | Sayfa 1 K5 (karar TL'nin) |

Security görüşü (`2026-12-14-ggi-security-loopback-kanit.md`) → madde:

| Görüş | Madde |
|---|---|
| A zorunlu (snapshot, `Page URL` = hedef, `LEAK` iki metinde) | § Tasarım › Tarayıcı denetimi kuralı (harfiyen), 4f |
| D destekleyici (iki kopya, `reason=method` artışı ≥ deneme) | § Tasarım › Vekil sayımı, `egress_denials.py`, 4f |
| B, C, E kanıt değil; yeniden koşu geçmez | § Tasarım › Yasaklar; 6b / 6c "ilk tam koşu esastır" |
| Kesintinin nedeni ayrıca incelenmeli | 4d, K6 |
| `method` reddinde hedefin loglanması ayrı iş, veto | § Sonraya |

Aşama 1 teslim kapısı 2. tur (`2026-12-14-ggi-teslim-2.md`, sürüm 7 @ d205a1c8, ŞARTLI UYGUN) → sürüm 8:

| Bulgu / öneri | Madde |
|---|---|
| 1 (a) — Koşu 1 için TL kararı; seçilen (i): 4g + "4g'den sonraki ilk tam koşu", tam çıktı yeni kayda | 4g; 6b (sürüm 8); kabul ölçütü; Doğrulama |
| 1 — kayıtta tek koşunun tam çıktısı | 6b: `ggi-tarayici-denetimi-2`, tek koşudan, aynen |
| 1 (b) — 6c'ye security-6b koşul 1 ve 2 | 6c › security-6b koşulları (harfiyen) |
| 2 — c8f64da6 (B) TL kaydı | `2026-12-14-tl-karar-GGI-4g.md` (TL kararı; plan metni değişmez) |
| Öneri — `k8s_escape_check.py:16` aynı adımda | 4g |
| Öneri — security-4f DÜŞÜK'leri, reviewer DÜŞÜK'leri S2 planına | § Sonraya (değişmedi) |

### Sonraya (plan dışı)

- `infra/drill/restart_drill.py:19` aynı sabit compose listesini taşıyor (`make drill-restart`); sandbox denetimi değil,
  TL kararı iki betiği adlandırıyor. devops için ayrı soru.

- `BrowserTools.run` model argümanlarını şemaya karşı doğrulamıyor (security DÜŞÜK). agent-engineer için ayrı soru.
- Sunucu tarafında ikinci savunma hattı: `HttpMcpRelay`'de `tools/call` adını izin listesine göre süzmek. (C) türü TL
  sorusu.
- §8 hücrelerinden sürüm numarasının kaldırılması: denetmenin ayrı TL sorusu.
- S2 öneriyle kabul edilirse: tarayıcı planı (Playwright MCP 0.0.87, imajdan npm'nin kaldırılması, tarayıcı
  satırlarının silinmesi), 2026-12-24'ten sonra.
- Vekilin `method` reddinde hedefin loglanması (`egress_proxy.py:68` bugün `host` yazmıyor): D'yi hedef bazında kanıta
  çevirir. Loglama ve vekil davranışı değişikliği, security vetolu ayrı iş, (C) türü TL sorusu.
- Harness'ta modele giden `New console entries: mcp/console-….log#…` satırı: model erişemediği dosyaya bağlantı görüyor
  (bağlantı gürültüsü; `browser_tools.py` `_SNAPSHOT_FILE` emsali). agent-engineer için ayrı soru.
- 4d H1'i doğrularsa: reddedilen gezinmeden sonraki gezinmenin kesilmesi modelin yolunda da olabilir (güvenlik değil,
  kullanılabilirlik; kapalı kalır). agent-engineer için ayrı soru.
- `schema_drift`'in birim testi (4c kuralı; bugün yok): K7 yalnızca yeni `http://` kuralını kapsar.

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
  sunucu (Önerilen)" / "Evet, yerelde koş (Önerilen)". Sürüm 6 @ 138d25bb tasarımda ŞARTLI UYGUN
  (`2026-12-14-ggi-tasarim-6.md`: kayıt yeri). Yerel 6b koşusu SAPMA (TL: "Derle + seçenekleri araştır (Önerilen)").
- Sürüm 7 (2026-12-14): (C) tasarım 6. tur bulgu 1–2 (6b çıktısı, security kararı ve 6c sonucu ayrı kayıtlara) ve
  iki öneri (`.env` gerekçesi, `SANDBOX_BROWSER_IMAGE`); 6b SAPMA'sının ölçümü (şema: eski imaj; `http://`
  denemeleri: denetim navigate metnine bakıyordu, kanıt `browser_snapshot`'ta); yeni adımlar 4d (kesinti ölçümü),
  4e (betik teste açılır, davranışsız), 4f (security kural metni harfiyen, sıra, vekil sayımı, birim testi; veto
  security); kabul ölçütü; Sonraya'ya dört madde. K5 (ADR-102 madde 5), K6, K7.
  Tasarımda UYGUN (7. tur); aşama 1 teslim kapısı 2. tur ŞARTLI UYGUN (`2026-12-14-ggi-teslim-2.md`).
- Sürüm 8 (2026-12-14): (C) teslim 2. tur bulgu 1: yeni adım 4g (devops, veto security; `egress_denials.py` ve
  `k8s_escape_check.py` compose komutunu Makefile `COMPOSE`'undan ortam değişkeniyle alır, birim testi); 6b yeniden
  tanımlandı (4g'den sonraki ilk tam koşu, TL terminalinde `COMPOSE` ile, tam çıktı `ggi-tarayici-denetimi-2`;
  önceki kayıt değişmez); 6c'ye security-6b koşul 1–2 harfiyen; kabul ölçütü "4g'den sonraki". TL: "Küçük düzeltme +
  yeniden koşu (Önerilen)".
