# DZ4 — Düzenli denetim düzeltmeleri, 4. dalga: backend kod düzeni (sabitler, tekrar, soyutlama)

**Durum: tamamlandı (2026-11-23) — DZ4 + DZ5 tek teslim kapısı (TL istisnası `docs/denetim/2026-11-23-izin-dz4-dz5-paralel.md`): 1. tur UYGUN DEĞİL (`docs/denetim/2026-11-23-dz4-dz5-teslim.md`), TL kararları `docs/denetim/2026-11-23-tl-karar-dz45-teslim.md`, ANAYASA §4 + ADR-094 ek 7, 2. tur UYGUN (`docs/denetim/2026-11-23-dz4-dz5-teslim-2.md`, HEAD 3d9757da). Uygulanan: sürüm 19 — adım 0 anayasa incelemesi ŞARTLI UYGUN (`docs/denetim/2026-11-23-dz4-anayasa-incelemesi.md`): §4 `workflows/` satırı genişletildi (TL 2026-11-23 "Metni genişlet"), adım 10'a `hisar_core/vault_files.py:30` ve testlerdeki ölü `.repositories` önekleri. Sürüm 18 — adım 0a'da watermark `exclude-newer` 2026-11-09'a (TL 2026-11-23 "Evet, 2026-11-09"). Sürüm 17 — adım 0a (watermark kilidinde opentelemetry-api CVE-2026-126360, CI pip-audit kırmızı; TL 2026-11-23 "Evet, DZ4 adım 0a"). Sürüm 16 — sürüm 15 @ e0dc9a4c ŞARTLI UYGUN (`docs/denetim/2026-11-23-dz4-v15-tasarim.md`): taşıma kuralında taban başına "aynı ileti" tanımı; infra E501 / E741 doğrulaması düzeltildi. Sürüm 15 — TL kararları (2026-11-23): §15.32 taşıma kuralı üç taban listesine (pyright, type_ignore, ruff); infra E501 16 / E741 1 adım 10'a. Sürüm 14 — DZ3 sürüm 4 tasarım kaydının şart 4'ü (§15.32 metni daraltıldı) ve sahte yolu `fakes/` (`docs/denetim/2026-11-23-dz3-v4-tasarim.md`). Sürüm 13: DZ3 teslim kaydından ertelenen üç madde (adım 10 sözleşme imzası ve docstring, §0.1 pyright taşıma kuralı; `docs/denetim/2026-11-23-dz3-teslim.md`; sürüm 12 @ b0b65134 UYGUN). Sürüm 12: denetmen şartları işlendi (sürüm 1 @ 7e1bc911, sürüm 2 @ d71a1af0, ikisi ŞARTLI UYGUN:
`docs/denetim/2026-11-22-dz4-tasarim.md`, `docs/denetim/2026-11-22-dz4-v2-tasarim.md`; sürüm 3 @ dce8a99a ŞARTLI UYGUN:
`docs/denetim/2026-11-22-dz4-v3-tasarim.md`; sürüm 4 @ 4d9ad785 UYGUN, `-dz4-v4-tasarim.md`, sürüm 5 @ 8f308a37
ŞARTLI UYGUN ve sürüm 4 kararını düşürdü: `-dz4-v5-tasarim.md`; sürüm 6 @ d0907573 ve sürüm 7 @ 2c1057ce ŞARTLI UYGUN:
`-dz4-v6-tasarim.md`, `-dz4-v7-tasarim.md`; sürüm 8 @ 658805a1 ŞARTLI UYGUN: `-dz4-v8-tasarim.md`, bakım penceresi
mekanizmasının tamamı adım 9'a taşındı, yol a; sürüm 9 @ d105c835 ŞARTLI UYGUN: `-dz4-v9-tasarim.md`, CI'da tam geçmiş; sürüm 10 @ 57e7844b UYGUN: `-dz4-v10-tasarim.md`. Sürüm 11: TL kararlarıyla (2026-11-23) adım 10'a
sahipsiz ruff tabanları ve services tabanı girdileri, adım 11'e pyright taban boşaltma; sürüm 11 @ 3e2b635c ŞARTLI UYGUN: `docs/denetim/2026-11-23-dz4-v11-tasarim.md`, N818 sözleşme tipleri B8
yoluyla, taban dökümü düzeltildi).
TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ." TL kararları
(2026-11-22; §H'deki önerilerin hepsi): K1 hata kodu tablosu ve 502/503/504 kuralı önerildiği gibi (browser_disabled
503 ayrılır, sandbox_unavailable 502, speech_disabled 503 / speech_unavailable 502, sso_url_not_public ayrı,
call_records_disabled kendi kodunda, mcp_destructive_tool_blocked yeniden kullanılır); K2 beş bütçe değeri kurum
kapsamlı kısıt olur (değerler değişmez, ölçülen değer önerilen varsayılan), değer → sınıf tablosu önerildiği gibi;
K3 süreç adları `hisar_core/processes.py`; K4 `RateBucket` tipi `hisar_core`'da, üyeleri sahip modül sözleşmesinde;
K5 anayasa §4 metni koda uyar (depolar `adapters/pg_*`, ADR); K6 kuyruklar `<modül>.<iş>`; K7 boşaltma zaman aşımı
1800 sn, aşılırsa güncelleme durur; K8 dış API hata değişikliği duyurusu §17'ye açık boşluk. Ek: `update.sh`'taki
kalan Türkçe değişkenler (`TAM`, `TEMIZ`, `PLAN_UYGULAMA`, `PLAN_IZLEME`, `PLAN_KASA` …) ve `preset-voices.py`
bayrakları (`--deneme`, `--ingilizce`, `secim`) ile `db.py` `_dynamic` yardımcısı adım 10'da İngilizceye çevrilir.
Denetmen tasarım kapısı bekliyor.**

Verilmiş TL kararı (2026-11-22): `DBOSConfiguredInstance` geçişinde eski işler için kuyruğu boşaltıp dağıt (adım 9).

Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-backend.md` (1–13) ve `-duzenli-backend.md` (2, 5, 7, 8, 15);
dalga eşlemesi `docs/planlar/DZ1.md` §E (adım numaraları korunur; eşleme geçerli kalır). TL (2026-11-22): "Tüm hepsini
düzelt". Satır numaraları HEAD `beb26070` (sürüm 1 sonrası kod değişmedi; scratchpad taramaları `79058e88`'de, aynı
satırlar yeniden okunup doğrulandı).

## 0. Çerçeve

**DZ2 / DZ3 / DZ5 ile sınır.**
- DZ2 kuralları (S1–S12, ruff kuralları, pyright, domain açık listesi, `services → adapters` yasağı) yerindeyken
  başlanır. Taban, DZ2'nin biçimindedir: ruff kuralları için `ruff --add-noqa` ile eklenen satır içi `noqa`, özel AST
  testleri için taban listesi. DZ2 sürüm 3'te ruff tabanı bütün bastırma biçimlerini sayar (satır içi `noqa`,
  dosya düzeyi `ruff: noqa`, `per-file-ignores`); "boşalır" hedefleri buna göre ölçülür: o kuralın hiçbir biçimde
  bastırması ve liste öğesi kalmaz, kural tam yasaktır. Bastırmayı bir biçimden ötekine taşımak boşaltma sayılmaz. ADR-094 (taban listeli kod standardı) DZ2'nindir; DZ4 kural eklemez, yalnızca tabanı boşaltır.
- DZ3 önce gelir. DZ4'ün değiştirdiği sözleşmeler (adım 4 enum'ları, `approved_slugs`, `SearchGateway.org_token`)
  DZ3'ün `tests/contracts/<modül>/fakes/` sahtelerinde ve sözleşme testlerinde aynı commit'te güncellenir. DZ3 A3'ün
  bağlantı `status` alanı (`provisioning | ready | failed`) adım 5'te enum'a girer. DZ3 A2'nin `LEASE_S` /
  `HEARTBEAT_S` / `JOIN_MAX_S` sabitlerine ve A5'in saat dilimine dokunulmaz.
- DZ5 sonra gelir. Bakım penceresi mekanizması (`PLAN_MAINTENANCE`, `maintenance-required`, `--maintenance`,
  `maintenance_restore`, `tag_restore`) adım 9'a aittir (denetmen sürüm 8 kaydı, yol a). DZ5 12a-1 yalnızca bu
  mekanizmayı kullanır: 12a-2'nin commit'i `maintenance-required`'ı değiştirir. Böylece iki plan arasında döngüsel
  bağımlılık kalmaz.
-  DZ4'ün `frontend/src/lib/errors.ts`'e eklediği kodları DZ5 adım 11'in kayıt defterine taşıması
  beklenir. Adım 5'in ürettiği tip daralmaları için ön yüzde yalnızca `tsc -b`'yi geçirecek en küçük değişiklik
  yapılır; tip düzeni DZ5 adım 5'in işidir.
- ADR numaraları: ADR-095 (hata kodu kuralı, değişiklik notu ve dış API duyurusu boşluğu), ADR-096 (iş akışı
  örnekleri ve boşaltarak dağıtım), ADR-097 (modül iç düzeni ve logger adı). ADR-093 DZ1'in (kullanıldı), ADR-094
  DZ2'nindir. Anayasa metin değişiklikleri §0.1'de.

### 0.1 Anayasa değişiklikleri (v2 bulgu 3; §10, §12)

Beş metin değişikliği tek commit'te, **bütün kod adımlarından önce** yapılır (adım 0). Commit'ten sonra denetmenin
"anayasa değişikliği incelemesi" ayrıca çağrılır (§12). Adım 1, ancak bu inceleme UYGUN dönerse başlar.

| madde | ADR | metin taslağı |
|---|---|---|
| §15.32 pyright tabanı (taşınan öğe; DZ3 teslim kaydı öneri 1, TL 2026-11-23 "DZ4'te kural yazılsın"; DZ3 v4 kaydı şart 4) | ADR-094 | "Taban anahtarı kapsayan tanımın adıdır (§15). Taşıma yalnızca eski tanımın kodu yeni tanıma taşındığında (yeniden adlandırma ya da çıkarma) sayılır: aynı kural, aynı pyright iletisi, (dosya, kural) toplamı değişmez. Bu, §1.1 madde 5 anlamında taban satırı eklemek sayılmaz. Commit iletisinde `Taban taşıma: <taban> <dosya> <eski tanım> → <yeni tanım> [kural] "<ileti>"` satırı yazılır. Kod taşınmadan bir tanımda düzeltilen hatanın yerine başka tanımda doğan hata taşıma değildir: düzeltilen öğe tabandan silinir, yeni öğe yeni ihlaldir." Mekanizma değişmez: tam eşitlikli taban (`tests/baseline.py` `assert_baseline`) zaten `pyright_errors.json`'un güncellenmesini zorlar; kural yalnızca bunun ne zaman yeni ihlal sayılmadığını ve iletide nasıl yazılacağını tanımlar, teslim kapısında denetmen bakar. Kural, aynı "kapsayan tanım" anahtarını kullanan üç tabana birlikte uygulanır (TL 2026-11-23 "Üç listeye de"); "aynı ileti" taban başına: **pyright** — aynı kural ve aynı pyright iletisi; **type_ignore** — aynı yorum metni (ör. `# type: ignore[arg-type]`) aynı deyimle birlikte taşınır; **ruff** — aynı `noqa` kod listesi, ileti `ruff check --ignore-noqa` çıktısından alınır; kodsuz `[*]` ve dosya düzeyi `<file>` öğeleri taşınamaz (yeni ihlal sayılır). Commit satırı ortak biçimde: `Taban taşıma: <taban> <dosya> <eski tanım> → <yeni tanım> [kural] "<ileti>"`. |
| §4 modül iç yapısı (`repositories/`, K5) | ADR-097 | Dizin ağacındaki `repositories/` satırı kalkar. Katman tablosundaki "`adapters/`, `repositories/`" satırı "`adapters/` (Postgres depoları dahil: `pg_*.py`, modül başına Unit of Work)" olur. `workflows/` satırındaki "repositories" ibaresi "adapters (bağlamadan enjekte edilen ya da DBOS transaction oturumundan kurulan, modülün kendi Postgres deposu)" olur (TL 2026-11-23 "Metni genişlet"; bugünkü `knowledge/workflows/ingest.py:43` kullanımını kapsar, kod değişmez). Gerekçe: 76 depo dosyası `adapters/` altında; taşımak değer katmaz. |
| §4.3 sistem logları (logger adı, adım 10) | ADR-097 | "Logger adı `hisar.<alan>` biçimindedir (ör. `hisar.agent`, `hisar.jobs`); `getLogger(__name__)` kullanılmaz. AST testi denetler." |
| §8 teknoloji yığını, DBOS satırı (adım 9) | ADR-096 | Mevcut "iş akışı değişikliği `DBOS.patch_async`" cümlesinin ardına: "Kuyruktaki satırın çözümlenmesini değiştiren değişiklik (sınıf / örnek adı, kuyruk ya da iş akışı adı) `patch_async` ile yapılamaz; kuyruk boşaltılarak dağıtılır (`update.sh` boşaltma adımı, `infra/host/drain-required`)." |
| §17 açık anayasa boşlukları (K8) | ADR-095 | Yeni satır: "Dış HTTP API'de (genel ses / RAG API'si, `/v1/runs`, API anahtarlı istemciler) hata kodu ya da durum değişikliğinin duyurusu ve sürümlenmesi tanımlı değil. Geçici uygulama: docs/03 `### Hata kodu değişiklikleri` bölümü sürüm notu sayılır; eski kod için eşanlamlı dönüş tutulmaz." |

**Yeni teknoloji yok (§6).** Kullanılan her mekanizma kilitteki paketin kendi API'si: pydantic 2.13.5
`ConfigDict(from_attributes=True)`; langchain-core 1.6.9 `count_tokens_approximately`, `trim_messages`; dbos 3.2.0
`DBOSConfiguredInstance`, `DBOS.dbos_class(class_name=)`, `EnqueueOptions.class_name` / `instance_name`,
`DBOSClient.list_workflows_async`, `pause_schedule` / `resume_schedule`; fastapi 0.142.2 `Header`; pyjwt 2.15.1
`PyJWKSet`. Kendi yazılan her yardımcının hazır çözüm notu §G'de.

**Çekirdek katalog sınırı (bulgu 10, §3 B6).** `hisar_core`'da yalnızca birden çok modülün paylaştığı altyapı
kodları durur (`gateway_unavailable`, `model_timeout`, `identity_unavailable`, `url_not_public` …). Modüle özgü kod
modülde kalır; durum tutarlılığı DZ2 S4 testiyle sağlanır. Çekirdekte iş kavramı taşıyan yeni katalog açılmaz (B6
istisnası gerekmez). Aynı ilke adlar için de geçerli: süreç adları altyapıdır (K3), kova ve iş akışı adları sahibin
sözleşmesindedir.

## Adımlar (adım başı commit)

**Uygulama sırası:** 0a → 0 (anayasa commit'i + denetmen anayasa incelemesi, §0.1) → 1 → 2 → 3 → **5 → 4** → 6 → 7 → 8 → 9 → 10 → 11. Adım 5 (enum) adım 4'ten (`from_attributes`)
önce yapılır. Böylece `model_validate(view)` alan dışı değerle karşılaştığında şema zaten sözleşmenin enum'unu kullanır,
500 riski oluşmaz (bulgu 4). Adım numaraları DZ1 §E eşlemesini korumak için değişmedi.

### 0a. watermark kilidi: opentelemetry-api 1.45.2 (CI pip-audit, DZ3 C9)

DZ3 C9 her pip-audit bulgusunda CI'ı kırmızıya çeviriyor. 2026-11-23 push'unda (d81e1362) yeni bulgu:
`infra/watermark/uv.lock` `opentelemetry-api 1.45.1` CVE-2026-126360, düzeltme 1.45.2 (backend ve voice-agent kilitleri
zaten 1.45.2). Yalnızca kilit: `cd infra/watermark && uv lock --upgrade-package opentelemetry-api` (gerekirse aynı
ailenin `opentelemetry-*` paketleri sürüm uyumu için birlikte). 1.45.2 (2026-10-29) watermark'ın `exclude-newer =
"2026-10-26"` sınırının dışında kaldığı için `infra/watermark/pyproject.toml`'da sınır `2026-11-09T00:00:00Z` olur
(voice-agent ile aynı, DZ3 C9; iki haftalık kuralı karşılar). Deneme koşusunda kilitte yalnızca `opentelemetry-api`
1.45.1 → 1.45.2 değişti; öteki paketler aynı. Yeni paket yok, istisna dosyasına girdi yok. **Test:** `infra/security/pip-audit.sh` yerelde temiz (yerel açık veritabanı eskiyse CI sonucu
esas), watermark imajı `make up-app` ile kurulur ve sağlık kontrolü yeşil, ayrı servis CI işi yeşil. **Belge:**
gerekmez. Tek commit, push edilir ve CI'ın güvenlik işi yeşillenir.

### 1. Süreçler arası adlar (kod standardı 1)

- **DBOS süreç (uygulama) adları:** `hisar_core/processes.py` tek tanım (K3): `PORTAL_APP = "hisar-portal"`,
  `RUNS_APP = "hisar-runs"`, `INGEST_APP`, `VOICE_APP`, `WEBHOOK_APP`. Değerler değişmez (DBOS satırları bu adı
  taşır). `NOTIFY_APP`, `TASK_APP`, `TEAM_SYNC_APP` (`platform/contract/core.py:292`, `harness/contract.py:340`,
  `connections/contract/__init__.py:212`) ve `apps/portal_api/wiring/events.py:16 PORTAL_APP` bu sabite bağlanır.
  Modüller `apps/`'i import edemediği için yer çekirdektir. Süreç adı iş kavramı değildir.
- **Kuyruk ve iş akışı adları** sahibinin sözleşmesinde tek tanım. `RUNS_QUEUE`, `RUN_WORKFLOW`,
  `HARNESS_EVENTS_QUEUE` `harness/ports/core.py:282,295`'ten `harness/contract.py`'ye taşınır.
- **Abonelikler** yalnızca sabitlerle kurulur: `apps/portal_api/wiring/events.py:24,25,27` (dize
  `"hisar-runs"`, `"harness-events"`, `"harness.on_user_removed"`), `apps/ingest_worker/ports.py:12`,
  `harness/ports/core.py:300` (`"conversations.thread_deleted"` → `ThreadDeleted.NAME`).
- **`x-hisar-*` başlıkları** `hisar_core`'da birer kez tanımlanır: `TOKEN_HEADER` (bugün 3 tanım:
  `hisar_core/service_token.py:16`, `connections/adapters/bridge_client.py:11`, `sandbox/adapters/http_sandboxes.py:15`),
  `CALLER_KEY_HEADER` (`knowledge/api/deps.py:11`'den `hisar_core/service_token.py` yanına),
  `x-hisar-signature`. Dize kullanımları kalkar: `harness/adapters/rag_search.py:24`,
  `knowledge/adapters/rag_client.py:22`, `apps/portal_api/api/harness/tasks.py:224`.
- **Çağıran anahtarı okuma** (kod standardı 1, iki kopya: `knowledge/api/deps.py:21-23`,
  `apps/rag_service/dependencies.py:52-54`) tek bağımlılık işlevine iner: `knowledge/api/deps.py`'deki işlev.
  rag-service bunu bugün de bu dosyadan import ediyor.
- **Kurum realm'indeki Keycloak istemcisi** `"hisar-portal"` tek sabit: `hisar_core/org_token.py:31 REQUESTER`.
  `keycloak_realm_users.py:18 PORTAL_CLIENT` ve `apps/portal_api/dependencies.py:107` dizesi buna bağlanır. DBOS
  uygulama adıyla aynı dize, ama ayrı kavram; birleştirilmez (bulgu 7).
- Taban: S2, S3 **boşalır**.

### 2. Hata kataloğu ve eşleme (kod standardı 2; bulgu 3, 10)

- **Genel kural (ADR-095):**
  - **502** = üst servise ulaşılamadı ya da bozuk yanıt → `<servis>_unavailable`.
  - **503** = özellik bu kurulumda kapalı ya da yapılandırılmamış → `<servis>_disabled`.
  - **504** = üst servis zaman aşımı (`model_timeout`, `api_timeout`).
  - Her kod tek HTTP durumu taşır (DZ2 S4). İki anlam taşıyan kod ikiye bölünür.
- **Kod başına karar tablosu** §A'da (K1, TL onayıyla). docs/03 içi çelişkiler (`queue_unavailable` :1475 / :1690 /
  :2058, `api_bridge_unavailable` :836 / :1483, `gateway_rejected` :1659 / :2086, `browser_unavailable` :1505) aynı
  commit'te giderilir. Satır içi "409 / 502" gibi çok durumlu yazımlar kalkar.
- **Çekirdek katalog** `hisar_core/errors.py`: yalnızca paylaşılan altyapı kodları için kod → (durum, varsayılan
  mesaj). `gateway_unavailable` (9 tanım, 4 mesaj) ve `identity_unavailable` (7 tanım) tek tanıma iner. `AppError`
  imzası değişmez. Çekirdek kod için `AppError.shared(code, message=None)` durumu katalogdan alır. Modüle özgü kodlar
  modülde kalır (bulgu 10).
- **Dinamik aktarım için tek kural** §B'de: `hisar_core/errors.py relay(...)`. Kullananlar: `bridge_client.py:38`,
  `http_sandboxes.py:38`, `http_runs.py:78`, `agent_client.py:219-244`.
- **LiteLLM eşlemesinin tek işlevi** `hisar_core/gateway_errors.py` (§C). Gerekçe: eşleme harness, inference,
  connections ve platform'da kullanılıyor. B2 nedeniyle harness inference'ın adaptörünü import edemez. Model geçidi
  bir porttur (B5), eşleme altyapıdır (B6 içinde). Kaldırılan kopyalar: `harness/adapters/litellm.py:57-85,229`,
  `inference/adapters/litellm_chat.py:48-70`, `litellm_audio.py:48-80`.
- **Dinamik kodlu `AppError` (DZ2 S4-iv, 11 çağrı / 10 dosya):** dört iç servis aktarımı `relay`'e geçer (§B).
  Kalanlar (ör. `require_within` gibi kodu argümanla alan yardımcılar) kod başına sabit `AppError` çağrısına ya da
  kod → durum tablosuna iner. Yeni kodda dinamik kod yasaktır.
- **docs/03 biçim düzeltmesi:** HTTP hücresi sayı olmayan tek satır (`gateway_rejected` "LiteLLM'in 4xx'i") 400'e
  iner (§A). İki tabloda geçen 7 kod (`agent_busy`, `file_not_found`, `forbidden`, `gateway_unavailable`,
  `payload_too_large`, `queue_unavailable`, `tenant_not_active`) tek satıra iner ya da aynı durumu yazar.
- **Eşanlamlı kod:** `not_found` + "Asistan bulunamadı" (5 yer) → `assistant_not_found` (§A son satırları).
- **litellm-admin elle gövde** (`apps/litellm_admin/main.py:71,77,83`): `hisar_core.errors` `install` / `_body`
  kullanılır. Gövde `request_id` taşır, `validation_error` 422 olur.
- **Belge ve ön yüz:**
  - Yeni ya da yeniden adlanan her kod docs/03 hata tablosuna ve `frontend/src/lib/errors.ts`'e girer (§13).
  - Değişiklik notunun yeri: docs/03 `## Hata biçimi` (:2130) altına yeni `### Hata kodu değişiklikleri` alt
    bölümü. Satır başına tarih, eski kod / durum, yeni kod / durum ve etkilenen uç yazılır; karar ADR-095'tedir.
- **Test:** `tests/test_error_codes.py` docs/03'teki "HTTP" sütununu da karşılaştırır. Bir kodun docs/03'te birden
  çok durumla geçmesi (satır içi listeler dahil) test hatasıdır.
- Taban: S4 **boşalır**. Adım 2'ye düşen PLR2004 öğeleri (HTTP durum sayıları) `httpx.codes` / `HTTPStatus`'a
  geçer.

### 3. Tek SSRF denetimi (kod standardı 3)

- `hisar_core/urls.py clean_url` tek kaynaktır. Farklılıklar adlı politikadır:
  `UrlPolicy(allow_query: bool, ports: frozenset[int] | None, max_length: int)`.
  - MCP / REST / OAuth: bugünkü kural (sorgu ret, 443 / 8443, 300).
  - Webhook: `allow_query=True`, `ports=None`, `max_length=500`. Bugünkü kabul korunur; uzunluk farkı politikada
    kalır, TL kararı gerekmez.
- İç ad son ekleri tek listede (çekirdeğin 11 son eki). Webhook için `.home`, `.intranet`, `.corp`, `.test`, `.arpa`
  yeni retlerdir; değişiklik notuna girer.
- `harness/domain/webhook.py:21-43` kopyası ve `URL_MAX` kalkar. `hisar_core/urls.py:27`'deki `300` adlı sabit olur.
- Kodlar modülden bağımsızdır: `mcp_url_not_public` → `url_not_public`, `mcp_url_unresolvable` → `url_unresolvable`
  (§A). Webhook bugün `validation_error` dönüyor; artık `url_not_public` döner. Bu bir sözleşme değişikliğidir:
  docs/03 :876, :1323 ve webhook bölümü (:903–951), `errors.ts:163-166` ve değişiklik notu güncellenir.
- `sso_url_not_public` (`platform/domain/sso.py:189,198`) için karar K1-e'dedir.
- Test: iki çağıranın bugünkü kabul / ret örnekleri tek parametreli testte; webhook'un yeni retleri ayrı satırda.

### 4. Şema eşlemesi (kod standardı 4; bulgu 4) — adım 5'ten sonra uygulanır

- `apps/portal_api/api/schemas.py`'de `ConfigDict(from_attributes=True)` taşıyan taban model. Çıkış
  `Model.model_validate(view)` ile yapılır. Yalnızca adı ya da biçimi değişen alan açık yazılır. Elle `x=v.x`
  eşlemesi (720 alan, 49 dosya) kalkar. `type: ignore`'ların bu adıma düşenleri silinir (bugün 36).
- **Sayfalama:** `Page` bağımlılık fabrikası uç başına üst sınırı parametre alır: `page(max_limit=100)` →
  `limit: int = Query(50, ge=1, le=max_limit)`, `offset: int = Query(0, ge=0, le=100_000)` (yalnızca bugün `offset`
  alan uçta). Bugünkü sınırlar korunur: `platform/roles.py:44` 100; `voice/calls.py:177` ve `voice/library.py:176`
  200. OpenAPI farkı sıfırdır.
- **OpenAPI beklentisi: fark sıfır.** `from_attributes` JSON şemasını değiştirmez (denetmen ölçümü). Adım
  öncesi / sonrası `app.openapi()` çıktısı parametre sırası dahil birebir karşılaştırılır. Sıra değişirse uç imzasında
  `Page` eski parametre konumuna konur.
- Taban: S10 **boşalır**.

### 5. Değer kümeleri (kod standardı 5) — adım 4'ten önce uygulanır

- Sözleşme ve domain'deki durum / tür alanları `StrEnum`'a geçer (projede baskın biçim: 15 örnek). Pydantic şeması
  sözleşmenin enum'unu kullanır. Örnekler:
  - `DocumentStatus` var, ama `knowledge/api/public.py:60` ve `apps/portal_api/api/knowledge/schemas.py:87` `str`
    kullanıyor.
  - `RunStatus` var, ama `apps/portal_api/api/evaluation/schemas.py:83` `str` kullanıyor.
  - `platform/domain/access.py:43 level: str` alanı → `hisar_core.resource_access.Level`.
  - Değerleri yorumda sayılan çıplak `str` alanlar (kayıtta 30; DZ2 S6 ölçümü: dataclass 67, şema 22).
  - 153 çıplak dize karşılaştırması ve 22 tuple içi karşılaştırma enum üyesine geçer.
- **Sahipler:**
  - `IdentityMode` (`tenant | user | mixed`) → connections sözleşmesi.
  - `Environment` (`test | production`) → studio sözleşmesi (`studio/contract/embeds.py:12 ENVIRONMENTS`'ın yerine).
    `harness/domain/prompt.py:61 class Environment` başka bir kavram; ad çakışmasın diye `PromptEnvironment` olur.
  - Bağlantı durumu enum'u DZ3 A3'ün `provisioning | ready | failed` değerlerini de içerir.
- **Kimlik kipi kararları** `McpConnection` yöntemlerine alınır. Kullanıcı sunucusu seçimi 3 kopyadır:
  `connections/services/mcp_service.py:362`, `oauth_flow.py:124`, `domain/mcp.py:75`. `identity_mode` dallanması 14
  yerde ve 7 dosyada; hepsi yöntem çağrısına iner.
- **OpenAPI beklentisi (bulgu 4):** şemaya giren her enum alanında `type: string` yerine `$ref`
  (`components.schemas.<Enum>`, `enum: [...]`) gelir. Adımın commit'i, beklenen farkı uç ve alan listesiyle birlikte
  taşır (`scripts/openapi_diff` çıktısı commit iletisinde). Başka fark kırmızıdır.
  - İstek gövdesinde değer kümesi dışı değer artık FastAPI doğrulamasıyla 422 `validation_error` döner. Kod ve durum
    bugünkü domain doğrulamasıyla aynıdır, yalnızca `details` biçimi değişir. Bu iddia her alan için uygulamada
    doğrulanır (örneklemede tuttu: `connections/domain/oauth.py:69`, `evaluation_service.py:119-120`,
    `studio/contract/embeds.py:46-47`). Tutmayan alan beklenen OpenAPI listesine durum farkıyla yazılır. docs/03'te ilgili alanların "değerler"
    sütunu enum adını yazar.
  - Ön yüz tipleri yeniden üretilir, `tsc -b`.
- Taban: S6 **boşalır**.

### 6. İşletim değerleri (kod standardı 6, 10; bulgu 8)

- **Değer → sınıf tablosu** §D'de (K2, TL onayıyla). Ölçüt §7.10:
  - kurumdan kuruma değişen ya da operatörün ayarladığı değer → kısıt (`limits.toml`);
  - kurulum başına değer → ayar (`CoreSettings` ya da servis `Settings`'i);
  - ürün, güvenlik ya da dayanıklılık sabiti → adlı sabit.
- **Yeni kısıt anahtarları (5):** `document_result_chars`, `code_output_chars`, `attachment_tool_reserve_tokens`,
  `mcp_schema_budget_pct`, `search_tools_results`. Her biri için: `limits.toml` satırı (bugünkü değer "önerilen
  varsayılan"), `Limit` + `BOUNDS`, docs/11 satırı, panel kataloğu. Bu, kısıt kataloğunda kapsam artışıdır.
  Uygulamada `make up-app` (bütün uygulama servisleri yeniden kurulur).
- **Gömme boyutu:** tek kaynak §D'deki seçim. Göçler değişmez (§7.9). Boyut değişimi yeni göç ve yeniden gömme
  ister; bu, docs/06'ya göç notu olarak yazılır.
  - Test `tests/test_embedding_dimensions.py`: `migrations/versions/*.py` içindeki her `vector(N)`'yi okur (0001:94,
    0024:40, 0041:45, 0080:26). N'nin tek kaynaktaki değere eşit olduğunu ve `long_memory` mağaza indeksinin
    `dims`'inin de aynı olduğunu doğrular.
- **Hız sınırı (kod standardı 10, K4):**
  - Tip `hisar_core/ratelimit.py`'de: `RateBucket(prefix: str, window_s: int)`, `key(subject) -> str`; pencere
    sabitleri `PER_MINUTE`, `PER_HOUR`, `PER_DAY`.
  - Üyeler sahibin sözleşmesinde: `agent:` → platform sözleşmesi (`call_keys.py:55` ve
    `apps/portal_api/views/embed_service.py:210` ondan okur); `search:` → knowledge sözleşmesi (`public_api.py:75`,
    `collection_search.py:25`). Paylaşılmayan kovalar kendi modülünde ya da görünüm katmanında adlı sabittir.
  - Ad biçimi tireli tek biçime iner: `keycreate` → `key-create`, `chatfile` → `chat-file`. Kova anahtarları Redis'te
    kısa ömürlüdür; geçiş anında sayaç sıfırlanır, değişiklik notuna gerek yok.
  - Limiter port imzaları (5 modül) değişmez.
  - Test: her kovada kısıt adının soneki (`*_per_minute` …) pencereyle eşleşir.
- **Diğerleri:**
  - `operator_identity()` tek işlev: `apps/ops_api/cli.py:72`, biçim `operator:<kullanıcı>@<makine>`.
    `commands/limits.py:55 _operator` kalkar. `HISAR_OPERATOR` (Makefile `OPS_EXEC` verir) ops-api'nin
    pydantic-settings ayar sınıfında bir alan olur (yeni `apps/ops_api/config.py`, `CoreSettings`'ten türer:
    `hisar_operator: str = ""`). `operator_identity()` onu okur; `os.environ` okuması kalkar (v2 bulgu 2). Eski `audit_log` satırları yeniden yazılmaz (geçmiş kayıt); docs/18'e
    not düşülür.
  - İşçi eşzamanlılığı ayara ya da `_GLOBAL` kısıta iner (§D).
  - rag / voice LiteLLM zaman aşımı `CoreSettings`'e bağlanır (§D).
  - `hisar_core/log.py:120 LOG_LEVEL` → `CoreSettings.log_level`.
  - Yeniden deneme politikaları ve `RECOVERY_MAX` `hisar_core/durable.py`'de adlı demetler olur.
  - `MAX_COLLECTIONS` knowledge sözleşmesine taşınır. studio ve harness bunu oradan okur: ikisi de bugün knowledge
    sözleşmesini import ediyor (`studio/ports.py`, `harness/ports/core.py:17`, `harness/adapters/context_config.py:18`).
    Scratchpad tablosundaki "B7 nedeniyle çekirdekte" önerisi buna göre düzeltildi; çekirdekte yeni katalog açılmaz
    (B6).
- Taban: S5, S8, S9, S12 ve PLR2004 **boşalır** (§E). S9 istisnasızdır: `LOG_LEVEL` `CoreSettings`'e,
  `HISAR_OPERATOR` ops-api ayarına, LangSmith yazımları Compose'a (adım 11) gider.

### 7. Token tahmini (kod standardı 7; bulgu 2)

- **Katman:** sayım ve kırpma `modules/harness/services/token_budget.py`'ye taşınır. LangChain yalnızca harness
  `services/`'te kullanılabilir (DZ2 A6 istisnası).
  - `fit_history`, `total_tokens`, `message_tokens`, `estimate_tokens` ve `compact_tool_results` domain'den çıkar.
  - `domain/context.py`'de yalnızca saf parçalar kalır: `input_budget`, `current_question`, `SAFETY_TOKENS`,
    `COMPACTED`, `CONTEXT_TOO_LONG`.
  - `apps/agent_service/dependencies.py:38` import'u güncellenir.
- **Tek sayıcı:** `TOKEN_COUNTER = partial(count_tokens_approximately, chars_per_token=TOKEN_CHARS,
  extra_tokens_per_message=4)`, `TOKEN_CHARS = 3`. Bütün kullanıcılar bunu kullanır:
  - `engine.py:197` sabit kısım: `TOKEN_COUNTER([SystemMessage(system_prompt)], tools=tool_schemas)`. Ayrı
    `estimate_tokens(json.dumps(...))` kalkar.
  - `engine.py:205` (`total_tokens(messages) > room`) ve `:213` (ek bütçesi; karakter dönüşümü
    `* TOKEN_CHARS`).
  - `harness.py:271-272` (`BudgetEdit` / `compact_tool_results`) ve `harness.py:288`
    (`ContextEditingMiddleware.token_counter`).
  - `context_summary.py:58` (`SummarizationMiddleware.token_counter`).
  - `chat_service.py:59`.
  - `tool_setup.py:271` (araç şeması maliyeti: `TOKEN_COUNTER([], tools=[schema])`; `+ 20` adlı sabit olur).
- **Son soru korunur:** `trim_messages` yalnızca geçmişe uygulanır.
  - `fit_history(messages, budget)`: `question = messages[-1]`, `rest = budget - TOKEN_COUNTER([question])`.
  - `kept = trim_messages(messages[:-1], max_tokens=max(0, rest), token_counter=TOKEN_COUNTER, strategy="last",
    allow_partial=False)`. `start_on` / `include_system` verilmez; sonuç bugünkü gibi bitişik bir sondur.
  - Dönüş: `messages[len(messages) - 1 - len(kept):]`, yani özgün dict'ler; düşen sayı `len(messages) - 1 -
    len(kept)`.
- **dict ↔ mesaj dönüşüm noktası:** motor iletileri OpenAI dict biçiminde tutar (`engine.py:202-216` dict ekler,
  `history_count` sayar).
  - Dönüşüm yalnızca sayım içindedir: `count_tokens_approximately` ve `trim_messages` dict'i kendileri
    `convert_to_messages` ile çevirir.
  - Kırpma sonucu `BaseMessage` olarak geri alınmaz; özgün dict'ler indeksle seçilir.
  - Çerçeve tarafında (`BudgetEdit`, ara katmanlar) `BaseMessage` doğrudan sayılır. `to_openai` dönüşümü
    (`gateway_model.py:114`) sayım için kalkar.
- **Beklenen değerler değişir (açıkça kabul):** sayıcı rol adını ve `repr(tool_calls)`'ı da sayar.
  - `tests/modules/harness/test_context_budget.py`: `estimate_tokens("x"*300) == 100` testi kalkar. 300 karakterlik
    soru 104 → 106 token, 6000 karakterlik araç çıktısı ~2004 → ~2006 token. `fit_history(budget=1500)` ve
    `compact_tool_results(budget=3000)` beklenen düşen / kısaltılan sayıları yeniden hesaplanır.
  - `budget=10` ile "soru her koşulda gider" testi değişmeden geçer.
  - Değişen her beklenen değer commit iletisinde eski → yeni olarak listelenir. Etkilenebilecek diğer testler:
    `test_harness.py`, `test_agent_runner.py`, `tests/db/test_assistant_runs.py` (`context_tokens`).
- **Harness dışı:**
  - knowledge parçalama oranının değeri korunur (3.5). Yalnızca ad tekleşir:
    `chunking.py:20 CHARS_PER_TOKEN` → `CHUNK_CHARS_PER_TOKEN`. Parça boyu değişmez; RAG değişikliği değildir.
  - connections `litellm_mcp.py:191` (`len // 3 + 20`) adlı sabitlere geçer (`SCHEMA_CHARS_PER_TOKEN = 3`,
    `TOOL_OVERHEAD_TOKENS = 20`), değer korunur.

### 8. Kopyalar (kod standardı 8, 2-Keycloak, 5-approved_mcp; bulgu 7, 9)

Her grubun sahibi ve hazır çözüm notu §F ve §G'de. Gruplar:
- group-refs SQL ×5;
- rag istemcisi ×2 (B3 yolu, `org_token` farkı korunur);
- kanonik sha256 ×6 (çıktı bayt bayt aynı);
- metin temizleme ×19;
- işçi ana döngüsü ×4;
- JWKS ×2;
- Keycloak belirteç alma ×2 (`keycloak_realms.py:95-122`, `keycloak_realm_admin.py:35-65`);
- `Idempotency-Key` ×3 ve doğrulamasız okuma (`apps/portal_api/api/harness/tasks.py:224-226`);
- conversations `_user_id` ×3 (`conversations.py:240`, `attachments.py:99`, `feedback.py:127`);
- `approved_mcp` ×2 (`studio/services/checks.py:50`, `conversations/services/chat_calls.py:262`).

Ek kurallar:
- Görev tetiğindeki `Idempotency-Key` artık doğrulanır (8–200 karakter). Kısa anahtar 422 döner; bu bir sözleşme
  değişikliğidir (docs/03 görev tetiği, değişiklik notu).
- Taban: S7 **boşalır**. Tek istisna §E'de.

### 9. İş akışı örnekleri ve boşaltarak dağıtım (kod standardı 9; bulgu 1, ADR-096)

**Kapsam:** 9 iş akışı dosyasındaki `global` + `bind()` kalıbı:
- `connections/workflows/team.py`, `evaluation/workflows/eval.py`;
- `harness/workflows/{runs,tasks,webhook}.py`, `knowledge/workflows/ingest.py`, `platform/workflows/notify.py`,
  `voice/workflows/{batch,call}.py`.

Kayıt 8 dosya sayıyordu; `knowledge/workflows/ingest.py:36` de aynı kalıpta. Ayrıca `knowledge/domain/chunking.py:28`
ve `evals/search/run_long.py:165` `global` deyimleri var. Ölçüm deneyi için üst sınır `chunk(..., max_tokens=)`
parametresine geçer; `limits()` bağlam yöneticisi kalkar.

- **(a) Açık adlar:**
  - Her sınıf `@DBOS.dbos_class(class_name=<sahibin sözleşmesindeki sabit>)` alır, ör. `"harness.runs"`.
  - Her iş akışı bugünkü `name=` değerini korur; 33 dekoratörün hepsi zaten adlı.
  - Her adım `@DBOS.step(name=...)` ile bugünkü kayıtlı adını (bugünkü işlev adı) açıkça taşır.
  - Sınıf, `DBOSConfiguredInstance`'tan türer ve `config_name = durable.INSTANCE_NAME` (`"default"`) alır. Süreç
    başına sınıf başına tek örnek vardır.
- **(b) Eski satırlar: kuyruğu boşaltıp dağıt (TL kararı).** Neden gerekli: DBOS, kurtarma ve kuyruktan alma
  sırasında örneği yalnızca `config_name` doluysa ekler (`dbos/_core.py:1284-1300`). Bugünkü `ENQUEUED`, `DELAYED`
  ve `PENDING` satırlarında bu alan NULL. `DBOS.patch_async` bunu çözmez, çünkü satır iş akışı gövdesine hiç
  girmez. Mekanizma:
  1. `infra/host/affected.py (DZ1 A7 adı)`, `PREV..HEAD` aralığında `infra/host/drain-required` işaret dosyası (tek satır
     gerekçe) değiştiyse `PLAN_DRAIN=1` verir. `update.sh --drain` aynı adımı elle zorlar; `--clean`'de atlanır
     (veri silinir). Adım 9'un commit'i bu dosyayı değiştirir.
  2. `update.sh` **"Çekirdek"ten (`make up`) sonra ve "Veritabanı göçleri"nden önce**, hiçbir **çalışan** uygulama
     konteyneri değişmeden "Kuyruk boşaltma" adımını çalıştırır (gerekçe: göçten önce). `traefik` `profiles: [app]`
     taşır ve `depends_on` yalnızca `portal`, `portal-api`, `ops-api`'dir. `make up-app` durdurulmuş Traefik'i de
     başlatır; bu, agent-service / rag-service / voice-service / voice-agent'ın eski konteynerleri yenilenmeden dış
     girişi açabilir (denetmen DZ4 sürüm 5 kaydı). Bu yüzden **`PLAN_DRAIN=1` iken açılış her zaman aynı adımdaki
     bakım penceresinden geçer** (`PLAN_DRAIN=1` → `PLAN_MAINTENANCE=1`; mekanizma aşağıda "(b′) Bakım penceresi",
     denetmen DZ4 sürüm 8 kaydı, yol a). Sıra: Plan → Yedek → Traefik üretim ayarı → Çekirdek → **Kuyruk boşaltma** →
     **Bakım penceresi** → göçler → kasa → `make up-app` → zamanlamalar. Boşaltma sırasında biten işlerin sonuçları
     pencere içindeki yedekte bulunur.
     - **Komut yeni imajdan koşar (v2 bulgu 1-a, tek sunucu güncellemesi):** çalışan ops-api eski koddur ve
       `jobs drain`'i tanımaz. Bu yüzden önce yalnızca backend imajı kurulur (`dc build ops-api` →
       `hisar-backend:local`). Çalışan konteynerler yeniden yaratılmadığı için eski imaj kimliğiyle çalışmayı
       sürdürür; yeniden başlama politikası da konteyneri yeniden yaratmaz. Komut tek seferlik konteynerde koşar:
       `make jobs-drain` → `$(COMPOSE) run --rm --no-deps -e HISAR_OPERATOR=… ops-api python -m apps.ops_api.cli
       jobs drain`. Konteyner ops-api'nin ağını, AppRole'ünü ve kasa kimliğini kullanır. İki aşamalı dağıtım
       (önce komut, sonra dönüşüm) seçilmedi (uygulayanın seçimi, plan onayında TL'ye gösterilir).
     - **Paylaşılan etiket geri alınır (v3 bulgu 1, yol b):** dokuz backend servisi `hisar-backend:local`
       etiketini paylaşır; `dc build ops-api` bu etiketi yeni imaja taşır. Eski imaj kimliği için **tek kayıt:** güncellemede ilk derlemeden ((b′) madde 1'deki
       `dc --profile app build` ya da bu adımdaki `dc build ops-api`, hangisi önceyse) **önce bir kez**
       `docker image inspect --format '{{.Id}}' hisar-backend:local` ortak durum dosyasına (`infra/.drain-state.json`)
       yazılır; sonraki derlemeler bu kaydın üzerine yazmaz (DZ4 sürüm 6 kaydı); `drain_restore`
       başarısız yolda `docker tag <eski kimlik> hisar-backend:local` ile etiketi geri alır. Böylece sonraki
       `compose up` (`make up-app-nobuild`, elle yeniden yaratma, `sandbox-image` içindeki `docker save`) boşaltma
       olmadan yeni kodu devreye almaz. Etiket yalnızca boşaltma başarılı olunca `make up-app` ile yeni kodda kalır.
       `tests/test_update_plan.py`: `PLAN_DRAIN=1` yolunda boşaltma başarısız kılınır; `docker tag` argümanı
       `dc --profile app build`'den önce okunan kimliktir.
     - **Durum dosyasının yaşam döngüsü (denetmen sürüm 7 kaydı; boşaltma ve (b′) bakım penceresi yollarının
       ortak kaydı):** (a) `infra/.drain-state.json`, `PLAN_DRAIN=1` ya da `PLAN_MAINTENANCE=1` yolunun başında, ilk
       derlemeden önce oluşturulur. (b) Güncelleme başarıyla bitince — `make up-app`, zamanlamaların sürdürülmesi ve
       `list_schedules` doğrulamasından sonra — silinir. (c) Güncellemenin başında dosya zaten varsa önceki bir
       güncelleme yarım kalmıştır: betik hiçbir şey değiştirmeden çıkış ≠ 0 ile durur, dosyadaki imaj kimliğini ve
       duraklatılmış zamanlamaları gösterir; operatör ya önce geri yüklemeyi tamamlar ya da `update.sh
       --resume-drain-state` ile aynı kaydı bilerek kullanır. (d) `update.sh --clean` (temiz kurulum) dosyayı siler.
       `tests/test_update_plan.py` ölçer: başarılı yolda dosya silinmiş; başta dosya varken çıkış ≠ 0 ve hiçbir
       `dc` / `docker` / `make` çağrısı yok; başarısız yolda dosya korunmuş; `--clean`'de silinmiş.
     - **Hata dalı (v2 bulgu 1-b):** adım bir `trap` içinde koşar:
       `trap 'drain_restore' ERR EXIT` (adım bitince kaldırılır). `drain_restore` her koşulda çalışır: süre dolması,
       bilinmeyen alt komut, bağlantı hatası, `set -e` çıkışı, Ctrl-C. Durum dosyası varsa zamanlamaları
       `jobs resume-schedules` ile (yine `compose run --rm`) sürdürür, `dc start traefik` ile dış girişi açar ve
       sıfırdan farklı çıkışı korur. Boşaltma başarıyla bitince `trap`, (b′) madde 3'ün başında tek deyimle
       `maintenance_restore`'a devredilir (arada `trap`'siz an yok). `PLAN_DRAIN=1` her zaman pencereyi açtığı için
       eski "`make up-app` sonrası ikinci `trap`" kurulmaz; durdurmadan sonraki hatalar `maintenance_restore`'undur.
     - Önce `dc stop traefik` ile dış giriş kapanır: kullanıcı isteği, gelen tetik ve genel API yeni iş açamaz.
     - Sonra `jobs drain` komutu (`DBOSClient`, public API) çalışır:
       - `list_schedules` ile zamanlamaları okur, `pause_schedule` ile her birini duraklatır; listeyi
         `secrets/` dışındaki bir durum dosyasına (`infra/.drain-state.json`, `.gitignore`) yazar.
       - Çalışan işçiler bekleyen ve süren işleri bitirir. Bu sırada içeriden doğan alt işler ve outbox olayları da
         kuyruğa girer ve biter.
  3. **Doğrulama:** `list_workflows_async(status=["ENQUEUED", "PENDING", "DELAYED"], load_input=False,
     load_output=False)` 5 sn arayla okunur. Boş dönünce "kuyruk boş" yazılır ve güncelleme sürer.
     - Süre (`JOBS_DRAIN_TIMEOUT_S`, K7) dolarsa kalan işler listelenir: iş akışı adı, kuyruk, durum, kimlik öneki,
       `DELAYED` işlerde başlama zamanı (operatör pencereyi buna göre seçer); girdi yok (§2). Zamanlamalar sürdürülür, Traefik açılır, betik `exit 1` ile durur ve "hiçbir uygulama servisi
       değişmedi" yazar.
  4. Güncelleme sonunda (`make up-app` sonrası) duraklatılan zamanlamalar `resume_schedule` ile sürdürülür, Traefik
     açılır. Denetim adımı `list_schedules` ile hepsinin etkin olduğunu doğrular. Duraklatılmış zamanlama yeniden
     açılışta duraklı kalır (`apply_schedules` upsert'i durumu korur, `_sys_db.py:6695`); sürdürme bu yüzden açık
     bir adımdır.
- **(b′) Bakım penceresi mekanizması (denetmen DZ4 sürüm 8 kaydı, yol a; TL kararı 2026-11-22 "12a bakım
  penceresi"; DZ5 sürüm 8'in 12a-1 metninden taşındı).** Göçten önce bütün uygulama servisleri durur, sonra göç ve
  yeni kod gelir. Bu mekanizma adım 9'a aittir; DZ5 12a-2 yalnızca kendi işaret dosyası değişikliğiyle kullanır.
  - **Dağıtımda var olma koşulu:** adım 9'un commit'i `infra/host/drain-required`'ı değiştirir ve pencere kodu
    (`affected.py`, `update.sh`, testler) **aynı commit'te** gelir. Sunucu `PREV..HEAD`'i çekip `update.sh`'i yeni
    sürümüyle baştan çalıştırdığı için (`exec … update.sh`, bugünkü `GUNCELLE_PREV` yolu), işaret dosyasının
    değiştiği güncellemede pencere kodu zaten mevcuttur. Koşul: `drain-required` ya da `maintenance-required`
    değişikliği, pencere kodunu içeren commit'ten önce olamaz. `test_update_plan.py` bunu depoda denetler: işaret
    dosyalarını değiştiren ilk commit, `update.sh`'te `PLAN_MAINTENANCE` dalını içeren commit'ten eski değildir.
  - **Adlar:** adım 9 yeni değişkenleri İngilizce adla ekler (`PLAN_DRAIN`, `PLAN_MAINTENANCE`, `drain_restore`,
    `maintenance_restore`, `tag_restore`). Mevcut Türkçe adlar (`TAM`, `TEMIZ`, `kok_var`, `PLAN_UYGULAMA` …) adım
    10'da çevrilir; adım 9 onlara dokunmaz.
  - **İşaret dosyası** `infra/host/maintenance-required` (tek satır gerekçe). `infra/host/affected.py`, `PREV..HEAD`
    aralığında bu dosya değiştiyse `PLAN_MAINTENANCE=1` verir; `drain-required` değiştiyse `PLAN_DRAIN=1` ile birlikte
    `PLAN_MAINTENANCE=1` de verir. `update.sh --maintenance` aynı adımı elle zorlar; `--clean`'de atlanır (veri
    zaten sıfırdan).
  - **`update.sh` içindeki yer:**
    - Plan → Yedek (pencere dışı, ek güvence olarak kalır) → Traefik üretim ayarı → Çekirdek.
    - Pencere `make up`'tan sonra, göçten önce açılır. `traefik` `profiles: [app]` taşır, `make up` onu başlatmaz.
      Traefik'i yeniden başlatan `make up-app`'tir; pencerede bütün uygulama servisleri durdurulduğu için Traefik
      açıldığında yalnızca yeni kod vardır (denetmen DZ4 sürüm 5 kaydı).
    - Sonrası: (boşaltma, `PLAN_DRAIN=1` ise) → **Bakım penceresi** → `db-service-roles` + `migrate` →
      `bao-bootstrap` → `make up-app` → Traefik açılır → (boşaltma varsa) zamanlamalar sürdürülür.
    - Normal "Uygulama" adımı bakım yolunda ayrıca çalışmaz.
  - **Adımlar, `PLAN_MAINTENANCE=1` iken:**
    1. **Ön derleme.** Eski imaj kimliği ortak durum dosyasına yazıldıktan sonra (tek kayıt, yukarıda), yeni uygulama
       imajları ve sandbox imajı eski kod çalışırken derlenir (`dc --profile app build`, `make sandbox-image`).
       Böylece pencere derleme süresi kadar uzamaz.
    2. `PLAN_DRAIN=1` de varsa önce "Kuyruk boşaltma" çalışır (işçiler açıkken). Boşaltma Traefik'i zaten kapatır.
    3. **Durdurma.** Traefik kapalı değilse `dc stop traefik`, ardından `dc --profile app stop` (portal-api, ops-api,
       işçiler, voice-agent …). Postgres, Redis, Keycloak ve OpenBao açık kalır. "Uygulama servisleri durdu; göç eski
       kod çalışmadan uygulanacak" yazılır.
    4. **Pencere içinde yedek** (durdurmadan sonraki yazımsız an) → `db-service-roles` + `make migrate` →
       `bao-bootstrap` → `make up-app` → Traefik açılır. Boşaltma da yapıldıysa zamanlamalar sürdürülür ve
       `list_schedules` ile doğrulanır.
       - Uygulama imajları 1. maddeden önbellekten gelir. Sandbox imajı da 1. maddede, pencere dışında
         `make sandbox-image` ile kurulur.
       - `up-app` sandbox imajını ve küme adımlarını da içerir; `up-app-nobuild` bunları atlardı.
       - `bao-bootstrap` bugünkü koşuluyla çalışır: yalnızca kök belirteci varsa (`kok_var`, adım 10 sonrası
         İngilizce adıyla). Kasa yapılandırması değiştiyse ve kök yoksa betik "Plan"da, hiçbir şey değişmeden zaten
         durur (`PLAN_KASA` dalı); pencere hiç açılmaz.
  - **Hata dalları ve `trap` devri:** eski imaj kimliği her yolda ortak durum dosyasındaki tek kayıttan gelir.
    - **1.–3. madde arası, boşaltma yoksa:** adlı `trap 'tag_restore' ERR EXIT`. `tag_restore` yalnızca etiketi geri
      alır (`docker tag <eski kimlik> hisar-backend:local`). Servisler eski kodla çalışmayı sürdürür; Traefik ve
      zamanlamalara dokunulmaz, çünkü hiçbiri kapatılmamıştır.
    - **1.–3. madde arası, boşaltma yolunda:** `drain_restore` (etiket + Traefik + zamanlamalar, aynı kayıt).
    - **3. maddeden itibaren** (durdurma, yedek, göç, kasa, açılış): `trap 'maintenance_restore' ERR EXIT`, tek
      deyimle `tag_restore`'un ya da `drain_restore`'un yerini alır; 4. madde başarıyla bitince kaldırılır.
      `maintenance_restore` şunları yapar:
      - Etiketi tek kayda geri alır.
      - `dc --profile app stop` ile servisleri **kapalı tutar** (Traefik de app profilinde). `make up-app`'in
        `compose up` kısmı geçip sandbox küme adımı başarısız olduysa açılmış olan yeni konteynerler de durur; çalışan
        konteyner ile etiket ayrışmaz.
      - Traefik ve zamanlamalar **açılmaz** (yarım göçlü veritabanında iş yürümesin).
      - "geri alma: docs/08 › Geri alma" yazar (downgrade + önceki imaj, yine pencere içinde).
  - **Durum dosyası:** `infra/.drain-state.json` boşaltma ve bakım penceresi yollarının ortak kaydıdır. Yaşam
    döngüsü (a)–(d) yukarıda: `PLAN_MAINTENANCE=1` yolunda da ilk derlemeden önce oluşturulur, başarıda silinir,
    başta varsa betik durur (`--resume-drain-state`), `--clean` siler.
  - Süren DBOS iş akışları durdurmada kesilir, açılışta yeni kodla kurtarılır. Sınıf / iş akışı adı değiştiren
    güncellemede (bu adımın kendisi) boşaltma aynı güncellemede önce çalışır.
  - **Testler** (`backend/tests/test_update_plan.py`; sahte `dc` / `make` / `docker` çağrı günlüğüyle):
    - **Sıra:**
      - `make up-app`'ten önce `dc --profile app stop` var.
      - Traefik'i başlatan ilk çağrı (`make up-app` dahil) uygulama servisleri durdurulduktan sonra.
      - `dc stop traefik` ile `make up-app` arasında `dc start traefik` ya da `make up` yok.
      - `bao-bootstrap` `up-app`'ten önce.
      - Hem `PLAN_DRAIN=1` hem yalnızca `PLAN_MAINTENANCE=1` yolunda ölçülür.
    - **İşaret dosyaları:**
      - `maintenance-required` değişince `PLAN_MAINTENANCE=1`, değişmeyince 0.
      - `drain-required` değişince ikisi de 1.
      - `--clean`'de atlanır.
      - Commit sırası koşulu (yukarıda). CI'da ölçülebilmesi için backend pytest işinin checkout adımına
        `fetch-depth: 0` eklenir (`.github/workflows/`); test sığ klonda (`git rev-parse --is-shallow-repository`
        → `true`) atlanmaz, hata verir (denetmen DZ4 sürüm 9 kaydı).
    - **Hata dalları:**
      - Durdurmadan önce, boşaltma yokken hata: yalnızca `docker tag <1. maddeden önce okunan kimlik>` çağrılır;
        `dc --profile app stop`, `dc start traefik`, `resume-schedules` çağrılmaz.
        Bu yolda hiçbir servis kapatılmadığı için `tag_restore` sonunda durum dosyası silinir (sonraki güncelleme
        `--resume-drain-state` istemez); test dosyanın silindiğini ölçer.
      - Yedek hatası: `docker tag <eski kimlik>` çağrılır, ardından `dc --profile app stop`; `dc start traefik` ve
        `resume-schedules` çağrılmaz; çıkış ≠ 0.
      - Aynı ölçüm "`make up-app` hata verince" dalında da yapılır.
      - Durum dosyası başarıda silinmiş, hatada korunmuş.
    - `bash -n update.sh`; yerelde `update.sh` kuru akışıyla adım sırası.
  - **Belge:** docs/08 › Dağıtım akışı ve › Geri alma; docs/16 "Sürüm yükseltme". İçerik:
    - bakım penceresi adımı ve ne zaman açıldığı (işaret dosyaları; `drain-required` pencereyi de açar);
    - süre: derleme hariç durdurma + yedek + göç + açılış;
    - kullanıcıya etkisi: `dc stop traefik` dış girişin hepsini kapatır; portal, ops, Keycloak giriş sayfaları, genel
      `/v1` API ve gömülü sohbet erişilemez;
    - `bao-bootstrap`'ın `kok_var` koşulu;
    - `.drain-state.json`'ın iki yolun ortak kaydı olduğu ve yaşam döngüsü.
  - **Gecikmeli ve uzun bekleyen işler:** gece penceresini bekleyen toplu ses işi (`DELAYED`,
    `batch_service.py:114-115`) ve dayanıklı uykudaki webhook yeniden denemesi (`webhook.py:48`) boşaltmayı uzatır.
    Süre içinde bitmezlerse 3. maddedeki ret yolu işler. Operatör pencere dışında yeniden dener (K7).
  - docs/16 "Sürüm yükseltme" ve docs/08'e boşaltma adımı. ANAYASA §8 DBOS satırı §0.1'de (ADR-096).
- **(c) Üretici tarafı: port değişmez (B5).** `Job` / `Jobs` / `Subscription` imzası aynı kalır.
  - Sahibin sözleşmesi `WORKFLOW_CLASSES: Mapping[str, str]` (iş akışı adı → DBOS sınıf adı) yayımlar.
  - `durable.make_client(url=None, *, instances=...)` bu eşlemeyi tutan ince bir istemci döner. Bugün 9 çağrı yeri
    var; hepsi `apps/` bağlamasında ve her süreç kuyruğa koyduğu sözleşmelerin eşlemesini verir.
  - `DbosJobs.enqueue` eşlemeden `class_name` ve `instance_name=INSTANCE_NAME` ekler
    (`dbos/_enqueue_options.py:60-61,180-183`). Eşlemede olmayan iş akışı adında `LookupError` verir; iş sessizce
    yanlış biçimde kuyruğa girmez (`JobEvents`'in "abonesi yok" ilkesiyle aynı).
  - Eksik eşleme dağıtımdan önce yakalanır: `tests/test_workflow_wiring.py` her süreç için bağlamanın kuyruğa
    koyabileceği bütün iş akışı adlarını (`Job` üreten yardımcılar, `*_SUBSCRIPTIONS`) toplar. Hepsinin o sürecin
    `make_client(instances=)` eşlemesinde olduğunu ve her eşleme girdisinin bir `@DBOS.dbos_class` sınıfının iş
    akışına karşılık geldiğini doğrular. `LookupError` yalnızca son savunmadır.
  - Zamanlanmış işler (`durable._register`) modül işlevi olarak kalır, `DbosJobs`'tan geçmez.
- **(d) Launch öncesi örnek kurulumu:** `durable.launch(app, engine, queues, schedules, instances=(...))`. Örnekler
  bağlamada, servis fabrikasıyla `launch` çağrısından önce kurulur ve `launch`'a verilir. Kurulum sırası tek başına
  güvencedir: örnek `DBOSConfiguredInstance.__init__` içinde kaydolur (`dbos/_dbos.py:309-320`). Bu, DBOS'un
  uyarısının karşılığıdır: "All configured instances should be instantiated before DBOS is launched"
  (`dbos/_dbos.py:314`). Üretim kodu DBOS'un iç kayıt defterine (`_registry.instance_info_map`) dayanmaz;
  kayıt yalnızca testte doğrulanır. "Bağlanmadı"
  denetimleri kalkar: örnek, kurucuda bağımlılığını alır.
- **Testler** (`tests/db/test_recovery.py`, gerçek Postgres):
  - Örnek iş akışı `DbosJobs` ile (eşlemeli) kuyruğa girer, işçi adımın ortasında "ölür", aynı executor kimliğiyle
    yeniden açılır. İş `config_name` üzerinden doğru örnekte kurtarılır; tamamlanmış adım yeniden koşmaz.
  - Eski biçimde (sınıf / örnek adı olmadan) kuyruğa girmiş satır yeni kodda kurtarılamaz. Bu, DBOS kaynağındaki
    davranışı sabitler ve boşaltmanın gerekçesidir. `jobs drain` bu satırı "boş değil" olarak raporlar ve süre
    dolunca sıfırdan farklı çıkış verir.
  - Eşlemesiz iş akışı adında `DbosJobs.enqueue` → `LookupError`.
  - `tests/test_update_plan.py`: işaret dosyası değişince `PLAN_DRAIN=1` (ve `PLAN_MAINTENANCE=1`), değişmeyince 0;
    bakım penceresi testleri (b′)'de.
  - `tests/test_update_plan.py` (v3 bulgu 1): başarısız dalda `hisar-backend:local` etiketinin eski imaj kimliğine
    geri alındığı (sahte `docker tag` çağrısı) ölçülür.
  - `tests/test_update_plan.py` (v2 bulgu 1-c): boşaltma adımı sahte `dc` / `make` ile koşar ve komut başlarken
    hata verir (bilinmeyen alt komut). Beklenen: `dc start traefik` çağrıldı, `resume-schedules` çağrıldı, çıkış ≠ 0.
    Aynı test süre dolması dalında da Traefik'in açıldığını ölçer. `up-app` hatası dalı (b′)'nin
    `maintenance_restore`'una düşer: Traefik açılmaz (yukarıda).
  - `jobs drain` birim testi: zamanlamalar duraklatılır ve süre dolunca sürdürülür; `DELAYED` işin başlama zamanı
    raporda.
  - Örneğin `launch`'tan önce kayıtlı olduğu testte doğrulanır (`instance_info_map`, yalnızca test).
- **Aynı boşaltmalı dağıtıma bağlanan ad değişiklikleri** (satır kalmadığı için güvenli):
  - kuyruk adlarının birleştirilmesi (kod standardı 11, K6);
  - `EVAL_WORKFLOW = "studio.eval"` → `"evaluation.eval"` (`evaluation/contract/core.py:20`).
  - DBOS uygulama adları değişmez.
- Taban: PLW0603 **boşalır**. Ruff bugün 8 öğe sayıyor; `global` deyimi 10 tane, `evals` dahil 11.

### 10. Soyutlama, katman ve adlandırma (kod standardı 11, 12; backend 2, 5, 7, 15)

- **`harness/services/engine.py:122-400` `run`:** 279 satır, 17 parametre. Koşu kurulumu adlı adımlara bölünür: araç
  seçimi, bellek, bağlam bütçesi, ekler, katmanlar, grafik. Alt asistan parametreleri (`depth`, `resuming`,
  `nested` …) tipli değer nesnesine (`SubRun`) toplanır. `__init__`'teki `members: Any = None` ve `sink=None`
  tiplenir.
- **`connections/services/mcp_service.py:60 connect`** (84 satır) adımlara bölünür. Kimlik kipi dalları adım 5'teki
  `McpConnection` yöntemlerine iner. **`harness/services/agent_runner.py:306 _stream_events`** (81 satır) olay türü
  başına işleyicilere bölünür.
- **Adaptör adları (S11):** harness'taki 8 `Db*` / `*_db.py` → `Pg*` / `pg_*.py` (`runs_db.py:61 DbRunStore`,
  `idempotency_db.py:13 DbRunIdempotency` …). `connections/adapters/pg_bridge_store.py:31 DbApiStore` →
  `PgApiStore`.
- **Domain açık listesi (backend 2):**
  - Ayrıştırıcıların yalnızca dış kütüphane çağıran dosyaları `knowledge/adapters/parsers/`'a taşınır:
    `office.py` (`docx`, `openpyxl`, `pptx`) ve `pdf.py` (`pdfplumber`, `pdfminer`). Bu, §8'deki "ayrıştırıcı kayıt
    defteri"dir.
  - Saf parçalar domain'de kalır: `structure.py`, `headings.py`, `text.py` (yalnızca stdlib). Ayrıştırıcıları
    yalnızca `adapters/document_reader.py` çağırdığı için port gerekmez.
  - `harness/domain/subtask.py:11`'deki pydantic `SubTaskResult` → `harness/services/subtask_tool.py`.
  - `marketplace/domain/package.py:17`'deki `langchain_core.utils.mustache` doğrulaması → `marketplace/services/`.
  - Domain açık liste tabanı **boşalır**.
- **`services → adapters` (backend 5):** `api_connections_service.py:22` `parse_spec_text`'i doğrudan import
  ediyor. Bunun yerine `SpecReader` portu kullanılır, `openapi_reader` adaptörü bağlamada enjekte edilir. DZ2 A3
  tabanı boşalır.
- **DZ2 services açık listesinin kalan tabanı:** `platform/services/org_tokens.py`'deki `jwt` imzalama
  `platform/adapters/`'e taşınır ve port arkasına girer. `platform/services/{provisioning,login}.py`'nin
  `hisar_core.org_token` kullanımı bağlamada enjekte edilen porta geçer. DZ2 sürüm 2 bunu DZ4 adım 10'a bırakıyor.
- **Bağlama (backend 15):** `apps/ops_api/commands/realms.py:15`'teki `PgOpsDirectory` kurulumu `ops_dependencies`'e
  taşınır. `apps/portal_api/main.py create_app` yaşam döngüsü, ara katman ve yönlendirici kurulumu olarak adlı
  işlevlere bölünür.
- **Adlandırma (kod standardı 11):**
  - Logger adı `"hisar.<alan>"` olur (85 yerde böyle, `__name__` 9 yerde). 9 `getLogger(__name__)`
    (`apps/portal_api/api/platform/security.py:19`, `hisar_core/vault.py:25`, `hisar_core/vault_files.py:30`, `harness/services/agent_sources.py:23`,
    `platform/adapters/keycloak_realm_admin.py:18`, `keycloak_realms.py:29`, `platform/services/provisioning.py:13`,
    `signup.py:14`, `users.py:19`) geçer. Kural §4.3'e yazılır (§0.1, ADR-097) ve testle (AST) sabitlenir.
  - Testlerdeki ölü `.repositories` önekleri silinir (`tests/test_architecture.py:74`, `tests/test_modules.py:198, 268`;
    katman anayasadan kalktı, ADR-097). Davranış değişmez, mimari testler yeşil kalır.
  - `Repository` / `Store` soneki: Protocol ve adaptör aynı soneki taşır (dosya içi tutarlılık). Yeniden adlandırma
    yalnızca aynı rolde iki sonekin karıştığı modülde yapılır.
  - `repositories/` dizini: K5.
- **DZ3 teslim kaydından (2026-11-23):**
  - `modules/sandbox/contract.py:136` `Sandboxes.browser_endpoint` sözleşmede eşzamanlı (`def`), uygulama
    (`HttpSandboxes`) ve tüketici (`BrowserTools`) async: imza `async def` olur, sahte
    (`tests/contracts/sandbox/fakes/`) aynı commit'te (B8; tek tüketici olduğu için takma ad gerekmez).
  - `modules/connections/adapters/pg_mcp.py:172` `save_catalog` docstring'i "değişen araç sayısı" diyor, kod yeni
    eklenen araç sayısını dönüyor: docstring koda uydurulur, `changed` değişkeni `inserted` olur (dönüşü kullanan yok; davranış değişmez).
- **FBT (kod standardı 12):** konumsal bool parametreleri anahtar-sözcüğe (`*,`) çevrilir. Bu, veri taşıyan bool'ları
  da kapsar; anahtar-sözcük biçimi FBT001 / FBT002'yi karşılar. FastAPI uçlarında da `*` kullanılır.
- **C901 / PLR0915** hedefi §E'de.
- **Sahipsiz ruff tabanları (TL kararı 2026-11-23, "DZ4 adım 10'a ekle"; DZ2 adım 3 ölçümü,
  `backend/tests/baselines/ruff_noqa.json`):**
  - Adlandırma `N`: backend N818 10 — istisna sınıfı adları `…Error` sonekine. Dördü sözleşme tipi
    (`inference/contract.py` `EmbeddingUnavailable`, `RerankUnavailable`; `knowledge/contract/core.py`
    `DocumentUnreadable`; `platform/contract/core.py` `PendingApproval`) ve **B8 yoluyla** değişir: (1) yeni `…Error`
    adı eklenir, eski ad takma ad kalır; (2) kullanan modüller ve sözleşme testleri (DZ3 `tests/contracts/<modül>/`
    sahteleri dahil) yeni ada taşınır; (3) takma ad silinir, N818 tabanı boşalır — adım 10 içinde ardışık commit'ler.
    Sözleşme dışı altı ad (`hisar_core/archive.py`, `body_limit.py`, `objectstore.py`, `harness/services/run_result.py`,
    `platform/domain/litellm_gate.py`, `platform/services/notification.py`) tek adımda. tests N801 2; infra N806 6 +
    N803 1.
  - Geniş yakalama `BLE001`: backend 6, tests 3, infra 1 — belirli istisnaya daraltılır ya da `exc_info` ile loglanıp
    yeniden yükseltilir.
  - `evals/` 18: FBT001 8, FBT002 4 (anahtar sözcük), PLR2004 5 (adlı sabit), PLW0603 1 (`run_long.py`, adım 9'un
    `global` kaldırmasıyla birlikte).
  - `infra/` E501 16 ve E741 1 (TL 2026-11-23 "DZ4 adım 10'a ekle"): uzun satırlar bölünür, belirsiz tek harfli ad anlamlı ada çevrilir. Bu 17 satır ruff tabanında sayılmıyor (E501 / E741 seçili değil); doğrulama: `git grep -n "DZ2 taban" -- infra` boş ve `ruff check --config pyproject.toml ../infra` yeşil (RUF100 kalan `noqa`'yı yakalar).
  - `infra/` 43: PLR2004 23, FBT001 5, FBT002 3, N806 6, N803 1, BLE001 1, C901 2, PLR0915 2 (C901 / PLR0915 öğeleri §E
    hedefi gereği bölünür; dört izinli dosya arasında değiller).
  - `tests/` altındaki C901 2 / PLR0915 1 (test yardımcısı bölünür). Hepsi ruff tabanından
  düşer; davranış değişmez, ilgili testler yeşil kalır. Services tabanının dört girdisi yukarıdaki "DZ2 services açık listesinin kalan tabanı" paragrafındaki işle
  aynıdır (tek kez yapılır ve sayılır).

### 11. Tür denetimi ve LangSmith (backend 8, kod standardı 13)

- pyright (DZ2 B3 ile CI'da; hata veren dosyalar `pyright_errors.json` tam eşitlikli tabanında, TL 2026-11-23) önce
  taban dosyalarındaki hatalar düzeltilir (taban boşalır), ardından modül modül strict'e alınır, sıra: `hisar_core` → platform → studio → knowledge →
  connections → harness → conversations → evaluation → voice → marketplace → sandbox / inference → `apps/`. Her
  modül ayrı commit. Düzeltildikçe `type: ignore` kalkar (36 → 0; adım 4 / 5'te kalkanlar düşülür).
- LangSmith kapatma tek yerde: Compose'da backend imajını kullanan her servisin ortak ortam bloğu (`LANGSMITH_TRACING`,
  `LANGCHAIN_TRACING_V2` = `"false"`; bugün `compose.yml:666-667,715` yalnızca bazı servislerde). Python'daki ortam
  yazımları (`apps/agent_service/main.py:4-5`, `runs_worker.py:13-14`) kalkar (S9).
  - Test (`tests/test_compose_hardening.py` yanında): backend imajlı her serviste iki değişken `"false"`.
  - Uygulamada `make up-app`.

## A. Hata kodu karar tablosu (adım 2–3; K1, TL onayıyla)

Kaynak tarama: `AppError(...)` çağrıları ve `("kod", durum, …)` demetleri (AST + `git grep`). Bütün dosya:satır
değerleri HEAD'de yeniden okundu.

| kod | bugün (durum ← yer) | docs/03 | hedef | gerekçe |
|---|---|---|---|---|
| `queue_unavailable` | 503 "kapalı" ← `apps/portal_api/wiring/voice.py:162`, `voice/api/batches.py:34`, `voice/services/batch_service.py:51`; 503 "görüşme kaydı kapalı" ← `voice/api/internal.py:20`; 502 "kapalı" ← `harness/services/run_service.py:149`; 502 "kuyruk hatası" ← `knowledge/adapters/dbos_ingest_queue.py:28` | :1475 502; :1690 503; :2037 durum yok; :2058 502 (Redis, ADR-048; artık DBOS) | **`queue_disabled` 503** ← voice.py:162, batches.py:34, batch_service.py:51, run_service.py:149. **`queue_unavailable` 502** ← dbos_ingest_queue.py:28. `voice/api/internal.py:20` → **`call_records_disabled` 503** (K1-a). docs/03: :1475 kalır; :1690 ve :2037 → `queue_disabled`; :2058 "kuyruğa (DBOS) yazılamadı" diye düzeltilir. | Aynı kod iki anlam taşıyor; ön yüz metni (`errors.ts:235` "İndeksleme kuyruğuna ulaşılamıyor") toplu ses işinde yanlış. |
| `api_bridge_unavailable` | 503 "kapalı" ← `apps/portal_api/dependencies.py:307,315`; 502 ← `connections/adapters/bridge_client.py:32`; dinamik ← `:38` | :836 "502/503"; :1483 503 | **`api_bridge_disabled` 503** ← dependencies.py:307,315. **`api_bridge_unavailable` 502** ← bridge_client.py:32 ve `relay` geri dönüşü. docs/03 :1483 yeni koda, :836 iki koda; 502 satırı eklenir. | İki satır iki durum yazıyor; `errors.ts:109` "ulaşılamıyor" kapalı kurulumda yanıltıcı. |
| `gateway_rejected` | dinamik `r.status_code` ← `harness/adapters/litellm.py:85`; 502 ← `:208` (akış ortası); 400 ← `inference/adapters/litellm_chat.py:62`, `litellm_audio.py:71` | :1659 400; :2086 "LiteLLM'in 4xx'i" | **Sabit 400.** LiteLLM 401/403 → `denied` parametresi: `chat_model_not_allowed` 403 (harness, sohbet), `voice_model_not_allowed` 403 (ses). Akış ortası → **`gateway_unavailable` 502**. 400 ile gelen bütçe aşımı her yerde `budget_exceeded` 429. docs/03 :2086 → 400; :1452 `chat_model_not_allowed` açıklaması genişler. | Harness 401'i aynen aktarıyor (ön yüz oturum düşmesi sanabilir); üç kopya ayrışmış. |
| `gateway_unavailable` | hepsi 502; 9 tanım, 4 mesaj: `connections/adapters/litellm_mcp.py:25`, `harness/adapters/litellm.py:15`, `inference/adapters/litellm_audio.py:15`, `litellm_chat.py:13`, `litellm_models.py:20`, `platform/adapters/litellm_admin.py:17`, `litellm_keys.py:13`, `litellm_usage.py:34,36` | :1277, :1482, :1589, :1659, :2087 502 | Durum aynı. Çekirdek katalogda tek tanım (502, "Model geçidine ulaşılamıyor"). docs/03 :1482 ve :2087 aynı açıklamaya iner. Aynı biçim **`identity_unavailable`** (502; 7 tanım: `hisar_core/org_token.py:54`, `platform/adapters/keycloak_oidc.py:19`, `keycloak_realm_admin.py:19,39`, `keycloak_realm_users.py:20`, `keycloak_realms.py:48`, `apps/portal_api/dependencies.py:105`) için. | Durum doğru, kaynak dağınık. |
| `browser_unavailable` | 409 ← `sandbox/services/agent_sessions.py:100` (alan adı yok / tarayıcı kapalı), `:103` (sandbox sınırı küçük); 502 ← `sandbox/adapters/mcp_relay.py:27`, `harness/adapters/browser_mcp.py:17` | :1505 "409 / 502" | **`browser_not_configured` 409** ← agent_sessions.py:100,103 (kurum ayarı). **`browser_unavailable` 502** ← mcp_relay.py:27, browser_mcp.py:17. K1-b: `agent_sessions.py:99`'daki "kurulumda kapalı" kısmı **`browser_disabled` 503** olarak ayrılır. docs/03 :1505 bölünür; `errors.ts:247` bölünür. | Tek satırda iki durum S4 ile çelişiyor; ön yüz iki ayrı eylemi karıştırıyor. |
| `validation_error` (409) | `connections/services/mcp_service.py:256,258`, `oauth_flow.py:54` | :1476 422 | Yeni **`mcp_identity_mode_mismatch` 409** (mesajlar korunur). docs/03 MCP tablosu (:1323 civarı), `errors.ts`. | Gövde geçerli, çakışan bağlantının kimlik kipi; 422 anlamı bozar. Genel `conflict` kodu açılmaz. |
| `validation_error` (413) | `sandbox/api/sessions.py:123` | :1476 422; `payload_too_large` :1365, :2061 413 | Mevcut **`payload_too_large` 413**. docs/03 :1365 açıklaması genelleşir; `errors.ts:132` genel metin. | Kod zaten var. |
| `validation_error` (litellm-admin) | 400 ← `apps/litellm_admin/main.py:77`; elle gövde `:71` (401), `:83` (403), `request_id` yok | :1476 422 | `hisar_core.errors` gövdesi; **422**. | Tek hata biçimi (docs/03 :2130). |
| `mcp_url_not_public`, `mcp_url_unresolvable` | 422 ← `hisar_core/urls.py:40,42,53`, `:51`; çağıranlar `api_connections_service.py:56,83`, `mcp_identity.py:36`, `mcp_service.py:89`; webhook kopyası `validation_error` 422 ← `harness/domain/webhook.py:28,31,34,39,42`; SSO `sso_url_not_public` 422 ← `platform/domain/sso.py:189,198` | :876, :1323 422 | **`url_not_public` 422**, **`url_unresolvable` 422** (sahibi `hisar_core/urls.py`). Webhook da `url_not_public` döner. K1-e: `sso_url_not_public`. docs/03 :876, :1323, webhook bölümü; `errors.ts:163-166` (eski anahtar bir sürüm eşanlamlı). | "mcp_" öneki REST, OAuth, webhook için yanıltıcı; çekirdekte modül adı. |
| `assistant_not_found` / `not_found` + "Asistan bulunamadı" | `assistant_not_found` 404 ×10; `not_found` 404 ← `apps/portal_api/views/assistant_insights_service.py:23`, `conversations/services/chat_calls.py:81`, `harness/services/tasks.py:255`, `studio/contract/records.py:122`, `studio/domain/assistant.py:45` | `not_found` :1306; `assistant_not_found` :2070 ve diğerleri | Beşi **`assistant_not_found` 404**'e geçer. docs/03 :2070 açıklaması genişler. Ön yüzde `not_found`'a özel dal yok. | §4.2.1 aynı anlam aynı ad; durum değişmez, yalnızca `code`. |
| `api_call_invalid` (403) | 403 ← `connections/services/bridge.py:37` ("Yıkıcı işlem"); diğer 5 kullanım 422 | :836, :1484 422 | Yıkıcı işlem reddi **`mcp_destructive_tool_blocked` 422**'ye geçer (aynı kural `connections/domain/mcp.py:58`; K1-f ad). | Kod tek anlam taşımalı (şema uyumsuzluğu). |
| `sandbox_unavailable` | 503 ← `sandbox/adapters/http_sandboxes.py:32`, `k8s_cluster.py:32`; dinamik ← `http_sandboxes.py:38` | :1512 503 | **502** (K1-c); dinamik aktarım §B. :1512 güncellenir. | Bütün "ulaşılamadı" kodları 502. |
| `speech_unavailable` | 503 "rol yok" ← `voice/services/speech_service.py:45,46,148`, `speakers.py:15`, `apps/portal_api/wiring/voice.py:54`; 503 "ulaşılamadı" ← `inference/adapters/omni_stream.py:23` | :1431, :1656, :1660 503 | **`speech_disabled` 503** ← rol yok; **`speech_unavailable` 502** ← omni_stream.py:23 (K1-d). `batch_service.py:52 TRANSIENT` kümesinde yalnızca `speech_unavailable` kalır. | Kapalıyı yeniden denemek boşuna. |
| `watermark_unavailable` | 503 "tanımlı değil" ← `speech_service.py:47`; 503 "ulaşılamadı" ← `voice/adapters/http_watermark.py:15` | :1442, :1646, :1661 503 | **`watermark_disabled` 503** / **`watermark_unavailable` 502**. | docs/03 iki anlamı tek satırda yazıyor. |
| `voice_engine_unavailable` | 503 ← `inference/adapters/omni_speakers.py:18` | :1441, :1660 503 | **502**. | "Ulaşılamadı" anlamı. |
| `*_limit_reached` ailesi | 409 / 429 / 422, her kod tek durumla | uyumlu | Bu dalgada **değişmez** (bilgi). | Kural ihlali yok. |

## B. Dinamik aktarım için tek kural (adım 2)

`hisar_core/errors.py relay(status: int, body: object, fallback: str, allow: Mapping[str, int]) -> AppError`.
Kullananlar: `connections/adapters/bridge_client.py:38`, `sandbox/adapters/http_sandboxes.py:38`,
`harness/adapters/http_runs.py:78`, `conversations/adapters/agent_client.py:219-244` (`_PASS`, `_mapped`).

| kural | ayrıntı |
|---|---|
| 1. Yalnızca izinli kod aktarılır | İç servisin `error.code`'u çağıran modülün izin tablosundaysa (`allow`: kod → durum; modülde tanımlı, çekirdekte değil, bulgu 10) aktarılır. Değilse ya da gövde okunamıyorsa `fallback` (`api_bridge_unavailable`, `sandbox_unavailable`, `assistant_unavailable`) 502. |
| 2. Durum tablodan alınır | Yukarının `r.status_code`'u kullanılmaz; "her kod tek durum" iç zincirde de korunur. S4 testi `allow` tablolarını da tarar. |
| 3. Yukarının 5xx'i | Her zaman `fallback` 502, gövdede kod olsa bile. |
| 4. Mesaj ve ayrıntı | İç servis mesajı bizim metnimizdir, 200 karakterle kesilip aktarılır. `details` yalnızca `{field, issue}` ve süzülerek. LiteLLM'in ham mesajı hiçbir zaman aktarılmaz. |
| 5. Test | Tanınmayan kod → fallback 502; izinli kod farklı durumla gelse de tablo durumu; 5xx → fallback. |

## C. LiteLLM hata eşlemesinin tek işlevi (adım 2)

`hisar_core/gateway_errors.py`:
- `async send(client, request, *, stream=False) -> httpx.Response`: `TimeoutException` → `model_timeout` 504,
  `HTTPError` → `gateway_unavailable` 502.
- `raise_for_status(r, *, denied: str) -> None`.
- `is_budget(r) -> bool`.

Tek eşleme tablosu, sırasıyla:

| yanıt | sonuç |
|---|---|
| 200 | geçer |
| 401 / 403 | `denied` |
| 429 | `budget_exceeded` (bütçe) ya da `quota_exceeded` |
| 408 / 504 | `model_timeout` |
| bağlam aşımı ipucu | `context_too_long` 400 |
| 5xx | `gateway_unavailable` 502 |
| koruma engeli | `content_blocked` 400 (+ etiket) |
| 400 içinde bütçe | `budget_exceeded` 429 |
| kalan 4xx | `gateway_rejected` 400 (ham mesaj yok) |

Değişen davranış (değişiklik notuna):
- Harness'ta 401 / 403 artık `chat_model_not_allowed` 403 olur. Değişiklik notunda belirtilir: LiteLLM 401'i iptal
  edilmiş ya da engellenmiş müşteri anahtarı anlamına da gelebilir; inference bugün de aynı eşlemeyi yapıyor.
- Kalan 4xx sabit 400 olur.
- 400 ile gelen bütçe aşımı 429 olur.
- Akış ortası hata `gateway_unavailable` olur.

## D. Değer → sınıf tablosu (adım 6; K2, TL onayıyla)

İlkeler:
- modelin bağlamına göre ayarlanan metin / token bütçesi → kısıt;
- kuyruk genelinde paylaşılan kapasite → `_GLOBAL` kısıt;
- süreç içi eşzamanlılık ve zaman aşımı → kurulum ayarı (iki serviste geçiyorsa `CoreSettings`);
- OpenAPI'ye giren sınır, güvenlik sınırı ve dayanıklılık politikası → adlı sabit.

Hiçbir değerin sayısı değişmez; yalnızca kaynak tekleşir.

| değer | bugün (yer, değer) | sınıf | tek kaynak | gerekçe |
|---|---|---|---|---|
| Gömme boyutu | `apps/rag_service/config.py:21` 1024; `apps/ingest_worker/config.py:18` 1024; `harness/services/long_memory.py:28 DIMS = 1024`; göçler 0001:94, 0024:40, 0041:45, 0080:26 `vector(1024)` | kurulum ayarı (modelin özelliği) | Öneri: `infra/models.toml` gömme modeli girdisine `dimensions = 1024` (`[vllm.models."bge-m3"]` :64 ve yerel karşılığı), `catalog(models_file, backend)` üzerinden okunur. Seçenek: `CoreSettings.embedding_dimensions`. İki servis alanı silinir; `DIMS` bağlamada enjekte edilir. | Kurumdan kuruma değişmez (vektörler aynı uzayda). "Ayar = sütun boyutu" testi adım 6'da. |
| LiteLLM istemci zaman aşımı | `hisar_core/config.py:89 litellm_timeout_s = 120.0`; atlayan `apps/rag_service/main.py:51`, `apps/voice_service/main.py:39` `timeout=30.0` | kurulum ayarı | Öneri: `CoreSettings.litellm_short_timeout_s = 30` (rag / voice kısa çağrıları; değer korunur). | Biri ayardan, biri sayıdan. |
| Konuşma zaman aşımı | `apps/portal_api/wiring/voice.py:46 SPEECH_TIMEOUT_S = 120.0`; `apps/voice_service/config.py:11 speech_timeout_s = 120.0` | kurulum ayarı | `CoreSettings.speech_timeout_s`. | İki kaynak. |
| Servisler arası HTTP | `harness/adapters/rag_search.py:28`, `knowledge/adapters/rag_client.py:26`, `connections/adapters/bridge_client.py:29` 30.0; `sandbox/adapters/http_sandboxes.py:27` 30.0 / `:49` 180.0; `connections/adapters/litellm_mcp.py:176` 40; `platform/adapters/litellm_usage.py:32` 20.0 | kurulum ayarı | `CoreSettings.internal_http_timeout_s = 30`, `sandbox_open_timeout_s = 180`. Öneri: `litellm_mcp` (40) ve `litellm_usage` (20) değerleri korunarak kendi adaptörlerinde adlı sabit. | Yerinde sayı (§4.2.3). |
| Sandbox / ops / portal istemcileri | `apps/agent_service/main.py:65`, `runs_worker.py:70` 60.0; `apps/ops_api/cli.py:96,128` 60.0, `:263` 20.0; `apps/ops_api/main.py:62` 60.0; `apps/portal_api/main.py:111` 10.0, `:117` 15.0 | kurulum ayarı | `CoreSettings.sandbox_http_timeout_s = 60`; portal `Settings.http_timeout_s = 10`, `egress_timeout_s = 15`; ops `:263` adlı sabit. | Aynı istemci türü, aynı sayı iki serviste. |
| Yoklama / izleme zaman aşımı | `apps/portal_api/adapters/status_probe.py:23`, `apps/ingest_worker/adapters/gauges.py:13` 3.0; `hisar_core/objectstore.py:30` 5 / 60; `hisar_core/vault.py:77` 10; `platform/adapters/smtp_notifier.py:127,129` 10; `hisar_core/metrics.py:179` 5 | adlı sabit | Kendi dosyasında; `status_probe` ve `gauges` `hisar_core/metrics.py PROBE_TIMEOUT_S`'ten. | Ürün davranışı. |
| Dış REST API çağrısı | `connections/adapters/http_caller.py:54` 20.0 | adlı sabit | `API_CALL_TIMEOUT_S` (connections). | `api_timeout` 504 ile eşleşir. |
| `MAX_COLLECTIONS` | `studio/contract/records.py:20`, `harness/domain/agent.py:8`, `knowledge/domain/search.py:12` = 20 | adlı sabit | **knowledge sözleşmesi** (scratchpad önerisi `hisar_core` idi; studio ve harness knowledge sözleşmesini zaten import ediyor, B6 kataloğu gerekmez). | OpenAPI'ye giriyor (`max_length`). |
| `TOPIC_LIMIT` | `conversations/domain/question_insights.py:15`, `services/question_topics.py:19` = 20 | adlı sabit | domain dosyası; servis import eder. | Modül içi kopya. |
| `EMBED_BATCH` | `conversations/services/question_topics.py:18` 32; kısıt `infra/limits.toml:8 embed_batch_size = 32` | kısıt (mevcut, `_GLOBAL`) | `Limit.EMBED_BATCH_SIZE`. | Aynı kavram; yeni anahtar yok. |
| DBOS yeniden deneme | `connections/workflows/events.py:19`, `team.py:32` (6, 10, ×2); `platform/workflows/notify.py:27` (6, 30, ×2); `voice/workflows/batch.py:44`, `call.py:32` (4, 30, ×2); `knowledge/workflows/ingest.py:56-57` (5, 15, ×2) | adlı sabit | `hisar_core/durable.py`: `RETRY_OUTBOX`, `RETRY_SMTP`, `RETRY_GPU`, `RETRY_EMBEDDING`. | Dayanıklılık politikası. |
| `RECOVERY_MAX` | `harness/workflows/runs.py:23`, `voice/workflows/batch.py:22`, `call.py:16` = 3 | adlı sabit | `hisar_core/durable.py`. | Üç kopya. |
| Süreç içi eşzamanlılık | `apps/portal_api/main.py:74-75 NOTIFY_JOBS = 4`, `EVENT_JOBS = 4`; `apps/agent_service/webhook_worker.py:24 WORKER_JOBS = 10`; `runs_worker.py:86 worker_concurrency=2`; ayarda `runs_worker_concurrency = 10`, `eval_worker_jobs = 2` | kurulum ayarı | Servis `Settings`'i: portal `notify_worker_jobs`, `event_worker_jobs`; agent_service `webhook_worker_jobs`, `harness_events_worker_jobs`. | Üç kaynaktan ikiye (ayar + `_GLOBAL` kısıt). |
| Kuyruk geneli (GPU) | `apps/voice_service/worker.py:72,74` `VOICE_BATCH_CONCURRENCY`; emsal `concurrent_ingest_jobs` | `_GLOBAL` kısıt (değişmez) | `hisar_core/limits/catalog.py`. | Paylaşılan GPU. |
| `DOCUMENT_CHAR_BUDGET` | `harness/services/toolbox.py:21` 8000 | **kısıt (yeni)** `document_result_chars` | `limits.toml` + `Limit.DOCUMENT_RESULT_CHARS`. | `browser_result_chars` ile aynı tür. |
| `OUTPUT_TO_MODEL` | `harness/services/code_tools.py:33` 6000 | **kısıt (yeni)** `code_output_chars` | `Limit.CODE_OUTPUT_CHARS`. | Aynı gerekçe. |
| `ATTACHMENT_TOOL_RESERVE` (+ `500`) | `harness/services/engine.py:96` 4000; `:212` 500 | **kısıt (yeni)** `attachment_tool_reserve_tokens`; 500 → adlı sabit `ATTACHMENT_MIN_RESERVE` (öneri) | `Limit.ATTACHMENT_TOOL_RESERVE_TOKENS`. | Bağlam paylaşımı modele bağlı. |
| `MCP_SCHEMA_SHARE` | `engine.py:97` 0.5 | **kısıt (yeni)** `mcp_schema_budget_pct = 50` | `Limit.MCP_SCHEMA_BUDGET_PCT`. | Emsal `context_summary_trigger_pct`. |
| `SEARCH_TOOLS_LIMIT` | `harness/services/tool_setup.py:48` 5 | **kısıt (yeni)** `search_tools_results` | `Limit.SEARCH_TOOLS_RESULTS`. | Emsal `tools_selected_per_run`. |
| Token oranı | `harness/domain/context.py:12` 3, `:14 SAFETY_TOKENS = 1024`; `knowledge/domain/chunking.py:20` 3.5, `:21` 800 / 100 | adlı sabit | Harness `TOKEN_CHARS` (adım 7); knowledge `CHUNK_CHARS_PER_TOKEN = 3.5` (değer korunur). | Değiştirmek RAG değişikliği olur. |
| Hız sınırı pencereleri | 14 `limiter.hit`: 60 ×8, 3600 ×4, 86400 ×2 | adlı sabit (pencere); kısıt (adet, mevcut) | `hisar_core/ratelimit.py`; üyeler sahibin sözleşmesinde (adım 6, K4). | Pencere kısıt adının parçası. |
| Güvenlik / gövde sınırları | `sandbox/api/sessions.py:112 MCP_BODY_MAX`; `harness/domain/webhook.py:15 URL_MAX = 500` / `hisar_core/urls.py:27` 300; `toolbox.py` `CODE_MAX`, `READ_TEXT_MAX`, `WRITE_MAX` | adlı sabit | Sahibin dosyasında; URL uzunluğu `UrlPolicy`'de (adım 3). | §7.10 güvenlik sabiti. |
| `LOG_LEVEL` | `hisar_core/log.py:120` | kurulum ayarı | `CoreSettings.log_level`. | Doğrudan ortam okuması. |

Yeni kısıt kapsamı: öneri kurum kapsamı, çünkü bağlam bütçesi kurumun modeline göre ayarlanır.

## E. Taban hedefleri (bulgu 6)

| taban | bugün | hedef | adım |
|---|---|---|---|
| S2 süreçler arası ad | DZ2 ölçer | boşalır | 1 |
| S3 `x-hisar-*` | 15 kullanım (DZ2 ölçümü) | boşalır | 1 |
| S4 hata kataloğu | (i) 6 çok durumlu kod, (ii) docs/03 ile 4 çelişki, (iii) 12 kod birden çok dosyada, (iv) 11 dinamik `AppError` / 10 dosya (DZ2 ölçümü) | boşalır | 2 |
| S5 sabit tekilliği | `MAX_COLLECTIONS` ×3, `RECOVERY_MAX` ×3, `_SCAN` ×3, `PAGE` ×5, `NOTE_MAX` ×4 … | boşalır | 6 (ve 4: `PAGE`) |
| S6 değer kümesi | dataclass 67, şema 22 (DZ2 ölçümü) | boşalır | 5 |
| S7 kopya blok | ≈4 grup / 9 dosya (DZ2 eşiği: 6 satır, 3+ yer; kayıttaki 13 grup 2+ yer eşiğiyle) | boşalır; tek istisna: tablo adı taşıyan SQL metinleri (`pg_group_refs` / `pg_tables` ×5) pencereye girerse gerekçeli, en çok 5 dosya | 8 |
| S8 zaman aşımı / pencere | 25 çağrı + 4 varsayılan + 7 dekoratör | boşalır | 6 |
| S9 ortam okuma | 10 (DZ2 ölçümü) | boşalır, istisnasız (DZ2'nin izin listesi dışında okuma kalmaz; `HISAR_OPERATOR` ayar alanı) | 6, 11 |
| S10 şema eşlemesi | 720 alan / 49 dosya | boşalır | 4 |
| S11 adaptör adı | 8 `Db*` + `DbApiStore` | boşalır | 10 |
| S12 hız sınırı | 14 çağrı | boşalır | 6 |
| PLR2004 | 189 | boşalır | 2, 6 |
| PLW0603 | 8 (ruff); `global` deyimi 11 | boşalır (bütün `global` deyimleri) | 9 |
| FBT001 / FBT002 | 221 / 96 | 0. İstisna yalnızca imzası dışarıdan dayatılan geri çağırma (LangChain, DBOS, Starlette): gerekçeli `noqa`, en çok 10, teslimde liste. Veri taşıyan bool'lar anahtar-sözcüğe çevrilir, istisna değildir. | 10 |
| C901 / PLR0915 | 34 / 9 (ruff varsayılan eşiği; DZ2 eşiği farklıysa onunla ölçülür) | 0. İstisna tek geçişli tarayıcılar: `voice/domain/normalize.py`, `knowledge/domain/documents/parsers/text.py`, `parsers/structure.py`, `knowledge/domain/chunking.py`; gerekçeli, en çok 4 | 10 |
| `type: ignore` | 36 | 0 | 4, 5, 11 |
| Domain açık listesi (DZ2 A2) | 4 dosya dış kütüphane | boşalır | 10 |
| services açık listesi (DZ2) | 4: `api_connections_service.py` → `openapi_reader`, `platform/services/org_tokens.py` → `jwt`, `platform/services/{provisioning,login}.py` → `hisar_core.org_token` | boşalır | 10 |
| B2 `apps/` bağlama dışı (DZ2 A5) | `ops_api/commands/realms.py:15` | boşalır | 10 |

## F. Ortak kodun sahibi (bulgu 7)

| grup | sahip | not |
|---|---|---|
| DBOS uygulama adları | `hisar_core/processes.py` (K3) | Süreç kimliği altyapıdır; modüller `apps/`'i import edemez. |
| Kuyruk / iş akışı adları, `WORKFLOW_CLASSES` | sahibin `contract`'ı | `RUNS_*` ports → contract. |
| `x-hisar-*` başlıkları | `hisar_core` (`service_token.py`, `org_token.py`, `job_token.py`) | S3. |
| Çağıran anahtarı okuma | knowledge `api/deps.py` | rag-service bunu kullanıyor. |
| Keycloak istemci kimliği `"hisar-portal"` | `hisar_core/org_token.py REQUESTER` | DBOS adıyla birleştirilmez. |
| LiteLLM eşleme | `hisar_core/gateway_errors.py` | B2 ve B5. |
| Paylaşılan hata kodları, `relay` | `hisar_core/errors.py` | İzin tabloları modülde. |
| group-refs yüklem ve parametre | ayrı dosya `hisar_core/group_refs_sql.py` (yalnızca SQL parçası ve parametre kurucu; `resource_access.py` katalog istisnasının yazılı kapsamı genişlemez) | Tablo adlı SQL her modülün `adapters`'ında kalır (§4: tablo adı f-string'le kurulamaz). |
| rag istemcisi | knowledge `adapters/rag_client.py` tek HTTP istemcisi. harness, knowledge sözleşmesindeki `SearchGateway`'e bağlanır; bağlama `apps/agent_service/dependencies.py` (B3). | `org_token` farkı: sözleşmeye isteğe bağlı `org_token: str \| None = None` (B8: ekle). Verilirse açık başlık (harness arka plan koşusu, `rag_search.py:24`), yoksa bağlam değişkeni (`rag_client.py:22`). Harness'ın `SearchHit`'i knowledge tipine geçer. Davranış farkı: harness'ta rag 422'si artık `validation_error` (bugün `search_unavailable` 502); değişiklik notuna. |
| kanonik özet | `hisar_core/digest.py`: `canonical_json(obj, *, default=None) -> bytes`, `canonical_digest(...) -> str` | `default=str` (2 kopya) parametre; `[:32]` kesme (`platform/contract/core.py:244`) çağıranda. Her çağıranın bugünkü çıktısı bayt bayt aynı (kayıtlı özetler: idempotency, tanım, model listesi); testle. |
| metin temizleme | `hisar_core/text.py clean_text(raw, max_len, label)` | Hata kodu ve mesajı çağıranın etiketiyle korunur. |
| işçi ana döngüsü | `hisar_core/durable.run_worker(app, engine, queues, schedules, instances, metrics_port)` | 4 giriş noktası. |
| JWKS önbelleği | `hisar_core/jwks.py JwksCache` | `org_token.py:52,119-` ve `keycloak_oidc.py:23,188-207`; `_ALGORITHMS`, `_JWKS_MIN_REFRESH_S` tek. |
| Keycloak belirteç alma | `platform/adapters/keycloak_admin.py` tek sınıf | Modül içi. |
| `Idempotency-Key` | `hisar_core/http.py IdempotencyKey` | FastAPI bağımlılığı. |
| `_user_id` | `conversations/services/actors.py` | Modül içi. |
| `approved_mcp` | connections sözleşmesindeki MCP okuma Protocol'üne `approved_slugs()` (B8: ekle) | studio ve conversations onu çağırır. |
| `RateBucket` | tip `hisar_core/ratelimit.py`; üyeler sahibin sözleşmesinde (K4) | Çekirdekte kova adı kataloğu açılmaz. |
| `MAX_COLLECTIONS` | knowledge sözleşmesi | §D. |
| Yeniden deneme / `RECOVERY_MAX` | `hisar_core/durable.py` | |
| `operator_identity` | `apps/ops_api/cli.py` | |

## G. Hazır çözüm notları (bulgu 9, §6)

| kalem | bakılan | karar ve kaynak |
|---|---|---|
| JWKS | pyjwt 2.15.1 `jwt.PyJWKClient` (`cache_jwk_set`, `lifespan`, `cooldown_duration`) | **Ret.** `fetch_data` senkron `urllib.request` (`jwt/jwks_client.py`); async süreçte döngüyü bloklar. Ayrıca realm kurum başına ayrı, JWKS iç adresten alınıyor (`iss` tabanı ≠ iç adres) ve 404 kendi anlamını taşıyor. Seçilen: httpx async çekme + pyjwt `PyJWKSet.from_dict` (bugün kullanılan). |
| Kanonik özet | RFC 8785 (JCS) kütüphaneleri | **Ret.** Yığında yok (§8), ve kayıtlı özetler bugünkü `json.dumps(sort_keys=True, ensure_ascii=False[, default=str])` biçimine bağlı. Seçilen: stdlib `json` + `hashlib`. |
| Metin temizleme | stdlib `unicodedata.normalize`; pydantic `constr` | Pydantic domain'de kullanılamaz (§4). Seçilen: stdlib, `hisar_core/text.py`. |
| İşçi döngüsü | DBOS (yalnızca `launch` / `destroy`, süreç çalıştırıcısı yok); uvicorn (HTTP'siz süreçte yok) | Seçilen: stdlib `asyncio` + `signal`. |
| group-refs SQL | SQLAlchemy Core `table()` / `column()` (tablo adı tanımlayıcı olarak) | **Ret.** Depolar düz `text()` SQL ile yazılı, RLS / kiracı süzgeci kalıbı da öyle; aynı adaptörde iki SQL biçimi karışmasın. Seçilen: paylaşılan yüklem ve parametre parçası. |
| `Idempotency-Key` | fastapi 0.142.2 `Header` | **Seçilen:** `Annotated[str \| None, Header(alias="Idempotency-Key", min_length=8, max_length=200)]`; kendi okuma yok. |
| Hız sınırı | `limits` / slowapi | Yığında yok. Mevcut Redis Lua sınırlayıcı kalır; yalnızca ad tipi eklenir. |
| Hata kataloğu | FastAPI / Starlette (kod kataloğu yok) | stdlib `StrEnum` + eşleme. |
| SSRF | stdlib `ipaddress` / `socket` (bugünkü) | Kütüphane yok; tek kopya. |
| Token / kırpma | langchain-core 1.6.9 `count_tokens_approximately`, `trim_messages`, `convert_to_messages` | **Seçilen** (adım 7). |
| Şema eşlemesi | pydantic 2.13.5 `from_attributes` | **Seçilen** (adım 4). |
| İş akışı örnekleri ve boşaltma | dbos 3.2.0 `DBOSConfiguredInstance`, `dbos_class(class_name=)`, `EnqueueOptions.class_name` / `instance_name`, `list_workflows_async`, `pause_schedule` / `resume_schedule` | **Seçilen** (adım 9). `DBOS.patch_async` `config_name` sorununu çözmediği için kullanılmaz. |

## H. TL kararları (verildi 2026-11-22: aşağıdaki önerilerin hepsi kabul)

- **K1 — Hata kodu karar tablosu (§A) ve 502 / 503 / 504 kuralı (ADR-095).** Seçenekli satırlar:
  - (a) Görüşme kaydı kapalılığı: öneri ayrı `call_records_disabled`.
  - (b) Tarayıcının kurulumda kapalı olması: öneri `browser_disabled` 503 olarak ayrılsın.
  - (c) `sandbox_unavailable` 503 → 502: öneri 502.
  - (d) Ses kodları: öneri `speech_disabled` 503 / `speech_unavailable` 502.
  - (e) `sso_url_not_public`: öneri ayrı kalsın (metadata adresi, başka kural).
  - (f) Yıkıcı işlem kodu: öneri mevcut `mcp_destructive_tool_blocked`.
- **K2 — Değer → sınıf tablosu (§D) ve beş yeni kısıt anahtarı.** Öneriler:
  - kısıtlar kurum kapsamında;
  - gömme boyutu `models.toml`'dan;
  - rag / voice için `litellm_short_timeout_s = 30` (değer korunur);
  - `litellm_mcp` 40 / `litellm_usage` 20 adaptörde adlı sabit;
  - `ATTACHMENT_MIN_RESERVE` adlı sabit.
- **K3 — DBOS süreç adlarının yeri.** Öneri `hisar_core/processes.py` (altyapı adı, B6 istisnası gerekmez).
- **K4 — `RateBucket`.** Öneri: tip `hisar_core`'da, üyeler sahibin sözleşmesinde. B6 katalog istisnası açılmaz.
- **K5 — `repositories/` dizini.** Öneri: anayasa §4 metni koda uysun. Depolar `adapters/pg_*.py` olarak kalır;
  `repositories/` satırı "adaptörler içinde `pg_*`" diye düzeltilir (anayasa değişikliği, ADR-097, §0.1). 76 dosyanın
  taşınması değer katmaz.
- **K6 — Kuyruk adlarının birleştirilmesi.** Bugün tireli (`agent-runs`, `voice-batch`, `voice-call`) ve düz
  (`notify`, `tasks`, `connections`, `eval`, `events`, `ingest`, `webhook`) karışık. Öneri: hepsi iş akışı adlarıyla
  aynı `<modül>.<iş>` biçimine (ör. `harness.runs`, `voice.batch`), adım 9'un boşaltmalı dağıtımında. Prometheus
  kural testleri (`rules_test.yml:422,424`) ve docs/08 güncellenir. Kasa transit anahtar adları (`voice-batch`) ayrı
  kavramdır, değişmez.
- **K7 — Boşaltma süresi ve gecikmeli işler.** Öneri: `JOBS_DRAIN_TIMEOUT_S = 1800`. Gece penceresini bekleyen
  toplu ses işi ya da uzun dayanıklı uykudaki webhook varken güncelleme hiçbir şey değiştirmeden durur; operatör
  pencere dışında tekrar dener. Gecikmeli işi iptal edip yeniden kuyruğa koymak önerilmez (iş kimliği deterministik,
  durum satırı modülde).
- **K8 — Dış API hata değişikliği duyurusu (anayasa boşluğu).** B8 yalnızca modül sözleşmelerini düzenliyor. Dış
  HTTP API'de (genel ses / RAG API'si, `/v1/runs`, API anahtarlı istemciler) kod / durum değişikliğinin duyurusu ve
  sürümlenmesi yazılı değil. Öneri: ANAYASA §17'ye boşluk kaydı (ADR-095, §0.1). Bu dalga için docs/03 "Hata kodu değişiklikleri"
  bölümü sürüm notu sayılır; dış API'de eski kod için eşanlamlı dönüş tutulmaz.

## Doğrulama

- **Her adım:**
  - ruff (backend + `../evals` + infra Python);
  - `API_SECRETS_KEY= uv run pytest -q` (pipefail; çıkış kodu kuyruk komutuyla gizlenmez);
  - ilgili tabanın küçüldüğü diff'te görünür; `noqa` satırları ve liste öğeleri silinir.
- **OpenAPI:**
  - Adım 2: yalnızca §A'daki bilinçli durum / kod düzeltmeleri.
  - Adım 3: yalnızca kod adları.
  - Adım 4: fark sıfır.
  - Adım 5: yalnızca enum `$ref`'leri (beklenen liste commit'te).
  - Ön yüz tipleri yeniden üretilir; `npx tsc -b --noEmit`, `prettier --check src e2e`.
- **Adım 6:** yeni kısıt anahtarı → `make up-app`, docs/11, panel kataloğu; gömme boyutu testi.
- **Adım 9:**
  - `tests/db/test_recovery.py` ve `test_update_plan.py`;
  - yerelde `make jobs-drain` provası `compose run --rm` ile yeni imajdan (çalışan ops-api eski imajda): bekleyen
    işle süre dolar ve sıfırdan farklı çıkar, boş kuyrukta 0 çıkar; komut başlarken hata verdirilince Traefik açık,
    zamanlamalar etkin, `hisar-backend:local` eski imaj kimliğini gösteriyor, çıkış ≠ 0;
  - sunucu dağıtımı TL üzerinden.
- **Adım 11:** pyright strict modül listesi büyür; `type: ignore` sayısı 0.
- **Teslim:** denetmen teslim kapısı. E2E yalnızca TL isterse.

## İzleme: denetmen bulgusu → plan maddesi

| bulgu (v1: `2026-11-22-dz4-tasarim.md`; v2-: `2026-11-22-dz4-v2-tasarim.md`) | karşılayan madde |
|---|---|
| 1 (a) açık `name=` | Adım 9 (a) |
| 1 (b) eski satırlar | Adım 9 (b): TL kararı "kuyruğu boşaltıp dağıt"; `update.sh` boşaltma adımı, doğrulama `list_workflows_async`, ret yolu; K7 |
| 1 (c) sınıf / örnek adının çözümü | Adım 9 (c): sözleşmede `WORKFLOW_CLASSES`, `make_client(instances=)`, `DbosJobs` eşlemeden; port değişmez |
| 1 launch öncesi örnek | Adım 9 (d) |
| 1 (d) `test_recovery` | Adım 9 testleri: yeni biçim kurtarma; eski biçim kurtarılamaz → boşaltma raporlar |
| 2 katman | Adım 7 "Katman" (`services/token_budget.py`) |
| 2 son soru | Adım 7 "Son soru korunur" |
| 2 dict ↔ mesaj | Adım 7 "dict ↔ mesaj dönüşüm noktası" |
| 2 tek sayıcı, dört (yedi) kullanıcı | Adım 7 "Tek sayıcı" (`engine.py:197,205,213`, `harness.py:271-272,288`, `context_summary.py:58`, `chat_service.py:59`, `tool_setup.py:271`) |
| 2 beklenen değerler | Adım 7 "Beklenen değerler değişir" |
| 2 knowledge oranı | Adım 7 "Harness dışı" (3.5 korunur, ad `CHUNK_CHARS_PER_TOKEN`) |
| 3 karar tablosu | §A; K1 |
| 3 docs/03 iç çelişkileri | Adım 2 ve §A (`queue_unavailable`, `api_bridge_unavailable`, `gateway_rejected`, `browser_unavailable`) |
| 3 dinamik aktarım | §B (`relay`, izin tablosu modülde) |
| 3 değişiklik notu yeri | Adım 2 "Belge ve ön yüz" (docs/03 `### Hata kodu değişiklikleri` + ADR-095) |
| 3 `mcp_url_not_public` sözleşme değişikliği | Adım 3 ve §A |
| 3 LiteLLM eşlemesinin yeri | Adım 2, §C (`hisar_core/gateway_errors.py`) |
| 4 `Page` ve OpenAPI sıfır | Adım 4 "Sayfalama" (uç başına `max_limit`) |
| 4 adım 5 OpenAPI beklentisi | Adım 5 "OpenAPI beklentisi" ve Doğrulama |
| 4 sıra / 500 riski | "Uygulama sırası" (5 → 4) |
| 5 KS1 çağıran anahtarı | Adım 1 |
| 5 KS2 Keycloak belirteç | Adım 8, §F |
| 5 KS2 litellm-admin gövdesi | Adım 2, §A |
| 5 KS2 `assistant_not_found` | Adım 2, §A |
| 5 KS5 `McpConnection` yöntemleri, `IdentityMode` / `Environment` | Adım 5 |
| 5 KS5 `approved_mcp` | Adım 8, §F |
| 5 KS6 `operator_identity` | Adım 6 |
| 5 KS6 işçi eşzamanlılığı, rag / voice zaman aşımı | Adım 6, §D |
| 5 KS8 `Idempotency-Key`, `_user_id` | Adım 8, §F, §G |
| 5 KS11 `repositories/` | Adım 10, K5 |
| 5 KS11 kuyruk adları | Adım 9, K6 |
| 5 KS11 logger adı | Adım 10 "Adlandırma" |
| 5 backend 2 `subtask.py`, `package.py` | Adım 10 "Domain açık listesi" |
| 5 backend 7 `connect`, `_stream_events` | Adım 10 |
| 6 taban hedefleri | §E |
| 7 kopya sahipleri | §F |
| 7 rag istemcisi B3, `org_token` | §F rag satırı |
| 7 DBOS süreç adları | Adım 1, §F, K3 |
| 7 `RateBucket` | Adım 6, §F, K4 |
| 8 değer → sınıf tablosu | §D, K2 |
| 8 gömme boyutu testi ve göç notu | Adım 6 "Gömme boyutu" |
| 8 yeni kısıt kapsamı | Adım 6 "Yeni kısıt anahtarları", §D |
| 9 hazır çözüm notları | §G |
| 10 çekirdek katalog sınırı | §0 "Çekirdek katalog sınırı", Adım 2 |
| Öneri: pyright tedarik zinciri | DZ2'nin kalemi (C2); DZ4 adım 11 DZ2'nin kurduğu pyright'a dayanır |
| Öneri: dış API duyurusu (anayasa boşluğu) | K8 |
| Öneri: saf ayrıştırıcılar domain'de | Adım 10 "Domain açık listesi" |
| Öneri: `DbApiStore` → `Pg` | Adım 10 "Adaptör adları" |
| v2-1 (a) boşaltma komutu yeni imajda yok | Adım 9 (b) 2: `dc build ops-api` + `compose run --rm` tek seferlik konteyner (iki aşamalı dağıtım yerine; TL'ye raporda) |
| v2-1 (b) hata dalında Traefik / zamanlamalar | Adım 9 (b) 2 "Hata dalı" (`trap`, `drain_restore`, `up-app` sonrası ikinci `trap`) |
| v3-1 başarısız boşaltmada paylaşılan imaj etiketi | Adım 9 (b) 2 "Paylaşılan etiket geri alınır" (eski imaj kimliği, `docker tag`, test) |
| v2-1 (c) başlangıç hatası testi | Adım 9 testleri (`test_update_plan.py`), Doğrulama (yerel prova) |
| v2-2 `HISAR_OPERATOR` / S9 çelişkisi | Adım 6 (`apps/ops_api/config.py` ayar alanı), §E S9 istisnasız |
| v2-3 anayasa değişiklikleri listesi | §0.1 (madde, ADR, taslak; adım 0 commit'i ve denetmen anayasa incelemesi kod adımlarından önce) |
| v2 öneri: `instance_info_map` iç API | Adım 9 (d): yalnızca testte |
| v2 öneri: eksik eşleme | Adım 9 (c): `tests/test_workflow_wiring.py` |
| v2 öneri: DELAYED başlama zamanı | Adım 9 (b) 3: raporda başlama zamanı |
| v2 öneri: 401 notu | §C değişiklik notu |
| v2 öneri: group-refs ayrı dosya | §F (`hisar_core/group_refs_sql.py`) |
| v2 öneri: adım 5 422 iddiası alan başına | Adım 5 "OpenAPI beklentisi" |
| v8-1 döngüsel bağımlılık (DZ4 adım 9 ↔ DZ5 12a-1) | Yol (a): Adım 9 (b′) bakım penceresi mekanizmasının tamamı (işaret dosyası, `--maintenance`, `update.sh` içindeki yer, ön derleme, durdurma, pencere içinde yedek, `maintenance_restore`, `tag_restore`, `trap` devri, testler, durum dosyası, docs/08); `PLAN_DRAIN=1` → `PLAN_MAINTENANCE=1`; dağıtımda var olma koşulu (işaret dosyası pencere kodunu içeren commit'ten önce değişemez); §0 DZ5 maddesi. DZ5 12a-1 kullanan maddeye indi (DZ5 sürüm 9). |
