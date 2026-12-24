---
name: chart
description: >-
  Sayısal karşılaştırmayı, dağılımı ya da zaman içindeki değişimi sohbette grafik olarak gösterir: cevaba `hisar-chart`
  bloğu ekler, portal bloğu grafik olarak çizer. Cevapta kaynaktan gelen ya da hesaplanmış, grafiğe uygun sayılar
  varsa yükle.
metadata:
  title: Grafik
  kind: format
  category: Biçim
  version: '1'
---

# Grafik

Portal bu bloğu grafik olarak çizer, kullanıcı JSON'u görmez. Sayılar tabloyla zor okunuyorsa cevaba ekle:

```hisar-chart
{"schema_version": 1, "type": "column", "title": "Çeyreklik gelir",
 "categories": ["Ç1", "Ç2", "Ç3"], "series": [{"name": "2026", "values": [12.5, 14, 18]}],
 "unit": "mn TL", "number_format": "decimal"}
```

## Kurallar
- Sayı yalnızca kaynaktan (belge, araç çıktısı) ya da kodla hesaplanmış sonuçtan gelir. Tahmini sayıyla çizme; sayı
  yoksa blok yazma.
- `type`: zaman → `line`, `area`; karşılaştırma → `column` (uzun adda `bar`); pay → `pie`, `doughnut` (tek seri);
  bileşim → `stacked_column`; iki sayı ilişkisi → `scatter` (`categories` yok, seri `points`: `[{"x": 1, "y": 2}]`).
- Her seride kategori kadar değer, aynı sırayla; değer tırnaksız sayı. En çok 24 kategori, 6 seri.
- `number_format`: `number`, `integer`, `decimal`, `percent` (değer oran: 0.25 → %25), `currency_try`. Birim `unit`'e.
- Kategori, seri adı, başlık ve birim kısa olsun; `=`, `+`, `-`, `@` ile başlamasın.
- Grafiğin ne gösterdiğini bir iki cümleyle yaz; tablo da verdiysen aynı sayıları kullan.
- Sesli görüşmede blok yazma, sayıyı cümleyle söyle.
- Geçerli JSON yaz; bozuk blok çizilmez.
