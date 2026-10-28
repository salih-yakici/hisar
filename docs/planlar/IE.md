# Plan: IE — İnternet erişimi: tek bölüm, toplu ekleme, kurumun seçtiği açık kip

**Durum: onaylandı (TL, 2026-10-28: "onaylıyorum başla").** TL (2026-10-28): "evet 2 ve 1 için plan yaz. 3 için ise insiyatifi müşteriye bırak.
burada müşterinin verisi de tüm internete çıkmıyor aslında, müşteri kendi karar versin."

## Bugün
- Liste Koruma sayfasında "Kod çalıştırmada internet erişimi" başlığıyla; web tarayıcısı (TA) aynı listeyi kullanıyor
  ama başlık bunu söylemiyor.
- Alan adları tek tek ekleniyor; joker `*.firma.com.tr` var ama ekranda anlatılmıyor. Sınır `sandbox_domains_per_tenant`
  50.
- Liste oturum belirtecinin içinde (ADR-053: vekil durum tutmaz). Belirteç `Proxy-Authorization` başlığında; vekilin
  başlık sınırı `HEAD_MAX` 8 KiB, yani liste kabaca 150 alan adıyla sınırlı. Sınırı yükseltmek için bu da büyümeli.

## Adımlar (adım başı commit)
1. **Tek bölüm ve anlatım (yalnızca ön yüz).** Başlık "İnternet erişimi", alt metin "Kod çalıştırma ve web tarayıcısı
   yalnızca bu alan adlarına HTTPS ile çıkar". Joker örneği ve "kendisini kapsamaz" notu ekranda. Sihirbazdaki kod
   çalıştırma ve tarayıcı kartlarının metni ve bağlantısı bu bölüme. Çeviri, vitest, tarayıcıda ekran görüntüsü.
2. **Toplu ekleme.** `POST /tenants/me/sandbox-domains/bulk {domains: [...], note?}` → `{added: [...], skipped:
   [{domain, reason: invalid | exists | duplicate}]}`; tek işlemde, sınır toplamda denetlenir (aşarsa hiçbiri eklenmez,
   `sandbox_domain_limit_reached`), her eklenen alan bugünkü gibi denetime yazılır. Ön yüz: "Toplu ekle" penceresi, satır
   ya da virgülle yapıştırma ya da `.txt` / `.csv` dosyası (tarayıcıda okunur, sunucuya dosya gitmez), sonuçta eklenen
   ve atlananlar nedeniyle. docs/03, OpenAPI + tipler, testler.
3. **Sınır.** `HEAD_MAX` 8 KiB → 32 KiB (bağlantı başına bellek; vekilin eşzamanlı bağlantı sınırı aynı).
   `sandbox_domains_per_tenant` 50 → 200 (limits.toml, docs/11). Alan adı sayısının yanında belirteç boyutu da
   denetlenir: liste eklemeden sonra belirteci 24 KiB'ı aşacaksa ekleme reddedilir (aynı hata, açıklamalı). Test: sınır
   dolu, en uzun adlarla imzalanan belirteç vekilden geçer. Yeni kısıt anahtarı yok; değer değişiyor (yine de bütün
   uygulama servisleri yeniden kurulur).
4. **Açık kip (kurumun seçimi, ADR-081, ADR-053 eki).**
   - Kurum ayarı: `allowlist` (varsayılan, bugünkü davranış) ya da `open` (HTTPS ile bütün genel internet). Yalnızca
     owner / admin; değişiklik denetime yazılır (`sandbox.internet_mode_changed`, kim, ne zaman, eski → yeni).
   - Açık kipte liste engel listesine döner: aynı tablo, `kind` sütunu (`allow` | `block`). Kip değişince öteki
     türdeki kayıtlar silinmez, yalnızca etkisiz kalır.
   - Belirteç: açık kipte `d: ["*"]` ve `x: [engellenenler]`. `host_allowed` önce engel listesine, sonra `*`'a bakar.
   - Değişmeyenler: yalnızca HTTPS (CONNECT 443); iç ve özel adreslere çözülen adlar her kipte reddedilir;
     asistanda "internete çıkabilir" / "Web tarayıcısı" ayrıca açılmalı; tarayıcının yazan işlemleri onaylı; her
     bağlantının alan adı bugünkü gibi `egress.allowed` / `egress.denied` loguna yazılır.
   - Göç: `sandbox_internet_policy` tablosu (sandbox modülü, kiracı süzgeci + RLS; ANAYASA §2 tablo listesine)
     ve `sandbox_domains.kind`. API: `GET/PUT /tenants/me/sandbox-internet {mode}`. docs/02, docs/03.
   - Ön yüz: bölümün üstünde iki seçenek (İzin listesi / Bütün internet). Açık kipe geçişte onay penceresi şunu
     açıkça yazar: ajan izinsiz bir siteyi okuyabilir, okuma onaysızdır, bu yüzden adres çubuğuyla veri bir siteye
     taşınabilir; yazan işlemler yine onaylı; iç ağa her kipte çıkış yok. Karar kurumun.
5. **Belge.** ADR-081; docs/07 (açık kipte talimat saldırısı notu), docs/08 (vekil, başlık sınırı), docs/10, docs/11,
   docs/18 değişmez.

## Bilinçli sınırlar
Asistan başına ayrı liste yok (kurumun tek listesi). Açık kipte de düz HTTP yok. Engel listesi için hazır kategori
(sosyal medya vb.) yok.

## Doğrulama
Birim: toplu ekleme (geçersiz / var olan / yinelenen, sınır), belirteç boyutu, `host_allowed` iki kipte, engel önce,
iç adres açık kipte de reddedilir. Yerel k3s: `make sandbox-browser-check` iki kipte (açık kipte izinsiz alan açılır,
engellenen reddedilir, özel adres reddedilir). ruff, tam pytest, tsc -b, eslint, prettier, vitest, ekran görüntüleri
(masaüstü + mobil). E2E yalnızca TL isterse.

## Sunucu (TL çalıştırır)
`guncelle.sh` (göç 0074, vekil yeniden kurulur).

## Uygulama notları
- Adım 3: bütçe ölçümü `egress.header_size` (gerçek imzalı belirteçle), vekilde `HEAD_MAX` 32 KiB.
- Adım 4: belirtece ayrı engel alanı yerine aynı desen listesi (`*`, `!alan`): harness → sandbox-service → vekil zinciri
  değişmedi. Tekillik ve sınır tür başına (aynı ad iki listede olabilir). Yeni yol Traefik izin listesine eklendi
  (`infra/traefik/dynamic.yml`). Tablo adı planda `sandbox_internet_policy`, uygulamada `tenant_sandbox_internet`
  (öteki sandbox tablosuyla aynı ad deseni).
- Adım 1'in ekran görüntüsü adım 2'yle birlikte alındı.
