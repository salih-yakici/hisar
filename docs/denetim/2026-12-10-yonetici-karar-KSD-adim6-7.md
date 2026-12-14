# KSD adım 6–7 — yönetici kararı (uygulama farkı, ADR-102 madde 2 (A))

Plan: `docs/planlar/KSD.md` sürüm 2 @ d92679e9. Commit'ler: adım 5 cbc8fd5c, adım 6 1b6c27a9, adım 7 bace93a1.

1. `isInputBlock` adım 6 yerine adım 7 commit'inde (tüketicisiyle). Gerekçe: S16 kuralı tüketicisiz `lib` dışa
   aktarımını reddediyor, tabana yeni ihlal eklenemez. Davranış farkı yok; yalnızca hat içi sıra.
2. Etki haritasında olmayan tüketici: `frontend/e2e/guardrails.spec.ts:109` eski engel metnini bekliyor. Sahibi
   test-engineer; beklenti yeni onaylı metne (planın "Onaylanan metinler") çevrilir — yalnızca bu beklenti, ayrı commit,
   test-engineer. E2E bu işte koşulmaz (TL istemedikçe); dosya tutarlı kalır.
3. Görsel doğrulama (tarayıcı) arka uç adımları kurulmadan yapılamıyor; teslimde açık kalem olarak raporlanır,
   sunucu dumanında doğrulanır.
