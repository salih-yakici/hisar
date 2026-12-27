# KPT — Proje talimatı denetimi guard-service'te kabul edilir (sunucuda 422 düzeltmesi)

**Durum: sürüm 1 (2026-12-22), TL kararı "a ile yap" (yeni kaynak türü yok, Etkinlik'e sayılır); TL onayı 2026-12-22 "uygundur".**

## Sayfa 1 — TL için

- **TL isteği (2026-12-22, aynen):** "a ile yap" — guard-service, portal-api'den gelen proje talimatı denetimini de kabul eder; bu denetimler Koruma › Etkinlik'e girer.
- **Sorun:** sunucuda talimatlı proje açılamıyor ve talimat değiştirilemiyor (`POST` / `PATCH /api/projects` → 422 "Kaynak yalnızca try olabilir"; request_id f97c775d…). Koruma servisinin iç ucu portaldan yalnızca "Dene" denetimini kabul ediyor; projeler "geçit" olarak sayılan denetim gönderiyor. Testler portalı koruma servisine gerçek bağlantıyla hiç bağlamadığı için kaçtı.
- **Kabul 1:** talimatlı proje açılır, talimat değişir; koruma engeli, maske ve servis yokluğu KPA'daki gibi davranır.
- **Kabul 2:** proje talimatı denetimleri Etkinlik'te sayılır (geçit kaynağıyla; ekranda kaynak kırılımı yok, görünüm değişmez). Dene yine sayılmaz.
- **Kabul 3:** iç uç portaldan yalnız "Dene" ve "geçit" kaynağını kabul eder; dış API kaynağı portaldan yine reddedilir, başka servis yine giremez.
- **Kabul 4 (tekrarı önleme):** portal uç → gerçek bağlantı → koruma servisi zincirini sahtesiz koşan test; bugünkü kodda kırmızı, düzeltmeyle yeşil.
- **Riskli alanlar:** güvenlik ve yetki (iç uçta çağıran / kaynak kuralı genişler → tasarımda **security** bakar) · kiracı, veri, göç, dış API, kalite veto alanı: yok.
- **Kapsam dışı:** yeni kaynak türü (TL reddetti) · Etkinlik ekranında kaynak kırılımı · KPE seti ya da koşucusu · ölçüm sonucuna göre düzeltme.
- **TL sorusu:** yok (karar verildi; teknik ara kararlar aşağıda önerisiyle).
- **Adım → sahip:** 1 platform-engineer (iç uç kuralı, testler, belge) · 2 yönetici (teslim kapısı) · 3 TL (sunucu güncellemesi + KPE küçük deneme + tam ölçüm).
- **Risk:** düşük. Tek kural genişler; portal zaten aynı uca metin gönderebiliyor, yeni olan yalnız sayım (sayı ve etiket, içerik yok).

## Teknik ek

### Bugün (ölçüldü, main fa961428)

- `backend/apps/guard_service/api/internal.py:70-73` `internal_check`: çağıran `PORTAL` değilse 401, `body.source != Source.TRY` ise 422. Çağıran listeleri deseni aynı dosyada: `STATUS_CALLERS = {PORTAL, "ops-api"}`, `MASK_CALLERS`. Modül belgesi (satır 3-4) "Metin … sayılmaz (`try`)" der.
- Kaynak gönderen tüketiciler (`git grep "Source\.(GATEWAY|API|TRY)" -- backend ':!backend/tests'`): portal Dene `apps/portal_api/api/guard/check.py:25` (`TRY`); projeler `modules/conversations/services/projects.py:80` `_screened` (`GATEWAY`). `API` yalnız guard-service süreci içinde (`modules/guard/services/public_api.py:40,45`); `GATEWAY` ayrıca `services/gateway.py:394` (süreç içi). Portaldan HTTP ile `/internal/check`'e giden tek yol `HttpGuardChecks` (`modules/guard/adapters/http_checks.py`, bağlama `apps/portal_api/wiring/guard.py::get_guard_checks`; projeler `wiring/conversations.py:92`).
- Sayım: guard-service'teki `ChecksService.report` → `ActivityService.record` (`services/activity.py:43`): `TRY` sayılmaz, öteki kaynaklar `COUNTED` sonuçlarda `guard_activity`'ye yazılır. Portal Etkinlik ekranı kaynağa göre ayırmaz (`docs/10-portal-tasarim.md:741`).
- Testler neden kaçırdı: `tests/portal_api/api/test_projects_api.py:19` ve `tests/contracts/conversations/test_projects.py` `FakeGuardChecks` kullanır; `tests/contracts/guard/test_checks.py::test_project_instructions_consumer_fields` `GATEWAY`'i süreç içi `ChecksService`'e verir; HTTP taşıma testleri (`test_http_transport_keeps_the_contract`, `test_redirect_topic_and_refusal_per_side`) yalnız `TRY` gönderir. `tests/modules/guard/test_guard_service_internal.py:61` portaldan `api` → 422'yi sınar (kalır).
- Kararın kaynağı: `docs/denetim/2026-12-09-yonetici-karar-KS-adim7.md` madde 2 "kaynak yalnızca `try` (… en dar seçenek)". KPA tasarım kaydı (`docs/denetim/2026-12-20-kpa.md` madde 1, satır 33) `Source.GATEWAY`'i "Etkinlik'te görünmeli" diye seçti, HTTP yolundaki bu kuralı görmedi; aynı kaydın "Sunucu dağıtımında doğrulanacaklar" madde 2'si ("talimat kaydı Etkinlik'te gateway kaynağıyla") bu düzeltmeyle ilk kez sağlanır. ADR-110 madde 4 ("Talimat kayıtta Koruma Servisi'yle denetlenir") ve docs/03:486-488 ("Koruma › Etkinlik'te görünür") zaten bu davranışı tarif eder; değişmez.
- Sunucu: değişiklik göç, kısıt anahtarı, kasa ya da compose değişikliği içermez (uygulama sonunda `git diff --stat <sunucu HEAD>.. -- backend/migrations infra/limits.toml infra/openbao` boş olmalı; teslim kapısında ölçülür).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Portaldan sayılan denetim | (a) iç uçta portalın kabul edilen kaynakları `{TRY, GATEWAY}`; (b) yeni `Source` değeri (ör. `project`); (c) projeyi süreç içi `ChecksService`'le denetlemek | (a), TL kararı. (b) guard sözleşmesi ve enum değişikliği, TL reddetti. (c) yargıç anahtarını yalnız guard-service üretir (KS adım 9a, `http_checks.py:1-2`), olmaz. |
| Kural biçimi | yeni kontrol kodu / mevcut çağıran listesi deseni | Mevcut desen: `STATUS_CALLERS` / `MASK_CALLERS` gibi tek adlı küme (portal kaynakları); ikinci kopya yok. |
| Sahtesiz zincir testi | yeni fikstür / `tests/portal_api/api/test_guard_api.py:223` emsali (gerçek `ChecksService`) + `test_checks.py:140` emsali (`ASGITransport` ile guard-service iç router'ı) | İki emsalin birleşimi; yeni ortak fikstür yok (ikinci kullanıcı yok), desen değişmediği için test-engineer adımı yok. |

Yama şüphesi (§1.1): yok. Kontrol mevcut çağıran / kaynak kuralının dar genişletmesi; hata yutma, özel durum dalı ya da proje adına istisna yok. `CheckIn.source` varsayılanı `TRY` kalır.

### Modül (§2) ve sözleşme

- guard-service süreci (`apps/guard_service`), guard modülü; modüller arası sözleşme (`GuardChecks`, `Source`) değişmez, üretilen şema ve dış API değişmez (iç uç OpenAPI'de yok).
- Kural: portal-api → `/internal/check` kaynakları `TRY` (sayılmaz) ve `GATEWAY` (sayılır); `API` 422; portal dışı çağıran her kaynakta 401 (bugünkü gibi).

### Etki haritası (§10, ADR-102 madde 4)

Değişen davranış: `/internal/check`'in portaldan `gateway` kabulü. Tüketiciler, hepsi platform-engineer (adım 1):
- Çağıran: `HttpGuardChecks` → `ProjectService._screened` (düzelir), portal Dene `api/guard/check.py` (değişmez, `TRY`).
- Testler: `tests/modules/guard/test_guard_service_internal.py` (genişler), `test_guard_service_mask.py:51-55` (agent / runs 401, değişmez), `tests/contracts/guard/test_checks.py` (HTTP ile `GATEWAY`), `tests/portal_api/api/test_projects_api.py` (sahtesiz zincir).
- Belgeler: `docs/05-litellm-gateway.md:320-321` ("kaynak yalnızca `try` (sayılmaz)" → Dene `try`, sayılmaz; proje talimatı `gateway`, Etkinlik'e sayılır); kod belgeleri `internal.py:3-4`, `http_checks.py:1-2`, `wiring/guard.py:1-3` (yalnız "Dene" diyen cümleler). docs/03, docs/07, ADR-104, ADR-110: değişmez (cümleleri zaten doğru ya da iç ucu anmıyor; ölçüldü). Kayıtlar (`docs/denetim/…KS-adim7.md`, KPA kaydı) tarihçedir, değişmez.
- Eval: yok (KPE koşucusu yalnız portal ucunu kullanır).

### Adımlar

1. **platform-engineer** — `backend/apps/guard_service/api/internal.py` (portal kaynakları kümesi, modül belgesi), `modules/guard/adapters/http_checks.py` ve `apps/portal_api/wiring/guard.py` belge cümleleri, `docs/05-litellm-gateway.md`. Testler (§9):
   - birim / API: `test_guard_service_internal.py` — portaldan `try` 200 ve sayılmaz, `gateway` 200 ve `w.counted()` `gateway` satırı, `api` 422; belirteçsiz, eski belirteç, ops-api, agent-service, runs-worker her kaynakta 401;
   - sözleşme (gerçek Postgres + sahte taraf): `test_checks.py::test_project_instructions_consumer_fields` aynı çağrıyı `HttpGuardChecks` üzerinden de yapar, sonuç süreç içiyle eşit ve Etkinlik'te `gateway`;
   - sahtesiz zincir (Kabul 4): `test_projects_api.py`'de `get_guard_checks` → `HttpGuardChecks` (`ASGITransport`) → guard-service iç router'ı → gerçek `ChecksService` (yalnız yargıç sahte); talimatlı `POST` 201, talimatı değişen `PATCH` 200, engelli talimat 400 `content_blocked`. Testin bugünkü kodda 422 ile kırmızı olduğu commit iletisine yazılır.
   - hedefli: `uv run pytest -q tests/modules/guard tests/contracts/guard tests/contracts/conversations/test_projects.py tests/portal_api/api/test_projects_api.py tests/portal_api/api/test_guard_api.py tests/test_architecture.py tests/test_modules.py`; ruff backend.
2. **Yönetici** — teslim kapısı: reviewer + auditor + **security** (çağıran / kaynak kuralı); tam koşu bir kez (`backend-gates`).
3. **TL** — push, sunucuda `infra/host/update.sh` (göç / kısıt yok beklenir; portal-api ve guard-service yeniden kurulur), tarayıcıdan talimatlı proje aç → Koruma › Etkinlik'te sayım (KPA sunucu maddesi 2); sonra `make eval-projects s=acme-corp-salih u=https://<portal>/api n=2 r=1 force=1` küçük deneme, ardından tam set r=3 `MODEL_BACKEND=vllm` ile (`evals/projects/README.md:32`: hüküm yalnız bu koşuda) (rapordaki model etiketi sunucu modelini göstersin).

### Doğrulama

- Kapılar `backend-gates`; tam takım teslimden önce bir kez; ön yüz değişmez (OpenAPI farkı yok, `test_openapi_contract.py` tam koşuda).
- Sunucuda KPE küçük denemesinde 9/9 koşu "hata" değil (422 yok); rapor ve Etkinlik'te içerik yok.

### İzleme

| İstek | Madde |
|---|---|
| "a ile yap": guard-service portaldan proje talimatı denetimini kabul eder | Kabul 1, 3; hazır çözüm (a); adım 1 |
| yeni kaynak türü açılmaz | Kapsam dışı; sözleşme değişmez |
| denetimler Koruma › Etkinlik sayacına girer | Kabul 2; adım 1 testleri; adım 3 sunucu kontrolü |
| testler kaçırdı (sahte denetleyici) | Bugün; Kabul 4; sahtesiz zincir testi |
| sunucu: update.sh, KPE küçük deneme, r=3 vllm | Adım 3 |
