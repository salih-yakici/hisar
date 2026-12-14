# Yönetici kararı — KYR adım 11 (2026-12-10)

1. **EN izin etiketi (B, TL onayı).** `GUARDRAILS_FLOOR` İngilizce açıklaması "Edit the organization's guardrail floor and turn off protection entirely" — TL 2026-12-10 "Uygun (Önerilen)". TR metni planda onaylıydı.
2. **Aynı sahipli plan dışı dosyalar (A).** `frontend/src/lib/api-error.ts` (`ApiError` burada tanımlı; `serverMessage` isteğe bağlı parametre), `features/guardrails/{api.ts,types.ts,hooks/use-guard.ts}` (PUT ucu), `components/try-panel.tsx` (Dene uyarısı), `components/guard-status-strip.tsx`, `routes/_app/-guardrails/guardrails-page.tsx` (şerit, `canEdit`), yeni `components/{protection-switch,protection-strip}.tsx`, `features/overview/activity-labels.ts` (onaylı denetim olayı metinleri). Hepsi işin gerektirdiği, onaylı metinleri kullanan yerler.
3. **Test dosyası (A).** `chat-conversation.test.tsx` 400 satır sınırını aşacağı için kurum metni testleri yeni `components/shared/chat/chat-conversation-refusal.test.tsx`'te.
4. **Rozet kapsamı (A).** "Koruma kapalı" rozeti plandaki gibi liste ve kartta; asistan sayfası başlığı (`assistant-mode.tsx`) planda yok, eklenmedi — teslim raporunda takip önerisi.
5. **Uzunluk metni.** Cevap ret metni uzunluk hatası adım 3 kaydındaki TL onaylı metnin yer tutuculu biçimi.
