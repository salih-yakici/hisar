# VS — GPU sunucusundaki vLLM konteynerlerini sertleştirme (yetki yok, dışarı çıkış yok)

**Durum: sürüm 1 (2026-12-07). TL onayı ve denetmen tasarım kapısı bekliyor.** Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (aynen, yöneticinin görev özetinden):** "çok basit, temel şeyler". Q4'ün S3 geçişinden önce: GPU
sunucusundaki vLLM konteynerlerinde dış ağa çıkış kısıtı, `cap_drop`, `no-new-privileges`.

**Ne:** GPU sunucusundaki bütün model konteynerleri (VoxCPM2 dahil) ve iki araç konteyneri:
1. Linux yetkileri kapatılır, yetki yükseltme kapatılır.
2. Model konteynerleri kendi ağına alınır. Sunucunun güvenlik duvarı bu ağdan dışarı açılan yeni bağlantıyı düşürür.
   Dış ad çözümü de kapatılır.
3. Uygulama sunucusunun modellere gelen istekleri ve yanıtları bugünkü gibi çalışır.

**Neden:** Qwen4 modeli açılırken modelin deposundaki Python kodu çalışıyor. Bugün model konteynerleri:
- tam root yetkisiyle çalışıyor;
- internete ve iç ağa serbestçe çıkabiliyor (güvenlik duvarı yalnızca gelen trafiği kesiyor).

GD planı ve iki Q4 güvenlik kaydı bunu S3'ün önkoşulu yaptı.

**Kapsam dışı:**
- salt okunur kök dosya sistemi (vLLM önbellek yazar; "temel" dışında);
- paylaşımlı bellek ayarının değişmesi;
- ağ ekibinin VLAN kuralı (docs/17 açık soru 7);
- uygulama sunucusu;
- izleme konteynerleri;
- model ve imaj değişikliği.

**Kararlar (yönetici kararı; TL sorusu yok):**
- **Y1 — Dışarı çıkış nasıl kesilir?** Seçilen: modeller adı sabit bir ağa alınır, sunucu güvenlik duvarı
  (`make gpu-firewall`) bu ağdan dışarı yeni bağlantıyı düşürür. Reddedilen: Docker'ın "iç ağ" seçeneği. Denendi:
  modelin portu dışarıdan erişilemez hâle geliyor, uygulama sunucusu modele ulaşamaz.
- **Y2 — Hangi dalda?** Seçilen: kendi dalı (`claude/vs`, main'den); main'e alınıp sunucuda Q4'ten **önce** ayrı kısa
  pencerede açılır, sonra Q4 dalı main'i alır. Reddedilen: Q4 dalına koymak. O durumda sertleştirme Qwen4 geçişiyle
  aynı pencereye düşer, sorun çıkarsa nedenin hangisi olduğu ayrılmaz ve Q4'ün "önkoşul sunucuda" şartı sağlanmaz.
- **Y3 — Model araç konteyneri (ağırlık dönüştürme).** Seçilen: o da yetkisiz; tek istisna dosya izni aşma yetkisi
  (model klasörü kullanıcıya ait, araç root olarak yazıyor; bu yetki olmadan dönüştürme bozulur). Konteynerin ağı zaten
  yok, yalnızca model klasörünü görüyor.

**Onayla birlikte kabul ettiğiniz tek süreç istisnası:** Adım 1'de üreteçle birlikte üretilen
`infra/compose.gpu.models.yml` de aynı commit'e girer (dosyanın sahibi devops; testler ikisinin aynı anda değişmesini
şart koşuyor). Plan onayı sözünüz bu istisnanın sözü olarak `docs/denetim/<tarih>-tl-karar-vs-uretilen-compose.md`'ye
yazılır.

**Kabul ölçütü:**
1. Üretilen compose'daki bütün model servisleri için testle denetlenir:
   - yetkiler kapalı, yetki yükseltme kapalı;
   - kendi ağında, dış ad çözümü kapalı;
   - iki araç konteyneri de yetkisiz (dönüştürme aracında yalnızca dosya izni yetkisi var).
2. GPU sunucusunda, konteynerin içinden ölçülür:
   - yetki 0, yükseltme kapalı;
   - internete ve uygulama sunucusuna bağlantı ve dış ad çözümü başarısız;
   - güvenlik duvarının "düşürülen" sayacı açılıştan ve duman testinden sonra 0 (0 değilse açıklanır).
3. Bütün modeller sağlıklı. Konuşma sentezi dahil duman testi ve uygulama sunucusundan model denetimi geçer.
4. Q4 dalı main'i alır, üretilen dosya `models.toml` ile eşit (test).

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | platform-engineer (security onayı) | Üreteç: yetki, yükseltme, ağ, ad çözümü; üretilen dosya; test; docs/08 cümlesi |
| 2 | devops (security onayı) | Güvenlik duvarı: model ağından dışarı yeni bağlantı yok; test; docs/08, 15, 17 |
| — | TL | Teslim kapısından sonra main'e alma; GPU'da VS-S0–S2 |
| 3 | devops | Q4 dalı main'i alır, üretilen dosya `make models` ile |

**Risk:**
- vLLM'in yetkisiz çalışmadığı bir yol olabilir. Ölçüme göre gerekmiyor; S1'de modeller kapatılmadan, yeni ayarla tek
  seferlik GPU denemesi yapılır. Geçmezse pencere açılmaz.
- VoxCPM2 açılışta dışarıdan bir şey indiriyorsa artık indiremez. Sayaç ve duman testi bunu S2'de gösterir; geri dönüş
  tek komut.
- Pencerede modeller yeniden yüklenir (≈ 10 dk kesinti, duyurulu).

## Teknik ek

### Bugün (ölçüldü)

Ölçüm main @ 1a7f5c32 ve wt-q4 @ 04dc51bb (claude/q4).
- **Üreteç `backend/modules/inference/adapters/gpu_compose.py`** (90 satır), `render_gpu_compose`:
  - model servisi başına `ipc: host`, `ulimits` (`memlock: -1`, `stack`), `/data/models:/models:ro`,
    `HF_HUB_OFFLINE=1`, `VLLM_NO_USAGE_STATS=1`, `VLLM_API_KEY`, `ports: ${HOST_IP}:<port>:8000`, nvidia aygıt rezervi,
    `curl localhost:8000/health` sağlık denetimi;
  - `cap_drop`, `security_opt`, `networks`, `dns` **yok**; servisler `hisar-gpu` projesinin varsayılan ağında;
  - `gpu-test` (`network_mode: none`, `nvidia-smi`) ve `model-tools` (`network_mode: none`, `python3`,
    `/data/models:/models` yazılabilir) yetkisiz değil.

  Üreteç iki dalda aynı (`diff` boş).
- **Üretilen `infra/compose.gpu.models.yml`:**
  - main: 300 satır, 5 model servisi (`vllm-qwen3-8-27b`, `vllm-bge-m3`, `vllm-qwen3-reranker-0-6b`,
    `vllm-whisper-large-v3-turbo`, `vllm-voxcpm2`) ve 2 araç;
  - claude/q4: `vllm-qwen4-35b-a3b` (`--trust-remote-code`) ilk servis.

  VoxCPM2 kendi imajıyla (`hisar-voxcpm2:2.0.3`, taban `vllm/vllm-omni:v0.26.0`, `infra/gpu/voxcpm/Dockerfile`), komut
  `vllm serve … --omni`.
- **`infra/compose.gpu.yml`:**
  - izleme servisleri varsayılan ağda; `alloy` uygulama sunucusundaki Loki'ye çıkmak zorunda (`LOKI_PUSH_URL`), bu
    yüzden varsayılan ağ kısıtlanamaz;
  - `docker-api` ve `alloy` zaten `cap_drop: [ALL]` + `no-new-privileges`;
  - model servislerine ad üzerinden bağlanan servis yok (`git grep -n "vllm-\|8000" -- infra/compose.gpu.yml
    infra/observability/alloy/gpu.alloy infra/gpu/smoke.py` boş).
- **`infra/host/docker-firewall.sh`** (135 satır):
  - `chain_rules gpu` yalnızca gelen kural yazar (`allow_only`: `-i $IF … --ctorigdstport`);
  - zincirin ilk kuralı `-A HISAR-FW -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN`;
  - tek `iptables-restore --noflush`;
  - başlık yorumu: "yalnızca dış arayüzden gelen trafiğe uygulanır".

  Testi `backend/tests/test_docker_firewall.py` (184 satır, sahte iptables).
- **Testler:**
  - `backend/tests/modules/inference/test_models.py`: main'de 315, q4'te 339 satır; `render_gpu_compose`'u test eder,
    `test_generated_files_match_models_toml` üretilen dosyanın eşitliğini şart koşar;
  - `backend/tests/test_compose_hardening.py` 389 satır (400 sınırına 11 satır); GPU modellerini yalnızca sağlık
    denetimi için okur. Sertleştirme testi buraya sığmaz, üretecin test dosyasına girer.
- **CI:** `.github/workflows/ci.yml:259` `docker compose --env-file .env.gpu.example -f compose.gpu.yml -f
  compose.gpu.models.yml config -q`.
- **Kaynak şart:**
  - GD planı (claude/gd, "Q4'e devredilen" TN3): (2) dış çıkış kısıtı, (3) `cap_drop` ve `no-new-privileges`
    (`model-tools` dahil); "`noexec` Python `import`'una karşı koruma değildir";
  - `docs/denetim/2026-12-05-q4-security.md` (Doğrulanamayan risk, "Konteynerden dışarı çıkış serbest");
  - `docs/denetim/2026-12-06-q4-security-2.md` ("önkoşul sunucuda yoksa S3 başlamaz");
  - Q4 planı S3 önkoşulu.
- **Belgeler:**
  - docs/08:92 "İnternete çıkış gerekmez (`HF_HUB_OFFLINE=1`)";
  - docs/08:569–575 güvenlik duvarı paragrafı;
  - docs/08 ağ tablosunda "GPU → dışarı | 443 | Yalnızca model indirirken";
  - docs/15:431 "İnternete çıkış kapatılabilir";
  - docs/17 §4.2 ve §9 madde 7 (dışarı çıkış serbest mi).

### Hazır çözüm notu (§6)

Yerel denemeler Docker 29.0.1'de yapıldı (Docker Desktop, Linux motoru), depo dışında
(`scratchpad/vs-deneme/compose*.yml`), `nginx:alpine` ile. DOCKER-USER denemesinin kuralı deneme sonunda silindi,
zincir eski hâline döndü.

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yetkisiz konteyner | Compose `cap_drop: [ALL]` + `security_opt: ["no-new-privileges:true"]`. Kendi emsalimiz: `infra/compose.yml` `x-hardened`, `test_app_containers_are_hardened`, GPU'da `docker-api` / `alloy` | Aynı mekanizma. `read_only` kapsam dışı (TL "temel"; vLLM `/root/.cache` ve `/tmp` yazar) |
| vLLM'in gerçekten gereken yetkileri | `memlock: -1` sınırını dockerd konteyner kurulurken koyar. mlock(2): "Linux 2.6.9'dan beri yetkisiz süreç RLIMIT_MEMLOCK'a kadar kilitleyebilir", sabitlenmiş bellek için `CAP_IPC_LOCK` gerekmez. `ipc: host` (paylaşımlı bellek) yetki istemez, korunur. NVIDIA aygıt düğümleri 0666; toolkit kancası konteynerde değil host'ta koşar. Önbellek root'un kendi dizininde, sahip eşleştiği için `DAC_OVERRIDE` gerekmez | `cap_add` yok. GPU'lu yerel deneme yapılamadı: kanıt S1'deki tek seferlik `run` (yeni ağ ve yetkilerle `torch.cuda` + `vllm._C`), iki imaj için (vllm-openai, vllm-omni) |
| `model-tools` dönüştürmesi | `fetch-models.sh:69` araç root olarak `/models/<dir>/model.safetensors` yazar; klasör kullanıcıya ait, 755 (GD: `install -d -o "$USER" -m 755 /data/models`). (a) `user:` + yeni `.env.gpu` değeri; (b) `cap_add: [DAC_OVERRIDE]` | (b): yeni ayar yok; ağ yok, bağlı tek klasör model klasörü. Bugünkü davranış (root sahipli çıktı) değişmez |
| Dışarı çıkış | (a) Ağda `internal: true`. Deneme: yayımlanan port `000` (erişilemez), çıkış "Network unreachable". LiteLLM modele `HOST_IP:port`'tan ulaşır, **elenir**. (b) `com.docker.network.bridge.gateway_mode_ipv4: isolated`. Deneme: daemon "can only be used for an internal network", **elenir**. (c) Adı sabit köprü (`com.docker.network.bridge.name: hisar-models`) + mevcut `HISAR-FW` zincirine `-i hisar-models ! -o hisar-models -j DROP`. Deneme: çıkış zaman aşımı, yayımlanan port `200`, sağlık denetimi `healthy`, DROP sayacı 5. (d) VLAN ACL: ağ ekibinin işi (docs/17 soru 7) | (c). Docker'ın kullanıcıya ayırdığı zincir ve kendi betiğimiz (ADR-035), yeni araç yok. Yanıtlar ilk kuraldaki `ESTABLISHED,RELATED → RETURN` ile geçer. Uygulama sunucusundan gelen yol (FORWARD) Desktop'ta temsil edilmez → S2 `make gpu-check` |
| Dış ad çözümü | Gömülü DNS (127.0.0.11) DROP kuralından sonra da dış adı çözdü (deneme), kanal açık kalıyor. Compose `dns: ["127.0.0.1"]` (Docker'ın `dns` seçeneği: gömülü sunucunun dış çözücüsü). Deneme: dış ad "çözülemedi", servis adı "çözüldü", port `200` | `dns: ["127.0.0.1"]`. GPU sunucusunda 127.0.0.1:53'te dinleyen yok (docs/17 §5.2: çözücü 127.0.0.53). Kanıt S1'de `getent hosts huggingface.co` başarısız. **Yama değildir, çünkü** Docker'ın belgeli seçeneğidir: "dış çözücü yok" yapılandırmayla söylenir, iç ad çözümü (gömülü DNS, `localhost` `/etc/hosts`'tan) sürer |
| Köprü adı tek yerde | Betik compose'u okusun / iki değişmez + test | İki değişmez (`gpu_compose.py`, `docker-firewall.sh`), adım 2 testi compose'dan okuyup betiğin kuralıyla karşılaştırır (ayrıştırma kodu yok) |

Ortak yardımcı aranması (§6 madde 0): `backend-gates` › Ortak yardımcılar tablosunda compose / güvenlik duvarı
yardımcısı yok. Mevcut kod `gpu_compose.render_gpu_compose` ve `docker-firewall.sh chain_rules`, ikisi de
genişletilir; yeni yardımcı yok.

### Etki haritası (§10)

Arama: `git grep -n "compose.gpu.models\|render_gpu_compose\|gpu_compose\|docker-firewall\|chain_rules" -- backend infra docs .github .claude`

| Ad | Değişiklik | Tüketiciler | Adım / sahip |
|---|---|---|---|
| `render_gpu_compose` (çıktı) | davranış: servislere `cap_drop`, `security_opt`, `networks: [models]`, `dns`; üst düzey `networks.models`; araçlara `cap_drop` / `security_opt` | `infra/compose.gpu.models.yml` (üretilen, devops; TL istisnası) · `test_models.py` (`test_generated_files_match_models_toml`, yeni test) · `test_compose_hardening.py` (sağlık denetimi, değişmez: alan eklenir) · `test_images_pinned.py` (imaj değişmez) · `.github/workflows/ci.yml:259` `config -q` (yerelde koşulur, dosya değişmez) · `infra/Makefile` `gpu-pull` / `gpu-models-up` / `gpu-up` (değişmez; `run` / `up` ağı kendisi kurar) · `infra/gpu/fetch-models.sh:69` `model-tools` (değişmez, `DAC_OVERRIDE` ile yazar) · docs/08:92 | 1, platform-engineer |
| `render_gpu_compose` (claude/q4 kopyası) | aynı çıktı, Q4'ün `models.toml`'uyla | `infra/compose.gpu.models.yml` (q4) | 3, devops |
| `docker-firewall.sh chain_rules gpu` | davranış: `hisar-models` köprüsünden dışarı yeni bağlantı DROP; özet satırı | `make gpu-firewall` (Makefile:238, değişmez) · systemd birimi (aynı betik) · `test_docker_firewall.py` · docs/08:569–575 ve ağ tablosu · docs/15:431 · docs/17 §4.2, §9 madde 7 · `gpu-bundle` dosya listesi (değişmez, betik zaten içinde) | 2, devops |
| `.claude/agents/devops.md:124`, `.claude/agents/security.md:116` | — | Değişmez, çünkü dosya düzenini ve `VLLM_API_KEY` şartını anlatıyorlar, sertleştirme listesi yok | — |
| Q4 planı (`docs/planlar/Q4.md` ADR-026 eki metni "konteyner önkoşulları <iş>") | — | Değişmez, çünkü Q4 kabul kaydında yönetici "VS" yazar; kapanmamış başka planın metni bu planın işi değil | — |

### Tasarım

Modül: inference (üreteç, adaptör) ve altyapı (host betiği). Sözleşme, veri modeli, API, olay değişmez.

**Adım 1, üreteç (`gpu_compose.py`):**
- Değişmez `MODELS_BRIDGE = "hisar-models"`: Linux arayüz adı ≤ 15 karakter; adım 2 testi okur.
- Her model servisine şunlar eklenir:

  ```yaml
  cap_drop: [ALL]
  security_opt: ["no-new-privileges:true"]
  networks: [models]
  dns: ["127.0.0.1"]      # dış ad çözümü yok; iç ad gömülü DNS'ten
  ```

- Üst düzeye `networks: {models: {driver_opts: {com.docker.network.bridge.name: hisar-models}}}` eklenir (proje adı
  `hisar-gpu`, ağ `hisar-gpu_models`). `compose.gpu.yml`'in `dockerapi` ağıyla birleşir, çakışmaz.
- `gpu-test`: `cap_drop: [ALL]`, `no-new-privileges`. `model-tools`: aynısı + `cap_add: [DAC_OVERRIDE]`.
  Ağları zaten `none`.
- Yorum satırı gerekçeyi verir (GD TN3, Q4 uzak kodu; dışarı çıkış kuralı `host/docker-firewall.sh`).

**Adım 2, güvenlik duvarı (`docker-firewall.sh`):**
- `MODELS_BRIDGE=hisar-models` değişmezi.
- `chain_rules gpu` dalının başına, port döngüsünden önce şu satır eklenir:

  ```text
  -A HISAR-FW -i hisar-models ! -o hisar-models -j DROP
  # hisar-models → dışarı yeni bağlantı yok (vLLM, VS)
  ```

- Zincirin ilk kuralı (`ESTABLISHED,RELATED → RETURN`) yanıtları geçirir. Gelen kurallar `-i $IF` olduğu için
  etkilenmez.
- Köprü henüz yoksa iptables arayüz adını metin olarak eşler, kural geçerlidir. Bu yüzden sıra güvenlik duvarı → `gpu-up`.
- `app` rolü değişmez. Başlık yorumu güncellenir: "gelen trafiğe" + "GPU'da model köprüsünden dışarı".

**Veri akışı (değişmeyen):** LiteLLM (uygulama sunucusu) → `HOST_IP:<port>` → DNAT → FORWARD (`-i $IF`, `allow_only`)
→ `hisar-models` → vLLM. Yanıt `ESTABLISHED`. Sağlık denetimi konteyner içinde `localhost`. Prometheus kazıması gelen
yönde. Alloy logları Docker API'den okur, model ağına girmez.

**Bilinen kalan risk (security danışmasına girdi):**
- Konteynerden GPU sunucusunun kendisine giden trafik INPUT zincirindedir, bu kural kapsamaz: SSH 22 anahtarlı;
  host'un çözücüsü 127.0.0.53'te, konteyner ağından erişilemez.
- IPv6 köprüde kapalı (Docker varsayılanı).
- `ipc: host` korunur (kapsam dışı).
- Asıl ağ katmanı kuralı docs/17 soru 7.

**Dosyalar:**
- `backend/modules/inference/adapters/gpu_compose.py`
- `infra/compose.gpu.models.yml` (üretilen)
- `backend/tests/modules/inference/test_models.py`
- `infra/host/docker-firewall.sh`
- `backend/tests/test_docker_firewall.py`
- `docs/08-dagitim.md`, `docs/15-gpu-kurulum.md`, `docs/17-ag-mimarisi.md`

### Adımlar (adım başı commit)

**Adım 1 — platform-engineer** (danışılan devops; **security onayı commit öncesi**, `Güvenlik danışması:` satırı).

Dosyalar:
- `backend/modules/inference/adapters/gpu_compose.py`;
- `infra/compose.gpu.models.yml`: `make models` çıktısı, elle düzenlenmez. İleti satırı: `TL istisnası: <tarih> —
  "<plan onayı sözü>" — infra/compose.gpu.models.yml (sahip: devops, danışıldı; kayıt
  docs/denetim/<tarih>-tl-karar-vs-uretilen-compose.md)`;
- `backend/tests/modules/inference/test_models.py`;
- docs/08:92 cümlesi: "vLLM konteynerleri yetkisiz (`cap_drop: [ALL]`, `no-new-privileges`), kendi `models` ağında,
  dış ad çözümü kapalı (`gpu_compose.py`)".

Test (§9 birim; kırmızı örnek bugünkü üreteçte kırılır): `test_gpu_services_are_unprivileged_and_isolated`, `RAW`
üzerinden `render_gpu_compose`. Denetlenenler:
- her `vllm-*` servisinde `cap_drop == ["ALL"]`, `cap_add` yok, `"no-new-privileges:true" in security_opt`,
  `networks == ["models"]`, `dns == ["127.0.0.1"]`, `privileged` yok;
- `networks.models.driver_opts["com.docker.network.bridge.name"] == MODELS_BRIDGE`;
- `gpu-test`: `cap_drop == ["ALL"]`, `cap_add` yok;
- `model-tools`: `cap_add == ["DAC_OVERRIDE"]`, ikisinde de `network_mode == "none"` ve `no-new-privileges`;
- `standby` modelli bir katalogda (`_standby`) aynı kurallar: servis olmayan model kural dışı kalmaz.

Hedefli koşu:

```bash
uv run --frozen pytest -q tests/modules/inference tests/contracts/inference tests/test_compose_hardening.py tests/test_images_pinned.py tests/test_architecture.py tests/test_modules.py
```

Ayrıca `infra`'da CI satırı (`DOCKER_GID=999 VLLM_API_KEY=ci docker compose --env-file .env.gpu.example -f
compose.gpu.yml -f compose.gpu.models.yml config -q`) ve `-f compose.gpu.models.yml` tek başına `config -q`; ruff
(`backend`, `../evals ../infra`).

Belge: docs/08 (aynı commit).

**Adım 2 — devops** (**security onayı commit öncesi**). Adım 1'den sonra, çünkü test adım 1'in compose'unu okur.

Dosyalar:
- `infra/host/docker-firewall.sh`;
- `backend/tests/test_docker_firewall.py`: dizin test-engineer'ın, testi değişikliği yapan yazar, desen değişmez;
  danışılan test-engineer.

Test (birim, sahte iptables):
- `gpu` restore girdisinde DROP satırı var, `ESTABLISHED` satırından sonra, son `RETURN`'dan önce;
- `app` girdisinde yok;
- köprü adı `compose.gpu.models.yml` `networks.models.driver_opts`'tan okunur, kuraldakiyle eşit;
- mevcut testler yeşil.

Hedefli koşu:

```bash
uv run --frozen pytest -q tests/test_docker_firewall.py tests/modules/inference/test_models.py
```

Ayrıca CI satırı `cd infra && bash -n host/docker-firewall.sh && shellcheck -S error -x -P host host/*.sh` (ci.yml:260–263) ve ruff.

Belge (aynı commit):
- docs/08:569–575: "GPU'da model köprüsünden (`hisar-models`) dışarı yeni bağlantı düşürülür";
- docs/08 ağ tablosu "GPU → dışarı": model konteynerleri hiçbir zaman, sunucu yalnızca model indirirken;
- docs/15:431 "kapatılabilir" → "`make gpu-firewall` ile kapalı";
- docs/17 §4.2 tablo altına bir cümle, §9 madde 7'ye "GPU model konteynerleri için sunucu içinde kapalı (VS); ağ
  katmanı sorusu sürer".

**Hat sonu:** reviewer (toplu), teslim kapısı (auditor), TL onayıyla push ve main'e alma.

**Sunucu adımları (TL, GPU sunucusu, main; Q4 S0'dan önce):**
- **VS-S0 (kesintisiz):**
  - `docker version --format '{{.Server.Version}}'` ve `docker info | grep -i firewall`: iptables arka ucu
    beklenir; nftables ise dur, devops'a dön;
  - `sudo iptables -L HISAR-FW -n -v` (önceki hâl).
- **VS-S1 (kesintisiz; servisler eski ayarla çalışmaya devam eder):**
  - `git pull` (main) → `make gpu-firewall` → `make firewall-status`: `hisar-models` DROP satırı görünür.
  - Yeni ağ ve yetkilerle tek seferlik denemeler (`run` port yayımlamaz, çalışan servise dokunmaz):
    - `C="docker compose --env-file .env.gpu -f compose.gpu.models.yml run --rm --no-deps"`
    - GPU: `$C --entrypoint python3 vllm-qwen3-8-27b -c "import torch, vllm._C; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0))"`,
      aynısı `vllm-voxcpm2` için (vllm-omni imajı).
    - Yetki: `$C --entrypoint grep vllm-bge-m3 -E 'CapEff|NoNewPrivs' /proc/self/status` → `0000000000000000` / `1`.
    - Ad: `$C --entrypoint getent vllm-bge-m3 hosts huggingface.co` → çıkış ≠ 0.
    - Çıkış: `$C --entrypoint curl vllm-bge-m3 -sS -m 5 -o /dev/null http://1.1.1.1/` ve
      `… http://<APP_HOST_IP>:3100/ready` → ikisi de hata (zaman aşımı).
  - Biri tutmazsa dur. Pencere açılmaz; geri almak için `git checkout <önceki-sha> -- infra/host/docker-firewall.sh &&
    make gpu-firewall`.
- **VS-S2 (duyurulu pencere ≈ 10–15 dk):**
  - `make gpu-up`: model konteynerleri yeni ağ ve yetkiyle yeniden kurulur. Sonra `make gpu-ps` (hepsi sağlıklı) →
    `make gpu-smoke` (bütün modeller, TTS → STT dahil) → uygulama sunucusundan `make gpu-check`.
  - `docker inspect -f '{{.Name}} {{.HostConfig.CapDrop}} {{.HostConfig.SecurityOpt}} {{.HostConfig.Dns}}' $(docker ps -q --filter name=vllm-)`.
  - `sudo iptables -L HISAR-FW -n -v`: DROP sayacı 0. 0 değilse `make gpu-logs` ile kaynağı bulunur, security'ye
    gider; duman geçtiyse servis açık kalır, kabul açıklamayla.
- **Geri dönüş:** `git checkout <önceki-sha> -- infra/compose.gpu.models.yml infra/host/docker-firewall.sh && make
  gpu-firewall && make gpu-up`, sonra `git checkout main -- …` (düzeltme commit'ine kadar).
- Yönetici sunucu kaydını yazar: `docs/denetim/<tarih>-vs-sunucu-kaydi.md`, kabul 2–3 satır satır.

**Adım 3 — devops** (claude/q4 dalında; VS main'de ve VS-S2 kabul edildikten sonra):
- `git merge main`; çakışan `infra/compose.gpu.models.yml` `make models` ile yeniden üretilir, elle çözülmez.
- Koşu: `uv run --frozen pytest -q tests/modules/inference tests/test_docker_firewall.py tests/test_compose_hardening.py
  tests/test_images_pinned.py` ve CI `config -q` satırı.
- Q4 S1'deki GPU denetimi (`run --rm … vllm-qwen4-35b-a3b`) bundan sonra yeni ağ ve yetkilerle koşar: uzak kodlu
  imajın yetkisiz açıldığının kanıtı.
- Belge yok.

### Anayasa / ADR etkisi

- Anayasa: yok.
- **ADR-035 madde 6** "kurallar … yalnızca dış arayüze uygulanır" diyor; adım 2'den sonra eksik kalır. Ek taslağı
  (yürürlük TL onaylı commit ve anayasa değişikliği incelemesi; yönetici adım 2'den önce commit'ler):

  > **ADR-035 eki (VS, 2026-12-07).** GPU sunucusunda aynı zincir model konteynerlerinin köprüsünden (`hisar-models`)
  > dışarı yeni bağlantıyı da düşürür (Q4 uzak kodu, GD TN3). Yanıtlar `ESTABLISHED` kuralıyla geçer. Model
  > konteynerleri ayrıca `cap_drop: [ALL]`, `no-new-privileges` ve dış çözücüsüz (`dns: 127.0.0.1`). Docker iç ağı
  > (`internal: true`) yayımlanan portu kapattığı için seçilmedi.

### Doğrulama

- Adım başına hedefli koşular (yukarıda), `set -o pipefail`, çıkış kodu okunur.
- Teslim kapısından önce tek tam koşu (`backend-gates`): `uv run --frozen pytest -q`, iki ruff, `pip-audit.sh`,
  `tl_approval.py origin/main HEAD` tek başına.
- Ön yüz yok.
- Görsel doğrulama yok, E2E yok.
- Sunucu kanıtı: VS-S1 / S2 çıktıları sunucu kaydında.

### İzleme

| İstek | Madde |
|---|---|
| "dış ağa çıkış kısıtı" | Y1, Tasarım adım 2, VS-S1 çıkış ve ad denemesi, kabul 2 |
| "`cap_drop`, `no-new-privileges`" | Tasarım adım 1, test, VS-S1 yetki, kabul 1–2 |
| "voxcpm (vllm-omni) imajı da kapsamda" | Üreteç bütün servislere uygular; VS-S1 `vllm-voxcpm2` GPU denemesi; VS-S2 TTS dumanı |
| "vLLM'in gerçekten gereken yetkileri (IPC, shm) bozulmasın" | Hazır çözüm notu satır 2 (`ipc: host`, `memlock` korunur, `cap_add` yok); VS-S1 GPU denemesi |
| "hangisi vLLM ve sağlık kontrolü, HF_HUB_OFFLINE, nvidia runtime ile çalışır, birincil kaynakla" | Hazır çözüm notu (üç deneme, mlock(2), elenen iki seçenek) |
| "Doğrulama: S1'de GPU denetimi + duman" | VS-S1 (GPU denemesi), VS-S2 (`gpu-smoke`, `gpu-check`); Adım 3 → Q4 S1 |
| "çok basit, temel şeyler" | Kapsam dışı listesi (salt okunur kök, paylaşımlı bellek, VLAN); 2 kod adımı |
| GD TN3 (3) "`model-tools` dahil" | Y3, test |

### Sürüm geçmişi

- Sürüm 1 (2026-12-07): ilk sürüm.
