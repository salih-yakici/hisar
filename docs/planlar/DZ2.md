# DZ2 — Düzenli denetim düzeltmeleri, 2. dalga: koruma testleri ve kod standardı kuralları

**Durum: sürüm 5 — denetmen şartları işlendi (sürüm 1 @ 7e1bc911 UYGUN DEĞİL, sürüm 2 @ d71a1af0 ŞARTLI UYGUN:
`docs/denetim/2026-11-22-dz2-tasarim.md`, `-dz2-v2-tasarim.md`).
TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ." TL kararları
(2026-11-22): (1) pyright `tools/pyright/` (kendi `package.json` + `package-lock.json`; CLAUDE.md dizin düzeni
güncellenir), (2) kod eylemi yapanın rol adına göre karar vermez; hedef kaydın rol değeri veri olarak yalnızca
`features/users/roles.ts`'te (§7.18'e yazılır), (3) veri girişi formu kuralı eklenir (§C2). TL kararları (2026-11-23): pyright hata veren dosyalar tam eşitlikli tabanda (B3); S11 / S6 / S12 daraltılır ve S2 / S5 izin girdileri (C3); sahipsiz ruff tabanları DZ4 adım 10'a. Sürüm 3 @ e85e17c7 UYGUN (`-dz2-v3-tasarim.md`); sürüm 4 @ 3e2b635c ŞARTLI UYGUN (`docs/denetim/2026-11-23-dz2-v4-tasarim.md`: C3 gerekçeleri, pyright anahtarı ve tek kapı, B1 ekleri); adım 2–4 ve 6–7 bu sürüme göre uygulandı, değişiklik yalnızca B3 ve C3. Denetmen tasarım kapısı bekliyor.**

Kaynak: `docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md`,
`docs/denetim/2026-11-22-duzenli-kod-standardi-{backend,onyuz}.md`; dalga eşlemesi `docs/planlar/DZ1.md` §E.
TL (2026-11-22): "Tüm hepsini düzelt". Sıra: DZ1 → **DZ2** → DZ3 → DZ4 → DZ5. DZ1 sürüm 4 UYGUN
(`docs/denetim/2026-11-22-dz1-v4-tasarim.md`); DZ2 kodu DZ1 uygulanıp teslim kapısından geçtikten sonra başlar.
Ölçümler HEAD `beb26070` üzerinde, ruff 0.16.10 (`backend/uv.lock`).

## Amaç ve taban semantiği

Önce kural, sonra temizlik. Bu dalga davranış değiştirmez; standardı makineyle denetlenir hâle getirir. Her kural
bugünkü ihlalleri bir **taban listesine** yazar; DZ4 / DZ5 temizledikçe liste kısalır, boşalınca kural tam yasaktır.

- **Tam eşitlik (§15 cırcır):** bulunan küme = taban. Yeni ihlal kırmızı; giderilmiş ama tabandan silinmemiş
  ihlal de kırmızı (emsal `tests/test_modules.py` "Küçülen dosya taban listesinden silinmeli"). Sayı 5'ten 3'e
  inip taban güncellenmezse test kırılır; aradaki boşluğa yeni ihlal sığmaz.
- **Anahtar dosya → öğe:** satır numarasından bağımsız; öğe = kapsayan tanımın adı (fonksiyon / sınıf; modül
  düzeyi `<module>`) + kural + gerekiyorsa değer (import yolu, sabit adı, hata kodu). Değer anahtarda sayılır
  (`{"dosya": {"öğe": sayı}}`), böylece aynı dosyada düzeltilenin yerine yenisi giremez. Öğe kurulamayan
  kurallarda (dosya düzeyi: boyut, rota inceliği) dosya anahtardır; bu kurallar planda öyle işaretli.
- **Veri dosyası:** backend `backend/tests/baselines/<kural>.json`, ön yüz `frontend/src/baselines/<kural>.json`;
  anahtarlar sıralı, küçülme diff'te görünür. Ortak karşılaştırıcı: backend `tests/baseline.py`
  (`assert_baseline(name, found)` yeni / eskimiş farkı basar), ön yüz `src/baselines/check.ts`. `baselines`
  `test_modules.py` `TEST_DIRS`'e eklenir (kural dosyası değil, veri dizini).
- **Kırmızı örnek:** her kural işlevi kök dizini parametre alır; kural testi bir de `tmp_path` (vitest'te
  `mkdtemp`) üstünde ihlalli örnek kurup kırmızıyı ölçer. Depo ağacına geçici dosya yazılmaz.
- **Ruff kuralları** taban listesini kendi mekanizmasıyla, satırdaki `noqa` yorumunda tutar (§B1); pyright
  `strict` yol listesi + standart kip tabanıyla (§B3).

**Yeni teknoloji: pyright (TL kararı, geliştirme aracı; §B3, ADR-094).** Başka ekleme yok: ruff ve eslint kurulu
(yalnızca yapılandırma), pytest + `ast`, Vitest + `typescript` derleyici API'si (kurulu devDependency). `knip` /
`jscpd` kullanılmaz (E). Güvenlik taraması bu planda değil: DZ3 adım 9 (§C3).

## 0. Anayasa ve ADR-094 (adım 1) — koddan önce

Bu adım anayasa değişikliğidir: TL onaylı commit'le yürürlüğe girer; ardından denetmenin anayasa / yığın
incelemesi yapılır ve kaydı `docs/denetim/`'e girer (**adım 1b**). Bu metne dayanan kod adımları (2–8) 1b kaydı
UYGUN olmadan başlamaz (§10).

**ADR-094 (taban listeli kod standardı ve koruma kuralları)** her kalemi karar, gerekçe, reddedilenler ve geri
dönüş koşuluyla yazar:

1. **§8 satırı — pyright** (Microsoft, MIT; npm paketi `pyright` 1.1.414, 2026-09-09 yayımı, tek isteğe bağlı
   bağımlılık `fsevents`): "Tür denetleyicisi (geliştirme / CI)". Reddedilenler: PyPI `pyright` sarmalayıcısı
   (npm paketini çalışma anında indirir, kilit dışı, §7.14), `pyright[nodejs]` (nodeenv ile Node indirir; aynı
   sorun), basedpyright (taban özelliği var ama TL seçimi pyright, §8'de yok), mypy (TL kararı). Geri dönüş:
   denetim yalnızca `[tool.pyright]` ve tek CI adımında; araç değişirse yapılandırma ve o adım değişir.
2. **§4 katman tablosu — domain açık listesi:** stdlib + `DOMAIN_CORE` (adıyla: `hisar_core.errors`,
   `hisar_core.permissions`, `hisar_core.resource_access`, `hisar_core.identity`, `hisar_core.text`,
   `hisar_core.urls`, `hisar_core.limits.catalog`, `hisar_core.limits.service`; `hisar_core.limits` paketi
   yalnızca `Limit`, `Scope` adlarıyla — paketin `load_defaults` / `load_hints`'i dosya okur) +
   `modules.*.contract` + modülün kendi `domain`'i. Liste `tests/arch_rules.py`'de tek kaynak; §4 bu listeye
   atıf verir. Gerekçe: bugünkü kullanım (errors 40, permissions 4, resource_access 3, identity / limits / text 2,
   limits.catalog / limits.service / urls 1) tamamı bu listede ve IO'suz (dosya başına import taraması:
   aşağıdaki tablo). IO taşıyan çekirdek modüller (`db`, `durable`, `objectstore`, `vault`, `ratelimit`,
   `org_token`, `metrics`, `crypto`, `secretbox`, `sealedbox`, `job_token`, `service_token`, `config`,
   `frontmatter`, `limits.pg_store`, `limits.defaults`) listede yok.
3. **§4 katman tablosu — services açık listesi:** stdlib + `hisar_core` (IO adaptörleri hariç: `SERVICES_DENIED_CORE`
   = `db`, `durable`, `objectstore`, `vault`, `ratelimit`, `org_token`, `limits.pg_store`) + `modules.*.contract`
   + kendi `domain` / `ports` / `services`. **Harness istisnası (§6.1 uyumu):** yalnızca `modules/harness/services/`
   için `langchain`, `langchain_core`, `langgraph` ve `pydantic` (pydantic kararı: LangChain araç şeması
   `args_schema` Pydantic modeli ister — `gateway_model.py`, `harness.py`; araç şeması çerçevenin kendi
   mekanizması, §6 madde 1). Platform'daki `jwt` (`services/org_tokens.py`) istisna değil, taban listesinde.
4. **§4 süreç kökü ve `apps/` alt katman tablosu** (bulgu 4, 5). Yeni metin: "Süreç paketinin kökünde yalnızca
   `__init__`, `main`, `config`, `dependencies`, `ports` ve adıyla listelenmiş giriş noktaları (`cli`, `ops_main`,
   `ops_dependencies`, `runs_worker`, `webhook_worker`, `worker`, `egress`) bulunur. **Bağlama** (katman
   tablosundaki "hepsi") yalnızca `dependencies`, `ops_dependencies`, giriş noktaları (`main`, `cli`, `ops_main`,
   `runs_worker`, `webhook_worker`, `worker`) ve `wiring/` paketidir. Öteki alt paketler modül iç paketlerini
   şu tabloya göre import eder (`tests/arch_rules.py` `APPS_LAYERS`):"

   | `apps/<süreç>/` altı | İzinli `modules.*` | Yasak |
   |---|---|---|
   | kök bağlama + giriş noktaları, `wiring/` | hepsi | — |
   | `api/` | `contract`, `services`, `domain`, `api` (modülün API şemaları) | `adapters`, `repositories`, `workflows`, `ports` |
   | `views/` (M6 K2) | `contract`, `ports` | geri kalanı |
   | `adapters/` | `contract`, `ports`, `domain` | geri kalanı |
   | öteki her dosya (ör. `ops_api/commands/`) | yalnızca `contract` | geri kalanı |

   Gerekçe: §2 "router modülün servisini çağırır" ile §4 süreç kökü cümlesi çelişiyordu; lafzen uygulanınca
   meşru router kalıbından ~200 import'luk anlamsız taban çıkıyordu. Bu tabloyla bugünkü ihlal **2**:
   `apps/portal_api/api/platform/security.py` → `modules.platform.ports`, `apps/ops_api/commands/realms.py` →
   `modules.platform.adapters.pg_ops` (DZ4 adım 10 boşaltır). `worker`: `apps/voice_service/worker.py` bir giriş
   noktası (`infra/compose.yml` `python -m apps.voice_service.worker`, `configure_logging("voice-worker")`).
5. **§4 dosya boyutu:** "Test dosyaları (backend `tests/`) 400 satır sınırının dışındadır; büyük sahte dosyalar
   sözleşme başına bölünür (DZ3 A1)." Ön yüz §4.1 madde 8 değişmez (testler dahil; bugün aşan yok).
6. **§4.2 "Kod standardı" alt bölümü:** her kural, gerekçe, denetleyen test / araç (B, C tabloları buraya
   özetlenir; ayrıntı docs/10 ve testlerde). §4.1 son cümlesi yeni ön yüz testlerini (`code-standard.test.ts`)
   sayar.
7. **§15 taban listeleri:** giriş paragrafı "taban listeleri `tests/test_modules.py`'de" yerine: "`backend/tests/
   baselines/*.json`, `frontend/src/baselines/*.json`, ruff `noqa` yorumları (`DZ2 taban (ADR-094)` gerekçeli) ve
   pyright standart kip listesi; hepsi tam eşitlikle denetlenir". **"Testle izlenen"** bölümüne yeni madde: her
   taban dosyası, onu boşaltacak adım (DZ4 / DZ5 adım numarası, G tablosu) ve "boşalınca kural tam yasak".
   **§15.9'a kaldırma aşaması:** `apps/ops_api → apps/portal_api` tabanı `(dosya, import)` düzeyinde (bugün 8
   dosyada 26 import satırı); kaldırma `docs/planlar/BS.md` ile, tetikleyici BS'deki gibi "ops-api ayrı imaja ya
   da ağ bölgesine alınırken"; o planın her adımı tabanı küçültür.
8. **§7.18 — sahip rolü** (TL kararı 2026-11-22): kod eylemi yapanın rol adına göre karar vermez; hedef kaydın rol
   değeri veri olarak yalnızca `features/users/roles.ts`'te karşılaştırılır — §7.18'e yazılır.
9. **CLAUDE.md dizin düzeni:** `tools/` satırı (TL kararı 2026-11-22: `tools/pyright/`).

`hisar_core` dosya başına üçüncü taraf import'u (domain listesinin dayanağı; AST, `sys.stdlib_module_names`
dışı):

| IO'suz (stdlib + çekirdek içi) | IO / çerçeve taşıyan |
|---|---|
| `permissions`, `resource_access`, `text`, `jobs`, `log`, `body_limit`, `identity`, `urls`, `archive`, `limits.catalog`, `limits.service`, `limits.ports` | `db` (sqlalchemy), `durable` (dbos, sqlalchemy, prometheus_client), `objectstore` (aiobotocore), `vault` (hvac), `ratelimit` (redis), `org_token` (httpx, jwt), `metrics` (prometheus_client, fastapi), `crypto` / `secretbox` / `sealedbox` (cryptography), `job_token` (jwt), `service_token` (fastapi), `config` (pydantic_settings), `frontmatter` (yaml), `limits.pg_store` (sqlalchemy), `limits.defaults` (dosya okur) |

Not: `errors.py` `AppError`'ın yanında FastAPI istisna işleyicisini de barındırır (`from fastapi import …`);
anayasa bugün domain'e `hisar_core.errors`'ı açıkça verdiği için listede kalır. Kural doğrudan import'u
denetler; `AppError`'ın ayrı dosyaya alınması bu planın kapsamı dışında, DZ4 adım 2'ye (hata kataloğu) öneri.

## A. Backend mimari korumaları (adım 2)

1. **Süreç listesi türetilir.** `SERVICES` (test_architecture) ve `TABLE_PROCESSES` (test_modules)
   `apps/*/main.py`'den türer. `PROCESS_MODULES`'te karşılığı olmayan her `apps/*/main.py` kırmızı; bugün eksik:
   `rag_service`, `sandbox_service`, `sandbox_egress`, `litellm_admin`; ölü `"api_bridge"` anahtarı
   `"apps/api_bridge"` olur. Eşleme anayasa §2 süreç listesinden (DZ1 A3 `litellm-admin`'i ekler): rag-service →
   knowledge, sandbox-service / sandbox-egress → sandbox, api-bridge → connections, litellm-admin → §2'de DZ1'in
   yazdığı modüller. `apps/sandbox_service/backends.py` → `dependencies.py`; `ROOT_FILES` / `WIRING`'e `worker`.
   Türetmeyle kapsama giren altı süreçte başka kırmızı çıkarsa (ölçülür) `(dosya, import)` tabanına girer ve
   teslim raporuna yazılır; bugünkü taramada süreçler arası import yalnızca `ops_api → portal_api`.
2. **Domain açık listesi** (0.2): `test_module_layers_and_no_relative_escape` `FRAMEWORKS` kapalı listesi yerine
   `DOMAIN_CORE` açık listesini kullanır. Taban (`domain_imports.json`, öğe = kapsayan ad + import):
   `knowledge/domain/documents/parsers/office.py` (docx ×3, openpyxl, pptx), `parsers/pdf.py` (pdfplumber ×2,
   pdfminer), `harness/domain/subtask.py` (pydantic), `marketplace/domain/package.py` (langchain_core). Boşaltan:
   DZ4 adım 10 (ayrıştırıcılar `knowledge/adapters/parsers/`); pydantic / mustache için DZ4 adım 10 kapsamına not.
3. **Services açık listesi** (0.3), harness istisnası dahil. `services → adapters / repositories` bu listenin
   sonucu olarak yasak. Taban (`services_imports.json`): `connections/services/api_connections_service.py` →
   `modules.connections.adapters.openapi_reader` (DZ4 adım 10), `platform/services/org_tokens.py` → `jwt`,
   `platform/services/{provisioning,login}.py` → `hisar_core.org_token` (2). Son ikisinin boşaltılması DZ4 adım
   10'a eklenecek iş olarak teslim raporunda TL'ye bildirilir (DZ4 planı bu sürümde değişmez).
4. **Süreçler arası taban `(dosya, import)` düzeyine** (`BASELINE_CROSS_SERVICE` → `cross_service.json`): bugün
   `apps/ops_api`'de 8 dosya, 26 import satırı. Kaldırma §15.9 / BS (0.7).
5. **B2 `apps/` alt katman tablosu** (0.4) `test_modules_import_each_other_only_through_contract`'a girer
   (`apps/` bugün tamamen atlanıyor); taban 2 (0.4). K3 testi (`test_modules.py:277`) `*/ports.py` yanında
   `*/ports/*.py` paketlerini de tarar (`harness/ports/{core,tasks}.py`, `platform/ports/core.py`; bugün `Any`
   alan yok).
6. A2–A5'in kuralları `tests/arch_rules.py`'de (`DOMAIN_CORE`, `SERVICES_DENIED_CORE`, `SERVICES_EXTRA`,
   `APPS_LAYERS`); her biri kırmızı örnekli.

## B. Backend kod standardı (adım 3–5)

### B1. Ruff (adım 3) — S1 ve yığın 19

**Hazır çözüm notu (§6 madde 1).** Ruff'ın mevcut koda yeni kural alma mekanizması kullanılır: kurallar
`select`'e girer, bugünkü ihlaller `ruff check --add-noqa="DZ2 taban (ADR-094)"` ile satıra işaretlenir, RUF100
cırcırdır (düzeltilen ihlalin yorumu "Unused noqa directive" ile kırar; denetmen scratchpad'de ölçtü). Kendi JSON
karşılaştırıcısı **reddedildi** (kurallar editörde görünmez, CI'daki `ruff check` dışında kalır, seçili olmayan
kuralın `noqa`'sı RUF100'le çakışır). Ruff'ın bastırmayla ilgili kuralları (`ruff rule --all`: PGH004, RUF028,
RUF100, RUF101, RUF103–RUF106) arasında **yeni** `noqa` eklenmesini sınırlayan kural yok; bu yüzden tek küçük
koruma testi eklenir: `test_ruff_baseline.py`, DZ2'nin seçtiği kural kodlarının (PLR2004, FBT001/002, PLW0603,
`N*`, BLE001, C901, PLR0915) **bütün bastırma biçimlerini etiketten bağımsız** sayar — satır `# noqa: <kod>`,
dosya düzeyi `# ruff: noqa: <kod>`, `# ruff: ignore[...]`, `# ruff: file-ignore`, `# ruff: disable` / `enable`
(ruff 0.16.10 RUF105 / RUF106'nın saydığı biçimler) — anahtar (dosya, kapsayan ad, kural), `ruff_noqa.json`'la
tam eşitlik; `pyproject.toml` `per-file-ignores`'ta bu kodlar için yalnızca planda yazılı `"tests/**"` girdisi
bulunabilir (test denetler). `DZ2 taban (ADR-094)` etiketi tabandaki yorumun kaynağını gösteren açıklama olarak
kalır; etiketsiz yeni bastırma da kırmızıdır.

**Adım 3'te uygulanan ekler (sürüm 4 denetimi bulgu 3; anayasa §4.2 › İzin listesi, 13500645):**
`test_ruff_baseline.py` (a) `izin (ADR-094): <gerekçe>` etiketli bastırmaları tabandan ayrı sayar ve ADR-094
ekindeki tavanları denetler (FBT001 / FBT002 en çok 10; C901 / PLR0915 en çok 4 ve yalnızca adlı dört dosyada;
diğer kodlarda izin yok; bugün 0 girdi), (b) kural adlarını (`ruff: ignore[magic-value-comparison]`) `ruff rule
--all` çıktısıyla koda eşleyip sayar, kodsuz `# noqa`'yı "*" sayar, (c) `# flake8: noqa` biçimini de sayar;
`ignore` / `extend-ignore`'da seçili kod bulunması da yasaktır. RUF100 temizliği tam yapılandırmayla
`--fix --fixable RUF100` ile yapıldı (tek başına `--select RUF100` bütün `noqa`'ları seçili olmayan kod sayardı).

**Uygulama sırası:** önce `ruff check --select RUF100 --fix` (kullanılmayan `noqa`'lar silinir), sonra
`--add-noqa` — aksi hâlde `--add-noqa` kullanılmayan yorumlu satıra `RUF100`'ü de bastırma olarak yazar
(denetmen ölçtü). `--add-noqa` mevcut yorumla birleştirirken gerekçe metnini siler; çakışan tek satır
(`backend/tests/modules/platform/test_keycloak_realm_access.py:70`) elle korunur.

**Yapılandırma** (`backend/pyproject.toml`):
- `select`'e: `PLR2004`, `FBT001`, `FBT002`, `PLW0603`, `N`, `BLE`, `C901`, `PLR0915`, `RUF100`.
  `FBT003` (çağrı tarafı) seçilmez: §4.2.2 tanımdaki bayrak parametresini hedefler, tanım düzeltilince çağrılar da
  değişir; ayrıca sayılırsa aynı sorun iki kez tabana girer (kodda 49).
- `lint.mccabe.max-complexity = 12`, `lint.pylint.max-statements = 60` (adlı eşik, yorumda gerekçe). Ölçüm (kod):
  C901 varsayılan 10'da 34, 12'de 25, 15'te 12 fonksiyon; dağılım 11 (6), 12 (3), 13 (6), … 40 (1). PLR0915
  varsayılan 50'de 9, 60'ta 6, 80'de 2 (değerler 52 … 151). 12 / 60, yeni kodda tek işli fonksiyonu zorlarken
  sınırın hemen üstündeki 9 + 3 fonksiyonu tabana yığmaz; tabandakiler DZ4 adım 10'da bölünür.
- `PLR2004`: ruff varsayılanı (`0`, `1`, `""`, `"__main__"` muaf; `allow-magic-value-types` varsayılanı dize ve
  bayt karşılaştırmasını saymaz). Dize sabitleri S2 / S5 / S6'nın işi.
- `per-file-ignores`: `"tests/**" = ["E501", "PLR2004", "FBT"]` (test beklenen değeri yerinde yazar, parametreli
  test bayrak alır; açıkça kapsam dışı).

**Kural başına kapsam ve bugünkü sayılar** (yukarıdaki son yapılandırmayla yeniden ölçüldü):

| Kural | kod (modules, hisar_core, apps, scripts) | tests | evals | infra (18 dosya, yeni) |
|---|---|---|---|---|
| FBT001 | 221 | kapsam dışı | 8 | 5 |
| PLR2004 | 190 | kapsam dışı | 5 | 21 |
| FBT002 | 96 | kapsam dışı | 4 | 4 |
| C901 (12) | 25 | 1 | 0 | 2 |
| N (N818 / N806, N803) | 8 | 0 | 0 | 7 |
| PLW0603 | 8 | 0 | 1 | 1 |
| PLR0915 (60) | 6 | 1 | 0 | 2 |
| BLE001 | 0 (53 mevcut `noqa: BLE001`) | 2 | 0 | 1 |
| **toplam (taban `noqa`)** | **554** | **4** | **18** | **43** |

- **RUF100:** son kural setinde kullanılmayan `noqa` **100** (kod 89, tests 5, evals 6; infra 0) — denetmenin BLE
  seçili ölçümüyle aynı (94 + 6 evals). Dağılım: 47 `BLE001` (ruff BLE001 yeniden yükseltilen ya da `exc_info`
  ile loglanan yakalamayı saymıyor), 44 `E402`, 5 `F401`, 4 seçili olmayan kural (`S102`, `E501`, `ANN001/202`,
  `A002`). Bu adımda `ruff check --select RUF100 --fix` ile silinir (davranış değişmez); RUF100 temiz başlar.
- **Yığın 19:** CI ruff adımı `../infra`'yı da kapsar (`ruff check --config pyproject.toml ../evals ../infra`,
  `infra/voice-agent` hariç: kendi yapılandırması ve CI adımı var; `--config` verildiğinde ruff iç içe yapılandırmayı
  kullanmadığı için dışlama `extend-exclude = ["../infra/voice-agent"]` ile açıkça yazılır; `infra/watermark` zaten
  backend yapılandırmasıyla).
  İnfra'nın mevcut kurallardaki 20 ihlali (E501 16, E741, B006, B904, F401) davranışa dokunmamak için aynı
  `--add-noqa` tabanına girer; F401 ruff `--fix` ile silinir.
- E501 notu: ruff E501, satırı yalnızca eklenen pragma uzatıyorsa saymaz (`ruff rule E501` madde 3); kodu tam 120
  karakter olan satırda pragma sınırın ötesinde başlarsa E501 çıkar — ölçülür, çıkan satır bölünür.

### B2. `tests/test_code_standard.py` (adım 4) — S2–S12 ve docs/03 düzeni

Önce **docs/03 düzeni (adım 4a, belge):** bugün docs/03'te hata kodu satırı 264: 255'i "HTTP" sütunlu
tablolarda (`| Kod | HTTP | Ne zaman |` 1283 / 1298, `| Hata kodu | HTTP | Ne zaman |` 2055 / 2064), 9'u sütunsuz
`| Kod | Ne zaman |` tablosunda (351, `documents.error` belge durumu kodları — HTTP yanıtı değil). Sayım: başlık
satırı + `^\| \`kod\` \|` satırları; denetmenin 185 / 74 sayımıyla fark yöntemden (bu sayım yalnızca tablo
satırlarını sayar), teslimde yöntemle birlikte yeniden yazılır. Düzen: HTTP ile dönen her kod HTTP sütunlu bir
tabloda; belge durumu kodları kendi başlığında (`### Belge durumu kodları (HTTP yanıtı değil)`) ve S4 testi bu
başlığı adıyla dışarıda tutar. HTTP hücresi sayı olmayan tek satır (`gateway_rejected` "LiteLLM'in 4xx'i") ve
iki tabloda geçen 7 kod (`agent_busy`, `file_not_found`, `forbidden`, `gateway_unavailable`, `payload_too_large`,
`queue_unavailable`, `tenant_not_active`) S4 tabanında; DZ4 adım 2 (hata kataloğu kararı) boşaltır.

| Kural | Tespit (AST / regex) | Bugün (ölçüm) | Boşaltan |
|---|---|---|---|
| **S2** süreçler arası adlar | **rol** başına anahtar: DBOS uygulama adı (`DBOSConfig(name=…)`), kuyruk adı (`Queue("…")`), iş akışı adı (`@DBOS.workflow(name=…)`), Keycloak istemci kimliği (`client_id=`) `ast.Constant` olamaz; (rol, değer) depoda tek atama. `"hisar-portal"` DBOS adı ve Keycloak istemcisi olarak iki ayrı anahtar | adımda ölçülür | DZ4 1 |
| **S3** `x-hisar-*` başlıkları | dize değişmezi yalnızca `hisar_core`'da, her ad bir kez (büyük / küçük harf duyarsız) | 15 kullanım `modules` / `apps`'te | DZ4 1 |
| **S4** hata kataloğu | (i) kod → tek HTTP durumu (kod içinde), (ii) docs/03 HTTP sütunuyla aynı, (iii) `X = ("kod", durum, …)` sabiti tek dosyada, (iv) dinamik kodlu `AppError` yeni kodda yasak | (i) 6 kod (`validation_error`, `api_bridge_unavailable`, `queue_unavailable`, `gateway_rejected`, `browser_unavailable`, `api_call_invalid`), (ii) 4, (iii) 12 kod, (iv) 11 çağrı / 10 dosya (öğe = dosya + kapsayan ad; `AppError(*X)` sabitleri çözülür, kalan 11) | DZ4 2 (dinamik aktarım DZ4'ün tek yardımcısına) |
| **S5** aynı (ad, değer) sabiti | modül düzeyi sabit tek dosyada | adımda ölçülür | DZ4 6 |
| **S6** değer kümeleri | `contract/` ve `domain/` dataclass'larında **ve** Pydantic şemalarında (`apps/*/api/**`, `modules/*/api/**` `*schemas*.py`) `status\|state\|kind\|mode\|level\|target\|channel\|outcome\|identity_mode` alanı çıplak `str` / `str \| None` olamaz; şema sözleşmedeki enum'u kullanır | dataclass 67, şema 22 | DZ4 5 |
| **S7** kopya blok | normalleştirilmiş (boşluk, boş satır, import, yorum atılır) **6 satırlık** pencere **3 ya da daha çok** yerde (§4.2.7 üçlü kuralı); öğe = pencere özeti | ≈4 grup / 9 dosya (ön ölçüm) | DZ4 8 |
| **S8** işletim sayıları | `timeout`, `max_retries`, `retries`, `ttl`, `ex`, `px`, `interval`, `delay`, `backoff`, `poll_interval` anahtar argümanı sayı değişmezi alamaz | adımda ölçülür | DZ4 6 |
| **S9** `os.environ` / `os.getenv` | yalnızca `hisar_core/config.py`, `vault.py`, `scripts/` | 10 | DZ4 6 |
| **S10** elle eşleme | portal şemalarında `x=v.x` sayısı dosya başına (dosya anahtarlı) | adımda ölçülür | DZ4 4 |
| **S11** adaptör adı | dosya öneki = sınıf öneki; `Db*` sınıf adı yasak (tam otomatik) | adımda ölçülür | DZ4 10 |
| **S12** hız sınırı | `limiter.hit` ilk argümanı `RateBucket`, pencere adlı sabit | adımda ölçülür | DZ4 6 |

"Adımda ölçülür" satırlarının sayısı taban dosyasıyla aynı commit'te teslim raporuna yazılır; ölçüm kuralın
tespit yöntemini değiştirmez.

### B3. pyright (adım 5) — TL kararı

**Adım 5'ten önce anayasa commit'i (adım 4b; sürüm 4 denetimi bulgu 2b):** §15 giriş paragrafı ve §15.32'deki
"pyright standart / basic kip listeleri" ifadesi `pyright_errors.json` (dosya → kapsayan ad + kural → sayı) +
standart kip dosya listesi + `strict` listesi olarak güncellenir, basic ifadesi kalkar; aynı commit C3'ün §1.1 izin
yolu kalemlerini (ADR-094 ek 2, izin kaydı, §15 maddesi) taşır. TL onaylı commit + denetmen anayasa incelemesi UYGUN
olmadan adım 5 ve 7b başlamaz.


- **Kurulum (§7.14):** npm paketi `pyright`, tam sürüm `1.1.414`, kilit dosyasıyla. **Yer (TL kararı
  2026-11-22): `tools/pyright/package.json` + `package-lock.json`** (yalnızca bu bağımlılık, `"private": true`).
  Gerekçe: Python aracını ön yüzün yaşam döngüsünden ayırır (ön yüz `npm ci`'ı ve Docker derleme aşaması pyright
  indirmez, ön yüz bağımlılık yükseltmesi backend CI'ını etkilemez); backend CI işi `actions/setup-node` (ön yüz
  işindeki sabit sürüm) + `npm ci --prefix ../tools/pyright` + `../tools/pyright/node_modules/.bin/pyright` ile
  kilitli kurar. Seçenek: `frontend` devDependency (tek kilit, ama iki yığın birbirine bağlanır). Yeni üst dizin
  CLAUDE.md dizin düzenine girer (0.9). Trivy gecelik kilit taraması (DZ3 adım 9) bu kilidi de kapsamalı — DZ3
  uygulamasına not, DZ3 planı bu sürümde değişmez.
- **Yapılandırma** (`backend/pyproject.toml` `[tool.pyright]`): `include = ["hisar_core", "modules", "apps",
  "scripts"]`; `tests`, `migrations` dışarıda (§4.2.10 ürün kodunu hedefler; testlerin sahte ve parametreli yapısı
  ilk turda gürültü — ileride ayrı karar; bu dışlama §15'e "açık konu" olarak yazılır, adım 1); `pythonVersion = "3.12"`, `venvPath = "."`, `venv = ".venv"` (CI'da
  `uv sync --frozen` ile kurulan ortam); **`typeCheckingMode = "standard"` + `strict = [...]` yol listesi**
  (denetmenin (b) seçeneği); `reportUnnecessaryTypeIgnoreComment = "error"`.
- **Açılma düzeni:** pyright'ın taban özelliği yok; `strict` yalnızca katılma listesidir (configuration.md).
  Eski dosyalar standart kipte; yeni dosyalar strict. `tests/test_type_checking.py`: `include` altındaki her
  `.py` ya `strict` listesindeki bir yolun altında ya da `pyright_standard.json` tabanında (bugünkü 740 dosya);
  taban tam eşitlik (silinen ya da strict'e geçen dosya tabandan çıkar). Yeni dosya tabana giremez → strict.
  DZ4 adım 11'in "modül modül strict"i bu düzende `strict` listesine modül yolu eklemek demektir.
- **Başlangıç hata sayısı (ölçüldü, 2026-11-22):** standart kipte 740 dosyada 486 hata (150 dosya, ~415 satır);
  basic kip baskın kuralları düşürmediği için (478) planlanan "basic + satır bastırma" yolu 100 satır sınırını aştı
  ve TL'ye soruldu. **TL kararı (2026-11-23, "Hatalı dosyalar tabanda"):** satır bastırma ve `# pyright: basic`
  yazılmaz; hata veren dosyalar tam eşitlikli taban `pyright_errors.json`'da tutulur; **anahtar §15 ile aynı:
  dosya → (kapsayan tanımın adı + kural) → sayı** (pyright satır numarası verir, kapsayan ad AST ile kurulur; böylece
  düzeltilen hatanın yerine aynı dosyada yeni hata kırmızı olmadan giremez). **Tek CI kapısı
  `tests/test_type_checking.py`'dir:** pyright'ı `--outputjson` ile koşturur, çıkış koduna değil tabana bakar; CI'da
  pyright yalnızca kurulur (`npm ci --prefix ../tools/pyright`) ve bu testle çalışır. Test, öğe sayılarını tabanla
  tam eşitlikte karşılaştırır: tabanda olmayan dosyada hata, tabandaki dosyada sayının artması ya da düşüp tabanın
  güncellenmemesi kırmızıdır (TL'nin "denetim dışı" seçeneğinden sıkı: dosyalar denetlenmeye devam eder, yalnızca
  bugünkü hatalar sayılı). DZ4 adım 11 dosyaları düzelttikçe taban boşalır; `pyright_basic.json` yok.
- **36 `type: ignore` (kod):** gereksiz olanlar `reportUnnecessaryTypeIgnoreComment` ile bu adımda silinir;
  kalanlar `type_ignore.json` (dosya, kapsayan ad) tabanında. Yeni `type: ignore` / `pyright: ignore` tabana
  giremez. Boşaltan DZ4 adım 11.

## C. Ön yüz korumaları ve kod standardı (adım 6–7)

`frontend/src/architecture.test.ts` (katman, adım 6) ve yeni `frontend/src/code-standard.test.ts` (S1–S17,
adım 7); ikisi de 400 satır altında kalır (gerekirse kural ailesine göre bölünür). İçe aktarma ve çağrı tespiti
gereken yerde `typescript` derleyici API'si (`ts.createSourceFile`; kurulu) — dize ve şablon içini saymaz.

### C1. Genel denetim 17. bulgu ve katman kuralları (adım 6)

| Kural | Tespit | Bugün | Boşaltan |
|---|---|---|---|
| `components/shared` → `@/features`, `@/routes` yasak | mevcut `components/ui` / `lib` testine eklenir | 0 | — |
| İnce rota | `routes/**` (`-<ad>/` bölümleri hariç, F1) dosyası `ROUTE_MAX_LINES = 120` satırı ve `ROUTE_MAX_HOOKS = 8` hook çağrısını (`\buse[A-Z]\w*\(`) aşamaz; **dosya anahtarlı** | 9 dosya: `_app.tsx`, `_app/settings.tsx`, `index.tsx`, `analytics_.calls.index.tsx`, `analytics_.calls.list.tsx`, `analytics_.outcome.$kind.tsx`, `analytics_.records.tsx`, `analytics.tsx`, `assistants/$assistantId.tsx` | DZ5 7 (kalan olursa DZ5 teslim raporu) |
| Ham `fetch` yalnızca `lib/api-client.ts` | AST: `fetch` tanıtıcısına çağrı; dize / şablon metni sayılmaz, böylece `features/assistants/embed-snippets.ts:58,77` (müşteriye verilen kod örneği metni) ihlal değildir | 0 | — |
| Tek tuş kısayolu yok (§4.1.6) | `addEventListener("keydown"` olan dosyada değiştirici (`ctrlKey\|metaKey\|altKey`) denetimi olmayan tek karakter `key` karşılaştırması; `components/ui` hariç | `routes/_app/settings.tsx` (ölçülür) | DZ5 11 |
| `queryKey: [` satır içi yasak (S14) | regex, `api.ts` / `hooks.ts` dahil; anahtar `<alan>Keys`'ten | 57 | DZ5 7 |
| İzin denetimi yalnızca `can()` / `hasPerm` | ham `includes("platform.` | 11 | DZ5 5 |
| Elle yazılmış API tipi yasak (§4.1.4) | (a) satır içi tip: `api\.(get\|post\|put\|patch\|delete)<\{`; (b) `api.<fiil><T>`'deki `T` üretilmiş şema takma adı olmalı: `T` yerel `interface` / `type T = {` ise ihlal | (a) 16, (b) 4 ad (`BatchTranscript`, `ChatReply`, `RuleApprover`, `RunSummary`) + `lib/chat/types.ts` | DZ5 5 |
| `exhaustive-deps` bastırması gerekçeli | regex: `eslint-disable(-next-line)?\s+react-hooks/exhaustive-deps` ardından `--` ile başlayan açıklama yoksa ihlal. eslint 10.11.0 çekirdeğinde açıklama zorunlu kılan kural yok, `eslint-comments` eklentisi kurulu değil (denetmen ölçtü); yeni eklenti eklenmez. Ek olarak çekirdeğin `linterOptions.reportUnusedDisableDirectives: "error"`'ı açılır | 2: `features/assistants/components/playground.tsx:152`, `components/shared/chat/use-chat-run.ts:138` | DZ5 11 |
| `cn` tek içe aktarma yolu | `cn` yalnızca `"cn"` adından; Vite `resolve.alias` + tsconfig `paths` onu `src/lib/utils.ts`'teki yapılandırılmış `createCn`'e yönlendirir (DZ5 K1-A) | `@/lib/utils` 4 dosya | DZ5 0 |

**Sahip rolü (TL kararı 2026-11-22, §7.18).** `features/users/roles.ts:24,28` hedef kaydın rolünü
(`r.value !== "owner"`, `target !== "owner"`) karşılaştırıyor; backend aynası `modules/platform/domain/users.py`
(`Role.OWNER`). `backend/tests/test_permissions.py:101` regex'i bunu yakalamıyor. **Karar:** aktörün rol adıyla
karar yasağı sürer; hedef kaydın rol değeri veri olarak karşılaştırılabilir, ama yalnızca `features/users/roles.ts`'te
(tek yer, backend aynası); regex `!==|===` ile `"owner"|"admin"|"member"` değişmezine her karşılaştırmayı yakalar,
izinli tek dosya gerekçesiyle listede.

### C2. Ön yüz kod standardı S1–S17 (adım 7)

- **S1** `text-[\d` yasak (`components/ui`, `features/landing` hariç); **S2** renk değişmezi yalnızca `index.css`,
  `landing.css`, izinli logolar; **S3** ham Tailwind paleti izin listesinde; **S4** `role="alert"` yalnızca
  `components/shared`; **S5** `alert-dialog` yalnızca `confirm-dialog`, `sheet` yalnızca `side-panel`; **S6**
  `Intl` / `toLocale…` / `"tr-TR"` / `createObjectURL` yalnızca `lib/format|dates|download`; **S7**
  `refetchInterval` / `staleTime` / zamanlayıcı sayı değişmezi almaz; **S8** depolama yalnızca `lib/storage.ts` +
  `lib/session-state.ts`, anahtar `STORAGE_KEYS`'ten; **S9** durum / ton haritası `Record<string,` olamaz;
  **S10** `status|state|kind|tone|role: string` yasak; **S12** dosya adı = ana bileşen; **S13** `features/<x>/`
  kök adları; **S15** JSON kaynaklı haritalar `Record<(typeof x)[number], …>` (docs/10'a kural); **S16** `lib/` ve
  `components/shared` dışa aktarımının kullanıldığı (her dışa aktarılan ad başka dosyada içe aktarılır; kendi
  taramamız, AST).
- **S11 ayrımı:** *otomatik* — kısıt mesajında sayı gömülmez: `t("…")` metinlerinde ve `schemas.ts` zod
  mesajlarında rakam yasak (yer tutucu `{{max}}`); `schemas.ts`'te `.max(<sayı>)` / `.min(<sayı>)` değişmezi taban
  listeli. *İnceleme kapısı* — bir sayının kısıt kaynaklı olup olmadığı (dolayısıyla `useTenantLimits()`'ten
  gelmesi gerektiği) anlamsaldır: reviewer ve denetmen teslim kapısı docs/10 kontrol listesiyle bakar.
- **S17** kopya blok: normalleştirilmiş **8 satırlık** pencere **3 ya da daha çok** yerde (§4.2.7); TSX'te tek
  öznitelik satırları kısa olduğu için pencere backend'in (6) üstünde. Ön ölçüm 8 grup / 28 dosya (6 satırda 36
  grup). Boşaltan DZ5 3 / 9 / 11.
- **Veri girişi formu (TL kararı 2026-11-22: eklenir; DZ5 denetim önerisi):** `<form` **öğesi** içerip `useForm`
  import etmeyen `features/**` / `components/**` / `routes/**` dosyası taban listeli. Alt bileşene `onSubmit=`
  prop'u geçiren dosya sayılmaz (formun kendisi alt bileşende; DZ5 denetimi 4 dosyada ölçtü); taban sayısı
  adım 7'de bu tanımla yeniden ölçülür. DZ5 adım 8'in tek alanlı arama ayrımı izin listesine gerekçeyle girer.
- **TL kararlarının yeni koda bağlanması:**
  - **Saat dilimi:** `Europe/Istanbul` / `ZoneInfo("…")` / `AT TIME ZONE '…'` değişmezi yalnızca ayar
    tanımında (`hisar_core/config.py` `default_timezone`, DZ3 A5) — backend AST + regex, ön yüz regex. Bugün
    22 `Europe/Istanbul` satırı (test, `.gen.ts`, `openapi.json`, `.md` hariç) + 6 dosyada `AT TIME ZONE` /
    `ZoneInfo`; DZ3 adım 5 boşaltır.
  - **Tablo:** `<table>` / `<Table` + `.sort(` + başlıkta tıklama olup `@tanstack/react-table` import etmeyen
    dosya yasak. Bugün 2: `components/shared/assistant-health.tsx`, `routes/_app/analytics_.outcome.$kind.tsx`.
    TanStack Table §8'de "yürürlükte"; kurulumu DZ5 adım 10 (boşaltan).

### C3. Güvenlik taraması

Bu planda değil. pip-audit, npm audit ve gecelik Trivy DZ3 adım 9'da (eşikler orada: pip-audit her bulguda
kırmızı, istisna yalnızca gerekçeli `--ignore-vuln`; `npm audit --omit=dev --audit-level=high`); §8 satırı zaten
"yürürlükte" (ADR-079). DZ2 yalnızca pyright kilidinin Trivy kapsamına girmesini DZ3 uygulamasına not eder (B3).

### C3. Kural tanımlarının kaynağa döndürülmesi ve izin listesi (adım 7b) — TL kararı 2026-11-23

Adım 7 ölçümü, sürüm 3'teki bazı tanımların TL'nin onayladığı kaynak tanımdan (`docs/denetim/2026-11-22-duzenli-
kod-standardi-onyuz.md:156-166`) geniş kurulduğunu gösterdi; TL "Daralt" ve "İzin listesine al" dedi. Her kalem
ya kaynağa dönüştür ("Yama değildir, çünkü …") ya da §1.1'in yazılı izin yoluyla girer; tabandan izin listesine
gerekçesiz taşıma yoktur (§4.2 › İzin listesi).

- **S2 `components/shared/fabreon-mark.tsx` (izin listesi, kural içi).** Yama değildir, çünkü kaynak tanım renk
  literalini "`index.css`, `landing.css` ve **izinli logo dosyalarında**" serbest bırakır ve sürüm 3 C2 de "izinli
  logolar" der; dc83b7b2 izin listesini eksik kurmuştu. Giderilen bir uygulama hatasıdır.
- **S11 otomatik kısım.** Yama değildir, çünkü kaynağın otomatik kısmı `k("…(en çok|en fazla|en az) \d…")`
  kalıbıdır; sürüm 3'ün "rakam yasak" tanımı kaynaktan genişti. Yalnızca `t("…")` / zod mesajında "en fazla / en
  çok / en az <sayı>" ve `schemas.ts`'te `.max(<sayı>)` sayılır; `.min(0)` / `.min(1)` (boş olamaz) ve kısıtla
  ilgisiz rakamlı metin ("Son 30 gün", tarih aralığı) §7.10 konusu değildir.
- **S6 `toLocaleLowerCase` / `toLocaleUpperCase`.** Yama değildir, çünkü kuralın dayandığı docs/10 tasarım kuralı 7
  ("Tarih/sayı seçili dile göre, elle Intl yazılmaz") tarih ve sayı biçimini konu alır; harf katlama (arama) bu
  kuralın konusu değildir. Sabit yerel (`"tr-TR"`) alt kuralı ayrıca sayılmaya devam eder, gizlenmez.
- **S12 kaynak kalıplar.** Yama değildir, çünkü kaynak tanım çok bileşenli dosyalar için "ad kalıbı izin listesi
  (`parts`, `sections`, `fields`)" der: `*-parts.tsx`, `*-sections.tsx`, `*-fields.tsx` kural içidir.
- **§1.1 yazılı izin yoluyla (kaynakta olmayan genişletmeler; TL "Daralt" / "İzin listesine al", 2026-11-23):**
  S12 için `*-charts.tsx` ve `features/landing` bölüm dosyaları; S5 için
  `features/assistants/components/playground/layout.tsx` ve `run-details.tsx` (S5 tavanı 1'den 3'e). Yol: ADR-094 ek
  2 (karar, gerekçe, tavan, geri dönüş), `docs/denetim/2026-11-23-dz2-izin.md` izin kaydı (TL'nin sözleri, kalemler,
  kapsam) ve §15'e madde (izin listesinin kaldırma koşulu: DZ5 adım 3 / 11 bu dosyaları side-panel ve kaynak ad
  kalıbına taşırsa girdi silinir). Bu üçü adım 8'deki anayasa commit'iyle birlikte, 7b'nin kod commit'inden önce.
- Testler (`code-standard.test.ts` kural tanımları ve kırmızı örnekleri) güncellenir; tabanlar yeni tanımla
  yeniden ölçülür (yalnızca küçülür). Teslim raporunda kural başına dc83b7b2'deki ilk taban ile yeni ölçüm yan yana.

## D. Belge (adım 8)

ADR-094 ek 2 (C3: S11 / S6 / S12 tanımı, S2 / S5 izin girdileri; pyright taban yöntemi B3); docs/10 "Kod standardı" bölümü (her ön yüz kuralı, gerekçe, test; S11 inceleme listesi); docs/08 CI bölümü
(ruff kapsamı `infra/`, pyright adımı); docs/04 yerel komut (`npm ci --prefix tools/pyright`, pyright çalıştırma);
mimari harita (`docs/mimari-harita.md` + etkileşimli harita artifact'i): koruma katmanı satırı. Anayasa metni
adım 1'de yazıldı; burada yalnızca sayılar §15 maddesiyle çelişiyorsa TL onaylı ayrı commit.

## E. Kararlar

| Karar | Durum |
|---|---|
| Tür denetleyicisi | **karar verildi: pyright** (TL, 2026-11-22); açılma düzeni (b) standart + strict listesi (bu plan) |
| pyright kurulum yeri | **karar verildi:** `tools/pyright/` (TL, 2026-11-22; B3) |
| Domain / services açık listesi, harness istisnası (pydantic dahil), `apps/` alt katman tablosu, `worker` giriş noktası | plan kararı; anayasa değişikliği ADR-094 (adım 1) |
| Ruff tabanı | (a) yolu: `select` + `--add-noqa` + RUF100 + taban yorumu sayım testi (B1) |
| 400 satır sınırı testlere | hayır; §4'e yazılır (0.5), `fakes.py` sözleşme başına bölünür (DZ3 A1) |
| Sahip rolü karşılaştırması | **karar verildi:** C1 (TL, 2026-11-22; §7.18) |
| Veri girişi formu kuralı | **karar verildi:** eklenir (TL, 2026-11-22; C2) |
| knip / jscpd | hayır; kendi kısa taramalarımız (S16, S17, backend S7) |
| Güvenlik taraması | DZ3 adım 9 (C3) |

## F. Doğrulama

Adım başı commit (adım 1 anayasa commit'i, 1b denetmen kaydı; 2–8 kod). Her kural için `tmp_path` üstünde
kırmızı örnek testi. Her adımda: ruff (backend + evals + infra), `API_SECRETS_KEY= uv run pytest -q` (pipefail,
çıkış kodu kuyruğa bağlanmadan), pyright yalnızca `tests/test_type_checking.py` üzerinden (adım 5'ten sonra); ön yüzde `prettier --check src e2e`, `tsc -b
--noEmit`, `eslint src --quiet`, `vitest run`. Taban dosyalarının ilk hâli ve "adımda ölçülür" sayıları teslim
raporunda. Plan dosyası kod commit'leri sürerken değişmez; sapma teslim raporuna. Teslimde denetmen teslim kapısı.
E2E yok (davranış değişmiyor; TL isterse).

## G. Bulgu → plan maddesi izleme

| Denetmen kaydı (`2026-11-22-dz2-tasarim.md`) | Plan maddesi |
|---|---|
| 1 ruff taban mekanizması, hazır çözüm notu | B1 (hazır çözüm notu, (a) yolu, kapsam / sayı tablosu, taban yorumu sayım testi) |
| 2 domain açık listesi `hisar_core`'un tamamı | 0.2 (adıyla `DOMAIN_CORE`, dosya başına IO tablosu), A2 |
| 3 services kapalı liste, harness / jwt | 0.3, A3 (pydantic kararı, `jwt` tabanda) |
| 4 `apps/` B2 tanımsız, §4 çelişkisi | 0.4 (alt katman tablosu, süreç kökü cümlesi), A5 (taban 2) |
| 5 `worker` yanlış ad, `PROCESS_MODULES` eksikleri | 0.4, A1 (karşılığı olmayan `main.py` kırmızı; beş eksik adıyla) |
| 6 yeni teknoloji, pyright kurulumu, ADR kapsamı | Amaç ("Yeni teknoloji: pyright"), 0.1–0.9 (ADR-094 kalemleri), B3 (npm, tam sürüm, kilit), adım 1 → 1b → kod sırası |
| 7 pyright açılma düzeni | B3 ((b) seçeneği, yeni dosya testi, eski dosya kipi, başlangıç sayısı, 36 `type: ignore`, `reportUnnecessaryTypeIgnoreComment`) |
| 8 taban semantiği | Amaç (tam eşitlik, dosya → öğe, `tests/baselines/*.json`), 0.7 (§15 "Testle izlenen", §15.9 kaldırma) |
| 9 S4 denetlenemiyor, dinamik kodlar, S6 şema yarısı | B2 (docs/03 düzeni 4a, S4 (iv) taban 11, S6 şema 22) |
| 10 17. bulgu eksik, sahip rolü | C1 (`components/shared` yasağı, sahip rolü öneri + §17 satırı 0.8) |
| 11 eslint gerekçe kuralı, `fetch` yanlış alarm | C1 (regex `architecture.test`, AST ile dize içi sayılmaz) |
| 12 güvenlik taraması DZ3 ile çakışma | C3 (DZ2'den çıktı, DZ3 adım 9'a atıf) |
| 13 eşikler ve kapsam yazılı değil | B1 (C901 12, PLR0915 60, kural başına kapsam, RUF100 100), C1 (rota 120 / 8), C2 (S17 8 satır, S11 ayrımı), B2 (S7 6 satır) |
| 14 400 satır kararı anayasada yok | 0.5 |
| Öneri: kırmızı örnek `tmp_path` | Amaç ("Kırmızı örnek"), F |
| Öneri: taban veri dosyası | Amaç ("Veri dosyası") |
| Öneri: S2 role göre anahtar | B2 S2 |
| Öneri: elle API tipi tespit yöntemi | C1 ((a) satır içi, (b) yerel tip adı) |
| Öneri: DZ1 sırası | Giriş (DZ1 v4 UYGUN; DZ2 kodu DZ1 teslim kapısından sonra) |
| Kaynak kayıtlar (DZ1 §E eşlemesi) | backend 1 → A1, 2 → A2, 5 → A3, 6 → A4 + 0.7, 8 → B3, 12 → B1, 16 → A5; notlar: 400 satır → 0.5, harness istisnası → 0.3; ön yüz 17 → C1; yığın 4 → A1, 19 → B1; kod standardı backend S1–S12 → B1–B2; ön yüz S1–S17 → C1–C2 |
