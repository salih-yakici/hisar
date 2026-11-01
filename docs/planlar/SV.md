# Plan: SV — Şov demoları (BT karar vericisi kitlesi)

**Durum: onaylandı (TL, 2026-10-29: "onaylıyorum başla").** TL (2026-10-28): "uçan kaçan şov yapan 3 tane babalar gibi demo asistanı";
(2026-10-29) katılımcı listesi + "gelenler genelde IT karar vericisi bu gözle tekrar değerlendir … provayı gerçek
sunucuda yapacağız" → "evet planı yaz".

## Bağlam
Katılımcılar ~60 firma; unvanların çoğu BT müdürü, sistem / ağ / güvenlik yöneticisi, altyapı müdürü; kanal
firmalarından (Dell, Arena, Komtera, TR7, SkyHigh…) satış ve ön satış. Bu kitleyi "iş raporu yazan asistan" değil,
**kendi günlük işinin elinden alınması** ve **kontrolün kendisinde kalması** ikna eder. Mesaj: model, veri ve ajan
BulutPark'ın veri merkezinde; veri binadan çıkmaz.

Mevcut `docs/demo/senaryo.md` (2026-10-22) bulut sistemleriyle (Zapier, Stripe, Atlassian) genel gösterim; bu plan onu
değiştirmez, BT kitlesine ayrı bir akış ekler.

## Yaklaşım: ürün kodu yok
Gösterimler bugünkü yeteneklerle kurulur: web tarayıcısı (TA, IE), kod çalıştırma, RAG, MCP (Jira) onaylı
yazma, zamanlanmış ve webhook tetikli görevler, otonomi kademeleri, görev belleği, alt asistan, koruma kuralları
(KVKK, IP dahil), SSO, denetim kaydı. Eklenenler yalnızca **katalog şablonu, skill, sentetik veri ve belge**.

Kurulum **portalın gerçek akışıyla** (TB kararı: tohum betiği yok; kayıt, onay, izolasyon da gösterilmiş olur). Elle
kurulum ~20 dk; tek komutluk `make demo-setup` bu planda **yok** (aşağıda soru 2).

## Senaryolar

**Revizyon (TL, 2026-10-29):** "Bir tane çok sağlam IT case olmalı, agentic seviyede ve bu case AIOps veya event ile
yapılamayacak bir şey olmalı." → Ana gösterim tek senaryo; yönetişim turu güven kısmı olarak kısalır; yardım masası
çıkar (olay → sınıflama → bilet, AIOps / ITSM otomasyonunun alanı).

### Ana gösterim: "Bizi gerçekten etkiliyor mu?" — zafiyetten değişiklik talebine
**Neden AIOps / olay korelasyonu yapamaz:** ortada olay, alarm, metrik yok. Kaynak doğal dilde yazılmış bir üretici
bülteni; karar için bültenin anlamı (hangi özellik, hangi koşul, geçici çözüm ne), cihazların **yapılandırması**
(sürüm değil: zafiyetli özellik açık mı, internete açık mı), kurumun yazılı kuralları (yama politikası, bakım penceresi,
acil değişiklik) ve iş etkisi (hangi şube, kaç uzak kullanıcı) birlikte okunur; sonunda insanın okuyacağı belgeler
yazılır ve onaylı eylem yapılır. Tarayıcılar "sürüm eşleşti" der; AIOps olaydan bilete gider; ajan "eşleşen 9 cihazdan
yalnızca 3'ü gerçekten açık, nedeni şu, bu gece şunu yapalım, işte talep" der.

**Veri binadan çıkmaz:** güvenlik duvarı yapılandırmaları ağın haritasıdır; hiçbir BT müdürü bunu genel bir sohbet
botuna yüklemez. Gösterimin en güçlü cümlesi bu.

**Akış (~8 dk, canlı sohbet; aynısı gece görevi olarak da kurulu):**
1. Soru: "Fortinet'in SSL-VPN bülteni (ör. CVE-2024-21762) bizi etkiliyor mu, ne yapmalıyız?"
2. Ajan planını ekranda yazar (planlama: yapılacaklar listesi, adım adım işaretlenir).
3. **Tarayıcı:** üretici bülteni (etkilenen sürümler, zafiyetli özellik, geçici çözüm, düzeltilmiş sürüm) + CISA KEV
   (istismar ediliyor mu).
4. **Bilgi tabanı:** envanter, yama politikası ("KEV + internete açık + kritik → acil değişiklik, 72 saat"), bakım
   pencereleri, şube ↔ cihaz ↔ iş servisi eşlemesi.
5. **Kod çalıştırma:** 14 cihazın yapılandırma yedeğini tarar (sürüm, `config vpn ssl settings`, WAN arayüzü, geçici
   çözüm uygulanmış mı) → "9 cihaz etkilenen sürümde; 3'ünde SSL-VPN açık ve WAN'da; 6'sında kapalı" tablosu + grafik.
6. **Karar ve gerekçe:** geçici çözüm (SSL-VPN kapatma) Ankara şubesinde 120 uzak kullanıcıyı keser → orada bu gece
   bakım penceresinde sürüm yükseltme, iki şubede hemen geçici çözüm.
7. **Belgeler:** acil değişiklik talebi (gerekçe, etki, uygulama adımları, test, geri dönüş), cihaz başına CLI taslağı
   (çalıştırılmaz), kullanıcı duyurusu, yönetici özeti PDF.
8. **Onaylı eylem:** Jira'da değişiklik kaydı + cihaz başına alt görev → onay kartı (düzenle / onayla).
9. **Serbest soru:** salondan "ya İzmir?" → aynı bağlamda cevap. Kapanış: aynı ajan her gece görev olarak çalışır,
   görev belleğiyle yalnızca yeni bültenleri raporlar.

Kararlılık için demo bilinen, KEV'de olan gerçek bir bültenle yapılır (provada bülten sayfasının tarayıcıyla açıldığı ve
içeriğin doğru okunduğu denetlenir; açılmazsa B yolu bülten metni bilgi tabanında).

### Güven kısmı: yönetişim turu (~4 dk)
Çalışan sohbete TCKN, IBAN, telefon, IP içeren liste yapıştırır → modele maskeli gider. Sonra yönetici paneli: Entra
ID SSO, roller, denetim kaydı (içerik loglanmadan), İnternet erişimi (ajanın hangi siteye çıkabildiği), kod
çalıştırmanın yalıtımı, yazan her işlemin onayı. Mesaj: "ajan güçlü ama tasması sizde."

Kanal firmalarına ek anlatım: çok kiracılık, kurum başına yalıtım, yönetilen hizmet (sunum, demo değil).

## Adımlar (adım başı commit)
1. **Şablonlar ve skill'ler.**
   - `catalog/zafiyet-etki-analizi.yaml`: `browser`, `code_exec`, `planning`, `task_memory`; araçlar `search_documents`,
     `get_document`; talimat: kaynak listesi, eşleme kuralı, rapor biçimi, Jira yazımı onaylı; sayfa içeriği güvenilmez
     veri (talimat saldırısı notu).
   - `catalog/skills/zafiyet-etki-analizi/`: kaynakların okunuşu, CVE ↔ ürün / sürüm eşleme, önceliklendirme (KEV'de mi, CVSS,
     internete açık mı), tablo ve PDF biçimi (`pdf-rapor` skill'ini kullanır).
   - `catalog/skills/degisiklik-talebi/`: acil / olağan değişiklik talebi biçimi (gerekçe, etki, adımlar, test, geri
     dönüş, iletişim), cihaz başına CLI taslağı kuralı ("çalıştırılmaz, uygulayan mühendis doğrular").
   - Doğrulama: `uv run pytest -q tests/modules/studio` (yükleyici kuralları), skill yükleme testi.
2. **Sentetik veri paketi** `docs/demo/veri/bt/` (katalog klasörü değil; yükleyici `catalog/*.yaml` okur). Hayali
   kurum "Anadolu Örnek A.Ş."; gerçek firma, kişi, adres yok.
   - `envanter.csv` (~60 varlık: 14 FortiGate, ESXi / vCenter, Windows Server, Exchange; sürüm, konum, internete açık
     mı, sahip ekip). Gece görevi için de yeterince geniş.
   - `yama-politikasi.md`, `bilgi-guvenligi-politikasi.md`.
   - `yapilandirma/`: 14 FortiGate yapılandırma yedeği (sürüm, SSL-VPN açık / kapalı, WAN arayüzü, bazılarında geçici
     çözüm uygulanmış); sürüm ve özellik dağılımı akıştaki sonucu (9 / 3 / 6) verecek biçimde.
   - `degisiklik-politikasi.md` (acil değişiklik, bakım pencereleri), `subeler.csv` (şube, cihaz, uzak kullanıcı sayısı,
     iş servisi).
   - `bultenler/`: B yolu için bülten metni.
   - `kvkk-ornek-musteri-listesi.txt`: algoritmaya uyan ama uydurma TCKN, IBAN, telefon, IP.
3. **Sunucu provası (TL ile, ürün kodu yok; bulgular belgeye).** Demo kurumu (geçici, prova sonunda bırakılır ya da
   silinir — TL kararı); alan adı izin listesi (fortiguard.com, www.fortiguard.com, www.cisa.gov, nvd.nist.gov), her
   kaynağın tarayıcıyla açıldığı tek tek denenir; açılmayan kaynak için B yolu: CISA KEV JSON / NVD API'si kod
   çalıştırmayla (`code_network`, aynı izin listesi) ya da bilgi tabanındaki bülten metni. Demo Jira projesi (değişiklik
   kaydı + alt görev; TL'nin demo Atlassian hesabı, kişisel hesap değil). Ana gösterim ve güven kısmı baştan sona üç
   kez; süre ve her koşuda sonucun aynı çıkması (9 / 3 / 6) ölçülür.
4. **Belge** `docs/demo/sov-bt.md`: önkoşul ve kurulum (bağlantı, koleksiyon, şablon, görev, kademe kuralı), dakika
   dakika akış (ana gösterim ~8 dk + güven kısmı ~4 dk), her adımda "bozulursa" satırı (önceden çalıştırılmış görev geçmişi,
   hazır PDF), provada çıkan takılmalar. `docs/demo/senaryo.md`'ye bağlantı.

## Doğrulama
pytest (studio yükleyici, skill), ruff gerekmez (Python yok); asıl doğrulama 3. adımdaki sunucu provası. E2E yok.

## Riskler
- **Kaynak siteler:** JavaScript ağır ya da bot korumalı olabilir → B yolu (JSON akışları) provada hazır.
- **Model:** 27B tek koşuda uzun zinciri (tarayıcı → bilgi tabanı → kod → belgeler → Jira) kaçırabilir → talimat ve
  skill provada ayarlanır; sonuç kod çalıştırmayla hesaplanır (model saymaz); yedek: provadaki koşunun hazır sonucu.
- **IP maskeleme:** KVKK paketi IP'yi maskeler; yapılandırmadaki adresler modele maskeli gidebilir (karar sürüm ve
  özelliğe bakar, IP'ye değil). Provada bakılır; güven kısmında gösterim malzemesi.
- **Taranmış PDF / OCR doğrulanmadı** → demo belgeleri metin.
- **Gerçek bülten:** demo bilinen bir bültenle (sayfa değişmez); gece görevi güncel bültenlerle, eşleşme olmazsa
  "bugün etkilenen yok" da doğru sonuçtur.

## Sorular (TL)
1. Etkinlik tarihi ve biçimi (stand / sahne / ikisi), sunum süresi?
2. Kurulumu tek komuta indirelim mi (`make demo-setup`: `eval-setup` desenine benzer, koleksiyon + asistanlar +
   görevler)? Önerim: hayır, gerçek akış hem güvenilir hem kendisi bir gösterim; yalnızca birden çok kopya kurulacaksa.
3. Demo için ayrı Atlassian (Jira) hesabı hazır mı, ya da açılacak mı?
4. Entra ID SSO gösterimi için demo tenant'ı var mı (yoksa SSO ekranını sihirbaz üzerinden gösteririz)?

## Uygulama notları
- **Adım 1:** şablon ve skill adı `zafiyet-etki-analizi` (kule değil, işin adı). Yapılandırma yedekleri sohbete **ek**
  olarak girer (tek `.txt`, içinde 14 yedek; kod çalıştırma açık asistanda ham dosya `girdi/`'ye düşer) — bilgi
  tabanı belgeleri sandbox'a girmez, ek gerçekçi de ("yedekler ekte"). Sayıyı model değil skill'deki standart kitaplıklı
  betik (`scripts/fortios_ozet.py`: sürüm, SSL-VPN, dinlediği arayüz, wan rolü, web modu; `--etkilenen` aralıklarıyla
  sınıflama) verir; betik genel, demoya özgü değil (testi `tests/modules/studio/test_skill_fortios_ozet.py`). Gece
  görevinde ek yok: görev bülteni envanterle karşılaştırır, "yapılandırmayla doğrulanmadı" der.
- **Adım 2:** bilgi tabanı CSV almadığı için envanter ve şube listesi markdown tablo (`envanter.md` 52 varlık,
  `subeler.md`). Hikâye "yeni bülten" değil **"iki yıl önceki KEV açığı bizde hâlâ açık mı?"** (bülten 2024, değişiklik
  kayıtları 2024): gerçek ihlallerin çoğu eski KEV açıklarından, ve İzmir'deki 2024 "web modu kapatıldı" önlemi bültene
  göre geçerli değil — ajanın yakalaması beklenen tuzak (`degisiklik-kayitlari.md`). Ek: `degisiklik-kayitlari.md`,
  `bultenler/` (kendi özetimiz, üreticinin metni değil). Beklenen sonuç `README.md`'de; veriyle tutarlılığı test eder.

## Karar (TL, 2026-11-01)
Demo day'e 4 gün kala denetim, olay ve kayıt çözme senaryoları değerlendirildi; ana gösterim bu zafiyet senaryosu kalır. Ölçüm yok,
sunucu provası başlar. ManageEngine ServiceDesk Plus Cloud (Zoho MCP) yalnızca isteğe bağlı: 14 güvenlik duvarının envanteri. Deneme
tutmazsa envanter bilgi tabanında kalır; yedekler sohbet eki, buluta konmaz. Beklenen sonuç 9 / 3 / 6 değişmez.
