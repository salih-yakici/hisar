"""Ortak ayar sınıfı (ADR-069 ek 1): `PortalSettings` portal-api ve ops-api bileşiminin ortak ayarı. Operatör
konsolunun ve aracının ayarları `apps/ops_api/config.py`'de."""
from pathlib import Path

from pydantic import Field

from hisar_core.config import INFRA_DIR, CoreSettings


class PortalSettings(CoreSettings):
    """portal-api web süreci."""

    redis_url: str = "redis://localhost:6379/0"
    # Asistan koşu özetlerinin saklama süresi (ADR-031; ingest-worker siler): sağlık ekranı en çok bu kadar geriye
    assistant_run_retention_days: int = Field(default=90, ge=1, le=730)
    # Soru konuları (ADR-033): maskeli soruların saklama süresi ve k-anonimlik eşiği (ingest-worker ile aynı değer)
    question_retention_days: int = Field(default=30, ge=1, le=365)
    question_topic_min_people: int = Field(default=5, ge=2, le=100)

    # Keycloak (ADR-013). public: tarayıcının gördüğü adres ve token issuer'ı;
    # internal: servisin arka kanaldan eriştiği adres (konteynerde farklı olur).
    keycloak_public_url: str = "http://localhost:8180"
    keycloak_internal_url: str | None = None
    keycloak_realm: str = "hisar"
    kc_portal_client_id: str = "hisar-portal"
    kc_portal_client_secret: str | None = None

    # LiteLLM yönetimi (SG F1.8): ana anahtar portal-api'de YOK; yönetim API'sine kural denetimli geçitten
    # (litellm-admin) kendi belirteciyle gider. Bağdaştırıcılar aynı; adres ve anahtar `litellm_admin()`'den.
    litellm_admin_url: str = "http://litellm-admin:8700"
    litellm_admin_token: str | None = None

    def litellm_admin(self) -> tuple[str, str]:
        """LiteLLM yönetim API'sinin (adres, anahtar) çifti: portal-api'de geçit + kendi belirteci."""
        return self.litellm_admin_url, self.litellm_admin_token or ""

    def litellm_admin_kwargs(self) -> dict[str, str]:
        base, key = self.litellm_admin()
        return {"base_url": base, "master_key": key}

    # Nesne deposu (RustFS, ADR-028). Doküman kovası: portal-docs kullanıcısı yalnızca yazar/siler (Z7 kalıbı).
    objectstore_endpoint: str = "localhost:9000"
    objectstore_secure: bool = False
    documents_store_user: str = "portal-docs"
    documents_store_secret: str | None = None
    documents_bucket: str = "documents"
    # Sandbox dosyaları (ADR-042): portal-files kullanıcısı (ham eki yaz / sil, üretilen dosyayı oku)
    sandbox_files_user: str = "portal-files"
    sandbox_files_secret: str | None = None
    sandbox_bucket: str = "sandbox"
    # Kurum sesleri (SES S4a): klon örneği ve rıza kaydı; sır yoksa ses kütüphanesi kayıt alamaz
    voice_files_user: str = "portal-voice"
    voice_files_secret: str | None = None
    voice_bucket: str = "voice"
    # Sohbet resmi (GR, K8): conversations kovası `images/` öneki; portal-images kullanıcısı yazar / siler / önekli
    # listeler (okuma yok). Sır yoksa resim kabul edilmez (503 image_store_disabled)
    images_store_user: str = "portal-images"
    images_store_secret: str | None = None
    conversations_bucket: str = "conversations"
    # Resim temizleme (GR, security koşul 11): süreç başına eşzamanlı çözme (doluysa beklemeden 429) ve süre sınırı
    # (aşınca 422). Süreç ayarı, kurum kısıtı değil (docs/08)
    image_clean_concurrency: int = Field(default=4, ge=1, le=64)
    image_clean_timeout_s: float = Field(default=10.0, gt=0, le=120)
    # Filigran servisi (SES S4b, AudioSeal): yoksa stüdyo seslendirmesi watermark_unavailable
    watermark_url: str | None = None
    watermark_token: str | None = None      # servis belirteci (SG F0.4)
    # voice-agent → portal-api (SG F2): uzun görüşmede kurum belirtecini yeniler (çağıran-çağrılan çifti başına)
    portal_token_voice_agent: str | None = None
    vllm_api_key: str = ""                  # GPU'daki ses modeline doğrudan çağrı (kurum sesi; SG F0.4)
    # Toplu iş (SES S5): kuyruktaki işin anahtarı bununla şifrelenir (voice-worker aynı sırla açar)
    voice_batch_key_secret: str | None = None

    # Arama (rag-service, yalnızca iç ağ). Belirteç rag-service ile ortak sır.
    rag_service_url: str = "http://localhost:8200"
    rag_service_token: str | None = None
    # Koruma Servisi (KS, iç ağ): portal Dene'si ve durum (ops-api'de koruma modeli kartının durumu); çağıran başına
    # servis belirteci (portal-api GUARD_TOKEN_PORTAL, ops-api GUARD_TOKEN_OPS). Dene yargıç süresini de bekler.
    guard_service_url: str = "http://localhost:8500"
    guard_service_token: str | None = None
    guard_timeout_s: float = 15.0
    # Sunum motoru (SM, ADR-108; docgen-service, iç ağ): şablon işleme ve nesne silme. Çağıran başına servis belirteci
    # (DOCGEN_TOKEN_PORTAL) + kasada imzalı iş belirteci (`docgen-portal`). Süre, docgen-service'in kendi işleme
    # sınırından (`presentation_render_timeout_s`) ve sıra beklemesinden uzun. `presentations_enabled`: kurulum
    # bayrağı (/auth/me `features.presentations`); belirteç yoksa kapalı sayılır
    docgen_service_url: str = "http://localhost:8600"
    docgen_service_token: str | None = None
    docgen_timeout_s: float = 150.0
    presentations_enabled: bool = False
    # Asistana sor (1.5): agent-service, kiracının portal sohbet anahtarıyla. Ajan birkaç model turu sürer.
    agent_service_url: str = "http://localhost:8300"
    agent_timeout_s: float = 180.0
    # Asistan kataloğu (catalog/*.yaml); konteynerde salt okunur bağlanır
    catalog_dir: Path = INFRA_DIR.parent / "catalog"

    # Gömme (ADR-020): iframe ve widget müşteri API'siyle aynı adreste (api.*); belirteç ömrü ve
    # oturum başına dakikalık ileti sınırı yapılandırmadan (ANAYASA §7.10)
    public_api_url: str = "http://api.localhost:8088"
    embed_session_max_ttl_s: int = 900
    embed_messages_per_minute: int = 20
    embed_sessions_per_minute: int = 120

    # Asistan değerlendirmesi (ADR-024): işçi portal-api sürecinde; testlerde kapalı, compose'da açık
    eval_worker_enabled: bool = False
    eval_worker_jobs: int = 2
    # Süreç içi işçinin eşzamanlılığı: e-posta (SMTP bağlantısı başına bir) ve olay / görev / ekip eşitleme kuyrukları
    notify_worker_jobs: int = 4
    event_worker_jobs: int = 4
    # Genel HTTP istemcisi ve çıkış vekili üzerinden dış istek (kişi başına OAuth) süresi (sn)
    http_timeout_s: float = 10.0
    egress_timeout_s: float = 15.0
    eval_suggest_batch: int = 5        # "Soru öner" başına aday soru (tek model çağrısı; yerelde ~40 sn)

    # Doküman okuma görünümünde en çok kaç parça döner (fazlası "kısaltıldı" diye işaretlenir)
    document_view_max_sections: int = 2000

    # Asistan cevapları yazıldıkça aksın mı (platform anahtarı; asistan başına `stream` ile birlikte)
    chat_streaming: bool = True
    # Kod çalıştırma kurulumda açık mı (DP K1 b; agent-service ile aynı SANDBOX_ENABLED): arayüz anahtarı kapatır
    sandbox_enabled: bool = True
    browser_enabled: bool = False             # web tarayıcısı (TA, ADR-078); portalda sihirbaz anahtarı
    web_search_enabled: bool = False          # web araması (WA, ADR-107); portalda sihirbaz anahtarı
    run_detail_enabled: bool = False          # koşu ayrıntısı kaydı (KAY, ADR-112); kurum ayrıca açar
    # Akışlı uçlarda istek gövdesi üst sınırı (Traefik buffering yanıtı da tamponladığı için uygulamada)
    stream_max_body_bytes: int = 10_485_760

    # MCP (ADR-021): yalnızca geliştirmede, vekilin izin verdiği demo sunucu adları (virgülle)
    mcp_dev_hosts: str = ""
    # REST API bağlantısı (ADR-051): iç köprü; sır anahtarı müşterinin API sırrını şifreler (köprü çözer)
    api_bridge_url: str = "http://api-bridge:8500"
    api_bridge_secret: str | None = None       # bağlantı belirteçlerinin türetme anahtarı (LiteLLM → köprü)
    api_bridge_token: str | None = None        # portal-api → köprü servis belirteci (SG F1.4)
    api_secrets_key: str | None = None
    # Kullanıcı başına OAuth (ADR-072): yetki sunucusu çağrıları (keşif, DCR, kod değişimi) bu vekilden (mcp-egress);
    # yoksa kullanıcı / karma kip kapalı
    egress_proxy: str | None = None

    @property
    def mcp_oauth_redirect_uri(self) -> str:
        return f"{self.portal_url.rstrip('/')}/api/mcp/oauth/callback"

    @property
    def mcp_dev_host_set(self) -> frozenset[str]:
        return frozenset(h.strip().lower() for h in self.mcp_dev_hosts.split(",") if h.strip())

    # Kurum SSO'su (ADR-034) — YALNIZCA yerel geliştirme: http'ye izinli meta veri ana makineleri (ör. keycloak'taki
    # deneme realm'i) ve DNS kanıtı aranmayan deneme alanları (ör. hisar.test). Sunucuda boş kalır.
    sso_dev_hosts: str = ""
    sso_dev_domains: str = ""

    @property
    def sso_dev_host_set(self) -> frozenset[str]:
        return frozenset(h.strip().lower() for h in self.sso_dev_hosts.split(",") if h.strip())

    @property
    def sso_dev_domain_set(self) -> frozenset[str]:
        return frozenset(h.strip().lower() for h in self.sso_dev_domains.split(",") if h.strip())

    # Oturum (docs/03 › Oturum ve CSRF)
    portal_url: str = "http://localhost:5173"
    # Posta: onay (ADR-014 madde 8) ve yeni başvuru bildirimi. Yerelde Mailpit.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "Hisar <noreply@hisar.local>"
    smtp_starttls: bool = False         # sunucuda true (ya da smtp_ssl); check-env zorlar (1. tur Ö10)
    smtp_ssl: bool = False
    smtp_user: str = ""
    smtp_password: str = ""
    # Yeni başvuru bildirimi: operatör posta kutusu (boşsa gönderilmez) ve konsoldaki başvurular sayfası
    ops_notify_email: str = ""
    ops_console_url: str = "http://ops.localhost:8088/ops/applications"
    portal_api_url: str = "http://localhost:8100"
    # Keycloak ile hizalı (realm: ssoSessionIdleTimeout / ssoSessionMaxLifespan 86400) — Z2; 1 gün (karar
    # 2026-10-05: 30 dk boşta düşmesi kullanımı bozuyordu). Değişirse realm de değişir (make kc-portal).
    session_idle_s: int = 86400
    session_max_s: int = 86400
    login_state_ttl_s: int = 600
    session_cookie_secure: bool = False   # sunucuda true (TLS arkasında)

    @property
    def keycloak_backchannel_url(self) -> str:
        return self.keycloak_internal_url or self.keycloak_public_url
