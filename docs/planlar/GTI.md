# GTI — Koruma belirteci izde: belirteci Langfuse izlerinden ve günlüklerden çıkarmak

**Durum: sürüm 1 (2026-12-17), TL onaylı (2026-12-18).** Dal `claude/gti` (`origin/main` 97becb13). Kaynak: IM kaydı
`docs/denetim/2026-12-17-im.md` §10, security şart 3 ("Düzeltme ayrı bir plan olur"). Ek metin (ADR-104 eki):
`docs/planlar/GTI-ekler.md`. Tasarım kapısında `auditor` ve `security` (veto alanı: loglama, §7.4) aynı turda bakar.

## Sayfa 1 — TL için

- **TL isteği:** yok; iş IM kaydında security şart 3'ten ("Düzeltme ayrı bir plan olur") doğar. **Amaç:** asistanın
  model çağrısındaki koruma belirteci izlere ve günlüklere yazılmasın; koruma eskisi gibi çalışsın.
- **Kabul:** (1) belirteç hiçbir iz ve günlük deposunda yok (asistan yolu, gerçek belirteç, başarılı istek ve üç engel
  türü, `/v1/responses`; işaretli deneme değeri bulunuyor); (2) profil, anlamsal denetim, girdi kipi ve "Koruma kapalı"
  istekte ve cevapta çalışıyor; (3) başarılı isteğin izi Langfuse'a eskisi gibi düşüyor; (4) sunucudaki eski kayıtlar
  Langfuse'un kendi silme yoluyla temizleniyor, sayım 0; (5) LiteLLM yükseltmesinde bu yol da denetleniyor.
- **Riskli alanlar:** güvenlik (loglama, security veto) · veri (sunucuda iz silme) · kiracı, dış API, kalite: yok.
  **Kapsam dışı:** eski başlık adının kaldırılması (§15 madde 38), belirteç ömrü, LiteLLM hata bildirimi.
- **K1 — LiteLLM'in günlük kancası kullanılsın mı?** Öneri: evet; LiteLLM'in "loglanan kopyayı maskelemek için"
  belgelediği eklenti noktası, istek değişmez. Alternatif: belirtecin yeniden tasarımı (yüksek bedel, davranış değişir).
- **K2 — Hatalı isteğin izi?** Ölçüldü: kanca yalnızca başarılı istekte çalışıyor. Öneri: hatalı isteğin izi Langfuse'a
  gitmesin (hata günlükte kalır). Alternatif: yeniden tasarım (K1 alternatifi).
- **K3 — Sunucudaki eski izler silinsin mi?** Öneri: evet, düzeltmeden sonra, Langfuse'un iz silme yoluyla. Alternatif: silmemek.
- **Adım → sahip:** 0 yönetici · 1 devops ölçüm · 2 devops kod · 3 yönetici ADR eki · 4 devops canlı ölçüm (EVS'ye
  bağlı) · S1–S4 devops + TL. **Risk:** ilk ölçüm başarılı istekte de tutmazsa dur, TL'ye yeniden tasarım (tetik).

## Teknik ek

### Bugün (ölçüldü)

Kaynak: LiteLLM 1.103.11 imajı (`ghcr.io/berriai/litellm@sha256:d92b1ac7…`, IM'in yeni sürümü), konteynerden
çıkarılan kaynak (oturum scratchpad'i `gti/litellm11`); 1.103.4 (`v1.103.4@sha256:8a372e5c…`, main ve sunucu) çağrı
yerleri için karşılaştırıldı. Depo `origin/main` 97becb13.

- **Belirtecin ize giden yolu (security, IM §10; kaynakla doğrulandı).**
  - `proxy/litellm_pre_call_utils.py:2050` başlıkları `redact_credential_headers` ile süzüyor. Bu işlev yalnızca
    kimlik başlıklarını gizliyor (sabit liste). `:2119` süzülmüş başlıkları `metadata.headers`'a yazıyor.
  - `:2237` `requester_metadata`'yı `metadata`'nın derin kopyası olarak alıyor, yani başlıklar
    `requester_metadata.headers`'a da giriyor. `/v1/responses` gibi uçlarda üst veri `litellm_metadata` adıyla (`:649`).
  - Standart günlük yükü `requester_metadata`'yı aynen taşıyor (`litellm_logging.py:5625-5633`). `langfuse_otel`
    (eski OTEL yolu, `integrations/langfuse/langfuse_otel.py`) span'in `metadata` özniteliğini bu yükten yazıyor
    (`integrations/arize/_utils.py:432-437`).
  - IM 3b ölçümü: işaretli değer `attributes.metadata.requester_metadata.headers.hisar-guard-token` yolunda,
    `events_full`'da 1 satır ve RustFS `langfuse` kovasında 1 nesne (IM kaydı §10).
- **docs/05'teki uyum denemesi bu yolu görmüyor.** Deneme yalnızca `requester_custom_headers` alanına bakıyor
  (docs/05:102-111). ADR-104 Ek 5'in "öneksiz başlık standart üst veriye girmez" varsayımı yanlış çıktı ve Ek 5'in
  geri dönüş koşulu tetiklendi (docs/adr/README.md:5777-5789).
- **Kanca (K1 önerisi).** `CustomLogger.async_logging_hook` / `logging_hook` (`integrations/custom_logger.py:481-487`,
  belge dizgesi "For masking logged request/response").
  - Çağrı yerleri yalnızca başarı yolu gövdelerinde: `litellm_logging.py:2678`, `:2684` (eşzamanlı) ve `:3247`, `:3256`
    (eşzamansız). 1.103.4'te de aynı dört yer (`:2644`, `:2650`, `:3213`, `:3222`).
  - Hata yolunda (`_failure_handler_body`, `async_failure_handler` `:3690-3760`) kanca ya da yük maskelemesi yok.
    Her geri çağırma `self.model_call_details` ile doğrudan çağrılıyor. Eski OTEL yolu hata span'ine de aynı
    öznitelikleri yazıyor (`opentelemetry.py:2120` `_handle_failure` → `set_attributes`). **K2'nin nedeni budur.**
  - Standart günlük yükü kancadan önce kuruluyor (`:2644` → `:2665`; `:3129` / `:3214` → `:3233`). Kanca yalnızca
    üst veriyi değil, hazır yükteki kopyayı da gizlemeli. Adım 1 bunu ölçer.
  - Yükteki `requester_metadata`, istekteki sözlüğün kendisi; kopya değil (`:5633`). Kanca yerinde değiştirirse
    çıktı denetimi canlı istekten `***` okuyabilir. Bu yüzden kanca yalnızca kendi kopyasını gizler; adım 1 ve 4'te
    kabul 2 olarak ölçülür. Geçit belirteci önce `proxy_server_request.headers`'tan, sonra `metadata.headers`'tan
    okuyor (security, IM §10 (a)).
- **Security'nin şüphesi (span'in pre-call anlık kopyası) bu yapılandırmada devrede değil.**
  `otel/model/metadata.py:367` yalnızca yeni OTEL yolunda (`OpenTelemetryV2`) kullanılıyor. Bu yol
  `LITELLM_OTEL_V2` ile açılıyor, varsayılanı kapalı (`otel/model/config.py:46-58`). Compose bu değişkeni vermiyor
  (`git grep OTEL_V2 -- infra` boş). Adım 1 bunu da canlı doğrular.
- **Kanca modülünün yüklenmesi.** `litellm_settings.callbacks` değeri `modül.örnek` biçiminde, yapılandırma
  dosyasının dizininden yükleniyor (`proxy/types_utils/utils.py:9-39`). `infra/litellm` konteynerde salt okunur
  `/app/config`'e bağlı (`infra/compose.yml` litellm `volumes`), yani Dockerfile ya da yeni bağlama gerekmiyor.
  - Emsal: KS'de silinen `infra/litellm/hisar_guard.py`. Aynı bağlamayla yükleniyordu; testi backend'de, LiteLLM
    temel sınıfı taklit edilerek koşuyordu (`9bf4dbc8^:backend/tests/core/test_hisar_guard.py`). LiteLLM backend
    bağımlılığı değil, PyPI paketi kullanılmaz (§8 madde 14).
  - `infra/host/update.sh:159-163` `infra/litellm` değişince `dc restart litellm` yapıyor; dağıtım betiği değişmez.
- **Başlık adları.** `backend/hisar_core/headers.py:14-15` (`GUARD_TOKEN_HEADER`, `LEGACY_GUARD_TOKEN_HEADER`). Kanca
  LiteLLM konteynerinde koştuğu için `hisar_core`'u içe aktaramaz; adlar kopyalanır ve testle eşitlenir.
- **Geri çağırma yapılandırması.** `infra/litellm/config.{ollama,vllm}.yaml`: `success_callback` ve
  `failure_callback` `["langfuse_otel"]`, `callbacks` yok. `backend/tests/test_litellm_config.py:16-21` bu ikisini iddia ediyor.
- **Hata izlerinin tüketicisi.** Langfuse'u programla okuyan kod yok. `git grep -il langfuse -- backend evals
  infra/observability` yalnızca bağlantı ve oturum kimliği satırlarını buluyor; hata izine bağlı alarm ya da pano yok.
  Hata günlüğü LiteLLM JSON günlüğünden Loki'ye gidiyor (`JSON_LOGS`).
- **Langfuse 4.46 silme mekanizması (imajdan).** İşçide iz silme kuyruğu var (`worker/dist/queues/traceDelete.js`,
  `features/traces/processClickhouseTraceDelete.js`: `deleteEventsByTraceIds`, `deleteObservationsByTraceIds`,
  `deleteTraces`). Toplu silme işleri de var (`trace-delete-batch-action-runner`, `batch-trace-deletion-cleaner`). Web'de
  genel API `api/public/traces` ve `api/public/traces/[traceId]` var.
  - S3 olay dosyaları `LANGFUSE_ENABLE_BLOB_STORAGE_FILE_LOG` açıksa siliniyor; varsayılanı `"true"`
    (`worker/dist/env.js`), compose bu değişkeni vermiyor.
  - Proje saklama süresi `ee/dataRetention` altında ve kurumsal hak listesinde (`data-retention` entitlement), yani
    OSS'ta beklenmez. Hangi yolun `events_only` kipinde `events_full` / `events_core` ve RustFS'i birlikte sildiği
    adım 4'ün sonunda yerelde denenir.
- **IM ile ilişki.** IM (dal `claude/im`) `infra/compose.yml` LiteLLM imajını 1.103.11'e alıyor ve docs/05'te bir
  satır değiştiriyor. GTI `infra/litellm`'e, docs/05'in iz bölümüne ve testlere dokunuyor. Aynı dosyada tek ortak yer
  docs/05, farklı bölümler. IM şart 2: sunucu sayımı B çıkarsa IM sunucuya GTI'den önce çıkmaz, ya da ikisi aynı güncellemede çıkar.
- **Ölçüm bağımlılığı.** Yerelde asistan yolundan gerçek belirteçle ölçüm için değerlendirme anahtarı gerekiyor.
  Bugün bu anahtar yok; eval-setup düzeltmesi (EVS) ayrı dalda bekliyor.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Loglanan kopyada iki başlığı gizlemek | (a) LiteLLM ayarı: `redact_credential_headers` sabit liste; `otel.attributes` süzgeci yalnızca metrikte; `turn_off_message_logging` yalnızca ileti; `standard_logging_payload_excluded_fields` üst düzey alanı bütünüyle atar (`custom_logger.py:880-910`), yalnızca başarı yolunda çağrılır (`litellm_logging.py:3309`), harcama kaydının da okuduğu `metadata`'yı siler (Ek 5'te reddedildi) · (d) Langfuse maskelemesi: SDK tarafında, OTEL alımında yok; RustFS'e ham olay önce düşer · (e) OTel Collector: §8'de yok | **(c) LiteLLM'in belgelenmiş günlük kancası** (K1). Bileşenin kendi mekanizması; istek yolu değişmez |
| Belirteci istekte taşımamak | (b) başlığı kaldırmak ya da üst veriye taşımak: Generic Guardrail API'de istek başına tek kanal bu başlık; üst veri de loglanıyor | Reddedildi: profil, anlamsal denetim, kip ve "Koruma kapalı" seçimi kalkar (kabul değişir). Yalnızca adım 1 tutmazsa ya da K2'de seçilirse ADR-104 eki olarak gelir |
| Hata yolu | kanca yok (ölçüldü) · hata geri çağırmasında yerinde değiştirme (sıraya ve yan etkiye dayanır, belgelenmiş kullanım değil: yama sınırı, önermem) · `failure_callback`'ten `langfuse_otel`'i çıkarmak (yapılandırma) · (b) | K2 önerisi: yapılandırma. Hata izi Langfuse'a gitmez, günlükte kalır |
| Başlık adları | `hisar_core.headers` (konteynerde içe aktarılamaz) | Kopya ad, testle `hisar_core.headers`'a eşitlenir; ikinci kullanıcı yok, yeni ortak yardımcı yok |
| Modülü konteynere koymak | Dockerfile / yeni imaj; yeni bağlama; mevcut `./litellm:/app/config:ro` | Mevcut bağlama (`hisar_guard.py` emsali); imaj ve compose değişmez |
| Dağıtımda yeniden başlatma | yeni betik adımı; `update.sh:159-163` | Mevcut kural yeter |
| Birim testi | gerçek LiteLLM'i backend'e kurmak (§8 madde 14'e aykırı) · temel sınıfı taklit (`test_hisar_guard.py` emsali) | Taklit + konteynerde gerçek LiteLLM denemesi (adım 1, docs/05 uyum denemesi) |
| Geçmiş izleri silmek | ClickHouse'ta elle `ALTER … DELETE` (tablolar arası tutarlılığı bozar) · proje saklama süresi (kurumsal hak) · Langfuse iz silme (OSS işçisinde var) | Langfuse iz silme (K3); yol adım 4'te yerelde denenir |
| İz ölçümü | IM 3b sayım betiği (scratchpad `im3b`), security §4 sorguları | Aynı sorgular; yeni araç yok |

**Yama değildir, çünkü:** LiteLLM bu kancayı tam bu iş için belgeliyor ("For masking logged request/response"). Kaynak
değişmiyor, sınıf alt sınıflanmıyor, istek yolu ve geçidin yanıtı değişmiyor (§1.1 "seçilen bileşen kendi
mekanizmasıyla kullanılır"). **Sınıra yakın, çünkü:** başlık süzgecinin genişletilememesi LiteLLM'in eksiği ve kanca bu
eksiği bizim kodumuzla kapatıyor (§1.1 madde 2 okuması). Kök neden LiteLLM'de; hata bildirimi IM takibinde, dışa
paylaşım olduğu için TL izniyle. Karar K1'de TL'nin.

### Modül (§2) ve sözleşme

- Modül sözleşmesi, tablo, göç ve üretilen şema değişmiyor. Geçit yapılandırması (`infra/litellm`, devops) değişiyor.
- **Yapılandırma taslağı (alan düzeyi):** `litellm_settings.callbacks: [<kanca modülü>.<örnek>]`, iki dosyada aynı.
  K2 önerisiyle `failure_callback: []` (ya da anahtar kalkar). Bu, adım 1'de "hata izi Langfuse'a gitmiyor" ölçümüyle
  doğrulanır; `langfuse_otel` başka bir listeden kayıtlı olabilir.
- **Kanca davranışı (alan düzeyi):**
  - Loglanan kopyada `hisar-guard-token` ve `x-hisar-guard-token` değerleri sabit bir işaretle değişir. Ad büyük /
    küçük harf duyarsızdır.
  - Kapsanan yollar: `metadata` ve `litellm_metadata` altındaki `headers` ile `requester_metadata.headers`;
    `proxy_server_request.headers`; hazır standart günlük yükündeki aynı yollar. Adım 1'in bulduğu başka yol da kapsama girer (keşif).
  - Başka başlık ve alan değişmez. İsteğin canlı sözlükleri yerinde değişmez. Kanca hata verirse istek etkilenmez:
    LiteLLM hatayı loglar ve geçer (`:3261-3264`). Kanca hiçbir içerik loglamaz.

### Etki haritası (§10, ADR-102 madde 4)

| Değişen | Tüketici | Adım |
|---|---|---|
| `config.{ollama,vllm}.yaml` `callbacks` (yeni), `failure_callback` (K2) | `backend/tests/test_litellm_config.py` (`test_traces_go_through_otel_without_content`); docs/05 › Koruma belirteci ve izler ve yükseltme uyum denemesi (docs/05:102-111 "geri çağırma listesi değişince"); `update.sh:159-163` ve `affected.py` `MODELS` (değişmez: yeniden başlatma ve models-sync zaten tetikleniyor) | 2 |
| `infra/litellm/` yeni modül | compose bağlaması (değişmez); CI `ruff check ../infra`; ruff `noqa` tabanı (yeni girdi yok) | 2 |
| Kopya başlık adları | `hisar_core/headers.py` (test eşitler); §15 madde 38 eski ad kaldırma planı kancadaki adı da siler (o planın etki haritası; docs/05'e not) | 2 |
| docs/05 iz bölümü ve uyum denemesi | ADR-104 Ek 5 (yeni ek bağlar); docs/07:17-18 (değişmez: başlık adının gerekçesi doğru kalır, iz kuralı docs/05'te) | 2, 3 |
| ADR-104 yeni ek | `docs/adr/README.md` (ADR-104 bölüm sonu) | 3 |
| IM'in dosyaları | `infra/compose.yml` imaj satırı ve docs/05 (IM) | 0 |
| Sunucudaki Langfuse ve LiteLLM verisi | ClickHouse `events_full` / `events_core` (ve eski `traces` / `observations`), RustFS `langfuse`, Langfuse Postgres, LiteLLM veritabanı | S1, S4 |

### Adımlar (sırayla; aynı dosya iki adımda yok)

0. **Sıra (yönetici).** Adım 1 hemen başlar (commit'siz, IM imajıyla). Adım 2–4, IM main'e birleştikten sonra
   başlar: dal main'e merge commit'le yetiştirilir, rebase yok. Böylece GTI dağıtılacak LiteLLM sürümünde doğrulanır
   ve docs/05 tek tabanda değişir.
1. **Ön doğrulama (devops; commit'siz; kanıt scratchpad'de; platform-engineer guard tarafında danışılır).** Yerel
   yığında LiteLLM 1.103.11 ve geçici kanca modülüyle, düz model yolundan işaretli sahte değer gönderilir. Bu adımda
   gerçek belirteç yok; gerçek belirteç EVS'ye bağlı. Beklenenler ölçümden önce yazılır.
   - Ölçülecekler:
     - (a) başarı yolu: akışsız, akışlı ve `/v1/responses` için `events_full`, `events_core` ve RustFS'te işaret
       sayısı 0; gizlenmeyen `x-` deneme başlığı (pozitif kontrol) bulunuyor;
     - (b) hazır yükteki kopya ve `litellm_metadata` yolu da gizleniyor;
     - (c) hata yolu (girdi engeli, model hatası): kancasız sızıntı sayısı; K2 önerisi uygulanınca Langfuse'a hata
       izi gitmiyor;
     - (d) OTEL v2 kapalı, span değerini hazır yükten alıyor;
     - (e) LiteLLM günlüğünde ve Loki'de işaret 0.
   - Çıkış: (a) ya da (b) tutmazsa tetik (§6 seçimi değişir). Ajan durur, yönetici TL'ye tek soru sorar: yeniden
     tasarım (ADR-104 eki). (c) K2 kararına göre uygulanır.
2. **Kod (devops; test-engineer test deseninde danışılır).**
   - `infra/litellm/` altında yeni modül; iki yapılandırmada `callbacks` (K2'ye göre `failure_callback`).
   - Testler:
     - yeni birim testi `backend/tests/test_litellm_log_redaction.py`: temel sınıf taklit; iki ad, iki üst veri adı,
       hazır yük, `proxy_server_request`, harf duyarsızlığı, başka başlığın değişmemesi, canlı sözlüğün değişmemesi,
       adların `hisar_core.headers` ile eşitliği;
     - `test_litellm_config.py`: `callbacks` iki dosyada ve K2'nin `failure_callback` iddiası.
   - docs/05 (kodla aynı commit):
     - "Koruma belirteci ve izler" bölümü `metadata.headers` / `requester_metadata` yolunu ve hata yolu kararını yazar;
     - yükseltme uyum denemesi kanca denemesiyle genişler: hazır yükte ve `requester_metadata`'da `DENEME` geçmemeli,
       kanca çağrı yerleri hâlâ başarı gövdelerinde olmalı; değişmişse yükseltme durur, TL'ye.
   - Test seviyesi (§9): birim + yapılandırma.
   - Hedefli koşu: `uv run pytest -q tests/test_litellm_config.py tests/test_litellm_log_redaction.py`;
     `ruff check --config pyproject.toml ../evals ../infra`.
   - Kırmızı örnek: kanca gizlemeyi bırakınca birim testi kırılır (commit'lenmez).
3. **ADR-104 eki (yönetici; TL onaylı commit; denetmen anayasa değişikliği incelemesi).** Harfiyen metin
   `GTI-ekler.md` › E1. K2 seçimine göre madde 3'ün iki biçiminden biri girer.
4. **Canlı ölçüm (devops; security okur; EVS main'e girdikten sonra).** Security şart 4:
   - Asistan yolundan (agent-service ve runs-worker) gerçek belirteçle dört durum (başarılı, girdi engeli, akışsız çıktı
     engeli, akışlı çıktı engeli) ve `/v1/responses`; pozitif kontrol.
   - Ölçüt: başlık değeri ve JWT deseni (`eyJ….eyJ`) bütün depolarda 0. Depolar: ClickHouse `events_full` /
     `events_core` (eski `traces` / `observations` da), RustFS kovası, Langfuse Postgres, LiteLLM veritabanı, LiteLLM
     günlüğü, Loki.
   - Guard: `guard.foreign_token` 0, profil girişte ve çıkışta uygulanıyor, "Koruma kapalı" çalışıyor (kabul 2).
   - Kırmızı örnek: `callbacks` satırı geçici olarak kaldırılınca sayı > 0 (commit'lenmez).
   - Ardından K3 silme yolunun yerel provası: belirteç taşıyan yerel izler Langfuse iz silmesiyle silinir, sayım 0.
     Hangi mekanizmanın çalıştığı (genel API ya da toplu silme) rapora yazılır.
   - Kayıtta yalnızca sayı ve anahtar yolu (security şart 5).
   - EVS gecikirse geçici anahtar yolu açılmaz; yönetici TL'ye sorar.

**Sunucu (devops, TL ile; güçlü model, WAF):**
- **S1 Sayım:** security §4 sorguları; yalnızca sayı ve `min` / `max` tarih. IM şart 1 ile aynıdır; IM'de yapıldıysa
  tekrarlanmaz. Sonuç IM'in A / B kararını belirler (TL).
- **S2 Dağıtım:** B'de IM ve GTI aynı `update.sh` koşusunda çıkar. A'da IM önce çıkabilir, GTI ilk güncellemede gelir.
- **S3 Doğrulama:** dağıtım anından sonra yeni satır sayısı 0. Asistan yolundan dört durum ve pozitif kontrolle ölçülür.
- **S4 Temizlik (K3):** adım 4'te provası yapılan Langfuse iz silme yoluyla yapılır. İz kimlikleri sorgudan doğrudan
  silme çağrısına verilir, basılmaz. Sonra S1 yeniden koşulur, sonuç 0 olmalı. ClickHouse'ta elle DELETE yapılmaz.
  Langfuse'un silmediği kalıntı kalırsa (dosya kaydından önceki RustFS nesnesi, LiteLLM veritabanı satırı) TL'ye sorulur.

### Teslim kapısı ve doğrulama

- Teslim: `reviewer`, `auditor`, `security`. Security adım 1 ve 4 raporlarını, birim testini ve docs/05 metnini okur.
- Kapı komutları `backend-gates` (ruff `../infra` dahil). Ön yüz etkilenmez. E2E yok.

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Günlük kancası | TL 2026-12-18: "Günaydın, öneri a uygundur. Diğer şeylerde uygundur devam et" — öneri: evet, LiteLLM günlük kancası |
| K2 | Hata yolu | TL 2026-12-18: "Günaydın, öneri a uygundur. Diğer şeylerde uygundur devam et" — öneri: hatalı isteğin izi Langfuse'a gitmez, hata günlükte kalır |
| K3 | Sunucu temizliği | TL 2026-12-18: "Günaydın, öneri a uygundur. Diğer şeylerde uygundur devam et" — öneri: evet, düzeltmeden sonra Langfuse iz silme yoluyla |

### İzleme (istek → madde)

| İstek (IM kaydı §10, security) | Madde |
|---|---|
| Şart 1: sunucu sayımı dağıtım kararından önce | S1 |
| Şart 2: B'de IM düzeltmeden önce dağıtılmaz | Bugün › IM ile ilişki, S2 |
| Şart 3: ayrı plan, yol (c), ilk adım ölçüm, tutmazsa (b) eki; docs/05 ve Ek 5 kapsamı | Adım 1 çıkışı, K1, adım 2 docs/05, adım 3 |
| Şart 4: asistan yolu, gerçek JWT, dört durum, pozitif kontrol, bütün depolar 0, guard seçimi | Adım 4, S3, kabul 1–2 |
| Şart 5: değer basılmaz | Adım 4, S4 |
| "`/v1/responses` gibi `litellm_metadata` uçları da sayılır" | Adım 1 (a), adım 4 |
| Silme: Langfuse'un kendi mekanizması, ClickHouse elle DELETE yok, önce düzeltme | Hazır çözüm notu, K3, S4 |
| (f) belirteç ömrü yalnızca tamamlayıcı | Kapsam dışı |
