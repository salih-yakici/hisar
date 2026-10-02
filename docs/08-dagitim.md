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

## vLLM container

```yaml
services:
  vllm-strong:
    image: vllm/vllm-openai:v0.11.0
    restart: unless-stopped
    ipc: host
    ulimits: { memlock: -1, stack: 67108864 }
    deploy:
      resources:
        reservations:
          devices: [{driver: nvidia, device_ids: ["0","1"], capabilities: [gpu]}]
    volumes: ["/data/models:/models:ro"]
    ports: ["10.0.10.21:8001:8000"]
    command: >
      --model /models/<dizin>
      --served-model-name strong
      --tensor-parallel-size 2
      --quantization fp8
      --enable-prefix-caching
      --max-model-len 32768
      --gpu-memory-utilization 0.90
    healthcheck:
      test: ["CMD","curl","-f","http://localhost:8000/health"]
      interval: 30s
      start_period: 300s
```

Kritik noktalar:
- `ipc: host` — yoksa vLLM çöker
- `start_period: 300s` — model yükleme dakikalar sürer, erken kontrol sonsuz
  yeniden başlatma döngüsü yaratır
- Port dahili IP'ye bağlanır, `0.0.0.0` değil
- Ağırlıklar imajda değil, diskte: vLLM sürümü değişince tekrar indirme olmasın
- Tek kartta TP yok; `--tensor-parallel-size` verme
- vLLM payı TOPLAM bellekten alır, kalandan değil — payları birlikte hesapla

## Sanal sunucu yığını

Tek `docker-compose.yml`: traefik, portal-api, rag-service, agent-service,
ingest-worker, litellm, keycloak, postgres, redis, minio, langfuse (+ langfuse-worker, clickhouse), open-webui,
prometheus, grafana.

**Keycloak sunucuda:** `start --optimized` (yerelde `start-dev`), `KC_HOSTNAME`
dış adres (`auth.` alt alan adı, ters proxy arkasında TLS), `COMPOSE_PROFILES`
boş (Mailpit yok), `KC_SMTP_*` kurumun SMTP'si. Realm `infra/keycloak/realm-hisar.json`
yalnızca ilk açılışta içe aktarılır (`IGNORE_EXISTING`); sonraki değişiklikler
yönetim API'si veya yeni dosya + bakım penceresiyle.

Alt alan adları: `api.` → litellm, `portal.` → portal, `demo.` → open-webui.

### Ters proxy kuralları (security Z11, Ö12)

Dışarıya yalnızca müşteriye gereken yollar açılır; yönetim yüzeyleri iç ağda kalır.

| Alt alan | Dışarı açık | Kapalı (yalnızca iç ağ / VPN) |
|---|---|---|
| `auth.` (Keycloak) | `/realms/hisar/*`, `/resources/*` | `/admin/*`, `/realms/master/*`, yönetim portu 9000 |
| `api.` (LiteLLM) | `/v1/*`, `/health/liveliness` | `/ui`, `/key/*`, `/team/*`, `/user/*`, `/spend/*`, `/model/*` |
| `portal.` | portal + portal-api | `/docs`, `/openapi.json` (üretimde kapalı) |

Kayıt (`/realms/hisar/protocol/openid-connect/registrations`) ve "doğrulama
e-postasını yeniden gönder" uçlarına proxy'de IP başına hız sınırı (Ö11).

### Keycloak yönetim olayları ve alarm (security Z11)

Realm'de kullanıcı ve yönetim olayları açık (`eventsEnabled`, `adminEventsEnabled`,
ayrıntılı, 90 gün). 1.9'da izleme kurulurken alarm:

- `hisar-admin`'in onay akışı (organizasyon oluşturma, üye ekleme) **dışındaki** her işlem
- `hisar-users`'ın davet akışı **dışındaki** her işlem: `reset-password`, `credentials`
  (davetteki doğrulanmamış hesap sıfırlaması hariç), `role-mapping`, kullanıcı silme (ADR-015, Y3)
- **Kimlik sağlayıcı (IdP) oluşturma/değiştirme** ve IdP mapper'ları (security Y9)
- client scope, protocol mapper, kimlik doğrulama akışı, realm ayarı değişiklikleri

**Arka kanal çıkışı sunucuda (security Y8).** Keycloak portal-api'ye iç ağdan
ulaşır: `KC_PORTAL_BACKCHANNEL_URI=http://portal-api:8100/auth/backchannel-logout`
(compose servis adı). Keycloak servisindeki `extra_hosts: host-gateway` **kaldırılır**
— yalnızca yerelde host'taki portal-api'ye ulaşmak için var; sunucuda Keycloak'a
host'un tüm portlarını açar. Realm `IGNORE_EXISTING` ile içe aktarıldığından değer
ilk içe aktarmada doğru verilmeli, sonrası yönetim API'siyle.
`/auth/backchannel-logout` ters proxy'de dışarıya **kapalıdır** (Y6).

**Sır dönüşümü.** Realm `IGNORE_EXISTING` ile içe aktarıldığından `.env`'deki istemci
sırrını değiştirmek Keycloak'taki sırrı değiştirmez. Dönüşüm: yönetim API'si
(`POST /admin/realms/hisar/clients/<id>/client-secret`) → yeni değer `.env` / sır
deposu → ilgili servis yeniden başlatılır. Takvim: `hisar-admin` 90 günde bir.

### Sırlar — servis başına (security Z4)

Ortak `env_file` kullanılmaz; her servise yalnızca kendi değişkenleri
`environment:` ile verilir. Kodda da her servisin ayar sınıfı yalnızca kendi
alanlarını tanımlar (`hisar_core/config.py`), `tests/test_architecture.py` denetler.

| Sır | portal-api | agent-service | operatör aracı | Diğer |
|---|---|---|---|---|
| `LITELLM_MASTER_KEY` | ✅ | ❌ | ✅ | litellm |
| `KC_PORTAL_CLIENT_SECRET` | ✅ | ❌ | — | keycloak |
| `KC_USERS_CLIENT_SECRET` (`manage-users`) | ✅ | ❌ | — | keycloak |
| `KC_ADMIN_CLIENT_SECRET` (`manage-realm`) | ❌ (ADR-015) | ❌ | ✅ | keycloak |
| `OPS_DATABASE_URL` (hisar_ops — yalnızca dizin) | ❌ | ❌ | ✅ | — |
| `DATABASE_URL` (hisar_app) | ✅ | ✅ | ✅ | — |
| `MIGRATION_DATABASE_URL` (hisar_owner) | ❌ | ❌ | yalnızca göç adımı | — |

Operatör aracı sunucuda web servislerinden ayrı bir ortamda (yönetim makinesi
veya tek seferlik konteyner) çalışır.

## Open WebUI konumlandırması

**Varsayılan: tek demo instance.** `demo.sirket.com`, kendi markamızla, satış
görüşmeleri ve iç kullanım için. Müşteri verisi barındırmaz — örnek doküman
setiyle çalışır.

```yaml
openwebui-demo:
  image: ghcr.io/open-webui/open-webui:main
  environment:
    DATABASE_URL: postgresql://...@postgres/owui_demo
    OPENAI_API_BASE_URL: http://litellm:4000/v1
    OPENAI_API_KEY: ${DEMO_LITELLM_KEY}
    ENABLE_SIGNUP: "false"
    WEBUI_NAME: "<marka adı>"
  labels:
    - "traefik.http.routers.owui-demo.rule=Host(`demo.sirket.com`)"
```

**Müşteriye özel instance talep üzerine.** Çoğu müşteri API'yi kendi uygulamasına
bağlar ve sohbet arayüzü istemez. İsteyen olursa müşteri başına ayrı container
açılır; instance içinde çok kiracılık KURULMAZ, izolasyon container sınırındadır.

Müşteriye özel instance için üç şey ayrışır:
1. Kendi Postgres veritabanı (`owui_<slug>`) — ayrı Postgres instance'ı gerekmez
2. Kendi LiteLLM sanal anahtarı — kullanım ve kota otomatik doğru kiracıya yazılır
3. Kendi alt alan adı (`<slug>.chat.sirket.com`)

LiteLLM anahtarı sınırı çizer; Open WebUI'nin kiracı kavramını bilmesine gerek yok.

**Elle kurmayın.** `infra/scripts/provision_openwebui.sh` betiği yazılır: veritabanı
oluştur, anahtar üret, compose girdisi ekle, Traefik etiketi yaz, DNS kaydı iste.
Portal kiracı için talep açtığında tetiklenir.

**Kaynak notu:** her instance boşta ~400 MB RAM tutar. 32 GB'lık sanal sunucuda
5-6 instance rahat, 20+ instance'ta Kubernetes'e geçiş veya kendi sohbet arayüzü
gündeme gelir.

**Lisans notu:** Open WebUI son sürümlerde markalamanın kaldırılmasını kısıtlayan
bir madde içeriyor. Beyaz etiket planlanıyorsa kullanılan sürümün lisansı okunmalı.

## Dağıtım akışı

```
git push → CI: test + imaj derle → kayıt defterine gönder
         → sunucuda: compose pull + up -d
```

Faz 1'de dağıtım elle tetiklenir. Aşamalı yayın Faz 2 işi.

Veritabanı göçü dağıtımdan ÖNCE çalışır ve geriye uyumlu olmalı (önce sütun ekle,
sonra kod dağıt, sonra eski sütunu kaldır).

## İzleme

| Kaynak | Metrik |
|---|---|
| vLLM | Kuyruk derinliği, KV cache doluluk, TTFT, TPOT |
| LiteLLM | İstek, hata oranı, anahtar başına harcama |
| node-exporter | GPU doluluk, sıcaklık, disk, bellek |
| Servisler | p95 gecikme, hata oranı |

Uyarı eşikleri: kuyruk > 50, KV cache > %90, GPU sıcaklık > 85°C, disk > %85,
5xx oranı > %1.

## Yedekleme

| Ne | Nasıl | Sıklık |
|---|---|---|
| PostgreSQL | `pg_dump` + WAL arşivi | Günlük + sürekli |
| MinIO | Nesne senkronizasyonu | Günlük |
| Yapılandırma | Git'te | Her değişiklikte |
| Model ağırlıkları | **YEDEKLENMEZ** | Yeniden indirilebilir |

Son satırı yedekleme ekibine açıkça söyle; yoksa otomatik kapsama alırlar ve
terabaytlarca gereksiz yedek üretirler.

## Geri alma

Her dağıtım önceki imaj etiketiyle geri alınabilir olmalı. Göç geri alınamıyorsa
ileri uyumlu yaz (eski kod yeni şemayla çalışabilsin).
