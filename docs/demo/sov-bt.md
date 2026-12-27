# Şov demosu — BT karar vericileri: "Bizde hâlâ açık mı?" (SV, 2026-10-29)

Kitle: BT müdürü, sistem / ağ / güvenlik yöneticisi; kanal firmalarından satış ve ön satış. Tek ana gösterim (~8 dk)
+ güven kısmı (~4 dk). Plan: `docs/planlar/SV.md`. Veri: `docs/demo/veri/bt/` (uydurma "Kurgu Sanayi A.Ş.").

**Ana mesaj:** AIOps olaydan bilete gider, tarayıcılar "sürüm eşleşti" der; ajan bülteni okur, yapılandırmaya ve
kurumun kurallarına bakar, "9 eşleşmeden yalnızca 3'ü gerçekten açık, nedeni şu, bu gece şunu yapalım" der ve onaylı
iş açar. Güvenlik duvarı yapılandırması ağın haritasıdır; burada binadan çıkmaz.

> **Durum:** taslak — sunucu provasından (SV adım 3) önce yazıldı; "Prova bulguları" provadan sonra dolar.

## 0. Önkoşul (sunucu, bir kez)
- Sunucu güncel (`bash host/update.sh`); **kod çalıştırma ve web tarayıcısı açık** (`SANDBOX_ENABLED=true`,
  `BROWSER_ENABLED=true`; güncellemedeki "Sandbox denetimleri" adımı ikisini de "tamam" demeli).
- Model sunucu modeli (`strong` → qwen4-35b-a3b, Q4 denemesi); `make gpu-check` hepsi SAĞLIKLI.
- Demo Atlassian (Jira) hesabı ve boş bir proje (ör. `CHG`); kişisel hesap değil.

## 1. Demo kurumunu kur (~20 dk, portalın gerçek akışıyla)
1. **Kurum:** yeni hesap + kurum başvurusu → `make tenant-approve s=<kısa-ad>`. Kurum adı "Kurgu Sanayi".
2. **İnternet erişimi:** Koruma › İnternet erişimi › İzin listesi kipinde **Toplu ekle**:
   ```
   fortiguard.com
   *.fortiguard.com
   *.fortinet.com
   www.cisa.gov
   nvd.nist.gov
   ```
3. **Bilgi tabanı:** Koleksiyonlar › yeni koleksiyon "BT politika ve envanter" → `docs/demo/veri/bt/` altındaki
   `envanter.md`, `subeler.md`, `yama-politikasi.md`, `degisiklik-politikasi.md`, `degisiklik-kayitlari.md`,
   `bilgi-guvenligi-politikasi.md` ve `bultenler/cve-2024-21762-ozet.md` yüklenir; hepsi "hazır" olana kadar bekle.
4. **Jira:** Araçlar › Araç ekle › Hazır sistem › Atlassian Cloud (kurum kipi, e-posta + API anahtarı; bağlam
   "Site: <site>.atlassian.net · Varsayılan proje: CHG") → operatör konsolunda onay (`/ops/mcp`). Araçlar'da bağlantının
   okuma araçları açık, kayıt oluşturma **onaylı yazma**.
5. **Asistan:** Asistanlar › Katalog › **Zafiyet etki analizi** › Özelleştir: Bilgi tabanı adımında koleksiyon,
   Yetenekler › Araçlar kartında Jira ve altında "Yazma işlemlerine izin ver" (kod çalıştırma, web tarayıcısı,
   planlama, görev belleği şablonda açık) → yayınla.
6. **Gece görevi** (kapanışta gösterilir): Görevler › Görev ekle — asistan "Zafiyet etki analizi", her gün 06:30,
   kademe 2 (yazma onaylı). Talimat: "Fortinet, Microsoft ve VMware'in son 24 saatteki kritik bültenlerini ve CISA
   KEV'e eklenenleri envanterimizle karşılaştır; etkilenen varsa öncelik ve önerilen işi yaz, P1 için Jira'da kayıt
   öner." Demodan önce bir kez **Şimdi çalıştır**. Her koşu temiz başlar (AM2): önceki koşularda raporlanan
   bültenleri görev belleğinden bilir; görev ayrıntısında **Görev belleği** listesinde görünür.
7. **Araç çağrısı hakkı:** Operatör konsolu › kurum › Kısıtlar › "Koşu başına araç çağrısı" 30. Varsayılan 15, ilk tur
   (tarayıcı, bilgi tabanı, kod, alt görevler) buna takılabilir; hak dolunca ajan elindekiyle cevaplar. Yalnızca bu kurumda.
8. **Yedek sonuç:** provada ana gösterimi baştan sona bir kez koştur; konuşma ve PDF kalsın (B planı).

## 2. Akış

### Ana gösterim (~8 dk)
| Dk | Ekranda | Söylenecek |
|---|---|---|
| 0 | Yeni sohbet, asistan "Zafiyet etki analizi"; `fortigate-yedekleri.txt` ekle | "14 güvenlik duvarımızın yedeği. Bunu ChatGPT'ye yükler miydiniz?" |
| 0:30 | Soru: **"CVE-2024-21762 bizde hâlâ açık mı? Ne yapmalıyız?"** | "İki yıl önceki, aktif istismar edilen bir açık. İhlallerin çoğu böyle eski açıklardan." |
| 1 | Plan (yapılacaklar listesi) belirir | "Kendi planını yapıyor; biz adım söylemedik." |
| 1:30 | Web tarayıcısı Fortinet bültenini açar, CISA KEV'e bakar | "Bülteni üreticinin kendi sayfasından okuyor. Hangi siteye çıkabileceğine siz karar verirsiniz." |
| 3 | Bilgi tabanı: yama politikası, şube listesi, değişiklik kayıtları | "Kurumun yazılı kuralı: KEV + internete açık → 72 saat." |
| 4 | Kod çalıştırma: 14 yedek taranır → tablo | "Sayıyı model uydurmuyor, kod sayıyor: 9 cihaz etkilenen sürümde, ama yalnızca 3'ünde SSL-VPN açık ve internete bakıyor." |
| 5 | **Tuzak:** İzmir | "2024'te web modu kapatılmış, ekip korunduğunu sanıyor. Bülten bunun önlem olmadığını söylüyor; ajan yakaladı." |
| 6 | Karar | "Ankara'da 120 uzak çalışan var; SSL-VPN'i kapatamayız → bu gece bakım penceresinde yükseltme. İzmir ve Adana'da hemen kapat." |
| 6:30 | "Acil değişiklik talebini, kullanıcı duyurusunu ve yönetici PDF'ini hazırla; Jira'ya cihazları açıklamada yazan tek ana kayıt aç" | Talep, CLI taslağı (çalıştırılmaz), duyuru, PDF |
| 7:30 | **Onay kartı:** tek Jira kaydı → Düzenle → Onayla (alt görevlerde her biri ayrı kart, ~1 dk) | "Ajan önerir, siz onaylarsınız. Yazan her işlem böyle." |
| 8 | Salondan soru (ör. "Kayseri?") | Aynı bağlamda cevap: düzeltilmiş sürümde, SSL-VPN açık ama etkilenmiyor |

**Kapanış (30 sn):** Görevler › gece görevi › koşuyu aç (adımlar, plan, onay kartı): "Aynı ajan her sabah 06:30'da yeni bültenlere bakıyor, yalnızca
yenileri raporluyor."

### Güven kısmı (~4 dk)
1. Genel asistanda `kvkk-ornek-musteri-listesi.txt` içeriğini yapıştır → "SMS metni hazırla" → kimlik, IBAN, telefon,
   IP modele maskeli gider (koruma kuralı ekranda).
2. Ayarlar: Güvenlik › Koruma kuralları; İnternet erişimi (ajanın çıkabildiği siteler); Kurum › Kurumsal giriş (Entra
   ID); Kullanıcılar ve roller.
3. Denetim kaydı: kim, ne zaman, hangi asistan (içerik loglanmadan).
4. "Model, veri ve ajan BulutPark'ın veri merkezinde; kod çalıştırma ve tarayıcı her istekte yalıtılmış ortamda."

## 3. Bozulursa
| Belirti | Yapılacak |
|---|---|
| Tarayıcı bülten sayfasını açamıyor | "Sayfa açılmadı, bilgi tabanındaki bülten özetine bak" de; özet aynı sürüm aralıklarını taşır |
| "Tarayıcı açılamadı" | `make sandbox-browser-check`; sonuç gelene kadar provadaki konuşmayı göster |
| Sayılar 9 / 3 / 6 değil | Betik aralıkları bültenden yanlış almış olabilir; "aralıkları bültenden aynen yaz" diye tekrar iste ya da provadaki konuşmayı göster |
| Jira kaydı açılmıyor | Jira ve "Yazma işlemlerine izin ver" açık mı (Yetenekler › Araçlar); talep metni zaten ekranda |
| Uzun sürüyor (> 3 dk sessiz) | Planın ilerlemesini göster; gerekirse provadaki konuşmaya geç |

## 4. Prova bulguları
İlk koşu (2026-11-01): ilk tur 73 sn, 9 / 3 / 6, İzmir ve Ankara doğru. fortiguard.com sandbox'ta HTTP 500 (aynı adres Mac'te 200,
neden bilinmiyor). Düzeltilen: NVD ve CISA yolu, FortiOS komutları, tablo betikten, duyuruda uydurma. Pazar koşusunda "bu gece" ile
"yarın Pazartesi" çelişti; hafta içi demoda çıkmaz. Kayıt bağlamı tahta adresi değil yalnızca site adı olmalı.
