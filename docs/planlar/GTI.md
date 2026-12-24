# GTI — Koruma belirteci izde: belirteci Langfuse izlerinden ve günlüklerden çıkarmak

**Durum: sürüm 2 (2026-12-24), TL onaylı ("Onaylıyorum (Önerilen)"); K2 TL kararı 2026-12-24: "Langfuse'a gitmesin (Önerilen)".** Sürüm 1
(2026-12-17) TL onaylıydı (2026-12-18) ve tasarım kapısından geçti (kayıt `docs/denetim/2026-12-18-gti.md` §2–§3);
denetmen 2026-12-24'te YENİDEN dedi: K2, sonradan yürürlüğe giren LHR K5 ile çelişiyordu. Sürüm 2 dar düzeltmedir;
değişen yerler `(s2)` ile işaretlidir, geri kalanı sürüm 1'in aynısıdır (satır numaraları 97becb13'e göre).
Dal `claude/gti` (`origin/main` 97becb13; (s2) IM ve main fe7aabc2 birleştiriliyor). Kaynak: IM kaydı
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
- **K2 — Hatalı isteğin izi? (s2) Karar verildi (TL, 2026-12-24):** Langfuse'a gitmez; hata günlükte ve harcama
  kaydında kalır, portaldaki "Hatalı" oranı değişmez. LHR'nin "hata izi Langfuse'ta kalsın" kararının yerine geçer.
- **K3 — Sunucudaki eski izler silinsin mi?** Öneri: evet, düzeltmeden sonra, Langfuse'un iz silme yoluyla. Alternatif: silmemek.
- **Adım → sahip:** (s2) 0 yönetici · 1 devops ölçüm (bitti) · 2 devops kod; public-api-engineer ve platform-engineer
  birer metin satırı · 3 yönetici ADR eki · 4 devops canlı ölçüm (artık açık) · S1–S4 devops + TL.
  **Risk:** ilk ölçüm başarılı istekte de tutmazsa dur, TL'ye yeniden tasarım (tetik).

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
- **(s2) LHR ile çelişki.** Sürüm 1'den sonra LHR yürürlüğe girdi. LHR K5 (`docs/planlar/LHR.md:18`, `:50`) iki şey
  söylüyor: `disable_error_logs` eklenmez; `failure_callback: langfuse_otel` kalır. K2 ikincisiyle çelişiyordu. TL
  2026-12-24'te K2'yi seçti:
  - LHR K5'in yalnızca `failure_callback: langfuse_otel` yarısı kalkar.
  - `disable_error_logs` yine eklenmez: portal "Hatalı" oranını LiteLLM harcama kaydından okur
    (`backend/modules/platform/adapters/litellm_usage.py`), Langfuse'tan değil; K2 bu oranı değiştirmez.
  - `redact_messages_in_exceptions: true` ve `store_prompts_in_spend_logs`'un kapalı kalması aynen sürer.
  - ADR-104 Ek 7 (`docs/adr/README.md:6013-6051`) LHR'nindir; GTI'nin eki **Ek 8** olur. Madde 4'ü biçimsiz istemin
    Langfuse'ta da kaldığını yazıyor; K2 bunu yeni istekler için daraltır, geçmiş satırlara dokunmaz.
- **Hata izlerinin tüketicisi.** Langfuse'u programla okuyan kod yok. `git grep -il langfuse -- backend evals
  infra/observability` yalnızca bağlantı ve oturum kimliği satırlarını buluyor; hata izine bağlı alarm ya da pano yok.
  Hata günlüğü LiteLLM JSON günlüğünden Loki'ye gidiyor (`JSON_LOGS`).
  - (s2) Birleştirilmiş ağaçta yeniden arandı (docs, evals, `infra/observability`, backend, ön yüz): programla okuyan,
    alarm ya da pano yine yok. `evals/` Langfuse'a kendi deney izini kendi SDK'sıyla yazar, geçidin hata izini okumaz.
  - (s2) Belge tüketicileri var (etki haritası): docs/05, docs/08, docs/03 › Hata biçimi, ADR-104 Ek 7 madde 4, ADR-005
    eki (H16). LHR'nin sunucu doğrulama yöntemi (`LHR.md` adım 3 (iii)) hata izini de sayıyordu; K2'den sonra beklenen
    "hata satırı yok" olur. Kapanmış plan değişmez; LHR security şart 7'nin açık ölçümü koşulursa bu beklentiyle okunur.
- **(s2) Resimli istek.** GR'den beri istek gövdesinde base64 resim olabilir (`proxy_server_request.body` ve hazır
  yük); istek başına en çok 4 resim (`infra/models.toml`). Kancanın yürüyüşü bu dalları kopyalamamalıdır.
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
  (s2) IM GTI dalına birleştirildiği için ikisi tek dalda ve aynı güncellemede çıkar (adım 0, teslim notu 9).
- **Ölçüm bağımlılığı.** Yerelde asistan yolundan gerçek belirteçle ölçüm için değerlendirme anahtarı gerekiyor.
  (s2) EVS main'de (0f321a45), bağımlılık kapandı; adım 4 açık.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Loglanan kopyada iki başlığı gizlemek | (a) LiteLLM ayarı: `redact_credential_headers` sabit liste; `otel.attributes` süzgeci yalnızca metrikte; `turn_off_message_logging` yalnızca ileti; `standard_logging_payload_excluded_fields` üst düzey alanı bütünüyle atar (`custom_logger.py:880-910`), yalnızca başarı yolunda çağrılır (`litellm_logging.py:3309`), harcama kaydının da okuduğu `metadata`'yı siler (Ek 5'te reddedildi) · (d) Langfuse maskelemesi: SDK tarafında, OTEL alımında yok; RustFS'e ham olay önce düşer · (e) OTel Collector: §8'de yok | **(c) LiteLLM'in belgelenmiş günlük kancası** (K1). Bileşenin kendi mekanizması; istek yolu değişmez |
| Belirteci istekte taşımamak | (b) başlığı kaldırmak ya da üst veriye taşımak: Generic Guardrail API'de istek başına tek kanal bu başlık; üst veri de loglanıyor | Reddedildi: profil, anlamsal denetim, kip ve "Koruma kapalı" seçimi kalkar (kabul değişir). Yalnızca adım 1 tutmazsa ya da K2'de seçilirse ADR-104 eki olarak gelir |
| Hata yolu | kanca yok (ölçüldü) · hata geri çağırmasında yerinde değiştirme (sıraya ve yan etkiye dayanır, belgelenmiş kullanım değil: yama sınırı, önermem) · `failure_callback`'ten `langfuse_otel`'i çıkarmak (yapılandırma) · (b) | (s2) K2 (TL 2026-12-24): yapılandırma, `failure_callback`'ten `langfuse_otel` çıkar. Hata izi Langfuse'a gitmez; hata günlükte ve harcama kaydında kalır. LHR K5'in "kaldırma reddedildi (hata izinin kaybı)" satırının yerine geçer; `disable_error_logs` yine reddedilir |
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
  (s2) K2 ile `failure_callback: []`; adım 1'de "hata izi Langfuse'a gitmiyor" ölçüldü (kayıt §4 (c)). LHR'nin
  `redact_messages_in_exceptions` ve `store_prompts_in_spend_logs` ayarları ve `disable_error_logs`'un yokluğu değişmez.
- **Kanca davranışı (alan düzeyi):**
  - Loglanan kopyada `hisar-guard-token` ve `x-hisar-guard-token` değerleri sabit bir işaretle değişir. Ad büyük /
    küçük harf duyarsızdır.
  - (s2) Kapsam yol listesi değil, ad: `litellm_params` altındaki `metadata`, `litellm_metadata`,
    `proxy_server_request` ve hazır standart günlük yükünün tamamı özyinelemeli taranır (`requester_custom_headers`
    dahil; kayıt §3 şart 2).
  - Başka başlık ve alan değişmez. İsteğin canlı sözlükleri yerinde değişmez.
  - (s2) Değişmeyen dal kopyalanmaz, aynı nesne döner; yalnızca belirteç taşıyan dalın yolu kopyalanır. Gövdede base64
    resim olabilir: dizgelerin içi taranmaz, resimli gövde kopyalanmaz. Birim testi resimli gövdede nesne kimliğini
    iddia eder.
  - (s2) Kanca hatayı kendi içinde yakalar ve başlık kaplarını loglanan kopyadan çıkarır (kayıt §3 şart 1). Kanca
    hiçbir içerik loglamaz. Yakalama biçimi aşağıda, security kararıyla kesinleşir.

### (s2) Security'ye soru: kanca hatasını yakalama biçimi (tasarım turunda kabul ya da ret)

**Sorun.** Şart 1 "tüm hataları yakala" ve "`exc_info` yok" diyor. İkisi birlikte yazılamıyor: `except Exception` ancak
yeniden yükseltir ya da `exc_info` ile loglarsa geçer (ANAYASA §4.3 madde 5; ruff BLE001, CI `../infra`'yı da denetler;
denemede `exc_info=True`'lu geniş yakalama geçti, olmayanı
kırıldı; `tests/test_logging.py` yalnızca backend ve evals'i tarar, bu dosyayı değil). Yeni `noqa` tetiktir, önerilmez.

**LiteLLM kancanın yakalamadığı hatayı nasıl karşılıyor (1.103.11 `litellm_logging.py`, okundu):**

| Yol | Davranış | Sonuç |
|---|---|---|
| Eşzamansız (`:3232-3267`; adım 1'de çalışan tek yol) | Döngü içindeki `except Exception` hatayı `traceback.format_exc()` ile loglar, sürdürür; sonraki döngü geri çağırmaları gizlenmemiş `self.model_call_details` ile çağırır | **sızıntı**: belirteç Langfuse'a gider |
| Eşzamanlı (`:2665-2688`) | Kanca döngüsünde `try` yok; hata gövdenin sonundaki `except Exception`'a çıkar, geri çağırma döngüsü hiç koşmaz | iz düşmez, sızıntı yok (o yolun iz ve geri çağırmaları kaybolur) |

**Taslağın durumu (`infra/litellm/log_redaction.py`, yapay girdiyle denendi).** Altı adlı tür yakalanıyor (`TypeError`,
`ValueError`, `AttributeError`, `LookupError`, `RuntimeError`, `MemoryError`). Döngüsel sözlükte yedek yol çalıştı, işaret
kalmadı; resimli gövde aynı nesne kaldı; canlı sözlük değişmedi. İki boşluk var:
- listede olmayan tür (dict alt sınıfının yükselttiği düz `Exception`) kancadan dışarı çıkıyor → eşzamansız yolda sızıntı;
- yedek yol (`drop_headers`) yalnızca bilinen kapları atıyor: başka anahtar altındaki belirteç (ör. hazır yükün
  `model_parameters.extra_headers`'ı) yedek yolda kalıyor; yedek yolun kendi hatası da yakalanmıyor.

| Seçenek | Artı | Eksi |
|---|---|---|
| **A2 (öneri): `except Exception` + `exc_info=True`, sonra başlık kaplarını atan yedek yol** | Hiçbir `Exception` türünde gizlenmemiş kayıt ize gitmez; `noqa` yok, §4.3 madde 5'e uygun | Şart 1'in "`exc_info` yok" yarısı değişir. Yığın dökümü değişken değeri basmaz; yerleşik kapların hata iletileri tür adı taşır. Özel bir sınıfın iletisi değer taşıyabilir; aynı döküm yakalanmayan hatada LiteLLM'in kendi günlüğüne zaten yazılıyor |
| A1 (taslak): adlı liste, yalnızca olay adı | Günlükte hata iletisi hiç yok | Şart 1'in "tüm hatalar" yarısı değişir: listede olmayan tür belirteci Langfuse, ClickHouse ve RustFS'e yazar |
| A3: geniş yakalama + `noqa` | Şart 1 harfiyen | Taban genişler: tetik, TL istisnası; önerilmez |

Öneri A2, çünkü asıl risk kalıcı iz deposuna sızmadır; A1'de kalan risk budur. Security A1'i seçerse artık risk yazıyla
kabul edilir. **İki seçenekte de:** yedek yol kendisi hata yükseltmez ve çıktısında iki ad hiçbir derinlikte kalmaz;
birim testi bunu listede olmayan hata türü (A2) ve kap dışındaki belirteçle iddia eder.

### Etki haritası (§10, ADR-102 madde 4)

| Değişen | Tüketici | Adım |
|---|---|---|
| `config.{ollama,vllm}.yaml` `callbacks` (yeni), `failure_callback` (K2) | `backend/tests/test_litellm_config.py` (`test_traces_go_through_otel_without_content`); docs/05 › Koruma belirteci ve izler ve yükseltme uyum denemesi (docs/05:102-111 "geri çağırma listesi değişince"); `update.sh:159-163` ve `affected.py` `MODELS` (değişmez: yeniden başlatma ve models-sync zaten tetikleniyor) | 2 |
| (s2) `failure_callback`'ten `langfuse_otel` çıkar (K2; LHR K5'in o yarısı) | `backend/tests/test_litellm_config.py:21` (`failure_callback` iddiası tersine döner; LHR'nin `:23-31` iddiaları aynen kalır) | 2 |
| (s2) aynı | `infra/litellm/config.{ollama,vllm}.yaml` LHR yorumu: "Konteyner logu, Langfuse ve harcama kaydı istisna metnini taşır" cümlesinden Langfuse çıkar; `disable_error_logs` yorumu kalır | 2 |
| (s2) aynı | docs/05:62-70 (LHR paragrafı): `:62-63` "Langfuse hata izine (`span.record_exception`) … aynen gider" ve `:65-66` "Konteyner logu, Langfuse ve harcama kaydı istisna metnini taşır" cümleleri. Yeni anlam: istisna metni konteyner logunda (Loki) ve harcama kaydının hata alanında kalır, hatalı isteğin izi Langfuse'a gitmez (GTI K2). `:67-70` (`disable_error_logs`, süzgeç) aynen kalır | 2 |
| (s2) aynı | docs/08:853-855 iz cümlesi: "yalnızca başarılı istek" ifadesi girer (denetmen notu 4) | 2 |
| (s2) aynı | docs/03:3236 "`request_id` Langfuse iz kimliğiyle aynıdır": hata yanıtı için artık yanlış (hatalı isteğin izi yok; kimliği `hisar_core/errors.py` üretir, sunucu logunda durur). Yalnızca bu cümle düzelir; alan, kod ve HTTP durumu değişmez, duyuru gerekmez | 2 (public-api-engineer) |
| (s2) Geçit sürümü 1.103.11 (teslim notu 12 ölçümü) | docs/05:122, :306, :322 sürüm ibareleri. `:322`'deki eski içerik filtresi karşılaştırması 2026-12-09 ölçümüdür, tarihiyle kalır; yalnızca koruma davranışının 1.103.11'de aynı olduğu eklenir | 2 (devops) |
| (s2) aynı | `backend/modules/guard/domain/images.py:3` modül belgesindeki sürüm ibaresi (davranış değişmez) | 2 (platform-engineer, ayrı commit) |
| (s2) `failure_callback` (K2) | ADR-104 Ek 7 madde 4 (Langfuse'ta kalan biçimsiz istem) ve ADR-005 eki H16 (geri çağrı seçimi): metinleri değişmez, Ek 8 adlarıyla daraltır | 3 |
| (s2) aynı | `docs/planlar/LHR.md` K5 ve kaydı: kapanmış, değişmez. docs/07:776 (koşuya göre gruplama), docs/mimari-harita.md, ANAYASA §8 iz satırı: değişmez, doğru kalır | yok |
| `infra/litellm/` yeni modül | compose bağlaması (değişmez); CI `ruff check ../infra`; ruff `noqa` tabanı (yeni girdi yok) | 2 |
| Kopya başlık adları | `hisar_core/headers.py` (test eşitler); §15 madde 38 eski ad kaldırma planı kancadaki adı da siler (o planın etki haritası; docs/05'e not) | 2 |
| docs/05 iz bölümü ve uyum denemesi | ADR-104 Ek 5 (yeni ek bağlar); docs/07:17-18 (değişmez: başlık adının gerekçesi doğru kalır, iz kuralı docs/05'te) | 2, 3 |
| ADR-104 yeni ek ((s2) Ek 8) | `docs/adr/README.md` ((s2) LHR'nin Ek 7'sinden sonra, `## ADR-105`'ten önce) | 3 |
| IM'in dosyaları | `infra/compose.yml` imaj satırı ve docs/05 (IM) | 0 |
| Sunucudaki Langfuse ve LiteLLM verisi | ClickHouse `events_full` / `events_core` (ve eski `traces` / `observations`), RustFS `langfuse`, Langfuse Postgres, LiteLLM veritabanı | S1, S4 |

### Adımlar (sırayla; aynı dosya iki adımda yok)

0. **Sıra (yönetici).** (s2) IM'in main'e girmesi beklenmez: yönetici kararıyla IM dalı (666e4a0b; main fe7aabc2
   dahil) GTI dalına merge commit'le birleştirilir, rebase yok. Adım 2–4 bu tabanda yazılır. Böylece GTI dağıtılacak
   LiteLLM sürümünde (1.103.11) doğrulanır ve docs/05 tek tabanda değişir. Birleştirme commit'i yalnızca birleştirmeyi
   taşır. Ortak dalın main'e girme koşulları: teslim notları 9 ve 12.
1. **Ön doğrulama — (s2) bitti, kayıt §4: (a)–(e) tuttu, tetik yok (devops; commit'siz; kanıt scratchpad'de; platform-engineer guard tarafında danışılır).** Yerel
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
   - `infra/litellm/` altında yeni modül; iki yapılandırmada `callbacks` ve (s2) `failure_callback: []`; LHR yorumunun
     Langfuse geçen cümlesi düzelir.
   - Testler:
     - yeni birim testi `backend/tests/test_litellm_log_redaction.py`: temel sınıf taklit; iki ad, iki üst veri adı,
       hazır yük, `proxy_server_request`, harf duyarsızlığı, başka başlığın değişmemesi, canlı sözlüğün değişmemesi,
       adların `hisar_core.headers` ile eşitliği; (s2) resimli gövdede değişmeyen dalın aynı nesne kalması;
     - `test_litellm_config.py`: `callbacks` iki dosyada ve K2'nin `failure_callback` iddiası (s2: `:21`; LHR iddiaları kalır).
   - docs/05 (kodla aynı commit):
     - "Koruma belirteci ve izler" bölümü `metadata.headers` / `requester_metadata` yolunu ve hata yolu kararını yazar;
     - yükseltme uyum denemesi kanca denemesiyle genişler: hazır yükte ve `requester_metadata`'da `DENEME` geçmemeli,
       kanca çağrı yerleri hâlâ başarı gövdelerinde olmalı; değişmişse yükseltme durur, TL'ye;
     - (s2) `:62-66` LHR paragrafının Langfuse hata izi cümleleri (etki haritası).
   - (s2) docs/08:853-855 iz cümlesi (devops). docs/03:3236 tek cümle (public-api-engineer, ayrı commit).
     docs/05:122, `:306`, `:322` sürüm ibareleri (devops); `modules/guard/domain/images.py:3` ibaresi
     (platform-engineer, ayrı commit; hedefli koşu `tests/modules/guard`).
   - Test seviyesi (§9): birim + yapılandırma.
   - Hedefli koşu: `uv run pytest -q tests/test_litellm_config.py tests/test_litellm_log_redaction.py`;
     `ruff check --config pyproject.toml ../evals ../infra`.
   - Kırmızı örnek: kanca gizlemeyi bırakınca birim testi kırılır (commit'lenmez).
3. **ADR-104 eki (yönetici; TL onaylı commit; denetmen anayasa değişikliği incelemesi).** Harfiyen metin
   `GTI-ekler.md` › E1, (s2) ADR-104 **Ek 8**; madde 3 K2'nin seçilen biçimidir. Kayıttaki "Ek 7" sözleri (denetmen notu 4–5,
   security şart 1) LHR'den önce yazıldı, GTI'nin eki için Ek 8 okunur.
4. **Canlı ölçüm (devops; security okur; (s2) EVS main'de, adım açık; ön koşul teslim notu 10).** Security şart 4:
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
   - (s2) EVS kapandı; geçici anahtar yolu yine açılmaz.
   - (s2) Hazırlık (ölçüldü 2026-12-24): yerel geçit hâlâ 1.103.4 ve `/app/config` silinmiş `wt-gy` ağacına bağlı;
     yığın önce bu daldan yeniden kurulur (teslim notu 10). Adım 1'in sayım betikleri kayboldu (scratchpad
     `gti/adim1`'de yalnızca `cfg` kaldı); kayıt §4'teki depolar ve pozitif kontrolle yeniden yazılır, kırmızı örnekte
     sayının > 0 çıktığı gösterilmeden sıfır sonucu kabul edilmez. Betikler commit'lenmez.

**Sunucu (devops, TL ile; güçlü model, WAF):**
- **S1 Sayım:** security §4 sorguları; yalnızca sayı ve `min` / `max` tarih. IM şart 1 ile aynıdır; IM'de yapıldıysa
  tekrarlanmaz. Sonuç IM'in A / B kararını belirler (TL).
- **S2 Dağıtım:** (s2) IM ve GTI, A'da da B'de de aynı `update.sh` koşusunda çıkar (ortak dal, teslim notu 9).
- **S3 Doğrulama:** dağıtım anından sonra yeni satır sayısı 0. Asistan yolundan dört durum ve pozitif kontrolle ölçülür.
- **S4 Temizlik (K3):** adım 4'te provası yapılan Langfuse iz silme yoluyla yapılır. İz kimlikleri sorgudan doğrudan
  silme çağrısına verilir, basılmaz. Sonra S1 yeniden koşulur, sonuç 0 olmalı. ClickHouse'ta elle DELETE yapılmaz.
  Langfuse'un silmediği kalıntı kalırsa (dosya kaydından önceki RustFS nesnesi, LiteLLM veritabanı satırı) TL'ye sorulur.

### Teslim kapısı ve doğrulama

- Teslim: `reviewer`, `auditor`, `security`. Security adım 1 ve 4 raporlarını, birim testini ve docs/05 metnini okur.
- Kapı komutları `backend-gates` (ruff `../infra` dahil). Ön yüz etkilenmez. E2E yok.

### Teslim notları (s2; görev özetine girer, teslimde tek tek doğrulanır)

- **1–7:** kayıt `docs/denetim/2026-12-18-gti.md` §2 › TESLİM NOTLARI 1–7 aynen geçerlidir.
- **Security şart 1–6:** aynı kayıt §3, aynen geçerlidir (bağlayıcı).
- **8.** Birleştirme commit'i yalnızca birleştirme taşır; GTI kodu ayrı commit'tedir.
- **9.** IM'in security K1 şartı (sunucu sayımı ve TL'nin A/B kararı; `docs/denetim/2026-12-17-im.md` §17) kayda
  girmeden ortak dal main'e birleşmez. IM ve GTI aynı `update.sh` koşusunda çıkar.
- **10.** Adım 4'ten önce çalışan geçidin 1.103.11 olduğu ve `/app/config` bağlamasının bu dalın `infra/litellm`
  dizinine gittiği kanıtlanır (imaj özeti ve bağlama kaynağı rapora yazılır).
- **11.** Teslimde GTI farkı, IM birleştirme commit'ine göre okunur (IM'in kendi farkı GTI bulgusu değildir).
- **12.** Resim ve akış davranışının 1.103.11'de doğrulanması IM kaydında kapanmadan ortak dal birleşmez. Ölçüm bitti
  (devops, 2026-12-24): 1.103.4 ile 1.103.11 aynı 21 senaryoda (resim, akış, çıktı engeli, maske, araç, tamamlama,
  gömme, model hatası) bayt bayt aynı sonucu verdi (oturum scratchpad'i `gti2/b`, `res-v4.json` = `res-v11.json`).
  Kalan: sonucun IM kaydına yazılması (yönetici; scratchpad kalıcı değildir) ve sürüm ibareleri (adım 2).
- **13.** Kancanın hata yakalama biçimi security'nin tasarım turundaki kararına göre yazılır (A2 ya da A1).

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Günlük kancası | TL 2026-12-18: "Günaydın, öneri a uygundur. Diğer şeylerde uygundur devam et" — öneri: evet, LiteLLM günlük kancası |
| K2 | Hata yolu | TL 2026-12-18: "Günaydın, öneri a uygundur. Diğer şeylerde uygundur devam et" — öneri: hatalı isteğin izi Langfuse'a gitmez, hata günlükte kalır |
| K2 (s2) | Hata yolu, LHR K5 çelişkisi | TL 2026-12-24 (soru kartı): "Langfuse'a gitmesin (Önerilen)" — K2 geçerli. LHR K5'in `failure_callback: langfuse_otel` kalır yarısı kalkar; `disable_error_logs` eklenmez ve LHR'nin öteki ayarları kalır. Reddedilen: hata izinin Langfuse'ta kalması |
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
| (s2) TL 2026-12-24: "Langfuse'a gitmesin (Önerilen)" | K2, Bugün › LHR ile çelişki, etki haritası (s2) satırları, adım 2, E1 madde 3 |
| (s2) Denetmen 2026-12-24 YENİDEN ve sürüm 2 görev özeti: LHR K5 çelişkisi, ek numarası, IM birleştirmesi, resimli gövde; devops ölçümü (hata yakalama, sürüm ibareleri, adım 4 hazırlığı) | Security'ye soru, Bugün, etki haritası, adım 0, 2, 3 ve 4, kanca davranışı, teslim notları 8–13 |
