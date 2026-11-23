# DZ3 — Düzenli denetim düzeltmeleri, 3. dalga: güvenlik ve sağlamlık

**Durum: tamamlandı (2026-11-23) — teslim kapısı ikinci tur UYGUN: `docs/denetim/2026-11-23-dz3-teslim-2.md` (son commit b4dadb25). Sürüm 5 — sürüm 4 @ 23b20e1f ŞARTLI UYGUN (`docs/denetim/2026-11-23-dz3-v4-tasarim.md`), dört şart §H'ye işlendi. Sürüm 4: teslim düzeltmesi (§H; sürüm 3 @ e6de006 UYGUN, uygulandı; teslim kapısı ŞARTLI UYGUN:
`docs/denetim/2026-11-23-dz3-teslim.md`). Sürüm 3: denetmen şartları işlendi (sürüm 1 @ 7e1bc911, sürüm 2 @ beb26070, ikisi ŞARTLI UYGUN:
`docs/denetim/2026-11-22-dz3-tasarim.md`, `-dz3-v2-tasarim.md`). TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı
uygula ." TL kararları (2026-11-22): A3 saga ve A5 saat dilimi kapsama girer ("İkisi de girsin"); C8 kasa erişim yolu
başlatma konteyneri ailesi — tmpfs birimi başlatma konteyneri çıkınca boşaldığı için (denetmen kaynakta
doğruladı) yan konteyner biçimi (c1); TL'ye raporda bildirilir. Sürüm 4 için denetmen tasarım kapısı bekliyor.** Kaynak:
`docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md`. DZ2'nin koruma testleri yerindeyken yapılır.

## A. Backend (adım 1–5)

1. **Sözleşme testleri (backend 3, §9).**
   - Envanter: 9 modülde 96 `Protocol` sözleşmesi; 75'inin adı `tests/contracts/`'ta geçmiyor (liste ekte, §G).
   - Her sözleşme için **sağlayıcı tarafı** (sahte ve gerçek uygulama aynı testle, `params=["sahte", "<gerçek>"]`;
     gerçek Postgres deposu, HTTP istemcisi ya da geçit — testcontainers / yerel yığın) ve **kullanıcı tarafı**
     (sözleşmeyi kullanan modülün sahteyle davranışı; emsal `tests/contracts/sandbox/test_sandbox_domains.py`).
   - CI kapsaması: HTTP istemcili sözleşmelerde gerçek taraf servisin kendi uygulamasına süreç içi
     `httpx.ASGITransport` ile bağlanır (CI'da koşar); yalnızca dış bileşene giden sözleşmeler canlı işaretli kalır:
     ChatGateway, EmbeddingGateway, RerankGateway, AudioGateway, ModelGateway, AssistantGateway (LiteLLM / model
     geçidi), SpeechStreamer, SpeakerRegistry (ses motoru), Sandboxes, SandboxFiles (k3s kümesi). Liste uygulama
     sırasında ölçülerek kesinleşir; canlıya kalan her sözleşme teslim kaydında gerekçesiyle yazılır.
   - Sahteler `tests/contracts/<modül>/fakes.py`'de, tek kaynak. Portal API'nin 70 sahte sınıfı
     (`tests/portal_api/fakes.py`, 2770 satır) modül sırasıyla bunlarla değiştirilir: platform → studio →
     knowledge → connections → harness → conversations → evaluation → voice → marketplace → sandbox / inference.
     Her modül ayrı commit; `fakes.py` sonunda silinir.
   - Hazır çözüm notu: pytest parametreleme + mevcut testcontainers / canlı test düzeni; yeni araç yok.
2. **Kira yaşam sinyali (backend 9, §5).**
   - Port: `Gate.enter(tenant)` kira kimliği döner; `renew(tenant, lease)` ve `leave(tenant, lease)` (kimlikle
     silme, başka girişin kirası silinmez). Sahte aynı davranışı uygular.
   - Adlı sabitler: `LEASE_S` (kısa) ve `HEARTBEAT_S`; en uzun koşu süresi kısıtlardan hesaplanır ve
     `JOIN_MAX_S` (`thread_runs.py:30`) buradan türer; `RedisGateProbe.load` aynı süreyi kullanır.
   - Bırakma `anyio.CancelScope(shield=True)` içinde; `anyio` kilitteki sürümle (4.15.1) açık bağımlılık (yeni
     paket değil). Modül globali `_RELEASES` kalkar.
   - Test: sahte ve gerçek Redis aynı testle (`params=["sahte", "redis"]`, testcontainers, CI'da): yaşam sinyali
     durur → kira süre sonunda düşer; başka girişin kirası silinmez.
   - Hazır çözüm notu: Redis sıralı küme + Lua (bugünkü yapı, süre puanla) seçildi; Redis 7.4 `HEXPIRE` (alan başına
     süre) alternatif, ancak kurum başına sayım `ZCOUNT` ile tek çağrı olduğu için sıralı küme kalır. DBOS bu canlı
     kapıyı karşılamaz (§6.1 Ç5).
3. **Bağlantı yaratımı saga / idempotency (backend 10, §5) — kapsam büyür.**
   - (i) Önce DB satırı: `mcp_connections` / `api_connections`'a `status` (`provisioning → ready | failed`),
     tekillik ve kurum sınırı aynı işlemde. MCP kurum kimliği sırrı `Crypto` portuyla (`api-secrets` transit)
     satıra şifreli yazılır. İş akışı girdisi yalnızca kiracı + bağlantı kimliği (§8 DBOS, `test_dbos_ids_only`).
   - (ii) Dış yaratım idempotent: LiteLLM `NewMCPServerRequest.server_id` = bağlantı kimliği; karma kipteki
     (`mode == "mixed"`) kullanıcı sunucusu için ikinci deterministik kimlik (bağlantı kimliğinden UUIDv5). Sabitlenen
     LiteLLM v1.103.4 `add_mcp_server` var olan `server_id`'de 400 dönüyor (denetmen doğruladı); 400'den sonra
     `GET /v1/mcp/server/{id}` ile varlık doğrulanır, ileti metnine bakılmaz; sunucu yoksa 400 hata olarak işlenir.
   - (iii) Zaman aşımı / `failed`: telafi adımı LiteLLM sunucusunu siler (404 kabul), `audit_log` kaydı.
   - (iv) `Idempotency-Key` platformun var olan `idempotency_keys` altyapısıyla.
   - (v) Yanıt sözleşmesi: uç iş akışını başlatır ve sonucu bekler (bugünkü eşzamanlı davranış ve `_probe` sonucu
     korunur; zaman aşımında `202` + `status=provisioning`, ön yüz yoklar). docs/03 ve ön yüz bağlantı formu
     güncellenir.
   - (vi) `api_connections_service` aynı iş akışını kullanır (sır zaten şifreli, belirteç deterministik).
   - Göç (geriye uyumlu: sütun varsayılanı `ready`), docs/02, docs/03.
   - Hazır çözüm notu: DBOS iş akışı (§5 saga, yığında); kendi durum makinesi yazılmaz.
4. **İstek durumu nesnede değil (backend 11, §6.1 Ç3).**
   - Tipli durum şeması (`AgentMiddleware.state_schema`): tur sayısı, yedek model kararı, açılan araçlar.
   - Model katmanı `awrap_model_call` → `ExtendedModelResponse(model_response, command=Command(update=…))`
     (langchain 1.4.4 `agents/middleware/types.py:291-315`); `allow()` çağıran araç (`harness_tools.py:44`) durumu
     `Command` dönerek günceller.
   - Koşucu `fallback_used`'ı (`run_record.py:53`) son durumdan okur.
   - Benzer alanlar `Toolbox.last_exec` (`toolbox.py:168`) ve `BrowserTools.steps` de kapsama alınır.
   - Test: checkpoint'li koşu onayda durur, devam eder; durum alanları korunur, nesne alanı kalmaz.
5. **Saat dilimi yapılandırmadan (backend 4, §7.15) — kapsam büyür.**
   - Tam envanter (`git grep "Europe/Istanbul"`): planın 8 noktası + `harness/adapters/dbos_task_scheduler.py:25`,
     `harness/ports/tasks.py:71`, `harness/contract.py:258`, `voice/contract/calls.py:22,90`,
     `apps/portal_api/api/harness/schemas.py:49`, `api/views/schemas.py:115,233`,
     `frontend/src/features/tasks/schedule.ts:2`.
   - Saklama: `tenants.timezone` (metin, boş olabilir; göç, docs/02); kurulum varsayılanı `Settings.default_timezone`
     (varsayılan "Europe/Istanbul", compose ortamından değiştirilebilir; `services.toml` sır dosyası olduğu için
     değil). Okuma platform sözleşmesinde `TenantAccount.timezone(tenant)`.
   - Değiştirme: `PUT /tenants/me/timezone`; izin, var olan kurum ayarı izni yeterliyse o (uygulamada katalogdan
     seçilir, §1 hedef 4), değilse katalogda varsayılan rolleriyle (`PermInfo.roles`) yeni izin — kod rol adıyla karar
     vermez (§7.18); yeni izinde sunucuda `make kc-sync-realms`; `access_map`, docs/03;
     doğrulama IANA adı (`zoneinfo.available_timezones()`); portal Ayarlar'da seçici.
   - Değişince: kurumun DBOS cron kayıtları yeni dilimle yeniden kurulur; günlük kota ve aylık bütçe sınırları
     değerlendirme anında geçerli dilimle hesaplanır (değişiklik bir sonraki sınırdan itibaren etkili, docs/11'e
     not).
   - Ön yüz dilimi `/tenants/me`'den alır. API açıklamaları "kurumun saat dilimi" der.
   - Testler: sağlayıcı + kullanıcı tarafı sözleşme testi (harness, voice, portal görünümü); API: yetkisiz, geçersiz
     ad, çapraz kiracı 404; cron yeniden kurulumu.
   - **Sessiz yakalama (backend 13):** soket kapatmada ve egress_proxy'de `OSError`'a daraltma; `test_logging`
     `suppress(Exception)`'ı da kapsar.
   - **Kasasız üretim (§7.16):** ölçüt `infra/env_secrets.py` `RELAXED_ENVS` ile aynı (yalnızca `local`, `test`
     gevşek); `HISAR_ENV` uygulama servislerine verilir, `Settings` alanı; denetim tek yerde (`make_crypto`): gevşek
     olmayan ortamda kasa yoksa açılış hatası; `production_problems` (`make check-env`) aynı koşulu denetler. Test:
     üretim ortamı + kasa yok → açılış hatası.
   - **Günlükte değer sızıntısı:** Postgres'te `log_error_verbosity = terse` (DETAIL, HINT, QUERY, CONTEXT gider) ve
     `log_min_error_statement = panic` (hatalı ifade yazılmaz); compose'daki postgres `command:` `-c` bayraklarıyla
     (§7.7, PostgreSQL 16 belgesi); RustFS günlüğündeki
     maskeli gizli anahtar parçası Alloy `stage.replace` ile tamamen maskelenir.

## B. Ön yüz (adım 6–7)

6. **Oturum ve dışa aktarım güvenliği.**
   - `lib/session-state.ts` anahtarları kullanıcı kimliğiyle (çıkış yapılmadan süresi dolan oturum da kapsanır);
     `use-logout` tüm oturum taslaklarını siler. Test: çıkış → başka kullanıcı girişinde taslak yok.
   - **CSV:** tek `lib/csv.ts` (BOM, `;`, tırnak); formül etkisizleştirme yalnızca metin hücrelerinde, önek kümesi
     `= + - @`, sekme, CR (OWASP); sayı hücreleri (`-5`) bozulmaz; dört kopya kalkar. Hazır çözüm notu: yığında CSV
     kütüphanesi yok, 30 satırlık kendi yardımcımız.
   - **Onaylayıcı seçici:** hata varken kaydetme engellenir; hata durumu `ErrorState`.
   - **Koşu deposu:** `use-chat-run.ts` modül globali bir React bağlamına (uygulama kökünde sağlayıcı) alınır;
     `QueryClient` sunucu durumu için ayrılmış kalır. Test için `clearChatRuns()` dışa aktarımı kalkar.
7. **Güvenliğe duyarlı arayüz testleri (ön yüz 4).** Kural düzenleyici (koşul, etki, kanal), onay paneli
   kararları, webhook olay seçimi, sandbox alan listesi için Testing Library davranış testleri; saf kural
   fonksiyonları ayrıca.

## C. Yığın / altyapı (adım 8–9)

8. **Sırlar kasaya (yığın 8) — erişim yolu: başlatma konteyneri (TL kararı).**
   - Kapsam: voice-agent `PORTAL_TOKEN_VOICE_AGENT`, `REDIS_VOICE_AGENT_PASSWORD`; watermark
     `WATERMARK_TOKEN_PORTAL/VOICE`.
   - Erişim yolu seçenekleri (hazır çözüm notu):
     - **(c1) seçilen — kasa okuyucu yan konteyner:** mevcut backend imajı (`hisar_core.OpenBaoSecrets`, hvac zaten
       içinde) servis başına `secrets-<servis>` yan konteyneri olarak koşar: AppRole ile okur, sırrı paylaşımlı
       `tmpfs` birimine dosya olarak yazar ve **ayakta kalır** (birimi tutar; tek seferlik konteyner çıkınca yerel
       sürücü tmpfs'i ayırıyor — moby `local.go`, denetmen doğruladı). Sağlık denetimi dosyanın varlığı; servis
       `depends_on: service_healthy`, ikisi de `restart` politikalı; döndürmede yan konteyner yeniden okur.
       voice-agent / watermark `*_FILE` değişkeninden okur. Yeni bağımlılık ve kopya kasa kodu yok; diskte sır yok.
       Doğrulama (yerel, `make up-app` sonrası): servis tek başına `restart` → sır okunuyor; `docker compose restart`
       → sır okunuyor.
     - (a) OpenBao Agent process supervisor (`env_template` + `exec`) — belgeye göre "public beta".
     - (b) İki kilide `hvac` + kasa istemci kodunun kopyası (§7.14 yeni bağımlılık, §4.2.7 kopya).
   - Seçilen yol için `infra/openbao/services.toml` AppRole girişleri, `vault` ağı üyeliği (watermark yalnızca
     başlatma konteyneriyle), `test_openbao_config` kuralı, `docs/18` döndürme satırları; `env-sync` ve compose
     ortamı temizlenir.
   - **Sabit sürüm (yığın 6, 7):** voxcpm — taban vLLM-Omni imajının kurulu paketleri kısıt olarak verilip
     `uv pip compile --generate-hashes` ile özetli gereksinim dosyası (voxcpm dahil), kurulum
     `pip install --require-hashes --no-deps -r`; Dockerfile `tests/test_images_pinned.py` listesine girer.
     dcgm-exporter `etiket@özet`, testteki muafiyet silinir. mcp-demo tek Python özetine iner.
   - `pyproject.toml`'a doğrudan import edilen geçişli paketler açık bağımlılık (`mcp`, `langchain-core`,
     `psycopg-pool`, `botocore`, `kubernetes-asyncio`, `anyio`; sürüm kilitteki aynı, yeni paket yok).
9. **CI güvenlik taraması (yığın 13, TL kararı verildi).**
   - `pip-audit`: önem süzgeci yok (README), bu yüzden **her bulguda kırmızı**; istisnalar depoda
     `infra/security/pip-audit-ignore.txt` (kimlik, gerekçe, bitiş tarihi) → `--ignore-vuln`; bitiş tarihi geçmiş
     istisna testi kırar. Üç kilit taranır (backend, `infra/voice-agent`, `infra/watermark`; `uv export` ile).
   - `npm audit --omit=dev --audit-level=high`.
   - Gecelik Trivy (GitHub Actions `schedule`; başarısız iş bildirimi): compose'daki dış imajlar (özetle),
     `trivy fs` ile üç `uv.lock` ve `package-lock.json` (`--severity HIGH,CRITICAL`), gecelik derlenen watermark ve
     sandbox imajları; voice-agent imajı (torch'lu, büyük) kilit taramasıyla kapsanır.
   - Semgrep yok. `infra/security/scan.sh` bu yapıya göre güncellenir; docs/08.

## D. Kayıt notu

2026-10-25 tarihli 7 TA commit'inin biçim dışı onay satırı (yığın 14) geçmiş yeniden yazılmadan düzeltilemez
(force-push yok); `docs/denetim/`'e not olarak düşülür, `tl_approval.py` bugün biçimi zaten denetliyor.

## E. Kararlar

| Karar | Durum |
|---|---|
| Saat dilimi kaynağı | **karar verildi:** kurum ayarı, varsayılanı kurulum ayarı (TL, 2026-11-22) |
| CI güvenlik taraması | **karar verildi:** pip-audit + npm audit CI'da, Trivy gecelik; Semgrep yok (TL, 2026-11-22) |
| voice-agent / watermark kasa erişim yolu | **karar verildi:** başlatma konteyneri (TL, 2026-11-22); denetmen bulgusuyla yan konteyner biçimi (c1) |
| A3 saga ve A5 saat dilimi kapsamı | **karar verildi:** ikisi de girer (TL, 2026-11-22) |

## F. Belge ve doğrulama

- Belgeler: docs/02 (saat dilimi, bağlantı durumu, şifreli MCP sırrı), docs/03 (`Idempotency-Key`, saat dilimi
  ucu, bağlantı yanıtı), docs/07 (durum şeması, kira), docs/08 (CI ve gecelik tarama, check-env), docs/11 (saat
  dilimi değişiminde sınırlar), docs/18 (kasaya taşınan sırlar).
- API testleri: `Idempotency-Key` tekrarı, saat dilimi ucu (yetkisiz, geçersiz, çapraz kiracı 404); OpenAPI
  değişince `npm run gen:api` ve `test_openapi_contract`.
- Adım başı commit; ruff, pytest (pipefail), ön yüz dörtlüsü; kira için yaşam sinyali kesme testi, saga için
  yarıda kesilen açma testi (gerçek Postgres + DBOS + LiteLLM yerel). Sırlar adımı yerelde `make up-app` ve
  servis sağlığı. Teslimde denetmen teslim kapısı. Sunucu: `update.sh --full` + kasa yazımı (kök gerekirse
  init.json akışı).

## H. Teslim düzeltmesi (sürüm 4; teslim kapısı şartları 1–4)

TL kararları (2026-11-23): şart 1 "Geçici admin ver", şart 2 "Şimdi, DZ3 düzeltmesi", şart 3 klasör modül başına,
içinde sözleşme başına dosya ("Evet, böyle böl"). Yeni teknoloji yok; ürün kodu yalnızca H3'teki docstring.
Adım başı commit, sıra H1 → H2 → H3 → H4, sonda yeniden teslim kapısı.

- **H1. `Chat` sözleşme testi (şart 2; v4 şart 1).** `modules/conversations/contract/services.py:36` `Chat` için
  `tests/contracts/conversations/test_chat.py`: sağlayıcı tarafı gerçek `ChatService` iki kapsamda (sahte `FakeWorld`
  ↔ `PgTenantScope`, `scope` fikstürü; `PlatformCallKeys`, `FakeChatKeyStore`, `FakeAssistantGateway`,
  `FakeModelGateway` — `test_conversations.py:71-72` düzeni). **Sahte `Chat` yazılmaz** (ikinci kullanıcısı yok;
  router testleri gerçek `ChatService`'i sahte geçitlerle kullanıyor). Kullanıcı tarafı, emsal
  `test_sandbox_domains.py` / `test_conversations.py` gibi testin docstring'inde ve assert'lerinde: router'ların
  dayandığı `ask` / `stream` (`api/knowledge/collections.py:126,138`), `ask_assistant` / `stream_assistant` (taslak
  dahil) ve `ask_preview` / `stream_preview` (`api/studio/assistants.py:157,167,300`) ile erişim hataları. §G
  envanterinin sayımı düzeltilir: §G'de 71 ad (planın "75"i eski sayım) + `Chat` = 72 sözleşme, hepsi testli.
- **H2. Sahteler sahte sınıf başına dosyaya (şart 3; v4 şart 2–3; ANAYASA §4, ADR-094 madde 5 — metin değişmez).**
  `tests/contracts/<modül>/fakes.py` → `tests/contracts/<modül>/fakes/` paketi. **Birim: sahte sınıf başına dosya**
  (sınıf bölünmez; yalnızca taşıma, davranış değişmez). Dosya adı sınıfın uyguladığı sözleşmenin ya da portun adı,
  snake_case: `FakeUsers` (Members + kullanıcı portları) → `fakes/users.py`, `FakeTenants` (TenantAccount + kurum
  portu) → `fakes/tenants.py`, `FakeRateLimiter` → `fakes/rate_limiter.py`. Birden çok sözleşme uygulayan sınıfın
  dosyası sınıf adından türer (`Fake` öneki atılır). Yalnızca birlikte kullanılan çok küçük kardeş sınıflar
  (ör. bir deponun kayıt satırı dataclass'ı) sahibinin dosyasında kalır. Paylaşılan yardımcı tek kullanıcısının
  dosyasında durur; ikinci kullanıcı kardeş dosyadan import eder (`tests.contracts.<m>.fakes.<dosya>`, paketten değil
  — döngü olmasın); dosyalar arası kullanılan `_` önekli adlar genel ada çevrilir. `common.py` / `helpers.py` yok
  (§4). `fakes/__init__.py` bugünkü adları yeniden dışa verir (`modules/*/contract/__init__.py` emsali, `# noqa:
  F401`); dış içe aktarmalar değişmez. On iki modülün hepsi (core dahil); modül başına bir commit, tam takım yeşil.
  `tests/contracts/world.py` sahte değil kapsam olduğu için kalır. Koruma: `tests/test_modules.py`'deki dosya
  boyutu testinin taramasına `tests/contracts/**/fakes/*.py` eklenir, sınır mevcut `MAX_LINES` (taban yok; ikinci
  tanım yok). DZ4 planındaki `tests/contracts/<modül>/fakes.py` yolları DZ4 sürüm 14'te `fakes/` olur.
- **H3. `add_delivery` farkı (şart 4).** Başka kurumun webhook'una teslim Postgres'te bileşik FK hatasıyla (göç
  0041) reddediliyor, sahte kabul ediyor. `modules/harness/contract.py:325` docstring'ine ön koşul yazılır ("webhook
  çağıranın kurumunda olmalı; değilse yazım reddedilir, hata türü tanımsız"); sahte reddetmeye uydurulur
  (`LookupError`), `FakeWebhooks` docstring'indeki "sessizce etkisiz" ifadesi `add_delivery` için düzeltilir.
  `test_webhook_settings.py`'de her taraf kendi hata türüyle assert edilir (sahte `LookupError`, Postgres
  `sqlalchemy.exc.IntegrityError`); "satır yazılmadı" Postgres'te yeni bir işlemde denetlenir.
- **H4. Tarayıcı doğrulaması (şart 1, §13 Ekran).** Yerel deneme kurumundaki (deneme-1884ab) test hesabına geçici
  admin rolü (kurumun rol atamasıyla, yalnızca yerel), sonra rol `member`'a geri alınır. Saat dilimi seçici (Ayarlar ›
  Kurum) ve bağlantı formunun "Kuruluyor" durumu 1440×900 ve 390×844'te: yükleniyor, boş / varsayılan, hata, dolu;
  kaydetme ve klavye gezintisi. Ekran görüntüleri teslim notuna. Hata bulunursa düzeltme ayrı commit. (Kod
  değişikliği değil; 2026-11-23'te yapıldı, rol geri alındı. Görülen eski taşma — `mcp-panel/connections.tsx:111`
  satır düğmeleri 390 pikselde kesiliyor, F1'den — DZ5'e not.)

**Ertelenen (teslim kaydı kararı):** `Sandboxes.browser_endpoint` imzası ve `save_catalog` docstring'i DZ4 adım 10;
pyright tabanında taşınan öğe kuralı DZ4 §0.1 (TL 2026-11-23 "DZ4'te kural yazılsın").

## G. Ek: testsiz sözleşmeler (2026-11-22)

ActionWriteCounts AgentInstructions AgentSource ApiConnections ApiKeys AssistantAppearance AssistantArchiving
AssistantDefinitions AssistantDependencies AssistantFacts AssistantGateway AssistantLookup AssistantProbe
AssistantPublishing AssistantSlugs Attachments AudioGateway CallInsights CallKeys Catalog CentralLexiconAdmin
CentralWaitPhrasesAdmin ChatGateway CollectionArchiving CollectionLookup CollectionRepository CollectionSearch
Collections ConnectionAccess ContextValidator Conversations DocumentReader DocumentRepository Documents
Evaluations FeedbackLoop GateProbe GeneralAssistant GeneralAssistantLookup GeneratedFiles Granted HarnessTables
Idempotency Installations InstalledAgents KnowledgeTables McpConnections McpLookup McpOAuthLinks McpUserLinks
Members ModelGateway Pricing QuestionInsights QuestionSettings RerankGateway RunStats SandboxFiles Sandboxes
SpeakerRegistry SpeechStreamer StorageMasker TemplateCatalogAdmin TenantAccount TenantSkills TenantWaitPhrases
ToolRuleLookup ToolRules VoiceAccess WaitPhraseSource WebhookSettings
