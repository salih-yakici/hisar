# GD — GPU sunucusunda model ağırlıklarını ve Docker verisini 1 TB ayrı diske taşımak

**Durum: sürüm 2 (2026-12-05). Sürüm 1 @ fb4fc2e5 ŞARTLI UYGUN (`docs/denetim/2026-12-05-gd-tasarim.md`, 8 bulgu);
security danışması veto yok, Ş1–Ş4 pencere şartı (`docs/denetim/2026-12-05-guvenlik-danisma-gd.md`). Bulguların,
şartların, runbook DÜŞÜK'lerinin ve TN1–TN4'ün hepsi işlendi (§ "Şart → madde (sürüm 1 kayıtları)"); TL onayı ve
denetmen tasarım kapısı (2. tur) bekliyor.** Sürüm 1 TL onaylıydı: plan "Onaylıyorum (Önerilen)"; K1 "Evet, aynı
pencerede (Önerilen)"; K3 "Evet (Önerilen)"; K2 yönetici kararı (öneri). Disk biçimlendirme (S1) ve eski kopyaların
silinmesi (S6) için TL'nin ayrıca açık onayı gerekir. Dal `claude/gd` (main 1140dd2e). Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (2026-12-05, aynen):** "evet modellerin tamamı oraya taşınmalı. 1 TB lik diske taşıyalım ağırlıklar
orada dursun. başka taşınacak şeyler varsa onları da taşımamız lazım."

**Ne:** GPU sunucusundaki boş 1 TB diski (`sdb`) biçimlendirip `/data` olarak bağlarız. Altı modelin ağırlıkları
`/data/models`'a, Docker'ın imaj / konteyner verisi `/data/docker`'a taşınır. Uygulamanın gördüğü yol (`/data/models`)
değişmez; kodda ve model ayarlarında değişiklik yok. Sunucu komutlarını siz koşarsınız; komutlar aşağıda adım adım,
her adımın sonunda "Bak" satırı ve geri dönüş yolu ile yazılı (Teknik ek › Runbook).

**Neden (ölçüldü, 2026-12-05):**
- **Güvenlik:** `/data/models` bugün ayrı bir klasör değil, kök diskin ikinci kez bağlanmış hâli. Model konteynerleri
  `/data/models`'ı içeri bağladığı için **altı model konteyneri sunucunun bütün dosya sistemini** (ayarlar, ev dizini,
  `.env.gpu`, Docker'ın öteki konteyner verisi) görüyor; dönüştürme aracı (`model-tools`) oraya yazabiliyordu. Bu,
  Docker verisini konteynerlerden saklayan kuralımızla (ADR-016, 3. tur Y5) çelişiyor.
- **Daha ağır bulgu (denetmen ve güvenlik incelemesi):** kurulumdaki "klasörün sahibini değiştir" komutu bu ikinci
  bağlamanın üstünde koşulduğu için büyük olasılıkla **sunucunun kök dizininin (`/`) sahibi `yzgpu` kullanıcısı
  olmuş**. Bu, o kullanıcıyla çalışan her programın parolasız yönetici olabilmesi demek. Taşıma bunu kendiliğinden
  düzeltmez; bu sürümde açıkça düzeltiyoruz ve ilk adımda ölçüyoruz.
- **Doluluk:** kök disk %85 dolu (192 GB'ın 154 GB'ı); disk alarmımızın eşiği tam %85. Modeller ~57 GB, Docker
  ~85 GB. Taşıma ve eski kopyaların silinmesinden sonra kökte ~12 GB veri kalır (yaklaşık %10).
- **Kurulum hatası:** docs/15 Adım 1'deki "ikinci disk" yolu uygulanmamış; disk hiç bağlanmamış.

**Sürüm 2'de eklenen güvenlik adımları (denetmen ve güvenlik şartları):**
- Kök dizinin sahibi yeniden `root` yapılır; ilk adımda ölçülür, sonda doğrulanır. Geri dönüşte de geri alınmaz.
- Model klasörü, içine konan dosyaların program ya da aygıt gibi kullanılamayacağı kiple bağlanır.
- Docker yeniden açıldıktan sonra, model servisleri açılmadan **önce** güvenlik duvarı denetlenir.
- İlk adıma salt okuma bir bütünlük denetimi eklenir (sistem dosyaları değişmiş mi, bilinmeyen giriş anahtarı ya da
  zamanlanmış iş var mı, sunucuda hangi erişim belirteçleri duruyor; içerikler ekrana basılmaz). Temiz çıkarsa parola
  ve anahtar yenilemeye gerek yok. Beklenmeyen bir şey çıkarsa durulur, pencere ertelenir, anahtar yenileme ve olay
  kaydı size gelir.

**Kapsam dışı:** model değişikliği, yeni model indirme, Docker önbellek temizliği, uygulama sunucusu, takas dosyası
(`swap.img`, 8 GB, kökte kalır), parola / anahtar yenileme (bütünlük denetimi temizse), Q4 işi (Q4'e devredilenler
teknik ekte).

**Kararlar (verildi):**
- **K1 — Docker verisi de aynı pencerede taşınsın mı?** Sizin kararınız: **evet, aynı pencerede.**
- **K2 — Disk düzeni.** Yönetici kararı (öneri): **diskin tamamı tek bölüm `/data`; içinde `models` ve `docker`.**
  Model klasörüne güvenlik kipi, ayrı bölüm gerekmeden kendi üstüne bağlamayla verilir.
- **K3 — Tekrarı önleyen ön kontrol.** Sizin kararınız: **evet.** Sürüm 2'de aynı adıma iki küçük ek (yönetici
  kararı): kök dizinin sahibi `root` değilse hata veren satır ve model klasörü dışında hiçbir şeyin konteynerlere
  bağlanmadığını denetleyen test.

**Kabul ölçütü:**
1. `/data` yeni diskte; `/data/models` artık kök diskin kendisi değil ve "çalıştırılamaz, aygıt ve yetki yükseltme
   yok" kipiyle bağlı.
2. Her model konteynerinin içinde `/models` yalnızca model klasörlerini ve `MANIFEST.tsv`'yi gösterir (`/models/etc`
   yok) ve bağlama kipini taşır.
3. Docker `/data/docker`'dan çalışır; imaj ve birim sayısı taşımadan öncekiyle aynı.
4. Bütün GPU servisleri sağlıklı; sunucuda `make gpu-smoke`, uygulama sunucusunda `make gpu-check` geçer.
5. Sunucu yeniden başlatılınca disk, güvenlik duvarı ve servisler kendiliğinden gelir (yeniden başlatma denemesi
   koşulluysa: bağlama ayarı denetimi hatasız).
6. **Eski kopyalar silindikten sonra (S6)** kök disk kullanımı ≤ %20. Silme ancak siz ayrıca onaylayınca.
7. docs/15 yeni düzeni anlatır; ön kontrol yeni iki denetimi yapar ve testleri vardır.
8. Kök dizinin sahibi `root:root`, izinleri 755.

Pencere sonunda 1–5 ve 8 kayda girer; 6 silme gününde, 7 kod adımında.

**Adım → sahip:**

| Adım | İş | Sahip |
|---|---|---|
| 0 | S0: tek blok salt okuma (bütünlük denetimi dahil); plan incelenirken koşulabilir | TL (sunucu) |
| 1 | Güvenlik danışması — **tamamlandı** (veto yok, Ş1–Ş4 bu sürümde) | security |
| 2 | Runbook S1–S5: disk hazırlığı, ön kopya, bakım penceresi, doğrulama | TL (sunucu) |
| 3 | docs/15 Adım 1 + ön kontrolde iki satır + iki test | devops |
| 3b | Yeni ön kontrolü sunucuda bir kez koşmak | TL (sunucu) |
| 4 | Runbook S6: eski kopyaları silme — ayrı onayla, en erken ertesi gün | TL (sunucu) |

**Kesinti:** pencerede yapay zekâ özellikleri (sohbet, arama, ses) çalışmaz; uygulama sunucusu açık kalır. Tahmin
25–40 dk; 60 dk pencere ayırın. En uzun kalem büyük modelin yeniden yüklenmesi (5–10 dk).

**Riskler:** (1) yanlış diski biçimlendirmek — komut diski seri numarası, boyut ve boşluk denetimiyle korur, ayrıca
sizin açık onayınız; (2) disk açılışta gelmezse — sunucu yine açılır, Docker diski beklemeden başlamaz (boş Docker'la
açılmaz, port açılmaz); (3) Docker yeniden açılınca güvenlik duvarı kurallarının düşmesi — servisler açılmadan önce
denetlenir; (4) eski kopyalar silinene kadar geri dönüş tek komut dizisidir, ama güvenlik açığını geri getirir;
(5) eski kopyalar silinene kadar (S6) kök disk %85 civarında kalır, **disk alarmı o güne kadar çalmaya devam eder**;
(6) model klasöründeki "çalıştırılamaz" kipi bir modeli bozarsa yalnızca o kip kaldırılır (öteki iki kip kalır).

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
- **`/` sahipliği (çıkarım, S0 kesinleştirir):** bağlama noktasının `stat`'ı bağlanan dosya sisteminin kök düğümüdür;
  `/data/models` FSROOT `/` ve yzgpu sahipli → `/` fiilen yzgpu sahipli. Neden: docs/15:110 ve :117
  `sudo chown "$USER" /data/models` bağlamadan sonra koşulmuş (denetmen bulgu 1, security "daha ağır bulgu").
- `model-tools` (`infra/compose.gpu.models.yml`, `gpu_compose.py:66`): vLLM imajında konteyner root'u olarak,
  `/data/models:/models` **yazılabilir**; tek tüketicisi `infra/gpu/fetch-models.sh:56` (safetensors yoksa; bugün
  yalnızca bge-m3). Bugüne kadar host kökünü root olarak yazabiliyordu (bütünlük riski; security (1)).
- Build cache tutarsızlığı: 29 GB görünüp 12 kB geri kazanılabilir; önbellek katmanları imajlarla paylaşılıyor.
  Bu iş temizlik yapmaz; S0'daki sürücü satırı hangi deponun kullanıldığını kesinleştirir.

**Depo (`git grep`, main 1140dd2e):**
- `/data/models` tüketicileri: `backend/modules/inference/adapters/gpu_compose.py:45` (vLLM servisleri
  `/data/models:/models:ro`), `:66` (`model-tools`, yazılabilir), üretilen `infra/compose.gpu.models.yml` (altı
  servis + `gpu-test` bağlamasız + `model-tools`), `infra/gpu/fetch-models.sh:10`, `infra/gpu/preflight.sh:8,59-64`
  (boş alan, yazılabilirlik, dosya sistemi türü; kök diskle aynı olup olmadığını ve `/` sahibini **denetlemiyor**;
  `:62` HATA ipucu `sudo chown $USER $MODELS_DIR` — bugünkü hatayı üreten öneri), `infra/Makefile:470,481,499`,
  `infra/host/preflight.sh:82` (metin), `docs/15:108-121,194`, `docs/08:34,62`; yalnızca yorum: `infra/compose.gpu.yml:11`,
  `infra/models.toml:54` (denetmen yeniden ölçümü).
- `infra/gpu/preflight.sh:6` `cd "$(dirname "$0")/.."` ve `:79-80` `infra/.env.gpu`'yu okur → test betiği kopyasıyla
  koşmalı (bulgu 5b). Tüketicileri: `make gpu-preflight` (`Makefile:454`), `make gpu-report` (`:479`); ikisi de
  çıktıyı ayrıştırmaz.
- `backend/tests/test_compose_hardening.py`: `test_only_proxy_touches_docker_socket` yalnızca `compose.yml` ve
  `compose.gpu.yml`'yi parametreliyor; `compose.gpu.models.yml` (`GPU_MODELS`, `:159`) yalnızca healthcheck testinde.
  Model servislerinin bağlamalarını denetleyen test yok (security "neden yakalamadı" 1).
- `infra/compose.gpu.yml`: `node-exporter` `/:/host:ro,rslave` (tasarım gereği), `alloy` birimi `alloydata`.
  Disk alarmı `fstype!~"tmpfs|overlay|squashfs"` → yeni `/data` kendiliğinden izlenir.
- `infra/gpu/install-host.sh:64` `nvidia-ctk runtime configure` `daemon.json`'a `runtimes` yazar → `data-root`
  eklenirken dosya birleştirilir.
- `infra/host/docker-firewall.sh:121` `status` = `iptables -L HISAR-FW -n -v` ya da "HISAR-FW zinciri yok";
  `make firewall-status` / `make gpu-firewall` (`Makefile:238-242`); açılışta `hisar-docker-firewall.service`
  (`After=docker.service`). Elle `systemctl start docker`'da bu servis tetiklenmez → S4e'de elle denetim.
- Docker veri dizini: depoda tüketici yok (`git grep -n "DockerRootDir\|data-root\|/var/lib/containerd"` boş).
- `fetch-models.sh` üst veriyi `<model>/.cache/huggingface/` içinde tutar (model klasörüyle taşınır).
- docs/08 › GPU sunucusu: BMC/IPMI yok → açılışı bozan fstab hatası uzaktan düzeltilemeyebilir (`nofail`).

**Etkileşimli kabukta koruma satırı (ölçüldü, 2026-12-05, oturum geçici dizininde `bash -i`):** yapıştırılan çok
satırlı metinde `: "${STAMP:?}"` tek başına yalnızca kendi satırını keser, sonraki satırlar koşar; aynı satır
`( … )` alt kabuğunun içindeyse alt kabuğun geri kalanı koşmaz (`set -e` olsa da olmasa da). Bu yüzden her S4 bloğu
ve geri dönüş `( … ) 2>&1 | tee -a ~/gd.log` biçiminde tek komuttur.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Docker verisini başka diske almak | `daemon.json` `data-root`; `/var/lib/docker`'a bind; diski doğrudan `/var/lib/docker`'a bağlamak | **`data-root`** — Docker'ın resmî yolu (docs.docker.com › Engine › Daemon › "Configure the data directory location"). Aynı belge: containerd image store kullanılıyorsa `/var/lib/containerd` etkilenmez → D2'de `/etc/containerd/config.toml` `root` da değişir. |
| Açılışta bağlama ve sıra | fstab UUID; systemd `.mount` birimi; LABEL | **fstab `UUID=` + `nofail,x-systemd.device-timeout=30s`**; systemd.mount(5): `nofail` bağlamayı `local-fs.target`'tan önce sıralamaz → disk isteyen her servis için drop-in `RequiresMountsFor=`: `docker.service` → `/data /data/models`, D2'de `containerd.service` → `/data` (bulgu 2). Ayrı birim yazılmaz. |
| Model klasörüne `nodev,nosuid,noexec` (Ş2) | (a) fstab'da `/data/models`'ı kendi üstüne bind + seçenekler; (b) Docker `local` birim sürücüsü `o=bind,nodev,nosuid` (compose değişir); (c) ayrı bölüm (K2 alternatifi) | **(a)** — security Ş2'nin satırı. Bayrak host bağlamasında durur, Docker'ın içeri bağladığı `/models` devralır; kod ve compose değişmez. mount(8) (util-linux ≥ 2.27): `bind` ile birlikte verilen seçenekler ek remount ile uygulanır; sahada S4d `findmnt -no OPTIONS` ve S5 konteyner içi `/proc/mounts` ile ölçülür. (b) host tarafını korumaz ve `gpu_compose.py` (platform-engineer) değişir; (c) payları sabitler. `/data` (docker alanı) için `nodev,nosuid` yok, `noexec` asla (yönetici kararı YK3). |
| Tutarlı kopya | `cp -a`; `rsync -aHAX --numeric-ids -x` | **rsync**: ön kopya çalışırken, son fark pencerede `--delete`; `-x` overlay bağlamalarına girmez; `--checksum` kuru koşusu doğrulama (security: bayraklar overlay xattr ve whiteout'u taşır). |
| Bölümleme / biçim | `parted`, `fdisk`, bölümsüz `mkfs` | **`parted` GPT tek bölüm + `mkfs.ext4 -m 1`**. Aygıt adı yerine seri numarası denetimi (security DÜŞÜK; S0 seri + `by-id` kaydı). |
| `daemon.json` düzenleme | elle; `jq`; `python3` | **`python3` json**; doğrulama `dockerd --validate --config-file`. |
| Yapıştırılan bloğun yarıda durması | satır başına koruma; `( set -eu; … )` alt kabuk; betik dosyası | **alt kabuk** (bash yeteneği; ölçüm yukarıda). Sunucuya betik dosyası kopyalanmaz (tek seferlik iş). |
| Tekrarın önlenmesi (K3, TN1) | yalnızca belge; preflight satırı; yeni betik | **preflight'a iki satır**: `[[ / -ef "$MODELS_DIR" ]]` (bash: aynı aygıt + aynı düğüm; sembolik bağı izler) ve `stat -c %u /` = 0. Test deseni `backend/tests/test_docker_firewall.py` (sahte komutlar PATH başında, gerçek `infra/.env*` okunmaz). Yeni yardımcı yok. |
| Bağlama değişmezi testi (TN2) | `test_compose_hardening.py`'ye ekleme; yeni dosya | **yeni dosya `backend/tests/test_gpu_models_dir.py`**, preflight testiyle birlikte (aynı koruma: konteyner yalnızca model klasörünü görür); test-engineer'ın mevcut dosyasına dokunulmaz. |
| Kendi kodumuz (§6 madde 0) | `make gpu-down/up/models-up/ps/smoke/check`, `make firewall-status`, `make gpu-firewall`, `make gpu-preflight`, `make gpu-bundle` | Runbook bunları kullanır; yeni make hedefi yazılmaz. |

### Etki haritası (§10)

| Ad / yüzey | Değişiklik | Tüketiciler | Sonuç |
|---|---|---|---|
| `/data/models` yolu | yol aynı; altındaki dosya sistemi ve bağlama seçenekleri değişir (`nodev,nosuid,noexec`) | `gpu_compose.py:45,66`, `compose.gpu.models.yml`, `fetch-models.sh:10`, `gpu/preflight.sh:8`, `Makefile:470,481,499`, `host/preflight.sh:82`, docs/15, docs/08; yorum: `compose.gpu.yml:11`, `models.toml:54` | **değişmez, çünkü** yol, sahip (yzgpu) ve içerik aynı. `fetch-models.sh` dosyayı yazar, çalıştırmaz; venv'i `~/.cache/hisar-hf-venv`'de (noexec dışı). vLLM `/models`'tan dosya çalıştırmaz (security (2)); sahada S5 `gpu-smoke` ölçer, düşerse S5-N. Arama: `git grep -n "/data/models" -- infra backend docs ':!docs/planlar' ':!docs/denetim'` |
| Docker / containerd veri dizini, fstab, drop-in'ler, `/` sahibi (sunucu ayarı) | runbook | depoda yok (arama yukarıda) | **değişmez**; `infra/host/preflight.sh:27` uygulama sunucusunda koşar |
| `infra/gpu/preflight.sh` | Disk bölümünde iki denetim (HATA / ok satırları; ekleme) + `:62` HATA ipucu metni (bağlama noktasına `chown` önermez) | `make gpu-preflight` (`Makefile:454`), `make gpu-report` (`:479`), docs/15:185-194 | çıktı insan içindir, ayrıştırılmaz → Makefile değişmez; docs/15 Disk tablosu satırı adım 3. Bugünkü sunucuda iki yeni HATA (amaç), yeni düzende iki `ok`. Arama: `git grep -n "preflight.sh\|gpu-preflight" -- infra backend docs .github ':!docs/planlar' ':!docs/denetim'` |
| `backend/tests/test_gpu_models_dir.py` | yeni | — | yok (yalnızca ekleme) |
| `infra/compose.gpu.models.yml` | değişmez; TN2 testinin girdisi | üretici `gpu_compose.py` (platform-engineer) | değişmez; test yalnızca okur |
| docs/15 Adım 1, Adım 2 notu, Disk tablosu, §9 | metin | — | devops, adım 3 |

Saklanan veri, dış yüzey, sözleşme, şema, kural kapsamı: yok.

### Tasarım

**Hedef düzen:**

```text
sdb (1 TB, GPT; S0'daki seri numarasıyla)
└─ sdb1  ext4  LABEL=hisar-data  → /data   root:root 755
   │   fstab: UUID=… /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2
   │   fstab: /data/models /data/models none bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0
   ├─ models/      yzgpu:yzgpu 755   ← konteynerlere yalnızca bu (/data/models:/models[:ro]); nodev,nosuid,noexec
   ├─ docker/      root 710          ← daemon.json "data-root"
   ├─ containerd/  root 711          ← yalnızca D2 (config.toml root)
   └─ lost+found   root 700
/etc/systemd/system/docker.service.d/gd-data.conf:      [Unit] RequiresMountsFor=/data /data/models
/etc/systemd/system/containerd.service.d/gd-data.conf:  [Unit] RequiresMountsFor=/data        (yalnızca D2)
/  root:root 755   (Ş1; geri dönüşte de geri alınmaz)
```

Docker'ın drop-in'i `/data/models`'ı da ister: bind satırı açılışta gelmezse konteynerler kipsiz klasörü görmez,
Docker açılmaz (kapalı hata; port açılmaz, `make gpu-check` görür). Kök dosya sistemindeki eski `/data/models`
klasörü `/data` bağlamasının altında gizli kalır (S6'da geçici bind ile bakılır).

**Yama değildir, çünkü** kurulum belgesinin tarif ettiği ikinci disk yolu, Docker'ın resmî `data-root` ayarı,
systemd'nin `RequiresMountsFor` sıralaması ve util-linux'un bind seçenekleri kullanılıyor; kodda geçici çözüm yok.

**Q4'e devredilen (TN3; bu işin kapsamı değil, sunucu kaydına da satır olarak yazılır):** `--trust-remote-code`
açılmadan önce (1) GD bitmiş ve kabul 2 sağlanmış olmalı; (2) vLLM konteynerlerinin dışarı çıkışı kısıtlanmalı
(bugün varsayılan köprü ağında, çıkış kısıtsız; güvenlik duvarı yalnız gelen trafiği kesiyor); (3) konteynerlerde
`cap_drop` ve `no-new-privileges` (`model-tools` dahil). `noexec` Python `import`'una karşı koruma değildir, Q4 riskini
azaltmaz (security (2)). Güvenlik danışma kaydı Q4 veto incelemesine girdidir.

### Adımlar (adım başı commit)

**Adım 0 — S0 salt okuma (TL).** Kapı istemez, hiçbir şeyi değiştirmez (yalnızca `~/gd-s0.txt` yazar); çıktısı
runbook dallarını (F1/F2, D1/D2, R1/R2) seçer — yönetici kararı, ADR-102 madde 2 A: planın listelediği eşdeğer
seçenek. Planda öngörülmeyen bulgu (sdb boş değil, `/data`'da başka veri, başka projenin konteyneri, `data-root` zaten
ayarlı, `/` ile `/data/models` farklı düğüm) → dur, yeni plan sürümü. **Ş4 değerlendirmesi:** yönetici satırları
okur, şüphede security'ye danışır. Anomali → pencere ertelenir; SSH host anahtarları, yzgpu anahtarları,
`VLLM_API_KEY` ve bulunan belirteçlerin döndürülmesi ve olay kaydı TL'ye gider (yönetici kararı YK4).

**Adım 1 — security danışması: tamamlandı** (`docs/denetim/2026-12-05-guvenlik-danisma-gd.md`, veto yok). Sürüm 1'in
(a) sorusu ve denetmen bulgu 1'in eklediği iki konu (`/` yzgpu sahipliği; `model-tools`'un host köküne root olarak
yazabilmesi) kayıtta yanıtlı. Sır döndürme yok, Ş4 temizse (YK4). Ş1–Ş4 runbook'ta (§ Şart → madde).

**Adım 2 — Runbook S1–S5 (TL, sunucu).** Commit yok; çıktılar (`~/gd-s0.txt`, `~/gd.log`) TL'den yöneticiye;
yönetici `docs/denetim/<tarih>-gd-sunucu-kaydi.md`'yi yazar: S5'te kabul 1–5 ve 8 satır satır, Q4'e devredilen
satırı; S6'dan sonra aynı kayda kabul 6 (bulgu 4).

**Adım 3 — devops.** Dosyalar:
- `infra/gpu/preflight.sh` Disk bölümü:
  - `[[ "$(stat -c %u /)" == 0 ]] && ok "/ sahibi root" || fail "/ sahibi root değil: root olmayan kullanıcı üst dizinleri değiştirebilir (sudo chown root:root /; docs/15 › Adım 1)"` (TN1, YK1; bölümün başında, `MODELS_DIR`'den bağımsız);
  - `if [[ -d "$MODELS_DIR" ]]` dalında: `[[ / -ef "$MODELS_DIR" ]] && fail "$MODELS_DIR kök dosya sisteminin kendisi: konteynerler bütün diski görür (docs/15 › Adım 1)" || ok "$MODELS_DIR kök dosya sisteminden ayrı"` (K3; `ok` satırı denetmen önerisi);
  - `:62` HATA ipucu: `sudo chown \$USER $MODELS_DIR` yerine "bağlama noktasına değil, klasöre: docs/15 › Adım 1" (bugünkü hatayı üreten öneri; K3 kapsamı).
- `backend/tests/test_gpu_models_dir.py` (yeni; dizin test-engineer'ın, testi değişikliği yapan devops yazar,
  team-workflow › Testi kim yazar; danışılan test-engineer, desen değişmez).
- `docs/15-gpu-kurulum.md`: Adım 1 — ayrı disk varsa `/data`'ya bağlama yolu standart; `chown` yalnızca `models/` alt
  klasörüne (`sudo install -d -o "$USER" -m 755 /data/models`), hiçbir zaman bağlama noktasına ya da `/`'ye; model
  klasörü bind satırı (`nodev,nosuid,noexec`); tek disk yolunda "klasör oluştur, kök birimi `/data/models`'a bağlama"
  uyarısı ve `findmnt -T /data/models` + `stat -c %U:%G /` denetimi. Adım 2 sonrası Docker `data-root` + drop-in notu.
  Disk tablosu (`:194`) satırına iki yeni denetim; §9 sorun giderme: iki yeni HATA → çözüm.
- **Test (§9, birim), `test_gpu_models_dir.py`:**
  - *Preflight (bulgu 5):* betik `tmp_path/infra/gpu/preflight.sh`'ye kopyalanır ve oradan koşulur (betiğin `cd ..`'su
    `tmp_path/infra`'ya gider; gerçek `infra/.env.gpu` hiç okunmaz). Sahte `nvidia-smi`, `docker`, `curl`, `lsblk`,
    `ss`, `systemctl`, `timedatectl`, `stat` (`-c %u /` → `$ROOT_UID`, varsayılan 0) PATH başında; ağ çağrısı yok.
    Durumlar: `MODELS_DIR=/` → kök HATA satırı **var**; `MODELS_DIR=<tmp_path>/link` (`link → /` sembolik bağı;
    dizgi karşılaştırması burada düşer) → **var**; `MODELS_DIR=<tmp_path>/models` (gerçek klasör) → **yok** ve `ok`
    satırı **var**; `ROOT_UID=1000` → `/` sahibi HATA satırı **var**; `ROOT_UID=0` → **yok** ve `ok` **var**.
    **Ölçüt satırın varlığı / yokluğudur, çıkış kodu değil** (sahte ortamda başka HATA'lar da 1 verir). Kırmızı örnek
    (commit iletisinde): `-ef` → `==` yapılınca bağ durumu düşer; `stat` satırı kaldırılınca `ROOT_UID=1000` düşer.
  - *Bağlama değişmezi (TN2, YK2):* `compose.gpu.models.yml`'de `vllm-*` servislerinin `volumes`'u tam olarak
    `["/data/models:/models:ro"]`, `model-tools`'unki tam olarak `["/data/models:/models"]`, öteki servislerde
    bağlama yok; hiçbir bağlamanın kaynağı `/`, `/var…`, `docker.sock` ya da `containerd` değil. Kırmızı örnek:
    bir `vllm-*` bağlaması `/:/models:ro` yapılınca düşer.
  - Hedefli: `cd backend && uv run --frozen pytest -q tests/test_gpu_models_dir.py tests/test_compose_hardening.py
    tests/test_gpu_targets.py`, `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`,
    `bash -n ../infra/gpu/preflight.sh`.
- **Belge:** docs/15 aynı commit'te. docs/08 değişmez (`/data/models` "ayrı bölümde" artık doğru).
- Commit iletisi `Denetim:` satırıyla.

**Adım 3b — sunucuda yeni ön kontrol (TL; denetmen önerisi).** Adım 3 commit'inden sonra yerelde `make gpu-bundle`,
paket sunucuya; sunucuda bir kez `make gpu-preflight`: Disk bölümünde iki yeni `ok` satırı. Sonuç sunucu kaydına.

**Adım 4 — Runbook S6 (TL, sunucu).** Eski kopyaların silinmesi: S5 kaydından en erken bir gün sonra ve TL'nin o gün
ayrıca yazılı onayıyla. Commit yok; kabul 6 sunucu kaydına eklenir.

### Runbook (TL koşar; GPU sunucusu `yzgpu@172.16.225.20`, `~/hisar`)

Kural: her blok tek tek, bütün hâlinde yapıştırılır; çıktı yöneticiye verilir; "Bak" tutmazsa durulur. Değiştiren
bloklar `( set -eu; … )` alt kabuğudur: ilk hatada blok kendiliğinden durur, kabuk açık kalır. Her S4 bloğu
`source ~/gd-geri.txt; : "${STAMP:?}"` ile başlar (S1'de yazılan işlem damgası yoksa blok hiçbir şey yapmadan durur).
Sır ve dosya içeriği basılmaz (`.env.gpu`, anahtar, belirteç). Çıktılar `~/gd.log`'a da yazılır.

#### S0 — Salt okuma (tek blok; hiçbir şeyi değiştirmez, çıktı `~/gd-s0.txt`)

```bash
sudo -v && { date -Is; hostname; id -un; set -x
# --- Disk ve bağlamalar
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS,MODEL,SERIAL
ls -l /dev/disk/by-id/ | grep -E '/sdb$' || echo "sdb by-id kaydı yok"
sudo blkid /dev/sdb; echo "blkid çıkış: $?"
sudo wipefs -n /dev/sdb; echo "wipefs çıkış: $?"
sudo pvs
grep -v '^#' /etc/fstab
systemctl list-units --type=mount --all --no-pager | grep -E 'data|models' || echo "mount birimi yok"
findmnt -o TARGET,SOURCE,FSROOT,FSTYPE,OPTIONS /data/models
findmnt -o TARGET,SOURCE,FSROOT /data || echo "/data ayrı bağlı değil"
ls -la /data
sudo ls -la /data/models/data/models 2>&1 | head -20
mount --version
# --- Ş1: kök dizinin sahibi (aynı düğüm numarası = aynı dizin)
stat -c '%U:%G %a %i %n' / /data /data/models
# --- Modeller
for d in /*/; do if [[ -f "$d/config.json" ]]; then echo "MODEL: $d"; fi; done
ls -la /MANIFEST.tsv; cat /MANIFEST.tsv
# --- Docker ve containerd (daemon.json'dan yalnızca anahtar adları)
docker info --format 'root={{.DockerRootDir}} driver={{.Driver}} status={{json .DriverStatus}}'
docker version --format 'server={{.Server.Version}}'
sudo python3 -c 'import json; d = json.load(open("/etc/docker/daemon.json")); print("daemon.json anahtarları:", sorted(d), "| data-root:", d.get("data-root", "YOK"))'
ls -la /etc/containerd/
sudo grep -nE '^\s*(root|state)\s*=' /etc/containerd/config.toml || echo "containerd root varsayılan"
sudo du -sh /var/lib/docker /var/lib/containerd ~/.cache/huggingface ~/.cache/hisar-hf-venv 2>&1
docker ps -a --format '{{.Names}}\t{{.Status}}\t{{.Image}}'
docker volume ls
docker image ls --format '{{.Repository}}:{{.Tag}} {{.Size}}' | sort
# --- Çekirdek, güvenlik duvarı, yer
uname -r; ls -1 /boot/vmlinuz-*
systemctl is-enabled hisar-docker-firewall.service
df -h / ; free -g
# --- Ş4: bütünlük ve belirteç envanteri (yalnızca ad, sayı ve yol; içerik basılmaz)
ls -la /
sudo find / -xdev -maxdepth 1 ! -user root -printf '%u %p\n'
echo "-- dpkg: yapılandırma dışı dosyalar (BOŞ olmalı):"
sudo dpkg --verify 2>&1 | awk '/ c \//{c = c $0 "\n"; next} {print} END {printf "-- dpkg: yapılandırma dosyaları (gözle):\n%s", c}'
sudo ls -la /etc/sudoers.d /etc/cron.d /var/spool/cron/crontabs /root/.ssh
wc -l ~yzgpu/.ssh/authorized_keys
systemctl list-unit-files --state=enabled --no-pager
ls -la ~/.cache/huggingface/token ~/.cache/huggingface/stored_tokens ~/.git-credentials ~/.config/gh ~/.docker/config.json 2>&1
set +x; } 2>&1 | tee ~/gd-s0.txt
```

Bak ve dal seç:
- **Disk:** `blkid` ve `wipefs` boş çıktı (blkid çıkış 2), `pvs`'de `sdb` yok, `lsblk`'te `sdb` bölümsüz → S1'e
  geçilebilir; değilse **dur** (yeni plan sürümü). `sdb`'nin `SERIAL` değeri (boşsa boş) ve `by-id` satırı kayda
  yazılır; S1 bu seriyi ister.
- **Modeller:** `MODEL:` satırları = altı klasör (models.toml). Fazlası varsa hepsi taşınır ("modellerin tamamı"),
  listesi kayda.
- **Bağlama:** `findmnt /data/models` FSROOT `/` ve SOURCE kök birim → tanı doğrulanır. fstab'da `/data/models` satırı
  varsa ya da hiçbir kayıt yoksa (elle bağlama) **dal F1**; `data-models.mount` gibi bir mount birimi varsa **dal F2**
  (birim adı kayda).
- **Ş1:** `stat` satırlarında `/` ile `/data/models` **aynı düğüm numarası** (beklenen `2`) ve sahibi `yzgpu` →
  beklenen; S4b-2 düzeltir. İzin değeri kayda. `/` zaten `root:root` ise ya da düğümler farklıysa → dur (tanı
  farklı; yeni sürüm). `mount --version` util-linux ≥ 2.27 olmalı (Ubuntu 24.04: 2.39).
- **Docker:** `driver=overlay2` → **dal D1**. `driver=overlayfs` ya da `DriverStatus`'ta
  `io.containerd.snapshotter.v1` → **dal D2**. `data-root: YOK` olmalı; containerd'de etkin `root =` satırı olmamalı.
  Varsa dur. D2'de `/etc/containerd/config.toml` var olmalı (yoksa dur).
- **R:** `uname -r` en yeni `/boot/vmlinuz-*` ile aynıysa S5'te yeniden başlatma denemesi yapılır (**dal R1**);
  değilse yapılmaz (**dal R2**; yeni çekirdek NVIDIA modülünü bozabilir, docs/08) ve kabul 5 `findmnt --verify` ile.
- `docker ps -a`'da `hisar-gpu-` dışı konteyner varsa dur (TL kararı).
- **Ş4 (temiz olmalı; değilse dur, pencere ertelenir, YK4):** `find` çıktısında yalnızca `yzgpu /` (Ş1 bulgusu),
  model klasörleri ve `/MANIFEST.tsv`; dpkg "yapılandırma dışı" bölümü **boş**; yapılandırma satırlarının her biri
  bilinen bir değişiklik (yönetici okur, şüphede security); `sudoers.d`, `cron.d`, `crontabs`, `/root/.ssh`'de
  bilinmeyen giriş yok; `authorized_keys` satır sayısı beklenen sayı (TL bilir); etkin birimlerde bilinmeyen yok.
  Belirteç satırları yalnızca envanter: bulunanlar kayda yazılır, döndürme gerekmez (security (1)).

#### S1 — Diski hazırla (kesinti yok; **geri alınamaz: TL açık onayı**)

`SERIAL_S0` satırına S0'daki `sdb` seri değerini yazın (boşsa tırnakları boş bırakın):

```bash
( set -eu; sudo -v
SERIAL_S0=""
STAMP=$(date +%Y%m%d-%H%M); echo "STAMP=$STAMP" > ~/gd-geri.txt; cat ~/gd-geri.txt
SIZE=$(lsblk -bdno SIZE /dev/sdb); SERIAL=$(lsblk -dno SERIAL /dev/sdb); echo "sdb bayt: $SIZE seri: '$SERIAL'"
if [[ "$SERIAL" == "$SERIAL_S0" && "$SIZE" -gt 900000000000 && -z "$(sudo wipefs -n /dev/sdb)" \
      && -z "$(lsblk -no NAME /dev/sdb | tail -n +2)" ]] && ! sudo pvs --noheadings 2>/dev/null | grep -q sdb; then
  sudo parted -s /dev/sdb mklabel gpt mkpart hisar-data ext4 1MiB 100%
  sudo partprobe /dev/sdb; sleep 2
  sudo mkfs.ext4 -L hisar-data -m 1 /dev/sdb1
else echo "DUR: sdb seri / boyut / boşluk denetimi tutmadı"; fi ) 2>&1 | tee -a ~/gd.log
```

Yalnızca yukarıdaki blok `DUR` yazmadıysa ve `mkfs` "Writing superblocks … done" ile bittiyse:

```bash
( set -eu; sudo -v
sudo mkdir -p /mnt/gd-yeni && sudo mount /dev/sdb1 /mnt/gd-yeni
sudo install -d -o yzgpu -g yzgpu -m 755 /mnt/gd-yeni/models
sudo blkid /dev/sdb1; df -h /mnt/gd-yeni
stat -c '%U:%G %a %n' /mnt/gd-yeni /mnt/gd-yeni/models ) 2>&1 | tee -a ~/gd.log
```

Bak: `blkid` `LABEL="hisar-data" TYPE="ext4"` ve bir UUID; `df` ~1 T boş; `root:root 755 /mnt/gd-yeni`,
`yzgpu:yzgpu 755 /mnt/gd-yeni/models`. Sunucu S4'ten önce yeniden başlarsa önce `sudo mount /dev/sdb1 /mnt/gd-yeni`.
**Geri dönüş:** `sudo umount /mnt/gd-yeni` (canlı sisteme dokunulmadı; disk yeniden boşaltılabilir:
`sudo wipefs -a /dev/sdb1 /dev/sdb`).

#### S2 — Ön kopya (kesinti yok; tercihen yoğun olmayan saatte)

**S2-modeller:**

```bash
{ cd ~; MODELS=$(for d in /*/; do if [[ -f "$d/config.json" ]]; then echo "${d%/}"; fi; done); echo "$MODELS"
sudo rsync -aHAX --numeric-ids --info=progress2 $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/; echo "rsync çıkış: $?"
echo "-- içerik özeti kuru koşusu (BOŞ olmalı):"
sudo rsync -aHAXn --checksum --itemize-changes $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/
du -sh /mnt/gd-yeni/models/*; } 2>&1 | tee -a ~/gd.log
```

**S2-D1 (Docker; her iki dalda):**

```bash
{ sudo rsync -aHAX --numeric-ids --sparse -x --info=progress2 /var/lib/docker/ /mnt/gd-yeni/docker/
echo "rsync çıkış: $?"; } 2>&1 | tee -a ~/gd.log
```

**S2-D2 (yalnızca D2; S2-D1'den sonra):**

```bash
{ sudo rsync -aHAX --numeric-ids --sparse -x --info=progress2 /var/lib/containerd/ /mnt/gd-yeni/containerd/
echo "rsync çıkış: $?"; } 2>&1 | tee -a ~/gd.log
```

Bak: model klasörlerinin boyutu S0'daki `du` ile aynı; özet kuru koşusu boş; rsync çıkışı 0 (Docker / containerd
kopyasında çalışırken kaybolan dosya için 24 da olağan — son fark pencerede). **Geri dönüş:** gerekmez.

#### S3 — Pencere öncesi duyuru ve hazırlık

- Uygulama tarafında kullanıcılara pencere duyurusu (yapay zekâ özellikleri 60 dk kapalı).
- S0'ın Ş4 bölümü temiz değerlendirildi (yönetici kaydı); değilse pencere açılmaz (YK4).
- Uygulama sunucusunda bir terminal açık: `cd ~/hisar/infra`.

#### S4 — Bakım penceresi (kesinti başlar)

**4a. GPU servislerini durdur**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; echo "STAMP=$STAMP"; cd ~/hisar/infra
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml ps --format '{{.Service}}' | tee ~/gd-servisler.txt
docker image ls -q | sort -u | wc -l | tee ~/gd-imaj-sayisi.txt
docker volume ls -q | sort | tee ~/gd-birimler.txt
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml down     # -v YOK: alloydata kalır
docker ps --format '{{.Names}}' | grep . && echo "DUR: konteyner kaldı" || echo "konteyner yok" ) 2>&1 | tee -a ~/gd.log
```

Bak: son satır "konteyner yok".

**4b-1. Son model farkı ve fstab yedeği (her iki F dalı)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
MODELS=$(for d in /*/; do if [[ -f "$d/config.json" ]]; then echo "${d%/}"; fi; done); echo "$MODELS"
sudo rsync -aHAX --numeric-ids --delete $MODELS /MANIFEST.tsv /mnt/gd-yeni/models/
sudo cp -a /etc/fstab /etc/fstab.gd-$STAMP
# F1'de /data/models satırını yorum yapar; F2'de ve elle bağlamada değişiklik yapmaz
sudo sed -i -E 's|^([^#][^[:space:]]*[[:space:]]+/data/models[[:space:]].*)$|# GD-'"$STAMP"' kaldırıldı: \1|' /etc/fstab
grep -n 'data/models' /etc/fstab || echo "fstab'da /data/models satırı yok" ) 2>&1 | tee -a ~/gd.log
```

**4b-F1. Eski bağlamayı kaldır (dal F1: fstab satırı ya da elle bağlama)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
sudo umount /data/models && echo "eski bağlama kalktı" ) 2>&1 | tee -a ~/gd.log
```

**4b-F2. Eski bağlamayı kaldır (dal F2: mount birimi; `BIRIM`'e S0'daki adı yazın)** — birim `umount`'tan önce
kapatılır, yoksa yeniden bağlayabilir (security DÜŞÜK); `disable --now` bağlamayı kendisi kaldırır:

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
BIRIM="data-models.mount"
sudo systemctl disable --now "$BIRIM"
if findmnt /data/models >/dev/null; then echo "DUR: /data/models hâlâ bağlı"; exit 1; fi
echo "eski bağlama kalktı" ) 2>&1 | tee -a ~/gd.log
```

Bak (F1/F2): "eski bağlama kalktı". `target is busy` → bütün kabuklarda `cd ~`, `docker ps` boş; yine olmazsa dur,
geri dön.

**4b-2. Kök dizinin sahibini düzelt (Ş1) ve yeni fstab satırları (Ş2)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
if findmnt /data/models >/dev/null; then echo "DUR: /data/models hâlâ bağlı (önce 4b-F1 / 4b-F2)"; exit 1; fi
stat -c 'önce: %U:%G %a %i %n' /
sudo chown root:root / && sudo chmod 755 /
stat -c 'sonra: %U:%G %a %i %n' /
UUID=$(sudo blkid -s UUID -o value /dev/sdb1); [[ -n "$UUID" ]]; echo "UUID=$UUID"
printf '%s\n' "UUID=$UUID /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2" \
  "/data/models /data/models none bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0" \
  | sudo tee -a /etc/fstab
sudo findmnt --verify --verbose 2>&1 | tail -8 ) 2>&1 | tee -a ~/gd.log
```

Bak: `sonra: root:root 755 2 /`; `findmnt --verify` "0 parse errors, 0 errors". Ş1 düzeltmesi geri dönüşte geri
alınmaz (security Ş1).

**4c-D1. Docker'ı durdur, son farkı al (her iki dalda)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v
sudo systemctl stop docker.socket docker.service
sudo rsync -aHAX --numeric-ids --sparse -x --delete /var/lib/docker/ /mnt/gd-yeni/docker/
echo "docker son fark tamam" ) 2>&1 | tee -a ~/gd.log
```

**4c-D2. containerd'yi durdur, son farkı al (yalnızca D2; 4c-D1'den sonra)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v
sudo systemctl stop containerd
sudo rsync -aHAX --numeric-ids --sparse -x --delete /var/lib/containerd/ /mnt/gd-yeni/containerd/
echo "containerd son fark tamam" ) 2>&1 | tee -a ~/gd.log
```

**4d-1. `/data`'yı bağla, Docker'ı yeni dizine yönlendir (her iki dalda)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~
sudo umount /mnt/gd-yeni && sudo systemctl daemon-reload && sudo mount /data && sudo mount /data/models
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS /data /data/models
ls -la /data /data/models
sudo cp -a /etc/docker/daemon.json /etc/docker/daemon.json.gd-$STAMP
sudo python3 - <<'PY'
import json, pathlib
p = pathlib.Path("/etc/docker/daemon.json")
d = json.loads(p.read_text()) if p.exists() else {}
d["data-root"] = "/data/docker"
p.write_text(json.dumps(d, indent=2) + "\n")
print("daemon.json anahtarları:", sorted(d))
PY
sudo dockerd --validate --config-file /etc/docker/daemon.json
sudo mkdir -p /etc/systemd/system/docker.service.d
printf '[Unit]\nRequiresMountsFor=/data /data/models\n' | sudo tee /etc/systemd/system/docker.service.d/gd-data.conf
[[ ! -e /var/lib/docker.gd-eski ]] || { echo "DUR: /var/lib/docker.gd-eski zaten var"; exit 1; }
sudo mv /var/lib/docker /var/lib/docker.gd-eski
echo "4d-1 tamam" ) 2>&1 | tee -a ~/gd.log
```

Bak: `/data` kaynağı `/dev/sdb1`; `/data/models` seçeneklerinde `nodev`, `nosuid`, `noexec`; `/data/models` altı
model + `MANIFEST.tsv`, sahibi yzgpu; "configuration OK"; "4d-1 tamam".

**4d-D2. containerd kökü ve sırası (yalnızca D2; 4d-1'den sonra)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v
sudo cp -a /etc/containerd/config.toml /etc/containerd/config.toml.gd-$STAMP
sudo sed -i '1i root = "/data/containerd"' /etc/containerd/config.toml
sudo containerd config dump | grep -E '^root'
sudo mkdir -p /etc/systemd/system/containerd.service.d
printf '[Unit]\nRequiresMountsFor=/data\n' | sudo tee /etc/systemd/system/containerd.service.d/gd-data.conf
[[ ! -e /var/lib/containerd.gd-eski ]] || { echo "DUR: /var/lib/containerd.gd-eski zaten var"; exit 1; }
sudo mv /var/lib/containerd /var/lib/containerd.gd-eski
echo "4d-D2 tamam" ) 2>&1 | tee -a ~/gd.log
```

Bak: `root = "/data/containerd"`; "4d-D2 tamam".

**4d-2. Docker'ı başlat ve say (her iki dalda)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v
sudo systemctl daemon-reload
sudo systemctl start containerd docker
systemctl show -p RequiresMountsFor docker containerd
docker info --format 'root={{.DockerRootDir}} driver={{.Driver}}'
echo "imaj: $(docker image ls -q | sort -u | wc -l) / önce: $(cat ~/gd-imaj-sayisi.txt)"
docker volume ls -q | sort | diff - ~/gd-birimler.txt && echo "birimler aynı"
docker ps --format '{{.Names}}' | grep . && echo "DİKKAT: konteyner açık" || echo "konteyner yok (port açık değil)" ) 2>&1 | tee -a ~/gd.log
```

Bak: `docker` için `RequiresMountsFor=/data /data/models` (D2'de `containerd` için `/data`); `root=/data/docker`;
imaj sayısı 4a ile aynı; "birimler aynı"; "konteyner yok".

**4e-1. Güvenlik duvarı — servisler açılmadan önce (Ş3, bulgu 8)**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~/hisar/infra
make firewall-status
sudo iptables -C DOCKER-USER -j HISAR-FW && echo "DOCKER-USER → HISAR-FW atlaması var" || echo "ATLAMA YOK" ) 2>&1 | tee -a ~/gd.log
```

Bak: `HISAR-FW` kuralları listelendi ve "atlaması var". "zinciri yok" ya da "ATLAMA YOK" ise önce
`( cd ~/hisar/infra && make gpu-firewall ) 2>&1 | tee -a ~/gd.log`, sonra 4e-1 yeniden; ancak ikisi de tutunca 4e-2.

**4e-2. Servisleri aç**

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; cd ~/hisar/infra
make gpu-up ) 2>&1 | tee -a ~/gd.log
```

Model yüklemesi 5–10 dk sürer (`start_period` 600 s).

#### S5 — Doğrulama (kabul 1–5 ve 8)

```bash
{ cd ~/hisar/infra
findmnt -o TARGET,SOURCE,FSROOT,OPTIONS /data /data/models          # kabul 1: /dev/sdb1; nodev,nosuid,noexec
[[ / -ef /data/models ]] && echo "HATA: kök hâlâ /data/models" || echo "OK: /data/models kök değil"
stat -c '%U:%G %a %n' / /data /data/models                          # kabul 8: / root:root 755
for s in $(docker compose --env-file .env.gpu -f compose.gpu.models.yml ps --format '{{.Service}}'); do   # kabul 2
  docker compose --env-file .env.gpu -f compose.gpu.models.yml exec -T "$s" sh -c \
    'printf "%s: " "'"$s"'"; ls /models | tr "\n" " "; test -e /models/etc && echo HATA || echo OK
     while read -r a b c d r; do [ "$b" = /models ] && echo "  /models seçenekleri: $d"; done < /proc/mounts'
done
systemctl show -p RequiresMountsFor docker containerd               # kabul 5 (sıra)
docker info --format 'root={{.DockerRootDir}}'                      # kabul 3
make gpu-ps                                                          # kabul 4: hepsi healthy
make gpu-smoke
make firewall-status
make gpu-preflight 2>&1 | sed -n '/== Disk/,/== Ağ/p'
df -h / /data                                                        # bilgi; kabul 6 S6 sonrası
sudo findmnt --verify; } 2>&1 | tee -a ~/gd.log                      # kabul 5 (R2)
```

Bak: her servis satırında `OK` ve `/models seçenekleri` içinde `ro`, `nosuid`, `nodev`, `noexec`; `root:root 755 /`.
Uygulama sunucusunda: `cd ~/hisar/infra && make gpu-check` (hepsi `SAĞLIKLI`).

**S5-N (yalnızca bir model servisi `/models`'tan dosya çalıştıramadığı için düşerse; log: `Permission denied`,
`failed to map segment from shared object`).** `noexec` kaldırılır, `nodev,nosuid` kalır (Ş2'nin zorunlu kısmı;
`noexec` security'nin "önerilir" maddesi). Bağlama söküp takılmaz (Docker bu bağlamayı ister), yerinde değiştirilir:

```bash
( set -eu; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~/hisar/infra
make gpu-down
sudo sed -i -E 's|^(/data/models /data/models none bind,nodev,nosuid),noexec,|\1,|' /etc/fstab
sudo mount -o remount,bind,nodev,nosuid,exec /data/models
findmnt -no OPTIONS /data/models; grep -n '^/data/models' /etc/fstab
make gpu-models-up ) 2>&1 | tee -a ~/gd.log
```

Sonra S5 yeniden; olay sunucu kaydına ve security'ye.

**R1 (çekirdek değişmeyecekse) — yeniden başlatma denemesi (kabul 5):** `sudo reboot`; dönünce:

```bash
{ cd ~/hisar/infra
findmnt -o TARGET,SOURCE,OPTIONS /data /data/models
stat -c '%U:%G %a %n' /
systemctl show -p RequiresMountsFor docker containerd
docker info --format '{{.DockerRootDir}}'
make firewall-status
sudo iptables -C DOCKER-USER -j HISAR-FW && echo "atlama var" || echo "ATLAMA YOK"
make gpu-ps; } 2>&1 | tee -a ~/gd.log
```

Bak: güvenlik duvarı açılışta `hisar-docker-firewall.service` ile gelmiş olmalı (Ş3; yoksa `make gpu-firewall` ve
yöneticiye bildir); servisler `unless-stopped` ile gelir. Uygulama sunucusundan `make gpu-check`.

Pencere biter. Yönetici sunucu kaydını yazar (kabul 1–5, 8; Q4'e devredilen satırı).

**Geri dönüş (S4–S5'te bir şey tutmazsa; eski kopyalar yerinde):**

```bash
( set -u; source ~/gd-geri.txt; : "${STAMP:?}"; sudo -v; cd ~/hisar/infra
G_OK=1
docker compose --env-file .env.gpu -f compose.gpu.yml -f compose.gpu.models.yml down
sudo systemctl stop docker.socket docker.service containerd
sudo cp -a /etc/fstab.gd-$STAMP /etc/fstab
if [[ -f /etc/docker/daemon.json.gd-$STAMP ]]; then sudo cp -a /etc/docker/daemon.json.gd-$STAMP /etc/docker/daemon.json; fi
if [[ -f /etc/containerd/config.toml.gd-$STAMP ]]; then sudo cp -a /etc/containerd/config.toml.gd-$STAMP /etc/containerd/config.toml; fi
sudo rm -f /etc/systemd/system/docker.service.d/gd-data.conf /etc/systemd/system/containerd.service.d/gd-data.conf
for p in docker containerd; do
  if [[ -d /var/lib/$p.gd-eski ]]; then
    if [[ -e /var/lib/$p ]]; then echo "DUR: /var/lib/$p var; geri taşınmadı (içine taşınırdı)"; G_OK=0
    else sudo mv /var/lib/$p.gd-eski /var/lib/$p && echo "/var/lib/$p geri geldi"; fi
  fi
done
sudo umount /data/models 2>/dev/null; sudo umount /data 2>/dev/null
sudo systemctl daemon-reload && sudo mount -a
findmnt -o TARGET,SOURCE,FSROOT /data/models                        # bugünkü hâl (güvenlik açığı geri gelir)
stat -c '%U:%G %a %n' /                                             # root:root 755 kalır (Ş1 geri alınmaz)
if [[ $G_OK == 1 ]]; then sudo systemctl start containerd docker && echo "Docker açıldı: 4e-1, sonra 4e-2"
else echo "DUR: Docker başlatılmadı; yöneticiye bildir"; fi ) 2>&1 | tee -a ~/gd.log
```

F2 dalında kapatılan birim `sudo systemctl enable --now <birim>` ile geri açılır. Servisler yine 4e-1 (güvenlik
duvarı) ve 4e-2 sırasıyla açılır. Geri dönüş güvenlik açığını geri getirir; yalnızca servisler ayağa kalkmazsa ve
yöneticiye bildirilerek. Geri dönüşten sonra `model-tools` / `make gpu-fetch` çalıştırılmaz (security (3); `/` artık
root sahipli olduğundan fetch yazamaz, bu istenen sonuç).

#### S6 — Eski kopyaları silme (ayrı gün, **TL yazılı onayı; geri alınamaz**)

Önce silinecekleri ölç (silme yok):

```bash
{ sudo mkdir -p /mnt/gd-kok && sudo mount --bind / /mnt/gd-kok       # kök diskin bağlamasız görünümü
for d in /mnt/gd-kok/*/; do if [[ -f "$d/config.json" ]]; then sudo du -sh "$d"; fi; done
sudo du -sh /mnt/gd-kok/MANIFEST.tsv /mnt/gd-kok/data /var/lib/docker.gd-eski /var/lib/containerd.gd-eski ~/.cache/huggingface 2>&1
[[ /mnt/gd-kok/Qwen3.8-27B-FP8 -ef /data/models/Qwen3.8-27B-FP8 ]] && echo "DUR: aynı dosya" || echo "OK: ayrı kopyalar"; } 2>&1 | tee -a ~/gd.log
```

TL onayından sonra:

```bash
( set -eu; sudo -v
[[ /mnt/gd-kok/Qwen3.8-27B-FP8 -ef /data/models/Qwen3.8-27B-FP8 ]] && { echo "DUR: aynı dosya"; exit 1; }
for d in /mnt/gd-kok/*/; do if [[ -f "$d/config.json" ]]; then sudo rm -rf --one-file-system "$d"; fi; done
sudo rm -f /mnt/gd-kok/MANIFEST.tsv
sudo find /mnt/gd-kok/data -mindepth 2 -maxdepth 2 -path '*/models/*' -print     # gizli eski klasör: önce listele, ayrı onay
sudo rm -rf --one-file-system /var/lib/docker.gd-eski /var/lib/containerd.gd-eski
sudo umount /mnt/gd-kok && sudo rmdir /mnt/gd-kok
df -h / ) 2>&1 | tee -a ~/gd.log
```

`~/.cache/huggingface` yalnızca indirme önbelleği; 1 GB'ı aşıyorsa silinmesi aynı onaya yazılır. Bak: kök ≤ %20
(kabul 6). Silmeden sonra geri dönüş yalnızca yeni diskten geri kopyalamayla mümkündür.

### Anayasa / ADR etkisi

Yok. ADR-016 / 3. tur Y5'in amacı (konteynerler Docker verisini görmez) GPU sunucusunda fiilen sağlanır ve ön kontrol
ile statik testle korunur. Kural kapsamı (`arch_rules.py`, taban) değişmez.

### Doğrulama

- Sunucu: S0 (`~/gd-s0.txt`), S5 ve R1 komutları; sonuç `docs/denetim/<tarih>-gd-sunucu-kaydi.md` (S5: kabul 1–5, 8;
  S6 sonrası: kabul 6; adım 3b: yeni ön kontrol satırları).
- Adım 3: `cd backend && uv run --frozen pytest -q tests/test_gpu_models_dir.py tests/test_compose_hardening.py
  tests/test_gpu_targets.py`, `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`,
  `bash -n ../infra/gpu/preflight.sh`; teslim öncesi tam koşu `uv run --frozen pytest -q` (backend-gates);
  `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- Görsel doğrulama: yok (ekran değişmez). Grafana GPU panosunda yeni `/data` bağlama noktası görünür (isteğe bağlı).
- Teslim kapısı: auditor, adım 3 commit'i ve sunucu kaydıyla.

### TL ve yönetici kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Docker verisi aynı pencerede | TL: evet (reddedilen: yalnızca modeller) |
| K2 | Disk düzeni | Yönetici kararı (öneri): tek bölüm `/data`, `models/` + `docker/` (reddedilen: iki bölüm) |
| K3 | Tekrarı önleyen ön kontrol | TL: evet (reddedilen: yalnızca belge) |
| YK1 | TN1: preflight'a `/` sahibi root denetimi | Yönetici kararı: plana dahil, adım 3 |
| YK2 | TN2: model servisleri bağlama değişmezi testi | Yönetici kararı: plana dahil, adım 3 |
| YK3 | `/data` (docker alanı) bağlama seçenekleri | Yönetici kararı: `nodev,nosuid` yok (zorunlu değil, bu sunucuda denenmedi); `noexec` asla |
| YK4 | Sır döndürme | Yönetici kararı: yok, Ş4 temizse; Ş4'te anomali → pencere ertelenir, döndürme ve olay kaydı TL'ye |
| YK5 | TN4: Ş1–Ş4'ün türü | Yönetici: (C) → bu sürüm 2 ve tasarım kapısı |

### İzleme

| İstek | Madde |
|---|---|
| "modellerin tamamı oraya taşınmalı" | S0 `MODEL:` taraması (models.toml dışı klasör dahil), S2-modeller, 4b-1 |
| "1 TB lik diske taşıyalım ağırlıklar orada dursun" | Tasarım › hedef düzen, S1, 4b-2, 4d-1, kabul 1–2 |
| "başka taşınacak şeyler varsa onları da taşımamız lazım" | K1 (Docker + containerd), Bugün › HF önbelleği ve `swap.img`, S6 |
| Yönetici: güvenlik sorunu security'ye | Adım 1 (tamamlandı), kabul 2, 8 |
| Yönetici: tekrarı önleyen kontrol | K3, YK1, YK2, adım 3 |
| Yönetici: runbook, doğrulama ve geri dönüş | Runbook S0–S6, Geri dönüş |
| Yönetici (sürüm 2): S0 tek blok, salt okunur, `~/gd-s0.txt`, Ş1 stat ve Ş4 dahil, sır / içerik basmadan | Runbook › S0 |

#### Şart → madde (sürüm 1 kayıtları)

Denetmen `docs/denetim/2026-12-05-gd-tasarim.md` (ŞARTLI UYGUN):

| Bulgu | Madde |
|---|---|
| 1 `/` yzgpu sahipliği | S0 `stat` (Ş1 satırı), 4b-2 `chown root:root /` + `chmod 755 /` (önce / sonra satırı), kabul 8, S5 / R1 / geri dönüş `stat`; geri dönüş Ş1'i geri almaz (security Ş1 gereği; bulgunun "geri dönüş satırı" isteği bu yönde: geri dönüşte doğrulama satırı); Adım 1 iki soru (kayıtta yanıtlı); docs/15 `chown` yalnızca `models/` (adım 3) |
| 2 D2 containerd sırası | Hedef düzen `containerd.service.d/gd-data.conf`, 4d-D2, geri dönüş `rm`, 4d-2 / S5 / R1 `systemctl show -p RequiresMountsFor` |
| 3 D1/D2 karışık blok | S2-D1 / S2-D2, 4c-D1 / 4c-D2, 4d-1 / 4d-D2 / 4d-2 ayrı başlıklı bloklar; D1 bloklarında containerd satırı yok (4d-2'deki `start containerd` D1'de zaten çalışan servise dokunmaz). F1/F2 de ayrıldı (4b-F1 / 4b-F2) |
| 4 kabul 6 S5'te ölçülemez | Kabul 6 "S6 sonrası"; Adım 2, Adım 4, Doğrulama; risk (5) disk alarmı |
| 5a sembolik bağ | Adım 3 test: `<tmp_path>/link → /` durumu, kırmızı örnek `-ef` → `==` |
| 5b gerçek `.env.gpu` | Adım 3 test: betik `tmp_path/infra/gpu/preflight.sh`'ye kopyalanıp koşulur |
| 5c çıkış 1 ayırt etmez | Adım 3 test: ölçüt HATA / `ok` satırının varlığı / yokluğu |
| 6 geri dönüş `mv` hedefi | Geri dönüş döngüsü: hedef varsa `DUR`, taşımaz, Docker başlatılmaz; 4d-1 / 4d-D2'de `.gd-eski` varsa `DUR` |
| 7 `$STAMP` | Her S4 bloğu ve geri dönüş `( …; source ~/gd-geri.txt; : "${STAMP:?}"; … )` (alt kabuk zorunlu; Bugün › ölçüm) |
| 8 güvenlik duvarı sırası | 4e-1 (Docker sonrası, `gpu-up` öncesi) → 4e-2; geri dönüş ve R1 aynı sıra |
| Öneri: `nodev`/`nosuid` security kaydında açık | Ş2 satırı security kaydından aynen; YK3 yalnızca `/data` için |
| Öneri: Q4 giriş şartı kayıtta | Tasarım › Q4'e devredilen; Adım 2 sunucu kaydı satırı |
| Öneri: sunucuda yeni ön kontrol + `ok` satırı | Adım 3 (`ok` satırları), Adım 3b |
| Öneri: S1'de `by-id` / seri | S0 seri + `by-id`, S1 `SERIAL_S0` denetimi |

Security `docs/denetim/2026-12-05-guvenlik-danisma-gd.md` (veto yok):

| Şart / not | Madde |
|---|---|
| Ş1 `/` root:root 755 | S0 `stat -c '%U:%G %a %i %n' / /data /data/models`, 4b-2, S5 / R1 bak, kabul 8; geri dönüş geri almaz |
| Ş2 `/data/models` `nodev,nosuid,noexec` bind | Hedef düzen ve 4b-2 fstab satırı (security'nin satırı aynen), 4d-1 `findmnt`, S5 `findmnt` + konteyner içi `/proc/mounts`, docker drop-in `/data/models`; `noexec` düşerse S5-N (`nodev,nosuid` kalır); `/data` için YK3 |
| Ş3 güvenlik duvarı sırası, R1 dahil | 4e-1 → 4e-2, R1 bloğu, geri dönüş notu |
| Ş4 bütünlük ve belirteç envanteri | S0 Ş4 bölümü (içerik basmadan), S0 bak, Adım 0, S3, YK4 |
| DÜŞÜK S1 aygıt adı | S0 seri + `by-id`, S1 `SERIAL_S0` |
| DÜŞÜK F2 `disable --now` önce | 4b-F2 (`umount` yerine `disable --now`, sonra bağlı değil denetimi) |
| Geri dönüşte `model-tools` çalıştırılmaz | Geri dönüş notu |
| TN1 preflight `/` sahibi | YK1, Adım 3 |
| TN2 statik bağlama testi | YK2, Adım 3 (`test_gpu_models_dir.py`) |
| TN3 Q4 giriş şartı | Tasarım › Q4'e devredilen, sunucu kaydı satırı |
| TN4 tür | YK5: (C), bu sürüm |
| docs/15 `chown` yalnızca `models/` | Adım 3 docs/15 maddesi |

### Sürüm geçmişi

- Sürüm 1 (2026-12-05): ilk sürüm.
- Sürüm 2 (2026-12-05): denetmen tasarım kapısı ŞARTLI UYGUN (8 bulgu, öneriler) ve security danışması (Ş1–Ş4,
  runbook DÜŞÜK'leri, TN1–TN4) işlendi. Eklenenler: `/` sahibinin root'a alınması (S0 ölçüm, 4b-2, kabul 8),
  `/data/models` bind satırı `nodev,nosuid,noexec` ve docker / containerd `RequiresMountsFor` drop-in'leri, güvenlik
  duvarının `gpu-up`'tan önce denetimi, S0'a Ş4 bütünlük ve belirteç envanteri; S0 tek blok (`~/gd-s0.txt`); D1/D2 ve
  F1/F2 ayrı bloklar; her değiştiren blok korumalı alt kabuk (`STAMP` denetimi); geri dönüşte `mv` hedef denetimi;
  kabul 6 S6 sonrası, disk alarmı riski; adım 3'e TN1 satırı, TN2 testi, preflight testinin kopyadan koşması, bağ
  durumu ve satır ölçütü; test dosyası `test_gpu_models_dir.py`; adım 3b; Q4'e devredilenler; TL ve yönetici
  kararları tablosu (YK1–YK5).
