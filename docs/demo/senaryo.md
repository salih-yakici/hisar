# Demo senaryosu — gerçek bulut sistemleriyle (DS, 2026-10-22)

Amaç: müşteriye Hisar'ın kendi sistemlerine bağlanıp **gerçek veriyle** çalışan asistanlarını ve otonom
görevlerini göstermek. Dört gösterim: **e-posta özeti, iş/görev özeti, IT yardım masası, finans**.

BT karar vericilerine tek, derin gösterim (zafiyet etki analizi): `docs/demo/sov-bt.md`.

## 0. Önkoşul (bir kez)

- Sunucu güncel: `cd ~/hisar/infra && bash host/update.sh` (logolu katalog, şablonlar, skill'ler).
- Demo kurumu (ör. Acme Corp Salih) owner hesabıyla açık; `agent_max_turns` varsayılan 64 (özel değer yok).
- Kod çalıştırma açık (`SANDBOX_ENABLED=true`, gVisor doğrulandı) — finans ve iş raporu PDF'i için.
- Operatör konsolu açık (bulut bağlantılar operatör onayı ister): `/ops/mcp`.

## 1. Araçlar (Araçlar › Araç ekle › Hazır sistem)

Bulut kartlarda "Veri dışarı çıkar" uyarısı ve onay kutusu çıkar; bu, gösterimin parçasıdır ("hangi verinin nereye
gittiği her zaman görünür"). Kayıttan sonra operatör konsolunda onayla.

| Gösterim | Kart | Nasıl bağlanır | Senin hazırlaman gereken |
|---|---|---|---|
| E-posta | **Zapier** (en hızlı) | Kurum kipi, Zapier MCP API anahtarı | zapier.com/mcp'de sunucu oluştur; Gmail ya da Outlook için "Find Email", "Create Draft" eylemlerini ekle; anahtarı kopyala |
| E-posta (alternatif) | **Gmail** + **Google Takvim** | "Kişisel hesap" kipi, elle OAuth istemcisi | Google Workspace Developer Preview üyeliği; Cloud projesinde Gmail/Calendar MCP API'leri; web uygulaması OAuth istemcisi, dönüş adresi `https://hisarportal.bulutpark.cloud/api/mcp/oauth/callback` |
| İş özeti + IT | **Atlassian Cloud** | Kurum kipi, e-posta + API anahtarı; bağlam "Site: firma.atlassian.net · Varsayılan proje: …" | Atlassian'da "Atlassian MCP 2" kapsamlı API anahtarı; yönetici API anahtarı erişimini açar. Jira Service Management projesi (IT talepleri) |
| İş özeti (alternatif) | **Linear** / **Asana** | "Kişisel hesap"; Linear kendiliğinden, Asana elle istemci | Asana'da OAuth uygulaması (dönüş adresi yukarıdaki) |
| Finans | **Stripe** | Kurum kipi, kısıtlı anahtar `rk_...` (yalnızca okuma) | Stripe test kipinde birkaç müşteri, fatura, ödeme (vadesi geçmiş biri dahil) |
| Finans (CRM) | **HubSpot** | "Kişisel hesap", elle istemci | HubSpot geliştirici hesabında kullanıcı düzeyi MCP uygulaması |

"Kişisel hesap" kartlarında: bağlantıyı yönetici kurar, sonra listede **Hesabımı bağla** ile her kullanıcı kendi
hesabıyla giriş yapar; araçlar o anda okunur. Araç seçiminde okuma araçlarını aç, yazma araçlarını (taslak oluştur,
yorum ekle) **onaylı yazma** olarak aç.

## 2. Asistanlar (Asistanlar › Katalog)

Her şablonu **Özelleştir** ile aç; Yetenekler › Araçlar kartında ilgili sistemi aç, yayınla.

| Şablon | Bağlantı | Ek |
|---|---|---|
| E-posta asistanı | Zapier ya da Gmail (+Takvim) | — |
| İş takip özeti | Atlassian Cloud (Jira) | kod çalıştırma açık (Excel/PDF) |
| IT yardım masası | Atlassian Cloud (JSM) | IT bilgi tabanı koleksiyonu (VPN, şifre sıfırlama, cihaz kurulumu kılavuzları) |
| Finans analisti | Stripe (+HubSpot) | kod çalıştırma açık; teklif Excel'leri sohbette eklenir |

## 3. Otonom görevler (Görevler › Görev ekle)

| Görev | Asistan | Zamanlama / tetik | Kademe | Talimat (özet) |
|---|---|---|---|---|
| Sabah e-posta özeti | E-posta asistanı | Hafta içi 08:30 | 0 (salt okunur) | "Dünden bu yana gelen e-postaları özetle; acil ve yanıt bekleyenleri başa al." |
| Haftalık iş raporu | İş takip özeti | Pazartesi 09:00 | 0 | "Geçen hafta kapanan, geciken ve bu hafta bitecek işleri özetle; Excel ekle." |
| IT talep triyajı | IT yardım masası | Olayla: **Gizli adres** (Jira otomasyonu "talep oluşturuldu" → webhook) | 2 (yorum onaylı) | "Gelen talebi sınıfla, öncelik ver, çözüm öner, kullanıcıya yanıt taslağını yorum olarak ekle." |
| Haftalık finans raporu | Finans analisti | Cuma 17:00 | 0 | "Haftanın tahsilatlarını ve vadesi geçen faturaları grafikli PDF olarak hazırla." |

Demodan önce her görevi bir kez **Şimdi çalıştır** ile dene; sonuçlar görev geçmişinde kalır, demoda hazır gösterilir.
Görev sonucu e-postayla gitmez; portalda görünür (sahibe bildirim e-postası yalnızca bağlantı içerir).

## 4. Akış (20–25 dk)

1. **Karşılama sayfası** (2 dk): "Yapay zekâ, kendi sınırlarınızın içinde"; katman sarmalı, Bulutpark temeli.
2. **Araçlar** (3 dk): Hazır sistemler sekmesi — logolu kartlar; kurum içi / bulut ayrımı, veri dışarı çıkar uyarısı,
   operatör onayı. "Kendi sisteminizi de bağlarsınız; REST API'yi de MCP'ye çeviririz."
3. **E-posta** (4 dk): sohbette "Bugün neler var?" → özet; "Şuna kısa yanıt taslağı yaz" → **onay kartı** (düzenle /
   onayla / not düş). Ardından Görevler'de sabah görevinin geçmişi.
4. **İş özeti** (4 dk): "Bu hafta geciken işler kimde?" → tablo; "Excel olarak ver" → indirilebilir dosya.
5. **IT yardım masası** (4 dk): Jira'da yeni talep aç (ör. "VPN'e bağlanamıyorum") → görev tetiklenir → Görevler'de
   onay bekleyen yorum; onayla → Jira'da yorum görünür. Bilgi tabanından kaynak numaralı çözüm.
6. **Finans** (5 dk): Stripe'tan vadesi geçen faturalar; teklif Excel'lerini ekle → "60 aylık toplam maliyete göre
   kıyasla, grafikli PDF hazırla" → PDF (Türkçe karakterler doğru).
7. **Güven** (2 dk): Koruma kuralları (KVKK maskeleme), denetim kaydı, Grafana Genel durum panosu.

## 5. Olası takılmalar ve geri dönüş

| Belirti | Neden | Yapılacak |
|---|---|---|
| Kart "Başvuru alındı" kalıyor | Operatör onayı bekliyor | `/ops/mcp`'den onayla |
| OAuth girişinden sonra hata | Dönüş adresi istemcide yok | Sağlayıcının OAuth uygulamasına `…/api/mcp/oauth/callback` ekle |
| "Kimlik doğrulama: none, bearer…" hatası | OAuth kartı kurum kipinde denendi | Formda **Kişisel hesap** kipini seç |
| Asistan "aracım yok" diyor | Bağlantı asistanda seçili değil ya da araçlar açılmadı | Yetenekler › Araçlar kartında sistemi aç; Araçlar sayfasında bağlantının okuma araçlarını aç (İşlemleri düzenle) |
| Yarıda "araç hakkım tükendi" | Kurumda eski özel `agent_max_turns` değeri | `make limit-reset … k=agent_max_turns` |
| PDF'te bozuk Türkçe harf | Eski sürüm | Sunucu güncel mi (`git log -1`) |
| Bulut sistemine erişim yok (ağ) | — | Demoyu yerelde aynı adımlarla yap; sonuçları önceden çalıştırılmış görev geçmişinden göster |
