# Fabreon (kod adı Hisar) — sistem mimarisi haritası (2026-12-27)

Etkileşimli sürümü (tıklanabilir harita, akışlar adım adım): https://claude.ai/artifact/UyS11irbJnetu3fgHGoRBN
· Hedef mimari ve ölçeklenme: https://claude.ai/artifact/94JuNP2LL7mASPdzgy538v

Kaynak: `docs/ANAYASA.md` (§2 modüller, §3 sınırlar, §8 yığın), `infra/compose.yml`, `infra/traefik/dynamic.yml`,
ADR-001…110 ve kod. Kamuya açık ad Fabreon (ADR-090 ek 2–3); kod, realm ve servis kimlikleri `hisar` olarak kalır. Görselleştirmek için iki biçim var: Mermaid çizimleri (doğrudan çizilir) ve en sondaki
**ilişki listesi** (kaynak → hedef · taşıma · amaç), başka bir araca aktarmak için.

---

## 1. Tek cümleyle

Kurumun kendi veri merkezinde çalışan, model + veri + ajanı aynı surların içinde tutan bir **modüler monolit**:
tek kod tabanı, **13 modül**, bunları barındıran **19 uygulama süreci** ve hepsinin önünde tek giriş kapısı
(Traefik), modele tek kapı (LiteLLM), tek doğruluk kaynağı (PostgreSQL + RLS).

Sayım kuralı: modül sayısı §4 tablosunun satır sayısıdır (ANAYASA §2 ile birebir; `sandbox` ve `docgen` dahil, ayrı
bir "altyapı modülü" sayımı yoktur). Süreç sayısı §3 tablosundaki süreç satırlarından gelir: 18 satır, `sandbox-service`
ile `sandbox-egress` aynı satırda iki süreç; ortak paket `apps/shared` süreç değildir.

---

## 2. Katmanlar (yukarıdan aşağıya)

```mermaid
flowchart TB
  subgraph Kullanici["Kullanıcılar"]
    U1["Kurum çalışanı / yöneticisi<br/>(Portal)"]
    U2["Operatör<br/>(Ops konsolu)"]
    U3["Kurumun uygulaması<br/>(API anahtarı, gömülü pencere)"]
  end
  subgraph Giris["Giriş"]
    WAF["WAF (önde)"] --> TR["Traefik<br/>TLS, yönlendirme, izinli yollar"]
  end
  subgraph Uygulama["Uygulama süreçleri"]
    PORTAL["portal (React)"]
    PAPI["portal-api"]
    OPS["ops-api"]
    AGENT["agent-service"]
    RW["runs-worker"]
    WW["webhook-worker"]
    RAG["rag-service"]
    VOICE["voice-service<br/>(ses API'si)"]
    WM["watermark<br/>(AudioSeal filigranı, CPU)"]
    VW["voice-worker<br/>(toplu transkripsiyon,<br/>görüşme analizi)"]
    VA["voice-agent<br/>(sesli görüşme, Pipecat; ayrı imaj)"]
    AST["asterisk<br/>(telefon santrali, telephony profili; TEL)"]
    ING["ingest-worker"]
    BR["api-bridge"]
    LADM["litellm-admin<br/>(LiteLLM yönetim geçidi, SG F1.8)"]
    GS["guard-service<br/>(Koruma Servisi: geçit koruma ucu,<br/>dış koruma API'si; KS)"]
    DG["docgen-service<br/>(sunum motoru; yalnız iç uçlar,<br/>çıkış ağı yok; SM)"]
  end
  subgraph Model["Model katmanı"]
    LLM["LiteLLM<br/>(model geçidi, anahtar, bütçe, MCP geçidi)"]
    VLLM["vLLM (sunucu) / Ollama (yerel)<br/>ses: Whisper (vLLM) · VoxCPM2 (vLLM-Omni)"]
  end
  subgraph Sandbox["Sandbox kümesi (k3s)"]
    SBS["sandbox-service + sandboxd"]
    SBP["sandbox pod'ları (gVisor)<br/>kod · Playwright MCP tarayıcı"]
    SBE["sandbox-egress"]
  end
  subgraph Cikis["Çıkış vekilleri"]
    MCPE["mcp-egress (squid)<br/>MCP + search-egress alt ağı"]
    HOOKE["webhook-egress (squid)"]
  end
  subgraph Dis["Dış hizmet"]
    BRAVE["Brave Search API<br/>(yalnız api.search.brave.com:443; WA)"]
  end
  subgraph Veri["Veri ve altyapı"]
    PG[("PostgreSQL 16 + RLS + pgvector<br/>+ DBOS şeması + checkpoint + store")]
    RD[("Redis (ACL)")]
    OBJ[("RustFS (S3)")]
    KC["Keycloak (OIDC)"]
    BAO["OpenBao (kasa)<br/>servis kimliği · sırlar · geçici DB kullanıcısı · transit şifreleme"]
  end
  subgraph Gozlem["Gözlem"]
    LF["Langfuse (+ClickHouse)"]
    PROM["Prometheus · Loki · Alloy · Alertmanager · Grafana"]
  end
  Kullanici --> WAF
  TR --> PORTAL & PAPI & OPS & AGENT & RAG & VOICE & VA & LLM & GS & KC
  VA --> VOICE
  VA --> AGENT
  VA --> RD
  U2 -. "deneme softphone'u: SIP TLS + SRTP, izin listesi (WAF'sız)" .-> AST
  AST -- "chan_websocket (sip iç ağı)" --> VA
  VA -- "telefon bileti (servis belirteci)" --> PAPI
  VOICE --> LLM
  VOICE -. "akışlı TTS (zorunlu istisna, ADR-089 ek 4)" .-> VLLM
  VOICE --> WM
  VW --> LLM
  PAPI --> WM
  PAPI --> AGENT
  AGENT --> LLM --> VLLM
  LLM -- "koruma geçidi (Generic Guardrail API:<br/>pre_call · during_call · post_call)" --> GS
  GS -- "LLM yargıç (kurumun guard-judge anahtarı)" --> LLM
  GS -- "yargıç anahtarı (kendi belirteci)" --> LADM
  AGENT --> RAG
  AGENT --> SBS --> SBP --> SBE
  AGENT & RW -- "web araması sorgu maskesi (/internal/mask)" --> GS
  AGENT & RW -- "sunum çizimi (docgen ağı)" --> DG
  PAPI -- "şablon işleme, silme (docgen ağı)" --> DG
  PAPI & OPS -- "Dene, durum" --> GS
  AGENT & RW -- "search-egress ağı" --> MCPE -- "CONNECT :443" --> BRAVE
  RW --> LLM
  LLM --> MCPE
  LLM --> BR
  WW --> HOOKE
  PAPI -- "yönetim API'si (kendi belirteci)" --> LADM -- "ana anahtar" --> LLM
  Uygulama -. "AppRole: sır, geçici DB kullanıcısı, şifreleme" .-> BAO
  BAO -- "süreç parolasını döndür (hisar_vault)" --> PG
  Uygulama --> PG
  PAPI & AGENT & GS --> RD
  PAPI & ING & AGENT & DG --> OBJ
  LLM --> LF
```

---

## 3. Uygulama süreçleri (dağıtım birimleri)

Süreç modül değildir: bir süreç birden çok modülü barındırır, bir modülün kodu birden çok süreçte koşabilir (§2).

| Süreç | Ana işi | Kod | Barındırdığı modüller | Ne yapar | Kim çağırır |
|---|---|---|---|---|---|
| **portal** | Kurumun kullandığı bütün ekranlar | `frontend/` | — | React + TS + Vite portalı (kurum ve ops ekranları) | Tarayıcı (Traefik) |
| **portal-api** | Portalın arka ucu: kurum yönetimi, stüdyo, sohbet, koruma, sunum şablonu, görev tetiği | `apps/portal_api` | platform, studio, conversations, evaluation, guard, docgen; connections · knowledge · inference yönetim uçları; voice ve marketplace portal uçları; harness görev / onay / bellek / web araması / webhook / dosya uçları | Portalın tüm `/api` uçları, oturum, CSRF, görünümler (`views/`: kullanım, değer, sağlık, koşu izi, gömme); görüşme sonucu CSV'si `/api/voice/calls/outcomes.csv` (asistan seçili, anahtar kümeli akış, kurum saatiyle; denetim kaydı akıştan önce, ADR-100); Koruma uçları `/api/guardrails/*` (Dene guard-service `/internal/check` ile, sayılmaz); sunum şablonu kaydı ve yetkisi (dosyayı docgen-service işler, portal-api dosyaya dokunmaz); sohbet resmini temizleyip `conversations` kovasına yazar (`portal-images`, GR); gömülü pencerenin çerezsiz yüzü (`/v1/embed/sessions`, `/embed/v1/*`) ve görev olay tetiği (`/v1/tasks/{kurum}`) `api.*` altında | portal, gömülü pencere ve kurumun sistemi (`api.*`, `portal-embed`), voice-agent (telefon bileti iç ucu) |
| **ops-api** | Operatör konsolunun arka ucu | `apps/ops_api` | platform, inference, guard (koruma modeli seçimi); studio şablon kataloğu / bekleme ifadesi ve voice merkezi sözlük uçları | Operatör konsolu: kurum onayı, kısıtlar, fiyat, modeller, şablon kataloğu, merkezi telaffuz sözlüğü, koruma modeli (`/ops/guard`, guard-service `/internal/status`), sağlık; operatör komutları (`make tenant-*`, `limits*`, `mcp-*` …) bu kapsayıcıda koşar (SG F1) | ops ekranı (ayrı realm, OTP), `make` |
| *(ortak paket)* | portal-api ve ops-api'nin ortak bileşim kodu; süreç değil | `apps/shared` | — | Ayar sınıfı, kiracı işlemi (`PgTenantScope`), olay aboneleri (`EVENT_SUBSCRIPTIONS`), model kataloğu, uzlaştırıcı kurulumu, ortak şemalar (`OutModel` …), asistan sağlığı görünümü, CSRF / çerez yardımcıları; süreç paketini içe aktarmaz, SQL taşımaz (ADR-069 ek 1) | portal-api, ops-api |
| **agent-service** | Asistanı çalıştırır: düşünür, plan yapar, araç kullanır, onay ister, cevap verir | `apps/agent_service` | harness | Ajan çalışma zamanı: `/v1/chat/completions`, `/v1/runs`, Agent Protocol `/agent/threads`; portalın durumsuz koşusu `/runs/wait` ve `/runs/stream`. Her model çağrısında kasada imzalı **koruma belirteci** (`hisar-guard-token`: profil, anlamsal denetim, girdi kipi `judge` / `skip`, koruma kapalı; ADR-104 md. 9, ek 4–6); **planla-yürüt** (plan aracı `write_todos` → planlayıcı → iç içe LangGraph `StateGraph`, adımlar alt görev; ADR-109); **web araması** (`web_search`: sorgu guard-service `/internal/mask` ile maskelenir, kurum kilidiyle `web_search_usage` sayacı, `search-egress` ağı → mcp-egress → Brave; ADR-107); **sunum aracı** (`create_presentation` → docgen-service `/internal/render`, dosya `generated_files` yolundan; ADR-108); **sohbet resmi** (`agent-images` ile okunur, bayt yalnız ana model çağrısında; GR); model başına **düşünme seviyesi** (ADR-026 RE eki) | portal-api (sohbet), kurumun API'si, gömülü pencere, voice-agent |
| **runs-worker** | Arka plan koşularını yürütür (görevler, arka plan API) | `apps/agent_service/runs_worker.py` | harness | Arka plan koşuları (DBOS kuyruğu `harness.runs`): görevler, `/v1/runs` arka plan, harness olayları (`harness.events`). `build_runner` agent-service ile aynı: koruma belirteci, planla-yürüt, web araması (`/internal/mask`, `search-egress`), sunum aracı (docgen-service) | DBOS |
| **webhook-worker** | Koşu ve görüşme sonucu bildirimlerini kurumun sistemine iletir | `apps/agent_service/webhook_worker.py` | harness | Kurumun webhook'una teslim (webhook-egress üzerinden): çalıştırma olayları ve modül olayları — ilki ses, `voice.call_outcome_recorded` → `harness.on_call_outcome` → içeriksiz `voice.call.outcome_recorded` (yalnızca görüşme kimliği; kayıt tekil, teslim en az bir kez; ADR-100) | DBOS, voice-worker (olay) |
| **rag-service** | Kurumun dokümanlarında arama yapar | `apps/rag_service` | knowledge | Arama (hibrit, yeniden sıralama), genel RAG API'si | agent-service, runs-worker, portal-api (koleksiyonda arama), kurumun API'si |
| **voice-service** | Konuşmayı yazıya, yazıyı sese çevirir (hizmet olarak) | `apps/voice_service` | voice | OpenAI uyumlu genel ses API'si: `/v1/audio/transcriptions`, `/v1/audio/speech`, `/v1/audio/voices`, `/v1/audio/normalize`, `/v1/audio/detect` (ADR-088), görüşme sonucu okuma `/v1/audio/calls/{id}/outcome` ve `/v1/audio/calls/outcomes` (yalnızca kurum API anahtarı; ADR-100); kurum anahtarıyla LiteLLM'in ses uçlarına; her seslendirmeye filigran; **akışlı TTS tek zorunlu istisna olarak doğrudan vLLM-Omni'ye** (LiteLLM sesi tamponluyor; parça başına filigran, ADR-089 ek 4) | kurumun API'si, voice-agent |
| **voice-worker** | Toplu yüklenen kayıtları yazıya döker ve analiz eder; sesli görüşmeleri analiz eder | `apps/voice_service/worker.py` | voice | DBOS kuyrukları `voice.batch` ve `voice.call` (kurum başına bölümlü), gece penceresi; kurumun anahtarıyla STT + `strong` analizi (özet, duygu, konu, sorular; görüşmede kalite kontrol listesi); toplu iş ve görüşme metni saklaması (SES S5, S6b); **görüşme sonucu** (GS, ADR-100): yayın sürümündeki şemayla analizle aynı çağrıda çıkarma, kodda doğrulama, kurum maskesi (guard `TenantMasking`, süreç içinde), belge + `voice.call_outcome_recorded` olayı tek transaction'da, kendi saklama süresi | portal-api, voice-service (iş kuyruğa) |
| **voice-agent** | Asistanla gerçek zamanlı sesli görüşme (tarayıcıdan ve telefondan) | `infra/voice-agent` (ayrı imaj, kendi `uv.lock`) | voice'un medya geçidi; iş kuralı yok | Pipecat 1.14 hattı: WebSocket + protobuf, Silero VAD (`VADProcessor`), konuşmacı doğrulama (CAM++, kurum başına, varsayılan kapalı; KV), söz sırası / araya girme, DPDFNet gürültü bastırma (varsayılan kapalı); STT / TTS voice-service'ten, cevap agent-service'ten (`voice` kanalı, yazma kapalı) görüşmenin anahtarıyla; bilet Redis'ten (SES S6, ADR-089 eki). **Telefon yolu** (TEL, ADR-106): `WS /voice-agent/sip?number=` yalnızca `sip` iç ağında, Basic kimlik ve numara biçimi kabulden önce; Asterisk serileştiricisi (JSON denetim + slin16, araya girmede `FLUSH_MEDIA`, bitişte `HANGUP`); bilet portal-api'nin iç ucundan, kayıt `channel = phone` | portal (WebSocket `/voice-agent/ws`), portal-api (bilet), asterisk (`/voice-agent/sip`) |
| **asterisk** | Operatörün deneme softphone'undan gelen çağrıyı asistana verir (TEL) | `infra/asterisk` (Asterisk 22.12 LTS, kaynaktan; ayrı imaj) | — (iş kuralı yok; numara → kurum çözümü portal-api'de) | `telephony` profili (kapalıyken kurulum değişmez). Yalnızca PJSIP TLS 5061/tcp + SRTP ve RTP 20000–20099/udp, ikisi de izin listesinden (`TELEPHONY_ALLOW_IPS`, Asterisk ACL + DOCKER-USER); dialplan yalnızca rakam dahiliyi `Dial(WebSocket/voice-agent/…)`'a verir, dışarı arama yok; ARI / AMI / HTTP / CDR / CEL kapalı, arayan numarası loglanmaz; sırlar kasadan (`secrets-asterisk`); ağlar `sip` (internal, voice-agent'la) ve `pub-asterisk` (yayın, köprüden dışarı çıkış DROP) | operatörün softphone'u |
| **watermark** | Her seslendirmeye duyulmayan iz gömer, yüklenen seste izi okur | `infra/watermark` | voice (`Watermarker` portunun karşısı) | AudioSeal (MIT) CPU servisi: `/embed`, `/detect`; veri tutmaz, yalnızca `watermark` ağında (SES S4b) | voice-service, portal-api |
| **ingest-worker** | Yüklenen dokümanı aranabilir parçalara çevirir | `apps/ingest_worker` | knowledge (+ conversations soru gömmesi ve saklaması, connections araç kataloğu gömmesi) | Doküman hattı: ayrıştır → normalize → parçala → göm → indeksle; saatlik `conversations.sweep_images` (sohbet resmi süpürücüsü, K9: süresi geçmiş ve yetim resim nesneleri; dizin okunamaz ya da boşsa silmez, GR); konuşma saklaması API thread'ini silince `conversations.thread_deleted` | DBOS |
| **api-bridge** | Kurumun REST API'lerini asistan araçlarına çevirir | `apps/api_bridge` | connections | REST API bağlantılarını MCP sunucusu olarak sunar; belge okuma, uç deneme ve sağlık denetimi (ARC) | LiteLLM MCP geçidi, portal-api |
| **litellm-admin** | portal-api'nin LiteLLM yönetim API'sine tek yolu (ana anahtar burada, portal-api'de yok) | `apps/litellm_admin` | — (kurallar `modules/platform/domain/litellm_gate.py`) | Kural denetimli ara geçit: çağıranın belirtecini doğrular, izin listesi ve gövde kuralları (takımsız / yönetici anahtarı yok, katalog dışı model yok, MCP'de yalnızca listeleme), ana anahtarı ekleyip iletir (SG F1.8). guard-service çağıranı (ADR-104 md. 8): korumadan çıkış alanları ve `models` yalnızca `purpose = guard-judge`, tek katalog müşteri modeli ve kısa ömürle | portal-api, guard-service |
| **guard-service** | Kurumun koruma kurallarını her model çağrısında, dış API'de ve Dene'de aynı motorla uygular (KS) | `apps/guard_service` | guard | Tek kural motoru (KVKK varlıkları, kelime / kalıp, yasak konu; belirlenimci kurallar önce, sonra `Judge` portu arkasında LLM yargıç), profil + kapatılamaz kurum tabanı (`max(taban, profil)`), Yönlendir eylemi ve kurumun ret metni (ADR-104 ek 6). Uçlar: LiteLLM geçit ucu `POST /beta/litellm_basic_guardrail_api` (`x-api-key`; `hisar-koruma` `pre_call` + `post_call`, `hisar-koruma-anlam` `during_call`, `hisar-koruma-yonlendir` `pre_call`), dış koruma API'si `/v1/guard/check` ve OpenAI uyumlu `/v1/moderations` (müşteri anahtarı), iç uçlar `/internal/check` (yalnız portal-api, Dene), `/internal/status` (portal-api, ops-api), `/internal/mask` ve `/internal/mask-batch` (yalnız agent-service ve runs-worker; web araması sorgusu, koşu ayrıntısı); yargıç kurumun takımında kısa ömürlü `guard-judge` anahtarıyla (litellm-admin'den kendi belirteciyle; ana anahtar yok); yönlendirme kararı Redis'te (metinsiz özet); servis ya da yargıç erişilemezse açık-hata (`fail_open`) + alarm. Saklama maskesi (`TenantMasking`) servis değil, süreç içinde koşar (ADR-104 md. 7) | litellm (geçit ucu), Traefik (`api.*`), portal-api, ops-api, agent-service, runs-worker |
| **docgen-service** | Kurumun sunum şablonunu işler ve sunumu çizer (SM) | `apps/docgen_service` | docgen (+ platform: denetim, idempotency) | Güvenilmez şablon dosyası yalnızca burada açılır: izin listeli paket denetimi, .potx → .pptx çevirisi, logo (meta verisiz yeniden kodlama), `Deck` yapısından python-pptx ile .pptx (yerel, düzenlenebilir grafik) ve HTML önizleme. Yalnız iç uçlar: `PUT /internal/templates/{id}`, `PUT /internal/logos/{id}`, `DELETE /internal/objects/{id}` (portal-api), `POST /internal/render`, `POST /internal/preview` (agent-service, runs-worker); çağıran başına servis belirteci + kasada imzalı iş belirteci (`docgen-portal` / `-agent` / `-runs`). Ağlar `vault`, `db`, `objects`, `docgen`, `metrics`: çıkış ağı, Traefik etiketi, LiteLLM, Redis ve Keycloak yok; eşzamanlı iş tavanı `DOCGEN_MAX_CONCURRENCY` | portal-api, agent-service, runs-worker |
| **sandbox-service / sandbox-egress** | Kod ve tarayıcıyı yalıtılmış çalıştırır, interneti izin listesiyle sınırlar | `apps/sandbox_service`, `apps/sandbox_egress` | sandbox | Yalıtılmış kod ve tarayıcı oturumu; kurumun izin listesiyle internet (`sandbox-k8s` kümesinde koşar; compose servisi değil) | agent-service, runs-worker |

Altyapı servisleri: `openbao` (kasa; `vault` ağı, `vaultdb` yalnızca postgres'e), `postgres`, `redis`, `objectstore` (RustFS), `litellm`, `keycloak`, `traefik`, `mcp-egress`
(MCP çıkışı ve `search-egress` alt ağı: yalnızca `CONNECT api.search.brave.com:443`, ADR-107),
`webhook-egress` (squid), `sandbox-k8s` (k3s), kasa okuyucu yan konteynerler `secrets-voice-agent`, `secrets-watermark`,
`secrets-asterisk`, `langfuse` + `clickhouse` + `redis-langfuse`, `prometheus`, `loki`,
`alloy`, `alertmanager`, `grafana`, exporter'lar; yerelde `mailpit`, `mcp-demo`. `search-egress` ve `docgen` servis
değil, iç ağdır (`search-egress`: agent-service, runs-worker, mcp-egress; `docgen`: docgen-service ve çağıranları).

---

## 4. Modüller (sahiplik ve sözleşme)

Kural: her tablo tek modülündür (B1); modüller yalnızca birbirinin `contract`'ını kullanır (B2); durum değişikliği
outbox olayıyla yayılır (B4); altyapı port arkasında (B5). Tablo sütunu ANAYASA §2 ile birebirdir.

| Modül | Ana işi | Sorumluluk | Tablolar | Bağımsız |
|---|---|---|---|---|
| **platform** | Kim, hangi kurum, ne kadar izin: kimlik, kısıt, onay, denetim | Kiracı, kullanıcı, kimlik, SSO, API anahtarı, **kısıtlar** (`limits.toml` + kurum değerleri), faturalama ve kullanım ölçümü, denetim kaydı, idempotency, **dört göz** (değişiklik istekleri, genel onay sözleşmesi), **kurum logosu** (IKK); koruma kuralları guard'a taşındı (KS) | `tenants` `users` `tenant_members` `tenant_directory` `tenant_sso` `tenant_billing` `limits` `tenant_guardrails` (okunmuyor; kaldırma §15.37) `audit_log` `idempotency_keys` `change_requests` `tenant_approval_rules` `tenant_logos` | çekirdek |
| **inference** | Hangi rolde hangi model, bağlamı, yeteneği ve fiyatı | Model kataloğu (rol → model, `models.toml`), model durumu (açık / beklemede / emekli, MY), örnekleme şeması (MAY), düşünme seviyesi (RE) ve görsel girdi (GR) yetenekleri, fiyat, kurum model erişimi, dış model politikası (kapalı) | `model_prices` `model_reconcile_log` | evet (LiteLLM) |
| **knowledge** | Dokümanları aranabilir bilgiye çevirir | Koleksiyon, doküman, alma hattı, arama ("RAG as a Service") | `collections` `documents` `chunks` | **evet** |
| **studio** | Asistanın tanımı ve yaşam döngüsü | Asistan tanımı (koruma profili ve anlamsal denetim, plan modu — yeni asistanda `off` (PYV), düşünme seviyesi, web araması ve sunum seçimi, **sistem başına yazma izni** `mcp_write_connections` (ARC)), sürüm, yayın kuralı, kurum skill'i, gömme, kurum talimatı, **genel asistan ayarı** (kurumun verdiği ad ve simge, ilk kurulum durumu — IKK) ve genel sohbet yetenek anahtarları + bağlı koleksiyonlar (GY), **şablon kataloğu**, bekleme ifadeleri (merkezi + kurum) | `assistants` `assistant_versions` `assistant_collections` `assistant_avatars` `assistant_embeds` `tenant_publish_rules` `tenant_skills` `tenant_skill_versions` `tenant_agent_settings` `tenant_general_assistant` `general_assistant_collections` `catalog_templates` `catalog_template_versions` `catalog_template_audience` `catalog_template_events` `wait_phrases` `tenant_wait_phrases` | portal içinde |
| **evaluation** | Asistanın kalitesini ölçer, yayına kapı tutar | Altın set, kayıtlı araç yanıtları, değerlendirme koşusu, yayın kapısına son sonuç | `eval_cases` `eval_runs` `eval_results` `assistant_mock_tools` | portal içinde |
| **harness** | Asistanın çalıştığı motor: koşu, plan, araç, onay, bellek, görev | Ajan koşusu, checkpoint, **planla-yürüt** (ADR-109), onaylı yazma ve **sonucunun izi** (CY, CY2: başladı, yapıldı / hata / cevap gelmedi), araç yürütme, kişinin genel sohbet düşünme seviyesi (GDS), alt asistan / alt görev, **otonom görevler**, **bellek**, webhook, üretilen dosya (sunum dahil), **web araması** ve sayacı (ADR-107), koruma belirteci | `runs` `checkpoints` `checkpoint_blobs` `checkpoint_writes` `checkpoint_migrations` `mcp_pending_actions` `generated_files` `tenant_webhooks` `webhook_deliveries` `agent_tasks` `task_events` `task_auto_writes` `task_level_changes` `task_settings` `store` `store_vectors` `store_migrations` `web_search_usage` | **evet** |
| **connections** | Dış sistem bağlantıları ve oradaki kurallar | MCP ve REST bağlantıları, REST uçlarını elle yönetme (ekle, düzenle, sil; anlamı değişen uç kapanır ve yeni ad alır) ve **bağlantı sağlığı** (ARC; veri değiştiren uç denetim için çağrılmaz), araç kataloğu, **kurum araç kuralları** (izin / onay / reddet / kendisi yapsın / ikinci kişi), operatör onay kuyruğu, kullanıcı başına kimlik (OAuth) | `mcp_connections` `mcp_tools` `mcp_review_queue` `api_connections` `api_operations` `tool_rules` `mcp_oauth_clients` `mcp_user_links` | evet |
| **sandbox** | Kod ve tarayıcıyı yalıtılmış çalıştırır | Yalıtılmış kod, tarayıcı, ağ çıkışı, çalışma alanı | `tenant_sandbox_domains` `tenant_sandbox_internet` | evet |
| **conversations** | Portal sohbetlerinin kaydı ve içgörüsü | Portal konuşmaları, ekler (genel sohbette ham ek, GY), **sohbet resmi eki** (GR: temizlenmiş WebP `conversations` kovasında `images/<kurum>/<kişi özeti>/<ek>`; yazan portal-api `portal-images`, okuyan agent-service `agent-images`, silen süpürücü; kişi çıkınca öneki silinir), **kullanıcının kişisel projeleri** (KPA, PPY, ADR-110 ve Ek 1: kalıcı talimat + hazır prompt'lar + proje sohbetleri; sahibi kişiyle, grupla ya da tüm kurumla paylaşır, yetkisi olmayan herkes, kurum yöneticisi dahil, 404; sohbetler kişiye özel; talimatın tamamı kayıtta Koruma Servisi'yle pencere pencere denetlenir), geri bildirim, soru içgörüleri, konuşma özeti | `conversations` `conversation_messages` `conversation_summaries` `conversation_attachments` `message_feedback` `assistant_questions` `question_topics` `question_insights` `projects` `project_prompts` `project_shares` | portal içinde |
| **voice** | Ses platformu: STT / TTS hizmeti, ses kataloğu, kurum sözlüğü + merkezi sözlük (operatör konsolu), kurum sesleri (klon: rıza + dört göz + geri çekme), ses tasarlama, her seslendirmede filigran + kayıt, "Bu ses bizde mi üretildi?", toplu transkripsiyon ve analiz, sesli görüşme ve telefon numarası eşlemesi (TEL) | Ses rolleri (`stt` / `tts`) ve ses kayıt defteri (`SpeakerRegistry`, vLLM-Omni) inference'tan; modele özgü fark `SpeechEngine` bağdaştırıcısında (`models.toml` `family`); örnekler `voice` kovasında; filigran `Watermarker` portu (AudioSeal servisi); merkezi sözlük kiracısız, yazan ops-api; telefon numaraları tenant_directory deseni, RLS'siz, yazma yalnızca hisar_ops'un voice_phone_assign / voice_phone_disable fonksiyonlarıyla (aynı işlemde studio studio_assistant_exists ve platform audit_append_ops) | `voice_lexicon_entries` `voice_central_lexicon` `voice_central_lexicon_events` `voice_profiles` `voice_consents` `voice_syntheses` `voice_batches` `voice_batch_items` `voice_design_candidates` `voice_calls` `voice_call_turns` `voice_call_outcomes` `voice_phone_numbers` `voice_phone_number_events` | **evet** |
| **marketplace** | Hazır ajan paketlerinin dağıtımı (kapalı) | Yayıncı, mühürlü ajan paketi ve sürümleri, görünürlük, kurulum ve yapılandırma değerleri (kapalı altyapı, `marketplace_enabled`) | `publishers` `agent_packages` `package_versions` `package_audience` `installations` | evet |
| **guard** | Koruma Servisi: kurumun koruma kuralları (KS, ADR-104) | KVKK ve anlamsal koruma profilleri, kurum tabanı ve kurumun korumayı kapatma anahtarı (KYR), kural motoru, yargıç portu, geçit koruma ucu, dış koruma API'si, etkinlik sayacı, koruma modeli (operatör, `guard_model_changes`); saklama maskesi `TenantMasking` | `guard_profiles` `guard_floors` `guard_activity` `guard_model_changes` | **evet** |
| **docgen** | Belge üretimi: sunum (SM, ADR-108) | Sunum yapısı şeması (`Deck`, sürümlü), yerleşim kataloğu ve 12 sütunlu ızgara, ortak grafik biçimi (`ChartSpec`: sohbetteki `hisar-chart` bloğu ve sunum), kurum sunum şablonu ve logosu, .pptx çizimi ve HTML önizleme | `presentation_templates` | hayır |

Paylaşılan çekirdek `hisar_core`: yapılandırma, DB oturumu ve kiracı bağlamı, hata biçimi, Principal, log, metrik,
kısıt okuyucu, sır kutusu, `Jobs` portu (DBOS), güvenli görsel açma (`images.py`; logo, avatar, sohbet resmi). İş kavramı
taşımaz (B6).

### Modül içi katmanlar (her modülde aynı)

```mermaid
flowchart LR
  API["api/ (ince uç)"] --> SRV["services/ (kullanım senaryosu)"]
  SRV --> DOM["domain/ (saf kural, IO yok)"]
  SRV --> PORTS["ports (Protocol)"]
  ADP["adapters/ (Postgres, LiteLLM, HTTP…)"] -. uygular .-> PORTS
  WF["workflows/ (DBOS)"] --> SRV
  CON["contract (dışa tek yüzey)"] -. başka modüller yalnızca bunu görür .- SRV
```

**Koruma katmanı (makineyle; ADR-094, DZ2):** katman yönü açık listeyle (domain: stdlib + IO'suz çekirdek + sözleşmeler;
services: IO adaptörü olmayan çekirdek + sözleşmeler, harness'a LangChain / LangGraph / pydantic istisnası; `apps/`
alt katman tablosu) `tests/test_architecture.py` / `test_modules.py` (`tests/arch_rules.py`); kod standardı ruff +
`tests/test_code_standard.py` (S2–S12); tür denetimi pyright, tek kapı `tests/test_type_checking.py`; ön yüz
`architecture.test.ts` + `code-standard.test.ts`. Taban listeleri (`backend/tests/baselines/`,
`frontend/src/baselines/`) boş, yeni ihlal testi kırar; tek kalan, pyright'ın standart kipindeki üç dosya (TL kararı,
ANAYASA §15.32).

---

## 5. Modüller arası ilişkiler

Çizimde **ana bağlar** var (TL kararı K2, MHG); koddan ölçülen bütün sözleşme bağları (52 bağ) ve bütün olay
abonelikleri §10 ilişki listesindedir.

```mermaid
flowchart LR
  platform(("platform"))
  studio["studio"] --> platform
  studio --> guard
  studio --> inference
  studio --> knowledge
  knowledge["knowledge"] --> platform
  knowledge --> inference
  harness["harness"] --> platform
  harness --> studio
  harness --> knowledge
  harness --> connections
  harness --> sandbox
  harness --> inference
  harness --> marketplace
  harness --> guard
  harness --> docgen
  harness --> conversations
  conversations["conversations"] --> harness
  conversations --> studio
  conversations --> platform
  conversations --> guard
  evaluation["evaluation"] --> studio
  evaluation --> conversations
  connections["connections"] --> platform
  sandbox["sandbox"] --> platform
  inference["inference"]
  marketplace["marketplace"] --> platform
  voice["voice"] --> platform
  voice --> inference
  voice --> studio
  guard["guard"] --> platform
  guard --> inference
  docgen["docgen"] --> platform
  platform -. "platform.user_removed" .-> harness & connections & conversations
  platform -. "platform.tenant_timezone_changed" .-> harness
  studio -. "studio.assistant_deleted" .-> conversations & evaluation
  studio -. "studio.assistant_slug_retired" .-> harness
  knowledge -. "knowledge.collection_deleted" .-> studio & conversations
  conversations -. "conversations.thread_deleted" .-> harness
  marketplace -. "marketplace.installation_removed" .-> harness
  voice -. "voice.call_outcome_recorded" .-> harness
```

Okuma: ok "sözleşmesini kullanır" demek; kesikli ok outbox olayı (DBOS iş akışı, idempotent tüketici; adlar
koddaki iş akışı adları: `harness.on_user_removed`, `conversations.on_user_removed` (kişinin sohbet resimleri, GR), `conversations.on_assistant_deleted`, `evaluation.on_assistant_deleted`, `studio.on_collection_deleted`
…). Olay abonelikleri üç yerde: `apps/shared/wiring/events.py` › `EVENT_SUBSCRIPTIONS` (portal-api ve runs-worker
tüketicileri), `modules/harness/ports/core.py` › `THREAD_EVENT_SUBSCRIPTIONS` (eşi `apps/ingest_worker/ports.py`) ve
`apps/voice_service/dependencies.py` › `CALL_EVENT_SUBSCRIPTIONS` (webhook-worker). Silme olayla yayılır; modüller arası yabancı anahtar yok (yalnızca `tenants` / `users`'a). harness en çok bağımlı modül: koşu için asistan
tanımını (studio), dokümanı (knowledge), araçları ve kuralları (connections), sandbox'ı, model rolünü ve yeteneğini
(inference), koruma belirteci iddialarını (guard), sunum çizicisini (docgen) sözleşmeyle alır.

Bağ kümesinin ölçüsü: `backend/modules/<m>/` altındaki `modules.<başka>.contract` içe aktarmaları; modülün kendi
sözleşmesine bağı düşülür. Süreçlerin bileşim katmanı (`apps/*/wiring`, `apps/shared`, `apps/*/dependencies.py`,
`apps/*/ports.py`) modülleri ayrıca birbirine bağlar; bu bağlar kümeye girmez.

---

## 6. Ana akışlar

### 6.1 Portal sohbeti / Playground
```mermaid
sequenceDiagram
  participant P as portal
  participant PA as portal-api (conversations)
  participant O as objectstore (conversations kovası)
  participant AS as agent-service (harness)
  participant L as LiteLLM
  participant G as guard-service
  participant M as vLLM
  participant R as rag-service
  participant K as Keycloak (kurum realm'i)
  P->>PA: mesaj (oturum + CSRF), varsa resim eki
  PA->>O: resim temizlenir (WebP, meta veri yok), yazılır (portal-images; kurum anahtarı image_input_allowed)
  PA->>PA: kısa ömürlü portal anahtarı (faturalama: kurumun takımı)
  PA->>K: kurum belirteci (yenileme + standart değişim; ~100 sn önbellek)
  PA->>AS: Agent Protocol /runs/stream (akış) + x-hisar-org-token; düz model çağrısında /v1/chat/completions
  AS->>AS: belirteci doğrula (JWKS): kişi, gruplar, izinler belirteçten; asistan, kurallar, bütçe; koruma belirteci imzalanır (hisar-guard-token)
  AS->>R: belge araması (izinli koleksiyonlar; aynı belirteç)
  AS->>O: resim baytı (agent-images; yalnız ana model çağrısında, checkpoint'te [resim n])
  AS->>L: model çağrısı (kurumun takımı, anahtar, hisar-guard-token)
  L->>G: pre_call: kurallar, KVKK maskesi, yönlendirme; during_call: girdi anlamı
  L->>M: çıkarım
  L->>G: post_call: cevap denetimi (akışta cümle cümle)
  AS-->>P: akış: adımlar, plan, cevap, kaynaklar, onay kartı
  PA->>PA: konuşmayı (maskeli) sakla, özet, geri bildirim
```

### 6.2 Onaylı yazma ve dört göz (ADR-040/044/052/085)
1. Ajan yazma aracı ister → **WriteGate** kurum kuralına bakar: `allow` / `approve` / `deny` / `auto` (görevde) /
   `second` (ikinci kişi).
2. `approve` → koşu checkpoint'te durur, **onay kartı** (düzenle, not düş, reddet).
3. `second` → isteyen "İkinci onaya gönder" → platformda `agent_action` değişiklik isteği → başka yönetici
   Onay istekleri'nden onaylar → sohbette "Çalıştır", görevde koşu kendiliğinden sürer.
4. Yazma LiteLLM MCP geçidi → mcp-egress → bağlı sistem (Jira…) ya da api-bridge (REST). Kullanıcı başına kimlik
   (OAuth belirteci) kullanıcının adına yazar.
5. Yazmanın izi `mcp_pending_actions`'ta (CY, CY2): çağrıdan hemen önce `started_at`, sonra `outcome` =
   `done` / `error` / `no_reply`. Kurtarılan koşu başlamış yazmayı yinelemez. `no_reply` ve yarıda kalan yazmada
   "işlem yapılmış olabilir" denir; yeniden denenirse uyarılı onay kartı çıkar. Otomatik geri alma yoktur.
6. Onay yalnız ait olduğu karta uygulanır; kurtarılan koşuda bekleyen kart yeniden gösterilir.

### 6.3 Otonom görev (ADR-073/075/076/082/086)
```mermaid
sequenceDiagram
  participant D as DBOS zamanlayıcı
  participant PA as portal-api (harness görev)
  participant L as LiteLLM
  participant AS as agent-service /v1/runs
  participant RW as runs-worker
  D->>PA: tetik (cron / olay / Şimdi çalıştır)
  PA->>PA: denetim: etkin mi, günlük sınır, hata serisi (son açılıştan beri), sahibi, asistan yayında mı
  PA->>L: sahibine görev anahtarı (kademe, tpm, harcama sınırı)
  PA->>AS: /v1/runs (arka plan)
  AS->>RW: DBOS kuyruğu (görev başına sıralı)
  RW->>RW: build_runner (sohbetle aynı kurulum) → aynı asistan, kendi thread'i, görev notları
  RW-->>PA: koşu kaydı: durum, adımlar, cevap, kaynaklar
  PA-->>PA: bildirim (e-posta), zil, görev geçmişi
```
Görev yalnızca tetikler: kim adına, ne zaman, durum / bütçe / bildirim ve yazmanın onay kipi (kademe 0–4). Asistanın
yetenekleri ve kuralları sohbettekiyle aynı (ADR-086).

### 6.4 Doküman alma (knowledge)
portal → portal-api (yükleme, RustFS) → DBOS (`knowledge.ingest`) → ingest-worker: ayrıştır (pdf, docx, xlsx, pptx)
→ Türkçe normalize → parçala → göm (LiteLLM `embedding`) → pgvector indeks → doküman durumu "hazır". Arama rag-service'te (hibrit + reranker).

### 6.5 Kod ve tarayıcı (sandbox, ADR-042/053/065/078)
agent-service → sandbox-service (k3s) → kurum namespace'inde gVisor pod: `run_code` / dosyalar ya da Playwright MCP
tarayıcı. İnternet yalnızca sandbox-egress'ten, kurumun alan adı izin listesiyle; tarayıcıda yazan adımlar onaylı.

### 6.6 Değerlendirme (evaluation, ADR-024/047/058)
Altın set + kayıtlı araç yanıtlarıyla asistan koşturulur (önizleme kanalı, kuru yazma), yargıç `judge` rolüyle
puanlar → yayın kuralı eşiğiyle karşılaştırılır → yayın kapısı; görev kademe 3–4 kapısı da bu ölçüme bakar.

### 6.7 Bildirim
- **Zil (portal, üst çubuk):** onayını bekleyen görev işlemleri, başkalarının değişiklik istekleri (yönetici),
  kendiliğinden duran görevler; tarayıcı bildirimi portal açıkken.
- **E-posta:** platform `notify` (görev sonucu / hata / durma / onay bekliyor, dört göz istekleri).
- **Webhook:** koşu durumu ve görüşme sonucu bildirimi kurumun adresine (webhook-worker → webhook-egress); görüşme sonucunun değerleri gövdede değil, kurum API anahtarıyla `/v1/audio/calls/*`'tan okunur (ADR-100).

### 6.8 Koruma (guard, ADR-104 ve ekleri)
1. **Geçit:** LiteLLM'in Generic Guardrail API'si üç genel koruyucuyla guard-service'in geçit ucunu çağırır:
   `hisar-koruma` (`pre_call` istek + `post_call` cevap; akışta `incremental_diff`, cümle cümle), `hisar-koruma-anlam`
   (`during_call`, girdi anlamı, asıl çağrıyla paralel) ve `hisar-koruma-yonlendir` (`pre_call`, Yönlendir eylemi:
   kurumun talimatı isteğin ilk sistem iletisinin sonuna; karar Redis'te metinsiz özetle).
2. **Profil:** asistanın profili, anlamsal anahtarı, girdi kipi (`judge` / `skip`) ve "Koruma kapalı" yalnızca
   harness'ın kasada imzaladığı `hisar-guard-token`'dan okunur; müşterinin gönderdiği başlık ya da geçersiz belirteç yok
   sayılır, kurum varsayılanı uygulanır. Takımsız (sistem anahtarı) çağrı denetlenmeden geçer.
3. **Motor:** belirlenimci kurallar önce (uygulanan engelde yargıca gidilmez), sonra LLM yargıç; yargıç kurumun
   takımında kısa ömürlü `guard-judge` anahtarıyla (litellm-admin'den), harcama kurumun. Kural başına
   `max(taban, profil)`; kurum sahibinin `guard_floors.protection_off` anahtarı açıkken geçitte hiçbir kural uygulanmaz.
4. **Sonuç:** engelde kurumun ret metni (`refusal` / `refusal_output`) `content_blocked` ile döner; araç argümanı
   maskelenmez, yalnızca ENGEL kuralları uygulanır (ek 3). Servis ya da yargıç erişilemezse açık-hata, "denetlenmedi"
   sayacı ve alarm (`GuardServiceUnreachable`, `GuardJudgeUnavailable`).
5. **Aynı motor** dış koruma API'sinde (`/v1/guard/check`, `/v1/moderations`) ve portaldaki Dene'de
   (`/internal/check`, sayılmaz).

### 6.9 Web araması (harness, ADR-107)
agent-service / runs-worker `web_search` aracı (asistanda açık ve kurumda `web_search_allowed` açıkken) → sorgu
guard-service `/internal/mask` ile kurumun kurallarıyla maskelenir (yapılamazsa arama yok, fail-closed) → kurum başına
kilitle `web_search_usage` ayırması (`web_searches_per_month`; sağlayıcı hata verse de sayılır) → httpx adaptörü
`search-egress` ağından mcp-egress'e → squid yalnızca `CONNECT api.search.brave.com:443` → Brave Search (anahtar
`BRAVE_API_KEY` yalnızca agent-service ve runs-worker kasa girdilerinde). Log, metrik, sayaç ve vekil kaydında sorgu ve
sonuç yok; sonuç önbelleğe alınmaz. Gömülü pencere, ses ve telefonda arama yok.

### 6.10 Sunum (docgen, ADR-108)
Şablon: Ayarlar › Sunum şablonları → portal-api (`/api/presentation-templates`, kayıt ve yetki) → docgen-service
`PUT /internal/templates/{id}` (izin listeli paket denetimi, .potx çevirisi, envanter; dosya `docgen` kovasında).
Üretim: model `create_presentation` aracına `Deck` yapısını verir (katalog yerleşimi ya da 12 sütunlu ızgara;
grafikler `ChartSpec`) → harness docgen-service `POST /internal/render` (servis belirteci + iş belirteci) → .pptx baytı
→ harness dosyayı `generated_files` yolundan teslim eder. Araç yalnızca kurulumda `PRESENTATIONS_ENABLED` ve kurumda
`presentations_allowed` açıkken verilir (ADR-108 GY eki); yapı ve metin loglanmaz.

---

## 7. Değişmezler (her akışta geçerli)

Kiracı süzgeci + RLS (servis başına kalıcı veritabanı kullanıcısı, parolası kasada döndürülür, yalnızca sürecin modül rolleri; `hisar_app`
girişsiz yetki şablonu) · sırlar kasada (OpenBao; `.env`'de uygulama sırrı yok), şifreleme kasada (transit) · model adı değil **rol** (`strong`, `embedding`, `judge`)
· müşteri anahtarı aşağıya geçer (harcama kiracıya) · içerik loglanmaz (DBOS'ta yalnızca kimlik) · yazma araçları
onaylı · göçsüz şema yok · kısıtlar yapılandırmadan (`limits.toml` → kurum değeri → panel) · yama yok.

**İki bilinçli istisna:**
- **Web araması sorgusu yurt dışına gider** (ADR-107 madde 1, §7.6 istisnası b): verinin binadan çıkmaması bu
  özellikte askıya alınır; kurum ayarı `web_search_allowed` varsayılan kapalı, yalnızca yetkili kişi açar, değişiklik
  denetim kaydına girer; sorgu önce kurumun kurallarıyla maskelenir; arama platform maliyetidir.
- **Koruma modeli rol adıyla değil model adıyla seçilir** (ADR-104 madde 5, §7.5'e tek istisna): operatör konsolundan,
  platform geneli, kayıtlı açık müşteri sohbet modelinden; her değişiklik `guard_model_changes`'e eklenir.

---

## 8. Portal ekranları → arka uç

| Ekran | Başlıca uçlar | Modül |
|---|---|---|
| Sohbet, Playground | `/api/conversations`, `/api/chat` (`/api/chat/stream`, `/api/chat/attachments`) → agent-service; kişinin düşünme seviyesi `/api/chat-preferences` (GDS); Playground model listesi `/api/playground/models` | conversations, harness |
| Projeler (üç sekme, proje sayfası ve sohbeti, hazır prompt'lar, Paylaş; KPA, PJY, PPY) | `/api/projects` (`/shared`, `/share-candidates`, `/{id}/prompts`, `/{id}/shares`), `/api/conversations?project_id=`, `/api/chat` → agent-service | conversations, harness |
| Asistanlar (sihirbaz, yaşam döngüsü, arşiv), Katalog, Skill'ler | `/api/assistants`, `/api/assistants/{id}/*` (sürüm, yayın, Dene `/chat`, avatar, erişim), `/api/catalog`, `/api/skills` | studio |
| Asistan › Değerlendirme | `/api/assistants/{id}/eval/*` (altın set, kayıt, koşu, öneri) | evaluation |
| Asistan › Gömme, kullanım; Panel | `/api/assistants/{id}/embed`, `/api/usage/*`, `/api/status`, `/api/activity` | views (çok modül) |
| Asistan belleği, Belleğim | `/api/memory`, `/api/assistants/{id}/memory` | harness |
| Koleksiyonlar | `/api/collections`, `/api/documents` | knowledge |
| Araçlar (tek liste, panelden ekleme, REST uçları, sağlık, Kurallar; ARC) | `/api/mcp/*` (REST: `/api/mcp/api/connections`, uçları `/{id}/operations`; denetim `/api/mcp/connections/{id}/check`) | connections |
| Görevler (liste, ayrıntı, geçmiş, bellek, tetik, kademe), ikinci onay | `/api/tasks/*`, `/api/actions/{id}/second-approval` | harness |
| Onay istekleri | `/api/change-requests` | platform |
| Analitik (Değer, Kullanıcılar, sağlık, koşular) | `/api/usage/*` (koşular `/api/usage/runs`) | views (çok modül) |
| Analitik › Sesli görüşmeler, Ses (Stüdyo, Kütüphane, Toplu, Sözlük, Doğrulama), ses rızası | `/api/voice/*` (görüşmeler `/api/voice/calls`, toplu `/api/voice/batches`, sesli görüşme bileti `/api/voice/agent/*`) | voice |
| Modeller (model ve hizmet sayfası, MH) | `/api/models`, `/api/playground/models` | inference, conversations |
| Koruma (Profiller, Taban, korumayı kapatma, Dene, Etkinlik, durum) | `/api/guardrails/*` (`/profiles`, `/floor`, `/protection`, `/check`, `/activity`, `/status`; Dene ve durum guard-service iç uçlarıyla) | guard |
| Koruma › İnternette arama | `/api/tenants/me/web-search` | harness |
| Ayarlar › Sunum şablonları, kurum sunum anahtarı | `/api/presentation-templates`, `/api/tenants/me/presentations` | docgen |
| Ayarlar › Genel asistan (yetenek anahtarları, bağlı koleksiyonlar, düşünme seviyesi), asistan ayarları, yayın kuralları, bekleme ifadeleri | `/api/tenants/me/general-assistant` (`/setup`: ilk kurulum), `/api/tenants/me/agent-settings`, `/api/tenants/me/publish-rules`, `/api/tenants/me/wait-phrases` | studio |
| Ayarlar › Sohbette resim, soru içgörüleri | `/api/tenants/me/image-input`, `/api/tenants/me/question-insights` | conversations |
| Ayarlar › Sandbox alan adları ve internet | `/api/tenants/me/sandbox-domains`, `/api/tenants/me/sandbox-internet` | sandbox |
| Ayarlar (Kurum, saat dilimi, Roller, Gruplar, Erişim geçmişi), Kullanıcılar, SSO, API anahtarları, giriş, kayıt | `/api/tenants/me`, `/api/tenants/me/timezone`, `/api/tenants/me/logo`, `/api/settings/*`, `/api/users`, `/api/tenants/me/sso`, `/api/api-keys`, `/api/auth`, `/api/signup` | platform |
| API anahtarları › Webhook'lar; üretilen dosya indirme | `/api/tenants/me/webhooks`, `/api/files/{id}` | harness |
| Pazaryeri (portal ekranı yok; `marketplace_enabled` kapalı) | `/api/marketplace/*` | marketplace |
| Gömülü pencere ve görev tetiği (`api.*`, çerezsiz) | `/v1/embed/sessions`, `/embed/v1/*` (views); görev olay tetiği `/v1/tasks/{kurum}` (harness) | views (çok modül), harness |
| Ops konsolu | ops-api `/api/ops/*` (kurumlar, başvurular, MCP / SSO onayları, kısıtlar, fiyat, Modeller, araçlar, asistan sağlığı; `/api/auth`), `/api/ops/templates`, `/api/ops/wait-phrases`, `/api/ops/voice/lexicon`, `/api/ops/guard` (koruma modeli kartı) | platform, inference, connections, studio (şablon, bekleme ifadesi), voice (merkezi sözlük), guard (koruma modeli) |

---

## 8b. Servis güvenliği (SG)

Ayrıntı `docs/planlar/SG.md`, `SG-F1.md`, `SG-F2.md`, `YT.md`; etkileşimli harita "Güvenlik" sekmesi.

- **Yapıldı (F0, F1 — tek sunucu):**
  - **Kasa:** OpenBao (static seal ile kendiliğinden açılır; denetim kaydı; yedek, kilit anahtarı emaneti, geri
    yükleme tatbikatı). Servis başına AppRole kimliği, `vault` ağına bağlı.
  - **Sırlar:** Uygulama sırları yalnızca kasada (`hisar/shared`, `make secret-rotate`), servis sırları servis
    başına yolda. İç belirteçler çağıran-çağrılan çifti başına, döndürmede eski değer bir süre geçerli
    (`make secret-rotate` → `make secret-retire`). Kasaya kendisi gitmeyen voice-agent ve watermark sırlarını kasa
    okuyucu yan konteynerden (`secrets-<servis>`, backend imajı) bellekteki birimde dosya olarak alır (DZ3 C8).
  - **Veritabanı:** Servis başına kalıcı kullanıcı `hisar_svc_*` (parolası kasada, 24 saatte bir döndürülür; SR),
    yalnızca sürecin modül rolleri (`hisar_m_*`, koddan türetilir). `hisar_app` girişsiz.
  - **Şifreleme:** Transit'te (anahtar uygulamaya girmez; webhook sırrı ve Redis'teki sohbet anahtarı dahil).
  - **LiteLLM ana anahtarı:** portal-api'de yok; `litellm-admin` geçidi var.
- **Yapıldı (F2 + YT0–YT1 — tek sunucu, sunucuya F1 ile birlikte):**
  - **Kurum başına realm:** her kurum kendi Keycloak realm'inde (`t-<kısa ad>`); giriş e-postadan kurumu bulur,
    SSO kurumun realm'inde. Sistem rolleri (sahip, yönetici, üye) sabit şablon.
  - **Kurum rolleri ve gruplar (YT2):** kurum kendi rolünü tanımlar (Keycloak bileşik rol `rol:k-*`), gruplar Keycloak
    realm gruplarında, gruba rol verilir; kurum SSO'sundaki grup Keycloak'ın IdP eşleyicisiyle kurum grubuna eşlenir.
    Uygulamada rol / grup tablosu yok: `users.groups` / `users.permissions` izdüşüm; yükseltme yasağı (K4) platform
    domain'inde tek yerde.
  - **Kaynak düzeyinde yetki (YT3):** ürün başına dört kademe `kullanır < görür < düzenler < siler` (asistan,
    koleksiyon; kurulu ajan, bağlantı ve seste yalnızca `kullanır`), boş liste herkese açık; modül izni erişimi
    genişletir, daraltmaz. Kural tek yerde (`hisar_core/resource_access.py`). Gruplar Keycloak alt grupları (yol
    belirteçte, `full.path`), etkin gruplar ataları kapsar; SSO öznitelik kuralı (kurallar VEYA, koşullar VE).
    Silme iki aşamalı: arşiv → etki ekranı → kalıcı silme (`siler` kademesi ya da modül silme izni, kurumda dört
    göz); doküman Silinenler'e düşer, DBOS süpürücüsü saklama süresi sonunda siler. harness kişinin kullanamadığı
    bağlantının araçlarını düşürür.
  - **İzin modeli:** `modül.kaynak.eylem` kataloğu (YT3'te `knowledge.collections.delete` eklendi), yönetme okumayı kapsar; uç düzeyi kapı (erişim haritası,
    kapalı varsayılan); kod ve arayüz rol adına değil izne bakar; etkin izinler `users.permissions` izdüşümünde.
    Hazır roller (RS): yedi kurum rolü her kurumda bir kez açılır (realm işareti `hisar.default_roles`), sonra kurumun.
    Erişim geçmişi (EG): etkin izin / grup farkı izdüşüm yazımında `audit_log`'a (`user.access_changed`), tek noktadan.
  - **Kurum belirteci:** portal oturumu kurum realm'inde standart belirteç değişimiyle `hisar-internal` hedef kitleli,
    5 dk'lık belirtece çevrilir (yenileme belirteci Redis'te kasayla şifreli). agent-service, rag-service ve
    voice-service portal kullanıcısının kişisini, gruplarını ve izinlerini anahtardan değil bu belirteçten okur.
    Sesli görüşme biletle taze belirteç alır; kullanıcısız işler (değerlendirme, toplu ses) `portal-job` anahtarıyla.
  - **Sandbox:** kasada imzalı iş belirteci (agent-service `sandbox-agent`, runs-worker `sandbox-runs`; RS256), HS256
    ortak sır kalktı.
  - **Ağ ayrımı:** varsayılan Compose ağı yok; bileşen başına iç ağ (`db`, `cache`, `objects`, `llm`, `app`, `iam`,
    `obs`, `metrics`); işçiler internete çıkamaz.
  - **Tatbikat:** `make drill-restart` (koşu sürerken işçi yeniden başlar, kasa yeniden başlar).
- **Yapıldı (KS, WA, SM, LHR — tek sunucu):**
  - **Koruma belirteci:** profil seçimi yalnızca harness'ın kasada imzaladığı `hisar-guard-token`'dan (agent-service
    `guard-agent`, runs-worker `guard-runs`); öneksiz ad, LiteLLM `x-` başlıklarını izleme üst verisine kopyaladığı
    için (ADR-104 ek 5). guard-service'in iç uçları çağıran başına servis belirteciyle ve çağıran listesiyle
    (`/internal/check` yalnız portal-api, `/internal/mask` ve `/internal/mask-batch` yalnız agent-service ve runs-worker).
  - **Yargıç anahtarı:** litellm-admin'de guard-service çağıranı yalnızca `purpose = guard-judge`, tek katalog müşteri
    modeli ve kısa ömürle korumadan çıkış alanlarını yazabilir; portal-api için reddedilir (ADR-104 md. 8).
  - **docgen-service çıkışsız:** yalnızca `vault`, `db`, `objects`, `docgen`, `metrics` ağları; yayınlanmış port, Traefik
    etiketi, çıkış ağı, LiteLLM, Redis ve Keycloak yok; güvenilmez şablon yalnızca burada açılır; bellek, CPU, süreç
    sayısı sınırlı (ADR-108 md. 1).
  - **Web araması çıkışı:** `search-egress` internal ağı (agent-service, runs-worker, mcp-egress); squid bu alt ağa iç
    adres reddinden sonra yalnızca `CONNECT api.search.brave.com:443` verir (ADR-107 md. 3).
  - **LiteLLM hata yolu:** hata iletisinde istem önizlemesi kapalı (`redact_messages_in_exceptions`, LHR).
- **Kalan:** F3 kimlik ve ağ (küme: servis hesabı / SPIFFE, mTLS,
  varsayılan ret; üçüncü taraf bileşenlerin sırları kasadan) · F4 banka kurulumları (müşterinin kasası).

### Dış erişim (`api.*` girişi, `infra/traefik/dynamic.yml`)

Dışarıya yalnızca aşağıdaki yollar açıktır; `api.*` altındaki geri kalan her şey `litellm-closed` kuralıyla düz metin
403 alır. **`/v1/completions` dışarıya kapalı** (LHR, ADR-104 ek 7): düz metin 403, JSON gövdesi ve yeni hata kodu yok;
yerine `/v1/chat/completions`. LiteLLM'den dışarı açık olan yalnızca `/v1/embeddings`, `/v1/models` ve
`/health/liveliness`'tır.

| Kural | Hedef | Yollar |
|---|---|---|
| `agent-public` | agent-service | `/v1/chat/completions`, `/v1/runs`, `/v1/runs/` (önek) |
| `agent-protocol-public` | agent-service | `/agent/threads`, `/agent/threads/` (önek) |
| `rag-public` | rag-service | `/v1/collections`, `/v1/documents`, `/v1/documents/` (önek), `/v1/search` |
| `portal-embed` | portal-api | `/v1/embed/sessions`, `/embed/v1/` (önek), `/v1/tasks/` (önek) |
| `litellm-public` | litellm | `/v1/embeddings`, `/v1/models`, `/health/liveliness` |
| `guard-public` | guard-service | `/v1/moderations`, `/v1/guard/` (önek) |
| `voice-public` | voice-service | `/v1/audio/transcriptions`, `/v1/audio/speech`, `/v1/audio/voices`, `/v1/audio/normalize`, `/v1/audio/detect`, `/v1/audio/batches`, `/v1/audio/batches/` (önek), `/v1/audio/calls/outcomes`, `/v1/audio/calls/{id}/outcome` (düzenli ifade, tek segment) |
| `litellm-closed` | — (`deny`) | geri kalan her şey, `/v1/completions` dahil |

guard-service'in geçit ucu (`/beta/litellm_basic_guardrail_api`) ve iç uçları (`/internal/*`, `/health`) dışarı açılmaz;
docgen-service'in hiçbir ucu Traefik'te değildir.

## 9. Son eklenenler

Yalnız mimariye dokunan işler (yeni süreç, modül, tablo, olay, dış uç, ağ / güvenlik katmanı, ana akış; TL kararı K1,
MHG); süreç, CI, test, ölçüm ve küçük ön yüz işleri girmez.

| Commit | Ne | Nereye dokundu |
|---|---|---|
| IKK (2026-12-29) | **Kurumun ilk kurulumu** (ADR-037 eki): genel asistanın adı, simgesi ve kurulum durumu (`tenant_general_assistant`, göç 0138), kurum logosu (`tenant_logos`, göç 0139); kurulum bir ekran akışıdır, yetki sınırı değildir; ad modele gitmez | studio, platform, portal-api, portal |
| DKD, KGD (2026-12-28) | **Kod ağı ve salt okuma hesabı daraldı** (ADR-010, 044, 049, 053 ekleri): önizleme ve değerlendirmede kod internete çıkmaz; açık kipte engel listesi kesilmez; asistana yazılmış araç kuralı taslak denenirken de uygulanır; `hisar_ro` on içerik tablosunu ve sohbet başlığını okuyamaz, yeni tablo ona kapalı doğar (göç 0136); değerlendirme başlatma kurum başına kilitle sıraya girer | harness, sandbox, conversations, evaluation, veritabanı rolleri |
| IAK (2026-12-28) | **İki ayarı yan yana karşılaştırma** (ADR-024 eki 2): taban ve taslak kolu aynı işte dönüşümlü koşar, `eval_runs.base_for_run_id` iki satırı bağlar (göç 0135); soru başına eşleştirmeyle karar, yayına yazmaz | evaluation, portal |
| CY, CY2 (2026-12-26) | **Aynı işlem iki kez yapılmaz, sonucu izlenir** (ADR-046 eki): `mcp_pending_actions.started_at` (göç 0133) ve `outcome` (göç 0134); çöken ve kurtarılan koşu başlamış yazmayı yinelemez, cevapsız kalan yazma "yapılmış olabilir" diye söylenir, otomatik geri alma yok; onay yalnız kendi kartına; görev tetiği, görüşme bitişi ve portal formları sabit kimlikle tekil; ikinci kişinin onayından sonra görev `harness.resume_task` işiyle sürer | harness, connections, platform, voice, api-bridge, voice-agent, portal |
| ARC (2026-12-26) | **Araçlar sayfası** (ADR-040 ve ADR-051 ekleri): MCP ve REST tek listede; REST uçları kayıttan sonra yönetilir, anlamı değişen uç kapanır ve yeni ad alır (`api_connections.retired_names`); bağlantı ve uç sağlığı (göç 0132, ham yanıt saklanmaz); asistanda yazma izni sistem başına (`mcp_write_connections`, tek kaynak `studio.contract.write_connections`) | connections, studio, harness, platform (eşikler), portal |
| GNS (2026-12-25) | **Planlayıcı bulunanı görür** (docs/07 › Planla-yürüt): kendiliğinden plana geçen koşuda planlayan adım araç sonuçlarını okur ve "plan gerekmez" diyebilir; soru metnini sonuçları görmeyen planlayıcı yazar; onaysız yazabilen koşuda sonuçlar görünmez | harness |
| GDS (2026-12-24) | **Kişi genel sohbette düşünme seviyesini seçer** (ADR-026 eki): `/api/chat-preferences`; seçim bellek deposunda (`store`) ayrı alan, yeni tablo yok; boşsa ya da model o seviyeyi bırakırsa kurumun seçimi | harness, portal-api, portal, infra (Traefik) |
| PPY (2026-12-23) | **Proje paylaşımı ve hazır prompt'lar** (ADR-110 Ek 1; ANAYASA §2 ve §7.18): `project_prompts` (göç 0130) ve `project_shares` (göç 0131, bakım penceresi) tabloları, RLS + FORCE; tek yetki kuralı (sahip / düzenleyen / görüntüleyen), tüm kuruma açma `conversations.projects.share_org` izniyle ve yalnız görüntüleme; `projects.version` ve `project_prompts.version` çakışma kilidi; `conversations.project_id` bağı `(tenant_id, project_id)` SET NULL (paylaşım ya da proje kalkınca başkasının sohbeti kalır); talimat 20.000 karakter, guard 6.000 / 1.300 pencerelerle yargılar (`JudgeScope`); koşu bağlamı `hisar_project = {instructions, shared}`: `shared` ise istem başlığı değişir, kullanıcı belleği kapanır; yetki her iletide yeniden okunur; kısıtlar `project_prompts_max`, `project_shares_max` (0 = kapalı), `project_share_search_per_minute`; grup silme `GroupReferences` ile | conversations, guard, harness, platform (kişi araması, izin, kısıtlar), portal-api, guard-service, agent-service, portal, infra (limits.toml, maintenance-required), evals/projects |
| GSS (2026-12-22) | **Genel sohbetin sesi**: görüşme baştan sona tek sesle (varsayılan Duru); kurum sesini seçer ve dinler (`tenant_general_assistant.voice`, göç 0129; önizleme ucu, kişi başı saatlik sınır); seçili ses kullanılamazsa Duru | studio, voice, portal-api, portal, infra (limits.toml) |
| GSA (2026-12-21) | **Genel sohbet ekranı** (ADR-037 GY eki): yeni düzen ve geçmiş paneli, "+" menüsü, yazdırma; genel sohbette sesli görüşme kurum anahtarı `tenant_general_assistant.voice_call` (göç 0127, varsayılan kapalı; ses bileti genel hedefle); uzun ileti kısıtı `chat_message_max_chars` (portal sohbeti, önerilen 60.000; gömülü pencere 4.000 sabit) | studio (genel asistan ayarı), voice (bilet), conversations, portal-api, portal, infra (limits.toml) |
| KPA-1 (2026-12-21) | **Kişisel proje alanı** (ADR-110; ANAYASA §2 conversations satırı): `projects` tablosu (göç 0128; RLS + FORCE, `hisar_ro` REVOKE, sahip bileşik FK `(tenant_id, user_id, id)` CASCADE, `conversations.project_id` yalnız genel hedefte), portal `/api/projects` uçları (Traefik izin listesi), kısıtlar `projects_per_user` (0 = kapalı) ve `project_instructions_chars`; talimat kayıtta conversations → guard sözleşmesiyle denetlenir (işlem dışında, kişi başı danışma kilidi 110001); genel sohbette `hisar_project` koşu bağlamı (yalnız portal sohbet anahtarı + portal kanalı + genel hedef), istemde genel sohbet talimatından sonra, kurum talimatından önce; ön yüzde Projeler paneli ve proje sayfası | conversations, guard (sözleşme), harness, platform (kısıtlar), portal-api, portal, infra (limits.toml, Traefik) |
| GR (2026-12-20) | **Sohbette resim girdisi** (ADR-026 ve ADR-038 ekleri): portal sohbeti, Dene ve `/v1/chat/completions` (düz model ve asistan yolu) PNG / JPEG / WebP alır; kurum anahtarı `image_input_allowed` (arızada kapalı), model `vision` bayrağı katalogdan; temizleme (`hisar_core.images`, WebP, meta veri yok, eşzamanlı sınır); bayt yalnız ana model çağrısında (`ImageLayer`, kök koşu), checkpoint ve `runs.input`'ta `[resim n]`; geçitte resim kuralı (`image_gate`); `conversations` kovası, `portal-images` / `agent-images` kullanıcıları, `conversations-sweep`; göç 0126 (`image_key`); saatlik süpürücü; vLLM `--limit-mm-per-prompt`, `--allowed-media-domains`; düz model yolunda vLLM uzantı alanları 422 | conversations, harness, guard, inference, platform (kurum anahtarı), portal-api, agent-service, ingest-worker, portal, infra (objectstore, kasa, compose.gpu, Traefik) |
| LHR (2026-12-20) | **`/v1/completions` dışarıya kapalı** (ADR-104 ek 7; ADR-099 madde 6 istisnası, TL): `litellm-public` yalnızca `/v1/embeddings`, `/v1/models`, `/health/liveliness`, geri kalanı `litellm-closed`'un düz metin 403'ü; LiteLLM hata iletisinde istem önizlemesi kapalı (`redact_messages_in_exceptions`); docs/03 dış sözleşme duyurusu | Traefik (`dynamic.yml`), LiteLLM yapılandırması, docs/03 |
| RE (2026-12-20) | **Düşünme seviyesi** (ADR-026 RE eki): model kataloğunda `reasoning` yeteneği ve `GET /models` alanı, asistan tanımında, ses kanalında ve genel sohbet ayarında seviye (göç 0125 `tenant_general_assistant.reasoning_effort`), çağrı türü kuralları; inference sözleşmesi pakete bölündü (davranışsız) | inference, studio, harness, portal-api, portal (sihirbaz "Düşünme", Ayarlar › Genel asistan), `models.toml` |
| GY aşama 1–3 (2026-12-19) | **Genel sohbet yetenekleri** (ADR-037 GY eki ve ADR-038, 042, 053, 084 ekleri): kod, ham dosya, belge araması, bellek, web, planlama, grafik, sunum; her biri kurum anahtarı (göç 0122 genel sohbet anahtarları ve `general_assistant_collections`, 0123 `plan_mode_allowed`, 0124 grafik ve sunum); kurum sunum anahtarı `presentations_allowed` ve `PUT /api/tenants/me/presentations` (ADR-108 GY eki); genel asistan yetenek paneli | studio, conversations, harness, docgen (kurum kapısı araç kurulumunda), portal-api, portal, Traefik izin listesi |
| PYV (2026-12-19) | **Plan modu varsayılanı** (ADR-109 Ek 1): yeni asistanda ve modu yazmayan şablonda `off`, genel asistan `when_needed`; kayıtlı asistanlar değişmez, göç yok | portal (sihirbaz, şablon kartı), ADR-109 |
| SM (2026-12-19) | **Sunum motoru** (ADR-108): `docgen` modülü ve `docgen-service` (yalnız iç uçlar, çıkış ağı yok, kendi DB kullanıcısı ve `docgen` kovası, `docgen` ağı), göç 0121 `presentation_templates`, şablon paketi denetimi ve .potx çevirisi, python-pptx çizici ve HTML önizleme, harness aracı `create_presentation` (alt görevde `code` kapsamıyla), sohbet grafik bloğu `hisar-chart` (Recharts) ve ortak `ChartSpec`, `presentation` / `chart` skill'leri, Ayarlar › Sunum şablonları, sihirbazda "Sunum hazırla" | docgen (yeni), harness, platform (süreç rolü, servis belirteçleri), portal-api, agent-service, runs-worker, portal, infra (compose, kasa, objectstore, alarmlar), `hisar_core.images` |
| PY adım 3 (2026-12-18) | **Planla-yürüt çekirdeği** (PY; docs/07 › Planla-yürüt): plan modu (`off` / `when_needed` / `always`, ses kanalında yok), plan aracı `write_todos` → planlayıcı (`strong`) → iç içe LangGraph `StateGraph` (planla → onay → adım → gözden geçir; kökün checkpointer'ı ad alanıyla, yeni tablo yok), her adım alt görev (`SubTaskRunner`, `narrowed`), tek sunucu doğrulayıcısı (iş akışı ve zorunlu adım), netleştirme (kodun ürettiği soru iletisi), ara katman kancası (`always`, zorunlu satır, yükseltme), plan bütçesi (dört kurum kısıtı, `max_run_s` + plan süresi), plan onayı (K1) plan yürütücüsünde; `TodoListMiddleware` kalktı; genel asistan `when_needed` | harness (domain `plan.py`, `clarify.py`; services `plan_tool.py`, `plan_graph.py`, `planner.py`, `write_gate.await_card`) |
| WA (2026-12-17) | **Web araması** (ADR-107): yerleşik araç `web_search` (asistan başına, varsayılan kapalı), kurum bayrağı `web_search_allowed` ve aylık sınır `web_searches_per_month`, kurulum bayrağı `WEB_SEARCH_ENABLED`; sorgu guard-service `/internal/mask` ile maskelenir (fail-closed); sayaç `web_search_usage` (göç 0120); `search-egress` ağı → mcp-egress (squid yalnızca `api.search.brave.com:443`); kasada `BRAVE_API_KEY`; Koruma › İnternette arama, sihirbazda "İnternette ara"; değerlendirme seti | harness, guard-service (iç uç), portal-api (`/api/tenants/me/web-search`), agent-service, runs-worker, infra (compose ağı, mcp-egress, kasa), portal, evals |
| TEL (2026-12-15) | **Telefon denemesi** (ADR-106 ve eki): Asterisk santrali (`telephony` profili, TLS + SRTP, izin listesi), dahili numara → kurum ve yayındaki asistan (`voice_phone_numbers`, göç 0117–0119, sahip fonksiyonları), ops-api `voice-phone assign / list / disable`, kişisiz `voice-phone` anahtarı (`CallKeys.phone_key`; harness'ta bağlı asistan, kanal her zaman VOICE, grupsuz), telefon bileti iç ucu `POST /voice/agent/phone-sessions` (yalnızca servis belirteci), voice-agent `/voice-agent/sip` + Asterisk serileştiricisi, `voice_calls.channel` | voice, platform, studio, harness, portal-api, ops-api, voice-agent, infra (asterisk, compose, güvenlik duvarı, kasa) |
| KSD / KSD2 / KYR (2026-12-10) | **Koruma düzeltmeleri ve yönlendirme** (ADR-104 ek 4–6): imzalı belirteçte girdi kipi (`judge` / `skip`; yargıç kullanıcının mesajını görür), belirteç başlığı `hisar-guard-token` (Langfuse izine kopyalanmasın), Yönlendir eylemi (üçüncü genel koruyucu `hisar-koruma-yonlendir`, `structured_messages`, karar Redis'te), profil başına iki ret metni, korumayı kapatma (asistanda `guard_enabled`, kurumda `guard_floors.protection_off`, göç 0116, `PUT /api/guardrails/protection`); saat notu kalktı, yerine harness aracı `current_time` (KSD2) | guard, guard-service, harness, studio, voice-agent (kurumun ret metni), LiteLLM yapılandırması, portal (Koruma, sihirbaz, gömülü pencere), docs/03, docs/05 |
| KS (2026-12-09) | **Koruma Servisi** (ADR-104): `guard` modülü ve `guard-service`, göç 0115 (guard tabloları; `tenant_guardrails` → varsayılan profil), LiteLLM Generic Guardrail API ile iki genel koruyucu (`hisar-koruma`, `hisar-koruma-anlam`; kurum başına koruyucu ve uzlaştırıcı silindi), tek kural motoru + LLM yargıç (kurumun `guard-judge` anahtarı, litellm-admin kuralı), dış koruma API'si `/v1/guard/check` ve `/v1/moderations` (Traefik `guard-public`), Koruma sayfası, ops koruma modeli (`/ops/guard`), harness koruma belirteci, saklama maskesi guard'dan; araç argümanı maskelenmez (ek 3) | guard (yeni), platform (eski koruma yolu kalktı), studio, harness, inference, voice-worker, portal-api, ops-api, litellm-admin, LiteLLM yapılandırması, Traefik, infra (compose, kasa, Redis ACL, alarmlar), portal |
| Q4 / VS / B1M (2026-12-07/08) | **Model katmanı**: ana model Qwen4-35B-A3B-FP8 (`strong` / `medium` / `judge`), Qwen 3.8 ve koruma modeli beklemede (Q4, ADR-026 eki); GPU model konteynerleri yetkisiz ve yalıtık (`cap_drop: ALL`, `no-new-privileges`, `hisar-models` köprüsü, güvenlik duvarında bu ağdan dışarı yeni bağlantı DROP, IPv6 kapalı; VS); Qwen4 bağlamı 1.048.576 token (B1M) | `infra/models.toml`, GPU compose üreteci, GPU güvenlik duvarı |
| MY (2026-12-06) | **Model yaşam döngüsü** (ADR-026 eki): katalogda `active` / `standby` / `retired`, yalnızca açık modellerden üretim; dış API'de `model_retired` (410) ve `model_disabled` (503); ops-api `GET /ops/models` ve Ops › Modeller; `infra/gpu/model_states.py` | inference, harness (düz model adı), ops-api, ops konsolu, infra/gpu, docs/03 |
| GS Faz 2 (2026-11-28) | **Görüşme sonucu portal yüzeyi** (ADR-100): sihirbazda sonuç şeması düzenleyicisi (ses kartının altında; zod kuralları sunucuyla aynı, kurumda analiz kapalıysa uyarı), görüşme detayında sonuç bölümü, listede CSV düğmesi ve `/api/voice/calls/outcomes.csv`; voice `ports.py` → `ports/` paketi (core, calls; davranışsız); ölçüm `evals/voice_outcome` (gerçek yol, `make eval-voice-outcome`, sunucuda); `catalog/satisfaction-survey.yaml` memnuniyet anketi şablonu (doğrulanmamış) | voice (sözleşme `StoredOutcome` / `ExportedOutcome`, adaptör, domain CSV), portal-api, ön yüz (assistants, analytics), evals, katalog, kısıtlar (`voice_call_analysis` portala) |
| GS Faz 1 (2026-11-27) | **Görüşme sonucu şeması** (ADR-100): asistan tanımında seçimli `outcome` şeması (yayın sürümünde), bilet → voice-agent → kayıt, analizle aynı çağrıda çıkarma + kodda doğrulama + kurum maskesi, `voice_call_outcomes` (JSONB, göç 0114), voice → harness olayı ve içeriksiz webhook (göç 0113, tekil kayıt), dış okuma `/v1/audio/calls/*` (yalnızca kurum anahtarı), Traefik iki yol, bilet görünümü (`views/voice_ticket_service.py`) | studio, platform (koruma ayarı okuma), voice, voice-agent, harness, portal-api, Traefik, kısıtlar |
| KV adım 4 (2026-11-26) | **Konuşmacı doğrulama** (ADR-089 ek 6): VAD Pipecat'in `VADProcessor`'ına taşındı; açıksa `SpeakerGate` VAD'dan sonra, STT'den önce kullanıcının oturum içi ses izine benzemeyen parçayı düşürür (yazıya dökülmez, botu kesmez). 3D-Speaker CAM++ + sherpa-onnx, ses izi yalnızca oturum belleğinde; kurum kısıtları `voice_speaker_*` biletle | voice-agent (speaker.py, session.py, Dockerfile), portal-api bileti, hisar_core kısıtları, ops konsolu |
| BK adım 3 (2026-11-25) | **Ortak bileşim paketi `apps/shared`** (ADR-069 ek 1): ops-api artık portal-api paketini içe aktarmıyor (süreçler arası içe aktarma 25 → 0); ayar sınıfı, kiracı işlemi, olaylar, katalog, uzlaştırıcılar, ortak şemalar ve sağlık görünümü ortak pakette; `current_session` portalın platform bağlamasında | backend `apps/shared`, `apps/portal_api`, `apps/ops_api`, mimari tabanları |
| DZ3 C8–C9 (2026-11-23) | **Sırlar kasaya, sabit sürümler, CI güvenlik taraması**: voice-agent / watermark sırları kasa okuyucu yan konteynerden (tmpfs, `<ALAN>_FILE`); voxcpm özetli kilit, dcgm `etiket@özet`, tek Python özeti, doğrudan import edilen geçişli paketler açık bağımlılık; CI'da pip-audit (üç kilit, istisna dosyası) ve npm audit, gecelik Trivy | hisar_core (vault_files), infra (compose, services.toml, gpu/voxcpm, security), .github/workflows |
| DZ2 (2026-11-23) | **Koruma testleri ve kod standardı** (ADR-094): domain / services açık listesi, `apps/` alt katmanları, süreç listesi `apps/*/main.py`'den; ruff kod standardı kuralları (kapsam `evals/`, `infra/`), backend S2–S12, pyright (`tools/pyright/`, tek kapı `test_type_checking.py`), ön yüz katman ve S1–S17 kuralları; taban listeleri tam eşitlikle, izin listeleri ADR-094 eklerinde | backend `tests/` (mimari, kod standardı, tür), `pyproject.toml`, `tools/pyright`, CI, ön yüz `architecture.test.ts` / `code-standard.test.ts` / `src/baselines/`, ANAYASA §4 / §4.2 / §15 |
| EG (2026-11-22) | **Erişim geçmişi**: izdüşüm yazımında etkin izin / grup farkı `user.access_changed` (rol / grup işlemleri, giriş, SSO, eşitleme); Ayarlar › Erişim geçmişi, kişinin Geçmiş sekmesi | platform (access_history, record_access, PgAuditLog.history, ports/audit), portal `/settings/access-history`, ön yüz `lib/access-history`, traefik |
| SR (2026-11-22) | **Veritabanı kimliği sabit rol** (ADR-091 eki): servis başına kalıcı `hisar_svc_*`, kasa parolayı döndürür (24 sa); geçici kullanıcının saatlik silinmesi ve `permission denied for schema dbos` döngüsü kalktı | platform (hisar_core), infra |
| RS (2026-11-21) | **Hazır roller**: yedi kurum rolü her kurumda bir kez (onay, `kc-sync-realms`), realm işaretiyle; kurum değiştirir / siler | platform (default_roles, KeycloakRealms.seed_roles, provisioning, realms-sync) |
| YT3 (2026-11-21) | **Kaynak düzeyinde yetki** (YT3 planı): dört kademe (asistan, koleksiyon), kullanır grubu (kurulu ajan, bağlantı, ses), grup ağacı, SSO öznitelik kuralı, vitrin şeması, iki aşamalı silme (arşiv, etki, Silinenler, süpürücü, dört göz `resource_delete`), harness araç süzgeci, göç 0104–0105 | hisar_core (resource_access), platform (gruplar, SSO), studio, knowledge, connections, marketplace, voice, harness, portal uçları, ön yüz (`features/access`, Erişim paneli) |
| YT2 (2026-11-20) | **Kurum rolleri, gruplar, gruba rol, SSO grup eşlemesi** (ADR-092): Keycloak tek kaynak (bileşik rol, realm grubu, IdP eşleyicisi), Ayarlar › Roller / Gruplar, kişinin Erişim sekmesi ("neden yetkili"), `kc-sync-realms` taşımaları | platform (RolesService, GroupsService, Keycloak adaptörleri), portal uçları `/settings/*`, ön yüz `features/access`, Keycloak şablonu |
| SG F2 (2026-11-19) | **Kurum belirteci ve tek sunucuda sertleştirme** (ADR-092): kurum realm'inde belirteç değişimi, agent / rag / voice kimliği belirteçten, ses biletle taze belirteç, sandbox kasada imzalı iş belirteci, ağ ayrımı (bileşen başına iç ağ), kesintisiz belirteç döndürme, yeniden başlatma tatbikatı (checkpoint havuzu kasa kimliğiyle) | hisar_core (org_token, job_token), platform (OrgTokens, oturum), harness, knowledge, voice, sandbox, voice-agent, compose ağları, kasa |
| YT0–YT1 (2026-11-17/19) | **Kurum içi yetkilendirme** (ADR-092): izin kataloğu ve uç kapısı, kurum başına realm, rolün kaynağı Keycloak (`users.role` / `users.permissions` izdüşüm), esnek izin (yeni rol kod istemez), arayüz izinle karar verir | platform, bütün portal uçları, ön yüz, Keycloak şablonu, ops CLI (`kc-*`) |
| SG F1 (2026-11-17) | **Kasa ve servis kimliği** (ADR-091): OpenBao, AppRole, sırlar kasada (`.env`'de uygulama sırrı yok), çift başına iç belirteç, geçici veritabanı kullanıcıları ve modül rolleri (`hisar_app` girişsiz), transit şifreleme (`make crypto-rewrap`), `litellm-admin` geçidi (portal-api'de ana anahtar yok), operatör komutları ops-api kapsayıcısında | hisar_core (vault, crypto, db), bütün uygulama servisleri, compose, Makefile, postgres rolleri |
| SG F0 (2026-11-16) | rag-service kurumu çağıranın anahtarından, sandbox imzalı kurum bildirimi, filigran ve vLLM anahtarlı, ops IP izni WAF arkasında | knowledge, sandbox, voice, Traefik, GPU compose |
| Bekleme deneyimi (2026-11-16) | Bekleme ifadeleri kataloğu (studio, göç 0096; merkezi + kurum), harness `step_started` olayı (yazı modu durum satırı, seste ara cümle), voice-agent ara cümle / uzun bekleme / sessizlikte sorma ve veda; bekleme kırılımı (göç 0095), hedef 2,5 sn | studio, harness, conversations, voice-agent, portal, ops konsolu |
| Merkezi sözlük konsolda (2026-11-15) | Merkezi sözlük operatör konsolunda (ADR-088 ek): `voice_central_lexicon` (göç 0094, 308 kayıt taşındı), ops-api `/ops/voice/lexicon`, Ses › Merkezi sözlük; seslendirmede 60 sn önbellek | voice, ops-api, ops konsolu |
| Merkezi sözlük (2026-11-15) | **Merkezi telaffuz sözlüğü** (ADR-088 ek): `catalog/voices/lexicon/*.yaml`, bütün kurumlarda geçerli; kurum kaydı ezer, kuruma kopyalanmaz / gösterilmez; kök kaydı, cümle sonu noktası | voice (normalize, yükleyici), katalog |
| SES S6b (2026-11-10) | **Sesli görüşme analitiği** (ADR-089 ek 3): görüşme metni her görüşmede (denetim izi, `voice_call_turns`, göç 0092), konuşma ölçüleri (Pipecat gözlemcileri), voice-worker `voice.call` kuyruğunda görüşme analizi (özet, duygu, konu, kalite kontrol listesi), saklama işi, Analitik › Sesli görüşmeler (`/api/voice/calls*`), ops "Ses" kısıt grubu | voice, voice-agent, voice-worker, studio (kontrol listesi), portal-api, ön yüz, platform (kısıt kataloğu) |
| SES sesli sohbet (2026-11-10) | Playground ve Sohbet'te sesli konuşma (ses kanalı açık asistan), konuşma küresi (ses seviyesi), ortak `components/shared/voice-call`; harness `current_question` (art arda kullanıcı iletileri tek soru) | portal (ön yüz), harness |
| SES S6 (2026-11-09) | **Ses ajanı** (ADR-089 + ekleri): asistanda ses kanalı, harness `voice` kanalı, `voice-agent` ayrı servis (Pipecat protobuf<7 çakışması), görüşme bileti, `voice_calls`, "Sesli dene" (client-js + kendi taşıyıcımız) | studio, harness, voice, platform (`CallKeys.fresh_key`), portal-api, Traefik `/voice-agent/ws`, Redis (`voiceagent`) |
| SES S5 (2026-11-09) | **Toplu transkripsiyon ve analiz** (ADR-088 eki): `voice-worker`, `voice_batches` / `voice_batch_items`, `/v1/audio/batches`, Ses › Toplu, inference `ChatGateway` | voice, inference, platform (`CallKeys.batch_key`), portal-api, Traefik, objectstore (`voice-worker`) |
| SES hazır sesler (2026-11-09) | Katalog sesine örnek kayıt ve tını; ilk kullanımda modelin ses kayıt defterine | voice |
| SES S4b (2026-11-09) | **Ses filigranı** (ADR-088 eki): AudioSeal servisi, `voice_syntheses`, `/v1/audio/detect`, Ses › Doğrulama, kullanım geçmişi | voice, watermark (yeni CPU konteyneri), portal-api, ingest-worker (saklama), Traefik |
| SES S4a (2026-11-08) | **Kurum sesleri** (klon): rıza sayfası, dört göz, geri çekme; vLLM-Omni ses kayıt defteri | voice, inference (`SpeakerRegistry`), portal-api, objectstore (`voice` kovası) |
| SES S1 (2026-11-07) | **Ses hizmeti** (ADR-088): `voice` modülü, `voice-service`, Whisper turbo + VoxCPM2 | inference (ses rolleri, AudioGateway), voice, Traefik `/v1/audio/*`, GPU (0,92 pay) |
| `5c7b1b83` KK | Kişi başına kullanım ve aylık bütçe | harness (koşu kaydında kişi, bütçe denetimi), portal-api views, Analitik |
| `fb6d1cf8` KK-B | Asistan işlemine dört göz (`second` kuralı) | connections (kural), harness (WriteGate, görev sürmesi), platform (değişiklik isteği) |
| `5da4f4cc` KK-C | Değer raporu | views (`/usage/value`), studio (`value_minutes`), Analitik |
| `49caccea` | Playground son seçimden açılır | portal |
| `83a066dc` | Görev koşusu Playground görünümüyle, liste rozeti, "Görev geçmişi" | harness (transcript kaynakları, son durum), portal |
| `ec2d3da8` | Bildirim zili + tarayıcı bildirimi | portal |
| `0e0f08bb` | **Tek ajan kurulumu** (`build_runner`); görevdeki `context_too_long` düzeldi | agent-service bileşimi |
| `70660648` | **Görev yalnızca tetikler** (ADR-086); görevde kod çalıştırma | harness politika |
| `a773431b` | Görev belleği asistanın belleğinde | harness (`long_memory`), sihirbaz |
| `e8bd0e1c` | Hata serisi "Başlat"la sıfırlanır; görev sağlığı alanları | harness (tetik, depo) |
| `15f3abb6` | Görev sağlığı uyarıları, "yeniden dene", zilde "Görev durdu" | portal |

---

## 10. İlişki listesi (görselleştirme aracına aktarmak için)

Biçim: `kaynak -> hedef | taşıma | amaç`. Modül bağları (`sözleşme`) koddan ölçülen tam kümedir (§5 ölçüsü); olaylar
(`outbox olayı`) bütün abonelik listelerindendir.

```
tarayici -> waf | HTTPS | dış giriş
waf -> traefik | HTTPS | TLS, yönlendirme
traefik -> portal | HTTP | SPA (PORTAL_HOST)
traefik -> portal-api | HTTP | /api izin listesi (PORTAL_HOST)
traefik -> portal-api | HTTP | portal-embed: /v1/embed/sessions, /embed/v1/, /v1/tasks/ (API_HOST)
traefik -> ops-api | HTTP | /api (OPS_HOST)
traefik -> agent-service | HTTP | /v1/chat/completions, /v1/runs, /agent/threads (API_HOST)
traefik -> rag-service | HTTP | genel RAG API (API_HOST)
traefik -> voice-service | HTTP | genel ses API'si /v1/audio/* (API_HOST); görüşme sonucu yalnızca iki yol
traefik -> litellm | HTTP | yalnızca /v1/embeddings, /v1/models, /health/liveliness (API_HOST); /v1/completions kapalı (düz 403, LHR)
traefik -> guard-service | HTTP | dış koruma API'si /v1/moderations, /v1/guard/ (API_HOST)
traefik -> keycloak | HTTP | OIDC giriş (KC_HOST)
portal -> portal-api | HTTP | bütün portal uçları
portal -> keycloak | OIDC | giriş
ops-portal -> ops-api | HTTP | operatör uçları
portal-api -> postgres | SQL (RLS) | platform, studio, conversations, evaluation, guard, docgen, connections, knowledge tabloları
portal-api -> agent-service | HTTP | sohbet akışı, önizleme, değerlendirme koşusu
portal-api -> litellm-admin | HTTP (yönetim, kendi belirteci) | kurum takımı, anahtar basımı, bütçe, tpm, model uzlaştırma, MCP kaydı
portal-api -> rag-service | HTTP | koleksiyonda arama
portal-api -> api-bridge | HTTP | REST belgesi okuma, uç deneme, sağlık denetimi (ARC)
portal-api -> guard-service | HTTP (iç ağ, servis belirteci) | Koruma › Dene /internal/check (sayılmaz), durum /internal/status
portal-api -> docgen-service | HTTP (docgen ağı, servis + iş belirteci) | şablon ve logo işleme, nesne silme
litellm-admin -> litellm | HTTP (ana anahtar) | kural denetiminden geçen yönetim istekleri
uygulama-süreçleri -> openbao | HTTP (AppRole, vault ağı) | servis sırrı, veritabanı parolası (sabit rol), transit şifreleme
openbao -> postgres | SQL (hisar_vault, vaultdb ağı) | süreç kullanıcısının parolasını döndür
portal-api -> redis | Redis (ACL) | oturum, hız sınırı
portal-api -> objectstore | S3 | yükleme, ekler, dosyalar; sohbet resmi yazma / silme (`portal-images`, yalnız `conversations/images/*`, okuma yok; GR)
portal-api -> dbos | Postgres | iş kuyruklama (outbox), görev zamanlayıcı
ops-api -> postgres | SQL | kurum dizini, kısıtlar, fiyat, şablon, koruma modeli
ops-api -> litellm | HTTP (yönetim) | takım sınırları, model
ops-api -> guard-service | HTTP (iç ağ, servis belirteci) | koruma modeli kartının durumu /internal/status
agent-service -> postgres | SQL (RLS) | runs, checkpoint, onaylar, store, web_search_usage
agent-service -> litellm | HTTP | model çağrısı (müşteri anahtarı, hisar-guard-token), gömme, MCP araçları
agent-service -> rag-service | HTTP | belge araması
agent-service -> sandbox-service | HTTP | kod / tarayıcı oturumu
agent-service -> guard-service | HTTP (iç ağ, servis belirteci) | web araması sorgu maskesi /internal/mask
agent-service -> docgen-service | HTTP (docgen ağı, servis + iş belirteci) | sunum çizimi /internal/render, önizleme
agent-service -> mcp-egress | HTTP CONNECT (search-egress ağı) | web araması: yalnızca api.search.brave.com:443
agent-service -> redis | Redis | eşzamanlılık kapısı
agent-service -> objectstore | S3 | üretilen dosyalar; sohbet resmi okuma (`agent-images`, yalnız `GetObject images/*`; GR)
runs-worker -> agent-service kodu | süreç içi | build_runner (aynı kurulum)
runs-worker -> litellm | HTTP | arka plan koşusunun modeli
runs-worker -> postgres | SQL | DBOS kuyruğu, koşu kaydı
runs-worker -> rag-service | HTTP | belge araması
runs-worker -> sandbox-service | HTTP | kod / tarayıcı oturumu (sandbox-runs iş belirteci)
runs-worker -> guard-service | HTTP (iç ağ, servis belirteci) | web araması sorgu maskesi /internal/mask
runs-worker -> docgen-service | HTTP (docgen ağı, servis + iş belirteci) | sunum çizimi /internal/render
runs-worker -> mcp-egress | HTTP CONNECT (search-egress ağı) | web araması: yalnızca api.search.brave.com:443
mcp-egress -> brave-search | HTTPS | api.search.brave.com:443 (yurt dışı; kurum açar, ADR-107)
webhook-worker -> webhook-egress | HTTP | kurumun webhook'u
ingest-worker -> objectstore | S3 | ham doküman; sohbet resmi listeleme / silme (`conversations-sweep`, okuma ve yazma yok; GR)
ingest-worker -> litellm | HTTP | gömme
ingest-worker -> postgres | SQL | chunks + pgvector
rag-service -> postgres | SQL | hibrit arama
rag-service -> litellm | HTTP | sorgu gömmesi, reranker
voice-service -> litellm | HTTP | ses: transkripsiyon (stt), seslendirme (tts), kurum anahtarıyla
voice-service -> postgres | SQL | kurum kısıtları (platform sözleşmesi), kurum sesleri, seslendirme kaydı
voice-service -> watermark | HTTP (iç ağ) | filigran gömme (her seslendirme) ve okuma (/v1/audio/detect)
portal-api -> watermark | HTTP (iç ağ) | stüdyo / önizleme seslendirmesine filigran, Ses › Doğrulama
portal-api -> dbos | Postgres | toplu ses işi kuyruğa (voice.batch), satırla aynı transaction'da
voice-service -> dbos | Postgres | toplu ses işi kuyruğa (API)
voice-worker -> litellm | HTTP | toplu iş: transkripsiyon (stt) + analiz (strong, JSON şeması), işin şifreli anahtarıyla; sesli görüşme analizi (strong), görüşmenin şifreli çağrı anahtarıyla
voice-worker -> objectstore | S3 | toplu iş sesi ve transkripti (voice/*/batches/*)
voice-worker -> postgres | SQL (RLS) | voice_batches, voice_batch_items, voice_call_outcomes, DBOS
voice-worker -> dbos | Postgres | voice.call_outcome_recorded olayı → harness.on_call_outcome (webhook-worker)
traefik -> voice-agent | WebSocket | sesli görüşme /voice-agent/ws (PORTAL_HOST)
portal-api -> redis | Redis | görüşme bileti vt:* (60 sn)
voice-agent -> redis | Redis | bileti bir kez okur (GETDEL), kurum eşzamanlılık sayacı vc:* (tarayıcı ve telefon ortak)
softphone -> asterisk | SIP TLS 5061 + SRTP (RTP 20000–20099/udp) | yalnızca izin listesinden (TELEPHONY_ALLOW_IPS); dahili numarayı arar
asterisk -> voice-agent | WebSocket (sip iç ağı) | /voice-agent/sip?number=<dahili>, Basic kimlik; chan_websocket JSON denetim + slin16
voice-agent -> portal-api | HTTP (iç ağ) | telefon bileti POST /voice/agent/phone-sessions (servis belirteci): numara → kurum, asistan, kişisiz voice-phone anahtarı
voice-agent -> voice-service | HTTP (iç ağ) | STT / TTS (filigranlı) ve görüşme kaydı /internal/voice/calls (üst veri, ölçüler, turlar; analiz işi kuyruğa), görüşmenin anahtarıyla
voice-agent -> agent-service | HTTP (iç ağ, SSE) | cevap: /v1/chat/completions, kanal voice
litellm -> vllm | HTTP | çıkarım (sunucu); yerelde ollama
litellm -> guard-service | HTTP (Generic Guardrail API, x-api-key) | koruma geçidi: hisar-koruma (pre_call, post_call), hisar-koruma-anlam (during_call), hisar-koruma-yonlendir (pre_call)
litellm -> mcp-egress | HTTP | dış MCP sunucuları (Jira, …)
litellm -> api-bridge | HTTP (MCP) | REST bağlantıları MCP olarak
litellm -> langfuse | OTEL | içeriksiz iz
litellm -> postgres | SQL | litellm veritabanı (anahtar, takım, harcama)
guard-service -> litellm | HTTP | LLM yargıç (kurumun takımında kısa ömürlü guard-judge anahtarı)
guard-service -> litellm-admin | HTTP (kendi belirteci) | yargıç anahtarı basımı (purpose = guard-judge)
guard-service -> postgres | SQL (RLS) | guard_profiles, guard_floors, guard_activity, guard_model_changes
guard-service -> redis | Redis (ACL) | yönlendirme kararı (metinsiz özet, kısa ömürlü)
docgen-service -> postgres | SQL (RLS) | presentation_templates
docgen-service -> objectstore | S3 | şablon ve logo (docgen kovası, yalnız docgen/*)
sandbox-service -> sandbox-pod | k8s | gVisor pod (kod, Playwright MCP)
sandbox-pod -> sandbox-egress | HTTP CONNECT | izinli alan adları
keycloak -> postgres | SQL | keycloak veritabanı
alloy -> loki | HTTP | log toplama
prometheus -> (tüm servisler) | HTTP /metrics | metrik
grafana -> prometheus, loki | HTTP | pano, alarm
platform -> harness | outbox olayı | platform.user_removed (bellek, koşu kimliği, görevler)
platform -> connections | outbox olayı | platform.user_removed (kullanıcının belirteçleri)
platform -> conversations | outbox olayı | platform.user_removed (kişinin sohbet resmi öneki)
platform -> harness | outbox olayı | platform.tenant_timezone_changed (görevlerin cron kayıtları)
studio -> conversations | outbox olayı | studio.assistant_deleted
studio -> evaluation | outbox olayı | studio.assistant_deleted
studio -> harness | outbox olayı | studio.assistant_slug_retired
knowledge -> studio | outbox olayı | knowledge.collection_deleted (asistan bağları)
knowledge -> conversations | outbox olayı | knowledge.collection_deleted
conversations -> harness | outbox olayı | conversations.thread_deleted (checkpoint, bekleyen işlem)
marketplace -> harness | outbox olayı | marketplace.installation_removed
voice -> harness | outbox olayı | voice.call_outcome_recorded (içeriksiz webhook)
connections -> evaluation | sözleşme | kural deseni eşleştirme (pattern_check, pattern_matches)
connections -> inference | sözleşme | gömme hatası tipi (araç kataloğu gömmesi)
connections -> platform | sözleşme | denetim, idempotency, dört göz, kurum dizini, kısıtlar
connections -> studio | sözleşme | asistan kısa adları (AssistantSlugs)
conversations -> connections | sözleşme | MCP sunucusu arama (McpLookup)
conversations -> evaluation | sözleşme | sohbetten altın set örneği (EvalCase, EvalRecords)
conversations -> harness | sözleşme | sohbet koşusu, thread (Runs, RunContext, Command)
conversations -> guard | sözleşme | proje talimatını kayıtta denetleme (KPA, ADR-110; işlem dışında)
conversations -> knowledge | sözleşme | koleksiyon erişimi, doküman okuma (ekler, kaynaklar)
conversations -> platform | sözleşme | denetim, çağrı anahtarı, üyeler, kurum dizini, kısıtlar
conversations -> sandbox | sözleşme | sandbox dosyaları (SandboxFiles)
conversations -> studio | sözleşme | asistan ve genel asistan tanımı, kullanım hakkı, koruma kapatma kuralı
docgen -> platform | sözleşme | denetim, idempotency
evaluation -> conversations | sözleşme | sohbet cevabı ve adım tipleri (ChatAnswer, ChatStep)
evaluation -> knowledge | sözleşme | koleksiyon kütüphanesi (Library)
evaluation -> platform | sözleşme | denetim
evaluation -> studio | sözleşme | asistan tanımı, parmak izi, koruma kapatma kuralı
guard -> inference | sözleşme | yargıç çağrısı (ChatGateway), model kataloğu
guard -> platform | sözleşme | denetim, idempotency, kurum koruma ayarı (TenantGuard), saat dilimi, yargıç amacı (GUARD_JUDGE_PURPOSE)
guard -> studio | sözleşme | profil başvuruları (GuardProfileReferences; kullanılan profil silinmez)
harness -> connections | sözleşme | araç kataloğu, kurum araç kuralları, MCP sunucuları, kullanıcı belirteci
harness -> conversations | sözleşme | thread'ler, sohbet resmi okuyucu (ImageReader), ThreadDeleted
harness -> docgen | sözleşme | sunum çizimi (PresentationRenderer, Deck)
harness -> evaluation | sözleşme | kayıtlı araç yanıtları (EvalRecords, tool_matches)
harness -> guard | sözleşme | koruma belirteci iddiaları (GUARD_*_CLAIM, GuardInputMode)
harness -> inference | sözleşme | rol → model, durum, düşünme seviyesi, örnekleme, görsel girdi
harness -> knowledge | sözleşme | koleksiyon kütüphanesi, arama, doküman okuma
harness -> marketplace | sözleşme | kurulu ajanlar
harness -> platform | sözleşme | API anahtarı, kimlik, kısıt, onay, dört göz, denetim, bildirim, kurum koruma ayarı, saat dilimi
harness -> sandbox | sözleşme | oturum aç / kapat, dosyalar, politika
harness -> studio | sözleşme | asistan tanımı, sürüm, genel asistan, plan modu, arama modu, skill, bekleme ifadeleri
harness -> voice | sözleşme | görüşme sonucu olayı tipi (CallOutcomeRecorded; webhook teslimi)
knowledge -> inference | sözleşme | gömme ve yeniden sıralama geçidi
knowledge -> platform | sözleşme | API anahtarı kimliği, onay, denetim, dört göz, idempotency, kurum dizini, kısıtlar
marketplace -> harness | sözleşme | paket yapılandırma şeması (ConfigSchema, ContextValidator)
marketplace -> platform | sözleşme | denetim, kısıtlar, grup normalleştirme
marketplace -> studio | sözleşme | asistan tanımı, skill, koruma seçim alanları
platform -> connections | sözleşme | operatör konsolunda MCP bağlantıları (McpConnections)
platform -> conversations | sözleşme | soru içgörüsü ayarı (QuestionSettings)
platform -> inference | sözleşme | model kataloğu (LiteLLM yönetim adaptörü)
platform -> studio | sözleşme | asistan ve genel asistan arama (AssistantLookup, GeneralAssistantLookup)
sandbox -> platform | sözleşme | denetim, kurum dizini, kısıtlar
studio -> connections | sözleşme | bağlantı durumu, MCP sunucusu arama
studio -> evaluation | sözleşme | değerlendirme kayıtları, son sonuç (LastEval; yayın kapısı)
studio -> guard | sözleşme | koruma profilleri (GuardProfiles; asistan tanımında profil)
studio -> inference | sözleşme | düşünme seviyesi ve örnekleme şeması
studio -> knowledge | sözleşme | koleksiyon arama ve doğrulama
studio -> platform | sözleşme | onay kuralları, dört göz, denetim, üyeler, bildirim
studio -> voice | sözleşme | ses erişimi, varsayılan ses (VoiceAccess)
voice -> inference | sözleşme | ses rolleri, AudioGateway (LiteLLM), sohbet geçidi (analiz), ses kayıt defteri
voice -> platform | sözleşme | API anahtarı kimliği, denetim, kurum dizini, kısıtlar, saat dilimi
voice -> studio | sözleşme | görüşme sonucu şeması (OutcomeSchema, validate_value)
```
