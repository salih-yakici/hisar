# OT — Otonom ajanlar: çekirdek özellik (tetikleyici, kademe, bütçe, durdurma, ölçüm kapısı)

**Durum: O1 tamamlandı (2026-10-19; TL onayı "başla onaylıyorum", K1 zaman + elle, K2 owner/admin). O2 planı sonra.** Kaynak: TL (2026-10-18), "tam otonomi Jira özelinde olmamalı,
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

## 5. Kapsam dışı

Ajanlar arası dış protokol (A2A; §16 ayrı satır), çok ajanlı serbest sohbet (ajanlar kendi aralarında uzun
konuşma) — iş birliği alt asistan zinciriyle.
