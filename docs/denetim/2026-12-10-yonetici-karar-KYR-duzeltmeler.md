# Yönetici kararı — KYR uygulama düzeltmeleri (2026-12-10)

Tür: (A) davranışsız (ADR-102 madde 2); kaynak: kod incelemesi DÜŞÜK bulguları, plan sürüm 6 "Uygulama düzeltmeleri" notu, tasarım kaydı `2026-12-10-kyr-tasarim-5.md` TESLİM NOTU 3.

1. `backend/hisar_core/metrics.py` `GUARD_CHECKS` yorumunda `stage` değerlerine `redirect` eklenir (platform-engineer).
2. `frontend/src/features/guardrails/components/try-result.tsx` talimat paragraflarının React anahtarı talimat metni yerine konu kimliği olur (frontend-engineer); iki konu aynı talimatı taşıyınca anahtar çakışmaz.
3. "Kapatılıyor…" bekleme etiketi yeni metin değil (main'de `tenant/sso-wizard` ve `locales/en/tenant.json`'da var); B sayılmaz.
