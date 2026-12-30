# KAY — Koşu ayrıntısı: asistanın hangi aracı çağırdığı ve ne yaptığı geçmişe dönük izlenir

**Durum: sürüm 1 (2026-12-30). TL maketi, planı, üç sorunun önerisini, §7.7 cümlesini, ADR-112'yi ve ADR eklerini onayladı ("uygun"). Tasarım kapısı bekliyor; kod yok.**

## Sayfa 1 — TL için

**İstek (aynen):** "analitk te koşuların detayı yok , onun da olması gerekir geçmişe dönük kontrolde onun detayı da yazmalı, hangi aracı çağırdı ne yaptı izlenebilmeli" · "ya tamam bunlar var zaten , ama ne yaptığının detayı yok web de ne aradı onu göstermek gerekir mi onu soruyorum"
**Onaylı maket:** `.claude/worktrees/_maketler/src/kosu-detay.html` (depoda değil).
**Onaylanan kararlar:** ne aradığı ve ne çalıştırdığı satırda, sonuç tıklayınca · kurum açar, başta kapalı · ayrı izin, başta yalnız kurum sahibi, her açılış denetim kaydında · 30 gün, 7–90 arası ayarlanır · numara ve e-posta maskelenir, kaçabilecekler ekranda yazar · soru ve cevap gösterilmez, yalnız sonraki koşular.

**Aşama 1: adımlar görünür (içeriksiz) ve herkes kendi eski sohbetinde adımlarını bulur**
1. Analitik › Koşular'da bir koşu: kim başlattı, yüklenen skill, alt görevin iç adımları, onay kararı ve onaylayan, üretilen dosyanın sayısı ve türü, sınıra takılan çağrı. "Hepsi / Araçlar / Sorunlar" süzgeci çalışır.
2. Kullanıcı eski sohbetini açınca "5 adım · 41 sn" satırını görür, tıklayınca adımlar açılır. Yalnız kendisi görür, sohbeti silince silinir. Kurumun kaydı kapalıyken de çalışır. Maskelenmez: kendi verisidir, sohbetin kendisi gibi saklanır.
3. Durdurulan koşuda o ana kadarki adımlar da görünür (bugün kayboluyor). "Görev" ve "Sesli görüşme" süzgeci artık hata vermez.

**Aşama 2: ne yaptı (asıl istenen)**
4. Kurum sahibi Ayarlar'dan kaydı açar. Ondan sonraki koşularda aranan metin, komut, bağlı sisteme giden bilgi ve alt görev metni satırda; sonuç "Sonuç" ya da "Bulunanlar"a tıklayınca görünür.
5. Maskelenemeyen hiçbir metin yazılmaz. Kayıt yazılamazsa cevap etkilenmez, gecikmez; ekranda "bu koşunun komut kaydı yazılamadı" çıkar.
6. İzni olmayan yönetici Aşama 1'deki ekranı görür. Süre dolunca kayıt silinir.

**Sıra:** Aşama 1 tek başına isteği karşılamaz ("web'de ne aradı" hâlâ görünmez). Bu yüzden iki aşama birlikte onaylanır, Aşama 2 Aşama 1'in tesliminden hemen sonra başlar.
**Riskli alan:** kişisel veri, yetki ve yeni içerik kaydı (güvenlik görüşü zorunlu). Dış API değişmez.
**Yayından önce senin işin:** çalışan bilgilendirme metni için hukuk görüşü. Aşama 2 sunucuya kurulabilir ama kayıt, metin hazır olmadan açılmaz.
**Kapsam dışı:** soru ve cevabı yöneticiye göstermek, geçmiş koşulara ayrıntı eklemek, kayıtları dışa aktarmak.

**TL'ye sorular (üçünde de öneri onaylandı, 2026-12-30)**
1. **Çalışan sohbetini silerse kurumun koşu kaydı da silinsin mi?** Öneri: hayır, süresi dolunca silinsin; yoksa kontrol edilecek kişi izi kendisi silebilir. Kişi kurumdan çıkarılınca kaydı hemen silinir. Alternatif: sohbetle birlikte silinsin.
2. **Komut kaydı hangi koşuları kapsasın?** Öneri: çalışanların portal sohbeti ve görevleri. Web sitendeki gömülü pencere, API, sesli görüşme ve telefon Aşama 1'deki gibi içeriksiz kalır: orada konuşan, senin bilgilendiremeyeceğin dış kişi olabilir. Alternatif: hepsi.
3. **Kayıt açıkken çalışana sohbette not çıksın mı?** Bugün geçmiş panelinde "Sohbetlerini yalnızca sen görürsün; kurum yöneticisi de göremez" yazıyor; kayıt açılınca bu eksik kalır. Öneri: evet, şu not: "Kurumun, asistanların çalıştırdığı komut ve aramaları maskeleyerek denetim için saklıyor; sorun ve cevabın gösterilmez." Alternatif: not yok, bilgilendirme kuruma kalır.

**Onayına sunulan anayasa cümlesi (§7.7'nin sonuna):** "Bu yasak, kurumun kendi verisi olarak kiracı tablosunda tutulan içeriği (konuşma, koşu ayrıntısı kaydı) kapsamaz; yeni bir içerik kaydı ADR, saklama süresi ve erişim kuralı olmadan açılmaz."

**Makete göre zorunlu farklar**
- Ayarlar'da "Güvenlik ve veri" bölümü yok; kart **Kurum** bölümüne girer.
- Onaydan önceki ve sonraki kısım ayrı iki koşudur. Birincisi "onay bekliyor" ile biter, ikincisi "Yazma işlemi onaylandı" ile başlar; maketteki gibi tek listede olmaz.
- Doküman ve web aramasında "Bulunanlar" yalnız ad ve başlıktır; doküman metni kaydedilmez.
- Canlı cevaptaki adım listesi de aynı görünüme geçer; yoksa aynı sohbet yeniden açılınca farklı görünürdü.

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
| Aç / kapat ve gün | Yeni ayar tablosu; `LimitsService.change(within_bounds=True)` | İkincisi: `limit.changed` denetimi ve kurum kararı (`TENANT_DECIDED`) hazır, web araması emsali |
| Kullanıcının kendi adımları | Aşama 2 tablosu; konuşma iletisi | İkincisi: sahiplik, silme ve saklama konuşmayla birlikte hazır |

### Kararlar — Aşama 1
| Konu | Karar |
|---|---|
| Zaman çizelgesi | Var olan `tool` olayına içeriksiz alanlar: iç adımlar (ad, sonuç, süre, sayı), kodun dili, dosyaların sayısı, türü ve toplam boyutu. Yeni iki olay türü: `approval` (işlem kimliği, karar, araç) ve `limit` (araç, yapılmayan çağrı sayısı). İç adımlar da 200 tavanına sayılır |
| Dosya adı | İçerik sayılır; Aşama 1'de yok |
| Kişi ve onaylayan | Ad çizelgeye yazılmaz (`hisar_ro` okuyor). Okurken `user_subject` ve `mcp_pending_actions` üzerinden bulunur, `analytics.view` ile gösterilir. Bugün kişi kullanım raporu da bu izinle ad gösteriyor. Kişi çıkarılmışsa "Kişi bilgisi yok" |
| Durdurulan koşu | `_record` iptalde de birikmiş sonucu alır |
| Kanal süzgeci | Liste `Channel`'dan gelir, ikinci kopya kalkar |
| Kendi eski sohbeti | `conversation_messages`'a üç sütun: adımlar (jsonb), adım sayısı, süre. Yalnız cevap satırında; canlıda gösterilen adımın aynısı, maskesiz. Mühürlü ajanınki canlıda da ayıklanmış gelir |
| Okuma | Konuşma yanıtı yalnız sayı ve süreyi taşır; adımlar tıklanınca `GET /conversations/{id}/messages/{seq}/steps` ile gelir (100 iletili sohbet şişmesin). Sahibi olmayana 404 |
| Boyut | `conversation_steps_chars` (öneri 60.000, 0 = saklama). Aşılırsa önce sonuçlar, sonra girdiler düşer; adlar kalır |
| Modele etkisi | Adımlar geçmişe, özete ve modele hiç girmez (testli). Modele metin eklenmez, model çıktısı okunmaz (§6.1 Ç8) |
| Eski iletide uyarılar | "Hesabını bağla" düğmesi ve bağlı sistem uyarı şeridi yalnız canlı cevapta |
| Önceki sohbetler | Adım satırı çıkmaz |

### Kararlar — Aşama 2
| Konu | Karar |
|---|---|
| Tablo | harness'ta `run_details`: `tenant_id`, `run_id` (birincil anahtar), `steps` jsonb, `truncated`, `created_at`. `runs`'a bileşik yabancı anahtar, silinince CASCADE. Koşu başına tek satır |
| Yetki | RLS + FORCE, `USING` ve `WITH CHECK` politikası; `hisar_ro` ve `hisar_ops` kapalı; UPDATE yok. Yazan agent-service ve runs-worker, okuyan portal-api, hepsi `hisar_m_harness` rolüyle |
| Açık mıydı | `runs`'a `detail_on` sütunu: koşu başlarken kayıt açık mıydı. Açık ama satır yoksa ekranda "yazılamadı", kapalıysa Ayarlar'a yönlendiren cümle, süresi dolmuşsa "saklama süresi doldu" |
| Ne yazılır, satırda | Arama ifadesi, kod, bağlı sistem alanları, alt görev metni, alt asistana sorulan soru, dosya adı, tarayıcı adresi |
| Ne yazılır, tıklayınca | Kod çıktısı, bağlı sistem ve öteki araç sonucunun başı. Doküman ve web aramasında yalnız ad ve başlık listesi; yapılandırılmış sonuçtan alınır, metinden ayrıştırılmaz |
| Ne yazılmaz | Soru, cevap, sistem talimatı, plan ve bellek notu metni, düşünme metni |
| Kapsam | Soru 2'ye göre: `portal` ve `task`. `eval`, `preview`, taslak, `embed`, `api`, `voice` yazılmaz; ekranda "bu kanalda komut kaydı tutulmaz" yazar |
| Mühürlü ajan | İçerik hiç yakalanmaz, yalnız ad ve sonuç. Karar yakalama anında; sonradan süzülmez |
| Maske | Yeni `POST /internal/mask-batch` (en çok 50 metin, metin başına en çok 4.500 karakter; çağıranları bugünkü iki servis). `/internal/mask` değişmez. Anahtar adları hariç her değer, sayılar da metne çevrilerek maskelenir |
| Kırpma kenarı | Metin payla maskelenir, sonra pay atılır; sınırda yarım kalan bir numara maskesiz yazılamaz (testli) |
| Maskeleme olmazsa | Hiçbir içerik yazılmaz, yarım kayıt da yok |
| Gecikme | Koşu özeti bugünkü yerinde yazılır. Maske ve ayrıntı, cevap gittikten sonra süreç içi ayrı görevde: sınırlı eşzamanlılık, süre sınırı, kapanışta kısa bekleme. Kuyruğa verilmez; ham içerik DBOS tablolarına yazılırdı. Süreç düşerse ayrıntı kaybolur, ekran "yazılamadı" der |
| İzlenebilirlik | İçeriksiz sayaç `hisar_run_detail_total{outcome}` ve yazılamama oranı alarmı |
| Kurtarılan görev | Önceki adımların ayrıntısı bugünkü `artifact` yoluyla gelir; kayıt sonda bir kez yazılır |
| Onaydan sonra süren koşu | Kendi satırı, kendi ayrıntısı |
| Kısıtlar | `run_detail_enabled` (0/1, varsayılan 0), `run_detail_retention_days` (7–90, 30), `run_detail_text_chars` (200–4.000, 2.000), `run_detail_run_chars` (koşu toplamı, 60.000). İlk ikisi `TENANT_DECIDED`: operatör açamaz, süreyi uzatamaz |
| DYS bağı | 7–90 için `TENANT_BOUNDS` gerekmez: o liste operatöre daha geniş değer vermek içindir. Burada sınır herkese geçerli olmalı, `BOUNDS` yeter. Kod bağımlılığı yok; ortak dosyalar (`catalog.py`, `limits.toml`, `access_map.py`, `settings-index.ts`, docs/11) yüzünden **DYS önce birleşir**, KAY main'i merge commit'iyle alır |
| Saklama | `HarnessRetention` günlük işi siler. Görev koşusunun kendisi `api_run_retention_days` (30) ile silindiği için ayrıntısı ondan uzun yaşamaz; docs/11'e yazılır |
| Kayıt kapatılınca | Yeni kayıt yok, var olanlar süresinde silinir (maket) |
| Sohbet silinince | Soru 1 önerisiyle kurum kaydı kalır; koşu ile konuşma arasına bağ **eklenmez**. Alternatif seçilirse konuşma kimliği sütunu ve `conversations`'tan yeni silme olayı gerekir |
| Kişi çıkarılınca | `platform.user_removed` işleminde, `user_subject` boşaltılmadan önce o kişinin ayrıntı satırları silinir. Kurum silinince CASCADE |
| İzinler | `analytics.run_detail.view` ("Koşu ayrıntısını görür") ve `analytics.run_detail.manage` ("Koşu ayrıntısı kaydını açar, saklama süresini değiştirir"); ikisi de başta yalnız sahip. `view`, `analytics.view`'u kapsar. `manage` `view`'u **kapsamaz**: ayarı açan, içeriği görmek zorunda değil. Hazır kurum rollerine eklenmez |
| Okuma ucu | `GET /usage/runs/{run_id}/detail`: izin → denetim satırı `run.detail_viewed` (koşu kimliği; içerik yok) → içerik, aynı işlemde; denetim yazılamazsa içerik dönmez. Ekran arka planda yeniden istemez, bir açılış bir satır |
| Ayar uçları | `GET` ve `PUT /settings/run-detail`: açık mı, gün, alt ve üst sınır. Sohbet notu için `/tenants/me`'ye tek boole |
| Grup kısıtı | Ayrıntı, bakanın erişemediği koleksiyonun ya da bağlantının adını gösterebilir. Sahip zaten hepsini görür; izin özel role verilirken bu, izin açıklamasında ve docs/10'da yazar |
| Gösterim | Bütün içerik düz metin; HTML, markdown ve bağlantı çizilmez |

### Etki haritası
| Ad | Tüketici | Adım |
|---|---|---|
| `runs.timeline` olayları | `RunEventOut`, `run-timeline.tsx` ve testi, `pg_run_stats.py` (yalnız `retry` okur, etkilenmez) | 1–4 |
| `RunEventOut.k` yeni değerleri | `enumMap(runEventOutKValues)`; önce ön yüz satırı (ADR-098 ek 3) | 1 → 2 |
| `RunTraceService.CHANNELS` | `/usage/runs`; `runs.ts` `CHANNELS` zaten yedi kanal | 2 |
| `StoredMessage`, konuşma yanıtı | `pg_conversations.py`, `_save`, `history_for_model`, proje sohbetleri; `turnsOf`, `chat-resume.fixture.ts` | 2, 4 |
| `steps.tsx` | Sohbet, deneme alanı, değerlendirme sonucu | 4 |
| `/internal/mask` | Değişmez; web araması testleri aynen geçer | 7 |
| Yeni izinler | `permissions.py`, `access_map.py`, `test_permissions.py`, Keycloak eşitlemesi, `permissions.ts`, `permission-labels.ts`, `locales/en` | 6, 7 |
| Yeni kısıtlar | `catalog.py`, `limits.toml`, docs/11, `limits_admin.py` grupları, `lib/limits/labels.ts`, `TENANT_LIMITS_DEFAULT` | 2, 6, 7 |
| `run_details`, `detail_on` | `test_module_roles.py`, tablo sahipliği testi, docs/02, ANAYASA §2 tablo listesi | 5, 8 |
| Geçmiş paneli metni | `conversation-bar.tsx`, `question-notice.ts` emsali | 11 |
| `evals/` | Yok: değerlendirme koşusu yazılmaz, araç davranışı değişmez | — |

### Adımlar
**Aşama 1**
1. **frontend-engineer:** `approval` ve `limit` olay satırları, yeni kısıt etiketi, çeviriler. Üründe görünmez; kaynaktan önce.
2. **platform-engineer:** göç 0140 (`conversation_messages` sütunları), kayıt ve okuma ucu, `conversation_steps_chars` (`limits.toml` satırı ve üretilen tipler "Bağlı dosya:"), `RunEventOut` ve kişi alanları, kanal listesi, `main.py` ve `access_map.py` aynı commit'te; docs/02, 03, 11. Yeni yanıt alanları varsayılan değersiz `T | None`.
3. **agent-engineer:** iz zenginleştirme, sınır kancası, iptalde adımlar, onaylayanın okunması; docs/07. **2'den sonra:** şema bilmeden yeni olay yazılırsa koşu ekranı 500 verir.
4. **frontend-engineer:** ortak adım satırı (`components/shared`; önce davranışsız taşıma commit'i), koşu ekranı, eski sohbet adımları, docs/10. Sonda Aşama 1 teslim kapısı.

**Aşama 2** (Aşama 1 tesliminden hemen sonra)

5. **Belge (TL onaylı ayrı commit):** ANAYASA §7.7 ve §2 tablo satırı, ADR-112, eski ADR'lere ekler.
6. **frontend-engineer:** iki izin, kısıt etiketleri, hata metinleri. Bilinen kırmızı: `test_frontend_permission_list_matches_catalog`, adım 7'ye kadar (PPY emsali); 6 ve 7 birlikte push edilir.
7. **platform-engineer:** izinler ve erişim haritası, dört kısıt ("Bağlı dosya:" `limits.toml`), toplu maske ucu, ayar uçları, `/tenants/me` alanı; docs/03, 11.
8. **agent-engineer (göç başı):** göç 0141 (`run_details`, `runs.detail_on`), yakalama, maske istemcisi, arka planda yazma, saklama, kişi silme, okuma adaptörü, sayaç; docs/02, 07.
9. **platform-engineer:** ayrıntı ucu ve denetim satırı, `access_map.py` aynı commit'te.
10. **devops:** guard adresi ve belirteci web araması kapalıyken de iki servise ulaşıyor mu (belirteç kasada ikisine de tanımlı), alarm kuralı, docs/08.
11. **frontend-engineer:** koşu ekranında içerik, Ayarlar kartı ve arama kaydı, sohbet notu ve geçmiş paneli metni (soru 3), docs/10.
12. **test-engineer:** e2e metinleri. E2E koşulmaz. Sonda Aşama 2 teslim kapısı.

Göç numaraları commit anında güncel başa bağlanır; aynı anda tek göç yazarı.

### Güvenlik görüşü (veto alanı: içerik kaydı, yetki, kişisel veri)
Tasarımda iki aşama birlikte, teslimde her aşama ayrı. Bakılacaklar:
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
> 7. **İçerik loglanmaz.** Prompt, araç çıktısı, doküman metni varsayılan olarak log ve metriğe girmez. **Bu yasak, kurumun kendi verisi olarak kiracı tablosunda tutulan içeriği (konuşma, koşu ayrıntısı kaydı) kapsamaz; yeni bir içerik kaydı ADR, saklama süresi ve erişim kuralı olmadan açılmaz.**

**ADR-112 — Koşu ayrıntısı kaydı (KAY, 2026-12-30):**
> **Sorun.** Kurum, asistanın geçmişte ne yaptığını denetleyemiyordu: koşu izi yalnız araç adını ve sonucunu taşıyordu.
> **Karar.** (1) Koşu özeti içeriksiz kalır; iç adım, onay, dosya sayısı ve sınır olayı eklenir. (2) İçerik ayrı tabloda (`run_details`): kurum açarsa, maskelenmiş, kırpılmış, 7–90 gün (varsayılan 30), yalnız çalışanın portal sohbeti ve görevi için. (3) Soru ve cevap yazılmaz. (4) Okuma ayrı izinle, başta yalnız kurum sahibi; her açılış denetim kaydında. (5) Maskelenemeyen içerik yazılmaz; kayıt hatası koşuyu etkilemez. (6) Çalışan sohbetini silince kurum kaydı süresine kadar kalır; kişi kurumdan çıkınca silinir. (7) Kullanıcının kendi adımları konuşmasıyla saklanır ve onunla silinir; yöneticiye açılmaz.
> **Sınır.** Maske desen tabanlıdır: serbest metindeki ad ve koda yazılmış parola kaçabilir. Komut ve arama, sorulanı dolaylı gösterebilir; kurum çalışanını bilgilendirir.
> **Reddedilen.** Checkpoint geçmişini saklamak (maskesiz, bütün konuşma); içeriği `runs.timeline`'a yazmak (okuyanı geniş); soru ve cevabı göstermek.

**Ekler (her biri kendi ADR'sine):**
> **ADR-031 karar 2 → ADR-112.** Koşu özeti içeriksiz kalır. Araç girdisi ve sonucunun başı, kurum açarsa ayrı kayıtta ve ayrı izinle görülebilir. Koşuyu başlatan kişi ve onaylayan koşu ekranında görünür.
> **ADR-050 › Reddedilenler → ADR-112.** Koşu izine girdi ve çıktı yine konmaz; ayrı, maskeli kayıt açılabilir.
> **ADR-032 karar 1 eki.** Konuşma iletisi, cevabın araç adımlarını da taşır; görme, silme ve saklama kuralı konuşmanınkidir.

ADR-033 ve ADR-036 değişmez. Soru 1 ya da 2'de alternatif seçilirse ADR-112 karar 2 ve 6 buna göre yazılır.

### Doğrulama
- **Aşama 1, birim ve sözleşme:** alt görevin iç adımları; 200 tavanı; kökte, alt görevde ve tarayıcı sınırında reddedilen çağrı sayılır, yürütülen sayılmaz; onay, ret, dört göz onaylayanı; durdurulan ve hata veren koşuda adımlar; yedi kanal süzgeci; kişi çıkarılınca ad yok.
- **Kendi sohbeti:** kayıt, okuma, başkasına ve yöneticiye 404, sohbet silinince ve saklama dolunca yok, toplam tavan, mühürlü ajan, adımların modele giden geçmişe girmediği.
- **Aşama 2:** kapalıyken satır yok; açıkken yalnız iki kanalda var; TC kimlik no, IBAN, kart, telefon ve e-posta girdi, iç alan, sayı ve sonuçta maskeli; kırpma kenarı; guard kapalı, yavaş ya da bozuk yanıtta içerik yok, cevap ve koşu özeti var; cevap maskeyi beklemez; kurtarılan görevde tek kayıt; log ve metrikte içerik yok.
- **Yetki:** sahip, yönetici, üye, yalnız `view` ve yalnız `manage` taşıyan özel rol; denetim satırı; operatörün yazması 403; başka kurum 404.
- **Silme:** 7, 30, 90 gün; süre kısaltılınca eski kayıt; kişi, koşu ve kurum silme; RLS, `hisar_ro` ve göç geri alma.
- **Ekran (vitest):** kayıt açık, kapalı, yazılamadı, süresi doldu, izin yok, kapsam dışı kanal; süzgeçler; klavye. Tarayıcıda üç ekran açık / koyu, geniş / telefon.
- Her aşama sonunda tek tam koşu. Sunucuda model ölçümü yok; TL isterse kurulumdan sonra bir gerçek koşuyla elle bakış.

### İzleme
| İstek | Madde |
|---|---|
| "hangi aracı çağırdı" | Kabul 1, 3 |
| "ne yaptı izlenebilmeli" · "web de ne aradı" | Kabul 4–6 |
| "geçmişe dönük kontrolde" | Kabul 4 ve 6, soru 1 |
| Maketin üçüncü ekranı | Kabul 2 |
| Kanal süzgeci hatası | Kabul 3 |
