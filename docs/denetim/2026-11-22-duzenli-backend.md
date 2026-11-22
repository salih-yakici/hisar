PLAN SÜRÜMÜ: main HEAD e194e39a98b4688ab3541f1d045c90d6cbe01030 (`git rev-parse HEAD` ile doğrulandı). Düzenli denetim (ANAYASA §12), kapsam: backend/ (modules, hisar_core, apps, tests).
KARAR: ŞARTLI UYGUN
ÖZET: Çekirdek değişmezler temiz. B1 tablo sahipliği, B2 sözleşme import'u, RLS + FORCE meta testi, DBOS'ta yalnızca kimlik, içerik loglama ve model adı kuralları ihlalsiz. Ruff ve tam takım yeşil, testlerde hiç mock yok. Buna karşılık mimari korumalarda açıklar var ve bu açıklar §4 ihlallerini görünmez kılıyor: 10 süreçten 6'sı katman ve süreç kökü testlerinin dışında, domain katmanındaki kütüphane yasağı kapalı bir liste olarak tutuluyor (yalnızca sayılanlar yasak), servisten adaptöre import yakalanmıyor, ops-api istisnası çift düzeyinde tutulduğu için yeni import'u engellemiyor. Ayrıca saat dilimi kod sabiti (§7.15), portal API testlerinin dayandığı 70 sahte sınıfın hiçbirinin gerçek uygulamaya karşı doğrulanmaması (§9) ve kiranın yaşam sinyalsiz olması (§5) sınıfında borçlar var. Kritik bulgu yok. Şartlar: yüksek bulgular (1–4) için TL onaylı düzeltme planı açılır; orta bulgular plana takvimlenir.

ÖLÇÜMLER

| Ölçüm | Değer | Kanıt |
|---|---|---|
| ruff (`uv run ruff check .`) | All checks passed | komut çıktısı |
| Tam takım (`API_SECRETS_KEY= uv run pytest -q`) | 3005 geçti, 4 atlandı, 32 seçilmedi; 185 sn; çıkış 0 | çıktı |
| Test fonksiyonu (`def test_`) | 2024 | grep |
| Mock (`MagicMock` / `AsyncMock` / `mock.patch`) | 0; `monkeypatch.setattr` 33 (modül servisine / domain'ine yönelik 0) | grep |
| `except Exception` / `BaseException` (kod) | 61 / 5; hepsi yeniden yükseltiyor ya da `exc_info` ile logluyor (test_logging); `contextlib.suppress(Exception)` 4 (test kapsamı dışında) | grep |
| `noqa` (kod) | 149; bunların 106'sı kullanılmıyor (RUF100). `BLE001` 52 kez yazılmış ama BLE kuralı seçili değil | `ruff --extend-select RUF100` |
| `type: ignore` (kod) | 36; CI'da tür denetleyicisi yok (mypy / pyright yok) | pyproject, CI |
| Tip notu eksik (ANN001 / ANN201 / ANN202) | 753 | `ruff --select ANN…` |
| services/ + domain/ içinde `Any` | 97 | grep |
| Karmaşıklık (C901 / PLR0912 / PLR0915) | 34 / 21 / 9 | ruff (seçili değil, ölçüm) |
| 300 satırı aşan kod dosyası (bölünme sinyali) / ≥380 satır | 27 / 6 (`engine.py` 400, `mcp_service.py` 399, `platform/ports/core.py` 392, `agent_runner.py` 391, `voice/contract/core.py` 386, `portal_api/api/platform/schemas.py` 385) | wc |
| 50 satırı aşan işlev / 80 satırı aşan | 32 / 6; en büyük `harness/services/engine.py:122 run` 279 satır, `apps/portal_api/main.py:80 create_app` 136 | ast |
| En büyük test dosyası | `tests/portal_api/fakes.py` 2770 satır (70 sahte sınıf) | wc |
| POST uçları / `Idempotency-Key` kullanan router dosyası | 132 / 4 | grep |
| Sözleşme Protocol'leri / adı sözleşme testinde geçen / hiçbir testte adı geçmeyen | 93 / 28 / 38 | ast + grep |

Modül başına (kod satırı, `tests/modules/<m>` + `tests/contracts/<m>` satırı, test sayısı, test/kod oranı, `tests/db` dosyası):

| Modül | Kod | Test satırı | Test | Oran | db dosyası |
|---|---|---|---|---|---|
| harness | 12806 | 6283 | 326 | 0,49 | 22 |
| platform | 8958 | 4632 | 273 | 0,52 | 26 |
| voice | 5068 | 3293 | 130 | 0,65 | 2 |
| studio | 4798 | 1126 | 54 | 0,23 | 21 |
| knowledge | 4249 | 2025 | 101 | 0,48 | 17 |
| connections | 4080 | 1073 | 55 | 0,26 | 18 |
| conversations | 3038 | 486 | 18 | 0,16 | 17 |
| sandbox | 2022 | 1144 | 44 | 0,57 | 0 (Postgres sözleşme testinde) |
| evaluation | 1883 | 506 | 23 | 0,27 | 2 |
| inference | 1303 | 608 | 35 | 0,47 | 1 |
| marketplace | 919 | 277 | 11 | 0,30 | 3 (sözleşme testi yok) |
| hisar_core | 3044 | — | — | — | — |
| apps/portal_api | 11142 | — | — | — | — |

Koruma testlerinin kapsadığı / kaçırdığı:
- **Kapsıyor (yeşil):** tablo sahipliği (§2'den okunuyor), modüllerin yabancı tabloya dokunmaması, `modules/` içinde B2, katman başına göreli import, SQL'in tespit edilebilirliği, `chunks` yazımının yalnızca port adaptöründe olması, `hisar_core` iş kavramı ve tablo erişimi, dosya boyutu (kod), görünümler, RLS + FORCE meta testi, DBOS'ta yalnızca kimlik, log standardı.
- **Kaçırıyor:**
  - (a) `test_architecture.SERVICES` yalnızca 4 süreci içeriyor. voice_service, rag_service, sandbox_service, api_bridge, litellm_admin ve sandbox_egress süreç kökü, config ve ports import'u, süreçler arası import ve iç katman kurallarının dışında.
  - (b) `test_modules.PROCESS_MODULES` içindeki `"api_bridge"` anahtarı var olmayan bir yolu gösteriyor (ölü giriş). Tablo erişimi denetimi rag_service, sandbox_service ve litellm_admin'i kapsamıyor.
  - (c) Katman testi domain ve services için kapalı liste (`FRAMEWORKS`) kullanıyor: listede olmayan her kütüphane geçiyor. Servisten kendi adaptörüne import ve domain'den sözleşme / çekirdek import'u hiç denetlenmiyor.
  - (d) B2 testi `apps/` ağacını tümüyle atlıyor.
  - (e) `test_module_units_type_foreign_data_with_contracts` yalnızca `*/ports.py` dosyasına bakıyor. `harness/ports/` ve `platform/ports/` paketleri dışarıda kalıyor (bugün ihlal yok).
  - (f) İşlev boyutu, tür denetimi ve uygulama sorgusunda `tenant_id` süzgeci (§7.1) için koruma yok.
  - (g) `contextlib.suppress(Exception)` test_logging'in kapsamı dışında.
  - (h) `BASELINE_CROSS_SERVICE` import düzeyinde değil, süreç çifti düzeyinde tutuluyor.

BULGULAR (önem sırasıyla)

**Yüksek**

1. **[ANAYASA §4 süreç kökü, §9 mimari testleri, §15 cırcır] backend/tests/test_architecture.py:21-22, backend/tests/test_modules.py:22-33 — korumanın açığı gerçek ihlalleri gizliyor.**
   - Kanıt: `SERVICES = sorted([*(… (p / "main.py").is_file()), "apps/portal_api", "apps/ops_api", "apps/ingest_worker", "apps/agent_service"])`. Altı süreç kapsam dışında.
   - Bu açıktan geçen ihlaller: `apps/voice_service/worker.py` (giriş noktası, §4 listesinde yok; 13 adaptör / iş akışı import'u) ve `apps/sandbox_service/backends.py` (bağlama, kök dosya adı listede yok).
   - `PROCESS_MODULES` içindeki `"api_bridge": {"connections"}` anahtarı `backend/api_bridge`'i arıyor; böyle bir dizin yok, giriş ölü.
   - Düzeltme: `SERVICES` ve `TABLE_PROCESSES` `apps/*/main.py`'den türetilsin. `worker` ya giriş noktası olarak §4 listesine eklensin (TL + ADR) ya da dosya `dependencies` / giriş noktası adına taşınsın. `backends.py` → `dependencies.py`. Ölü `api_bridge` girişi `apps/api_bridge` olsun.

2. **[ANAYASA §4 katman tablosu (domain: yalnızca stdlib + `hisar_core.errors`)] domain katmanında çerçeve ve dış kütüphane import'u var.**
   - Kanıt:
     - `modules/knowledge/domain/documents/parsers/office.py:25-27,60,86` (`docx`, `openpyxl`, `pptx`, işlev içinde)
     - `modules/knowledge/domain/documents/parsers/pdf.py:58-60` (`pdfplumber`, `pdfminer`)
     - `modules/harness/domain/subtask.py:11` (`from pydantic import BaseModel, Field`)
     - `modules/marketplace/domain/package.py:17` (`langchain_core.utils.mustache`)
   - `FRAMEWORKS` (tests/arch_rules.py:4-7) kapalı liste olduğu için hiçbiri yakalanmıyor.
   - Ek olarak 60'tan fazla domain dosyası kendi / başka modülün `contract`'ını ya da `hisar_core.{permissions, limits, resource_access, text, urls, identity}`'yi import ediyor (ör. `modules/studio/domain/publish.py:11-13`). Bu, tablonun lafzına aykırı; ama yerleşik uygulama. Anayasa ile kod ayrışmış durumda.
   - Düzeltme: ayrıştırıcılar `knowledge/adapters/parsers/` altına, §8'deki "ayrıştırıcı kayıt defteri" olarak taşınsın. Pydantic modeli ve mustache kullanımı services / adaptöre alınsın. Domain kuralı açık listeye çevrilsin (stdlib + `hisar_core` + `modules.*.contract`). Bu genişletme anayasa değişikliğidir ve TL kararı ister; karar verilene kadar anayasa boşluğu olarak duruyor.

3. **[ANAYASA §9 sözleşme ("sözleşme, gerçek uygulamasına ve sahtesine karşı aynı testle doğrulanır"), §5 L, §9 API çapraz kiracı] backend/tests/portal_api/fakes.py — portal API testleri doğrulanmamış sahtelere dayanıyor.**
   - Kanıt: 2770 satır, 70 sahte sınıf (`_FakeAssistants`, `_FakeCollections`, `_FakeConversations`, `_FakeMcp`, `_FakeRuns`…). `tests/contracts` altında bu dosyayı import eden test sayısı 0.
   - 67 API test dosyasının 24'ünde çapraz kiracı / 404 senaryosu var, hepsi bu sahtelerin davranışını ölçüyor.
   - Sözleşme Protocol'lerinin 38/93'ünün adı hiçbir testte geçmiyor (studio 10/17, connections 6/9, knowledge 5/10, inference 5/7). `tests/contracts/marketplace/` yok (`Installations`, `InstalledAgents` test edilmiyor).
   - Düzeltme: sözleşme başına `tests/contracts/<m>/` testleri `params=["sahte", "postgres"]` ile yazılsın (`test_sandbox_domains.py` emsal). Portal sahteleri bu sözleşme sahteleriyle değiştirilsin. Marketplace sözleşme testi eklensin.

4. **[ANAYASA §7.15 ("Bölge, kurulum yeri … yapılandırmadandır"), §7.10, §4.2.7, §16 çok bölge] saat dilimi en az 8 kod noktasında sabit.**
   - Kanıt:
     - `modules/harness/domain/tasks.py:17` `TIMEZONE = "Europe/Istanbul"`
     - `modules/harness/services/agent_runner.py:64` `ISTANBUL = ZoneInfo("Europe/Istanbul")`
     - `apps/portal_api/views/usage_service.py:30` (aynı sabit, ikinci tanım)
     - `modules/voice/domain/batches.py:12` `ZONE = ZoneInfo("Europe/Istanbul")  # … (kurumlar Türkiye'de)`
     - SQL içinde: `modules/harness/adapters/pg_run_stats.py:60-61`, `modules/voice/adapters/pg_call_insights.py:26,161`
     - Modele giden metin: `modules/harness/domain/prompt.py:92`
   - Bu yapı tek bölge varsayımı taşıyor ve §16'daki "çok bölge" yapı taşını tıkıyor. Aynı sabit dört ayrı yerde tanımlı.
   - Düzeltme: kurum (ya da kurulum) saat dilimi yapılandırmadan gelsin: kurum ayarı ya da `limits.toml` / kurulum ayarı (TL seçer). Tek tanım platform sözleşmesinden okunsun. SQL'e parametre olarak geçsin.

**Orta**

5. **[ANAYASA §4 katman tablosu (services adaptör import edemez), §5 D] modules/connections/services/api_connections_service.py:22.**
   - Kanıt: `from modules.connections.adapters.openapi_reader import parse_spec_text`. Katman testi yalnızca `FRAMEWORKS`'e baktığı için yakalanmıyor.
   - Düzeltme: okuyucu bir porta bağlansın ve bağlamada enjekte edilsin. Ya da YAML/JSON okuma `hisar_core` altyapısına, denetim domain'e alınsın. Katman testine "services → kendi adapters/repositories" yasağı eklensin.

6. **[ANAYASA §15 cırcır, §1.1 madde 5] backend/tests/test_architecture.py:26 — taban listesi yeni ihlali engellemiyor.**
   - Kanıt: `BASELINE_CROSS_SERVICE = {("apps/ops_api", "apps/portal_api")}` süreç çifti düzeyinde. Bugün 25 import var (`apps/ops_api/{main,dependencies,cli}.py`, `api/{ops,templates,schemas,wait_phrases}.py`, `views/health.py`). Yeni bir import testi kırmaz.
   - §15.9 bu taşımayı "ertelendi" diye kaydediyor; kaldırma aşaması yazılı değil.
   - Düzeltme: taban listesi `(dosya, import)` düzeyine indirilsin (yalnızca silinebilir). §15.9'a kaldırma aşaması yazılsın.

7. **[ANAYASA §4.2.2, §4 "Fonksiyon tek iş yapar", §4.2.10] modules/harness/services/engine.py:122-400.**
   - Kanıt: `run` 279 satır ve 17 parametre (`depth`, `resuming`, `nested` davranış seçiyor). `__init__` 22 bağımlılık alıyor, `members: Any = None`, `sink=None` tipsiz. Dosya tam 400 satır.
   - Benzer durumlar: `connections/services/mcp_service.py:60 connect` 84 satır (kimlik kipine göre `if mode == "user"` dalları), `harness/services/agent_runner.py:306 _stream_events` 81 satır.
   - Toplam: 27 dosya 300 satır sinyalini aşıyor; 6 dosya sınıra 20 satırdan yakın.
   - Düzeltme: koşu kurulumu (araç seçimi, bellek, katmanlar, grafik) adlı adımlara bölünsün. Alt asistan parametreleri tipli bir değer nesnesinde toplansın. İşlev boyutu için koruma eklensin (ör. ruff C901/PLR0915 eşikli, taban listesiyle).

8. **[ANAYASA §4.2.10 "Tipler zorunlu", `Any` yalnızca dış sınırda] tür denetimi yok.**
   - Kanıt: pyproject ve CI'da mypy / pyright yok. 36 `type: ignore` hiçbir denetleyiciye karşılık gelmiyor. Çoğu `apps/portal_api/api/*` içinde ve domain'deki `str` alanları şemadaki `Literal`'e eşlerken çıkan uyumsuzluğu örtüyor (ör. `apps/portal_api/api/connections/mcp.py:68,132,199-202,239,266,292-293`). Tip notu eksiği 753, services/domain'de `Any` 97.
   - Düzeltme: bir tür denetleyicisi seçilsin (TL kararı, §8 test ve kalite satırı). Domain değer kümeleri `Literal` / `Enum` olsun. Düzeltildikçe `type: ignore` satırları kalksın.

9. **[ANAYASA §5 "Kira (lease) + heartbeat", §7.10, §1.1 madde 1] modules/harness/adapters/redis_gate.py:23,60-61, modules/harness/services/agent_runner.py:103-120.**
   - Kanıt: `LEASE_S = 1800  # en uzun asistan koşusundan uzun (araç zaman aşımı × tur + alt asistan)`. Değer, yapılandırmadan gelen kısıtlardan (`tool_call_timeout_s`, `agent_max_turns`, `delegate_timeout_s`) türüyor ama sabit. Kısıt yükseltilirse kira koşu bitmeden düşer.
   - Kira tutanın yaşam sinyali yok: çöken kopya kurumun yuvasını 30 dk tutar. Çıkış kendi kirasını değil `ZPOPMIN` ile en eski kirayı siler. `JOIN_MAX_S = 1800` (`thread_runs.py:30`) aynı değerin ikinci kopyası.
   - `GateLease` iptalden kaçmak için ayrı görev ve modül düzeyinde global `_RELEASES` kümesi kullanıyor. anyio'nun belgelenmiş mekanizması ise `CancelScope(shield=True)`: "you need to enclose it in a shielded cancel scope" (anyio.readthedocs.io/en/stable/cancellation.html, Finalization).
   - Düzeltme: kira üyesi giriş kimliğiyle silinsin. Tutan, kirasını yaşam sinyaliyle tazelesin; süre kısa olsun. Üst süre kısıtlardan hesaplansın. Bırakma shield'lı kapsamda yapılsın.

10. **[ANAYASA §5 Saga ("durum alanı + idempotent adımlar + zaman aşımı + kayıt"), §5 Idempotency] modules/connections/services/mcp_service.py:107-136, modules/connections/services/api_connections_service.py:~100-118.**
    - Kanıt: önce LiteLLM'de sunucu yaratılıyor, sonra DB'ye yazılıyor. Telafi yalnızca bellekte (`except BaseException: … delete_server`). Süreç arada düşerse LiteLLM'de yetim sunucu kalır; uzlaştırıcı ya da durum kaydı yok.
    - Ad tekilliği bir işlemde denetleniyor, yazım ayrı bir işlemde (yarış). Dış sistemde kaynak yaratan `POST /connections` ve `/api/connections` `Idempotency-Key` almıyor. 132 POST ucundan yalnızca 4 router dosyası idempotency kullanıyor.
    - Düzeltme: dış kaynak yaratan uçlar için §5 kapsamı kararlaştırılsın. Bağlantı açma ya DBOS iş akışı olsun (durum alanı + idempotent adımlar), ya da deterministik sunucu adıyla idempotent yaratım + `Idempotency-Key` ile yapılsın.

11. **[ANAYASA §6.1 Ç3 ("nesne alanlarında istek durumu tutulmaz")] modules/harness/services/harness.py:195-243.**
    - Kanıt: `HisarMiddleware` koşu durumunu nesnede tutuyor: `self._rounds_seen`, `self.fallback_used = True`, `allow()` ile büyüyen `self._allowed`. Benzerleri `Toolbox.last_exec` (`toolbox.py:168`) ve `BrowserTools.steps` (`browser_tools.py:77`).
    - Çerçevenin yolu `AgentMiddleware.state_schema` ile ajan durumunu genişletmek: "middleware can extend the agent's state with custom properties" (docs.langchain.com/oss/python/langchain/middleware/custom). Nesne alanındaki durum onaydan devamda checkpoint'e girmez.
    - Not: `ModelFallbackMiddleware` / `ModelRetryMiddleware`'in kullanılmaması H20 adım 4'te kaynak kanıtıyla gerekçelendirilmiş; bulgu değil.
    - Düzeltme: tur sayısı, yedek model kararı ve açılan araçlar `state_schema` alanlarına taşınsın.

**Düşük**

12. **[ANAYASA §4.2.8 ölü kod, §1.1 madde 5] 106 kullanılmayan `noqa`.**
    - Kanıt: `ruff check . --extend-select RUF100` → `106 RUF100 unused-noqa`. `BLE001` 52 kez yazılmış ama BLE seçili değil; gerekçe işaretleri hiçbir denetime bağlı değil.
    - Düzeltme: ya BLE seçilsin ya `noqa`'lar silinsin. RUF100 seçilsin.

13. **[ANAYASA §4.2.6] sessiz yutma ve gerekçesiz geniş yakalama.**
    - `modules/sandbox/adapters/egress_proxy.py:51,90,100,115`: `with contextlib.suppress(Exception):` (test_logging bunu görmüyor).
    - `hisar_core/db.py:41`: `except Exception:` → parola değiştiyse logsuz yeniden deneme. Her hatada değil, yalnızca kimlik doğrulama reddinde yeniden denenmeli. SQLAlchemy'nin `do_connect` olayının kullanımı doğru.
    - Düzeltme: soket kapatmada `OSError` daraltılsın. `db.py`'de psycopg kimlik doğrulama hatası daraltılsın ve yeniden deneme `info` / `warning` ile loglansın. test_logging `suppress(Exception)`'ı da kapsasın.

14. **[ANAYASA §4.2.9] SR (sabit rol) sonrası eskimiş yorumlar.**
    - `hisar_core/config.py:73` ("geçici kullanıcı kasadan gelir")
    - `modules/harness/adapters/checkpointer.py:7-9` ("Kasanın geçici veritabanı kullanıcısıyla … bağlantı ömrü kimlik yenileme süresini aşmaz"; havuzda `max_lifetime` yok)
    - `apps/ops_api/commands/__init__.py:1`, `apps/ops_api/commands/limits.py:7`
    - Düzeltme: yorumlar sabit rol + döndürme modeline göre güncellensin.

15. **[ANAYASA §4 "Bağlama … dependencies, ops_dependencies ve giriş noktaları"] apps/ops_api/commands/realms.py:15.**
    - `from modules.platform.adapters.pg_ops import PgOpsDirectory`: bağlama listesinde olmayan bir dosya adaptör kuruyor. B2 testi `apps/`'i atladığı için görünmüyor.
    - Düzeltme: kurulum `ops_dependencies` / `dependencies`'e alınsın; B2 testi `apps/`'in bağlama dışı dosyalarına uygulansın.

16. **[ANAYASA §9, M6 K3 koruması] backend/tests/test_modules.py:277.**
    - `glob("*/ports.py")` paketleri atlıyor; `harness/ports/{core,tasks}.py` ve `platform/ports/core.py` içindeki `*Unit` sınıfları denetlenmiyor. Bugün `Any` alan yok.
    - Düzeltme: `*/ports/*.py` de taransın.

ÖNERİLER (karar etkilemez)
- **Anayasa çelişkisi:** §7.2 "Her süreç kasanın verdiği **geçici** kullanıcıyla" diyor; §8 (OpenBao satırı, "sabit rol") ve §15.28 ("geçici kullanıcıdan kasanın döndürdüğü sabit role") başka bir model anlatıyor. TL'nin §7.2 metnini düzeltmesi gerekir (anayasa değişikliği). Kodda bu çelişki çözülmez.
- **Anayasa boşluğu:** §4'teki 400 satır sınırının testleri kapsayıp kapsamadığı yazılı değil (`tests/portal_api/fakes.py` 2770, `tests/modules/harness/test_agent_runner.py` 1461 satır). TL karar vermeli.
- **Anayasa boşluğu:** harness `services/` katmanı LangChain / LangGraph import ediyor. §6.1 "çerçeve sarmalanmaz" ile uyumlu, ama §4 katman tablosunda bu istisna yazılı değil. Tabloya açıkça eklenmesi önerilir.
- **İzleme:** test/kod oranı en düşük modüller conversations (0,16, 18 test) ve studio (0,23). Değişiklik geldiğinde ilk güçlendirilecekler bunlar.
- **İzleme:** §15.30 (YT2 taşıma kodu) yerinde ve işaretli (`pg_sso.py:88`, `realm_members.py:143`, `keycloak_realm_sso.py:67`). Kaldırma koşulunun (sunucuda `kc-sync-realms` raporu) gerçekleşip gerçekleşmediği bu denetimde doğrulanmadı.
- **İzleme:** `apps/portal_api/main.py:80 create_app` 136 satır; bileşimin bölünmesi bir sonraki dokunuşta ele alınabilir.

Ölçüm betikleri depoya yazılmadı. Geçici kopyaları şu dizinde: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/ (funcs.py, layers.py, tenant.py, proto.py, state.py, elif.py, pytest.txt).
