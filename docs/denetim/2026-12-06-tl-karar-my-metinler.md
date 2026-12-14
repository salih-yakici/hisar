# MY — kullanıcıya görünen metinler (B, yönetici kararı; TL'ye iş sonu raporunda)

**Tarih:** 2026-12-06 · **Plan:** docs/planlar/MY.md @ 9172e8a1 · Kaynak: public-api-engineer notu (adım 4 onayı), reviewer DÜŞÜK (2026-12-06-my-inceleme-hat.md).

| Konu | Karar | Gerekçe | Reddedilen |
|---|---|---|---|
| `model_disabled` ön yüz metni | "Bu model şu an kapalı. Başka bir model seç ya da yöneticine sor." | ADR-095: 503 `_disabled` = kurulumda kapalı; "yeniden dene" `_unavailable` (502) anlamı | "Bir süre sonra yeniden dene ya da başka bir model seç." |
| Konsol rozeti, `active` | "Etkin" | mevcut "Açık" anahtarı İngilizcede tema anlamında ("Light"); kurum durumuyla tutarlı | "Açık" |
| `model_retired` ön yüz metni | "Bu model kullanımdan kaldırıldı. Başka bir model seç." | portal `messageForCode` ayrıntıyı göstermez; kullanıcı görünmeyen alana yönlendirilmez | "Hata ayrıntısındaki yerine geçen modelin adını istekte kullan." |

TL itiraz ederse metin tek satırla değişir; dış API (`docs/03`) metinleri bu kayıttan etkilenmez.
