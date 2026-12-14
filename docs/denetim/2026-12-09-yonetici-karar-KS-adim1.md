# Yönetici kararı — KS adım 1: §11 roller tablosu

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 833ee39f7e3b56ce082f8053b805884f9b440dfc · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-2.md (UYGUN)

Tür: ADR-102 madde 2 (A), davranışsız tutarlılık düzeltmesi.

- **Sapma:** planın "Anayasa / ADR etkisi" taslağı ANAYASA §11 roller tablosundaki `platform-engineer` satırını
  saymıyor; satır sahip olduğu modülleri listeliyor ve guard yok. Plan guard modülünün sahibini platform-engineer
  olarak belirliyor (Sahiplik satırları, adım 3–12).
- **Karar:** §11 `platform-engineer` satırına "guard" eklenir (ANAYASA.md:826). Yeni yetki ya da sahiplik değişikliği
  yok; planın sahiplik kararının §11'e yansıması. Teslimde raporlanır.
