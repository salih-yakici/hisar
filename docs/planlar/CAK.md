# CAK — Kod çalıştırma kalabalıkta da hızlı; sohbet hiç kilitlenmez

**Durum: sürüm 2 (2026-12-29), TL onayladı (Soru 1: önerilen sayılar, 30 / 30), tasarım kapısı bekliyor. Sürüm 1 onaylanmadı (kilidi yönetiyordu; bu sürüm kilidi doğuran yapıyı kaldırır).**

## Sayfa 1 — TL için

**İstek (aynen, 2026-12-29):** "30 kişi kod çalıştırma açtı ise 30 tane sandbox mu açıyorsun ?" · "sandbox'u da iyi bir çözüm bul biz böyle çok zorlanırız"

**Bugün:** evet, her koşu kendi alanını açıyor; üstelik her sohbetin ayrı bir diski var. Disk hazır tutulamadığı için açılış yavaş, yarım kalırsa sohbet kilitleniyor. Kurum sınırı 4: beşinci kişi hata alıyor.

| | Bugün | Sonra |
|---|---|---|
| Alan | Sohbete özel, her seferinde kurulur | Hazır bekler, bir kez kullanılır, silinir |
| Dosyalar | Alanın diskinde | Kendi depomuzda; açılınca geri gelir |
| Kalabalık | 4 kişiden sonra hata | Aynı anda 10 iş çalışır (bir kurumda en çok 8), öteki sırada bekler |
| Yarım kalan koşu | Sohbet 15 dakikaya kadar kilitli | Kilit yok; o koşunun kaydedilmemiş dosyası gider, eskiler durur |

**Ölçüm (yerel, gerçek küme; 30 teklif işi aynı anda, üçer deneme, tabloya giren denemeler hatasız; modelin düşünme süresi yok):**

| Düzen | Bir kişinin üç komutu | Ortadaki kişi biter | Son kişi biter |
|---|---|---|---|
| Hepsi birden çalışır | 11–29 sn | 20–60 sn | 22–74 sn |
| **Aynı anda 10 iş, gerisi sırada (öneri)** | **3–7 sn** | **14–25 sn** | **21–42 sn** |

Bilgisayar o sırada başka işlerle de yüklüydü, sayılar oynak; kesin süre sunucuda ölçülecek. Otuz kişi tek kurumdaysa sınır 8'dir: o düzende son kişi 45–52 sn'de bitti. Açılış farkı ise açık: bugünkü diskli alan tek başına 6–8 sn, hazır alan 0,1 sn; 12 kişide en uzunu 27'ye karşı 9 sn.

**Kabul**
1. 30 kişi aynı anda kod çalıştırınca kimse hata almaz; bekleyen "sıradasın" yazısını görür.
2. Koşu nasıl biterse bitsin (durdurma, hata, çökme) sonraki mesaj kod çalıştırabilir.
3. Sohbetin önceki dosyaları sonraki mesajda yerindedir. Sohbet silinince dosyaları da silinir.
4. Bir kurum bütün yerleri tutamaz; başka kurumun dosyasına erişilemez.

**Değişen davranış:** saklanan sohbet dosyaları sıkıştırılmış 25 MB'ı aşamaz (bugün 100 MB); aşarsa son kaydedilen hâl kalır. Güncelleme günü açık sohbetlerin alanındaki eski dosyalar gelmez; indirme bağlantıları çalışır. 15 dakikayı aşan koşu artık yarıda dosya kaybetmez.
**Riskli alan:** güvenlik ve veri. **Kapsam dışı:** internete çıkan kodu da hazır alandan açmak (bugünkü gibi daha yavaş açılır, aynı sıraya girer).

**Soru 1 — Sayılar.** Kurumda aynı anda asistan koşusu 10'dan, açık alan 4'ten **30'a** çıksın mı? Kendi kuralımız bir seferde en çok iki kat diyor; bu bilinçli istisna olur. **Öneri:** evet, yoksa 30 kişi asistan sırasında beklemeye devam eder. Alternatif: varsayılanlar 20 ve 8 olur, 30 yalnız senin kurumuna yazılır.
**Sunucudan gereken bilgi:** `SANDBOX_K8S_MEM_LIMIT` değeri ve boş bellek.

**Adımlar:** 1 sınırlar ve depo yetkisi (platform-engineer, devops) → 2 dosya saklama ve sıra → 3 diskli yolun silinmesi (ikisi agent-engineer) → 4 sohbet silinince dosya silme (platform-engineer) → 5 küme ve yük denetimi (devops).
**Risk:** süreler yerelde ve oynak ölçüldü; sunucudaki daha güçlü yalıtımda açılış daha yavaş (eski ölçüm 2,9 sn). Sunucuda aynı yük denemesi geçmeden bitmiş sayılmaz.

## Teknik ek

### Bugün (ölçüldü, main 0cf66305)
- **Kilit:** `AgentSandboxSessions._workspace` adı konuşmadan türeyen claim'i (`w-<konuşma>`) `Running` görünce reddeder. Sürüm 1'deki yedi yolun kaynağı bu paylaşılan ad.
- **Asıl ilk sınır başka:** `agent_concurrency` 10, `agent_queue_wait_s` 60. 30 kişide 20 koşu kod aşamasına gelmeden asistan sırasında bekler; 60 sn'de `agent_busy` olabilir. `sandbox_concurrency` 4, dolunca beklemeden `sandbox_busy`.
- **Araç süresi:** `run_code` genel 30 sn ile kesilir (`tool_middleware._reply`); açılış ve 60 sn'lik komut sınırı bunun içinde kalır.
- **Yerel küme** (10 CPU, k3s + runc, sınır 6 GB; `_asistanlar/olch12.py`'nin türevi, geçici oturum):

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
- **Bulgu:** eşzamanlı denemelerde iki kez istemci `ReadError` aldı (deneme betiğim teklif dosyalarını yükleyemediği için sayılmayan partilerde); aynı partilerin birinde bir açılış da hata aldı, metni kaydedilmedi. `ReadError` için olası neden boşta kalan bağlantının sunucuca kapatılması; doğrulanmadı. Adım 3'te nedeni bulunur.
- **Hazır alan bedeli:** kod çalıştırmış her kurumun havuzu süresiz açık kalır (yerelde 20 kurum, 20 pod); pod başına 12–36 MB.

### 1. Neden diske geçilmişti, dönüşün bedeli
M1 (ADR-065) kaydet / geri yükle ve süpürme kodunu bırakıp agent-sandbox'ın askısını kullanmak istedi. O gün yalnız tek açılış ölçüldü; diskli alanın havuzsuz kaldığı ve adı paylaştığı için kilitlediği görülmedi. Dönüşün bedeli: koşu başına yukarıdaki arşiv süresi, bir kova öneki, iki yetki satırı, süpürmeye bir satır, silme adımı.

### Hazır çözüm notu
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Hızlı açılış | agent-sandbox `SandboxWarmPool` | Var olan havuz. Diskli claim havuzlanmıyor (bizim şablonda `replicas` 0; disk konuşmaya özel) |
| Dosyayı koşular arasında taşımak | (a) kalıcı disk + kira (sürüm 1); (b) kurumca ortak disk; (c) nesne deposu | (c): `S3Bucket`, kova, süpürme ve kiracı öneki hazır. (a) yavaş kalır; (b) sohbetler arası sınırı kaldırır |
| Arşiv | GNU tar (imajda 1.35) | Alanın içinde paketlenir ve açılır; servislerimiz arşivi hiç açmaz |
| Sıra | Kubernetes'in bekleyen pod'u; Kueue (yığında yok); `Gate` + `GateLease` | `Gate`: ilk gelen ilk girer, kopyalar arası ortak, çökünce 60 sn'de düşer. Bekleyen pod sıra vermez, süre dolunca hata olur |
| Aktarım | SDK `files.read_to(max_bytes)`, `files.write(akış)` | Paket kaynağında var; base64 JSON yerine parça parça |

### 2–6. Kararlar
| Konu | Karar |
|---|---|
| Alan | Her oturum rastgele adlı, tek kullanımlık, havuzdan. `w-` adı, askı, sürdürme, disk şablonu ve alan sayısı kısıtı silinir. Kira ve devralma (sürüm 1) gerekmez |
| Dosyanın yeri | `sandbox/workspaces/<kurum>/<konuşma>.tgz`; bugünkü gibi yalnız portal sohbeti, kök koşu. Açılışta geri yüklenir, önceki `output/` → `previous/`; `input/`, `skills/`, `.hisar/` saklanmaz |
| Kaydetme anı | Koşu bitince (onayda durunca da), çıktılar teslim edildikten sonra. Tek nesne yazımı: ya yeni hâl ya eski hâl |
| Koşu çökerse | O koşunun yeni dosyaları gider, önceki kayıt durur. Bugün alan 15 dakikada tümüyle siliniyordu |
| Aynı sohbette iki koşu | İkisi de çalışır, hata yok. Kaydederken depodaki kayıt açılıştakinden farklıysa önce o alana eklenir (var olan dosyanın üstüne yazmadan), sonra birlikte kaydedilir: farklı adlı dosyalar birleşir, aynı adlıda son bitiren kazanır. İki kaydın milisaniyelerle çakışmasında son yazan kazanır |
| Boyut | `sandbox_workspace_mb` = arşivin sıkıştırılmış boyutu, 100 → 25, üst sınır 25. Aşarsa eski kayıt kalır, günlüğe yazılır. Süreç başına aynı anda taşınan arşiv sınırlı (sandbox-service belleği 384 MB) |
| Arşiv güvenliği | Arşivi kullanıcı kodu üretir, güvenilmez. Yalnız aynı konuşmanın alanında, yetkisiz kullanıcıyla açılır; anahtar istemciden değil koşu bağlamından. Denendi: `../` ve bağ üzerinden yazma reddedildi. Bomba alanın boyut ve süre sınırında kalır, alan boş açılır, koşu sürer |
| **Sıra neyi sayar** | Açık alanı değil **çalışan işi**: yer yalnız açılış + komut sürerken tutulur. Model düşünürken ve onayda yer tutulmaz. Kapanışta kaydetme sıraya girmez |
| Boşta kapatma | **Yapılmaz.** Boş alan 12–36 MB ve işlemcisiz; darboğaz çalışan iş. Zamanlayıcı, ara kaydetme ve yarış ekler. Kullanımda gerekli çıkarsa `held_ms` / `busy_ms` kaydıyla karar verilir |
| Adalet | İki kapı: kurum (8), sonra platform (10); ikisi de geliş sırasıyla. Tek kurum en çok 8 yer tutar |
| Bekleme süresi | `sandbox_queue_wait_s` 120. Kod araçlarının süre sınırı bekleme + açılış + komut payıdır (sunum aracındaki `timeout_for` emsali). Böylece 60 sn'lik komut sınırı da ilk kez geçerli olur |
| Süre dolarsa | Bugünkü `sandbox_busy` iletisi harfiyen; modele giden yeni metin yok. "Başka bir çalıştırmada açık" iletisi silinir |
| Ekran | Var olan `queued` olayı ve yazısı ("Şu an kurumunda çok kişi asistan kullanıyor; sıradasın …"); sıra gelince araç durumu yeniden yazılır. Ön yüz değişmez, maket gerekmez. Akışsız çağrı sessizce bekler |
| 15 dakika | Süre her komutta yenilenir: süren koşunun alanı silinmez, sızan alan son komuttan 15 dakika sonra düşer |
| Ağlı oturum | Kapsam dışı, havuzsuz. Belirteci claim yerine her komutla vermek havuzu açabilir; ayrı iş |

**Sürüm 1'in yolları**
| Yol | Sonuç |
|---|---|
| 3 askı başarısız, 4 sürdürme yarıda | Yok olur |
| 1 iki paralel ilk çağrı | Kilit olmaz ama iki alan açılırdı: açılış koşuda tek uçuş, sonraki çağrı ona katılır |
| 2 claim sonrası hata | Claim adıyla bırakılır |
| 5, 6 açılırken durdurma ya da süre dolması | Süren açılışın sonucu beklenir, alan kapatılır |
| 7 kapanışın kesilmesi | Kaydet + kapat iptalden bağımsız tamamlanır (`gate_queue` ayrı görev deseni); akışsız istekte de |
| Süreç çöker | Alan en geç 15 dakikada düşer; kimseyi kilitlemez, yalnız bir açık alan sayılır |

### 3. Kapasite ve önerilen varsayılanlar
| Kısıt | Bugün → öneri | Dayanak |
|---|---|---|
| `agent_concurrency` | 10 → 30 | 30 kişi koşuya girebilsin. Modelin 30 koşudaki hızı ölçülmedi |
| `sandbox_concurrency` (açık alan) | 4 → 30 | boş alan ucuz |
| `sandbox_active_per_tenant` (yeni) | 8 | adalet |
| `sandbox_active_total` (yeni, platform) | 10 | komutlar 30'luya göre en az 4 kat hızlı, en kötü bellek 30 GB yerine 10 GB; sunucuda 16 sanal işlemci başka servislerle paylaşılıyor |
| `sandbox_queue_wait_s` (yeni) | 120 | ölçülen en geç bitiş 74 sn; gVisor payı |
| `SANDBOX_WARM_POOL` | 1 kalır | 4'ün toplam süreye yararı görülmedi, her kurumda sürekli boş pod demek; sunucu ölçümünde yeniden bakılır |
| `sandbox_memory_mb` | 1024 kalır | teklif işi ≤ 134 MB; büyük Excel ölçülmedi, düşürmek kanıtsız |
| `sandbox_workspaces_per_tenant` | kaldırılır | disk yok |
| Platform açık alan tavanı (sandbox-service ayarı, öteki tavanların yanında) | 60 | düğüm 110 pod |
| `SANDBOX_K8S_MEM_LIMIT` | 6 GB yeter, 8 GB önerilir | aşağıda |

**Bellek hesabı (30 kişi):** küme 1,4 + çalışan 10 × 0,134 + boşta 20 × 0,036 ≈ 3,5 GB; ölçülen tepe 3,0. gVisor payı ölçülmedi. En kötü hâl (10 iş birden 1 GB) 11 GB eder ve sığmaz; bugün de öyle. O durumda önce kullanıcı alanları düşer, yönetici parçalar korunur (ADR-065 önceliği).

### 7. Geçiş ve geri dönüş
- Eski `w-` alanları süreleri dolunca (en çok `sandbox_workspace_ttl_min`, 24 saat) denetleyicice silinir; içerikleri taşınmaz. Açık alan sayımına girmezler, yoksa kurumun sınırını 24 saat doldururlardı.
- Dağıtım sırasında eski agent-service'in gönderdiği `workspace` alanı yok sayılır, geçici alan açılır. Göç yok.
- Geri dönüş: eski sürüm boş diskle başlar; `workspaces/` nesnelerini eski süpürücü silmediği için önek elle silinir (devops notu, docs/08).

### Yetki, silme, günlük
- **Kova:** `agent-files` `workspaces/*` oku ve yaz; `portal-files` yalnız sil; süpürücü değişmez. Kümeye depo yetkisi verilmez. sandbox-service'in `sandboxes` üzerindeki `patch` yetkisi kalkar.
- **Silme:** sohbet, bütün sohbetler, proje, asistan ve kişi silinince silinen sohbetlerin arşivi de. Silinemezse ya da koşu sonradan yazarsa süpürücü 24 saatte alır (5 dakikada bir koşar).
- **Olaylar (içerik, dosya adı, kimlik yok):** `sandbox.opened` + `open_ms`, `pooled`; `agent.code_queue` `waited_ms`, `result`, `scope` (kurum / platform); `agent.sandbox_closed` `held_ms`, `busy_ms`; `agent.workspace_saved` `bytes`, `ms`, `merged`; `agent.workspace_save_failed`, `agent.workspace_restore_failed`, `agent.sandbox_close_failed` `code`. Sandbox panosuna sıra ve bekleme.

### Sözleşme ve etki haritası
| Ad | Değişiklik ve tüketici | Adım |
|---|---|---|
| Kısıtlar | 3 yeni, 1 kalkan (kullanan kod bitince), 3 değer; `catalog.py`, `limits.toml`, docs/11, `test_limits_defaults.py`; kaldırılan anahtarın kayıtlı kurum değeri uygulamada ölçülür | 1, 3 |
| `FileStore` (harness) | + arşiv oku / yaz; `S3FileStore` ve sahtesi | 2 |
| `Gate` | sözleşme aynı; `RedisGate` anahtarına ad alanı (Redis yetkisi `gate:*` yeter), `test_gate.py` | 2 |
| `CodeTools`, `ToolSetup`, `toolbox.timeout_for`, `run_graph.close_sessions`, `max_run_s` | sıra, tek uçuş, kaydet / yükle; `test_agent_runner.py`, `test_general_portal.py`, `test_browser_tools.py`; `evals` ve runs-worker aynı bileşim | 2 |
| `SandboxObjectSweep` | + `workspaces/`; `test_object_sweep.py` | 2 |
| `Sandboxes.open`, `WorkspaceSpec`, `SandboxSession.persistent` | önce harness bırakır (2), sonra silinir (3); `HttpSandboxes`, `api/sessions.py`, `AgentSandboxSessions`, sahteler, `test_sandboxes.py`, `test_agent_sandbox.py` | 2, 3 |
| `Sandboxes` arşiv aktarımı (yeni) | iç API; istek boyutu sınırlı | 2 |
| `SandboxCluster.suspend / resume` | silinir; `state`, `renew`, `annotations` tarayıcı için kalır | 3 |
| `SandboxFiles` | + sohbet arşivlerini sil; `conversations`, `projects`, `workflows/events.py`, portal bağlaması | 4 |
| `infra` | kova ilkeleri, `hisar-base.yaml`, `k8s_workspace_check.py`, Makefile'daki disk (PVC) denetimi, pano | 1, 5 |
| Dış API | alan değişmez; docs/03 `queued` açıklamasına kod sırası eklenir | 2 |

**Kod miktarı:** sandbox modülünden kabaca 130 satır (disk, askı, sürdürme, ölçüm) kalkar; sıra ve arşiv buna yakın ekler. Net büyük azalma beklenmiyor; kazanç, paylaşılan durumun kalkması. Teslimde sayılır.

### Adımlar
1. **platform-engineer** (`catalog.py`, docs/11), **devops** (`limits.toml`, kova ilkeleri).
2. **agent-engineer** (harness, sandbox arşiv ucu ve süpürme, docs/07, docs/03 satırı; danışılan `public-api-engineer`). Birim + sözleşme.
3. **agent-engineer** (sandbox: diskli yolun silinmesi, platform açık alan tavanı, süre yenileme, `ReadError` nedeni, kalkan kısıt; docs/02, ADR ekleri). Birim + sözleşme.
4. **platform-engineer** (conversations silme yolları). Birim + sözleşme.
5. **devops** (küme denetimi, yük denemesi, yetki daraltma, pano, docs/08).

`security` danışılan ve veto: 1, 2, 3, 5. Adım 3 ve 5 aynı itişte gider (denetim betiği diskli yolu sınıyor).

### Doğrulama
- **Kırmızıdan yeşile:** yedi yolun her biri: sonraki mesaj çalışır **ve** açık alan kalmaz.
- **Birim / sözleşme:** kaydet-yükle turu; iki koşunun birleşmesi; aşan arşivde eski kayıt; bozuk arşivde boş alanla devam; başka kurumun anahtarı okunmaz; kötü arşiv (`..`, bağ, bomba); sıra düzeni, iki kapı, bir kurumun 8'i aşamaması; model düşünürken yer tutulmaması; süre dolunca bugünkü ileti; iptalde yerin bırakılması; eski `w-` alanlarının sayılmaması; her silme yolunun arşivi silmesi; günlükte içerik olmaması.
- **Gerçek küme (yerel):** `make sandbox-check` (kaçış, ağ, yeni dosya turu) ve 30 iş × 3 koşu: 0 hata, sonda açık alan 0; süreler kaydedilir (makine yükü oynattığı için yerelde eşik yok). Çökme denemesi: agent-service koşu ortasında yeniden başlatılır, aynı sohbet yeniden çalışır.
- **Sunucu (TL):** aynı yük denemesi gVisor ile; son iş ≤ 60 sn; `sandbox_active_total`, kurum payı ve havuz bu ölçümle kesinleşir.
- Sonda tek tam koşu ve teslim kapısı.

### İzleme
| İstek | Madde |
|---|---|
| "30 tane sandbox mu açıyorsun" | Sıra; kapasite tablosu |
| "iyi bir çözüm bul" / makul süre | Havuz, ölçüm, kabul 1 |
| Kilit sınıfı kalmasın | Kabul 2; yollar tablosu |
| 15 dakikada dosya kaybı | 15 dakika, koşu çökerse |
| Kurumlar arası adalet ve sınır | Kabul 4; adalet, arşiv güvenliği |

## Ekler — ADR metni (harfiyen; TL onayıyla yazılır)

**ADR-053'e:**

> **Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 2).** Madde 4 ilk hâline döner: konuşmanın çalışma alanı nesne deposunda, `sandbox/workspaces/<kurum>/<konuşma>.tgz`. M1 ekindeki kalıcı disk yolu kalktı. Farklar: `sandbox_workspace_mb` sıkıştırılmış arşivin sınırıdır (en çok 25 MB) ve aşan alanda son kayıt korunur; arşiv yalnız aynı konuşmanın sandbox'ında açılır, servisler açmaz; aynı konuşmada iki koşu birbirini engellemez, kayıtlar birleşir ve aynı adlı dosyada son bitiren kazanır; konuşma silinince arşiv de silinir, kalanı süpürücü `sandbox_workspace_ttl_min` sonunda siler.

**ADR-065'e:**

> **Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 2).** "Kalıcı çalışma alanı" maddesi yürürlükten kalktı: konuşma başına claim, kalıcı disk, askıya alma / sürdürme ve `sandbox_workspaces_per_tenant` yok. Neden: diskli claim hazır havuzdan açılamıyor (yerelde 12 eşzamanlı açılış 9–27 sn) ve adı koşular arasında paylaşıldığı için yarım kalan koşu konuşmayı kilitliyordu. Kural: **oturum adı koşular arasında paylaşılmaz; oturum tek kullanımlıktır, kalıcı durum sandbox'ta tutulmaz.** İstisna: konuşmaya bağlı tarayıcı oturumu (ADR-078). Kapasite çalışan işle sınırlanır, açık oturumla değil: kod çağrısı açılış ve komut süresince önce kurumun, sonra platformun kapısından yer alır (`Gate`, ADR-087), dolu kapıda sırada bekler. "Kalıcı alan çalıştırma içinde sınırsız" riski kapandı: `/workspace` boyut sınırlı bellektedir.
>
> **Reddedilenler.** Kalıcı diski kira ve devralmayla korumak (kilidi yönetir, yavaşlığı çözmez); kurumca ortak disk (konuşmalar arası sınır kalkar); bütün oturumları aynı anda çalıştırmak (yerelde 30 işte komutlar 10'lu sıraya göre en az 4 kat yavaş); model düşünürken oturumu kaydedip kapatmak (boş oturum 12–36 MB, karmaşıklığına değmez).
