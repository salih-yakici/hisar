# Anadolu Örnek A.Ş. — BT Değişiklik Yönetimi Prosedürü

Belge no: BT-PRS-03 · Sürüm 2.4 · Sahibi: BT Operasyon Müdürlüğü

> Uydurma kurum; demo için hazırlanmıştır.

## 1. Değişiklik türleri
- **Olağan değişiklik:** Değişiklik Danışma Kurulu (CAB) her salı 14:00'te toplanır; talep en geç pazartesi 17:00'ye
  kadar girilir.
- **Acil değişiklik:** P1 güvenlik açığı ya da hizmet kesintisi. CAB beklenmez; **BT Müdürü ve Bilgi Güvenliği
  Müdürü** yazılı onayı (Jira'da onay) yeterlidir. Uygulamadan sonraki ilk CAB'da geriye dönük gözden geçirilir.
- **Standart değişiklik:** önceden onaylı, düşük riskli işler (ör. kullanıcı ekleme); talep yeter.

## 2. Bakım pencereleri
| Lokasyon türü | Pencere | Not |
|---|---|---|
| Veri merkezi | Cumartesi 02:00–06:00 | Acil değişiklikte her gün 23:00–03:00 |
| Bölge ofisleri (Ankara, İzmir) | Hafta içi 22:00–02:00 | Uzaktan çalışan ekipler önceden bilgilendirilir |
| Şubeler | Hafta içi 21:00–23:00 | |
| Fabrika (Bursa) | Pazar 06:00–10:00 | Vardiya değişimi; üretim müdürü onayı |

## 3. Talebin içeriği
Her talepte: gerekçe, kapsam (cihazlar, lokasyonlar, iş servisleri), etkilenen kullanıcı sayısı ve beklenen kesinti,
uygulama adımları, uygulama sonrası test, **geri dönüş planı** (tetikleyici koşul ve adımlar), iletişim planı.
Güvenlik duvarı değişikliklerinde değişiklikten önce yapılandırma yedeği FortiManager'dan alınır.

## 4. Sorumluluklar
- Güvenlik duvarı değişikliklerini **Ağ ve Güvenlik** ekibi uygular.
- Kullanıcı duyurusunu Yardım Masası gönderir; uzaktan çalışanlara bakım penceresinden en az 4 saat önce.
- Değişiklik kaydı kapanmadan önce uygulayan mühendis test sonucunu kayda yazar.
