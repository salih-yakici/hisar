# HS — Sözleşme katmanı, genel onay sözleşmesi, FK'lar (ayrıntılı plan)

**Durum: HS kapandı (2026-10-13, ADR-060; commit bc0be1c). Plan onayı (TL, 2026-10-13: "önlemleri plana ekle, uygundur başla"; K1–K4 öneri yönünde).** Yol haritası: `docs/20-donusum-plani.md` sürüm 5 (K2). ADR-060.

**Amaç:** Modüller birbirinin tablosuna ve iç koduna değil, `contract.py`'sine dayansın (B1, B2). Böylece H18, H19,
H20 ve M1–M6 sözleşmenin arkasını taşıyabilir. Dört gözdeki studio ↔ connections döngüsü kırılır. Modüller arası
FK'lar olay + idempotent tüketiciyle değişir.

---

## 1. Bugünkü durum (ölçüldü)

**Tekrarlar:**

| Ne | Kopyalar |
|---|---|
| Kiracı kısıt okuyucusu (`limits_db.py`) | `agent_service`, `rag_service`, `api_bridge` (+ `ingest_worker` `PgLimits`) |
| Servis belirteci denetimi (`require_service`) | `rag_service`, `api_bridge`, `sandbox_service` |
| Modele giden araç çıktısı sınırı (`OUTPUT_LIMIT = 8000`) | `agent_service/adapters/litellm_mcp.py`, `api_bridge/services/bridge.py` |
| `audit_log`'a doğrudan yazım | 7 yer: agent_service (4 adaptör), ingest_worker, hisar_core/limits, portal repository |

**Harness başka modüllerin tablolarında** (§15.1), 8 adaptör:

| Adaptör | Modül → tablo |
|---|---|
| `assistant_store_db.py` | studio: `assistants`, `assistant_versions`, `assistant_collections`, `tenant_skills`, `tenant_skill_versions`, `tenant_agent_settings`, `tenant_general_assistant` |
| `library_db.py` | knowledge: `collections`, `documents`, `chunks` |
| `mcp_db.py` | connections: `mcp_connections`, `mcp_tools`, `tool_rules` |
| `sandbox_domains_db.py` | sandbox: `tenant_sandbox_domains` |
| `tenant_guard_db.py` | platform: `tenants` |
| `file_store`, `mcp_db`, `pending_actions_db`, `webhooks_db` | platform: `audit_log` |

**Dört göz döngüsü:** `change_requests` ve dört göz bayrakları (`tenant_publish_rules.four_eyes_*`) studio'nun
tablolarında. connections (yazma aracı açma, araç kuralları) bunları okuyor. Studio'nun onay servisi de onaylanınca
connections'ın işlemini çağırıyor.

**Modüller arası FK'lar** (canlı DB'den, hepsi `ON DELETE CASCADE`):

| FK | Silinince bugün |
|---|---|
| `assistant_collections` (studio) → `collections` (knowledge) | asistanın koleksiyon bağı silinir |
| `conversations` (conversations) → `assistants` (studio) | asistanın konuşmaları silinir |
| `conversations` → `collections` (knowledge) | koleksiyonla açılan konuşmalar silinir |
| `message_feedback` (conversations) → `assistants` | geri bildirim silinir |
| `message_feedback` → `collections` | geri bildirim silinir |

`tenants` ve `users`'a giden 36 FK K2(b) gereği kalır (platform çekirdeği istisnası).

## 2. Adımlar

Her adım ayrı commit; her adımda tam takım yeşil.

### Adım 1 — Sözleşme iskeleti ve platform sözleşmesi
- `backend/modules/<m>/contract.py`: platform, knowledge, studio, connections, sandbox, harness. İçerik: Protocol'ler,
  veri tipleri, olaylar. Yalnızca stdlib ve `hisar_core` import eder. **İstisna (TL, 2026-10-13: "uygundur"):**
  Agent Protocol tipleri (`langgraph_sdk.schema`) sözleşmede kullanılabilir; ajan katmanında hazır standart önce. §15.9 testleri (B2, katman yönü, boyut) bu
  dosyalara uygulanmaya başlar.
- **platform sözleşmesi:**
  - `TenantLimits` (`get`, `effective`);
  - `AuditLog.append`;
  - `TenantGuard` (kiracı durumu ve LiteLLM takımı);
  - `TenantDirectory.tenant_ids`;
  - `require_service`.
- **Tekrarların kalkması:**
  - üç `limits_db.py` ve `PgLimits` tek uygulamaya iner;
  - üç `require_service` tek fonksiyona iner;
  - `OUTPUT_LIMIT` connections sözleşmesine taşınır;
  - `audit_log`'a doğrudan yazan 7 yer `AuditLog`'a geçer. Yazım, çağıranın transaction'ında kalır (denetim kaydı
    işlemle birlikte geri alınır).
- Uygulamanın yeri: **K1**.

### Adım 2 — Genel onay sözleşmesi (platform)
- `platform.contract.Approvals`:
  - `propose(kind, target, payload, fingerprint, summary)` → istek kaydı + diğer yöneticilere bildirim işi;
  - `decide(request, approve | reject, note)`;
  - `pending` / `list`;
  - `required(kind)`: bu tür için dört göz açık mı.
- **İşlem uygulayıcıları:** her modül kendi türü için `dependencies.py`'de kaydeder (`assistant_publish`,
  `skill_publish`: studio; `mcp_write_tools`, `tool_rules`: connections). Platform modülleri bilmez; döngü kırılır.
- **Tablolar:**
  - `change_requests` §2'de platforma geçer;
  - dört göz bayrakları **K2**'ye göre platform tablosuna (`tenant_approval_rules`, göç 0046) taşınır.
- §7.9 gereği geriye uyumlu: yeni tablo eklenir ve veri kopyalanır, kod yeni tabloyu okur. Eski sütunlar bir sonraki
  aşamanın göçünde silinir (§15'e geçiş kaydı).

### Adım 3 — FK'lar → olay + idempotent tüketici (K2a)
- Olaylar knowledge ve studio sözleşmesinde tanımlanır:
  - `knowledge.CollectionDeleted(tenant_id, collection_id)`;
  - `studio.AssistantDeleted(tenant_id, assistant_id)`.
- **Taşıma:** silme işlemiyle aynı transaction'da, tüketici başına bir DBOS işi (B4: "DBOS ile veriyle aynı
  transaction'da kuyruklanan iş akışı"). Kuyruk `events`, portal-api süreç içi işçisi.
- **Tüketiciler** (sahip modülün `workflows/<modül>/` dizininde, iş kimliği = olay kimliği, iki kez gelse de sonuç
  aynı):
  - studio: `assistant_collections` bağını siler;
  - conversations: o asistanın / koleksiyonun konuşmalarını ve geri bildirimlerini siler (**K3**).
- **Sıra:**
  1. tüketiciler ve olay yayını;
  2. okuma yolları silinmiş kaydı gösteremez (silme ile tüketici arasındaki kısa aralıkta silinen koleksiyon asistanda
     görünmez, aramaya girmez);
  3. 5 FK'yı kaldıran göç (0047).
- **FK'sız bütünlüğün önlemleri (TL, 2026-10-13):**
  - **Yazarken denetim:** başka modülün kaydına bağ yazan her işlem (asistana koleksiyon bağlama, konuşma açma,
    geri bildirim) önce sahibin sözleşmesine sorar (`knowledge.Library.exists`, `studio.AssistantCatalog.exists`);
    yoksa `not_found`. Yarış penceresi milisaniyelere iner.
  - **Tutarlılık göstergesi:** `hisar_dangling_references{reference}` — başka modüldeki silinmiş kayda işaret eden
    bağ sayısı (beklenen 0), sahip modüllerin sözleşmeleriyle sayılır; alarm `DanglingReferences` (> 0, 30 dk).
    Kendiliğinden silmez (süpürücüyle kapatmak yama olur); görünür kılar, kök neden aranır.

### Adım 4 — Okuma sözleşmeleri, harness sözleşmesi, pazaryeri genişleme noktaları (güncellendi, TL 2026-10-13)

Üç alt adım, üç commit.

**4a — Okuma sözleşmeleri.** Harness'in bugünkü portları zaten Protocol. Uygulamaları harness'in içinde duruyor ve başka
modüllerin tablolarını okuyor (§15.1). Port tanımları sahip modülün sözleşmesine, Postgres uygulamaları sahip modülün
`modules/<m>/adapters/` dizinine taşınır. Harness yalnızca sözleşmeyi bilir; uygulama bağlamada enjekte edilir.

| Bugünkü port (harness) | Sözleşme | Uygulama |
|---|---|---|
| `AssistantStore` (`assistant_store_db.py`: asistan, sürüm, bağlı koleksiyon, skill, ajan ayarları, genel asistan) | `studio.AssistantCatalog` | `modules/studio/adapters/` |
| `DocumentLibrary` (`library_db.py`: koleksiyon, doküman, parça) | `knowledge.Library` | `modules/knowledge/adapters/` |
| `McpDirectory` (`mcp_db.py`: bağlantı, araç, kurum kuralı) | `connections.ToolCatalog` | `modules/connections/adapters/` |
| `SandboxDomains` (`sandbox_domains_db.py`) | `sandbox.SandboxPolicy` | `modules/sandbox/adapters/` |

- Sonuç: `agent_service`'in §15.1 taban satırlarının hepsi silinir. Harness'te başka modülün tablosu kalmaz.
- Her sözleşmenin testi `tests/contracts/<m>/` altında, sağlayıcı ve kullanıcı tarafı (harness'in dayandığı
  davranış). Mevcut DB testleri oraya taşınır.

**4b — Pazaryeri genişleme noktaları** (`docs/planlar/MP.md` §6):
- **`harness.contract.AgentSource`** ve kaynak kayıt defteri. Harness ajanı "kaynak + kimlik" ile çözer
  (`assistant:<slug>` → studio kaynağı). İlk ve tek uygulama studio'nun `AssistantCatalog`'u. Pazaryeri ikinci kaynak
  olarak eklenecek; harness değişmeyecek.
- **Çözülmüş ajan tipi** (`ResolvedAgent`): tanım, koleksiyonlar, skill anlık görüntüsü, yapılandırma değerleri ve
  `sealed` işareti. Mühürlüyse harness içeriği loglamaz, izlere ve değerlendirme ayrıntısına vermez. Bugün hiçbir
  kaynak mühürlü değil; yol ve testi var.
- **Yapılandırma şeması tipleri** (`ConfigSchema`, `ConfigField`, alan türü kayıt defteri: `text`, `number`,
  `boolean`, `select`; `collection` ve `connection` türleri kiracının kayıtlarıyla doğrulanır). Değerleri doğrulayan
  tek fonksiyon ve testi.
- **Mimari test:** müşteriye dönen API şemaları (`*/api/schemas.py`) mühürlü tanım tipini ya da içerik alanlarını
  taşıyamaz.

- **Uygulama notu (TL: "LangChain ve LangGraph standartlarını uygula, önce kullandığımız kütüphanelerle çöz"):**
  - `ResolvedAgent` Agent Protocol tipi değildir: harness'in içinde kalan, çalıştırmaya hazır ajandır (tanım,
    koleksiyonlar, skill'ler, mühür). Ortak alanlar (`assistant_id`, `name`, `version`, `context`) Agent Protocol
    adlarını taşır. Dışarı dönen biçim (`Assistant`, `Run`) 4c'de doğrudan `langgraph_sdk.schema`'dır; mühürlü tanım
    o biçime hiç girmez.
  - Yapılandırma değerleri LangGraph'ın `context` kavramıdır. Şemadan Pydantic modeli kurulur; doğrulama ve
    JSON Schema (`context_schema`) ondan gelir. `jsonschema` gerekmedi.
  - Mühürlü ajanda bugün uygulanan kural: `kod_calistir` adımında kod ve çıktı gösterilmez. İçerik zaten
    loglanmıyor ve iz tutulmuyor (LiteLLM `turn_off_message_logging`). Model üzerinden talimat sızdırma koruması MP
    aşamasında.

**4c — Harness sözleşmesi (koşu) ve HTTP taşıması** (ayrıntı TL onaylı, 2026-10-13: "uygundur başla"; ilke: "önce hazır
çözüm", LangGraph Agent Protocol + `langgraph_sdk`):
- **Bugün:** portal ajanı OpenAI uyumlu `/v1/chat/completions` ile çağırıyor. Adımlar, kaynaklar, onay ve dosyalar
  `metadata` ve özel `hisar` akış parçalarıyla taşınıyor; SSE'yi elle ayrıştıran ~250 satırlık istemci var.
- **Sözleşme `harness.contract.Runs`** (K4: yalnızca bugün kullanılan uçlar, durumsuz koşu):
  - `wait(ctx, assistant_id, input, command=None) -> RunOutput` ve `stream(...) -> AsyncIterator[StreamPart]`.
  - Tipler `langgraph_sdk.schema`'dan: `StreamPart`, `RunStatus`, `Command`. Onaylı yazma kararı LangGraph'ın
    standart devam biçimiyle gider: `command={"resume": {"action_id", "decision"}}`.
  - `RunContext` (kanal, değerlendirme kipi, sahte araç ortamı, ekler) Agent Protocol'ün `context` alanında.
  - `get` ve `cancel` bugün portalda kullanılmıyor; ihtiyaç doğunca (H19 / H20) eklenir.
- **Sunucu (agent-service):** iç Agent Protocol uçları `POST /runs/wait` ve `POST /runs/stream`.
  - Akış kipleri: `messages-tuple` (metin), `custom` (adım), `values` (son durum: cevap, kaynaklar, adımlar, onay,
    dosyalar, bulunamadı, kullanım). Hata `event: error`.
  - Mevcut `AgentRunner`'ı çağıran ince bir router. Anahtar ve istek kimliği bugünkü gibi.
  - Sunucu tarafında hazır ürün (LangGraph Platform / `langgraph-api`) kullanılmaz: lisansı ve işletimi yığında
    yok (§8). Uçlar Agent Protocol OpenAPI biçimine uyar.
- **İstemci (portal):** `AgentServiceClient`, `langgraph_sdk`'ın `LangGraphClient`'ı ile yazılır. Portalın httpx
  havuzu enjekte edilir; anahtar ve istek kimliği istek başına başlıkla geçer. Elle SSE ayrıştırma kalkar; Agent
  Protocol yanıtı portalın `ChatAnswer` / `ChatEvent` tiplerine eşlenir.
- **Kapsam dışı (değişmez):**
  - Müşteri API'si `/v1/chat/completions` ve `/v1/runs` aynen kalır (docs/03).
  - Playground (düz model takma adı, `system` / `temperature`) bir ajan koşusu değil, model çağrısıdır. OpenAI uyumlu
    uçta kalır; portalda ayrı port (`ModelPlayground`) olur.
- **Test:**
  - Sözleşme testi: aynı testler sahte `Runs`'a ve HTTP uygulamasına. HTTP uygulaması, agent-service uygulaması ASGI
    taşımasıyla `LangGraphClient`'a verilerek, sahte koşucuyla sınanır.
  - Bugünkü `agent_client` testleri eşlemeye taşınır.
  - E2E: sohbet, onaylı yazma (mcp), gömme, playground, değerlendirme.

## 3. Hazır çözüm notu
- Olay taşıması: DBOS (H17), kendi outbox tablomuz yok.
- Onay: kendi kodumuz (§6.1 Ç5, iş kuralı). LangGraph `interrupt` yalnızca ajan içi onay içindir (H20); yönetici
  onayı ayrı.
- Agent Protocol: LangChain'in açık şeması (biçim olarak; kütüphane eklenmiyor).

## 4. Yama değildir, çünkü
- Sözleşmenin arkasındaki geçici uygulamalar §15'e kaldırma koşuluyla yazılır: "modülün kendi M / H aşamasında
  taşınır".
- FK'lar olayla değişir. Silme süpürücüyle kapatılmaz.
- Döngü, onay platforma taşınarak kırılır.

## 5. Test
- Her sözleşme için aynı test sahte ve gerçek uygulamaya karşı koşar.
- Olay iki kez gelse de sonuç değişmez.
- Silme sonrası tutarlılık: koleksiyon ve asistan silinince bağlar, konuşmalar ve geri bildirimler gider.
- Tüketici gelmeden önce silinen kayıt okuma yolunda görünmez.
- Yazarken denetim: silinmiş koleksiyona / asistana bağ yazılamaz (`not_found`); tutarlılık göstergesi yetim bağı sayar.
- Onay:
  - kendi isteğini onaylayamaz;
  - hedef değişince istek `stale` olur;
  - bayrak kapalıyken işlem doğrudan uygulanır;
  - uygulayıcı bilinmeyen türde hata verir.
- `modules/*` mimari testleri: B2, katman, boyut, tablo sahipliği.
- Mevcut takım değişmeden geçer.
- **E2E (yalnızca dokunulan kısımlar):** `four-eyes`, `collections`, `assistants`, `sohbet`.

## 6. Anayasa ve belgeler
- §2: `change_requests` ve onay bayrakları platforma; platform çekirdeği FK istisnası (`tenants`, `users`).
- §15:
  - 15.1 ve 15.2 taban satırları sözleşme uygulamalarına taşınır;
  - yeni geçiş kayıtları (geçici uygulamalar, eski sütunlar).
- §17.1 kapanır. ADR-060. docs/02 (göçler 0046–0047), docs/03 (değişen hata kodu yok).

## 7. TL kararları

| # | Konu | Seçenekler | Öneri |
|---|---|---|---|
| K1 | Sözleşme uygulamalarının yeri | (a) **`modules/<m>/`**: sözleşme + Postgres uygulaması modülün kendi dizininde; süreçler oradan bağlar. Tek uygulama, kopya yok.<br>(b) Yol haritasındaki gibi her sürecin `adapters/` dizininde geçici uygulama. | **(a).** (b), kısıt okuyucusu gibi birden çok sürecin kullandığı sözleşmede kopyaları geri getirir. (a) M aşamalarının başlangıcını öne alır ama yalnızca sözleşme ve onun Postgres uygulaması taşınır; servisler ve API yerinde kalır. |
| K2 | Dört göz bayrakları | (a) **Platform tablosu** `tenant_approval_rules` (göç + veri kopyası; eski sütunlar sonraki aşamada silinir).<br>(b) Studio tablosunda kalır, platform studio sözleşmesinden okur. | **(a).** (b)'de platform studio'ya bağımlı olur; döngü yer değiştirir. |
| K3 | Koleksiyon / asistan silinince konuşmalar | (a) **Bugünkü gibi silinir** (tüketici siler).<br>(b) Konuşma kalır, bağ boşalır ("asistan silinmiş" görünür). | **(a).** Davranış değişikliği bu aşamanın işi değil; (b) ürün kararı, ayrıca sorulur. |
| K4 | Harness sözleşmesinin kapsamı | (a) **Bugün kullanılan uçlar**: asistan, koşu (oluştur / bekle / akış / oku / iptal), thread okuma, `RunContext`.<br>(b) Agent Protocol'ün tamamı (store, thread arama…). | **(a).** Kullanılmayan uç kod ve test yükü; H20 ihtiyaç doğarsa genişletir. |

## 8. Boyut ve sıra
L. Dört adım, dört commit. Her adımın sonunda kısa durum raporu verilir; plan dışına çıkmak gerekirse durulur ve
sorulur.
