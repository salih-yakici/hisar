---
name: pdf-rapor
description: >-
  Hesaplanmış sonuçlardan başlıklı, tablolu ve grafikli, Türkçe karakterleri doğru bir PDF rapor üretir. Kullanıcı
  PDF, yönetici raporu ya da grafikli rapor istediğinde yükle. Kod çalıştırma açık asistanda çalışır.
metadata:
  title: PDF rapor
  kind: gorev
  category: Veri
  version: '1'
---

# PDF rapor

PDF'i sıfırdan yazma; hazır betiği kullan. Betik Türkçe fontu (DejaVu) kendisi kaydeder.

## Adımlar
1. **Önce hesapla.** Rakamları kodla (`kod_calistir`, Python) hesapla; elle toplama. Sonuçları bir JSON tanımına yaz
   (`dosya_yaz` ya da kodla) — örnek `girdi/rapor.json`:
   ```json
   {"baslik": "Teklif kıyaslaması", "alt_baslik": "60 aylık toplam maliyet",
    "ozet": "En uygun teklif ... çünkü ...",
    "tablolar": [{"baslik": "Toplam maliyet", "sutunlar": ["Teklif", "CAPEX", "OPEX", "Toplam"],
                  "satirlar": [["On-Prem", 270000, 75000, 345000]]}],
    "grafikler": [{"baslik": "Toplam maliyet", "tur": "cubuk", "etiketler": ["On-Prem", "SaaS"],
                   "seriler": {"Toplam (USD)": [345000, 1065000]}, "birim": "USD"}],
    "varsayimlar": ["Aylık kalemler 60 ayla, yıllık kalemler 5 yılla çarpıldı."]}
   ```
   Grafik türü: `cubuk`, `cizgi` ya da `pasta`.
2. **PDF'i üret** (`kod_calistir`, `dil: "bash"`):
   `python skills/pdf-rapor/scripts/rapor.py girdi/rapor.json cikti/<ad>.pdf`
3. **Cevapta** ana rakamları ve sonucu metin olarak da yaz; dosya indirme olarak ayrıca görünür.

## Kurallar
- Betik hata verirse çıktıdaki mesaja göre JSON'u düzelt ve bir kez tekrar dene.
- Kişisel veri (TC kimlik, telefon, IBAN) rapora koyma.
- Dosya adı kısa: `cikti/teklif-kiyaslama.pdf`.
