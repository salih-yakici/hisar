# İnceleme — GD hat sonu

Tarih: 2026-12-07 · İnceleyen: reviewer · Commit'ler: 2f3757c2, c13fd9b8 · Plan: docs/planlar/GD.md @ b8cf0dcd461e29c4d46050beb8315e141fb02a23

Yönetici kararı ((A), belge, sahibi devops): iki ORTA ve DÜŞÜK docs/15 düzeltmesi şimdi — containerd root satırı dosya başına + config dump denetimi; §9 kök FS satırına önce kopya/umount/daemon-reload ya da 'GD B2–B5'; Adım 1 bölümleme B1 ile aynı (1MiB, partprobe).

Sonuç: GEÇER

GD'nin iki kod commit'inde KRİTİK ya da YÜKSEK bulgu yok. Kod ve testler plandaki Adım 3 ve 4 metniyle birebir aynı. docs/15 ile sunucu blokları (B0–B9) arasında çelişki yok. Yalnızca docs/15'te iki ORTA belge eksiği ve bir DÜŞÜK fark var; ikisi de düzeltilebilir ya da TL kararıyla ertelenebilir.

İncelenen: `2f3757c2` (test-engineer) ve `c13fd9b8` (devops); taban `27d9a659`. Plan `docs/planlar/GD.md @ b8cf0dcd`, kayıt `docs/denetim/2026-12-07-gd-tasarim-4.md` (UYGUN, teslim notu yok).

**Bulgular (önem sırasıyla)**

[ORTA] docs/15'te containerd `root` satırının yeri ve denetimi yazılmamış
Dosya: docs/15-gpu-kurulum.md:181
Sorun:
- Belge yalnızca "`/etc/containerd/config.toml` → `root = "/data/containerd"`" diyor. Satırın dosyanın en üstünde, hiçbir `[tablo]` başlığının altında olmaması gerektiğini söylemiyor.
- Satır dosyanın sonuna eklenirse son tablonun anahtarı olur. containerd bunu sessizce yok sayar, imajlar `/var/lib/containerd`'da kalır ve kök disk dolar.
- Docker tarafında `docker info -f '{{.DockerRootDir}}'` denetimi var, containerd tarafında karşılığı yok. Bu bir sessiz yanlış ayar riski (§4.2.6'nın belgedeki karşılığı, §13 eksik belge).
- Plandaki B6 bunu doğru yapıyor: satırı `sed -i '1i …'` ile dosyanın başına ekliyor ve `containerd config dump | grep -qE "^root = [\"']/data/containerd[\"']$"` ile denetliyor.
Çözüm: docs/15'e B6'nın yaklaşımı yazılsın: "dosyanın en başına (tablo başlıklarından önce)" ifadesi ve `sudo containerd config dump | grep -E "^root = "` denetimi; beklenen sonuç `/data/containerd`. Sahip: devops.

[ORTA] docs/15 §9'daki "kök dosya sisteminin kendisi" satırı model dosyalarının nereye düşeceğini söylemiyor
Dosya: docs/15-gpu-kurulum.md:416
Sorun:
- Önerilen çözüm "fstab'daki o satırı kaldır, `/data/models`'ı klasör olarak bırak".
- Bu durumda model dosyaları kök dosya sisteminin en üstündedir (ör. `/<model>`). Bağlama kalkınca `/data/models` boş görünür ve modeller açılmaz.
- Satır ne bağlamanın nasıl kaldırılacağını (`umount`, `systemctl daemon-reload`) ne de içeriğin klasöre nasıl taşınacağını söylüyor. Plan bunu B2–B5'te ayrıntılı çözüyor; belgedeki kısa yol eksik kalıyor.
- Sonuç kapalı hata (veri kaybı yok), ama kullanıcıyı kök dizinde "temizlik" yapmaya yönlendirebilir.
Çözüm: satıra şunlar eklensin:
- "önce bağlıyken içeriği yeni klasöre / diske kopyala (rsync)";
- `sudo umount /data/models && sudo systemctl daemon-reload`;
- ya da "ayrıntı: bakım penceresi, GD planı B2–B5'teki gibi".
Sahip: devops.

[DÜŞÜK] docs/15 ile B1 arasında küçük biçim farkları
Dosya: docs/15-gpu-kurulum.md:113
Sorun: docs/15'te `mkpart … 0% 100%` var ve `partprobe` yok; B1'de `1MiB 100%` + `partprobe` + `udevadm settle` var. İkisi de 1 MiB hizalı GPT bölümü üretir, çelişki değil. Yine de tek kaynak olsa okuyan iki yolu karşılaştırmak zorunda kalmaz.
Çözüm: docs/15 B1 ile aynı yazılabilir (`1MiB 100%`, `partprobe`). İsteğe bağlı.

**docs/15 ile B0–B9 karşılaştırması: çelişki yok**
- **fstab satırları:** `/data` UUID satırı (`defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2`) ve bind satırı (`bind,nodev,nosuid,noexec,nofail,x-systemd.requires-mounts-for=/data 0 0`) B5 ile harfi harfine aynı.
- **Etiket ve biçimlendirme:** `LABEL=hisar-data`, `mkfs.ext4 -L hisar-data -m 1` ve `blkid -L` B1 ile aynı.
- **chown:** yalnızca `models/` klasörüne (`install -d -o … -m 755`); `/` için `root:root` bekleniyor. Bunlar B1 ve B5 ile uyumlu.
- **Docker ve containerd:** `data-root`, containerd `root` ve drop-in içerikleri (`RequiresMountsFor=/data /data/models`, `RequiresMountsFor=/data`) B6 ile aynı. Belge, dolu `/var/lib/docker` üzerinde elle uygulamayı açıkça yasaklıyor ve bu işi bakım penceresine bırakıyor; B3–B6 ile tutarlı.
- **Denetimler:** `findmnt -T /data/models` ve `stat -c %U:%G /` B5 ve B9'daki denetimlerin belgedeki karşılığı.

**Diğer denetlenenler**
- **Sahiplik:**
  - `test_compose_hardening.py` → test-engineer.
  - `infra/gpu/preflight.sh` ve docs/15 → devops.
  - `backend/tests/test_gpu_preflight.py` test-engineer dizininde. Plan Adım 3 ve "Testi kim yazar" kuralı gereği devops yazdı; plan bunu açıkça veriyor.
- **Kapsam:** dört dosya da planda; kapsam dışı değişiklik yok.
- **preflight satırları:** plandaki metinle aynı. `[[ / -ef … ]]` ve `stat -c %u /` denetimleri yerinde.
- **Etki haritası:** `git grep` ile tüketicileri aradım: `make gpu-preflight`, `gpu-report`, docs/15 Adım 4 tablosu (güncellendi). `infra/host/preflight.sh` ayrı bir betik, etkilenmiyor. Atlanan tüketici yok.
- **Testler:**
  - Davranışı ölçüyor: gerçek betik sahte PATH araçlarıyla koşuluyor, iç fonksiyon mock'lanmıyor.
  - `.env`'e yaslanmıyor: kopya tmp dizininden koşuyor. Ağ yok.
  - Kırmızı örnekler commit iletilerinde.
  - TN2 tam eşitlikle denetliyor ve boş geçmeye karşı korumalı.
  - `test_compose_hardening.py` 399 satır, 400 sınırının altında.
- **Değişmezler:** sır, içerik loglama, kiracı, yetki ve dış yüzey bu değişikliğin konusu değil. Veto alanına girmiyor; security danışması plan Adım 1'de tamamlanmıştı.
- **Commit satırları:** `TL onayı:` ve `Denetim:` satırları var.

**Denetmene:** not yok.

**Koşulan testler** (worktree'de)
- `uv run --frozen pytest -q tests/test_gpu_preflight.py tests/test_compose_hardening.py tests/test_gpu_targets.py tests/modules/inference/test_models.py` → 0, 215 passed. Bu macOS'ta koşuldu; CI'daki Linux'ta koşmadım.
- `uv run --frozen pytest -q tests/test_type_checking.py tests/test_code_standard.py tests/test_architecture.py` → 0, 121 passed, 10 skipped. pyright tek başına koşuldu: 7 passed, atlanan yok. Atlanan 10 testin hangileri olduğuna bakmadım.
- `uv run --frozen ruff check .` → 0.
- `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0.
- `bash -n ../infra/gpu/preflight.sh` → 0.
- `python3 .github/scripts/tl_approval.py 27d9a659 HEAD` → 0 (2 commit, 0 sorun).
- Tam takım koşulmadı; tam koşu teslim kapısından önce yapılacak.

**Doğrulanamayan risk**
- `-ef` denetimi kök dosya sisteminin kendisini ya da ona giden bağı yakalar. Kök dosya sistemindeki bir alt dizinin `/data/models`'a bağlanmasını yakalamaz; plan da kapsamı "kökün kendisi" olarak koymuş.
- Sunucuda iki yeni `ok` satırını Adım 5 (TL) ölçecek.

**İlgili dosyalar**
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/docs/15-gpu-kurulum.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/infra/gpu/preflight.sh
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/backend/tests/test_gpu_preflight.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/backend/tests/test_compose_hardening.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/docs/planlar/GD.md

**Yöneticiye rapor**
- Yapılan: hat sonu incelemesi tamamlandı; karar GEÇER (2 ORTA, 1 DÜŞÜK, üçü de docs/15'te, sahip devops).
- Sapmalar: yok.
- Açık kalanlar: iki ORTA belge bulgusu için ya devops'a düzeltme verilsin ya da TL ertelesin; Linux CI koşusu teslim kapısındaki tam koşuya kaldı.
