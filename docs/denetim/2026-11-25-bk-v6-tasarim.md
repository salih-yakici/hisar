PLAN SÜRÜMÜ: `302441952647a3731d112f77c05cab90f748c707` — `docs/planlar/BK.md` (sürüm 6)
KARAR: UYGUN
ÖZET: Sürüm 6, adım 3'teki durmanın nedenini kapatıyor: taşınan tanımların portal içi bağımlılıkları sayılmış, her biri ya taşınıyor ya da parametreye dönüyor. Kapanış ölçümü adım 3'ün kabul ölçütüne eklenmiş. `OutModel` için kalıcı yeniden dışa aktarım TL kararı K18'e dayanıyor ve gerekçesi doğru: hiçbir kuralı görünmez kılmıyor, taban ve izin listesi değişmiyor. Adım 6 ve 9'daki `.claude` ve test değişiklikleri sahiplik ve sıra tablosuyla uyumlu.

BULGULAR (önem sırasıyla):
Yok.

Doğrulanan noktalar:
- **`get_model_catalog` artık `hisar_core.config.get_settings()`'ten okuyor.**
  - `models_file` ve `model_backend` alanları `CoreSettings`'te (`backend/hisar_core/config.py:131–132`); `PortalSettings` bu alanları yeniden tanımlamıyor.
  - Bugünkü gövde `catalog(s.models_file, s.model_backend)` (`apps/portal_api/dependencies.py:167–170`); davranış aynı kalıyor.
- **İki uzlaştırıcıda `s` zorunlu oluyor.**
  - Bütün çağıranlar ölçüldü: `apps/portal_api/wiring/jobs.py:50,53`, `apps/ops_api/cli.py:297`, `apps/ops_api/dependencies.py:195`. Plandaki liste tam.
- **`wiring/events.py` bütünüyle `apps/shared`'e gidiyor.**
  - İçinde yalnızca veri var: `EVENTS_QUEUE` ve `EVENT_SUBSCRIPTIONS` dizeleri ile sözleşme adları. DBOS iş akışı tanımı yok; taşıma kuyruk adlarını değiştirmez.
  - Tüketicileri 3. ve 4e adımlarında; dosya adım 5'te siliniyor.
- **`AppState` bir tip takma adı** (`State | SimpleNamespace`, `apps/portal_api/dependencies.py:97`). `apps/shared/wiring/transaction.py`'ye taşınması doğru. Tüketicileri 3, 4a, 4b ve 4c adımlarında.
- **`OutModel` kalıcı yeniden dışa aktarımı (§1.1 kontrolü).**
  - Tanım tek yerde (`apps/shared`); portalın `api/schemas.py` modülü belgelenmiş ortak şema yüzü olarak kalıyor.
  - Portaldan `apps.shared`'e içe aktarma `cross_service`'e girmiyor (`processes()`).
  - İstisna yalnızca `OutModel`'i kapsıyor; geçici `# BK adım 5'te silinir` satırları bunun dışında. `backend-gates` satırı iki yolu da açıkça yazıyor.
- **Sıra ve çakışma.**
  - `tests/test_eval_patterns.py`: önce adım 9 (iki satır, test-engineer ONAY), sonra 4e.
  - `.claude/skills/team-workflow/SKILL.md` "Ortak" satırı: adım 3 ve 5, aynı sahip.
  - Adım 6'daki `apps/ops_api/wiring` matris satırı zorunlu: `backend/tests/test_agent_docs.py:78` (`REQUIRED` `backend/apps/*`) ile `uncovered` birlikte yeni dizini sahipsiz bırakmıyor.
- **A1 yürürlük commit'i (`5fedc1de`) ile taslak arasındaki iki bilinçli sapma.**
  - Kapalı liste cümlesinde "ve" bağlacının korunması ve ek 4 (iv) ifadesinin tek satıra alınması biçimsel; anlam değişmiyor.
  - A1 anayasa incelemesi kararı (`docs/denetim/2026-11-25-bk-a1-anayasa-incelemesi.md`) düşmez.

Şartların durumu: önceki kayıt `docs/denetim/2026-11-25-bk-v5-tasarim.md` UYGUN'du; plan değiştiği için düştü (§10). Sürüm 5 kaydıyla atılmış 1, 2, 8, 11, 12 ve 17–20 numaralı adım commit'leri o kayıtla geçerli. Bundan sonraki commit'ler bu kayda bağlanır. Teslim kapısı bu kayıt ve sürüm 6'ya göre yapılır.

ÖNERİLER (karar etkilemez):
- Adım 9'daki `tests/test_eval_patterns.py` değişikliği (`runner._engine._models` → `runner._engine._graph._models`) testi motorun iç alanına bağlıyor. Bu bağ bugün de var. İleride bu test, değerlendirme hattının herkese açık yüzünden model rolünü okursa bölmelere karşı dayanıklı olur.

Koşulan testler: koşulmadı (tasarım kapısı). Okunanlar:
- `git diff 5d64ba53 30244195 -- docs/planlar/BK.md` (eklenen satırlar);
- `backend/hisar_core/config.py:72,131–132,154`;
- `backend/apps/portal_api/dependencies.py:97,167–173`;
- `backend/apps/portal_api/wiring/events.py`;
- `git grep` ile uzlaştırıcı çağıranları ve `models_file` kullanımları;
- `git show 5fedc1de` (team-workflow ve ADR-098 ek 4 farkı).

Doğrulanamayan risk: Keycloak `partialImport`'un `otp` kimlik bilgisini kabul edip etmediği. Bunu adım 21'in ilk denemesi gösterecek.
