# MY — Model yaşam döngüsü: ekle, aç, kapa (pasif / bakım), emekli et

**Durum: sürüm 1 (2026-12-05). TL kararları (2026-12-05, aynen): kapsam "Tam (Önerilen)"; K1 "Evet, her seferinde
plan" (kapı muafiyeti yok); K2 "Aynı olsun (Önerilen)"; K3 TL'nin "Tam" seçimiyle önerilen iki hata kodu. TL onaylı
commit ve denetmen tasarım kapısı bekleniyor.** Dal `claude/my` (main 1140dd2e'den). TL kararı (2026-12-05): "Önce
yaşam döngüsü, sonra Q4 (Önerilen)". Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (2026-12-05, aynen):** "bizim yeni modeller eklememiz çok esnek olmalı. Biz yarı oraya belki 6-7 yeni
model ekleyeceğiz. Bunun çok basit şekilde aç, kapa ekle, pasife al bakıma al vs, yönetilmesi lazım. Emekli de
edeceğimiz modeller olacak."

**Ne yapıyoruz (tek paragraf):** `infra/models.toml`'da her modelin bloğuna tek bir `state` satırı eklenir. Modeli
açmak, kapatmak ya da emekli etmek bu satırı değiştirmektir. Blok silinmez, ağırlık diskte kalır. Altı-yedi model
katalogda durur, GPU'ya sığanlar açık olur.

| İş | Ne yazılır | Sonuç |
|---|---|---|
| Ekle | yeni blok, `state = "standby"` | ağırlık indirilir, servis çalışmaz; ölçümden sonra açılır |
| Aç | `state = "active"` | GPU'da çalışır, müşteri ve asistanlar kullanabilir |
| Kapa / pasife al / bakıma al | `state = "standby"` | GPU'da durur, ağırlık diskte kalır, müşteri çağıramaz |
| Emekli et | `state = "retired"` + yerine geçen model + tarih | kalıcı kapanır; adı kullanım geçmişinde kalır |

Her açma / kapatma bugünkü gibi **kısa bir plan ve denetmen onayıyla** yapılır (TL kararı K1: kapı muafiyeti yok).

**Ek parçalar ve neden gerektiği:**
- **İki yeni hata kodu:** kapalı ya da emekli modeli çağıran müşteri bugün "anahtarınızın izni yok" diye yanıltıcı
  bir hata alıyor; artık "geçici olarak kapalı" (`model_unavailable` 503) ya da "emekli, yerine şunu kullanın"
  (`model_retired` 410) alacak.
- **Operatör konsolunda Modeller sayfası (salt okunur):** hangi modelin açık, kapalı ya da emekli olduğunu ve
  GPU'nun ne kadarının dolu olduğunu dosyayı açmadan görmek için.
- **Kurallar:** role bağlı bir model kapatılamaz, GPU'ya sığmayan model açılamaz; yanlış satır daha dağıtıma
  gitmeden hata verir.
- **Kullanım geçmişi:** bugün silinen modelin geçmişi "diğer" satırına karışıyor; artık kendi adıyla kalır.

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
| K3 | Kapalı / emekli adla istek | "Tam" ile: `model_retired` 410, `model_unavailable` 503 | bugünkü `chat_model_not_allowed` 403 |

**Kabul ölçütü:**
1. Bir model `standby` yapılınca: GPU servisi üretilmez, pay hesabına girmez, geçitten ve kurum izinlerinden düşer,
   kullanım geçmişinde adı kalır.
2. Role bağlı modeli kapatmak, açık olmayan modeli yerine geçen olarak yazmak ya da 0,92'yi aşan açık pay
   `make models` ve uygulama açılışında anlaşılır hatayla reddedilir.
3. `/v1/chat/completions`'a emekli ad gelince 410 `model_retired` (yerine geçen ad ayrıntıda), beklemedeki ad gelince
   503 `model_unavailable` döner; bilinmeyen ad bugünkü gibi geçide gider.
4. GPU'da `make gpu-up` kapatılan modelin konteynerini durdurur.
5. Konsol Modeller sayfası dört ekran durumunu (yükleniyor, hata, boş, dolu) ve üç model durumunu gösterir.
6. Bugünkü katalog değişmeden aynı GPU dosyasını üretir (`state` yoksa `active`), bugünkü testler yeşil.

**Adım → sahip:**

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Katalog durumu, kurallar, kullanım geçmişi adları | platform-engineer (devops danışılan) |
| 2 | GPU betikleri ve make hedefleri durumu okur; işletim belgeleri | devops |
| 3 | Yeni iki hatanın Türkçe karşılığı | frontend-engineer |
| 4 | Sohbet ucunda kapalı / emekli ad hatası | agent-engineer (public-api-engineer onayı) |
| 5 | Müşteriye duyuru ve model adı kuralı metni | public-api-engineer |
| 6 | Konsol Modeller ucu | platform-engineer |
| 7 | Konsol Modeller sayfası | frontend-engineer |

**Riskler:**
- Kapatma sırası ters olursa (önce GPU, sonra uygulama) geçit birkaç dakika ölü servise gider, müşteri 502 alır.
  Sıra belgeye yazılır: açarken önce GPU, kapatırken önce uygulama.
- Beklemedeki müşteri modelinin adını çağıran, 503 ile modelin varlığını öğrenir (kabul edilen risk).
- Bugün `make gpu-up` dosyadan çıkan servisi durdurmuyor: Q4'te silinen koruma modelinin konteyneri sunucuda hâlâ
  çalışıyor olabilir; sunucuda kontrol edilmeli.

## Teknik ek

### Bugün (ölçüldü, main 1140dd2e)

- `infra/models.toml`: önek `hisar`, `previous_prefixes = ["bp"]`, vllm'de 6 model (paylar 0,56 / 0,04 / 0,03 / 0,15 /
  0,03 / 0,11 = 0,92), 8 rol, `judge` takma adı; ollama'da 2 model. Durum alanı yok.
- Ayrıştırma `backend/modules/inference/domain/catalog.py::parse` (167 satır): her blok `Model` olur ve hepsi
  `ModelCatalog.models`'a girer. `_check_roles`: zorunlu roller `REQUIRED_ROLES = (strong, medium, judge, embedding)`,
  kurum rolleri `customer = true`. Sağlayıcı kuralları `domain/providers.py`: `Vllm.validate` port tekliği, `build` →
  `image`, pay toplamı `> GPU_SHARE_MAX (0.92)` ret; `Ollama.validate` ses modeli yok, `ollama` adı zorunlu.
  `reject_external` ham tablonun her bloğunu dış sağlayıcı alanı için tarar.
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
- Kullanım etiketi `backend/modules/platform/contract/usage.py::model_labeler`: güncel adda olmayan ad →
  rol / eski önek eşlemesi, yoksa `OTHER_MODEL` ("diğer"). Silinen modelin geçmişi bugün "diğer"e karışıyor.
- Uzlaştırıcı `services/reconciler.py` (portal-api, 5 dk) ve `make models-sync`: geçit listesi = katalog; katalog dışı
  `hisar-` kimlikli kayıt `removed_stale` (INFO) olarak silinir; `sync_models` kurum takımı iznini `customer_names()`'e
  çeker (`modules/platform/adapters/litellm_admin.py:76`).
- Ham `[vllm.models]`'ı doğrudan okuyan altyapı betikleri (ölçüldü: `git grep -n '\["models"\]' -- infra`):
  - `infra/Makefile:437` `GPU_PORTS` (tünel);
  - `infra/gpu/fetch-models.sh:26` (ağırlık indirme);
  - `infra/gpu/smoke.py:26` (duman testi);
  - `infra/host/docker-firewall.sh:72` (GPU portları);
  - `infra/observability/prometheus/gpu_targets.py:32` (izleme hedefi; düşen hedef `ServiceDown` alarmı).
- `infra/litellm/hisar_guard.py::guard_model` ham `roles.guard`'ı okur (ayrıştırmadan geçmez).
- `make gpu-up` = `$(GPU_COMPOSE) up -d` (`compose.gpu.yml` + `compose.gpu.models.yml`, tek proje `hisar-gpu`);
  `--remove-orphans` yok. Dosyadan çıkan servisin konteyneri çalışmaya devam eder (Compose yalnızca uyarır).
  `gpu-models-up` yalnızca model dosyasıyla çalışır; orada `--remove-orphans` izleme konteynerlerini de kaldırırdı.
- `update.sh:161,200`: `infra/models.toml` değişince LiteLLM yeniden başlar ve `make models-sync` koşar
  (`infra/host/affected.py:28` `MODELS`).
- Sohbet ucu: `backend/modules/harness/services/chat_service.py::ChatService._passthrough`. Düz model adı müşterinin
  anahtarıyla geçide gider. `context_of` (`agent_service/dependencies.py:265`) bilinmeyen adda `None` döner.
  Geçidin 401 / 403'ü `hisar_core/gateway_errors.py::raise_for_status` ile `chat_model_not_allowed` 403 olur.
  `/v1/completions`, `/v1/embeddings` ve `/v1/models` Traefik'te doğrudan LiteLLM'e gider
  (`infra/traefik/dynamic.yml` `litellm-public`).
- Asistan tanımı rol saklar (`AvailableModel.role`, docs/02 `definition.model`). Saklanan model adı yalnızca:
  - `model_prices.model` (fiyat geçmişi, yalnızca eklenir);
  - `model_reconcile_log.model`;
  - LiteLLM harcama kayıtları.
- Konsol: `GET /ops/prices` yalnızca açık müşteri modellerini listeler (`priced_models`); model listesi sayfası yok.
  Ön yüz `frontend/src/features/ops/components/prices-panel.tsx` `enumMap(modelKindValues)`, gezinme
  `frontend/src/app/navigation.ts:173`.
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
| Emekli adla çağrıda açık hata | (a) LiteLLM `router_settings.model_group_alias` (v1.103.4 `router.py:757`, `RouterModelGroupAliasItem`); (b) LiteLLM `model_info.deprecation_date` + `GET /model/deprecations` (`proxy/proxy_server.py:15593`, `proxy/common_utils/model_deprecation.py`); (c) LiteLLM özel kancası (`async_pre_call_hook`, `hisar_guard` emsali); (d) agent-service düz model yolunda katalog denetimi | (d). (a) eski adı başka modele yönlendirir; TL Q4'te reddetti, ayrıca adı `models.toml` dışına yazar (§7.5). (b) yalnızca **hâlâ kayıtlı** dağıtımların tarihini listeler, çağrıyı engellemez; uç dışarı açık değil (Traefik `litellm-public` listesinde yok). (c) etkisiz: anahtar doğrulaması (`user_api_key_auth`, FastAPI bağımlılığı) takım izni olmayan modeli kancadan önce 401 ile keser (`proxy/auth/auth_checks.py:4314`); emekli ad takım izninde değil. (d) sohbet ucu bizim kodumuz; `context_of` ile aynı desen (katalog işlevi enjekte). Kaynak, depo dışında: `ghcr.io/berriai/litellm:v1.103.4` imajından çıkarılan paket (oturumun geçici dizini). |
| Pay toplamı, port tekliği | Bugünkü `Vllm.validate` | Aynı kural; pay yalnızca açıktan, port ve `build`/`image` açık + beklemedekinden. Beklemedeki modelin açılışı port çakışmasıyla kırılmasın. |
| Ham tabloyu okuyan GPU betikleri için durum süzgeci | (a) her betiğe satır içi `state` denetimi (5 kopya); (b) `parse` içe aktarmak; (c) tek stdlib yardımcısı | (c) `infra/gpu/model_states.py` (yalnızca `tomllib`). GPU sunucusunda backend yok, (b) olmaz; (a) ikinci kopya yasağı (§6 madde 0). `infra/gpu` GPU paketinde (`GPU_BUNDLE_FILES`). İki kullanıcıdan fazlası var. |
| Kullanım geçmişinde ad | `model_labeler` (platform sözleşmesi), `legacy_names` | Kendi kodumuz yeterli: güncel ad kümesine beklemedeki ve emekli adlar eklenir. Göç yok. |
| Konsolda liste | `OutModel.of`, mevcut ops deseni (`/ops/prices`); ön yüz TanStack Table, `enumMap`, `StatusTone`, `renderRoute` | Mevcut desen. Yeni bağımlılık yok. |
| Durdurulan servisi kaldırmak | Compose `up --remove-orphans` | Compose'un kendi bayrağı, yalnızca tam set (`gpu-up`) ile. `gpu-models-up`'ta izleme servislerini de kaldırırdı, orada kullanılmaz. |

Yeni bağımlılık yok (backend `pyproject.toml`, frontend `package.json` değişmez).

### Yama şüphesi (§1.1)

- **Sohbet ucundaki ad denetimi yama değildir.** Geçidin kendi yeteneği emekli ada açık hata üretemiyor (yukarıdaki
  satır, kaynakla). Denetim katalog sözleşmesinin yeni işlevini kullanır; `context_of` ile aynı enjeksiyon deseni.
  Geçidin yanıtını sonradan yeniden yorumlamaz, istek geçide gitmeden karar verir.
- **`--remove-orphans` yama değildir:** Compose'un dosyadan çıkan servisi kaldırma mekanizmasıdır.
- **Rol yalnızca açık modele bağlanır.** "Rol beklemedeki modeli gösterirse rolü yok say" gibi örtük bir kural yazılmaz.
  `hisar_guard.py` ham rolü okuduğu için örtük kural ikinci bir doğruluk kaynağı olurdu. İsteğe bağlı rolü (ör.
  `guard`) kapatmak iki satırdır: rol satırı silinir, model `standby` yapılır.

### Etki haritası (§10, ADR-101, ADR-102 madde 4)

Arama komutları (depo kökünden):
- `git grep -n "\.models\.values()\|\.models\.items()\|\.models\[" -- backend`
- `git grep -n "legacy_names\|usage_model_label\|model_labeler" -- backend`
- `git grep -n "\.validate(\|class Provider" -- backend/modules/inference backend/tests`
- `git grep -n '\["models"\]\|models.toml' -- infra ':!infra/.env*'` (`.env` taranmaz)
- `git grep -n "ChatService(" -- backend`
- `git grep -n "chat_model_not_allowed" -- backend frontend/src docs/03-api-sozlesmesi.md`
- `git grep -n "make models\|models-sync\|gpu-up" -- docs ':!docs/planlar' ':!docs/denetim' ':!docs/adr'`

| Ad / yüzey | Değişiklik | Tüketici | Sahip / adım |
|---|---|---|---|
| `Model` (contract) | ekleme: `state: ModelState = ACTIVE`, `replacement: str \| None = None`, `retired_on: date \| None = None` (sonda, varsayılanlı) | Konumsal kurulum yapan testler bozulmaz (alanlar sonda) | platform-engineer, 1 |
| `ModelState` (contract, `StrEnum`) | ekleme | Konsol şeması (6), ön yüz (7) | 1, 6, 7 |
| `ModelCatalog.models` | anlamı daralır, değeri değişmez: **yalnızca açık modeller** (bugün hepsi açık) | Yukarıdaki 10 kullanım; "çalışan model" anlamında okuyorlar, kod değişmez | değişmez, çünkü bugünkü katalogda değer aynı ve her tüketici çalışan modeli istiyor (1'de testle sabitlenir) |
| `ModelCatalog.inactive`, `inactive_model(name)`, `known_names()` | ekleme | `usage_model_label` (1), `ChatService` bağlaması (4), konsol (6) | 1, 4, 6 |
| `ModelCatalog.legacy_names` | davranış: beklemedeki / emekli adların eski önekli biçimi de güncel adına eşlenir | `apps/shared/wiring/catalog.py::usage_model_label` (aynı sahip) | platform-engineer, 1 |
| `usage_model_label` | davranış: beklemedeki / emekli ad "diğer" yerine kendi adıyla | portal `wiring/views.py:64`, ops `dependencies.py:264` (bağlama, kod değişmez); test `tests/modules/platform` kullanım etiketi testleri | 1 |
| `parse` / `_check_roles` | davranış: yeni ret kuralları (rol → açık olmayan model, `replacement` kuralları, bilinmeyen `state`) | `toml_catalog.load` (açılış), `gpu_compose`, testler `tests/modules/inference/test_models.py`, `tests/contracts/inference/test_model_catalog.py` | 1 |
| `Provider.validate` (inference domain içi) | imza: açık ve beklemedeki modeller ayrı verilir (pay açıktan, port / ad açık + beklemedekinden) | yalnızca `domain/catalog.py` ve `test_models.py` (hafif yol) | 1 |
| `render_gpu_compose` | davranış: yalnızca açık modeller (bugünkü katalogda çıktı aynı) | `infra/compose.gpu.models.yml` (üretilen, bugün değişmez), `test_generated_files_match_models_toml` | 1 |
| Ham `[vllm.models]` okuyucuları | davranış: durum süzgeci (`infra/gpu/model_states.py`) — `GPU_PORTS`, smoke, `gpu_targets` yalnızca açık; `fetch-models.sh`, `docker-firewall.sh` emekli hariç (beklemedeki model açılınca yeniden indirme ve güvenlik duvarı turu gerekmesin) | `backend/tests/test_gpu_targets.py`, `backend/tests/test_docker_firewall.py` (test-engineer'ın dizini; testi değişikliği yapan devops yazar, test-engineer danışılan) | devops, 2 |
| `make gpu-up` | davranış: `--remove-orphans` | GPU sunucusu işletimi; docs/15, docs/08 | devops, 2 |
| `infra/litellm/hisar_guard.py::guard_model` | değişmez, çünkü rol yalnızca açık modele bağlanabilir (`make models` ve uygulama açılışı reddeder); ham rol her zaman açık modeli gösterir | — | — |
| `infra/host/update.sh`, `infra/host/affected.py` | değişmez, çünkü `models.toml` değişince zaten LiteLLM yeniden başlıyor ve `models-sync` koşuyor | — | — |
| `apps/litellm_admin/main.py::build_rules`, `PricingService`, `ModelReconciler`, `LiteLLMAdmin.sync_models` | değişmez, çünkü `models` / `customer_names` açık modeller. Beklemedeki model geçitten `removed_stale` ile silinir, takım izninden düşer; fiyat geçmişi tabloda kalır, yeniden açılınca son fiyat geçerli | — | — |
| voice `omni_*`, `engines.py`, `has("stt")` | değişmez, çünkü rol üzerinden okur | — | — |
| `ChatService.__init__` | ekleme: `inactive_of: Callable[[str], Model \| None] = lambda name: None` | `apps/agent_service/dependencies.py:265` (aynı sahip), `tests/modules/harness/test_chat_service.py` | agent-engineer, 4 |
| **Dış yüzey** `/v1/chat/completions` (düz model) | davranış: emekli ad 403 → 410 `model_retired`, beklemedeki ad 403 → 503 `model_unavailable` | docs/03 hata tablosu (4), `### Dış sözleşme değişiklikleri` (5), `frontend/src/lib/errors-agent-api.ts` (3) | 3, 4, 5 |
| `/v1/completions`, `/v1/embeddings`, `/v1/models` (LiteLLM doğrudan) | değişmez davranış: `/v1/models` yalnızca açık müşteri modellerini listeler (takım izni); diğer ikisi geçidin 401'i. Belge cümlesi | docs/03 agent-service bölümü | 5 |
| Ops API (iç yüzey) `GET /models` | ekleme | `frontend/src/lib/ops-openapi.json`, `ops-api-types.gen.ts` (bağlı dosya, 6), konsol sayfası (7) | 6, 7 |
| Saklanan veri | yok: göç yok; `model_prices`, `model_reconcile_log`, LiteLLM harcaması aynen | — | — |
| Belgeler | `infra/models.toml` başlık açıklaması, docs/05 (akış), docs/08 (model değişikliği), docs/15 (Değişiklik akışı → yaşam döngüsü), docs/03 (konsol ucu 6, hata 4, duyuru ve kural 5); docs/10 değişmez (konsol sayfa listesi yok, ölçüldü: `grep -n "Fiyatlar" docs/10-portal-tasarim.md` boş) | — | 2, 4, 5, 6, 7 |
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
   - pay toplamı (`GPU_SHARE_MAX`) yalnızca açık modellerden hesaplanır;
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

    def inactive_model(self, name: str) -> Model | None: ...   # dışarıya görünen ad → kapalı / emekli model
    def known_names(self) -> set[str]: ...                     # açık + kapalı + takma adlar (kullanım geçmişi)
```

`legacy_names` `known_names` üzerinden kurulur. `available_models` ve `customer_names` değişmez.

**Veri akışı (aç / kapa):**

```text
Aç:   models.toml state=active (+ isteğe bağlı rol satırı) → make models (pay ve kurallar denetlenir)
      → kısa plan + denetmen + TL onaylı commit (K1) → GPU: make gpu-up (yeni servis açılır) → make gpu-ps sağlıklı
      → uygulama: update.sh (LiteLLM yeniden başlar, models-sync: kayıt + takım izni) → make gpu-check
Kapa: models.toml state=standby (bağlı isteğe bağlı rol satırı silinir) → make models → kısa plan + denetmen + TL onaylı commit (K1)
      → uygulama: update.sh (geçitten silinir, takım izni düşer; müşteri 503 model_unavailable)
      → GPU: make gpu-up (--remove-orphans: servis durur, ağırlık diskte)
Emekli: docs/03 duyurusu (public-api-engineer, kapılı) → tarihte state=retired, replacement, retired_on
      → kapa ile aynı sıra; ağırlık klasörü elle silinebilir (docs/15)
Ekle: yeni blok state=standby (kapılı; imaj, bayrak, pay ölçümü) → make gpu-fetch m=<anahtar> → ölçüm → Aç
```

Uzlaştırıcı (5 dk) uygulama tarafını zaten katalogla eşitler; `update.sh` beklemeden uygular.

**Sohbet ucu (`ChatService._passthrough`, K3):** istek geçide gitmeden önce `inactive_of(model)` sorulur:
- emekli model: `AppError("model_retired", 410, "Bu model kullanımdan kaldırıldı; yerine <ad> kullanın",
  details=[{"field": "model", "issue": "<yerine geçen ad>"}])`;
- beklemedeki müşteri modeli: `AppError("model_unavailable", 503, "Bu model geçici olarak kapalı")`;
- müşteri modeli olmayan kapalı model (ör. koruma): bugünkü yol (geçit 403). Kurum zaten çağıramaz.

Kodlar harness modülünde, modül sabiti olarak tanımlanır (ADR-095). Mesaj metni public-api-engineer onayıyla.

**Konsol (`GET /ops/models`, platform-operator; iç yüzey):**
- `OpsModelsOut {backend, share_total, models: [OpsModelOut]}`;
- `OpsModelOut {model, key, kind, state, customer, roles, aliases, gpu_share, context, replacement, retired_on}`.

Görünüm katalogdan okunur, yazma yok. Ön yüzde `routes/ops/models.tsx` ve
`features/ops/components/models-panel.tsx` (TanStack Table), `enumMap(modelStateValues)` → etiket + `StatusTone`.
Gezinmeye "Modeller" eklenir (Fiyatlar'ın yanına).

**Desen (§5):** yok. Strategy (sağlayıcı) aynen.

**Dosya listesi (tahmin ~30):**
- Adım 1: `contract.py`, `domain/catalog.py`, `domain/providers.py`, `apps/shared/wiring/catalog.py`, 3 test dosyası.
- Adım 2:
  - `infra/gpu/model_states.py` (yeni), `fetch-models.sh`, `smoke.py`;
  - `docker-firewall.sh`, `gpu_targets.py`, `Makefile`;
  - `models.toml` (yalnızca açıklama);
  - docs/05, docs/08, docs/15;
  - 2 test + 1 yeni test.
- Adım 3: `errors-agent-api.ts`.
- Adım 4: `chat_service.py`, `agent_service/dependencies.py`, `test_chat_service.py`, docs/03 hata tablosu.
- Adım 5: docs/03.
- Adım 6: `ops_api/api/ops.py`, `ops_api/api/schemas.py`, `ops_api/dependencies.py` (gerekirse), `test_ops_api.py`,
  docs/03 ops bölümü, iki bağlı dosya.
- Adım 7: rota, panel, `api.ts`, `hooks.ts`, `navigation.ts`, `locales/en`, panel testi, `routeTree.gen.ts`.

### Adımlar (adım başı commit)

Sıra: önce ekleme (sözleşme), sonra tüketici. Hata kodu zincirinde ön yüz karşılığı, docs/03 satırından önce gelir.

**Adım 1 — Katalog durumu (platform-engineer; inference, danışılan devops).**
- Dosyalar: `backend/modules/inference/contract.py`, `backend/modules/inference/domain/catalog.py`,
  `backend/modules/inference/domain/providers.py`, `backend/apps/shared/wiring/catalog.py`.
- Test (§9 birim + sözleşme):
  - `tests/modules/inference/test_models.py`:
    - her ret kuralına bir kırmızı örnek (rol → standby, takma ad / yedek → standby, emekli müşteri modelinde
      `replacement` yok / açık değil / tür farklı, `retired_on` yok, bilinmeyen `state`, pay yalnızca açıktan,
      standby port çakışması);
    - standby blok GPU dosyasına girmez;
    - `state` yazılmamış katalog aynı çıktıyı verir (üretilen dosya eşitliği testi);
    - standby'ın müşteri modeli `customer_names` ve `deployments`'ta yok.
  - `tests/contracts/inference/test_model_catalog.py`: `inactive_model`, `known_names`, `legacy_names` (emekli adın
    `bp-` biçimi).
  - Kullanım etiketi testi (`tests/modules/platform`): emekli ad "diğer" değil kendi adı.
- Belge: modül içi açıklamalar. Belge değişikliği adım 2'de.
- Kabul: hedefli `pytest tests/modules/inference tests/contracts/inference tests/modules/platform tests/test_architecture.py tests/test_modules.py tests/test_embedding_dimensions.py tests/core/test_hisar_guard.py tests/portal_api/api/test_ops_api.py`, pyright tabanı aynı.

**Adım 2 — GPU betikleri, make, işletim belgeleri (devops).**
- Dosyalar:
  - `infra/gpu/model_states.py` (yeni, stdlib): `served(raw)` açık, `on_disk(raw)` açık + beklemede;
  - kullanıcılar: `infra/gpu/fetch-models.sh` (`on_disk`), `infra/gpu/smoke.py` (`served`),
    `infra/host/docker-firewall.sh` (`on_disk`), `infra/observability/prometheus/gpu_targets.py` (`served`),
    `infra/Makefile` (`GPU_PORTS` `served`; `gpu-up` `--remove-orphans`);
  - `infra/models.toml`: yalnızca başlık açıklaması (durumlar, aç / kapa / ekle / emekli akışı, sıra), blok değişmez;
  - belgeler: `docs/05-litellm-gateway.md` (akış), `docs/08-dagitim.md` (model değişikliği paragrafı),
    `docs/15-gpu-kurulum.md` (Değişiklik akışı → Yaşam döngüsü: aç / kapa / ekle / emekli, kapatmada önce uygulama).
- Test:
  - `backend/tests/test_gpu_targets.py` ve `backend/tests/test_docker_firewall.py`: standby / retired bloklu deneme
    kataloğu; hedef ve port listesi beklenen küme;
  - yeni `backend/tests/test_gpu_model_states.py`: `served` / `on_disk` ve varsayılan `active`;
  - GPU compose `docker compose config -q`.

  Test dizini test-engineer'ın; testi değişikliği yapan devops yazar, test-engineer danışılan.
- Kabul: hedefli pytest bu üç dosya + `tests/test_update_plan.py`; ruff `../infra`.

**Adım 3 — Hata karşılıkları (frontend-engineer; K3).**
- Dosya: `frontend/src/lib/errors-agent-api.ts`: `model_retired`, `model_unavailable` Türkçe mesajları (nokta ile biten
  cümle; ne yapılacağını söyler).
- Test: `npx vitest run src/lib/errors.test.ts`, `npx tsc -b --noEmit`.

**Adım 4 — Sohbet ucu (agent-engineer; dış yüz public-api-engineer onayı; K3).**
- Dosyalar: `backend/modules/harness/services/chat_service.py`, `backend/apps/agent_service/dependencies.py:265`
  (`catalog(...).inactive_model`), docs/03 hata tablosuna iki satır (`model_retired` 410, `model_unavailable` 503).
- Test (§9 birim + dış uç):
  - `tests/modules/harness/test_chat_service.py`:
    - emekli ad → 410 ve ayrıntıda yerine geçen ad, geçit çağrılmaz;
    - beklemedeki müşteri modeli → 503, geçit çağrılmaz;
    - müşteri modeli olmayan kapalı ad ve bilinmeyen ad bugünkü yoldan geçide gider;
    - akışlı istekte de aynı karar.
  - `tests/test_error_codes.py` ve ön yüz `errors.test.ts` yeşil.
- İleti satırı: `public-api-engineer onayı`.

**Adım 5 — Dış sözleşme duyurusu (public-api-engineer; K3).**
- Dosya: `docs/03-api-sozlesmesi.md`:
  - `### Dış sözleşme değişiklikleri` tablosuna satır: `chat_model_not_allowed` 403 (emekli / kapalı ad) →
    `model_retired` 410 / `model_unavailable` 503; uç `/v1/chat/completions` düz model; geçiş "yanıt hemen";
  - agent-service bölümüne düz model adı paragrafı: durumlar; `/v1/completions` ve `/v1/embeddings` geçidin 401'i;
    `/v1/models` yalnızca açık modeller; model adı kuralı ADR-099 ekine başvuru.
- Test: belge testleri (`test_error_codes.py`, `errors.test.ts`).

**Adım 6 — Konsol ucu (platform-engineer).**
- Dosyalar: `backend/apps/ops_api/api/ops.py`, `backend/apps/ops_api/api/schemas.py` (`OpsModelOut`, `OpsModelsOut`;
  `state: ModelState`), gerekirse `backend/apps/ops_api/dependencies.py`, docs/03 operatör konsolu bölümü.
- Bağlı dosyalar: `frontend/src/lib/ops-openapi.json`, `frontend/src/lib/ops-api-types.gen.ts` (`npm run gen:api`;
  commit'ten hemen önce güncel HEAD'den). Yeni şema; ön yüz tüketicisi henüz yok.
- Test (§13 Uç nokta): `tests/portal_api/api/test_ops_api.py`:
  - mutlu yol (bugünkü katalog: hepsi `active`, pay toplamı 0,92; standby / emekli bloklu deneme kataloğuyla durum,
    `replacement`, `retired_on`);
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

- Birim: katalog kuralları (1), durum yardımcısı (2), `ChatService` kararı (4).
- Sözleşme: inference `ModelCatalog` sağlayıcı tarafı (1); kullanıcı tarafı `ChatService` (`inactive_of` sahte
  işlevle, iç mock yok) (4).
- API: ops `GET /models` (6), dış uç hata kodları (4), OpenAPI anlık görüntüsü (6).
- Ön yüz: hata eşlemesi (3), konsol sayfası dört durum (7).
- Tam takım yalnızca teslim kapısından önce bir kez. E2E yok (TL istemedikçe). Model kalitesi ölçümü yok; davranış
  model bağımsız.
- Sunucu doğrulaması (TL, iş sonu): bugünkü katalogla `make models` farksız; GPU'da `make gpu-up` mevcut servisleri
  yeniden kurmaz (`--remove-orphans` bugün kaldıracak servis bulmaz).

### Anayasa / ADR etkisi (taslak; yürürlük TL onaylı commit ve anayasa değişikliği incelemesi, §10)

- **ADR-026 eki (MY, 2026-12-05) — model yaşam döngüsü:**
  1. Her model `state` taşır: `active` | `standby` | `retired`; yazılmazsa `active`.
  2. Çalışan her şey yalnızca açık modellerden üretilir: GPU servisi, geçit kaydı, takım izni, fiyat ve pay toplamı
     (≤ 0,92).
  3. Rol, takma ad ve yedek yalnızca açık modeli gösterir.
  4. Beklemedeki model tam tanımlıdır, ağırlığı diskte kalır, portu ayrılmıştır; açmak tek satırdır.
  5. Emekli model `retired_on` ve (müşteri modelinde) açık, aynı türde `replacement` taşır. Adı kullanım geçmişinde
     kendi adıyla kalır, fiyat geçmişi tabloda kalır.
  6. Sıra: açarken önce GPU, sonra uygulama; kapatırken önce uygulama, sonra GPU. `make gpu-up` dosyadan çıkan
     servisi kaldırır.
  7. Süreç: ekleme, açma, kapatma ve emeklilik — her durum değişikliği — kısa plan, denetmen tasarım kapısı ve TL
     onaylı commit'le yapılır; kapı muafiyeti yoktur (TL kararı K1, 2026-12-05, "Evet, her seferinde plan").

  Reddedilenler:
  - durum Postgres'te (uzaktan GPU yönetimi);
  - Compose profili (iki kaynak);
  - örtük rol düşürme;
  - ayrı `maintenance` durumu (TL K2: "Aynı olsun");
  - durum değişikliği için kapı muafiyeti (TL K1: "Evet, her seferinde plan").
- **ADR-099 eki (MY) — model kataloğu adları:**
  - Madde 4'ün bir sürüm eşanlamlı kuralı model adlarına uygulanmaz: eski ad başka modeli gösteremez (§7.5).
  - Modelden çıkış emeklilikle olur: docs/03 `### Dış sözleşme değişiklikleri` duyurusu, tarihte `model_retired`
    410 ve yerine geçen ad ayrıntıda. Beklemedeki müşteri modeli `model_unavailable` 503 döner.
  - Geçidin doğrudan uçları geçidin kendi yanıtını verir.
  - Bu ek Q4 planındaki ADR-099 eki taslağının yerine geçer. Q4 sürüm 3 kendi taslağını düşürür ve bu eke başvurur.
- **ANAYASA §13 › Uç nokta:** "istekte eski değer bir sürüm eşanlamlı kabul edilir" cümlesine "(model kataloğu
  adları hariç; ADR-099 eki)" eklenir.
- §7.5, §8 yığın tablosu, §10 (muaf listesi dahil) ve sahiplik değişmez.

### Doğrulama

- Backend (`backend-gates`): `uv run --frozen ruff check .`, `ruff check --config pyproject.toml ../evals ../infra`,
  adım başı hedefli pytest (adımlarda), teslimden önce tam `uv run --frozen pytest -q`.
- Ön yüz (`frontend-gates`): `npm run gen:types` + `git diff --exit-code` (iki `*.gen.ts`), `npx tsc -b --noEmit`,
  `npm run lint`, `npx prettier --check src e2e`, `npx vitest run`.
- Altyapı: `docker compose --env-file .env.gpu.example -f compose.gpu.yml -f compose.gpu.models.yml config -q`.
- Kapı kaydı: `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış kodu okunur.
- Görsel: konsol Modeller sayfası ekran görüntüsü.
- İnceleme hat sonunda (`reviewer`). Dış yüz onayı commit başına (adım 4, 5). Teslim kapısı `auditor`, push'tan önce.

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
| "yeni modeller eklememiz çok esnek olmalı … 6-7 yeni model" | Durum tablosu; "Ekle" akışı (standby blok → indir → ölç → aç); pay yalnızca açıktan (kural 5) |
| "çok basit şekilde aç, kapa" | Tek `state` satırı; veri akışı; adım 2 (`gpu-up --remove-orphans`); süreç K1 (her seferinde kısa plan) |
| "ekle" | Veri akışı "Ekle"; adım 2 `fetch-models.sh` beklemedekini de indirir |
| "pasife al, bakıma al" | `standby`; K2 "Aynı olsun"; adım 4 `model_unavailable` |
| "Emekli de edeceğimiz modeller olacak" | `retired` (kural 4), adım 4 `model_retired`, adım 5 duyuru, ADR-099 eki, kullanım geçmişinde ad (adım 1) |
| "yönetilmesi lazım" | Adım 6–7 konsol Modeller sayfası (salt okunur); docs/15 yaşam döngüsü bölümü |
| TL kararı "Önce yaşam döngüsü, sonra Q4 (Önerilen)" | "Q4 bu yapıya nasıl oturur" paragrafı; ADR-099 eki Q4 taslağının yerine |

### Sürüm geçmişi

- Sürüm 1 (2026-12-05): ilk sürüm. Aynı sürümde TL kararları işlendi (kapsam "Tam", K1 "Evet, her seferinde plan", K2 "Aynı olsun", K3 iki kod): adım 8 (`tl_approval.py` muafiyeti), ANAYASA §10 muaf listesi değişikliği ve ADR-026 ekindeki muafiyet cümlesi çıkarıldı; sayfa 1 sadeleştirildi.
