# Yönetici kararı — SAS: uygulama sapmaları ve hat sonu inceleme bulguları

Tarih: 2026-12-08 · Plan: docs/planlar/SAS.md @ 2e7a49a97ba913b58d0468234a076d959d77eac2

Tür: (A) uygulama kararı — davranışsız ya da planın kabul ölçütüne hizmet eden, planın kapsamında, sahibin
(frontend-engineer) yolunda. Yeni davranış, sözleşme ya da kabul ölçütü değişikliği yok. TL'ye teslim raporunda tek
tabloda bildirilir.

1. **Plan dışı dosya `wizard-values.ts` (6119e606).** Adım 5 `assistant-wizard.tsx`'i 409 satıra çıkarıyordu
   (architecture.test.ts:141, 400 sınırı). Yeni asistanın başlangıç değerleri aynen `newAssistantValues(template)`'e
   taşındı; davranışsız (reviewer satır satır doğruladı). Denetim kaydı ÖNERİLER 1'in öngördüğü bölme.
2. **Prop adı `status` → `summary` (ace50148).** `code-standard.test.ts` S10 `status: string`'i ihlal sayıyor; davranış aynı.
3. **Kart yerleşimi (7b01eda2).** Rozetler (kalite + durum) adın altında avatarın yanında; İstatistik / tarih bilgi
   satırının sağında. İçerik plandakiyle aynı; TL'nin onayladığı maketle aynı öğeler. Yükseklik hedefi için. (C) değil:
   yeni öğe, eylem ya da kabul ölçütü değişmez.
4. **Kart yüksekliği ölçütü.** Sıradan kart 347 → 164 px (%47). Uyarı satırı olan kartın ızgara satırında 200 px (%58):
   ızgara satır içi eşitleme; uyarı satırı yalnızca gerektiğinde çıkar. Kabul ölçütü sıradan kart üzerinden karşılanmış
   sayılır; TL'ye raporlanır.
5. **Hat sonu inceleme bulguları** (reviewer, 2026-12-08): ORTA — hatayla açılan kat hata düzelince kapanıyor, odak
   gizli alanda kalıyordu → kat açık kalır (kabul ölçütü "odak görünür"); DÜŞÜK × 3 — iki gevşek test assert'i
   sıkılaştırılır, `collectionNames` → `collectionCount`. Hepsi frontend-engineer, tek commit.
6. **Bilinen sınır (düzeltilmez):** Değerlendir adımından çıkıldıktan sonra biten koşu yayın kuralları kutusunu
   tazelemez; yayın penceresi açılışta yeniden okur (denetim ÖNERİLER 3).
   Düzeltme commit'i: 2d7b6c0b (eski mantığa karşı üç yeni test kırmızı, düzeltmeyle yeşil).
7. **İleti / kod ayrışması (7b01eda2).** İletide "liste öğesine `min-w-0`" yazıyor, sınıf kodda yok. 390 px'te liste
   sayfası yine taşmıyor (kartın kendi `min-w-0` düzeni). Kod doğru; ileti tarihçe olduğu için değiştirilmez, bu kayıtla
   düzeltilir.
