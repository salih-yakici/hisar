# Yönetici kararı — KYR adım 5 (2026-12-10)

Tür: (A) davranışsız metin farkı ve kapsam notu (ADR-102 madde 2).

1. **Uç yolu.** Plan kurum anahtarı ucunu `PUT /guard/protection` diye yazar. Portal koruma uçlarının hepsi `/guardrails/*` altında (floor, status, profiles, check, activity). Uç `PUT /guardrails/protection` olarak eklenir; mevcut önekle tutarlılık. docs/03 ve ön yüz (adım 11) bu yolu kullanır.
2. **Aynı sahibin plan dışı tüketicileri** (commit iletisinde `Tüketici:` satırları): `backend/modules/guard/services/status.py` (`protection_off` kaynağı), `backend/apps/portal_api/api/platform/access_map.py` (yeni ucun izni), `backend/hisar_core/metrics.py` (yalnızca yorum), `backend/tests/contracts/guard/fakes.py` (sahte depo).
3. **İzin etiketi ön yüzde elle yazılı.** Plan `GUARDRAILS_FLOOR` açıklamasının ön yüze üretilen kaynaktan geleceğini varsayar; etiket `frontend/src/lib/permission-labels.ts` ve `frontend/src/locales/en/access.json`'da elle yazılı, `docs/10-portal-tasarim.md` de anlatır. Yeni onaylı metin ("Kurum koruma tabanını düzenle ve korumayı tamamen kapat") adım 11'de frontend-engineer tarafından bu dosyalara işlenir; EN karşılığı adım 11'de mevcut EN etiketinin kalıbıyla.
