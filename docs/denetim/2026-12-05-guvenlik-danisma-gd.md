# GD — güvenlik danışması (security)

**Tarih:** 2026-12-05 · **Plan:** docs/planlar/GD.md sürüm 1 @ fb4fc2e5 · **Karar:** veto YOK; Ş1–Ş4 pencereden önce runbook şartı.

Yönetici notu: Ş1–Ş4 ve bağlama satırı plan sürüm 2 ile plana işlenir (TN4: tür C, tasarım kapısı yeniden). Denetmen tasarım kapısı kararı ayrı kayıtta.

## Danışma metni (aynen)

Veto: YOK. Ama aşağıdaki dört şart (Ş1–Ş4) runbook'a girmeden bakım penceresi açılmamalı. Sır döndürme gerekmiyor; bu karar Ş4'teki salt okuma bütünlük denetiminin temiz çıkmasına bağlı.

Kapsam: plan docs/planlar/GD.md sürüm 1 @ fb4fc2e5. Okuduklarım: gpu_compose.py, compose.gpu.models.yml, compose.gpu.yml, fetch-models.sh, infra/Makefile (gpu-*), gpu/preflight.sh, gpu/voxcpm/Dockerfile, host/docker-firewall.sh, .env.gpu.example (yalnız anahtar adları), docs/15 Adım 1, test_compose_hardening.py. Dosya yazmadım, commit yapmadım.

## (1) Maruziyet ve sır döndürme

**Konteynerler neyi görebildi:**
- **Görebildikleri:** vLLM servisleri imajın varsayılan kullanıcısıyla, yani konteyner içinde root olarak çalışıyor. Docker'ın varsayılan DAC_OVERRIDE yetkisi var, userns-remap yok. Bu yüzden `/models/etc/shadow`, `/models/etc/ssh/ssh_host_*_key`, `/models/home/yzgpu/.ssh`, `/models/root`, `.env.gpu`, `/var/lib/docker` (öteki konteynerlerin `config.v2.json` ortamı ve katmanları) ve `swap.img` (bellek sayfaları) okunabilir durumdaydı.
- **Görmedikleri:** Docker'ın bağlaması yalnızca `/data/models` altındaki bağlamaları içine alıyor. Bu yüzden kökün altındaki öteki bağlamalar konteynerlerde yoktu: `/run` (tmpfs; `docker.sock` burada), `/proc`, `/sys`, `/boot`, `/boot/efi`. Docker soketi görünmediği için soket üzerinden konteyner kaçışı yolu yoktu.

**Kim neyi çalıştırdı (güvenilir kod varsayımı):**
- **vLLM imajı:** resmî imaj, özetle sabit. `HF_HUB_OFFLINE=1`; `--trust-remote-code` hiç açılmadı, bu yüzden model klasöründeki Python yüklenmedi.
- **VoxCPM2 imajı:** pip kurulumu `--require-hashes --no-deps` ile kilitli.
- **Dışarıdan gelen tek pickle (bge-m3 `pytorch_model.bin`):** `model-tools` içinde ağsız (`network_mode: none`) ve `torch.load(weights_only=True)` ile okundu. Bu kip torch ≥ 2.6'da güvenli (CVE-2025-32434 2.6.0'da kapandı); kullanılan imaj torch 2.6'dan yeni.
- **vLLM API:** anahtarlı ve güvenlik duvarıyla yalnızca uygulama sunucusuna açık. Bilinen yerel dosya okuma yolları (yerel medya yolu, çalışırken LoRA yükleme) varsayılan kapalı.

**`model-tools` yazılabilir bağlaması:** tek tüketicisi `infra/gpu/fetch-models.sh:56`. Yalnızca indirilen modelde safetensors yoksa çalışıyor; bugünkü listede bu yalnızca bge-m3. Yani `make gpu-fetch` sırasında, büyük olasılıkla kurulumda bir kez çalıştı; tarihi `/data/models/MANIFEST.tsv` içindeki bge-m3 `fetched_at` satırı.
- Risk gizlilik değil bütünlük: konteynerdeki root, host kökünü yazabiliyordu (cron, sudoers, authorized_keys).
- Ağ yoktu, girdi revizyona sabitliydi, araç `weights_only` kipindeydi.

**Varlık bazında sonuç:**

| Varlık | Döndürme | Gerekçe |
|---|---|---|
| `VLLM_API_KEY` | Gerekmez | Her vLLM konteynerinin ortamında zaten var; ek maruziyet yok |
| SSH host anahtarları, `/etc/shadow`, `~yzgpu/.ssh` | Gerekmez | Güvenilmeyen kod çalışmadı, kanıt yok; Ş4 temizse kapanır |
| `.env.gpu` öteki anahtarlar | Gerekmez | Example dosyasına göre tek sır `VLLM_API_KEY`; `LOKI_PUSH_URL` kimlik bilgisi taşımıyor (docs/16:61) |
| Olası kullanıcı belirteçleri (HF token, `~/.git-credentials`, `~/.config/gh`, `~/.docker/config.json`) | Ş4'te varlıkları ölçülür | Varsa aynı mantıkla döndürme gerekmez; envantere girer |

Döndürme zorunlu değil, TL isterse ucuz sigorta olarak yapılabilir (ayrı iş). Ş4'te anomali çıkarsa karar değişir: SSH host anahtarları, yzgpu anahtarları, `VLLM_API_KEY` ve bulunan belirteçler döndürülür, olay olarak TL'ye gider.

**Planda olmayan, daha ağır bulgu.** docs/15:110 `sudo chown "$USER" /data/models` diyor. `/data/models` kök birimin kökü olduğu için bu komut büyük olasılıkla `/` dizininin kendisini yzgpu'ya vermiş. Plandaki "/data/models yzgpu sahipli" ölçümü de bunu gösteriyor (aynı düğüm); preflight'ın yazılabilirlik denetimi de bu yüzden geçiyordu.
- **Etkisi:** yzgpu olarak çalışan her süreç `/etc`, `/usr` gibi üst dizinleri yeniden adlandırıp yerine koyabilir, yani parolasız root olabilir. Bunlara fetch-models'ın PyPI'dan özetsiz kurduğu `huggingface_hub[hf_transfer]` venv'i de dahil.
- **Plan bunu düzeltmiyor:** taşımadan sonra `/` yzgpu'da kalır.

## Şartlar (veto koşulu; pencereden önce runbook'ta)

- **[YÜKSEK] Ş1 — `/` sahipliği düzeltilir.**
  - S0'a ekle: `stat -c '%U:%G %a %i' / /data/models`.
  - S4b'de `umount /data/models` sonrasına ekle: `sudo chown root:root / && sudo chmod 755 /`.
  - S5'te bak: `stat -c '%U:%G %a' /` çıktısı `root:root 755` olmalı.
  - Geri dönüş komut dizisi bu düzeltmeyi geri almaz (almamalı).
  - Kaynak: §7 sertleştirme, ADR-016 / Y5'in amacı.
- **[YÜKSEK] Ş2 — `/data/models` host tarafında `nodev,nosuid` ile bağlanır; `noexec` önerilir.**
  - Somut gerekçe: `model-tools`, yazılabilir bağlamada konteyner root'u olarak çalışıyor ve Docker'ın varsayılan yetkileri arasında MKNOD var. Böylece `/data/models` içine setuid-root bir dosya ya da `sda` için bir aygıt düğümü bırakabilir; host'ta yzgpu bunu çalıştırır ya da açarsa root'a ya da ham diske ulaşır. `nosuid` ve `nodev` tam olarak bunu keser.
  - Bayraklar bağlamaya kilitlenir, Docker'ın içeri bağladığı `/models` da onları devralır.
  - Uygulama, bağlamanın kendi üzerine bağlanmasıyla (fstab'da `/data` satırından sonra):
    `/data/models /data/models none bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0`
  - Doğrulama: S5'te `findmnt -no OPTIONS /data/models`; kabul 2 döngüsünde `grep ' /models ' /proc/mounts` ile `nodev,nosuid` görülür.
  - `/data`'nın tamamı (docker alanı) için `nodev,nosuid` zorunlu değil. `/data/docker` 710 ve root sahipli; oraya yalnızca dockerd yazıyor. Ek kazanç küçük, data-root üzerindeki etkisi bu sunucuda denenmedi. `noexec` docker alanına asla verilmez.
  - Plan S3 `nodev`/`nosuid`'i zaten yönetici kararı olarak öngörüyor; bind satırı ve `noexec` ise plan metninde değil.
- **[ORTA] Ş3 — Güvenlik duvarı servisler açılmadan önce denetlenir.**
  - 4e'de sıra şöyle olmalı: `systemctl start docker` → `sudo bash host/docker-firewall.sh status` (`HISAR-FW` ve `DOCKER-USER` atlaması var mı; yoksa `make gpu-firewall`) → ancak sonra `make gpu-up`.
  - Bugünkü sıra (önce up, sonra status), node-exporter 9100 ve dcgm 9400 gibi anahtarsız portları kural yokken özel ağa kısa süre açabilir.
  - R1'deki yeniden başlatmadan sonra da aynı denetim yapılır.
- **[ORTA] Ş4 — S0'a salt okuma bütünlük ve envanter denetimi; "döndürme yok" kararının dayanağı.**
  - `ls -la /` ve `sudo find / -xdev -maxdepth 1 ! -user root -printf '%u %p\n'`: model klasörleri ve `MANIFEST.tsv` dışında giriş olmamalı.
  - `sudo dpkg --verify 2>&1 | grep -v ' c /'`: boş olmalı. Yapılandırma dosyası satırları ayrıca gözle bakılır.
  - Bilinmeyen giriş var mı diye bakılacaklar: `sudo ls -la /etc/sudoers.d /etc/cron.d /var/spool/cron/crontabs /root/.ssh`, `wc -l ~yzgpu/.ssh/authorized_keys` (beklenen anahtar sayısı) ve `systemctl list-unit-files --state=enabled --no-pager`.
  - Belirteç envanteri, yalnızca varlık, içerik basılmaz: `ls -la ~/.cache/huggingface/token ~/.git-credentials ~/.config/gh ~/.docker/config.json 2>&1`.
  - Beklenmeyen bir şey çıkarsa dur: döndürme ve olay kaydı, pencere ertelenir.

## (2) Bağlama seçenekleri

- `/data/models`: `nodev,nosuid` gerekli (Ş2); `noexec` önerilir.
  - vLLM `/models`'tan dosya çalıştırmıyor. Derleme önbelleği konteynerin kendi `~/.cache` dizininde.
  - Uyarı: `noexec`, Python `import` ile yüklenen koda karşı koruma değil (dosya okunur, çalıştırılmaz). Bu yüzden Q4 riskini azaltmaz. Yalnızca ELF ve paylaşımlı kütüphane yüklemesini keser.
- `/data` (docker): `defaults,noatime,nofail,...` yeterli; `nodev,nosuid` isteğe bağlı; `noexec` yasak (Docker kırılır).

## (3) Runbook incelemesi (S1–S6)

- **[DÜŞÜK] S1 aygıt adı:** `sdb` adı açılışlar arasında değişebilir. Boyut > 900 GB, `wipefs` boş ve bölümsüz koşulları kök diski (200 G, bölümlü) zaten koruyor. Ek güvence olarak S1'in başında `lsblk -dno SERIAL /dev/sdb` S0'daki seri numarasıyla karşılaştırılmalı (ya da `/dev/disk/by-id/...` kullanılmalı).
- **fstab:** `UUID=` + `nofail` + `x-systemd.device-timeout` + `RequiresMountsFor=/data` doğru. Disk gelmezse Docker boş data-root ile açılmaz; güvenlik duvarı servisi de `After=docker` olduğu için hiç konteyner açılmaz, maruziyet olmaz. Ş2'deki bind satırı `/data` satırından sonra gelmeli.
- **[DÜŞÜK] F2 dalı:** mount birimi `umount`'tan önce `disable --now` ile kapatılmalı. Bugünkü sırada (önce umount, sonra disable) birim yeniden bağlayabilir.
- **daemon.json:** birleştirme doğru (nvidia `runtimes` korunuyor); `write_text` dosya kipini koruyor; `dockerd --validate` var. Tamam.
- **rsync bayrakları:**
  - `-aHAX --numeric-ids` sahiplik, ACL ve xattr (overlay2 `trusted.overlay.*`, root olarak) taşıyor. `-a` içindeki `-D`, overlay'in whiteout aygıt dosyalarını taşıyor. `-x` ve sondaki `/` dizin kipini (710) koruyor.
  - Modellerde `--delete` yalnızca kaynak dizinlerin içinde etkili. Tamam.
- **İzinler ve sahiplik:** `/data` root 755, `models` yzgpu 755, `docker` root 710, `lost+found` 700. Konteynerler yalnızca `models`'ı görüyor. `model-tools`'un yazma yetkisi artık yalnız `models` ile sınırlı; kabul edilebilir.
- **Eski kopyalar (S6):**
  - `/var/lib/docker.gd-eski` konteyner ortamlarında `VLLM_API_KEY` taşıyor. Yalnızca root okuyabiliyor; ertesi gün silinmesi uygun.
  - `--one-file-system` ve bind görünümü doğru; `-ef` ile "aynı dosya" denetimi doğru.
  - `swap.img` kökte kalıyor; bu iş için sorun değil.
- **Geri dönüş:** maruziyeti geri getiriyor. Plan bunu açıkça yazıyor, yönetici bildirimine bağlıyor; kabul.
  - Geri dönüşte `model-tools` bir daha çalıştırılmamalı.
  - Ş1'in sahiplik düzeltmesi geri dönüşte kalır. Yan etkisi: fetch-models `/data/models`'a yazamaz. Bu istenen bir sonuç.

## test_compose_hardening.py neden yakalamadı

1. `test_only_proxy_touches_docker_socket` yalnızca `compose.yml` ve `compose.gpu.yml`'yi parametreliyor; `compose.gpu.models.yml` hiç denetlenmiyor (`GPU_MODELS` yalnızca healthcheck testinde kullanılıyor).
2. Asıl neden: test, bağlama kaynağının metnine bakıyor (`/data/models:/models:ro`). O yolun host'ta hangi dosya sistemine ve hangi alt ağaca çözüldüğü çalışma anı durumu, depodaki statik bir test bunu göremez. Doğru katman çalışma anı: K3 preflight satırı ve S5'teki konteyner içi `/models/etc` denetimi.

## Teslim notları (yöneticiye ve devops adım 3'e)

- **TN1:** K3 satırı (`[[ / -ef "$MODELS_DIR" ]]`) bu hatayı yakalıyor ama dar. Aynı Disk bölümünde `/` sahibi root değilse HATA verilmesi (`[[ $(stat -c %u /) == 0 ]]`) önerilir. Plan kapsamını aşıyor; yönetici türünü belirler.
- **TN2:** İsteğe bağlı statik ek: GPU model servislerinin yalnızca `/data/models:/models:ro`, `model-tools`'un yalnızca `/data/models:/models` bağladığını, `/`, `/var` ya da `docker.sock` bağlamadığını denetleyen test. Teste ekleme (B) türü.
- **TN3 (Q4 giriş şartı; bu işin kapsamı değil):** `--trust-remote-code` açılmadan önce iki ayrı güvenlik konusu var.
  - vLLM konteynerleri varsayılan köprü ağında, internete çıkışları kısıtsız; güvenlik duvarı yalnız gelen trafiği kesiyor. Çıkış kısıtı gerekiyor.
  - Konteynerler root ve tam varsayılan yetkilerle çalışıyor. `cap_drop` ve `no-new-privileges` (ve `model-tools` için aynısı) gerekiyor.
  - GD bitip kabul 2 sağlanmış olmalı. Bu kayıt da Q4 veto incelemesine girdi olur.
- **TN4:** Ş1–Ş4 ve bind satırı plan metnini güvenlik alanında değiştiriyor. Bence team-workflow'a göre bu (C): plan sürüm 2 ve tasarım kapısı. Yalnız `nodev,nosuid` fstab eki plan S3'te zaten yönetici kararı olarak öngörülmüş. Tür kararı yöneticinin.

Koşulan testler: koşulmadı. Danışma işi, kod değişikliği yok; karar kodun ve belgelerin okunmasına dayanıyor (§11 bağımsızlık).

Doğrulanamayan risk:
- `/` dizininin yzgpu sahipli olduğu planın `stat` ölçümünden çıkarım; Ş1'in S0 satırı kesinleştirir.
- bge-m3 dönüşümünün hangi imaj sürümüyle yapıldığı depodan doğrulanamadı. İmaj sabiti 2026-10-05'ten beri v0.30.0 ailesinde, torch ≥ 2.6 bekleniyor. Tarih `MANIFEST.tsv` ile karşılaştırılabilir.
- Konteyner içinde güvenilmeyen kodun hiç çalışmadığı yalnızca yapılandırmadan çıkarılıyor; çalışma anı kanıtı yok. Ş4'ün kapsamı sınırlı (dpkg dışı dosyaları, örneğin `/opt` ve ev dizinlerini doğrulamıyor).
- `/data` docker alanında `nosuid` denenmedi; önerim zaten onu zorunlu tutmuyor.
