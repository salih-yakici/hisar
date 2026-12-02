PLAN SÜRÜMÜ: `aba01b059b67e087d76ff8e8c56337c9fa3442d5` — `docs/planlar/AKK.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: 2. tur kaydının (`docs/denetim/2026-12-02-akk-tasarim-2.md`) üç şartı plana işlenmiş; 5a bölmesi ve tüketicileri doğru. Tek şart, `eval-mode` bağlamasında geçidin adresini anlatan cümle: plan adresin kaynağını `apps/shared/config.py:37` `litellm_admin()` olarak gösteriyor. O kaynaktaki adres litellm-admin kapısıdır ve bu kapı müşteri anahtarıyla gelen `/key/info` isteğini reddeder. Plan doğrudan izlenirse `eval-mode` her çağrıda `invalid_api_key` döner. Sahte doğrulayıcılı testler bunu yakalamaz; hata ilk kez sunucudaki ölçümde görünür.

BULGULAR (önem sırasıyla):

1. [ANAYASA §12 / §6: yetenek iddiası birincil kaynaktan; §4.2.3: açık olan örtük olandan iyidir] Geçit adresi yanlış ayardan tanımlanmış.
   - Plandaki yer: Bugün › Şablon ölçümü; hazır çözüm satırı "Anahtar → kurum"; Tasarım §4 "Bağlama".
   - Plan ne diyor: `httpx.AsyncClient(base_url=s.litellm_admin()[0])`, kaynak olarak "geçit adresi `apps/shared/config.py:37` `litellm_admin()`".
   - Sorun: `PortalSettings.litellm_admin()` (`apps/shared/config.py:33–35`) `litellm_admin_url = "http://litellm-admin:8700"` döner. Bu kapı (`apps/litellm_admin/main.py:66–73`) yalnızca portalın servis belirtecini kabul eder; `sk-` anahtarını yalnızca MCP yolunda geçirir. Başka her istek `AppError("not_authenticated", 401)` alır.
   - Sonuç: `LiteLLMApiKeys.authenticate` 401'i `INVALID_API_KEY`'e çevirir (`litellm_keys.py:27–28`). Komut her çağrıda başarısız olur.
   - İfade bugün neden yine de çalışabilir: `wiring/eval_setup.py` `get_ops_settings()` kullanıyor ve `OpsSettings.litellm_admin()` bu metodu `litellm_base_url` ile eziyor (`apps/ops_api/config.py:19–20`). Ancak bu, alt sınıfın ezmesine yaslanan örtük bir doğruluktur ve planın gösterdiği kaynak yanlıştır.
   - Düzeltme: plan, `/key/info` için müşteri anahtarının doğrudan geçide gittiğini (ADR-009) ve adresin `s.litellm_base_url` olduğunu yazar (`hisar_core/config.py:101`; portal-api konteynerinde `LITELLM_BASE_URL: http://litellm:4000`, `llm` ağı, `infra/compose.yml:536,590`). Emsal agent-service: `main.py:53`, `runs_worker.py:68`. `litellm_admin()` ve shared config atfı kaldırılır.
   - Tasarımın kendisi değişmez; yalnızca adres ve atıf düzeltilir.

2. [ANAYASA §4.2 › Kod standardı (tsc / lint kapısı)] `run-timeline.tsx` için önerilen kod kalıbı kapılardan geçmeyebilir. Önem: DÜŞÜK.
   - Plandaki yer: Tasarım §2, `default` dalında `const _: never = e.k`.
   - Sorun: `frontend/tsconfig.app.json:22` `noUnusedLocals: true` ve `typescript-eslint` recommended (`eslint.config.js:17`) kullanılmayan yerel değişkeni yakalayabilir. Depoda bu kalıbın emsali yok (`git grep ": never = " -- frontend/src` boş).
   - Düzeltme: planda kalıp yerine amaç yazılsın: "`default` dalı derleme anında kesin karşılıklılık denetimi". Örnek olarak `e.k satisfies never` verilebilir. Kesin biçimi frontend-engineer kapıların içinde seçer.

Doğrulananlar:
- 5a tüketicileri `git grep -n "eval_setup_service\|EvalSetupService\|_opened" -- backend` ile ölçüldü:
  - `cli.py:39,89`: imza aynı kaldığı için değişmez.
  - `tests/portal_api/api/test_eval_setup.py:5,6,40,43,52`: `views.eval_setup_service` modülünü ve `EvalSetupService`'i doğrudan kuruyor, bağlama işlevini kullanmıyor; değişmez.
  - `_opened` adı bu dosyada yeni. Başka eşleşmeler ilgisiz (`hisar_core/durable.py:199` başka sınıfın özel yöntemi).
  - Bölme ayrı ve davranışsız commit olarak planlı (§4.2.12), hedefli test belirtilmiş.
  - Teslim kapısında taşınan blokta motor kapatma sırası (`engine.dispose()` en sonda) ve `by_org_alias` yokken `None` döndürme yolu birebir korunmalı.
- `LiteLLMApiKeys(http, PgTenantGuard(sessions))` var olan tek uygulama (`litellm_keys.py:19`; emsaller `agent_service/dependencies.py:269`, `wiring/infra.py:104`). `PgTenantGuard` RLS'li `tenant_session` ile okuyor (`pg_tenant_guard.py:15–19`). Yeni doğrulama kodu yok.
- Kipin yayındaki sürümden okunması: `AssistantPublishing.version` (`contract/services.py:92`) → `AssistantVersion.definition` (`records.py:158`). `EvalSetupService` `publishing`'i zaten alıyor (`eval_setup_service.py:50–53`); yeni port yok. Testlerde (ii) taslak ≠ yayındaki ve (iii) yayınsız durumları var.
- CLI testi: emsal `tests/portal_api/api/test_ops_cli_export.py` var. Stdin, üç hata yolu, anahtarın stdout / stderr / `caplog`'a düşmemesi ve hedefli `test_logging.py` planlı.
- `run-timeline.tsx` `switch`'inin kesin karşılıklı yapılması 2. tur önerisine uygun; `cli.py` docstring'i de adım 5b'de.
- Sıra 1 → 2 → 3 → 4 → 5a → 5b → 6 → 7 tutarlı. Sahiplik değişmedi (ops_api ve testleri platform-engineer'da).

Şartların durumu (önceki kayıt `docs/denetim/2026-12-02-akk-tasarim-2.md`):

| Şart | Durum | Kanıt |
|---|---|---|
| 1. `eval-mode` kipi taslaktan okuyor | karşılandı | Tasarım §4 "Servis": `self._publishing.version(actor, a.id, a.published_version).definition.retrieval_mode`; yayınsızsa ve asistan yoksa çıkış 1; adım 5b testleri (ii), (iii), (iv) |
| 2. Anahtarın CLI çıktısına / loguna düşmediği test edilmiyor | karşılandı | `test_ops_cli_eval_mode.py`: stdin, `invalid_api_key` / `tenant_not_active` / `gateway_unavailable` yollarında stdout, stderr ve `caplog` anahtarsız; hedefliye `test_logging.py` eklendi |
| 3. Kimlik doğrulama bağlaması adıyla yok | kısmen karşılandı | `LiteLLMApiKeys(http, PgTenantGuard(sessions))` adıyla yazıldı ve doğru; HTTP taban adresinin kaynağı yanlış (yukarıdaki bulgu 1) |

ÖNERİLER (karar etkilemez):
- Teslim kapısında 5a için `git diff --color-moved=dimmed-zebra` ile taşınan gövdenin değişmediğine, `finally` bloğunun ve kapatma sırasının aynen korunduğuna bakılacak.

Koşulan ölçümler: `git diff 385183b7 aba01b05 -- docs/planlar/AKK.md`; `git grep` (`eval_setup_service`, `EvalSetupService`, `_opened`, `litellm_base_url`, `LITELLM` compose satırları, `": never = "`); `apps/litellm_admin/main.py`, `apps/shared/config.py`, `apps/ops_api/config.py`, `platform/adapters/{litellm_keys,pg_tenant_guard}.py`, `frontend/tsconfig.app.json`, `frontend/eslint.config.js` okundu. Kod yazılmadı, git durumu değişmedi.

İlgili dosyalar:
/Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
/Users/salihyakici/Documents/hisar/backend/apps/litellm_admin/main.py
/Users/salihyakici/Documents/hisar/backend/apps/shared/config.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/config.py
/Users/salihyakici/Documents/hisar/backend/hisar_core/config.py
/Users/salihyakici/Documents/hisar/backend/modules/platform/adapters/litellm_keys.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/wiring/eval_setup.py
/Users/salihyakici/Documents/hisar/frontend/tsconfig.app.json
