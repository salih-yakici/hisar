# KSD adım 2 — yönetici kararı (uygulama farkı, ADR-102 madde 2 (A))

Plan: `docs/planlar/KSD.md` sürüm 2 @ d92679e9. Adım 2 commit'i 1bb2da07.

1. Dış onay: adım 2 dışarıdan görünen biçimi değiştirmez (guard henüz ek yaymıyor; `side` ayrıntısı adım 1'in
   public-api-engineer onayıyla kapsanan ekleme). Adım 2 commit'inde ayrı onay satırı gerekmez.
2. İfade hizalaması: harness'taki sentetik işaret ifadesi (`_SYNTHETIC`) adım 1 kararıyla
   (`docs/denetim/2026-12-10-yonetici-karar-KSD-adim1.md`) aynı kurala çekilir: bilinmeyen ekli sentetik engel
   (ör. `Content blocked: TCKN (both)`) yine ENGEL sayılır, etiket korunur, taraf yazılmaz. Gerekçe: bugünkü planın
   ifadesiyle bu metin işaret sayılmaz ve normal cevap olarak kullanıcıya geçerdi (engel sızıntısı). Bugün guard
   yalnızca `input` / `output` yaydığı için görünür değil; kural iki yerde aynı olmalı. agent-engineer ayrı commit'le,
   testli.
