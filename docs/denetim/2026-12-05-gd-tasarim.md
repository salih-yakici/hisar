# GD — tasarım kapısı (auditor)

**Tarih:** 2026-12-05 · **Plan:** docs/planlar/GD.md sürüm 1 @ fb4fc2e5 · **Karar:** ŞARTLI UYGUN (kod ve pencere izni değil).

Yönetici kararı: 8 bulgu ve güvenlik danışması Ş1–Ş4 (docs/denetim/2026-12-05-guvenlik-danisma-gd.md) plan sürüm 2 ile işlenir, tasarım kapısı yeniden.

## Karar metni (aynen)

PLAN SÜRÜMÜ: `fb4fc2e554c08efe9645bf399481a304fa9a20c7` — `docs/planlar/GD.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Yön doğru. Modeller ve Docker verisi ayrı diske taşınıyor, yol değişmediği için kod değişmiyor, veri silme ayrı onaya bağlı, ön kontrol ve testi küçük tutulmuş. Ancak runbook iki yerde yanlış ya da eksik. (1) Planın kendi ölçümü kök dizinin `/` sahibinin yzgpu olduğunu gösteriyor; plan bu sahipliği geri almıyor. (2) D2 dalında containerd açılışta `/data` bağlanmadan başlayabilir. Bunlara ek olarak D1/D2 komutları aynı blokta karışık duruyor ve kabul 6 S5'te karşılanamaz. Şartlar plana işlenmeden kod ve pencere yok.

BULGULAR (önem sırasıyla):

1. [YÜKSEK — ANAYASA §10 (plan: risk, kabul ölçütü), §12 amaç sapması; ADR-016 3. tur Y5] `docs/planlar/GD.md:91` ve `:84-85` ile runbook S0–S5 — Kök dosya sisteminin kök dizini `/` yzgpu sahipli ve plan bunu düzeltmiyor.
   Kanıt:
   - Plan, `findmnt` çıktısında FSROOT `/` ölçmüş: kök birimin kökü `/data/models`'a bağlı. Aynı plan "`/data/models` yzgpu sahipli" diyor.
   - Bir bağlama noktasının `stat`'ı, bağlanan dosya sisteminin kök düğümüdür. Yani `/` fiilen yzgpu sahipli.
   - Neden: `docs/15-gpu-kurulum.md:110` ve `:117`'deki `sudo chown "$USER" /data/models`, bağlama yapıldıktan sonra koşulmuş.
   - Plan bu sahipliği ne S0'da ölçüyor ne de geri alıyor. Kabul ölçütünde de yok. Taşımadan sonra `/` yine yzgpu sahipli kalır; root dışı bir kullanıcı üst düzey dizinleri (ör. `/etc`) yeniden adlandırıp değiştirebilir.
   - Ayrıca `model-tools` (`infra/compose.gpu.models.yml:292-300`) vLLM imajında root olarak çalışıyor ve `/data/models:/models` yazılabilir bağlı. Yani bugüne kadar host'un kök dosya sistemine root olarak yazabiliyordu. Adım 1'in (a) sorusunda bu yok.
   Düzeltme:
   - S0'a `stat -c '%U:%G %a' /` ekle.
   - S4b'de (`umount` sonrası) `sudo chown root:root / && sudo chmod 755 /` (S0 değerine göre) ve geri dönüş satırı ekle.
   - Kabule "`stat -c %U:%G /` = `root:root`" ekle.
   - Adım 1 sorularına "`/` yzgpu sahipli; `model-tools` root olarak kök dosya sistemine yazabiliyordu" ekle.
   - docs/15 düzeltmesinde `chown` yalnızca `models/` alt klasörüne yazılsın.

2. [YÜKSEK — ANAYASA §10 (tasarım, risk)] `docs/planlar/GD.md:130`, `:156`, S4d (`:359-362`) — D2'de containerd `/data`'yı beklemiyor.
   Kanıt:
   - systemd.mount(5): "With `nofail` … the mount unit is not ordered before these target units" (`local-fs.target`). Belgeden okudum.
   - Drop-in (`RequiresMountsFor=/data`) yalnızca `docker.service`'e yazılıyor.
   - D2'de containerd'nin kökü `/data/containerd` olacak. containerd açılışta `/data` bağlanmadan başlayabilir: kök diskte `/data/containerd`'yi oluşturur, ardından bağlama onu gizler. containerd açık dosyalarla gizli dizinde çalışmayı sürdürür, yeni yollar ise yeni diske gider. Sonuç: imajlar "yok" görünür ve kök diske yazılır.
   - `docker.service` yalnızca `Wants=containerd.service`; bu sıralamayı korumaz.
   Düzeltme:
   - D2'de `/etc/systemd/system/containerd.service.d/gd-data.conf` (`RequiresMountsFor=/data`) ekle.
   - Geri dönüşe bu dosyanın silinmesini ekle.
   - Hedef düzen bölümüne (`:156`) yaz.
   - S5/R1'e `systemctl show -p RequiresMountsFor containerd docker` ekle.

3. [ORTA — ANAYASA §10 (runbook doğruluğu)] S2 `:283-286`, S4c `:331-336`, S4d `:345-366` — D1 ve D2 komutları aynı yapıştırma bloğunda.
   Kanıt:
   - Runbook kuralı "her blok tek tek yapıştırılır" (`:202`). Ama S4d bloğu D1'de olduğu gibi yapıştırılırsa containerd satırları da koşar: `sed -i '1i root = "/data/containerd"'` ve `mv /var/lib/containerd …`.
   - D1'de bunlar planlanmamış bir yapılandırma değişikliğidir (containerd boş kökle başlar).
   - Kesinti penceresinde, yalnızca satır sonu yorumuyla ayrılmış dallar insan hatasına açık.
   Düzeltme: D2 satırlarını ayrı, başlıklı bloklara taşı (S2-D2, S4c-D2, S4d-D2); D1 bloğunda containerd satırı kalmasın.

4. [ORTA — ANAYASA §10 (kabul ölçütü)] `docs/planlar/GD.md:55`, `:182`, `:398`, `:462` — Kabul 6 (kök ≤ %20) S5'te ölçülemez.
   Kanıt: Eski model kopyaları (~57 GB) ve `/var/lib/docker.gd-eski` (ve D2'de containerd) S6'ya kadar kökte kalıyor. S5'te kök ~%85'te kalır. Buna karşın adım 2 ve Doğrulama, sunucu kaydına S5'te "kabul 1–6 satır satır" yazdırıyor.
   Düzeltme: Sunucu kaydı S5'te kabul 1–5'i, S6'dan sonra kabul 6'yı yazar. Kabul 6'ya "S6 sonrası" notu düşülür. Disk alarmının S6'ya kadar süreceği riske yazılır.

5. [ORTA — ANAYASA §9 (test davranışı ölçer); CI'da .env yok] Adım 3 test tasarımı (`docs/planlar/GD.md:190-192`).
   (a) `MODELS_DIR=/` durumu, `-ef` yerine dizgi karşılaştırması (`[[ / == "$MODELS_DIR" ]]`) yazılsa da geçer. Yani test aynı düğüm denetimini ölçmüyor. Gerçek arıza biçimi, kökü farklı bir yolda göstermek.
   Düzeltme: `tmp_path/link → /` sembolik bağı ile ek durum ekle. `-ef` bağı izler; dizgi karşılaştırması bu durumda düşer.
   (b) `infra/gpu/preflight.sh:6` `cd "$(dirname "$0")/.."` yapıyor ve `:79-80`'de gerçek `infra/.env.gpu`'yu okuyor. `test_docker_firewall.py` deseni ise "gerçek infra/.env hiç okunmaz" diyor.
   Düzeltme: Betik `tmp_path/infra/gpu/preflight.sh`'ye kopyalanıp oradan koşulsun.
   (c) "çıkış 1" doğrulaması ayırt edici değil: sahte ortamda başka HATA'lar da 1 verir. Ölçüt HATA satırının var/yok olmasıdır; plan bunu açık yazsın.

6. [DÜŞÜK — ANAYASA §10 (geri dönüş)] Geri dönüş `:420-421` — `mv /var/lib/docker.gd-eski /var/lib/docker` hedef dizin varsa kaynağı onun içine taşır ve geri dönüş sessizce bozulur.
   Düzeltme: Taşımadan önce `[[ ! -e /var/lib/docker ]] || { echo DUR; … }` denetimi; containerd için de aynısı.

7. [DÜŞÜK — ANAYASA §10 (runbook doğruluğu)] S4b `:316`, S4d `:345,356` — `$STAMP` yalnızca 4a'da `source ~/gd-geri.txt` ile yükleniyor. Yeni kabukta boş kalır; o zaman yedekler `/etc/fstab.gd-` adını alır. Geri dönüş tutarlı kalır ama kayıt belirsizleşir.
   Düzeltme: Her S4 bloğu `source ~/gd-geri.txt; : "${STAMP:?}"` ile başlasın.

8. [DÜŞÜK — ANAYASA §10 (risk 3)] S4e `:378-379` — Güvenlik duvarı denetimi `make gpu-up`'tan sonra yapılıyor. `HISAR-FW` düşmüşse portlar denetime kadar süzgeçsiz kalır.
   Düzeltme: Docker başladıktan sonra, `gpu-up`'tan önce `make firewall-status` (gerekirse `make gpu-firewall`), ardından `gpu-up`.

Doğrulananlar (bulgu değil):
- TL onay satırı commit'te var. Planı commit'ten (`git show fb4fc2e5`) kendim okudum.
- `/data/models` tüketicilerini yeniden ölçtüm (`git grep -n "/data/models" -- infra backend docs ':!docs/planlar' ':!docs/denetim'`). Planın listesine ek olarak yalnızca yorum satırları çıktı: `infra/compose.gpu.yml:11`, `infra/models.toml:54`, docs/15'in diğer satırları. Yol aynı kaldığı için hepsi değişmez; "kod değişmez" iddiası doğru.
- Docker `data-root` ve containerd `root` iddiasını docs.docker.com › Engine › Daemon'dan doğruladım.
- Proje adı iki compose dosyasında da `name: hisar-gpu`; S5'te yalnızca models dosyasıyla `ps` doğru projeyi görür. `make gpu-down` yalnızca model servislerini kapatır; plan bunu doğru anlatıyor.
- `fetch-models.sh:50` her modelde `config.json` istiyor; S0/S2'deki `config.json` taraması depo değişmeziyle tutarlı.
- `[[ / -ef … ]]` aynı aygıt + aynı düğüm denetimidir (bash); bugünkü düzende HATA verir.
- Veri silme (S1 biçimlendirme, S6) ayrı TL onayına bağlı. Eski kopyalar S6'ya kadar yerinde. S6 önce ölçüyor, `-ef` ile aynı dosya olmadığını denetliyor, `--one-file-system` kullanıyor.
- Yeni test dosyası pyright kapsamında değil (tests hariç). Test sahibi kuralı uyuyor (devops yazar, team-workflow › Testi kim yazar).
- Kural kapsamı, şema, dış yüzey ve saklanan ad değişmiyor.

Şartların durumu (önceki kayıt varsa): ilk tur, önceki kayıt yok.

TESLİM NOTLARI: — (yalnızca UYGUN'da; yukarıdaki 5. bulgu bir sonraki turda teslim notuna dönüştürülebilir)

ÖNERİLER (karar etkilemez):
- Security `nodev`/`nosuid` isterse (S3), K2 gereği aynı bölüm Docker `data-root`'unu da taşıyor. Seçeneklerin konteynerlere etkisi S5'te `make gpu-smoke` ile ölçülsün; `noexec` uygulanmasın. Seçenek eklemek güvenlik konusudur; yönetici kararı yerine security kaydında açık yazılsın.
- Q4 için depoda iz yok (`docs/planlar`'da Q4 planı yok; `docs/09-yol-haritasi.md:147` yalnızca `trust_remote_code`'dan söz ediyor). "Kabul 2'den sonra" giriş şartı sunucu kaydına satır olarak yazılsın; yalnızca yöneticiye not olarak kalmasın.
- Adım 3'ten sonra yeni `preflight.sh` GPU sunucusuna `make gpu-bundle` ile gider. Sunucuda bir kez `make gpu-preflight` koşulup yeni denetimin yeni düzende geçtiği kayda girsin. Başarı durumunda bir `ok` satırı da betiğin OK/HATA düzenine uyar.
- S1'de `/dev/sdb` yerine S0'da kaydedilen `/dev/disk/by-id/…` yolu kullanılabilir (aygıt adı açılışta değişebilir; boşluk denetimi zaten koruyor).

İlgili dosyalar: `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/docs/planlar/GD.md`, `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/infra/gpu/preflight.sh`, `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/docs/15-gpu-kurulum.md`, `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/infra/compose.gpu.models.yml`, `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-gd/backend/tests/test_docker_firewall.py`.

Koşulan testler: koşulmadı. Tasarım kapısında kod yok; ölçüm `git grep`, dosya okuma ve birincil kaynaklarla (docs.docker.com daemon, freedesktop systemd.mount) yapıldı.
Doğrulanamayan risk:
- D2'de containerd `root` değiştirilip içerik rsync ile taşındıktan sonra Docker (containerd image store) imajları eksiksiz görür mü? Docker belgesi yalnızca ayarı anlatıyor, içerik taşımayı anlatmıyor. S4d'deki imaj sayısı denetimi ve geri dönüş bu riski karşılıyor.
- `/` sahipliği çıkarımı şu varsayıma dayanıyor: plandaki "`/data/models` yzgpu sahipli" ölçümü bağlama noktası üzerinden alındı (`ls -la /data` ya da `stat`). S0'daki `stat /` bunu kesinleştirir.
