# DIS: dış imajların ve Asterisk'in güncellenmesi

Sürüm 1, 2026-12-31. TL onayı: "Uygundur" (2026-12-31; üç soruda öneriler geçerli). Dört aşama; her aşama ayrı PR.

## Sorun

1. Giriş sunucusu Keycloak'ta kritik açıklar var ve giriş sayfaları internete açık. En acili bu (security).
2. Gecelik taramanın "Dış imajlar" işi 40 kritik, 1073 yüksek bulguyla sürekli kırmızı. Bu yüzden yeni kritik bulgu fark edilmedi.
3. 19 imajın yükseltmesi 18 Aralık'tan beri PR 77'de hazır bekliyor. Yalnız LiteLLM değil; Traefik, Postgres, Redis, kasa, nesne deposu, k3s ve izleme araçları da orada. Bekleyen adım sunucu sayımı ve ona bağlı onaylar.
4. Telefon santralinin imajı (Asterisk) gecelik taramada yok; yerelde 4 bulgusu ölçüldü.

## Çözüm

1. **DIS-1, Keycloak 26.7.5 → 26.8.3.** Tek başına, hemen; TAR'ı ve PR 77'yi beklemez.
2. **DIS-2, PR 77 ve tazeleme.** PR 77 birleşir; ardından 6 imaj, iki haftası yeni dolan yamaya geçer. Kritik bulgular gecelik işte ayrı görünür.
3. **DIS-3, Langfuse 4.99.0 ve ClickHouse 26.8.** Veri göçü var; ayrı bakım penceresi.
4. **DIS-4, Asterisk ve taban imajlar.** Asterisk gecelik taramaya girer.

## Kabul ölçütü

- **DIS-1:** giriş, kayıt, davet, SSO, grup eşleme, rol değişikliği ve oturum kapatma çalışır. Davet edilen kişi bugünkü gibi tek e-postayla başlar. İmajda kritik bulgu 0.
- **DIS-2:** "kritik" işi yeşil; yeni bir kritik bulgu onu tek başına kırmızı yapar. Servisler sağlıklı; kasa, yedek, alarm ve sandbox denetimleri geçer.
- **DIS-3:** eski izler duruyor, yeni model çağrısının izi düşüyor, iki imajda kritik bulgu 0.
- **DIS-4:** Asterisk imajında istisnasız 0 yüksek / kritik; bir gelen arama uçtan uca çalışır.

**Riskli alan:** kimlik ve yetki (DIS-1), veri göçü (DIS-1, DIS-3), kasa ve sandbox (DIS-2). Security her aşamada veto hakkıyla bakar. Dış API sözleşmesi değişmez.
**Senin işin:** onaylar, sunucu sayımı, sunucuda `update.sh`, bir telefon denemesi.

## TL'ye üç soru

1. **PR 77 nasıl açılsın?**
   - **Öneri:** sunucu sayımını (`im-sayim.sh`) DIS-1'den hemen sonra koş. PR'ın yerel denemeleri ve teslim kapısı bitmiş durumda. 8 Ocak'a kadar sonuç çıkmazsa LiteLLM dışındaki 18 imajı ayrı PR'a alırız.
   - Alternatif: 18 imajı şimdi ayırmak. Beklemez, ama yapılmış işin bir bölümü yeniden denenir ve denetlenir.
2. **Yeni kritik bulgu nasıl görünsün?**
   - **Öneri:** aynı gecelik iş ikiye bölünür: "kritik" ve "yüksek". Yeni sürümü henüz olmayan kritikler, security görüşüyle en çok 45 günlük istisnaya yazılır; böylece "kritik" işi yeşil başlar. "Yüksek" bir süre kırmızı kalabilir.
   - Alternatif: tek iş kalsın, listeye elle bakılsın. Bu kez kaçıran düzen budur.
3. **Sunucuda kaç güncelleme olsun?**
   - **Öneri:** üç. Önce yalnız Keycloak; sonra TAR, DIS-2 ve DIS-4; en son Langfuse. Bir sorun çıkarsa nedeni ve geri dönüşü belli olur.
   - Alternatif: Keycloak ayrı, gerisi tek seferde. Bir pencere azalır, ama Langfuse'un geri dönüşü ötekilerle karışır.

## Ölçüm (2026-12-31)

Trivy 0.75.0, amd64, kayıt defterinden, gecelik ölçütler. "Şimdi" gecelik koşunun Trivy toplamları (istisna dosyası uygulanmış), "sonra" istisnasız. İstisna bazı eski bulguları gizlediği için Redis gibi satırlar artmış görünebilir. K = kritik, Y = yüksek (paket sayısı). Yıldızlı satırları security taradı, ben ham çıktıdan saydım.

| İmaj | Şimdi | Hedef (yayın) | K / Y şimdi | K / Y sonra |
|---|---|---|---|---|
| **DIS-1** Keycloak * | 26.7.5 | 26.8.3 (12-15) | 5 / 31 | 0 / 11 |
| **DIS-2, PR 77'nin üstüne** Traefik | 3.7.13 | 3.7.22 (12-16); PR 77'de 3.7.20 | 0 / 31 | 0 / 4 |
| k3s | 1.35.5 | 1.35.12 (12-16); PR 77'de .11 | 5 / 152 | **1** / 20 |
| OpenBao | 2.7.1 | 2.7.4 (12-17); PR 77'de 2.7.3 | 0 / 30 | 0 / 3 |
| Grafana * | 13.2.3 | 13.2.8 (12-08); PR 77'de 13.2.7 | 1 / 202 | 0 / 99 |
| redis_exporter | 1.93.0 | 1.100.0 (12-13); PR 77'de 1.99.0 | 0 / 10 | 0 / 0 |
| Alloy | 1.20.1 | 1.22.1 (12-09); PR 77'de 1.22.0 | 0 / 21 | 0 / 10 |
| **DIS-2, PR 77'deki hâliyle** pgvector (PG 16) * | 0.8.6 | 0.8.7 | 13 / 74 | **1** / 51 |
| LiteLLM * | 1.103.4 | 1.103.11 | 5 / 60 | 0 / 31 |
| RustFS * · rc | 1.0.1 · 0.1.36 | 1.0.7 · 0.1.38 | 1 / 18 · 0 / 18 | 0 / 13 · 0 / 13 |
| nginx-unprivileged * | 1.31.6 | 1.31.7 (en yeni) | 1 / 35 | **1** / 32 |
| node-exporter * | 1.10.2 | 1.13.1 | 1 / 50 | 0 / 6 |
| Redis · squid | 7.4.9 · eski özet | 7.4.12 · yeni özet | 0 / 10 · 0 / 8 | 0 / 13 · 0 / 4 |
| Prometheus · Alertmanager | 3.15.0 · 0.34.1 | 3.15.1 · 0.34.2 | 0 / 26 · 0 / 26 | 0 / 16 · 0 / 14 |
| Loki · postgres-exporter · Mailpit | 3.7.8 · 0.20.1 · 1.31.3 | 3.7.11 · 0.21.1 · 1.31.6 | 0 / 14 · 0 / 25 · 0 / 29 | 0 / 5 · 0 / 6 · 0 / 24 |
| **DIS-3** Langfuse web * · işçi * | 4.46.0 | 4.99.0 (12-15) | 4 / 56 · 3 / 59 | 0 / 23 · 0 / 24 |
| ClickHouse | 26.4.5 | 26.8.68.13 LTS (12-17) | 0 / 18 | 0 / 0 |
| **DIS-4** Python tabanı | 3.12.15 | 3.12.16 (özet 12-23; 2027-01-06'da uygun) | 0 / 14 | 0 / 0 |
| dcgm-exporter | 4.5.2-4.8.1 | 4.8.0-4.10.0-distroless (11-30) | 1 / 56 | 0 / 22 |
| Asterisk (arm64, elle) | görüntü 11-25 | görüntü 12-16 | 0 / 8 | derlemede ölçülür |

**Kapanmayan kritikler (üçü de en yeni uygun sürümde):**
- pgvector: `gosu` içindeki Go (CVE-2025-68121).
- k3s: `containerd-shim` içindeki grpc (CVE-2026-33186).
- nginx: `brotli-libs` (CVE-2026-111497).

PR 77'de üçünün de 2027-01-31'e dek istisnası var. 1.35.12, k3s'in öteki iki kritiğini (pion/dtls) kapatır.

**Kapanmayan yüksekler:** çoğu ortak kaynaklı. Go'nun 8 Aralık düzeltmesi (CVE-2026-97044, 97048, 97049, 97053) 13–15 imajda, OpenSSL (CVE-2026-107494, 124709) 12 imajda, busybox 10 imajda sürüyor; üreticilerin yeniden derlemesi gerekiyor. "Hepsini güncelle" tamamlanınca da "yüksek" işi istisnasız yeşil olmaz.

### Keycloak denemesi (yalıtılmış; 26.7.5'te kurulan veritabanı 26.8.3 ile açıldı)

| Konu | Sonuç |
|---|---|
| Veritabanı göçü, `hisar` ve `hisar-ops` realm'lerinin boş kurulumda içe aktarımı, giriş temasının yüklenmesi | Geçti |
| **Portalın Keycloak yönetim çağrıları** | **Kırılıyor: 401.** 26.8.2'den beri belirteç `kc-admin-api` kapsamını taşımalı. `hisar-provisioner` (master) ve her kurumdaki `hisar-realm-admin` buna girer: davet, rol, grup, SSO ayarı, yeni kurum. Kapsam varsayılan atanınca ikisi de 200 |
| **Davet e-postası** | **Değişiyor.** 26.8'de yalnız parola belirlemek adresi doğrulamıyor, kişiye ikinci doğrulama e-postası gidiyor. Eylem listesi `VERIFY_EMAIL` + `UPDATE_PASSWORD` olunca iki sürümde de tek e-posta yetiyor |
| Geri dönüş: eski imaj, göçmüş veritabanı | Açılıyor ama kullanıcı oluşturma çalışmıyor. **Yalnız imajı geri almak yetmez** |
| Geri dönüş: eski imaj, göç öncesi yedek | Çalışıyor |

Sürüm notlarından bizi ilgilendirenler: StartTLS açıksa zorunlu; SAML onayında `bearer` ve tek kullanım denetimi; eşleyici yazmak `manage-realm` ister; SSO eşleyicisi yönetim rolü veremez (bizimkiler portal rolü); giriş sayfasındaki sağlayıcı düğmeleri yeniden tasarlandı.

**Ölçülmeyen:** Keycloak üretim kipi (`start`), gerçek SSO girişi ve grup eşleme, portal kodunun 26.8.3 ile tam koşusu; Langfuse ve ClickHouse göçünün kendisi; dcgm-exporter'ın GPU sürücüsüyle uyumu; Asterisk'in yeni görüntüyle derlenmesi. İlgili adımda ölçülür.

## Hazır çözüm notu

| İhtiyaç | Bakılan | Karar |
|---|---|---|
| Yönetim çağrılarının 401'i | Denetimi kapatan sunucu ayarı (`audience-check-enabled=false`); yerleşik `kc-admin-api` kapsamı | Yerleşik kapsam. Kapatmak yamadır, Keycloak da önermiyor |
| Davet | Realm'de e-posta doğrulamayı kapatmak; hesabı baştan doğrulanmış açmak; Keycloak'ın `VERIFY_EMAIL` eylemi | Yerleşik eylem; ötekiler güvenliği gevşetir |
| Keycloak sürümü | 26.8.3; 26.8.4 (12-21, özet 12-23) | 26.8.3 beklemeden kurulabilir. 26.8.4 başka açıklar da kapatıyor; 2027-01-06'dan sonra DIS-2'ye girer |
| Kritik ayrımı | Yeni betik; Trivy çıktısını ayrıştırmak; iş matrisi | GitHub Actions iş matrisi, Trivy'nin önem süzgeci; yeni kod yok |
| ClickHouse | 26.4'te kalmak; 26.12; 26.8 LTS | 26.8 LTS. 26.4'ün son yaması 6 Ağustos |

Modele giden metin yok.

## Etki haritası

| Değişen | Tüketici | Adım |
|---|---|---|
| Keycloak yönetim belirteci | `ensure-provisioner.sh`, `tenant-realm.json`, `keycloak_realms.py` eşitlemesi, `update.sh` sırası (`kc-provisioner` bugün güncellemede koşmuyor) | 1.1, 1.2 |
| Davet eylemleri | `keycloak_realm_users.send_setup_email`; çağıranlar `users.py`, `provisioning.py`, `realm_members.py` | 1.1 |
| Keycloak sürüm metni | docs/08:128; `keycloak_realms.py`, `sso_groups.py` yorumları (26.8.3 kaynağında yeniden doğrulanır) | 1.1, 1.2 |
| İmaj özetleri | `compose.yml`, `compose.gpu.yml`, `.env.gpu.example`, `openbao/verify.compose.yml`, `trivyignore.yaml`, `test_images_pinned.py` | 2.x, 3.1, 4.x |
| ClickHouse sürümü | ANAYASA §8 Gözlem satırı, ADR-005 eki | 3.1, 3.2 |
| Python tabanı | arka uç, voice-agent, watermark ve sandbox Dockerfile'ları, `mcp-demo`; kendi imaj etiketleri ve tüketicileri | 4.2 |
| `hisar-asterisk` etiketi | `compose.yml`, `test_images_pinned.py`, `test_asterisk.py`, docs/08:216 | 4.1 |

## Adımlar

| No | İş | Sahip |
|---|---|---|
| 1.1 | `VERIFY_EMAIL` eylemi; kurum realm'inde `kc-admin-api` kapsamı: şablonda ve var olan realm'lerin eşitlemesinde. Birim testleri | platform-engineer |
| 1.2 | Keycloak imajı; `ensure-provisioner.sh` kapsamı atar; `update.sh`'ta Keycloak açılınca önce `kc-provisioner`, sonra eşitleme; bakım işareti; docs/08. Ara önlem satırı (`JAVA_OPTS_APPEND`) girdiyse kalkar | devops |
| 1.3 | Yerelde 26.7.5 verisiyle yükseltme, `start` kipi, `tests/live` kimlik takımı (davet, kayıt, giriş, SSO grup kuralları, rol / grup, oturum, operatör konsolu), SAML ve OIDC SSO denemesi, giriş sayfası görüntüsü, `make kc-sync-realms` iki kez (ikincisi değişiklik yazmaz) | platform-engineer, devops |
| 2.1 | PR 77: sayım, security vetosu, TL birleştirme kararı; TAR ile `trivyignore.yaml` çakışması çözülür (TAR'ın sildiği satırlar geri gelmez) | yönetici, devops |
| 2.2 | Tablodaki 6 tazeleme; kapanan istisnalar silinir. k3s ve OpenBao için sandbox denetimleri ve `bao-restore-verify` | devops |
| 2.3 | "Dış imajlar" işi `CRITICAL` ve `HIGH` olarak iki satırlı matris, biri ötekini durdurmaz; docs/08 | devops |
| 3.1 | Önce Langfuse, sağlıklıysa ClickHouse; yerelde 4.46 / 26.4 verisinin kopyasında. Eski iz okunur, yeni iz düşer, ölçüm betikleri okur, GTI belirteç gizlemesi sürer | devops; agent-engineer danışılan |
| 3.2 | Anayasa ve ADR metni (Ek) | yönetici |
| 4.1 | Asterisk: `APT_SNAPSHOT` 20261216, `hisar-asterisk:2`, gecelik işe ve `scan.sh`'ye eklenir. Asterisk 22.12.0 kalır (22 hattının son kararlı sürümü) | devops; voice-engineer danışılan |
| 4.2 | Python 3.12.16; portal imajında Node ve nginx tabanı; değişen kendi imaj etiketleri | devops |
| 4.3 | dcgm-exporter: önce sunucudaki sürücü sürümü okunur; uymuyorsa eski sürüm kalır ve TL'ye yazılır | devops, TL |

Her adım hedefli test; PR sonunda tek tam koşu. E2E yok. DIS-2, 3 ve 4 TAR'dan sonra birleşir. PR 77'nin istisnaları 2027-01-31'de düşer; DIS-2 o tarihten önce bitmeli.

## Geçiş ve geri dönüş

- **DIS-1:** `update.sh` önce yedek alır, Keycloak açılışta veritabanını göçürür. Göç ile kapsam atanması arasında girişler çalışır, kurum yönetimi (davet, rol, grup) kısa süre hata verir. Geri dönüş: eski imaj ve `keycloak` veritabanının yedeği birlikte; arada yapılan kullanıcı değişiklikleri kaybolur. Sunucuda bak: giriş, bir davet, varsa SSO, `make kc-sync-realms` temiz.
- **DIS-2:** imaj özeti geri alınır; veri biçimi değişen imaj için (LiteLLM, k3s, kasa) yedek kullanılır. Postgres'in ana sürümü aynı (16.15 → 16.16), dışa / içe aktarma yok; sekiz GIN dizini PR 77'deki yolla sonradan yeniden kurulur. Traefik 3.7.17+ eski TLS yöntemlerini bıraktığı için sitelerin WAF üzerinden açıldığına bakılır.
- **DIS-3:** ClickHouse bugün yedeklenmiyor. Langfuse ve ClickHouse durdurulup veri hacminin kopyası alınır, Postgres yedeği tazelenir. Göç geri çalışmaz; geri dönüş bu kopya ve eski imajlarla. O sırada model çağrıları sürer, izler eksik kalabilir.
- **DIS-4:** eski etiket. Telefon imajı değişirken aramalar kesilir.

## Kapsam dışı

- vLLM model imajları (onlarca GB, taranmıyor; yükseltme model ölçümü ister).
- Grafana 13.4, Traefik 3.8, RustFS 1.1, Prometheus 3.17 gibi yeni hatlar. Kendi hattında düzeltme sürüyor; hat değişimi ayrı karar.
- Keycloak ara önlemi (TL'ye ayrıca soruldu).

## Ek: anayasa ve ADR metinleri (harfiyen, TL onayıyla)

**ANAYASA §8, Gözlem satırı:** "ClickHouse 26.4 ve ayrı Redis" yerine "ClickHouse (LTS hattı, sürüm imaj özetinde) ve ayrı Redis". Satırın kalanı değişmez.

**ADR-005 eki:** "Langfuse 4.99.0, ClickHouse 26.8 LTS (DIS, 2027-01). ClickHouse LTS hattında kalır; hat değişimi veri hacminin kopyasıyla yapılır, çünkü düzenli yedeği yoktur ve göç geri alınamaz."

**ADR-092 eki:** "Keycloak 26.8 yönetim API'si belirteçte `kc-admin-api` kapsamını ister (DIS, 2027-01). `hisar-provisioner` ve her kurum realm'indeki `hisar-realm-admin` bu kapsamı varsayılan taşır; eşitleme eksikse ekler. Denetim kapatılmaz. Kurulum e-postası `VERIFY_EMAIL` ve `UPDATE_PASSWORD` eylemlerini birlikte taşır."

**ADR-079 eki:** "Dış imaj taraması iki iştir: kritik ve yüksek (DIS, 2027-01). Kritik işi yeşil tutulur: düzeltmesi iki haftalık sürümde olmayan kritik, security danışmasıyla ve en çok 45 günlük istisnayla girer."
