PLAN SÜRÜMÜ: `28d77b3309fb2f855221b05f9c8422a897880b2d` — `docs/planlar/BK.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Sürüm 1'in dokuz bulgusu ve dört önerisi plana doğru işlenmiş. Tüketici haritasını sembol düzeyinde AST taramasıyla yeniden ölçtüm; eksiksiz çıktı. D3'ün genişletilmiş kapsamı, 4a–4f ve 5b adımları ve planner'ın ops CLI bulgusu da uygun. Tek bir şart kaldı: adım 3 `OpsSettings` / `get_ops_settings` için eski yerde yeniden dışa aktarım öngörüyor. Bu, portal-api'den ops-api'ye yeni bir süreçler arası içe aktarma yaratır; adımın kendi kabul ölçütü ("`cross_service` boş") bu hâliyle sağlanamaz.

BULGULAR (önem sırasıyla):

1. [ANAYASA §15 (tabana yeni ihlal eklenmez), §3 süreçler arası içe aktarma (`tests/arch_rules.py:176` `cross_service_imports`)] docs/planlar/BK.md D1 › "Ekle → tüketiciler geçer → kaldır" madde 1 ve adım 3 kabulü — yeniden dışa aktarımın yönü yanlış.
   - **Sorun:** Plan `OpsSettings` ile `get_ops_settings`'i `apps/ops_api/config.py`'ye taşıyor. Ardından eski yer `apps/portal_api/config.py`'de açık yeniden dışa aktarım (`OpsSettings`, `get_ops_settings`) bırakıyor. Bu, `apps/portal_api/config.py → apps.ops_api.config` içe aktarmasıdır.
   - **Kanıt:** `cross_service_imports` her sürecin başka bir sürecin paketini içe aktarmasını sayıyor (`arch_rules.py:176–185`); bugün bu yönde girdi yok (`backend/tests/baselines/cross_service.json`).
   - **Etki:** Adım 3'ün "`cross_service` boş" ölçütü ancak tabana yeni satır eklenerek geçilebilir; bu yasak. Ayrıca müşteriye açık portal süreci, operatör ayar modülünü yükler hâle gelir. `test_customer_portal_does_not_import_operator_modules` `apps.ops_api.config`'i listesinde aramadığı için bu ters yükleme testte görünmez.
   - **Düzeltme:** Hiçbir adımda yeni süreçler arası girdi oluşmasın. Örnek sıra:
     - adım 3: `OpsSettings` / `get_ops_settings` tanımı `apps/portal_api/config.py`'de kalır; `apps/ops_api/config.py` onu açıkça yeniden dışa aktarır. Böylece yalnızca var olan ops → portal config satırları geçici olarak kalır. Ops dosyaları ve platform testleri `apps.ops_api.config`'ten alır.
     - adım 4e: test-engineer tüketicileri (`tests/live/` 5 dosya, `tests/test_openapi_contract.py`, `tests/test_proxy_allowlist.py`) `apps.ops_api.config`'e geçirir.
     - adım 5: tanım `apps/ops_api/config.py`'ye taşınır, portaldaki tanım silinir. `cross_service` burada 0 olur.
   - Adım 3 ve 5'in kabul ölçütleri buna göre yazılsın: 3'te yalnızca config satırları kalır, 5'te 0. D5-1'deki "§15.9 adım 5'ten sonra kapanır" cümlesi zaten bununla uyumlu.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-bk-tasarim.md`, sürüm 1 @ 13a129db):
1. Tüketici haritası → **karşılandı**.
   - Kanıt: Kendi AST taramamda (`from apps.portal_api.<m> import …`, taşınan semboller, ops dışı bütün `*.py`) çıkan her dosya haritada doğru sahiple ve doğru adımla geçiyor:
     - 4a: voice `api/voice/{agent,batches,calls,detect,library}.py`, `wiring/voice.py`;
     - 4b: `wiring/connections.py`;
     - 4c: `wiring/{harness,tasks}.py`;
     - 4d: `wiring/knowledge.py`, `tests/contracts/knowledge/{test_collections,test_library}.py`, `scripts/load_documents.py`;
     - 4e: `tests/db/` 13 dosya, `tests/contracts/conftest.py`, `tests/live/` 5 dosya, 4 kök test;
     - 4f: `infra/drill/drill_run.py`;
     - 3: platform dosyaları.
   - `deps.X` öznitelik başvurularından adım 7'nin sağlayıcılarını kullananlar yalnızca `tests/portal_api/api/{conftest,test_auth_api}.py`; adım 7'nin dosya listesine yazılmış.
   - Adım 1 / 4a çakışması aynı ajanda sıralanmış.
   - Tek sorun yeniden dışa aktarımın yönü (yukarıda bulgu 1).
2. Saat dilimi kapsamı → **karşılandı**.
   - Kapsamda: 12 `RunStats` yöntemi ve `activity` aralığı, `ratings_daily`, görünüm sınırları, `today` kurumdan.
   - Çağıranlar ölçüldü: ürün kodunda yalnızca `apps/portal_api/views/*` ve `api/views/usage.py`; testlerde `tests/contracts/harness/test_run_stats.py`, `tests/db/test_assistant_runs.py`, `tests/db/test_general_assistant.py`, `tests/live/test_assistant_health_live.py`. Hepsi 13 / 14'te.
   - Görünüm servislerini doğrudan kuran tek test `tests/portal_api/api/test_ops_api.py`; adım 14'te.
   - Gece yarısı tutarlılık testi (günlük toplam = özet toplam, `zoneinfo`) davranış ölçüyor.
3. Adım 14 / 15 test dosyaları ve yol → **karşılandı**. `apps/shared/views/assistant_health_service.py` yolu düzeltilmiş; `tests/db` dosyaları dağıtılmış ve çakışma tablosu var.
4. `pyproject.toml` / D5-3 → **karşılandı**. Adım 3'ün listesinde var; D5-3 (a) "strict listesine alınan, taşınan ya da bölünen".
5. `_OPS_FILES` → **karşılandı** (adım 5b). Bulgu 1'in düzeltmesinden sonra da geçerli: `get_ops_settings` portaldan adım 5'te kalkıyor.
6. Bağlı dosya sahipleri ve kural düzeltmesiyle kalkan satır → **karşılandı**. Satırlar gerçek sahiple yazılmış; D5-3 (b) A1'de. D5-3 (b) metni A1 anayasa incelemesinde kapı atlatma açısından ayrıca bakılacak.
7. TOTP testi → **karşılandı**.
   - Test `backend/tests/test_totp_code.py`; emsali `tests/test_gpu_targets.py` (`spec_from_file_location` ile `infra/` betiği) var.
   - CI'ın tam `pytest -q` adımına giriyor.
   - `infra/totp_code.py` ruff kapsamında (`ci.yml:60` `ruff check … ../infra`).
8. "12 dosya" → **karşılandı** (10 dosya).
9. `docs/mimari-harita.md` ve `api/voice/schemas.py` → **karşılandı**.

Öneriler ve anayasa boşluğu:
- Adım 1, eksik anahtar → karşılandı (`None` varsayılan, anahtar yokken 200 ve `null` testi, adım 18'de `null` çizimi). Yeni yanıt şeması olduğu için ADR-098 ek 2'nin "tüketici derlemesini kırmama" ölçütü etkilenmiyor.
- Adım 19 `calculateConfigForFile` → karşılandı.
- Adım 21 `security` danışması ve kurulum yolu → karşılandı.
- Adım 14 spot görsel kontrol → karşılandı.
- Anayasa boşluğu → K16, TL kararı "test-engineer (Önerilen)", A1'e girecek.

Yeni öğelerin incelemesi:
- **4a–4f:**
  - Her sahip yalnızca kendi yolunda.
  - Adımlar birbirinden bağımsız; adım 5'in `git grep` ve Python süzgeci ölçütleri çok satırlı içe aktarmayı da yakalıyor.
  - 4f'in kabulü (ruff + içe aktarma denetimi, betik koşulmaz) yeterli.
- **5b:** sıra ve sahip doğru (2 → 4e → 5b, aynı sahip).
- **Planner'ın ek bulgusu (`cli.py:121,199`):** doğru.
  - Komutlar zaten ops-api kapsayıcısında koşuyor (`infra/Makefile:11` `OPS_EXEC`, `OPS_RUN`).
  - `OpsSettings`, `PortalSettings`'in alt sınıfı (`apps/portal_api/config.py:159`).
  - `get_ops_settings()` aynı ortamı okuyor; davranış değişmez.
- **D3 yeni yardımcısı:** `apps/shared/views/days.py` sağlık, içgörü, değer, kullanım ve ops görünümlerinde kullanılıyor; erken soyutlama değil.
- **Saat kaynağı:** `now: Callable` bağlamadan veriliyor; iç istek durumu tutulmuyor.

ÖNERİLER (karar etkilemez):
- **Adım 21, ret koşulunun cümlesi:** "`HISAR_ENV` `local` değilse ve Keycloak adresi … değilse reddeder" cümlesi düz okunursa yalnızca iki koşul birden bozulunca reddeder. Ayrıca compose iç adı `keycloak` sunucuda da aynı. Uygulama "iki koşuldan biri sağlanmazsa reddeder" olarak yazılsın; emsal `tests/live/conftest.py:60` (`HISAR_ENV != "local"` → çıkış). Teslim kapısında bakılacak.
- **`backend/hisar_core/config.py:9–10` belge dizesi:** `PortalSettings` ve `OpsSettings` için `apps/portal_api/config.py` yolunu gösteriyor. Adım 3 / 5'te güncellenmesi önerilir (platform-engineer'ın dosyası).
- **`current_session`:** Adım 5 bu fonksiyonu `wiring/platform.py`'ye taşıyor. `security.py` onu kendi kullanımı için içe aktardığından, `api/voice/agent.py` (voice-engineer) ve `api/platform/signup.py` bu adı `security.py` üzerinden örtük olarak almaya devam eder. Bu kural ihlali değil. Yine de iki dosya doğrudan `wiring/platform.py`'den alırsa ad tek yerden okunur: biri 4a'da, öteki 5'te.

Koşulan testler: koşulmadı (tasarım kapısı). Ölçümler:
- `git diff 13a129db 28d77b33 -- docs/planlar/BK.md`;
- taşınan sembolleri içe aktaranlar için AST taraması (`python3 -I`, oturum geçici dizininde);
- `git grep` ile `RunStats` çağıranları, görünüm servisi kullanıcıları ve `deps.X` başvuruları;
- `tests/arch_rules.py:176` ve `tests/test_architecture.py:125–151` okundu;
- `infra/compose.yml` içindeki ops-api ortamı okundu.

Ana ağaçta değişiklik yok.

Doğrulanamayan risk: Keycloak `partialImport`'un `otp` kimlik bilgisini kabul edip etmediği. Plan bunu adımın ilk işi olarak deniyor; kabul etmezse adım durur.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/BK.md
- /Users/salihyakici/Documents/hisar/backend/tests/arch_rules.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_architecture.py
- /Users/salihyakici/Documents/hisar/backend/apps/portal_api/config.py
- /Users/salihyakici/Documents/hisar/backend/apps/ops_api/config.py
- /Users/salihyakici/Documents/hisar/backend/hisar_core/config.py
