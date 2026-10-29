# Anadolu Örnek A.Ş. — Yama ve Zafiyet Yönetimi Politikası

Belge no: BG-POL-07 · Sürüm 3.1 · Sahibi: Bilgi Güvenliği Müdürlüğü · Onay: BT Yönlendirme Kurulu

> Uydurma kurum; demo için hazırlanmıştır.

## 1. Amaç ve kapsam
Kurumun bütün sunucu, ağ ve güvenlik cihazlarında yayımlanan güvenlik açıklarının zamanında değerlendirilmesi ve
kapatılması. Kapsam: veri merkezi, bölge ofisleri, şubeler, fabrika ve depolar; envanterdeki her varlık.

## 2. Kaynaklar
Zafiyetler şu kaynaklardan izlenir: üreticinin kendi güvenlik bültenleri (Fortinet PSIRT, Microsoft MSRC, VMware /
Broadcom, Citrix), CISA Bilinen İstismar Edilen Zafiyetler (KEV) kataloğu, USOM duyuruları. Üretici bülteni birincil
kaynaktır; sürüm aralığı ve geçici çözüm üreticinin bülteninden alınır.

## 3. Önceliklendirme
| Öncelik | Koşul | Kapatma süresi |
|---|---|---|
| **P1 — Acil** | CISA KEV'de (aktif istismar) **ve** zafiyetli bileşen internete açık | **72 saat**; acil değişiklik süreci |
| P2 — Kritik | CVSS ≥ 9.0, internete açık, KEV'de değil | 7 gün |
| P3 — Yüksek | CVSS 7.0–8.9 ya da yalnızca iç ağdan erişilebilir kritik | 30 gün |
| P4 — Orta / düşük | Diğer | Üç aylık yama döngüsü |

**Etki değerlendirmesi zorunludur:** yalnızca sürüm eşleşmesi yeterli değildir. Zafiyetli özellik cihazda açık değilse
(ör. SSL-VPN kapalıysa) cihaz "etkilenen sürüm, özellik kapalı" olarak kaydedilir, öncelik bir alt düzeye iner ve
yükseltme olağan döngüde yapılır. Özelliğin sonradan açılmaması için cihaz sorumlusu bilgilendirilir.

## 4. Geçici çözüm
Kapatma süresi içinde yükseltme yapılamıyorsa üreticinin bülteninde **geçici çözüm olarak yazılan** önlem uygulanır.
Üreticinin geçici çözüm saymadığı ayar değişiklikleri (ör. kısmi kapatma) önlem sayılmaz. Geçici çözümün iş etkisi
(kesilen servis, etkilenen kullanıcı sayısı) değişiklik talebinde yazılır; 50'den fazla kullanıcıyı etkileyen geçici
çözüm için BT Müdürü onayı gerekir.

## 5. Kayıt
Her değerlendirme Jira'da kayıt altına alınır: bülten, etkilenen varlıklar, karar, sorumlu, hedef tarih. P1 ve P2
kayıtları haftalık BT toplantısında izlenir.
