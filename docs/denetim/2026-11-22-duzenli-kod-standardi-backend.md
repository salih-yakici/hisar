PLAN SÜRÜMÜ: main HEAD f7631da57d5ba22bf3af73f2f5f92418f50afd24 (`git rev-parse HEAD`). Düzenli denetim ek turu (ANAYASA §12), TL isteği 2026-11-22. Kapsam yalnızca kod standardı: backend/modules, hisar_core, apps (67 353 satır). docs/denetim/2026-11-22-duzenli-backend.md'deki bulgular (saat dilimi, engine.run, LEASE_S / JOIN_MAX_S, tür denetleyicisi, `noqa`) burada tekrarlanmadı.

KARAR: ŞARTLI UYGUN

ÖZET: Adlandırma dili ve izin adları temiz: kodda Türkçe tanımlayıcı 0, izin kataloğu dışında izin dizesi 0, ayarların neredeyse tamamı pydantic-settings'ten okunuyor. Buna karşılık aynı değerlerin birden çok tanımı var:
- süreçler arası ad sabitleri (DBOS uygulama / kuyruk / iş akışı adları, iç başlıklar, Keycloak istemci adı),
- hata eşlemesi,
- bir SSRF adres kuralı (iki ayrı kopya),
- token tahmini.

Bu tekrarlar tutarsızlığa dönüşmüş. Ölçülen örnekler: aynı hata kodu farklı HTTP durumlarıyla dönüyor (koddaki durum docs/03'le çelişiyor). Aynı ada sahip iki URL denetimi farklı kural uyguluyor. Üç token tahmincisi farklı oran kullanıyor. Ayrıca iki hazır mekanizma kullanılmıyor (§6): Pydantic `from_attributes` (elle 720 alan eşlemesi) ve LangChain `count_tokens_approximately` / `trim_messages`. Kritik değişmez ihlali yok. Şart: yüksek bulgular (1–4) için TL onaylı düzeltme planı açılır, standart önerisi (S1–S12) mimari teste bağlanır.

ÖLÇÜMLER

| Ölçüm | Değer | Kanıt |
|---|---|---|
| Sihirli değer (`ruff --select PLR2004`, kod) | 189. En çok tekrarlananlar: `200` 42, `3` 19, `400` 16, `300` 12, `2` 11, `404` 8, `500` 6, `120` 6. Modül: platform 59, harness 23, voice 21, connections 20, inference 17 | ruff çıktısı |
| HTTP durumunun elle karşılaştırılması (`status_code == / != / >= / in sayı`) | 81. httpx'in `is_success` / `codes` / `raise_for_status` kullanımı 18 | grep |
| `timeout=<sayı>` gömülü | 25 çağrı (30.0, 60.0, 20.0, 10.0, 40, 120 …) ve 4 adaptörde varsayılan parametre | grep |
| Modül düzeyi sayısal sabit | 245. Aynı ad birden çok yerde: `PAGE` 5, `NOTE_MAX` 4, `MAX_COLLECTIONS` 3 (üçü de 20), `DESCRIPTION_MAX` 3, `RECOVERY_MAX` 3, `_SCAN` 3 (üçü de 10_000), `TOPIC_LIMIT` 2 (aynı modülde), `CHARS_PER_TOKEN` 2 (3 ve 3.5) | AST / grep |
| `AppError(...)` çağrısı | 1071, 233 farklı kod, 193'ü dinamik. Aynı kod farklı durumla: 6 kod (`validation_error` 422/409/413, `queue_unavailable` 502/503, `api_bridge_unavailable` 502/503, `browser_unavailable` 409/502, `gateway_rejected` 400/502/dinamik, `api_call_invalid` 422/403) | scratchpad/apperr.py |
| `_UNAVAILABLE = (...)` hata demeti tanımı | 19 dosyada. `gateway_unavailable` 9 tanım, 4 farklı mesaj; `identity_unavailable` 7 | grep |
| `except httpx.HTTPError / TimeoutException` → AppError | 43 yakalama, 30 dosyada (ortak eşleyici yok) | grep |
| Kopya blok, normalleştirilmiş 6 satırlık pencere / 4 satırlık pencere | 27 pencere, 13 dosya grubu / 92 pencere, 52 dosya grubu. En büyüğü 5 modülde aynı grup yolu adaptörü (15 pencere) | scratchpad/dups.py |
| Elle alan eşlemesi `x=v.x` (apps) | 720, 49 dosyada (`connections/mcp.py` 78, `evaluation/evaluations.py` 61, `studio/assistants.py` 55). `from_attributes` kullanımı 0 | regex |
| Durum / tür değeri biçimi | `StrEnum` / `Enum` 15, `Literal` takma adı 19, değer kümeleri tuple sabitlerinde (`TARGETS`, `ENVIRONMENTS`, `INSTALL_STATUSES`), değerleri yorumda sayılan çıplak `str` alan 30 | grep |
| Çıplak durum dizesiyle karşılaştırma (`status / state == "x"`) | 153 (`(status\|state\|kind\|mode\|role\|outcome) == / != "…"`) ve 22 tuple içi (`in ("…")`). En sık: `"approved"` 12, `"pending"` 12. `identity_mode` dallanması 14 yerde, 7 dosyada | grep |
| `"test"` / `"production"` ortam dizesi | 19 kullanım, 13 dosyada (enum yok) | grep |
| Doğrudan `os.environ` okuma (uygulama kodu) | 5: `hisar_core/log.py:120`, `hisar_core/vault.py:48`, `apps/ops_api/cli.py:79`, `apps/ops_api/commands/limits.py:55`; ayrıca `os.environ[...] =` yazımı 4 (`apps/agent_service/main.py:4-5`, `runs_worker.py:13-14`) | grep |
| `global` deyimi | 8, hepsi `modules/*/workflows/*.py` içinde `bind()` kalıbı | ruff PLW0603 |
| Konumsal bool parametresi (FBT001 / FBT002) | 221 / 96 | ruff (ölçüm amaçlı) |
| 5'ten çok parametre (PLR0913) | 258 | ruff (ölçüm amaçlı) |
| Türkçe tanımlayıcı | 0 | AST (scratchpad/names2.py) |
| İzin kataloğu dışında izin dizesi | 0 / 58 izin | regex |
| Logger adı | `"hisar.*"` dizesi 82, `__name__` 8 | grep |

BULGULAR (önem sırasıyla)

**Yüksek**

1. **[ANAYASA §4.2.3 "sabitler adlandırılır", §4.2.7, §5 Transactional outbox] Süreçler arası adlar birden çok yerde ya da dize olarak yazılmış. Ad uyuşmazlığı hata vermez; olay ya da istek sessizce kaybolur.**
   - DBOS uygulama adı `"hisar-portal"` 4 ayrı sabitte: `modules/platform/contract/core.py:292` (NOTIFY_APP), `modules/harness/contract.py:340` (TASK_APP), `modules/connections/contract/__init__.py:212` (TEAM_SYNC_APP), `apps/portal_api/wiring/events.py:16` (PORTAL_APP).
   - `RUNS_APP` (`modules/harness/ports/core.py:282`) ve `HARNESS_EVENTS_QUEUE` (`:295`) tanımlı olduğu halde abonelikler dize yazıyor:
     - `apps/portal_api/wiring/events.py:24,25,27`: `Subscription(UserRemoved.NAME, "hisar-runs", "harness-events", "harness.on_user_removed")` (iş akışı adı da dize).
     - `apps/ingest_worker/ports.py:12`.
     - `modules/harness/ports/core.py:300`: `"conversations.thread_deleted"` yazılmış, `ThreadDeleted.NAME` kullanılmamış.
   - Servis belirteci başlığı 3 kez tanımlı, 2 kez dize: `hisar_core/service_token.py:16`, `modules/connections/adapters/bridge_client.py:11`, `modules/sandbox/adapters/http_sandboxes.py:15` (`TOKEN_HEADER`); dize olarak `modules/harness/adapters/rag_search.py:24` ve `modules/knowledge/adapters/rag_client.py:22`.
   - `x-hisar-caller-key`: sabiti `modules/knowledge/api/deps.py:11`'de (modülün api katmanında). `apps/rag_service/dependencies.py:18` bunu oradan alıyor. İki istemci dize yazıyor. Başlığın okunup doğrulanması da iki kopya: `knowledge/api/deps.py:21-23` ve `apps/rag_service/dependencies.py:52-54`.
   - Kurum realm'indeki Keycloak istemcisi `"hisar-portal"` 3 sabit + 1 dize: `modules/platform/adapters/keycloak_realm_users.py:18` (PORTAL_CLIENT), `hisar_core/org_token.py:31` (REQUESTER), `apps/portal_api/config.py:24` (başvuru realm'i ayarı), `apps/portal_api/dependencies.py:107` (`client_id="hisar-portal"` dizesi).
   - Düzeltme:
     - DBOS uygulama / kuyruk / iş akışı adları sahibinin sözleşmesinde tek tanım olsun. `RUNS_*` ve `HARNESS_EVENTS_QUEUE` `ports`'tan `harness/contract.py`'ye taşınsın. Abonelikler yalnızca sabitlerle kurulsun.
     - `x-hisar-*` başlıkları tek yerde tutulsun (`hisar_core/service_token.py`, `org_token.py`, `job_token.py` yanına `CALLER_KEY_HEADER`). Başlığın okunup doğrulanması tek bağımlılık işlevi olsun.
     - Kurum realm istemci kimliği `hisar_core.org_token`'daki tek sabitten okunsun.

2. **[ANAYASA §4 "Adaptör … hatalarını AppError'a tek fonksiyonda çevirir", §4.2.7, §13 (docs/03 sözleşmesi)] Hata eşlemesi kopyalanmış ve sözleşmeden kaymış.**
   - LiteLLM yanıt eşlemesi (`_raise_for_status`, `_is_budget`, `_send`) 3 kopya: `modules/harness/adapters/litellm.py:57-85,229`, `modules/inference/adapters/litellm_audio.py:48-80`, `modules/inference/adapters/litellm_chat.py:48-70`.
     - Harness kopyasının belgesi "Eşlemenin tek yeri" diyor; doğru değil.
     - Kopyalar ayrışmış: `gateway_rejected` harness'ta `r.status_code`, inference'ta sabit 400 dönüyor. 400 ile gelen bütçe aşımını yalnızca inference yakalıyor.
   - `gateway_unavailable` demeti 9 ayrı tanımda, 4 farklı mesajla ("Model gateway'i yanıt vermiyor", "Model geçidi yanıt vermiyor", "Model gateway'ine ulaşılamıyor", "Model geçidine ulaşılamıyor"). `identity_unavailable` 7 kez tanımlı.
   - Keycloak imzalı istemci kimliğiyle belirteç alma ve `_call` / `_admin` sarmalayıcısı iki kopya: `modules/platform/adapters/keycloak_realms.py:95-122` ve `keycloak_realm_admin.py:35-65`.
   - Kod / durum tutarsızlığı ve docs/03 kayması:
     - `queue_unavailable`: docs/03:1475 ve 2058'de 502. Kodda 503: `modules/voice/api/internal.py:20`, `modules/voice/api/batches.py:34`, `apps/portal_api/wiring/voice.py:162`.
     - `api_bridge_unavailable`: docs/03:1483'te 503. Kodda 502: `modules/connections/adapters/bridge_client.py:32`.
     - `validation_error` (docs: 422) 409 ile dönüyor: `modules/connections/services/mcp_service.py:256,258`, `oauth_flow.py:54`. 413 ile dönüyor: `modules/sandbox/api/sessions.py:123`.
   - `apps/litellm_admin/main.py:71,77,83` hata gövdesini elle kuruyor: `request_id` yok, `validation_error` 400.
   - `tests/test_error_codes.py` yalnızca kodun belgede bulunup bulunmadığına bakıyor; durum eşlemesini denetlemiyor.
   - Eşanlamlı kodlar var: `assistant_not_found` (10 kullanım) ile `not_found` + "Asistan bulunamadı" (4).
   - Düzeltme:
     - `hisar_core/errors.py` altında kod → (durum, varsayılan mesaj) kataloğu kurulsun (ör. `ErrorCode` StrEnum + tablo). Yapıcı tanınmış kodda durumu katalogdan alsın.
     - LiteLLM yanıt eşlemesi tek işleve indirilsin (ör. `hisar_core/gateway_errors.py`). Gerçekten değişen kısım parametre olsun (ör. 401/403'te dönen kod).
     - Keycloak belirteç alma tek sınıfta toplansın.
     - test_error_codes, docs/03'teki "HTTP" sütununu da karşılaştırsın.

3. **[ANAYASA §4.2.7, §4.2.1 (aynı ad aynı anlam), §7 güvenlik kuralının tek kaynağı] SSRF adres denetimi iki kopya; aynı ad farklı kural uyguluyor.**
   - `modules/harness/domain/webhook.py:21-43 clean_url` ile `hisar_core/urls.py:17-45 clean_url` karşılaştırması:

     | | Harness kopyası (webhook) | Çekirdek (`hisar_core.urls`) |
     |---|---|---|
     | İç ad son ekleri | 4 (`.local, .internal, .lan, .localhost`) | 11 (`.home, .intranet, .corp, .test, .arpa` dahil) |
     | Uzunluk sınırı | 500 (`URL_MAX`) | 300 (sihirli değer, `urls.py:27`) |
     | Sorgu dizesi | kabul | ret |
     | Port denetimi | yok | 443 / 8443 |
     | Alan adı deseni | yok | `_HOST` |

   - Webhook teslimi çıkış vekilinden geçse de "erken ve anlaşılır hata" katmanı iki farklı kural kümesi taşıyor.
   - Ayrıca `hisar_core/urls.py:40,42` SSO ve webhook için de `mcp_url_not_public` kodunu üretiyor; çekirdekte modüle özgü kod adı var.
   - Düzeltme: tek `clean_url` kalsın; farklılıklar adlı politika parametresi olsun (sorgu serbest mi, izinli portlar, en çok uzunluk). Kod adı modülden bağımsız olsun (ör. `url_not_public`). İç son ek listesi tek yerde dursun.

4. **[ANAYASA §6 madde 1 (seçilen bileşen kendi mekanizmasıyla kullanılır; yığında karşılığı olanı yazmak denetmen bulgusudur), §4.2.7] Sözleşme dataclass'ından API şemasına 720 alan elle kopyalanıyor.**
   - Örnek: `apps/portal_api/api/voice/calls.py:201-213`: `CallStatsOut(start=s, end=e, calls=v.calls, avg_duration_s=v.avg_duration_s, …)`, iç içe `CheckRateOut(item=c.item, met=c.met, …)`.
   - `modules/voice/contract/calls.py:113-135` (`CallStatsView`) ile `apps/portal_api/api/voice/calls.py:125-150` (`CallStatsOut`) alan alan aynı (20 satırlık kopya pencere).
   - Pydantic'in birincil belgesi (pydantic.dev/docs/validation/latest/concepts/models, "Arbitrary class instances"): "Pydantic can also validate arbitrary objects, by getting attributes on the object corresponding the field names … by setting the `from_attributes` configuration value". İç içe modeller de doldurulur: "model instances will be created from both top-level attributes and deeper-nested attributes". Depoda kullanım sayısı 0.
   - Düzeltme: portal şemalarında `ConfigDict(from_attributes=True)` taşıyan ortak bir taban model olsun (`apps/portal_api/api/schemas.py`). Çıkış `Model.model_validate(view)` ile yapılsın. Yalnızca ad ya da biçim değiştiren alanlar açık yazılsın. Ayrışan alanı yakalamak için kalan elle eşleme sayısı taban listesiyle kilitlensin.

**Orta**

5. **[ANAYASA §4.2.10, §5 O (`if/elif` değil kayıt / tip), §4.2.7] Değer kümeleri dört farklı biçimde tutuluyor; enum varken şema `str` kullanıyor.**
   - Enum tanımlı ama şema `str`:
     - `DocumentStatus` (`modules/knowledge/contract/records.py:20`) var; `modules/knowledge/api/public.py:60` ve `apps/portal_api/api/knowledge/schemas.py:87` alanı `status: str  # pending | processing | ready | failed`.
     - `RunStatus` (`modules/evaluation/contract/core.py:23`) var; `apps/portal_api/api/evaluation/schemas.py:83` alanı `status: str`.
   - `hisar_core.resource_access.Level` (IntEnum) var; `modules/platform/domain/access.py:43` alanı `level: str  # use | view | edit | delete`.
   - Değerleri yorumda sayılan çıplak `str` alan sayısı 30. Örnekler:
     - `modules/harness/domain/tasks.py:63` (koşu durumu)
     - `modules/harness/domain/four_eyes.py:21,34`
     - `modules/harness/contract.py:230`
     - `modules/connections/contract/__init__.py:37,161` (`identity_mode: str = "tenant"  # tenant | user | mixed`)
     - `modules/connections/contract/__init__.py:156` (`kind: str = "mcp"`)
     - `modules/evaluation/contract/core.py:110` (`target: str = "draft"`)
   - `identity_mode` dallanması 14 yerde, 7 dosyada. Kullanıcı sunucusu seçimi 3 kopya: `modules/connections/services/mcp_service.py:362`, `oauth_flow.py:124`, `domain/mcp.py:75`. Sözleşmedeki `McpConnection` yöntemi (`contract/__init__.py:47`) bunları kapsamıyor.
   - Ortam adı `"test"` / `"production"` 19 kez, 13 dosyada; yalnızca `ENVIRONMENTS` tuple'ı var (`studio/contract/embeds.py:12`).
   - Aynı işlev iki modülde birebir kopya: `modules/studio/services/checks.py:50-52 approved_mcp` ve `modules/conversations/services/chat_calls.py:262-264 _approved_mcp`.
   - Düzeltme:
     - Sözleşmede ve domain'de değer kümeleri `StrEnum`'a geçsin (projede baskın biçim bu: 15 örnek). Şema aynı enum'u kullansın.
     - `IdentityMode` ve `Environment` enum'ları sahibinin sözleşmesinde olsun.
     - Kimlik kipine bağlı kararlar `McpConnection` yöntemlerine alınsın.
     - Onaylı MCP kümesi connections sözleşmesinde tek okuma olsun.

6. **[ANAYASA §7.10, §4.2.3] İşletim değerlerinin kaynağı karışık; aynı değer birden çok yerde tanımlı.**
   - İşçi eşzamanlılığı üç ayrı kaynaktan geliyor:
     - ayardan: `runs_worker_concurrency`, `eval_worker_jobs`
     - limits.toml'dan: `VOICE_BATCH_CONCURRENCY`
     - kod sabitinden: `apps/portal_api/main.py:74-75` (`NOTIFY_JOBS`, `EVENT_JOBS`), `apps/agent_service/webhook_worker.py:24` (`WORKER_JOBS`), `apps/agent_service/runs_worker.py:86` (`worker_concurrency=2`)
   - Gömme boyutu 1024 üç kod / ayar tanımında ve göçlerde: `apps/rag_service/config.py:21`, `apps/ingest_worker/config.py:18`, `modules/harness/services/long_memory.py:28 DIMS = 1024`, ayrıca `migrations/0001,0024,0041,0080` (`vector(1024)`). Biri değişip öteki değişmezse arama sessizce bozulur.
   - Konuşma tanıma zaman aşımı: `apps/portal_api/wiring/voice.py:46 SPEECH_TIMEOUT_S = 120.0` kod sabiti, `apps/voice_service/config.py:11 speech_timeout_s = 120.0` ayar.
   - `apps/rag_service/main.py:51` ve `apps/voice_service/main.py:39` LiteLLM istemcisini `timeout=30.0` ile kuruyor; `CoreSettings.litellm_timeout_s` (120) atlanıyor.
   - Diğer dahili HTTP zaman aşımları yerinde sayı: `modules/harness/adapters/rag_search.py:28`, `modules/knowledge/adapters/rag_client.py:26` (30.0), `modules/connections/adapters/litellm_mcp.py:176` (40), `modules/connections/adapters/bridge_client.py:29`, `apps/ops_api/cli.py:96,128,263`.
   - Modele giden metin bütçeleri iki farklı biçimde:
     - limits.toml'da: `browser_result_chars`, `subtask_output_chars`
     - kod sabiti olarak: `modules/harness/services/toolbox.py:21 DOCUMENT_CHAR_BUDGET = 8000`, `code_tools.py:33 OUTPUT_TO_MODEL = 6_000`, `engine.py:96-97 ATTACHMENT_TOOL_RESERVE`, `MCP_SCHEMA_SHARE`, `tool_setup.py:48 SEARCH_TOOLS_LIMIT = 5`
     - Bu değerler modelin bağlamına göre ayarlanması gereken türden (sunucuda güçlü model, §7.10 ölçütü). Sınıflandırmayı TL yapar.
   - `MAX_COLLECTIONS = 20` üç modülde: `studio/contract/records.py:20`, `harness/domain/agent.py:8`, `knowledge/domain/search.py:12`. `TOPIC_LIMIT = 20` aynı modülde iki kez: `conversations/domain/question_insights.py:15`, `conversations/services/question_topics.py:19`.
   - DBOS yeniden deneme politikası 7 decorator'da sayıyla yazılmış (`max_attempts=6/4`, `interval_seconds=10/30`, `backoff_rate=2`). `RECOVERY_MAX = 3` üç kez tanımlı.
   - Denetim kaydındaki operatör kimliği iki işlevde iki farklı biçimde: `apps/ops_api/cli.py:79` (`operator:<kullanıcı>@<makine>`), `apps/ops_api/commands/limits.py:55` (`<kullanıcı>`). Aynı `audit_log`'a iki biçim yazılıyor.
   - `hisar_core/log.py:120` `LOG_LEVEL`'i ayar yerine doğrudan ortamdan okuyor.
   - Düzeltme:
     - Her değer için tek kaynak belirlensin: kurumdan kuruma değişen değer limits.toml'a, kurulum değeri `CoreSettings` / servis ayarına gitsin; ürün sabiti tek modülde adlandırılsın (diğerleri sözleşmeden okusun).
     - Gömme boyutu `models.toml` gömme rolünden ya da tek ayardan gelsin; göç bunu belgelesin.
     - Yeniden deneme politikaları `hisar_core/durable.py`'de adlı demetler olsun.
     - `operator_identity()` tek işlev olsun.

7. **[ANAYASA §6.1 Ç1 (çerçevede karşılığı olanı yazma), §4.2.7] Token tahmini üç farklı uygulamada, harness'ın geçmiş kırpması elle yazılmış.**
   - Üç tahminci:
     - `modules/harness/domain/context.py:12,20` (`ceil(len/3)` + `MESSAGE_OVERHEAD = 4`)
     - `modules/knowledge/domain/chunking.py:20,38` (`round(len/3.5)`)
     - `modules/connections/adapters/litellm_mcp.py:191` (`len // 3 + 20`)
   - `fit_history`, `total_tokens` ve `message_tokens` (`context.py:24-60`) LangChain'in hazır işlevlerinin karşılığı. Kurulu `langchain_core.messages.utils`'te mevcutlar (imza yerelde doğrulandı): `count_tokens_approximately(messages, *, chars_per_token=4.0, extra_tokens_per_message=3.0, …, tools=None)` ve `trim_messages`. Depoda kullanım sayısı 0. Yama değildir gerekçesi yazılı değil.
   - Düzeltme: harness'ta `count_tokens_approximately` (oran parametreyle) ve `trim_messages(strategy="last")` kullanılsın; reddedilecekse birincil kaynakla gerekçe yazılsın (§6). Harness dışındaki karakter / token oranı tek adlı sabitte tutulsun.

8. **[ANAYASA §4.2.7 üçlü kuralı] Modüller arası ve modül içi kopya kod.**
   - Grup yolu temizliği (`GroupReferences`) 5 adaptörde aynı SQL parçalarıyla yazılmış (`_IN_TREE`, `_ANY`, `_params`, `count`, `sole_use`, `remove`, `granted`):
     - `modules/knowledge/adapters/pg_group_refs.py:14-62`
     - `modules/studio/adapters/pg_group_refs.py`
     - `modules/connections/adapters/pg_group_refs.py`
     - `modules/voice/adapters/pg_tables.py:14-50`
     - `modules/marketplace/adapters/pg_tables.py`
     - Tablo adı f-string'le kurulamaz (§4), bu yüzden tam birleştirme kurala takılır. Ama tablo adı içermeyen yüklem ve parametre kısmı `hisar_core.resource_access` yanında tek tanım olabilir.
   - rag-service'e iki ayrı istemci var, iki ayrı `SearchHit` tipiyle: `modules/harness/adapters/rag_search.py` ve `modules/knowledge/adapters/rag_client.py`. Başlıklar, zaman aşımı ve hata eşlemesi aynı. Harness, knowledge sözleşmesindeki arama kapısını kullanabilir (B2 izinli).
   - Kanonik JSON üzerinden sha256 6 kopya:
     - `modules/platform/contract/core.py:244`
     - `modules/platform/domain/api_key.py:36`
     - `modules/harness/services/run_service.py:323`
     - `modules/studio/contract/definition.py:254`
     - `modules/studio/contract/skills.py:65`
     - `modules/inference/adapters/litellm_models.py:26`
     - Bunlardan ikisi aynı amaçla (idempotency istek özeti) yazılmış ve `default=str` farkıyla ayrışmış.
   - `Idempotency-Key` başlığı 3 uçta aynı kısıtlarla yazılmış (`Header(default=None, min_length=8, max_length=200)`): `apps/agent_service/api/runs.py:42`, `apps/portal_api/api/platform/api_keys.py:27`, `apps/portal_api/api/knowledge/documents.py:46`. `apps/portal_api/api/harness/tasks.py:226` başlığı doğrulamadan ham okuyor.
   - `_user_id` aynı modülde 3 kopya: `modules/conversations/services/conversations.py:240`, `attachments.py:99`, `feedback.py:127`.
   - Metin temizleme (NFC + boşluk + uzunluk + `validation_error`) 19 yerde, 7 modülde (ör. `studio/domain/assistant.py:18-30` ile `knowledge/domain/collection.py:34-45` neredeyse aynı). `hisar_core/text.py` var ama yalnızca `slugify` içeriyor.
   - İşçi ana döngüsü (sinyal → `metrics.serve` → `durable.launch` → bekle → `shutdown`) 4 kopya: `apps/ingest_worker/main.py:25-38`, `apps/agent_service/runs_worker.py:78-`, `apps/agent_service/webhook_worker.py:35-`, `apps/voice_service/worker.py:66-`.
   - JWKS önbelleği ve kid arama 2 kopya: `hisar_core/org_token.py:52,119-` ve `modules/platform/adapters/keycloak_oidc.py:23,188-207` (`_ALGORITHMS` ve `_JWKS_MIN_REFRESH_S` iki kez).
   - Düzeltme:
     - `hisar_core`'a altyapı yardımcıları gelsin: `canonical_digest`, `IdempotencyKey` bağımlılığı, `clean_text(raw, max, label)`, `durable.run_worker(...)`, JWKS önbelleği.
     - Harness aramayı knowledge sözleşmesinden yapsın.
     - Modül içi `_user_id` tek okuma olsun.
     - Grup yolu SQL parçası tek tanım olsun.

9. **[ANAYASA §4.2.3 (global değişken yok), §6 madde 1] İş akışı modüllerinde 8 kez `global _service` + `bind()` kalıbı.**
   - Dosyalar:
     - `modules/harness/workflows/runs.py:25-32`
     - `modules/platform/workflows/notify.py:19-25`
     - `modules/connections/workflows/team.py:22`
     - `modules/evaluation/workflows/eval.py:32`
     - `modules/harness/workflows/tasks.py:26`
     - `modules/harness/workflows/webhook.py:24`
     - `modules/voice/workflows/batch.py:28`
     - `modules/voice/workflows/call.py:22`
   - Her dosyada "bağlanmadı" denetimi tekrar ediyor.
   - DBOS'un belgelenmiş mekanizması (docs.dbos.dev/python/reference/decorators): "Classes with instance methods should extend from `DBOSConfiguredInstance`" ve `@DBOS.dbos_class`; örnek adı kurtarma kaydına yazılır.
   - Düzeltme: iş akışları `DBOSConfiguredInstance` örneklerine taşınsın. Ya da global kalıbın neden seçildiği birincil kaynakla ADR'ye yazılsın (TL kararı).

10. **[ANAYASA §4.2.3, §4.2.7] Hız sınırı kovaları serbest f-string; pencereler sihirli sayı; kovalar modüller arasında gizlice paylaşılıyor.**
    - 14 `limiter.hit(...)` çağrısı, pencereler sayıyla (`60` ×8, `3600` ×3, `86400` ×2).
    - `"agent:{tenant}"` kovası hem `modules/platform/adapters/call_keys.py:55` hem `apps/portal_api/views/embed_service.py:210` tarafından yazılıyor.
    - `"search:{tenant}"` kovası hem `modules/knowledge/services/public_api.py:75` hem `collection_search.py:25` tarafından yazılıyor.
    - Paylaşım niyetliyse sözleşmede değil, dizede duruyor; bir tarafta ad değişirse sınır sessizce ikiye bölünür.
    - Ad biçimi de tutarsız: `keycreate`, `task-trigger`, `embed-session`, `chatfile`.
    - Düzeltme: `RateBucket` StrEnum ve pencereyi içeren adlı tanım (ör. `PER_MINUTE = 60`) `hisar_core/ratelimit.py`'de olsun. Paylaşılan kova sahibinin sözleşmesinden okunsun.

**Düşük**

11. **[ANAYASA §4.2.1, §4 dosya düzeni] Adlandırma tutarsızlıkları.**
    - Harness Postgres adaptörlerinde 8 sınıf `Db*` / `*_db.py` kalıbında (`runs_db.py:61 DbRunStore`, `idempotency_db.py:13 DbRunIdempotency` …). Projenin geri kalanı `Pg*` / `pg_*.py` (76 dosya).
    - `modules/connections/adapters/pg_bridge_store.py:31` içinde sınıf `DbApiStore` (dosya ve sınıf öneki uyuşmuyor).
    - Aynı rol için iki sonek: adaptörde `Repository` 25 / `Store` 17, Protocol'de 22 / 20.
    - §4 düzenindeki `repositories/` dizini hiçbir modülde yok; depolar `adapters/` altında. Anayasa ile kod ayrışmış (TL ya düzeni ya metni düzeltir).
    - `EVAL_WORKFLOW = "studio.eval"` evaluation modülünde (`modules/evaluation/contract/core.py:20`).
    - Kuyruk adları karışık: tireli (`agent-runs`, `voice-batch`) ve düz (`notify`, `tasks`).
    - Logger adı: `"hisar.*"` dizesi 82, `__name__` 8.
    - Düzeltme: harness `Db*` sınıfları `Pg*`'ye; dosya öneki = sınıf öneki kuralı (S11).

12. **[ANAYASA §4.2.2 bayrak parametresi] Konumsal bool parametresi 221 / varsayılanlı 96 (FBT001 / FBT002).**
    - Örnekler: `modules/*/adapters/pg_crypto_rewrap.py rewrap(..., check: bool)`, `modules/studio/services/archive.py:48 archive(..., cancel_runs: bool = False)`, `_send(..., stream: bool = False)` (harness / inference).
    - Bir kısmı veri alanı (bayrak değil). Sayı bir üst sınır, hepsi ihlal değil.
    - Düzeltme: yeni koda FBT kuralı ve taban listesi (S1).

13. **[ANAYASA §7.7 güvencesinin tek yeri] LangSmith izlemesini kapatan ortam yazımı iki giriş noktasında kopya.**
    - `apps/agent_service/main.py:4-5`, `runs_worker.py:13-14`.
    - LangChain'i dolaylı yükleyen diğer süreçler (ör. portal-api, `marketplace/domain/package.py` üzerinden) bu güvenceyi taşımıyor; Compose ortamında olup olmadığı bu turda doğrulanmadı.
    - Düzeltme: tek yerde dursun (Compose ortamı ya da `hisar_core` açılışı); bir test denetlesin.

STANDART ÖNERİSİ (mimari teste bağlanabilir; mevcut ihlaller §15 cırcırı gibi taban listesine yazılır, liste yalnızca küçülür)

- S1. **Ruff kural genişletmesi:** `PLR2004` (`allow-magic-value-types` ile 0/1/-1/"" serbest), `FBT001`, `FBT002`, `PLW0603`, `N`, `RUF100`. Ruff'ta taban listesi olmadığı için mevcut ihlaller ya `per-file-ignores` taban listesiyle tutulur ya da `test_code_standard.py` ruff JSON çıktısını dosya → sayı taban listesiyle karşılaştırır (sayı artamaz).
- S2. **Süreçler arası ad tekilliği (AST):** `Queue(...)`, `Subscription(...)`, `durable.launch(...)` ve `@DBOS.workflow(name=...)` argümanı `ast.Constant` olamaz, ad olmalıdır. Her DBOS uygulama / kuyruk / iş akışı dizesi depoda tam bir kez atanır.
- S3. **Başlık tekilliği:** `^x-hisar-` ile başlayan dize değişmezi yalnızca `hisar_core/*.py` içinde ve her biri bir kez geçer (regex testi).
- S4. **Hata kataloğu:** test_error_codes genişletilir. Her kod tek bir HTTP durumuyla kullanılır ve bu durum docs/03 "HTTP" sütunuyla aynıdır (çok durumlu kodlar docs/03'te açıkça "409 / 502" yazılı olanlarla sınırlı). Modül düzeyindeki `("kod", durum, …)` demetinde aynı kod iki dosyada tanımlanamaz; paylaşılan kod `hisar_core.errors`'tan alınır.
- S5. **Sabit tekilliği:** modül düzeyindeki `AD = değer` sabitlerinde aynı (ad, değer) çifti birden çok dosyada bulunamaz (ör. `MAX_COLLECTIONS = 20` ×3); taban listesiyle.
- S6. **Değer kümesi tipi:** `contract/` ve `domain/` altındaki dataclass'larda `status | state | kind | mode | level | target | channel | outcome | identity_mode` adlı alanlar çıplak `str` olamaz; `StrEnum` ya da `Literal` olmalıdır. Pydantic şeması, sözleşmedeki enum'u kullanır.
- S7. **Kopya blok:** normalleştirilmiş 6 satırlık pencere testi (scratchpad/dups.py mantığı, `tests/test_duplication.py`). Bugünkü 13 dosya grubu taban listesine yazılır; yeni grup kırmızı olur.
- S8. **Zaman aşımı ve pencere:** `timeout=`, `timeout_s=`, `interval_seconds=`, `max_attempts=` argümanına sayı değişmezi verilemez; yalnızca ayar ya da adlı sabit (AST).
- S9. **Ortam okuma:** `os.environ` / `os.getenv` yalnızca `hisar_core/config.py`, `hisar_core/vault.py` ve betiklerde (AST). LangSmith kapatma tek yerde.
- S10. **Şema eşlemesi:** `apps/portal_api/api` altında `x=v.x` desen sayısı dosya başına taban listesinde; yeni şema `from_attributes` tabanından türer.
- S11. **Adaptör adı:** `adapters/` altında dosya öneki = sınıf öneki (`pg_` → `Pg`, `http_` → `Http`, `litellm_` → `LiteLLM`, `keycloak_` → `Keycloak`, `redis_` → `Redis`, `s3_` → `S3`); `Db*` öneki yasak.
- S12. **Hız sınırı:** `limiter.hit` çağrısının ilk argümanı `RateBucket` üyesiyle başlar, üçüncü argümanı adlı pencere sabitidir (AST).

ÖNERİLER (karar etkilemez)
- `modules/evaluation/services/evaluation_service.py:106` ve `runner.py:105` okunamayan model cevabında "bir kez daha sor" döngüsü kullanıyor. Inference sözleşmesindeki `complete_json` (katı `json_schema`, `modules/inference/adapters/litellm_chat.py`) bu iş için hazır. Bir sonraki dokunuşta değerlendirilmeli; bu turda model desteği doğrulanmadı.
- Sayfalama standardı yok: `limit` üst sınırı 100 / 200 farklı, `offset` sınırı tek uçta (`apps/portal_api/api/voice/calls.py:177`). Liste uçları büyüdükçe ortak bir `Page` şeması düşünülebilir.
- `hisar_core/urls.py:27`'deki `300` ve `org_token.py:137,139`'daki durum sayıları da S1 kapsamına girer.
- Ölçüm betikleri depoya yazılmadı. Kopyaları şu dizinde: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/
  - plr2004.txt
  - apperr.py
  - dups.py
  - names2.py
  - cls.py
  - protos.txt
