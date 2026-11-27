# TL kararları — GS 6a: ölçüm seti onayı ve analiz istemi

Tarih: 2026-11-27

Bağlam: ölçüm setini (`evals/voice_outcome/cases.json`, 10 döküm) ai-quality yazdı (K15). ai-quality analiz istemindeki
"sözel ifadeden sayı türetme" cümlesinin "sekiz → 8" çevirisini engelleyecek biçimde okunabileceğini bildirdi.

1. Set onayı (SME, §11). Soru: "Ölçüm setini ai-quality yazdı … Beklenen değerleri onaylaman gerekiyor … Onaylıyor
   musun?" (seçenekler: "Onayla (Önerilen)", "Düzeltme var"). TL'nin sözü (aynen): "Onayla (Önerilen)".
2. Analiz istemi. Soru: "… Analiz istemindeki 'sözel ifadeden sayı türetme' cümlesi … İstemi ne zaman netleştirelim?"
   (seçenekler: "Ölçümden sonra (Önerilen)", "Şimdi netleştir"). TL'nin sözü (aynen): "Asistan müşteriden skor almalı ,
   bu yüzden müşterinin verdiği diğer cevapları kabul etmicez. Böyle ek bir kontrole gerek yok".
   Karar: analiz istemi değişmez, ek kontrol yok. Puanı sayı olarak almak asistanın görevidir: memnuniyet şablonunun (6b)
   talimatı müşteriden 1–10 arası sayı ister, belirsiz cevapta yeniden sorar. Belirsiz cevap (ör. "eh işte") sonuçta
   `unanswered` kalır (setteki `belirsiz-puan` beklentisiyle aynı).
