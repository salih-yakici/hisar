# KAY — Koşu ayrıntısı: asistanın hangi aracı çağırdığı ve ne yaptığı geçmişe dönük izlenir

**Durum: sürüm 2 (2026-12-30). TL sürüm 2'yi, iki sorunun önerisini ve değişen belge metinlerini onayladı ("uygun"). Tasarım kapısının ikinci bakışı bekliyor; kod yok.**

## Sayfa 1 — TL için

### Yeni: iki soru (ikisinde de öneri onaylandı, 2026-12-30)
1. **Web aramasında bulunan sayfalar saklansın mı?** Arama sağlayıcımız Brave, sonuçların saklanmasını yasaklıyor.
   - **Öneri:** ne arandığı ve kaç sonuç geldiği saklanır. Bulunan sayfaların başlığı ve adresi iki yerde de saklanmaz: ne kurum kaydında ne kişinin eski sohbetinde. "Web'de ne aradı" isteği yine karşılanır. Doküman aramasında da iki yerde yalnız dosya adı ve başlık kalır, doküman metni kalmaz.
   - Alternatif: Brave'den yazılı saklama hakkı alınır; gelene kadar öneri uygulanır.
2. **Çalışan bilgilendirme metni hazır olmadan kayıt açılabilsin mi?** Sürüm 1 "açılmaz" diyordu ama bunu engelleyen bir şey yoktu; her kurumun sahibi açabilirdi.
   - **Öneri:** sunucuda bir kurulum anahtarı, başta kapalı (web aramasındaki gibi). Kapalıyken kart "bu kurulumda kapalı" der, sunucu da açma isteğini reddeder. Metin hazır olunca sen açtırırsın.
   - Alternatif: yalnız ekrandaki uyarı.

### Yeni: gördüğün metinlerden değişenler (iki sorunun cevabıyla birlikte onaylanır)
- **Anayasa §7.7 cümlesi:** parantez artık örnek, kapalı liste değil: "Bu yasak, kurumun kendi verisi olarak kiracı tablosunda tutulan içeriği (ör. konuşma, koşu ayrıntısı kaydı) kapsamaz; yeni bir içerik kaydı ADR, saklama süresi ve erişim kuralı olmadan açılmaz."
- **ADR-112:** web ve doküman kuralı, görevlerin 30 günü, parola gizleme, kurulum anahtarı ve geri dönüş koşulu eklendi. **ADR-032 eki** doküman kuralıyla güncellendi. **ADR-107 eki** ve **§2 tablo satırı** yeni.

### Yeni: maketten ek farklar
- "Web'de aradı" satırında "Bulunanlar" yok, yalnız "8 kayıt" yazar.
- Alt görevin ve alt asistanın yalnız işi ve iç adımları görünür, toplu cevabı görünmez (web sonucu taşıyabilir).
- Parola ve anahtar gibi değerler "[gizlendi]" yazar. Çok uzun koşuda "bazı adımlar gösterilmedi" satırı çıkar.
- Kartta iki cümle daha: "Görev koşularının ayrıntısı, görev kaydıyla birlikte silinir (şu an 30 gün)." ve "Kapatırsan var olan kayıtlar süresi dolana kadar görülebilir."

### Onaylanmış kapsam (sürüm 1)
**İstek (aynen):** "analitk te koşuların detayı yok , onun da olması gerekir geçmişe dönük kontrolde onun detayı da yazmalı, hangi aracı çağırdı ne yaptı izlenebilmeli" · "ya tamam bunlar var zaten , ama ne yaptığının detayı yok web de ne aradı onu göstermek gerekir mi onu soruyorum"
**Onaylı maket:** `.claude/worktrees/_maketler/src/kosu-detay.html` (depoda değil).

**Aşama 1: adımlar görünür (içeriksiz) ve herkes kendi eski sohbetinde adımlarını bulur**
1. Analitik › Koşular'da bir koşu: kim başlattı, yüklenen skill, alt görevin iç adımları, onay kararı ve onaylayan, üretilen dosyanın sayısı ve türü, sınıra takılan çağrı. "Hepsi / Araçlar / Sorunlar" süzgeci çalışır.
2. Kullanıcı eski sohbetini açınca "5 adım · 41 sn" satırını görür, tıklayınca adımlar açılır. Yalnız kendisi görür, sohbeti silince silinir. Kurumun kaydı kapalıyken de çalışır. Maskelenmez, sohbetin kendisi gibi saklanır; web ve doküman sonuçları soru 1'e göre.
3. Durdurulan koşuda o ana kadarki adımlar da görünür. "Görev" ve "Sesli görüşme" süzgeci artık hata vermez.

**Aşama 2: ne yaptı (asıl istenen; Aşama 1'in tesliminden hemen sonra)**

4. Kurum sahibi Ayarlar'dan kaydı açar (başta kapalı, 30 gün, 7–90 arası). Ondan sonraki koşularda aranan metin, komut, bağlı sisteme giden bilgi ve alt görev metni satırda; sonuç tıklayınca görünür. Soru ve cevap görünmez.
5. Numara, e-posta ve parola maskelenir; kaçabilecekler ekranda yazar. Maskelenemeyen metin yazılmaz. Kayıt yazılamazsa cevap etkilenmez, gecikmez; ekranda "bu koşunun komut kaydı yazılamadı" çıkar.
6. Kaydı ayrı izinle yalnız kurum sahibi görür, her açılış denetim kaydına yazılır. İzni olmayan yönetici Aşama 1'deki ekranı görür. Süre dolunca kayıt silinir.

**Onaylanan üç karar:** çalışan sohbetini silse de kurum kaydı süresine kadar kalır, kişi kurumdan çıkınca silinir · yalnız portal sohbeti ve görevler; gömülü pencere, API, ses ve telefon içeriksiz · kayıt açıkken sohbette not: "Kurumun, asistanların çalıştırdığı komut ve aramaları maskeleyerek denetim için saklıyor; sorun ve cevabın gösterilmez."
**Onaylanan maket farkları:** kart Ayarlar'ın **Kurum** bölümünde · onaydan önceki ve sonraki kısım iki ayrı koşu · canlı cevaptaki adım listesi de yeni görünüme geçer.
**Riskli alan:** kişisel veri, yetki ve yeni içerik kaydı (güvenlik görüşü zorunlu). Dış API değişmez.
**Senin işin:** çalışan bilgilendirme metni için hukuk görüşü.
**Kapsam dışı:** soru ve cevabı yöneticiye göstermek, geçmiş koşulara ayrıntı eklemek, kayıtları dışa aktarmak.
**Adım → sahip:** ekran değerleri (frontend) → saklama ve uçlar (platform) → koşu izi (agent) → ekranlar (frontend); Aşama 2'de aynı sıra, ayrıca devops ve E2E metni (test).

## Teknik ek

### Bugün (ölçüldü, main 2c7cb685)
Kısaltma: `H/` = `backend/modules/harness/`, `C/` = `backend/modules/conversations/`, `P/` = `backend/apps/portal_api/`.
- **İz:** `ToolTrace` (`H/services/tool_middleware.py`) `runs.timeline`'a araç adı, süre, sonuç ve sayı yazar (en çok 200 olay). `Step.children` oraya geçmez. `runs`'ın bu sütununu `hisar_ro` da okur (göç 0055).
- **İçerik zaten elde:** `ToolSteps` girdi ve çıktıyı adımı kurarken görür; kod ve çıktısını yalnız portal sohbetinde `Step`'e koyar, ötekilerde atar (`step_args`, `step_detail`).
- **Kayıt anı:** `AgentRunner._record` koşu bitince, cevap kullanıcıya gitmeden önce çalışır. Yazılamazsa cevap sürer. Taslak koşu kaydedilmez.
- **Durdurulan koşu:** `_stream_work` iptalde `_record`'a sonuç vermez; adımlar kaybolur.
- **Sınıra takılan çağrı:** `ToolCallLimitMiddleware` çağrıyı `after_model`'de, araç katmanından önce reddeder; ize girmez.
- **Kendi eski sohbeti:** `ConversationService._save` cevabı yazarken `answer.steps` elindedir, saklamaz; `turnsOf` `steps: []` verir.
- **Maske ucu:** `POST /internal/mask` tek metin, 400 karakter; çağıranları agent-service ve runs-worker. İstemci (`build_web_search`) yalnız web araması açıksa kurulur.
- **Dolaylı web sonucu:** `read_tool_result` eski araç sonucunu aynen geri getirir; alt görev ve alt asistan adımı, alt koşunun cevabını sonuç olarak taşır.
- **Parola:** paketin maskesi parola ve anahtar tanımıyor. `hisar_core.log.redact` tanıyor; Türkçe adları tanımıyor (`parola = "…"` kaldı).
- **Olay tavanı:** 200, hem kodda hem göç 0055'in CHECK'inde; aşınca listenin sonu sessizce kesiliyor.
- **Maske süresi (yerelde ölçüldü, en kötü bitişik metin):** 2.500 karakterde maske 27 ms, kesim noktası 27 ms, `redact` 16 ms; 4.500 karakterde yaklaşık dört katı.
- **Maske kapsamı:** saklama maskesi (`storage_rules`), kurumun kural seçiminden bağımsız olarak paketteki bütün kişisel veri desenlerini uygular.
- **Kanal hatası:** `RunTraceService.CHANNELS` içinde `task` ve `voice` yok → 422. Kanalın tek tanımı `harness.contract` › `Channel`.
- **Kişi:** `runs.user_subject` yazılıyor, ekrana dönmüyor. Kişi çıkarılınca boşalıyor (`_forget_user_memory`).

### Hazır çözüm notu (§6)
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Adımın girdi ve çıktısını yakalamak | LangGraph checkpoint geçmişi; LangChain geri çağrıları (`on_tool_start` / `on_tool_end`); `wrap_tool_call` ara katmanı | Üçüncüsü, zaten kurulu (`ToolSteps`). Checkpoint birçok koşuda açılmıyor, portal koşusu bitince siliniyor ve bütün konuşmayı maskesiz taşıyor. Geri çağrı aynı veriyi ikinci kez verir, ama mühürlü ajanı ve ürün adlarını bilmez |
| Sınıra takılan çağrı | Ret metnini tanımak; sayaçtan çıkarmak; sınır katmanlarından sonra çalışan `after_model` kancası | Sonuncusu: o anda son model iletisindeki bir çağrının araç iletisi zaten varsa, çağrı yürütülmeden reddedilmiştir. Metin okunmaz |
| İzleme ürünü | Langfuse | İçerik kapalı, kiracı ayrımı RLS değil (ADR-031 karar 1). LangSmith SaaS, §7.11 |
| Maskeleme | Kendi desenimiz; guard sözleşmesi | Guard'ın saklama maskesi (ADR-033). Yeni toplu uç, aynı motor |
| Parola ve anahtar gizleme | Yeni desen; `hisar_core.log.redact` | İkincisi, Türkçe alan adları eklenerek. Log gizlemesi de aynı adları kazanır |
| Kırpma noktası | Maskeden sonra sondan atmak; `rule_spans` | `rule_spans` bütün eşleşmeleri verir; ardışık IBAN'larda "26 TR33" plaka sanılıp eşleşmeler zincirlenir ve bütün metin düşer (denendi). Yanına, aynı aşamaları maskeyle aynı öncelikte kullanan bir kesim işlevi (guard sözleşmesi) |
| Cevaptan sonra yazma | Starlette `BackgroundTask`; DBOS; süreç içi ayrı görev | Sonuncusu, CAK'taki `_detached` emsali. `BackgroundTask` yanıta bağlıdır: görev koşusunda HTTP yanıtı yok, akış kopunca çalışması güvenceli değil. DBOS ham içeriği kendi tablolarına yazar (§2) |
| Aç / kapat ve gün | Yeni ayar tablosu; `LimitsService.change(within_bounds=True)` | İkincisi: `limit.changed` denetimi ve kurum kararı (`TENANT_DECIDED`) hazır, web araması emsali |
| Kullanıcının kendi adımları | Aşama 2 tablosu; konuşma iletisi | İkincisi: sahiplik, silme ve saklama konuşmayla birlikte hazır |

### Kararlar — Aşama 1
| Konu | Karar |
|---|---|
| Zaman çizelgesi | Var olan `tool` olayına içeriksiz alanlar: iç adımlar (ad, sonuç, süre, sayı), kodun dili, dosyaların sayısı, türü ve toplam boyutu. Yeni iki olay türü: `approval` (işlem kimliği, karar, araç) ve `limit` (araç, yapılmayan çağrı sayısı) |
| Adım kimliği | Her araç olayında çağrı kimliği (alt koşuda zincir önekli). Aşama 2'nin kaydı özetle bununla eşleşir, sıra numarasıyla değil |
| Tavan | 200, adlandırılmış sabit; iç adımlar da sayılır. Aşılırsa `approval`, `limit` ve son olay korunur, ortadaki olaylar düşer; düşen sayı son olayda durur ve ekranda yazar |
| Sınır kancası | Listede sınır katmanlarından **önce** durur (LangChain `after_model`'i sondan başa çalıştırır). İki katman aynı çağrıyı reddedebilir; sayım çağrı kimliğiyle |
| Dosya adı | İçerik sayılır; Aşama 1'de yok |
| Kişi ve onaylayan | Ad çizelgeye yazılmaz (`hisar_ro` okuyor). Okurken `user_subject` ve `mcp_pending_actions` üzerinden bulunur, `analytics.view` ile gösterilir. Bugün kişi kullanım raporu da bu izinle ad gösteriyor. Kişi çıkarılmışsa "Kişi bilgisi yok". Gömme, API ve telefondaki dış kişinin kimliği gösterilmez. İzin açıklaması ve docs/10 kişi adının göründüğünü söyler (K3) |
| Durdurulan koşu | `_record` iptalde de birikmiş sonucu alır |
| Kanal süzgeci | Liste `Channel`'dan gelir, ikinci kopya kalkar |
| Kendi eski sohbeti | `conversation_messages`'a üç sütun: adımlar (jsonb), adım sayısı, süre. Yalnız cevap satırında, maskesiz. Mühürlü ajanınki canlıda da ayıklanmış gelir |
| Sonuçta ne saklanır (iki aşamada ortak) | Araç başına izin listesi. **Saklanır:** kod çıktısı, bağlı sistem ve hesap sonucunun başı. **Yalnız ad ve başlık:** doküman araması ve okuması. **Yalnız sayı:** web araması. **Hiç:** `read_tool_result`, alt görev ve alt asistanın toplu cevabı, tarayıcı sayfası, listede olmayan araç |
| Doküman adları | Adıma, yapılandırılmış sonuçtan gelen kısa başlık listesi eklenir (yalnız portal sohbetinde, metin ayrıştırılmaz). Canlıda da "Bulunanlar" budur |
| Tarayıcı adresi | Açılan adres bir eylemdir, saklanır. O koşunun web sonuçlarındaki bir adresle birebir aynıysa yerine "aramadan gelen sayfa" yazılır |
| Kaydın güvenliği (K1) | NUL ve eşi olmayan vekil karakterler yazmadan önce temizlenir. Adımlar yine yazılamazsa cevap adımsız kaydedilir; adım yazımı iç kayıt noktasıyla ayrılır, soru ve cevap düşmez |
| Maskesizliğin sınırı (K2) | Bağlı sistemden gelen veri ve koda yazılmış parola burada kalır; kişinin o sisteme erişimi sonradan kalksa da eski adımını görür (cevapta bugün de böyle). Yedekte `BACKUP_KEEP` süresince durur. docs/02'ye yazılır |
| Okuma | Konuşma yanıtı yalnız sayı ve süreyi taşır; adımlar tıklanınca `GET /conversations/{id}/messages/{seq}/steps` ile gelir (100 iletili sohbet şişmesin). Sahibi olmayana 404 |
| Boyut | `conversation_steps_chars` (öneri 60.000, 0 = saklama). Aşılırsa önce sonuçlar, sonra girdiler düşer; adlar kalır |
| Modele etkisi | Adımlar geçmişe, özete, modele, geri bildirime, soru konularına ve proje görünümüne girmez (testli). Modele metin eklenmez, model çıktısı okunmaz (§6.1 Ç8) |
| Eski iletide uyarılar | "Hesabını bağla" düğmesi ve bağlı sistem uyarı şeridi yalnız canlı cevapta |
| Önceki sohbetler | Adım satırı çıkmaz |
| Gösterim (K12) | Bütün içerik düz metin; HTML, markdown ve bağlantı çizilmez. Görünmeyen ve yazı yönünü değiştiren karakterler görünür işaretle gösterilir. Eski sohbet ve koşu ekranında aynı bileşen |

### Kararlar — Aşama 2
| Konu | Karar |
|---|---|
| Tablo | harness'ta `run_details`: `tenant_id`, `run_id` (birincil anahtar), `steps` jsonb, `truncated`, `created_at`. `runs`'a bileşik yabancı anahtar, silinince CASCADE. Koşu başına tek satır |
| Yetki | RLS + FORCE, `USING` ve `WITH CHECK` politikası; `hisar_ro` ve `hisar_ops` kapalı; UPDATE yok. Yazan agent-service ve runs-worker, okuyan portal-api, hepsi `hisar_m_harness` rolüyle |
| Açık mıydı | `runs`'a `detail_on` sütunu: koşu başlarken kayıt açık mıydı. Açık ama satır yoksa ekranda "yazılamadı", kapalıysa Ayarlar'a yönlendiren cümle, süresi dolmuşsa "saklama süresi doldu" |
| Ne yazılır, satırda | Arama ifadesi, kod, bağlı sistem alanları, alt görev metni, alt asistana sorulan soru, dosya adı, tarayıcı adresi (yukarıdaki kuralla). Hepsi maskelenir |
| Ne yazılır, tıklayınca | Aşama 1'deki izin listesi. Hata iletisi de buraya girer ve maskelenir |
| Ne yazılmaz | Soru, cevap, sistem talimatı, plan ve bellek notu metni, düşünme metni |
| Kapsam | `portal` ve `task`. `eval`, `preview`, taslak, `embed`, `api`, `voice` yazılmaz; ekranda "bu kanalda komut kaydı tutulmaz" yazar |
| Mühürlü ajan | İçerik hiç yakalanmaz, yalnız ad ve sonuç. Karar yakalama anında; sonradan süzülmez. Kök mühürsüz, alt asistan mühürlüyse ona sorulan soru, iç adımlarının içeriği ve cevabı da yazılmaz (K11) |
| Taşıyıcı (K8) | İçerik `Step`'e konmaz; ayrı bir taşıyıcıda durur, checkpoint'e yalnız araç iletisinin `artifact`'ında ayrı anahtarla girer. API yanıtı, akış, webhook, `runs.output`, `runs.timeline`, thread dökümü ve görev dökümü değişmez. Yakalama kodu yeni dosyada (`tool_middleware.py` 394, `write_gate.py` 385 satır) |
| Maske | Yeni `POST /internal/mask-batch`; `/internal/mask` değişmez. Sıra: kes, `redact`, kişisel veri maskesi. Hepsi guard-service'te, tek yerde. Her değer (sayılar metne çevrilerek), dosya adı, belge başlığı, adres ve hata iletisi maskelenir |
| Alan adları (K7) | Kimlik biçiminde (harf, rakam, `_`, `-`, `.`; en çok 60 karakter) ve maskeden değişmeden geçen ad yazılır; ötekinin yerine "[alan]" |
| Parola (K4) | Adı sır anlatan alanın (`password`, `token`, `secret`, `api_key`, `parola`, `şifre` …) değeri hiç gönderilmez, "[gizlendi]" yazılır; ad listesi `hisar_core.log`'daki tek listedir. Geri kalan metin ve adreslerin sorgu değerleri `redact`'ten geçer. `redact` zararsız `code=` ve `state=` değerlerini de gizler; kabul |
| **Kırpma noktası (K6)** | Kesim **ham metinde**, maskeden **önce** yapılır; maskelenmiş uzunluğa hiç bakılmaz. Araçtan gelen metin, `step_args` ve `step_detail` kesmelerinden önce alınır. (1) Metin sınıra sığıyorsa kesilmez. (2) Sığmıyorsa sınır + 500 karakterlik pencere gönderilir; ilk kesim noktası sınırdır. (3) Nokta bir eşleşmenin içindeyse eşleşmenin başına çekilir; çakışan eşleşmelerde maskenin önceliği geçerlidir. (4) Nokta hâlâ bir sözcüğün ortasındaysa sözcüğün başına çekilir, 3 yinelenir. (5) Yalnız noktadan önceki ham metin maskelenir, gerisi atılır |
| Neden bu kural | Denetmenin kaygısı (pencerenin sonunda yarım e-posta): pencerenin sonu hiç yazılmaz, sınırdaki yarım sözcük de düşer. Güvenliğin kaygısı (maske kısaltınca kesimin hiçbir şey atmaması): kesim ham konuma göredir. Boşluk içeren eşleşmeler 500 karakterden kısa, boşluksuz olanları 4. adım yakalar. Yerelde 300–2.000 arasındaki her sınırda denendi: IBAN, kart, telefon, TC kimlik no ve e-posta dizilerinde yarım değer kalmadı |
| Toplu maskenin yükü (K5) | En kötü durum esas. İstekte en çok 20 metin ve 50.000 karakter, metin başına 2.500; fazlası ayrı istek. Metinler arasında olay döngüsü bırakılır; guard sürecinde aynı anda tek toplu maske; istek 5 sn, koşunun bütünü 30 sn. Hesap (yukarıdaki yerel ölçümle): metin başına en çok yaklaşık 70 ms, dolu istek 1,4 sn. **Eşik:** en kötü metinle dolu istek sürerken `/internal/check` boştaki süresinden en çok 200 ms uzun sürer |
| Maskeleme olmazsa | İsteklerden biri başarısızsa ya da süre dolarsa hiçbir içerik yazılmaz, yarım kayıt da yok |
| Gecikme | Koşu özeti bugünkü yerinde yazılır. Maske ve ayrıntı, cevap gittikten sonra süreç içi ayrı görevde: kapanışta kısa bekleme. İsteğin bağlamını (kullanıcı belirteci) taşımaz, yalnız günlük kimlikleriyle başlar. Bekleyen iş sayısı (32) ve toplam boyutu (4 milyon karakter) sınırlıdır; dolunca "yazılamadı" sayılır. Hata adaptörde sabit koda çevrilir; istisna metni ve gövde loglanmaz. Süreç düşerse ayrıntı kaybolur, ekran "yazılamadı" der |
| İzlenebilirlik | İçeriksiz sayaç `hisar_run_detail_total{outcome}` ve yazılamama oranı alarmı |
| Kurtarılan görev | Önceki adımların ayrıntısı bugünkü `artifact` yoluyla gelir; kayıt sonda bir kez yazılır |
| Onaydan sonra süren koşu | Kendi satırı, kendi ayrıntısı |
| Kısıtlar | `run_detail_enabled` (0/1, varsayılan 0), `run_detail_retention_days` (7–90, 30), `run_detail_text_chars` (200–2.000, 2.000; üst sınır K5'in yükünden), `run_detail_run_chars` (koşu toplamı, 60.000). İlk ikisi `TENANT_DECIDED`: operatör açamaz, süreyi uzatamaz |
| Kurulum anahtarı (soru 2) | `RUN_DETAIL_ENABLED`, varsayılan `false`. Okuyanlar: portal-api (`features.run_detail`; açma isteği `run_detail_disabled`), agent-service ve runs-worker (yazmaz), guard-service. Kapalıyken kart görünür, "bu kurulumda kapalı" yazar; var olan kayıtlar süresine kadar okunur |
| Guard belirteci | Web araması **ya da** bu anahtar açıksa `GUARD_TOKEN_AGENT` ve `GUARD_TOKEN_RUNS` açılışta zorunlu (`token_problems`) |
| DYS bağı | 7–90 için `TENANT_BOUNDS` gerekmez: o liste operatöre daha geniş değer vermek içindir. Burada sınır herkese geçerli olmalı, `BOUNDS` yeter. Kod bağımlılığı yok; ortak dosyalar (`catalog.py`, `limits.toml`, `access_map.py`, `settings-index.ts`, docs/11) yüzünden **DYS önce birleşir**, KAY main'i merge commit'iyle alır |
| Saklama | `HarnessRetention` günlük işi siler. Görev koşusunun kendisi `api_run_retention_days` (30) ile silindiği için ayrıntısı ondan uzun yaşamaz; docs/11'de ve Ayarlar kartında yazar |
| Kayıt kapatılınca | Yeni kayıt yok, var olanlar süresinde silinir (maket) |
| Sohbet silinince | Kurum kaydı kalır (onaylanan karar); koşu ile konuşma arasına bağ eklenmez |
| Kişi çıkarılınca (K9) | Silme işi önce kişinin koşu satırlarından kimliği kaldırır (satırlar kilitlenir), sonra **aynı satırların** ayrıntısını siler. Yazma işi koşu satırını kilitler, kimlik hâlâ duruyor mu ve kişi hâlâ üye mi (platform sözleşmesi) aynı işlemde bakar; değilse yazmaz. Böylece iki sırada da kayıt kalmaz. Koşu ya da kurum silindiyse yazma sessizce düşer. Kurum silinince CASCADE |
| İzinler | `analytics.run_detail.view` ve `analytics.run_detail.manage` ("Koşu ayrıntısı kaydını açar, saklama süresini değiştirir"); ikisi de başta yalnız sahip. `view`, `analytics.view`'u kapsar; `analytics.view` tek başına 403. `manage` `view`'u **kapsamaz**: ayarı açan, içeriği görmek zorunda değil. Hazır kurum rollerine eklenmez |
| Okuma ucu | `GET /usage/runs/{run_id}/detail`: izin → koşu bu kurumun mu (değilse 404) → denetim satırı `run.detail_viewed` (koşu kimliği; içerik yok) → içerik, aynı işlemde; denetim yazılamazsa içerik dönmez. Ekran arka planda yeniden istemez, bir açılış bir satır |
| Ayar uçları | `GET` ve `PUT /settings/run-detail`: açık mı, gün, alt ve üst sınır. Sohbet notu için `/tenants/me`'ye tek boole |
| Grup kısıtı (K10) | Ayrıntı, bakanın erişemediği bağlantının **sonucunu** ve koleksiyonun adlarını da gösterir. İzin açıklaması: "Koşu ayrıntısını görür (erişemediği bağlantı ve koleksiyonların içeriği dahil)" |

### Web sonucu nerede kesilir, nerede kesin değil
- **Kesin:** sağlayıcının verdiği sonuç, onu taşıyan üç yoldan (web araması, sonucu yeniden okuma, alt koşunun cevabı) iki kayda da yakalama anında girmez.
- **Kesin değil:** model, sonuçtaki bir başlığı ya da adresi kendi yazdığı metne alabilir: komut, bağlı sisteme giden alan, alt görev metni, dosya. Kod çıktısı da bunu geri basabilir. Bunlar süzülmez; süzmek model metnini kalıpla okumak olurdu (§6.1 Ç8). Cevabın kendisi de bugün kaynak adreslerini taşıyor ve sohbette saklanıyor.
- **Tarayıcı:** birebir aynı adres kesilir, modelin değiştirdiği adres kesilmez.
- **Kurumun kendi arama bağlantısı** (MCP ya da REST) Brave sonucu değildir; bağlı sistem gibi saklanır, koşulları kurumun sorumluluğundadır.
- Bu üç nokta Brave koşullarına göre hukuki yorum ister; Brave'e yazılırken birlikte sorulur.

### Etki haritası
| Ad | Tüketici | Adım |
|---|---|---|
| `runs.timeline` olayları | `RunEventOut`, `run-timeline.tsx` ve testi, `pg_run_stats.py` (yalnız `retry` okur, etkilenmez) | 1–4 |
| `RunEventOut.k` yeni değerleri | `enumMap(runEventOutKValues)`; önce ön yüz satırı (ADR-098 ek 3) | 1 → 2 |
| `RunTraceService.CHANNELS` | `/usage/runs`; `runs.ts` `CHANNELS` zaten yedi kanal | 2 |
| `StoredMessage`, konuşma yanıtı | `pg_conversations.py`, `_save`, `history_for_model`, proje sohbetleri; `turnsOf`, `chat-resume.fixture.ts` | 2, 4 |
| `steps.tsx` | Sohbet, deneme alanı, değerlendirme sonucu | 4 |
| `redact` | Bütün servislerin logları (yalnız daha çok gizler); `hisar_core` log testleri | 7 |
| `rules.py` | Yeni kesim işlevi; `evaluate_rules` ve `rule_spans` değişmez, geçit aynı | 7 |
| `ChatStep` | Başlık alanı: `agent_client.py`, `ChatStepOut`, `step_out`; API yanıtında çıkmaz | 2, 3 |
| `RUN_DETAIL_ENABLED` | Üç süreç ayarı, `compose.yml`, `.env.example`, docs/08 | 7, 8, 10 |
| `/internal/mask` | Değişmez; web araması testleri aynen geçer | 7 |
| Yeni izinler | `permissions.py`, `access_map.py`, `test_permissions.py`, Keycloak eşitlemesi, `permissions.ts`, `permission-labels.ts`, `locales/en` | 6, 7 |
| Yeni kısıtlar | `catalog.py`, `limits.toml`, docs/11, `limits_admin.py` grupları, `lib/limits/labels.ts`, `TENANT_LIMITS_DEFAULT` | 2, 6, 7 |
| `run_details`, `detail_on` | `test_module_roles.py`, tablo sahipliği testi, docs/02, ANAYASA §2 tablo listesi | 5, 8 |
| Geçmiş paneli metni | `conversation-bar.tsx`, `chat-header.tsx` ve İngilizceleri birlikte; `question-notice.ts` emsali | 11 |
| `evals/` | Yok: değerlendirme koşusu yazılmaz, araç davranışı değişmez | — |

### Adımlar
**Aşama 1**
1. **frontend-engineer:** `approval` ve `limit` olay satırları, yeni kısıt etiketi, çeviriler. Üründe görünmez; kaynaktan önce.
2. **platform-engineer:** göç 0140 (`conversation_messages` sütunları), kayıt (K1) ve okuma ucu, `ChatStep` başlık alanı, `conversation_steps_chars` (`limits.toml` satırı ve üretilen tipler "Bağlı dosya:"), `RunEventOut` ve kişi alanları, kanal listesi, `main.py` ve `access_map.py` aynı commit'te; docs/02, 03, 11. Yeni yanıt alanları varsayılan değersiz `T | None`.
3. **agent-engineer:** iz zenginleştirme, adım kimliği, tavan, sınır kancası, iptalde adımlar, doküman başlıkları, onaylayanın okunması; docs/07. **2'den sonra:** şema bilmeden yeni olay yazılırsa koşu ekranı 500 verir.
4. **frontend-engineer:** ortak adım satırı (`components/shared`; önce davranışsız taşıma commit'i), koşu ekranı, eski sohbet adımları, docs/10. Sonda Aşama 1 teslim kapısı.

**Aşama 2** (Aşama 1 tesliminden hemen sonra)

5. **Belge (TL onaylı ayrı commit):** ANAYASA §7.7 ve §2 tablo satırı, ADR-112, eski ADR'lere ekler. ADR-032 ve ADR-107 ekleri Aşama 1'i de bağladığından **adım 2'den önce** girer.
6. **frontend-engineer:** iki izin, kısıt etiketleri, hata metinleri. Bilinen kırmızı: `test_frontend_permission_list_matches_catalog`, adım 7'ye kadar (PPY emsali); 6 ve 7 birlikte push edilir.
7. **platform-engineer:** izinler ve erişim haritası, dört kısıt ("Bağlı dosya:" `limits.toml`), `redact` adları, kesim işlevi, toplu maske ucu ve yük testi, guard belirteç koşulu, kurulum anahtarı (portal ve guard), ayar uçları, `/tenants/me` alanı; docs/03, 11.
8. **agent-engineer (göç başı):** göç 0141 (`run_details`, `runs.detail_on`), yakalama (yeni dosya), maske istemcisi, arka planda yazma, kurulum anahtarı, saklama, kişi silme, okuma adaptörü, sayaç; docs/02, 07.
9. **platform-engineer:** ayrıntı ucu ve denetim satırı, `access_map.py` aynı commit'te.
10. **devops:** `RUN_DETAIL_ENABLED` (`compose.yml`, `.env.example`), web araması kapalıyken guard bağlantısının doğrulanması, alarm kuralı, docs/08 (açma adımı: önce hukuk metni).
11. **frontend-engineer:** koşu ekranında içerik, Ayarlar kartı ve arama kaydı, sohbet notu ve geçmiş paneli metni, docs/10.
12. **test-engineer:** e2e metinleri. E2E koşulmaz. Sonda Aşama 2 teslim kapısı.

Göç numaraları commit anında güncel başa bağlanır; aynı anda tek göç yazarı.

### Güvenlik görüşü (veto alanı: içerik kaydı, yetki, kişisel veri)
Tasarım: ŞARTLI UYGUN, veto yok. K1–K3 Aşama 1'in, K4–K12 Aşama 2'nin görev özetine girer; K4, K5, K6 ve K8 karşılanmazsa teslimde vetodur. Teslimde her aşama ayrı bakılır; görüşün "Teslimde doğrulanacaklar" listesinin 13 maddesi Doğrulama'nın parçasıdır. Ana noktalar:
1. Maskeleme hatasında, süre aşımında ve kırpma kenarında ham metin tabloya, loga, metriğe, DBOS'a, yanıta ya da `runs.output`'a girmiyor.
2. Okuma: izin, kurum sınırı (başka kurumun koşusu 404), denetimsiz okuma yok, `analytics.view` tek başına yetmiyor.
3. Kaydı yalnız kurum açabiliyor; operatör açamıyor ve süreyi uzatamıyor.
4. Mühürlü ajan içeriği hiçbir kanalda yazılmıyor.
5. `mask-batch` yalnız iki iç çağırana açık, metin ve sayı sınırlı.
6. Kişi, kurum ve süre silmeleri çalışıyor; rol ve RLS testleri yeni tabloyu kapsıyor.
7. Aşama 1: konuşma adımlarını yalnız sahibi okuyor; koşu ekranında kişi adı `hisar_ro`'ya açılmıyor.

`public-api-engineer`: gerekmez, dış uç değişmez. `ai-quality`: gerekmez, set, eşik ve model metni değişmez.

### Belge taslakları (adım 5, TL onayıyla)
**ANAYASA §7.7** (kalın bölüm yeni):
> 7. **İçerik loglanmaz.** Prompt, araç çıktısı, doküman metni varsayılan olarak log ve metriğe girmez. **Bu yasak, kurumun kendi verisi olarak kiracı tablosunda tutulan içeriği (ör. konuşma, koşu ayrıntısı kaydı) kapsamaz; yeni bir içerik kaydı ADR, saklama süresi ve erişim kuralı olmadan açılmaz.**

**ANAYASA §2, harness satırı** (yalnız iki ekleme): sorumluluk sütununda "web araması sayacı (ADR-107)"den sonra
> , koşu ayrıntısı kaydı (kurum açarsa, maskeli; ADR-112)

ve tablo sütununda `web_search_usage`'dan sonra
> `run_details`

**ADR-112 — Koşu ayrıntısı kaydı (KAY, 2026-12-30):**
> **Sorun.** Kurum, asistanın geçmişte ne yaptığını denetleyemiyordu: koşu izi yalnız araç adını ve sonucunu taşıyordu.
> **Karar.** (1) Koşu özeti içeriksiz kalır; iç adım, onay, dosya sayısı ve sınır olayı eklenir. (2) İçerik ayrı tabloda (`run_details`): kurum açarsa, maskelenmiş, kırpılmış, 7–90 gün (varsayılan 30), yalnız çalışanın portal sohbeti ve görevi için. (3) Soru ve cevap yazılmaz. (4) Okuma ayrı izinle, başta yalnız kurum sahibi; her açılış denetim kaydında. (5) Maskelenemeyen içerik yazılmaz; kayıt hatası koşuyu etkilemez. (6) Çalışan sohbetini silince kurum kaydı süresine kadar kalır; kişi kurumdan çıkınca silinir. (7) Kullanıcının kendi adımları konuşmasıyla saklanır ve onunla silinir; yöneticiye açılmaz. (8) İki kayıtta da web aramasının yalnız sorgusu ve sonuç sayısı, dokümanın yalnız dosya adı ve başlığı durur; alt görevin ve alt asistanın toplu cevabı yazılmaz. (9) Parola ve anahtarlar `hisar_core.log.redact` ile gizlenir. (10) Görev koşusunun ayrıntısı, koşunun kendisinden (`api_run_retention_days`, varsayılan 30 gün) uzun yaşamaz. (11) Kurulum anahtarı `RUN_DETAIL_ENABLED` varsayılan kapalıdır; çalışan bilgilendirme metni hazır olmadan açılmaz.
> **Sınır.** Maske desen tabanlıdır: serbest metindeki ad ve alışılmadık biçimde yazılmış parola kaçabilir. Model, web sonucundaki bir başlığı ya da adresi kendi yazdığı metne almışsa süzülmez. Komut ve arama, sorulanı dolaylı gösterebilir; kurum çalışanını bilgilendirir.
> **Reddedilen.** Checkpoint geçmişini saklamak (maskesiz, bütün konuşma); içeriği `runs.timeline`'a yazmak (okuyanı geniş); soru ve cevabı göstermek; web sonuçlarını saklamak (sağlayıcı koşulu).
> **Geri dönüş koşulu.** `RUN_DETAIL_ENABLED=false` yeni kaydı bütün kurumlarda durdurur; var olanlar süresinde silinir. Maskeden kaçan içerik görülürse, yazılamama oranı alarmı sürerse ya da toplu maske koruma denetimini yavaşlatırsa anahtar kapatılır. Tablo ancak ayrı göçle kaldırılır.

**Ekler (her biri kendi ADR'sine):**
> **ADR-031 karar 2 → ADR-112.** Koşu özeti içeriksiz kalır. Araç girdisi ve sonucunun başı, kurum açarsa ayrı kayıtta ve ayrı izinle görülebilir. Koşuyu başlatan kişi ve onaylayan koşu ekranında görünür.
> **ADR-050 › Reddedilenler → ADR-112.** Koşu izine girdi ve çıktı yine konmaz; ayrı, maskeli kayıt açılabilir.
> **ADR-032 karar 1 eki.** Konuşma iletisi, cevabın araç adımlarını da taşır; görme, silme ve saklama kuralı konuşmanınkidir. Doküman adımında yalnız dosya adı ve başlık, web araması adımında yalnız sorgu ve sonuç sayısı saklanır.
> **ADR-107 karar 4 eki.** Web aramasının sonucu (başlık, adres, özet) konuşma adımlarına ve koşu ayrıntısı kaydına yazılmaz; yalnız sorgu ve sonuç sayısı yazılır, koşu ayrıntısında sorgu maskelidir. Bugünkü checkpoint kuralı değişmez. Brave'den yazılı saklama hakkı alınırsa bu ek yeniden değerlendirilir.

ADR-033 ve ADR-036 değişmez. Sayfa 1'deki soru 1'de alternatif seçilirse metin değişmez (hak gelene kadar öneri geçerli). Soru 2'de alternatif seçilirse karar 11, geri dönüş koşulu ve kurulum anahtarı işleri düşer.

### Doğrulama
- **Aşama 1, birim ve sözleşme:** alt görevin iç adımları; 200 tavanında onay, sınır ve son olay kalır, düşen sayı doğru; aynı çağrıyı iki katman reddedince bir kez sayılır; kökte, alt görevde ve tarayıcı sınırında reddedilen çağrı sayılır, yürütülen sayılmaz; onay, ret, dört göz onaylayanı; durdurulan ve hata veren koşuda adımlar; yedi kanal süzgeci; kişi çıkarılınca ad yok.
- **Kendi sohbeti:** kayıt, okuma, başkasına ve yöneticiye 404, sohbet silinince ve saklama dolunca yok, toplam tavan, mühürlü ajan, NUL içeren çıktıda soru ve cevabın kaydedildiği, web başlığı ve adresinin (doğrudan, yeniden okuma ve alt görev yoluyla) ve doküman metninin bulunmadığı, adımların modele giden geçmişe girmediği.
- **Aşama 2:** kapalıyken satır yok; açıkken yalnız iki kanalda var; TC kimlik no, IBAN, kart, telefon ve e-posta girdi, iç alan, sayı ve sonuçta maskeli; güvenliğin parola örnekleri ve Türkçe adlar; veri taşıyan alan adı; web sonucunun üç yolu; guard kapalı, yavaş ya da bozuk yanıtta içerik yok, cevap ve koşu özeti var; cevap maskeyi beklemez; kurtarılan görevde tek kayıt; log, metrik ve DBOS tablolarında içerik yok; K8'deki yedi çıkış yolu değişmemiş; bekleyen iş sınırı.
- **Kırpma noktası:** güvenliğin örneği (2.500 karakter IBAN'lı metin, maskelenince 1.221), denetmenin örneği (4.480 karakter, maskelenince 1.400, sonda yarım e-posta); IBAN, kart, telefon, TC kimlik no, e-posta ve bunların karışımı için sınırın her konumunda yarım değer yok; ardışık IBAN listesinde içerik tümüyle kaybolmaz.
- **Yük:** K5 eşiği, en kötü metinle dolu istekle.
- **Yarış:** kişi silme ile yazmanın iki sırası; koşu çıkarmadan sonra biterse kayıt yok.
- **Yetki:** sahip, yönetici, üye, yalnız `view` ve yalnız `manage` taşıyan özel rol; denetim satırı; kurulum anahtarı kapalıyken açma reddi; operatörün yazması 403; başka kurum 404.
- **Silme:** 7, 30, 90 gün; süre kısaltılınca eski kayıt; kişi, koşu ve kurum silme; RLS, `hisar_ro` ve göç geri alma.
- **Ekran (vitest):** kayıt açık, kapalı, yazılamadı, süresi doldu, izin yok, kapsam dışı kanal; süzgeçler; klavye. Tarayıcıda üç ekran açık / koyu, geniş / telefon.
- Her aşama sonunda tek tam koşu. Sunucuda model ölçümü yok; TL isterse kurulumdan sonra bir gerçek koşuyla elle bakış.

### İzleme
| İstek | Madde |
|---|---|
| "hangi aracı çağırdı" | Kabul 1, 3 |
| "ne yaptı izlenebilmeli" · "web de ne aradı" | Kabul 4–6 |
| "geçmişe dönük kontrolde" | Kabul 4 ve 6, onaylanan üç karar |
| Maketin üçüncü ekranı | Kabul 2 |
| Kanal süzgeci hatası | Kabul 3 |
| Tasarım kapısı bulgu 1, 2 | Soru 1; izin listesi; ADR-032 ve ADR-107 ekleri |
| Denetmenin 10 küçüğü | Kararlar, hazır çözüm notu, adım 7, etki haritası (`chat-header.tsx`), Ayarlar kartı |
| Security K1–K12 | Kararlar (numarasıyla), Doğrulama |
| Hukuk metni kararı | Soru 2 |
