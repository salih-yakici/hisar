---
name: parcalama-stratejisi
description: Doküman parçalama, ayrıştırma veya Türkçe normalizasyon kodu yazarken kullan. Yeni doküman tipi desteği eklerken zorunlu.
---

# Parçalama stratejisi

## Neden önemli

Cevap kalitesinin en büyük belirleyicisi model değil, parçalamadır. Yanlış
parçalanmış doküman en iyi modelle bile yanlış cevap verir.

## Sıra

```
ayrıştır → normalize → yapı çıkar → parçala → doğrula
```

## 1. Ayrıştırma

| Format | Araç | Dikkat |
|---|---|---|
| PDF (metin) | Docling / Unstructured | Tablo yapısını koruyan mod |
| PDF (taranmış) | Tesseract `tur` | Kalite değişken, güven skoru düşükse işaretle |
| DOCX | Unstructured | Başlık stilleri hiyerarşi için kullanılır |
| XLSX | Unstructured | Her sayfa ayrı doküman gibi ele alınabilir |

## 2. Türkçe normalizasyon — atlanamaz

```python
def normalize_tr(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)       # sözleş-\nme → sözleşme
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
```

Bozuk kodlama eski kurumsal dokümanlarda yaygın. Bu adım atlanırsa arama
"sözleşme" kelimesini bulamaz ve neden bulamadığını anlamak saatler alır.

## 3. Yapı çıkarma

Başlık hiyerarşisini tespit et ve her parçaya taşı:

```python
heading_path = ["Bölüm 4", "Madde 12", "12.3"]
```

Tespit yolları: DOCX stil adları, PDF font boyutu ve kalınlık, numaralandırma
deseni (`^\d+(\.\d+)*\s`), büyük harf satırlar.

`heading_path` olmadan "Madde 7.3" yorumlanamaz. Bu alan isteğe bağlı değil.

## 4. Parçalama kuralları

1. Başlık sınırında böl
2. Bölüm hedeften uzunsa paragraf sınırında alt-böl
3. Hedef 400-800 token, 80-120 token örtüşme
4. **Tablolar bölünmez** — tablo tek parça; taşarsa satır gruplarına ayrılır,
   her gruba başlık satırı tekrarlanır
5. Gömme girdisi: `" > ".join(heading_path) + "\n\n" + content`

Dördüncü madde kritik: sözleşmede ücret tablosu ortadan bölünürse satır-sütun
ilişkisi kaybolur ve model rakamları karıştırır.

## 5. Doğrulama

Parçalama sonrası otomatik kontrol:

- [ ] Hiçbir parça 1500 token'ı aşmıyor
- [ ] Hiçbir parça 50 token'ın altında değil (gürültü)
- [ ] `heading_path` doluluk oranı > %80
- [ ] Toplam karakter sayısı kaynak dokümanın %95'inden fazla (kayıp yok)

Oran düşükse ayrıştırıcı o formatta çalışmıyordur; logla ve dokümanı
`failed` işaretle, sessizce kötü veri indeksleme.

## Yeni doküman tipi eklerken

1. 5-10 örnek dokümanla ayrıştırmayı test et
2. Doğrulama metriklerini ölç
3. Değerlendirme setine o tipten 10 soru ekle
4. Önce/sonra Recall@8 karşılaştır
5. `docs/06-rag-hatti.md` tablosunu güncelle

## Yapma

- Sabit karakter sayısıyla bölme
- Normalizasyonu atlama
- Tabloyu düz metne çevirip bölme
- Doğrulamasız indeksleme
