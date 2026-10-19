# OT — Otonom ajanlar: çekirdek özellik (tetikleyici, kademe, bütçe, durdurma, ölçüm kapısı)

**Durum: O1 tamamlandı (2026-10-19; TL onayı "başla onaylıyorum", K1 zaman + elle, K2 owner/admin). O2 tamamlandı (2026-10-19; "uygundur devam et").** Kaynak: TL (2026-10-18), "tam otonomi Jira özelinde olmamalı,
çekirdek özellik olmalı". Sıra: AY → DG → KK → **OT**. Boyut: XL (dört aşama). ANAYASA §16 "Otonom iş akışları"
satırı (genişleme noktası: iş akışı grafiği, tetikleyiciler, otonomi kademesi) — tarih öne çekilir (TL kararı).

## 1. Bugün (yapı taşları hazır)

- Tek motor (Ç4): portal, API, gömme, değerlendirme, alt asistan aynı harness'tan; otonom tetikleyici de aynı yoldan
  girer, ikinci kod yolu açılmaz.
- Arka plan koşusu ve kurtarma (`/v1/runs`, DBOS), onayda durup sürme (LangGraph `interrupt`, checkpointer,
  bekleyen işlemler), webhook, alt asistan (derinlik 2, paralel 3), API'de seçilmiş araçlarda onaysız yazma
  (`api_auto_tools`), kuru çalıştırma, kurum araç kuralları, koşu izi.
- Eksik: tetikleyici (zaman, olay), kademe politikası (genel), otonom koşuya bütçe ve durdurma, ölçüme bağlı geçiş,
  sahibi olmayan koşunun kimliği.

## 2. Çekirdek kavramlar

| Kavram | Tanım |
|---|---|
| **Görev** (`agent_tasks`, harness) | asistan + talimat (girdi) + tetikleyici + kademe + bütçe + sahibi (kullanıcı) |
| **Tetikleyici** | `zaman` (cron, DBOS zamanlanmış iş) · `olay` (imzalı gelen webhook: `/v1/triggers/{id}`) · `elle` |
| **Kademe** (asistan × kanal, politika ara katmanı) | 0 salt okunur · 1 taslak (yazmalar kuru, sonuç onay kuyruğunda) · 2 onaylı (bugünkü kart; sahibine bildirim) · 3 izin listesinde otomatik (araç + argüman kuralı) · 4 tam (bütün yazma araçları otomatik) |
| **Bütçe** (koşu ve gün başına) | token, süre, araç çağrısı, yazma sayısı; aşımda koşu durur, sahibine bildirim |
| **Durdurma** | görev, kurum ve platform düzeyinde anında kapatma; çalışan koşu bir sonraki adımda durur |
| **Ölçüm kapısı** | kademe 3–4 yalnızca DG'deki yazma akışı başarı oranı eşiği (ör. %95, kararsızlık ≤ %5) ve dört göz onayıyla; oran düşerse kademe kendiliğinden 2'ye iner |
| **Kimlik** | koşu sahibinin kimliğiyle: AY grup erişimi ve KK kullanıcı belirteci onun |

Kural (anayasa §7.8 korunur): yazma yetkili araçlar varsayılan kapalı ve onaylı; kademe 3–4 açık bir istisna
kararıdır (kurum yöneticisi + dört göz + ölçüm kapısı), denetime yazılır.

## 3. Aşamalar (her biri ayrı plan ayrıntısı + TL onayı)

- **O1 — Görev ve tetikleyici, salt okunur (kademe 0):** görev tablosu, zaman ve olay tetikleyicisi, koşu sahibi,
  bütçe ve durdurma; sonuç webhook / e-posta / Sohbet'te görev geçmişi. Örnek: her sabah açık kartların özeti.
- **O2 — Taslak ve onay kuyruğu (kademe 1–2):** sahipsiz anda gelen onay kartları "Onaylar" ekranında toplanır
  (mevcut onay istekleri ekranı), bildirim, toplu karar; süre dolunca işlem düşer.
- **O3 — İzin listesinde otomatik (kademe 3):** `api_auto_tools` genelleşir (her kanal, araç + argüman kuralı),
  ölçüm kapısı (DG), dört göz, kendiliğinden kademe düşürme, alarm (otonom hata / bütçe aşımı oranı).
- **O4 — Tam otonomi (kademe 4):** O3 bir süre ölçüldükten sonra; yalnızca kapıyı geçen asistan × görev.

## 4. Ön koşullar

AY (koşu sahibinin erişimi), DG (ölçüm kapısı), KK (kademe 3–4'te yazma kullanıcının kimliğiyle — kurum kimliğiyle
otonom yazma açılmaz, K1 TL kararı), bugünkü güvenilirlik denetimleri (sahte onay, ilan edip yapmama, boş cevap).

## 6. O1 ayrıntılı plan — görev ve tetikleyici, salt okunur (kademe 0)

Amaç: "her sabah 08:30 açık Jira kartlarını özetle" gibi bir işi, kullanıcı sohbet açmadan, görev sahibinin kimliği ve
yetkisiyle çalıştırmak. Yazma yok (kademe 0): koşuda yazma araçları modele hiç verilmez.

**Tek kod yolu:** tetiklenen görev, mevcut arka plan koşusudur (`/v1/runs`, `runs-worker`, DBOS kurtarma, koşu izi,
webhook). Yeni bir ajan yolu açılmaz.

**Adımlar:**
1. **Veri (harness, göç 0064):** `agent_tasks` — ad, asistan (kimlik; studio'ya FK yok, asistan silinince olayla
   görev kapanır), talimat (≤ 4000), cron ifadesi, sahip (kullanıcı kimliği), etkin, son koşu ve durum, durdurma
   nedeni. `runs.task_id` (hangi görevin koşusu). RLS + FORCE.
2. **Zamanlama — DBOS'un kendi zamanlayıcısı (§6, yığının yeteneği; kendi kodumuz yok):** görev başına
   `DBOS.create_schedule` (cron, `cron_timezone=Europe/Istanbul`, bağlam yalnızca kimlikler); durdurma
   `pause_schedule` / `resume_schedule`, silme `delete_schedule`, "Şimdi çalıştır" `trigger_schedule`. Kalıcı ve tek
   tetiklemeli (iki işçide çift çalışmaz). Cron doğrulaması DBOS'un. Portalda hazır kalıplar (her gün / hafta içi /
   haftalık / her N saat) cron'a çevrilir; ileri kullanıcı cron'u doğrudan yazabilir. En kısa aralık 1 saat.
3. **Tetikleme (portal-api; ana anahtar yalnızca orada):** zamanlanmış iş akışı görevi okur ve denetler:
   - sahibi hâlâ kurumda mı, asistana erişimi var mı (AY), asistan yayında mı;
   - sahibe kısa ömürlü anahtar (`user_id` = sahibi, KK'de kullanıcı belirteci onun), amaç `task`;
   - arka plan koşusu `/v1/runs`, girdi = talimat, `metadata.task_id`.
   Koşul tutmuyorsa görev duraklatılır, sahibine e-posta gider.
4. **Politika:** kanal `task`; yazma araçları verilmez (kademe 0), kurum araç kuralları `task` kanalında da geçerli.
5. **Bütçe ve durdurma:**
   - kısıtlar: `tasks_per_tenant` (20), `task_runs_per_day` (kurum, 200), görev başına en kısa aralık 1 saat;
   - koşu başına mevcut ajan sınırları (tur, süre, token);
   - durdurma üç düzeyde: görev (etkin / kapalı), kurum ("Otonom görevler" anahtarı), platform (`tasks_per_tenant=0`);
   - üst üste 3 başarısız koşu görevi durdurur ve sahibine bildirir.
6. **Sonuç:** koşu kaydında (mevcut); görev geçmişi ekranında cevap ve adımlar; sahibine e-posta (isteğe bağlı:
   her koşuda / yalnızca hatada); mevcut `run.*` webhook'ları da tetiklenir.
7. **Portal:** "Görevler" sayfası (owner/admin):
   - liste: ad, asistan, zamanlama, son durum, sonraki çalışma;
   - oluştur / düzenle formu: asistan, talimat, zamanlama, bildirim;
   - "Şimdi çalıştır", durdur / başlat;
   - görev ayrıntısında koşu geçmişi (cevap + adımlar, Analitik › Koşular'a bağlantı);
   - kurum ayarında "Otonom görevler" anahtarı.
8. **Belge:** ADR-073, docs/02, 03, 07, 10, 11.

**Kanıt (2026-10-19):** göç 0064; harness `TaskService` / `TaskFire`, DBOS zamanlayıcısı (`DbosTaskScheduler`),
`/v1/runs` başlatıcı, `task` kanalı (yazma `deny`), sahibine bildirim (runs-worker → platform `notify`); portal
`/gorevler`. Arka uç 1999 test, ön yüz 189; e2e `tasks.spec.ts` iki boyutta (form → şimdi çalıştır → geçmişte
tamamlanan cevap → durdur). Sapma: asistan silinince görev olayla değil tetikte durur (aynı sonuç, tüketici
gerekmedi); kurum düzeyi durdurma ayar anahtarı yerine "Tümünü durdur".

**Test:** kalıp → cron çevirisi, zamanlama oluştur / duraklat / sil (DBOS), çift tetik yok, sahibi çıkmış / erişimi
kalkmış görev durur, yazma aracı verilmez, bütçe aşımı, API + DB (RLS). Canlı: dakikalık görev → koşu → geçmiş.
E2E yalnızca görev oluştur + şimdi çalıştır + geçmiş.

**Kararlar (TL, 2026-10-19):** K1 — O1'de zaman + elle; olay tetikleyicisi O2'de. K2 — O1'de görevi yalnızca
owner/admin oluşturur.

## 7. O2 ayrıntılı plan — olay tetikleyicisi, taslak ve onaylı yazma (kademe 1–2), üye görevleri

**Durum: onaylandı (TL, 2026-10-19: "uygundur devam et"; K1–K3 öneriler), AR'den sonra.** Önceki aşama O1 (§6). Hazır çözüm kontrolü (§6): imza doğrulaması projede var
(`webhook_delivery.verify`: zaman damgalı HMAC-SHA256, 5 dk tolerans — giden webhook'la aynı biçim); onayda durup sürme
LangGraph `interrupt` + checkpointer + bekleyen işlemler (ADR-040/044); arka plan koşusunun onay ucu `/v1/runs/{id}/
actions` (ADR-046). Yeni kütüphane yok.

**1. Olay tetikleyicisi (O1'de ertelenen K1):**
- Görev başına imzalı gelen uç `POST /v1/tasks/{id}/trigger` (API ana makinesi). Görevin kendi sırrı var: bir kez
  gösterilir, döndürülebilir; başlık `X-Hisar-Signature: t=…,v1=…` (giden webhook'la aynı biçim, aynı kod).
- Gövde (JSON, ≤ 16 KB) olay verisi olarak talimatın sonuna eklenir ("Olay verisi:" bloğu, modele veri olarak).
- DBOS'a içerik girmez (§2): gövde `task_events` tablosunda (harness, kısa ömürlü), iş yalnızca olay kimliğini taşır.
  Tetik aynı yoldan (sahibi / erişim / sınır denetimi, görev anahtarı, `/v1/runs`).
- Kısıt `task_triggers_per_hour` (görev başına, 60). Aynı olay iki kez gelirse (`Idempotency-Key`) tek koşu.
- Bağlı sistemin kendi webhook'u (Jira "kart açıldı") imzalı gövdeyi doğrudan gönderemiyorsa: kısa ömürlü gizli adres
  (`/v1/tasks/{id}/trigger/<belirteç>`) seçeneği; belirteç adreste olduğu için yalnızca bu tür sistemler için,
  yöneticinin açık seçimiyle.

**2. Kademe (görev başına `level`):**
- **0 — salt okunur** (O1; varsayılan).
- **1 — taslak:** yazma araçları **kuru** çalışır (dış sisteme gitmez; bugünkü önizleme / değerlendirme davranışı).
  Geçmişte "önerilen işlemler" listesi (araç + argüman). Sahibi beğenirse "Uygula" yeni bir koşu başlatır (kademe 2
  gibi onaylı).
- **2 — onaylı:** yazma aracı çağrılınca koşu durur (`requires_action`); işlem sahibinin **onay kutusuna** düşer.
  Onay → koşu kaldığı yerden sürer (checkpointer); ret → koşu "işlem yapılmadı" diye biter; süre (`task_approval_ttl_h`,
  24) dolunca işlem düşer, koşu iptal.
- Yazma araçlarının kendisi bugünkü gibi bağlantıda "onaylı yazma" listesinde açılmış olmalı; kurum kuralları
  (`task` kanalı) geçerli. Kademe 1–2 görev başına seçilir; kademe 2'yi yalnızca owner/admin açar.

**3. Onay kutusu (sahibinin):**
- Portal "Onaylar" ekranına "Görev işlemleri" sekmesi: görev, asistan, araç, argümanlar (tam), istenme zamanı, kalan
  süre; tek tek ya da toplu onay / ret. Üst çubuktaki bekleyen sayacına eklenir.
- Karar portaldan, görev sahibi adına: koşunun anahtarı ile değil, sahibin oturumuyla. `/v1/runs` onay ucu bugün
  yalnızca başlatan anahtara açık; görev koşusunda "aynı görev, sahibinin yeni görev anahtarı" da kabul edilir
  (koşu `task_id` eşleşmesi).
- Sahibine e-posta: "onayını bekleyen işlem var" (içeriksiz, bağlantı).

**4. Üye görevleri (O1 K2'nin devamı):**
- Üye kendi adına görev açar: yalnızca kullanabildiği asistan (AY), kendi kimliği ve belirteci (KK), kademe 0–2
  (kademe 2'de onay yine kendisinde). Kısıt `tasks_per_user` (5).
- Owner/admin kurumdaki bütün görevleri görür, durdurur ve siler; üyenin görevini düzenleyemez (sahibinin kimliğiyle
  çalışır).

**5. Gözlem:** göstergeler `hisar_task_runs_total{outcome}`, `hisar_task_auto_paused_total{reason}`,
`hisar_task_approvals_pending`; alarm `TaskFailureRateHigh` (kurum genelinde görev koşularının %30'u 1 saatte başarısız).

**6. Belge:** ADR-073 eki, docs/02, 03, 07, 10, 11, 17 (gelen uç).

**Test:** imza (doğru / yanlış / eski zaman damgası / tekrar), olay gövdesi DBOS'a girmez, kademe 1 kuru çalışır ve
önerilenler görünür, kademe 2 onayda durur → onay → sürer / ret / süre dolar, üye başkasının görevini göremez, owner
durdurur. Canlı: dış istekle tetik → koşu; kademe 2 demo MCP yazma aracıyla onay → işlem. E2E: olay tetiği + onay kutusu.

**Kararlar (TL):**
- K1 — Gizli adresli (imzasız) tetik seçeneği olsun mu? Öneri: evet, yalnızca yöneticinin açık seçimiyle (imza
  gönderemeyen sistemler için); sır gibi gösterilir, döndürülebilir.
- K2 — Kademe 2'yi üye kendi görevinde açabilir mi? Öneri: evet; onay yine kendisinde, yazma araçları zaten yönetici
  tarafından açılmış olmalı.
- K3 — Kademe 2'de kurum kimliğiyle (kullanıcı kipinde olmayan bağlantıda) yazma? Öneri: evet, çünkü her işlem insan
  onayından geçiyor; kademe 3–4'te (O3) yalnızca kullanıcı kimliğiyle (ADR-072 kararı korunur).

**Kanıt (2026-10-19):** göç 0066 (`level`, tetik sırları, `task_events`); `TaskTriggers` (imza = giden webhook kodu),
`run_task_once` iş akışı (olay / Uygula, yalnızca kimlikler), onay kutusu ve karar (`/tasks/approvals`), üye görevleri;
portal Görevler: kademe seçimi, onay kutusu, olayla tetikle, öneriler + Uygula. Arka uç 2022 test, ön yüz 189, promtool
`TaskFailureRateHigh`; e2e `tasks.spec.ts` + `tasks-approval.spec.ts` iki boyutta (imzalı olay → onay kutusu → onay →
tamamlandı). Canlıda bulunan hata: kararın yeni görev anahtarıyla arka plan devamı işçide `internal_error` oluyordu
(anahtar bağı) — `requeue` artık `key_ref`'i günceller, birim testiyle. Sapmalar (ADR-073 eki): onay kutusu Görevler
sayfasında (Onaylar ekranı ve üst çubuk sayacı yok), toplu onay yok, bekleyen onay göstergesi yerine `awaiting`
sayacı, alarm eşiği %50 + en az 4 koşu/saat; kademe 2'yi üye de açar (K2).

## 8. O3 ayrıntılı plan — kurallara uyan yazma kendiliğinden (kademe 3)

**Durum: TL onayı bekliyor.** Önceki aşama O2 (§7). Hazır çözüm kontrolü (§6): yeni kütüphane yok, yeni servis yok.
Kullanılacaklar:
- kurum araç kuralları (ADR-049: araç + argüman koşulları, `task` kanalı zaten var);
- izin katmanının tek karar noktası (`policy.decide`) ve otomatik yazma kaydı (`record_auto`, ADR-046);
- DG ölçümü (tekrar, kararsızlık, beklenen araç örüntüsü; ADR-047);
- dört göz (`uow.approvals.propose`, ADR-052);
- kullanıcı kimlikli bağlantı (`identity_mode`, ADR-072).

**Hedef:** görev, kurumun açıkça izin verdiği yazma işlemlerini (araç + argüman kuralı) onay beklemeden yapar. Kurala
uymayan her yazma O2'deki gibi sahibinin onay kutusuna düşer. Kademe 3 kendiliğinden açılmaz, kendiliğinden kapanabilir.

**1. Otomatik izin kuralı (kurum kuralı, yeni sonuç `auto`):**
- Kurum kurallarına dördüncü sonuç: **"Görevde kendisi yapsın"** (`auto`). Yalnızca yazma aracında ve yalnızca `task`
  kanalında geçerli; başka kanalda kayıt reddedilir (`tool_rule_invalid`).
- Koşullar bugünkü gibi (eşit, içinde, ≤, örüntü…). Örnek: `jira.transitionIssue`, `fields.project.key in [SCRUM]` ve
  `transition.name eq Done`.
- Sıra ve daraltma kuralı korunur: önce `deny` / `approve` kuralları; `auto` yalnızca kademe 3 görevde ve yalnızca
  eşleşen çağrıda onayı kaldırır. Eşleşmeyen çağrı onaya, `deny` eşleşirse engel.
- `auto` kuralını yalnızca owner/admin yazar. Kurum dört göz bayrağı "kurum kuralları" açıksa bugünkü gibi onaya düşer.

**2. Kademe 3'ün kapısı (görev başına, üç şartın hepsi):**
- **Ölçüm (DG):** asistanın yayındaki sürümünde son 30 gün içinde biten bir değerlendirme olmalı.
  - Geçme oranı ≥ %95, kararsız soru ≤ %5, en az 3 tekrar.
  - Görevin `auto` kuralına giren her araç için en az 3 soru, beklenen araç örüntüsüyle.
  - Değerlendirmede yazma kuru çalışır; doğru araç ve argümanla çağrılması ölçülür.
- **Kimlik:** otomatik yazma yalnızca kullanıcı kimlikli bağlantıda (`user` ya da `mixed`), sahibinin belirteciyle
  (ADR-072 K1 korunur). Kurum kimlikli bağlantıda eşleşen çağrı da onaya düşer.
- **Dört göz:** kademe 3'e geçiş her zaman değişiklik isteğidir, kurum bayrağına bağlı değildir. İstek türü
  `task_autonomy`; istekte görev, asistan sürümü, kural listesi ve ölçüm özeti dondurulur. İsteyen görevin sahibi
  (üye olabilir), onaylayan ondan farklı bir owner/admin olur. Tek yöneticili kurumda açılamaz ve nedeni söylenir.

**3. Çalışma anı (tek yol):**
- Tetikte `TaskFire` kapıyı yeniden denetler. Tutmazsa görev **kademe 2'ye iner** ve koşu yine yapılır, kademe 2'yle.
  İndirme nedenleri:
  - yeni sürüm yayınlandı ve ölçümü yok;
  - ölçüm 30 günden eski ya da eşiğin altında;
  - kural silindi;
  - bağlantı kurum kimliğine döndü.

  Her indirmede denetim kaydı (`task.level_lowered`, neden kodu) ve sahibine bildirim yazılır.
- Görev anahtarında `task_level=3`. İzin katmanında `task` + 3 → `approve`. Kural değerlendirmesinde `auto` eşleşirse
  çağrı onaysız çalışır (bugünkü `api_auto_tools` dalının görev karşılığı) ve `record_auto` ile denetime yazılır
  (görev, araç, bağlantı; argüman yok).
- **Bütçe:**
  - `task_auto_writes_per_run` (5) ve `task_auto_writes_per_day` (görev başına, 50) var. Aşılınca sonraki yazmalar
    onaya düşer, sahibine bildirim gider.
  - Token, süre ve adım sınırları mevcut koşu sınırlarıdır.
- **Hata:** otomatik yazma bağlı sistemde başarısız olursa koşu sürer (model hatayı görür). Aynı görevde 24 saatte
  `task_auto_failures_to_lower` (3) başarısız otomatik yazma olursa görev kademe 2'ye iner.

**4. Portal:**
- Görev formunda dördüncü seçenek **"Kurallara uyanları kendisi yapar"**. Seçilince kapı listesi görünür: ölçüm ✓/✗
  (son değerlendirme, oran, eksik araç sorusu), kimlik ✓/✗, uygun kural sayısı. Hepsi tutunca kaydetme "Onaya gönder"
  olur; istek Kurum › Onay istekleri'ne düşer.
- Kurum kurallarında sonuç seçeneği "Görevde kendisi yapsın". Bu sonuç seçilince kanal `task`'a kilitlenir.
- Görev geçmişinde otomatik yapılan işlemler "Kendisi yaptı" rozetiyle ve araç adıyla görünür. Kademe indiyse görev
  ayrıntısında neden yazar ve "Yeniden iste" düğmesi çıkar.

**5. Gözlem:**
- Göstergeler:
  - `hisar_task_auto_writes_total{outcome: ok | failed | over_budget}`;
  - `hisar_task_level_lowered_total{reason}`.
- Alarmlar:
  - `TaskAutoWriteFailureRateHigh`: 1 saatte en az 5 otomatik yazma ve %20'den fazlası başarısız;
  - `TaskAutoBudgetExceeded`: bütçe aşımı oranı.

**6. Belge:** ADR-075 (kademe 3, kapı, `auto` kuralı), ADR-049 eki (yeni sonuç), ADR-052 eki (`task_autonomy` isteği),
docs/02, 03, 07, 10, 11.

**Test:**
- Kural:
  - `auto` yalnızca `task` kanalında ve yazma aracında;
  - sıra (`deny` önce gelir);
  - eşleşen çağrı onaysız, eşleşmeyen onaya.
- Kapı:
  - eşik altı, eski ve sürümü tutmayan ölçüm;
  - eksik araç sorusu;
  - kurum kimlikli bağlantı.
- Dört göz:
  - isteyen kendisi onaylayamaz;
  - tek yöneticili kurumda kapalı;
  - hedef değişince istek geçersiz.
- Çalışma anı:
  - tetikte kapı tutmazsa kademe 2 ve bildirim;
  - bütçe aşımı onaya düşer;
  - üst üste hata kademe indirir;
  - denetim kaydında argüman yok.
- API + DB (RLS).

Canlı: demo MCP yazma aracıyla `auto` kuralı, ölçüm, dört göz (iki yöneticili e2e kiracısı), olay → kendisi yaptı;
kuralı tutmayan argüman → onay kutusu. E2E: kademe 3 isteği → onay → olay → "Kendisi yaptı".

**Kararlar (TL):**
- K1 — İzin kaynağı ne olsun? Öneri: kurum kuralına yeni `auto` sonucu (argüman koşulu zaten orada, tek yerde
  yönetilir). Alternatif: görevde araç listesi; argüman koşulu yeniden yazılmak zorunda kalır.
- K2 — `api_auto_tools` bu aşamada kurallara taşınsın mı (§3'teki "her kanal")? Öneri: hayır. API'nin bugünkü davranışı
  değişmez; taşıma, geçişi olan ayrı bir iş olarak ele alınır.
- K3 — Ölçüm eşikleri ne olsun? Öneri:
  - %95 geçme, kararsızlık ≤ %5, ≥ 3 tekrar;
  - son 30 gün;
  - otomatik araç başına ≥ 3 soru.

  Eşikler kısıt olarak tanımlanır (`task_autonomy_min_score` vb.); kurum yükseltebilir, düşüremez.
- K4 — Kademe 3'ü kim isteyebilir? Öneri: görevin sahibi (üye de), onay ondan farklı bir owner/admin'den. Alternatif:
  yalnızca owner/admin ister.

## 5. Kapsam dışı

Ajanlar arası dış protokol (A2A; §16 ayrı satır), çok ajanlı serbest sohbet (ajanlar kendi aralarında uzun
konuşma) — iş birliği alt asistan zinciriyle.
