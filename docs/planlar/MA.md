# Plan: MA — Merkezi ayarlar sayfası ve ayar araması

**Durum: onaylandı (TL, 2026-10-28: "onaylıyorum başla").** TL (2026-10-28): "bence tüm ayarları merkezi bir yerde toplamak lazım, agent'ın
ayarları bir yerde görev ayarları bir yerde, ayarlar aranamıyor." / "evet 2 ve 1 için plan yaz." IE'den sonra.

## Bugün (kurumun ayarları dağınık)
| Ayar | Bugün nerede |
|---|---|
| Genel asistan, ajan talimatları, yayın kuralı | Asistanlar listesinin içinde |
| Görev sınırları, görev düzeni | Görevler sayfasında |
| Koruma kuralları, internet erişimi | Koruma |
| Kurumsal giriş (SSO, grup eşlemesi) | Kurumsal giriş |
| Kullanıcılar, onay istekleri | Kurum |
| MCP bağlantıları, API anahtarları, webhook'lar | Entegrasyon |

Asistana ve göreve özgü ayarlar (sihirbaz, görev ayrıntısı) nesnenin kendisinde; kurumun ayarı değil.

## Yaklaşım
Yeni ekran yok, yeni backend yok, yeni bağımlılık yok: var olan ayar bileşenleri tek sayfada bölümlere toplanır.
Özellikler birbirini içe aktarmadığı için sayfa rotada birleştirilir (bugünkü düzen).

- **`/ayarlar`**: solda bölüm listesi (mobilde üstte seçici), sağda bölüm. Bölümler:
  1. Asistanlar: genel asistan, ajan talimatları, yayın kuralı.
  2. Görevler: görev sınırları, görev düzeni.
  3. Güvenlik: koruma kuralları, internet erişimi (IE).
  4. Kurum: kurumsal giriş; kullanıcılar ve onay istekleri birer bağlantı kartı (liste ekranları ayar değil).
  5. Entegrasyon: MCP, API anahtarları, webhook'lar birer bağlantı kartı.
- **Arama:** üstte kutu; her ayarın adı, kısa açıklaması ve anahtar sözcükleri tek bir dizinde (`app/settings-index.ts`,
  çeviri anahtarlarıyla, iki dilde aranır, Türkçe büyük / küçük harf ve aksan duyarsız). Sonuç tıklanınca ilgili bölüm
  açılır, ayara kayar ve kısa süre vurgulanır. Dizinde asistana ve göreve özgü ayarlar da var (ör. "Web tarayıcısı →
  her asistanın Yetenekler adımında"), bağlantıyla.
- **URL durumu** `nuqs` ile (`?bolum=guvenlik&q=tarayıcı`): bağlantı paylaşılabilir.
- **Gezinme:** kenar çubuğunun altında "Ayarlar" (yalnızca owner / admin; yetki yine backend'de). Kenar çubuğundan
  Koruma kuralları ve Kurumsal giriş kalkar. Asistanlar ve Görevler sayfalarındaki ayar kutuları kalkar, yerine
  "Ayarlar" bağlantısı.
- **Eski adresler:** `/koruma` → `/ayarlar?bolum=guvenlik`, `/kurumsal-giris` → `/ayarlar?bolum=kurum` (yönlendirme);
  belgelerdeki ve e-postalardaki bağlantılar çalışmaya devam eder.
- Dört durum (yükleniyor, boş arama sonucu, hata, dolu) ve klavye (arama kutusu `/` ile odak, bölüm listesi ok
  tuşlarıyla).

## Adımlar (adım başı commit)
1. Sayfa, bölümler, gezinme, eski adres yönlendirmeleri; bileşenler yerinden taşınır, davranışları değişmez.
2. Arama dizini ve arama (vurgu, boş sonuç durumu); dizinin her girdisinin gerçek bir bölüme ya da sayfaya gittiğini
   denetleyen test.
3. Belge: docs/10 (Ayarlar ekranı, kenar çubuğu), demo senaryosundaki yollar.

## Doğrulama
vitest (dizin araması, yönlendirmeler, gezinme), tsc -b, eslint, prettier, vite build; tarayıcıda masaüstü + mobil
ekran görüntüsü, arama ve klavyeyle gezinme, konsol hatası yok. E2E yalnızca TL isterse (taşınan rotalar için e2e
seçicileri güncellenir).

## Uygulama notları
- Ayarlar herkese açık, bölümler role göre (plan: yalnızca owner/admin). Neden: üye bugün Koruma kurallarını ve görev
  sınırlarını salt okunur görüyordu; Koruma kenar çubuğundan kalkınca bu erişim kaybolmasın.
- Görevler sayfasında görev satırı (Tam otonomi, son 7 gün, durdur) kalır, Ayarlar › Görevler'de de görünür; görev
  sınırları yalnızca Ayarlar'da.
- Adım 1 ve 2 tek commit'te (arama sayfanın içinde, ayırmak yapay olurdu).
- Bölüm listesi geniş ekranda (xl); daha darda seçici (koruma kartları sıkışmasın).
- URL durumu projedeki desenle `validateSearch` (zod), nuqs değil.

