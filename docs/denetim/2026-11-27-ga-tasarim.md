PLAN SÜRÜMÜ: `dc0dd0dfaf3f1b46dbf7443d4ee8a4ed25d5cc5c` — `docs/planlar/GA.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Plan doğru modülde. Backend, şema ve göç değişmiyor, yeni bağımlılık yok, sahiplik TL istisna kaydıyla kapalı. Tasarım bölümü TL'nin "ayrıntı kalsın" kararıyla uyumlu. Kod izni yine de yok, beş şart var. (1) Dosya listesinde sürüm 1'den kalan, Tasarım'la çelişen kalemler var. (2) K2'nin "karşılama hariç" gerekçesi kurulu Pipecat 1.14.0'da yanlış. (3) Beklemenin değeri hangi alandan alınacağı belirsiz. (4) Test planı eksik. (5) Etkilenen iki belge satırı plana yazılmamış.

BULGULAR (önem sırasıyla):

1. [YÜKSEK] [ANAYASA §10 (plan kabul ölçütüdür), §1.1 amaç sapması] Dosya listesi Tasarım'la çelişiyor (sürüm 1 kalıntısı).
   Dosya: docs/planlar/GA.md › Dosya listesi, satır 1–2.
   Sorun: `call-metrics.tsx` satırı "detay tablosu (iki sütun, … toplam satırı yok …)" diyor. Test satırı "toplam satırı yok, … kırılım varken ortalama sütunu yok, eski görüşmede var" diyor. Tasarım ise şunu söylüyor: "Aşama tablosu bütün sütunlarıyla kalır", "Toplam satırı 'Bekleme (kullanıcı susunca ilk sese)' olur". TL sürüm 1'i tam olarak sütun ve satır kaldırdığı için geri çevirdi. Uygulayan, iş listesini izlerse TL'nin reddettiği davranışı yazar.
   Düzeltme: iki satırı Tasarım'a göre yeniden yazın. Detay tablosunda üç sütun kalır ("En yavaş" adı "En uzun" olur), TTS iki satıra bölünür, "Toplam" satırı "Bekleme" satırına dönüşür. Testlerde de aynı düzen olmalı.

2. [YÜKSEK] [ANAYASA §6, §12 (yetenek iddiası birincil kaynakla doğrulanır)] K2'nin dayandığı "karşılama dahil olabilir" iddiası yanlış.
   Dosya: GA.md › Bugün madde 4; › Voice-agent ("karşılama hariç"); › K2.
   Kanıt (pipecat-ai 1.14.0; `infra/voice-agent/pyproject.toml:10` ve uv.lock ile worktree venv aynı sürüm):
   - `pipecat/observers/user_bot_latency_observer.py:973–977`: `on_latency_measured` yalnızca `self._user_stopped_time is not None` iken çağrılıyor. Bu değeri yalnızca `VADUserStoppedSpeakingFrame` atıyor (`:651–653`). Karşılama yalnızca `on_first_bot_speech_latency` ile ölçülüyor (`:966–971`).
   - Kendi ölçümüm (scratchpad betiği, kurulu venv, `time_source` ile):
     - karşılama: `measured` yok, breakdown `CLIENT_CONNECTED`
     - normal tur: `measured 1.75`, breakdown `USER_SILENCE 1.75` (aynı başlangıç: `_user_turn_start_time = _user_stopped_time`, aynı bitiş)
     - VAD stop ile bot sesi arasında `InterruptionFrame` olan tur: `measured 1.75` (geçerli), breakdown `CLIENT_CONNECTED 18.6`. Sebep: `_reset_accumulators` (`:1045–1054`) `_user_turn_start_time` değerini siliyor, `_user_stopped_time` değerini silmiyor.
   Sonuç: iki örneklem arasındaki gerçek fark karşılama değil. Fark, döngünün ortasında kesme karesi gelen turlar. K2 uygulanınca bu turlar (gerçek kullanıcı beklemeleri) ortalama ve p95'ten düşer. Kırılımla tutarlılık sağlanır ama "karşılama hariç" diye bir kazanç yok. TL K2'yi yanlış bir gerekçeyle seçti.
   Düzeltme: Bugün madde 4'ü ve K2 metnini kaynağa göre düzeltin. Düşen tur türünü ve bunun ortalama / p95'e etkisini yazın. Düzeltilmiş K2'yi TL'ye gösterin. Mevcut `USER_SILENCE` süzgeci korunmalı: bu turlarda breakdown toplamı anlamsız (18,6 sn), süzgeç zorunlu.

3. [YÜKSEK] [ANAYASA §6 (hazır yetenek), §10 (kabul ölçütü belirsiz)] Beklemenin değeri belirsiz; Pipecat'in hazır alanı atlanıyor.
   Dosya: GA.md › Voice-agent ("o cevabın parçalarının toplamı").
   Sorun: `LatencyBreakdown.total_secs` (`:428`, `:992`; "The measured interval, which the contributions sum to") hazır alan, ama plan elle toplam tarif ediyor. Ayrıca `CallStats.breakdown` yalnızca `LATENCY_PARTS` anahtarlarını biriktiriyor (`services.py:46–47`, `:71–80`; docs/03:1840 "bilinmeyen atlanır"). Pipecat ise şu anahtarları da üretebiliyor (`user_bot_latency_observer.py:197–275`, `:326`): `first_request`, `turn_completion`, `waiting_for_user`, `llm_tool_call`, `function_handler`, `awaiting_speakable_text`. "Parçaların toplamı" bilinen parçalar mı, tümü mü, belli değil. Mevcut test zaten bu durumu içeriyor: `test_agent.py:242–243` ("bilinmeyen", 9.0). Bilinen parçalar seçilirse bekleme 0,3 sn olur; tümü seçilirse 9,3 sn olur ve kırılım başlığı yine üst rakamı tutmaz. Bugünkü hatta (işaretçi yok, Pipecat işlev çağrısı yok; `services.py` yalnızca `LLMFullResponseStartFrame` / `LLMTextFrame` itiyor) bu anahtarlar oluşmuyor. Yine de seçim planda yazılı olmalı.
   Düzeltme: `stats.latency.append(breakdown.total_secs * 1000)` (yalnızca `USER_SILENCE`) yazın ve bilinmeyen parçanın nereye gideceğine karar verin. Seçenekler: bugünkü gibi atlanır ve fark kabul edilir, ya da `pipeline` satırına eklenir. Kararı teste ve docs/03'e yazın.

4. [YÜKSEK] [ANAYASA §9, §13 (zorunlu test)] Test planı eksik.
   Voice-agent tarafında listelenmeyen ya da kırılacak testler:
   - (a) `test_agent.py:212–224`: `on_latency_measured` ile `stats.latency == [1250.0]` bekliyor. İşleyici kalkınca bu test kırılır, yeniden yazılması planda yok.
   - (b) `CLIENT_CONNECTED` ve `measured_from=None` breakdown'ının beklemeye girmediğini gösteren vaka yok.
   - (c) Bulgu 3'teki bilinmeyen anahtarlı vakada beklenen bekleme değeri yok.
   - (d) `test_speaker_pipeline.py:252–264` (konuşmacı kapısı güvencesi: bekleme kullanıcının susmasından ölçülür, reddedilen parçadan değil) hâlâ `on_latency_measured` üzerinden doğruluyor. Kayıt değeri artık breakdown'dan geldiği için aynı senaryoda `on_latency_breakdown` için de `USER_SILENCE` ve `total_secs > 0.8` doğrulanmalı.
   Ön yüz tarafında somut beklentiler yok:
   - detayda "Bekleme" satırı: ortalama = `latency_avg_ms`, diğer iki hücre "—"
   - TTS "İlk ses": toplam "—"; "Seslendirmenin tamamı": yalnızca toplam
   - "En uzun" sütun başlığı
   - ana ekranda "Toplam bekleme" son hücresi "—" (`call-metrics.test.tsx:43` şu an 7,2 sn bekliyor) ve yeni "Seslendirmenin tamamı" satırı
   Düzeltme: bu vakaları test planına ve dosya listesine adlarıyla yazın.

5. [ORTA] [ANAYASA §13 (belge kodla aynı commit), CLAUDE.md alan belgeleri] Etkilenen belge satırları eksik.
   - docs/10-portal-tasarim.md:754–756 (ana ekran aşama tablosu: "toplam bekleme için ortalama, p50, p95 ve görüşme başına ortalama toplam") değişiyor, plan yalnızca detay cümlesini listeliyor.
   - docs/10:763 ("en yavaş") da güncellenmeli.
   - docs/03-api-sozlesmesi.md:1837–1840 iç uç `latency: {avg_ms, p95_ms}` tanımı: kaynağı değişiyor (USER_SILENCE kırılımının `total_secs` değeri) ve bilinmeyen parça kararı buraya yazılmalı. Sahibi değişen kodun sahibi, yani voice adımının commit'ine girer.
   Düzeltme: üç satırı da dosya listesine ekleyin.

6. [ORTA] [ANAYASA §10 (kapsam açık olmalı); planın kendi ilkesi "her sayı tek bir ölçünün adıyla"] Planın değinmediği iki ekran öğesi var.
   - (a) `call-metrics.tsx:207–221` aşama payı çubuğu servis sürelerinden (`call[k].avg_ms`) çiziliyor ama etiketi "Bekleme süresinin aşamalara dağılımı" (`:211`). Bu, Bugün madde 3'teki karışıklığın aynısı.
   - (b) `:259`'daki eski görüşme notu "ortalama ve en yavaş değerler görünür" diyor. Sütun adı "En uzun" olunca not tutarsız kalır.
   Düzeltme: plan iki öğe için de ne yapılacağını yazsın (yeniden adlandırma ya da kaldırma).

7. [DÜŞÜK] [ANAYASA §12] "Bugün" bölümündeki konum başvuruları kaymış.
   - "Toplam" satırı `:246–253`'te, plan `:243–250` diyor.
   - TTS toplamı `:243`'te, plan `:240` diyor.
   - Sıfır süzgeci `:296`'da, plan `:299` diyor.
   - `StageTable` `routes/_app/-analytics/calls-page.tsx`'te değil, `call-metrics.tsx:70–134`'te. Plandaki `:123` bu dosyanın satırı.
   Düzeltme: başvuruları düzeltin.

Sorulan noktalar:
- **(1) K2 doğru mu:** Yön doğru: tek kaynak, `USER_SILENCE` süzgeci korunuyor, Pipecat'in kendi kırılımı kullanılıyor (§1.1 açısından yama değil). Gerekçe yanlış (Bulgu 2), değer kaynağı belirsiz (Bulgu 3).
- **(2) Kayıttaki anlam değişikliği:**
  - Bugün de `latency_avg_ms` ve `latency_p95_ms` karşılamayı içermiyor (kaynak `:975–977`, ölçüm yukarıda). "Artık karşılamayı içermiyor" diye bir anlam değişikliği yok.
  - Normal turlarda değer birebir aynı (aynı başlangıç ve bitiş anı).
  - Tek fark: döngü ortasında `InterruptionFrame` olan turlar örneklemden düşer. Bunlar seyrek, yeni kayıtlarda ortalama ve p95 bu turlar kadar daha iyimser olabilir.
  - Eski ve yeni kayıtlar karşılaştırılabilir kalır. Ana ekrandaki `avg(latency_avg_ms)`, `percentile_cont(...)` (`pg_call_insights.py:125`, `:142–143`) eski ve yenileri kesintisiz karıştırır. Göç ve dış sözleşme etkisi yok.
  - Planın bu etkiyi doğru biçimde yazması Bulgu 2'nin parçası.
- **(3) Test planı:** yetersiz (Bulgu 4).
- **(4) i18n ve docs/10:**
  - `i18n-keys.test.ts` hem eksik çeviriyi hem kullanılmayan çeviriyi yakalıyor (`:2`), plan bu testi doğrulama adımına koymuş.
  - "En yavaş" ve eski not anahtarları (`locales/en/analytics-calls.json:270`, `:272`) değişecek; yeni anahtarlar `locales/en`'e girecek.
  - docs/10 eksikleri Bulgu 5'te.

Sahiplik:
- K1 kaydı (`docs/denetim/2026-11-27-tl-karar-ga-ana-oturum.md`) var ve TL'nin sözünü içeriyor.
- Kod commit'lerinde ADR-098 ek 5 madde 4 biçiminde `TL istisnası:` satırı gerekir. Kayıt bunu söylüyor.
- `frontend/` ve docs/10 frontend-engineer'ın; `infra/voice-agent/` ve docs/03 iç uç satırı voice-engineer'ın.
- Kural kapsamı, taban ya da üretilen şema değişikliği yok (madde 10–11 uygulanmaz).

Şartlar (plana işlenip TL'ye gösterildikten sonra yeniden çağrılırım):
- Ş1: Bulgu 1 (dosya listesi ve test satırı Tasarım'la uyumlu).
- Ş2: Bulgu 2 (K2 gerekçesi kaynağa göre düzeltilir, düşen tur türü yazılır, TL'ye gösterilir).
- Ş3: Bulgu 3 (`breakdown.total_secs` ve bilinmeyen parça kararı).
- Ş4: Bulgu 4 (test vakaları adlarıyla).
- Ş5: Bulgu 5 ve 6 (belge satırları, çubuk ve eski not kararı).

Şartların durumu (önceki kayıt varsa): bu plan için önceki tasarım kapısı kaydı yok.

Koşulan testler:
- `cd frontend && npx vitest run src/features/analytics/components/call-metrics.test.tsx` → çıkış 0, 4 passed.
- `cd infra/voice-agent && .venv/bin/python -m pytest -q tests/test_agent.py -k latency` → çıkış 0, 2 passed.
- `.venv/bin/python -m pytest -q tests/test_speaker_pipeline.py -k latency` → 1 passed.
- Kurulu sürüm: `importlib.metadata.version('pipecat-ai')` → 1.14.0.
- Gözlemci davranış ölçümü: `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/obs.py` (kurulu venv, `-I`). Çıktı Bulgu 2'de.

Doğrulanamayan risk:
- Gerçek görüşmelerde VAD stop ile bot sesi arasında `InterruptionFrame` ne sıklıkla oluşuyor ve TL'nin gördüğü 1,88 / 1,86 farkını tamamen bu mu açıklıyor, ölçemedim. Parça ortalamalarının ayrı ayrı yuvarlanması da birkaç ms fark yaratır. Sunucudaki bir görüşmenin günlüğüyle doğrulanabilir.

ÖNERİLER (karar etkilemez):
- `call-metrics.tsx` 338 satır; eklenen satırlarla 400 sınırına (§4.2) yaklaşır. Aşarsa `StageTable` ayrı dosyaya alınabilir.
- Ana ekrandaki "p95" bugün görüşme başına p95 değerlerinin yüzdeliği (`pg_call_insights.py:143`; aşamalarda `*_max_ms`'in p95'i, `:137–141`). İpucu ise "100 yanıttan 95'i" diyor. Bu da bir tutarsızlık; planın "İleride" maddesine eklenebilir.
