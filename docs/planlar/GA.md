# GA — Sesli görüşme analitiği: hız ölçülerinin tutarlılığı

**Durum: sürüm 2 (2026-11-27). TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K3 öneriyle: göç yok); denetmen bekliyor.** Sürüm 1'e TL: "Kırılım detayları kalmalı dostum, neden kaldırdın ayrıntı" — sürüm 2'de hiçbir sütun ve kırılım satırı kalkmaz; tutarlılık adlandırma, TTS'in iki satırı ve toplam satırının doğru ölçüleriyle sağlanır. K2 TL seçti ("Voice-agent'ta düzelt (Önerilen)"), K1 TL seçti ("Ana oturum (Önerilen)"). TL isteği: "buradaki analitikler birbiri ile tutarsız" (Analitik ›
Sesli görüşmeler › görüşme detayı, "Hız" bölümü), "Ön yüzdeki analitiği düzelt önce".

## Bugün (ölçüldü; TL'nin yapıştırdığı görüşme ve kod)

Görüşme detayı (`frontend/src/features/analytics/components/call-metrics.tsx` › `CallMetrics`, `LatencyParts`):

1. **"Toplam" satırı aşamaların toplamı değil** (`:243–250`). "Ortalama" sütununda `latency_avg_ms` (kullanıcı susunca ilk
   sese, 1.883 ms); üç aşamanın ortalaması 358 + 483 + 428 = 1.269 ms. Aynı satırın "En yavaş" sütununda p95, aşama
   satırlarında o sütun en büyük değer (`max_ms`): tek sütunda iki ölçü.
2. **"Bu görüşmede toplam" TTS satırı başka ölçü** (`:240`, `call.tts.total_ms`). Ortalama ve en yavaş "ilk ses"
   (`tts` listesi), toplam ise seslendirmelerin tamamı (`tts_total`, voice-agent `services.py:59`, "yük; beklemeye
   girmez"): 30,85 sn. "Toplam" satırı bunu STT ve LLM ile toplayıp 47,41 sn yazıyor.
3. **Tablo ile kırılım iki ayrı ölçümden** (STT 358 / 368, LLM 483 / 481, TTS 428 / 422). Tablo voice-agent'ın kendi
   sayacından (istemci çağrısının süresi, `CallStats.stt/llm/tts`), kırılım Pipecat'in `UserBotLatencyObserver`
   parçalarından (`latency_parts`). Aynı adla iki sayı.
4. **Üst rakam ile kırılım toplamı farklı örneklemden** (1,88 sn / 1,86 sn). Üst rakam `on_latency_measured`'in her
   ölçümü (voice-agent `session.py:177–179`; karşılama dahil olabilir), kırılım yalnızca `MeasuredFrom.USER_SILENCE`
   (`:181–184`). TL'nin yapıştırdığı metinde "Diğer" satırının değeri görünmüyor; kırılımda değeri sıfır olan satır zaten
   süzülüyor (`:299`), metin kopyalamada düşmüş olabilir — ekran görüntüsüyle doğrulanır.

Ana ekran (`StageTable`, `routes/_app/-analytics/calls-page.tsx`): aynı 1 ve 2 — "Toplam bekleme" satırının son sütunu
aşama toplamlarının toplamı (`:123`, TTS'te seslendirmenin tamamı dahil), ortalama sütunu ise bekleme.

## Tasarım

İlke: **ekrandaki her sayı tek bir ölçünün adıyla durur; toplanan şeyler gerçekten toplanır.**

Görüşme detayı (hiçbir ayrıntı kalkmaz; TL: "Kırılım detayları kalmalı"):
- **Üst rakam ve kırılım aynı örneklemden:** bekleme = kullanıcı susunca ilk sese (Pipecat). Kırılım (`LatencyParts`)
  bütün satırlarıyla kalır; başlığındaki toplam üst rakamla aynı cevaplardan (K2, voice-agent).
- **Aşama tablosu bütün sütunlarıyla kalır** (Ortalama, En uzun, Bu görüşmede toplam) ve adı ölçtüğü şeyi söyler:
  "Servis süreleri" — her aşamada servisin cevap verme süresi (voice-agent sayacı). Kırılımın başlığı "Bekleme nereye
  gidiyor" kalır, alt açıklamasına "kullanıcının beklediği süre, Pipecat ölçümü" eklenir. İki ölçü farklı noktadan
  alındığı için tabloyla kırılım arasında birkaç ms fark olabilir; tablonun altında tek cümle bunu söyler
  ("Servis süresi isteğin kendisi; kırılım kullanıcının beklediği süreyi aşama aşama gösterir, aradaki geçişler dahil").
- **TTS iki satır:** "İlk ses" (ortalama, en uzun; toplam "—", kayıtta tutulmuyor) ve "Seslendirmenin tamamı" (yalnızca
  toplam, "beklemeye girmez"; bugünkü `tts.total_ms`). Her hücre kendi satırının adındaki ölçüyü gösterir.
- **"Toplam" satırı "Bekleme (kullanıcı susunca ilk sese)" olur:** ortalama = üst rakam; "En uzun" ve "Bu görüşmede
  toplam" hücreleri "—" (kayıtta bu görüşmenin en uzun beklemesi ve toplamı yok; p95 başlıkta). Aşamaların toplanmış
  hâli hiçbir yerde gösterilmez (aşamalar beklemenin tamamı değil).
- **Sütun adı** "En yavaş" → "En uzun" (başlıktaki "en yavaş %5" yani p95 ile karışmasın).

Ana ekran (`StageTable`):
- "Toplam bekleme" satırında son sütun "—" (bekleme bir aşama toplamı değil); TTS satırının "görüşme başına toplam"
  hücresi "Seslendirmenin tamamı" diye ayrı satıra iner (ortalama ve yüzdelik "—").

Voice-agent (K2, voice-engineer sahipli dosyalar):
- `session.py` `on_breakdown`'da `USER_SILENCE` ölçümü geldiğinde `stats.latency`'ye o cevabın parçalarının toplamı yazılır;
  `on_latency_measured` işleyicisi kalkar. Üst rakam, p95 ve kırılım aynı cevaplardan (karşılama hariç). Kırılımın
  toplamı Pipecat belgesine göre beklemenin kendisidir (`LatencyContribution` toplamı).

## Hazır çözüm notu (§6)
Yalnızca mevcut ölçüler yeniden adlandırılır ve tek kaynağa bağlanır; yeni paket yok. Pipecat'in kırılım olayı zaten
kullanılıyor; ikinci gözlemci olayına (`on_latency_measured`) gerek kalmaz.

## Dosya listesi

| Dosya | Değişiklik | Sahip |
|---|---|---|
| `frontend/src/features/analytics/components/call-metrics.tsx` | detay tablosu (iki sütun, TTS iki satır, toplam satırı yok, açıklama), ana ekranda toplam hücresi ve TTS satırı | frontend-engineer |
| `frontend/src/features/analytics/components/call-metrics.test.tsx` | testler yeni düzene: toplam satırı yok, TTS iki satır, kırılım varken ortalama sütunu yok, eski görüşmede var | frontend-engineer |
| `frontend/src/locales/en/analytics-calls.json` | yeni ve değişen metinlerin İngilizcesi | frontend-engineer |
| `infra/voice-agent/agent/session.py` | K2: bekleme kırılım olayından (karşılama hariç) | voice-engineer |
| `infra/voice-agent/tests/test_agent.py` | K2: bekleme listesi yalnızca `USER_SILENCE` kırılımından, değer parçaların toplamı | voice-engineer |
| `docs/10-portal-tasarim.md` | sesli görüşme detayı hız bölümü cümlesi | frontend-engineer |

Backend, kayıt şeması ve API değişmez; göç yok (K3).

## Adımlar
1. **Ön yüz** (tek commit): dosya listesindeki ön yüz satırları. Doğrulama: `vitest` (`features/analytics`, `i18n-keys`,
   `code-standard`), `tsc -b`, `eslint`, `prettier`; tarayıcıda görüşme detayı ve ana ekran (yerel kayıtlı bir görüşme;
   yoksa bileşen testi), 1440 ve 375.
2. **Voice-agent** (K2 evetse, tek commit): `session.py` ve testi. Doğrulama: voice-agent testleri (`pytest`), `ruff`.
3. Hedefli `reviewer`, tam koşu (ön yüz kapıları + voice-agent testleri), teslim kapısı, TL onayıyla PR.

## İleride
- Toplu (ana ekran) yüzdeliklerin de kırılım parçalarına göre verilmesi (backend toplaması; şema değişikliği) — ayrı iş.

## TL kararları / soruları (öneriyle)
- **K1 Yürütme:** kod ana oturumda, auditor / reviewer alt ajan (TL istisnası, bu plana sınırlı kayıt). — TL seçti ("Ana oturum (Önerilen)"); kayıt `docs/denetim/2026-11-27-tl-karar-ga-ana-oturum.md`.
- **K2 Üst rakamın kaynağı:** voice-agent'ta bekleme yalnızca kırılımdan (karşılama hariç) hesaplanır; böylece üst rakam,
  p95 ve kırılım aynı cevaplardan. Alternatif: yalnızca ön yüz (üst rakam ile kırılım toplamı arasındaki küçük fark
  kalır, altına "farklı örneklem" notu). *Öneri: voice-agent'ta düzelt (yeni görüşmelerde tutarlı; eski kayıtlar
  bugünkü gibi).* Sunucuda voice-agent imajı yeniden kurulur.
- **K3 Kayıt ve API'ye alan ekleme:** "Bekleme" satırının en uzun / toplam hücreleri ve "İlk ses" toplamı için kayda alan
  eklemek göç ister (`voice_calls` ayrı sütunlar, `pg_calls.py:31–36`; sözleşme, API şeması, üretilen tipler). Öneri:
  **eklenmez**, bu üç hücre "—" (bilgi başka hücrede doğru adla var: bekleme ortalaması ve p95 başlıkta). Alternatif: göçlü
  ayrı plan.
