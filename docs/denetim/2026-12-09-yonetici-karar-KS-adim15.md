# Yönetici kararı — KS adım 15: eski hata kodlarının sırası ve uygulama ayrıntıları

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu.

1. **Eski hata kodları** (`guardrail_unavailable`, `guardrail_not_loaded`, `guardrail_conflict`): plan ön yüz satırlarını
   adım 15'te, docs/03 satırlarını adım 21'de siliyordu; `errors.test.ts` docs/03'teki her kod için ön yüz mesajı
   istediği ve arka uç adım 21'e kadar bu kodları dönebildiği için ön yüz satırları adım 15'te **kalır**, adım 21'de
   docs/03 satırlarıyla aynı anda (ya da hemen ardından frontend-engineer'ın küçük commit'iyle) silinir.
2. **Kabul:** `useAssistants(enabled = true)` parametresi (`Tüketici:` satırıyla); `src/app/settings-index.test.ts` yol
   güncellemesi; eski `GuardrailsPanel` / `guardrails-panel/*` adım 16'ya kadar geçici kopya (adım 16 siler); Etkinlik'te
   maketteki "Maske" sütunu; talimat saldırısı kategorisi iki tarafta seçilebilir (arka uç kısıtlamıyor);
   `lib/tenant-limits/defaults.ts`'e guard kısıtlarının önerilen varsayılanları.
3. **Kaza:** `semantic-guard-note.tsx` silmesi yanlışlıkla yönetici kaydı commit'ine girmişti; o commit itilmeden
   yeniden yazıldı (yalnızca kayıt), silme adım 15 commit'ine girer. Ortak index için ajanlar commit'i yalnızca kendi
   yollarıyla atar (`git commit -- <yollar>`).
