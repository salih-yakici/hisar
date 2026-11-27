# GA — Sesli görüşme analitiği: hız ölçülerinin tutarlılığı

**Durum: sürüm 3 (2026-11-27). TL onaylı (2026-11-27 — "Onayla (Önerilen)"; K2 "K2-a: kırılımdan hesapla (Önerilen)"); denetmen 2. tur bekliyor.** TL isteği: "buradaki analitikler birbiri ile tutarsız" (Analitik ›
Sesli görüşmeler › görüşme detayı, "Hız" bölümü), "Ön yüzdeki analitiği düzelt önce". Sürüm 1'e TL: "Kırılım detayları
kalmalı dostum, neden kaldırdın ayrıntı" → hiçbir sütun ve kırılım satırı kalkmaz. Sürüm 2 TL onaylı ("Onayla
(Önerilen)"; K1 "Ana oturum (Önerilen)", K2 "Voice-agent'ta düzelt (Önerilen)"); tasarım kapısı ŞARTLI UYGUN
(`docs/denetim/2026-11-27-ga-tasarim.md`, Ş1–Ş5). Sürüm 3 şartları işler; **K2'nin gerekçesi değişti, TL yeniden
seçer**.

## Bugün (ölçüldü; TL'nin yapıştırdığı görüşme, kod ve kurulu Pipecat 1.14.0)

Görüşme detayı (`frontend/src/features/analytics/components/call-metrics.tsx` › `CallMetrics`, `LatencyParts`):

1. **"Toplam" satırı aşamaların toplamı değil** (`:246–253`). "Ortalama" sütununda `latency_avg_ms` (kullanıcı susunca
   ilk sese, 1.883 ms); üç aşamanın ortalaması 358 + 483 + 428 = 1.269 ms. Aynı satırın "En yavaş" sütununda p95, aşama
   satırlarında o sütun en büyük değer (`max_ms`). Son sütunda üç aşama toplamının toplamı.
2. **"Bu görüşmede toplam" TTS satırı başka ölçü** (`:243`, `call.tts.total_ms`). Ortalama ve en yavaş "ilk ses"
   (voice-agent `CallStats.tts`), toplam ise seslendirmelerin tamamı (`tts_total`, `services.py:59`, "yük; beklemeye
   girmez"): 30,85 sn. "Toplam" satırı bunu STT ve LLM ile toplayıp 47,41 sn yazıyor.
3. **Tablo ile kırılım iki ayrı ölçüm** (STT 358 / 368, LLM 483 / 481, TTS 428 / 422). Tablo voice-agent'ın kendi
   sayacından (servise yapılan isteğin süresi), kırılım Pipecat `UserBotLatencyObserver` parçalarından. Aşama payı
   çubuğu (`:207–221`) servis sürelerinden çiziliyor ama etiketi "Bekleme süresinin aşamalara dağılımı" (`:211`).
4. **Üst rakam ile kırılım toplamı farklı örneklemden** (1,88 / 1,86 sn). Kaynak (denetmen ölçümü, Pipecat 1.14.0):
   - Karşılama ikisine de girmiyor: `on_latency_measured` yalnızca kullanıcı sustuktan sonra
     (`user_bot_latency_observer.py:973–977`); karşılama `on_first_bot_speech_latency` ile ayrı.
   - Normal turda iki ölçüm birebir aynı (aynı başlangıç ve bitiş).
   - Fark: kullanıcının susmasıyla botun sesi arasında **araya girme (kesme) karesi** gelen turlar. Bu turlarda
     `on_latency_measured` geçerli bekleme verir (üst rakama ve p95'e girer), kırılım ise `CLIENT_CONNECTED` olarak gelir
     (anlamsız, ör. 18,6 sn) ve bugünkü `USER_SILENCE` süzgeci (`session.py:183`) onu doğru olarak dışlar. Ayrıca parça
     ortalamaları ayrı ayrı yuvarlandığı için birkaç ms fark.
   - Kırılımda bilinmeyen parça atlanıyor (`services.py:71–80`, docs/03:1840); Pipecat `first_request`,
     `turn_completion`, `waiting_for_user`, `llm_tool_call`, `function_handler`, `awaiting_speakable_text` da üretebilir
     (bugünkü hatta oluşmuyor; oluşursa kırılım toplamı üst rakamı tutmaz).

Ana ekran (`StageTable`, `call-metrics.tsx:70–134`): aynı 1 ve 2 — "Toplam bekleme" satırının son sütunu aşama
toplamlarının toplamı (`:123`, TTS'te seslendirmenin tamamı dahil).

## Tasarım

İlke: **ekrandaki her sayı tek bir ölçünün adıyla durur; toplanan şeyler gerçekten toplanır; ayrıntı kalkmaz.**

### Görüşme detayı
- **Aşama tablosu üç sütunuyla kalır:** "Ortalama", "En uzun" (eski adı "En yavaş"; başlıktaki p95 "en yavaş %5" ile
  karışmasın), "Bu görüşmede toplam". Tablonun başlığı "Servis süreleri" olur, altında tek cümle: "Servis süresi
  isteğin kendisi; aşağıdaki kırılım kullanıcının beklediği süreyi aşama aşama, geçişler dahil gösterir."
- **TTS iki satır:** "İlk ses" (ortalama, en uzun; toplam "—" — kayıtta tutulmuyor) ve "Seslendirmenin tamamı" (ortalama
  ve en uzun "—", toplam = `tts.total_ms`, altında "beklemeye girmez").
- **"Toplam" satırı "Bekleme (kullanıcı susunca ilk sese)" olur:** ortalama = `latency_avg_ms` (üst rakamla aynı),
  "En uzun" ve "Bu görüşmede toplam" "—" (kayıtta yok; p95 başlıkta). Aşamaların toplanmış hâli hiçbir yerde gösterilmez.
- **Aşama payı çubuğu** (`:207–221`) kırılım varken kırılım parçalarından çizilir, etiketi aynı kalır ("Bekleme süresinin
  aşamalara dağılımı" — artık doğru); kırılım yoksa (eski görüşme) servis sürelerinden çizilir ve etiketi "Servis
  sürelerinin dağılımı" olur.
- **Eski görüşme notu** (`:259`): "Bu görüşmede toplamlar ölçülmemiş (önceki sürüm); ortalama ve en uzun değerler görünür."
- **Kırılım** ("Bekleme nereye gidiyor") bütün satırlarıyla kalır; açıklamasına "kullanıcının beklediği süre" eklenir.

### Ana ekran (`StageTable`)
- "Toplam bekleme" satırının "Görüşme başına toplam" hücresi "—" (bekleme bir aşama toplamı değil).
- TTS satırının "görüşme başına toplam" hücresi "—" olur, altına yeni satır: "Seslendirmenin tamamı" (ortalama, p50, p95
  "—"; görüşme başına toplam = bugünkü `avg_totals.tts`).
- Açıklama cümlesi: "Görüşme başına toplam: o aşamanın bir görüşme boyunca harcadığı sürenin ortalaması; seslendirmenin
  tamamı beklemeye girmez."

### Voice-agent (K2'ye bağlı)
- **K2-a (öneri):** `session.py` `on_breakdown`'da yalnızca `USER_SILENCE` kırılımı için
  `stats.latency.append(breakdown.total_secs * 1000)` (Pipecat'in hazır alanı: "The measured interval, which the
  contributions sum to"); `on_latency_measured` işleyicisi kalkar. `CallStats.breakdown` bilinmeyen parçayı atmaz,
  `pipeline` ("Diğer") parçasına ekler; böylece kırılım toplamı üst rakamla aynı cevaplardan ve aynı süreyi verir.
  Bedeli: kullanıcı sustuktan sonra araya girme karesi gelen turlar ortalama ve p95'ten düşer (seyrek; o turların
  kırılımı zaten anlamsız). Eski ve yeni kayıtlar karşılaştırılabilir kalır (normal turda değer aynı; göç ve dış
  sözleşme etkisi yok).
- **K2-b:** voice-agent değişmez; ön yüzde kırılımın altına "üst rakam araya girilen turları da sayar, kırılım saymaz"
  notu. Bilinmeyen parça yine atlanır.

## Hazır çözüm notu (§6)
Pipecat'in kırılım olayı ve `LatencyBreakdown.total_secs` alanı kullanılır; elle toplam yok. Yeni paket yok.

## Dosya listesi

| Dosya | Değişiklik | Sahip | Adım |
|---|---|---|---|
| `frontend/src/features/analytics/components/call-metrics.tsx` | Detay: üç sütun ("En uzun"), "Servis süreleri" başlığı ve açıklama cümlesi, TTS iki satır, "Bekleme" satırı (ortalama + iki "—"), aşama çubuğu kırılımdan (yoksa servis süreleri, etiketiyle), eski görüşme notu. Ana ekran: bekleme toplam hücresi "—", TTS toplamı "—" ve "Seslendirmenin tamamı" satırı, açıklama cümlesi. 400 satırı aşarsa `StageTable` ayrı dosyaya (`stage-table.tsx`) | frontend-engineer | 1 |
| `frontend/src/features/analytics/components/call-metrics.test.tsx` | Testler 1–4 (aşağıda) | frontend-engineer | 1 |
| `frontend/src/locales/en/analytics-calls.json` | "En uzun", eski not, yeni metinler; kullanılmayan anahtarlar silinir | frontend-engineer | 1 |
| `docs/10-portal-tasarim.md` | :754–756 ana ekran aşama tablosu cümlesi; :763 detay hız bölümü ("en uzun", TTS iki satır, bekleme satırı, servis süreleri) | frontend-engineer | 1 |
| `infra/voice-agent/agent/session.py` | K2-a: bekleme `USER_SILENCE` kırılımının `total_secs` değerinden; `on_latency_measured` kalkar | voice-engineer | 2 |
| `infra/voice-agent/agent/services.py` | K2-a: `CallStats.breakdown` bilinmeyen parçayı `pipeline`'a ekler | voice-engineer | 2 |
| `infra/voice-agent/tests/test_agent.py` | Testler 5–7 | voice-engineer | 2 |
| `infra/voice-agent/tests/test_speaker_pipeline.py` | Test 8 | voice-engineer | 2 |
| `docs/03-api-sozlesmesi.md` | :1837–1840 iç uç: `latency` kaynağı (`USER_SILENCE` kırılımının `total_secs`), bilinmeyen parça `pipeline`'a | voice-engineer | 2 |

Backend, kayıt şeması ve API değişmez; göç yok (K3).

## Testler

Ön yüz (`call-metrics.test.tsx`):
1. Detay, kırılımlı görüşme: aşama tablosunda "Ortalama", "En uzun", "Bu görüşmede toplam" başlıkları; "İlk ses"
   satırında toplam "—"; "Seslendirmenin tamamı" satırında yalnızca toplam (`tts.total_ms`); "Bekleme" satırında ortalama
   `latency_avg_ms`, diğer iki hücre "—"; "Toplam" diye satır yok; çubuğun `aria-label`'ı "Bekleme süresinin aşamalara
   dağılımı".
2. Detay, eski görüşme (kırılım yok, toplamlar `null`): çubuğun etiketi "Servis sürelerinin dağılımı", not metni "en uzun".
3. Kırılım: bugünkü test (parçalar sırasıyla, ms ve pay, en büyük pay, sıfır parça yok) aynen geçer.
4. Ana ekran: "Toplam bekleme" satırının son hücresi "—" (bugün 7,2 sn bekleniyor, `:43`); "Seslendirmenin tamamı"
   satırı görüşme başına toplamı gösterir, TTS satırının toplamı "—"; p50 / p95 açıklama düğmeleri aynen.

Voice-agent (K2-a):
5. `test_agent.py` `test_latency_and_talk_come_from_pipecat_observers` yeniden yazılır: `USER_SILENCE` kırılımı
   (`total_secs` 1,25) → `stats.latency == [1250.0]`; `on_latency_measured` artık bir şey yazmaz.
6. Yeni: `CLIENT_CONNECTED` ve `measured_from=None` kırılımı beklemeye ve kırılıma girmez.
7. Yeni: bilinmeyen anahtarlı kırılım (bugünkü `:242–243` vakası, "bilinmeyen" 9,0 sn) → bekleme `total_secs`, bilinmeyen
   parça `latency_parts["pipeline"]`'a eklenir; kırılımın toplamı beklemeyle aynı.
8. `test_speaker_pipeline.py` :252–264: aynı senaryoda kırılım olayı da `USER_SILENCE` ve `total_secs > 0.8` (bekleme
   reddedilen parçadan değil kullanıcının susmasından).

K2-b seçilirse 5–8 yok; ön yüzde test 1'e not metni eklenir.

## Adımlar
1. **Ön yüz** (tek commit). Doğrulama: `vitest` (`features/analytics`, `i18n-keys`, `code-standard`, `architecture`),
   `tsc -b`, `eslint`, `prettier`; tarayıcıda görüşme detayı ve ana ekran (yerel kayıtlı görüşme varsa; yoksa bileşen
   testi), 1440 ve 375.
2. **Voice-agent** (K2-a ise, tek commit). Doğrulama: `cd infra/voice-agent && .venv/bin/python -m pytest -q`, `ruff`.
3. Hedefli `reviewer`, tam koşu (ön yüz kapıları + voice-agent testleri), teslim kapısı, TL onayıyla PR.

## İleride
- Ana ekranda aşama p95'i bugün görüşme başına `*_max_ms` değerlerinin yüzdeliği (`pg_call_insights.py:137–143`), ipucu
  ise "100 yanıttan 95'i" diyor; toplu yüzdeliklerin kırılım parçalarından verilmesi backend toplaması ister — ayrı iş.

## TL kararları / soruları (öneriyle)
- **K1 Yürütme:** kod ana oturumda — TL seçti ("Ana oturum (Önerilen)"); kayıt
  `docs/denetim/2026-11-27-tl-karar-ga-ana-oturum.md`.
- **K2 Üst rakamın kaynağı (yeniden):** sürüm 2'deki "karşılama dahil" gerekçesi yanlıştı (Bugün › 4). K2-a: bekleme
  kırılımın `total_secs` değerinden, bilinmeyen parça "Diğer"e — üst rakam, p95 ve kırılım aynı cevaplardan; araya
  girilen seyrek turlar ortalamadan düşer. K2-b: voice-agent değişmez, ön yüzde not. — TL seçti ("K2-a: kırılımdan hesapla (Önerilen)").
- **K3 Kayıt ve API'ye alan ekleme:** eklenmez; üç hücre "—" (göç gerekmesin) — TL onaylı sürüm 2'deki gibi.

## Sürüm notu
- **Sürüm 2 (2026-11-27):** TL'nin "ayrıntı kalsın" kararı; sütun ve kırılım satırı kalkmaz.
- **Sürüm 3 (2026-11-27):** tasarım kapısı şartları: Ş1 dosya listesi Tasarım'la uyumlu; Ş2 K2 gerekçesi Pipecat 1.14.0
  kaynağına göre düzeltildi (karşılama değil, araya girilen turlar), TL yeniden seçer; Ş3 `total_secs` ve bilinmeyen
  parça "Diğer"e; Ş4 test vakaları adlarıyla; Ş5 docs/10 :754–756 ve :763, docs/03 :1837–1840, aşama çubuğu ve eski not.
  Konum başvuruları düzeltildi.
