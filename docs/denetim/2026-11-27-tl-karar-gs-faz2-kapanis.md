# TL kararları — GS Faz 2 kapanış

Tarih: 2026-11-27 · teslim kapısı UYGUN (`2026-11-27-gs-teslim-faz2-3.md`)

1. Teslim. Soru: "GS Faz 2 teslim kapısından UYGUN geçti (dal claude/gs-faz2, 15bbdb9d; tam koşu temiz). Ne yapayım?"
   (seçenekler: "Dal + PR, CI yeşilse birleştir (Önerilen)", "Yalnızca PR aç", "Şimdilik bekle").
   TL'nin sözü (aynen): "Dal + PR, CI yeşilse birleştir (Önerilen)".
2. ANAYASA §13 ekran şartı. Soru: "… 'Yerelde verisi üretilemeyen ekran' için genel madde eklensin mi?" (seçenekler:
   "Ekleme, tek seferlik kalsın (Önerilen)", "Madde ekle"). TL'nin sözü (aynen): "Ekleme, tek seferlik kalsın (Önerilen)".
   Karar: anayasa değişmez; benzer durumda her seferinde TL'ye sorulur.
3. `frontend/src/features/assistants/schemas.ts` bölme biçimi. Soru: "… Bir sonraki dokunuşta nasıl bölünsün?"
   (seçenekler: "schemas/ alt klasörü (Önerilen)", "Şimdi karar verme"). TL'nin sözü (aynen): "schemas/ alt klasörü
   (Önerilen)". Karar: dosyaya dokunacak bir sonraki plan `features/assistants/schemas/` (index + outcome) bölmesini ve
   S13'ü bunu açıkça yazan ADR ekini içerir (kapılı süreç).
4. CSV başlığında sütun adı çakışması. Soru: "… Ne yapalım?" (seçenekler: "Ayrılmış adları reddet (Önerilen)",
   "İleride"). TL'nin sözü (aynen): "Ayrılmış adları reddet (Önerilen)". Karar: şema doğrulaması (sunucu ve sihirbaz)
   CSV'nin sabit sütun adlarını ve `_durum` ile biten alan adlarını reddeder; ayrı küçük plan, kapılı süreç.
