# AP — Agent Protocol'ün tam yüzeyi (plan taslağı)

**Durum: kapandı (TL, 2026-10-13: "AP aşamasını kapat"). Yapılan: adım 0–2. Kalan iş H20'de (§8).** ADR-063. İstek (TL): "Thread, checkpoint ve webhook gibi alanlar … bunu da planla,
bunu da hazır edelim." İlke: ajan katmanında önce LangChain / LangGraph'ın hazır çözümü ve standardı.

## 1. Bugün

- HS 4c ile portal, asistan koşusunu Agent Protocol'ün **durumsuz koşu** uçlarıyla yapıyor: `POST /runs/wait` ve
  `POST /runs/stream`. İstemci `langgraph_sdk`, tipler `langgraph_sdk.schema`.
- Thread, arka plan koşusu, koşu başına webhook, checkpoint alanları, store ve cron gelirse sunucu 422 döner.
- Müşterinin API'si Hisar'a özgü: `/v1/chat/completions` (OpenAI uyumlu) ve `/v1/runs` (ADR-046). Müşteri
  `langgraph_sdk` ile Hisar'a doğrudan bağlanamıyor.
- Altyapının çoğu zaten var, yalnızca Agent Protocol biçiminde değil:

| Agent Protocol | Bizde bugün |
|---|---|
| Thread durumu, geçmişi | harness checkpointer (`agent_checkpoint*`, kiracı başına, ADR-044); sohbet geçmişi conversations modülünde |
| Arka plan koşusu (oluştur / oku / listele / iptal / bekle / akış) | `/v1/runs` + `api_runs` + runs-worker (DBOS kuyruğu) |
| Koşu bitince bildirim | kurumun kayıtlı webhook'ları (`tenant_webhooks`, imzalı, webhook-egress) |
| Asistan arama / okuma / şema | `AgentSources` + `ConfigSchema` → JSON Schema (HS 4b) |
| Store (uzun süreli bellek) | yok |
| Cron (zamanlanmış koşu) | yok (yol haritası: otonom iş akışları, 2028) |

## 2. Hazır çözüm değerlendirmesi (§6)

| Aday | Sonuç |
|---|---|
| LangGraph Agent Server (`langgraph-api`, LangGraph Platform) | **Kullanılmaz.** Sunucu çalışma zamanı MIT değil; üretimde kendi barındırmada kurumsal lisans anahtarı istiyor (topluluk kaynakları; resmî koşullar sözleşme öncesi teyit edilir). Ayrıca kendi veritabanı şemasını, kimlik doğrulamasını ve kuyruğunu getirir: kiracı süzgeci + RLS, mühürlü ajan, modül tablo sahipliği ve DBOS kararımızla çakışır. |
| Aegra (Apache-2.0, LangGraph SDK uyumlu açık sunucu) | **Kullanılmaz, başvuru olarak okunur.** Aynı sebep: kendi şeması ve kimliği; modüler monolitin sahiplik kurallarına oturmaz. |
| Agent Protocol deposu (MIT): OpenAPI tanımı (0.1.6) + üretilmiş Python sunucu iskeleti | **Kullanılmaz (TL, 2026-10-13).** Bu tanım `langgraph_sdk`'ın konuştuğu LangGraph Server API'den farklı (`/agents` ve `capabilities`, `/runs/wait` yanıtı `{run, values, messages}`, hata gövdesi). Biz LangGraph Server API'yi izleriz; uyum kanıtı SDK'nın kendi çağrıları. **Tetikleyici:** LangChain dışı bir istemci Agent Protocol tanımıyla bağlanmak isterse `/agents` uçları o zaman eklenir. |
| `langgraph_sdk` (MIT) | **İstemci ve tipler**; uyum testi bununla (her uç SDK'nın kendi çağrısıyla sınanır). |
| LangGraph `PostgresStore` (`langgraph-checkpoint-postgres`, MIT) | Store yapılırsa bu kullanılır (yeni bağımlılık, TL kararı; K6). |

Sonuç: **sunucu uçları bizim** (ince router'lar, mevcut servislerin önünde); **biçim LangGraph Server API'nin
(`langgraph_sdk`'ın konuştuğu), tipler, istemci ve uyum testi SDK'nın.**

## 3. Kapsam

### 3.1 Asistanlar (`/assistants/search`, `/assistants/{id}`, `/assistants/{id}/schemas`)
- Kaynak `AgentSources` (HS 4b). Yanıt `Assistant` biçimi: `assistant_id`, `name`, `version`, `context`,
  `metadata`, `description`.
- `schemas.context_schema` = `ConfigSchema`'nın JSON Schema'sı. Mühürlü ajanın tanımı hiçbir alana girmez (4b mimari
  testi bu uçları da kapsar).
- Yazma uçları (`POST /assistants`, `PATCH`) **yok**: asistan studio'da yönetilir (yayın, dört göz, değerlendirme).

### 3.2 Thread'ler (`/threads`, `/threads/search`, `/threads/{id}`, `/threads/{id}/state`, `/threads/{id}/history`, `DELETE`)
- **Thread = konuşma.** Kimlik ve iletiler conversations modülünün (sahip o, B1); harness'in checkpoint'i
  thread'in yürütme durumudur (onay bekleyen işlem, ara adımlar).
- conversations sözleşmesine `Threads` eklenir: oluştur, oku, ara, sil, ileti ekle. Sahip: portal kullanıcısı ya da
  API anahtarı (yeni sütun `owner_kind`, göç). Bugünkü portal konuşmaları değişmeden thread olarak görünür.
- `state` = son iletiler + bekleyen onay (`interrupts`); `history` = checkpoint listesi, **yalnızca özet**
  (adım adları, zaman); ara içerik dökülmez (kural 4).
- Thread silinince checkpoint'ler olayla silinir (`conversations.thread_deleted` → harness tüketicisi; HS 3 deseni).
- `copy` ve `PATCH /threads/{id}/state` (durumu elle yazma) **yok**: denetlenemeyen geçmiş yazımı.

#### Adım 2 ayrıntısı (TL onaylı, 2026-10-13: "uygundur")
- **Göç 0050 (`conversations`):**
  - `user_id` boş olabilir; yeni `owner_key_ref` (API anahtarının izi, `api_runs` ile aynı). Tam olarak biri dolu
    (CHECK). Bugünkü portal konuşmaları değişmez.
  - `target_kind`'a `none`: SDK thread'i asistansız açar; ilk koşu asistanı bağlar, başka asistanla koşu 409
    `thread_assistant_mismatch` (adım 3).
  - `metadata jsonb` (≤ 4 KB, düz anahtar-değer): Agent Protocol araması `metadata` ile süzer.
- **conversations sözleşmesi `Threads`:** `create`, `get`, `search` (metadata, durum, sayfa, sıra), `count`,
  `update_metadata`, `delete`, `messages`. Sahip `ThreadOwner` (kullanıcı ya da anahtar izi); her çağrı sahibe
  süzülür (başkasının thread'i 404). Postgres uygulaması `modules/conversations/adapters/`, sahte + sözleşme testi.
- **Uçlar (agent-service):** `POST /threads`, `POST /threads/search`, `POST /threads/count`,
  `GET / PATCH / DELETE /threads/{id}`, `GET /threads/{id}/state`, `POST /threads/{id}/history`.
  - Kim (TL, 2026-10-13: daraltma "evet, devam et"): yalnızca API anahtarı (sahip `owner_key_ref`); thread uçları
    adım 2'de iç ağdan açık, dışarı açma adım 4'te (Traefik). Portal sohbet ve gömme anahtarı 404: portal
    konuşmaları portalın kendi API'sinde kalır. **Tetikleyici:** portal ön yüzü SDK'ya geçerse platform
    sözleşmesine Keycloak kimliği → kullanıcı eşlemesi eklenir, portal konuşmaları thread olarak görünür.
  - `values` = `{messages}` (sahibin kendi iletileri); `status` = `idle` (onay bekleyen işlem `interrupted`
    olarak adım 3'te, koşu bağlanınca).
  - `history` = her asistan cevabından sonraki durum (ileti dizisi), en yeni önce. `checkpoint_id` iletinin sırası.
    LangGraph'ın iç checkpoint'leri (ara adımlar) dökülmez.
  - `PATCH` yalnızca `metadata`; `copy`, `prune`, `update_state` 422 / yok (K4).
  - Silme: konuşma + iletileri + ekleri (bugünkü portal silmesi); onay bekleyen işlem ve checkpoint olayla
    (`conversations.thread_deleted` → harness tüketicisi, adım 3 ile birlikte).
- **Kısıt:** `threads_per_key` (1.000; anahtar başına açık thread). Saklama: mevcut `conversation_retention_days`.
- **Test:** sözleşme testi (sahte + Postgres: sahiplik, metadata araması, sayfa), uyum testi
  (`client.threads.*` → gerçek agent-service), DB (RLS, anahtar sahipliği), E2E: portal sohbet geçmişi değişmeden.

### 3.3 Thread koşuları ve arka plan koşusu
- `POST /threads/{id}/runs` (arka plan), `/runs/wait`, `/runs/stream`, `GET /threads/{id}/runs`,
  `GET …/runs/{run_id}`, `POST …/cancel`, `GET …/join`, `GET …/stream` (yeniden bağlanma), `DELETE`.
- Arka plan koşusu mevcut `RunService` + runs-worker (DBOS) üstüne. `multitask_strategy`: `reject` (varsayılan) ve
  `enqueue`; `interrupt` / `rollback` yok.
- Onay: koşu `interrupted` durumunda durur; devam `command.resume` (4c'deki biçim).
- Durumsuz koşuda `on_completion`: `delete` (varsayılan) ya da `keep`.

- **Son kullanıcı ölçümü (TL, 2026-10-13; isteğe bağlı):** müşteri tüketimi kendi son kullanıcısına göre ölçmek
  isterse koşuda / thread'de `metadata.user_id` (OpenAI uyumlu uçta `user`) gönderir; istemezse göndermez, hiçbir
  şey değişmez. Gönderilirse koşu kaydına yazılır, LiteLLM'e son kullanıcı olarak geçer (sürümde doğrulanır),
  kullanım raporu ona göre kırılır. Yalnızca raporlama: erişimi belirlemez (sahip yine anahtar). Takma ad önerilir
  (e-posta / TCKN değil); biçim ve uzunluk sınırlı, loglanmaz. Aynı adımda koşu kaydına anahtarın izi eklenir.

#### Adım 3 ayrıntısı (geçersiz — yerine §8; aşağıdaki A yöntemi TL tarafından reddedildi)
- **Thread'de koşu:** thread'in iletileri (conversations `Threads.messages`) + yeni girdi → bugünkü ajan döngüsü
  (durumsuz) → soru ve cevap thread'e eklenir (`Threads.append`, yeni). Asistan, LangGraph sunucusunun geleneğiyle
  thread metadata'sına bağlanır (`assistant_id`, `graph_id`); başka asistanla koşu 409 `thread_assistant_mismatch`.
- **Koşu kaydı (göç 0051, harness):** `api_runs`'a `thread_id`, `end_user`, `key_sealed` (aşağıda);
  `assistant_runs`'a `key_ref`, `end_user`. Durumlar Agent Protocol'e eşlenir: queued → pending, running →
  running, requires_action → interrupted, completed → success, failed → error, cancelled → interrupted.
- **Arka plan koşusu DBOS ile (K-A):** iş yalnızca koşu kimliğini taşır (§2). Müşterinin anahtarı (LiteLLM harcaması
  onun anahtarına yazılsın) koşu bitene kadar `api_runs.key_sealed`'da SecretBox ile şifreli durur, bitince silinir.
  Kuyruk `agent-runs` (runs-worker), bölüm = thread: bir thread'de aynı anda tek koşu.
- **`multitask_strategy`:** `reject` (varsayılan; thread meşgulse 409 `thread_busy`), `enqueue` (thread
  bölümünde sıraya girer; yalnızca arka plan).
- **Onay:** koşu `interrupted`, thread `interrupted`; devam `command.resume` ile yeni koşu. Thread durumu son koşudan
  (idle / busy / interrupted / error).
- **Uçlar:** `POST /threads/{id}/runs` (arka plan), `/threads/{id}/runs/wait`, `/threads/{id}/runs/stream`,
  `GET /threads/{id}/runs`, `GET …/runs/{run_id}`, `POST …/cancel` (yalnızca `action=interrupt`), `GET …/join`,
  `GET …/runs/{run_id}/stream` (yeniden bağlanma, K-B), `DELETE …/runs/{run_id}`; durumsuz arka plan `POST /runs`
  (geçici thread, `on_completion=delete`).
- **Yeniden bağlanma (K-B):** metin parçaları saklanmaz (içerik birikmesin); bağlanan istemci koşunun adımlarını
  (`custom`), son durumu (`values`) ve `end`'i alır. `stream_resumable=true` 422.
- **Thread silme:** `conversations.thread_deleted` olayı → harness tüketicisi koşuları, bekleyen onayları ve
  checkpoint'leri siler (HS 3 deseni).
- **Son kullanıcı ölçümü (isteğe bağlı):** `metadata.user_id` (OpenAI uyumlu uçta `user`), biçim
  `[A-Za-z0-9._:-]{1,64}` (e-posta girmesin); koşu kayıtlarına ve LiteLLM'e son kullanıcı olarak (LiteLLM 1.103'te
  canlı doğrulanır); kullanım API'sinde son kullanıcıya göre kırılım.
- **Kısıt:** `background_runs_per_tenant` (eşzamanlı arka plan koşusu, 10).
- **Test:** sözleşme (`Threads.append`, harness koşu deposu), uyum (`client.runs.*` → gerçek agent-service; DBOS'lu
  arka plan DB testinde), kurtarma (işçi öldürülünce koşu sürer), E2E: SDK ile thread → koşu → onay → devam.

### 3.4 Webhook
- Koşu başına `webhook` adresi **yalnızca kurumun kayıtlı ve etkin webhook'larından biri** olabilir; başka adres
  422 (SSRF ve gizli kanal riski; imza ve egress bugünkü yoldan). Bildirim biçimi Agent Protocol'ün `Run` nesnesi.

### 3.5 Checkpoint alanları
- `checkpoint` / `checkpoint_id` ile geçmiş bir noktadan dallanma, `interrupt_before` / `interrupt_after`:
  **yok** (422). Hata ayıklama gücüdür; mühürlü ajanın iç adımlarını açar ve denetim izini dallandırır.
- `durability`, `stream_subgraphs`: yok sayılır. `stream_resumable`: 3.3'teki yeniden bağlanmayla desteklenir.

### 3.6 Store ve cron
- **Store:** ürün kararı (ajan belleği, kişisel veri, saklama süresi, KVKK). Bu aşamada **yok**; tetikleyici "bellek
  özelliği kararı" (K6).
- **Cron:** otonom iş akışlarının parçası (yol haritası, 2028). Bu aşamada **yok** (K7).

### 3.7 Dışarı açma
- Agent Protocol uçları API anahtarıyla **müşteriye açılır**: `https://<api-host>/agent/…` (Traefik'te ayrı önek).
  Müşteri `langgraph_sdk` ile `get_client(url=…/agent, api_key=…)` diye bağlanır.
- Portal aynı uçları iç ağdan kullanmayı sürdürür.
- `/v1/chat/completions` ve `/v1/runs` kalır; kaldırılması ayrı bir karar (K8).

## 4. Sınırlar, güvenlik, kısıtlar
- Her uç kiracı süzgeci + RLS; thread ve koşu yalnızca sahibine (kullanıcı ya da anahtar) görünür.
- İçerik loglanmaz; thread geçmişi özet.
- Yeni kısıtlar `limits.toml`'da: `threads_per_key` (sınır), `thread_ttl_days` (saklama), `background_runs_per_tenant`
  (eşzamanlı), `run_list_page_max`.
- Hata kodları docs/03 + `errors.ts`.

## 5. Test
- **Uyum testi:** her uç `langgraph_sdk`'ın kendi çağrısıyla (`client.threads.*`, `client.runs.*`,
  `client.assistants.*`) gerçek agent-service uygulamasına karşı (`tests/conformance/`).
- Sözleşme testleri: conversations `Threads` (sahte + Postgres), harness `Runs` genişlemesi (sahte + HTTP).
- DB: kiracı ayrımı, sahiplik, thread silmede checkpoint temizliği.
- E2E: `langgraph_sdk` ile müşteri senaryosu (thread → koşu → onay → devam → webhook) ve portal sohbetinin
  değişmediği.

## 6. Yol haritasında yeri
HS kapanışından hemen sonra, H18'den önce. Gerekçe: koşu sözleşmesi HS'de kuruldu; H20 harness'in içini yeniden
yazarken (api_runs + assistant_runs birleşmesi, dayanıklı koşu) bu uçlar sözleşmenin arkasında değişmeden kalır.

Adımlar (her biri ayrı commit, plan → TL onayı → kod):
0. HS kalıntısı: `tenant_publish_rules.four_eyes_*` sütunları göçle silinir (§15.21, §7.9).
1. Asistan uçları + uyum testi altyapısı (`tests/conformance/`, `langgraph_sdk` çağrılarıyla).
2. conversations `Threads` sözleşmesi + göç + thread uçları (state, history).
3. Thread koşuları ve arka plan koşusu (RunService üstüne), join / yeniden bağlanma.
4. Webhook (kayıtlı adres), dışarı açma (Traefik `/agent`), docs/03, ADR-063.

## 7. TL kararları

| # | Karar | Seçenekler | Öneri |
|---|---|---|---|
| K1 | Sunucu | (a) Kendi ince uçlarımız + standart biçim / istemci / uyum testi. (b) LangGraph Agent Server. (c) Aegra. | **(a).** (b) lisans ve şema; (c) şema ve sahiplik. |
| K2 | Thread'in sahibi | (a) conversations (thread = konuşma), checkpoint harness'te. (b) harness'te yeni thread tablosu. | **(a).** Sohbet geçmişi zaten orada; iki kopya olmaz. |
| K3 | Koşu başına webhook | (a) Yalnızca kayıtlı adres. (b) Her adres (egress üstünden). | **(a).** |
| K4 | Checkpoint dallanma, interrupt_before/after, state yazma, copy | (a) Yok. (b) Yalnızca kurumun kendi (mühürsüz) ajanında. | **(a).** Gerekirse sonra (b). |
| K5 | `multitask_strategy` | (a) `reject` + `enqueue`. (b) Dördü. | **(a).** |
| K6 | Store | (a) Bu aşamada yok; bellek kararıyla `PostgresStore`. (b) Şimdi `PostgresStore`. | **(a).** |
| K7 | Cron | (a) Yok (otonom iş akışlarıyla). (b) Şimdi. | **(a).** |
| K8 | Müşteriye açma | (a) `/agent` önekiyle açılır; `/v1/runs` kalır. (b) Yalnızca iç. | **(a).** Müşteri standart SDK'yla bağlanır. |
| K9 | Sıra | (a) HS'den sonra, H18'den önce. (b) H20'nin içinde. | **(a).** |

## 8. Kapanış (TL, 2026-10-13)

AP adım 0–2'de kapandı. Adım 3 için yazılan ayrıntı (thread koşusunu bizim katmanımızla, iletileri yeniden oynatarak
yürütmek — "A") **reddedildi**: LangGraph'ın kendi pratiği izlenir ("B"): thread durumu checkpointer'da, onay
`interrupt()` + `Command(resume)`, akış `graph.astream`, dayanıklı koşu DBOS. Bu iş H20'nin ajan katmanı yeniden
yapısıyla aynı iş olduğundan H20'ye taşındı (docs/20 H20 madde 3). Sıra H18 → H19 → H20 kalır.

- **Kalan ve geçerli:** asistan uçları (adım 1), thread kaydı (adım 2; thread = konuşma, sahibi API anahtarı).
- **H20'de değişecek:** adım 2'deki `state` / `history` iletilerden üretiliyor; checkpointer'dan okunacak.
- **Checkpointer:** resmî `langgraph-checkpoint-postgres` paketi, kiracı ayrımı onun üstüne (TL kararı "a").
  H20'den önce ayrı adım olarak (ayrı plan).
