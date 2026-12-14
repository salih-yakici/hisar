# Yönetici kararı — KYR adım 1 (2026-12-10)

Tür: (A) uygulama kararı, davranışsız (ADR-102 madde 2).

Konu: plan `RULE_BUCKET.redirect` için kutu belirtmiyor. Uygulanacak özeti "{{block}} engel, {{flag}} işaret, {{mask}} maske kuralı" metniyle sayıyor.

Karar: `RULE_BUCKET.redirect = "flag"`. Yönlendirme kuralı engellemez, yakalar ve sayar; özet eksik saymaz. Yeni kutu yeni kullanıcı metni (B) isterdi, onaylı metin listesinde yok.

Commit: 0285b422 (frontend-engineer).
