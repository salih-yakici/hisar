# CAK — Kod çalıştırma kalabalıkta da hızlı; sohbet hiç kilitlenmez

**Durum: sürüm 3.1 (2026-12-29; sürüm 3'e `public-api-engineer` koşulları işlendi, kabul ve sayılar aynı). Sürüm 3'ü TL onayladı ("Uygun"; soru 1: ikisi de, soru 2: en çok 24 saat, 36 açık alan); 3.1'in üç ekini de onayladı ("Uygundur": akışı kapalı asistanda canlı bağlantı ve sıra yazısı, komut payı en çok 100 sn, kaydı en çok 60 sn bekleme). Tasarım kapısı bekliyor. Sürüm 2'yi TL onayladı ("onaylıyorum"); tasarım kapısı YENİDEN dedi, `security` veto koymadı (koşullu).**

## Sayfa 1 — TL için

**İstek (aynen, 2026-12-29):** "30 kişi kod çalıştırma açtı ise 30 tane sandbox mu açıyorsun ?" · "sandbox'u da iyi bir çözüm bul biz böyle çok zorlanırız"
**Onayladığın tasarım aynen duruyor:** alan tek kullanımlık ve hazır bekler, dosyalar kendi depomuzda, kalabalıkta sıra.

### Sürüm 2'den farkı
| Konu | Sürüm 2 | Sürüm 3 |
|---|---|---|
| Açık alan sınırı dolarsa | Hemen hata | O da bekler; toplam bekleme en çok 2 dakika |
| Servis çökerse | Açık kalan alanlar 15 dakika yer tutardı | En geç 90 saniyede düşer |
| Açık alan sayısı | Kurumda 30 | Kurumda 36: 30 kişi + alt asistan ve tarayıcı payı |
| "Sıradasın" yazısı | Asistan bir şey yazdıysa görünmezdi | Cevabın altında görünür (küçük ekran değişikliği, soru 1) |
| Kişi kurumdan çıkarılınca | "Dosyaları da silinir" dedik, o yolla hemen silinemiyor | En çok 24 saatte silinir (soru 2) |
| Eski dosyalar açılamazsa | Yazılmamıştı | Koşu boş alanla sürer, eski kayıt korunur, o koşunun yeni dosyaları saklanmaz |
| Alan hiç açılmıyorsa | "Sınır dolu" gibi yanlış ileti, kayıt yok | Doğru ileti, nedeni kayıtta; bozuk açılış sırayı tıkamaz |

### Sorular
1. **Ekran (maket: `.claude/worktrees/_maketler/kod-sirasi.html`).** Cevabın altında "Kod çalıştırma sırasındasın (3. sıra). Sıran gelince kendiliğinden başlar." yazsın mı? Ek olarak, sıra gelince aynı yerde çalışan adım da ("Kod çalıştırılıyor…") görünsün mü? **Öneri:** ikisine de evet. İkincisi bütün araçlarda geçerli olur; istenmezse yalnız birincisi yapılır.
2. **Çıkarılan kişinin sohbet dosyaları.** **Öneri:** en çok 24 saat içinde silinsin; o sürede portaldan erişilemez, kod daha az. Alternatif: hemen silinsin (güvenlik ajanının önerisi); dosya adına kişi eklenir, depo yetkisi biraz genişler. İki durumda da yedeklerde yedek süresi kadar kalır (varsayılan 7 yedek).

### Kabul
1. 30 kişi aynı anda kod çalıştırınca sıraya girer, "sıradasın" yazısını görür ve sonuç alır. Yalnız beklemesi 2 dakikayı aşan "biraz sonra tekrar dene" iletisi alır.
2. Koşu nasıl biterse bitsin sonraki mesaj kod çalıştırabilir; servis çöktüyse, sınır doluyken bile en geç 2 dakikada.
3. Sohbetin önceki dosyaları sonraki mesajda yerindedir (sıkıştırılmış 25 MB'a kadar). Sohbet silinince dosyaları da silinir.
4. Hiçbir kurum bütün yerleri tutamaz; başka kurumun dosyasına erişilemez.

**Riskler**
- **Sunucudaki kilidin nedeni kanıtlanmadı.** Bu iş kilidi kaldırır; alan açılışının kendisi bozuksa ayrı düzeltme gerekir. Sunucudan bekleniyor: kilit betiğinin çıktısı, `SANDBOX_K8S_MEM_LIMIT`, boş bellek.
- **Model sınırı:** 30 kişi ağır iş yaparsa dakikada yaklaşık 5,4 milyon token eder, kurum sınırı 2 milyon. Bu iş onu değiştirmez; dolarsa cevaplar yavaşlar ya da hata verir.
- Süreler yerelde ve oynak ölçüldü (10'lu sırada son kişi 21–42 sn); sunucuda yük denemesi geçmeden bitmiş sayılmaz.

**Riskli alan:** güvenlik, veri, dış API (tek yeni alan). **Kapsam dışı:** internete çıkan kodun hızlandırılması; güncelleme günü eski sohbet alanlarının taşınması.
**Adımlar:** sınırlar ve depo yetkisi (platform-engineer, devops) → ekran (frontend-engineer) → sıra ve dosya saklama, sonra diskli yolun silinmesi (agent-engineer) → silme (platform-engineer) → küme ve yük denetimi (devops).

## Teknik ek

### Bugün (ölçüldü, main 0cf66305; IKK sandbox'a dokunmadı)
- **Kilit:** `AgentSandboxSessions._workspace` adı konuşmadan türeyen claim'i `Running` görünce reddeder.
- **Sınırlar:** `agent_concurrency` 10 (60 sn bekler); `sandbox_concurrency` 4, dolunca beklemeden `sandbox_busy`. Araç süresi 30 sn, açılış ve komut bunun içinde.
- **Açılış hatası:** `k8s_cluster.py` `claim` 60 sn'de hazır olmayan alanı "sınır dolu" diye döner, günlük yazmaz.
- **Depo:** yetkili önekte olmayan nesne `NoSuchKey` → `None`, yetkisiz önekte `AccessDenied` → `StorageError` (yerel RustFS'te denendi). Üç durum (var / yok / okunamadı) `hisar_core` değişmeden ayrılıyor.
- **Ekran:** `live-answer.tsx` sırayı ve adımı yalnız metin yokken gösterir.
- **Yerel küme** (10 CPU, k3s + runc; geçici oturum):

| Aynı anda iş / hazır alan | Açılış ortanca | Üç komut ortanca | Bitiş ortanca | Son iş |
|---|---|---|---|---|
| 30 / 1 | 31 · 9 · 5 sn | 29 · 28 · 11 sn | 60 · 49 · 20 sn | 74 · 51 · 22 sn |
| 10 / 1 | 5,5 · 3,5 · 3,1 sn | 6,7 · 3,6 · 2,8 sn | 25 · 16 · 14 sn | 42 · 24 · 21 sn |
| 10 / 4 | 1,5 · 0,8 · 1,4 sn | 4,8 · 7,0 · 13 sn | 18 · 25 · 46 sn | 26 · 39 · 67 sn |
| 8 / 4 | 2,2 · 0,6 · 1,5 sn | 7,0 · 7,7 · 8,1 sn | 27 · 32 · 32 sn | 45 · 52 · 50 sn |
| 6 / 1 (tek deneme) | 2,9 sn | 3,9 sn | 21 sn | 46 sn |
| 10 / 10 (tek deneme) | 0,3 sn | 4,8 sn | 12 sn | 18 sn |

  Hücreler üç denemenin sırasıyla değerleri; makinenin yük ortalaması 28–36 idi (10 CPU), deneme sırası etkisi ayrılamadı. Okuma: 10'lu sırada komutlar her denemede 30'luya göre en az 4 kat hızlı; hazır alanı 4'e çıkarmak açılışı kısaltıyor, **toplam süreyi kısalttığı görülmedi**. 30 / 1'in ilk denemesinde küme belleği tepe 3,0 GB (boşta 1,4), işlemci tam dolu; pod tepe 73–93 MB. Önerilen 8 + 1 düzeni ölçülmedi.
- **Arşiv** (geçici alan, uid 10001, sıkışmayan veri):

| Boyut | Paketle | İndir | Yükle | Aç |
|---|---|---|---|---|
| 1 MB | 0,1 | 0,1 | 0,1 | 0,1 sn |
| 10 MB | 0,8 | 0,2 | 0,3 | 0,2 sn |
| 24 MB | 1,6 | 0,3 | 0,7 | 0,7 sn |
| 100 MB | 5,2 | 413 | — | — |

  `sandbox-service` tek dosya sınırı 25 MB. Eski uygulamada (9ae0d6da) da öyleydi: 100 MB'lık sınır hiç çalışmamış.
- **Bulgu:** eşzamanlı denemelerde iki kez istemci `ReadError` aldı (deneme betiğim teklif dosyalarını yükleyemediği için sayılmayan partilerde); aynı partilerin birinde bir açılış da hata aldı, metni kaydedilmedi. `ReadError` için olası neden boşta kalan bağlantının sunucuca kapatılması; doğrulanmadı. Adım 4'te nedeni aranır.
- **Hazır alan bedeli:** kod çalıştırmış her kurumun havuzu süresiz açık kalır (yerelde 20 kurum, 20 pod); pod başına 12–36 MB.

### Neden diske geçilmişti
M1 (ADR-065) kendi kaydet / geri yükle kodunu bırakmak istedi; yalnız tek açılış ölçüldü. Dönüşün bedeli: koşu başına yukarıdaki arşiv süresi, bir kova öneki, silme ve süpürme satırları.

### Hazır çözüm notu
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Hızlı açılış | agent-sandbox `SandboxWarmPool` | Var olan havuz (diskli şablonumuzun havuzu boştu) |
| Dosyayı taşımak | kalıcı disk + kira; kurumca ortak disk; nesne deposu | Nesne deposu: `S3Bucket`, kova, süpürme hazır |
| Arşiv | GNU tar (imajda 1.35) | Alanın içinde paketlenir ve açılır; servisler açmaz |
| Sıra | bekleyen pod; Kueue (yığında yok); `Gate` + `GateLease` | `Gate`: ilk gelen ilk girer, çökünce 60 sn'de düşer |
| Sahipsiz alan | SDK claim süresi + var olan `SandboxCluster.renew` | Kısa ömür + yaşam sinyali (§5); yeni mekanizma yok |
| Aktarım | SDK `files.read_to(max_bytes)`, akışla `files.write` | Pakette var |

### Kararlar: alan ve sıra
| Konu | Karar |
|---|---|
| Alan | Rastgele adlı, tek kullanımlık, havuzdan; havuza dönmez. `w-` adı, askı, sürdürme, disk şablonu, alan sayısı kısıtı silinir |
| Çalışma sırası | Yer yalnız açılış ve komut sürerken tutulur; model düşünürken, onayda ve kaydederken tutulmaz. Önce kurum, sonra platform kapısı; bırakma ters sırada. Platformu beklerken kurum yeri tazelenir; iptal, hata ya da süre dolmasında ikisi de bırakılır |
| Adalet | Kurumun etkin payı `min(kurum değeri, platform toplamı − 1)`, en az 1. Kurumun açık alan sınırı platform tavanının yarısını aşamaz |
| Açık alan dolu | Çağrı çalışma yerini bırakır (yoksa açık alanların komutları yer bulamaz), kısa aralıkla yeniden sıraya girip dener. Bu durumda geliş sırası kesin değildir. Platform tavanı dolunca da aynı |
| Bekleme | `sandbox_queue_wait_s` 120, bir çağrının **bütün** beklemelerinin toplamı. Dolarsa bugünkü `sandbox_busy` iletisi harfiyen. Redis yoksa sırasız çalışılmaz, var olan hata döner |
| Ömür | Kod oturumunun ömrü 90 sn; koşu yaşadıkça 15 sn'de bir yenilenir (`HEARTBEAT_S`). Tavan koşunun en uzun süresi. Tarayıcı oturumu bugünkü gibi (`sandbox_session_ttl_s`) |
| Araç süresi | Kod araçlarında bekleme + açılış + komut (120 + 60 + 60 sn; komut payı en çok 100; `timeout_for`, sunum aracı emsali). `max_run_s`'e **bir** kod çağrısının farkı eklenir, turla çarpılmaz: 2.700 → 2.910 sn (çarpılsaydı 16.000'i aşardı). Bu tavanı aşan koşunun alanı düşer |
| Bozuk açılış | Üst süre 60 sn; açılış çalışma yerini en çok 15 sn tutar, sonra yer bırakılır, komut için yeniden sıraya girilir. Hazır olmama ve claim hatası var olan "Kod çalıştırma ortamına ulaşılamadı" iletisiyle döner, alan bırakılır. Aynı koşuda ikinci başarısız açılıştan sonra yenisi denenmez |
| Kapanış | Açılış koşuda tek uçuş; durdurulsa da sonucu beklenir. Kaydet + kapat iptalden bağımsız tamamlanır; cevap onu en çok 60 sn bekler, sonra gider ve iş arkada sürer (o anda gelen mesaj önceki kaydı görebilir; birleştirme kuralı kaybı önler). Kapatma hatası yutulmaz |
| Kapı anahtarı | Koşu kapısından ayrı ad alanı; platform anahtarı kurum kimliğiyle çakışamaz. Kira tavanı açılış + komut payı. Kod sırası kendi hatası ve ölçümüyle, `agent_busy` ve asistan sırası ölçümüne karışmaz |
| Boşta kapatma | Yapılmaz: boş alan 12–36 MB, kazancı karmaşıklığına değmez |
| Ağlı oturum | Kapsam dışı, havuzsuz. Vekil belirteci 16. dakikada biter: alan yaşar, ağı kesilir (bilinen sınır) |

**Sıra yalnız adil paylaşımdır, güvenlik sınırı değil:** komuttan sonra arka planda süren süreç yer tutmaz. Kesin sınır pod kaynakları, açık alan sayısı ve `ResourceQuota`'dır. Platform tavanı iki servis kopyasında kısa süre bir iki alan aşılabilir.

### Kararlar: dosyalar
| Konu | Karar |
|---|---|
| Yer | `sandbox/workspaces/<kurum>/<konuşma>.tgz`, tek işlevde `UUID`'lerden kurulur; `FileStore` kimlik alır, hazır anahtar almaz. Yalnız portal sohbeti, kök koşu |
| Kaydetme | Koşu bitince ya da onayda durunca, çıktı tesliminden sonra. Önce depo yeniden okunur: açılıştakiyle içerik özeti aynıysa yazılır; farklıysa eski dosyaların üstüne yazmadan birleştirilip yazılır (aynı adda son bitiren kazanır); **açılışta varken şimdi yoksa** sohbet silinmiştir, yazılmaz |
| Eski kayıt açılamadı | Okunamayan, bozuk ya da alana sığmayan arşivde tek kural: alan atılıp temizi açılır, koşu boş sürer, **bu koşu kaydetmez**. Eski kayıt korunur; gerçekten bozuksa saklama süresi sonunda silinir ve sohbet yeniden kaydetmeye başlar. Kaydederken okunamazsa da yazılmaz |
| Boyut | `sandbox_workspace_mb` sıkıştırılmış, 100 → 25; `BOUNDS` üst sınırı 25, kayıtlı eski değer okurken kısılır. Aşan alan yazılmaz, eski kayıt kalır; kişiye bildirilmez, günlükte görünür (bilinen sınır) |
| Saklama | `sandbox_workspace_ttl_min` `BOUNDS` 60–1.440, okurken de kısılır: "en çok 24 saat" sözü kurum ayarıyla bozulmaz. Süre son yazımdan sayılır |
| Arşiv güvenliği | Arşivi kullanıcı kodu üretir, güvenilmez. Mutlak yollu `tar`, sabit argv, kabuksuz, `TAR_OPTIONS`'suz, `-P`'siz, sahiplik uygulanmaz. `input/`, `skills/`, `.hisar/` paketlerken **ve** açarken dışlanır; platform dosyaları sonra yazılır. Geçici ad rastgele, ayrı kısa süre sınırı. Alan kökünün kendisi arşive girmez (ölçümde kök yüzünden `tar` 2 döndü) |
| Arşiv ucu | Var olan servis ve iş belirteci, `same_tenant`, oturum kimliği. Gövde akışta sayılarak 25 MB'ta kesilir; bildirilen boyuta güvenilmez. Eşzamanlı aktarım sınırlı ve süreli. `get_file` de `max_bytes` ile okur |

### Yetki, silme, günlük
- **Kova:** `agent-files` `workspaces/*` yalnız Get ve Put; `portal-files` yalnız Delete; süpürücü değişmez. Kümeye depo yetkisi yok. `sandboxes` üzerindeki yalnız `patch` kalkar, askı kodunu kullanan sürüm durduktan sonra.
- **Silme:** sohbet, bütün sohbetler, proje, asistan ve koleksiyon silinince kimlikler silen ifadeden alınır, nesne işlemden sonra silinir; hata sayılır. Süren koşunun kalıntısını süpürücü alır. `_purge` sonucunun DBOS'taki eski biçimi de okunur.
- **Kişi (soru 2):** öneride yalnız süpürücü. Alternatif seçilirse anahtar `<kurum>/<kişi>/<konuşma>` olur, `portal-files` yalnız bu önekte List alır, `on_user_removed` önekle siler (sohbet resmi deseni); öteki kararlar değişmez, ADR-053 ekindeki yol ve kişi cümlesi buna göre yazılır.
- **Kurum:** süpürücü yalnız `tenant_ids()` içindekileri gezer; satırı silinen kurumun öneki elle temizlenir (docs/08, bugünkü öneklerle aynı).
- **Yedek:** `backup.sh` bütün kovaları alır; silinen dosya `BACKUP_KEEP` boyunca yedekte kalır (docs/02 silme tablosu).
- **Olaylar:** `sandbox.opened` (`open_ms`, `pooled`), `sandbox.open_failed` (`reason`, `open_ms`), `agent.code_queue` (`waited_ms`, `result`, `scope`), `agent.sandbox_closed` (`held_ms`, `busy_ms`), `agent.sandbox_close_failed`, `agent.workspace_saved` (`bytes`, `ms`, `merged`), `agent.workspace_save_failed`, `agent.workspace_restore_failed` (`code`). Konuşma kimliği, anahtar, dosya adı, `tar` çıktısı ve sandbox hata metni yazılmaz.

### Ekran ve olay
- **Olay kuralı** (docs/03'e aynen):
  - `queued` olayına isteğe bağlı `reason: "code"` eklenir. Asistan sırasının biçimi bayt bayt aynı kalır (`{"type", "position"}`; `reason: null` yok).
  - `position: 0` = sıra geldi, yazı kalkar; yalnız `reason: "code"` ile gelir. Hiç beklenmediyse olay gelmez.
  - Koşuda birden çok kez ve cevap metninden sonra da gelebilir; 0'dan sonra yeniden 1 ve üstü gelebilir. Bekleme sürerken son olay 15 sn'de bir aynen yinelenir (iki sırada da).
  - İstemci tanımadığı `reason`'ı genel sıra sayar. Bekleme süresi dolarsa 0 gelmez, sırayı `ok: false` olan `step` kapatır.
  - Koşu düzeyindedir, çağrı kimliği taşımaz: paralel kod çağrılarında 0 yalnız bekleyen kalmayınca yayılır.
- **Taşıma:** harness → `agent_client.py` → `chat_io.py` → ön yüz. `agent_client.py` bugün 0'ı 1'e çeviriyor (`or 1`); alanın yokluğu ile 0 ayrılır. `/v1/runs` akışında olay görünmez.
- **`sandbox_busy` aynı:** kod, 429 ve ileti değişmez; adımda `error: "failed"`. Sıra beklemesi araç süresinden önce dolar, `timeout` görünmez.
- `live-answer.tsx`: metin varken kod sırası metnin altında, yokken bugünkü yerinde. Asistan sırasının yazısı değişmez. Ek davranış (soru 1): metinden sonra adım sürüyorsa adım adı aynı satırda; yeni metin gelince kalkar.
- **Gömülü pencere:** sıra yazısı değişmez, zaten genel ("Şu an yoğun; sıradasın"). `embed.py` 0'ı iletir, `reason`'ı taşımaz; `frame.js` 0 gelince var olan "Araç kullanıyor…" (`T.tool`) yazısını gösterir. Cevap metni başladıktan sonra sıra görünmez (bilinen sınır). Önbellekteki eski pencere en çok 5 dakika "0. sıra" gösterebilir.
- Modele giden metin eklenmez; "başka bir çalıştırmada açık" iletisi silinir.

### Sessizlik süresi (portal → agent-service okuma sınırı `agent_timeout_s` 180 sn)
Sınır, koşunun toplamı değil, iki veri arasındaki boşluktur (`httpx` okuma süresi). Akışta en uzun boşluklar, koddan hesap:

| Boşluk | Bugün | Bu planla |
|---|---|---|
| Asistan sırası + ilk model parçası | 60 + 120 = 180, tam sınırda | son yineleme 15 + 120 = 135 |
| Kod sırası | — | 15 |
| Yer alındıktan sonra açılış (geri yükleme dahil) + komut | 30 (araç süresi) | 60 + 60 = 120; kurum komut süresini yükseltirse komut payı 100'de kesilir, en çok 160 (bugün araç süresi 30 olduğundan kimse kaybetmez; docs/11'e yazılır) |
| Adımdan sonra model | 120 (`litellm_timeout_s`) | 120 |
| Teslim + kaydet + kapat | sınırsız | kaydet + kapat en çok 60; süre dolarsa cevap gider, kapanış arkada sürer |

Değişmeyen: uzun düşünme gibi olay üretmeyen model işi ve alt asistan (`delegate_timeout_s` 180, sıra beklemesi bunun içinde) bugünkü sınırda kalır. Alt asistanın sıra olayının ana akışa yansıyıp yansımadığına adım 3'te bakılır.

**Akışsız yol.** Orada hiç ara veri yok: koşunun **toplamı** 180 sn'yi aşınca kesilir (bugün de). Portal bu yolu, asistanın "Cevabı yazıldıkça göster" ayarı kapalıyken kullanıyor; tek kod çağrısı 240 sn sürebildiğinden kabul 1 bozulurdu.
- **Karar:** bu asistanlarda da portal ve gömülü pencere iç akış ucunu çağırır. agent-service metin ve adım yerine SSE yorum satırı yollar (SDK yorumları atlar, kaynağında var), yalnız `queued` geçer, cevap bugünkü gibi sonda tek parça gelir. Boşluk hesabı böylece yukarıdakiyle aynı olur. Kodlayıcı `run_stream.py`'de; yalnız portal sohbet ve gömme anahtarında, müşteri API'si değişmez.
- **Reddedilen:** `agent_timeout_s`'i büyütmek. 5 dakikalık kurum belirtecinin payı (`EXPIRY_MARGIN_S` 200) bu süreye bağlı; 240 sn üstü değer belirteci fiilen önbelleğe alınamaz yapardı.
- **Bilinen sınır:** akışsız uçlar (`/embed/v1/chat`, portalın akışsız sohbet uçları; bizim ekranlarımız kullanmaz), `CHAT_STREAMING=false` kurulumu ve değerlendirme koşusu toplam 180 sn'de kesilir.

### Kapasite ve önerilen varsayılanlar
| Kısıt | Bugün → öneri | Dayanak |
|---|---|---|
| `agent_concurrency` | 10 → 30 | sürüm 2'de onaylandı; iki kat kuralının istisnası (ADR-087 eki) |
| `sandbox_concurrency` (açık alan) | 4 → 36 | 30 kök koşu + 6 pay (alt asistan, tarayıcı); aynı istisna |
| `sandbox_active_per_tenant` (yeni) | 8 | adalet |
| `sandbox_active_total` (yeni, `_GLOBAL`) | 10 | komutlar 30'luya göre en az 4 kat hızlı, en kötü bellek 10 GB |
| `sandbox_queue_wait_s` (yeni) | 120 | ölçülen en geç bitiş 74 sn |
| `sandbox_workspace_mb` | 100 → 25 | tek dosya sınırı |
| Platform açık alan tavanı (sandbox-service ayarı) | 72 | düğüm 110 pod: 72 + 7 sistem, kalan 31 kurum başına hazır alana |
| `SANDBOX_WARM_POOL`, `sandbox_memory_mb` | 1 ve 1024 kalır | 4 hazır alanın yararı görülmedi; büyük Excel ölçülmedi |
| `sandbox_workspaces_per_tenant` | kaldırılır | disk yok |
| `SANDBOX_K8S_MEM_LIMIT` | 6 GB yeter, 8 GB önerilir | 1,4 + 10 × 0,134 + 26 × 0,036 ≈ 3,7 GB; gVisor payı ölçülmedi. 10 iş birden 1 GB kullanırsa sığmaz (bugün de) |

### Geçiş ve geri dönüş
Eski `w-` alanları en çok 24 saatte denetleyicice silinir, içerikleri taşınmaz, açık alan sayımına girmez. Eski agent-service'in `workspace` alanı yok sayılır. Göç yok. Geri dönüşte eski sürüm boş diskle başlar; `workspaces/` nesneleri elle silinir (docs/08).

### Etki haritası
| Ad | Değişiklik ve tüketici | Adım |
|---|---|---|
| Kısıtlar | `catalog.py` (`_GLOBAL`, `BOUNDS`), `limits.toml`, docs/11 (tablo ve kapasite planı), `test_limits_defaults.py`; kurumlarda kayıtlı eski değerler ölçülür | 1, 4 |
| Kısıt adları | `lib/limits/labels.ts`, `tenant-limits.tsx` › `CAPACITY` | 2 |
| `queued` | `api-client.ts`, `lib/chat/{api,types}.ts`, `use-chat-run.ts`, `live-answer.tsx` ve testleri; çalışma paneli (`chat-conversation.tsx`) aynı değeri alır | 2 |
| `queued` (sunucu) | `agent_runner.py`, `agent_client.py`, `chat_io.py`; `embed.py` 0'ı iletir, `reason`'ı taşımaz; `frame.js` (399 satır, tek satır değişir) | 3, 5 |
| Akışı kapalı asistan | `run_stream.py`, `agent_runner.py` (agent-service); `chat_calls.py`, `embed_service.py` (portal); `test_agent_client.py`, `test_gateways.py`, `test_embed_api.py` | 3, 5 |
| `gate_queue.turns` | Yineleme; asistan sırasında da (`test_agent_runner.py`) | 3 |
| `FileStore`, `Gate`, `CodeTools`, `ToolSetup`, `toolbox.timeout_for`, `run_graph.close_sessions`, `max_run_s` | Harness testleri, `test_gate.py`; `evals` ve runs-worker aynı bileşim. `agent_runner.py` (398) ve `tool_middleware.py` (390) 400 satır sınırında: yeni kod ayrı dosyada | 3 |
| `Sandboxes` | + arşiv aktarımı ve ömür yenileme (adım 3); `workspace` / `persistent` önce kullanımdan çıkar (3), sonra silinir (4); `HttpSandboxes`, `api/sessions.py`, sahteler, `test_sandboxes.py`, `test_agent_sandbox.py` | 3, 4 |
| `SandboxObjectSweep` | + `workspaces/`; `test_object_sweep.py` | 3 |
| `SandboxCluster.suspend / resume` | silinir; `state`, `renew`, `annotations` kalır | 4 |
| `SandboxFiles` | + sohbet arşivlerini sil; `conversations`, `projects`, `workflows/events.py` | 5 |
| `infra` | kova ilkeleri, `hisar-base.yaml`, `k8s_workspace_check.py`, Makefile, pano | 1, 6 |
| ANAYASA §16 `SandboxCluster` satırı | düzeltildi (53d3858f) | — |

### Adımlar
1. **platform-engineer** (kısıtlar, docs/11), **devops** (`limits.toml`, kova ilkeleri; izinli ve reddedilen işlemler gerçek depoda denenir).
2. **frontend-engineer** (ekran, kısıt adları, docs/10). Kaynaktan önce gider; `reason` gelmezse bugünkü davranış.
3. **agent-engineer** (sıra, dosya saklama, ömür, açılış hatası, arşiv ucu, süpürme, akışı kapalı asistanın iç akışı; docs/07). docs/03 aynı commit'te: olay kuralı, `sandbox_busy` açıklaması, dış zaman aşımı ve aşağıdaki iki değişiklik satırı.
4. **agent-engineer** (diskli yolun ve kalkan kısıtın silinmesi, platform tavanı, `ReadError` nedeni; docs/02, ADR ekleri).
5. **platform-engineer** (sohbet silme yolları, `queued` alanının taşınması, akışı kapalı asistanda iç akış; docs/02 silme tablosu). Aynı itişte **public-api-engineer** (`embed.py`, `frame.js`, testleri). 3 ve 5 birlikte itilir, sırası önemsiz: eski ve yeni sürüm birbirini anlar.
6. **devops** (küme denetimi, yük ve çökme denemesi, yetki daraltma, pano, docs/08).

`security` danışılan ve veto: 1, 3, 4, 5, 6. `public-api-engineer`: 3 (docs/03 ve dış testlere onay), 5. Adım 3 ve 5 sonunda `npm run gen:api` farkına bakılır. Adım 4 ve 6 aynı itişte. Testler birim + sözleşme.

**docs/03 › Dış sözleşme değişiklikleri (iki satır, "CAK sürümü" tarihli)**
1. `queued`: `position` ≥ 1, yalnız koşu başlamadan → isteğe bağlı `reason: "code"`, `position: 0` = sıra geldi, metinden sonra da ve beklerken yinelenerek gelebilir. Etkilenen: `/v1/chat/completions` akışı, Agent Protocol akışı, gömülü sohbet akışı (`reason` yok). Geçiş: hemen; istemci 0'da sıra yazısını kaldırır.
2. Kod çalıştırma sınırı doluyken adım hemen başarısız → en çok `sandbox_queue_wait_s` (120 sn) bekler, sonra aynı hata; koşunun en uzun süresi 2.700 → 2.910 sn. Etkilenen: kod çalıştıran asistan, bütün dış koşu uçları.

Ayrıca `sandbox_busy` açıklaması: "Eşzamanlı sandbox sınırı dolu; kod çalıştırmada `sandbox_queue_wait_s` kadar beklendikten sonra". Dış zaman aşımı: kod çalıştıran akışsız istek ve `/v1/runs` akışı bir çağrıda yaklaşık 4 dakika sessiz kalabilir; istemci ve vekil okuma süresi buna göre ayarlanır, uzun işte `background: true` önerilir.

### Doğrulama
- **Kırmızıdan yeşile:** sürüm 1'deki yedi yolun her biri: iki paralel ilk çağrı, claim sonrası hata, askı, yarım sürdürme, açılırken durdurma, araç süresinin dolması, kesilen kapanış. Sonraki mesaj çalışır **ve** açık alan kalmaz.
- **Sıra:** geliş düzeni; kurum payı kurum değeri yükseltilse de toplamı dolduramaz; açık alan doluyken bekleyip açılma; bekleyenin açık alanların komutunu engellememesi; toplam 120 sn; her çıkışta yerlerin bırakılması; Redis yokken hata.
- **Açılış:** hiç hazır olmayan alan doğru ileti ve `sandbox.open_failed` verir; 10 bozuk açılış başka koşunun komutunu 15 sn'den uzun bekletmez.
- **Dosya:** kaydet / yükle; birleşme; üç okuma durumu; okunamayan, bozuk ve sığmayan arşivde eski kaydın değişmemesi; silinen sohbete geri yazmama; A kurumunun B'ye erişememesi; kötü arşiv (`..`, bağ, bomba, FIFO, ekilmiş `skills/`).
- **Silme:** sohbet, toplu, proje, asistan, koleksiyon ayrı ayrı; kişi için süpürücü süresi (ya da seçilirse önekle silme). **Günlük:** ayırt edici dosya adı hiçbir alanda geçmez.
- **Dış sözleşme (dosyanın sahibi yazar, `public-api-engineer` onaylar):**
  - `/v1/chat/completions` akışı: `hisar` tam `{"type", "position", "reason"}`, `delta` boş; metinden sonraki olay metni ve `metadata.answer`'ı değiştirmez. Agent Protocol `custom` olayında aynı gövde.
  - Asistan sırası yalnız `{"type", "position"}`. `/v1/runs` akışında sıra olayı çıkmaz, olay düzeni aynı.
  - `agent_client.py`: 0 → 0, `reason` taşınır. Gömme: `reason` çıkmaz, 0 iletilir, yazı `T.tool` olur.
  - Bekleme dolunca adım `ok: false`, `error: "failed"`. Paralel iki çağrıda 0 yalnız ikisi de sıradan çıkınca gelir.
- **Sessizlik:** beklerken 15 sn'de bir yineleme (iki sırada da); akışı kapalı asistanda portal ve gömmede sıra yazısı gelir, metin ve adım gelmez, cevap tek parça; aynı asistan müşteri API'sinde bugünkü gibi. Kısaltılmış okuma süresiyle: süreyi aşan beklemede akış kesilmez.
- **Ekran (vitest):** metin varken ve yokken kod sırası; asistan sırası yazısının aynı kalması; sıra gelince kalkması; adım satırı. Tarayıcıda geniş ve dar ekran.
- **Gerçek küme (yerel):** `make sandbox-check`; 30 iş × 3 koşu 0 hata, sonda açık alan 0 (süre yalnız kaydedilir); **36 açık alan doluyken** agent-service öldürülür, yeni mesaj 2 dakikada çalışır; ikinci oturum birincinin dosya ve sürecini görmez; komut sonrası arka plan süreci denenir, sonucu ADR-065 ekine yazılır.
- **Sunucu (TL):** WAF arkasından 4 dakikalık sessiz akış bir kez denenir; kesiliyorsa ayrı karar. Hazır alanın açıldığı ayrıca ölçülür; aynı yük denemesi gVisor ile, son iş ≤ 60 sn. Sıra payları ve havuz bununla kesinleşir.
- Sonda tek tam koşu ve teslim kapısı.

### İzleme
| İstek | Madde |
|---|---|
| "30 tane sandbox mu açıyorsun" | Çalışma sırası, kapasite |
| "iyi bir çözüm bul" | Kabul 1, 2; havuz, ölçüm |
| Tasarım kapısı bulgu 1, 2, 3 | Açık alan dolu ve ömür; Ekran ve olay; Kişi (soru 2) |
| Kapının 10 küçük eksiği | Bozuk açılış; Eski kayıt açılamadı; Ağlı oturum; Araç süresi; Kapı anahtarı; `_purge`; depo ölçümü; kısıt adları; Boyut; Arşiv güvenliği |
| `public-api-engineer` koşul 1–8 | Taşıma; Olay kuralı; Gömülü pencere; Sessizlik süresi; docs/03 ve WAF denemesi; `sandbox_busy`; değişiklik satırları; Dış sözleşme testleri |
| `security` koşul 1–13 | Kişi; Silme; Saklama ve yedek; Yer; Kova; Kaydetme; Arşiv güvenliği; Arşiv ucu; Adalet; Çalışma sırası ve kapı anahtarı; Kapanış ve gerçek küme; Olaylar; `patch` |

## Ekler — ADR metni (harfiyen; TL onayıyla yazılır)

**ADR-053'e:**

> **Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 3).** Madde 4 ilk hâline döner: konuşmanın çalışma alanı nesne deposunda, `sandbox/workspaces/<kurum>/<konuşma>.tgz`. M1 ekindeki kalıcı disk yolu kalktı. Farklar: `sandbox_workspace_mb` sıkıştırılmış arşivin sınırıdır (en çok 25 MB), aşan alan yazılmaz ve son kayıt korunur; arşiv yalnız aynı konuşmanın sandbox'ında açılır, servisler açmaz; okunamayan ya da açılamayan kaydın üstüne o koşu yazmaz; aynı konuşmada iki koşu birbirini engellemez, kayıtlar birleşir ve aynı adlı dosyada son bitiren kazanır. **Silme:** konuşma silinince arşiv de silinir; kişi kurumdan çıkarılınca ve silme anında süren koşudan kalanı süpürücü siler (`sandbox_workspace_ttl_min`, en çok 24 saat, son yazımdan sayılır). Silinen arşiv nesne deposu yedeğinde `BACKUP_KEEP` süresince kalır.

**ADR-065'e:**

> **Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 3).** "Kalıcı çalışma alanı" maddesi yürürlükten kalktı: konuşma başına claim, kalıcı disk, askıya alma / sürdürme ve `sandbox_workspaces_per_tenant` yok. Neden: bizim diskli şablonumuzun hazır havuzu yoktu, askıdan dönen alan da havuzdan açılamaz (yerelde 12 eşzamanlı açılış 9–27 sn); ad koşular arasında paylaşıldığı için yarım kalan koşu konuşmayı kilitliyordu. Kural: **oturum adı koşular arasında paylaşılmaz; oturum tek kullanımlıktır, kalıcı durum sandbox'ta tutulmaz.** İstisna: konuşmaya bağlı tarayıcı oturumu (ADR-078). Kod oturumunun ömrü kısadır ve koşu yaşadıkça yenilenir; sahipsiz kalan en geç 90 saniyede düşer. Kod çağrısı açılış ve komut süresince önce kurumun, sonra platformun kapısından yer alır (`Gate`, ADR-087); kapı ya da açık alan sınırı doluysa süreli bekler. Bu sıra adil paylaşım içindir; güvenlik sınırı pod kaynakları, açık alan sayısı ve `ResourceQuota`'dır. "Kalıcı alan çalıştırma içinde sınırsız" riski kapandı: `/workspace` boyut sınırlı bellektedir.
>
> **Reddedilenler.** Kalıcı diski kira ve devralmayla korumak (kilidi yönetir, yavaşlığı çözmez); kurumca ortak disk (konuşmalar arası sınır kalkar); bütün oturumları aynı anda çalıştırmak (yerelde 30 işte komutlar 10'lu sıraya göre en az 4 kat yavaş); model düşünürken oturumu kaydedip kapatmak (boş oturum 12–36 MB, karmaşıklığına değmez).

**ADR-087'ye:**

> **Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 3).** Madde 4'teki iki değer değişti: `agent_concurrency` 10 → 30, `sandbox_concurrency` 4 → 36 (30 kök koşu ile alt asistan ve tarayıcı payı). Bu, "tek seferde en çok iki kat" kuralının (docs/11 › Gevşetme süreci) TL onaylı, tek seferlik istisnasıdır; dayanak 30 eşzamanlı kod işinin yerel küme ölçümüdür, sunucu yük denemesiyle kesinleşir. Aynı kapı kod çalıştırma için ayrı anahtarlarla da kullanılır: `sandbox_active_per_tenant` 8, platformda `sandbox_active_total` 10, `sandbox_queue_wait_s` 120. `team_tpm` değişmedi: 30 ağır koşu bu sınırı aşabilir, artırmak ayrı karardır.

**docs/11 › Kapasite planı:** hedef "kurum başına 30 kullanıcı aynı anda (kod çalıştırma dahil)" olur; `agent_concurrency` 30, `sandbox_concurrency` 36 ve üç yeni kısıt yazılır; "`team_tpm` 2.000.000, dakikada yaklaşık 11 ağır koşuya yeter" ve "modelin 30 eşzamanlı koşudaki hızı ölçülmedi" notları eklenir.
