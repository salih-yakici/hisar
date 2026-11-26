# TL kararı: KT güvenlik yörüngesinin kırılım noktası (2026-11-26)

Konu: hat sonu inceleme (reviewer, KT adım 1–5) YÜKSEK bulgu — güvenlik yörüngesi lg (1024–1100 px) aralığında yan
metinleri kırpıyor, üst madde başlığın üstüne biniyor. Plan KT sürüm 2 "mobilde (< lg) küre üstte, maddeler altta tek
sütun liste" diyordu; düzeltme kırılımı değiştirir.

Soru (yönetici, seçeneklerle): yörünge düzeni 1280 px ve üstünde; altında küre üstte, maddeler iki sütun liste
(telefonda tek sütun); başlıkla yörünge arasına boşluk (önerilen) · farklı çözüm.

TL'nin sözü (aynen): "Onayla (Önerilen)".

Uygulama: `security-orbit.css` kırılımı `min-width: 1280px`, kutu yüksekliği 1000 px; 640–1279 iki sütun, < 640 tek
sütun. Doğrulama 1024 / 1280 / 1440 (TR ve EN) ve 375. Aynı onayla reviewer'ın ORTA / DÜŞÜK bulguları da kapatıldı
(geçersiz HTML, gölgelenen CSS, CSS katmanı, yorumlar, test dosyası adı).

Kapsam: yalnızca KT.
