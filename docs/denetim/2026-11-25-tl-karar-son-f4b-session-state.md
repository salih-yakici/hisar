# TL kararı — SON: session-state girdisinin F4b'den F4e'ye taşınması (2026-11-25)

- Bağlam: teslim kapısı (`2026-11-25-son-teslim.md`, ŞARTLI UYGUN, şart 1). Yönetici kararı fd919593 (+ ek c5e6521e)
  `lib/session-state.ts:22` girdisini F4b'den F4e'ye taşıdı; denetmen bunu ADR-098 ek 5 madde 1 dışında buldu ve kaydın
  olgusunu yanlış saydı ("üç çağıran"). Doğru olgu (denetmen ölçümü): `readSession` / `useSessionState` imzası değişti
  (ayrıştırıcı zorunlu); 10 ürün dosyasında 18 çağrı yeri değişti, biri F4b alanında
  (`components/shared/chat/chat-conversation.tsx`), biri F4c alanında (`features/mcp/components/mcp-panel/catalog-parts.tsx`).
  Sahip (frontend-engineer), davranış, dış yüzey, veri, kabul ölçütü ve test planı aynı.
- Soru (özet): "Denetmen bunun benim yetkim dışında olduğunu, kararın sizin olması gerektiğini söylüyor. Ne yapalım?"
  Seçenekler: "Olduğu gibi onayla (Önerilen)" / "Geri al".
- TL cevabı (aynen): "Olduğu gibi onayla (Önerilen)"
- Sonuç: 5aa27ac7 olduğu gibi kalır; fd919593 kaydının olgusu bu kayıtla düzeltilmiş sayılır.
