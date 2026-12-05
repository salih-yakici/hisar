# GD — GPU sunucusunda model ağırlıklarını ve Docker verisini 1 TB ayrı diske taşımak

**Durum: sürüm 1 (2026-12-05), TL onaylı: plan "Onaylıyorum (Önerilen)"; K1 "Evet, aynı pencerede (Önerilen)";
K3 "Evet (Önerilen)". K2 (disk düzeni) TL'ye soruldu, cevaplanmadı → yönetici kararı: öneri (tek GPT bölüm, ext4,
`LABEL=hisar-data`, `/data`; içinde `models/` ve `docker/`). Security danışması ve denetmen tasarım kapısı bekleniyor.
Disk biçimlendirme (S1) için TL'nin ayrıca açık onayı gerekir.** Dal `claude/gd`
(main 1140dd2e). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (2026-12-05, aynen):** "evet modellerin tamamı oraya taşınmalı. 1 TB lik diske taşıyalım ağırlıklar
orada dursun. başka taşınacak şeyler varsa onları da taşımamız lazım."

**Ne:** GPU sunucusundaki boş 1 TB diski (`sdb`) biçimlendirip `/data` olarak bağlarız. Altı modelin ağırlıkları
`/data/models`'a, Docker'ın imaj / konteyner verisi `/data/docker`'a taşınır. Uygulamanın gördüğü yol (`/data/models`)
değişmez; kodda ve model ayarlarında değişiklik yok. Sunucu komutlarını siz koşarsınız; komutlar aşağıda adım adım,
her adımın sonunda "bak" satırı ve geri dönüş yolu ile yazılı (Teknik ek › Runbook).

**Neden (ölçüldü, 2026-12-05):**
- **Güvenlik:** `/data/models` bugün ayrı bir klasör değil, kök diskin ikinci kez bağlanmış hâli. Model konteynerleri
  `/data/models`'ı içeri bağladığı için **altı model konteyneri sunucunun bütün dosya sistemini** (ayarlar, ev dizini,
  `.env.gpu`, Docker'ın öteki konteyner verisi) salt okunur görüyor; dönüştürme aracı (`model-tools`) yazılabilir
  görüyor. Bu, Docker verisini konteynerlerden saklayan kuralımızla (ADR-016, 3. tur Y5) çelişiyor. Q4'teki
  uzaktan kod çalıştıran model bayrağından önce kapanmalı.
- **Doluluk:** kök disk %85 dolu (192 GB'ın 154 GB'ı); disk alarmımızın eşiği tam %85
  (`infra/observability/prometheus/rules/infrastructure.yml`). Modeller ~57 GB, Docker ~85 GB. İkisi taşınınca kökte
  ~12 GB veri kalır (yaklaşık %10).
- **Kurulum hatası:** docs/15 Adım 1'deki "ikinci disk" yolu uygulanmamış; diskin kendisi hiç bağlanmamış.

**Kapsam dışı:** model değişikliği, yeni model indirme, Docker önbellek temizliği (silme istenmedi; taşınınca kökte yer
sorunu kalmaz), uygulama sunucusu, takas dosyası (`swap.img`, 8 GB, kökte kalır), Q4 işi.

**Kararlar (en çok 3):**
- **K1 — Docker verisi de taşınsın mı, modellerle aynı bakım penceresinde mi?** Öneri: **evet, aynı pencerede.**
  Model konteynerleri yol değişince zaten yeniden başlamak zorunda; Docker'ı da o arada taşımak kesintiyi ~10 dakika
  uzatır, tek kesinti olur, kök %10'a iner. Kopyanın büyüğü pencereden önce, sistem çalışırken yapılır. Alternatif:
  bu pencerede yalnızca modeller (kök ~%55'e iner, kesinti ~15 dk), Docker ayrı bir pencerede ya da hiç.
- **K2 — Disk düzeni.** Öneri: **diskin tamamı tek bölüm, `/data`'ya bağlı; içinde `models` ve `docker` klasörleri.**
  Tek ayar satırı, yer iki iş arasında esnek paylaşılır, model konteynerleri yalnızca `models` klasörünü görür.
  Alternatif: iki ayrı bölüm (ör. modeller 300 GB, Docker 700 GB); model bölümüne "çalıştırılamaz" kipi eklenebilir,
  ama paylar sabitlenir ve sonradan büyütmek zor.
- **K3 — Bu hatanın tekrarını önleyen ön kontrol eklensin mi?** (İsteğinizi aşan öneri, ADR-102 madde 5.) Öneri:
  **evet** — `make gpu-preflight`'a "`/data/models` kök diskin kendisiyse HATA" satırı ve testi, docs/15 Adım 1'in
  düzeltilmesiyle aynı adımda (devops, ~5 satır kod + bir test dosyası). Maliyet: bir commit, inceleme ve teslim kapısı.
  Alternatif: yalnızca docs/15 metni düzeltilir, kod yok.

**Kabul ölçütü:**
1. `findmnt` `/data`'yı `sdb1` üzerinde gösterir; `/data/models` artık kök diskin kendisi değildir.
2. Her model konteynerinin içinde `/models` yalnızca model klasörlerini ve `MANIFEST.tsv`'yi gösterir (`/models/etc`
   yok).
3. Docker `/data/docker`'dan çalışır (K1 "evet" ise); imaj ve birim sayısı taşımadan öncekiyle aynı.
4. Bütün GPU servisleri sağlıklı; sunucuda `make gpu-smoke`, uygulama sunucusunda `make gpu-check` geçer.
5. Sunucu yeniden başlatılınca disk ve servisler kendiliğinden gelir (yeniden başlatma denemesi koşulluysa:
   `findmnt --verify` hatasız).
6. Kök disk kullanımı ≤ %20 (K1 "evet"), eski kopyalar ancak siz ayrıca onaylayınca silinir.
7. docs/15 yeni düzeni anlatır.

**Adım → sahip:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | S0 salt okuma komutları (kapı istemez; plan incelenirken koşulabilir) | TL (sunucu) |
| 1 | Maruziyet değerlendirmesi ve runbook incelemesi (sır döndürme gerekir mi) | security (danışma, veto) |
| 2 | Runbook S1–S5: disk hazırlığı, ön kopya, bakım penceresi, doğrulama | TL (sunucu) |
| 3 | docs/15 Adım 1 + (K3 evetse) ön kontrol satırı ve testi | devops |
| 4 | Runbook S6: eski kopyaları silme — ayrı TL onayıyla, en erken ertesi gün | TL (sunucu) |

**Kesinti:** pencerede yapay zekâ özellikleri (sohbet, arama, ses) çalışmaz; uygulama sunucusu açık kalır. Tahmin
20–35 dk (K1 evet), 15–20 dk (yalnızca modeller); 60 dk pencere ayırın. En uzun kalem büyük modelin yeniden
yüklenmesi (5–10 dk).

**Riskler:** (1) yanlış diski biçimlendirmek — komut diski boyut ve boşluk denetimiyle korur, ayrıca sizin açık
onayınız; (2) disk açılışta gelmezse sunucunun açılmaması — `nofail` ile açılış sürer, Docker diski beklemeden
başlamaz (boş Docker'la açılmaz); (3) Docker'ın yeniden başlatılmasında güvenlik duvarı kurallarının düşmesi —
pencerede `make firewall-status` ile bakılır; (4) eski kopyalar silinene kadar geri dönüş tek komut dizisidir.

## Teknik ek

### Bugün (ölçüldü)

**Sunucu (TL çıktıları, 2026-12-05):**
- `lsblk`: `sda` 200 G (`sda1` /boot/efi, `sda2` /boot, `sda3` → LVM `ubuntu-vg/ubuntu-lv` 196 G, bağlı: `/` **ve**
  `/data/models`). `sdb` 1 T, bölümsüz, bağlı değil. VG boş alanı 968 MB.
- `findmnt -T /data/models`: SOURCE `/dev/mapper/ubuntu--vg-ubuntu--lv` ext4 → kök birimin kökü `/data/models`'a da
  bağlı (`du /data/models/*` kök dizini listeliyor: `bin`, `etc`, `home` 568M, `var` 85G, `swap.img` 8.1G ve model
  klasörleri `Qwen3.8-27B-FP8` 29G, `Qwen3Guard-Gen-8B` 16G, `VoxCPM2` 4.7G, `bge-m3` 4.3G, `whisper-large-v3-turbo`
  1.6G, `Qwen3-Reranker-0.6B` 1.2G, `MANIFEST.tsv`). Modeller fiilen kök dosya sisteminin kökünde (`/Qwen3.8-27B-FP8`
  …).
- `df /`: 192G, 154G dolu, 29G boş (%85). `docker system df`: images 61.42GB (8, 6 aktif), containers 1.4GB, build
  cache 29.37GB (41 kayıt, reclaimable 12 kB), 1 volume. RAM 31 GB (~13 GB boş), swap 7 GB. `/data` root sahipli,
  `/data/models` yzgpu sahipli.
- Build cache tutarsızlığı: 29 GB görünüp 12 kB geri kazanılabilir olması, önbellek katmanlarının imajlarla paylaşıldığını
  gösterir (containerd imaj deposunda içerik ortak sayılır); `prune` yer açmaz. Bu iş temizlik yapmaz; S0'daki sürücü
  satırı hangi deponun kullanıldığını kesinleştirir.

**Depo (`git grep`, main 1140dd2e):**
- `/data/models` tüketicileri: `backend/modules/inference/adapters/gpu_compose.py:45` (vLLM servisleri
  `/data/models:/models:ro`), `:66` (`model-tools`, **yazılabilir** `/data/models:/models`), üretilen
  `infra/compose.gpu.models.yml` (altı servis + `model-tools`), `infra/gpu/fetch-models.sh:10` (`MODELS_DIR`),
  `infra/gpu/preflight.sh:8,59-64` (boş alan ≥ 90 GB, yazılabilirlik, dosya sistemi türü; kök diskle aynı olup
  olmadığını **denetlemiyor**), `infra/Makefile:470,481,499`, `infra/host/preflight.sh:82` (metin), `docs/15:108-121`,
  `docs/08:34,62`.
- `infra/compose.gpu.yml`: `node-exporter` `/:/host:ro,rslave` (tasarım gereği, makine metrikleri), `alloy`
  adlandırılmış birim `alloydata`, `docker-api` soket vekili. Disk alarmı `fstype!~"tmpfs|overlay|squashfs"` ile
  bütün bağlama noktalarını kapsar → yeni `/data` kendiliğinden izlenir.
- `backend/tests/test_compose_hardening.py:59`: hiçbir GPU servisi `/var/lib/docker` bağlamaz (statik); bugün vLLM
  konteynerleri onu `/models/var/lib/docker` üzerinden fiilen görüyor — test yolu değil bağlamanın kaynağını göremez.
- `docs/15:108-118` iki yol anlatıyor: kökte klasör (`mkdir /data/models`) ve ikinci disk (`LABEL=models /data/models`).
  Kökte **klasör** güvenli olurdu; sorun, kök birimin `/data/models`'a ikinci kez bağlanmış olması (fstab satırı ya
  da bind; S0 kesinleştirir).
- Docker veri dizini: depoda tüketici yok (`git grep -n "DockerRootDir\|data-root\|/var/lib/containerd"` boş;
  `/var/lib/docker` yalnızca uygulama sunucusu `infra/host/preflight.sh:27` ve sertleştirme testi/belgelerinde).
- `infra/gpu/install-host.sh:41`: `docker-ce` + `containerd.io` (Docker deposu); `:64` `nvidia-ctk runtime configure`
  `/etc/docker/daemon.json`'a `runtimes` yazar → `data-root` eklenirken dosya **birleştirilir**, üzerine yazılmaz.
- `infra/host/docker-firewall.sh`: GPU kuralları `DOCKER-USER` → `HISAR-FW`; açılışta `hisar-docker-firewall.service`
  (`After=docker.service`) yeniden uygular. Docker yeniden başlatılınca zincir denetlenir (S4).
- `infra/host/{maintenance-required,drain-required,update.sh}`: yalnızca uygulama sunucusunun güncellemesi (DBOS kuyruk
  boşaltma); GPU sunucusunda geçerli değil.
- `fetch-models.sh` `snapshot_download(local_dir=…)` kullanır: üst veri `<model>/.cache/huggingface/` içinde, model
  klasörüyle taşınır; `~/.cache/huggingface` yalnızca indirme önbelleği (S0 ölçer, gerekmez).
- docs/08 › GPU sunucusu: BMC/IPMI yok → açılışı bozan fstab hatası uzaktan düzeltilemeyebilir (S4'te `nofail`).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Docker verisini başka diske almak | `daemon.json` `data-root`; `/var/lib/docker`'a bind mount; diski doğrudan `/var/lib/docker`'a bağlamak | **`data-root`** — Docker'ın resmî yolu (docs.docker.com › Engine › Daemon › "Configure the data directory location", 2026-12-05 okundu). Aynı belge: "`data-root` … does not affect image and container data stored in `/var/lib/containerd` when using the containerd image store" → containerd deposu kullanılıyorsa `/etc/containerd/config.toml` `root = …` de değişir (S0 dalı). |
| Tutarlı kopya | `cp -a`; `rsync -aHAX --numeric-ids -x` | **rsync**: ön kopya çalışırken, son fark pencerede `--delete` ile; `-x` çalışan konteynerlerin overlay bağlamalarına girmez; `--checksum` kuru koşusu doğrulama. Ubuntu'da kurulu. |
| Bölümleme / biçim | `parted`, `fdisk`, bölümsüz `mkfs` | **`parted` GPT tek bölüm + `mkfs.ext4 -m 1`**: bölüm tablosu diski "kullanılıyor" gösterir; ext4 mevcut düzenle aynı; %1 ayrılmış alan (varsayılan %5 = 50 GB boşa). |
| Açılışta bağlama | fstab UUID; systemd `.mount` birimi; LABEL | **fstab `UUID=` + `nofail,x-systemd.device-timeout=30s`** ve Docker için systemd drop-in `RequiresMountsFor=/data` (disk yoksa Docker boş dizinle açılmaz, SSH yine gelir). systemd fstab'ı kendisi birime çevirir; ayrı birim yazmaya gerek yok. |
| `daemon.json` düzenleme | elle; `jq`; `python3` | **`python3` json** (preflight zaten ister; `jq` kurulu olmayabilir); doğrulama `dockerd --validate --config-file`. |
| Tekrarın önlenmesi (K3) | yalnızca belge; preflight satırı; yeni betik | **preflight satırı** (bash `[[ / -ef "$MODELS_DIR" ]]`: aynı aygıt + aynı düğüm; taşınabilir, GNU `stat` gerekmez). Test deseni `backend/tests/test_docker_firewall.py` (sahte komutlar PATH başında). Yeni yardımcı yok. |
| Kendi kodumuz (§6 madde 0) | `make gpu-down/up/ps/smoke/check`, `make firewall-status`, `make gpu-preflight` | Runbook bunları kullanır; yeni make hedefi yazılmaz (tek seferlik iş). |

### Etki haritası (§10)

| Ad / yüzey | Değişiklik | Tüketiciler | Sonuç |
|---|---|---|---|
| `/data/models` yolu | yol aynı, altındaki dosya sistemi değişir | `gpu_compose.py:45,66`, `compose.gpu.models.yml`, `fetch-models.sh:10`, `gpu/preflight.sh:8`, `Makefile:470,481,499`, `host/preflight.sh:82`, docs/15, docs/08 | **değişmez, çünkü** yol, sahip (yzgpu) ve içerik aynı; yalnızca kaynağı. Arama: `git grep -n "/data/models" -- infra backend docs ':!docs/planlar' ':!docs/denetim'` |
| Docker veri dizini (sunucu ayarı) | `/var/lib/docker` → `/data/docker` (K1) | depoda yok (arama yukarıda) | **değişmez**; `infra/host/preflight.sh:27` uygulama sunucusunda koşar |
| `infra/gpu/preflight.sh` (K3) | yeni HATA satırı (ekleme) | `make gpu-preflight`, `make gpu-report` | yalnızca ekleme; bugünkü kurulumda HATA verir (amaç), yeni düzende geçer |
| docs/15 Adım 1 | metin | — | devops, adım 3 |

Saklanan veri, dış yüzey, sözleşme, şema: yok.

### Tasarım

**Hedef düzen:**

```text
sdb (1 TB, GPT)
└─ sdb1  ext4  LABEL=hisar-data  → /data   (fstab UUID=…, defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2)
   ├─ models/      yzgpu:yzgpu 755   ← konteynerlere yalnızca bu bağlanır (/data/models:/models:ro)
   ├─ docker/      root 710          ← daemon.json "data-root" (K1)
   └─ containerd/  root 711          ← yalnızca S0 "containerd deposu" çıkarsa (config.toml root)
/etc/systemd/system/docker.service.d/gd-data.conf:  [Unit] RequiresMountsFor=/data
```

`lost+found` `/data`'da kalır, `/data/models`'ın içinde değil. Kök dosya sistemindeki eski `/data/models` klasörü
`/data` bağlamasının altında gizli kalır (S6'da geçici bind ile bakılır).

**Yama değildir, çünkü** kurulum belgesinin tarif ettiği ikinci disk yolu ve Docker'ın resmî `data-root` ayarı
uygulanıyor; kodda geçici çözüm yok.

**Q4 ile ilişki:** `--trust-remote-code` bayrağı ancak bu iş bittikten (kabul 2) sonra açılmalı; Q4 planına giriş şartı
olarak yöneticiye not.

### Adımlar (adım başı commit)

**Adım 0 — S0 salt okuma (TL).** Kapı istemez, hiçbir şeyi değiştirmez; çıktısı runbook dallarını seçer (yönetici
kararı, ADR-102 madde 2 A: planın listelediği eşdeğer seçenek). Planda öngörülmeyen bulgu (sdb boş değil, `/data`'da
başka veri, başka projenin konteyneri, `data-root` zaten ayarlı) → dur, yeni plan sürümü.

**Adım 1 — security danışması (veto, dış erişim / sır).** Dosya yazmaz; yönetici kaydı
`docs/denetim/<tarih>-guvenlik-danisma-gd.md` olarak yazar. Sorular: (a) konteynerlerin kurulumdan beri kök dosya
sistemini görmesi (`/etc/ssh` anahtarları, `/etc/shadow`, `~yzgpu/.ssh`, `~/hisar/infra/.env.gpu`, `/var/lib/docker`)
herhangi bir sırrın döndürülmesini gerektirir mi (`VLLM_API_KEY` konteyner ortamında zaten var; imajlar özetle sabit);
(b) runbook'taki bağlama seçenekleri (`nodev`/`nosuid` istenir mi) ve sahiplikler. Döndürme gerekirse ayrı iş olarak
TL'ye gider; bu planın kapsamını değiştirmez. Pencere adım 1 kaydından sonra.

**Adım 2 — Runbook S1–S5 (TL, sunucu).** Commit yok; çıktılar TL'den yöneticiye; yönetici sonucu
`docs/denetim/<tarih>-gd-sunucu-kaydi.md`'ye yazar (kabul ölçütü 1–6 satır satır).

**Adım 3 — devops.** Dosyalar: `docs/15-gpu-kurulum.md` (Adım 1: ayrı disk varsa onu `/data`'ya bağlama yolu
standart; tek disk yolunda "klasör oluştur, kök birimi `/data/models`'a bağlama" uyarısı ve `findmnt` denetimi; Adım 2
sonrasında Docker `data-root` notu; §9 sorun giderme satırı). K3 evetse ayrıca `infra/gpu/preflight.sh` Disk bölümüne:
`[[ / -ef "$MODELS_DIR" ]] && fail "$MODELS_DIR kök dosya sisteminin kendisi: konteynerler bütün diski görür (docs/15 › Adım 1)"`
ve yeni `backend/tests/test_gpu_preflight.py` (sahibi test-engineer dizini; testi değişikliği yapan devops yazar,
team-workflow › Testi kim yazar). docs/15 Disk tablosu satırına yeni kontrol. Commit iletisi `Denetim:` satırıyla.
- **Test (§9, birim):** sahte `nvidia-smi`, `docker`, `curl`, `lsblk`, `ss`, `systemctl`, `timedatectl` PATH başında
  (ağ çağrısı yok, `test_docker_firewall.py` deseni); `MODELS_DIR=/` → çıktıda bu HATA satırı ve çıkış 1;
  `MODELS_DIR=<tmp_path>` → bu HATA satırı yok. Hedefli: `uv run pytest -q tests/test_gpu_preflight.py`,
  `ruff check --config pyproject.toml ../evals ../infra`.
- **Belge:** docs/15 aynı commit'te. docs/08 değişmez (`/data/models` "ayrı bölümde" artık doğru); docs/17 donanım
  satırı değişmez.

**Adım 4 — Runbook S6 (TL, sunucu).** Eski kopyaların silinmesi: veri silme, S5 kaydından en erken bir gün sonra ve
TL'nin o gün ayrıca yazılı onayıyla. Commit yok; sonuç sunucu kaydına eklenir.

### Runbook (TL koşar; GPU sunucusu `yzgpu@172.16.225.20`, `~/hisar`)

Kural: her blok tek tek yapıştırılır, çıktı yöneticiye verilir, "Bak" tutmazsa durulur. Sır basılmaz (`.env.gpu`
içeriği paylaşılmaz). Bütün çıktılar `~/gd.log`'a da yazılır.

#### S0 — Salt okuma (hiçbir şeyi değiştirmez)

```bash
{ date -Is; set -x
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS,MODEL,SERIAL
sudo blkid /dev/sdb; echo "blkid çıkış: $?"
sudo wipefs -n /dev/sdb; echo "wipefs çıkış: $?"
sudo pvs
grep -v '^#' /etc/fstab
systemctl list-units --type=mount --all --no-pager | grep -E 'data|models' || echo "mount birimi yok"
findmnt -o TARGET,SOURCE,FSROOT,FSTYPE,OPTIONS /data/models
findmnt -o TARGET,SOURCE,FSROOT /data || echo "/data ayrı bağlı değil"
ls -la /data
sudo ls -la /data/models/data/models 2>&1 | head -20     # bağlamanın altında kalan eski klasör
for d in /*/; do [[ -f "$d/config.json" ]] && echo "MODEL: $d"; done
ls -la /MANIFEST.tsv; cat /MANIFEST.tsv
docker info --format 'root={{.DockerRootDir}} driver={{.Driver}} status={{json .DriverStatus}}'
docker version --format 'server={{.Server.Version}}'
sudo cat /etc/docker/daemon.json
sudo grep -nE '^\s*(root|state)\s*=' /etc/containerd/config.toml || echo "containerd root varsayılan"
sudo du -sh /var/lib/docker /var/lib/containerd ~/.cache/huggingface ~/.cache/hisar-hf-venv 2>&1
docker ps -a --format '{{.Names}}\t{{.Status}}\t{{.Image}}'
docker volume ls
docker image ls --format '{{.Repository}}:{{.Tag}} {{.Size}}' | sort
uname -r; ls -1 /boot/vmlinuz-*
systemctl is-enabled hisar-docker-firewall.service
df -h / ; free -g
set +x; } 2>&1 | tee ~/gd-s0.txt
```

Bak ve dal seç:
- `blkid` ve `wipefs` **boş çıktı** (blkid çıkış 2), `pvs`'de `sdb` yok, `lsblk`'te `sdb` bölümsüz → S1'e geçilebilir.
  Değilse **dur** (disk boş değil; yeni plan sürümü).
- `MODEL:` satırları = altı klasör (models.toml). Fazlası varsa hepsi taşınır ("modellerin tamamı"), listesi kayda.
- `findmnt /data/models` FSROOT `/` ve SOURCE kök birim → bugünkü tanı doğrulanır. fstab'da `/data/models` satırı var
  mı (dal F1) yoksa bir mount birimi / elle bağlama mı (dal F2) not edilir.
- `driver=overlay2` → **dal D1** (yalnızca `data-root`). `driver=overlayfs` ya da `DriverStatus`'ta
  `io.containerd.snapshotter.v1` → **dal D2** (`data-root` + containerd `root`).
- `daemon.json`'da `data-root` yok olmalı; containerd'de etkin `root =` satırı yok olmalı. Varsa dur.
- `uname -r` en yeni `/boot/vmlinuz-*` ile aynıysa S5'teki yeniden başlatma denemesi yapılır (dal R1); değilse
  yapılmaz (dal R2: yeni çekirdek NVIDIA modülünü bozabilir, docs/08) ve kabul 5 `findmnt --verify` ile karşılanır.
- `docker ps -a`'da `hisar-gpu-` dışı konteyner varsa dur (başka iş etkilenir; TL kararı).

#### S1 — Diski hazırla (kesinti yok; **geri alınamaz: TL açık onayı**)

```bash
STAMP=$(date +%Y%m%d-%H%M); echo "STAMP=$STAMP" | tee ~/gd-geri.txt
SIZE=$(lsblk -bdno SIZE /dev/sdb); echo "sdb bayt: $SIZE"
if [[ "$SIZE" -gt 900000000000 && -z "$(sudo wipefs -n /dev/sdb)" && -z "$(lsblk -no NAME /dev/sdb | tail -n +2)" ]] \
   && ! sudo pvs --noheadings 2>/dev/null | grep -q sdb; then
  sudo parted -s /dev/sdb mklabel gpt mkpart hisar-data ext4 1MiB 100% && sudo partprobe /dev/sdb && sleep 2 \
  && sudo mkfs.ext4 -L hisar-data -m 1 /dev/sdb1
else echo "DUR: sdb boş değil ya da boyutu beklenmiyor"; fi 2>&1 | tee -a ~/gd.log
```

Yalnızca yukarıdaki blok `DUR` yazmadıysa ve `mkfs` "Writing superblocks … done" ile bittiyse:

```bash
sudo mkdir -p /mnt/gd-yeni && sudo mount /dev/sdb1 /mnt/gd-yeni
sudo install -d -o yzgpu -g yzgpu -m 755 /mnt/gd-yeni/models
sudo blkid /dev/sdb1; df -h /mnt/gd-yeni
```

Bak: `blkid` `LABEL="hisar-data" TYPE="ext4"` ve bir UUID; `df` ~1 T boş. **Geri dönüş:** `sudo umount /mnt/gd-yeni`
(canlı sisteme dokunulmadı; disk yeniden boşaltılabilir: `sudo wipefs -a /dev/sdb1 /dev/sdb`).

#### S2 — Ön kopya (kesinti yok; tercihen yoğun olmayan saatte)

```bash
cd ~ && MODELS=$(for d in /*/; do [[ -f "$d/config.json" ]] && echo "${d%/}"; done); echo "$MODELS"
sudo rsync -aHAX --numeric-ids --info=progress2 $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/ 2>&1 | tee -a ~/gd.log
# Doğrulama: içerik özetiyle kuru koşu; çıktı BOŞ olmalı
sudo rsync -aHAXn --checksum --itemize-changes $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/ | tee -a ~/gd.log
du -sh /mnt/gd-yeni/models/*
```

K1 "evet" ise ayrıca (D2 dalında ikinci satır da):

```bash
sudo rsync -aHAX --numeric-ids --sparse -x --info=progress2 /var/lib/docker/ /mnt/gd-yeni/docker/ 2>&1 | tee -a ~/gd.log
sudo rsync -aHAX --numeric-ids --sparse -x --info=progress2 /var/lib/containerd/ /mnt/gd-yeni/containerd/ 2>&1 | tee -a ~/gd.log   # yalnızca D2
```

Bak: model klasörlerinin boyutu S0'daki `du` ile aynı; özet kuru koşusu boş. Docker kopyası çalışırken alındığı için
eksik olabilir — son fark pencerede. **Geri dönüş:** gerekmez (kaynağa yazılmadı).

#### S3 — Pencere öncesi duyuru ve hazırlık

- Uygulama tarafında kullanıcılara pencere duyurusu (yapay zekâ özellikleri 60 dk kapalı).
- Security kaydı (adım 1) var; `nodev`/`nosuid` istediyse S4'teki fstab satırına eklenir (yönetici kararı).
- Uygulama sunucusunda bir terminal açık: `cd ~/hisar/infra`.

#### S4 — Bakım penceresi (kesinti başlar)

**4a. GPU servislerini durdur**

```bash
source ~/gd-geri.txt; cd ~/hisar/infra
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml ps --format '{{.Service}}' | tee ~/gd-servisler.txt
docker image ls -q | sort -u | wc -l | tee ~/gd-imaj-sayisi.txt
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml down     # -v YOK: alloydata kalır
docker ps --format '{{.Names}}' | grep . && echo "DUR: konteyner kaldı" || echo "konteyner yok"
```

K1 "hayır" ise yalnızca `make gpu-down` (izleme açık kalır); 4c ve 4d'deki Docker / containerd satırları atlanır, `/data` bağlama satırları koşulur.

**4b. Son model farkı ve `/data/models` bağlamasını değiştir**

```bash
MODELS=$(for d in /*/; do [[ -f "$d/config.json" ]] && echo "${d%/}"; done)
sudo rsync -aHAX --numeric-ids --delete $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/
sudo cp -a /etc/fstab /etc/fstab.gd-$STAMP
# F1 (fstab'da /data/models satırı varsa): satırı yorum yap. F2'de bu satır değişiklik yapmaz.
sudo sed -i -E 's|^([^#][^[:space:]]*[[:space:]]+/data/models[[:space:]].*)$|# GD-'"$STAMP"' kaldırıldı: \1|' /etc/fstab
cd ~ && sudo umount /data/models && echo "eski bağlama kalktı"
UUID=$(sudo blkid -s UUID -o value /dev/sdb1); echo "UUID=$UUID"
echo "UUID=$UUID /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2" | sudo tee -a /etc/fstab
sudo findmnt --verify --verbose 2>&1 | tail -5
```

Bak: `umount` hatasız (`target is busy` → bütün kabuklarda `cd ~`, `docker ps` boş; yine olmazsa dur, geri dön);
`findmnt --verify` "0 parse errors, 0 errors". F2'de (mount birimi) S0'da görülen birim `sudo systemctl disable --now
<birim>` ile kapatılır (yönetici kararı, birim adı S0'dan).

**4c. Docker'ı durdur, son farkı al (K1 evet)**

```bash
sudo systemctl stop docker.socket docker.service
sudo systemctl stop containerd                                   # yalnızca D2
sudo rsync -aHAX --numeric-ids --sparse -x --delete /var/lib/docker/ /mnt/gd-yeni/docker/
sudo rsync -aHAX --numeric-ids --sparse -x --delete /var/lib/containerd/ /mnt/gd-yeni/containerd/   # yalnızca D2
```

**4d. `/data`'yı bağla, Docker'ı yeni dizine yönlendir**

```bash
sudo umount /mnt/gd-yeni && sudo systemctl daemon-reload && sudo mount /data
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS /data
ls -la /data /data/models
# Docker ayarı: mevcut anahtarlar (nvidia runtime) korunur
sudo cp -a /etc/docker/daemon.json /etc/docker/daemon.json.gd-$STAMP
sudo python3 - <<'PY'
import json, pathlib
p = pathlib.Path("/etc/docker/daemon.json")
d = json.loads(p.read_text()) if p.exists() else {}
d["data-root"] = "/data/docker"
p.write_text(json.dumps(d, indent=2) + "\n")
print(json.dumps(d, indent=2))
PY
sudo dockerd --validate --config-file /etc/docker/daemon.json
# Yalnızca D2: containerd kökü
sudo cp -a /etc/containerd/config.toml /etc/containerd/config.toml.gd-$STAMP
sudo sed -i '1i root = "/data/containerd"' /etc/containerd/config.toml
sudo containerd config dump | grep -E '^root'
# Disk yoksa Docker boş dizinle açılmasın
sudo mkdir -p /etc/systemd/system/docker.service.d
printf '[Unit]\nRequiresMountsFor=/data\n' | sudo tee /etc/systemd/system/docker.service.d/gd-data.conf
sudo systemctl daemon-reload
# Eski dizinler geri dönüş için yeniden adlandırılır (silinmez)
sudo mv /var/lib/docker /var/lib/docker.gd-eski
sudo mv /var/lib/containerd /var/lib/containerd.gd-eski          # yalnızca D2
sudo systemctl start containerd docker
docker info --format 'root={{.DockerRootDir}} driver={{.Driver}}'
docker image ls -q | sort -u | wc -l; cat ~/gd-imaj-sayisi.txt
docker volume ls
```

Bak: `/data` kaynağı `/dev/sdb1`; `/data/models` altı model + `MANIFEST.tsv`, sahibi yzgpu; `dockerd --validate`
"configuration OK"; `root=/data/docker`; imaj sayısı 4a ile aynı; `hisar-gpu_alloydata` birimi var.

**4e. Servisleri aç**

```bash
cd ~/hisar/infra && make gpu-up 2>&1 | tee -a ~/gd.log      # 4a'da yalnızca modeller açıksa: make gpu-models-up
sudo bash host/docker-firewall.sh status | head -20          # HISAR-FW zinciri ve DOCKER-USER atlaması var mı
```

Bak: `HISAR-FW` kuralları var; yoksa `make gpu-firewall`. Model yüklemesi 5–10 dk sürer (`start_period` 600 s).

#### S5 — Doğrulama (kabul ölçütü)

```bash
cd ~/hisar/infra
findmnt -T /data/models -o TARGET,SOURCE                            # kabul 1: /data /dev/sdb1
[[ / -ef /data/models ]] && echo "HATA: kök hâlâ /data/models" || echo "OK: /data/models kök değil"
for s in $(docker compose --env-file .env.gpu -f compose.gpu.models.yml ps --format '{{.Service}}'); do   # kabul 2
  docker compose --env-file .env.gpu -f compose.gpu.models.yml exec -T "$s" sh -c \
    'printf "%s: " "'"$s"'"; ls /models | tr "\n" " "; test -e /models/etc && echo HATA || echo OK'
done
docker info --format 'root={{.DockerRootDir}}'                    # kabul 3
make gpu-ps                                                        # kabul 4: hepsi healthy
make gpu-smoke
make gpu-preflight 2>&1 | sed -n '/== Disk/,/== Ağ/p'
df -h / /data                                                      # kabul 6
sudo findmnt --verify                                              # kabul 5 (R2)
```

Uygulama sunucusunda: `cd ~/hisar/infra && make gpu-check` (hepsi `SAĞLIKLI`).

**R1 (çekirdek değişmeyecekse) — yeniden başlatma denemesi (kabul 5):** `sudo reboot`; dönünce `findmnt /data`,
`docker info --format '{{.DockerRootDir}}'`, `make gpu-ps` (servisler `unless-stopped` ile kendiliğinden gelir),
`make firewall-status`, uygulama sunucusundan `make gpu-check`.

Pencere biter. Yönetici sunucu kaydını yazar.

**Geri dönüş (S4–S5'te bir şey tutmazsa; eski kopyalar yerinde):**

```bash
source ~/gd-geri.txt; cd ~/hisar/infra
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml down
sudo systemctl stop docker.socket docker.service containerd
sudo cp -a /etc/fstab.gd-$STAMP /etc/fstab
[[ -f /etc/docker/daemon.json.gd-$STAMP ]] && sudo cp -a /etc/docker/daemon.json.gd-$STAMP /etc/docker/daemon.json
[[ -f /etc/containerd/config.toml.gd-$STAMP ]] && sudo cp -a /etc/containerd/config.toml.gd-$STAMP /etc/containerd/config.toml
sudo rm -f /etc/systemd/system/docker.service.d/gd-data.conf
[[ -d /var/lib/docker.gd-eski ]] && sudo mv /var/lib/docker.gd-eski /var/lib/docker
[[ -d /var/lib/containerd.gd-eski ]] && sudo mv /var/lib/containerd.gd-eski /var/lib/containerd
sudo umount /data 2>/dev/null; sudo systemctl daemon-reload && sudo mount -a
findmnt -o TARGET,SOURCE,FSROOT /data/models                        # bugünkü hâl (güvenlik açığı geri gelir)
sudo systemctl start containerd docker && make gpu-up
```

F2 dalında kapatılan mount birimi `sudo systemctl enable --now <birim>` ile geri açılır. Geri dönüş güvenlik açığını
geri getirir; yalnızca servisler ayağa kalkmazsa ve yöneticiye bildirilerek.

#### S6 — Eski kopyaları silme (ayrı gün, **TL yazılı onayı; geri alınamaz**)

Önce silinecekleri ölç (silme yok):

```bash
sudo mkdir -p /mnt/gd-kok && sudo mount --bind / /mnt/gd-kok       # kök diskin bağlamasız görünümü
for d in /mnt/gd-kok/*/; do [[ -f "$d/config.json" ]] && sudo du -sh "$d"; done
sudo du -sh /mnt/gd-kok/MANIFEST.tsv /mnt/gd-kok/data /var/lib/docker.gd-eski /var/lib/containerd.gd-eski ~/.cache/huggingface 2>&1
[[ /mnt/gd-kok/Qwen3.8-27B-FP8 -ef /data/models/Qwen3.8-27B-FP8 ]] && echo "DUR: aynı dosya" || echo "OK: ayrı kopyalar"
```

TL onayından sonra:

```bash
for d in /mnt/gd-kok/*/; do [[ -f "$d/config.json" ]] && sudo rm -rf --one-file-system "$d"; done
sudo rm -f /mnt/gd-kok/MANIFEST.tsv
sudo find /mnt/gd-kok/data -mindepth 2 -maxdepth 2 -path '*/models/*' -print     # gizli eski klasör içeriği: önce listele, ayrı onay
sudo rm -rf --one-file-system /var/lib/docker.gd-eski /var/lib/containerd.gd-eski
sudo umount /mnt/gd-kok && sudo rmdir /mnt/gd-kok
df -h /
```

`~/.cache/huggingface` yalnızca indirme önbelleği; 1 GB'ı aşıyorsa silinmesi aynı onaya yazılır. Bak: kök ≤ %20
(K1 evet). Silmeden sonra geri dönüş yalnızca yeni diskten geri kopyalamayla mümkündür.

### Anayasa / ADR etkisi

Yok. ADR-016 / 3. tur Y5'in amacı (konteynerler Docker verisini görmez) GPU sunucusunda fiilen sağlanır; K3 seçilirse
bu, ön kontrolle korunur. Kural kapsamı (`arch_rules.py`, taban) değişmez.

### Doğrulama

- Sunucu: S5 komutları; sonuç `docs/denetim/<tarih>-gd-sunucu-kaydi.md` (kabul 1–6).
- Adım 3: `cd backend && uv run --frozen pytest -q tests/test_gpu_preflight.py` (K3), `uv run --frozen ruff check
  --config pyproject.toml ../evals ../infra`, `bash -n ../infra/gpu/preflight.sh`; teslim öncesi tam koşu
  `uv run --frozen pytest -q` (backend-gates); `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- Görsel doğrulama: yok (ekran değişmez). Grafana GPU panosunda yeni `/data` bağlama noktası görünür (isteğe bağlı bakış).
- Teslim kapısı: auditor, adım 3 commit'i ve sunucu kaydıyla.

### İzleme

| İstek | Madde |
|---|---|
| "modellerin tamamı oraya taşınmalı" | S0 `MODEL:` taraması (models.toml dışı klasör dahil), S2, S4b |
| "1 TB lik diske taşıyalım ağırlıklar orada dursun" | Tasarım › hedef düzen, S1, S4d, kabul 1–2 |
| "başka taşınacak şeyler varsa onları da taşımamız lazım" | K1 (Docker + containerd), Bugün › HF önbelleği ve `swap.img` değerlendirmesi, S6 |
| Yönetici: güvenlik sorunu security'ye | Adım 1, kabul 2 |
| Yönetici: tekrarı önleyen kontrol | K3, adım 3 |
| Yönetici: runbook, doğrulama ve geri dönüş | Runbook S0–S6, Geri dönüş |

### Sürüm geçmişi

- Sürüm 1 (2026-12-05): ilk sürüm.
