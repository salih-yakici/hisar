# GD — GPU sunucusunda model ağırlıklarını ve Docker verisini 1 TB ayrı diske taşımak

**Durum: sürüm 4 (2026-12-07; sürüm 3 @ 968a524e ŞARTLI UYGUN, `docs/denetim/2026-12-07-gd-tasarim-3.md` — üç bulgu denetmenin verdiği satırlarla işlendi, B0'a containerd sürümü ve fstab doğrulaması). Önceki: sürüm 3 (2026-12-07). Sürüm 2 @ 4b1ddf1c ŞARTLI UYGUN (`docs/denetim/2026-12-06-gd-tasarim-2.md`, 5 bulgu);
TL üçüncü tur sorusuna (ADR-102 madde 5) "Daralt (Önerilen)" dedi. S0 2026-12-07'de koşuldu: tek dal (fstab, Docker
containerd deposu); kullanılmayan dallar silindi, beş bulgu işlendi (§ "Şart → madde (sürüm 2 kaydı)"). TL onayı ve
denetmen tasarım kapısı (3. tur) bekliyor.** Sürüm 1 TL kararları geçerli (K1 "Evet, aynı pencerede (Önerilen)", K3
"Evet (Önerilen)"). Disk biçimlendirme (B1) ve eski kopyaların silinmesi (S6) için TL'nin ayrıca açık onayı gerekir.
Dal `claude/gd`; kod adımlarından önce main'e güncellenir (yönetici kararı YK6). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (2026-12-05, aynen):** "evet modellerin tamamı oraya taşınmalı. 1 TB lik diske taşıyalım ağırlıklar
orada dursun. başka taşınacak şeyler varsa onları da taşımamız lazım." **Sürüm 3 (2026-12-07):** "çok basit, temel
şeyler; çok döngü" → tek yol, kopyala-yapıştır bloklar.

**Ne:** boş 1 TB diski (`sdb`) `/data` olarak bağlarız; altı modelin ağırlıkları `/data/models`'a, Docker'ın verisi
(`/var/lib/docker` ve `/var/lib/containerd`) `/data`'ya taşınır. Uygulamanın gördüğü yol aynı; kod ve model ayarı
değişmez. Komutları siz koşarsınız: her blok tek iş, son satırı `TAMAM` değilse durulur.

**Neden (S0, 2026-12-07):**
- **Güvenlik:** `/data/models` ayrı klasör değil, kök diskin ikinci kez bağlanmış hâli (fstab'da kök diskin
  kimliği). Model konteynerleri bütün sunucu dosyalarını görüyor. Ayrıca kök dizinin (`/`) sahibi `yzgpu`; bu
  kullanıcıyla çalışan her program yönetici olabilir. İkisi de düzeltilir.
- **Yer:** kök disk %85 dolu (29 GB boş). Yeni büyük model (Qwen4, ~40 GB) bugün sığmaz; GD, Q4'ün önkoşulu.
- **Hız:** yeni disk okuma 2,1 GB/s, bugünkü disk 375 MB/s. Büyük modelin (29 GB) diskten okunması ~80 sn'den
  ~15 sn'ye iner; açılış kısalır (GPU'ya yükleme ve derleme süresi aynı kalır).

**Kapsam dışı:** model değişikliği, eski imaj temizliği (taşımadan sonra imajlar 1 TB diskte, kökü etkilemez),
takas dosyası, parola / anahtar yenileme (S0 bütünlük satırları temiz), Q4 işi.

**Kararlar:** yeni soru yok. Verilenler: K1 Docker verisi aynı pencerede (TL); K3 tekrarı önleyen ön kontrol (TL).
Ara kararlar yönetici kararıdır (Teknik ek › Kararlar).

**Kabul ölçütü:**
1. `/data` yeni diskte; `/data/models` artık kök diskin kendisi değil ve `nodev,nosuid,noexec` ile bağlı (B-N
   uygulandıysa `nodev,nosuid`, security bildirimi sunucu kaydında).
2. Her model konteynerinde `/models` yalnızca model klasörlerini ve `MANIFEST.tsv`'yi gösterir ve aynı kipi taşır
   (`ro` ile; B-N uygulandıysa `noexec` hariç).
3. Docker `/data/docker`, containerd `/data/containerd`'dan çalışır; imaj ve birim sayısı öncekiyle aynı.
4. Bütün GPU servisleri sağlıklı; sunucuda `make gpu-smoke`, uygulama sunucusunda `make gpu-check` geçer.
5. Açılış ayarı doğru: `findmnt --verify` hatasız, `data-models.mount` fstab'dan üretilen birim, Docker diski
   bekliyor. İlk gerçek yeniden başlatmadan sonra B-A bloğu geçer (kayda eklenir).
6. Eski kopyalar silindikten sonra (S6, ayrı onay) kök disk ≤ %20.
7. docs/15 yeni düzeni anlatır; ön kontrol iki yeni denetimi yapar; testleri var.
8. `/` sahibi `root:root`, izinleri 755.

Pencere sonunda 1–5 ve 8 kayda girer; 6 silme gününde, 7 kod adımlarında.

**Adım → sahip:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | S0 salt okuma — **tamamlandı** (2026-12-07) | TL |
| 1 | Güvenlik danışması — **tamamlandı** (veto yok) | security |
| 2 | Sunucu blokları B0–B9 (B1 geri alınamaz: açık onayınız) | TL (sunucu) |
| 3 | Ön kontrolde iki denetim + testi + docs/15 | devops |
| 4 | Model konteynerlerinin yalnızca model klasörünü bağladığını denetleyen test | test-engineer |
| 5 | Yeni ön kontrolü sunucuda bir kez koşmak | TL (sunucu) |
| 6 | S6: eski kopyaları silme — ayrı onayla, en erken ertesi gün | TL (sunucu) |

**Kesinti:** B3–B8; yapay zekâ özellikleri (sohbet, arama, ses) kapalı, uygulama sunucusu açık. Tahmin 25–40 dk;
60 dk pencere ayırın.

**Riskler:** (1) yanlış diski biçimlendirmek — blok diski boyutu, boşluğu ve kök diskten ayrı oluşuyla denetler
(seri numarası yok, sanal disk); (2) açılışta disk gelmezse sunucu yine açılır, Docker diski beklemeden başlamaz
(port açılmaz); (3) yeniden başlatma pencerede denenmez, ilk açılışta B-A ile denetlenir; (4) geri dönüş tek blok ama
güvenlik açığını geri getirir; (5) S6'ya kadar kök disk %85'te kalır, disk alarmı çalmaya devam eder.

## Teknik ek

### Bugün (ölçüldü)

**Sunucu — S0 (TL, 2026-12-07 10:21 UTC, `yzgpu`; çıktı `~/gd-s0.txt`):**
- `sda` 200 G VMware sanal disk; LV `ubuntu--vg-ubuntu--lv` 196 G ext4 → `/` **ve** `/data/models` (FSROOT `/`).
- `sdb` 1 T VMware sanal disk, ROTA 0, boş: `blkid` çıkış 2, `wipefs` imzasız. **`/dev/disk/by-id/` altında `sdb`
  kaydı yok, seri yok** (sanal disk).
- Okuma hızı: `sdb` 2,1 GB/s; mevcut LV 375 MB/s.
- fstab: `UUID=f9dc8830-faa8-4fa6-857f-950e34817073 /data/models ext4 defaults 0 2` (kök LV'nin UUID'i) → `/data/models`
  fstab'dan bağlı (**dal F1**; F2 / elle bağlama dalları bu sürümde yok). `/etc/systemd/system` altında elle mount
  birimi görünmüyor; `FragmentPath` / `SourcePath` B0'da kesinleşir (bulgu 1).
- `stat`: `/` **yzgpu:yzgpu 755**; `/data` root:root 755; `/data/models` = kök (inode 2). `/data/models/data/models`
  boş dizin (kökteki `/data/models` bağlama noktası).
- Model klasörleri kök dizinde: `/Qwen3-Reranker-0.6B`, `/Qwen3.8-27B-FP8`, `/Qwen3Guard-Gen-8B`, `/VoxCPM2`, `/bge-m3`,
  `/whisper-large-v3-turbo`, `/MANIFEST.tsv` (hepsi yzgpu).
- Docker 29.8.2, `DockerRootDir=/var/lib/docker`, sürücü `overlayfs`, `io.containerd.snapshotter.v1` → **containerd
  imaj deposu (dal D2)**: imajlar `/var/lib/containerd`'da. `daemon.json` yalnızca `runtimes`; `data-root` yok;
  containerd `root` varsayılan.
- `du`: `/var/lib/docker` 129 G, `/var/lib/containerd` 78 G. Bu sayılar şişkin: `du` çalışan konteynerlerin bağlı
  kök dosya sistemlerine de girer (`df /` toplam 154 G dolu, modeller ~57 G). Gerçek Docker + containerd verisi
  ≈ 85–97 G; kopyalar `rsync -x` ile bağlamalara girmez.
- `df /`: 192 G, 154 G dolu, 29 G boş (%85). RAM 31 G, swap 8 G.
- Çekirdek 5.15.0-198; `hisar-docker-firewall.service` etkin; 53 portu boş; Docker iptables arka ucu.
- İmajlar: `hisar-voxcpm2-poc:2.0.3` 29.4 G (eski kopya), `hisar-voxcpm2:2.0.3`, `vllm/vllm-omni:v0.26.0` (hisar-voxcpm2
  tabanı, `infra/gpu/voxcpm/Dockerfile:8` — silinmez), `vllm/vllm-openai:<none>` (sabit özetle çekilen kullanılan
  imaj), alloy, nginx, dcgm, node-exporter. Konteynerler hepsi `hisar-gpu` projesinin; birim `hisar-gpu_alloydata`.
- Ş4 bütünlük: `dpkg --verify` boş; `sudoers.d` yalnız README; cron yalnız e2scrub; `/root/.ssh/authorized_keys` ve
  `~yzgpu/.ssh/authorized_keys` boş; HF / git / gh / docker belirteci yok → YK4 ölçütüne göre temiz; yönetici kaydı
  pencere öncesi.

**Depo (`git grep`, origin/main adbdcba8; VS / MY / MAY dahil):**
- `/data/models` tüketicileri: `backend/modules/inference/adapters/gpu_compose.py:59` (vLLM `/data/models:/models:ro`),
  `:82` (`model-tools` yazılabilir; VS'den beri `cap_drop: ALL` + `DAC_OVERRIDE`, ağsız), üretilen
  `infra/compose.gpu.models.yml`, `infra/gpu/fetch-models.sh:11`, `infra/gpu/preflight.sh:8`,
  `infra/Makefile:471,482,500`, `infra/host/preflight.sh:84` (metin), `docs/15:19,108-121,194,221-222,383,480`,
  `docs/08:34,62,65`; yorum `infra/compose.gpu.yml:11`, `infra/models.toml:72`.
- `infra/gpu/preflight.sh` main'de değişmedi: Disk bölümü (`:59-64`) boş alan, yazılabilirlik, dosya sistemi türü;
  kök diskle aynı olup olmadığını ve `/` sahibini **denetlemiyor**; `:62` ipucu `sudo chown \$USER $MODELS_DIR`
  (bugünkü hatayı üreten öneri). `:6` `cd "$(dirname "$0")/.."`, `.env.gpu`'yu okur. Tüketiciler `make gpu-preflight`
  (`Makefile:454-455`), `make gpu-report` (`:480`); çıktıyı ayrıştırmazlar.
- VS'nin testi `backend/tests/modules/inference/test_models.py:63` (`test_gpu_services_are_unprivileged_and_isolated`)
  her `vllm-*` servisinin bağlamasını `["/data/models:/models:ro"]` olarak denetler (üretilen metin üzerinden);
  `model-tools` ve `gpu-test` bağlamasını ve dosyanın bütününü denetleyen test yok.
  `backend/tests/test_compose_hardening.py:159` `GPU_MODELS` dosyayı zaten yükler.
- `make gpu-firewall` = `sudo bash host/docker-firewall.sh install gpu`; `make firewall-status` = `status`. Docker
  elle başlatılınca `hisar-docker-firewall.service` tetiklenmez → B7 denetler.
- `make gpu-down` yalnızca model servislerini indirir (`Makefile`, `GPU_MODELS`); pencere bütün projeyi indirir.
- Docker / containerd veri dizininin depoda tüketicisi yok (`git grep -n "DockerRootDir\|data-root\|/var/lib/containerd"`).

**Etkileşimli kabuk (ölçüldü, 2026-12-05, `bash -i`):** yapıştırılan blokta koruma satırı yalnızca `( … )` alt
kabuğunun içindeyse sonraki satırları durdurur. Bu yüzden her blok `( set -eu; … ) 2>&1 | tee -a ~/gd.log` biçiminde
tek komut; alt kabuk bütünüyle okunduktan sonra koşar (yapıştırılan satırlar `sudo` parola istemine düşmez).
`set -e` bir `&&` zincirinin son olmayan halkasında durmaz (bash kılavuzu; bulgu 3) → bloklarda her adım ayrı satır,
denetim `koşul || d "…"` ya da `if …; then d …; fi`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Docker verisini başka diske almak | `daemon.json` `data-root`; `/var/lib/docker`'a bind; diski doğrudan bağlamak | **`data-root`** + containerd **`root`** — Docker belgesi (docs.docker.com › Engine › Daemon › "Configure the data directory location"): containerd imaj deposunda imajlar `/var/lib/containerd`'dadır, `data-root` onu taşımaz. S0 D2 gösterdi → `/etc/containerd/config.toml` `root = "/data/containerd"`. |
| Açılışta bağlama ve sıra | fstab UUID; elle `.mount` birimi; LABEL | **fstab `UUID=` + `nofail,x-systemd.device-timeout=30s`**; systemd.mount(5): `nofail` bağlamayı zorunlu kılmaz → drop-in `RequiresMountsFor=` (systemd.unit(5): Requires + After): `docker.service` → `/data /data/models`, `containerd.service` → `/data`. Elle birim yazılmaz: `/etc/systemd/system/data-models.mount` fstab birimini gölgeler (bulgu 1); B0 ve B5 `FragmentPath` / `SourcePath` ile denetler. |
| Model klasörüne `nodev,nosuid,noexec` (Ş2) | fstab'da kendi üstüne bind + seçenek; Docker `local` birim sürücüsü; ayrı bölüm | **fstab bind** (security Ş2 satırı): bayrak host bağlamasında, konteynerin `/models`'ı devralır; compose ve kod değişmez. mount(8) (util-linux ≥ 2.27): bind ile verilen seçenekler ek remount'la uygulanır; B5 `findmnt` ve B9 konteyner içi `/proc/mounts` ölçer. `/data` (Docker alanı) için `nodev,nosuid,noexec` yok (YK3). |
| Diskin kimliği (S1) | `/dev/disk/by-id` (S0: kayıt yok); seri (yok); WWN (VMware'de çoğunlukla yok); `/dev/disk/by-path`; özellik denetimi | **Özellik denetimi, biçimlendirme anında:** tek ~1 TB disk olması, bölümsüz ve imzasız olması (`wipefs -n` boş), kök dosya sisteminin atası olmaması (`lsblk -ls`), LVM'de ve bağlı olmaması. Gerekçe: güvenli olanı tanımlayan şey ad değil "boş, 1 TB, kök değil" özelliğidir; ad yeniden başlatmada değişse de bu denetimden yalnızca boş disk geçer, `sda` (200 G, bölümlü, kökün atası) hiçbir koşulda geçemez. `by-path` yalnızca "aynı yuva"yı kanıtlar, boşluğu değil → kayda basılır, denetimde kullanılmaz. Biçimlendirmeden sonra bölüm `LABEL=hisar-data` ile bulunur (`blkid -L`), fstab UUID ile. |
| Tutarlı kopya | `cp -a`; `rsync -aHAX --numeric-ids -x` | **rsync**: ön kopya canlıyken, son fark servisler durunca `--delete`; `-x` bağlamalara girmez; modellerde `--checksum` kuru koşusu boş olmalı (security: bayraklar overlay xattr ve whiteout'u taşır). |
| Bölümleme / biçim | `parted`, `fdisk`, bölümsüz `mkfs` | **`parted` GPT tek bölüm + `mkfs.ext4 -L hisar-data -m 1`**; `udevadm settle`. |
| `daemon.json` düzenleme | elle; `jq`; `python3` | **`python3` json**; doğrulama `dockerd --validate`. |
| Yapıştırılan bloğun yarıda durması | satır koruması; `( set -eu; … )`; betik dosyası | **alt kabuk** + her adım ayrı satır (bulgu 3); her yedekten önce "yedek varsa DUR" (bulgu 4). Sunucuya betik kopyalanmaz (tek seferlik iş). |
| Tekrarın önlenmesi (K3) | yalnızca belge; preflight satırı; yeni betik | **preflight'a iki satır**: `[[ / -ef "$MODELS_DIR" ]]` (aynı aygıt + düğüm; sembolik bağı izler) ve `stat -c %u /` = 0. Test deseni `backend/tests/test_docker_firewall.py` (sahte komutlar PATH başında). Yeni yardımcı yok. |
| Bağlama değişmezi testi (TN2) | yeni dosya; `test_compose_hardening.py`'ye ekleme; `test_models.py:63` yeterli mi | **`test_compose_hardening.py`'ye bir test, test-engineer** (bulgu 2): mevcut `GPU_MODELS`'i kullanır. `test_models.py:63` yalnızca `vllm-*` servislerini denetler; yeni test üretilen dosyanın bütününü (araçlar dahil) denetler. |
| Kendi kodumuz (§6 madde 0) | `make gpu-up/ps/smoke/check/models-up/down`, `make firewall-status`, `make gpu-firewall`, `make gpu-preflight`, `make gpu-bundle` | Bloklar bunları kullanır; yeni make hedefi yok. |

### Etki haritası (§10)

| Ad / yüzey | Değişiklik | Tüketiciler | Sonuç |
|---|---|---|---|
| `/data/models` yolu | yol aynı; altındaki dosya sistemi ve bağlama seçenekleri değişir | Bugün › Depo listesi | **değişmez, çünkü** yol, sahip (yzgpu) ve içerik aynı; `fetch-models.sh` dosya yazar, çalıştırmaz (venv `~/.cache`'de); vLLM `/models`'tan dosya çalıştırmaz (security (2)); B9 ölçer, düşerse B-N. Arama: `git grep -n "/data/models" -- infra backend docs ':!docs/planlar' ':!docs/denetim'` |
| Docker / containerd veri dizini, fstab, drop-in'ler, `/` sahibi (sunucu ayarı) | bloklar | depoda yok | **değişmez** |
| `infra/gpu/preflight.sh` | Disk bölümüne iki denetim (ekleme) + `:62` ipucu metni | `make gpu-preflight`, `make gpu-report`, docs/15:185-194 | çıktı insan içindir → Makefile değişmez; docs/15 Disk satırı adım 3. Arama: `git grep -n "preflight.sh\|gpu-preflight" -- infra backend docs .github ':!docs/planlar' ':!docs/denetim'` (`host/preflight.sh` ayrı betik) |
| `backend/tests/test_gpu_preflight.py` | yeni | — | yok (yalnızca ekleme) |
| `backend/tests/test_compose_hardening.py` | bir test eklenir | — | yok (yalnızca ekleme; `GPU_MODELS` okunur) |
| docs/15 Adım 1, Adım 4 Disk satırı, §9 | metin | — | devops, adım 3 |

Saklanan veri, dış yüzey, sözleşme, şema, kural kapsamı: yok.

### Tasarım

```text
sdb (1 TB, GPT) └─ sdb1 ext4 LABEL=hisar-data → /data   root:root 755
  fstab: UUID=<sdb1> /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2
  fstab: /data/models /data/models none bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0
  fstab (eski, yorum): # GD-<STAMP> kaldırıldı: UUID=f9dc8830-… /data/models ext4 defaults 0 2
  /data/models/      yzgpu:yzgpu 755   ← konteynerlere yalnızca bu; nodev,nosuid,noexec
  /data/docker/      daemon.json "data-root"
  /data/containerd/  config.toml root
/etc/systemd/system/docker.service.d/gd-data.conf:      RequiresMountsFor=/data /data/models
/etc/systemd/system/containerd.service.d/gd-data.conf:  RequiresMountsFor=/data
/  root:root 755 (Ş1; geri dönüşte geri alınmaz)
```

`data-models.mount` yalnızca fstab'dan üretilir (`/run/systemd/generator/data-models.mount`; çalışan bind bağlamada systemd `What` gerçek diski gösterir, denetim `findmnt` FSROOT `/models` ile);
B0 bugünkü birimin fstab kaynaklı olduğunu, B5 yenisinin aynı yerden geldiğini denetler. Bind satırı açılışta
gelmezse Docker açılmaz (kapalı hata, port açılmaz).

**Yama değildir, çünkü** kurulum belgesinin ikinci disk yolu, Docker'ın `data-root`'u, containerd'nin `root`'u,
systemd'nin `RequiresMountsFor`'u ve util-linux'un bind seçenekleri kullanılıyor; kodda geçici çözüm yok.

**Q4'e devredilen (TN3):** `--trust-remote-code` öncesi GD bitmiş ve kabul 2 sağlanmış olmalı. Çıkış kısıtı ve
`cap_drop` / `no-new-privileges` VS ile main'de (`gpu_compose.py`, `docker-firewall.sh`); sunucuya dağıtımı VS'nin
işi. `noexec` Python `import`'una karşı koruma değildir (security (2)).

### Adımlar (adım başı commit)

**Adım 0 — S0 (TL): tamamlandı** (yukarıda). **Adım 1 — security danışması: tamamlandı**
(`docs/denetim/2026-12-05-guvenlik-danisma-gd.md`, veto yok; Ş1–Ş4 bloklarda).

**Adım 2 — Sunucu blokları B0–B9 (TL).** Commit yok. Çıktılar (`~/gd-b0.txt`, `~/gd.log`) TL'den yöneticiye;
yönetici `docs/denetim/<tarih>-gd-sunucu-kaydi.md`'yi yazar: kabul 1–5 ve 8 satır satır; B-A ve S6 sonrası eklenir.
Beklenmeyen çıktı (`DUR` satırı) → durulur; planda öngörülmeyen durum yeni plan sürümüdür.

**Adım 3 — devops.** Dosyalar:
- `infra/gpu/preflight.sh` Disk bölümü:
  - bölüm başında, `MODELS_DIR`'den bağımsız: `[[ "$(stat -c %u /)" == 0 ]] && ok "/ sahibi root" || fail "/ sahibi root değil: root olmayan kullanıcı üst dizinleri değiştirebilir (sudo chown root:root /; docs/15 › Adım 1)"`;
  - `if [[ -d "$MODELS_DIR" ]]` dalında: `[[ / -ef "$MODELS_DIR" ]] && fail "$MODELS_DIR kök dosya sisteminin kendisi: konteynerler bütün diski görür (docs/15 › Adım 1)" || ok "$MODELS_DIR kök dosya sisteminden ayrı"`;
  - `:62` ipucu: `sudo chown \$USER $MODELS_DIR` yerine "bağlama noktasına değil, klasöre: docs/15 › Adım 1".
- `backend/tests/test_gpu_preflight.py` (yeni; dizin test-engineer'ın, testi değişikliği yapan devops yazar —
  team-workflow › Testi kim yazar; bulgu 2 kaydı "preflight testi devops'ta kalabilir"). Betik
  `tmp_path/infra/gpu/preflight.sh`'ye kopyalanıp oradan koşulur (gerçek `infra/.env.gpu` okunmaz). Sahte
  `nvidia-smi`, `docker`, `curl`, `lsblk`, `ss`, `systemctl`, `timedatectl`, `stat` (`-c %u /` → `$ROOT_UID`,
  varsayılan 0) PATH başında; ağ yok. Durumlar: `MODELS_DIR=/` → kök HATA satırı **var**; `MODELS_DIR=<tmp>/link`
  (`link → /`) → **var**; `MODELS_DIR=<tmp>/models` → **yok**, `ok` satırı **var**; `ROOT_UID=1000` → `/` sahibi HATA
  **var**; `ROOT_UID=0` → **yok**, `ok` **var**. Ölçüt satırın varlığı / yokluğu, çıkış kodu değil. Kırmızı örnek
  (iletide): `-ef` → `==` yapılınca bağ durumu düşer; `stat` satırı kaldırılınca `ROOT_UID=1000` düşer.
- `docs/15-gpu-kurulum.md`: Adım 1 — ayrı disk varsa `/data` yolu standart (`LABEL=hisar-data`, UUID'li fstab satırı,
  model klasörü bind satırı `nodev,nosuid,noexec`); `chown` yalnızca `models/` alt klasörüne
  (`sudo install -d -o "$USER" -m 755 /data/models`), hiçbir zaman bağlama noktasına ya da `/`'ye; tek disk yolunda
  "klasör oluştur, kök birimi `/data/models`'a bağlama" uyarısı ve `findmnt -T /data/models` + `stat -c %U:%G /`
  denetimi. Adım 2 sonrası notu: Docker `data-root`, containerd `root`, drop-in'ler. Adım 4 Disk satırına iki yeni
  denetim; §9'a iki yeni HATA → çözüm.
- Hedefli: `cd backend && uv run --frozen pytest -q tests/test_gpu_preflight.py tests/test_gpu_targets.py`,
  `uv run --frozen ruff check .`, `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`,
  `bash -n ../infra/gpu/preflight.sh`. Belge aynı commit'te; `Denetim:` satırı.

**Adım 4 — test-engineer.** `backend/tests/test_compose_hardening.py`'ye bir test (TN2, YK2): mevcut `GPU_MODELS` ile
her `vllm-*` servisinin `volumes`'u tam olarak `["/data/models:/models:ro"]`, `model-tools`'unki tam olarak
`["/data/models:/models"]`, öteki servislerde `volumes` yok; hiçbir bağlamanın kaynağı `/data/models` dışında değil.
Kırmızı örnek (iletide): bir `vllm-*` bağlaması `/:/models:ro` yapılınca düşer. Hedefli:
`uv run --frozen pytest -q tests/test_compose_hardening.py`. Adım 3'ten bağımsız (ayrı dosya), aynı aşamada.

**Adım 5 — sunucuda yeni ön kontrol (TL).** Adım 3 commit'inden sonra yerelde `make gpu-bundle`, paket sunucuya;
sunucuda bir kez `make gpu-preflight`: Disk bölümünde iki yeni `ok`. Sonuç sunucu kaydına.

**Adım 6 — S6 (TL).** B9 kaydından en erken bir gün sonra, TL'nin o gün yazılı onayıyla. Kabul 6 sunucu kaydına.

### Sunucu blokları (TL koşar; `yzgpu@172.16.225.20`, `~/hisar`)

Kural: her blok bütün hâlinde yapıştırılır. **Başarı = son satır `<blok> TAMAM`.** `DUR:` satırı görülürse ya da
`TAMAM` gelmezse sonraki bloğa geçilmez, çıktı yöneticiye. Sır ve dosya içeriği basılmaz. Sıra:
B0 → B1 → B2 (pencere öncesi, kesintisiz) → **pencere** B3 → B4 → B5 → B6 → B7 → B8 → (~10 dk) B9 → uygulama
sunucusunda `make gpu-check`. Sorun olursa B-G (geri dönüş).

#### B0 — Ön denetim (salt okuma; B1'den önce, istenen zaman)

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v
echo "== mount birimi (beklenen: fstab kaynaklı)"
systemctl show -p FragmentPath,SourcePath,What data-models.mount
[[ $(systemctl show -p SourcePath --value data-models.mount) == /etc/fstab ]] || d "data-models.mount fstab'dan değil"
[[ $(systemctl show -p FragmentPath --value data-models.mount) == /run/systemd/generator/data-models.mount ]] || d "data-models.mount elle yazılmış birim"
for u in data.mount data-models.mount; do [[ ! -e /etc/systemd/system/$u ]] || d "/etc/systemd/system/$u var (fstab birimini gölgeler)"; done
[[ $(grep -cE '^[^#][^[:space:]]*[[:space:]]+/data/models[[:space:]]' /etc/fstab) == 1 ]] || d "fstab'da tek /data/models satırı yok"
echo "== sdb kimliği (kayıt için)"
lsblk -d -o NAME,SIZE,TYPE,MODEL,WWN,SERIAL,ROTA
ls -l /dev/disk/by-path/ | grep -E 'sd[a-z]$' || echo "by-path kaydı yok"
DISK=/dev/sdb
[[ $(lsblk -dno TYPE $DISK) == disk ]] || d "sdb disk değil"
SIZE=$(lsblk -bdno SIZE $DISK)
(( SIZE > 900000000000 && SIZE < 1200000000000 )) || d "sdb ~1 TB değil: $SIZE"
[[ $(lsblk -bdno SIZE | awk '$1 > 900000000000' | wc -l) == 1 ]] || d "birden çok ~1 TB disk"
[[ -z $(lsblk -no NAME $DISK | tail -n +2) ]] || d "sdb'de bölüm var"
[[ -z $(sudo wipefs -n $DISK) ]] || d "sdb'de imza var"
if lsblk -lsno NAME "$(findmnt -no SOURCE /)" | grep -qx sdb; then d "sdb kök diskin parçası"; fi
if sudo pvs --noheadings -o pv_name | grep -q sdb; then d "sdb LVM'de"; fi
[[ -z $(lsblk -no MOUNTPOINT $DISK | tr -d '[:space:]') ]] || d "sdb bağlı"
echo "== araçlar ve Docker ayarı"
mount --version | head -1
containerd --version
sudo findmnt --verify || d "bugünkü fstab doğrulanmıyor"
[[ -f /etc/containerd/config.toml ]] || d "/etc/containerd/config.toml yok"
if sudo grep -qE '^\s*root\s*=' /etc/containerd/config.toml; then d "containerd root zaten ayarlı"; fi
sudo python3 -c 'import json,sys; d=json.load(open("/etc/docker/daemon.json")); print("daemon.json:", sorted(d)); sys.exit("data-root" in d)' || d "data-root zaten ayarlı"
[[ ! -e ~/gd-geri.txt ]] || d "~/gd-geri.txt var (B1 daha önce koşmuş)"
echo "B0 TAMAM" ) 2>&1 | tee ~/gd-b0.txt
```

Başarı: `B0 TAMAM`. `mount --version` util-linux ≥ 2.27 olmalı (yönetici okur).

#### B1 — Diski hazırla (kesinti yok; **geri alınamaz: TL açık onayı**)

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v
DISK=/dev/sdb
[[ ! -e ~/gd-geri.txt ]] || d "~/gd-geri.txt var (B1 daha önce koşmuş)"
[[ $(lsblk -dno TYPE $DISK) == disk ]] || d "sdb disk değil"
SIZE=$(lsblk -bdno SIZE $DISK)
(( SIZE > 900000000000 && SIZE < 1200000000000 )) || d "sdb ~1 TB değil: $SIZE"
[[ $(lsblk -bdno SIZE | awk '$1 > 900000000000' | wc -l) == 1 ]] || d "birden çok ~1 TB disk"
[[ -z $(lsblk -no NAME $DISK | tail -n +2) ]] || d "sdb'de bölüm var"
[[ -z $(sudo wipefs -n $DISK) ]] || d "sdb'de imza var"
if lsblk -lsno NAME "$(findmnt -no SOURCE /)" | grep -qx sdb; then d "sdb kök diskin parçası"; fi
if sudo pvs --noheadings -o pv_name | grep -q sdb; then d "sdb LVM'de"; fi
[[ -z $(lsblk -no MOUNTPOINT $DISK | tr -d '[:space:]') ]] || d "sdb bağlı"
echo "STAMP=$(date +%Y%m%d-%H%M)" > ~/gd-geri.txt
cat ~/gd-geri.txt
sudo parted -s $DISK mklabel gpt mkpart hisar-data ext4 1MiB 100%
sudo partprobe $DISK
sudo udevadm settle
[[ $(lsblk -no PKNAME ${DISK}1) == sdb ]] || d "sdb1 oluşmadı"
sudo mkfs.ext4 -q -L hisar-data -m 1 ${DISK}1
DEV=$(sudo blkid -L hisar-data)
[[ $DEV == ${DISK}1 ]] || d "hisar-data etiketi $DEV'de"
sudo mkdir -p /mnt/gd-yeni
sudo mount "$DEV" /mnt/gd-yeni
sudo install -d -o yzgpu -g yzgpu -m 755 /mnt/gd-yeni/models
sudo blkid "$DEV"
df -h /mnt/gd-yeni
stat -c '%U:%G %a %n' /mnt/gd-yeni /mnt/gd-yeni/models
echo "B1 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Başarı: `B1 TAMAM`; `df` ~1 T boş. Sunucu B3'ten önce yeniden başlarsa önce
`sudo mount "$(sudo blkid -L hisar-data)" /mnt/gd-yeni`. Geri dönüş: `sudo umount /mnt/gd-yeni` (canlı sisteme
dokunulmadı).

#### B2 — Ön kopya (kesinti yok; servisler çalışırken; yeniden koşulabilir)

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v; cd ~
findmnt /mnt/gd-yeni >/dev/null || d "/mnt/gd-yeni bağlı değil"
MODELS=$(for x in /*/; do if [[ -f "$x/config.json" ]]; then echo "${x%/}"; fi; done)
echo "$MODELS"; echo "model sayısı: $(wc -w <<<"$MODELS")"
sudo rsync -aHAX --numeric-ids --info=progress2 $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/
[[ -z $(sudo rsync -aHAXn --checksum --itemize-changes $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/) ]] || d "model kopyası içerikte farklı"
for p in docker containerd; do
  rc=0
  sudo rsync -aHAX --numeric-ids --sparse -x --info=progress2 /var/lib/$p/ /mnt/gd-yeni/$p/ || rc=$?
  [[ $rc == 0 || $rc == 24 ]] || d "$p kopyası çıkış $rc"
done
sudo du -sh /mnt/gd-yeni/models/* /mnt/gd-yeni/docker /mnt/gd-yeni/containerd
echo "B2 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Başarı: `B2 TAMAM`; model sayısı 6 (fazlası da taşınır, listesi kayda). Çıkış 24 (kopyalanırken kaybolan dosya)
canlı Docker'da olağan; son fark B4'te.

#### B3 — Pencere başı: servisleri durdur

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~/hisar/infra
DEV=$(sudo blkid -L hisar-data)
[[ $(findmnt -no SOURCE /mnt/gd-yeni) == "$DEV" ]] || d "/mnt/gd-yeni bağlı değil: sudo mount \"\$(sudo blkid -L hisar-data)\" /mnt/gd-yeni, sonra bu blok"
docker image ls -q | sort -u | wc -l > ~/gd-imaj-sayisi.txt
docker volume ls -q | sort > ~/gd-birimler.txt
echo "imaj: $(cat ~/gd-imaj-sayisi.txt)"; cat ~/gd-birimler.txt
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml down
[[ -z $(docker ps -q) ]] || d "konteyner kaldı"
echo "B3 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

#### B4 — Docker'ı durdur, son farkı al

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
DEV=$(sudo blkid -L hisar-data)
[[ $(findmnt -no SOURCE /mnt/gd-yeni) == "$DEV" ]] || d "/mnt/gd-yeni bağlı değil: sudo mount \"\$(sudo blkid -L hisar-data)\" /mnt/gd-yeni, sonra bu blok"
sudo systemctl stop docker.socket docker.service containerd
if systemctl is-active --quiet docker containerd; then d "Docker / containerd durmadı"; fi
MODELS=$(for x in /*/; do if [[ -f "$x/config.json" ]]; then echo "${x%/}"; fi; done)
sudo rsync -aHAX --numeric-ids --delete $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/
sudo rsync -aHAX --numeric-ids --sparse -x --delete /var/lib/docker/ /mnt/gd-yeni/docker/
sudo rsync -aHAX --numeric-ids --sparse -x --delete /var/lib/containerd/ /mnt/gd-yeni/containerd/
echo "B4 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

#### B5 — Bağlamalar: eski bağlamayı kaldır, `/` sahibini düzelt (Ş1), `/data` ve kipli `/data/models` (Ş2)

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
DEV=$(sudo blkid -L hisar-data)
[[ $(findmnt -no SOURCE /mnt/gd-yeni) == "$DEV" ]] || d "/mnt/gd-yeni hisar-data değil"
[[ ! -e /etc/fstab.gd-$STAMP ]] || d "fstab yedeği zaten var"
sudo cp -a /etc/fstab /etc/fstab.gd-$STAMP
sudo sed -i -E 's|^([^#][^[:space:]]*[[:space:]]+/data/models[[:space:]].*)$|# GD-'"$STAMP"' kaldırıldı: \1|' /etc/fstab
if grep -qE '^[^#][^[:space:]]*[[:space:]]+/data/models[[:space:]]' /etc/fstab; then d "eski fstab satırı duruyor"; fi
UUID=$(sudo blkid -s UUID -o value "$DEV")
[[ -n $UUID ]] || d "UUID okunamadı"
printf '%s\n' "UUID=$UUID /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2" \
  "/data/models /data/models none bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0" \
  | sudo tee -a /etc/fstab
sudo findmnt --verify || d "fstab doğrulaması hatalı (eski bağlama yerinde; B-G)"
sudo umount /data/models
if findmnt /data/models >/dev/null; then d "/data/models hâlâ bağlı"; fi
stat -c 'önce: %U:%G %a %n' /
sudo chown root:root /
sudo chmod 755 /
[[ $(stat -c '%U:%G %a' /) == "root:root 755" ]] || d "/ sahibi düzelmedi"
sudo umount /mnt/gd-yeni
sudo systemctl daemon-reload
sudo mount /data
sudo mount /data/models
[[ $(findmnt -no SOURCE /data) == "$DEV" ]] || d "/data yeni diskte değil"
if [[ / -ef /data/models ]]; then d "/data/models hâlâ kök"; fi
OPTS=$(findmnt -no OPTIONS /data/models)
for o in nodev nosuid noexec; do [[ ,$OPTS, == *,$o,* ]] || d "/data/models $o yok ($OPTS)"; done
[[ $(systemctl show -p FragmentPath --value data-models.mount) == /run/systemd/generator/data-models.mount ]] || d "data-models.mount fstab birimi değil"
[[ $(findmnt -no FSROOT /data/models) == /models && $(findmnt -no SOURCE /data/models) == "$DEV[/models]" ]] || d "/data/models yeni diskin models klasörü değil"
findmnt -o TARGET,SOURCE,OPTIONS /data /data/models
ls -la /data/models
stat -c 'sonra: %U:%G %a %n' / /data /data/models
echo "B5 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Başarı: `B5 TAMAM`; `/data/models` altında altı model + `MANIFEST.tsv`, sahibi yzgpu. `target is busy` → bütün
kabuklarda `cd ~`, B5 yeniden (yedek varsa `DUR` verir: önce yöneticiye).

#### B6 — Docker ve containerd'yi yeni diske yönlendir, başlat, say

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
J=/etc/docker/daemon.json; C=/etc/containerd/config.toml
[[ ! -e $J.gd-$STAMP ]] || d "daemon.json yedeği zaten var"
[[ ! -e $C.gd-$STAMP ]] || d "config.toml yedeği zaten var"
if sudo grep -qE '^\s*root\s*=' $C; then d "containerd root satırı zaten var"; fi
[[ ! -e /var/lib/docker.gd-eski ]] || d "/var/lib/docker.gd-eski zaten var"
[[ ! -e /var/lib/containerd.gd-eski ]] || d "/var/lib/containerd.gd-eski zaten var"
sudo cp -a $J $J.gd-$STAMP
sudo python3 - <<'PY'
import json, pathlib
p = pathlib.Path("/etc/docker/daemon.json")
d = json.loads(p.read_text())
d["data-root"] = "/data/docker"
p.write_text(json.dumps(d, indent=2) + "\n")
print("daemon.json anahtarları:", sorted(d))
PY
sudo dockerd --validate --config-file $J
sudo cp -a $C $C.gd-$STAMP
sudo sed -i '1i root = "/data/containerd"' $C
sudo containerd config dump | grep -qE "^root = [\"']/data/containerd[\"']\$" || d "containerd root okunmadı"
sudo mkdir -p /etc/systemd/system/docker.service.d /etc/systemd/system/containerd.service.d
printf '[Unit]\nRequiresMountsFor=/data /data/models\n' | sudo tee /etc/systemd/system/docker.service.d/gd-data.conf
printf '[Unit]\nRequiresMountsFor=/data\n' | sudo tee /etc/systemd/system/containerd.service.d/gd-data.conf
sudo mv /var/lib/docker /var/lib/docker.gd-eski
sudo mv /var/lib/containerd /var/lib/containerd.gd-eski
sudo systemctl daemon-reload
sudo systemctl start containerd docker.socket docker
systemctl show -p RequiresMountsFor docker containerd
[[ $(docker info --format '{{.DockerRootDir}}') == /data/docker ]] || d "Docker kökü /data/docker değil"
N=$(docker image ls -q | sort -u | wc -l)
[[ $N == "$(cat ~/gd-imaj-sayisi.txt)" ]] || d "imaj sayısı $N, önce $(cat ~/gd-imaj-sayisi.txt)"
docker volume ls -q | sort | diff - ~/gd-birimler.txt || d "birimler farklı"
[[ -z $(docker ps -q) ]] || d "beklenmeyen konteyner açık"
echo "B6 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Başarı: `B6 TAMAM` ("configuration OK", `RequiresMountsFor` satırları, imaj sayısı ve birimler aynı).

#### B7 — Güvenlik duvarı, servisler açılmadan önce (Ş3)

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v; cd ~/hisar/infra
if ! sudo iptables -C DOCKER-USER -j HISAR-FW 2>/dev/null; then echo "atlama yok → make gpu-firewall"; make gpu-firewall; fi
sudo iptables -C DOCKER-USER -j HISAR-FW || d "DOCKER-USER → HISAR-FW atlaması yok"
make firewall-status
echo "B7 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

#### B8 — Servisleri aç

```bash
( set -eu; cd ~/hisar/infra
make gpu-up
echo "B8 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Model yüklemesi birkaç dakika sürer (`start_period` 600 s); ~10 dk sonra B9.

#### B9 — Doğrulama (salt okuma; kabul 1–5 ve 8)

```bash
( set -u; sudo -v; cd ~/hisar/infra; h=0; ok() { echo "OK    $*"; }; no() { echo "HATA  $*"; h=1; }
DEV=$(sudo blkid -L hisar-data)
[[ $(findmnt -no SOURCE /data) == "$DEV" ]] && ok "1 /data yeni diskte" || no "1 /data kaynağı $(findmnt -no SOURCE /data)"
if [[ / -ef /data/models ]]; then no "1 /data/models kök"; else ok "1 /data/models kökten ayrı"; fi
OPTS=$(findmnt -no OPTIONS /data/models)
for o in nodev nosuid noexec; do [[ ,$OPTS, == *,$o,* ]] && ok "1 /data/models $o" || no "1 /data/models $o yok"; done
M="docker compose --env-file .env.gpu -f compose.gpu.models.yml"
for s in $($M ps --format '{{.Service}}' | grep '^vllm-'); do
  out=$($M exec -T "$s" sh -c 'test -e /models/etc && echo KOK; while read -r a b c o r; do [ "$b" = /models ] && echo "$o"; done < /proc/mounts')
  [[ $out != *KOK* ]] && ok "2 $s: /models yalnızca modeller" || no "2 $s: /models kökü gösteriyor"
  for o in ro nodev nosuid noexec; do [[ ,$out, == *,$o,* ]] || no "2 $s: /models $o yok ($out)"; done
done
[[ $(docker info --format '{{.DockerRootDir}}') == /data/docker ]] && ok "3 Docker /data/docker" || no "3 Docker kökü"
sudo containerd config dump | grep -qE "^root = [\"']/data/containerd[\"']\$" && ok "3 containerd /data/containerd" || no "3 containerd kökü"
make gpu-ps
make gpu-smoke && ok "4 gpu-smoke" || no "4 gpu-smoke"
sudo findmnt --verify && ok "5 fstab doğrulaması" || no "5 fstab doğrulaması"
systemctl show -p FragmentPath,What data-models.mount
[[ $(systemctl show -p FragmentPath --value data-models.mount) == /run/systemd/generator/data-models.mount ]] && ok "5 data-models.mount fstab birimi" || no "5 data-models.mount"
systemctl show -p RequiresMountsFor docker containerd
systemctl list-dependencies docker.service --no-pager | grep -E 'data(-models)?\.mount'
sudo iptables -C DOCKER-USER -j HISAR-FW && ok "Ş3 güvenlik duvarı" || no "Ş3 güvenlik duvarı"
[[ $(stat -c '%U:%G %a' /) == "root:root 755" ]] && ok "8 / root:root 755" || no "8 / $(stat -c '%U:%G %a' /)"
make gpu-preflight 2>&1 | sed -n '/== Disk/,/== Ağ/p'
df -h / /data
if [[ $h == 0 ]]; then echo "B9 TAMAM"; else echo "B9: HATA var, yöneticiye"; fi ) 2>&1 | tee -a ~/gd.log
```

Başarı: `B9 TAMAM`; sonra uygulama sunucusunda `cd ~/hisar/infra && make gpu-check` (hepsi `SAĞLIKLI`). `gpu-ps`
servisleri `healthy` değilse birkaç dakika sonra B9 yeniden. Pencere biter; yönetici sunucu kaydını yazar.

#### B-N — Yalnızca bir model `/models`'tan dosya çalıştıramadığı için düşerse

Log: `Permission denied`, `failed to map segment from shared object`. `noexec` kalkar, `nodev,nosuid` kalır (Ş2'nin
zorunlu kısmı); bağlama yerinde değişir (Docker bu bağlamayı ister):

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v; cd ~/hisar/infra
make gpu-down
sudo sed -i -E 's|^(/data/models /data/models none bind,nodev,nosuid),noexec,|\1,|' /etc/fstab
grep -n '^/data/models' /etc/fstab
sudo mount -o remount,bind,nodev,nosuid,exec /data/models
findmnt -no OPTIONS /data/models
make gpu-models-up
echo "B-N TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Sonra B9 (bu durumda `noexec` HATA satırları beklenir; kabul 1 / 2 notu). Olay sunucu kaydına ve security'ye.

#### B-A — İlk yeniden başlatmadan sonra (kabul 5; salt okuma)

```bash
( set -u; cd ~/hisar/infra
findmnt -o TARGET,SOURCE,OPTIONS /data /data/models
stat -c '%U:%G %a %n' /
docker info --format '{{.DockerRootDir}}'
sudo iptables -C DOCKER-USER -j HISAR-FW && echo "güvenlik duvarı var" || echo "HATA: güvenlik duvarı yok → make gpu-firewall, yöneticiye"
make gpu-ps ) 2>&1 | tee -a ~/gd.log
```

Başarı: `/data` yeni diskte, `/data/models` `noexec` dahil, `/data/docker`, "güvenlik duvarı var", servisler
`healthy`; uygulama sunucusundan `make gpu-check`. Pencerede yeniden başlatma yapılmaz (BMC yok; açılışı bozan hata
uzaktan düzeltilemeyebilir; yeni çekirdek NVIDIA modülünü bozabilir, docs/08).

#### B-G — Geri dönüş (B3–B9 arasında bir şey tutmazsa; eski kopyalar yerinde)

```bash
( set -u; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~/hisar/infra; G_OK=1
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml down
sudo systemctl stop docker.socket docker.service containerd
for f in /etc/fstab /etc/docker/daemon.json /etc/containerd/config.toml; do
  if [[ -f $f.gd-$STAMP ]]; then sudo cp -a $f.gd-$STAMP $f; echo "$f geri yüklendi"; fi
done
sudo rm -f /etc/systemd/system/docker.service.d/gd-data.conf /etc/systemd/system/containerd.service.d/gd-data.conf
for p in docker containerd; do
  if [[ -d /var/lib/$p.gd-eski ]]; then
    if [[ -e /var/lib/$p ]]; then echo "DUR: /var/lib/$p var; geri taşınmadı"; G_OK=0
    else sudo mv /var/lib/$p.gd-eski /var/lib/$p; echo "/var/lib/$p geri geldi"; fi
  fi
done
if findmnt /data/models >/dev/null; then sudo umount /data/models; fi
if findmnt /data >/dev/null; then sudo umount /data; fi
sudo systemctl daemon-reload
sudo mount -a
findmnt -o TARGET,SOURCE,FSROOT /data/models
stat -c '%U:%G %a %n' /
if [[ $G_OK == 1 ]]; then sudo systemctl start containerd docker.socket docker; echo "GERİ DÖNÜŞ TAMAM: şimdi B7, sonra B8"
else echo "DUR: Docker başlatılmadı; yöneticiye"; fi ) 2>&1 | tee -a ~/gd.log
```

Geri dönüş bugünkü bağlamayı (güvenlik açığı) geri getirir; `/` root sahipli kalır (Ş1 geri alınmaz). Sonra
`model-tools` / `make gpu-fetch` çalıştırılmaz (security (3)). Yeni disk bağlı değildir; yeniden denemeden önce
yöneticiye.

#### S6 — Eski kopyaları silme (ayrı gün, **TL yazılı onayı; geri alınamaz**)

Önce ölç (silme yok):

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v
sudo mkdir -p /mnt/gd-kok
findmnt /mnt/gd-kok >/dev/null || sudo mount --bind / /mnt/gd-kok
for x in /mnt/gd-kok/*/; do if [[ -f "$x/config.json" ]]; then sudo du -sh "$x"; fi; done
sudo du -sh /var/lib/docker.gd-eski /var/lib/containerd.gd-eski
sudo ls -A /mnt/gd-kok/data/models
if [[ /mnt/gd-kok/Qwen3.8-27B-FP8 -ef /data/models/Qwen3.8-27B-FP8 ]]; then d "aynı dosya"; fi
df -h /
echo "S6-ölç TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Başarı: `S6-ölç TAMAM`; `/mnt/gd-kok/data/models` boş. TL onayından sonra:

```bash
( set -eu; d() { echo "DUR: $*"; exit 1; }; sudo -v
findmnt /mnt/gd-kok >/dev/null || d "/mnt/gd-kok bağlı değil (önce ölç bloğu)"
if [[ /mnt/gd-kok/Qwen3.8-27B-FP8 -ef /data/models/Qwen3.8-27B-FP8 ]]; then d "aynı dosya"; fi
for x in /mnt/gd-kok/*/; do if [[ -f "$x/config.json" ]]; then sudo rm -rf --one-file-system "$x"; fi; done
sudo rm -f /mnt/gd-kok/MANIFEST.tsv
sudo rm -rf --one-file-system /var/lib/docker.gd-eski /var/lib/containerd.gd-eski
sudo umount /mnt/gd-kok
sudo rmdir /mnt/gd-kok
df -h /
echo "S6 TAMAM" ) 2>&1 | tee -a ~/gd.log
```

Başarı: `S6 TAMAM`, kök ≤ %20 (kabul 6). Silmeden sonra geri dönüş yalnızca yeni diskten geri kopyalamayla.

### Anayasa / ADR etkisi

Yok. ADR-016 / 3. tur Y5'in amacı (konteynerler Docker verisini görmez) GPU sunucusunda sağlanır, ön kontrol ve statik
testle korunur. Kural kapsamı değişmez.

### Doğrulama

- Sunucu: B0, B9, B-A, S6 çıktıları → `docs/denetim/<tarih>-gd-sunucu-kaydi.md` (kabul 1–5, 8; B-A; kabul 6; adım 5).
- Adım 3 / 4: yukarıdaki hedefli komutlar; teslim öncesi tam koşu `cd backend && uv run --frozen pytest -q`;
  `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- Blok sözdizimi plan zamanında ölçüldü: her blok `bash -n` ile (oturum geçici dizini; çıktı 0).
- Görsel doğrulama yok. Teslim kapısı: auditor, adım 3–4 commit'leri ve sunucu kaydıyla.

### Kararlar

| No | Konu | Karar |
|---|---|---|
| K1 | Docker verisi aynı pencerede | TL: evet (reddedilen: yalnızca modeller) |
| K2 | Disk düzeni | Yönetici: tek bölüm `/data` (reddedilen: iki bölüm) |
| K3 | Tekrarı önleyen ön kontrol | TL: evet (reddedilen: yalnızca belge) |
| YK1 | Preflight'a `/` sahibi denetimi | Yönetici: adım 3 |
| YK2 | Bağlama değişmezi testi | Yönetici: adım 4, test-engineer, `test_compose_hardening.py` (sürüm 2'de devops / yeni dosya; bulgu 2) |
| YK3 | `/data` seçenekleri | Yönetici: `nodev,nosuid` yok, `noexec` asla |
| YK4 | Sır döndürme | Yönetici: yok, Ş4 temiz (S0); anomali olsaydı pencere ertelenirdi |
| YK5 | Ş1–Ş4 türü | Yönetici: (C), sürüm 2 |
| YK6 | Daraltma (TL "Daralt") | Yönetici: S0'a göre tek dal (F1, D2); F2, elle bağlama, D1, R1 silindi; pencerede yeniden başlatma yok (B-A ilk açılışta); diskin kimliği özellik denetimiyle; eski imaj temizliği kapsam dışı; kod adımlarından önce dal main'e güncellenir |

### İzleme

| İstek | Madde |
|---|---|
| "modellerin tamamı oraya taşınmalı" | B2 / B4 model taraması (`config.json` olan her kök klasör), B5 `ls` |
| "1 TB lik diske taşıyalım ağırlıklar orada dursun" | Tasarım, B1, B5, kabul 1–2 |
| "başka taşınacak şeyler varsa onları da taşımamız lazım" | K1, B2 / B4 / B6 (Docker + containerd), S6 |
| "çok basit, temel şeyler; çok döngü" (sürüm 3) | Tek dal, blok başına tek iş ve `TAMAM` ölçütü, TL sorusu yok (YK6) |
| TL: hız sorusu | Sayfa 1 › Neden › Hız |
| Yönetici: Qwen4 sığmıyor | Sayfa 1 › Neden › Yer |

#### Şart → madde (sürüm 2 kaydı, `docs/denetim/2026-12-06-gd-tasarim-2.md`)

| Bulgu | Madde |
|---|---|
| 1 F2 eski birim, dal ölçütü, elle bağlama geri dönüşü | S0 F1 dalını gösterdi; F2 ve elle bağlama dalları silindi. B0: `SourcePath=/etc/fstab`, `FragmentPath=/run/systemd/generator/data-models.mount`, `/etc/systemd/system/*.mount` yok, tek fstab satırı — tutmazsa DUR. B5 ve B9: yeni birimin `FragmentPath` (generator) ve `What=/data/models` denetimi. B-G yalnızca fstab'ı geri yükler (F1). B9'da `systemctl list-dependencies docker.service` (öneri). |
| 2 TN2 sahipliği | Adım 4 test-engineer, `test_compose_hardening.py`, mevcut `GPU_MODELS`; preflight testi devops'ta (`test_gpu_preflight.py`) |
| 3 `&&` zincirinde `set -e` | Bütün bloklarda her adım ayrı satır; denetimler `|| d` / `if … then d` |
| 4 yedeğin üzerine yazılması | B5 / B6'da her `cp -a` öncesi "yedek varsa DUR"; containerd `root` satırı varsa DUR; B1 `~/gd-geri.txt` varsa DUR |
| 5 kabul 1 / 2 ve B-N | Kabul 1 ve 2 metni B-N notuyla |
| Öneri: `noatime` remount'ta düşebilir | Etkisi önemsiz; B-N bloğunda değişmedi |

#### Şart → madde (sürüm 1 kayıtları; sürüm 3'teki yerleri)

| Kaynak | Madde |
|---|---|
| Denetmen 1 / security Ş1 `/` sahipliği | B5 `chown` / `chmod` ve denetim, B9 / B-A `stat`, kabul 8; B-G geri almaz; docs/15 `chown` yalnızca `models/` |
| Denetmen 2 containerd sırası | B6 containerd drop-in, `RequiresMountsFor` çıktısı, B-G `rm` |
| Denetmen 3 karışık D1/D2 | D1 silindi; tek dal D2 |
| Denetmen 4 kabul 6 | Kabul 6 S6 sonrası; risk (5) |
| Denetmen 5a–c test tasarımı | Adım 3 test (kopyadan koşum, bağ durumu, satır ölçütü) |
| Denetmen 6 geri dönüş `mv` hedefi | B-G hedef varsa taşımaz, Docker başlatılmaz; B6 `.gd-eski` varsa DUR |
| Denetmen 7 `STAMP` | B3–B6, B-G `source ~/gd-geri.txt; : "${STAMP:?}"` alt kabukta |
| Denetmen 8 / security Ş3 güvenlik duvarı | B7 (Docker sonrası, `gpu-up` öncesi), B9, B-A, B-G notu |
| Security Ş2 `nodev,nosuid,noexec` | B5 fstab satırı (aynen) ve denetim, B9 konteyner içi, docker drop-in, B-N |
| Security Ş4 bütünlük | S0 (temiz), YK4 |
| Security DÜŞÜK diskin kimliği | B0 / B1 özellik denetimi (seri yok; hazır çözüm notu) |
| TN1 / TN2 / TN3 / TN4 | YK1 adım 3 / YK2 adım 4 / Tasarım › Q4 / YK5 |

### Sürüm geçmişi

- Sürüm 1 (2026-12-05): ilk sürüm.
- Sürüm 2 (2026-12-05): denetmen 8 bulgu ve security Ş1–Ş4 işlendi (`/` sahipliği, kipli bind, drop-in'ler, güvenlik
  duvarı sırası, S0 bütünlük, korumalı alt kabuk, TN1–TN4).
- Sürüm 3 (2026-12-07): TL "Daralt (Önerilen)" (ADR-102 madde 5) ve S0 çıktısı. Tek dal (F1 fstab, D2 containerd
  deposu); F2, elle bağlama, D1, R1/R2 dalları silindi; pencerede yeniden başlatma yerine ilk açılışta B-A. Sürüm 2
  bulguları 1–5 işlendi: B0 birim kaynağı denetimi ve B5 / B9 yeni birim denetimi; TN2 testi test-engineer'a,
  `test_compose_hardening.py`'ye (preflight testi `test_gpu_preflight.py` olarak devops'ta); her adım ayrı satır;
  yedek üzerine yazma koruması; kabul 1 / 2 B-N notu. Diskin kimliği seri yerine özellik denetimiyle (S0: by-id ve
  seri yok). Bloklar kopyala-yapıştır, `TAMAM` ölçütlü (B0–B9, B-N, B-A, B-G, S6). Sayfa 1'e hız ve Q4 önkoşulu;
  eski imaj temizliği kapsam dışı. Bugün bölümü main adbdcba8'e göre (VS testi `test_models.py:63`).
