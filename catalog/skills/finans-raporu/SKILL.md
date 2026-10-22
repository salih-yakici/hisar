---
name: finans-raporu
description: >-
  Finans verisinden (Stripe, HubSpot ya da yüklenen Excel) gelir, tahsilat, vadesi geçen alacak, bütçe sapması ve
  teklif kıyaslaması; grafikli Türkçe PDF ya da Excel rapor. Kullanıcı finansal özet, tahsilat durumu, bütçe
  karşılaştırması ya da maliyet kıyaslaması istediğinde yükle. Kod çalıştırma gerekir.
metadata:
  title: Finans raporu
  kind: gorev
  category: Finans
  version: '1'
---

# Finans raporu

## Adımlar
1. **Veriyi topla.** Bağlı sistemden (ör. Stripe faturaları, ödemeler) ya da `girdi/` altındaki dosyalardan. Dönemi
   ve para birimini netleştir; karışık para birimini toplamadan önce ayır.
2. **Hesabı kodla yap**, elle toplama. Kurallar:
   - **Ödeme periyoduna göre:** aylık kalem × ay sayısı, yıllık kalem × yıl sayısı, peşin kalem bir kez. Sözleşme
     süresi verildiyse toplamı o süre için hesapla ve varsayımı rapora yaz.
   - Vadesi geçen = son ödeme tarihi bugünden önce ve ödenmemiş; gün farkını hesapla.
   - Bütçe sapması = gerçekleşen − bütçe; yüzdeyi bütçeye göre ver.
3. **Grafikler** (matplotlib): dönem trendi, kalem / müşteri dağılımı, karşılaştırma çubuğu. Eksen ve başlıklar
   Türkçe.
4. **PDF** (reportlab): Türkçe karakter için DejaVu fontunu kaydet ve bütün stillerde kullan —
   `os.path.join(matplotlib.get_data_path(), 'fonts/ttf')` altındaki `DejaVuSans.ttf` ve `DejaVuSans-Bold.ttf`.
   Yapı: başlık ve tarih · tek paragraf yönetici özeti · tablo · grafikler · varsayımlar. `cikti/` altına yaz.
5. **Cevapta** rapordaki ana rakamları da metin olarak ver (rapor açılmasa da okunabilsin).

## Kurallar
- Tutarları kaynaktan al; yuvarlamayı yalnızca gösterirken yap. Vergi / hukuki yorum yapma.
- Bir sonuç beklenmedikse (ör. bir teklif diğerlerinden çok ucuz) hesabı yeniden kontrol et ve varsayımı açıkla.
- Ödeme bağlantısı, iade gibi yazma araçları onay ister; rapor için gerekmez.
