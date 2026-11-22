---
name: portal-screen
description: Portal'a yeni ekran, bileşen veya form eklerken kullan. Tasarım DNA'sı, bileşen seçimi, Playwright doğrulaması ve Vercel kontrol listesini tek akışta birleştirir.
---

# Portal ekranı yazma

Dört aşama. Hiçbiri atlanmaz; özellikle üçüncüsü. Başlamadan önce: plan → TL onayı → denetmen UYGUN
(`docs/denetim/`, anayasa §10).

## 1. Bağlamı yükle

Sırayla oku:

| Kaynak | Ne verir |
|---|---|
| `docs/10-portal-tasarim.md` | Ekranın ne yapacağı, tasarım kuralları |
| `docs/design-dna.md` | Renk, tipografi, boşluk, yoğunluk tercihleri |
| `docs/vendor/shadcn-llms.txt` | Hangi bileşen var, ne işe yarıyor |
| `docs/03-api-sozlesmesi.md` | Hangi endpoint'ten hangi veri gelir |

Bileşen detayı gerekirse `npx shadcn@latest docs <component>`. Web'e çıkıp
rastgele örnek arama — DNA dosyası ve llms.txt yeterli.

## 2. Yaz

**Bileşen seçimi.** Önce shadcn/ui'de var mı bak. Yoksa mevcut bileşenlerden
birleştir. Yeni bağımlılık eklemek son çare ve gerekçe ister.

**Veri.** Sunucu durumu TanStack Query, yerel durum `useState`. Liste ekranlarında
URL durumu TanStack Router arama parametreleriyle (`validateSearch` + zod; arama, filtre, sayfa) — kullanıcı
linki paylaşabilsin. Yığında olmayan kütüphane plana yazılmaz, TL'ye sorulur.

**Form.** react-hook-form + zod. Şema backend Pydantic modeliyle hizalı.

**Dört durumu da yaz:**
- Yükleniyor → iskelet (spinner değil)
- Boş → ne yapılacağını söyleyen buton + bir cümle açıklama
- Hata → Türkçe mesaj + tekrar dene
- Dolu → asıl içerik

Boş durum en çok atlanan ve en çok fark yaratan. "Kayıt yok" yazmak yerine
"İlk koleksiyonunu oluştur" + buton.

## 3. Tarayıcıda doğrula (Playwright MCP)

Kod yazıldı diye bitmez. Gerçek tarayıcıda aç ve gör:

```
1. npm run dev çalışıyor olsun
2. Playwright ile ekranı aç
3. Ekran görüntüsü al (1440×900 ve 390×844)
4. Dört durumu da tetikle ve her birini gör
5. Klavyeyle gez: Tab sırası mantıklı mı, odak halkası görünüyor mu
6. Konsol hatası var mı oku
```

Ekran görüntüsü mutlak gerçektir. Kodun doğru göründüğü ama ekranın bozuk olduğu
durum çok yaygın — özellikle boş durum ve uzun metin taşmasında.

Formlar için: boş gönder, geçersiz veri gönder, başarılı gönder. Üçünü de gör.

## 4. Kontrol listesi (Vercel kuralları)

`docs/vendor/vercel-web-interface-guidelines.md` dosyasına karşı kontrol et.
Yüksek etkili maddeler:

- [ ] Tüm etkileşimli öğeler klavyeyle erişilebilir
- [ ] Odaklanabilir öğelerde görünür odak halkası
- [ ] Tıklama hedefleri ≥24px (mobilde 44px)
- [ ] Form alanlarının `label`'ı var
- [ ] Yükleme durumu titremiyor (kısa isteklerde gecikmeli göster)
- [ ] `prefers-reduced-motion` saygı görüyor
- [ ] `transition: all` yok
- [ ] Hata mesajı NE YAPILACAĞINI söylüyor, sadece neyin yanlış olduğunu değil
- [ ] Kontrast APCA standardını karşılıyor
- [ ] Zoom devre dışı bırakılmamış

Bulguları `dosya:satır` biçiminde raporla.

## Projeye özel kurallar

1. **API anahtarı bir kez gösterilir.** Modalda, kopyala butonuyla, "bir daha
   gösterilmeyecek" uyarısıyla. Sonra maskeli.
2. **Uzun işler engellemez.** Yükleme sonrası durum pollanır; ekran kilitlenmez,
   kullanıcı başka sekmeye geçebilir.
3. **Hata kodu → Türkçe mesaj.** Eşleme `src/lib/errors.ts` içinde tek yerde.
   Ham kod kullanıcıya gösterilmez.
4. **Doğrulanmış / özel ayrımı rozetle görünür.** Sorumluluk sınırını çizer.
5. **Bilgi tabanı yeniden bağlama birinci sınıf.** Asistanın koleksiyonları çoklu
   seçim; tek kaydetmeyle değişir, asistan yeniden oluşturulmaz.
6. **Sürükle-bırak akış tasarımcısı YOK** (ADR-006).
7. **Arayüz Türkçe**, tarih ve sayı `tr-TR`.

## Yapma

- Tasarım DNA'sına bakmadan renk veya boşluk seçme
- Tarayıcıda görmeden "bitti" deme
- Dört durumdan birini atlama
- shadcn'de karşılığı varken yeni bağımlılık ekleme
- Ham API hatası gösterme
