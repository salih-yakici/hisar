---
name: work-summary
description: >-
  İş takip sisteminden (Jira, Linear, Asana) açık, geciken ve bu hafta bitecek işlerin ekip ve kişi bazında
  özetini çıkarma; istenirse Excel ya da PDF rapor. Kullanıcı iş durumu, haftalık rapor, geciken işler ya da
  ekip yükü sorduğunda yükle.
metadata:
  title: İş özeti
  kind: task
  category: Proje yönetimi
  version: '1'
---

# İş özeti

## Adımlar
1. **Kapsamı netleştir.** Proje / ekip / kişi ve dönem (varsayılan: bu hafta). Bağlantı bilgisinde varsayılan
   proje varsa sorma.
2. **Sorgula.** Jira'da durum adı yerine durum kategorisi kullan (açık: `statusCategory != Done`). Üç ayrı liste:
   - **Geciken**: son tarihi geçmiş ve kapanmamış.
   - **Bu hafta bitecek**: son tarihi bu hafta.
   - **Bu dönemde kapanan**: dönem içinde tamamlanan.
3. **Özetle:**
   - Tek cümle genel durum (açık / geciken / kapanan sayıları).
   - **Geciken işler** tablosu: anahtar, başlık, sorumlu, son tarih, kaç gün gecikti (gün farkını hesap aracıyla).
   - **Kişi bazında yük**: sorumlu başına açık iş sayısı; en yüklü 3 kişi.
   - **Riskler**: engellenen (blocked) ya da 14 günden uzun süredir güncellenmeyen işler.
4. **Rapor istenirse** (kod çalıştırma açıksa): tabloyu Excel'e (`output/work-summary.xlsx`) ya da grafikli PDF'e
   (`output/work-summary.pdf`) yaz; PDF için "pdf-report" skill'inin betiğini kullan (Türkçe fontu kendisi kaydeder).

## Kurallar
- Sayıları sorgu sonucundan al; tahmin etme. Liste kesildiyse (sayfalama) bunu söyle ve kalanını da çek.
- Kayıt değiştirme bu skill'in işi değil; istenirse "jira-issue-management" adımlarıyla ve onayla.
