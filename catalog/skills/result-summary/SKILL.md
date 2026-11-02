---
name: result-summary
description: >-
  Sonucu renkli özet kartlarıyla gösterir: sayılarla özetlenebilen cevaplarda (sınıflandırma, durum dağılımı, açık talep ve
  SLA sayıları, risk sayımı) cevabın sonuna kart bloğu ekler, kullanıcının tek tıkla seçeceği sonraki adımları önerir. Cevapta
  sayım, durum tablosu ya da önerilen sonraki adım varsa yükle.
metadata:
  title: Sonuç özeti
  kind: format
  category: Biçim
  version: '1'
---

# Sonuç özeti

Portal aşağıdaki bloğu cevabın üstünde kart olarak çizer, kullanıcı bloğun kendisini görmez. Cevabın en sonuna bir kez yaz:

```hisar-summary
{"cards": [
  {"label": "Açık talep", "value": 12, "tone": "neutral"},
  {"label": "SLA aşan", "value": 3, "tone": "danger"}
]}
```

## Kurallar
- En çok 6 kart. `tone`: `danger` (kötü, acil), `warning` (dikkat), `success` (iyi), `neutral` (bilgi). Rengi anlam için seç,
  süs için değil.
- `value` kaynaktan gelen ya da betikle sayılan değerdir. Elle sayılan ya da tahmini sayı yazma; sayı yoksa blok da yazma.
- `label` kısa olsun. Cevaptaki tablonun durum sütununda aynı metni kullan: aynı yazılan hücre o kartın renginde rozet olur.
- Bir betik bu bloğu çıktısında bastıysa sayıları değiştirmeden aynen kopyala; portal önce betiğin çıktısını okur.
- Geçerli JSON yaz; bozuk blokta kart çıkmaz, cevap kartsız görünür.

# Sonraki adım düğmeleri

Kullanıcının sıradaki işi açıksa cevabın en sonuna yaz; portal düğme olarak çizer, tıklanınca metin kullanıcının mesajı olarak gider:

```hisar-next
{"next": ["Acil değişiklik talebini hazırla", "Yönetici PDF'ini üret"]}
```

- En çok 3 öneri. Her biri senden istenecek iş olsun, emir kipinde ve kısa (en çok 120 karakter); soru sorma.
- Yalnızca bu asistanın gerçekten yapabileceği işleri öner. Onay kartı bekliyorsan ya da iş bittiyse blok yazma.
- Düğme onay yerine geçmez: yazma işlemi yine onay kartından geçer. Kişiye, tarihe ya da onaya dair kesinleşmemiş bilgi yazma.
