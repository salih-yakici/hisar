---
name: pdf-report
description: >-
  Hesaplanmış sonuçlardan başlıklı, tablolu ve grafikli, Türkçe karakterleri doğru bir PDF rapor üretir. Kullanıcı
  PDF, yönetici raporu ya da grafikli rapor istediğinde yükle. Kod çalıştırma açık asistanda çalışır.
tool-scope: code
metadata:
  title: PDF rapor
  kind: task
  category: Veri
  version: '1'
---

# PDF rapor

PDF'i sıfırdan yazma; hazır betiği kullan. Betik Türkçe fontu (DejaVu) kendisi kaydeder.

## Adımlar
1. **Önce hesapla.** Rakamları kodla (`run_code`, Python) hesapla; elle toplama. Sonuçları bir JSON tanımına yaz
   (`write_file` ya da kodla) — örnek `input/report.json`:
   ```json
   {"title": "Teklif kıyaslaması", "subtitle": "60 aylık toplam maliyet",
    "summary": "En uygun teklif ... çünkü ...",
    "tables": [{"title": "Toplam maliyet", "columns": ["Teklif", "CAPEX", "OPEX", "Toplam"],
                  "rows": [["On-Prem", 270000, 75000, 345000]]}],
    "charts": [{"title": "Toplam maliyet", "type": "bar", "labels": ["On-Prem", "SaaS"],
                   "series": {"Toplam (USD)": [345000, 1065000]}, "unit": "USD"}],
    "assumptions": ["Aylık kalemler 60 ayla, yıllık kalemler 5 yılla çarpıldı."]}
   ```
   Grafik türü: `cubuk`, `cizgi` ya da `pasta`.
2. **PDF'i üret** (`run_code`, `language: "bash"`):
   `python skills/pdf-report/scripts/report.py input/report.json output/<ad>.pdf`
3. **Cevapta** ana rakamları ve sonucu metin olarak da yaz; dosya indirme olarak ayrıca görünür.

## Kurallar
- Betik hata verirse çıktıdaki mesaja göre JSON'u düzelt ve bir kez tekrar dene.
- Kişisel veri (TC kimlik, telefon, IBAN) rapora koyma.
- Dosya adı kısa: `output/teklif-kiyaslama.pdf`.
