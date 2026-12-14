# Yönetici kararı — KYR adım 4 (2026-12-10)

Tür: (A) davranışsız, sıra kararı (ADR-102 madde 2; ADR-098 ek 3 tüketici önce).

Konu: adım 4'te portal `GuardRulesIO` kategori alanları `redirect`'siz daraltılınca (karar kaydı `2026-12-10-yonetici-karar-KYR-adim3.md` madde 2) üretilen tip `"off" | "flag" | "block"` olur ve `frontend/src/features/guardrails/rules.ts` `withoutFloorDuplicates` (`Record<string, RuleAction>` dönüşü) derlenmez.

Karar: iki ardışık commit, arada başka commit yok. Önce frontend-engineer yalnızca `rules.ts`'te tipi, üretilen tipin hem eski hem daraltılmış biçimiyle derlenecek şekilde değiştirir (davranış aynı). Hemen ardından platform-engineer adım 4'ü değişmeden commit'ler.
