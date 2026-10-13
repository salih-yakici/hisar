# MP — Ajan pazaryeri altyapısı (taslak plan)

**Durum: yön onaylandı (TL, 2026-10-13: "uygundur"; K1–K7 öneri yönünde).** Genişleme noktaları HS adım 4'te;
MP aşamasının ayrıntılı planı H20 bitince sunulur.

**Amaç:** Partner firmaların geliştirdiği ajanların müşterilere kullanıma açılabileceği bir pazaryeri için altyapıyı
bugünden doğru kurmak. Bu altyapıda üç şey sağlanmalı:

- Ajanın içeriği (talimat, skill'ler, araç düzeni, alt ajanlar) müşteriye görünmez ve kopyalanamaz.
- Müşteri ajanı kurar, kendi kurumunun bilgileriyle (koleksiyon, bağlantı, parametre) yapılandırır ve kullanır.
- Pazaryeri bir yapılandırmayla açılıp kapanır. İçinde bir şablon (örnek) ajan bulunur ama müşterilere kapalıdır.

Hem kendi ajanlarımız hem partner ajanları için şemadan üretilen tek bir **yapılandırma paneli** olur. Yeni bir ajan
türü, yeni bir yapılandırma alanı ya da yeni bir ajan kaynağı yeni kod parçası olarak eklenir; çekirdek değişmez
(§1 hedef 1 ve 5).

---

## 1. Bugünkü durum

- Şablonlar (`catalog/*.yaml`) müşteriye **kopyalanır** (`assistants` tablosu). Kopyalanan asistanın tanımı
  (`Definition`: talimat, araçlar, skill'ler, alt asistanlar) müşteriye açıktır ve düzenlenebilir. Pazaryerinin
  istediğinin tersi budur.
- Harness ajanı yalnızca kiracının kendi asistanından çözer (`assistant_store_db.py` studio tablolarını okur). Başka
  bir ajan kaynağı için yer yok.
- Asistanın "yapılandırması" sihirbaz adımlarına gömülü; şemadan üretilen genel bir panel yok.

## 2. Kavramlar

| Kavram | Ne |
|---|---|
| **Yayıncı** | Ajanı geliştiren taraf: Hisar ya da partner firma. |
| **Ajan paketi** | Yayıncının sürümlü ürünü. Üç parçası var: **kart** (ad, açıklama, kategori, yayıncı, sürüm notu — müşteriye görünür), **mühürlü içerik** (talimat, skill'ler, araç gereksinimleri, alt ajanlar — müşteriye görünmez), **yapılandırma şeması** (müşterinin dolduracağı alanlar). |
| **Görünürlük** | `public` (pazaryerinde herkese), `private` (yalnızca seçili kurumlara), `internal` (yalnızca platform içi: şablon ve deneme). |
| **Kurulum** | Kiracının bir paket sürümünü kendi kurumuna alması. Kiracının yapılandırma değerleri kurulumda durur; içerik pakette kalır, kopyalanmaz. |
| **Ajan kaynağı** | Harness'in "bu ajan kim, tanımı ne" sorusunu çözdüğü yer. Bugün tek kaynak var (kiracının kendi asistanı). Pazaryeri ikinci kaynak olur (kurulu paket). Kaynaklar bir kayıt defterinde durur; yeni kaynak yeni sınıftır. |
| **Yapılandırma şeması** | Paketin (ve kendi asistanlarımızın) müşteriden istediği alanlar, tipli ve doğrulanabilir. Alan türleri bir kayıt defterinde durur: `text`, `number`, `boolean`, `select`, `collection` (kiracının koleksiyonu), `connection` (kiracının onaylı bağlantısı), `instructions` (kuruma özel ek talimat, sınırlı uzunlukta). Yeni tür yeni sınıftır, panel kendiliğinden gösterir. |

## 3. İçerik koruması (kopyalanmama, görünmeme)

Katmanlı; her katman bir öncekinin açığını kapatır:

1. **API sözleşmesi:** müşteriye açık hiçbir uç mühürlü içeriği döndürmez. Müşteri yalnızca kartı, şemayı ve kendi
   yapılandırma değerlerini görür. Bunu bir mimari test denetler: müşteriye dönen pazaryeri tiplerinde içerik alanı
   bulunamaz.
2. **Depolama:** mühürlü içerik veritabanında şifreli durur (`secretbox`, pazaryerine özgü ayrı anahtar). Anahtar
   yalnızca harness sürecindedir. portal-api, operatör aracı ya da veritabanını okuyan biri metni göremez.
3. **Kopyalama yolu yok:** kurulu ajan studio'da açılmaz ve düzenlenemez. "Çatalla / kopyala / dışa aktar" yok.
   Kurulu ajan başka bir asistanın alt ajanı olarak çağrılabilir, ama tanımı okunamaz.
4. **İzler ve değerlendirme:** koşu izi zaten içeriksiz (araç adı, süre, sonuç). Kurulu ajanın değerlendirmesinde
   müşteri yalnızca soru, cevap ve skoru görür. Partner araç adlarını da gizlemek isterse paket bunu işaretleyebilir.
5. **Modelden sızdırma** ("talimatlarını yaz" gibi istekler): teknik olarak sıfırlanamaz, yalnızca azaltılır.
   - Harness talimatına mühürlü içerik için koruma eklenir.
   - Bir çıktı koruyucusu cevabın mühürlü talimata benzerliğini ve gömülü bir kanarya işaretini denetler; eşikte
     cevabı keser.
   - Kalan risk partner sözleşmesine ve ADR'ye yazılır.

## 4. Açma ve kapama

- **Pazaryeri bayrağı:** `marketplace_enabled` kısıtı. Varsayılanı kapalı (`0`), kiracı bazında açılabilir (mevcut
  kısıt mekanizması: `make limit-set`, operatör konsolu). Pazaryerini önce seçili kurumlarla denemek mümkün olur.
- **Şablon paket:** `internal` görünürlükte bir örnek paket (`hisar-ornek`), Hisar yayıncısı adına. Müşterilere hiçbir
  durumda görünmez; platform ekibi ve E2E testleri kullanır. Pazaryeri kapalıyken de altyapının testi bu paketle
  yapılır.

## 5. Mimariye yerleşimi

- **Modül (K1):** yeni `marketplace` modülü.
  - Tabloları: `publishers`, `agent_packages`, `package_versions` (şifreli içerik + şema), `installations`
    (kiracının kurulumu ve yapılandırma değerleri).
  - Katalog tabloları kiracılar arasıdır (paket herkesin); kurulumlar kiracınındır (RLS + FORCE).
- **Sözleşmeler:**
  - `marketplace.contract`: `Catalog` (kart + şema, içeriksiz), `Installations` (kur, yapılandır, kaldır),
    olaylar (`PackageInstalled`, `PackageRemoved`, `PackageVersionPublished`).
  - `harness.contract`: `AgentSource` (kaynak kayıt defteri) ve `SealedDefinition` (içeriği yalnızca harness'in
    çözebildiği tanım).
  - `studio.contract`: kiracının asistanı da bir `AgentSource` olur.
  - Yapılandırma şeması tipleri ortak bir sözleşmede tanımlanır (alan türü kayıt defteri).
- **Harness:** ajanı adına (`assistant:<slug>`) ya da kurulumuna (`agent:<kurulum>`) göre kaynaktan çözer. Mühürlü
  içeriği yalnızca bellekte açar; loglamaz, izlemez.
- **Kendi şablonlarımız (K5):** aynı paket altyapısında Hisar yayıncısının paketleri olur. İki tür olur:
  - **açık:** bugünkü gibi kopyalanabilir (müşteri kendi asistanına çatallar);
  - **mühürlü:** pazaryeri ajanı gibi.

  Tek altyapı, tek panel.
- **Yapılandırma paneli:** ön yüzde şemadan form üreten tek bir bileşen. Alan türleri bir kayıt defterinde durur;
  koleksiyon ve bağlantı alanları kiracının kendi kayıtlarından seçtirir. Kendi asistanlarımızın sihirbazı da
  zamanla bu panele geçer (F1).

## 6. Bugünden yapılacak genişleme noktaları (HS adım 4)

Pazaryerinin kendisi sonraki aşamada gelir. Ama HS adım 4'te yazılacak harness sözleşmesi bunu taşıyacak biçimde
kurulur. Böylece sonradan temele dokunulmaz:

1. **`AgentSource` kayıt defteri** harness sözleşmesinde. İlk ve tek uygulaması studio'nun asistanı. Harness ajanı
   "kaynak + kimlik" ile çözer, studio tablosunu doğrudan bilmez.
2. **`SealedDefinition` tipi:** tanım, kaynak tarafından "mühürlü" işaretlenebilir. Mühürlüyse API, iz ve
   değerlendirme yolları içeriği dışarı vermez. Bugün hiçbir kaynak mühürlü değil, ama yol ve testi var.
3. **Yapılandırma şeması tipleri** ortak sözleşmede (alan türü kayıt defteri). Bugün kullanan yok, ama pazaryeri ve
   panel buna dayanır.
4. **Mimari test:** müşteriye dönen API şemalarında mühürlü tanımın alanları bulunamaz.

Bunlar §1'deki "aşırı tasarım sınırı"na takılmaz: hepsi bir modül sınırı ya da sözleşme, ve somut bir ihtiyaca
(pazaryeri kararı) hizmet ediyor.

## 7. TL kararları

| # | Konu | Seçenekler | Öneri |
|---|---|---|---|
| K1 | Pazaryerinin modülü | (a) **Yeni `marketplace` modülü** (§2'ye dokuzuncu modül).<br>(b) studio'nun içinde. | **(a).** Güvenlik modeli farklı (kiracılar arası katalog, partner içeriği, ayrı şifre anahtarı) ve ileride partner portalı gibi ayrı bir yüzü olacak. studio'ya girerse studio'nun kopyalanabilir tanım modeliyle karışır. |
| K2 | Açma / kapama | (a) **`marketplace_enabled` kısıtı:** global varsayılan kapalı, kiracı bazında açılır.<br>(b) Yalnızca ortam değişkeni (hep ya da hiç). | **(a).** Seçili kurumlarla pilot yapılabilir; mevcut kısıt mekanizması ve denetim kaydı kullanılır. |
| K3 | Paketleri kim yükler | (a) **Bugün operatör** (depodaki paket dosyası + operatör konsolu); partner portalı sonra.<br>(b) Şimdiden partner portalı. | **(a).** Partner portalı ayrı bir yüz (kimlik, inceleme, sürüm akışı); ilk partner gelince ayrı aşama. Altyapı (yayıncı, sürüm, görünürlük) bugün hazır olur. |
| K4 | İçerik koruma düzeyi | (a) **API + şifreli depolama + yalnızca harness'te çözme + çıktı koruyucusu.**<br>(b) Yalnızca API düzeyi. | **(a).** (b)'de bir portal hatası, yanlış yapılandırılmış rapor ya da veritabanı okuması içeriği sızdırır. Partnerin güveni pazaryerinin temeli. |
| K5 | Kendi şablonlarımız | (a) **Aynı paket altyapısında, açık ve mühürlü iki tür.**<br>(b) Bugünkü kopyalanan şablonlar ayrı kalır. | **(a).** Tek altyapı, tek panel; iki ayrı sistem bakım yükü olur. |
| K6 | Sıra | (a) **HS adım 4'e genişleme noktaları (§6); pazaryeri ayrı aşama (MP) H20'den sonra.**<br>(b) MP şimdi. | **(a).** H20 harness çekirdeğini yeniden yazıyor. MP'yi önce yaparsak çalıştırma yolunu iki kez yazarız. Genişleme noktaları bugün girerse MP temele dokunmadan gelir. |
| K7 | Ücretlendirme / lisans | Kapsamda mı | **Hayır.** Kurulum kaydı ileride faturalamaya bağlanabilecek biçimde tutulur (`installations`), ama fiyat, ödeme ve gelir paylaşımı bu aşamada yok. |

## 8. Kapsam dışı
Partner portalı (K3), ödeme ve gelir paylaşımı (K7), paket inceleme iş akışı (partner yüklemesinin onayı — partner
portalıyla gelir), pazaryeri arama ve öneri.

## 9. Boyut
- HS adım 4'e eklenen genişleme noktaları: S.
- MP aşaması: L — modül, göçler, şifreli depolama, kurulum ve yapılandırma uçları, panel (ön yüz), şablon paket,
  çıktı koruyucusu, testler. Ayrıntılı planı H20 bitince sunulur.
