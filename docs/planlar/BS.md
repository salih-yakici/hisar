# BS — Bileşimin ortak parçaları: ops-api'nin portal-api'ye bağımlılığı kalkar

**Durum: ertelendi (TL, 2026-10-15).** Gerekçe: acil risk yok — müşteri portalı operatör kodunu / sırlarını yüklemiyor
(testli); ters yöndeki bağ testte kayıtlı. ops-api ayrı imaja ya da ağ bölgesine alınırken yapılır. Kaynak: ADR-069 › Kalan; `tests/test_architecture.py` `BASELINE_CROSS_SERVICE`
(`apps/ops_api` → `apps/portal_api`). Boyut: S–M. Çalışma biçimi (TL, 2026-10-15): plan onayından sonra adımlar
durmadan, adım başı commit, sonunda tek rapor.

## 1. Bugün ops-api portal'dan ne alıyor

| Parça | Bugün | Kullanan |
|---|---|---|
| Ayarlar (`PortalSettings`, `OpsSettings(PortalSettings)`) | `apps/portal_api/config.py` | ops: main, dependencies, cli, ops router |
| Kiracı işlemi (`PgTenantScope`), `tenant_scope`, model kataloğu yardımcıları (`get_model_catalog`, `assistant_roles`, `usage_model_label`), model uzlaştırıcısı kurulumu | `apps/portal_api/{wiring,dependencies}` | ops: dependencies, cli |
| HTTP yardımcıları (`require_csrf`, `client_ip`), sağlık router'ı | `apps/portal_api/api/{platform/security,health}.py` | ops: main, router |
| Ortak şemalar ve dönüştürücüler (kullanım, sağlık raporu, SSO yapılandırması, çıkış) | `apps/portal_api/api/{schemas,views/usage,platform/sso}.py` | ops: router, şemalar |
| Asistan sağlığı görünümü (model + servis) | `apps/portal_api/views/` | ops: kurumlar arası sağlık |
| Şablon değerlendirmesi kurulumu (`EvalSetupService`) | `apps/portal_api/views/` | yalnızca ops CLI |

## 2. Karar

**K1 — ortak parçaların yeri.**
- **a (önerilen):** **`apps/shared/`** — süreç değil (main yok), iki bileşimin ortak kodu: `config.py`
  (`PortalSettings`), `wiring/` (kiracı işlemi, olay abonelikleri, model kataloğu yardımcıları, model uzlaştırıcısı),
  `http.py` (`require_csrf`, `client_ip`), `api/` (sağlık router'ı, ortak şemalar ve dönüştürücüler), `views/` (asistan
  sağlığı). `OpsSettings` → `apps/ops_api/config.py`; `EvalSetupService` → `apps/ops_api/views/` (yalnızca CLI).
  Kural (test): `apps/shared` hiçbir süreç paketini, süreçler birbirini import etmez; görünüm kuralı `apps/shared/views`'i
  de kapsar; süreç `config.py`'si `apps.shared.config`'i import edebilir.
- **b:** ortak parçaları kopyalamak (ayarlar ve yardımcılar iki yerde) — tekrar, reddedilir öneri olarak.

Kararı belli olanlar: davranış ve API yüzeyi değişmez (OpenAPI anlık görüntüleri); müşteri portalı operatör sırlarını
yine yüklemez (mevcut testler); yeni bağımlılık yok.

## 3. Adımlar

1. `apps/shared/` kurulur, parçalar taşınır, import'lar yönlenir; `OpsSettings` ve `EvalSetupService` ops'a.
2. Testler: `BASELINE_CROSS_SERVICE` boşalır; `apps/shared` kuralı; süreç config kuralı.
3. Kapanış: ANAYASA §4 (bileşim düzeninde `apps/shared` cümlesi), §15.9 "Kalan" satırı kalkar; ADR-069 eki; docs/08.

## 4. Test

- Tam backend takımı; ruff; OpenAPI anlık görüntüleri.
- Konteyner: `make up-app`; ops-api girişi yönlendirmesi, `make tenant-list`, portal sağlık ucu.
- E2E yalnızca dokunulan kısım, masaüstü: `overview` (kayıt kurulumu CLI onayını ve portal girişini de koşar).
