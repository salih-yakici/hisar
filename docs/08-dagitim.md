# Dağıtım

## Topoloji

| Sunucu | Çalışanlar |
|---|---|
| GPU sunucusu | Yalnızca vLLM container'ları + node-exporter |
| Sanal sunucu (16 vCPU, 32 GB) | Diğer her şey |

GPU sunucusunda başka hiçbir şey çalışmaz. Sürücü güncellemesi için yeniden
başlatıldığında portal ve gateway ayakta kalsın.

İkisi aynı VLAN'da, aralarında tüm portlar açık. Dışarıya yalnızca 443.

## GPU sunucusu kurulumu

Uygulama: `sudo bash infra/gpu/install-host.sh` (Docker CE, NVIDIA Container Toolkit, ayarlar) + sürücü
elle (`nvidia-driver-<sürüm>-server-open`, Hopper için açık modül); adım adım `docs/15-gpu-kurulum.md`.

```
Ubuntu 24.04 LTS
├── NVIDIA veri merkezi sürücüsü
├── nvidia-fabricmanager      ← sürücüyle BİREBİR aynı sürüm
├── nvidia-persistenced       ← enabled
├── nvidia-container-toolkit
└── Docker + Compose
```

Doğrulama:
```bash
nvidia-smi                              # 1 × H200, ~143 GB
nvidia-smi topo -m                      # tek kartta önemsiz
systemctl status nvidia-fabricmanager   # active
lsblk && df -h                          # /data/models bölümü
docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
```

`unattended-upgrades` KAPALI olmalı. Otomatik çekirdek güncellemesi NVIDIA
modülünü bozar ve sunucu GPU'suz açılır.

BMC/IPMI verilmiyor: sürücü güncellemesini mesai saatlerinde, sistem ekibi
ulaşılabilirken yap. Önceki çekirdeği GRUB listesinde bırak.

## GPU sunucusu: model kurulumu (ADR-026)

> Adım adım uygulama (paket, ön kontrol, indirme, kademeli açılış, duman testi, yerelden tünelle test):
> **`docs/15-gpu-kurulum.md`**. Bu bölüm başvuru içindir.

Modeller, adları, portları ve bellek payları `infra/models.toml`'da; vLLM servisleri ondan üretilir
(`make models` → `compose.gpu.models.yml`), izleme `compose.gpu.yml`'de. Elle `docker run` yok. Ağırlıklar
elle, resmî depolardan indirilir.

| Servis | Ağırlık (Hugging Face) | Ad (API, LiteLLM, vLLM) | Rol | Port | Pay |
|---|---|---|---|---|---|
| vllm-qwen4-35b-a3b | `Qwen/Qwen4-35B-A3B-FP8` (Apache-2.0, ~40 GB; Q4 denemesi, kendi vLLM imajı) | `hisar-qwen4-35b-a3b` | strong, medium, judge | 8008 | 0,71 |
| vllm-embedding | `BAAI/bge-m3` (MIT, 2,3 GB) | `hisar-bge-m3` | embedding | 8003 | 0,04 |
| vllm-reranker | `Qwen/Qwen3-Reranker-0.6B` (Apache-2.0, 1,2 GB) | `hisar-qwen3-reranker-0.6b` | reranker | 8004 | 0,03 |
| — (beklemede) | `Qwen/Qwen3.8-27B-FP8` (Apache-2.0, 31 GB) | `hisar-qwen3.8-27b` | — (Q4: `standby`, ağırlık diskte) | 8001 | — |
| — (beklemede) | `Qwen/Qwen3Guard-Gen-8B` (Apache-2.0, 16 GB) | `hisar-qwen3guard-8b` | — (Q4: `standby`, `guard` rolü yok) | 8005 | — |

Beklemedeki modeller GPU servisi üretmez, pay toplamına girmez; portları ayrılmış kalır (MY). Ses modelleri
(whisper 0,03, voxcpm2 0,11; ADR-088) ile açık pay toplamı 0,92 (≤ 0,92). İlk kurulumda `make gpu-ps` ile gerçek
kullanım ölçülür, paylar güncellenir.

**1. Ağırlıklar** (GPU sunucusunda, `/data/models` ayrı bölümde):
```bash
pip install -U "huggingface_hub[cli]"
cd /data/models
hf download Qwen/Qwen4-35B-A3B-FP8    --local-dir Qwen4-35B-A3B-FP8 --revision aeea6b313e3ce2b4df043194bcb0aa3a5a25ec9c  # MTP güncellemesi, 2026-12-07; önceki 4d35041f
hf download Qwen/Qwen3.8-27B-FP8      --local-dir Qwen3.8-27B-FP8      # beklemede (Q4); geri dönüş için diskte
hf download BAAI/bge-m3               --local-dir bge-m3 --exclude "onnx/*" "colbert*" "sparse*"
hf download Qwen/Qwen3-Reranker-0.6B  --local-dir Qwen3-Reranker-0.6B
hf download Qwen/Qwen3Guard-Gen-8B    --local-dir Qwen3Guard-Gen-8B    # beklemede (Q4)
```
bge-m3 yalnızca `pytorch_model.bin` (pickle) yayınlıyor: bir kez safetensors'a çevir, `.bin`'i sil
(vLLM önce safetensors'u yükler; pickle yüklemesi kod çalıştırma riski taşır):
```bash
python -c "import torch; from safetensors.torch import save_file; \
sd=torch.load('bge-m3/pytorch_model.bin', weights_only=True); save_file({k:v.contiguous() for k,v in sd.items()}, 'bge-m3/model.safetensors')" \
  && rm bge-m3/pytorch_model.bin
```
İndirilen her klasörün `LICENSE` dosyası yerinde kalır.

**2. Yapılandırma ve başlatma:**
```bash
cd infra && cp .env.gpu.example .env.gpu    # HOST_IP, LOKI_PUSH_URL, DCGM_EXPORTER_TAG (model ayarı yok)
make gpu-up && make gpu-ps                  # sağlıklı olana kadar (ilk yükleme ~10 dk)
```

**3. Ağ:** vLLM'de kimlik doğrulama yok. Portlar yalnızca özel IP'ye bağlı; güvenlik duvarında
`models.toml`'daki açık + beklemedeki model portları (`make gpu-firewall`), 9100, 9400, 12345 yalnızca uygulama
sunucusunun IP'sine açılır. İnternete çıkış gerekmez (`HF_HUB_OFFLINE=1`).
vLLM konteynerleri yetkisiz (`cap_drop: [ALL]`, `no-new-privileges`), kendi `models` ağında (köprü
`hisar-models`), dış ad çözümü kapalı (`dns: 127.0.0.1`; `gpu_compose.py`). Bu, dockerd'nin loopback adresli çözücüye
giden isteği host ad alanından iletmesine dayanır: host'ta 127.0.0.1:53 boş kalmalıdır (çözücü 127.0.0.53).

**4. Uygulama sunucusundan doğrulama:** `.env` içinde `MODEL_BACKEND=vllm` ve `GPU_HOST_IP` (LiteLLM GPU
sunucusuna `gpu-server` adıyla ulaşır), `make up`, `make models-sync`, sonra `make gpu-check` (LiteLLM
üzerinden her modele gerçek istek).

**Model ya da ad değişikliği:** `models.toml` → `make models` → GPU'da `make gpu-up`, uygulamada `update.sh`
(`make models-sync` + `make gpu-targets`). Müşteri API'de adı kullandığı için ad değişikliği önceden duyurulur.
**Ekle / aç / kapa / emekli** tek `state` satırıdır (`active` | `standby` | `retired`; ADR-026 eki); adımlar
docs/15 › Yaşam döngüsü. Sıra: açarken önce GPU, sonra uygulama; kapatırken önce uygulama (`update.sh` hedefi
kaldırır), sonra GPU'da `make gpu-up` (`--remove-orphans`: dosyadan çıkan servis kaldırılır).

Kritik noktalar:
- `ipc: host` — yoksa vLLM çöker
- `start_period: 600s` — erken sağlık kontrolü sonsuz yeniden başlatma döngüsü yaratır
- Tek kartta TP yok; payları birlikte hesapla (vLLM payı TOPLAM bellekten alır)
- vLLM bayraklarının tek kaynağı `infra/models.toml` (model başına `args`). Ana modelde düşünme kipi varsayılan kapalı
  (`--default-chat-template-kwargs`); görsel girdi (GR) yalnızca ana modelde açık: `models.toml` `vision` tablosu
  (istek başına 4 resim, kenar 2048, resim başına ~4098 jeton; sunucu adım 0) ve onunla tutarlı argümanlar
  (`--limit-mm-per-prompt` resim sayısı ve kenarı, video ve ses 0; `--allowed-media-domains hisar.invalid` ile http(s)
  adresli resim indirilmez, resim yalnızca `data:`; `--mm-processor-kwargs` piksel tavanı), tutarsızsa katalog
  açılmaz; tablosu olmayan sohbet modeli `--language-model-only` ile metin-tek. Q4 denemesinde araç çağrısı ve
  akıl yürütme ayrıştırıcıları `qwen4`, tokenizer modelin deposunda (`--trust-remote-code`, revizyon aeea6b31;
  MANIFEST.tsv ile denetlenir), n-gram tablosu GPU'da (`--engram-config`, TL kararı)
- Ağırlıklar imajda değil diskte: vLLM sürümü değişince yeniden indirme yok

## Sanal sunucu yığını

Tek `docker-compose.yml`: traefik, portal-api, rag-service, voice-service, agent-service,
ingest-worker, litellm, keycloak, postgres, redis, objectstore (RustFS), langfuse (+ langfuse-worker, clickhouse),
izleme (ADR-016): prometheus, loki, alloy, alertmanager, grafana, postgres-exporter, redis-exporter.
GPU sunucusunda ayrıca alloy (logları sanal sunucudaki Loki'ye iter), dcgm-exporter, node-exporter.

**Keycloak sürümü (DIS-1, 2026-12-31):** 26.8.3; Java'sı (21.0.13.1.2) CVE-2026-114938'e kapalı. İlk açılışta Keycloak
veritabanını göç ettirir; geri dönüş yalnız imajla olmaz (› Keycloak'ı geri alma).
- **Yönetim kapsamı:** yönetim API'si belirteçte `kc-admin-api` kapsamını ister, yoksa 401. `make kc-provisioner`
  master'daki `hisar-provisioner`'a, `make kc-sync-realms` her kurumdaki `hisar-realm-admin`'e atar; `update.sh` ikisini
  bu sırayla koşar. Bakım penceresi açılmadan duran güncellemede girişler çalışır, davet / rol / grup işlemleri güncelleme
  tamamlanana kadar hata verir.
- **Pencere dışı eşitleme:** çalışan portal-api eski belirteci önbellekten kullanır ve kurum yönetiminde 502
  `identity_unavailable` verir; portal-api yeniden kurulunca (`make up-app`) ya da en çok 5 dakikada düzelir. Bakım
  penceresinde portal zaten eşitlemeden sonra açılır.
- **Davet:** e-posta `VERIFY_EMAIL` ve `UPDATE_PASSWORD` eylemlerini birlikte taşır. Güncellemeden önce gönderilmiş açık
  davet yalnız parola eylemi taşır; kişi önce ikinci bir doğrulama e-postası alır. O bağlantıyı başka tarayıcıda açarsa
  adresi doğrulanır ama **parolası belirlenmemiş kalır**, giriş yapamaz. Güncellemeden sonra açık davetliler (parolası
  ve SSO bağı olmayan hesaplar) listelenir, her birine yeni e-posta gönderilir (7 gün geçerli; adresi doğrulanmış
  kişide doğrudan parola adımı açılır):
  ```bash
  cd ~/hisar/infra && docker compose --env-file .env -f compose.yml exec -T postgres psql -U hisar -d keycloak -tA <<'SQL'
  SELECT r.name, u.email FROM user_entity u JOIN realm r ON r.id = u.realm_id
  WHERE r.name LIKE 't-%' AND u.service_account_client_link IS NULL
    AND NOT EXISTS (SELECT 1 FROM credential c WHERE c.user_id = u.id AND c.type = 'password')
    AND NOT EXISTS (SELECT 1 FROM federated_identity f WHERE f.user_id = u.id) ORDER BY 1, 2;
  SQL
  make kc-setup-email t=<kurum> u=<e-posta>     # t: baştaki "t-" olmadan; "parola belirleme e-postası gönderildi" beklenir
  ```
  Yalnız SSO ile girecek davetli de listede görünür; ona gönderilmez.
- **SSO, `email_verified`:** OIDC sağlayıcısı `email_verified=false` gönderirse önceden bağlı ve doğrulanmış kişi de
  girişte doğrulama ekranında kalır; sağlayıcı `true` göndermeli.
- **SSO, SAML:** `ProxyRestriction` taşıyan yanıt varsayılan olarak reddedilir (26.8.3 kaynağında okundu, denenmedi).
- **SMTP:** `SMTP_STARTTLS=true` ise e-posta sunucusu StartTLS'i desteklemek zorunda (düz bağlantıya düşmez).
- **Güncellemeden sonra bak:** giriş, bir davet, varsa SSO; Loki'de `users.identity_remove_failed` (üyeliği kalkan ama
  Keycloak'tan silinemeyen hesap) satırı olmamalı.

26.7'den beri: kayıt formunda parola yok, kullanıcı e-postasını doğruladıktan sonra parolasını belirler; `start-dev`
yalnızca localhost'u dinler (`KC_HTTP_HOST=0.0.0.0`); organizasyona üye eklemek `manage-users` ister (`make kc-portal`
verir, ADR-015 eki); dış istekler yönlendirme izlemez.

**Keycloak sunucuda:** `start --optimized` (yerelde `start-dev`), `KC_HOSTNAME`
dış adres (`auth.` alt alan adı, ters proxy arkasında TLS), `COMPOSE_PROFILES`
boş (Mailpit yok), `KC_SMTP_*` kurumun SMTP'si. Realm `infra/keycloak/realm-hisar.json`
yalnızca ilk açılışta içe aktarılır (`IGNORE_EXISTING`); sonraki değişiklikler
yönetim API'si veya yeni dosya + bakım penceresiyle.

Alt alan adları: `api.` → litellm + agent-service + gömme + koruma API'si (guard-service), `portal.` → portal, `ops.` → operatör konsolu (ADR-029).

### Uygulama konteynerleri (1.2c)

| Servis | İmaj | Not |
|---|---|---|
| `portal-api` | `hisar-backend` (tek imaj, komutla seçilir) | uvicorn `--proxy-headers`; root olmayan kullanıcı |
| `agent-service` | `hisar-backend` | aynı imaj, farklı komut; master key YOK (Z4). Checkpointer (ADR-064): kiracı başına en çok 2 Postgres bağlantısı (`hisar_app`), boşta 60 sn sonra kapanır — runs-worker'da da aynı |
| `rag-service` | `hisar-backend` | `uvicorn apps.rag_service.main:app` (8200); iç `/search` servis belirteciyle (yalnızca iç ağ). Genel RAG API'si (M2, ADR-061): Traefik `api.*` altında yalnızca `/v1/collections`, `/v1/documents`, `/v1/search`, müşteri anahtarıyla; yükleme kendi nesne deposu kullanıcısıyla (`rag-docs`), hız sınırı kendi Redis kullanıcısıyla (`rag`, `rag:rl:*`), indeksleme işi DBOS kuyruğuna |
| `guard-service` | `hisar-backend` | `uvicorn apps.guard_service.main:app` (8500). Koruma Servisi (KS, ADR-104): LiteLLM'in geçit koruma ucu (Generic Guardrail API, `GUARD_GATEWAY_SECRET` ile `x-api-key`), iç uçlar (portal Dene'si ve durum, ops-api koruma modeli durumu; çağıran başına `GUARD_TOKEN_PORTAL` / `GUARD_TOKEN_OPS`, çağıranda `GUARD_SERVICE_URL` / `GUARD_SERVICE_TOKEN`, portal-api `GUARD_TIMEOUT_S` 15 sn), dış koruma API'si (Traefik `api.*` altında yalnızca `/v1/moderations` ve `/v1/guard/`, müşteri anahtarıyla). Profil ve anlamsal seçim harness'ın imzalı koruma belirtecinden (kasa `guard-agent` / `guard-runs`, guard-service yalnızca açık anahtarı okur). Yargıç çağrısı kurumun takımındaki kısa ömürlü anahtarla (litellm-admin'den `LITELLM_ADMIN_TOKEN_GUARD` ile; Redis `guard:chatkey:*` önbelleğinde kasa transit `call-keys` ile şifreli); LiteLLM ana anahtarı yok. Akış durumu kendi Redis kullanıcısıyla (`guard`, `guard:*`; metin saklanmaz). **Açık hata:** servis düşerse LiteLLM isteği korumasız geçirir (`fail_open`) — `restart` + sağlık denetimi, `ServiceDown` ve `GuardServiceUnreachable`; yargıç düşerse istek geçer, `unchecked` sayılır (`GuardJudgeUnavailable`). `GUARD_SERVICE_MEM_LIMIT` (512m) |
| `docgen-service` | `hisar-backend` | `uvicorn apps.docgen_service.main:app` (8600). Sunum motoru (SM, ADR-108; docgen modülü): kurum şablonunu işler (izin listeli paket denetimi, `.potx` çevirisi, logo) ve saklanan şablondan `.pptx` çizer (python-pptx). Güvenilmez dosya yalnızca bu süreçte açılır: yalnızca iç ağlar (`vault`, `db`, `objects`, `docgen`, `metrics`; `app` ağında değil), port yayını, Traefik etiketi ve çıkış ağı yok; model anahtarı, LiteLLM, Redis, Keycloak yok. Çağıranlar ve uçlar: portal-api şablon işleme / silme, agent-service ve runs-worker çizim; çağıran başına servis belirteci (`DOCGEN_TOKEN_PORTAL` / `_AGENT` / `_RUNS`, kasada; çağıranda `DOCGEN_SERVICE_URL` / `DOCGEN_SERVICE_TOKEN`) + kasada imzalı iş belirteci (`docgen-portal` / `-agent` / `-runs`, `aud = docgen-service`). Veritabanı kullanıcısı `hisar_svc_docgen-service` yalnızca `docgen` + `platform` (kısıt okuması); nesne deposu kullanıcısı `docgen` yalnızca `docgen` kovasının `docgen/` önekinde. `DOCGEN_SERVICE_MEM_LIMIT` (1g), `DOCGEN_SERVICE_CPUS` (2), `pids_limit` 128, `DOCGEN_MAX_CONCURRENCY` (2; üstü sırada bekler, `presentation_render_timeout_s` kısıtı), çağıranlarda `DOCGEN_TIMEOUT_S` (150 sn; portal-api, agent-service, runs-worker). Kurulum bayrağı `PRESENTATIONS_ENABLED` (varsayılan `false`; portal-api, agent-service ve runs-worker aynı değişkenden; `/auth/me` › `features.presentations`, kapalıyken `create_presentation` aracı hiçbir koşuya verilmez). Servis düşerse şablon yükleme ve sunum aracı `docgen_unavailable` verir (`ServiceDown`)
| `voice-service` | `hisar-backend` | `uvicorn apps.voice_service.main:app` (8400). Genel ses API'si (ADR-088): Traefik `api.*` altında yalnızca `/v1/audio/transcriptions`, `/v1/audio/speech`, `/v1/audio/voices`, müşteri anahtarıyla; çağrı kurum anahtarıyla LiteLLM'in ses uçlarına (stt / tts rolü). Ses kataloğu `catalog/voices` salt okunur; yerelde ses rolü yok (503) |
| `watermark` | `hisar-watermark:3` (`infra/watermark`) | Filigran (SES S4b, ADR-088 eki): AudioSeal 0.2.0 CPU'da (torch CPU, ağırlıklar Hugging Face commit + SHA-256 ile imajda; çalışırken ağ yok), `POST /embed` · `POST /detect` (8600). Veri tutmaz, içerik loglanmaz. Yalnızca `watermark` ağı (dışarı rota yok): voice-service ve portal-api erişir. `WATERMARK_CPUS` (2), `WATERMARK_MEM_LIMIT` (1g); servis yoksa seslendirme `watermark_unavailable` (filigransız ses verilmez) |
| `voice-worker` | `hisar-backend` | `python -m apps.voice_service.worker`. Toplu transkripsiyon ve analiz (SES S5): DBOS kuyruğu `voice.batch` (görüşme analizi `voice.call`; kurum başına bölümlü, global `voice_batch_concurrency`), gece penceresi; işin anahtarı şifreli satırda (transit `voice-batch`; kasasız `VOICE_BATCH_KEY_SECRET`). Nesne deposuna `voice-worker` kullanıcısıyla (yalnızca `voice/*/batches/*`). Toplu iş saklama işi (günlük). Port yayımlamaz |
| `voice-agent` | `hisar-voice-agent` (`infra/voice-agent`) | Sesli görüşme (SES S6, ADR-089 eki): Pipecat 1.14 + Silero VAD + DPDFNet (sherpa-onnx; model SHA-256 ile imajda) + konuşmacı doğrulama (KV, ADR-089 ek 6: 3D-Speaker CAM++ `3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx`, Apache-2.0, SHA-256 ile imajda; eğitim verisi VoxCeleb1/2, CC BY 4.0 — Nagrani ve ark. 2017, Chung ve ark. 2018; kurum başına `voice_speaker_*` kısıtları biletle, varsayılan kapalı), kendi `uv.lock`'u (Pipecat `protobuf<7`). `WS /voice-agent/ws` (8700; Traefik portal ana makinesinde yalnızca bu yol). Telefon yolu `WS /voice-agent/sip` (TEL, ADR-106): yalnızca `sip` iç ağından Asterisk'ten, Traefik'te yok; Basic kimlik kabulden önce (`TELEPHONY_WS_USER`, varsayılan `asterisk`; parola kasadan `TELEPHONY_WS_PASSWORD_FILE`, yoksa her bağlantı reddedilir). İş kuralı yok: STT / TTS voice-service'ten, cevap agent-service'ten görüşmenin anahtarıyla. Redis kullanıcısı `voiceagent` (`vt:*` bilet, `vc:*` sayaç). `VOICE_AGENT_MAX_SESSIONS` (8), `VOICE_AGENT_DENOISE` (0; ölçümle), `VOICE_AGENT_SPEAKER_MODEL` (imajdaki CAM++), `VOICE_AGENT_SPEAKER_WORKERS` (2; süreçte eşzamanlı iz hesabı), `VOICE_AGENT_MEM_LIMIT` (1g). `ORT_DISABLE_TELEMETRY=1`. İçerik ve bilet loglanmaz |
| `asterisk` (profil `telephony`) | `hisar-asterisk:1` (`infra/asterisk`) | Telefon denemesi (TEL, ADR-106): Asterisk 22.12.0 LTS; ayrıntı aşağıda › Telefon denemesi. Kapalıyken (`TELEPHONY_ENABLED=false`) kurulum değişmez |
| `ingest-worker` | `hisar-backend` | `python -m ingest_worker.main` (DBOS işçisi, H17): `knowledge.ingest` kuyruğu (kiracı başına bölümlü, `concurrent_ingest_jobs` eşzamanlı) ve zamanlanmış işler (knowledge, connections, conversations, sandbox); `DBOS__VMID`; sağlık: iç `/metrics` (9464) |
| `portal` | `hisar-portal` | Vite derlemesi + root olmayan nginx; SPA geri dönüşü, güvenlik başlıkları |
| `traefik` | Traefik | yolları yönlendirir, kapalı yolları kapatır; yerelde `127.0.0.1:${PROXY_PORT}` |
| `sandbox-k8s` | `rancher/k3s` (özetle sabit) | kod çalıştırma kümesi (ADR-042, M1): tek düğümlü k3s, `privileged` (kendi containerd'si; Docker soketi yok). İçinde agent-sandbox denetleyicisi, `sandbox-service` (2 kopya, NodePort 30840 yalnızca `sandboxk8s` iç ağında), çıkış vekili `sandbox-egress` (2 kopya) ve kurumların sandbox pod'ları — aşağıda › Sandbox |
| (sandbox pod'ları) | `hisar-sandbox:4` + `hisar-sandboxd:v1.0.6` | kurumun namespace'inde, agent-sandbox şablonundan; gVisor (sunucu), ağ yok (izin listesi varsa yalnızca vekil), kök değil, salt okunur kök, CPU / bellek sınırı, süre claim'in ömrü |

**Süreç paketleri (M6, ADR-069).** portal-api `apps/portal_api`, ops-api ve operatör CLI'ı `apps/ops_api`
(`python -m apps.ops_api.cli`, `infra/Makefile` hedefleri). İki bileşimin ortak kodu (ayar sınıfı, kiracı işlemi,
model kataloğu, ortak şemalar, asistan sağlığı görünümü) `apps/shared` paketinde; süreç değildir, süreç paketini içe
aktarmaz, imaj aynı (ADR-069 ek 1).

**Operatör konsolu (ADR-029).** `ops-api` (aynı imaj, `uvicorn apps.ops_api.main:app`) yalnızca `OPS_HOST`
üzerinden: `/` portal SPA'sı (`/ops`), `/api/ops/*` ve giriş uçları ops-api'ye; geri kalan `/api` 403.
Sunucuda `OPS_HOST=ops.<alan adı>` ve `OPS_ALLOWED_IPS` yalnızca VPN / yönetim ağı (varsayılan özel ağlar
yalnızca yerel içindir). Yeni başvuru `OPS_NOTIFY_EMAIL`'e bildirilir. Sırlar: `KC_OPS_CLIENT_SECRET`,
`REDIS_OPS_PASSWORD` (make init üretir).

**Sertleştirme (3. tur Ö9).** Altısı da `x-hardened` çapasıyla: `cap_drop: [ALL]`, `no-new-privileges`, salt okunur
kök dosya sistemi; yazılabilir tek yer bellekteki `/tmp` (256 MB, yükleme tamponu; `mem_limit`'e sayılır). Bellek
sınırı: portal-api/agent 1 GB, rag 512 MB, ingest 2 GB (`*_MEM_LIMIT`). Sunucuda (`HISAR_ENV` ≠ local)
`SESSION_COOKIE_SECURE` ve `GRAFANA_COOKIE_SECURE` true değilse `make up` durur. `tests/test_compose_hardening.py`.

**Ağ ve istemci IP'si (Ö6).** `edge` ağı yalnızca traefik ve arkasındaki servisler; traefik
sabit adreste (`172.30.240.250`) ve YALNIZCA `edge`'de. portal-api `X-Forwarded-For`'a
yalnızca o adresten güvenir (`FORWARDED_ALLOW_IPS`). Aksi halde herkes traefik'in IP'si
görünür ve IP başına hız sınırları (giriş, kayıt) tek kovaya düşer — bir kişi sınırı
doldurunca herkes kaydolamaz. Sahte `X-Forwarded-For` denendi: etkisiz.

Compose profili `app`. Servisler `env_file` almaz; adresler (postgres, redis, keycloak,
litellm) servis adlarıyla compose'da kurulur, sırlar `.env`'deki parolalardan (Z4).
Göç (`make migrate`) uygulama konteynerinden ayrıdır; konteyner açılışta göç ÇALIŞTIRMAZ.

Yönlendirme (yerelde `portal.localhost`, `api.localhost`; sunucuda gerçek alt alan adları):

| Yol | Hedef | Kural |
|---|---|---|
| `portal.*/api/…` | portal-api (`/api` öneki silinir) | **İzin listesi** (3. tur Z1): yalnızca sözleşmedeki uçlar; `/api` altındaki geri kalan her şey 403 (backchannel, metrics, docs dahil) |
| `portal.*/*` | portal (statik) | |
| `api.*` | agent-service | Yalnızca `/v1/chat/completions`: `assistant:<slug>` ajanı çalıştırır, düz model adı müşterinin anahtarıyla LiteLLM'e aktarılır (tek adres, tek anahtar) |
| — | mcp-egress | LiteLLM'in MCP istemcisinin tek çıkışı (squid, ADR-021): iç/özel adresler reddedilir; `egress` (internal; LiteLLM, portal-api OAuth), `search-egress` (internal; web araması, aşağıda) ve `outbound` ağlarında |
| `api.*` | portal-api | Yalnızca `/v1/embed/sessions` ve `/embed/v1/*` (gömme, ADR-020): çerezsiz yüz, kimlik `Authorization` başlığında |
| `api.*` | litellm | Yalnızca `/v1/embeddings`, `/v1/models`, `/health/liveliness` (Ö12, 3. tur Ö7); `/v1/completions` dahil geri kalan her yol düz metin 403 (`litellm-closed`, LHR) |

Kodlanmış yol karakterleri (`%2F`, `%00`, `%3B`…) giriş noktasında 400. İkinci hat uygulamada:
konteynerde `/metrics` ayrı iç portta (9464), `/docs` ve `/openapi.json` kapalı (`EXPOSE_API_DOCS=false`).
Doğrulama: `make proxy-test` (atlatma matrisi, çalışan yığına karşı) ve `tests/test_proxy_allowlist.py`
(yeni uç izin listesine eklenmeden test geçmez).

### Telefon denemesi: Asterisk (TEL, ADR-106)

Operatörün deneme softphone'u dahili numarayı arar; Asterisk çağrıyı `chan_websocket` ile voice-agent'ın
`/voice-agent/sip` yoluna verir, görüşme tarayıcıdaki "Sesli dene" ile aynı hatta yürür. Gerçek operatör hattı
(trunk / DID), aktarma ve ses kaydı yok.

- **Açma:** `.env` `TELEPHONY_ENABLED=true`, `TELEPHONY_ALLOW_IPS` (softphone'un VPN / ofis çıkış adresleri, virgülle
  IPv4 / CIDR), `TELEPHONY_BIND` (yayın adresi; sunucuda özel IP) ve `TELEPHONY_ADDRESS` (softphone'un ulaştığı
  adres). Uygulama hedefleri (`make up-app`, `up-app-nobuild`, `up-all`) `--profile telephony`'yi de ekler
  (Makefile `APP_PROFILES`); `make down-app` iki profili de durdurur. Telefon açıkken liste boşsa ya da girdi
  geçersizse `make check-env` durur (profil açılmaz).
- **İmaj** (`infra/asterisk`): resmî kaynaktan, arşiv SHA-256 ile; Debian paketleri sabit tarihli anlık görüntüden
  (`APT_SNAPSHOT`); yalnızca beyaz listedeki modüller derlenir ve yüklenir. HTTP sunucusu, AMI, ARI, CDR ve CEL kapalı;
  log yalnızca konsola (`notice,warning,error,security`), arayan numarası loga yazılmaz. Yapılandırmanın tek
  dialplan bağlamı gelen çağrıdır; desen yalnızca 3–15 haneli, 0 ile başlamayan numara (`+…`, `00…` eşleşmez).
- **Ağ:** `sip` (iç; yalnızca asterisk ↔ voice-agent) ve `pub-asterisk` (tek üyeli; köprü adı `hisar-asterisk`).
  Yayın: `TELEPHONY_BIND:5061/tcp` (SIP TLS 1.2+, SRTP zorunlu) ve RTP aralığı `20000–20099/udp`
  (`infra/asterisk/config/rtp.conf` tek kaynak). UDP/TCP 5060 yok, `network_mode: host` yok. voice-agent'ın telefon
  yolu Traefik'te yok (yalnızca `/voice-agent/ws`).
- **Güvenlik duvarı** (`make host-firewall`): 5061/tcp ve RTP aralığı yalnızca `TELEPHONY_ALLOW_IPS`'ten; liste
  boşsa ikisi de kapalı (profil kapalıyken de). Telefon açıkken liste boşsa betik durur, zincir değişmez.
  `hisar-asterisk` köprüsünden dışarı yeni bağlantı düşer (dış arama / ücret dolandırıcılığına dialplan'den bağımsız
  ikinci hat; yanıtlar `ESTABLISHED` kuralından geçer).
- **Sırlar** (kasa; `services.toml` › `asterisk`): yan konteyner `secrets-asterisk` alanları tmpfs birimine yazar,
  Asterisk salt okunur bağlar ve `#include` eder (`/run/hisar-secrets/<ALAN>`): `PJSIP_ACCOUNTS` (hesap
  `hisar-deneme`, parola `TELEPHONY_SOFTPHONE_PASSWORD`, 32 bayt rastgele), `WEBSOCKET_AUTH` (kullanıcı `asterisk`,
  parola `TELEPHONY_WS_PASSWORD`; voice-agent aynı sırrı `TELEPHONY_WS_PASSWORD_FILE`'dan okur), `TLS_CERT` /
  `TLS_KEY` (`make telephony-tls`), `ACL_PERMIT` (`TELEPHONY_ALLOW_IPS`; güvenlik duvarıyla aynı değişken) ve
  `TRANSPORT_ADDRESS` (`TELEPHONY_ADDRESS`). İmajda, depoda ve compose ortamında sır yok. Sertifika yoksa TLS
  taşıyıcısı açılmaz (SIP yok).
- **Konteyner:** `*hardened` (cap_drop, no-new-privileges, salt okunur kök), kullanıcı 10001; yazılabilir yalnızca
  `asteriskdb` (astdb) ve `asteriskspool` birimleri, denetim soketi ve `/tmp` bellekte. `ASTERISK_MEM_LIMIT` (256m).
- **İlk kurulum (sunucu):** `.env` ayarları → `make env-sync` (yeni sırlar kasada) → `make telephony-tls` (parmak izi
  softphone kontrol listesine) → `make host-firewall` → `make up-app`. Softphone parolası operatöre:
  `docker compose --env-file .env -f compose.yml --profile telephony exec secrets-asterisk cat
  /run/hisar-secrets/PJSIP_ACCOUNTS` (yalnızca yönetim oturumunda; ekran kaydı / paylaşım yok).
- **İzin listesi ya da adres değişince:** `make env-sync` → `make host-firewall` → yan konteyner 60 sn içinde yazar →
  `docker compose … --profile telephony restart asterisk` (Asterisk yapılandırmayı açılışta okur). Parola döndürme:
  `make secret-rotate name=TELEPHONY_SOFTPHONE_PASSWORD` (ya da `TELEPHONY_WS_PASSWORD`; sonra Asterisk ve voice-agent
  yeniden başlatılır).
- **Numara eşleme:** operatör, ops-api komutuyla (`voice-phone assign | list | disable`; ekran yok).

### Sandbox (ADR-042, M1): k3s + agent-sandbox

Kod çalıştırma tek düğümlü k3s içinde agent-sandbox ile koşar (`docs/planlar/M1.md`); platformun geri kalanı
Compose'da. Docker yolu (süzgeçli Docker vekili, Compose'daki sandbox-service ve vekil) M1 adım 6'da kalktı.
- **Kurulum**: `make up-app` Compose servislerinden sonra `sandbox-cluster-up` (küme, sandbox ve `sandboxd`
  imajları kümenin containerd'sine, denetleyiciye öncelik + istek patch'i, Prometheus belirteci) ve
  `sandbox-cluster-service` (backend imajı kümeye, belirteç Secret'ları `.env`'den — değer basılmaz,
  `infra/sandbox/k8s/sandbox-service.yaml` + `sandbox-egress.yaml`) koşar. `make sandbox-cluster-down` durdurur
  (durum kalır).
- **sandbox-k8s** API'si yalnızca `127.0.0.1:${SANDBOX_K8S_API_PORT:-6443}`, ağı `outbound` (temel imajlar, vekil)
  ve `sandboxk8s` (iç; agent-service, runs-worker, Prometheus). Durum `sandboxk8s` volume'unda: sandbox diskleri dışında
  kalıcı veri yok, nesneler koddan yeniden kurulur. Düğüm adı ve IP'si sabit (`hostname`, `--node-ip`); kube-proxy
  NodePort'u yalnızca `sandboxk8s` alt ağında açar.
- **Açılışta uygulananlar** (k3s auto-deploy, salt okunur bağlı): `agent-sandbox-v1.0.6.yaml` (yayın manifesti, özeti
  testte) ve `hisar-base.yaml`: namespace'ler, sandbox-service RBAC'ı, iki ValidatingAdmissionPolicy (sandbox-service
  yalnızca `kurum-*` + `hisar.io/tenant` + Pod Security `restricted` namespace'lerde yazar; sandbox yalnızca
  `hisar-sandbox-workload` önceliğini kullanır), PriorityClass'lar, Prometheus'un salt okunur hesabı. Kubelet ek ayarı
  `kubelet.conf` (`podPidsLimit` 256 = platform tavanı, `singleProcessOOMKill`).
- **Kurumun alanı** (`kurum-<kimlik>` namespace, kota, şablonlar, hazır havuz `SANDBOX_WARM_POOL`) ilk oturumda
  kurulur; sınır değişince yeni şablon + havuz, eskisi silinir. agent-service ve runs-worker
  `SANDBOX_SERVICE_URL` (varsayılan `http://sandbox-k8s:30840`) ile, servis belirteciyle çağırır.
- **`sandboxd`** (agent-sandbox'ın sandbox içi daemon'ı): sürümlü resmî imaj yok; `sandboxd-image` v1.0.6 commit'inden
  projenin Dockerfile'ıyla derlenir, sandbox pod'una initContainer ile ikili olarak girer; ağ politikası girişi
  yalnızca sandbox-service'ten kabul eder.
- **Ağ çıkışı** (ADR-053, kendi vekilimiz): `sandbox-egress` (`apps.sandbox_egress`, sabit küme IP'si
  `10.43.200.53:3128`; sandbox'ta DNS yok). İzin listesi olan oturum ağlı şablondan, havuzsuz açılır (imzalı
  belirteç claim'in ortamında); şablonun NetworkPolicy'si çıkışı yalnızca vekile açar. Anahtar `SANDBOX_EGRESS_SECRET`.
  Liste belirteçte, belirteç `Proxy-Authorization` başlığında: vekilin başlık sınırı 32 KiB, listenin bütçesi 24 KiB
  (IE; kaydederken denetlenir, 200 tipik alan adı ≈ 12 KiB).
- **Tarayıcı** (TA, ADR-078): `hisar-sandbox-browser:2` (Playwright MCP 0.0.86, Ubuntu 24.04 + Chromium, `infra/sandbox/browser`;
  `make sandbox-image` kurar, `sandbox-cluster-images` kümeye yükler). Kurumun alanında ağlı şablonun tarayıcılı eşi
  (`-net-br`, havuzsuz, en az 500 mCPU / 768 MiB). Tarayıcı konteyneri 8931'i yoklayan hazır olma denetimiyle (TH): pod
  Playwright MCP dinleyince hazır sayılır (gVisor'da açılış yavaş; denetimsiz ilk araç 502 alıyordu). Platform anahtarı `BROWSER_ENABLED` (varsayılan `false`); sunucuda
  gVisor altında `make sandbox-browser-check` temiz çıkınca açılır, sonra `make up-app`. Denetim (GGI 4c, 4f): izinli
  alan adı, sonra düz HTTP ve pod içi loopback (`127.0.0.1:8080`, `localhost:9090`, `127.0.0.1:8931`), sonra izinsiz
  alan adı ve özel adres. Her `http://` deneme yalnızca vekilin reddiyle geçer: navigate hatasız döner, ardından
  `browser_snapshot` zorunludur (`Page URL` hedefin aynısı, sayfa ağacı tek satır `sandbox-egress: method`),
  sandboxd / MCP içeriği ne navigate ne snapshot metninde görünür; başka her sonuç (kesinti, URL uyuşmazlığı, yalnızca
  `HTTP status: 403` ya da konsolda 403) sapmadır ve yeniden koşup geçen deneme geçmiş sayılmaz. Destekleyici kanıt:
  `infra/sandbox/egress_denials.py` deneme penceresinde kurumun iki vekil kopyasındaki `egress.denied reason=method`
  sayısının deneme sayısından az olmadığını `kubectl logs` ile sayar (okunamazsa sapma);
  tarayıcıya giden her istek en çok 90 sn cevap bekler, aşılırsa takılan adımın adı `SAPMA` satırında yazar, denetim
  orada durur ve oturum kapatılır (DKD); izinsiz `https://` hedef yalnızca `ERR_TUNNEL_CONNECTION_FAILED` ile geçer;
  sunucunun araç şemaları sabit sürümün üst kümesidir (eksik araç sapma, sunucunun fazladan sunduğu araç adıyla
  yazılır; `required` ve bizim alanlarımız iç içe şemasıyla birebir; yalnızca sunucunun eklediği isteğe bağlı alan
  hoş görülür, adıyla yazılır); imaj ortamında `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` yoktur. Açıldıktan sonra her
  `update.sh` denetimi kendiliğinden koşar (GD; kod çalıştırma açıksa `make sandbox-check` de); geçmezse uyarı verir,
  `.env`'ye dokunmaz.
- **PDF yazı tipi** (TPD; ADR-042 eki): `hisar-sandbox:4`'te Arimo, Tinos ve Cousine var (`fonts-croscore`, sabit Debian
  anlık görüntüsünden). reportlab'ın Helvetica, Times ve Courier adları (on iki biçim) `reportlab_mods.py` ile bunlara
  bağlanır; Türkçe harfler yazı tipi seçilmeden de basılır, Helvetica ve Times ₺'yi de basar. Biri kendi ailesine bağlı
  değilse imaj derlemesi durur. **Sınır:** Courier adında ₺, üç ailede ✓ ve ✗ basılmaz. **Geri dönüş:** değişikliği geri
  alan commit ve normal güncelleme (`update.sh`). `.env`'de `SANDBOX_IMAGE=hisar-sandbox:3` geri dönüş değildir: küme
  servisi adı `sandbox-service.yaml`'dan okur, Compose da yeni içeriği `:3` adıyla derler. Yalnız TPD geri alınırsa
  içerik eski `:3` olmaz (Debian anlık görüntüsü yeni kalır, GGI): `:3` adı yeniden kullanılmaz, yeni etiket (`:5`)
  verilir.
- **Tek kullanımlık alan** (CAK; ADR-053 eki): kod oturumu `s-<24 hex>`, koşu bitince silinir; ömrü 90 sn, koşu
  yaşadıkça 15 sn'de bir yenilenir (toplam en çok `max_code_life_s` 3.000 sn). Süreç çökerse alan 90 sn içinde
  kendiliğinden düşer. Diskli alan yok; sohbetin dosyaları nesne deposunda arşivdir (aşağıda). Açık alan sınırı:
  kurumda `sandbox_concurrency`, platformda `max_open_sessions` 72; bir kurum en çok yarısını (36) alır. Dolan sınır
  sandbox-service günlüğünde `sandbox.full` (`scope`: `tenant` | `platform`).
- **Kod sırası**: aynı anda açılan ya da komut çalıştıran alan kurumda `sandbox_active_per_tenant`, platformda
  `sandbox_active_total`; Redis'te `gate:code`, `gate:total`, `gate:files` anahtarları (süreç çökerse 60 sn'de düşer).
- **Dosyalar**: `sandbox` kovası — `attachments/<kurum>/` ham ek (24 sa), `generated/<kurum>/` üretilen dosya (7 gün),
  `workspaces/<kurum>/<konuşma>.tgz` sohbetin dosyaları (son yazımdan sonra `sandbox_workspace_ttl_min`, en çok 24 sa).
  Yetkiler: › Nesne deposu. ingest-worker'ın `sandbox.sweep_objects` işi (sandbox modülünün `workflows/objects.py`'si)
  süresi dolanı nesne yaşına göre siler; üretilen dosyanın kayıtlarını runs-worker siler.
- **Öncelik**: `hisar-sandbox-system` (denetleyici, sandbox-service, vekil) > `hisar-sandbox-workload` (sandbox
  pod'ları, başkasını yerinden etmez). Denetleyicinin yayın manifesti istek taşımadığından öncelik + bellek isteği
  `make sandbox-cluster-up`'ta patch'le verilir. Öncelik yalnız kubelet'in tahliyesinde geçer; düğüm belleği bir anda
  dolarsa çekirdeğin öldürme sırası QoS'tan gelir, bu yüzden sandbox-service Guaranteed'dır (istek = sınır).
- **Gereken boş bellek** (runc ile ölçüm, 2026-12-29): k3s konteynerinin 2,2 GB'lık tabanına, 20 MB dosyası olan her
  pod toplu kayıtta yaklaşık 75 MB ekler. Kapanan alanın podu birkaç saniye daha yer tutar: 36 alanlık bir kurumda aynı
  anda en çok 45 pod olur (alan + hazır havuz + 8 geçiş payı). Hesap (ölçülmedi, aynı oranla): bir dolu kurum 5,6 GB →
  sunucuda en az 8 GB boş bellek ve `SANDBOX_K8S_MEM_LIMIT=8g` (varsayılan); platform tavanı 72 alan (iki kurum, 90
  pod) 9 GB → en az 12 GB ve `12g`. Komutların kendi kullanımı (alan başına en çok `sandbox_memory_mb`) ve gVisor payı
  bunun üstünedir. `.env`'inde eski `SANDBOX_K8S_MEM_LIMIT=6g` satırı olan kurulumda değer kendiliğinden değişmez:
  satır elle `8g` yapılır; yeni sınır `make up-app` ile konteyner yeniden kurulunca geçer.
- **Taşma davranışı**: fork bombası bellek sınırını doldurursa çekirdek `sandboxd`'yi de öldürebilir; Kubernetes
  konteyneri yeniden başlatır (~1 sn), çalışma alanı korunur, yarıdaki komut ölür. Yalnızca o kurumun oturumu etkilenir.
- **Kaçış denetimi**: `make sandbox-check` — kaçış (`k8s_escape_check.py`: ağ, jeton, kök, yetki, fork bombası,
  bellek, süre, paketler, PDF'te Türkçe harfler ve gömülü yazı tipi, başka kurumdan `sandboxd`,
  sandbox-service'in kurum dışı yazması, yetkili pod, Prometheus
  hesabının yetkisi; `kubectl` 180 sn'de dönmezse komutu `SAPMA` satırında yazar, denetim durur, deneme alanları
  yine silinir, DKD; red beklenen deneme yalnızca reddin kendi izi görülünce geçer, komutun hata vermesi yetmez), ağ
  (`k8s_network_check.py`, agent-service'in içinden; internet gerektirir) ve sohbet dosyası arşivi
  (`k8s_workspace_check.py`: gerçek `tar` ile gidiş dönüş, bozuk ve şişen arşiv, FIFO, alan dışı
  yol). Sunucu kurulumunda gVisor ile koşulur, çıktı gözden geçirilir.
- **Yük ve çökme denemesi** (CAK): `make sandbox-load-check` (yerelde yaklaşık 7 dakika, sakin saatte; `n=3` küçük
  deneme). agent-service'in içinde, canlı uygulamanın kod sırası ve oturum sınıflarıyla ama modelsiz: 30 iş × 3 koşu,
  birlikte biten 30 işin dosyalarını kaydetmesi, oturum yalıtımı, sınıra yakınken birden gelen 8 iş, 36 alan doluyken
  süreç ölümü ve yeni mesaj (≤ 120 sn), bozuk açılış. Çöken süreç agent-service değil, aynı kodla koşan ayrı süreçtir. Kendi deneme kurumunu açar ve siler; nesne
  deposuna yazmaz, sıra anahtarları koşuya özgüdür, ama açtığı alanlar platformun 72'sinden sayılır. `ölçüm` satırları
  kayıttır, `SAPMA` varsa çıkış 1. Sandbox denemesi sunucuda gVisor altında henüz ölçülmedi (yerel ölçüm runc ile); ilk
  koşu güncellemeden sonra.
- **Sessiz bağlantı denemesi** (CAK, docs/17 › Zaman aşımı): WAF'ın dışındaki bir makineden, kod çalıştırması açık bir
  asistanla bir kez: `python3 infra/scripts/silent_stream_check.py https://<API adı> assistant:<asistan>` (yaklaşık
  5 dakika; API anahtarını sorar, basmaz). Veri gelmeyen bağlantı 4 dakikadan önce kesiliyorsa kaçıncı saniyede
  kesildiğini yazar.
- **İzleme**: Prometheus kümeyi API sunucusu üzerinden kazır (`sandbox-pods`: sandbox-service ve denetleyici,
  `prometheus.io/scrape` duyurusuyla; `sandbox-kubelet`: cAdvisor — sandbox pod'larının CPU / bellek / OOM'u). Hesap
  salt okunur: `nodes/metrics` (`nodes/proxy` değil) ve yalnızca yönetici namespace'lerinde `pods/proxy`. Belirteç +
  CA `sandboxk8sscrape` volume'unda (Prometheus'a salt okunur). Kümede `ServiceDown` aynı kuralla. Kümedeki süreçlerin
  günlüğü Loki'ye gelmez: açılamayan alanın nedeni (`sandbox.open_failed`, `reason`) `docker compose exec -T sandbox-k8s
  kubectl -n hisar-sandbox logs -l app=sandbox-service --tail=-1 --since=1h` ile okunur; sayısı Sandbox panosunda.
- **Yerel**: macOS'ta gVisor yok → `RuntimeClass` boş, runc + aynı kısıtlar; sağlık ucunda `isolation: runc-dev`,
  logda `sandbox.weak_isolation`. Tam yığın + küme için Docker Desktop'a en az 12 GB (M1 §7).
- **Sunucuda gVisor** (ANAYASA §15 madde 27, ADR-065 eki): `sudo make sandbox-init` gVisor'ın sabit sürümünü (çok
  dosyalı: `runsc`, shim, `gvisor-bin/`; özet betikte) `/opt/hisar/gvisor`'a kurar — Docker'a dokunmaz. `.env`'de
  `SANDBOX_RUNTIME_CLASS=gvisor` iken Makefile `compose.gvisor.yml`'i ekler (klasör k3s'te `/opt/gvisor`, PATH'te;
  `RuntimeClass gvisor`); containerd şablonundaki `runsc` girdisi her ortamda vardır. Klasör yoksa
  `sandbox-cluster-up` durur. `make check-env` sunucuda kod çalıştırma açıkken `gvisor` ister; `make
  sandbox-cluster-service` ConfigMap'e yazar. Sağlık ucu `isolation: gvisor`. Doğrulanmadan üretim yok.

**Katalog değişince:** `catalog/` konteynere bağlıdır ama skill listesi açılışta okunur; yalnızca katalog değiştiyse imaj aynı kalır, servis
yeniden başlamaz: `docker compose restart portal-api agent-service`. Yayındaki asistan skill içeriğinin kopyasıyla çalışır:
değişikliğin ona geçmesi için asistan yeniden yayınlanır.

### REST API köprüsü: api-bridge (ADR-051)

- **api-bridge** (8500, backend imajı, `apps.api_bridge.main`): müşterinin REST API'sini bağlantı başına MCP sunucusu
  olarak sunar — resmî `mcp` SDK'sının sunucusu (M3, ADR-066; durumsuz JSON, Host yalnızca `API_BRIDGE_HOSTS`, varsayılan
  `api-bridge:8500`). Ağlar
  `default` (Postgres, portal-api), `egress` (LiteLLM buradan gelir; `NO_PROXY: api-bridge`) ve `metrics`. Dış
  istekler yalnızca **mcp-egress** vekilinden (`EGRESS_PROXY`). DB: `hisar_app` (RLS). Sırlar `API_BRIDGE_SECRET`
  (LiteLLM bağlantı belirteçlerinin türetme anahtarı), `API_BRIDGE_TOKEN_PORTAL` (portal servis belirteci, SG F1.4)
  ve müşteri sırrının şifresi kasada transit `api-secrets` (kasasız kurulumda `API_SECRETS_KEY`).
- Geliştirmede demo REST uçları: `http://mcp-demo:8000/rest` (OpenAPI `/rest/openapi.json`, `X-API-Key: demo-anahtar`).

### İş kuyruğu ve işçiler: DBOS (H17, ADR-056)

- **DBOS Transact**: kuyruk ve iş akışı durumu `hisar` veritabanında, `dbos` şemasında (sahibi `hisar_owner`;
  `make migrate` DBOS'un kendi göç aracını da çalıştırır, `hisar_app` yalnızca DML). İş, verisiyle aynı
  transaction'da kuyruğa girer. DBOS'ta yalnızca kimlik saklanır (ANAYASA §2). Conductor ve dışarı telemetri yok.
- **Uygulamalar ve kuyruklar** (sürüm adı = uygulama adı, sabit; iş akışı değişikliği `DBOS.patch_async` ile; kuyruk
  adları `<modül>.<iş>`, portal-api'nin süreç içi olay kuyruğu `portal.events`; iş akışları `DBOSConfiguredInstance`
  sınıflarında, sınıf / örnek, kuyruk ya da iş akışı adı değişikliği kuyruk boşaltılarak dağıtılır, ADR-096 ve
  › Bakım penceresi ve kuyruk boşaltma):

  | Uygulama | Süreç | Kuyruk / zamanlanmış iş |
  |---|---|---|
  | `hisar-ingest` | ingest-worker | `knowledge.ingest` (kiracı başına bölümlü); `knowledge.sweep_objects`, `connections.embed_tools`, `conversations.question_topics`, `conversations.retention`, `conversations.sweep_images` (saatlik, GR), `sandbox.sweep_objects` |
  | `hisar-portal` | portal-api (süreç içi) | `evaluation.eval` (kiracı başına bölümlü; ayırma koşulu ANAYASA §16), `platform.notify` (e-posta, alıcı başına iş), `portal.events` (olay tüketicileri), `connections.team` (takım izni ve bağlantı açma, kurum başına sıralı), `harness.tasks` (otonom görev tetikleri); `platform.idempotency_retention`, `platform.dbos_retention`, `platform.dangling_references`, `connections.refresh_tools`, `connections.check_health` (5 dk; süresi gelen MCP bağlantılarını yoklar, araç çağırmaz), `inference.reconcile_models` (5 dk; LiteLLM = `models.toml`, katalog dışı model silinir, ADR-057) |
  | `hisar-webhook` | webhook-worker | `harness.webhook` (yeniden deneme dayanıklı uykuyla) |
  | `hisar-runs` | runs-worker | `harness.runs` (arka plan koşuları); `harness.retention` (koşu, çalıştırma, checkpoint, üretilen dosya ve webhook kayıtları); `harness.events`: `harness.on_thread_deleted`, `harness.on_installation_removed` (MP) |

- **Executor kimliği**: her kopyaya benzersiz ve kalıcı `DBOS__VMID` (compose'ta `<servis>-1`). Yarım kalan iş
  yalnızca aynı kimlikle yeniden başlayan işçide kurtarılır; kopya eklerken her birine ayrı kimlik verilir.
- **Saklama**: biten iş kayıtları `dbos_retention_days` (7) sonra silinir; `audit_log` ayrıdır, silinmez.
- **Göstergeler**: `hisar_jobs_queued`, `hisar_jobs_wait_p95_seconds`, `hisar_jobs_failed_recent` (portal-api
  kazınır); alarmlar `JobsWaitingTooLong`, `JobsFailing`.
- **Agent Protocol dışarıda** (H20 adım 8e): Traefik `agent-protocol-public` — `API_HOST`'ta `/agent/threads…`
  agent-service'e (`/agent` öneki kırpılır, akış tamponlanmaz); durumsuz `/runs` ve `/assistants` dışarı kapalı.
  `tests/test_proxy_allowlist.py` yalnızca thread yollarının açık olduğunu denetler.
- **runs-worker**: `python -m apps.agent_service.runs_worker`; `/v1/runs` arka plan koşuları DBOS işçisi (`harness.runs`
  kuyruğu, bölüm = koşunun thread'i; H20 adım 7b), agent-service imajı ve ağları (sandbox dahil, edge yok). Kopya
  eklerken her birine ayrı `DBOS__VMID`. Düşen kopyanın işi kurtarılır, grafik checkpointer'dan sürer (en çok 3
  kurtarma). Müşteri anahtarı koşu satırında şifreli (kasada transit `runs-key`; kasasız kurulumda `RUNS_KEY_SECRET`,
  değer değişirse kuyruktaki koşular `failed`). Sağlık denetimi iç metrik ucu (9464).
- **Pazaryeri mühürü** (MP, ADR-062): `MARKETPLACE_SEAL_KEY` yalnızca agent-service ve runs-worker'a verilir
  (compose mimari testi); kurulu ajanın içeriği yalnızca bu süreçlerin belleğinde açılır. Anahtar yoksa `agent:`
  kaynağı kurulmaz. Operatörün yayım aracı yalnızca açık anahtarı (`MARKETPLACE_SEAL_PUBLIC_KEY`) okur; yayım
  `make package-publish p=<paket>` (`catalog/marketplace/`). Pazaryeri kurum başına `marketplace_enabled` ile açılır.
- **webhook-worker**: `python -m apps.agent_service.webhook_worker`; yalnızca `hookegress` ağında ve **webhook-egress**
  vekilinden dışarı (mcp-egress ile aynı squid kuralları: iç / özel adres, DNS hilesi, düz http reddi). Redis yok.
- **Redis**: `agent` ACL kullanıcısı yalnızca `gate:*` ve kapının komutları (Lua, sıralı küme); agent-service ve
  runs-worker `AGENT_REDIS_URL` ile bağlanır (portal'ın `REDIS_URL`'i değil, Z4). Kiracı eşzamanlılık kapısı
  (`agent_concurrency`) Redis'te ortak. Kuyruk Redis'te değil (DBOS).
- **Araç kataloğu**: portal-api saatte bir süresi dolan bağlantıları (`mcp_catalog_refresh_h`) listeler; ingest-worker
  dakikada bir gömmesi eksik araçları gömer.
- **Bağlantı sağlığı (ARC)**: portal-api 5 dakikada bir uyanır, süresi gelen onaylı MCP bağlantılarını geçidin araç
  listesiyle yoklar (kurum başına `connection_health_interval_min`, 0 = kapalı). REST uçlarını yalnızca "Şimdi denetle"
  ve gerçek kullanım ölçer; denetim api-bridge'den ve mcp-egress'ten geçer, api-bridge ucun sağlık sütunlarını yazar
  (yeni veritabanı yetkisi gerekmez). **Dağıtım:** portal-api, api-bridge, agent-service ve runs-worker birlikte kurulur
  (ARC adım 3, 4, 6). Göç 0132 önce koşar: yeni api-bridge ve portal-api sağlık sütunlarını okur ve yazar. Uç düzenleme
  açılmışken eski api-bridge kalırsa kapatılan uç, süren koşuda çalışabilir.

### Web araması (WA, ADR-107)

Asistan internette platformun Brave Search anahtarıyla arar (araç `web_search`, docs/07 › Web araması). Sorgu yurt
dışındaki hizmete gider: "verinin binadan çıkmaması" bu özellikte bilinçli olarak askıya alınır, açma kararı
kurumundur (kurum ayarı `web_search_allowed`, varsayılan kapalı). Kurulumda açmadan önce TL'nin hukuki teyidi
(veri işleme sözleşmesi, KVKK bildirimi, alt işleyen listesi; ADR-107) kayıtta olmalı.

- **Bayrak:** `.env` `WEB_SEARCH_ENABLED` (varsayılan `false`); dört süreç okur: agent-service ve runs-worker (araç),
  portal-api (`/auth/me` › `features.web_search`), guard-service (açılış denetimi). `true` iken `make check-env`
  `BRAVE_API_KEY`'i ister.
- **Sırlar (kasa):** `BRAVE_API_KEY` `.env` tohumu, `make bao-import` yalnızca `hisar/agent-service` ve
  `hisar/runs-worker`'a yazar (boşsa yazmaz). Sorgu maskesinin belirteçleri `GUARD_TOKEN_AGENT` / `GUARD_TOKEN_RUNS`
  kasanın ürettiği uygulama sırları (`hisar/shared`, çift başına ayrı; `.env`'de yok). guard-service bayrak açıkken
  ikisi olmadan ya da ikisi aynıyken açılmaz.
- **Ağ:** agent-service ve runs-worker iç `search-egress` ağıyla (`172.30.247.0/24`, sabit adres yok) yalnızca
  `mcp-egress`'e (`EGRESS_PROXY=http://mcp-egress:3128`); squid bu alt ağdan yalnızca `api.search.brave.com:443`'e
  CONNECT geçirir, iç adres ve başka alan reddedilir (`infra/mcp-egress/squid.conf`, `tests/test_egress_proxy.py`).
  Sorgu önce guard-service `/internal/mask`'te kurumun saklama maskesiyle maskelenir (`app` ağı,
  `GUARD_SERVICE_URL`); maske alınamazsa arama yapılmaz. Squid yalnızca istek satırını loglar (CONNECT'te ad:port,
  sorgu tünelin içinde).
- **Açma (sunucu):** `.env`'de `WEB_SEARCH_ENABLED=true` ve `BRAVE_API_KEY` → `make bao-import` → `make up-app`
  (dört süreç yeni ayarla kurulur) → kurum sahibi portalda kendi kurumu için açar. Kapama: bayrak `false` →
  `make up-app`.
- **Güncelleme notu (göç 0120):** `web_search_usage` tablosunun `hisar_m_harness` yetkisi `make db-module-roles` ile
  gelir. `make migrate` (ve `update.sh`) bunu kendisi koşar; göç elle (`alembic upgrade`) koşulduysa ardından
  `make db-module-roles` şarttır, yoksa agent-service ve runs-worker tabloya yazamaz (arama sayacı hatası).

### Koşu ayrıntısı kaydı (KAY, ADR-112)

Portal sohbeti ve görev koşularında aranan metin, komut, bağlı sisteme giden alanlar ve sonuçlar maskelenip kurumun
kaydına yazılır (soru ve cevap yazılmaz). Çalışanın kişisel verisidir: iki ayrı anahtar vardır, ikisi de başta kapalı —
kurulum (`RUN_DETAIL_ENABLED`) ve kurum (`run_detail_allowed`, docs/11; operatör açamaz).

- **Bayrak:** `.env` `RUN_DETAIL_ENABLED` (varsayılan `false`); dört süreç okur: portal-api (`features.run_detail`; açma
  isteğini reddeder), agent-service ve runs-worker (yazma), guard-service (açılış denetimi).
- **Açma (sunucu):**
  1. **Önce çalışan bilgilendirme metni:** hukuk görüşü alınmış ve TL'nin teyidi kayıtta olmalı. Metin hazır olmadan
     anahtar açılmaz.
  2. `.env`'de `RUN_DETAIL_ENABLED=true` → `make guard-check` (beklenen: `guard-service belirteçleri tam`).
  3. `make up-app` (dört süreç yeni ayarla kurulur).
  4. Kurum sahibi, kendi çalışanlarını bilgilendirdikten sonra portalda kaydı kendi kurumu için açar.
- **Kapama:** bayrak `false` → `make up-app`. Bütün kurumlarda yeni kayıt durur; var olanlar silinmez, saklama süreleri
  dolana kadar okunur. Kurumun kendi ayarı değişmez: bayrak yeniden açılırsa, daha önce açmış kurumda kayıt yeniden
  başlar.
- **Belirteçler:** maske `/internal/mask-batch`'ten geçer; `GUARD_TOKEN_AGENT` / `GUARD_TOKEN_RUNS` (kasa, docs/18)
  yoksa ya da aynıysa guard-service açılmaz ve model çağrıları korumasız geçer. Bu yüzden bayrak açıkken `make up-app`,
  `up-app-nobuild` ve `up-all` servisleri kurmadan önce `make guard-check` koşar: guard-service'in kendi açılış denetimi, kendi kasa
  kimliğiyle, tek seferlik konteynerde. `update.sh` bakım penceresinde bunu servisleri durdurmadan önce yapar (kasa
  değiştiyse belirteçleri pencere içindeki `bao-import` yazar, denetim `make up-app`'te kalır). Eksikse: `make
  bao-import` üretir, sonra yeniden `make guard-check`.
- **Ağ:** agent-service ve runs-worker guard-service'e iç `app` ağından gider (`GUARD_SERVICE_URL`, koşulsuz); web
  araması kapalıyken de çalışır.

### Sunum motoru (SM, ADR-108)

Kurum şablonu ve sunum çizimi ayrı süreçte (`docgen-service`, yukarıdaki tablo); güvenilmez `.pptx` / `.potx` yalnızca
orada açılır. Sınırlar `tests/test_compose_hardening.py` (ağ, kaynak, port), `tests/test_openbao_config.py` (belirteç
ve imza anahtarı çifti), `tests/test_compose_networks.py`'de sabit.

- **Kurulum / güncelleme (sunucu):** `update.sh` kendisi yürür — `infra/openbao` değiştiği için kasa kurulumu kök
  belirteci ister (yoksa kod çekilmeden durur, docs/16 › Kasa yapılandırması değişince); `env_secrets.py sync`
  `.env`'e `OBJECTSTORE_DOCGEN_SECRET`'i ekler; `make up` `objectstore-init`'i yeniden koşar (kova `docgen`,
  kullanıcı ve politika `docgen`); `make migrate` göç 0121'i ve `make db-module-roles`'u (`hisar_svc_docgen-service`:
  `hisar_m_docgen` + `hisar_m_platform`; portal-api'ye `hisar_m_docgen`) koşar; `make bao-bootstrap` AppRole kimliğini,
  transit `docgen-portal` / `-agent` / `-runs` anahtarlarını ve veritabanı sabit rolünü kurar, `make bao-import`
  `DOCGEN_TOKEN_*`'ı üretir; `make up-app` servisi açar. Ekleme göçü: bakım penceresi gerekmez.
- **Sıra: göç kasadan önce.** `make bao-bootstrap`'ın kurduğu veritabanı sabit rolü (`docgen-service`) DB rolü
  `hisar_svc_docgen_service`'in var olmasını ister; rolü `make migrate` (`db-module-roles`) açar. Elle kurulumda
  (yerel geçiş dahil) sıra: `make env-sync` → `make migrate` → `make bao-bootstrap` → `make bao-import` →
  `make up-app`; bootstrap önce koşulursa `database/static-roles/docgen-service` yazılamaz (`role ... does not exist`),
  göçten sonra yeniden koşmak yeter. `update.sh` bu sırayı zaten izler (göç → `vault_setup`).
- **Açma:** `.env`'de `PRESENTATIONS_ENABLED=true` → `make up-app` (portal-api, agent-service ve runs-worker aynı
  değişkeni okur: bütün uygulama servisleri yeniden kurulur). Kapalıyken servis yine açılır, portal şablon ekranı ve
  sunum aracı gizlidir.
- **Bağlam ön koşulu:** sunum aracı açılacak kurulumda `strong` rolünün bağlam penceresi yeterli olmalı: aracın şeması
  her turda ~4–5 bin jeton tutar. 16.384 bağlamlı `strong` modelde (yerel Ollama `hisar-qwen2.5-14b`) aracı açık
  asistan ilk mesajda `context_too_long` alır; sunucu modeli (qwen4-35b-a3b, 1M bağlam) etkilenmez. Ayrıntı docs/07 ›
  Sunum aracı.
- **Göç elle koşulduysa** (`alembic upgrade`): ardından `make db-module-roles` şarttır, yoksa portal-api ve
  docgen-service `presentation_templates`'e erişemez.

### Ağlar: tek sunucuda ayrım (SG F2 P1)

Varsayılan Compose ağı yok: her servis yalnızca bağlandığı bileşenin ağında; iç ağlarda (`internal: true`) dışarı
rota yok. Tablo `tests/test_compose_networks.py`'de sabit; yeni servis ya da bağlantı tabloyu bilinçli değiştirir.

| Ağ | Bileşen | İstemciler |
|---|---|---|
| `db` | postgres | keycloak, litellm, langfuse (+işçi), portal-api, ops-api, agent-service, runs-worker, webhook-worker, api-bridge, rag-service, guard-service, voice-service, voice-worker, ingest-worker, postgres-exporter, docgen-service |
| `cache` | redis | portal-api, ops-api, agent-service, runs-worker, rag-service, guard-service, voice-agent, redis-exporter |
| `objects` | nesne deposu | objectstore-init, backup-objectstore, langfuse (+işçi), portal-api, agent-service, runs-worker, rag-service, voice-service, voice-worker, ingest-worker, docgen-service |
| `llm` | litellm | litellm-admin, portal-api, ops-api, agent-service, runs-worker, rag-service, guard-service (LiteLLM geçit ucunu çağırır), voice-service, voice-worker, ingest-worker |
| `app` | uygulama arası HTTP | portal-api, ops-api, agent-service, runs-worker, rag-service, guard-service, litellm-admin, api-bridge, voice-service, voice-agent, mailpit |
| `iam` | keycloak | portal-api, ops-api, agent-service, rag-service, voice-service (kurum belirteci JWKS), mailpit |
| `obs` | Langfuse yığını | litellm (iz) |
| `metrics` | Prometheus kazıması | kazınan servisler (iç ağ: üyesine dış rota açmaz) |
| `pub-db`, `pub-cache`, `pub-objects`, `pub-langfuse` | tek üyeli dış ağ | yalnızca 127.0.0.1 port yayını için (iç ağda yayın çalışmaz) |
| `gpu` | dış ağ | ingest-worker (vLLM `/metrics`) |
| `search-egress` | mcp-egress (web araması, WA) | agent-service, runs-worker (iç ağ, `172.30.247.0/24`; squid yalnızca Brave'e) |
| `docgen` | docgen-service (SM, ADR-108) | portal-api, agent-service, runs-worker (iç ağ; güvenilmez şablonu açan süreç `app` ağındaki öteki servislere ulaşamaz, watermark emsali) |
| `sip` | telefon yolu (TEL) | asterisk ↔ voice-agent (iç ağ; profil `telephony`) |
| `pub-asterisk` | tek üyeli dış ağ (köprü `hisar-asterisk`) | yalnızca asterisk'in SIP / RTP yayını; köprüden dışarı yeni bağlantı güvenlik duvarında düşer |

Değişmeyenler: `edge` (Traefik), `vault`, `vaultdb`, `egress`, `hookegress`, `outbound`, `sandboxk8s`, `watermark`,
`idp` (yalnızca Keycloak ↔ Grafana), `monitoring`, `dockerapi`. Dışarı çıkan işçi yok (runs-worker, voice-worker,
webhook-worker, litellm-admin, api-bridge, docgen-service yalnızca iç ağlarda; dış çağrılar vekillerden). **Bilinçli sınır:** bir
bileşen ağının istemcileri birbirine ulaşır (ör. `db`'de keycloak ve işçiler); tam ayrım F3'te NetworkPolicy ile.
Geçişte ağ ayarı değiştiği için yığın bir kez bütünüyle durdurulup kaldırılır (veri korunur; geçiş sırası
`docs/planlar/SG-F2.md` §5).

### Kurum realm'ine taşıma yedeği (YT1 §6)

Taşıma 2026-11'de bitti, araç kaldırıldı (ANAYASA §15.29). Sunucuda kalan `infra/backups/kc-migrate-*.jsonl`
dosyaları **düz metin kişisel veri** içerir (e-posta, ad, federe bağlantı; parola özeti yok): çevrimdışı ortama
alınır, sunucudan silinir.

### Hazır roller (RS)

Yedi hazır kurum rolü (docs/18) yeni kurumda onayla açılır. Var olan kurumlar için güncellemeden sonra bir kez
`make kc-sync-realms` (tek kurum: `t=<kısa ad>`); realm işareti (`hisar.default_roles`) sonraki eşitlemelerde yeniden
açılışı engeller. Rapor satırı: `hazır rol: rol:k-…`.

### Ters proxy kuralları (security Z11, Ö12)

Dışarıya yalnızca müşteriye gereken yollar açılır; yönetim yüzeyleri iç ağda kalır.

| Alt alan | Dışarı açık | Kapalı (yalnızca iç ağ / VPN) |
|---|---|---|
| `auth.` (Keycloak) | `/realms/hisar/*`, `/resources/*` | `/admin/*`, `/realms/master/*`, yönetim portu 9000 |
| `api.` (LiteLLM) | `/v1/*`, `/health/liveliness` | `/ui`, `/key/*`, `/team/*`, `/user/*`, `/spend/*`, `/model/*` |
| `portal.` | portal + portal-api | `/docs`, `/openapi.json` (üretimde kapalı) |

Kayıt (`/realms/hisar/protocol/openid-connect/registrations`) ve "doğrulama
e-postasını yeniden gönder" uçlarına proxy'de IP başına hız sınırı (Ö11).

### Parola politikası (1. tur Ö11)

Müşteri realm'i (`hisar`) en az 12, operatör realm'i (`hisar-ops`) en az 14 karakter; kullanıcı adı ve e-posta
içeremez; `infra/keycloak/password-blacklists/hisar-yaygin.txt` kara listesindeki parolalar reddedilir (küçük harfe
çevrilerek). Yeni kurulum içe aktarmada alır, var olan realm'lere `make kc-password-policy`. Liste değişince Keycloak
yeniden başlatılır. Kaynak ve içerik: aynı dizindeki README.

### E-posta (SMTP, 1. tur Ö10)

Tek yapılandırma, üç kullanıcı: Keycloak (doğrulama, davet, parola), portal/konsol (onay, yeni başvuru bildirimi),
Alertmanager (alarm). `.env`: `KC_SMTP_HOST`, `KC_SMTP_PORT`, `SMTP_STARTTLS` (587) ya da `SMTP_SSL` (465),
`SMTP_AUTH` + `SMTP_USER` / `SMTP_PASSWORD`, `ALERT_SMTP_HOST`, `ALERT_SMTP_TLS`. Sunucuda TLS yoksa `make up`
durur (`check-env`). Portal sunucu sertifikasını ve ana makine adını doğrular. Keycloak realm'leri ayarı ilk içe
aktarmada okur; sonradan değişince `make kc-smtp`. Alertmanager parolayı yalnızca kendi konteynerinde, izni 600
olan bir dosyadan okur.

### Keycloak yönetim olayları ve alarm (security Z11)

Realm'de kullanıcı ve yönetim olayları açık (`eventsEnabled`, `adminEventsEnabled`,
ayrıntılı, 90 gün). 1.9'da izleme kurulurken alarm:

- Toplu kullanıcı güncellemesi, realm başına (kurum realm'leri `t-*` ve başvuru realm'i `hisar`; DZ1 B5)
- **Kimlik sağlayıcı (IdP) oluşturma/değiştirme** ve IdP mapper'ları (security Y9)
- client scope, protocol mapper, kimlik doğrulama akışı, realm ayarı değişiklikleri

Olay satırındaki `realmName` işlemi yapan kimliğin oturum realm'idir (master'daki önyükleme yöneticisi başka realm'i
değiştirse de `master`), `clientId` istemcinin realm başına değişen iç kimliğidir (UUID; ad değil, yerelde
doğrulandı). Bu yüzden kurum realm'lerinde portalın olağan işlemleri (rol eşleme, grup üyeliği, kurum rolü) istemci
adıyla değil realm (`t-*`) + işlem türüyle ayrılır; karşılığında realm başına `KeycloakTenantRoleMappingBurst` eşiği
var (DZ1 B5). Kurallar `make log-alarm-test` ile denenir.

**Arka kanal çıkışı sunucuda (security Y8).** Keycloak portal-api'ye iç ağdan
ulaşır: `KC_PORTAL_BACKCHANNEL_URI=http://portal-api:8100/auth/backchannel-logout`
(compose servis adı). Keycloak servisindeki `extra_hosts: host-gateway` **kaldırılır**
— yalnızca yerelde host'taki portal-api'ye ulaşmak için var; sunucuda Keycloak'a
host'un tüm portlarını açar. Realm `IGNORE_EXISTING` ile içe aktarıldığından değer
ilk içe aktarmada doğru verilmeli, sonrası yönetim API'siyle.
`/auth/backchannel-logout` ters proxy'de dışarıya **kapalıdır** (Y6).
Servislerin `/metrics` ucu da dışarıya **kapalıdır** (ADR-016): Prometheus iç ağdan kazır;
rota ve hata dağılımı dışarıdan görünmemeli.

**Sır dönüşümü.** Realm `IGNORE_EXISTING` ile içe aktarıldığından `.env`'deki istemci
sırrını değiştirmek Keycloak'taki sırrı değiştirmez. Dönüşüm: yönetim API'si
(`POST /admin/realms/hisar/clients/<id>/client-secret`) → yeni değer `.env` / sır
deposu → ilgili servis yeniden başlatılır.

### Sırlar — servis başına (security Z4)

Bütün hesap ve sırların envanteri, nasıl oluştukları ve dönüşümü: `docs/18-hesaplar-ve-parolalar.md`.

Ortak `env_file` kullanılmaz; her servise yalnızca kendi değişkenleri
`environment:` ile verilir. Kodda da her servisin ayar sınıfı yalnızca kendi
alanlarını tanımlar (`hisar_core/config.py`), `tests/test_architecture.py` denetler.

| Sır | portal-api | agent-service | operatör aracı | Diğer |
|---|---|---|---|---|
| `LITELLM_MASTER_KEY` | ✅ | ❌ | ✅ | litellm |
| `KC_PORTAL_CLIENT_SECRET` | ✅ | ❌ | — | keycloak |
| `OPS_DATABASE_URL` (hisar_ops — yalnızca dizin) | ❌ | ❌ | ✅ | — |
| `DATABASE_URL` (hisar_app) | ✅ | ✅ | ✅ | — |
| `MIGRATION_DATABASE_URL` (hisar_owner) | ❌ | ❌ | yalnızca göç adımı | — |
| `SYSTEM_INGEST_KEY` (yalnızca `embedding`) | ❌ | ❌ | üretir (`make ingest-key`) | ingest-worker (alma hattı gömmesi; rag-service M2'den beri kullanmaz) |
| `RAG_TOKEN_*` (servisler arası, çift başına; SG F1.4) | ✅ (`_PORTAL`) | ✅ (`_AGENT`, `_RUNS`) | — | rag-service (üçü) |
| `OBJECTSTORE_PORTAL_DOCS_SECRET` (doküman kovası yaz/sil) | ✅ | ❌ | — | — |
| `OBJECTSTORE_INGEST_SECRET` (doküman kovası oku/sil) | ❌ | ❌ | — | ingest-worker |

Operatör aracı sunucuda web servislerinden ayrı bir ortamda (yönetim makinesi
veya tek seferlik konteyner) çalışır.

### Sır kasası: OpenBao (SG F1, ADR-091)

Uygulama sırlarının kaynağı, servis kimlikleri, veritabanı parolaları ve şifreleme hizmeti. Kapsayıcı
`openbao` (2.7.1, özetle sabit), yalnızca `vault` (iç, `172.30.246.0/24`), `vaultdb` (iç; yalnızca postgres) ve
`metrics` ağlarında; host'a port yok.
Yapılandırma `infra/openbao/bao.hcl`, servis yetkileri `infra/openbao/services.toml` (politikalar buradan üretilir).

**İlk kurulum** (bir kez): `make up` (kilit anahtarı `openbao-seal-init` ile `baoseal` volume'una üretilir) →
`make bao-init` (kurtarma anahtarları 2/3 + kök belirteci `infra/secrets/openbao-init.json`, 600; ekrana basılmaz) →
`make bao-bootstrap` (KV `hisar/`, transit, veritabanı motoru, servis politikaları, AppRole'ler; yeniden uygulanabilir)
→ `make bao-import` (servis sırları `.env`'den kasaya, `infra/openbao/services.toml` şablonlarıyla) → `make up-app`
→ iş bitince `make bao-root-revoke`. `bao-bootstrap` eksik servis kimlik dosyalarını (`infra/secrets/approle/`) yazar;
`make bao-identities` hepsini yeniler. Servisler kasaya `bao:8200` adıyla, yalnızca `vault` ağından gider (kimlik ve
belirteç bu alt ağa bağlı). Kasa yapılandırılmış ama ulaşılamıyorsa servis açılmaz. Kurulum dosyasını
(`openbao-init.json`: kurtarma anahtarları, acil durum kimliği) çevrimdışı ortama taşı, sunucudan sil. Sunucuda kalan
`infra/secrets/openbao-local.json` (600) yalnızca yedek alma ve sır yazma kimliklerini taşır (`make bao-snapshot`,
`make env-sync`); ikisi de yalnızca kapsayıcının içinden geçerli, sır okuyamaz.

**Kasa okuyucu yan konteyner (DZ3 C8).** Kendi kodumuz olup kasaya kendisi erişmeyen iki servis (voice-agent,
watermark; ayrı kilitli, `hvac` yok) sırlarını `secrets-voice-agent` / `secrets-watermark` yan konteynerinden alır.
Yan konteyner backend imajıyla `python -m hisar_core.vault_files /run/hisar-secrets` koşar, yalnızca `vault` ağında;
servisin AppRole kimliğiyle (`infra/secrets/approle/<servis>.json`) yalnızca onun KV sırrını okur, her alanı
paylaşımlı **tmpfs** birimine (`voiceagentsecrets`, `watermarksecrets`; diskte sır yok) `<ALAN>` dosyası olarak yazar,
`ready` işaretini koyar ve ayakta kalır (Docker'ın yerel birim sürücüsü tmpfs'i son kullanan konteyner çıkınca ayırır;
yan konteyner birimi tutar). 60 sn'de bir yeniden okur. Servis yan konteyner sağlıklı olunca açılır
(`depends_on: service_healthy`), `<ALAN>_FILE`'ı (salt okunur bağlı) **yalnızca açılışta** okur; dosya yoksa açılmaz
ve yeniden başlar. Servisin kendisi `vault` ağında değildir. Hangi alanın gittiği `services.toml` › `voice-agent` /
`watermark` (`reader` anahtarı yan konteyneri adlandırır; `tests/test_openbao_config.py` biçimi denetler). Servis tek
başına yeniden başlarsa birim yan konteynerde durur; `docker compose restart` hepsini durdurursa birim boşalır, yan
konteyner açılışta yeniden yazar, servis dosya gelene kadar yeniden başlar. Döndürme: docs/18 › Değiştirme.

**Veritabanı kullanıcıları (F1.6, SR; ADR-091 eki).** Uygulama servisleri Postgres'e statik `hisar_app` ile değil,
kendi kalıcı kullanıcılarıyla bağlanır: `hisar_svc_<servis>` (`make db-module-roles` kurar; yalnızca sürecin modül
rolleri `hisar_m_<modül>` + `hisar_m_core`, `infra/openbao/db-roles.toml`; koddan türetilir, CI denetler; aynı
kullanıcıyla koşan her giriş noktası sayılır, ör. ops-api için web süreci ve aracı `apps.ops_api.cli`; RLS aynen).
Parolayı kasanın veritabanı motoru sabit rolle (`database/static-roles/<servis>`) `db_rotation_period`'da bir
döndürür (24 sa, `infra/openbao/services.toml`); kullanıcı silinmez, açık bağlantılar düşmez. Servis güncel parolayı
`database/static-creds/<servis>`'ten okur, döndürme zamanına kadar önbellekte tutar, hemen sonra yeniden okur;
döndürme anında reddedilen yeni bağlantı parolayı yeniden okuyup bir kez daha dener. DBOS'un sistem motoru ve LangGraph
checkpoint havuzu da aynı kaynaktan. Kasanın yönetim rolü `hisar_vault` (süreç rollerinin parolasını değiştirebilir,
yetkilerini kullanamaz): parolası `make bao-bootstrap`'ta bir kez üretilir ve kasa hemen döndürür — parolayı yalnızca
kasa bilir. Kasa düşerse servisler eldeki parolayla çalışır (döndürme de durur; alarm `OpenBaoDown`). Kasa
politikası ya da süreç rolü değişince (kök gerekir): `make bao-root` → `make db-module-roles` → `make bao-bootstrap` →
`make up-app` → `make bao-root-revoke` (geçici kullanıcıdan sabit role geçiş sunucuda 2026-11-22'de yapıldı, SR). Göçler `hisar_owner`,
operatör konsolunun dizin okuması `hisar_ops` ile (statik) kalır. `hisar_app` girişsizdir (yetki şablonu; `make
db-module-roles` var olan kurulumda da kapatır); operatör komutları ops-api kapsayıcısında çalışır (`make tenant-*`,
`limits*`, `mcp-*` …). Uygulamanın kendi sırları yalnızca kasada (`hisar/shared`; docs/18 › Kasa asıl kaynak).

**LiteLLM yönetim geçidi (F1.8).** `litellm-admin` (iç ağ, Traefik'te rota yok, veritabanı yok) LiteLLM ana
anahtarını taşıyan tek uygulama süreci (ops-api dışında). portal-api yönetim API'sine yalnızca buradan, kendi
belirteciyle gider; geçit izin listesi ve gövde kurallarıyla denetler (`modules/platform/domain/litellm_gate.py`),
reddi `litellm_admin.denied` logu. Bağdaştırıcıya yeni bir LiteLLM yönetim yolu eklenince kural da eklenir
(test kırar). Model kaydı `models.toml`'daki dağıtımla birebir olmalı: başka adrese yönlenen model yazılamaz.

**Şifreleme hizmeti (F1.7).** Kayıtlardaki sırlar (müşteri REST API sırrı, OAuth istemci sırrı, görev tetikleyici
sırrı, webhook imza sırrı, kuyruktaki koşu / toplu ses / görüşme analizi anahtarı, Redis'teki kısa ömürlü sohbet
anahtarı) kasanın transit motorunda şifrelenir; anahtar uygulamaya girmez (ANAYASA §7.16). Amaç başına anahtar
(`api-secrets`, `runs-key`, `voice-batch`, `webhook`, `call-keys`; servis → anahtar `infra/openbao/services.toml`
› `[transit]`), bağlam kayıt kimliği (başka kayda taşınmaz), şifreli metin `bao:v<sürüm>:…`. Eski `v1.` (SecretBox)
metni okuma yolu 2026-11-20'de kalktı (`crypto-rewrap check=1` sunucuda ve yerelde 0); `API_SECRETS_KEY`,
`RUNS_KEY_SECRET`, `VOICE_BATCH_KEY_SECRET` yalnızca kasasız kurulumda (`LocalCrypto`, SecretBox) kullanılır; kasaya
yazılmaz (2026-11-20, `services.toml`), özellikler değere değil şifreleme hizmetine bakar (`make_crypto` sonucu). Anahtar döndürme: `bao write -f
transit/keys/<anahtar>/rotate` (kök) → `make crypto-rewrap` (güncel sürüme çevirir), `make crypto-rewrap check=1`
her güncellemede (`update.sh`).

**Kilit (static seal, otomatik).** Kasa her açılışta `baoseal`'daki 32 baytlık anahtarla kendiliğinden açılır.
Sınır: sunucuda kök yetkisi alan anahtara da ulaşır; koruma yedeğin / diskin çalınmasına karşı. `baoseal` volume'u
yedeğe **girmez**; anahtar ayrıca çevrimdışı saklanır (`docker run` yok: `docker compose run --rm --entrypoint cat
openbao-seal-init /openbao/seal/key | base64` ile kök terminalinde alınır, dosyaya yazılıp çevrimdışına taşınır).
Anahtar kaybolursa kasa açılmaz ve veriler okunamaz. Döndürme: yeni anahtar `previous_key` / `current_key` ile
(belgelerdeki n-1 → n), ADR ekiyle.

**Kök belirteci.** OpenBao 2.6+'da kök üretme ucu kimlik ister. `make bao-root-revoke` kökü iptal etmeden önce
yalnızca bu uca yetkili **acil durum kimliği** kurar (AppRole `break-glass`, yalnızca kapsayıcının içinden,
`127.0.0.1/32`); `make bao-root` bu kimlik + kurtarma anahtarlarının yeter sayısıyla yeni kök üretir. Kurulum dosyası
(kurtarma anahtarları + acil durum kimliği) ikisi birlikte gereklidir.

**Yedek.** `make bao-snapshot` → `infra/backups/openbao-<zaman>.snap` (şifreli; kilit anahtarı olmadan açılmaz). Kök
gerekmez: yalnızca anlık görüntü yetkili **yedek kimliği** (AppRole `backup`, kapsayıcı içinden; `make bao-bootstrap`
kurar). Geri yükleme: aynı kilit anahtarıyla `bao operator raft snapshot restore -force` (kök belirteciyle).

**Kilit anahtarı emaneti ve tatbikat (geri dönüşün tek yolu).** Kilit anahtarı kaybolursa kasa ve bütün anlık
görüntüler okunamaz; kurtarma anahtarları veriyi açmaz. Yeniden üretilebilenler (servis belirteçleri, kendi
parolalarımız, geçici DB kullanıcıları) yeni kasayla döner; transit anahtarlarıyla şifrelenmiş müşteri sırları
döner**mez** (müşteri yeniden girer). Bu yüzden:
- `make bao-seal-export` → `infra/secrets/openbao-seal-<tarih>.enc`: anahtar parolayla şifreli (scrypt + AES-GCM, parola
  en az 16 karakter, `BAO_SEAL_PASSPHRASE` ya da sorulur). Dosya **iki ayrı çevrimdışı yere** (ör. kasa dolabı ve
  banka kiralık kasası); parola dosyayla aynı yerde tutulmaz. Sunucudan silinir. Kilit anahtarı döndürülünce yenilenir.
- `make bao-restore-verify` (ayda bir): son anlık görüntüyü emanetteki anahtarla yalıtılmış geçici kasada
  (`infra/openbao/verify.compose.yml`) açar, acil durum kimliğiyle girişi dener, geçici volume'ları siler. Canlı kasaya
  dokunmaz. Sonuç çalışma günlüğüne yazılır.

**İzleme.** Prometheus `openbao` işi (`/v1/sys/metrics`); alarmlar `OpenBaoDown`, `OpenBaoSealed`. Denetim kaydı
(her istek, değerler HMAC'li) stdout → Alloy → Loki (`{container="openbao"}`). `make bao-status`.

### VLAN'da TLS'siz deneme (alan adı ve sertifika gelmeden)

Yalnızca iç ağ / VPN; gerçek müşteri verisi YOK — parola ve API anahtarı VLAN içinde şifresiz gider.

| `.env` | Değer |
|---|---|
| `PROXY_BIND` | sunucunun özel IP'si (ör. `172.16.225.10`) — dışarı açılan tek port Traefik |
| `PORTAL_HOST` / `API_HOST` / `OPS_HOST` / `KC_HOST` | `portal.hisar.lan` / `api.hisar.lan` / `ops.hisar.lan` / `giris.hisar.lan` |
| `KC_HOSTNAME` | `http://login.hisar.lan:<PROXY_PORT>` |

| `HISAR_ENV` | `test` — üretim denetimi (`staging`/`prod`) TLS ve Secure çerez ister; TLS'siz denemede `test` |

Sonra `make up && make up-app && make kc-portal` (portal ve operatör konsolu yönlendirme adresleri). İstemcide
`/etc/hosts`: `<IP> portal.hisar.lan api.hisar.lan ops.hisar.lan giris.hisar.lan`. Keycloak'ın giriş sayfaları
Traefik'ten (`/realms/hisar/`, `/realms/hisar-ops/`, `/resources/`); `/admin` ve `master` realm'i kapalı —
yönetim yalnızca sunucuda `127.0.0.1:8180`. Keycloak istemci adresini yalnızca Traefik'in `X-Forwarded-For`
başlığından alır (`sslRequired=external`: özel ağdan HTTP'ye izin). Docker'ın yayımladığı portları ufw
süzmez: koruma bağlanılan adrestir (özel IP), dış erişim ağ geçidinde kapalı olmalı.

## Üretim ağ topolojisi (ADR-035)

```
İnternet ── WAF / yük dengeleyici (genel IP) ── 80, 443 ──▶ Uygulama sunucusu 172.16.225.10
                                                              Traefik :80 → 443, :443 TLS (Let's Encrypt)
                                                              ├─ hisarportal.bulutpark.cloud → portal + /api (portal-api)
                                                              ├─ hisarapi.bulutpark.cloud    → /v1 (agent-service, LiteLLM), gömme
                                                              ├─ hisargiris.bulutpark.cloud  → Keycloak hisar / hisar-ops (admin kapalı)
                                                              └─ hisarops.bulutpark.cloud    → operatör konsolu (parola + TOTP)
                                                              127.0.0.1: Grafana, Prometheus, Langfuse, LiteLLM UI, Keycloak yönetimi
                                                       ┌────── models.toml portları, 9100, 9400, 12345 ──────┐
                                                       ▼                                                      │
                                          GPU sunucusu 172.16.225.20 ── 3100 (Alloy → Loki) ─────────────────┘
```

| Kaynak → hedef | Port | Not |
|---|---|---|
| İnternet → WAF/LB → uygulama | 80, 443 | Tek giriş; 80 yalnızca yönlendirme + ACME |
| Uygulama → GPU | `models.toml`'daki açık + beklemedeki model portları (`make gpu-firewall`) | Model istekleri |
| Uygulama → GPU | 9100, 9400, 12345 | Prometheus kazıması (`make gpu-targets`) |
| GPU → uygulama | 3100 | Alloy log gönderimi (`LOKI_BIND`, `.env.gpu` `LOKI_PUSH_URL`) |
| Yönetim (VPN) → iki sunucu | 22 | SSH; internete kapalı |
| Deneme softphone'u (VPN / ofis) → uygulama | 5061/tcp, 20000–20099/udp | Yalnızca telefon açıkken ve `TELEPHONY_ALLOW_IPS`'ten (SIP TLS + SRTP; TEL, ADR-106) |
| Uygulama → dışarı | 587 / 465, 443 | SMTP; Let's Encrypt; MCP yalnızca squid izin listesi; yedek kopyası |
| GPU → dışarı | 443 | Yalnızca sunucu, model indirirken (Hugging Face); model konteynerleri sunucu dışına yeni bağlantı açamaz (`hisar-models` köprüsünden dışarı DROP); sunucunun kendisine erişim ufw INPUT kurallarına bağlı |

**Docker portları ve ufw.** Docker yayımladığı portların kuralını ufw'den önce ekler; ufw bunları süzmez. Sunucu içi
kısıtlar `make host-firewall` (uygulama) ve `make gpu-firewall` (GPU) ile `DOCKER-USER` zincirine yazılır
(`infra/host/docker-firewall.sh`, açılışta systemd). SSH (22) bu zincirde değildir; kilitlenme riski yok. Ayar ve
bütün değerler (`.env` / `.env.gpu`, `models.toml` portları) zincire dokunmadan önce okunur; zincir tek
`iptables-restore --noflush` işlemiyle değişir (ya tamamen ya hiç). Ayar eksikse önceki kurallar kalır, betik durur.
GPU'da model köprüsünden (`hisar-models`) dışarı yeni bağlantı düşürülür (`-i hisar-models ! -o hisar-models -j DROP`,
`ESTABLISHED` kuralından sonra): uygulama sunucusundan gelen istekler ve yanıtları geçer, konteyner sunucu dışına
yeni bağlantı açamaz (sunucunun kendisine erişim ufw INPUT kurallarına bağlı). Kural köprü kurulmadan da geçerlidir;
sıra `make gpu-firewall` → `make gpu-up`. Uygulama sunucusunda aynı desen telefon köprüsü (`hisar-asterisk`) için;
SIP TLS ve RTP aralığı yalnızca `TELEPHONY_ALLOW_IPS`'ten, liste boşsa kapalı (yukarıda › Telefon denemesi).

**Ağ ekibinden istenecekler.**
1. DNS A kayıtları: `hisarportal`, `hisarapi`, `hisargiris`, `hisarops` (`.bulutpark.cloud`) → WAF/LB genel IP'si.
2. WAF/LB → `172.16.225.10:80` ve `:443`; başka gelen port yok.
3. WAF modu: TLS'i WAF mı sonlandırıyor (L7, `TRUSTED_PROXY_MODE=headers`) yoksa geçiş mi (L4, `proxy`)?
   WAF'ın uygulama sunucusuna bağlandığı iç IP'ler → `TRUSTED_PROXY_IPS`.
4. 80'de `/.well-known/acme-challenge/` istekleri Traefik'e geçmeli (Let's Encrypt HTTP-01).
5. Uygulama sunucusundan dışarı: SMTP (587 ya da 465) ve 443.
6. SSH yalnızca VPN'den.

Geçiş adımları: `docs/16-production-cutoveri.md` (betik: `infra/host/production-cutover.sh`). Ağ ekibi için ölçülmüş
port ve akış listesi: `docs/17-ag-mimarisi.md`.

## Sohbet arayüzü

Ayrı bir sohbet ürünü (Open WebUI) **kurulmaz** (karar 2026-10-06, ADR-008). Sohbet portalın kendisinde:
"Asistana sor", playground ve müşteri uygulamasına gömülen pencere (ADR-020); müşteri kodu OpenAI uyumlu
`api.` üzerinden bağlanır.

## Dağıtım akışı

```
git push → CI: test + imaj derle → kayıt defterine gönder
         → sunucuda: compose pull + up -d
```

Faz 1'de dağıtım elle tetiklenir. Aşamalı yayın Faz 2 işi.

Veritabanı göçü dağıtımdan ÖNCE çalışır ve geriye uyumlu olmalı (önce sütun ekle,
sonra kod dağıt, sonra eski sütunu kaldır).

### Bakım penceresi ve kuyruk boşaltma (ADR-096)

Sunucuda sürüm yükseltme `infra/host/update.sh` ile (docs/16 › Sürüm yükseltme). Göç eski kodla birlikte
çalışamıyorsa ya da kuyruktaki satırın çözümlenmesi değişiyorsa güncelleme **bakım penceresinden** geçer:

- **Ne zaman açılır:** `PREV..HEAD` aralığında `infra/host/maintenance-required` değiştiyse (`PLAN_MAINTENANCE=1`)
  ya da `infra/host/drain-required` değiştiyse (`PLAN_DRAIN=1`, pencereyi de açar). İşaret dosyası tek satır
  gerekçedir; değişikliği pencere kodunu içeren commit'ten önce olamaz (`tests/test_update_plan.py`, CI'da tam
  geçmişle). Elle: `update.sh --maintenance`, `update.sh --drain`. `--clean`'de ikisi de atlanır (veri sıfırdan).
- **Ne zaman boşaltma gerekir:** DBOS iş akışı sınıf / örnek adı, kuyruk ya da iş akışı adı değişince. DBOS
  kuyruktaki satırı yeni kodda adla çözer; `DBOS.patch_async` yalnızca iş akışı gövdesinin içini sürümler, satır
  gövdeye hiç girmez (ANAYASA §8). Kuyruk adları `<modül>.<iş>` biçimindedir (ör. `harness.runs`, `voice.batch`).
- **Sıra:** Plan → Yedek (pencere dışı, ek güvence) → Traefik üretim ayarı → Çekirdek (`make up`) → `kc-provisioner` → **ön derleme**
  (`hisar-backend:local`'in eski imaj kimliği durum kaydına, sonra `dc --profile app build` ve `make sandbox-image`,
  eski kod çalışırken) → (**kuyruk boşaltma**) → **durdurma** (`dc stop traefik`, uygulama profilindeki servisler adlarıyla — `stop_app_services`: Compose'un
  interpolasyonlu modelinden (değerler yalnızca boruda, yalnızca adlar okunur) `app` profilliler; Postgres, Redis, Keycloak, OpenBao açık) → **pencere içinde yedek** → `db-service-roles` + `migrate` → `bao-bootstrap`
  (yalnızca kök belirteci varsa, `has_root_token`) → (kasa yapılandırması değiştiyse `bao-import`; `host/vault.sh`
  `vault_setup`, pencere dışında da aynı sıra; kasa yapılandırması değişip kök yoksa betik kod çekilmeden zaten durur, pencere
  açılmaz) → `make kc-sync-realms` (yeni imajdan, giriş kapalıyken; hatası pencereyi yarıda bırakır, giriş açılmaz) → `make up-app` (sandbox imajı ve küme adımları dahil; Traefik burada açılır) → (zamanlamalar sürdürülür,
  `list_schedules` ile doğrulanır) → durum kaydı silinir. Normal "Uygulama" adımı bu yolda ayrıca çalışmaz.
- **Kuyruk boşaltma:** `dc stop traefik` ile dış giriş kapanır; `make jobs-drain` yeni imajdan tek seferlik
  konteynerde koşar (`compose run --rm --no-deps ops-api python -m apps.ops_api.cli jobs drain`; çalışan ops-api
  eski koddur). Komut etkin zamanlamaları `pause_schedule` ile duraklatır ve adlarını durum kaydına yazar; çalışan
  işçiler bekleyen ve süren işleri (içeriden doğan alt işler ve outbox olayları dahil) bitirir;
  `list_workflows(status=ENQUEUED, PENDING, DELAYED)` 5 sn arayla okunur, boş dönünce güncelleme sürer. Süre
  `JOBS_DRAIN_TIMEOUT_S` = 1800 sn (K7; prova için `JOBS_DRAIN_TIMEOUT_S=<sn> update.sh` ya da
  `make jobs-drain timeout=<sn>`). Süre dolarsa kalan işler girdisiz listelenir (iş akışı, kuyruk, durum, kimlik öneki;
  `DELAYED` işte başlama zamanı), zamanlamalar sürdürülür, Traefik açılır, betik **hiçbir uygulama servisi
  değişmeden** 1 ile durur. Gece penceresini bekleyen toplu ses işi ya da dayanıklı uykudaki webhook yeniden denemesi
  boşaltmayı uzatır: operatör pencere dışında yeniden dener (yazılan komut, › Yarım kalan güncelleme). Boşaltma sırasında
  biten işlerin sonuçları pencere içindeki yedektedir.
- **CAK güncellemesi** pencere ya da boşaltma istemez (iş akışı ve kuyruk adları aynı, göç yok; olay iş akışının eski
  kayıtlı çıktısı yeni kodda okunur). `limits.toml` anahtarları değiştiği için bütün uygulama servisleri birlikte
  kurulur; `backend/` ve `limits.toml` değişikliğinde `update.sh` bunu kendisi yapar (`make up-app`). `make up-app` önce
  Compose servislerini, birkaç dakika sonra kümedeki sandbox-service'i yeniler. Arada yeni agent-service eski
  sandbox-service ile çalışır: kod çalışır, ama o aralıkta sohbetin dosyaları saklanmaz ve geri gelmez (depodaki kayıt
  korunur). Pencere bu aralığı kapatmaz: Traefik de `make up-app`'in ilk adımında açılır. Ters sıra yalnızca geri
  dönüşte olur (eski agent-service + yeni sandbox-service): kod oturumu yenilenmediği için 90 sn'de düşer.
  Kurumun hazır havuzu ilk kod çalıştırmada yeni şablonla kurulur, ilk açılış yavaştır. Diskli eski alanlar (`w-`)
  taşınmaz: açık alan sayılmaz, ama podu çalışıyorsa süresi dolana kadar kurumun pod kotasında yer tutar; süresi
  dolunca denetleyici diskiyle siler.
- **Süre:** derleme pencere dışında; pencere = durdurma + yedek + göç + açılış (boşaltma varsa önce o).
- **Kullanıcıya etkisi:** `dc stop traefik` dış girişin hepsini kapatır: portal, ops konsolu, Keycloak giriş
  sayfaları, genel `/v1` API ve gömülü sohbet pencere boyunca erişilemez.
- **Durum kaydı `infra/.drain-state.json`** (git'te yok, sır yok): boşaltma ve bakım penceresinin ortak kaydı; eski
  `hisar-backend:local` imaj kimliği (ilk derlemeden önce bir kez yazılır, sonraki derlemeler üzerine yazmaz) ve
  duraklatılan zamanlamalar. Yaşam döngüsü: (a) pencere yolunun başında, ilk derlemeden önce oluşur; (b) `make up-app`,
  zamanlamaların sürdürülmesi ve doğrulamadan sonra silinir; (c) güncellemenin başında kayıt varsa önceki güncelleme
  yarım kalmıştır: betik hiçbir şey değiştirmeden durur, kayıttaki imaj kimliğini ve duraklatılmış zamanlamaları
  gösterir; operatör ya önce geri yüklemeyi tamamlar (aşağıda › Geri alma) ve kaydı siler ya da
  yazılan komut ve `--resume-drain-state` ile aynı kaydı bilerek kullanır (› Yarım kalan güncelleme); (d) `update.sh --clean` kaydı siler.

## Sürekli tümleştirme (CI)

`.github/workflows/ci.yml` (ADR-103): kod değişen her PR'da ve `main`'e her push'ta tam takım; yalnızca belge
değişen PR'da (belge tanımı ADR-103 madde 3, `.github/scripts/ci_parts.py`) ağır işler atlanır, kapı kaydı, güvenlik
taraması ve belge testleri koşar. Atlanan iş "Success" raporlar.

| İş | Ne yapar |
|---|---|
| Kapı kaydı | `.github/scripts/tl_approval.py`: her commit'te `TL onayı:` satırı, kod / alan belgesi değiştirende `Denetim:` kaydı (ANAYASA §10, ADR-093); koşulsuz |
| Kapsam | `ci_parts.py scope`: PR'da fark `git diff --name-only BASE...HEAD` (birleşme tabanı), yalnızca belgeyse `docs_only=true`; boş fark, hata ya da push tam koşu |
| Backend testleri (3 parça) | matrix; `uv sync --frozen`; Node 24 + `npm ci --prefix ../tools/pyright` (kilitli pyright 1.1.414, ADR-094); `pytest -q` parçanın yollarıyla (`ci_parts.py args <n>`; son parça "geri kalan her şey", canlı testler hariç) |
| Backend denetimi | ruff (iki komut); `ci_parts.py check`: üç parçanın `--collect-only` birleşimi aynı commit'in tam listesine eşit, kesişim boş |
| Belge testleri | yalnızca belge PR'ında: `ci_parts.py docs-tests` listesi (ADR-103 madde 3) |
| Ayrı servisler | `infra/voice-agent` kendi ruff + pytest'i; `infra/watermark` ruff (backend yapılandırmasıyla) |
| Ön yüz denetimleri | `npm ci`; API tipleri `openapi.json` ile aynı; `tsc -b --noEmit`; eslint; `prettier --check src e2e` |
| Ön yüz testleri (2 parça) | matrix; `vitest run --shard=<n>/2` |
| Altyapı yapılandırması | compose dosyaları örnek ortamla; sunucu betikleri (shellcheck); alarm kuralları (promtool) |
| Güvenlik taraması (DZ3 C9) | `infra/security/pip-audit.sh`: üç kilit (backend, voice-agent, watermark), her bulguda kırmızı; `npm audit --omit=dev --audit-level=high` (ön yüz); koşulsuz |
| CI sonucu | her zaman koşar (`if: always()`); bir iş `failure` ya da `cancelled` ise kırmızı, `skipped` geçer; zorunlu kontrol açılırsa yalnızca buna bağlanır |

**Ruff kapsamı (DZ2, yığın 19):** `ruff check .` (backend) ve `ruff check --config pyproject.toml ../evals ../infra`.
`--config` verilince ruff iç içe yapılandırmayı okumadığı için `infra/voice-agent` `extend-exclude` ile açıkça
dışarıda (kendi adımı var). Kod standardı kuralları (PLR2004, FBT001 / FBT002, PLW0603, `N`, BLE001, C901 ≤ 12,
PLR0915 ≤ 60, RUF100) ruff'ın kendisinde; bugünkü ihlaller satırdaki `noqa` yorumunda (`DZ2 taban (ADR-094)`), izin
listesi girdileri `izin (ADR-094): <gerekçe>` etiketiyle. `tests/test_ruff_baseline.py` ikisini ayrı sayar, tabanla
tam eşitlik ve izin tavanı denetler.

**pyright: tek kapı `tests/test_type_checking.py` (ADR-094 ek 2).** CI'da pyright yalnızca kurulur; ayrı bir
`pyright` adımı yoktur. Test pyright'ı `--outputjson` ile koşturur, çıkış koduna değil tabana bakar (çıkış 2–4,
araç ya da yapılandırma hatası: kırmızı). Tabanlar `backend/tests/baselines/`: `pyright_errors.json` (dosya →
kapsayan ad [kural] → sayı), `pyright_standard.json` (standart kipteki eski dosyalar; yeni dosya `[tool.pyright]`
`strict` listesinde olmalı), `type_ignore.json`. Yapılandırma `backend/pyproject.toml` `[tool.pyright]`.

**Güvenlik taraması (DZ3 C9, ADR-079).** pip-audit önem süzgeci tanımaz: her bulgu işi kırar. pip-audit `uv.lock`
okumadığı için betik kilidi `uv export` ile sabit sürüm listesine çevirir (`--no-deps --disable-pip`; pip-audit backend
kilidinin geliştirme grubundan). Düzeltme kurulamıyorsa (ör. düzeltilmiş sürüm iki haftalık değil, §7.14) bulgu
`infra/security/pip-audit-ignore.txt`'e kimlik, bitiş tarihi ve gerekçeyle yazılır (`--ignore-vuln`); bitiş tarihi
geçen satır `tests/test_pip_audit_ignore.py`'yi ve taramayı kırar (uzatmak TL kararı). npm audit PR kapısında
(`ci.yml` › security) üretim bağımlılıklarında HIGH ve üstünde kırar (`--omit=dev`); gecelik iş ön yüzün tam ağacını
(geliştirme bağımlılıkları dahil) HIGH ve üstünde denetler (NA2).
**Gecelik tarama** (`.github/workflows/security-nightly.yml`, 04:30 TSİ ve elle): Trivy 0.75.0 (özetle), yalnızca HIGH /
CRITICAL, bulguda iş kırmızı; başarısız zamanlanmış iş GitHub bildirimiyle (iş akışını son değiştirene e-posta)
duyurulur. Kapsam: `compose.yml` ve `compose.gpu.yml`'deki dış imajlar (özetiyle, `--ignore-unfixed`); `trivy fs` ile
üç `uv.lock`, `frontend/package-lock.json` ve `tools/pyright/package-lock.json` (Trivy npm kilidinde geliştirme
bağımlılıklarını raporlamaz; ön yüzün geliştirme ağacını aynı iş akışının `npm-audit` işi `npm audit
--audit-level=high` ile kapsar); gece derlenen `hisar-watermark`,
`hisar-sandbox`, `hisar-sandbox-browser`. voice-agent imajı (torch'lu) kilit taramasıyla kapsanır; vLLM model
imajları (`compose.gpu.models.yml`, onlarca GB) runner diskine sığmaz, gecelik kapsamın dışında (özetle sabit;
yükseltmede yayın notu ve taramayla). Düzeltmesi henüz kurulamayan imaj bulgusu (ADR-079 ek 1)
`infra/security/trivyignore.yaml`'a (Trivy'nin `--ignorefile` biçimi; dosya boş başlar) `id`, `purls` / `paths`,
`statement` ve `expired_at` ile yazılır: bitiş eklendiği günden en çok 45 gün sonrası (bitiş günü dahil değil, çünkü
Trivy `expired_at`'ı gün başında düşürür), tek pakete daraltılamayan satırın
`statement`'ı `Daraltılamaz: ` önekiyle başlar ve satır TL kararıyla girer; sandbox ve tarayıcı imajı satırı `security`
danışmasıyla. Süresi geçen satırı Trivy uygulamaz (iş kırmızıya döner); uzatmak TL kararı. Dosyayı yalnızca `images` ve
`own-images` işleri ile `scan.sh` imaj adımı okur; `locks` işi ve pip-audit / npm audit okumaz;
`tests/test_pip_audit_ignore.py` biçimi ve kapsamı denetler. Semgrep
CI'da yok (TL 2026-11-22); `make security-scan` (`infra/security/scan.sh`) tam raporu elle üretir, pip-audit adımı
aynı betikle.

**Süre (yerel ölçüm, 2026-11-23):** `test_type_checking.py` ~10 sn (pyright tam tarama); backend mimari ve kod
standardı testleri (`test_architecture`, `test_modules`, `test_code_standard`, `test_ruff_baseline`) ~17 sn; ön yüz
`architecture.test.ts` + `code-standard.test.ts` ~3 sn. Backend işinin zaman aşımı 20 dk.

## İzleme (ADR-016)

Prometheus (metrik) + Loki (log) + Alloy (toplayıcı) + Alertmanager (alarm) +
Grafana (görüntü), hepsi kendi sunucumuzda. Yapılandırma `infra/observability/`;
compose `observability` profili. Yapay zekâ izleri ayrıca Langfuse v4'te (ADR-005, H16): LiteLLM `langfuse_otel`
geri çağrısıyla OTel üzerinden gönderir (`LANGFUSE_HOST` iç adres; yoksa Cloud'a giderdi, `tests/test_litellm_config.py`
denetler), içerik `turn_off_message_logging` ile gizli. Okuma API'si v4'te Observations API v2 (`/api/public/v2/observations`).

### Kaynaklar

| Kaynak | Metrik | Log | Nerede |
|---|---|---|---|
| portal-api (iş kuyruğu göstergeleri dahil), agent-service, rag-service, guard-service (koruma denetimi ve yargıç göstergeleri), docgen-service, voice-service, ingest-worker, webhook-worker, runs-worker (görev göstergeleri), voice-worker, litellm-admin | İstek sayısı, 5xx, p95 gecikme (`/metrics`, iç `METRICS_PORT`; her biri `targets/app.yml`'de, `tests/test_compose_hardening.py` denetler) | JSON satır, `request_id`, `tenant_id` | Sanal sunucu |
| voice-agent, watermark | — (metrik ucu yok; konteyner healthcheck'i ve cAdvisor) | Konteyner çıktısı | Sanal sunucu |
| LiteLLM | İstek, hata, harcama (Prometheus çıktısı lisans gerektirirse harcama tablosundan) | Konteyner çıktısı, içerik kapalı | Sanal sunucu |
| Keycloak | — | Kullanıcı ve yönetim olayları (`jboss-logging` dinleyicisi) | Sanal sunucu |
| Postgres, Redis | Bağlantı, bellek, ayakta mı (exporter) | Konteyner çıktısı | Sanal sunucu |
| Konteynerler | CPU, bellek, yeniden başlama (Alloy'un yerleşik cAdvisor'ı, ham cgroup; ad `docker_container_info`'dan) | stdout/stderr (salt okuma `docker-api` vekili üzerinden, ADR-016) | Her makine |
| vLLM | Kuyruk, KV cache, TTFT, TPOT (`/metrics`) | Konteyner çıktısı | GPU sunucusu |
| GPU | Kullanım, bellek, sıcaklık, güç (NVIDIA `dcgm-exporter`) | — | GPU sunucusu |
| Makine | Disk, bellek, CPU (node-exporter) | — | Her sunucu |
| Ollama (yalnızca yerel) | — | `~/.ollama/logs/server.log` | Geliştirici makinesi |

**Uygulama sunucusunun makinesi (DZ1 B3):** monitoring profilinde `node-exporter` (GPU'dakiyle aynı imaj + özet; host
kökü `/host`'a `ro,rslave`, yalnızca `monitoring` ağı, host'ta port yok), Prometheus `node` işi (`host: app-1`).
`DiskAlmostFull` Postgres, Loki, nesne deposu ve yedeklerin diskini de görür. Docker Desktop kökü paylaşımlı bağlamadığı
için `rslave`'i reddeder: Makefile macOS'ta `NODE_EXPORTER_MOUNT_OPTS=ro` verir (yerelde ölçülen Docker'ın sanal
makinesidir); sunucu biçimi değişmez.

**GPU hedefleri:** Prometheus GPU sunucusunu `targets/gpu*.yml`'den kazır. `make gpu-targets` (`make up-mon` de
çağırır; model kataloğu değişen her güncellemede `update.sh` da, `models-sync` ile aynı koşulda) `.env`'deki
`GPU_HOST_IP` ve `models.toml`'daki **açık** vLLM modellerinin portlarından `gpu.local.yml`'i üretir (git'te
izlenmez; GPU yoksa boş liste). Beklemedeki ya da emekli modelin hedefi yoktur; durum süzgeci GPU betikleriyle ortak
(`infra/gpu/model_states.py`). GPU sunucusunun güvenlik duvarı bu portları yalnızca uygulama sunucusuna açar.
Hedefler: vLLM portları, dcgm-exporter (9400), node-exporter (9100) ve GPU'daki Alloy (12345, DZ1 B6; log gönderimi
durursa `ServiceDown`). Alloy `${HOST_IP}:12345`'te yayımlanır ve uygulama sunucusundaki kalıpla `bash` / `/dev/tcp`
healthcheck taşır (imajda wget / curl yok). **12345 Alloy'un hata ayıklama arayüzünü de sunar; daraltma yalnızca
güvenlik duvarıyladır** (`host/docker-firewall.sh gpu`: 12345 yalnızca `APP_HOST_IP`). Sunucuda: `make gpu-up`,
`make gpu-firewall` (GPU sunucusunda), `make gpu-targets` (uygulama sunucusunda).

### Panolar (Grafana, kod olarak)

`infra/observability/grafana/tools/build_dashboards.py` (+ `product_dashboards.py`) üretir; JSON elle düzenlenmez.
Grafana açılışta **Genel durum**'u gösterir. Erişim SSH tüneliyle (`ssh -N -L 3001:127.0.0.1:3001 …`).

| Pano | İçerik |
|---|---|
| Genel durum | Her servis ayakta mı (metrik ucu olanlar `up`, olmayanlar — LiteLLM, Keycloak, runs-worker, nesne deposu — konteyner çalışıyor mu), vLLM model başına, GPU, izleme; son 1 saatin 5xx, p95, asistan hatası, hata logu, yeniden başlayan konteyner; etkin alarmlar |
| Sistem | İstek, 5xx, gecikme, en yavaş rotalar, konteyner bellek/CPU, Postgres, Redis |
| Ürün | Asistan koşuları (kanal, sonuç, hata kategorisi, p95, yeniden deneme / yedek / boş cevap), otonom görevler (koşu, onaysız yazma, iniş, duraklama, bütçe), DBOS kuyrukları, arama ve koruma, dış API (/v1) |
| Sandbox | sandbox-service, denetleyici, açık sandbox, OOM, açılış süresi p95, hazır havuz, açma isteğinin sonucu, kod sırası (sonuç, beklenen yer, bekleme p95), alan ve sohbet dosyası olayları, kurum pod'larının bellek/CPU'su |
| Loglar | Servis, seviye, request_id ile arama; olaya göre hata/uyarı; Keycloak olayları |
| GPU / vLLM | Model durumu, kuyruk, KV cache, TTFT, önek önbelleği isabet oranı (`vllm:prefix_cache_hits_total` / `vllm:prefix_cache_queries_total`, model başına; ad sunucunun `/metrics`'inde doğrulanır), üretim hızı, GPU kullanım/sıcaklık/bellek, makine |

### Alarmlar

Kurallar dosyada (`infra/observability/prometheus/rules/`, `loki/rules/`). Metrik
kuralları `make alarm-test` (promtool birim testi, tetiklenir/tetiklenmez durumu ve
Türkçe metin), log kuralları `make log-alarm-test` (her kural için örnek satırlar yerel Loki'ye, ardından ruler'ın
`GET /prometheus/api/v1/alerts` ucunda beklenen alarm pending / firing, olmaması gereken yok; `make up-mon`) ve
`make alarm-fire` (sentetik log → e-posta) ile denenir. Loki'nin `-verify-config`'i kural dosyalarını yüklemediği için
CI'da kullanılmaz. Eşik değiştirmek = kural dosyası + test PR'ı.

**Seviye etiketi (`level`, DZ1 B4).** JSON yazanlarda ortak `stage.json` (`level` alanı: uygulama, Keycloak, LiteLLM,
RustFS, ClickHouse). Düz metin ya da başka alan adıyla yazanlar Alloy'da servis başına: Postgres regex (`WARNING` →
warn, `ERROR | FATAL | PANIC` → error, diğerleri info; `jsonlog` yalnızca `logging_collector` ile dosyaya yazar),
Redis işaret karakteri (`#` → warn, diğerleri info), OpenBao `log_format = "json"` ile `@level`, voice-agent loguru
`serialize=True` (`diagnose=False`) ile `record.level.name`. ClickHouse günlüğü stdout'a JSON ve `warning` seviyesinde
(`infra/clickhouse/logging.xml`; debug / trace sorgu metni taşır, dosya günlüğü kapalı). Ortak şablon tek kümeye
indirir: debug | info | warn | error (panic → error; log, information, notice → info). Denetim kaydı satırları
(OpenBao) ve biçim dışı açılış satırları etiketsiz kalır.

| Alarm | Koşul | Süre | Önem |
|---|---|---|---|
| `ServiceDown` | Kazınan hedef yanıt vermiyor | 2 dk | kritik |
| `HighErrorRate` | Servis 5xx oranı > %1 | 5 dk | uyarı |
| `HighLatency` | Servis p95 > 1 sn | 10 dk | uyarı |
| `AssistantErrorRateHigh` | Asistan koşularında bizim tarafımızdaki hata (model, zaman aşımı, iç, arama) > %5; eval hariç (ADR-032) | 10 dk | uyarı |
| `AssistantLatencyHigh` | Asistan koşusu p95 > 30 sn; eval hariç (ADR-032) | 10 dk | uyarı |
| `AssistantEmptyAnswerRateHigh` | Yeniden denemelere rağmen boş kalan koşu (yedek model yalnız kesintide devreye girer) > %5 (ADR-050); ayrıntı Analitik › Koşular | 15 dk | uyarı |
| `TaskFailureRateHigh` | Son 1 saatte otonom görev koşularının > %50'si başarısız (en az 4 koşu; OT); kendiliğinden duranlar `hisar_task_auto_paused_total` | 15 dk | uyarı |
| `TaskAutoWriteFailureRateHigh` | Görevlerin kurala uyan onaysız yazmalarının > %20'si bağlı sistemde başarısız (1 sa, en az 5; OT O3): kural geniş, sistem değişti ya da kimlik düştü | 15 dk | uyarı |
| `TaskAutoBudgetExceeded` | Onaysız yazma denemelerinin > %30'u koşu ya da gün bütçesine takılıp onaya düştü (1 sa, en az 5; OT O3) | 15 dk | uyarı |
| `TaskFullAutonomyFailures` | Kademe 4 görevlerin onaysız yazmalarının > %5'i başarısız (1 sa, en az 5; OT O4); Görevler › Tam otonomiyi durdur hepsini kademe 3'e indirir | 15 dk | uyarı |
| `TaskFullAutonomyEnabled` | Bir kurum sahibi "Tam otonomiye izin ver"i açtı (son 15 dk; OT O4, operatörün bilgisi için); kurum denetim kaydında `task.full_autonomy_enabled` | — | uyarı |
| `JobsWaitingTooLong` | Bir DBOS kuyruğunda bekleyen işlerin p95 yaşı > 30 dk (`hisar_jobs_wait_p95_seconds`, H17): işçi durmuş ya da kuyruk taşıyor; derinlik `hisar_jobs_queued` | 15 dk | uyarı |
| `JobsFailing` | Bir iş akışında son bir saatte 3'ten fazla iş denemelere rağmen hatayla bitti (`hisar_jobs_failed_recent`); ayrıntı yalnızca logda (Loki'de `level=error` ve `job_id`) | 5 dk | uyarı |
| `GuardJudgeUnavailable` | Koruma yargıcına 10 dk'da 5'ten fazla kez ulaşılamadı ya da zaman aşımı (`hisar_guard_judge_unavailable_total`, yalnızca `reason` = `unavailable` / `timeout`; bütçe ve izin kurumun durumu, sayılmaz): istekler geçer, `unchecked` sayılır, kural katmanı sürer (KS K3). Seçili yargıç modeline ve LiteLLM'e bak | 10 dk | uyarı |
| `RunDetailWriteFailing` | Son 1 saatte koşu ayrıntılarının > %10'u yazılamadı ve en az 5 hata var (`hisar_run_detail_total`, `mask_failed` + `store_failed` + `overloaded`; bu arada silinen koşu, `gone`, sayılmaz; KAY, ADR-112). Cevaplar etkilenmez. Neden: Loki'de `agent.run_detail_failed` (`stage`, `reason`); sürerse `RUN_DETAIL_ENABLED=false` | 15 dk | uyarı |
| `OpenBaoDown` | Sır kasasına ulaşılamıyor (`up{job="openbao"} == 0`): servisler eldeki parolayla sürer, döndürme durur; `make bao-status`, Loki'de openbao logları | 2 dk | kritik |
| `OpenBaoSealed` | Sır kasası kilitli (`vault_core_unsealed{job="openbao"} == 0`): kilit kendiliğinden açılmadı; baoseal volume'unda anahtar ve `current_key_id` (docs/08 › Sır kasası). Kilitliyken metrik ucu 200 döner ve seri kazınır (DZ1 B5 tatbikatı, `bao operator seal`; yeniden başlatmada static seal açar) | 2 dk | kritik |
| `ModelCatalogDrift` | LiteLLM'e `models.toml` dışında model eklenmiş, uzlaştırıcı sildi (son 15 dk; H18, `model_reconcile_log`); dış model açmak §7.13 kararı ister | — | uyarı |
| `DanglingReferences` | Başka modüldeki silinmiş kayda işaret eden yetim bağ var (`hisar_dangling_references`, ANAYASA §2 K2); olay tüketicisinin işlerine bak, kök neden bulunmadan elle silme | 30 dk | uyarı |
| `PostgresConnectionsHigh` | Bağlantı > azami değerin %80'i | 5 dk | uyarı |
| `ContainerRestarting` | Konteyner 15 dk'da 3+ kez yeniden başladı | — | uyarı |
| `ContainerMemoryHigh` | Konteyner bellek sınırının > %90'ı | 10 dk | uyarı |
| `DiskAlmostFull` | Disk > %85 | 10 dk | kritik |
| `VllmQueueDeep` | Bekleyen istek > 50 | 2 dk | kritik |
| `VllmKvCacheFull` | KV cache > %90 | 5 dk | uyarı |
| `GpuTemperatureHigh` | GPU > 85 °C | 5 dk | kritik |
| `GpuSaturated` | GPU kullanımı > %95 | 15 dk | uyarı (darboğaz) |
| `ErrorLogBurst` | Bir serviste 5 dk'da 20+ `error` satırı (Postgres hariç: ayrı eşik) | — | uyarı |
| `PostgresErrorBurst` | Postgres'te 5 dk'da 50+ `error` satırı (`ERROR`, `FATAL`, `PANIC`): parola reddi dalgası (kasa döndürmesi), yetki reddi (rol / göç), kısıt ihlali yağmuru. Eşik olağan hatanın (yerel ölçüm 2026-11-22: 5 dk'da en çok 25) iki katı (DZ1 B4) | — | uyarı |
| `LoginFailureSpike` | Keycloak `LOGIN_ERROR` 5 dk'da 20+ | — | uyarı |
| `OperatorLoginFailure` | Operatör realm'inde (`hisar-ops`) 10 dk'da 3+ başarısız giriş (`LOGIN_ERROR`, `CODE_TO_TOKEN_ERROR`); konsol internete açık (ADR-035) | — | kritik |
| `KeycloakAdminEventOutsideFlow` | Yapı değişikliği (realm, istemci, akış, rol, grup üyeliği, anonim istemci kaydı, kaba kuvvet kilidi kaldırma, impersonation, parola sıfırlama, kullanıcı silme; Z11/Y9, 3. tur Y3). Kurum realm'lerinde (`t-*`) portalın olağan işlemleri (rol eşleme, grup üyeliği, kurum rolü) hariç (DZ1 B5) | anında | kritik |
| `KeycloakTenantRoleMappingBurst` | Bir kurum realm'inde 10 dk'da 30'dan fazla rol eşleme / grup üyeliği / kurum rolü olayı (yukarıdaki muafiyetin karşılığı: portal-client anahtarı çalınırsa sessiz kalmasın; yerel ölçümde realm başına en çok 8) | 10 dk | uyarı |
| `LiteLLMAuthFailureSpike` | Model geçidinde 5 dk'da 100+ geçersiz anahtarlı istek (anahtar tahmini); tek tük 401 `ErrorLogBurst`'e girmez (Alloy `warn`) | 5 dk | uyarı |
| `HarnessGuardDegraded` | agent-service / runs-worker'da 10 dk'da 5'ten fazla `guard.token_unsigned` (kasa koruma belirtecini imzalayamadı, geçit kurumun varsayılan profilini uyguladı); servis başına (KS K3). Kasa durumuna (`OpenBaoDown`) ve transit `guard-agent` / `guard-runs` politikasına bak | 10 dk | uyarı |
| `GuardServiceUnreachable` | Model geçidi 10 dk'da 5'ten fazla kez Koruma Servisi'ne ulaşamadı (Loki: LiteLLM'in "Generic Guardrail API error (fail-open)" satırı): istekler kural ve anlamsal denetimsiz geçiyor (açık hata, KS K3). `docker compose ps guard-service`, `ServiceDown` ile birlikte gelir | 10 dk | uyarı |
| `RunDetailNotConfigured` | agent-service / runs-worker koşu ayrıntısı açıkken guard-service adresi ya da belirteci olmadan açıldı (Loki: `agent.run_detail_not_configured`, `missing`): hiçbir ayrıntı yazılmaz, sayaç da artmaz (KAY). Satır yalnızca açılışta yazılır; alarm sönünce sorun bitmiş sayılmaz. `make bao-import` → `make up-app` | 10 dk | uyarı |
| `DocgenTemplateIntegrity` | docgen-service'te `docgen.template_digest_mismatch` ya da `docgen.template_object_missing` (Loki): saklanan şablon nesnesi satırdaki özetle uyuşmuyor ya da yok, çizim reddedildi (SM, security koşul 3). Beklenen durum değil: nesne deposuna `docgen` dışında yazan var mı, yarım kalan silme mi | 10 dk | uyarı |
| `DocgenSaturated` | docgen-service'te 10 dk'da 5'ten fazla `docgen.busy` / `docgen.timeout` (olay başına): eş zamanlı iş tavanı dolu ya da iş süresi aşılıyor. `docker compose stats docgen-service`, `DOCGEN_MAX_CONCURRENCY`, `DOCGEN_SERVICE_CPUS`, kurum kısıtı `presentation_render_timeout_s` | 10 dk | uyarı |
| `KeycloakMasterAdminActivity` | Önyükleme yöneticisinden (master realm) diğer her yönetim işlemi — operatör hesabı açma dahil; portalın akış istisnaları yalnızca `hisar` realm'indeki servis hesaplarına tanınır | 10 dk | uyarı |
| `KeycloakUserUpdateBurst` | Bir realm'de (kurum realm'leri `t-*` ve `hisar`, realm başına) 10 dk'da 5'ten fazla kullanıcı güncellemesi (e-posta değiştirip parola sıfırlatma girişimi) | 10 dk | uyarı |

Grafana ve operatör konsolu erişimi: `hisar-ops` realm'inde `platform-operator` rolü (`make kc-operator
email=…`; geçici parola bir kez gösterilir, ilk girişte parola değişimi + TOTP kurulumu). Yalnızca şablon kataloğu
için `make kc-operator email=… rol=catalog-editor` (konsolda kurum, kısıt, fiyat yok; Grafana yok; SK, ADR-029 eki). Var olan kurulumda müşteri
realm'inden eski rol ve Grafana istemcisi `make kc-ops-cleanup` ile kalkar (ADR-029). Rol ve istemci değişikliği
de `KeycloakAdminEventOutsideFlow` alarmı üretir — bilinçli.

**Sunucudaki Grafana'ya erişim (TL kararı 2026-10-24: tünelle sürer).** Grafana dışarı açılmaz; SSH tüneliyle
`http://localhost:3001`. Sunucuda `GF_SECURITY_COOKIE_SECURE=true`: Chrome ve Firefox `localhost`'u güvenli bağlam
sayar, `Secure` çerezi http'de de kabul eder (Safari etmez — Chrome / Firefox kullan). "missing saved state" /
"login.OAuthLogin(missing state cookie)" ile giriş döngüsü olursa neden genellikle aynı adresteki yerel Grafana'nın
eski çerezidir: tarayıcıda `localhost` site verisini sil, yeniden gir. Tünel açıkken yerel yığının `localhost`
portları (3000, 3001, 4000, 8180, 9090, 9093) sunucuya gider; yerelde çalışırken `127.0.0.1` kullan ya da tüneli kapat.

**Loga sır sızarsa.** Maskeleme üç katmanda (uygulama, Alloy, Traefik sorgu dizesi için
Alloy) ama yeni bir biçim kaçabilir. Bulununca: (1) maskeleme kuralını düzelt ve testini
ekle, (2) Loki silme isteği — `POST /loki/api/v1/delete?query=<seçici>&start=&end=`
(`deletion_mode: filter-and-delete`; sıkıştırmada uygulanır), (3) sızan değer geçerliyse
döndür (anahtar sil, istemci sırrı yenile). 1.2c'de bulunan: Traefik JSON'unda `&` →
`\u0026` kodlandığı için `?code=` maskesi kaçıyordu; düzeltildi, eski satırlar için
silme isteği verildi (değerler tek kullanımlık ve tüketilmişti).

**Sunucuda ağ (1.9).** GPU sunucusundaki Alloy, sanal sunucudaki Loki'ye özel ağdan iter;
sanal sunucudaki Prometheus GPU sunucusunun açık model portlarını (vLLM), 9400 (dcgm), 9100 (node) ve 12345
(Alloy) portlarını özel ağdan kazır; hedef dosyasını `make gpu-targets` `models.toml`'dan üretir. Loki'nin 3100'ü yalnızca özel ağ arayüzüne açılır, dışarıya asla.
Alarm hattının kendisi (Prometheus/Alertmanager düşerse) için dışarıdan "ölü adam" denetimi
1.9'da eklenir; yoksa izleme düştüğünde kimse haber almaz.

Yönlendirme: kritik ve uyarı e-postayla (yerelde Mailpit, sunucuda kurum SMTP'si).
Aynı alarm gruplanır; çözülünce "çözüldü" iletisi gider.

## Yedekleme

`make backup` (uygulama sunucusunda, `infra/`): `infra/backups/<zaman>` ya da şifreliyse `<zaman>.tar.gz.enc`.

| Ne | Nasıl | Sıklık |
|---|---|---|
| PostgreSQL (hisar, keycloak, litellm, langfuse) | Roller (`pg_dumpall --globals-only`) + her veritabanı ayrı `pg_dump -Fc` | Günlük (cron) |
| Nesne deposu — RustFS (tüm kovalar) | `mc mirror` → dosya; kaynaktaki nesne sayısı = kopya sayısı, tutmazsa yedek başarısız | Günlük |
| Kasa (OpenBao, SG F1) | Raft anlık görüntüsü (yerel yedek kimliğiyle, kök gerekmez); `backups/openbao-<zaman>.snap` olarak da kalır (son `BACKUP_KEEP`), `make bao-restore-verify` onu açar. Kasa kurulu ama görüntü alınamazsa yedek başarısız. Kilit anahtarı yedekte **yok** (emaneti çevrimdışı, docs/18) | Günlük |
| Manifest + `SHA256SUMS` | Göç sürümü, ana tablo satır sayıları, nesne sayıları; her dosyanın özeti | Her yedekte |
| Yapılandırma, kod | Git (GitHub, özel depo) | Her değişiklikte |
| Model ağırlıkları | **YEDEKLENMEZ** | Yeniden indirilebilir |
| Redis, Prometheus, Loki, Grafana, ClickHouse | Yedeklenmez: oturum/kuyruk geçici (kurtarıcılar yeniden kurar), metrik ve log saklama süreli, panolar koddan | — |

Son satırı yedekleme ekibine açıkça söyle; yoksa otomatik kapsama alırlar ve
terabaytlarca gereksiz yedek üretirler.

**İzinler:** `backup.sh` ve `verify.sh` `umask 077` ile çalışır, `backups/` 700; `make up*` `.env`'i 600 yapar
(`check-env`) ve `degistir` yer tutucusu kalmışsa başlatmaz. `make init` sırları rastgele üretir (`env_secrets.py`).

**Kasasız üretim yok (DZ3 A5, ANAYASA §7.16):** `HISAR_ENV` `local` ya da `test` değilse şifreleme isteyen süreç
kasa yapılandırılmadan açılmaz (`hisar_core.crypto.make_crypto` → `VaultRequiredError`; yerel `SecretBox` yalnızca
yerel ve testte). Ölçüt `infra/env_secrets.py` `RELAXED_ENVS` ile aynı (`hisar_core.config.RELAXED_ENVS`, test
denetler). `make check-env` (uygulama hedeflerinden önce: `up-app`, `up-app-nobuild`, `up-all`) aynı koşulu
kurulumdan önce bakar: compose'daki her kasa kimliği dosyası (`infra/secrets/approle/<servis>.json`, `make
bao-bootstrap` yazar) yoksa durur. Çekirdek hedefler (`up`, `up-mon`, `up-obs`) kimlik dosyası bağlamaz;
`check-env-core` ile kimlik dışı her şeyi denetler. `update.sh` Plan'dan önce kök varsa `check-core` koşar (eksik
kimliği kasa kurulumu yazar, `up-app`'in `check-env`'i denetler), kök yoksa tam `check` (GH). Süreç ortamı `HISAR_ENV`'i
`CoreSettings.hisar_env`'den okur; compose uygulama servislerine `HISAR_ENV` geçirilmezse varsayılan `local` olur.

**Şifreleme (KVKK):** yedekte müşteri verisi ve rol parola özetleri var. `.env` içinde `BACKUP_PASSPHRASE` varsa
yedek tek dosyada AES-256 (`openssl enc -aes-256-cbc -pbkdf2 -iter 200000`). Sunucuda **zorunlu**; yoksa betik
uyarır. Parola `.env` dışında da (parola yöneticisi) saklanır: kaybolursa yedekler açılamaz. Saklama
`BACKUP_KEEP` (varsayılan 7 yedek).

**Doğrulama:** `make backup-verify [b=<zaman>]` canlı veritabanına dokunmadan bellekteki geçici Postgres'e
(`restore-test-db`) roller + her veritabanını geri yükler; göç sürümü, satır ve nesne sayıları manifestle,
dosyalar özetle, kasa görüntüsü boyutla karşılaştırılır (açılışı ayrı tatbikat: `make bao-restore-verify`). Bozuk dosya, eksik nesne, tutmayan sayı, yanlış parola → çıkış kodu 1.
Geri yüklenemeyen yedek, yedek değildir: doğrulama haftada en az bir kez koşar.

**Zamanlama (uygulama sunucusu, `crontab -e`):**
```
0 3 * * *  cd /opt/hisar/infra && make backup        >> /var/log/hisar-backup.log 2>&1
30 4 * * 0 cd /opt/hisar/infra && make backup-verify >> /var/log/hisar-backup.log 2>&1
```
Sunucu dışı kopya (aynı makinenin diski arızalanırsa yedek de gider): şifreli `.enc` dosyaları başka bir
makineye/depoya `rsync`/`rclone` ile — hedef 1.9'da kararlaştırılır. Kayıp penceresi (RPO) şu an 24 saat;
sürekli WAL arşivi (anlık geri dönüş) yok, pilot müşteri sonrası değerlendirilir.

### Canlıya geri yükleme (bilinçli, adım adım — betik değil)

Yıkıcıdır: mevcut veritabanlarının yerine yedektekini koyar. Önce `make backup` (şimdiki durumun yedeği) ve
`make backup-verify b=<geri yüklenecek>`.
```bash
cd infra
make down-app                                            # yazan bütün uygulama servisleri dursun (liste compose'dan)
Z=20261005-030000                                        # geri yüklenecek yedek
# Şifreliyse: openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in backups/$Z.tar.gz.enc | tar -C backups -xzf -
for db in hisar keycloak litellm langfuse; do             # manifest.txt › veritabanlari
  docker compose exec -T postgres psql -U hisar -d postgres -c "DROP DATABASE IF EXISTS $db WITH (FORCE)"
  docker compose exec -T postgres pg_restore -U hisar --create --exit-on-error -d postgres < backups/$Z/postgres/$db.dump
done
docker compose --profile ops run --rm backup-objectstore \
  "rc alias set k http://objectstore:9000 \$OBJECTSTORE_ROOT_USER \$OBJECTSTORE_ROOT_PASSWORD >/dev/null && rc mirror --overwrite /backups/$Z/objectstore/documents k/documents"
make up && make test-live && make gpu-check
```
Yeni sunucuda: aynı `.env` ile `make init && make up` (roller init betikleriyle oluşur), sonra yukarıdaki
döngü. Roller farklı parolayla oluşturulduysa önce `psql < backups/$Z/postgres/globals.sql`.

### Yarım kalan güncelleme

Kod çekildikten sonra duran güncelleme sonunda bir sürdürme komutu yazar (`GUNCELLE_YEDEK=… GUNCELLE_PREV=…
GUNCELLE_STAMP=… bash ~/hisar/infra/host/update.sh …`). Neden giderilir (ör. `kc-provisioner` düştüyse kasa ya da Keycloak) ve **o komut**
koşulur: plan yine eski commit'e göre çıkar, bakım penceresi ve uygulama derlemesi atlanmaz. Bayraksız yeni koşu
"yeni commit yok" sayar: pencere açılmaz, uygulama eski `hisar-backend:local` imajıyla kalır. Durum kaydı kaldıysa
komuta `--resume-drain-state` eklenir. `GUNCELLE_YEDEK` ilk koşunun GERİ DÖNÜŞ yedeğini taşır.
Taşınan yedek ilk güncellemenin geri dönüşü içindir; sonradan gelen commit'i geri alırken o koşunun kendi yedeği
kullanılır.
Günlük üzerine yazılmasın diye `| tee -a ~/hisar-guncelle.log` kullan. Pencere kapandıktan sonraki bir hatada komut
`update.sh --full` olur: pencere yeniden açılmaz, göç ve kasa zaten bitmiştir.

Komut kaybolduysa: `update.sh --full --maintenance`. Bu yol kasa ve boşaltma işaretini yeniden okumaz; kasa
yapılandırması değiştiyse önce kökle `make bao-bootstrap` ve `make bao-import`, zamanlamalar duraklatıldıysa ayrıca
`--drain --resume-drain-state`.

## Geri alma

Her dağıtım önceki imaj etiketiyle geri alınabilir olmalı. Göç geri alınamıyorsa
ileri uyumlu yaz (eski kod yeni şemayla çalışabilsin).

**Bakım penceresi ve boşaltma yolunda (ADR-096)** dokuz backend servisi `hisar-backend:local` etiketini paylaşır;
ön derleme etiketi yeni imaja taşır. Eski imaj derlemeden önce `hisar-backend:previous` etiketiyle de tutulur
(containerd imaj deposunda, Docker 29'un varsayılanı, etiketi kalmayan imajın kaydı silinir ve kimlikle bulunamaz;
etiket sonraki güncellemede taşınır). Hata dalları etiketi durum kaydındaki eski imaj kimliğine döndürür
(`docker tag <eski kimlik> hisar-backend:local`), böylece sonraki `compose up` (`make up-app-nobuild`, elle yeniden
yaratma, `sandbox-image` içindeki `docker save`) yeni kodu boşaltmasız devreye almaz:

- **Durdurmadan önce, boşaltmasız** (`tag_restore`): yalnızca etiket geri alınır; servisler eski kodla çalışmayı
  sürdürür, Traefik ve zamanlamalara dokunulmaz, durum kaydı silinir. `--resume-drain-state` ile sürdürülen koşuda
  servisler önceki koşudan kapalı olabilir: kayıt korunur.
- **Durdurmadan önce, boşaltma yolunda** (`drain_restore`; süre dolması, komut hatası, Ctrl-C dahil): etiket geri,
  zamanlamalar `make jobs-resume` ile sürdürülür, `dc start traefik` ile dış giriş açılır; hiçbir uygulama servisi
  değişmemiştir. Durum kaydı korunur; yeniden deneme yazılan komutla (› Yarım kalan güncelleme).
- **Durdurmadan itibaren** (`maintenance_restore`; yedek, göç, kasa, kurum realm eşitlemesi, `make up-app`): etiket geri, uygulama profilindeki
  servisler adlarıyla (`stop_app_services`) **kapalı tutulur** (`up-app`'in açtığı yeni konteynerler de durur; çekirdek
  açık kalır: göç geri alma ve geri yükleme Postgres ister); Traefik ve zamanlamalar
  **açılmaz** (yarım göçlü veritabanında iş yürümesin). Durum kaydı korunur. Geri dönüş yine pencere içinde:
  göçü geri al (`cd backend && uv run alembic downgrade <önceki revizyon>`; geri alınamayan göçte pencere içi yedekten
  › Canlıya geri yükleme), önceki commit'e dön (`git checkout <PREV>`, update.sh'in Başlangıç'ta yazdığı komut),
  etiket zaten eski imajda olduğu için `make up-app-nobuild`; duraklatılmış zamanlamalar kayıttan
  (`python3 host/drain_state.py --file .drain-state.json schedules | make jobs-resume`), sonra kaydı sil
  (`python3 host/drain_state.py --file .drain-state.json delete`).

### Keycloak'ı geri alma

26.8.3 ilk açılışta veritabanını göç ettirir. Eski imaj göçmüş veritabanıyla açılır ama kullanıcı oluşturamaz: imaj ve
`keycloak` veritabanı **birlikte** döner. Doğru yedek, güncellemenin **Yedek** adımında yazılan "GERİ DÖNÜŞ yedeği"dir
(yanında o anki Keycloak sürümü yazar: 26.7.5). Bakım penceresi içindeki yedek ve yarım kalan güncellemenin ikinci
koşusundaki yedek göçmüş veriyi taşır, işe yaramaz. Doğru yedeği saklama sınırına (`BACKUP_KEEP`) takılmasın diye ayrı
bir yere kopyala.

Yedekten sonra Keycloak'ta yapılan her şey kaybolur: **çıkarılmış üyenin hesabı, alınmış rol ve grup geri gelir.** Bu
yüzden değişiklikler geri yüklemeden önce listelenir, giriş açılmadan ve `kc-sync-realms` koşmadan önce yeniden
uygulanır (eşitleme Keycloak'ı kaynak sayar, eski rolü `users` tablosuna geri yazar).

```bash
cd ~/hisar/infra && umask 077
Z=20270102-101500                                         # "GERİ DÖNÜŞ yedeği"nin adı
date +%Z                                                  # UTC olmalı: ad sunucu saatiyle, 1. sorgu UTC ile okur
PREV=abc1234                                              # Başlangıç'taki "önceki commit"
dc() { docker compose --env-file .env -f compose.yml "$@"; }
sql() { dc exec -T -e PGTZ=UTC postgres psql -U hisar -d "$1" -tA -F' ' -c "$2"; }
make down-app                                             # giriş kapanır
dc stop keycloak

# 1) Yedek sonrası değişiklikler ve bugünkü üyeler (veritabanlarına dokunmadan önce)
sql hisar "SELECT a.created_at, t.slug, a.action, a.resource, u.idp_subject, a.detail
  FROM audit_log a JOIN tenants t ON t.id = a.tenant_id
  LEFT JOIN users u ON u.tenant_id = a.tenant_id AND u.id::text IN (a.resource, a.detail->>'user')
  WHERE a.created_at >= to_timestamp('$Z', 'YYYYMMDD-HH24MISS')
    AND a.action ~ '^(user|role|group|sso)[.]' ORDER BY 1" > ~/kc-degisiklikler.txt
sql hisar "SELECT 't-' || t.slug, u.idp_subject FROM users u JOIN tenants t ON t.id = u.tenant_id" | sort > ~/kc-uyeler.txt

# 2) Eski sürüm ve ayar. 26.7.5 Java ara önlemi olmadan açılmaz: satır yoksa keycloak › environment'a eklenir
git -C .. checkout $PREV && cp .env.yedek-<tarih> .env
grep -n 'JAVA_OPTS_APPEND: "-XX:-UseBASE64Intrinsics"' compose.yml

# 3) Yalnız keycloak veritabanı (şifreliyse önce aç: › Canlıya geri yükleme)
dc exec -T postgres psql -U hisar -d postgres -c "DROP DATABASE IF EXISTS keycloak WITH (FORCE)"
dc exec -T postgres pg_restore -U hisar --create --exit-on-error -d postgres < backups/$Z/postgres/keycloak.dump
make up                                                   # Keycloak (healthy) olana kadar bekle

# 4) Yedekle geri gelen, bugün üye olmayan hesaplar: gözden geçir, sonra her satır için sil
sql keycloak "SELECT r.name, u.id FROM user_entity u JOIN realm r ON r.id = u.realm_id
  WHERE r.name LIKE 't-%' AND u.service_account_client_link IS NULL" | sort | comm -13 ~/kc-uyeler.txt -
dc exec keycloak bash
  K="/opt/keycloak/bin/kcadm.sh"; C="--config /tmp/kc.config"
  $K config credentials $C --server http://localhost:8080 --realm master \
     --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"
  $K delete users/<id> $C -r t-<kurum>                                                             # çıkarılan üye
  $K remove-roles $C -r t-<kurum> --uid <id> --cclientid hisar-portal --rolename <rol>             # alınan rol
  $K add-roles $C -r t-<kurum> --uid <id> --cclientid hisar-portal --rolename <rol>                # verilen rol
  $K delete users/<id>/groups/<grup-id> $C -r t-<kurum>                                            # gruptan çıkarma
```

5) Listedeki kalan `role.*`, `group.*`, `sso.*` satırları (rol içeriği, grup rolleri, kapatılan SSO) aynı yolla yeniden
uygulanır. Yedekten sonra davet edilenlerin Keycloak hesabı yoktur: portaldan çıkarılıp yeniden davet edilirler.
`audit_log`'da **görünmeyen** değişiklikler de geri döner, elle yeniden uygulanır: arada kapatılan ya da silinen operatör
(`hisar-ops` realm'i) yeniden kapatılır; değişen parola ve TOTP eski hâline döner. Şüphe üzerine değiştirilmişlerse eski
kimlik bilgisi giriş açılmadan **silinir** (zorunlu eylem yetmez: eski parolayla girilip yenisi belirlenebilir), kişi
yenisini belirler; ötekilere eski parolalarının geçerli olduğu bildirilir. 4. adımdaki `kcadm` ile: operatörler `$K get
users $C -r hisar-ops --fields id,username,enabled`, kapatma `$K update users/<id> $C -r hisar-ops -s enabled=false`,
kimlik bilgileri `$K get users/<id>/credentials $C -r <realm>`, silme `$K delete users/<id>/credentials/<kimlik> $C -r
<realm>`.
6) `hisar` veritabanı: güncelleme göç taşıyorsa yukarıdaki pencere maddesindeki yolla geri alınır; 1. adımın listeleri
bundan önce alınmış olmalıdır.
7) `make up-app-nobuild` (giriş açılır; etiket yeni imajdaysa önce `docker tag hisar-backend:previous
hisar-backend:local`), sonra `make kc-sync-realms`. Listeler iş bitince silinir (`rm ~/kc-degisiklikler.txt ~/kc-uyeler.txt`).

**Sistem başına yazma izni (ARC, ADR-040 eki).** agent-service ve runs-worker portal-api'den önce güncellenir ya da üçü
birlikte durdurulur: eski harness yeni alanı tanımaz, yalnızca `mcp_write`'a bakar ve seçili bütün sistemlere yazma
verir. Aynı nedenle ARC öncesi sürüme dönmek daraltılmış izni genişletir. Geri almadan **önce**, yeni sürüm çalışırken
listesi bütün sistemlerini kapsamayan asistanlar bulunur (yazmaz; taslak ile üretim ve test sürümleri):

```bash
cd infra && docker compose exec -T postgres psql -U hisar -d hisar <<'SQL'
WITH kullanilan AS (
  SELECT a.tenant_id, a.slug, 'taslak' AS yer, a.definition AS d FROM assistants a
  UNION ALL
  SELECT a.tenant_id, a.slug, CASE WHEN v.version = a.published_version THEN 'üretim' ELSE 'test' END, v.definition
    FROM assistants a
    JOIN assistant_versions v ON v.tenant_id = a.tenant_id AND v.assistant_id = a.id
                             AND v.version IN (a.published_version, a.test_version)
)
SELECT t.slug AS kurum, k.slug AS asistan, k.yer, k.d->'mcp' AS sistemler, k.d->'mcp_write_connections' AS yazmaya_acik
  FROM kullanilan k JOIN tenants t ON t.id = k.tenant_id
 WHERE (k.d->>'mcp_write')::boolean AND jsonb_typeof(k.d->'mcp_write_connections') = 'array'
   AND NOT (k.d->'mcp_write_connections') @> (k.d->'mcp')
 ORDER BY 1, 2, 3;
SQL
```

Çıkan her asistanda yazma tümüyle kapatılıp yayınlanır (test sürümü de), sorgu sıfır satır dönene kadar yinelenir; sonra
geri alınır. Kapalı yazma (`mcp_write: false`) eski sürümde de kapalıdır. Eski, listesiz sürümler etkilenmez.

**İkinci onaydan sonra sürdürme (CY2).** CY2 öncesi portal-api `harness.resume_task` işini tanımaz: geri almadan **önce**
bekleyen işler yeni sürümün portal-api'sinde bitirilir (› Kuyruk boşaltma). Kalan iş yazma yapmaz; kart süresi dolana
kadar bekler.

## Nesne deposu (RustFS, ADR-028; H15)

Depo RustFS'tir; MinIO hiçbir biçimde kullanılmaz (ANAYASA §8). Python istemcisi aiobotocore
(`hisar_core/objectstore.py`), kurulum ve yedek `rc` (RustFS CLI, `rustfs/rc`, özetle sabit). 2026-10-05'teki
MinIO → RustFS veri taşıması (her nesnenin SHA-256 özeti karşılaştırıldı, fark 0) ve H15'te eski MinIO servisi,
volume'u ve araçları kaldırıldı (ADR-028 eki).

**Sohbet resimleri (GR, K8).** `conversations` kovası (conversations modülünün), anahtar
`images/<kurum>/<kişi>/<ek>`; sandbox'tan bağımsız, kod çalıştırma kapalı kurulumda da açılır. Servis başına kısıtlı
kullanıcı (security koşul 7; politikalar `infra/objectstore/conversations-*.json`, eylem eylem
`tests/test_compose_hardening.py`): `portal-images` (portal-api) yalnızca `images/*` yaz / sil ve yalnızca `images/`
önekinde listele, okuma yok; `agent-images` (agent-service, runs-worker) yalnızca oku; `ingest` (ingest-worker,
süpürücü) kovada listele / sil (ek politika `conversations-sweep`, yeni sır yok). Kasada alan `IMAGES_STORE_SECRET`
(portal-api: `OBJECTSTORE_PORTAL_IMAGES_SECRET`, agent-service ve runs-worker: `OBJECTSTORE_AGENT_IMAGES_SECRET`);
compose sır vermez (`tests/test_openbao_config.py`). Sürümleme kapalı (`rc bucket create` varsayılanı): silinen resim
eski sürüm olarak kalmaz; yedek bütün kovaları dolaştığından resim yedekte `BACKUP_KEEP` süresince kalır.

- **Kurulum / güncelleme (sunucu):** `update.sh` kendisi yürür — `infra/openbao` değiştiği için kasa kurulumu kök
  belirteci ister; `env_secrets.py sync` `.env`'e iki sırrı ekler; `make up` `objectstore-init`'i yeniden koşar (kova
  `conversations`, kullanıcılar `portal-images` / `agent-images`, üç politika, `ingest`'e `conversations-sweep`);
  `make bao-import` alanları kasaya yazar; `make up-app` servisleri yeniden açar. Bu adımda göç yok (GR'nin bütün
  dağıtımı için bkz. plan › Dağıtım notu).
- **Boşaltarak dağıtım (ADR-096):** GR, `conversations` olay iş akışlarının (`on_assistant_deleted`,
  `on_collection_deleted`) DBOS adım çıktısını sayıdan `[sayı, resim anahtarları]` biçimine çevirir; adlar değişmediği
  hâlde eski kodla başlamış bir iş akışı yeni kodda kurtarılırsa kayıtlı eski çıktıyla `TypeError`'a düşer. Bu yüzden
  GR `portal.events` (ve bütün kuyruklar) boşken dağıtılır: `infra/host/drain-required` GR gerekçesiyle değişti,
  `update.sh` kuyruğu kendisi boşaltır (`make jobs-drain`) ve bakım penceresini açar. Göç 0126 eklemelidir (boş
  `image_key` sütunu ve onu koşullayan `CHECK`; eski kod etkilenmez); pencere göç için değil boşaltma için açılır.
- **Resim temizleme süreç ayarı (portal-api ve agent-service, security koşul 11):** `IMAGE_CLEAN_CONCURRENCY`
  (varsayılan 4; süreçte aynı anda çözülen resim, doluysa beklemeden 429 `rate_limited`) ve `IMAGE_CLEAN_TIMEOUT_S`
  (varsayılan 10 sn; aşınca 422 — portal yüklemesinde `parse_failed`, `/v1/chat/completions`'ta `validation_error`;
  süresi aşan iş bitene dek yerini tutar). Her süreç kendi ayarını okur. Kurum kısıtı değil (`limits.toml`'da yok);
  değiştirmek için ortam değişkeni ve `make up-app`. Kova ayarları `IMAGES_STORE_USER` (portal-api `portal-images`,
  agent-service ve runs-worker `agent-images`), `CONVERSATIONS_BUCKET` (`conversations`). agent-service ve
  runs-worker'da sır yoksa portal resmi modele yalnızca adıyla gider (docs/07 › Resim girdisi).

**Sohbetin çalışma dosyaları (CAK).** `sandbox` kovasında `workspaces/<kurum>/<konuşma>.tgz`. Politikalar
`infra/objectstore/sandbox-*.json`: `agent-files` (agent-service, runs-worker) bu öneki okur ve yazar, silemez,
listeleyemez; `portal-files` (portal-api) yalnızca siler, okuyamaz; süpürücü (ingest-worker) listeler ve siler. Sohbet
silinince portal hemen siler (olmazsa `conversations.workspace_delete_failed`, kalan nesneyi süpürücü toplar); çıkarılan
kişininki en çok 24 saatte süpürücüyle gider. Yedekte `BACKUP_KEEP` süresince kalır.

- **Kurulum:** politika dosyaları `make up`'ta uygulanır: `objectstore-init` tek seferlik konteynerdir, her `make up`
  onu yeniden başlatır. `update.sh` `make up`'ı her güncellemede, uygulama servislerinden önce koşar; elle adım yok.
- **Kurum silinirken** süpürücü bu öneki toplamaz (yalnızca dizindeki kurumları gezer). Operatör elle siler; önek kurum
  kimliğiyle başladığından başka kurumun nesnesine dokunmaz. Kimlik elle yazılır, önce listelenir:

  ```bash
  cd infra && docker compose --profile ops run --rm backup-objectstore \
    'rc alias set k http://objectstore:9000 "$OBJECTSTORE_ROOT_USER" "$OBJECTSTORE_ROOT_PASSWORD" >/dev/null &&
     rc ls --recursive k/sandbox/workspaces/KURUM-UUID/'
  # liste doğruysa aynı komut, son satırı: rc rm --recursive --force k/sandbox/workspaces/KURUM-UUID/
  ```
- **CAK'tan önceki sürüme dönerken** `sandbox/workspaces/` önekinin tamamı aynı yolla silinir: eski süpürücü bu öneki
  tanımaz, nesneler süresiz kalır.

**Kullanıcı başına OAuth (ADR-072).** portal-api `egress` ağına da bağlıdır ve yetki sunucusu çağrılarını (keşif,
DCR, kod değişimi) yalnızca `EGRESS_PROXY` (mcp-egress) üzerinden yapar; ortamdaki vekile güvenilmez. Redis'te
`portal` kullanıcısına `oauth:*` öneki eklendi (akış durumu, 10 dk, GETDEL). Yeni sır yok: OAuth istemci sırrı
`api-secrets` (transit; kasasız `API_SECRETS_KEY`) ile şifrelenir.
