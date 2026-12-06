# MY — Model yaşam döngüsü: ekle, aç, kapa (pasif / bakım), emekli et

**Durum: sürüm 2 (2026-12-05). Sürüm 1 @ ff7c4201 TL onaylı, denetmen ŞARTLI UYGUN
(`docs/denetim/2026-12-05-my-tasarim.md`); altı şart, yönetici kararları ve beş teslim notu adayı (a–e) işlendi
(§ "Şart → madde (sürüm 1 kaydı)"); TL onayı ve denetmen tasarım kapısı (2. tur) bekleniyor.** TL kararları
(2026-12-05, aynen): kapsam "Tam (Önerilen)"; K1 "Evet, her seferinde plan" (kapı muafiyeti yok); K2 "Aynı olsun
(Önerilen)"; K3 TL'nin "Tam" seçimiyle iki hata kodu (sürüm 2'de birinin adı değişti, aşağıda). Dal `claude/my` (main
1140dd2e'den). TL kararı (2026-12-05): "Önce yaşam döngüsü, sonra Q4 (Önerilen)". Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (2026-12-05, aynen):** "bizim yeni modeller eklememiz çok esnek olmalı. Biz yarı oraya belki 6-7 yeni
model ekleyeceğiz. Bunun çok basit şekilde aç, kapa ekle, pasife al bakıma al vs, yönetilmesi lazım. Emekli de
edeceğimiz modeller olacak."

**Sürüm 1'den farkı (denetmen şartları):**
1. **Hata kodunun adı değişti:** "geçici olarak kapalı" kodu `model_unavailable` değil, **`model_disabled`** (503).
   Projenin hata kuralında `_unavailable` "servise ulaşılamadı, biraz sonra yeniden dene" demektir; kapattığımız model
   ise "bu kurulumda kapalı"dır. Kod müşteriye açık olduğu için yayımlanmadan önce düzeltiliyor. Emekli kodu
   (`model_retired` 410) aynı.
2. **İzleme kendiliğinden yenilenir:** model açılıp kapanınca güncelleme betiği izleme hedeflerini de yeniler.
   Sürüm 1'de bu yoktu; kapatılan her model yanlış bir kritik alarm çaldırırdı.
3. **Kural ekleri önce onaylanır:** iki karar eki ve anayasadaki bir cümle ayrı bir adım (adım 0) oldu; kod
   adımlarından önce TL onayı ve denetmen incelemesinden geçer.
4. **İç modeller değişmez:** müşteriye açık olmayan bir model (ör. koruma modeli) kapalı ya da emekli olsa bile bugünkü
   gibi davranır; yeni hatalar yalnızca müşteri modellerinde döner, iç modelin adı dışarıya açıklanmaz.
5. **Ekle / Aç akışı düzeltildi:** "Ekle" yalnızca ağırlığı indirir; bellek ölçümü ve duman testi "Aç" sırasında
   yapılır (kapalı model GPU'da çalışmadığı için önceden ölçülemez).

**Ne yapıyoruz (tek paragraf):** `infra/models.toml`'da her modelin bloğuna tek bir `state` satırı eklenir. Modeli
açmak, kapatmak ya da emekli etmek bu satırı değiştirmektir. Blok silinmez, ağırlık diskte kalır. Altı-yedi model
katalogda durur, GPU'ya sığanlar açık olur.

| İş | Ne yazılır | Sonuç |
|---|---|---|
| Ekle | yeni blok, `state = "standby"` | ağırlık GPU sunucusuna indirilir; servis çalışmaz, GPU payına sayılmaz |
| Aç | `state = "active"` | önce payın sığdığı denetlenir; GPU'da açılır, bellek ölçülür, duman testinden geçer; sonra müşteri ve asistanlar kullanabilir. Ölçülen bellek yazılandan farklıysa ayrı kısa planla düzeltilir |
| Kapa / pasife al / bakıma al | `state = "standby"` | önce uygulamadan, sonra GPU'dan düşer; ağırlık diskte kalır, müşteri çağıramaz, alarm çalmaz |
| Emekli et | `state = "retired"` + yerine geçen model + tarih | kalıcı kapanır; adı kullanım geçmişinde kalır |

Her açma / kapatma bugünkü gibi **kısa bir plan ve denetmen onayıyla** yapılır (TL kararı K1: kapı muafiyeti yok).

**Ek parçalar ve neden gerektiği:**
- **İki yeni hata kodu:** kapalı ya da emekli müşteri modelini çağıran müşteri bugün "anahtarınızın izni yok" diye
  yanıltıcı bir hata alıyor; artık "bu model şu an kapalı" (`model_disabled` 503) ya da "emekli, yerine şunu
  kullanın" (`model_retired` 410) alacak.
- **Operatör konsolunda Modeller sayfası (salt okunur):** hangi modelin açık, kapalı ya da emekli olduğunu ve
  GPU'nun ne kadarının dolu olduğunu dosyayı açmadan görmek için.
- **Kurallar:** role bağlı bir model kapatılamaz, GPU'ya sığmayan model açılamaz; yanlış satır daha dağıtıma
  gitmeden hata verir.
- **Kullanım geçmişi:** bugün silinen modelin geçmişi "diğer" satırına karışıyor; artık kendi adıyla kalır.
- **İzleme:** açılan model izlemeye girer, kapatılan model izlemeden çıkar (güncelleme betiği yapar).

**Neden şimdi (ölçüldü):** bugün katalogdaki her model GPU'da çalışmak zorunda ve altı model GPU payını tam dolduruyor
(0,92). Bir modeli kapatmanın tek yolu bloğunu silmek; Q4'te Qwen 3.8 ve koruma modeli böyle silindi.

**Kapsam dışı:** kurum başına model açma; gömme modelini değiştirmek (yeniden indeksleme ister); emekli adı yeni
modele sessizce yönlendirmek (Q4'te TL reddetti); konsoldan durum değiştirmek; Q4'ün kendisi.

**TL kararları (verildi, 2026-12-05):**

| No | Konu | Karar | Reddedilen |
|---|---|---|---|
| Kapsam | Ne kadarı | "Tam (Önerilen)": durum + kurallar + iki hata kodu + konsol sayfası | daha dar kapsam |
| K1 | Açma / kapatma süreci | "Evet, her seferinde plan": her seferinde kısa plan + denetmen | `Kapı muafı: model durumu` (TL onayı + CI denetimi, plansız) |
| K2 | Bakım ayrı durum mu | "Aynı olsun (Önerilen)": üç durum `active` / `standby` / `retired` | ayrı `maintenance` durumu |
| K3 | Kapalı / emekli adla istek | "Tam" ile: `model_retired` 410, `model_disabled` 503 (sürüm 2: ad ADR-095 madde 1'e göre `model_unavailable`'dan değişti; bu sürümün TL onayıyla kesinleşir) | bugünkü `chat_model_not_allowed` 403; `model_unavailable` 503 adı (ADR-095'te `_unavailable` = 502) |

**Kabul ölçütü:**
1. Bir model `standby` yapılınca: GPU servisi üretilmez, pay hesabına girmez, geçitten ve kurum izinlerinden düşer,
   izleme hedefinden çıkar, kullanım geçmişinde adı kalır.
2. Role bağlı modeli kapatmak, açık olmayan modeli yerine geçen olarak yazmak ya da 0,92'yi aşan açık pay
   `make models` ve uygulama açılışında anlaşılır hatayla reddedilir.
3. `/v1/chat/completions`'a müşteri modelinin emekli adı gelince 410 `model_retired` (yerine geçen ad ayrıntıda),
   beklemedeki müşteri modelinin adı gelince 503 `model_disabled` döner; akışlı ve akışsız istekte aynı, geçit hiç
   çağrılmaz. **`customer = false` olan her kapalı ya da emekli model bugünkü yoldan gider** (geçidin yanıtı); bilinmeyen
   ad da bugünkü gibi geçide gider.
4. GPU'da `make gpu-up` kapatılan modelin konteynerini durdurur.
5. Konsol Modeller sayfası dört ekran durumunu (yükleniyor, hata, boş, dolu) ve üç model durumunu gösterir.
6. Bugünkü katalog değişmeden aynı GPU dosyasını üretir (`state` yoksa `active`), bugünkü testler yeşil.
7. Model kataloğu değişen her güncellemede `update.sh` izleme hedeflerini yeniden üretir: kapatılan modelin hedefi
   konteyner durmadan önce kalkar (`ServiceDown` çalmaz), açılan model izlemeye girer.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| 0 | Kural ekleri: model yaşam döngüsü (ADR-026 eki), model adı kuralı (ADR-099 eki), anayasa uç nokta cümlesi | planner taslak; TL onaylı commit; auditor anayasa değişikliği incelemesi |
| 1 | Katalog durumu, kurallar, pay toplamı tek işlev, kullanım geçmişi adları | platform-engineer (devops danışılan) |
| 2 | GPU betikleri, make hedefleri, güncelleme betiğinde izleme yenilemesi; işletim belgeleri | devops |
| 3 | Yeni iki hatanın Türkçe karşılığı | frontend-engineer |
| 4 | Sohbet ucunda kapalı / emekli ad hatası ve dış uç testi | agent-engineer (public-api-engineer onayı) |
| 5 | Müşteriye duyuru ve model adı kuralı metni | public-api-engineer |
| 6 | Konsol Modeller ucu | platform-engineer |
| 7 | Konsol Modeller sayfası | frontend-engineer |

Adım 0 kod adımlarından önce gelir; adım 4 ve 5 ona dayandığı için en geç adım 4 başlamadan yürürlükte olmalıdır.

**Riskler:**
- Kapatma sırası ters olursa (önce GPU, sonra uygulama) geçit birkaç dakika ölü servise gider, müşteri 502 alır.
  Sıra belgeye yazılır: açarken önce GPU, kapatırken önce uygulama.
- Beklemedeki müşteri modelinin adını çağıran, 503 ile modelin varlığını öğrenir (kabul edilen risk; iç modellerde
  bu olmaz, kabul 3).
- Bugün `make gpu-up` dosyadan çıkan servisi durdurmuyor. Q4 denemesinden kalan koruma modeli konteyneri sunucuda hâlâ
  çalışıyorsa **ilk** `make gpu-up` (artık dosyada olmayan servisi kaldırır) onu durdurup kaldırır. İstenen davranış
  bu; sunucu doğrulamasında öncesi ve sonrası konteyner listesi TL'ye birlikte gösterilir.

## Teknik ek

### Bugün (ölçüldü, main 1140dd2e; sürüm 2'de yeniden ölçülen satırlar işaretli)

- `infra/models.toml`: önek `hisar`, `previous_prefixes = ["bp"]`, vllm'de 6 model (paylar 0,56 / 0,04 / 0,03 / 0,15 /
  0,03 / 0,11 = 0,92), 8 rol, `judge` takma adı; ollama'da 2 model. Durum alanı yok.
- Ayrıştırma `backend/modules/inference/domain/catalog.py::parse` (167 satır): her blok `Model` olur ve hepsi
  `ModelCatalog.models`'a girer. `_check_roles`: zorunlu roller `REQUIRED_ROLES = (strong, medium, judge, embedding)`,
  kurum rolleri `customer = true`. Sağlayıcı kuralları `domain/providers.py`: `Vllm.validate` port tekliği, `build` →
  `image`, pay toplamı `> GPU_SHARE_MAX (0.92)` ret; `Ollama.validate` ses modeli yok, `ollama` adı zorunlu.
  `reject_external` ham tablonun her bloğunu dış sağlayıcı alanı için tarar.
- **Pay toplamı iki kopya (sürüm 2):** `domain/providers.py:55` `Vllm.validate` içinde
  `sum(float(m.spec.get("gpu_share", 0)) …)` ve `adapters/gpu_compose.py:21` `_total_share(cat)`
  (`float(m.spec["gpu_share"])`, tek kullanıcısı `gpu_compose.py:69` üretilen dosya başlığı).
- Sözleşme `backend/modules/inference/contract.py` (253 satır): `Model` (frozen; `key`, `name`, `kind`, `customer`,
  `spec`, fiyat, `context`), `ModelCatalog` (`models`, `roles`, `aliases`, `fallbacks`, `previous_prefixes`;
  `name`, `fallback`, `model`, `dimensions`, `has`, `context_of`, `legacy_names`, `available_models`, `customer_names`).
- `ModelCatalog.models`'ı dolaşanlar (ölçüldü:
  `git grep -n "\.models\.values()\|\.models\.items()\|\.models\[" -- backend ':!backend/tests'`). Hepsi "çalışan
  model" anlamında okur:
  - `adapters/gpu_compose.py:29` (GPU servisi);
  - `adapters/litellm_deployments.py:35` (geçit kaydı);
  - `domain/pricing.py:29,45` (fiyat);
  - `contract.py:108` `context_of`, `:112` `legacy_names`, `:124` `customer_names` (takım izni);
  - `apps/litellm_admin/main.py:41` (geçit kuralı);
  - `apps/ops_api/dependencies.py:281` (en büyük bağlam);
  - `apps/shared/wiring/catalog.py:25` `usage_model_label` (kullanım adı).
- Rol üzerinden okuyanlar (sürüm 2'de adıyla): `apps/portal_api/dependencies.py:163` `get_features` →
  `catalog(...).has("guard")` (`/auth/me` `semantic_guard`); voice `omni_*`, `engines.py`, `has("stt")`.
- Kullanım etiketi `backend/modules/platform/contract/usage.py::model_labeler`: güncel adda olmayan ad →
  rol / eski önek eşlemesi, yoksa `OTHER_MODEL` ("diğer"). Silinen modelin geçmişi bugün "diğer"e karışıyor; testi
  `backend/tests/modules/platform/test_usage_domain.py:37`.
- Uzlaştırıcı `services/reconciler.py` (portal-api, 5 dk) ve `make models-sync`: geçit listesi = katalog; katalog dışı
  `hisar-` kimlikli kayıt `removed_stale` (INFO) olarak silinir; `sync_models` kurum takımı iznini `customer_names()`'e
  çeker (`modules/platform/adapters/litellm_admin.py:76`).
- Ham `[vllm.models]`'ı doğrudan okuyan altyapı betikleri (ölçüldü: `git grep -n '\["models"\]' -- infra` ve sürüm 2'de
  `git grep -n "models.toml" -- infra/host`):
  - `infra/Makefile:437` `GPU_PORTS` (tünel);
  - `infra/gpu/fetch-models.sh:26` (ağırlık indirme);
  - `infra/gpu/smoke.py:26` (duman testi);
  - `infra/host/docker-firewall.sh:72` (GPU portları);
  - `infra/observability/prometheus/gpu_targets.py:32` (izleme hedefi; düşen hedef `ServiceDown` alarmı);
  - **sürüm 2:** `infra/host/preflight.sh:76` (yeni sürümün `port` satırlarını `sed` ile okur, her porta `/health`
    sorar; beklemedeki modelin portu "ULAŞILAMADI" görünürdü) ve `:80` (model satırlarını listeler; `state` satırı
    listede yok). Rapor betiği, testi yok.
- **İzleme hedefi tetikleri (sürüm 2, ölçüldü):** `make gpu-targets` yalnızca `up-mon` ile koşar (`infra/Makefile:47`);
  `update.sh:193` `up-mon`'u yalnızca `PLAN_MONITORING` ile çağırır. `infra/host/affected.py:28` `MODELS`
  (`infra/litellm/`, `infra/models.toml`, `backend/modules/inference/`) yalnızca `models` ve `app` bayraklarını açar;
  `MONITORING` yalnızca `infra/observability/` ve `infra/compose.yml`. `IGNORED` `infra/gpu/` önekini kapsar ve
  döngüde ilk denetimdir (`continue`). `update.sh:200`: `PLAN_MODELS` → `make models-sync`. Alarm kuralı
  `infra/observability/prometheus/rules/services.yml:5–8` `ServiceDown` = `up == 0`, 2 dk, `critical`. Prometheus hedef
  dosyasını kendiliğinden yeniden okur (`gpu_targets.py` açıklaması).
- `infra/litellm/hisar_guard.py::guard_model` ham `roles.guard`'ı okur (ayrıştırmadan geçmez).
- `make gpu-up` = `$(GPU_COMPOSE) up -d` (`compose.gpu.yml` + `compose.gpu.models.yml`, tek proje `hisar-gpu`);
  `--remove-orphans` yok. Dosyadan çıkan servisin konteyneri çalışmaya devam eder (Compose yalnızca uyarır).
  `gpu-models-up` yalnızca model dosyasıyla çalışır; orada `--remove-orphans` izleme konteynerlerini de kaldırırdı.
  **Sürüm 2:** `gpu-pull` (`infra/Makefile:456–459`) yalnızca `compose.gpu.models.yml`'deki (açık) servislerin
  imajını çeker ve kurar; `gpu-fetch` (`:464`) `fetch-models.sh` ile ağırlık indirir; `gpu-ps` (`:502`) servis durumu
  ve bellek; `gpu-smoke [m=…]` (`:473`).
- `update.sh:161,200`: `infra/models.toml` değişince LiteLLM yeniden başlar ve `make models-sync` koşar.
  Testi `backend/tests/test_update_plan.py` (plan işlevi testleri ve `update.sh` metin testleri,
  ör. `test_update_script_guards_first_and_wires_the_window`).
- **Belge tüketicisi (sürüm 2):** `docs/16-uretim-gecisi.md:91` "Eksik model varsa önce GPU sunucusunda
  `make gpu-fetch` + `make gpu-up` (docs/15)"; `docs/15-gpu-kurulum.md:428` "Değişiklik akışı" (`gpu-models-up` +
  `gpu-smoke`, uygulamada `models-sync`).
- Sohbet ucu: `backend/modules/harness/services/chat_service.py::ChatService._passthrough`. Düz model adı müşterinin
  anahtarıyla geçide gider. `context_of` (`agent_service/dependencies.py:265`, `get_chat_service`) bilinmeyen adda
  `None` döner. Geçidin 401 / 403'ü `hisar_core/gateway_errors.py::raise_for_status` ile `chat_model_not_allowed` 403
  olur. `/v1/completions`, `/v1/embeddings` ve `/v1/models` Traefik'te doğrudan LiteLLM'e gider
  (`infra/traefik/dynamic.yml` `litellm-public`).
- **Dış uç testi (sürüm 2):** `backend/tests/agent_service/api/test_chat_api.py` (345 satır): `FakeLiteLLM` (`calls`
  listesi), `client` fikstürü, `_chat(key, **body)`; desen `test_error_body_shape`, `test_unknown_model_rejected`
  (400 `gateway_rejected`), `test_missing_key` (`litellm.calls == []`), `stream` parametreli testler.
- **Hata kodu adları (sürüm 2):** ADR-095 madde 1 (`docs/adr/README.md:4578–4580`): 502 → `<servis>_unavailable`,
  503 → `<servis>_disabled`. Depoda 503 emsali `queue_disabled`, `api_bridge_disabled`, `browser_disabled`,
  `speech_disabled`. `git grep "model_disabled\|model_retired"` boş (adlar serbest).
- Asistan tanımı rol saklar (`AvailableModel.role`, docs/02 `definition.model`). Saklanan model adı yalnızca:
  - `model_prices.model` (fiyat geçmişi, yalnızca eklenir);
  - `model_reconcile_log.model`;
  - LiteLLM harcama kayıtları.
- Konsol: `GET /ops/prices` yalnızca açık müşteri modellerini listeler (`priced_models`); model listesi sayfası yok.
  Ön yüz `frontend/src/features/ops/components/prices-panel.tsx` `enumMap(modelKindValues)`, gezinme
  `frontend/src/app/navigation.ts:173`. **Sürüm 2:** `tests/portal_api/api/test_ops_api.py:110,376` katalogu
  `catalog(INFRA_DIR / "models.toml", "ollama")` ile kurar; ollama'da `gpu_share` yok.
- Hata zinciri: `backend/tests/test_error_codes.py` (koddaki kod → docs/03 tablosu) ve
  `frontend/src/lib/errors.test.ts` (docs/03'teki her kodun Türkçe karşılığı; tablo dosyası
  `frontend/src/lib/errors-agent-api.ts`).
- Q4 dalı (`claude/q4`, PR #27, birleşmedi): `qwen3.8-27b` ve `qwen3guard-8b` blokları ile `guard` rolü silinmiş,
  `qwen4-35b-a3b` pay 0,71. ADR-099 eki taslağı `docs/planlar/Q4.md` (model adı eşanlamlısı yok). Bu dal okunur,
  değiştirilmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Modeli diskte tutup çalıştırmamak | (a) Compose `profiles` ile beklemedeki servisi tanımlı ama kapalı üretmek; (b) üretimde yalnızca açık modeli yazmak | (b). Profil, pay doğrulamasını ve geçit / izin eşitlemesini yine katalog durumuna bağlamayı gerektirir; iki kaynak olur. Üretici bugün de katalogdan yazıyor; açık olmayan blok atlanır. |
| Durumun tutulduğu yer | (a) `models.toml` alanı; (b) Postgres + konsol (fiyat deseni, ADR-030 eki); (c) ikisi | (a). GPU dosyası Mac'te `make models` ile katalogdan üretilip pakete giriyor; GPU sunucusu veritabanına erişmiyor. (b) uzaktan GPU yönetimi (yeni kanal) ister. Konsol salt okunur görür. Her değişiklik kapılı süreçte (TL K1). |
| Emekli adla çağrıda açık hata | (a) LiteLLM `router_settings.model_group_alias` (v1.103.4 `router.py:757`, `RouterModelGroupAliasItem`); (b) LiteLLM `model_info.deprecation_date` + `GET /model/deprecations` (`proxy/proxy_server.py:15593`, `proxy/common_utils/model_deprecation.py`); (c) LiteLLM özel kancası (`async_pre_call_hook`, `hisar_guard` emsali); (d) agent-service düz model yolunda katalog denetimi | (d). (a) eski adı başka modele yönlendirir; TL Q4'te reddetti, ayrıca adı `models.toml` dışına yazar (§7.5). (b) yalnızca **hâlâ kayıtlı** dağıtımların tarihini listeler, çağrıyı engellemez; uç dışarı açık değil (Traefik `litellm-public` listesinde yok). (c) etkisiz: anahtar doğrulaması (`user_api_key_auth`, FastAPI bağımlılığı) takım izni olmayan modeli kancadan önce 401 ile keser (`proxy/auth/auth_checks.py`, `can_team_access_model` / `_can_object_call_model`, `ProxyException(type=team_model_access_denied, code=401)`; denetmen `v1.73.0-stable` kaynağında ayrıca doğruladı); emekli ad takım izninde değil. (d) sohbet ucu bizim kodumuz; `context_of` ile aynı desen (katalog işlevi enjekte). Kaynak, depo dışında: `ghcr.io/berriai/litellm:v1.103.4` imajından çıkarılan paket (oturumun geçici dizini). |
| Kapalı modelin hata kodu adı (sürüm 2) | (a) `model_unavailable` 503; (b) `model_disabled` 503 | (b). ADR-095 madde 1: 503 = bu kurulumda kapalı → `<servis>_disabled`; `_unavailable` 502'dir ve istemci "yeniden dene" diye okur (`batch_service.py:58` geçici / kalıcı ayrımı buna dayanıyor). |
| Pay toplamı, port tekliği | Bugünkü `Vllm.validate` | Aynı kural; pay yalnızca açıktan, port ve `build`/`image` açık + beklemedekinden. Beklemedeki modelin açılışı port çakışmasıyla kırılmasın. |
| Pay toplamının hesabı (sürüm 2, teslim notu a) | (a) `GET /ops/models` için üçüncü kopya; (b) tek işlev: sözleşmede `gpu_share_total(models)` + `ModelCatalog.gpu_share_total` | (b). Bugün iki kopya var (`Vllm.validate`, `gpu_compose._total_share`); üçüncüsü yazılmaz (§6 madde 0). İşlev sözleşmede olur, çünkü ops-api modülün yalnızca `contract`'ını kullanır (B2); domain ve adaptör sözleşmeden içe aktarır. `_total_share` silinir. |
| Ham tabloyu okuyan GPU betikleri için durum süzgeci | (a) her betiğe satır içi `state` denetimi (6 kopya); (b) `parse` içe aktarmak; (c) tek stdlib yardımcısı | (c) `infra/gpu/model_states.py` (yalnızca `tomllib`; içe aktarma ve küçük komut satırı). GPU sunucusunda backend yok, (b) olmaz; (a) ikinci kopya yasağı (§6 madde 0). `infra/gpu` GPU paketinde (`GPU_BUNDLE_FILES`) ve uygulama sunucusunun depo kopyasında. İki kullanıcıdan fazlası var. |
| İzleme hedefinin yenilenmesi (sürüm 2) | (a) yalnızca belgeye yazılan elle `make gpu-targets`; (b) `affected.py`'de `models.toml` → `MONITORING` (her model değişikliğinde bütün izleme yığını `up-mon`); (c) `update.sh`'de `PLAN_MODELS` doluysa `make gpu-targets` | (c). Var olan hedef üreticisi ve var olan plan bayrağı; yalnızca hedef dosyası yenilenir, Prometheus dosyayı kendisi okur. (a) unutulan adımı alarm yakalamaz (denetmen). (b) gereksiz konteyner yeniden kurulumu. |
| Kullanım geçmişinde ad | `model_labeler` (platform sözleşmesi), `legacy_names` | Kendi kodumuz yeterli: güncel ad kümesine beklemedeki ve emekli adlar eklenir. Göç yok. |
| Konsolda liste | `OutModel.of`, mevcut ops deseni (`/ops/prices`); ön yüz TanStack Table, `enumMap`, `StatusTone`, `renderRoute` | Mevcut desen. Yeni bağımlılık yok. |
| Durdurulan servisi kaldırmak | Compose `up --remove-orphans` | Compose'un kendi bayrağı, yalnızca tam set (`gpu-up`) ile. `gpu-models-up`'ta izleme servislerini de kaldırırdı, orada kullanılmaz. |

Yeni bağımlılık yok (backend `pyproject.toml`, frontend `package.json` değişmez).

### Yama şüphesi (§1.1)

- **Sohbet ucundaki ad denetimi yama değildir.** Geçidin kendi yeteneği emekli ada açık hata üretemiyor (yukarıdaki
  satır, kaynakla). Denetim katalog sözleşmesinin yeni işlevini kullanır; `context_of` ile aynı enjeksiyon deseni.
  Geçidin yanıtını sonradan yeniden yorumlamaz, istek geçide gitmeden karar verir.
- **`--remove-orphans` yama değildir:** Compose'un dosyadan çıkan servisi kaldırma mekanizmasıdır.
- **`update.sh`'deki `make gpu-targets` yama değildir:** var olan hedef üreticisini var olan plan bayrağına bağlar;
  hedef dosyası her zaman katalogdan baştan üretilir, elle düzeltme ya da istisna yoktur.
- **Rol yalnızca açık modele bağlanır.** "Rol beklemedeki modeli gösterirse rolü yok say" gibi örtük bir kural yazılmaz.
  `hisar_guard.py` ham rolü okuduğu için örtük kural ikinci bir doğruluk kaynağı olurdu. İsteğe bağlı rolü (ör.
  `guard`) kapatmak iki satırdır: rol satırı silinir, model `standby` yapılır.

### Etki haritası (§10, ADR-101, ADR-102 madde 4)

Arama komutları (depo kökünden):
- `git grep -n "\.models\.values()\|\.models\.items()\|\.models\[" -- backend`
- `git grep -n "legacy_names\|usage_model_label\|model_labeler" -- backend`
- `git grep -n "\.validate(\|class Provider\|_total_share\|gpu_share" -- backend/modules/inference backend/tests`
- `git grep -n '\["models"\]\|models.toml' -- infra ':!infra/.env*'` (`.env` taranmaz)
- `git grep -n "models.toml\|PLAN_MODELS\|gpu-targets" -- infra/host infra/Makefile`
- `git grep -n "ChatService(" -- backend`
- `git grep -n "chat_model_not_allowed\|model_disabled\|model_retired" -- backend frontend/src docs/03-api-sozlesmesi.md`
- `git grep -n 'has("guard")\|\.has(' -- backend/apps`
- `git grep -n "make models\|models-sync\|gpu-up\|gpu-fetch" -- docs ':!docs/planlar' ':!docs/denetim' ':!docs/adr'`

| Ad / yüzey | Değişiklik | Tüketici | Sahip / adım |
|---|---|---|---|
| ADR-026, ADR-099, ANAYASA §13 › Uç nokta | ek / cümle (taslak aşağıda) | adım 1–5 (kural kaynağı); Q4 sürüm 3 ADR-099 eki taslağı | planner taslak, TL, auditor; 0 |
| `Model` (contract) | ekleme: `state: ModelState = ACTIVE`, `replacement: str \| None = None`, `retired_on: date \| None = None` (sonda, varsayılanlı) | Konumsal kurulum yapan testler bozulmaz (alanlar sonda) | platform-engineer, 1 |
| `ModelState` (contract, `StrEnum`) | ekleme | Konsol şeması (6), ön yüz (7) | 1, 6, 7 |
| `gpu_share_total(models)`, `ModelCatalog.gpu_share_total` (contract) | ekleme (teslim notu a): `sum(float(m.spec.get("gpu_share", 0)))`; katalogda yalnızca açık modeller | `Vllm.validate` (1), `gpu_compose.py:69` (1), konsol görünümü (6) | 1, 6 |
| `adapters/gpu_compose.py::_total_share` | silinir | yalnızca `gpu_compose.py:69` (hafif yol: tanımlandığı dosyada; `git grep -n "_total_share" -- backend`) | 1 |
| `ModelCatalog.models` | anlamı daralır, değeri değişmez: **yalnızca açık modeller** (bugün hepsi açık) | Yukarıdaki 10 kullanım; "çalışan model" anlamında okuyorlar, kod değişmez | değişmez, çünkü bugünkü katalogda değer aynı ve her tüketici çalışan modeli istiyor (1'de testle sabitlenir) |
| `ModelCatalog.inactive`, `inactive_model(name)`, `known_names()` | ekleme | `usage_model_label` (1), `ChatService` bağlaması (4), konsol (6) | 1, 4, 6 |
| `ModelCatalog.legacy_names` | davranış: beklemedeki / emekli adların eski önekli biçimi de güncel adına eşlenir | `apps/shared/wiring/catalog.py::usage_model_label` (aynı sahip) | platform-engineer, 1 |
| `usage_model_label` | davranış: beklemedeki / emekli ad "diğer" yerine kendi adıyla | portal `wiring/views.py:64`, ops `dependencies.py:264` (bağlama, kod değişmez); test `tests/modules/platform/test_usage_domain.py` | 1 |
| `parse` / `_check_roles` | davranış: yeni ret kuralları (rol → açık olmayan model, `replacement` kuralları, bilinmeyen `state`) | `toml_catalog.load` (açılış), `gpu_compose`, testler `tests/modules/inference/test_models.py`, `tests/contracts/inference/test_model_catalog.py` | 1 |
| `Provider.validate` (inference domain içi) | imza: açık ve beklemedeki modeller ayrı verilir (pay açıktan, port / ad açık + beklemedekinden) | yalnızca `domain/catalog.py` ve `test_models.py` (hafif yol) | 1 |
| `render_gpu_compose` | davranış: yalnızca açık modeller (bugünkü katalogda çıktı aynı) | `infra/compose.gpu.models.yml` (üretilen, bugün değişmez), `test_generated_files_match_models_toml` | 1 |
| Rol üzerinden okuyanlar: `apps/portal_api/dependencies.py:163` `get_features` (`has("guard")`), voice `omni_*`, `engines.py`, `has("stt")` | değişmez, çünkü rol yalnızca açık modele bağlanabilir (kural 2); `has(rol)` her zaman açık modeli sorar (teslim notu e) | — | — |
| Ham `[vllm.models]` okuyucuları | davranış: durum süzgeci (`infra/gpu/model_states.py`) — `GPU_PORTS`, smoke, `gpu_targets` yalnızca açık; `fetch-models.sh`, `docker-firewall.sh` emekli hariç (beklemedeki model açılınca yeniden indirme ve güvenlik duvarı turu gerekmesin) | `backend/tests/test_gpu_targets.py`, `backend/tests/test_docker_firewall.py` (test-engineer'ın dizini; testi değişikliği yapan devops yazar, test-engineer danışılan) | devops, 2 |
| `infra/host/preflight.sh:76,80` (sürüm 2) | davranış: port döngüsü yalnızca açık modellerin portu (`model_states.py`, yeni sürümün dosyası borudan); model listesine `state` satırı eklenir | rapor betiği, testi yok; `bash -n` | devops, 2 |
| `infra/host/update.sh` (sürüm 2) | davranış: `PLAN_MODELS` doluysa `make models-sync`'in yanında `make gpu-targets` (izleme hedefi yenilenir; `up-mon` koşmuşsa da zararsız, dosya baştan üretilir) | `backend/tests/test_update_plan.py` (metin testi); docs/08, docs/15 | devops, 2 |
| `infra/host/affected.py` (sürüm 2) | davranış: `infra/gpu/model_states.py` `IGNORED`'dan önce `MODELS`'e eşlenir (yalnızca bu yol; `infra/gpu/` geri kalanı yok sayılmaya devam eder). Böylece süzgeç değişince uygulama sunucusunda hedef yenilenir | `backend/tests/test_update_plan.py` (`plan([...]).models`, `full` değil; mevcut `test_documents_and_tests_need_no_service` yeşil) | devops, 2 |
| `make gpu-up` | davranış: `--remove-orphans` | GPU sunucusu işletimi; docs/15, docs/08 | devops, 2 |
| `infra/litellm/hisar_guard.py::guard_model` | değişmez, çünkü rol yalnızca açık modele bağlanabilir (`make models` ve uygulama açılışı reddeder); ham rol her zaman açık modeli gösterir | — | — |
| `apps/litellm_admin/main.py::build_rules`, `PricingService`, `ModelReconciler`, `LiteLLMAdmin.sync_models` | değişmez, çünkü `models` / `customer_names` açık modeller. Beklemedeki model geçitten `removed_stale` ile silinir, takım izninden düşer; fiyat geçmişi tabloda kalır, yeniden açılınca son fiyat geçerli | — | — |
| `ChatService.__init__` | ekleme: `inactive_of: Callable[[str], Model \| None] = lambda name: None` | `apps/agent_service/dependencies.py:265` `get_chat_service` (aynı sahip), `tests/modules/harness/test_chat_service.py` | agent-engineer, 4 |
| **Dış yüzey** `/v1/chat/completions` (düz model) | davranış: müşteri modelinin emekli adı 403 → 410 `model_retired`, beklemedeki müşteri modeli 403 → 503 `model_disabled`; `customer = false` kapalı / emekli ve bilinmeyen ad değişmez | docs/03 hata tablosu (4), `### Dış sözleşme değişiklikleri` (5), `frontend/src/lib/errors-agent-api.ts` (3), `tests/agent_service/api/test_chat_api.py` (4) | 3, 4, 5 |
| `/v1/completions`, `/v1/embeddings`, `/v1/models` (LiteLLM doğrudan) | değişmez davranış: `/v1/models` yalnızca açık müşteri modellerini listeler (takım izni); diğer ikisi geçidin 401'i. Belge cümlesi | docs/03 agent-service bölümü | 5 |
| Ops API (iç yüzey) `GET /models` | ekleme | `frontend/src/lib/ops-openapi.json`, `ops-api-types.gen.ts` (bağlı dosya, 6), konsol sayfası (7) | 6, 7 |
| Saklanan veri | yok: göç yok; `model_prices`, `model_reconcile_log`, LiteLLM harcaması aynen | — | — |
| Belgeler | `infra/models.toml` başlık açıklaması, docs/05 (akış), docs/08 (model değişikliği, güncellemede hedef yenilemesi), docs/15 (Değişiklik akışı → Yaşam döngüsü), **docs/16:91** (teslim notu d: "Eksik model varsa" → yeni sürümde açılan model için docs/15 › Yaşam döngüsü › Aç; beklemedeki model için yalnızca `gpu-fetch`), docs/03 (konsol ucu 6, hata 4, duyuru ve kural 5); docs/10 değişmez (konsol sayfa listesi yok, ölçüldü: `grep -n "Fiyatlar" docs/10-portal-tasarim.md` boş) | — | 2, 4, 5, 6, 7 |
| `.claude/agents/devops.md:146-147` | değişmez, çünkü "toplam 0,92'yi geçemez" açık modeller için doğru; akış docs/15'e başvuruyor | — | — |
| `docs/mimari-harita.md` | değişmez, çünkü modül ve süreç yapısı aynı | — | — |

### Tasarım

**Modül (§2):** inference (katalog), harness (sohbet ucu), platform bileşimi (ops-api, kullanım etiketi), altyapı.
Yeni tablo, olay ve süreç yok.

**`models.toml` biçimi (taslak):**

```toml
[vllm.models."qwen3.8-27b"]
state = "active"          # active | standby | retired; yazılmazsa active
...

[vllm.models."eski-model"]
state = "retired"
kind = "chat"
customer = true
replacement = "qwen3.8-27b"   # müşteri modelinde zorunlu: açık ve aynı türde model anahtarı
retired_on = 2027-01-15       # TOML tarihi, zorunlu
```

**Doğrulama kuralları (`domain/catalog.py`, `domain/providers.py`):**
1. `state` ∈ `ModelState`; yoksa `active`.
2. `roles`, `aliases` (rol üzerinden) ve `fallbacks` yalnızca açık modeli gösterir. İhlal mesajı şöyle:
   `"strong rolü 'x' modeline bağlı ama model standby: önce rolü açık bir modele bağla"`.
3. Açık ve beklemedeki model bugünkü tam alan kurallarından geçer (fiyat, bağlam, ses, `dimensions`, `rerank_*`).
   Beklemedeki model açılışa hazır olmalıdır.
4. Emekli modelin kuralları:
   - zorunlu alanlar: `kind`, `customer`, `retired_on`; müşteri modelinde ayrıca `replacement`;
   - `replacement` açık, aynı `kind`'da ve kendisinden farklı olmalı;
   - fiyat, port ve bağlam alanları aranmaz;
   - `reject_external` yine bütün blokları tarar.
5. vllm kuralları:
   - pay toplamı (`GPU_SHARE_MAX`) yalnızca açık modellerden, `gpu_share_total` ile hesaplanır;
   - port tekliği ve `build` → `image` kuralı açık + beklemedeki modellere uygulanır.

   ollama'da `ollama` adı açık + beklemedeki modellerde aranır.
6. Ad çakışması: TOML anahtarı tek olduğu için ad tektir. Emekli anahtar yeni modele verilemez; yeniden kullanım aynı
   bloğun durumunu değiştirmek demektir.

**Sözleşme (`modules/inference/contract.py`, taslak):**

```python
class ModelState(StrEnum):
    ACTIVE = "active"
    STANDBY = "standby"
    RETIRED = "retired"

def gpu_share_total(models: Iterable[Model]) -> float: ...   # tek hesap (Vllm.validate, gpu_compose, konsol)

@dataclass(frozen=True)
class Model:
    ...                                   # bugünkü alanlar aynen
    state: ModelState = ModelState.ACTIVE
    replacement: str | None = None        # emekli müşteri modelinde yerine geçenin dışarıya görünen adı
    retired_on: date | None = None

@dataclass(frozen=True)
class ModelCatalog:
    ...                                   # models: yalnızca açık modeller (çalışan; geçit, GPU, fiyat, izin)
    inactive: dict[str, Model] = field(default_factory=dict[str, Model])   # beklemede + emekli

    @property
    def gpu_share_total(self) -> float: ...                    # gpu_share_total(self.models.values())
    def inactive_model(self, name: str) -> Model | None: ...   # dışarıya görünen ad → kapalı / emekli model
    def known_names(self) -> set[str]: ...                     # açık + kapalı + takma adlar (kullanım geçmişi)
```

`legacy_names` `known_names` üzerinden kurulur. `available_models` ve `customer_names` değişmez.

**`infra/gpu/model_states.py` (taslak, stdlib):** `served(raw)` açık, `on_disk(raw)` açık + beklemede (emekli
hariç); komut satırı `python3 gpu/model_states.py ports served|on_disk [dosya|-]` (Makefile `GPU_PORTS`,
`preflight.sh`'nin boru girdisi için). İç adlar devops'un (ADR-102 madde 2 A).

**Veri akışı (ekle / aç / kapa / emekli):**

```text
Ekle: models.toml'a yeni blok, state=standby (imaj, bayrak, tahmini pay; kısa plan + denetmen + TL onaylı commit, K1)
      → make models (kurallar; pay toplamına girmez; GPU servisi üretilmez)
      → GPU: make gpu-fetch m=<anahtar> (yalnızca ağırlık indirilir)
Aç:   models.toml state=active (+ isteğe bağlı rol satırı) → make models (açık pay toplamı ≤ 0,92 ve kurallar)
      → kısa plan + denetmen + TL onaylı commit (K1)
      → GPU: (modelin ayrı image / build'i varsa) make gpu-pull → make gpu-up (yeni servis açılır)
             → make gpu-ps (servis sağlıklı; bellek ölçülür) → make gpu-smoke m=<anahtar>
      → uygulama: update.sh (LiteLLM yeniden başlar; models-sync: kayıt + takım izni; gpu-targets: hedef eklenir)
      → make gpu-check
      Ölçülen bellek payı yazılan gpu_share'den farklıysa düzeltme ayrı kısa planla (K1).
Kapa: models.toml state=standby (bağlı isteğe bağlı rol satırı silinir) → make models
      → kısa plan + denetmen + TL onaylı commit (K1)
      → uygulama: update.sh (geçitten silinir, takım izni düşer, gpu-targets hedefi kaldırır;
                  müşteri 503 model_disabled)
      → GPU: make gpu-up (--remove-orphans: servis durur, ağırlık diskte; hedef önceden kalktığı için ServiceDown yok)
Emekli: docs/03 duyurusu (public-api-engineer, kapılı) → tarihte state=retired, replacement, retired_on
      → kapa ile aynı sıra; ağırlık klasörü elle silinebilir (docs/15)
```

Uzlaştırıcı (5 dk) uygulama tarafını zaten katalogla eşitler; `update.sh` beklemeden uygular. `model_states.py`
değişikliği tek başına da `affected.py` üzerinden `PLAN_MODELS`'i açar, hedef yenilenir.

**Sohbet ucu (`ChatService._passthrough`, K3):** istek geçide gitmeden önce `inactive_of(model)` sorulur. Kural tek
cümle: **`customer = false` olan her kapalı ya da emekli model bugünkü yoldan gider.** Buna göre:
- müşteri modelinin emekli adı: `AppError("model_retired", 410, "Bu model kullanımdan kaldırıldı; yerine <ad>
  kullanın", details=[{"field": "model", "issue": "<yerine geçen ad>"}])`;
- beklemedeki müşteri modeli: `AppError("model_disabled", 503, "Bu model şu an kapalı")`;
- `customer = false` kapalı ya da emekli model (ör. koruma) ve bilinmeyen ad: bugünkü yol (geçidin yanıtı); iç modelin
  varlığı açığa çıkmaz, `replacement` aranmaz.

Akışlı (`stream: true`) ve akışsız istekte karar aynı yerde, akış açılmadan verilir. Kodlar harness modülünde, modül
sabiti olarak tanımlanır (ADR-095). Mesaj metni public-api-engineer onayıyla.

**Konsol (`GET /ops/models`, platform-operator; iç yüzey):**
- `OpsModelsOut {backend, share_total, models: [OpsModelOut]}`;
- `OpsModelOut {model, key, kind, state, customer, roles, aliases, gpu_share, context, replacement, retired_on}`.

Router ince kalır (teslim notu b): `return OpsModelsOut.of(catalog)`; rolleri ve takma adları modele göre ters çevirme
şemanın kurucusunda (`OpsModelsOut.of`) ya da görünümde yapılır, router'da iş kuralı yok. `share_total`
`catalog.gpu_share_total`'dan (teslim notu a). Görünüm katalogdan okunur, yazma yok. Ön yüzde `routes/ops/models.tsx`
ve `features/ops/components/models-panel.tsx` (TanStack Table), `enumMap(modelStateValues)` → etiket + `StatusTone`.
Gezinmeye "Modeller" eklenir (Fiyatlar'ın yanına).

**Desen (§5):** yok. Strategy (sağlayıcı) aynen.

**Dosya listesi (tahmin ~36):**
- Adım 0: `docs/adr/README.md` (ADR-026 eki, ADR-099 eki), `docs/ANAYASA.md` (§13 › Uç nokta cümlesi).
- Adım 1: `contract.py`, `domain/catalog.py`, `domain/providers.py`, `adapters/gpu_compose.py`,
  `apps/shared/wiring/catalog.py`, 3 test dosyası.
- Adım 2:
  - `infra/gpu/model_states.py` (yeni), `fetch-models.sh`, `smoke.py`;
  - `docker-firewall.sh`, `preflight.sh`, `update.sh`, `affected.py`, `gpu_targets.py`, `Makefile`;
  - `models.toml` (yalnızca açıklama);
  - docs/05, docs/08, docs/15, docs/16;
  - 3 test + 1 yeni test.
- Adım 3: `errors-agent-api.ts`.
- Adım 4: `chat_service.py`, `agent_service/dependencies.py`, `test_chat_service.py`, `test_chat_api.py`, docs/03 hata
  tablosu.
- Adım 5: docs/03.
- Adım 6: `ops_api/api/ops.py`, `ops_api/api/schemas.py`, `ops_api/dependencies.py` (gerekirse), `test_ops_api.py`,
  docs/03 ops bölümü, iki bağlı dosya.
- Adım 7: rota, panel, `api.ts`, `hooks.ts`, `navigation.ts`, `locales/en`, panel testi, `routeTree.gen.ts`.

### Adımlar (adım başı commit)

Sıra: adım 0 (kural ekleri) önce; sonra ekleme (sözleşme), sonra tüketici. Hata kodu zincirinde ön yüz karşılığı,
docs/03 satırından önce gelir.

**Adım 0 — Kural ekleri (planner taslak; TL onaylı commit; auditor anayasa değişikliği incelemesi; §10).**
- Dosyalar: `docs/adr/README.md` (ADR-026 eki, ADR-099 eki), `docs/ANAYASA.md` §13 › Uç nokta cümlesi. Metin
  aşağıdaki "Anayasa / ADR etkisi" taslağıdır; planner bu adımda dosyalara taslak olarak yazar.
- Kapı: TL onaylı commit (`TL onayı:` satırı; `Denetim:` istemez, yalnızca anayasa / ADR), ardından `auditor` anayasa
  değişikliği incelemesi; kayıt `docs/denetim/`'de (yönetici yazar). İnceleme UYGUN olmadan adım 4 başlamaz.
- Test: yok (belge); `tests/test_architecture.py` ve belge testleri teslim koşusunda.

**Adım 1 — Katalog durumu (platform-engineer; inference, danışılan devops).**
- Dosyalar: `backend/modules/inference/contract.py`, `backend/modules/inference/domain/catalog.py`,
  `backend/modules/inference/domain/providers.py`, `backend/modules/inference/adapters/gpu_compose.py`
  (`_total_share` silinir, `cat.gpu_share_total`), `backend/apps/shared/wiring/catalog.py`.
- Test (§9 birim + sözleşme):
  - `tests/modules/inference/test_models.py`:
    - her ret kuralına bir kırmızı örnek (rol → standby, takma ad / yedek → standby, emekli müşteri modelinde
      `replacement` yok / açık değil / tür farklı, `retired_on` yok, bilinmeyen `state`, pay yalnızca açıktan,
      standby port çakışması);
    - standby blok GPU dosyasına girmez;
    - `state` yazılmamış katalog aynı çıktıyı verir (üretilen dosya eşitliği testi; başlıktaki pay toplamı satırı
      dahil);
    - standby'ın müşteri modeli `customer_names` ve `deployments`'ta yok.
  - `tests/contracts/inference/test_model_catalog.py`: `inactive_model`, `known_names`, `legacy_names` (emekli adın
    `bp-` biçimi), `gpu_share_total` (vllm kataloğunda bugünkü değer 0,92; standby payı sayılmaz).
  - Kullanım etiketi testi (`tests/modules/platform/test_usage_domain.py`): emekli ad "diğer" değil kendi adı.
- Belge: modül içi açıklamalar. Belge değişikliği adım 2'de.
- Kabul: hedefli `pytest tests/modules/inference tests/contracts/inference tests/modules/platform tests/test_architecture.py tests/test_modules.py tests/test_embedding_dimensions.py tests/core/test_hisar_guard.py tests/portal_api/api/test_ops_api.py`, pyright tabanı aynı.

**Adım 2 — GPU betikleri, make, güncelleme betiği, işletim belgeleri (devops).**
- Dosyalar:
  - `infra/gpu/model_states.py` (yeni, stdlib): `served(raw)` açık, `on_disk(raw)` açık + beklemede; `ports` komutu;
  - kullanıcılar: `infra/gpu/fetch-models.sh` (`on_disk`), `infra/gpu/smoke.py` (`served`),
    `infra/host/docker-firewall.sh` (`on_disk`), `infra/observability/prometheus/gpu_targets.py` (`served`),
    `infra/host/preflight.sh` (port döngüsü `served`, yeni sürümün dosyası borudan; listeye `state` satırı),
    `infra/Makefile` (`GPU_PORTS` `served`; `gpu-up` `--remove-orphans`);
  - izleme tetiği: `infra/host/update.sh` (`PLAN_MODELS` doluysa `make models-sync` ile birlikte `make gpu-targets`),
    `infra/host/affected.py` (`infra/gpu/model_states.py` → `MODELS`, `IGNORED` denetiminden önce; açıklama satırı);
  - `infra/models.toml`: yalnızca başlık açıklaması (durumlar, aç / kapa / ekle / emekli akışı, sıra), blok değişmez;
  - belgeler: `docs/05-litellm-gateway.md` (akış), `docs/08-dagitim.md` (model değişikliği paragrafı; güncellemede
    hedef yenilemesi), `docs/15-gpu-kurulum.md` (Değişiklik akışı → Yaşam döngüsü: ekle = blok + `gpu-fetch`; aç =
    pay + (imaj / build varsa) `gpu-pull` → `gpu-up` → `gpu-ps` ölçümü → `gpu-smoke`, ölçüm farkında kısa plan; kapa =
    önce uygulama, sonra `gpu-up`; emekli), `docs/16-uretim-gecisi.md:91` (teslim notu d; açılan model için docs/15 ›
    Yaşam döngüsü › Aç).
- Test:
  - `backend/tests/test_gpu_targets.py` ve `backend/tests/test_docker_firewall.py`: standby / retired bloklu deneme
    kataloğu; hedef ve port listesi beklenen küme;
  - yeni `backend/tests/test_gpu_model_states.py`: `served` / `on_disk`, varsayılan `active`, `ports` komutu (dosya ve
    `-` girdisi);
  - `backend/tests/test_update_plan.py`:
    - `update.sh` metin testi (mevcut `test_update_script_*` deseni): `PLAN_MODELS` dalı `make gpu-targets`'ı
      koşar, `make models-sync` ile aynı koşulda;
    - `plan(["infra/gpu/model_states.py"])` → `models` doğru, `full` yanlış; `plan(["infra/gpu/fetch-models.sh"])`
      hâlâ boş (yok sayılır);
    - mevcut testler (`test_model_catalog_syncs_models_and_team_rate_change_syncs_limits`,
      `test_documents_and_tests_need_no_service`) yeşil;
  - `bash -n infra/host/preflight.sh`; GPU compose `docker compose config -q`.

  Test dizini test-engineer'ın; testi değişikliği yapan devops yazar, test-engineer danışılan.
- Kabul: hedefli pytest bu dört dosya; ruff `../infra`.

**Adım 3 — Hata karşılıkları (frontend-engineer; K3).**
- Dosya: `frontend/src/lib/errors-agent-api.ts`: `model_retired`, `model_disabled` Türkçe mesajları (nokta ile biten
  cümle; ne yapılacağını söyler).
- Test: `npx vitest run src/lib/errors.test.ts`, `npx tsc -b --noEmit`.

**Adım 4 — Sohbet ucu (agent-engineer; dış yüz public-api-engineer onayı; K3). Ön koşul: adım 0 UYGUN.**
- Dosyalar: `backend/modules/harness/services/chat_service.py`, `backend/apps/agent_service/dependencies.py:265`
  (`get_chat_service`: `catalog(...).inactive_model`), docs/03 hata tablosuna iki satır (`model_retired` 410,
  `model_disabled` 503).
- Test (§9 birim + API):
  - `tests/modules/harness/test_chat_service.py` (birim, `inactive_of` sahte işlevle):
    - müşteri modelinin emekli adı → 410 ve ayrıntıda yerine geçen ad, geçit çağrılmaz;
    - beklemedeki müşteri modeli → 503 `model_disabled`, geçit çağrılmaz;
    - `customer = false` kapalı ad, `customer = false` emekli ad ve bilinmeyen ad bugünkü yoldan geçide gider;
    - akışlı istekte de aynı karar.
  - `tests/agent_service/api/test_chat_api.py` (dış uç sözleşmesi; agent-engineer yazar, public-api-engineer
    onaylar; mevcut `FakeLiteLLM` / `client` deseni, standby ve emekli bloklu deneme kataloğu):
    - emekli müşteri adı → 410, gövdede `error.code == "model_retired"`, `details[0].issue` = yerine geçen ad,
      `request_id` var (`test_error_body_shape` biçimi);
    - beklemedeki müşteri adı → 503, `error.code == "model_disabled"`;
    - ikisi de `stream` true ve false (parametreli);
    - ikisinde de geçide model çağrısı yok: `litellm.calls` içinde `/v1/chat/completions` yok (anahtar doğrulaması
      `/key/info` kararın önünde koşuyorsa o çağrı kalır; beklenen liste testte açıkça yazılır);
    - `customer = false` emekli ad bugünkü yoldan geçide gider (`/v1/chat/completions` çağrısı var).
    Deneme kataloğunun bağlanma yolu (`get_agent_settings` / `catalog` önbelleği) uygulama kararıdır (ADR-102
    madde 2 A); ayar `.env`'e yaslanmaz.
  - `tests/test_error_codes.py` ve ön yüz `errors.test.ts` yeşil.
- İleti satırı: `public-api-engineer onayı`.

**Adım 5 — Dış sözleşme duyurusu (public-api-engineer; K3). Ön koşul: adım 0 UYGUN.**
- Dosya: `docs/03-api-sozlesmesi.md`:
  - `### Dış sözleşme değişiklikleri` tablosuna satır: `chat_model_not_allowed` 403 (müşteri modelinin emekli /
    kapalı adı) → `model_retired` 410 / `model_disabled` 503; uç `/v1/chat/completions` düz model; geçiş "yanıt
    hemen";
  - agent-service bölümüne düz model adı paragrafı: durumlar; iç modeller (`customer = false`) değişmez;
    `/v1/completions` ve `/v1/embeddings` geçidin 401'i; `/v1/models` yalnızca açık modeller; model adı kuralı
    ADR-099 ekine başvuru.
- Test: belge testleri (`test_error_codes.py`, `errors.test.ts`).

**Adım 6 — Konsol ucu (platform-engineer).**
- Dosyalar: `backend/apps/ops_api/api/ops.py` (ince router: `OpsModelsOut.of(catalog)`),
  `backend/apps/ops_api/api/schemas.py` (`OpsModelOut`, `OpsModelsOut`; `state: ModelState`; rol / takma ad ters
  çevirmesi `OpsModelsOut.of` içinde; `share_total` = `catalog.gpu_share_total`), gerekirse
  `backend/apps/ops_api/dependencies.py`, docs/03 operatör konsolu bölümü.
- Bağlı dosyalar: `frontend/src/lib/ops-openapi.json`, `frontend/src/lib/ops-api-types.gen.ts` (`npm run gen:api`;
  commit'ten hemen önce güncel HEAD'den). Yeni şema; ön yüz tüketicisi henüz yok.
- Test (§13 Uç nokta): `tests/portal_api/api/test_ops_api.py`:
  - mutlu yol: **vllm kataloğuyla** (`catalog(INFRA_DIR / "models.toml", "vllm")`; teslim notu c — mevcut ollama
    kataloğunda `gpu_share` yok) hepsi `active`, pay toplamı 0,92; standby / emekli bloklu deneme kataloğuyla durum,
    `replacement`, `retired_on`, beklemedeki payın toplama girmediği;
  - yetkisiz: operatör değil → 403, catalog-editor → 403.

  Geçersiz girdi ve çapraz kiracı bu uçta yok (parametresiz, kiracısız okuma); test açıklamasında gerekçesi yazılır.
  `tests/test_openapi_contract.py`.
- Kabul: ön yüzde `npx tsc -b --noEmit`, `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.

**Adım 7 — Konsol sayfası (frontend-engineer).**
- Dosyalar:
  - `frontend/src/routes/ops/models.tsx`, `frontend/src/features/ops/components/models-panel.tsx`;
  - `frontend/src/features/ops/api.ts` (sorgu anahtarı), `frontend/src/features/ops/hooks.ts`;
  - `frontend/src/app/navigation.ts` ("Modeller"), `locales/en`, `routeTree.gen.ts` (`npx vite build`);
- Test: `models-panel` için `renderRoute` dört durum testi; durum rozeti üç değer; emekli satırda yerine geçen ad.
  `npx vitest run src/features/ops src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts`.
- Görsel doğrulama: tarayıcıda ekran görüntüsü (`docs/design-dna.md`).

Aynı dosya iki adımda: docs/03 adım 4, 5 ve 6'da değişiyor; adımlar sıralı, aynı anda iki ajana verilmez. Göç yok.

### Test planı (§9) özeti

- Birim: katalog kuralları ve pay toplamı (1), durum yardımcısı ve güncelleme planı (2), `ChatService` kararı (4).
- Sözleşme: inference `ModelCatalog` sağlayıcı tarafı (1); kullanıcı tarafı `ChatService` (`inactive_of` sahte
  işlevle, iç mock yok) (4).
- API: dış uç `test_chat_api.py` 410 / 503, akışlı ve akışsız, geçit çağrılmaz (4); ops `GET /models` (6); OpenAPI
  anlık görüntüsü (6).
- Ön yüz: hata eşlemesi (3), konsol sayfası dört durum (7).
- Tam takım yalnızca teslim kapısından önce bir kez. E2E yok (TL istemedikçe). Model kalitesi ölçümü yok; davranış
  model bağımsız.
- Sunucu doğrulaması (TL, iş sonu):
  - bugünkü katalogla `make models` farksız;
  - GPU'da ilk `make gpu-up`: bugünkü modellerin servisleri yeniden kurulmaz; **dosyada olmayan eski konteyner (Q4
    denemesinden kalan koruma modeli) varsa `--remove-orphans` onu durdurup kaldırır** — öncesi ve sonrası
    `docker compose -p hisar-gpu ps -a` listesi TL'ye birlikte sunulur (Sayfa 1 › Riskler ile aynı);
  - uygulama sunucusunda bir sonraki model kataloğu güncellemesinde `update.sh` çıktısında `gpu-targets` satırı ve
    Prometheus'ta hedef sayısı.

### Anayasa / ADR etkisi (taslak; adım 0'da dosyalara yazılır; yürürlük TL onaylı commit ve anayasa değişikliği incelemesi, §10)

- **ADR-026 eki (MY, 2026-12-05) — model yaşam döngüsü:**
  1. Her model `state` taşır: `active` | `standby` | `retired`; yazılmazsa `active`.
  2. Çalışan her şey yalnızca açık modellerden üretilir: GPU servisi, geçit kaydı, takım izni, fiyat, izleme hedefi ve
     pay toplamı (≤ 0,92; tek hesap `gpu_share_total`).
  3. Rol, takma ad ve yedek yalnızca açık modeli gösterir.
  4. Beklemedeki model tam tanımlıdır, ağırlığı diskte kalır, portu ayrılmıştır; açmak tek satırdır.
  5. Emekli model `retired_on` ve (müşteri modelinde) açık, aynı türde `replacement` taşır. Adı kullanım geçmişinde
     kendi adıyla kalır, fiyat geçmişi tabloda kalır.
  6. Sıra: ekleme = blok (`standby`) + ağırlık indirme; açarken önce GPU (imaj, açılış, bellek ölçümü, duman testi),
     sonra uygulama; kapatırken önce uygulama, sonra GPU. `make gpu-up` dosyadan çıkan servisi kaldırır; güncelleme
     betiği model kataloğu değişince izleme hedeflerini yeniden üretir.
  7. Süreç: ekleme, açma, kapatma ve emeklilik — her durum değişikliği — kısa plan, denetmen tasarım kapısı ve TL
     onaylı commit'le yapılır; kapı muafiyeti yoktur (TL kararı K1, 2026-12-05, "Evet, her seferinde plan").

  Reddedilenler:
  - durum Postgres'te (uzaktan GPU yönetimi);
  - Compose profili (iki kaynak);
  - örtük rol düşürme;
  - ayrı `maintenance` durumu (TL K2: "Aynı olsun");
  - durum değişikliği için kapı muafiyeti (TL K1: "Evet, her seferinde plan");
  - izleme hedefini elle yenileme (unutulan adımı alarm yakalamaz).

  Geri dönüş koşulu: GPU sunucusu ikinci karta ya da ikinci sunucuya çıkarsa (pay modeli tek kart varsayar) ya da
  durumun uzaktan, konsoldan yazılması gerekirse ek yeniden değerlendirilir (anayasa değişikliği). Geri alma: `state`
  satırları silinirse katalog bugünkü davranışa döner (yazılmayan `active`); beklemedeki / emekli bloklar ancak o
  zaman silinmelidir.
- **ADR-099 eki (MY) — model kataloğu adları:**
  - Madde 4'ün istekte bir sürüm eşanlamlı kuralı model adlarına uygulanmaz: eski ad başka modeli gösteremez (§7.5).
  - Modelden çıkış emeklilikle olur: docs/03 `### Dış sözleşme değişiklikleri` duyurusu, tarihte `model_retired`
    410 ve yerine geçen ad `details[0].issue`'da. Beklemedeki müşteri modeli `model_disabled` 503 döner (ADR-095
    madde 1: kurulumda kapalı). Müşteri modeli olmayan (`customer = false`) model kapalı ya da emekli olsa da
    geçidin bugünkü yanıtını alır.
  - Geçidin doğrudan uçları geçidin kendi yanıtını verir.
  - Bu ek Q4 planındaki ADR-099 eki taslağının yerine geçer. Q4 sürüm 3 kendi taslağını düşürür ve bu eke başvurur.

  Gerekçe: model adı bir yeteneği ve fiyatı adlandırır; eski adın bir sürüm boyunca başka modeli göstermesi
  müşteriye haber vermeden farklı kalite ve fiyat vermek olur, adın tek kaynağı da `models.toml`'dur (§7.5). Eski adın
  eski modeli göstermeye devam etmesi ise GPU'da çalışmayan model için mümkün değildir (pay sınırı). Açık hata ve
  duyuru, müşterinin geçişi kendi zamanında yapmasını sağlar.

  Reddedilenler:
  - LiteLLM `model_group_alias` ile eski adı yeni modele yönlendirmek (Q4'te TL reddi; ad `models.toml` dışına
    yazılır);
  - bir sürüm boyunca eski modeli çalışır tutmak (tek kartta pay sınırı);
  - bugünkü `chat_model_not_allowed` 403 (yanıltıcı: anahtarın izni var, model yok);
  - emekli ad için 404 (yerine geçen ad verilemez, ad hiç yokmuş gibi görünür);
  - beklemedeki model için `model_unavailable` 503 (ADR-095: `_unavailable` = 502, istemci yeniden dener).

  Geri dönüş koşulu: geçidin kendisi emekli ya da kapalı ada takım izni denetiminden önce açık hata üretebilir hâle
  gelirse (ör. kimlik doğrulamadan önce çalışan kanca ya da dağıtım tarihine göre ret) agent-service denetimi
  kaldırılır ve geçidin yanıtına geçilir; TL eski adla yönlendirmeyi isterse ek düşer ve ADR-099 madde 4 model
  adlarına da uygulanır (ikisi de anayasa değişikliği).
- **ANAYASA §13 › Uç nokta:** "istekte eski değer bir sürüm eşanlamlı kabul edilir" cümlesine "(model kataloğu
  adları hariç; ADR-099 eki)" eklenir. Muafiyettir; adım 0'daki anayasa değişikliği incelemesinden geçmeden yürürlüğe
  girmez.
- §7.5, §8 yığın tablosu, §10 (muaf listesi dahil) ve sahiplik değişmez.

### Doğrulama

- Backend (`backend-gates`): `uv run --frozen ruff check .`, `ruff check --config pyproject.toml ../evals ../infra`,
  adım başı hedefli pytest (adımlarda), teslimden önce tam `uv run --frozen pytest -q`.
- Ön yüz (`frontend-gates`): `npm run gen:types` + `git diff --exit-code` (iki `*.gen.ts`), `npx tsc -b --noEmit`,
  `npm run lint`, `npx prettier --check src e2e`, `npx vitest run`.
- Altyapı: `docker compose --env-file .env.gpu.example -f compose.gpu.yml -f compose.gpu.models.yml config -q`;
  `bash -n` (`update.sh`, `preflight.sh`).
- Kapı kaydı: `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış kodu okunur.
- Görsel: konsol Modeller sayfası ekran görüntüsü.
- İnceleme hat sonunda (`reviewer`). Dış yüz onayı commit başına (adım 4, 5). Adım 0 anayasa değişikliği incelemesi
  adım 4'ten önce. Teslim kapısı `auditor`, push'tan önce.

### Q4 bu yapıya nasıl oturur (MY kapsamı dışında, tek paragraf)

MY main'e girdikten sonra Q4 sürüm 3 `claude/q4`'ü bu yapının üstüne günceller:
- `qwen3.8-27b` ve `qwen3guard-8b` blokları silinmez, `state = "standby"` olur; `guard` rol satırı kaldırılır;
- `qwen4-35b-a3b` bloğu `active` (pay 0,71) olur; açık pay toplamı 0,71 + 0,04 + 0,03 + 0,03 + 0,11 = 0,92;
- ağırlıklar diskte kalır, Qwen 3.8'in kullanım ve fiyat geçmişi kendi adıyla görünür;
- deneme reddedilirse geri dönüş iki satır durum ve rol değişikliğidir (kısa plan + denetmen, K1);
- kabul edilirse `qwen3.8-27b` ayrı bir adımla duyurulup `retired` olur (`replacement = "qwen4-35b-a3b"`); müşteri
  eski adla `model_retired` ve yeni adı alır;
- Q4'ün ADR-099 eki taslağı bu planınkiyle değişir; Q4'teki üç test dosyası değişikliği aynen kalır.

### İzleme

| TL isteği | Madde |
|---|---|
| "yeni modeller eklememiz çok esnek olmalı … 6-7 yeni model" | Durum tablosu; "Ekle" akışı (standby blok + `gpu-fetch`); pay yalnızca açıktan (kural 5, `gpu_share_total`) |
| "çok basit şekilde aç, kapa" | Tek `state` satırı; veri akışı "Aç" (`gpu-pull` → `gpu-up` → `gpu-ps` → `gpu-smoke`) ve "Kapa"; adım 2 (`gpu-up --remove-orphans`, `update.sh` → `gpu-targets`); süreç K1 (her seferinde kısa plan) |
| "ekle" | Veri akışı "Ekle"; adım 2 `fetch-models.sh` beklemedekini de indirir |
| "pasife al, bakıma al" | `standby`; K2 "Aynı olsun"; adım 4 `model_disabled` |
| "Emekli de edeceğimiz modeller olacak" | `retired` (kural 4), adım 4 `model_retired`, adım 5 duyuru, adım 0 ADR-099 eki, kullanım geçmişinde ad (adım 1) |
| "yönetilmesi lazım" | Adım 6–7 konsol Modeller sayfası (salt okunur); docs/15 yaşam döngüsü bölümü; izleme hedefinin kendiliğinden yenilenmesi (kabul 7) |
| TL kararı "Önce yaşam döngüsü, sonra Q4 (Önerilen)" | "Q4 bu yapıya nasıl oturur" paragrafı; ADR-099 eki Q4 taslağının yerine |

### Şart → madde (sürüm 1 kaydı)

Kayıt: `docs/denetim/2026-12-05-my-tasarim.md` (sürüm 1 @ ff7c4201, ŞARTLI UYGUN).

| Şart / not | Karşılayan madde (sürüm 2) |
|---|---|
| Bulgu 1 — `model_unavailable` → `model_disabled` 503 (ADR-095 madde 1) | Sayfa 1 › Sürüm 1'den farkı 1, Ek parçalar, K3 satırı, kabul 3; Hazır çözüm notu "Kapalı modelin hata kodu adı"; Tasarım › Sohbet ucu; etki haritası dış yüzey satırı; adım 3, 4, 5; ADR-099 eki taslağı (madde ve reddedilenler) |
| Bulgu 2 — Prometheus hedefleri | Bugün (izleme hedefi tetikleri); Hazır çözüm notu "İzleme hedefinin yenilenmesi"; etki haritası `update.sh`, `affected.py` satırları (sürüm 1'deki "değişmez" kaldırıldı); veri akışı Aç / Kapa (`gpu-targets`); `model_states.py` tetik notu (`affected.py` → `MODELS`); adım 2 dosyaları ve `test_update_plan.py`; kabul 1 ve 7; Sayfa 1 › Sürüm 1'den farkı 2 |
| Bulgu 3 — ADR / anayasa ekleri adım değil | Adım 0 (sayfa 1 tablosu ve Adımlar); sıra notu (adım 4'ten önce); adım 4 / 5 ön koşulu; iki eke geri dönüş koşulu; ADR-099 ekine gerekçe ve reddedilenler; §13 cümlesi muafiyet notu |
| Bulgu 4 — dış uç sözleşme testi | Adım 4 › `tests/agent_service/api/test_chat_api.py` (410 + `details[0].issue`, 503, `stream` true / false, geçit çağrılmaz; agent-engineer yazar, public-api-engineer onaylar); Test planı › API |
| Bulgu 5 — `customer = false` emekli ad | Tasarım › Sohbet ucu tek cümle kuralı; kabul 3; adım 4 birim ve dış uç test listeleri; ADR-099 eki; Sayfa 1 › Sürüm 1'den farkı 4 |
| Bulgu 6 — Ekle / Aç akışı | Sayfa 1 tablosu; veri akışı (Ekle = blok + `gpu-fetch`; Aç = pay + `gpu-pull` → `gpu-up` → `gpu-ps` → `gpu-smoke`, ölçüm farkında kısa plan); adım 2 docs/15; ADR-026 eki madde 6; Sayfa 1 › Sürüm 1'den farkı 5 |
| Teslim notu adayı a — pay toplamı tek işlev | Hazır çözüm notu "Pay toplamının hesabı"; sözleşme taslağı `gpu_share_total`; etki haritası (ekleme, `_total_share` silinir); adım 1 dosyaları ve testi; adım 6 `share_total` |
| Teslim notu adayı b — ince router | Tasarım › Konsol; adım 6 dosyaları |
| Teslim notu adayı c — vllm kataloğuyla test | Bugün (ops testi ollama); adım 6 testi |
| Teslim notu adayı d — docs/16:91 | Bugün (belge tüketicisi); etki haritası Belgeler; adım 2 belgeleri |
| Teslim notu adayı e — `get_features` | Bugün (rol üzerinden okuyanlar); etki haritası "Rol üzerinden okuyanlar" satırı |
| Öneri — `model_states.py` değişince izleme yeniden kurulmaz | `affected.py` → `MODELS` (adım 2, test) |
| Öneri — orphan konteyner çelişkisi (:417 / :79) | Sayfa 1 › Riskler 3; Test planı › Sunucu doğrulaması (öncesi / sonrası liste TL'ye) |
| Ek ölçüm (sürüm 2, planner) — `preflight.sh` ham port okuyucusu | Bugün; etki haritası; adım 2 |

### Sürüm geçmişi

- Sürüm 1 (2026-12-05): ilk sürüm. Aynı sürümde TL kararları işlendi (kapsam "Tam", K1 "Evet, her seferinde plan", K2 "Aynı olsun", K3 iki kod): adım 8 (`tl_approval.py` muafiyeti), ANAYASA §10 muaf listesi değişikliği ve ADR-026 ekindeki muafiyet cümlesi çıkarıldı; sayfa 1 sadeleştirildi.
- Sürüm 2 (2026-12-05): denetmen kaydı `docs/denetim/2026-12-05-my-tasarim.md` (sürüm 1 @ ff7c4201, ŞARTLI UYGUN) ve yönetici kararları işlendi. Dış hata kodu `model_unavailable` → `model_disabled` 503 (ADR-095 madde 1); `update.sh` `PLAN_MODELS` → `make gpu-targets` ve `affected.py` `model_states.py` → `MODELS` (izleme hedefi, kabul 7); adım 0 (ADR-026 / ADR-099 ekleri, §13 cümlesi; geri dönüş koşulları, ADR-099 ekine gerekçe ve reddedilenler); adım 4'e `test_chat_api.py`; `customer = false` kapalı / emekli model bugünkü yoldan; Ekle / Aç akışı düzeltildi (`gpu-fetch`; `gpu-pull` → `gpu-up` → `gpu-ps` → `gpu-smoke`); teslim notu adayları a–e plana işlendi (`gpu_share_total`, ince router, vllm kataloğuyla test, docs/16:91, `get_features`); `preflight.sh` tüketicisi eklendi; orphan konteyner çelişkisi düzeltildi.
