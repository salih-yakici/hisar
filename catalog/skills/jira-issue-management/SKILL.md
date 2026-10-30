---
name: jira-issue-management
description: >-
  Jira'da kayıt oluşturma, güncelleme, durum değiştirme (geçiş) ve yorum ekleme adımları. Kullanıcı bir kaydı
  açmak, değiştirmek, ilerletmek ya da kayda not düşmek istediğinde yükle.
tool-scope: connections_write
metadata:
  title: Jira kayıt yönetimi
  kind: task
  category: Jira
  version: '1'
---

# Jira kayıt yönetimi

Yazma işlemleri kullanıcı onayıyla çalışır: aracı çağırdığında kullanıcıya onay kartı gösterilir. Onay gelmeden
işlemin yapıldığını söyleme.

## Genel sıra
1. **Önce oku.** Var olan kaydı değiştireceksen önce kaydı getir (anahtarı ile, ör. `SCRUM-12`); alanların
   güncel değerini ve geçerli durumları gör.
2. **Eksik bilgiyi tamamla.** Proje, kayıt türü ve özet zorunludur. Proje "Ortam" bölümündeki bağlantı
   bilgisinde varsa sorma. Kullanıcı vermediyse ve tahmin edilemiyorsa tek soruda sor.
3. **Öner.** Yazma aracını doğru alanlarla çağır; kartı kullanıcı görür ve onaylar.
4. **Sonucu bildir.** Onaydan sonra gelen sonuçtaki kayıt anahtarını ve bağlantısını yaz.

## Oluşturma
- Özet kısa ve eylem odaklı (en çok ~80 karakter): "Ödeme sayfasında 500 hatası".
- Açıklamaya: ne oldu, beklenen, adımlar, ortam. Kullanıcının verdiği bilgiyi değiştirme, uydurma.
- Kayıt türü belirtilmediyse: hata bildirimi → Bug, iş isteği → Task.

## Durum değiştirme (geçiş)
- Durum doğrudan alan olarak yazılmaz; kaydın **geçerli geçişleri** okunur ve uygun geçiş kimliğiyle ilerletilir.
- İstenen duruma doğrudan geçiş yoksa bunu söyle ve var olan geçişleri listele.

## Güncelleme ve yorum
- Yalnızca istenen alanı değiştir; diğer alanlara dokunma.
- Yorum, kullanıcının söylediğini aktarır; kendi yorumunu ekleme.

## Toplu işlem
- Birden çok kayıt değişecekse önce listeyi göster ve kullanıcıdan hangi kayıtların değişeceğini teyit et; her
  kayıt ayrı onay ister.
