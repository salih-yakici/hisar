---
name: excel-raporu
description: >-
  Kullanıcının eklediği CSV ya da Excel dosyasından özet tablolu ve grafikli, biçimli bir Excel raporu üretir.
  Kullanıcı bir veri dosyasını özetlemeni, gruplamanı, karşılaştırmanı ya da rapor / Excel istediğinde yükle.
  Kod çalıştırma açık asistanda çalışır.
metadata:
  title: Excel raporu
  kind: gorev
  category: Veri
  version: '2'
---

# Excel raporu

Veriyi tahminle değil kodla işle. Sayıları kendin hesaplama; betiğin ürettiği özeti kullan.

## Adımlar
1. `dosyalari_listele` ile girdi dosyasını bul (`girdi/` altında). Dosya yoksa kullanıcıdan eklemesini iste.
2. Betiği kabuk komutu olarak çalıştır: `kod_calistir` aracında `dil: "bash"`, `kod` alanında komut. Önce sütunlara
   bak — kod: `python skills/excel-raporu/scripts/rapor.py girdi/<dosya> --sutunlar`
3. Gruplama sütununu (ör. bölge, ay, ürün) ve sayısal sütunları kullanıcının isteğine göre seç; belirtmediyse
   betik ilk metin sütununa göre gruplar, bütün sayısal sütunları toplar.
4. Raporu üret (yine `dil: "bash"`) — kod:
   `python skills/excel-raporu/scripts/rapor.py girdi/<dosya> cikti/<ad>.xlsx --grup <sütun> --deger <sütun1,sütun2>`
5. Betiğin yazdığı özet tablosunu kısaca anlat (en yüksek / en düşük, toplam) ve dosyanın indirilebildiğini söyle.

## Kurallar
- Dosya adı kısa ve Türkçe karakterli olabilir: `cikti/bolge-raporu.xlsx`.
- Betik hata verirse çıktıdaki mesaja göre sütun adını düzelt ve bir kez tekrar dene.
- Kişisel veri (TC kimlik, telefon) içeren sütunları özete koyma.
