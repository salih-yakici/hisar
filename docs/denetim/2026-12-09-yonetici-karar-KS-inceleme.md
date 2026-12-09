# Yönetici kararı — KS hat sonu incelemesi: düzeltilecekler ve kapanış kararları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); inceleme düzeltmeleri davranışı plana yaklaştırır, kapanış kararları yöneticinin
(TL 2026-11-25, `review-each-commit`).

## Ön yüz incelemesi (reviewer, DÜZELTİLMELİ)

Düzeltilir (frontend-engineer):
1. YÜKSEK — Konu ve kural etiketi ekleme alanlarında Enter tüm formu gönderiyor: Enter `preventDefault` + `add()`;
   vitest.
2. YÜKSEK — `guard_topic_limit_reached` ekranda görünmüyor: alan yolu `rules.topics`; 409 testi.
3. ORTA — Tabanın açtığı `scan_output` / `scan_documents` profilde kilitli gösterilmiyor: açık + devre dışı + `FloorLock`.
4. ORTA — Taban kilidi düzeltmesi formu kirli işaretliyor: düzeltme `shouldDirty: false`.
5. ORTA — `rules.ts` `UNSAFE` / `bucket` `enumMap(outcomeValues)` ile.
6. DÜŞÜK — profil oluşturmada `Idempotency-Key`; Dene API örneği gönderilen metinden; `LABEL_MAX` adlı sabit;
   `formatNumber`; ops kartında "30 sn" sabiti adlı; `t(semanticError)` çift çeviri; ortak fikstür taşıma.

Düzeltilir (test-engineer): e2e `guardrails.spec.ts:55` beklentisi — taslak denemesinde yalnız maske eşleşiyorsa
"Güvenli"; ya da örneğe engelleyen kural.

Kapanış: `useAssistants(enabled)` bayrak parametresi adım 15 kararı madde 2 ile kabul edilmişti; kalır (yeni kod değil,
tek çağıran farkı). Taslak denemesinde "Kodu göster" varsayılan profil örneği verir — taslak kaydedilmemiş olduğu için
örnek kayıtlı profil üzerinden; kabul, ekranda "kayıtlı profille" notu düşülür (6. madde kapsamında).
