from functools import lru_cache
from pathlib import Path

from pydantic import Field

from hisar_core.config import INFRA_DIR, CoreSettings


class AgentSettings(CoreSettings):
    """agent-service: çekirdekten fazlasına ihtiyacı yok.

    Master key, Keycloak sırları, operatör bağlantısı burada TANIMSIZ — bu yüzden
    ortak .env'de dursalar bile yüklenmezler (security Z4, ADR-009).
    """

    # Ajan araçları (1.5): rag-service iç ağda, servis belirteciyle. Model anahtarı değil.
    rag_service_url: str = "http://localhost:8200"
    rag_service_token: str | None = None
    # Skill yönergeleri (catalog/skills/*.yaml, 1.10.4); konteynerde salt okunur bağlanır
    catalog_dir: Path = INFRA_DIR.parent / "catalog"
    # Platform anahtarı: asistan cevapları yazıldıkça aksın mı (asistan başına `stream` ile birlikte)
    chat_streaming: bool = True
    # İstek gövdesi üst sınırı: Traefik buffering yanıtı da tamponladığı için sınır uygulamada (akış)
    max_body_bytes: int = 10_485_760
    # Sandbox (ADR-042): kod çalıştırma; iç ağda, servis belirteciyle. Yoksa kod araçları hiç verilmez
    # DP K1 b: sunucuda gVisor doğrulanana kadar kapalı (ANAYASA §15.27); kapalıyken küme olsa da bağlanmaz
    sandbox_enabled: bool = True
    sandbox_service_url: str | None = None
    browser_enabled: bool = False             # web tarayıcısı (TA, ADR-078): sunucuda gVisor doğrulanınca açılır
    # Web araması (WA, ADR-107): kurulum bayrağı, platformun Brave anahtarı (yalnızca agent-service ve runs-worker),
    # çıkış vekili (`search-egress` → mcp-egress) ve sorgu maskeleyici (guard-service `/internal/mask`, çağıran başına
    # belirteç: agent-service `GUARD_TOKEN_AGENT`, runs-worker `GUARD_TOKEN_RUNS`). Biri eksikse araç verilmez
    web_search_enabled: bool = False
    brave_api_key: str | None = None
    egress_proxy: str | None = None
    guard_service_url: str | None = None
    guard_service_token: str | None = None
    # Maskeleme çağrısının süresi: kısa ve ayrı (araç bütçesi `tool_call_timeout_s`'nin içinde; yavaş guard aramayı
    # bekletmez, araç "yapılamıyor" der). Varsayılan yeterli; ortamda ayrıca verilmesi gerekmez
    web_search_mask_timeout_s: float = Field(default=5.0, gt=0, le=30)
    # Koşu ayrıntısı (KAY, ADR-112): kurulum anahtarı; kurum ayrıca açar. Maske guard-service'in adresi ve belirteciyle,
    # web aramasından bağımsız
    run_detail_enabled: bool = False
    sandbox_service_token: str | None = None
    # Sunum motoru (SM, ADR-108; docgen-service, iç `docgen` ağı): `create_presentation` çizimi. Kurulum bayrağı
    # (portal-api ile aynı PRESENTATIONS_ENABLED), çağıran başına servis belirteci (agent-service DOCGEN_TOKEN_AGENT,
    # runs-worker DOCGEN_TOKEN_RUNS) ve kasada imzalı iş belirteci (`docgen-agent` / `docgen-runs`). Biri yoksa araç
    # hiçbir koşuya verilmez. Süre docgen-service'in kendi çizim sınırından ve sıra beklemesinden uzun
    presentations_enabled: bool = False
    docgen_service_url: str | None = None
    docgen_service_token: str | None = None
    docgen_timeout_s: float = Field(default=150.0, gt=0, le=600)
    # Resim temizleme (GR, security koşul 11; `/v1/chat/completions` resmi): süreç başına eşzamanlı çözme (doluysa
    # beklemeden 429) ve süre sınırı (aşınca 422). Süreç ayarı, kurum kısıtı değil (portal-api ile aynı ad, docs/08)
    image_clean_concurrency: int = Field(default=4, ge=1, le=64)
    image_clean_timeout_s: float = Field(default=10.0, gt=0, le=120)
    # Sohbet resmi (GR, K8): agent-images kullanıcısı, `conversations` kovası yalnızca okuma; sır yoksa portal resmi
    # modele adıyla gider (agent-service ve runs-worker; kasa `IMAGES_STORE_SECRET`)
    images_store_user: str = "agent-images"
    images_store_secret: str | None = None
    conversations_bucket: str = "conversations"
    # Sandbox dosyaları: agent-files kullanıcısı (ham eki oku, üretilen dosyayı yaz; başka yetki yok)
    objectstore_endpoint: str = "localhost:9000"
    objectstore_secure: bool = False
    sandbox_files_user: str = "agent-files"
    sandbox_files_secret: str | None = None
    sandbox_bucket: str = "sandbox"
    # Çok kopya (ADR-048): Redis verilmişse eşzamanlılık kapısı ortak, arka plan çalıştırması kuyrukta (runs-worker).
    # Kuyruğa giren müşteri anahtarı RUNS_KEY_SECRET ile şifrelenir; ikisi birlikte verilmezse süreç içi kip
    agent_redis_url: str | None = None           # REDIS_URL değil: portal'ın Redis kimliği yüklenmesin (Z4)
    runs_key_secret: str | None = None
    # Pazaryeri (MP MK2): kurulu ajanın mühürlü içeriğini açan gizli anahtar; yalnızca harness süreçlerinde
    # (agent-service, runs-worker). Yoksa `agent:` kaynağı kurulmaz (kurulu ajan çağrılamaz)
    marketplace_seal_key: str | None = None
    # Webhook (ADR-048): teslim yalnızca çıkış vekilinden (webhook-egress); runs-worker kullanır
    webhook_proxy: str | None = None
    webhook_timeout_s: float = 10.0
    # Asistan koşu özetlerinin saklama süresi (ADR-031): sağlık ekranı en çok bu kadar geriye bakar; runs-worker siler
    assistant_run_retention_days: int = Field(default=90, ge=1, le=730)
    # Bu runs-worker kopyasında aynı anda yürüyen arka plan koşusu (kurumun sınırı ayrıca ortak kapıda, ADR-050)
    runs_worker_concurrency: int = Field(default=10, ge=1, le=64)
    # Harness olay tüketicisi (runs-worker) ve webhook teslimi (webhook-worker): süreç içi eşzamanlılık
    harness_events_worker_jobs: int = Field(default=2, ge=1, le=64)
    webhook_worker_jobs: int = Field(default=10, ge=1, le=64)


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()
