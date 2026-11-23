# TL yazılı istisnası — DZ4 ve DZ5 paralel, tek teslim kapısı

Tarih: 2026-11-23

İstisna konusu: ANAYASA §10 "aynı anda tek aşama kodu" ve "aşama sonu teslim kapısı" kuralları.

TL'nin sözü (2026-11-23): "tüm planı bitir, sonra denetmene kontrol ettir. Sürekli kontrol bence yavaşlatıyor." Seçenek
sorusuna yanıtı: "Paralel, sonda tek kontrol (Önerilen)".

Kapsam:
- DZ4 (sürüm 19 @ 3bbb155e, tasarım kapısı UYGUN, anayasa incelemesi UYGUN) ve DZ5 (sürüm 13 @ aab2dfd0, tasarım kapısı
  UYGUN) kodu aynı anda yürür. DZ4 backend / infra yollarında, DZ5 ön yüz yollarında; ortak dosyada (OpenAPI tipleri,
  docs) sıra commit sırasıdır.
- İki aşamanın teslim kapısı sonda tek kayıtta yapılır. Tasarım kapısı kuralı değişmez: her kod commit'i UYGUN plan
  kaydına bağlıdır (`Denetim:` satırı).
- Uygulama sırasında plan karşılamayan bir durum çıkarsa iş durdurulmaz; uygulayıcı notu tutulur, teslim kapısında
  denetmene ve TL'ye toplu sunulur. Yeni teknoloji, yeni kapsam ya da yama gerektiren durum bu istisnaya girmez; TL'ye
  sorulur.

Geçerlilik: yalnızca DZ4 ve DZ5. Anayasa metni değişmez.
