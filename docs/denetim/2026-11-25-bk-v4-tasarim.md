PLAN SÜRÜMÜ: `25a04139b04f60e995ea14a0f2ae64ff2dc318e7` — `docs/planlar/BK.md` (sürüm 4)
KARAR: UYGUN
ÖZET: 3. turdaki şart karşılandı. Adım 3'te `apps/portal_api/config.py`, `OpsSettings` ve `get_ops_settings` adlarını `apps.shared.config`'ten açıkça yeniden dışa aktarıyor; "portal paketinde 0" ölçütü adım 5'e taşındı. Bu yönde yeni süreçler arası anahtar doğmuyor ve adım 4e'ye kadar tüketiciler kırılmıyor. `ast.walk` önerisi işlendi. Planner'ın bütün planı kapsayan "kaldırma tüketiciden önce" taramasını yeniden ölçtüm: bulduğu yer doğru ve plana eklenmiş, ondan başka açık bir yer bulmadım. Plan, A1 anayasa adımının UYGUN almasından sonra uygulanabilir (A1 kendi incelemesinden geçer).

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-bk-v3-tasarim.md`):
- **Şart 1** (adım 3, adım 4e'deki tüketicilerden önce kaldırıyordu) → **karşılandı.**
  - D1 madde 1 ve adım 3'ün dosya sütununa göre `apps/portal_api/config.py` üç adı (`PortalSettings`, `OpsSettings`, `get_ops_settings`) `apps.shared.config`'ten `X as X` biçiminde ve `# BK adım 5'te silinir` işaretiyle yeniden dışa aktarıyor.
  - Kanıt: `apps/portal_api/* → apps.shared.*` içe aktarması `cross_service_imports`'a girmiyor, çünkü `processes()` yalnızca `apps/*/main.py`'den türüyor (`backend/tests/arch_rules.py:170–185`).
  - Kalan üç tüketici adım 3 ile 4e arasında çalışıyor: `tests/test_openapi_contract.py:17`, `tests/test_proxy_allowlist.py:94`, `tests/live/keycloak_helpers.py:16`.
  - `get_ops_settings` aynı işlev nesnesi olarak yeniden dışa aktarıldığı için `cache_clear()` çağrıları aynı önbelleği temizliyor.
  - `_OPS_FILES` girdisi bu dosyayı kapsamaya devam ediyor. Adım 5'teki `git grep` deseni ve `git grep -n "BK adım 5'te silinir"` bu satırları yakalıyor. Adım 5b'nin sırası doğru.
- **Öneri** (`ast.walk`, fonksiyon içi içe aktarmalar) → **karşılandı** (adım 3 kabulü ve D1 › tüketici haritası yöntemi).
- **Planner taraması** (`tests/modules/harness/conftest.py`) → **doğrulandı.**
  - Kanıt: `tests/modules/harness/conftest.py:3` → `from modules.harness.services import engine`; `:10` → `monkeypatch.setattr(engine, "HisarMiddleware", …)`.
  - `HisarMiddleware` bölmeden sonra `run_graph.py`'de kullanılırsa bu yama hedefini kaybeder ve sessizce etkisiz kalır.
  - Dosya adım 9'a eklendi (agent-engineer, modül sahibi).
- **Taramanın ek ölçümü:** `git grep -nE "setattr\((engine|api_tools|dependencies|deps|security|cli|contract|config|transaction)," -- tests` taşınan modüllere dokunan iki hedef daha gösterdi. İkisi de planda karşılanmış:
  - `tests/modules/harness/test_agent_runner.py:1641` ve `tests/modules/sandbox/test_job_token_sandbox.py:91` → `dependencies.make_signer`. İkisi de adım 10'un dosya listesinde (`tests/modules/{harness,sandbox}`).
  - `tests/test_crypto_feature_gates.py` → `hisar_core.config`; taşınmıyor, etkilenmez.

ÖNERİLER (karar etkilemez):
- **Adım 10:** `make_signer` yamasının hedefi, `build_sandbox`'ın `wiring/infra.py`'ye taşınmasından sonra yeni modül olmalı. Aksi hâlde adım 9'daki gibi yama sessizce etkisiz kalır. Plan bu dosyaları listeliyor; uygulamada hedef modülün değiştiği teslim kapısında kontrol edilecek.
- **Teslim kapısı:** her adımda `cross_service.json`'a anahtar eklenmediği, commit'lerin tek tek `git diff` çıktısıyla gösterilsin (adım 3: yalnızca satır silme).

Koşulan testler: koşulmadı (tasarım kapısı).
Yapılan ölçümler:
- `git diff c3a2671e 25a04139 -- docs/planlar/BK.md` okundu;
- `tests/modules/harness/conftest.py:1–15` okundu;
- `git grep` ile `setattr` hedefleri ve dize modül yolları tarandı;
- `tests/test_crypto_feature_gates.py:9` okundu.

Ana ağaçta değişiklik yok.

Doğrulanamayan risk: Keycloak `partialImport` uç noktasının `otp` kimlik bilgisini kabul edip etmediği. Plan bunu adım 21'in ilk işi olarak deniyor; kabul etmezse adım durur ve TL'ye seçenek gider.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/BK.md
- /Users/salihyakici/Documents/hisar/backend/tests/arch_rules.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/conftest.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_agent_runner.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/sandbox/test_job_token_sandbox.py
