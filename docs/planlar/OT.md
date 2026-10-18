# OT — Otonom ajanlar: çekirdek özellik (tetikleyici, kademe, bütçe, durdurma, ölçüm kapısı)

**Durum: taslak, TL onayı bekliyor; aşama aşama.** Kaynak: TL (2026-10-18), "tam otonomi Jira özelinde olmamalı,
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

## 5. Kapsam dışı

Ajanlar arası dış protokol (A2A; §16 ayrı satır), çok ajanlı serbest sohbet (ajanlar kendi aralarında uzun
konuşma) — iş birliği alt asistan zinciriyle.
