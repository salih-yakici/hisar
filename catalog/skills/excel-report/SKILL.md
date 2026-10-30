---
name: excel-report
description: >-
  Kullanıcının eklediği CSV ya da Excel dosyasından özet tablolu ve grafikli, biçimli bir Excel raporu üretir.
  Kullanıcı bir veri dosyasını özetlemeni, gruplamanı, karşılaştırmanı ya da rapor / Excel istediğinde yükle.
  Kod çalıştırma açık asistanda çalışır.
metadata:
  title: Excel raporu
  kind: task
  category: Veri
  version: '2'
---

# Excel raporu

Veriyi tahminle değil kodla işle. Sayıları kendin hesaplama; betiğin ürettiği özeti kullan.

## Adımlar
1. `list_files` ile girdi dosyasını bul (`input/` altında). Dosya yoksa kullanıcıdan eklemesini iste.
2. Betiği kabuk komutu olarak çalıştır: `run_code` aracında `language: "bash"`, `code` alanında komut. Önce sütunlara
   bak — kod: `python skills/excel-report/scripts/report.py input/<dosya> --columns`
3. Gruplama sütununu (ör. bölge, ay, ürün) ve sayısal sütunları kullanıcının isteğine göre seç; belirtmediyse
   betik ilk metin sütununa göre gruplar, bütün sayısal sütunları toplar.
4. Raporu üret (yine `language: "bash"`) — kod:
   `python skills/excel-report/scripts/report.py input/<dosya> output/<ad>.xlsx --group <sütun> --values <sütun1,sütun2>`
5. Betiğin yazdığı özet tablosunu kısaca anlat (en yüksek / en düşük, toplam) ve dosyanın indirilebildiğini söyle.

## Kurallar
- Dosya adı kısa ve Türkçe karakterli olabilir: `output/bolge-raporu.xlsx`.
- Betik hata verirse çıktıdaki mesaja göre sütun adını düzelt ve bir kez tekrar dene.
- Kişisel veri (TC kimlik, telefon) içeren sütunları özete koyma.
