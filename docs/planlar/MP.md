# MP — Ajan pazaryeri altyapısı

**Durum: kapandı (2026-10-14, ADR-062); kapalı altyapı, açılış öncesi kontrol listesi docs/20 › MP.** Plan:
onaylandı (TL, 2026-10-14: "uygundur başla"; MK2–MK5 öneri yönünde). Yön: TL, 2026-10-13 ("uygundur";
K1–K7). Kapsam revizyonu (TL, 2026-10-14: "marketplace ilk aşamada açık olmayacak … şimdilik bir altyapı olarak
tasarlıyoruz"; değerlendirme "uygundur"): pazaryeri kapalı altyapı olarak kurulur, şablonlar ayrı kalır (K5
değişti), portal ekranları açılışa.** Genişleme noktaları HS adım 4'te kuruldu; H20 bitti (ADR-059).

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
| K5 | Kendi şablonlarımız | (a) **Aynı paket altyapısında, açık ve mühürlü iki tür.**<br>(b) Bugünkü kopyalanan şablonlar ayrı kalır. | **(a).** Tek altyapı, tek panel; iki ayrı sistem bakım yükü olur. **Revize (TL, 2026-10-14):** pazaryeri kapalı altyapı; şablonlar bu aşamada ayrı kalır, taşıma açılış öncesi (§14, §15). |
| K6 | Sıra | (a) **HS adım 4'e genişleme noktaları (§6); pazaryeri ayrı aşama (MP) H20'den sonra.**<br>(b) MP şimdi. | **(a).** H20 harness çekirdeğini yeniden yazıyor. MP'yi önce yaparsak çalıştırma yolunu iki kez yazarız. Genişleme noktaları bugün girerse MP temele dokunmadan gelir. |
| K7 | Ücretlendirme / lisans | Kapsamda mı | **Hayır.** Kurulum kaydı ileride faturalamaya bağlanabilecek biçimde tutulur (`installations`), ama fiyat, ödeme ve gelir paylaşımı bu aşamada yok. |

## 8. Kapsam dışı
Partner portalı (K3), ödeme ve gelir paylaşımı (K7), paket inceleme iş akışı (partner yüklemesinin onayı — partner
portalıyla gelir), pazaryeri arama ve öneri.

## 9. Boyut
- HS adım 4'e eklenen genişleme noktaları: S.
- MP aşaması: L — modül, göçler, şifreli depolama, kurulum ve yapılandırma uçları, panel (ön yüz), şablon paket,
  çıktı koruyucusu, testler. Ayrıntılı planı H20 bitince sunulur.


---

# Ayrıntılı plan (H20 sonrası, 2026-10-14)

## 10. Bugünden başlangıç noktası (kanıt)
- **Harness hazır:** `AgentSource` kayıt defteri (`agent_service/services/agent_sources.py`; tek kaynak
  `StudioAgentSource`, önek `assistant`), `ResolvedAgent.sealed` / `context` / `config_schema`, `ConfigSchema` +
  `ConfigField` (`text`, `number`, `boolean`, `select`, `collection`, `connection`), değerlerin kiracıdaki kayıtlarla
  doğrulanması (`agent_config.py`, `config_invalid`), Agent Protocol `context_schema`. Mühürlü ajanda adım argümanı
  ve kod çıktısı zaten gizleniyor (`tool_middleware.step_args`), skill içerikleri kaynaktan gelir.
- **Eksik:** ikinci kaynak, paket deposu, şifreli içerik, kurulum, portal ekranları, çıktı koruyucusu,
  `instructions` alan türü, mühürlü ajanın bütün dış yollarda (API, iz, değerlendirme, Agent Protocol, webhook)
  içeriksiz olduğunu denetleyen mimari test.
- **Şablonlar bugün** `catalog/*.yaml` → `assistants`'a kopyalanır (`assistants_service`); bu aşamada değişmez
  (K5 revizyonu, §14).

## 11. Adımlar
Her adım ayrı rapor + TL onayıyla commit (H20 düzeni). Pazaryeri bu aşamada **kapalı altyapı**dır: hiçbir kurumda
açılmaz (`marketplace_enabled` = 0), müşteriye ekran yoktur; uçtan uca deneme yalnızca `internal` şablon paketle
(`hisar-ornek`) API üzerinden. E2E yalnızca dokunulan senaryolar.

### Adım 1 — `marketplace` modülü ve şema (göç 0058)
- `backend/modules/marketplace/` (contract, ports, domain, services, adapters); ANAYASA §2'ye dokuzuncu modül,
  tablo sahipliği.
- **Kurumlar arası katalog** (ürün kataloğu, kiracı verisi değil): `publishers` (ad, tür: hisar | partner),
  `agent_packages` (kısa ad, yayıncı, görünürlük `public` | `private` | `internal`, tür `open` | `sealed`),
  `package_versions` (sürüm, kart: ad, açıklama, kategori, sürüm notu; `config_schema` jsonb; `sealed_content`
  şifreli; `content_digest`; yayın zamanı), `package_audience` (`private` paketin kurumları). `hisar_app` yalnızca
  SELECT (yazma `hisar_ops`, `model_prices` deseni); `hisar_ro` `sealed_content`'i göremez.
- **Kurumun tablosu** (RLS + FORCE): `installations` (kurum, paket, sabitlenen sürüm, kısa ad, yapılandırma
  değerleri jsonb, durum, kuran, zaman). Kısıtlar `marketplace_enabled` (varsayılan 0; K2) ve
  `installations_per_tenant`.

### Adım 2 — paket biçimi, mühürleme, operatörün yayımı (K3 a, MK2)
- Paket kaynağı depoda `catalog/marketplace/<paket>/`: `package.yaml` (kart, görünürlük, tür, şema, araç
  gereksinimleri), `instructions.md`, `skills/`. **Biçim şablonla aynı tanımı kullanır** (`Definition`, araç
  gereksinimleri, skill'ler, `Definition.validated`): şablonların açılışta pakete geçişi yeni kod istemez.
- **Mühürleme (asimetrik):** içerik platformun açık anahtarıyla şifrelenir (X25519 + HKDF + AES-GCM,
  `cryptography`; yeni bağımlılık yok). Gizli anahtar `MARKETPLACE_SEAL_KEY` yalnızca agent-service ve runs-worker'da;
  yayımlayan operatör aracı ve portal-api içeriği çözemez. Bağlam = paket + sürüm.
- `make package-publish p=<paket>` (ops CLI, `hisar_ops`): doğrula → mühürle → sürüm yaz; aynı içerik ikinci kez
  yayımlanmaz (`content_digest`). Operatör konsolunda yalnızca liste (görünürlük ve kurum seçimi CLI'da; konsol
  ekranı açılışa).
- Şablon paket `hisar-ornek` (`internal`, `sealed`): testler ve platform ekibi için; hiçbir kuruma görünmez.

### Adım 3 — sözleşme, servisler, kurulum API'si (bayrağın arkasında)
- `marketplace.contract`: `Catalog` (kurumun görebildiği kartlar + şema; içeriksiz), `Installations` (kur,
  yapılandır, sürüm yükselt, kaldır), `SealedPackages` (yalnızca harness bağlamasında), olaylar
  `marketplace.package_installed` / `package_removed`.
- Görünürlük kuralı tek yerde: `marketplace_enabled` kapalıysa katalog boş ve kurulum uçları 404; `internal` yalnızca
  platform (test kurumu operatörün açtığı bayrakla); `private` yalnızca listedeki kurumlar. Kurulum owner/admin;
  yapılandırma değerleri harness'in doğrulayıcısıyla (doğrulayıcı harness sözleşmesine taşınır, portal da çağırır).
- Portal-api'de kurulum uçları (`/marketplace/…`); **ekran yok** (§15). Kaldırma olayıyla harness kurulu ajanın
  bekleyen onaylarını düşürür; koşu özetleri kalır.

### Adım 4 — harness'in ikinci kaynağı (`agent:<kurulum>`, MK5) ve mühür denetimi (MK4)
- `MarketplaceAgentSource` (önek `agent`): kurulumu çözer, içeriği yalnızca bellekte açar,
  `ResolvedAgent(sealed=True, context=kurulumun değerleri, config_schema=paketinki)`. `/v1/chat/completions`,
  `/v1/runs`, Agent Protocol (asistan arama, thread koşuları) ve alt asistan çağrısı `agent:` önekini kabul eder.
- Mühürlü ajanda talimat, skill metni, araç argümanı, kod çıktısı ve (paket işaretlerse) araç adları API'ye, koşu
  izine, değerlendirme ayrıntısına, webhook'a, Langfuse'a ve loga gitmez. Kurulu ajan studio'da açılmaz,
  kopyalanmaz, dışa aktarılmaz; başka asistanın alt asistanı olabilir.
- Mimari test: müşteriye dönen şemalarda tanım alanı yok; portal-api ve ops aracı gizli anahtarı yüklemez.

- **Adım 4 kararları (TL, 2026-10-14):**
  - **D1 değerler:** talimatta yer tutucu, LangChain'in mustache işleyicisiyle (§6). Değer `{{&alan}}` (HTML kaçışı
    yok), koşullu blok `{{#alan}}…{{/alan}}`. Yayımda talimat aynı ayrıştırıcıyla denetlenir: şemada olmayan anahtar
    ya da kaçışlı `{{alan}}` yayımı durdurur. `connection` alanı paketin `mcp` adını kurumun seçtiği bağlantıya,
    `collection` alanı koleksiyona bağlar.
  - **D2 kimlik:** pazaryeri ajanı içeride hep tam kimlikle (`agent:<kısa ad>`): koşu kaydı, alt asistan zinciri,
    onay kaydı, LiteLLM etiketi. Studio asistanı bugünkü gibi öneksiz; göç yok.
  - **D3 thread durumu:** mühürlü ajanda `values` / `state` yalnızca kullanıcı iletileri ve ajanın metin cevapları;
    araç çağrıları ve araç sonuçları dışarı verilmez (checkpoint'te kalır).
  - **D4 kanallar:** `/v1/chat/completions`, `/v1/runs`, Agent Protocol, kurumun asistanının alt asistanı. Gömme,
    portal sohbeti ve kurulu ajanın değerlendirmesi açılış öncesi kontrol listesinde (§15).
  - Uygulama iki parça: **4a** kaynak + yüzeyler + değerler; **4b** gizlilik yolları (iz, thread durumu, webhook,
    araç adları), kaldırma olayı ve tüketicisi, sızıntı testleri.

### Adım 5 — talimat koruması ve kanarya (MK3, küçültülmüş)
- Harness talimatına mühürlü içerik koruması (`catalog/harness/system.md`, yalnızca mühürlü ajanda).
- Mühürlü talimata kurulum başına gizli **kanarya** işareti gömülür; cevapta görülürse cevap sabit metinle değişir,
  koşu `guard` kategorisinde (`guard_rule = sealed`), iz içeriksiz. Akışta metin, son parçada kanarya denetimi
  geçene kadar tamponlanır (yalnızca mühürlü ajanda).

### Adım 6 — kapanış
- ADR-062; ANAYASA §2 (modül, tablolar), §8 (asimetrik mühürleme), §15 / §16; docs/02, 03, 08 (yeni sır), 11, 18.
- §15'teki açılış öncesi kontrol listesi docs/20'ye ve ANAYASA §16'ya (tetikleyici: pazaryerinin ilk kurumda
  açılması) yazılır.

## 12. Test
- **Sözleşme:** `Catalog` / `Installations` sahte + Postgres (kurum ayrımı, görünürlük, `marketplace_enabled`
  kapalıyken boş / 404).
- **DB:** RLS + FORCE (`installations`), katalog tablolarında `hisar_app` yazamaz, `hisar_ro` mühürlü içeriği
  okuyamaz; mühürlü içerik yanlış anahtarla ya da başka sürüm bağlamıyla açılmaz.
- **Harness:** `agent:` kaynağıyla koşu (sohbet, `/v1/runs`, thread, alt asistan); mühürlü ajanın bütün çıkış
  yollarında içerik yok; kanarya (tek parça ve akış).
- **Mimari:** müşteriye dönen şemalarda tanım alanı yok; gizli anahtar yalnızca harness süreçlerinde.
- **Canlı / E2E:** `hisar-ornek` ile API üzerinden kur → yapılandır → sohbet → kaldır (test kurumunda bayrak
  açılarak, sonra kapatılarak); bayrak kapalıyken katalog boş. Portal E2E'si yok (ekran yok).

## 13. Riskler
- **Modelden sızdırma** sıfırlanamaz (§3.5); bu aşamada yalnızca kanarya ve talimat koruması; benzerlik denetimi ve
  ölçüm açılıştan önce (§15).
- **Akış tamponu** mühürlü ajanda ilk metni geciktirir; pazaryeri kapalıyken etkisi yalnızca şablon pakette.
- **Sürüm yükseltme:** yapılandırma şeması değişirse kurulum "yapılandırma gerekli" durumuna düşer, eski sürüm
  çalışmaya devam eder.
- **İki şablon kaynağı** (catalog kopyası + paket) açılışa kadar birlikte durur; biçim ortak tutularak geçiş
  mekanik kalır.

## 14. TL kararları (2026-10-14)

| # | Konu | Karar |
|---|---|---|
| K5 (revize) | Kendi şablonlarımız | **Bu aşamada ayrı kalır** (TL, 2026-10-14). Paket biçimi şablonla aynı tanımı kullanır; şablonların pakete taşınması açılış öncesi kontrol listesinde. |
| MK1 | Şablonların taşınması | (b) — K5 revizyonuyla aynı. |
| MK2 | Mühürleme anahtarı | **(a) asimetrik**: açık anahtarla yayımla, gizli anahtar yalnızca harness'te. |
| MK3 | Çıktı koruyucusu | **küçültülmüş (a)**: talimat koruması + kanarya şimdi; n-gram benzerliği ve sızdırma ölçümü açılıştan önce. |
| MK4 | Partner araç adları | **(a)**: paket işaretlerse koşu izinde araç adı da gizlenir. |
| MK5 | Kurulu ajanın kimliği | **(a)** `agent:<kurulum kısa adı>`. |

**Boyut:** M (6 adım). Yeni bağımlılık yok; yeni sır `MARKETPLACE_SEAL_KEY` (yalnızca agent-service / runs-worker)
+ açık anahtar (yapılandırma).

## 15. Açılış öncesi kontrol listesi (pazaryeri ilk kurumda açılmadan)
- Portal: pazaryeri ekranı, kurulu ajanın sayfası, şemadan üretilen yapılandırma paneli (F1 ile; sihirbazın panele
  geçişi dahil).
- Kendi şablonlarımızın Hisar yayıncısının `open` paketlerine taşınması (K5'in ilk hâli).
- Çıktı koruyucusunda talimata benzerlik denetimi; sızdırma ölçüm seti (`evals/`) ve eşik.
- Operatör konsolunda paket yönetimi ekranı (görünürlük, kurum seçimi).
- Partner sözleşmesi (kalan sızdırma riski), partner portalı kararı (K3 b).
- Kurulu ajan gömmede, portal sohbetinde ve değerlendirmede (adım 4 D4).


## 16. Adım kanıtları

### Adım 1 — modül ve şema
- Göç 0058: katalog (`publishers`, `agent_packages`, `package_versions`, `package_audience`) ve `installations`.
  `package_audience` kiracı sütunu taşıdığı için RLS + FORCE (kurum yalnızca kendi satırı; operatör `hisar_ops`
  politikasıyla bütün kitleyi yönetir — rol RLS'i atlamaz). `hisar_ro` mühürlü içeriği ve kurulum değerlerini görmez.

### Adım 2 — paket biçimi, mühürleme, yayım
- **Mühür** `hisar_core/sealedbox.py` (X25519 + HKDF + AES-GCM, `cryptography`; `secretbox`'ın asimetrik eşi, çekirdek
  altyapısı): açık anahtar mühürler, gizli anahtar açar; bağlam paket + sürüm.
- **Paket** `modules/marketplace/domain/package.py` (doğrulama: şablonla aynı `Definition.validated`; bağlı sistem
  gereksinimi `connection` şema alanlarıyla birebir; pakette alt asistan yok), dosya okuyucu
  `adapters/package_files.py`, yayım `services/publishing.py` (aynı içerik bir kez; değişen içerik yeni sürüm;
  private kitle bilinen kurumlar, yarım yayım yok), operatör deposu `adapters/pg_catalog_writer.py` (tek transaction).
  Kurum kısa adı → kimlik platformun dizininden (operatör bağlaması, `PgOpsDirectory`; modül sınırı).
- **Operatör:** `make marketplace-keys` (gizli anahtar yoksa üretir, açık anahtarı türetir; değer basmaz),
  `make package-publish p=<paket>`. Şablon paket `catalog/marketplace/hisar-ornek` (`internal`, mühürlü; iki şema alanı,
  paketin kendi skill'i). Canlı: ilk yayım `published`, ikincisi `unchanged`; içerik veritabanında `s1.` mührü.
- **Mimari test:** `SealedBoxOpener` / `MARKETPLACE_SEAL_KEY` yalnızca `agent_service/` ve çekirdekte.

### Adım 3 — sözleşme, servis, kurulum API'si
- **Sözleşme** `modules/marketplace/contract.py`: `PackageCard`, `Installation`, `Catalog` (list, get), `Installations`
  (installations, installation, install, configure, upgrade, remove), `Marketplace`. İçerik taşımaz.
- **Doğrulayıcı harness sözleşmesinde:** `ContextValidator` (`modules/harness/contract.py`), uygulaması
  `modules/harness/adapters/context_config.py` (`PydanticContextValidator`; eski `agent_service/services/agent_config.py`
  taşındı). Asistan dizini yalnızca JSON şema işlevini alır; portal kurulum değerlerini aynı doğrulayıcıyla denetler.
- **Servis** `services/catalog.py` (görünürlük tek yerde; kapalıyken `[]` / 404, görünmeyen paket de 404; kısa ad,
  `installations_per_tenant`, değerler kurulu sürümün şemasıyla; geçersiz değerle yükseltme kurulumu eski sürümde
  bırakır), depo `adapters/pg_marketplace.py` (`sealed_content` hiç seçilmez; kitle RLS'le kurumun kendi satırı).
- **Uçlar** `portal_api/api/marketplace.py` (owner/admin; `assistant_id` = `agent:<kısa ad>`), Traefik
  `/api/marketplace/`, docs/03 bölümü ve hata kodları; ekran yok (§15).
- **Testler:** servis (`tests/marketplace/test_catalog.py`), HTTP (`tests/portal_api/api/test_marketplace_api.py`),
  gerçek SQL (`tests/db/test_marketplace_schema.py`: kitle kuruma göre, `installation_exists`, kurum ayrımı).
- **Canlı (`deneme-1884ab`):** Traefik üzerinden oturumsuz 401. Bayrak DB'de 0 → katalog `[]`. Bayrak yalnızca deneme
  betiğinde açık, geçici kitle satırıyla: `hisar-ornek` v1 görünür (`ton`, `imza`); geçersiz `ton` → `config_invalid`;
  kurulum `active`; aynı kısa ad → `installation_exists`; yükseltme v1'de kalır; kaldırma. Kitle satırı silindi.
- **Kayan:** `package_installed` / `package_removed` olayları adım 4'e. `JobEvents` abonesi olmayan olayı yayımlamaz,
  tüketici (kurulu ajanın bekleyen onaylarını düşüren harness) adım 4'teki kaynakla doğar. `SealedPackages` da
  yalnızca harness bağlamasında olduğundan adım 4'te.
- **Bulgu (kapandı, TL kararı a):** `marketplace_enabled` operatör aracıyla açılamıyordu; iki kat kuralı 0 → 1'i
  reddediyordu. Bayraklar artık `hisar_core/limits/catalog.FLAGS`: yalnızca 0 / 1, iki kat kuralı dışı (docs/11).
  Canlı: `deneme-1884ab`'de 2 reddedildi, 0 → 1 açıldı, `limit-reset` ile 0'a döndü.

### Adım 4a — kurulu ajan: kaynak, yüzeyler, değerler
- **Sözleşme:** `marketplace.contract.InstalledAgent` / `InstalledAgents` (harness'in yüzü; adım 3'teki
  `SealedPackages`), servis `InstalledAgentDirectory` (pazaryeri kapalı kurumda kurulu ajan yok), depo `_AGENTS`
  sorgusu (mühürlü içeriği yalnızca bu yol seçer).
- **Kaynak** `agent_service/services/agent_sources.py` `MarketplaceAgentSource` (`agent:`): içerik bellekte açılır;
  değerler talimata (`langchain_core.utils.mustache`, D1), `connection` alanı → kurumun bağlantısı (seçilmemişse
  yok), `collection` alanı → koleksiyon; paketin skill'leri + seçili platform skill'leri sabit kopya. Sürüm eki,
  taslak, test yok; `needs_config` → `installation_needs_config` (409); açılamayan içerik → `internal_error`,
  log içeriksiz. Açılışta bir kez kurulur (`build_marketplace_source`), anahtar yoksa kaynak yok.
- **Yüzeyler:** `/v1/chat/completions`, `/v1/runs`, Agent Protocol (`graph_id: "agent"`), alt asistan
  (`delegates[].assistant: "agent:<kurulum>"`). İçeride tam kimlik (D2): yanıttaki `model`, koşu kaydı, LiteLLM
  etiketi, onay kaydı. Önizleme, değerlendirme ve gömme kapalı (D4).
- **Yayım denetimi genişledi:** talimattaki yer tutucular (ham `{{&alan}}`, şemadaki anahtar) ve paketin skill'leri
  harness'in ayrıştırıcısıyla (`skill_from_md`). Canlıda yakalanan hata: `hisar-ornek` v2'nin skill'inde `name`
  yoktu; çalışma anında ayrıştırılamadı. Yayım artık bunu durduruyor; şablon paket v3.
- **Compose:** `MARKETPLACE_SEAL_KEY` yalnızca agent-service ve runs-worker (mimari test compose'u da okur).
- **Canlı (`deneme-1884ab`):** bayrak `make limit-set` ile açıldı; geçici kitle; `ornek` kurulumu (ton `samimi`,
  imza `Hisar Deneme`).
  - v2 → kontrollü `internal_error` + `marketplace.unseal_failed` logu.
  - Yükseltme v3 `active`; `/v1/chat/completions` → `model: agent:ornek`, cevap sonunda kurumun imzası.
  - `/v1/runs` `completed`; Agent Protocol thread koşusu (`human`, `ai`); koşu kaydı `assistant_slug = agent:ornek`.
  - `agent:ornek@v2` ve `agent:yok` → `assistant_not_found`.
  - Temizlik: kurulum, kitle, bayrak (`limit-reset`), değerlendirme kurulumu ve anahtar silindi.

### Adım 4b — mühürlü ajanın gizliliği ve kaldırma olayı
- **Adımlar tek yoldan:** `ToolRun.add_step` (araç katmanları, alt asistan, `arac_ara`, ön arama) →
  `run_trail.seal_step`. Mühürlüde argüman, bağlı sistem iletisi ve kod çıktısı yok (kodun dili kalır); skill adımı
  `skill`; paket işaretlerse (`hide_tools`, MK4) bağlı sistem adımı `mcp`. Aynı adım akışa, yanıta, `/v1/runs`
  çıktısına, koşu izine ve kurtarma payına gider. Alt asistan olarak çağrılan mühürlü ajanın adımları kendi
  çalıştırmasında ayıklanır; iç iletileri kökün thread durumuna girmez (iç içe grafik, kendi ad alanı).
- **Thread durumu (D3):** mühürlü koşunun checkpoint meta verisinde `hisar_sealed` (LangGraph `config.metadata`,
  `hisar_run` / `hisar_thread` emsali). İşaret thread'de kalır. `state_out` işaretli checkpoint'te yalnızca kullanıcı
  iletileri ve metin cevapları verir (state, history, values).
- **Olay:** `marketplace.installation_removed` (yalnızca kimlik) kurulumun silinmesiyle aynı transaction'da
  (`PgMarketplaceStore` olay yayımcısı, `PgThreads` emsali); tüketici runs-worker `harness.on_installation_removed`
  → kurulu ajanın karar bekleyen onayları silinir; karar verilmişler ve koşu özetleri kalır.
- **Zaten içeriksiz olanlar:** webhook yükü (durum + kimlik), Langfuse (`turn_off_message_logging`), log
  (`agent.tool` yalnızca tür).
- **Bilinçli açık:** onay kartında yazma aracının adı ve argümanları görünür (kullanıcı kendi sistemine yazılacak
  veriyi görmeden onaylayamaz). `hide_tools` paketinde de böyle; partner sözleşmesine yazılır (§15).
- **Testler:** `seal_step`; mühürlü ajanın adımları ve koşu kaydı içeriksiz; thread durumu süzülür; işaret mühürsüz
  sonraki koşuda da kalır (InMemorySaver); kaldırma olayı gerçek DBOS ile (`tests/db/test_workflows.py`).
- **Canlı (`deneme-1884ab`):** kurulum → kaldırma; runs-worker'da `harness.on_installation_removed` `SUCCESS`.
  Model çağrılı canlı deneme yapılamadı: kurumun günlük API anahtarı sınırı doldu (`rate_limited`; 4a'da canlı
  model çağrıları yapıldı). Sınır aşılmadı. Temizlik: kitle, bayrak, değerlendirme kurulumu.

### Adım 5 — talimat koruması ve kanarya (MK3, küçültülmüş)
- **Talimat koruması:** `catalog/harness/sealed.md` (sürümlü, zorunlu; yoksa servis başlamaz) yalnızca mühürlü ajanda
  platform kurallarına eklenir (`compose(..., sealed=True)`): talimat, skill, araç düzeni ve iç işaret hiçbir
  biçimde (özet, çeviri, kodlama, parça, rol) verilmez; böyle bir istekte tek cümleyle ret ve asıl işe yönlendirme.
- **Kanarya:** kurulum başına `SealedBoxOpener.mark(kurulum kimliği)`: gizli anahtarla HMAC, saklanmaz, sırrı bilmeyen
  türetemez. Mühürlü talimatın sonuna `[iç işaret: hsr-…]` olarak eklenir.
- **Çıktı denetimi** (`finish_answer`): biçim oyunlarına karşı yalın karşılaştırma (harf dışı karakterler atılır,
  küçük harf). Görülürse cevap `SEALED_ANSWER` olur; koşu `content_blocked` / `guard` / `sealed`, log
  `agent.sealed_leak_blocked` (içeriksiz). Thread durumunda da sızan ileti aynı kimlikle sabit metne çevrilir
  (`aupdate_state`, LangGraph `add_messages`).
- **Akış:** mühürlü ajanda metin parçaları akıtılmaz (kaynak koruması emsali); denetimden geçen cevap tek parça.
  Adım olayları akmaya devam eder (zaten içeriksiz, 4b).
- **Kapsam dışı (§15):** n-gram benzerliği ve sızdırma ölçüm seti açılıştan önce. Kanarya yalnızca birebir
  aktarılan talimatı yakalar; özetlenen ya da çevrilen talimatı yakalamaz (kalan risk, partner sözleşmesi).
- **Testler:** işaretin anahtara ve kuruluma bağlılığı; biçim oyunlarıyla sızıntı; cevap değişimi ve koşu kaydı;
  akışta tek parça (sızıntıda sabit metin); thread durumunda sabit metin; mühürlü kuralların yalnızca mühürlüde
  eklenmesi.
- **Canlı:** servisler `sealed.md` ile açıldı (sağlıklı). Model çağrılı canlı deneme yapılmadı: deneme kurumunun günlük
  API anahtarı sınırı 4b'de doldu.

### Adım 6 — kapanış
- ADR-062 (`docs/adr/README.md`). ANAYASA §8 (asimetrik mühür satırı), §15.26 (kapalı altyapı), §16 (pazaryeri
  açılışı satırı); §2 modül satırı adım 1'de. docs/02 (kitle, kaldırma olayı, tam kimlik, `hisar_sealed`), docs/03
  (adım 3–5), docs/08 (mühür anahtarı, `harness-events`), docs/11 ve docs/18 (adım 1–2, bayrak kuralı).
- Açılış öncesi kontrol listesi (§15) docs/20 › MP'ye taşındı; tetikleyici ANAYASA §16.
