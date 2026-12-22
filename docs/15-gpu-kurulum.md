# GPU sunucusu kurulumu — adım adım (çevrimdışı okunacak)

Bu doküman, internet bağlantın kesikken (VPN) tek başına uygulayabilesin diye yazıldı. Sıra:
**sunucuyu hazırla → modelleri kur → sunucuda test et → yerelden tünelle bağlan → uygulamayı GPU
modelleriyle test et.** Uygulama sunucusu kurulumu bundan sonra (docs/08).

Her adımda: **komut → beklenen sonuç → olmazsa ne yaparsın.** Betikler hiçbir şeyi sessizce düzeltmez;
eksik bulursa durur ve ne yapılacağını yazar. Bir adımın "Geçti" ölçütü sağlanmadan sonrakine geçme.
Takıldığın yerde §9 Sorun giderme'ye bak; çözemezsen §10'daki raporu alıp internete dönünce bana getir.

```
 MAC (yerel)                                    GPU SUNUCUSU (tek H200, Ubuntu 24.04)
 ───────────                                    ─────────────────────────────────────────
 Adım 0: VPN'den önce hazırlık
                       VPN + SSH ─────────────▶ Adım 1  disk kontrolü
                                                Adım 2  install-host.sh: Docker, NVIDIA toolkit (+ sürücü)
                                                Adım 3  git clone (GitHub, yalnızca infra + docs)
                                                Adım 4  gpu-preflight, gpu-pull (vLLM imajı + CUDA uyumu)
                                                Adım 5  gpu-fetch: ağırlıklar → /data/models
                                                Adım 6  gpu-models-up: modeller tek tek
                                                Adım 7  gpu-smoke: her modele gerçek istek
 Adım 8  gpu-tunnel ════ SSH tüneli ══════════▶ 127.0.0.1:<açık model portları> (dışarıya kapalı)
         uygulama GPU modelleriyle + testler
                                                Adım 10 gpu-report → bana getir
```

## Kurulacak modeller (kaynak: `infra/models.toml`)

| Sıra | Model (Hugging Face) | Disk | Ad (API) | Rol | Port | VRAM payı |
|---|---|---|---|---|---|---|
| 1 | `BAAI/bge-m3` (MIT) | 2,3 GB | `hisar-bge-m3` | embedding (doküman arama) | 8003 | 0,04 (~6 GB) |
| 2 | `Qwen/Qwen3-Reranker-0.6B` (Apache-2.0) | 1,2 GB | `hisar-qwen3-reranker-0.6b` | reranker | 8004 | 0,03 (~4 GB) |
| 3 | `Qwen/Qwen3Guard-Gen-8B` (Apache-2.0) | 16 GB | `hisar-qwen3guard-8b` | beklemede (Q4: `standby`, `guard` rolü yok; geri açma: `active` + `guard` rolü) | 8005 | — (0,15 ana modele geçti) |
| 4 | `Qwen/Qwen4-35B-A3B-FP8` (Apache-2.0; uzak kodlu tokenizer, revizyon aeea6b31) | ~40 GB | `hisar-qwen4-35b-a3b` (+ `hisar-judge`) | strong, medium, judge (Q4 denemesi; kendi vLLM imajı `vllm/vllm-openai:qwen4`) | 8008 | 0,71 (~100 GB) |
| — | `Qwen/Qwen3.8-27B-FP8` (Apache-2.0) | 31 GB | `hisar-qwen3.8-27b` | beklemede (Q4: `standby`; geri dönüş için diskte) | 8001 | — |
| 5 | `openai/whisper-large-v3-turbo` (MIT) | 1,6 GB | `hisar-whisper-large-v3-turbo` | stt (konuşmadan yazıya; ADR-088) | 8006 | 0,03 (~4 GB) |
| 6 | `openbmb/VoxCPM2` (Apache-2.0) | 4,7 GB | `hisar-voxcpm2` | tts (yazıdan sese; vLLM-Omni, kendi imajı `infra/gpu/voxcpm`) | 8007 | 0,11 (~15 GB) |

**Disk** = sunucunun diskine inen ağırlık dosyaları (toplam ~97 GB; beklemedeki Qwen 3.8 ve koruma modelinin
ağırlıkları da diskte kalır). **VRAM payı** = GPU belleğinden modele
ayrılan alan (vLLM `--gpu-memory-utilization`); ağırlıklar **ve** konuşma önbelleği bu payın içindedir.

### GPU belleği (141 GB) nasıl bölünüyor

```
H200 toplam VRAM: 141 GB
│
├── Ana model, Qwen4 (pay 0,71) ........ 100 GB  (Q4 denemesi; koruma modelinin payı buraya geçti)
│     ├── ağırlıklar ..................... 40 GB   (bir kez yüklenir, bütün müşteriler paylaşır)
│     ├── n-gram tablosu ................. 20,5 GB (GPU'da, `--engram-config`; TL kararı, tarif varsayılanı ana bellek)
│     └── çalışma + dizi durumu + konuşma önbelleği (KV cache, NVFP4) ← müşteri istekleri burada işlenir
│                                                  (kapasite açılış logundan okunur)
│
├── Koruma modeli ...................... beklemede (Q4; geri açma Qwen4 ile birlikte pay ölçümü ister)
├── bge-m3 (pay 0,04) ...................  2 GB   (gömme modeli önbellek ayırmaz; payın kalanı boşta)
├── Reranker (pay 0,03) .................  4 GB   (1 ağırlık + 3 önbellek/çalışma)
│                                         ──────
├── Whisper turbo / stt (pay 0,03) ......  4 GB   (ADR-088)
├── VoxCPM2 / tts (pay 0,11) ............ 15 GB   (4,9 ağırlık + ~175k token önbellek; vLLM-Omni)
│                                         ──────
│                         vLLM'e ayrılan: ~129 GB (%92 pay; her süreç payın dışında ~1 GB CUDA bağlamı)
│
└── Boş ................................ ~6 GB   (bellek parçalanması, CUDA iç kullanımı)
```

Paylar 2026-11-06'da ölçümle (vLLM açılış logu + nvidia-smi) daraltıldı: ana model 0,66 → 0,56 (864k → ~650k
token önbellek), koruma 0,17 → 0,15, reranker 0,04 → 0,03; bge-m3 payını kullanmadığı için değişmedi. Kurum trafiği artınca
Grafana › GPU › KV önbellek doluluğu izlenir; sürekli yüksekse pay geri açılır ya da ses ikinci GPU'ya taşınır. Q4
denemesinde ana model (Qwen4) 0,71: Qwen 3.8'in 0,56'sı ve koruma modelinin 0,15'i (ikisi beklemede) ona geçti,
toplam 0,92 aynı.

- vLLM açılışta payın **tamamını** ayırır; `nvidia-smi` modeller boştayken de ~135 GB dolu gösterir (ses modelleri dahil) — normal.
- **Müşteri kapasitesi = ana modelin konuşma önbelleği.** O an cevap üretilen her isteğin bağlamı (soru +
  doküman parçaları + cevap) burada durur, istek bitince boşalır. Müşterinin dokümanları ve sohbet geçmişi
  VRAM'de değil, uygulama sunucusundaki Postgres'tedir.
- **Q4 denemesi (Qwen4, pay 0,71):** kapasite açılış logundan okunur (Adım 6: "GPU KV cache size", "Maximum
  concurrency"); dört katmandan yalnızca biri tam dikkat katmanı, önbelleği NVFP4 ve n-gram tablosu payın içinde
  olduğu için Qwen 3.8'deki kaba hesap (token başına ~0,25 MB) bu modele uymaz.
  Bağlam 1.048.576 token (modelin yerel penceresi, B1M); tam boy istekle eşzamanlılık logdaki "Maximum
  concurrency" satırından okunur (beklenen ~1,9×), kısa isteklerin eşzamanlılığı bundan düşmez.
- **Görsel girdi (GR):** ana model resim kabul eder (`models.toml` `vision` tablosu ve argümanları, docs/08). Görme
  kulesi payın içindedir; sunucu adım 0'da (2026-12-20) görmeli açılış ve geri alınmış açılış aynı GPU belleğini
  (126,1 GiB) ve 1.048.576'nın üstünde KV kapasitesi (5,69 M / 5,82 M jeton) gösterdi (durdurma koşulu yok).
  Kodlayıcı önbelleği 8192 jeton (KV'den): 2048² resim 4098 jeton → aynı anda en çok iki tam boy resim kodlanır. MTP taslağı resimli istekte metin-tek çalışır (hız düşebilir). Görme argümanı değişince
  açılışta kodlayıcı satırları ve KV kapasitesi yeniden not edilir; geri dönüş `vision` tablosunu silip
  `--language-model-only`'yi geri koymaktır.
- Kapasite yetmezse: ikinci GPU ya da pay ölçümüyle yeniden dağıtım. NVFP4 açılmazsa `--kv-cache-dtype fp8`'e
  dönülür (kapasite düşer). n-gram tablosunu ana belleğe almak TL kararını değiştirir. Koruma modeli Q4'te
  beklemede; geri açılırsa Qwen4 ile birlikte pay ölçüm ister (ADR-025).

Payların toplamı 0,92'yi geçmez (`models.toml` denetler). Küçükten büyüğe kurulur: bellek sorunu çıkarsa hangi modelde
olduğu belli olur. **vLLM ayrıca kurulmaz:** her model, sabit sürümlü `vllm/vllm-openai` Docker imajıyla
(`[vllm.server] image`) çalışır; CUDA ve PyTorch imajın içinde. Sunucuya gereken tek NVIDIA parçası sürücü
ve Docker'ın GPU desteği (NVIDIA Container Toolkit).

---

## Adım 0 — VPN'e geçmeden ÖNCE (Mac'te, internet varken)

Bunlar VPN'deyken yapılamaz. Hepsini işaretle:

- [ ] **Kodu güncelle:** `cd ~/Documents/hisar && git pull`
- [ ] **GitHub erişim belirteci (PAT)** — sunucu depoyu bununla çekecek:
      GitHub → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate:
      Repository access: *Only select repositories* → `hisar`; Permissions → Repository → **Contents: Read-only**;
      Expiration: 7 gün. Belirteci parola yöneticine kaydet (bir daha gösterilmez).
      *(Deploy key de olur ama anahtar sunucuda üretilip GitHub'a eklenmeli — VPN'deyken GitHub'a giremezsin.)*
- [ ] **Yerel yığın internetsiz açılabilsin:** `cd infra && make up && make up-app` bir kez başarıyla
      çalışsın (imajlar derlenmiş olur). VPN'deyken `make up-app` DEĞİL `make up-app-nobuild` kullanacaksın.
- [ ] **Python ve test bağımlılıkları:** `cd ../backend && uv sync` (sonra `UV_OFFLINE=1` ile çalışır).
- [ ] **(İsteğe bağlı) Playwright tarayıcıları:** `cd ../frontend && npx playwright install chromium`
- [ ] **Sunucu bilgileri elinde:** VPN bilgisi, sunucu adresi, kullanıcı (root ya da sudo yetkili), SSH anahtarı/parola.
- [ ] **Bu dokümanı aç** (VS Code'da `docs/15-gpu-kurulum.md`; önizleme: ⇧⌘V) ve açık bırak.

---

## Adım 1 — Sunucuya bağlan, diski tanı

```bash
ssh kullanici@SUNUCU          # root ile de olur; aşağıdaki sudo'lar root'ta gereksizdir
lsblk -d -o NAME,SIZE,ROTA,TRAN,MODEL     # ROTA=0 → SSD/NVMe, ROTA=1 → döner disk (HDD)
df -h /                                     # kök bölümde boş alan
findmnt -no SOURCE,FSTYPE /
```
- **Ayrı, boş bir disk varsa (standart yol):** disk `/data` olarak bağlanır; ağırlıklar `/data/models`'ta, Docker'ın
  verisi `/data`'da durur (Adım 2 sonrası notu). **YIKICI** — diskin boş olduğundan emin ol (`lsblk -f`: üzerinde
  bölüm / dosya sistemi yok; `sudo wipefs -n /dev/sdX` boş). `sdX` yerine boş diskin adını yaz:
  ```bash
  sudo parted -s /dev/sdX mklabel gpt mkpart hisar-data ext4 1MiB 100%
  sudo partprobe /dev/sdX && sudo udevadm settle
  sudo mkfs.ext4 -L hisar-data -m 1 /dev/sdX1
  sudo mkdir -p /data
  echo "UUID=$(sudo blkid -s UUID -o value "$(sudo blkid -L hisar-data)") /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2" | sudo tee -a /etc/fstab
  sudo systemctl daemon-reload && sudo mount /data
  sudo install -d -o "$USER" -m 755 /data/models
  echo '/data/models /data/models none bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0' | sudo tee -a /etc/fstab
  sudo systemctl daemon-reload && sudo mount /data/models && sudo findmnt --verify
  findmnt -no SOURCE,OPTIONS /data/models     # nodev,nosuid,noexec görünmeli
  ```
  Model klasörü kendi üstüne `nodev,nosuid,noexec` ile bağlanır: konteynerler yalnızca bu klasörü görür ve oradan
  program çalıştıramaz. `/data`'nın kendisine bu seçenekler verilmez (Docker verisi orada).
- **Tek disk:** ayrı bölüm gerekmez, ağırlıklar kök diskte `/data/models` **klasöründe** durur. Yalnızca klasör
  oluştur; kök diskin birimini (fstab'da kök diskin UUID'i ya da `/dev/mapper/…`) `/data/models`'a **bağlama**:
  bağlarsan model klasörü bütün kök disk olur ve konteynerler sunucunun bütün dosyalarını görür.
  ```bash
  sudo install -d -o "$USER" -m 755 /data/models
  ```
- **`chown` yalnızca `models/` klasörüne** (yukarıdaki `install -d -o "$USER"`); hiçbir zaman bağlama noktasına
  (`/data`) ya da `/`'ye. `/`'nin sahibi root olmalıdır: başka kullanıcının olursa o kullanıcıyla çalışan her program
  yönetici olabilir. Denetim (ikisi de geçmeli):
  ```bash
  findmnt -T /data/models          # tek disk: TARGET "/" olmalı (klasör); ayrı disk: TARGET "/data/models", OPTIONS nodev,nosuid,noexec
  stat -c %U:%G /                  # root:root olmalı
  ```
- HDD ise kurulum yine çalışır, yalnızca model ilk yüklemesi yavaş olur.

**Geçti:** `/data/models` var, yazılabilir, en az 90 GB boş; `/` sahibi `root:root`; `/data/models` kök dosya
sisteminin kendisi değil.

---

## Adım 2 — Temel kurulum (Docker, NVIDIA Container Toolkit, sürücü)

Betik henüz sunucuda yok (kod Adım 3'te gelecek). İki yol:
- **Önce git'i kur, sonra Adım 3'ü yap, sonra bu betiği çalıştır** (önerilen):
  `sudo apt-get update && sudo apt-get install -y git make` → Adım 3 → buraya dön.
- Ya da betiği tek seferlik Adım 3'ten sonra çalıştır; sıralama önemli değil, ikisi de yeniden çalıştırılabilir.

```bash
cd ~/hisar/infra
sudo bash gpu/install-host.sh
```
Betik sırayla: temel paketler (git, make, curl, python3-venv, jq) → `unattended-upgrades` kapatma →
Docker CE (Docker'ın resmî deposundan) + kullanıcıyı `docker` grubuna ekleme → NVIDIA Container Toolkit
(NVIDIA'nın resmî deposundan) + Docker'a `nvidia` runtime ekleme → sürücü kontrolü → `nvidia-persistenced`.

**Beklenen:** her adımda "kuruldu" ya da "zaten kurulu"; sonda `Bitti. Sonraki: …`.
Docker grubuna yeni eklendiysen **oturumu kapatıp yeniden SSH ile bağlan** (yoksa `docker` izin hatası verir).

### 2b — Betik "SÜRÜCÜ GEREKLİ" derse (çıkış kodu 2)
```bash
ubuntu-drivers list --gpgpu                         # ör. nvidia-driver-580-server-open, …-570-server-open
sudo apt-get install -y nvidia-driver-580-server-open   # listedeki EN YÜKSEK "-server-open" sürümü
lspci | grep -i nvswitch && sudo apt-get install -y nvidia-fabricmanager-580   # yalnızca NVSwitch varsa, AYNI sürüm
sudo reboot
```
Açılınca: `nvidia-smi` → H200, ~143 GB görmelisin. NVSwitch varsa `sudo systemctl enable --now
nvidia-fabricmanager`. Sonra `sudo bash gpu/install-host.sh`'ı **yeniden çalıştır** (persistenced için).
Hopper (H100/H200) için NVIDIA açık çekirdek modülünü (`-open`) önerir. Önceki çekirdek GRUB menüsünde kalır;
sürücü sonrası açılmazsa GRUB'dan önceki çekirdekle açıp `sudo apt-get remove --purge 'nvidia-*'` ile geri al.

**Geçti:** `nvidia-smi` çalışıyor; `docker info | grep -i runtimes` satırında `nvidia` var.

**Ayrı disk (`/data`) kullanıyorsan, Adım 2 sonrası** Docker ve containerd verisi de o diske alınır (kök disk
dolmaz). Docker'ın containerd imaj deposunda imajlar `/var/lib/containerd`'dadır; `data-root` onu taşımaz, ikisi de
ayarlanır:
- `/etc/docker/daemon.json` → `"data-root": "/data/docker"` (öteki anahtarlar kalır; `sudo dockerd --validate`);
- `/etc/containerd/config.toml` → `root = "/data/containerd"` dosyanın **en başına** (tablo başlıklarından önce;
  sonra yazılırsa son tablonun anahtarı olur, kök değişmez). Denetim: `sudo containerd config dump | grep -E "^root = "`
  → `/data/containerd`;
- drop-in'ler (disk bağlanmadan servis açılmasın):
  `/etc/systemd/system/docker.service.d/gd-data.conf` → `[Unit]` `RequiresMountsFor=/data /data/models`,
  `/etc/systemd/system/containerd.service.d/gd-data.conf` → `[Unit]` `RequiresMountsFor=/data`;
  sonra `sudo systemctl daemon-reload && sudo systemctl restart containerd docker`; `docker info -f
  '{{.DockerRootDir}}'` → `/data/docker`.

Kurulu sunucuda veri varken taşıma ayrı bakım penceresi işidir (kopyala, doğrula, servisleri yeniden başlat); bu
satırları dolu `/var/lib/docker` üzerinde elle uygulama.

---

## Adım 3 — Kodu GitHub'dan çek (yalnızca gereken klasörler)

GPU sunucusu yalnızca `infra/` ve `docs/` kullanır; uygulama kodu ve sırlar buraya gelmez.
```bash
cd ~
git clone --filter=blob:none --sparse https://github.com/salih-yakici/hisar.git
#   Username: GitHub kullanıcı adın    Password: Adım 0'daki PAT (ekranda görünmez)
cd hisar && git sparse-checkout set infra docs
git log --oneline -1                 # en son commit (Mac'tekiyle aynı olmalı)
```
Belirteç diske yazılmaz (git varsayılan olarak saklamaz); sonraki `git pull`'da yeniden sorar.
İş bitince GitHub'dan belirteci silebilirsin.

**Yedek yol (GitHub'a erişilemezse):** Mac'te `cd infra && make gpu-bundle` → `scp
../dist/hisar-gpu-*.tar.gz* kullanici@SUNUCU:~` → sunucuda `sha256sum -c hisar-gpu-*.sha256 && mkdir -p
~/hisar && tar -xzf hisar-gpu-*.tar.gz -C ~/hisar`. (Paketi VPN'den önce üret.)

**Geçti:** `~/hisar/infra/models.toml` ve `~/hisar/infra/gpu/` var.

---

## Adım 4 — Ön kontrol ve vLLM imajı

```bash
cd ~/hisar/infra
cp .env.gpu.example .env.gpu         # içinde HOST_IP=127.0.0.1 kalsın (test aşaması); başka alana dokunma
make gpu-preflight
```
`gpu-preflight` hiçbir şeyi değiştirmez; şunlara bakar ve her satırı OK / UYARI / HATA diye yazar:

| Bölüm | Kontrol | HATA olursa |
|---|---|---|
| İşletim sistemi | Ubuntu 24.04, unattended-upgrades kapalı, NTP, RAM ≥ 64 GB | Adım 2'yi yeniden çalıştır |
| NVIDIA | `nvidia-smi`, 1 × H200, sürücü + desteklenen CUDA, persistence mode, fabricmanager | §2b |
| Docker | Docker çalışıyor, compose ≥ 2.20, `nvidia` runtime kayıtlı | Adım 2; oturumu kapat-aç |
| Disk | disk türü (NVMe/SSD/HDD), `/` sahibi root, `/data/models` kök dosya sisteminden ayrı, boş alan ≥ 90 GB, yazılabilir | Adım 1 |
| Ağ ve araçlar | git/make/curl, python3 ≥ 3.11 + venv, huggingface.co erişimi, 8001–8005 boş | §9 |
| Yapılandırma | `.env.gpu` var, `HOST_IP=127.0.0.1`, compose dosyaları | `cp .env.gpu.example .env.gpu` |

**Geçti:** "Özet: 0 hata". (UYARI'lar karar senin; HDD ve RAM uyarısı kurulumu durdurmaz.)

Sonra vLLM imajı ve GPU erişimi:
```bash
make gpu-pull
```
1. İmajı çeker (~10–15 GB, sabit özet — herkes aynı sürümü çalıştırır).
2. Konteyner içinde `nvidia-smi` → H200 görünmeli.
3. Konteyner içinde PyTorch: `vllm 0.30.0 | torch … | CUDA … | GPU erişimi True | NVIDIA H200`.

**Geçti:** son satırda `GPU erişimi True`. `False` ya da "CUDA driver version is insufficient" → sürücü
imajın CUDA'sından eski: §2b ile daha yeni `-server-open` sürücü.

---

## Adım 5 — Ağırlıkları indir

Tablodaki sırayla (ilk ikisi dakikalar, büyük model bağlantına göre 10–30 dk):
```bash
make gpu-fetch m="bge-m3"
make gpu-fetch m="qwen3-reranker-0.6b"
make gpu-fetch m="qwen4-35b-a3b"            # MANIFEST'teki revizyon aeea6b31… olmalı (uzak kod, Q4;
                                            # MTP güncellemesi, 2026-12-07; önceki 4d35041f)
make gpu-fetch m="qwen3guard-8b"            # beklemede (Q4): ağırlık diskte, servis yok
make gpu-fetch m="qwen3.8-27b"              # beklemede (Q4): geri dönüş için diskte
cat /data/models/MANIFEST.tsv
du -sh /data/models/*
```
Betik ne yapar: `huggingface_hub`'ı ayrı bir Python ortamına kurar (`~/.cache/hisar-hf-venv`); her deponun
güncel commit'ini bulup **o commit'i** indirir (dosya özetlerini doğrular); `models.toml`'daki
`hf_exclude` ile gereksiz dosyaları almaz; `config.json` ve `.safetensors` var mı bakar; lisans dosyasını
kontrol eder; MANIFEST.tsv'ye depo + commit + boyut yazar. bge-m3 yalnızca eski biçimde (`pytorch_model.bin`,
pickle) yayınlanıyorsa onu ağsız bir konteynerde güvenli kipte `model.safetensors`'a çevirir, tensör tensör
doğrular ve `.bin`'i siler (pickle dosyası vLLM'e verilmez).

Yarıda kalırsa aynı komutu tekrar çalıştır: inmiş dosyalar atlanır. Hugging Face belirteci gerekmez
(modeller herkese açık).

**Geçti:** yedi klasör var (`bge-m3`, `Qwen3-Reranker-0.6B`, `Qwen4-35B-A3B-FP8`, `Qwen3Guard-Gen-8B`,
`Qwen3.8-27B-FP8`, `whisper-large-v3-turbo`, `VoxCPM2`), MANIFEST'te yedi satır, toplam ~97 GB.

---

## Adım 6 — Modelleri tek tek aç

```bash
make gpu-models-up m="bge-m3"               && sleep 60  && make gpu-ps
make gpu-models-up m="qwen3-reranker-0.6b"  && sleep 60  && make gpu-ps
make gpu-models-up m="qwen4-35b-a3b"        && make gpu-logs m="qwen4-35b-a3b"   # Ctrl-C ile çık
make gpu-models-up m="whisper-large-v3-turbo" && sleep 60 && make gpu-ps
make gpu-models-up m="voxcpm2"              && sleep 120 && make gpu-ps   # ilk açılışta imajı kurar (infra/gpu/voxcpm)
make gpu-ps
```
Beklemedeki modellerin (Q4: `qwen3guard-8b`, `qwen3.8-27b`) servisi yoktur, açılmaz.
Her adımda `make gpu-ps` servisin durumunu (`starting` → `healthy`) ve GPU bellek kullanımını gösterir.
voxcpm imajının paketleri özetli kilitten kurulur (`infra/gpu/voxcpm/requirements.txt`, DZ3 C8): taban imaj ya da
`requirements.in` değişince `infra/gpu/voxcpm/lock.sh` (Docker + uv; taban imajın kurulu paketleri kısıt) yeniden
koşulur, üç dosya birlikte commit edilir. Yeniden derleme paket indirir: çıkış erişimi açıkken.
Ana modelin ilk açılışı 5–10 dk sürer (ağırlık yükleme + CUDA graph derleme); logda
`Application startup complete` görünce hazır.

| Açık modeller | Beklenen toplam GPU belleği (yaklaşık) |
|---|---|
| bge-m3 | ~6 GB |
| + reranker | ~12 GB |
| + ana model (Qwen4, pay 0,71) | ~112 GB |
| + Whisper turbo, VoxCPM2 (ses, ADR-088) | ~135 GB |

**Müşteri kapasitesini logdan oku** (`make gpu-logs m="qwen4-35b-a3b"`, açılış sırasında) ve not al:
```
GPU KV cache size: … tokens                                   ← konuşma önbelleğinin token kapasitesi
Maximum concurrency for 1,048,576 tokens per request: …x       ← en uzun bağlamla aynı anda kaç istek
```
Q4'te n-gram tablosunun GPU'ya yüklendiği satır da not edilir. "No available memory for the cache blocks" hatası
verirse payı yetmiyor demektir (§9). Koruma modeli Q4 denemesinde beklemede.

**Geçti:** beş servis `healthy`; toplam bellek tablodakine yakın; iki kapasite satırı not edildi.

---

## Adım 7 — Sunucuda duman testi

```bash
make gpu-smoke
```
Her model için gerçek istek (LiteLLM'siz, doğrudan vLLM'e):

| Model | Test | Ne demek |
|---|---|---|
| hepsi | ayakta, doğru adla | `/v1/models` doğru `hisar-…` adını döndürüyor |
| ana model | sohbet (Türkçe) | "Türkiye'nin başkenti" → Ankara; süre ve token |
| ana model | araç çağrısı | ajanların sistemlere bağlanabilmesi için şart (`izin_bakiyesi` çağrısı üretmeli) |
| ana model | hız | tek istekte token/sn — **not al** |
| bge-m3 | gömme | 1024 boyut; ilgili cümle ilgisizden daha yakın |
| reranker | yeniden sıralama | ilgili doküman öne geçiyor |
| guard | koruma kararı | zararlı istek "Unsafe", zararsız istek değil (Q4: koruma modeli beklemede, satır çıkmaz) |

Tek model: `make gpu-smoke m="bge-m3"`.

**Geçti:** "Özet: … 0 hatalı". Hatalı satır varsa §9.

---

## Adım 8 — Yerelden bağlan ve uygulamayı GPU modelleriyle test et

VPN açıkken de çalışır: Mac → VPN → SSH. Mac'in interneti olmasa da yerel yığın ve tünel çalışır.

### 8a — Tünel (Mac'te, ayrı terminal, açık kalır)
```bash
cd ~/Documents/hisar/infra
make gpu-tunnel host=kullanici@SUNUCU
```
GPU'daki açık modellerin portları (`model_states.py ports served`) Mac'te `127.0.0.1`'de aynı numarayla açılır. İkinci terminalde:
```bash
make gpu-smoke host=127.0.0.1          # Adım 7'nin aynısı, bu kez Mac'ten
```
**Geçti:** 0 hatalı.

### 8b — Uygulamayı vLLM'e geçir
```bash
cp .env .env.ollama                    # geri dönüş için yedek
```
`infra/.env` içinde iki satırı değiştir:
```
MODEL_BACKEND=vllm
GPU_HOST_IP=host-gateway
```
(`host-gateway`: LiteLLM konteyneri `gpu-server` adını Mac'e çözer, tünelden GPU'ya gider — Ollama'ya
ulaştığı yolun aynısı.) Sonra **internetsiz** komutlarla:
```bash
make up                                # çekirdek (LiteLLM yeni yapılandırmayla)
make up-app-nobuild                    # uygulama servisleri (derleme yok; VPN'de make up-app KULLANMA)
export UV_OFFLINE=1
make models-sync                       # LiteLLM modelleri vLLM adlarıyla + kurum takımı izinleri
make gpu-check                         # LiteLLM → tünel → vLLM, her modele gerçek istek
```
**Geçti:** `gpu-check` dört modeli de `SAĞLIKLI` yazar.

### 8c — Test sırası (her biri geçince sonraki; sonuçları not al)

| # | Komut (infra/ içinde, `UV_OFFLINE=1`) | Neyi doğrular | Not |
|---|---|---|---|
| 1 | `make test` | birim + sözleşme testleri | arka uçtan bağımsız; yeşil olmalı |
| 2 | `make test-live` | canlı akışlar: kayıt, onay, anahtar, harcama, asistan koşu özeti | birkaç dk |
| 3 | `make eval-search` | gömme kalitesi (Recall@8, MRR) | Ollama'daki sonuçla karşılaştır |
| 4 | `make eval-assistant t=hr-policy` | asistan cevap kalitesi, yargıç `hisar-judge` | rapor `evals/reports/` |
| 5 | `make eval-guard c=kelime` | koruma kelime ölçümü | — |
| 6 | `cd ../frontend && E2E_BASE_URL=http://portal.localhost:8088 npx playwright test` | portal uçtan uca | tarayıcı kurulu değilse atla |

### 8d — Elle portal kontrolü (http://portal.localhost:8088)
- [ ] Giriş → Panel açılıyor
- [ ] Koleksiyonda soru → kaynaklı cevap (gömme + ana model)
- [ ] Asistan sohbeti (İK politika asistanı) → cevap ve "N adım attı" altında doküman araması
- [ ] Playground → `hisar-qwen4-35b-a3b` ile serbest sohbet; cevap altında süre ve token
- [ ] Doküman yükle → "hazır" olana kadar işleniyor (gömme GPU'da)
- [ ] Değerlendirme (bir asistanda kısa set) → yargıç puanları geliyor
- [ ] Analitik → modeller `hisar-qwen4-35b-a3b`, `hisar-bge-m3`, `hisar-judge`; Asistan sağlığı'nda süreler
- [ ] (MCP bağlantın varsa) asistan bağlı sistemi sorguluyor

**Notlar**
- Gömme modeli aynı (bge-m3); yeniden indeksleme gerekmez. Ollama ile vLLM vektörleri çok küçük farklar
  gösterebilir: `eval-search` belirgin düşerse test koleksiyonlarını yeniden yükle.
- Reranker ve guard bu aşamada yalnızca duman testinden geçer; uygulamaya bağlanmaları sonraki geliştirme işi.
- Tünel yüzünden her istek birkaç ms gecikir; hız ölçümünü Adım 7'deki sunucu değeriyle yap.

### 8e — Ollama'ya geri dönüş
```bash
cp .env.ollama .env
make up && make up-app-nobuild && UV_OFFLINE=1 make models-sync
```
Tüneli Ctrl-C ile kapat. GPU'daki modeller açık kalabilir (dışarıya kapalı).

---

## §9 Sorun giderme

| Belirti | Olası neden | Ne yap |
|---|---|---|
| `install-host.sh`: "docker.io paketi kurulu" | Ubuntu'nun Docker'ı çakışıyor | Üzerinde iş yoksa `sudo apt-get remove -y docker.io docker-compose containerd runc`, betiği yeniden çalıştır |
| `permission denied … docker.sock` | docker grubuna eklendin ama oturum eski | Çıkıp yeniden SSH; root isen sorun olmaz |
| `nvidia-smi`: "couldn't communicate with the NVIDIA driver" | Sürücü yüklü değil / çekirdek değişti | §2b; `sudo dkms status`; gerekirse aynı sürücüyü yeniden kur + reboot |
| `gpu-pull`: "could not select device driver with capabilities: [[gpu]]" | Docker'da nvidia runtime yok | `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker` |
| `gpu-pull`: `GPU erişimi False` / "CUDA driver version is insufficient" | Sürücü imajın CUDA'sından eski | §2b ile daha yeni `-server-open` sürücü |
| NVSwitch'li sistemde GPU görünüyor ama CUDA hata veriyor | fabricmanager yok/sürüm farklı | sürücüyle AYNI sürüm `nvidia-fabricmanager-<sürüm>`, `systemctl enable --now nvidia-fabricmanager` |
| `gpu-preflight`: "/ sahibi root değil" | `/`'ye `chown` yapılmış | `sudo chown root:root /`; sonra yalnızca model klasörüne: `sudo chown "$USER" /data/models` (Adım 1) |
| `gpu-preflight`: "… kök dosya sisteminin kendisi" | fstab'da kök diskin birimi `/data/models`'a bağlanmış ya da klasör `/`'ye bağ | Dolu sunucuda bakım penceresi işidir (GD planı B2–B5). Sıra: `make gpu-down` → ağırlıkları hedefe kopyala (`sudo rsync -aHAX /data/models/<model>/ <hedef>/`; bağlıyken `/data/models` kökün kendisi, kopya ondan alınır) → `sudo umount /data/models && sudo systemctl daemon-reload` → fstab'daki o satırı kaldır → `/data/models`'ı klasör olarak kur ya da ayrı diske al (Adım 1) ve kopyayı geri koy; `findmnt -T /data/models` |
| `gpu-fetch`: 429 / bağlantı koptu | Hugging Face hız sınırı / ağ | Birkaç dk bekle, aynı komutu tekrar (kaldığı yerden devam) |
| `gpu-fetch`: "No space left on device" | Disk doldu | `du -sh /data/models/* ~/.cache/huggingface`; önbelleği sil (`rm -rf ~/.cache/huggingface/hub`) |
| `gpu-fetch`: "safetensors ağırlık yok" | Depo biçimi değişmiş | Klasörü sil, tekrar indir; sürerse MANIFEST'teki commit'i not al, bana getir |
| Servis sürekli `restarting` | Ağırlık eksik/bozuk, yanlış bayrak | `make gpu-logs m="…"`; ağırlık hatasıysa klasörü silip `make gpu-fetch m="…"` |
| Log: `CUDA out of memory` / "No available memory for the cache blocks" | Paylar fazla ya da başka süreç GPU'da | `nvidia-smi` ile süreçlere bak; başka süreç yoksa §10 raporunu getir (payları birlikte küçültürüz) |
| Log: `unrecognized arguments: --…` | vLLM sürümü bayrağı tanımıyor | Logdaki satırı not al, bana getir (models.toml'da düzeltilir) |
| Ana model açılışta takılı (>15 dk) | Disk yavaş (HDD) ya da derleme | Logu izle; "Loading weights" ilerliyorsa bekle |
| `gpu-smoke`: araç çağrısı HATA | Araç ayrıştırıcı uyumsuz | Diğer testler geçiyorsa devam et, raporu getir |
| `gpu-smoke`: koruma kararı HATA | Guard modeli farklı biçimde yanıt veriyor | Uygulamaya henüz bağlı değil; devam et, raporu getir |
| `gpu-tunnel`: "Address already in use" | Mac'te port dolu (eski tünel) | `lsof -nP -iTCP:8001 -sTCP:LISTEN` → süreci kapat |
| `gpu-check`: SORUNLU, "Connection refused" | Tünel kapalı ya da `GPU_HOST_IP=host-gateway` değil | Tünel terminaline bak; `.env`'i kontrol et; `make up` |
| `gpu-check`: SORUNLU, model adı bulunamadı | LiteLLM modelleri eşitlenmemiş | `UV_OFFLINE=1 make models-sync` |
| `make up-app-nobuild` imaj bulamıyor | Adım 0'da derlenmemiş | VPN'den çıkınca `make up-app`; şimdilik yalnızca 8a duman testi |
| `uv` internete çıkmaya çalışıyor | Ortam eksik | `export UV_OFFLINE=1`; olmazsa Adım 0'daki `uv sync` yapılmamış |

---

## §10 Bitince (ya da takılınca) bana getireceklerin

Sunucuda:
```bash
cd ~/hisar/infra && make gpu-report
```
`~/hisar-gpu-rapor-<tarih>.txt` oluşur (ön kontrol, servis durumu, `nvidia-smi`, MANIFEST, duman testi;
sır içermez). Mac'e al: `scp kullanici@SUNUCU:~/hisar-gpu-rapor-*.txt ~/Desktop/`.

Ayrıca not et:
- Adım 6 tablosundaki gerçek bellek değerleri ve iki kapasite satırı (`GPU KV cache size`, `Maximum concurrency`)
- Adım 7 hız (token/sn) ve süreler
- Adım 8c test sonuçları (geçti/kaldı; eval-search ve eval-assistant puanları)
- Takıldığın adım, komut ve hata mesajının tamamı

---

## §11 Üretime hazırlık (uygulama sunucusu kurulurken)

1. `.env.gpu`: `HOST_IP=<GPU sunucusunun özel IP'si>`, `LOKI_PUSH_URL`, `DCGM_EXPORTER_TAG` (sürücüyle
   uyumlu, özetiyle `etiket@sha256:…`; `make gpu-up` biçimi denetler; sunucudaki imajın özeti `docker image inspect
   --format '{{index .RepoDigests 0}}' nvcr.io/nvidia/k8s/dcgm-exporter:<etiket>`), `DOCKER_GID`
   (`stat -c %g /var/run/docker.sock`).
2. Güvenlik duvarı: `models.toml`'daki açık + beklemedeki model portları (`make gpu-firewall`), 9100, 9400, 12345
   **yalnızca uygulama sunucusunun IP'sine**; 22 yalnızca yönetim ağına. Model konteynerlerinin internete çıkışı
   `make gpu-firewall` ile kapalı (`hisar-models` köprüsünden dışarı
   yeni bağlantı DROP; `HF_HUB_OFFLINE=1`, ağırlıklar diskte); `make gpu-up`'tan önce koşulur. Dış ad çözümü de
   kapalıdır (`dns: 127.0.0.1`): dockerd bu adrese giden sorguyu host ad alanından iletir, bu yüzden **host'ta
   127.0.0.1:53 boş kalmalı** (çözücü 127.0.0.53). Denetim (joker adres de 127.0.0.1'i kapsar):
   `sudo ss -Hlntu 'sport = :53' | awk '$5 ~ /^(127\.0\.0\.1|0\.0\.0\.0|\*|\[::\]):53$/'` çıktı vermemeli.
   GPU sunucusuna dnsmasq ya da başka bir yerel çözücü kurulursa önce bu denetim; dinleyen varsa model konteynerleri
   dış adları yeniden çözer. Kural Docker'ın iptables arka ucunu varsayar: `docker version --format
   '{{.Server.Version}}'` ≥ 26 ve `docker info | grep -i firewall` iptables göstermeli (nftables değil); değilse
   `make gpu-firewall` koşulmaz, devops'a dönülür.
3. `make gpu-up` (modeller + izleme; Compose yalnızca yapılandırması değişen servisi yeniden kurar: `HOST_IP`
   değiştiyse modeller, yalnızca izleme ayarı değiştiyse yalnızca izleme; `make gpu-down` gereksiz kesintidir),
   `make gpu-ps`; uygulama sunucusundan `make gpu-check`.

## Yaşam döngüsü (ekle, aç, kapa, emekli et)

Kural ADR-026 ekinde (MY). Her modelin `infra/models.toml` bloğunda tek bir `state` satırı vardır; blok silinmez,
ağırlık diskte kalır. Her durum değişikliği kısa plan + denetmen + TL onaylı commit'le yapılır (kapı muafiyeti yok).
`make models` (Mac'te) kuralları denetler: role, takma ada ya da yedeğe bağlı model kapatılamaz; açık payların
toplamı 0,92'yi geçen katalog ve açık olmayan `replacement` reddedilir.

| Durum | GPU servisi | Pay toplamı | Geçit / kurum izni | İzleme hedefi | Ağırlık | GPU güvenlik duvarı portu |
|---|---|---|---|---|---|---|
| `active` (yazılmazsa) | çalışır | girer | kayıtlı | var | diskte | açık (yalnızca uygulama sunucusuna) |
| `standby` | yok | girmez | yok (müşteri `model_disabled` 503 alır) | yok | diskte | açık (açılınca duvar turu gerekmez) |
| `retired` | yok | girmez | yok (müşteri `model_retired` 410 + yerine geçen ad) | yok | elle silinebilir | kapalı |

Sıra kuralı: **açarken önce GPU, sonra uygulama; kapatırken önce uygulama, sonra GPU.** Ters sırada geçit birkaç
dakika ölü servise gider (müşteri 502 alır) ya da durdurulan modelin izleme hedefi `ServiceDown` çaldırır.

**Ekle** (yeni model, henüz çalışmaz):
1. **Mac'te** yeni blok `state = "standby"` (imaj, bayraklar, tahmini `gpu_share`) → `make models` (pay toplamına
   girmez, GPU servisi üretilmez) → kapılı commit + push. Sohbet modelinde `sampling` tablosu da yazılır (asistanın
   Gelişmiş bölümü; `default` modelin `generation_config.json`'ından, kaynağı yorumda; `models.toml` başlığı). Açılınca
   vLLM açılış logundaki "default sampling parameters" satırı tablonun `default` değerleriyle karşılaştırılır.
2. **GPU sunucusunda** `git pull` → `make gpu-fetch m="<anahtar>"` (yalnızca ağırlık iner; beklemedeki model de
   indirilir).

**Aç** (`standby` → `active`):
1. **Mac'te** `state = "active"` (+ isteğe bağlı rol satırı) → `make models` (açık pay ≤ 0,92) → kapılı commit + push.
2. **GPU sunucusunda** `git pull`; modelin ayrı imajı ya da `build`'i varsa `make gpu-pull` → `make gpu-up` (yeni
   servis açılır; ilk yükleme ~10 dk) → `make gpu-ps` (servis sağlıklı; gerçek bellek ölçülür) →
   `make gpu-smoke m="<anahtar>"`.
3. **Uygulama sunucusunda** `update.sh`: LiteLLM yeniden başlar, `models-sync` modeli geçide kaydeder ve kurum
   takımlarına izin verir, `gpu-targets` izleme hedefini ekler. Sonra `make gpu-check`.
4. Ölçülen bellek payı yazılan `gpu_share`'den farklıysa düzeltme ayrı kısa planla.

**Kapa / pasife al / bakıma al** (`active` → `standby`):
1. **Mac'te** `state = "standby"`; modele bağlı isteğe bağlı rol satırı (ör. `guard`) silinir, zorunlu rol önce başka
   açık modele bağlanır → `make models` → kapılı commit + push.
2. **Önce uygulama sunucusunda** `update.sh`: model geçitten silinir, takım izni düşer, `gpu-targets` hedefi kaldırır
   (Prometheus hedef dosyasını kendisi yeniden okur; Status › Targets'ta hedefin kalktığını gör).
3. **Sonra GPU sunucusunda** `git pull` → `make gpu-up`: `--remove-orphans` dosyadan çıkan servisi durdurup kaldırır,
   ağırlık diskte kalır.

**Aynı pencerede aç ve kapa** (Q4: Qwen4 açılır, Qwen 3.8 ve koruma modeli beklemeye alınır): yeni model açık
olmadan rolü taşınamayacağı için sıra **önce GPU** (`make gpu-firewall` yeni port için → `make gpu-up`), sonra
uygulamada `update.sh`. Arada geçit kapatılan modellere gider: duyurulu pencere içinde 502, kaldırılan hedeflerin
`ServiceDown`'ı ve kapatılan model koruma yargıcı olarak seçiliyse `guard.unavailable` / `GuardJudgeUnavailable` görülebilir; `update.sh`
LiteLLM'i yeniden başlattıktan sonra kesilmeleri beklenir.

**Emekli et** (`standby` ya da `active` → `retired`): önce docs/03 › Dış sözleşme değişiklikleri duyurusu (kapılı).
Tarihte `state = "retired"`, `retired_on = <tarih>` ve müşteri modelinde
`replacement = "<açık, aynı türde anahtar>"`; sıra Kapa ile aynı. Anahtar yeni modele verilmez. Ağırlık klasörü
(`/data/models/<dir>`) sonra elle silinebilir; güvenlik duvarı portu bir sonraki `make gpu-firewall`'da kapanır.

**Pay ya da bayrak değişikliği** (durum aynı): Mac'te `models.toml` → `make models` → kapılı commit + push → GPU
sunucusunda `make gpu-models-up m="…"` (yalnızca değişen servis yeniden oluşur) → `make gpu-smoke`; uygulamada
`update.sh` (`models-sync`).
