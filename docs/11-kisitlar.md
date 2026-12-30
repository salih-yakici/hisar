# Kısıtlar

Mimari tam kapsamlı: RAG ve ajan katmanı birinci günden var. Kontrol, kapsamı
daraltarak değil **kısıt koyarak** sağlanır.

Gerekçe: sonradan vana açmak kolay, sonradan mimari eklemek pahalı.

Tüm kısıtlar yapılandırma değeridir, kod sabiti değil. `limits` tablosunda
kiracı bazında saklanır; boş bırakılırsa platform varsayılanı uygulanır.

## Nerede durur, nasıl okunur

| Katman | Yer | Değişiklik yolu |
|---|---|---|
| Kısıt kataloğu (anahtar, kapsam, birim) | `backend/hisar_core/limits/catalog.py` | Kod + PR (yeni kısıt türü) |
| Platform varsayılanı | `infra/limits.toml` | PR — TL onayı + metrik kanıtı (ANAYASA §10); git geçmişi değişiklik kaydıdır |
| Kiracıya özel değer | `limits` tablosu (RLS) | `make limit-set` — 2× kuralı, gerekçe zorunlu, `audit_log`; `make limit-reset` — satırı siler, varsayılana döner (2× kuralı yok: varsayılan PR ile onaylı) |

- Etkin değer = kiracı değeri ?? platform varsayılanı. Okuma `LimitsService.get(tenant_id, key)`.
- **Kapsam:** `tenant` kısıtları kiracı bazında değiştirilebilir; `global` kısıtlar
  (aktif kiracı sayısı, GPU rekabeti, giriş hız sınırı) yalnızca platform
  varsayılanından okunur, kiracı değeri reddedilir.
- Uygulama açılışında `limits.toml` katalogla birebir doğrulanır: eksik, fazla veya
  negatif değer varsa servis başlamaz.
- Birimler anahtar adındadır: `_bytes`, `_s`, `_ms`, `_per_minute` ...

### Anahtar → uygulama noktası

| Anahtar | Kapsam | Varsayılan | Uygulama noktası | Aşama |
|---|---|---|---|---|
| `active_tenants` | global | 0 (sınırsız, karar 2026-10-06) | onay (portal-api CLI / ops-api); 0 = sınırsız, >0 ise dolunca `capacity_full` | 1.1 |
| `collections_per_tenant` | tenant | 10 | portal-api `POST /collections` | 1.3 |
| `documents_per_collection` | tenant | 500 | portal-api yükleme | 1.3 |
| `document_max_bytes` | tenant | 52 428 800 (50 MB) | portal-api yükleme | 1.3 |
| `chunks_per_tenant` | tenant | 200 000 | ingest-worker | 1.3 |
| `archive_max_unpacked_bytes` | global | 268 435 456 (256 MB) | portal-api yükleme + Excel içe aktarma, ingest-worker (açmadan, `archive_too_large`) | **güvenlik 2026-10 — uygulanıyor** |
| `archive_max_members` | global | 10 000 | aynı yerler | **güvenlik 2026-10 — uygulanıyor** |
| `concurrent_ingest_jobs` | global | 1 | ingest-worker: DBOS `knowledge.ingest` kuyruğunun `global_concurrency`'si (H17) | 1.3 |
| `dbos_retention_days` | global | 7 | portal-api `platform.dbos_retention`: biten DBOS iş kayıtları (girdi, çıktı, adımlar) silinir; `audit_log` ayrıdır, silinmez | **H17 — uygulanıyor** |
| `agent_protocol_page_max` | global | 100 | Agent Protocol listelerinde (`/assistants/search`; AP'de thread ve koşu) tek sayfadaki kayıt; üstü 422 | **AP — uygulanıyor** |
| `embed_batch_size` | global | 32 | ingest-worker | 1.3 |
| `embed_batch_pause_ms` | global | 200 | ingest-worker | 1.3 |
| `ingest_pause_queue_depth` | global | 20 | ingest-worker ön kontrolü | 1.3 |
| `request_input_tokens` | tenant | 100 000 | agent-service: modele giden tahmini bağlam en çok min(bu, model `context` − çıktı tavanı − 1024); aşılırsa eski araç çıktıları kısaltılır, sığmazsa `context_too_long` | **ADR-032 — uygulanıyor** |
| `chat_history_tokens` | tenant | 12 000 | agent-service: sohbet geçmişi penceresi — son ileti her zaman, eskiler bütçe dolunca düşer (`metadata.context.history_dropped`) | **ADR-032 — uygulanıyor** |
| `conversation_retention_days` | tenant | 90 | ingest-worker süpürücüsü: son iletisi bundan eski portal konuşmaları silinir | **ADR-032 — uygulanıyor** |
| `conversation_messages_max` | tenant | 100 | portal-api: konuşma başına ileti (`conversation_full`, yeni sohbet başlatılır) | **ADR-032 — uygulanıyor** |
| `conversation_steps_chars` | tenant | 60 000 | portal-api: bir cevabın sohbette saklanan araç adımlarının toplam boyutu (karakter); aşarsa önce sonuçlar (en uzundan), sonra girdiler düşer, adlar kalır. Platform aralığı 0–200 000 (0 = yeni cevapta adım saklanmaz, eskiler kalır) | **KAY — uygulanıyor** |
| `run_detail_allowed` | tenant | 0 | koşu ayrıntısı (KAY, ADR-112): 1 → portal sohbeti ve görev koşularının aranan metni, komutu, bağlı sisteme giden alanları ve sonuçları maskelenip saklanır. **Kurumun kararı** (`analytics.run_detail.settings`); operatör açamaz. Kurulum anahtarı `RUN_DETAIL_ENABLED` ayrıca açık olmalı | **KAY — uygulanıyor** |
| `run_detail_retention_days` | tenant | 30 | koşu ayrıntısının saklama süresi (gün, 7–90). **Kurumun kararı**; operatör uzatamaz. Görev koşusunun kendisi `api_run_retention_days` ile silinir ve ayrıntısı onunla gider: daha uzun değer görevlerde etkisizdir | **KAY — uygulanıyor** |
| `run_detail_text_chars` | tenant | 2 000 | koşu ayrıntısında bir metnin saklanan ham uzunluğu (karakter, 200–2 000); kesim ham metinde, hiçbir değer yarım kalmaz. Üst sınır toplu maskenin yükünden (docs/03 `/internal/mask-batch`) | **KAY — uygulanıyor** |
| `run_detail_run_chars` | tenant | 60 000 | bir koşunun saklanan ayrıntısının toplamı (karakter, 2 000–200 000): en az bir tam metin, en çok 100 tam metin (beş dolu maske isteği) | **KAY — uygulanıyor** |
| `threads_per_key` | tenant | 1000 | API anahtarı başına Agent Protocol thread'i (`thread_limit_reached`, 429); saklama `conversation_retention_days` | **AP — uygulanıyor** |
| `marketplace_enabled` | tenant | 0 | 1: kurum ajan pazaryerinin kataloğunu ve kurulum uçlarını görür; kapalıyken katalog boş, uçlar 404. Bu aşamada hiçbir kurumda açık değil (MP) | **MP — altyapı** |
| `installations_per_tenant` | tenant | 20 | Kurumun kurulu ajan paketi; üstü `installation_limit_reached` (429) | **MP — altyapı** |
| `background_runs_per_tenant` | tenant | 20 | Kuyrukta ve süren arka plan koşusu (`/v1/runs` `background`, thread koşuları); üstü `background_run_limit` (429) | **H20 — uygulanıyor** |
| `chat_attachment_max_bytes` | tenant | 10 MB | portal-api: sohbete eklenen dosya (`document_too_large`) | **ADR-038 — uygulanıyor** |
| `chat_attachments_per_message` | tenant | 3 | portal-api: ileti başına ek | **ADR-038 — uygulanıyor** |
| `chat_attachment_chars` | tenant | 60 000 | portal-api: bir dosyanın metni bunda kırpılır; konuşmanın eklerinin toplamı aşarsa `attachment_budget_full`. agent-service ayrıca model bağlamına sığacak kadar kırpar | **ADR-038 — uygulanıyor** |
| `chat_message_max_chars` | tenant | 60 000 | portal-api: portal sohbetinde bir iletinin metni (kayıtlı ve durumsuz bütün kanallar, Dene dahil); aşarsa 422 `validation_error`. Kayıtlı konuşmada modele giden geçmiş de bu sınırda kırpılır. Platform aralığı 1 000–100 000 (şema tavanı ve saklama sınırı 100 000). Gömülü pencereye uygulanmaz (4 000 sabit). Değerlendirme sorusunda sınır, kurum sınırıyla eval sorusunun şema tavanının (2 000) büyüğüdür; kayıtlı vaka kurum ayarıyla reddedilmez. 6.000 karakteri aşan iletide anlam denetimi baştan ve sondan toplam 6.000 karaktere bakar; kural denetimi (maske, yasak ifade) tamamına. Önerilen varsayılan | **GSA — uygulanıyor** |
| `projects_per_user` | tenant | 20 | portal-api `POST /projects`: kişinin genel sohbette açabileceği proje; dolunca 409 `project_limit_reached`. **0 = kurumda projeler kapalı:** proje uçları 403 `projects_disabled`, veri silinmez (kısıt açılınca geri gelir). Önerilen varsayılan | **KPA — uygulanıyor** |
| `project_instructions_chars` | tenant | 20 000 | portal-api `POST /projects`, `PATCH /projects/{id}`: proje talimatının uzunluğu (karakter); aşarsa 422 `validation_error`. Platform aralığı 0–20 000 (saklama sınırı 20 000; 0 = talimat yazılamaz, yalnızca adlı proje). Değişmeyen talimat düşürülen sınıra takılmaz. Kayıtta metnin tamamı denetlenir: `guard_check_max_chars` bu değerin altındaysa uzun talimat 422 `guard_text_too_long` alır. Bilinen sınır: 6 000 karakteri aşan talimat anlam yargıcında birden çok (20 000'de dört) ayrı karar alır; yanlış alarm ve 503 olasılığı kısa talimattan yüksektir ve yargıcın Türkçe ölçümü yoktur. Önerilen varsayılan | **KPA, PPY — uygulanıyor** |
| `project_prompts_max` | tenant | 20 | portal-api `POST /projects/{id}/prompts`: bir projedeki hazır prompt; dolunca 409 `project_prompt_limit_reached`. Platform aralığı 0–50 (0 = yeni prompt eklenemez, var olanlar kalır). Prompt metninin sınırı `chat_message_max_chars`. Önerilen varsayılan | **PPY — uygulanıyor** |
| `project_shares_max` | tenant | 50 | portal-api `PUT /projects/{id}/shares`: bir projenin paylaşıldığı kişi + grup (bütün kurum sayılmaz); yeni özne eklenirken aşılırsa 422 `validation_error`. Platform aralığı 0–200. **0 = kurumda proje paylaşımı kapalı:** paylaşım uçları 403 `project_sharing_disabled`, var olan paylaşımlar etkisiz ama silinmez. Önerilen varsayılan | **PPY — uygulanıyor** |
| `project_share_search_per_minute` | tenant | 60 | portal-api `POST /projects/share-candidates`: paylaşımda kişi araması, kişi başına dakikada; aşarsa 429 `rate_limited`. Önerilen varsayılan | **PPY — uygulanıyor** |
| `chat_attachments_per_hour` | tenant | 30 | portal-api: kişi başına saatlik ek yükleme (`rate_limited`) | **ADR-038 — uygulanıyor** |
| `request_output_tokens` | tenant | 8 000 | agent-service | **0.4 — uygulanıyor** |
| `agent_max_turns` | tenant | 64 | agent-service: koşu başına araç turu tavanı; asistanın kendi sınırı (sihirbaz › Davranış › Araç turu sınırı, 1–64, varsayılan 8) bunun altında kalır (TB1.3); kaçak döngüye karşı bağlam bütçesi, sandbox oturum süresi | **1.5 — uygulanıyor** |
| `agent_tool_calls_per_run` | tenant | 30 | Koşu başına araç çağrısı (kök ve alt görevlerin toplamı; süren paralel alt görevler anlık sayılmaz); tur sınırı aynı turdaki paralel çağrıları saymaz. Aşan çağrı reddedilir, model elindekiyle cevap verir (çerçevenin `ToolCallLimitMiddleware`'i); 0 = sınırsız (yalnızca operatör). Kurumun kendi aralığı 5–100 (`TENANT_BOUNDS`) | **AM — uygulanıyor** |
| `agent_calls_per_tool` | tenant | 15 | Koşuda aynı aracın çağrısı; döngüyü tur sınırından önce keser, aşan çağrı reddedilir, plan aracı sayılmaz; 0 = sınırsız. Çok sayfa ya da çok hesap isteyen kurum yükseltir | **AM — uygulanıyor** |
| `agent_queue_wait_s` | tenant | 60 | ADR-087: kapı doluysa sohbet / API sırada bekler (sn); 0 = beklemez, hemen `agent_busy` | **uygulanıyor** |
| `agent_queue_wait_background_s` | tenant | 600 | ADR-087: arka plan ve görev koşusu sırada bekler (sn) | **uygulanıyor** |
| `agent_concurrency` | tenant | 30 | Kurumun ortak kapısı (Redis; kopyalar arası): aynı anda kök koşu; alt görev / alt asistan koşunun payından (`delegate_parallel_max`). Önerilen varsayılan; sunucu yük denemesiyle kesinleşir | **1.5 — uygulanıyor** |
| `tool_call_timeout_s` | tenant | 30 | agent-service; bağlı sistem çağrısında en çok 30 sn: model geçidi çağrıyı orada keser (`MCP_CALL_TIMEOUT_S`, CY2); `create_presentation` hariç: o araçta süre docgen istemcisinin süresi (`DOCGEN_TIMEOUT_S` + 5 sn, `Toolbox.timeout_for`; SM) | **1.5 — uygulanıyor** |
| `context_chunks` | tenant | 8 | rag-service `top_k` tavanı | **1.4 — uygulanıyor** |
| `tools_per_assistant` | tenant | 6 | portal-api asistan formu | **1.6 — uygulanıyor** |
| `skills_per_assistant` | tenant | 20 | asistan formu, taslak deneme (kayıtta; düşürmek var olan asistanı bozmaz); ölçümle netleşir | **KA — uygulanıyor** |
| `assistant_prompt_max_chars` | tenant | 20000 | asistan formu, taslak deneme (studio, conversations, harness); portal sihirbazı `/tenants/me`'den okur. Talimat her turda modele gider; uzun yöntem skill'e | **uygulanıyor** (önce kodda sabit 8000) |
| `assistants_per_tenant` | tenant | 20 | portal-api `POST /assistants` (`assistant_limit_reached`) | **1.6 — uygulanıyor** |
| `four_eyes_action_ttl_s` | tenant | 86400 | agent-service: kurum kuralı "İkinci kişi onaylar" eşleşen önerinin ömrü (ikinci kişi sonra bakar; kanalın kendi süresinden kısa olamaz) | **KK-B — uygulanıyor** |
| `mcp_action_ttl_s` | tenant | 900 | agent-service: onay bekleyen yazma işleminin ömrü; sonra `mcp_action_expired` (ADR-040) | **uygulanıyor** |
| `mcp_connections_per_tenant` | tenant | 100 | portal-api `POST /mcp/connections` (`mcp_connection_limit_reached`); H8'de 10 → 100 (ADR-048) | **1.10.8 — uygulanıyor** |
| `skills_per_tenant` | tenant | 30 | portal-api `POST /skills` (`skill_limit_reached`, ADR-045) | **H4 — uygulanıyor** |
| `skill_body_max_chars` | tenant | 20 000 | portal-api skill gövdesi (görev; biçim en çok 1 500) | **H4 — uygulanıyor** |
| `skill_files_max` | tenant | 10 | portal-api skill ek dosyası (`skill_too_large`) | **H4 — uygulanıyor** |
| `skill_total_max_bytes` | tenant | 262 144 | portal-api skill ek dosyalarının toplamı (`skill_too_large`) | **H4 — uygulanıyor** |
| `sandbox_cpu_millis` | tenant | 1 000 | sandbox-service: konteyner CPU'su (tavan 2 000, ADR-042) | **H5 — uygulanıyor** |
| `sandbox_memory_mb` | tenant | 1 024 | sandbox-service: bellek (tavan 2 048) | **H5 — uygulanıyor** |
| `sandbox_pids` | tenant | 128 | sandbox-service: süreç sayısı (tavan 256) | **H5 — uygulanıyor** |
| `sandbox_disk_mb` | tenant | 512 | sandbox-service: çalışma alanı tmpfs (tavan 1 024) | **H5 — uygulanıyor** |
| `sandbox_exec_timeout_s` | tenant | 60 | sandbox-service: tek komut (tavan 300). Kod aracında açılış en çok 60 sn, komut payı en çok 100 sn (CAK adım 3): `tool_call_timeout_s` ile birlikte 100'ün üstüne çıkaran kurumda da komut 100 sn'de kesilir | **H5 — uygulanıyor** |
| `sandbox_session_ttl_s` | tenant | 900 | sandbox-service: oturum ömrü (tavan 1 800) | **H5 — uygulanıyor** |
| `sandbox_concurrency` | tenant | 36 | sandbox-service: kiracı başına açık alan (30 kök koşu + 6 alt asistan ve tarayıcı payı); doluysa kod çağrısı `sandbox_queue_wait_s` kadar bekler, sonra `sandbox_busy` (adım 3). **Platform açık alan tavanının (72) yarısından büyük değer sessizce yarıya kısılır:** 50 yazılsa da 36 uygulanır (adım 4). Açık alan sınırı: yeniden sayım; son duvar: pod kotası = pay + havuz + 8. Önerilen varsayılan | **H5 — uygulanıyor; sıra ve kısma CAK adım 3–4** |
| `sandbox_active_per_tenant` | tenant | 8 | agent-service: kurumda aynı anda açılan ya da komut çalıştıran alan (Redis kapısı); model düşünürken, onayda ve kaydederken yer tutulmaz. Etkin değer en çok `sandbox_active_total` − 1, en az 1. Önerilen varsayılan | **CAK — adım 1 (anahtar); sıra adım 3** |
| `sandbox_active_total` | global | 10 | agent-service: aynı kapının platform toplamı; hiçbir kurum bütün yerleri tutamaz. Adil paylaşım içindir, güvenlik sınırı değildir. Önerilen varsayılan | **CAK — adım 1 (anahtar); sıra adım 3** |
| `sandbox_queue_wait_s` | tenant | 120 | agent-service: bir kod çağrısının bütün beklemelerinin toplamı (çalışma sırası ve açık alan, sn); dolunca `sandbox_busy`. Önerilen varsayılan | **CAK — adım 1 (anahtar); sıra adım 3** |
| `sandbox_output_files_max` | tenant | 5 | agent-service: çalıştırma başına teslim edilen dosya — koşu toplamı; alt asistan ve alt görev dahil, kod çıktısı ve sunum aracı ortak (`FileQuota`, SM) | **H5 — uygulanıyor** |
| `sandbox_output_max_bytes` | tenant | 26 214 400 | agent-service: çıktı dosyası başına | **H5 — uygulanıyor** |
| `sandbox_output_retention_days` | tenant | 7 | üretilen dosyanın indirme süresi; süpürücü siler | **H5 — uygulanıyor** |
| `chat_attachment_raw_ttl_h` | tenant | 24 | kod çalıştırması için ham ek saklama; süpürücü siler | **H5 — uygulanıyor** |
| `api_run_retention_days` | tenant | 30 | /v1/runs kaydı (girdi, çıktı); süpürücü siler (ADR-046) | **H6 — uygulanıyor** |
| `api_run_files_max` | tenant | 5 | /v1/runs girdi dosyası sayısı (`validation_error`) | **H6 — uygulanıyor** |
| `api_run_file_max_bytes` | tenant | 10 485 760 | /v1/runs girdi dosyası boyutu (`payload_too_large`) | **H6 — uygulanıyor** |
| `eval_mocks_per_case` | tenant | 10 | Değerlendirme sorusu başına kayıtlı bağlı sistem yanıtı (`validation_error`, ADR-047) | **H7 — uygulanıyor** |
| `eval_mock_bytes_per_case` | tenant | 65 536 | Soru başına kayıtlı yanıtların toplam boyutu (`validation_error`) | **H7 — uygulanıyor** |
| `eval_pattern_max_chars` | tenant | 200 | Beklenen araç argümanı örüntüsü (`validation_error`) | **H7 — uygulanıyor** |
| `delegates_per_assistant` | tenant | 3 | Asistan başına alt asistan (`validation_error`) | **H7 — uygulanıyor** |
| `delegate_timeout_s` | tenant | 180 | Alt asistan çağrısının toplam süresi; aşınca araç zaman aşımı; zincirde üstün kalan süresiyle sınırlı | **H7 — uygulanıyor** |
| `delegate_depth_max` | tenant | 2 | Alt asistan zinciri derinliği (platform tavanı 2; 1 = alt asistanın alt asistanı yok; ADR-054) | **H14 — uygulanıyor** |
| `delegate_parallel_max` | tenant | 3 | Aynı turda aynı anda koşan alt asistan ve alt görev (toplam; koşunun kendi yuvası, kiracı kapısından yer almaz); yer yoksa sırayla | **H14 — uygulanıyor** |
| `mcp_per_assistant` | tenant | 25 | Asistan başına bağlı sistem (`validation_error`); eski sabit 5'in yerine (ADR-048) | **H8 — uygulanıyor** |
| `tools_selected_per_run` | tenant | 8 | Anlamsal seçimle modele verilen bağlı sistem aracı; `arac_ara` ile çalıştırmada artabilir | **H8 — uygulanıyor** |
| `tool_select_min_score` | tenant | 30 | Seçim eşiği (kosinüs benzerliği, yüzde) | **H8 — uygulanıyor** |
| `mcp_catalog_refresh_h` | tenant | 24 | Araç kataloğunun bağlı sistemden yenilenme aralığı (portal-api işçisi) | **H8 — uygulanıyor** |
| `webhooks_per_tenant` | tenant | 3 | Kurumun webhook adresi (`webhook_limit_reached`) | **H8 — uygulanıyor** |
| `webhook_retries` | tenant | 6 | Başarısız teslimde üstel geri çekilmeli deneme; sonra adres askıya alınır | **H8 — uygulanıyor** |
| `webhook_retention_days` | tenant | 30 | Teslim kaydı saklama (süpürücü) | **H8 — uygulanıyor** |
| `tool_rules_per_tenant` | tenant | 100 | Bağlı sistem araçları için kurum kuralı (`tool_rule_limit_reached`, ADR-049) | **H9 — uygulanıyor** |
| `agent_empty_retries` | tenant | 2 | Boş cevap / geçersiz araç argümanında aynı isteğin değişmeden yeniden gönderilmesi (ADR-050) | **H10 — uygulanıyor** |
| `api_operations_per_connection` | tenant | 200 | REST API bağlantısında araç olan işlem (`api_operation_limit_reached`, ADR-051) | **H11 — uygulanıyor** |
| `api_response_max_bytes` | tenant | 262144 | api-bridge'in okuduğu yanıt; modele 8000 karakter gider | **H11 — uygulanıyor** |
| `api_call_timeout_s` | tenant | 20 | Tek REST çağrısı | **H11 — uygulanıyor** |
| `connection_health_interval_min` | tenant | 10 | Bağlı MCP sunucusunun sağlık yoklaması aralığı (dk, 0–1440; portal-api zamanlanmış işi `connections.check_health`); 0 = otomatik yoklama kapalı. Ölçülmedi, önerilen varsayılan | **ARC — uygulanıyor** |
| `connection_slow_ms` | tenant | 3000 | Bundan uzun süren yanıtta bağlantı ya da uç "yavaş" görünür (ms, 100–60000). Ölçülmedi, önerilen varsayılan | **ARC — uygulanıyor** |
| `connection_check_timeout_s` | tenant | 10 | Sağlık denetiminde tek çağrının zaman aşımı (sn, 1–30). Ölçülmedi, önerilen varsayılan | **ARC — uygulanıyor** |
| `connection_checks_per_hour` | tenant | 60 | Kurumun saatte "Şimdi denetle" sayısı (1–1000); dış çağrıdan önce sayılır. Ölçülmedi, önerilen varsayılan | **ARC — uygulanıyor** |
| `sandbox_domains_per_tenant` | tenant | 200 | Sandbox ağ izin listesindeki alan adı (`sandbox_domain_limit_reached`; ADR-053). Yalnızca yeni kaydı durdurur, kayıtlı listeyi kesmez (KGD). IE: liste oturum belirtecinde taşındığı için toplam uzunluk da sınırlı (vekil başlığı 24 KiB; aşarsa aynı hata, `details.reason = size`) | **H13 — uygulanıyor** |
| `browser_result_chars` | tenant | 12000 | Tarayıcı aracının modele dönen metni (sayfa ağacı kısaltılır; ADR-078) | **TA — uygulanıyor** |
| `browser_history_tokens` | tenant | 30000 | Konuşma bunu aşınca son üç araç sonucu dışındaki tarayıcı sonuçları modele gitmez (`ClearToolUsesEdit`); kayıtta durur | **TA — uygulanıyor** |
| `browser_steps_per_run` | tenant | 30 | Bir koşuda en çok tarayıcı aracı çağrısı (aşan çağrı modele hata) | **TA — uygulanıyor** |
| `document_result_chars` | tenant | 8000 | `get_document` sonucunun modele giden metni; fazlası "sayfa aralığı vererek devamını iste" der. Önerilen varsayılan (eski sabit `DOCUMENT_CHAR_BUDGET`); **platform aralığı 1000–100000** | **DZ4 adım 6 — uygulanıyor** |
| `code_output_chars` | tenant | 6000 | `run_code` stdout'unun modele giden son kısmı (stderr bunun yarısı). Önerilen varsayılan (eski `OUTPUT_TO_MODEL`); **aralık 1000–100000** | **DZ4 adım 6 — uygulanıyor** |
| `attachment_tool_reserve_tokens` | tenant | 4000 | Sohbet eki varken doküman araması / okuması çıktısına bırakılan pay (token); doküman aracı olmayan asistanda sabit 500. Önerilen varsayılan; **aralık 500–32000** | **DZ4 adım 6 — uygulanıyor** |
| `mcp_schema_budget_pct` | tenant | 50 | Bağlı sistem araç şemalarına girdi bütçesinden en çok pay (yüzde); sığmayan araç bu koşuda verilmez, `search_tools` ile açılır. Önerilen varsayılan (eski `MCP_SCHEMA_SHARE` 0,5); **aralık 10–90** | **DZ4 adım 6 — uygulanıyor** |
| `search_tools_results` | tenant | 5 | `search_tools` aramasının açtığı en çok araç. Önerilen varsayılan; **aralık 1–20** | **DZ4 adım 6 — uygulanıyor** |
| `sandbox_workspace_mb` | tenant | 25 | Sohbetin dosyalarının sıkıştırılmış arşivi; aşan alan yazılmaz, son kayıt korunur. İzinli aralık 0–25 (sandbox-service'in tek dosya sınırı); daha büyük kayıtlı değer okurken 25'e kısılır. Önerilen varsayılan | **CAK — adım 1 (aralık); nesne deposunda saklama adım 3** |
| `sandbox_workspace_ttl_min` | tenant | 1 440 | Sohbet dosyalarının son yazımdan sonra saklanması. İzinli aralık 60–1 440, kayıtlı değer okurken de kısılır: "en çok 24 saat" kurum ayarıyla uzamaz | **CAK — adım 1 (aralık); nesne deposunda saklama adım 3** |
| `agent_fallback_enabled` | tenant | 1 | 1: model kesintisinde (`gateway_unavailable`, `model_timeout`) yedek rol (`models.toml` `fallbacks`) bir kez denenir; boş cevapta denenmez (denemeler tükenirse `empty_answer`) | **H10 — uygulanıyor** |
| `context_summary_trigger_pct` | tenant | 70 | Konuşma bağlam bütçesinin bu yüzdesini aşınca eski kısım özetlenir (portal konuşmasında en çok `chat_history_tokens`); 0 = kapalı | **AM2 (ADR-082) — uygulanıyor** |
| `context_summary_keep_pct` | tenant | 40 | Özetten sonra aynen kalan kısım: özet eşiğinin yüzdesi (izinli aralık 10–60); jetonla ölçülür, eşikten özetin tavanı düşülerek sınırlanır. Önerilen varsayılan; ölçümle netleşir. Operatör konsolundan kurum başına değişir; asistan tanımında değer varsa kurumunkinin yerine geçer, aralık aynıdır | **BGD — uygulanıyor** |
| `context_summary_tokens` | tenant | 1500 | Özetin tavanı (çıktı token) | **AM2 (ADR-082) — uygulanıyor** |
| `memory_enabled` | tenant | 1 | Kurum belleği kapatır; asistan ayarı ayrıca gerekir (varsayılan kapalı) | **AM5 (ADR-084) — uygulanıyor** |
| `memory_items_per_scope` | tenant | 100 | Kullanıcının asistan başına notu ya da asistan başına ortak not | **AM5 (ADR-084) — uygulanıyor** |
| `memory_note_chars` | tenant | 500 | Notun uzunluğu | **AM5 (ADR-084) — uygulanıyor** |
| `memory_recall_top_k` | tenant | 5 | Koşu başında bağlama giren not (kapsam başına) | **AM5 (ADR-084) — uygulanıyor** |
| `memory_min_score_pct` | tenant | 30 | Kosinüs benzerliği eşiği; altındaki not bağlama girmez; ölçümle netleşir | **AM5 (ADR-084) — uygulanıyor** |
| `memory_retention_days` | tenant | 365 | Notun saklama süresi; 0 = süresiz | **AM5 (ADR-084) — uygulanıyor** |
| `subtasks_per_run` | tenant | 0 | Koşu başına alt görev; 0 = sınırsız; kurum Ayarlar › Görev ayarları'ndan koyar | **AM3 (ADR-083) — uygulanıyor** |
| `run_token_budget` | tenant | 0 | Koşu başına toplam jeton; aşılınca yeni alt görev yok; 0 = sınırsız | **AM3 (ADR-083) — uygulanıyor** |
| `subtask_output_chars` | tenant | 6000 | Alt görev sonucunun orkestratöre giden kısmı | **AM3 (ADR-083) — uygulanıyor** |
| `plan_steps_per_run` | tenant | 8 | Planlı koşuda yürütülen en çok plan adımı (yeniden planlamayla eklenenler dahil); asistan iş akışının satır sınırı da bu. İzinli aralık 1–20 (plan için 0 = sınırsız yok). Önerilen varsayılan; ölçümle netleşir | **PY — adım 1 (anahtar); yürütme adım 3** |
| `plan_timeout_s` | tenant | 600 | Planın en uzun süresi (sn); izinli aralık 1–900, koşu anında sandbox oturumunun kalan ömrüyle sınırlanır. Önerilen varsayılan | **PY — adım 1 (anahtar); yürütme adım 3** |
| `plan_token_budget` | tenant | 200 000 | Planın toplam jetonu (planlayıcı, adımlar, gözden geçirme); aşılınca plan durur, yapılanı ve kalanı yazar. İzinli aralık 1–5 000 000. Önerilen varsayılan; OS ölçümüyle netleşir | **PY — adım 1 (anahtar); yürütme adım 3** |
| `plan_escalate_after_calls` | tenant | 3 | "Gerektiğinde" modunda plansız başlayan işte bu kadar araç çağrısından sonra planlayıcıya geçilir; toplanan sonuçlar isteği karşılıyorsa plan açılmaz, cevap yazılır (GNS); 0 = yükseltme kapalı (izinli aralık 0–64) | **PY — adım 1 (anahtar); yürütme adım 3** |
| `guardrail_rules_per_tenant` | tenant | 30 | Koruma profili (ve kurum tabanı) başına özel kural (KS'den önce kurum başına); guard profil / taban kaydı (`guardrail_rule_limit_reached`) | **1.10.6 — uygulanıyor; KS: profil başına** |
| `guard_profiles_per_tenant` | tenant | 20 | Kurumun koruma profilleri (varsayılan profil dahil; `guard_profile_limit_reached`). Önerilen varsayılan | **KS — guard alanı** |
| `guard_topics_per_profile` | tenant | 10 | Koruma profili (ve kurum tabanı) başına yasak konu (`guard_topic_limit_reached`). Önerilen varsayılan | **KS — guard alanı** |
| `guard_check_max_chars` | tenant | 20000 | Dene ve dış koruma API'sinde denetlenen metnin en çok karakteri (`guard_text_too_long`, 422). Önerilen varsayılan | **KS — guard alanı** |
| `guard_checks_per_minute` | tenant | 600 | Dış koruma API'sinde (`/v1/guard/check`, `/v1/moderations`) kurumun dakikalık denetimi (429). Önerilen varsayılan | **KS — adım 9** |
| `upload_per_hour` | tenant | 20 | portal-api | 1.3 |
| `team_tpm` | tenant | 2 000 000 | LiteLLM takımı `tpm_limit` (kurumun tüm anahtarları); onayda ve `make limit-set`/`limits-sync` ile yazılır; 0 = sınırsız | **Y12 — uygulanıyor** |
| `team_rpm` | tenant | 2000 | LiteLLM takımı `rpm_limit`; aynı | **Y12 — uygulanıyor** |
| `search_per_minute` | tenant | 60 | portal-api arama denemesi ve RAG API'si `POST /v1/search` (aynı kurum kovası; 1.5'te agent-service araç çağrısı) | **1.4 — uygulanıyor** |
| `agent_calls_per_minute` | tenant | 30 | portal-api "Asistana sor" (API tarafında anahtarın `rpm_limit`'i; agent-service'te Redis 1.9) | **1.5 — portalda uygulanıyor** |
| `key_create_per_day` | tenant | 10 | portal-api | 1.1 |
| `keys_per_tenant` | tenant | 50 | portal-api `POST /api-keys` (security Y2) | 1.1 |
| `invites_per_day` | tenant | 20 | portal-api `POST /users` (security Y5) | 1.2 |
| `users_per_tenant` | tenant | 50 | portal-api `POST /users` (security Y5) | 1.2 |
| `tenant_roles_max` | tenant | 50 | portal-api `POST /settings/roles` (`role_limit_reached`): kurumun kendi rolleri (Keycloak bileşik istemci rolü `rol:k-*`); sistem rolleri sayılmaz; aralık 0–500, 0 = kurum rolü açılamaz | **YT2 — uygulanıyor** |
| `tenant_groups_max` | tenant | 200 | portal-api `POST /settings/groups` ve davette / kullanıcı düzenlemede yeni grup (`group_limit_reached`): kurum realm'inin grupları; aralık 0–2000 | **YT2 — uygulanıyor** |
| `group_sso_values_max` | tenant | 20 | portal-api `PUT /settings/groups/{name}/sso` (`validation_error`): grup başına SSO kuralı (YT2'de değer) — her kural kurum realm'inde bir Keycloak IdP eşleyicisi; aralık 0–200 | **YT2 — uygulanıyor** |
| `group_sso_rules_max` | tenant | 5 | portal-api `PUT /settings/groups/{name}/sso` (`validation_error`): grubun SSO kuralında koşul (öznitelik + değer, VE; bir kural bir Keycloak IdP eşleyicisi); aralık 0–20, 0 = kural yazılamaz | **YT3 — uygulanıyor** |
| `group_depth_max` | tenant | 4 | portal-api `POST /settings/groups` (`group_too_deep`): grup ağacının derinliği (yol segmenti, `departman/finans/muhasebe` = 3); tavan 8 yol biçiminde de | **YT3 — uygulanıyor** |
| `resource_groups_max` | tenant | 20 | kaynak başına kademe başına grup (asistan, koleksiyon: dört kademe; kurulu ajan, bağlantı, ses: kullanır) — `validation_error`; aralık 0–200, 0 = kaynak gruba kısıtlanamaz. Kişinin grup sayısı kısıt değil, kodda sabit 20 (`MAX_GROUPS`) | **YT3 — uygulanıyor** |
| `deleted_retention_days` | tenant | 30 | Silinenler'deki doküman bu kadar gün geri alınabilir, süre dolunca süpürücü kalıcı siler (YT3 K12 c); aralık 1–365; ingest-worker `knowledge.purge_deleted` (saatlik, DBOS zamanlayıcısı), `GET /collections/{id}/trash` `retention_days` | **YT3 — uygulanıyor** |
| `role_permissions_max` | tenant | 59 | portal-api `POST`/`PUT /settings/roles` (`role_permission_limit`): kurum rolündeki izin sayısı; önerilen değer izin kataloğunun boyu, üst sınır katalog boyu | **YT2 — uygulanıyor** |
| `eval_cases_per_assistant` | tenant | 100 | portal-api `PUT /assistants/{id}/eval/cases` (`eval_case_limit_reached`); yerelde soru başına ~1 dk | **ADR-024 — uygulanıyor** |
| `eval_repeats_max` | tenant | 5 | portal-api `POST /assistants/{id}/eval/runs` `repeats` üst sınırı (platform tavanı 10); token tekrar sayısıyla çarpılır | **DG — uygulanıyor** |
| `tasks_per_tenant` | tenant | 20 | portal-api `POST /tasks`; 0 = kurumda otonom görevler kapalı (tetikte de görev durur) | **OT O1 — uygulanıyor** |
| `task_runs_per_day` | tenant | 200 | görev tetiği (portal-api): kurumun bugünkü (kurumun saat dilimi, DZ3 A5) görev koşusu; dolunca tetik atlanır, görev durmaz | **OT O1 — uygulanıyor** |
| `user_monthly_tokens` | tenant | 0 | agent-service koşu başında: kişinin bu takvim ayındaki (kurumun saat dilimi) tokenı (`runs.user_subject`) sınıra ulaştıysa `user_budget_exceeded` 429; durdurulan ve hata veren koşunun o ana kadarki tokenı da sayılır (KAY); onay kararıyla devam engellenmez; yalnızca üyeyi temsil eden anahtar (sohbet, önizleme, görev). 0 = sınırsız; kurum sahibi Analitik › Kullanıcılar'dan (aralık 0–1 milyar) | **KK — uygulanıyor** |
| `value_minutes_per_run` | tenant | 10 | portal-api değer raporu: asistanın "bir iş kaç dakika kazandırır" değeri yoksa önerilen varsayılan (tahmini süre = iş × dakika); asistan başına Analitik › Değer'den | **KK-C — uygulanıyor** |
| `user_budget_warn_pct` | tenant | 80 | portal sohbeti: kişi bu orana gelince yazı kutusunun üstünde uyarı (`GET /usage/me`); aralık 50–100 | **KK — uygulanıyor** |
| `stt_file_max_bytes` | tenant | 26214400 | voice-service `POST /v1/audio/transcriptions`: yüklenen ses dosyası (25 MB); aşan istek `audio_too_large` 413 (gövde okunmadan, Content-Length) | **SES S1 — uygulanıyor** |
| `tts_input_chars` | tenant | 4000 | voice-service `POST /v1/audio/speech`: tek isteğin metni; aşan istek `text_too_long` 413 (uzun metni parçalara böl) | **SES S1 — uygulanıyor** |
| `voice_lexicon_entries_per_tenant` | tenant | 500 | portal-api Ses › Sözlük: kurumun telaffuz + tanınacak kelime kaydı; dolunca `lexicon_limit_reached` 409 | **SES S3 — uygulanıyor** |
| `voice_profiles_per_tenant` | tenant | 20 | portal-api Ses › Kütüphane: kurumun klon sesi (geri çekilen sayılmaz); dolunca `voice_limit_reached` 409. vLLM-Omni'de tüm kurumlara toplam 1000 ses (`SPEAKER_MAX_UPLOADED`) | **SES S4 — uygulanıyor** |
| `voice_sample_min_seconds` | tenant | 8 | rıza sayfası: klon örnek kaydının en kısa süresi; kısaysa `voice_sample_invalid` 422 | **SES S4 — uygulanıyor** |
| `voice_sample_max_seconds` | tenant | 60 | rıza sayfası: klon örnek kaydının en uzun süresi; uzunsa `voice_sample_invalid` 422 | **SES S4 — uygulanıyor** |
| `voice_consent_link_hours` | tenant | 72 | ses sahibine giden rıza bağlantısının ömrü (saat); tek kullanımlık, süresi dolunca `consent_link_invalid` 404 | **SES S4 — uygulanıyor** |
| `voice_calls_concurrent_per_tenant` | tenant | 3 | kurumda aynı anda sesli görüşme; doluysa WebSocket 4429 ile kapanır (portal "şu an çok görüşme var") | **SES S6 — uygulanıyor** |
| `voice_call_max_minutes` | tenant | 10 | sesli görüşmenin üst süresi; asistanın "en uzun görüşme" ayarı bunu aşamaz | **SES S6 — uygulanıyor** |
| `voice_call_retention_days` | tenant | 30 | sesli görüşmenin metni ve analizi (denetim izi) bu kadar gün saklanır, sonra silinir; üst veri kalır. Operatör ops konsolunun "Ses" grubundan kuruma özel verir (7–3650; aralık içinde iki kat kuralı yok) | **SES S6b — uygulanıyor** |
| `voice_call_analysis` | tenant | 1 | görüşme bitince analiz (özet, duygu, konu, neden, kalite kontrol listesi); 0 = kapalı (bayrak; ops "Ses" grubu) | **SES S6b — uygulanıyor** |
| `voice_call_outcome_retention_days` | tenant | 365 | görüşme sonucu belgesi (şemalı alanlar; metinler maskeli) bu kadar gün saklanır, sonra silinir; görüşme metninin süresinden bağımsız. Operatör ops konsolunun "Ses" grubundan kuruma özel verir (7–3650) | **GS (ADR-100) — uygulanıyor** |
| `voice_outcomes_page_max` | tenant | 100 | `GET /v1/audio/calls/outcomes` sayfa başına en çok kayıt (10–500) | **GS (ADR-100) — uygulanıyor** |
| `voice_speaker_check` | tenant | 0 | sesli görüşmede konuşmacı doğrulama: görüşme başındaki kullanıcı sesinden oturum içi ses izi; başka sesin parçası yazıya dökülmez ve botu kesmez (bayrak; ops "Ses" grubu; ADR-089 ek 6). Ses izi yalnızca oturum belleğinde. Açmadan önce kurumun aydınlatma metninde yer alması kurumun (veri sorumlusu) sorumluluğudur (KVKK). Uygulama: `infra/voice-agent/agent/speaker.py` | **KV — uygulanıyor** |
| `voice_speaker_threshold_pct` | tenant | 30 | kabul için en az kosinüs benzerliği × 100 (10–90). Önerilen varsayılan, sunucu ölçümüyle güncellenir. Panelden tek seferde en çok etkin değerin iki katı (30 → 60), üst sınır 90 | **KV — uygulanıyor** |
| `voice_speaker_enroll_ms` | tenant | 3000 | kayıt için toplanan kullanıcı konuşması (ms, 1000–15000); yalnızca bot susarken başlayan parçalar | **KV — uygulanıyor** |
| `voice_speaker_window_ms` | tenant | 800 | karar penceresi (ms, 300–2000); etkin durumda bot kesmesi en çok bu kadar gecikir | **KV — uygulanıyor** |
| `voice_speaker_min_ms` | tenant | 400 | puanlanabilir en kısa parça (ms, 200–2000); daha kısası denetlenmeden geçer; `window_ms`'den büyükse ona indirilir | **KV — uygulanıyor** |
| `voice_speaker_reject_streak` | tenant | 4 | üst üste bu kadar ret → doğrulama görüşme boyunca pasif (0–20; 0 = emniyet kapalı). 0'a indirilirse panelden yükseltilemez (iki kat kuralı); geri dönüş önerilene dönüşle | **KV — uygulanıyor** |
| `voice_call_turns_max` | global | 400 | görüşmede saklanan en çok tur; fazlası kırpılır | **SES S6b — uygulanıyor** |
| `voice_call_transcript_chars` | global | 100000 | görüşmenin saklanan metni (karakter); fazlası kırpılır | **SES S6b — uygulanıyor** |
| `voice_design_candidates_per_hour` | tenant | 30 | ses tasarlamada son bir saatte üretilen aday; aşınca `design_limit` 429 | **SES — uygulanıyor** |
| `voice_previews_per_hour` | tenant | 30 | kişinin son bir saatte dinlediği ses örneği (genel sohbet ses seçicisinde "Dinle": hazır seste katalog örneği, kurum sesinde sabit cümlenin filigranlı seslendirmesi); kova kurum + kişi, başarısız istek de sayılır; aşınca `rate_limited` 429. Önerilen varsayılan; operatör ops konsolunun "Ses" grubundan kuruma özel verir | **GSS** (`POST /api/voice/voices/{voice_id}/preview`) |
| `voice_batch_files_max` | tenant | 50 | toplu işte en çok kayıt; her kayıt `stt_file_max_bytes` sınırında; aşınca `batch_file_limit` 409 | **SES S5 — uygulanıyor** |
| `voice_batches_per_tenant` | tenant | 5 | kurumda aynı anda bitmemiş (taslak, bekleyen, işlenen) toplu iş; doluysa `batch_limit` 409 | **SES S5 — uygulanıyor** |
| `voice_batch_retention_days` | tenant | 90 | toplu işin sesi, transkripti ve analizi (iş bittikten) bu süre sonra silinir; 24 saati geçen taslak da silinir | **SES S5 — uygulanıyor** |
| `voice_batch_concurrency` | global | 1 | aynı anda işlenen toplu iş (bütün kurumlar; kurum başına bir); GPU sohbetle paylaşılır | **SES S5 — uygulanıyor** |
| `voice_batch_window_start` / `voice_batch_window_end` | global | 22 / 6 | gece penceresi (İstanbul saati); "gece işle" işaretli iş pencere başına ertelenir | **SES S5 — uygulanıyor** |
| `voice_batch_analysis_chars` | global | 24000 | analize giden transkriptin en çok karakteri; uzun kayıtta fazlası kesilir (analizde not edilir) | **SES S5 — uygulanıyor** |
| `voice_synthesis_retention_days` | tenant | 365 | seslendirme kaydının (`voice_syntheses`: kim, hangi ses, kanal, karakter, süre — metin ve ses yok) saklama süresi; ingest-worker günlük siler. Filigran sesin içinde kalır, kayıt silinse de iz okunur | **SES S4b — uygulanıyor** |
| `tasks_per_user` | tenant | 5 | portal-api `POST /tasks`: üyenin kendi görevleri (yöneticide yok; kurum sınırı yine geçerli) | **OT O2 — uygulanıyor** |
| `task_triggers_per_hour` | tenant | 60 | görev olay tetiği (`/v1/tasks/…/trigger`), görev başına saatlik; dolunca 429 | **OT O2 — uygulanıyor** |
| `task_approval_ttl_s` | tenant | 86400 | `task` kanalında onay bekleyen yazma işleminin ömrü (agent-service); dolunca işlem düşer | **OT O2 — uygulanıyor** |
| `task_failures_to_pause` | tenant | 3 | görev tetiği (portal-api): üst üste bu kadar başarısız koşuda görev durur, sahibine bildirim; **platform aralığı 1–5** (`BOUNDS`: 0 "hiç durma", 5'ten büyüğü sürekli deneme olurdu; kurum değeri ve varsayılan dışına çıkamaz) | **OT — uygulanıyor** (TL, 2026-10-19) |
| `task_auto_writes_per_run` | tenant | 5 | kademe 3: koşu başına onaysız yazma; aşan yazma onaya düşer (aralık 1–20) | **OT O3 — uygulanıyor** |
| `task_auto_writes_per_day` | tenant | 50 | kademe 3: görev başına günde onaysız yazma; aşan onaya düşer (1–500) | **OT O3 — uygulanıyor** |
| `task_auto_dedupe_h` | tenant | 24 | kademe 3: aynı araç + argüman bu sürede ikinci kez gelirse onaya düşer (yalnızca uzar: 24–168) | **OT O3 — uygulanıyor** |
| `task_auto_failures_to_lower` | tenant | 3 | kademe 3: 24 saatte bu kadar başarısız onaysız yazma → görev kademe 2 (1–5) | **OT O3 — uygulanıyor** |
| `task_autonomy_min_score` | tenant | 95 | kademe 3 kapısı: yayındaki sürümün değerlendirmesinde geçme % (yalnızca sıkılaşır: 95–100) | **OT O3 — uygulanıyor** |
| `task_autonomy_max_unstable_pct` | tenant | 5 | kapı: kararsız soru % en çok (0–5) | **OT O3 — uygulanıyor** |
| `task_autonomy_min_repeats` | tenant | 3 | kapı: değerlendirme tekrarı en az (3–10) | **OT O3 — uygulanıyor** |
| `task_autonomy_eval_max_age_days` | tenant | 30 | kapı: değerlendirmenin yaşı en çok, gün (1–30) | **OT O3 — uygulanıyor** |
| `task_autonomy_cases_per_tool` | tenant | 3 | kapı: onaysız araç başına beklenen araçlı soru en az (3–20) | **OT O3 — uygulanıyor** |
| `task_full_min_days` | tenant | 30 | kademe 4 kapısı: kademe 3'te en az gün (pilot: kurum bazında 0–90) | **OT O4 — uygulanıyor** |
| `task_full_min_auto_writes` | tenant | 20 | kademe 4: bu sürede en az onaysız yazma (0–200) | **OT O4 — uygulanıyor** |
| `task_full_max_failure_pct` | tenant | 2 | kademe 4: bu sürede başarısız onaysız yazma en çok % (0–20) | **OT O4 — uygulanıyor** |
| `task_full_max_lowerings` | tenant | 0 | kademe 4: bu sürede kademe inişi en çok (0–10) | **OT O4 — uygulanıyor** |
| `task_full_min_score` | tenant | 98 | kademe 4: yayındaki sürümün değerlendirmesinde geçme % (50–100) | **OT O4 — uygulanıyor** |
| `task_full_autonomy_allowed` | tenant | 1 | bayrak: 0 → kurumda kademe 4 kapalı (operatörün durdurması) | **OT O4 — uygulanıyor** |
| `task_tpm` | tenant | 300 000 | görev anahtarının LiteLLM `tpm_limit`'i; 0 = sınırsız | **OT O4 — uygulanıyor** |
| `task_run_max_spend_cents` | tenant | 0 | görev anahtarının LiteLLM `max_budget`'ı (kuruş); 0 = yok | **OT O4 — uygulanıyor** |
| `task_memory_items` | tenant | 100 | görev belleğinde en çok kayıt (0–1000) | **OT O4 — uygulanıyor** |
| `task_result_email` | tenant | 0 | bayrak: 1 → görevde "Sonucu e-postayla gönder" seçilebilir; cevap kurumun koruma kurallarıyla maskeli gider (`task_result_email_disabled`) | **TB3 — uygulanıyor** |
| `web_search_allowed` | tenant | 0 | bayrak: 1 → kurumda web araması açık (asistanda "İnternette ara" ayrıca; kurulumda `WEB_SEARCH_ENABLED`). Kurumun kararıdır (ADR-107): kurum sahibi (`harness.tasks.limits`) kendi ayarından açar / kapatır, `limit.changed` denetimde; operatör konsolunda yok, `make limit-set` / `limit-reset` `forbidden` (403) | **WA — adım 1 (anahtar)** |
| `web_searches_per_month` | tenant | 300 | kurumun bu takvim ayındaki (kurumun saat dilimi) web araması; dolunca araç modele "Bu ayın web araması sınırı doldu" der, koşu sürer. Önerilen varsayılan; operatör değiştirir (konsol › Hız, iki kat kuralı), kurum görür. Aralık 0–100 000, 0 = sınırsız | **WA — adım 1 (anahtar)** |
| `presentations_allowed` | tenant | 1 | bayrak: 0 → kurumun hiçbir asistanında ve kanalında `create_presentation` yok (kurulumda `PRESENTATIONS_ENABLED` ayrıca; şablonlar etkilenmez). Kurumun kararıdır (ADR-108 GY eki): sunum şablonlarını yöneten (`docgen.templates.manage`) `PUT /tenants/me/presentations` ile açar / kapatır, `limit.changed` "kurum:" izli denetimde; operatör konsolunda yok, `make limit-set` / `limit-reset` `forbidden` (403). Önerilen varsayılan açık | **GY — adım 9e (anahtar)** |
| `image_input_allowed` | tenant | 1 | bayrak: 0 → kurumda resim hiçbir yoldan (portal sohbeti, asistan API'si, doğrudan model API'si) modele gitmez (`image_input_not_allowed`, 403); her istekte ve koşuda yeniden okunur, okunamazsa istek reddedilir. Kurumun kararıdır (TL K4): kurum ayarlarını değiştiren (`platform.settings.manage`) `PUT /tenants/me/image-input` ile açar / kapatır, `limit.changed` "kurum:" izli denetimde; operatör konsolunda yok, `make limit-set` / `limit-reset` `forbidden` (403). Önerilen varsayılan açık | **GR — adım 5 (anahtar)** |
| `presentation_templates_per_tenant` | tenant | 10 | kurumun sunum şablonları; yükleme dosya docgen-service'e gitmeden reddedilir (`template_limit_reached`). Önerilen varsayılan | **SM — adım 5 (uygulanıyor)** |
| `presentation_template_max_bytes` | tenant | 20 971 520 | yüklenen .pptx / .potx (20 MB); aşan dosya docgen-service'e gitmez (`template_too_large`, 413). Önerilen varsayılan | **SM — adım 5 (uygulanıyor)** |
| `presentation_logo_max_bytes` | tenant | 2 097 152 | şablon logosu (PNG / JPEG, 2 MB; `logo_invalid`). Önerilen varsayılan | **SM — adım 5 (uygulanıyor)** |
| `tenant_logo_max_bytes` | tenant | 2 097 152 | kurum logosu, yüklenen dosya (PNG / JPEG / WebP, 2 MB; `payload_too_large`, 413); saklanan görsel en çok 64 KB. Önerilen varsayılan | **IKK — uygulanıyor** |
| `presentation_template_unpacked_max_bytes` | tenant | 104 857 600 | şablon paketinin akışla sayılan açılmış boyutu (100 MB, sıkıştırma bombası; `template_too_large`). Önerilen varsayılan | **SM — adım 6 (docgen-service)** |
| `presentation_slides_max` | tenant | 40 | bir sunumda en çok slayt; aşan yapı modele araç hatası. Önerilen varsayılan | **SM — adım 6 (docgen-service)** |
| `presentation_render_timeout_s` | tenant | 60 | tek sunum çiziminin üst süresi (sn). Önerilen varsayılan | **SM — adım 6 (docgen-service)** |
| `eval_runs_per_day` | tenant | 10 | portal-api `POST /assistants/{id}/eval/runs`, son 24 saat (`eval_run_limit_reached`); yan yana karşılaştırma 2 hak; token kiracının bütçesinden | **ADR-024 — uygulanıyor** |
| `login_per_minute_per_ip` | global | 10 | portal-api ve ops-api `/auth/login` ile `/auth/callback` (ayrı kovalar); IPv6 /64 başına | 1.1 |
| `signup_per_hour_per_ip` | global | 5 | portal-api `POST /signup` (ADR-014) | 1.1 |
| `identity_outage_grace_s` | global | 900 | portal-api: izinler 5 dk'da bir Keycloak'tan tazelenir; Keycloak'a ulaşılamazsa (`identity_unavailable`) oturumdaki izinler bu kadar daha geçerli (0–3600, 0 = yok). Bitmiş Keycloak oturumu ek süre almaz; kurum belirteci (sohbet) Keycloak'sız basılamaz | **SG F2 — uygulanıyor** |
| `guard_judge_timeout_ms` | global | 3000 | Koruma yargıcı çağrısının üst süresi (ms); aşılırsa istek geçer, "denetlenmedi" sayılır (K3). Önerilen varsayılan; sunucu ölçümüyle güncellenir | **KS — adım 6** |

**Saat dilimi değişiminde sınırlar (DZ3 A5):** günlük (`task_runs_per_day`) ve aylık (`user_monthly_tokens`) sınırlar
kurumun saat dilimiyle, değerlendirme anında okunan dilimle hesaplanır. Dilim değişince o anki gün / ay penceresi yeni
dilimin sınırına göre kayar; değişiklik pratikte bir sonraki gün / ay sınırından etkilidir (geçmiş sayım yeniden
yazılmaz, telafi yok). Görevlerin cron kayıtları değişiklikte yeni dilimle yeniden kurulur.

**Analitik raporların günü (BK D3):** Analitik raporlarında (asistan sağlığı, içgörü, değer, kullanım örüntüleri, koşu
listesi, kişi kırılımı; operatörün kurum sağlığı raporu) gün sınırı, aralık sınırı ve "bugün" kurumun saat dilimindendir;
aynı rapordaki toplamlar günlük dökümle tutar. İstisna: kullanım raporunun günlük maliyeti LiteLLM'in günleriyle (UTC)
gelir, satıcı API'si dilim almaz.

**Kurum değiştirir (OT O4 §10, ADR-076 eki):** kademe 3 (`task_autonomy_*`), kademe 4 (`task_full_*`, bayrak hariç) ve
koruma (`task_failures_to_pause`, `task_auto_writes_per_run`, `task_auto_writes_per_day`, `task_auto_dedupe_h`,
`task_auto_failures_to_lower`, `task_memory_items`) ve görev sonucu e-postası (`task_result_email`, TB3) anahtarlarını
kurum sahibi portaldan (`PUT /tasks/limits/{key}`)
yukarıdaki aralıkta değiştirir; iki kat kuralı uygulanmaz, geçmişte `by = kurum:<kullanıcı>`. Kapasite
(`tasks_per_tenant`, `tasks_per_user`, `task_runs_per_day`, `task_triggers_per_hour`), `task_approval_ttl_s`,
`task_full_autonomy_allowed`, `task_tpm` ve `task_run_max_spend_cents` yalnızca operatörün.

**Kurumun araç sınırları (DYS, ADR-076 eki):** `agent_tool_calls_per_run` (5–100) ve `agent_calls_per_tool` (2–50) aynı
mekanizmayla kurumundur (`PUT /tenants/me/tool-limits/{key}`). Aralık yalnızca kurumun yazmasında
geçerlidir (`catalog.TENANT_BOUNDS`; `BOUNDS` ise operatöre de uygulanır). Operatör 0 (sınırsız) ve üst sınırdan büyük
değer verebilir, iki kat kuralına uyar. Aynı kurum satırıdır, son yazan geçerlidir.

`agent_calls_per_tool` 6 → 15, iki kat kuralının TL onaylı, tek seferlik istisnasıdır; dayanak ve geri dönüş koşulu ADR-076 ekindedir (DYS, 2026-12-30).

Toplam bir frendir, kesin tavan değildir: koşu sayacı kalıcı tutulmaz (`ToolCallLimitMiddleware`), onayda durup süren
koşuda hem toplam hem aynı araç sayacı baştan başlar; süren paralel alt görevler de anlık sayılmaz. Kurumun
değiştiremediği, operatörün elindeki frenler ayrıca geçerlidir: tur tavanı (`agent_max_turns`), eşzamanlı koşu
(`agent_concurrency`), model geçidinin dakikalık sınırları (`team_tpm`, `team_rpm`) ve aylık web araması
(`web_searches_per_month`).

Araç yetkisi (kaynak `builtin`, yazma kapalı) sayısal kısıt değildir; ADR-007
otonomi kademesine tabidir, bu tabloda yer almaz.

Çıktı tokeni tavanı: istekte `max_tokens` / `max_completion_tokens` yoksa tavan
değeri yazılır; tavanı aşıyorsa istek `request_token_limit_exceeded` ile reddedilir
(kesilmiş cevap değil).

## Kiracı ve hacim

| Kısıt | Başlangıç | Nerede | Gevşetme koşulu |
|---|---|---|---|
| Aktif kiracı sayısı | 3 | portal-api, kiracı oluşturma | Kapasite ölçümü yapıldıktan sonra |
| Koleksiyon / kiracı | 10 | portal-api | Talep üzerine |
| Doküman / koleksiyon | 500 | portal-api | Parça sayısı eşiğine bakılarak |
| Doküman boyutu | 50 MB | yükleme ucu | Ayrıştırma süresi ölçülünce |
| Toplam parça / kiracı | 200.000 | ingest-worker | pgvector p95 < 200 ms kalırsa |

Toplam parça sınırı pgvector'ün rahat çalıştığı aralıkta kalmak için. Üç kiracı
× 200.000 = 600.000 vektör; HNSW bu hacimde sorunsuz.

## GPU rekabeti — tek H200'ün asıl riski

İndeksleme ile sohbet aynı kartı paylaşıyor. Müşteri 5.000 sayfa yüklediğinde
gömme işçisi GPU'yu doyurur ve o anda sohbet edenlerin gecikmesi fırlar.

| Kısıt | Değer | Nerede |
|---|---|---|
| Eşzamanlı indeksleme işi | **1 (global)** | DBOS `knowledge.ingest` kuyruğu `global_concurrency` (`concurrent_ingest_jobs`, `infra/limits.toml`) |
| Gömme parti boyutu | 32 parça | ingest-worker |
| Parti arası bekleme | 200 ms | ingest-worker |
| İndeksleme duraklatma eşiği | vLLM kuyruk > 20 | ingest-worker ön kontrolü |

Son satır önemli: işçi her partiden önce vLLM `/metrics` kuyruk derinliğini
okur, eşiğin üstündeyse bekler. Sohbet her zaman öncelikli.

Portal müşteriye sıra durumu ve tahmini süre gösterir — "işleniyor" yetmez.

## Ajan ve model çağrısı

| Kısıt | Değer | Nerede |
|---|---|---|
| İstek başına girdi tokeni | 100.000 | agent-service |
| İstek başına çıktı tokeni | 8.000 | agent-service |
| Ajan tur sayısı | 8 | agent-service `max_tool_calls` |
| Eşzamanlı ajan / kiracı | 3 | agent-service semaforu |
| Araç çağrısı zaman aşımı | 30 s | agent-service |
| Bağlama konan parça | 8 | rag-service |

Token tavanı olmadan tek kötü prompt aylık bütçenin yarısını yakabilir.
Aşımda `request_token_limit_exceeded` döner, kesilmiş cevap değil.

## Araç yetkisi

| Kısıt | Değer |
|---|---|
| Araç kaynağı | Yalnızca `builtin` |
| Yazma yetkisi | **Kapalı** — tüm araçlar salt okunur |
| Asistan başına araç | 6 |

`http` ve `mcp` araç kaynakları altyapıda var ama kiracı havuzunda kapalı.
Açılması ADR-007'deki otonomi kademesine tabidir.

## Hız sınırı

| Uç | Sınır |
|---|---|
| Doküman yükleme | 20 / saat / kiracı |
| Arama | 60 / dakika / kiracı |
| Ajan çağrısı | 30 / dakika / kiracı |
| Anahtar oluşturma | 10 / gün / kiracı |
| Portal girişi | 10 / dakika / IP |
| Kiracı başvurusu | 5 / saat / IP |

LiteLLM anahtar bazında `rpm_limit` ve `tpm_limit` ayrıca uygular.

## Gevşetme süreci

Kısıt değiştirmek yapılandırma işidir ama keyfi değil:

1. İlgili metrik ölçülür (GPU doluluk, p95 gecikme, parça sayısı)
2. Kısıt tek seferde **iki katından fazla** artırılmaz — kiracı değerinde kod
   uygular (`limit_increase_too_large`); varsayılanda PR incelemesi. Açma / kapama
   bayrakları (`marketplace_enabled`, `agent_fallback_enabled`; `catalog.FLAGS`) bu kuralın dışındadır: yalnızca
   0 ya da 1 alır (`limit_invalid_value`), 0 → 1 doğrudan açılır. Kurumun kararı olan anahtarı
   (`catalog.TENANT_DECIDED`: `web_search_allowed`, `presentations_allowed`, `image_input_allowed`, `run_detail_allowed`,
   `run_detail_retention_days`) operatör değiştiremez ve varsayılana döndüremez (`forbidden`)
3. Değişiklik `audit_log`'a düşer (`limit.changed`: anahtar, eski, yeni, gerekçe);
   varsayılan değişikliği git geçmişinde
4. Bir hafta izlenir, geri alınabilir olsun

Azaltma her zaman serbesttir; gerekçe yine zorunludur.

Değer 0 iken iki katı da 0 olduğundan operatör (bayraklar dışında) yükseltemez: önce `make limit-reset` ile varsayılana
döner, sonra yükseltir.

## Olay: paylaşılan projede zararlı içerik (PPY)

Paylaşılan projeyi kurum yöneticisi göremez; kapatma operatör konsolundadır.

1. Operatör kurumun `project_shares_max` kısıtını gerekçeyle 0 yapar: bütün paylaşımlar hemen etkisizleşir, veri
   silinmez.
2. Proje ve sahibi denetim kaydından bulunur (`project.shared`, `project.org_opened`; talimatı kimin değiştirdiği
   `project.updated` kaydının `by` alanında).
3. Sahibi talimatı temizler ya da projeyi siler; ikisi de kısıt 0 iken çalışır.
4. Kısıt varsayılana döndürülür. Dikkat: satırlar silinmediği için temizlenmemiş proje de yeniden görünür.

## İzlenecek eşikler

| Metrik | Uyarı | Aksiyon |
|---|---|---|
| vLLM kuyruk derinliği | > 20 | İndeksleme duraklar |
| KV cache doluluk | > %90 | Eşzamanlılık düşürülür |
| pgvector p95 arama | > 200 ms | Parça sınırı gözden geçirilir |
| Kiracı token harcaması | bütçenin %80'i | Müşteri uyarılır |
| İndeksleme kuyruğu | > 50 iş | Yükleme hız sınırı sıkılaştırılır |

### Kapasite planı (2026-11-04, güncelleme 2026-12-29 CAK; tek H200)

Hedef: kurum başına **30 kullanıcı aynı anda (kod çalıştırma dahil)**; H200 ~40 eşzamanlı kullanıcı. Önerilen değerler
buna göre: `agent_concurrency` 30 (alt görevler koşunun payından, en çok 30 × (1 + 3) = 120 model akışı), `team_tpm`
2 000 000 ve `team_rpm` 2000 (ağır ajan koşusu ~180 bin token/dk), `task_tpm` 300 000, `background_runs_per_tenant` 20,
`sandbox_concurrency` 36, `sandbox_active_per_tenant` 8, `sandbox_active_total` 10, `sandbox_queue_wait_s` 120. Süreç
ayarları (`.env`, kısıt değil):
`RUNS_WORKER_CONCURRENCY` 10 (kopya başına arka plan koşusu), `CHECKPOINT_POOL_MAX` 5 (kurum ve süreç başına);
Postgres `max_connections` 200 (compose). Değerler önerilen varsayılan; sunucuda ölçüldükçe operatör konsolundan
kurum bazında ayarlanır. Kurumda operatörün daha önce elle verdiği değer varsa yeni varsayılan o kurumda geçmez.

- `team_tpm` 2.000.000, dakikada yaklaşık 11 ağır koşuya yeter; artırmak ayrı karardır.
- Modelin 30 eşzamanlı koşudaki hızı ölçülmedi.
- `agent_concurrency` 10 → 30 ve `sandbox_concurrency` 4 → 36, iki kat kuralının tek seferlik istisnasıdır (ADR-087 eki).
