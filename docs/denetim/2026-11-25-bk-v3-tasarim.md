PLAN SÜRÜMÜ: `c3a2671e2bb62a1ed5534a9509dfaedbb809eaf4` — `docs/planlar/BK.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: Planner'ın ölçümü doğru: 2. tur kaydında önerdiğim sıra tabana yeni bir anahtar ekliyordu ve o öneriyi düşürüyorum (aşağıda). Sürüm 3'ün `apps/shared/config.py` üzerinden giden yolu bu sorunu çözüyor. Yeni bir sorun var: adım 3 `OpsSettings` / `get_ops_settings`'i portal config'ten hemen kaldırıyor. Oysa test-engineer'ın üç tüketicisi (adım 4e'de geçecek) bu adlar portal config'ten alınmaya devam ediyor. Adım 3'ün tam test takımı bu yüzden kırmızı olur. Düzeltme tek satırlık bir sıra değişikliği.

Önceki kararın düzeltmesi (§12): 2. tur kaydındaki (`docs/denetim/2026-11-25-bk-v2-tasarim.md`) örnek sıra, yani "tanım adım 3'te portalda kalır, `apps/ops_api/config.py` yeniden dışa aktarır", yanlıştı.
- `cross_service_imports` (`backend/tests/arch_rules.py:176–185`) anahtarı dosya ile içe aktarılan modülden kurar.
- O sıra tabanda bugün olmayan `("apps/ops_api/config.py", "<module> → apps.portal_api.config")` anahtarını doğururdu. Bu §15'e göre yeni ihlaldir.
- Planner'ın sapması gerekçeli ve doğru. Şartın kendisi ("hiçbir adımda yeni süreçler arası girdi oluşmasın") geçerliliğini koruyor; düşen yalnızca örnek sıra.
- Ölçüm: `processes()` yalnızca `apps/*/main.py`'den türüyor (`arch_rules.py:170–172`). `apps/shared/` altında `main.py` olmayacak. Bu yüzden `apps/ops_api/config.py → apps.shared.config` ve `apps/portal_api/* → apps.shared.*` içe aktarmaları `cross_service`'e girmez.

BULGULAR (önem sırasıyla):

1. [ANAYASA §13 (adım başı commit'te tam takım yeşil), B8 / §7.9 (ekle → tüketici geçer → kaldır), team-workflow "Kaynak adımı tüketiciyi kırmaz"] docs/planlar/BK.md D1 › madde 1 ("portal paketinde `OpsSettings` / `get_ops_settings` kalmaz") ve adım 3 kabulü (`git grep -nE "OpsSettings|get_ops_settings" -- backend/apps/portal_api` 0) — kaldırma tüketici adımından önce yapılıyor.
   - **Sorun:** Adım 3 bu iki adı portal config'ten kaldırıyor. Test-engineer'ın tüketicileri ise ancak adım 4e'de geçiyor. Adım 3 ile 4e arasında şunlar hâlâ `from apps.portal_api.config import get_ops_settings` ile içe aktarıyor:
     - `backend/tests/test_openapi_contract.py:17` (`test_frontend_openapi_snapshot_is_current` içinde);
     - `backend/tests/test_proxy_allowlist.py:94` (`test_ops_console_routes_match_ops_app_and_stay_narrow` içinde);
     - `backend/tests/live/keycloak_helpers.py:16` (modül düzeyinde; `tests/live/test_api_keys_live.py` ve diğerleri bu dosyayı içe aktarıyor).
   - **Etki:**
     - İlk iki test, varsayılan `pytest -q` koşusunda ImportError ile düşer.
     - `tests/live` modülleri `-m 'not live'` (`pyproject.toml:66`) ile seçim dışı kalsa da önce toplanır. Toplama sırasında oluşan içe aktarma hatası koşuyu durdurur.
     - Sonuç: adım 3'ün kapısı (`backend-gates` tam takım) kırmızı olur. Tek yol başka sahibin dosyasına dokunmaktır, bu da sahiplik ihlalidir.
   - **Düzeltme:**
     - Adım 3'te `apps/portal_api/config.py`, `PortalSettings`'le birlikte `OpsSettings` ve `get_ops_settings`'i de `apps.shared.config`'ten açıkça yeniden dışa aktarsın (`X as X`, `# BK adım 5'te silinir`). Portaldan `apps.shared`'e içe aktarma süreçler arası sayılmaz; yeni taban anahtarı oluşmaz. `_OPS_FILES` girdisi bu dosyayı zaten kapsıyor. Müşteri portalının yüklediği modüllerde `OpsSettings` sınıfının bulunması bugünkü durumla aynı.
     - "Portal paketinde 0" ölçütü adım 3'ten çıkarılsın, adım 5'te kalsın (adım 5'te zaten yazılı). Adım 5'teki kaldırma `git grep` deseni bu satırları zaten kapsıyor.
     - Adım 5b sırası değişmez.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-bk-v2-tasarim.md`):
- **Şart 1 (yeni süreçler arası anahtar yok):** sürüm 3'ün sırası bu şartı karşılıyor.
  - Adım 3'te dört ops satırı (`api/ops.py`, `cli.py`, `dependencies.py`, `main.py` → `apps.portal_api.config`) siliniyor.
  - `apps/ops_api/config.py → apps.shared.config` sayılmıyor.
  - Adım 5'te tanım ops config'e geçiyor.
  - Kalan tek sorun yukarıdaki bulgu 1; şartın konusu olan yönle ilgisi yok.
- **Öneri, adım 21 ret koşulu:** karşılandı. Ret koşulu "iki koşuldan biri sağlanmazsa reddeder" olarak yazıldı. Yönetim adresinin ana makinesi `localhost` / `127.0.0.1` olmalı; compose iç adı yerel sayılmıyor. Emsal `tests/live/conftest.py:60`.
- **Öneri, `hisar_core/config.py:9–10` belge dizesi:** karşılandı. Güncelleme adım 5'in dosya listesinde.
- **Öneri, `current_session`:** karşılandı.
  - Taşıma adım 3'e alındı (`wiring/platform.py`); `security.py` onu oradan içe aktarıyor.
  - Tabandaki tek `apps_layers` satırı aynı commit'te siliniyor (tam eşitlik gereği zorunlu, doğru).
  - `api/voice/agent.py` adım 4a'da (voice-engineer), `api/platform/signup.py` adım 5'te (platform-engineer) doğrudan `wiring/platform.py`'den alıyor.
  - 3 ile 4a arasında `agent.py`, `security.py` üzerinden çalışmaya devam ediyor; hiçbir şey kırılmıyor.
  - Çakışma tablosundaki `wiring/platform.py` satırı 3, 7 olarak güncellenmiş.

ÖNERİLER (karar etkilemez):
- Adım 3'ün ilk işi olan tüketici ölçümü yalnızca ürün kodunu değil, fonksiyon içi içe aktarmaları da (bulgu 1'deki üç dosya bu türden) kapsasın. AST taraması `ast.walk` ile yapılırsa iç içe `ImportFrom` düğümlerini de yakalar.

Koşulan testler: koşulmadı (tasarım kapısı). Ölçümler:
- `git diff 28d77b33 c3a2671e -- docs/planlar/BK.md` okundu;
- `backend/tests/arch_rules.py:170–185` okundu;
- `git grep` / `grep` ile `tests/test_openapi_contract.py:17`, `tests/test_proxy_allowlist.py:94`, `tests/live/keycloak_helpers.py:16` ve `tests/live/conftest.py:58,84,145`'teki `apps.portal_api.config` içe aktarmaları bulundu;
- `backend/pyproject.toml:64–66` (`testpaths`, `addopts = "-m 'not live'"`) okundu.

Ana ağaçta değişiklik yok.

Doğrulanamayan risk: Keycloak `partialImport`'un `otp` kimlik bilgisini kabul edip etmediği. Plan bunu adım 21'in ilk işi olarak deniyor; kabul etmezse adım durur.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/BK.md
- /Users/salihyakici/Documents/hisar/backend/tests/arch_rules.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_openapi_contract.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_proxy_allowlist.py
- /Users/salihyakici/Documents/hisar/backend/tests/live/keycloak_helpers.py
- /Users/salihyakici/Documents/hisar/backend/apps/portal_api/config.py
