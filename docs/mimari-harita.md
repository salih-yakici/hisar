# Fabreon (kod adı Hisar) — sistem mimarisi haritası (2026-11-16)

Etkileşimli sürümü (tıklanabilir harita, akışlar adım adım): https://claude.ai/artifact/UyS11irbJnetu3fgHGoRBN

Kaynak: `docs/ANAYASA.md` (§2 modüller, §3 sınırlar, §8 yığın), `infra/compose.yml`, `infra/traefik/dynamic.yml`,
ADR-001…090 ve kod. Kamuya açık ad Fabreon (ADR-090 ek 2–3); kod, realm ve servis kimlikleri `hisar` olarak kalır. Görselleştirmek için iki biçim var: Mermaid çizimleri (doğrudan çizilir) ve en sondaki
**ilişki listesi** (kaynak → hedef · taşıma · amaç), başka bir araca aktarmak için.

---

## 1. Tek cümleyle

Kurumun kendi veri merkezinde çalışan, model + veri + ajanı aynı surların içinde tutan bir **modüler monolit**:
tek kod tabanı, **10 iş modülü**, bunları barındıran **9 uygulama süreci** ve hepsinin önünde tek giriş kapısı
(Traefik), modele tek kapı (LiteLLM), tek doğruluk kaynağı (PostgreSQL + RLS).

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
  end
  subgraph Model["Model katmanı"]
    LLM["LiteLLM<br/>(model geçidi, anahtar, bütçe, koruma, MCP geçidi)"]
    VLLM["vLLM (sunucu) / Ollama (yerel)<br/>ses: Whisper (vLLM) · VoxCPM2 (vLLM-Omni)"]
  end
  subgraph Sandbox["Sandbox kümesi (k3s)"]
    SBS["sandbox-service + sandboxd"]
    SBP["sandbox pod'ları (gVisor)<br/>kod · Playwright MCP tarayıcı"]
    SBE["sandbox-egress"]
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
  TR --> PORTAL & PAPI & OPS & AGENT & RAG & VOICE & VA & LLM & KC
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
  AGENT --> RAG
  AGENT --> SBS --> SBP --> SBE
  RW --> LLM
  LLM --> BR
  PAPI -- "yönetim API'si (kendi belirteci)" --> LADM -- "ana anahtar" --> LLM
  Uygulama -. "AppRole: sır, geçici DB kullanıcısı, şifreleme" .-> BAO
  BAO -- "süreç parolasını döndür (hisar_vault)" --> PG
  Uygulama --> PG
  PAPI & AGENT --> RD
  PAPI & ING & AGENT --> OBJ
  LLM --> LF
```

---

## 3. Uygulama süreçleri (dağıtım birimleri)

Süreç modül değildir: bir süreç birden çok modülü barındırır, bir modülün kodu birden çok süreçte koşabilir (§2).

| Süreç | Ana işi | Kod | Barındırdığı modüller | Ne yapar | Kim çağırır |
|---|---|---|---|---|---|
| **portal** | Kurumun kullandığı bütün ekranlar | `frontend/` | — | React + TS + Vite portalı (kurum ve ops ekranları) | Tarayıcı (Traefik) |
| **portal-api** | Portalın arka ucu: kurum yönetimi, stüdyo, sohbet, görev tetiği | `apps/portal_api` | platform, studio, conversations, evaluation; connections · knowledge · inference yönetim uçları; harness görev / onay uçları | Portalın tüm `/api` uçları, oturum, CSRF, görünümler (`views/`: kullanım, değer, sağlık, koşu izi); görüşme sonucu CSV'si `/api/voice/calls/outcomes.csv` (asistan seçili, anahtar kümeli akış, kurum saatiyle; denetim kaydı akıştan önce, ADR-100) | portal |
| **ops-api** | Operatör konsolunun arka ucu | `apps/ops_api` | platform, inference, voice | Operatör konsolu: kurum onayı, kısıtlar, fiyat, şablon kataloğu, merkezi telaffuz sözlüğü, sağlık; operatör komutları (`make tenant-*`, `limits*`, `mcp-*` …) bu kapsayıcıda koşar (SG F1) | ops ekranı (ayrı realm, OTP), `make` |
| *(ortak paket)* | portal-api ve ops-api'nin ortak bileşim kodu; süreç değil | `apps/shared` | — | Ayar sınıfı, kiracı işlemi (`PgTenantScope`), olay aboneleri, model kataloğu, uzlaştırıcı kurulumu, ortak şemalar (`OutModel` …), asistan sağlığı görünümü, CSRF / çerez yardımcıları; süreç paketini içe aktarmaz, SQL taşımaz (ADR-069 ek 1) | portal-api, ops-api |
| **agent-service** | Asistanı çalıştırır: düşünür, araç kullanır, onay ister, cevap verir | `apps/agent_service` | harness | Ajan çalışma zamanı: `/v1/chat/completions`, `/v1/runs`, Agent Protocol `/agent/threads` | portal-api (sohbet), kurumun API'si, gömülü pencere |
| **runs-worker** | Arka plan koşularını yürütür (görevler, arka plan API) | `apps/agent_service/runs_worker.py` | harness | Arka plan koşuları (DBOS kuyruğu `harness.runs`): görevler, `/v1/runs` arka plan, harness olayları | DBOS |
| **webhook-worker** | Koşu ve görüşme sonucu bildirimlerini kurumun sistemine iletir | `apps/agent_service/webhook_worker.py` | harness | Kurumun webhook'una teslim (webhook-egress üzerinden): çalıştırma olayları ve modül olayları — ilki ses, `voice.call_outcome_recorded` → `harness.on_call_outcome` → içeriksiz `voice.call.outcome_recorded` (yalnızca görüşme kimliği; kayıt tekil, teslim en az bir kez; ADR-100) | DBOS, voice-worker (olay) |
| **rag-service** | Kurumun dokümanlarında arama yapar | `apps/rag_service` | knowledge | Arama (hibrit, yeniden sıralama), genel RAG API'si | agent-service, kurumun API'si |
| **voice-service** | Konuşmayı yazıya, yazıyı sese çevirir (hizmet olarak) | `apps/voice_service` | voice | OpenAI uyumlu genel ses API'si: `/v1/audio/transcriptions`, `/v1/audio/speech`, `/v1/audio/voices`, `/v1/audio/normalize`, `/v1/audio/detect` (ADR-088), görüşme sonucu okuma `/v1/audio/calls/{id}/outcome` ve `/v1/audio/calls/outcomes` (yalnızca kurum API anahtarı; ADR-100); kurum anahtarıyla LiteLLM'in ses uçlarına; her seslendirmeye filigran; **akışlı TTS tek zorunlu istisna olarak doğrudan vLLM-Omni'ye** (LiteLLM sesi tamponluyor; parça başına filigran, ADR-089 ek 4) | kurumun API'si (ileride ses ajanı) |
| **voice-worker** | Toplu yüklenen kayıtları yazıya döker ve analiz eder; sesli görüşmeleri analiz eder | `apps/voice_service/worker.py` | voice | DBOS kuyrukları `voice.batch` ve `voice.call` (kurum başına bölümlü), gece penceresi; kurumun anahtarıyla STT + `strong` analizi (özet, duygu, konu, sorular; görüşmede kalite kontrol listesi); toplu iş ve görüşme metni saklaması (SES S5, S6b); **görüşme sonucu** (GS, ADR-100): yayın sürümündeki şemayla analizle aynı çağrıda çıkarma, kodda doğrulama, kurum maskesi, belge + `voice.call_outcome_recorded` olayı tek transaction'da, kendi saklama süresi | portal-api, voice-service (iş kuyruğa) |
| **voice-agent** | Asistanla gerçek zamanlı sesli görüşme (tarayıcıdan ve telefondan) | `infra/voice-agent` (ayrı imaj, kendi `uv.lock`) | voice'un medya geçidi; iş kuralı yok | Pipecat 1.14 hattı: WebSocket + protobuf, Silero VAD (`VADProcessor`), konuşmacı doğrulama (CAM++, kurum başına, varsayılan kapalı; KV), söz sırası / araya girme, DPDFNet gürültü bastırma (varsayılan kapalı); STT / TTS voice-service'ten, cevap agent-service'ten (`voice` kanalı, yazma kapalı) görüşmenin anahtarıyla; bilet Redis'ten (SES S6, ADR-089 eki). **Telefon yolu** (TEL, ADR-106): `WS /voice-agent/sip?number=` yalnızca `sip` iç ağında, Basic kimlik ve numara biçimi kabulden önce; Asterisk serileştiricisi (JSON denetim + slin16, araya girmede `FLUSH_MEDIA`, bitişte `HANGUP`); bilet portal-api'nin iç ucundan, kayıt `channel = phone` | portal (WebSocket `/voice-agent/ws`), portal-api (bilet), asterisk (`/voice-agent/sip`) |
| **asterisk** | Operatörün deneme softphone'undan gelen çağrıyı asistana verir (TEL) | `infra/asterisk` (Asterisk 22.12 LTS, kaynaktan; ayrı imaj) | — (iş kuralı yok; numara → kurum çözümü portal-api'de) | `telephony` profili (kapalıyken kurulum değişmez). Yalnızca PJSIP TLS 5061/tcp + SRTP ve RTP 20000–20099/udp, ikisi de izin listesinden (`TELEPHONY_ALLOW_IPS`, Asterisk ACL + DOCKER-USER); dialplan yalnızca rakam dahiliyi `Dial(WebSocket/voice-agent/…)`'a verir, dışarı arama yok; ARI / AMI / HTTP / CDR / CEL kapalı, arayan numarası loglanmaz; sırlar kasadan (`secrets-asterisk`); ağlar `sip` (internal, voice-agent'la) ve `pub-asterisk` (yayın, köprüden dışarı çıkış DROP) | operatörün softphone'u |
| **watermark** | Her seslendirmeye duyulmayan iz gömer, yüklenen seste izi okur | `infra/watermark` | voice (`Watermarker` portunun karşısı) | AudioSeal (MIT) CPU servisi: `/embed`, `/detect`; veri tutmaz, yalnızca `watermark` ağında (SES S4b) | voice-service, portal-api |
| **ingest-worker** | Yüklenen dokümanı aranabilir parçalara çevirir | `apps/ingest_worker` | knowledge (+ conversations soru gömmesi, connections araç kataloğu gömmesi) | Doküman hattı: ayrıştır → normalize → parçala → göm → indeksle; saatlik `conversations.sweep_images` (sohbet resmi süpürücüsü, K9: süresi geçmiş ve yetim resim nesneleri; dizin okunamaz ya da boşsa silmez, GR) | DBOS |
| **api-bridge** | Kurumun REST API'lerini asistan araçlarına çevirir | `apps/api_bridge` | connections | REST API bağlantılarını MCP sunucusu olarak sunar | LiteLLM MCP geçidi |
| **litellm-admin** | portal-api'nin LiteLLM yönetim API'sine tek yolu (ana anahtar burada, portal-api'de yok) | `apps/litellm_admin` | — (kurallar `modules/platform/domain/litellm_gate.py`) | Kural denetimli ara geçit: portalın belirtecini doğrular, izin listesi ve gövde kuralları (takımsız / yönetici anahtarı yok, katalog dışı model yok, MCP'de yalnızca listeleme), ana anahtarı ekleyip iletir (SG F1.8) | portal-api |
| **sandbox-service / sandbox-egress** | Kod ve tarayıcıyı yalıtılmış çalıştırır, interneti izin listesiyle sınırlar | `apps/sandbox_service`, `apps/sandbox_egress` | sandbox | Yalıtılmış kod ve tarayıcı oturumu; kurumun izin listesiyle internet | agent-service |

Altyapı servisleri: `openbao` (kasa; `vault` ağı, `vaultdb` yalnızca postgres'e), `postgres`, `redis`, `objectstore` (RustFS), `litellm`, `keycloak`, `traefik`, `mcp-egress`,
`webhook-egress` (squid), `sandbox-k8s` (k3s), `langfuse` + `clickhouse` + `redis-langfuse`, `prometheus`, `loki`,
`alloy`, `alertmanager`, `grafana`, exporter'lar; yerelde `mailpit`, `mcp-demo`.

---

## 4. İş modülleri (sahiplik ve sözleşme)

Kural: her tablo tek modülündür (B1); modüller yalnızca birbirinin `contract`'ını kullanır (B2); durum değişikliği
outbox olayıyla yayılır (B4); altyapı port arkasında (B5).

| Modül | Ana işi | Sorumluluk | Başlıca tablolar | Bağımsız |
|---|---|---|---|---|
| **platform** | Kim, hangi kurum, ne kadar izin: kimlik, kısıt, onay, denetim | Kiracı, kullanıcı, kimlik, SSO, API anahtarı, **kısıtlar** (`limits.toml` + kurum değerleri), faturalama, koruma kuralları, denetim kaydı, idempotency, **dört göz** (değişiklik istekleri) | `tenants` `users` `tenant_members` `limits` `tenant_guardrails` `audit_log` `change_requests` `tenant_approval_rules` | çekirdek |
| **inference** | Hangi rolde hangi model, bağlamı ve fiyatı | Model kataloğu (rol → model, `models.toml`), fiyat, kurum model erişimi, dış model politikası (kapalı) | `model_prices` `model_reconcile_log` | evet (LiteLLM) |
| **knowledge** | Dokümanları aranabilir bilgiye çevirir | Koleksiyon, doküman, alma hattı, arama ("RAG as a Service") | `collections` `documents` `chunks` | **evet** |
| **studio** | Asistanın tanımı ve yaşam döngüsü | Asistan tanımı, sürüm, yayın kuralı, kurum skill'i, gömme, kurum talimatı, genel asistan, **şablon kataloğu**, bekleme ifadeleri (merkezi + kurum) | `assistants` `assistant_versions` `tenant_skills` `catalog_templates` `wait_phrases` `tenant_wait_phrases` … | portal içinde |
| **evaluation** | Asistanın kalitesini ölçer, yayına kapı tutar | Altın set, kayıtlı araç yanıtları, değerlendirme koşusu, yayın kapısına son sonuç | `eval_cases` `eval_runs` `eval_results` | portal içinde |
| **harness** | Asistanın çalıştığı motor: koşu, araç, onay, bellek, görev | Ajan koşusu, checkpoint, onaylı yazma, araç yürütme, alt asistan / alt görev, **otonom görevler**, **bellek**, webhook, üretilen dosya | `runs` `checkpoints*` `mcp_pending_actions` `agent_tasks` `task_*` `store` `store_vectors` `generated_files` `tenant_webhooks` `webhook_deliveries` | **evet** |
| **connections** | Dış sistem bağlantıları ve oradaki kurallar | MCP ve REST bağlantıları, araç kataloğu, **kurum araç kuralları** (izin / onay / reddet / kendisi yapsın / ikinci kişi), kullanıcı başına kimlik (OAuth) | `mcp_connections` `mcp_tools` `api_connections` `tool_rules` `mcp_user_links` | evet |
| **sandbox** | Kod ve tarayıcıyı yalıtılmış çalıştırır | Yalıtılmış kod, tarayıcı, ağ çıkışı, çalışma alanı | `tenant_sandbox_domains` `tenant_sandbox_internet` | evet |
| **conversations** | Portal sohbetlerinin kaydı ve içgörüsü | Portal konuşmaları, ekler, **sohbet resmi eki** (GR: temizlenmiş WebP `conversations` kovasında `images/<kurum>/<kişi özeti>/<ek>`; yazan portal-api `portal-images`, okuyan agent-service `agent-images`, silen süpürücü; kişi çıkınca öneki silinir), **kullanıcının kişisel projeleri** (KPA, PPY, ADR-110 ve Ek 1: kalıcı talimat + hazır prompt'lar + proje sohbetleri; sahibi kişiyle, grupla ya da tüm kurumla paylaşır, yetkisi olmayan herkes, kurum yöneticisi dahil, 404; sohbetler kişiye özel; talimatın tamamı kayıtta Koruma Servisi'yle pencere pencere denetlenir), geri bildirim, soru içgörüleri, konuşma özeti | `conversations` `conversation_messages` `message_feedback` `question_*` `projects` `project_prompts` `project_shares` | portal içinde |
| **voice** | Ses platformu: STT / TTS hizmeti, ses kataloğu, kurum sözlüğü + merkezi sözlük (operatör konsolu, `voice_central_lexicon`), kurum sesleri (klon: rıza + dört göz + geri çekme), her seslendirmede filigran + kayıt, "Bu ses bizde mi üretildi?", toplu transkripsiyon ve analiz (ileride ses ajanı, santral) | Ses rolleri (`stt` / `tts`) ve ses kayıt defteri (`SpeakerRegistry`, vLLM-Omni) inference'tan; modele özgü fark `SpeechEngine` bağdaştırıcısında (`models.toml` `family`); örnekler `voice` kovasında; filigran `Watermarker` portu (AudioSeal servisi) | `voice_lexicon_entries` (S3), `voice_central_lexicon` + `_events` (kiracısız, yazan ops-api), `voice_profiles`, `voice_consents` (S4a), `voice_syntheses` (S4b), `voice_batches`, `voice_batch_items` (S5), `voice_calls`, `voice_call_turns` (S6, S6b), `voice_call_outcomes` (GS, ADR-100), `voice_phone_numbers` + `_events` (TEL: tenant_directory deseni, RLS'siz; yazma yalnızca `hisar_ops`'un `voice_phone_assign` / `voice_phone_disable` fonksiyonlarıyla, aynı işlemde studio `studio_assistant_exists` ve platform `audit_append_ops`) | **evet** |
| **marketplace** | Hazır ajan paketlerinin dağıtımı (kapalı) | Mühürlü ajan paketleri, kurulum (kapalı altyapı) | `publishers` `agent_packages` `installations` | evet |

Paylaşılan çekirdek `hisar_core`: yapılandırma, DB oturumu ve kiracı bağlamı, hata biçimi, Principal, log, metrik,
kısıt okuyucu, sır kutusu, `Jobs` portu (DBOS). İş kavramı taşımaz (B6).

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
`architecture.test.ts` + `code-standard.test.ts`. Bugünkü ihlaller taban listelerinde (`backend/tests/baselines/`,
`frontend/src/baselines/`, ruff `noqa`), tam eşitlikle; DZ4 / DZ5 boşaltır (ANAYASA §15.32).

---

## 5. Modüller arası ilişkiler

```mermaid
flowchart LR
  platform(("platform"))
  studio["studio"] --> platform
  knowledge["knowledge"] --> platform
  harness["harness"] --> platform
  harness --> studio
  harness --> knowledge
  harness --> connections
  harness --> sandbox
  harness --> inference
  harness --> marketplace
  conversations["conversations"] --> harness
  conversations --> platform
  evaluation["evaluation"] --> harness
  evaluation --> studio
  connections["connections"] --> platform
  sandbox["sandbox"] --> platform
  inference["inference"] --> platform
  marketplace["marketplace"] --> platform
  voice["voice"] --> platform
  voice --> inference
  platform -. "platform.user_removed" .-> harness & connections & conversations
  studio -. "assistant_deleted" .-> conversations
  studio -. "assistant_slug_retired" .-> harness
  knowledge -. "collection_deleted" .-> studio & conversations
  conversations -. "thread_deleted" .-> harness
  marketplace -. "installation_removed" .-> harness
  voice -. "voice.call_outcome_recorded" .-> harness
```

Okuma: ok "sözleşmesini kullanır" demek; kesikli ok outbox olayı (DBOS iş akışı, idempotent tüketici; adlar
koddaki iş akışı adları: `harness.on_user_removed`, `conversations.on_user_removed` (kişinin sohbet resimleri, GR), `conversations.on_assistant_deleted`, `studio.on_collection_deleted`
…). Silme olayla yayılır; modüller arası yabancı anahtar yok (yalnızca `tenants` / `users`'a). harness en çok bağımlı modül: koşu için asistan
tanımını (studio), dokümanı (knowledge), araçları ve kuralları (connections), sandbox'ı, model rolünü (inference)
sözleşmeyle alır.

---

## 6. Ana akışlar

### 6.1 Portal sohbeti / Playground
```mermaid
sequenceDiagram
  participant P as portal
  participant PA as portal-api (conversations)
  participant AS as agent-service (harness)
  participant L as LiteLLM
  participant M as vLLM
  participant R as rag-service
  participant K as Keycloak (kurum realm'i)
  P->>PA: mesaj (oturum + CSRF)
  PA->>PA: kısa ömürlü portal anahtarı (faturalama: kurumun takımı)
  PA->>K: kurum belirteci (yenileme + standart değişim; ~100 sn önbellek)
  PA->>AS: /v1/chat/completions (akış) + x-hisar-org-token
  AS->>AS: belirteci doğrula (JWKS): kişi, gruplar, izinler belirteçten; asistan, kurallar, bütçe
  AS->>R: belge araması (izinli koleksiyonlar; aynı belirteç)
  AS->>L: model çağrısı (kurumun takımı, anahtar)
  L->>M: çıkarım
  AS-->>P: akış: adımlar, cevap, kaynaklar, onay kartı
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

---

## 7. Değişmezler (her akışta geçerli)

Kiracı süzgeci + RLS (servis başına kalıcı veritabanı kullanıcısı, parolası kasada döndürülür, yalnızca sürecin modül rolleri; `hisar_app`
girişsiz yetki şablonu) · sırlar kasada (OpenBao; `.env`'de uygulama sırrı yok), şifreleme kasada (transit) · model adı değil **rol** (`strong`, `embedding`, `judge`)
· müşteri anahtarı aşağıya geçer (harcama kiracıya) · içerik loglanmaz (DBOS'ta yalnızca kimlik) · yazma araçları
onaylı · göçsüz şema yok · kısıtlar yapılandırmadan (`limits.toml` → kurum değeri → panel) · yama yok.

---

## 8. Portal ekranları → arka uç

| Ekran | Başlıca uçlar | Modül |
|---|---|---|
| Sohbet, Playground | `/api/conversations`, `/api/chat` → agent-service | conversations, harness |
| Projeler (üç sekme, proje sayfası ve sohbeti, hazır prompt'lar, Paylaş; KPA, PJY, PPY) | `/api/projects` (`/shared`, `/share-candidates`, `/{id}/prompts`, `/{id}/shares`), `/api/conversations?project_id=`, `/api/chat` → agent-service | conversations, harness |
| Asistanlar (sihirbaz, yaşam döngüsü, arşiv), Katalog, Skill'ler | `/api/assistants`, `/api/catalog`, `/api/skills` | studio |
| Koleksiyonlar | `/api/collections`, `/api/documents` | knowledge |
| MCP (bağlantılar, Hazır sistemler, Kurallar), API bağlantıları | `/api/mcp/*`, `/api/api-connections` | connections |
| Görevler (liste, ayrıntı, geçmiş, bellek, tetik, kademe) | `/api/tasks/*` | harness |
| Onay istekleri | `/api/change-requests` | platform |
| Analitik (Değer, Kullanıcılar, sağlık, koşular) | `/api/usage/*`, `/api/runs` | views (çok modül) |
| Ayarlar, Kullanıcılar, SSO, API anahtarları, Koruma | `/api/tenants/me/*`, `/api/users`, `/api/sso`, `/api/api-keys`, `/api/guardrails` | platform |
| Ops konsolu | ops-api `/api/*` | platform, inference, studio (şablon), voice (merkezi sözlük) |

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
- **Kalan:** F3 kimlik ve ağ (küme: servis hesabı / SPIFFE, mTLS,
  varsayılan ret; üçüncü taraf bileşenlerin sırları kasadan) · F4 banka kurulumları (müşterinin kasası).

## 9. Son eklenenler

| Commit | Ne | Nereye dokundu |
|---|---|---|
| PPY (2026-12-23) | **Proje paylaşımı ve hazır prompt'lar** (ADR-110 Ek 1; ANAYASA §2 ve §7.18): `project_prompts` (göç 0130) ve `project_shares` (göç 0131, bakım penceresi) tabloları, RLS + FORCE; tek yetki kuralı (sahip / düzenleyen / görüntüleyen), tüm kuruma açma `conversations.projects.share_org` izniyle ve yalnız görüntüleme; `projects.version` ve `project_prompts.version` çakışma kilidi; `conversations.project_id` bağı `(tenant_id, project_id)` SET NULL (paylaşım ya da proje kalkınca başkasının sohbeti kalır); talimat 20.000 karakter, guard 6.000 / 1.300 pencerelerle yargılar (`JudgeScope`); koşu bağlamı `hisar_project = {instructions, shared}`: `shared` ise istem başlığı değişir, kullanıcı belleği kapanır; yetki her iletide yeniden okunur; kısıtlar `project_prompts_max`, `project_shares_max` (0 = kapalı), `project_share_search_per_minute`; grup silme `GroupReferences` ile | conversations, guard, harness, platform (kişi araması, izin, kısıtlar), portal-api, guard-service, agent-service, portal, infra (limits.toml, maintenance-required), evals/projects |
| KPA-1 (2026-12-21) | **Kişisel proje alanı** (ADR-110; ANAYASA §2 conversations satırı): `projects` tablosu (göç 0128; RLS + FORCE, `hisar_ro` REVOKE, sahip bileşik FK `(tenant_id, user_id, id)` CASCADE, `conversations.project_id` yalnız genel hedefte), portal `/api/projects` uçları (Traefik izin listesi), kısıtlar `projects_per_user` (0 = kapalı) ve `project_instructions_chars`; talimat kayıtta conversations → guard sözleşmesiyle denetlenir (işlem dışında, kişi başı danışma kilidi 110001); genel sohbette `hisar_project` koşu bağlamı (yalnız portal sohbet anahtarı + portal kanalı + genel hedef), istemde genel sohbet talimatından sonra, kurum talimatından önce; ön yüzde Projeler paneli ve proje sayfası | conversations, guard (sözleşme), harness, platform (kısıtlar), portal-api, portal, infra (limits.toml, Traefik) |
| GR (2026-12-20) | **Sohbette resim girdisi** (ADR-026 ve ADR-038 ekleri): portal sohbeti, Dene ve `/v1/chat/completions` (düz model ve asistan yolu) PNG / JPEG / WebP alır; kurum anahtarı `image_input_allowed` (arızada kapalı), model `vision` bayrağı katalogdan; temizleme (`hisar_core.images`, WebP, meta veri yok, eşzamanlı sınır); bayt yalnız ana model çağrısında (`ImageLayer`, kök koşu), checkpoint ve `runs.input`'ta `[resim n]`; geçitte resim kuralı (`image_gate`); `conversations` kovası, `portal-images` / `agent-images` kullanıcıları, `conversations-sweep`; göç 0126 (`image_key`); saatlik süpürücü; vLLM `--limit-mm-per-prompt`, `--allowed-media-domains`; düz model yolunda vLLM uzantı alanları 422 | conversations, harness, guard, inference, platform (kurum anahtarı), portal-api, agent-service, ingest-worker, portal, infra (objectstore, kasa, compose.gpu, Traefik) |
| PY adım 3 (2026-12-18) | **Planla-yürüt çekirdeği** (PY; docs/07 › Planla-yürüt): plan modu (`off` / `when_needed` / `always`, ses kanalında yok), plan aracı `write_todos` → planlayıcı (`strong`) → iç içe LangGraph `StateGraph` (planla → onay → adım → gözden geçir; kökün checkpointer'ı ad alanıyla, yeni tablo yok), her adım alt görev (`SubTaskRunner`, `narrowed`), tek sunucu doğrulayıcısı (iş akışı ve zorunlu adım), netleştirme (kodun ürettiği soru iletisi), ara katman kancası (`always`, zorunlu satır, yükseltme), plan bütçesi (dört kurum kısıtı, `max_run_s` + plan süresi), plan onayı (K1) plan yürütücüsünde; `TodoListMiddleware` kalktı; genel asistan `when_needed` | harness (domain `plan.py`, `clarify.py`; services `plan_tool.py`, `plan_graph.py`, `planner.py`, `write_gate.await_card`) |
| TEL (2026-12-15) | **Telefon denemesi** (ADR-106 ve eki): Asterisk santrali (`telephony` profili, TLS + SRTP, izin listesi), dahili numara → kurum ve yayındaki asistan (`voice_phone_numbers`, göç 0117–0119, sahip fonksiyonları), ops-api `voice-phone assign / list / disable`, kişisiz `voice-phone` anahtarı (`CallKeys.phone_key`; harness'ta bağlı asistan, kanal her zaman VOICE, grupsuz), telefon bileti iç ucu `POST /voice/agent/phone-sessions` (yalnızca servis belirteci), voice-agent `/voice-agent/sip` + Asterisk serileştiricisi, `voice_calls.channel` | voice, platform, studio, harness, portal-api, ops-api, voice-agent, infra (asterisk, compose, güvenlik duvarı, kasa) |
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
| SES S6b (2026-11-10) | **Sesli görüşme analitiği** (ADR-089 ek 3): görüşme metni her görüşmede (denetim izi, `voice_call_turns`, göç 0092), konuşma ölçüleri (Pipecat gözlemcileri), voice-worker `voice-call` kuyruğunda görüşme analizi (özet, duygu, konu, kalite kontrol listesi), saklama işi, Analitik › Sesli görüşmeler (`/api/voice/calls*`), ops "Ses" kısıt grubu | voice, voice-agent, voice-worker, studio (kontrol listesi), portal-api, ön yüz, platform (kısıt kataloğu) |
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

Biçim: `kaynak -> hedef | taşıma | amaç`

```
tarayici -> waf | HTTPS | dış giriş
waf -> traefik | HTTPS | TLS, yönlendirme
traefik -> portal | HTTP | SPA (PORTAL_HOST)
traefik -> portal-api | HTTP | /api (PORTAL_HOST)
traefik -> ops-api | HTTP | /api (OPS_HOST)
traefik -> agent-service | HTTP | /v1/chat/completions, /v1/runs, /agent/threads (API_HOST)
traefik -> rag-service | HTTP | genel RAG API (API_HOST)
traefik -> voice-service | HTTP | genel ses API'si /v1/audio/* (API_HOST); görüşme sonucu yalnızca iki yol
traefik -> litellm | HTTP | OpenAI uyumlu model API (API_HOST)
traefik -> keycloak | HTTP | OIDC giriş (KC_HOST)
portal -> portal-api | HTTP | bütün portal uçları
portal -> keycloak | OIDC | giriş
ops-portal -> ops-api | HTTP | operatör uçları
portal-api -> postgres | SQL (RLS) | platform, studio, conversations, evaluation, connections, knowledge tabloları
portal-api -> agent-service | HTTP | sohbet akışı, önizleme, değerlendirme koşusu
portal-api -> litellm-admin | HTTP (yönetim, kendi belirteci) | kurum takımı, anahtar basımı, bütçe, tpm, model / koruma uzlaştırma, MCP kaydı
litellm-admin -> litellm | HTTP (ana anahtar) | kural denetiminden geçen yönetim istekleri
uygulama-süreçleri -> openbao | HTTP (AppRole, vault ağı) | servis sırrı, veritabanı parolası (sabit rol), transit şifreleme
openbao -> postgres | SQL (hisar_vault, vaultdb ağı) | süreç kullanıcısının parolasını döndür
portal-api -> redis | Redis (ACL) | oturum, hız sınırı
portal-api -> objectstore | S3 | yükleme, ekler, dosyalar; sohbet resmi yazma / silme (`portal-images`, yalnız `conversations/images/*`, okuma yok; GR)
portal-api -> dbos | Postgres | iş kuyruklama (outbox), görev zamanlayıcı
ops-api -> postgres | SQL | kurum dizini, kısıtlar, fiyat, şablon
ops-api -> litellm | HTTP (yönetim) | takım sınırları, model
agent-service -> postgres | SQL (RLS) | runs, checkpoint, onaylar, store
agent-service -> litellm | HTTP | model çağrısı (müşteri anahtarı), gömme, MCP araçları
agent-service -> rag-service | HTTP | belge araması
agent-service -> sandbox-service | HTTP | kod / tarayıcı oturumu
agent-service -> redis | Redis | eşzamanlılık kapısı
agent-service -> objectstore | S3 | üretilen dosyalar; sohbet resmi okuma (`agent-images`, yalnız `GetObject images/*`; GR)
runs-worker -> agent-service kodu | süreç içi | build_runner (aynı kurulum)
runs-worker -> litellm | HTTP | arka plan koşusunun modeli
runs-worker -> postgres | SQL | DBOS kuyruğu, koşu kaydı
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
litellm -> mcp-egress | HTTP | dış MCP sunucuları (Jira, …)
litellm -> api-bridge | HTTP (MCP) | REST bağlantıları MCP olarak
litellm -> langfuse | OTEL | içeriksiz iz
litellm -> postgres | SQL | litellm veritabanı (anahtar, takım, harcama)
sandbox-service -> sandbox-pod | k8s | gVisor pod (kod, Playwright MCP)
sandbox-pod -> sandbox-egress | HTTP CONNECT | izinli alan adları
keycloak -> postgres | SQL | keycloak veritabanı
alloy -> loki | HTTP | log toplama
prometheus -> (tüm servisler) | HTTP /metrics | metrik
grafana -> prometheus, loki | HTTP | pano, alarm
platform -> harness | outbox olayı | platform.user_removed (bellek, koşu kimliği, görevler)
platform -> connections | outbox olayı | platform.user_removed (kullanıcının belirteçleri)
studio -> conversations | outbox olayı | assistant_deleted
studio -> harness | outbox olayı | assistant_slug_retired
knowledge -> studio | outbox olayı | collection_deleted (asistan bağları)
knowledge -> conversations | outbox olayı | collection_deleted
conversations -> harness | outbox olayı | thread_deleted (checkpoint, bekleyen işlem)
marketplace -> harness | outbox olayı | installation_removed
harness -> platform | sözleşme | kimlik, kısıt, onay, denetim, bildirim
harness -> studio | sözleşme | asistan tanımı, sürüm
harness -> knowledge | sözleşme | koleksiyon erişimi, arama
harness -> connections | sözleşme | araç kataloğu, kurum kuralları, kullanıcı belirteci
harness -> sandbox | sözleşme | oturum aç / kapat
harness -> inference | sözleşme | rol → model, bağlam boyu
conversations -> harness | sözleşme | sohbet koşusu, thread
evaluation -> harness | sözleşme | değerlendirme koşusu
voice -> inference | sözleşme | ses rolleri, AudioGateway (LiteLLM)
voice -> platform | sözleşme | API anahtarı, kurum kısıtları
```
