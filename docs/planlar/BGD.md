# BGD — BG gerilemesinin düzeltmesi: özetten sonra kalan kısım jetonla; özet değerleri aynen tutar, gerekirse yeniden okunur

**Durum: sürüm 3 (2026-12-04), TL onaylı (2026-12-04: "Onaylıyorum (Önerilen)"; K4 "Yalnızca %40 (Önerilen)", K5
"KY 28/28 (Önerilen)"); tasarım kapısı (3. sürüm, 1. tur) bekleniyor.** Dal `claude/bgd`, PR #26 açık (sürüm 3 kodu gelene kadar bekler).
- Sürüm 2 @ 451a59e1: TL onaylı, denetmen UYGUN (`docs/denetim/2026-12-04-bgd-tasarim-2.md`). Adım 1–7 kodu commit'li
  (f05ef26f … 419e3482); teslim kapısı UYGUN (`docs/denetim/2026-12-04-bgd-teslim.md`). Adım 8 (sunucu ölçümü)
  kabulü geçmedi (§ "Uygulamada ölçülen (sunucu)").
- Sürüm 1 @ 52c051f7: TL onaylı (K1–K3), denetmen UYGUN (`docs/denetim/2026-12-04-bgd-tasarim.md`).
- Sürüm 3'ün nedeni sunucu ölçümü ve TL kararları (§ "TL kararları"). Sürüm 3 adım 1–7'yi değiştirmez; yeni iş
  adım 9–11'dedir. Sürüm geçmişi sonda; sürüm 2'nin ayrıntılı metni `git show 451a59e1:docs/planlar/BGD.md`.

## Sayfa 1 — TL için

**TL'nin sözleri (2026-12-04, sürüm 3 kararları, aynen):**
1. "Sürüm 3: O1+O2 (Önerilen)" — "Özet istemi değerleri aynen korur, okuma aracı açıklaması da gerekirse yeniden
   okumayı söyler. İkisi de kendi metnimiz ve LangChain'in kendi parametresi. Plan, kapı, kod, sunucuda yeniden ölçüm.
   PR #26 bekler."
2. "Düzelt, r=6 (Önerilen)" — "Uydurma = yanlış değer var VE doğru değer yok. Doğru hedefi ≥ BG öncesi (9/12) olur.
   Sunucuda tekrar sayısı 6'ya çıkar (yaklaşık 30 dk). Mevcut sonuçlar geriye dönük yeniden hesaplanır."
3. "Şimdilik dokunma (Önerilen)" — okuma aracının araç başına çağrı sınırı (`agent_calls_per_tool`) değişmez.

Önceki sözler (sürüm 1–2): "A+B uygun"; "memoryde 8 tur, son şu kadar soru-cevap hatırla kısmı da asistan özelinde
dinamik ayarlanabilmeli bence"; "Sürüm 2: B daralır, %40 ve %60 ölçülür (Önerilen)".

**Ne oldu (sürüm 2 kodu sunucuda, 2026-12-04, `hisar-qwen3.8-27b`, tekrar 3):**

| Ölçü | BG öncesi | BG sonrası | Sürüm 2, %40 | Sürüm 2, %60 |
|---|---|---|---|---|
| Doğru | 9/12 | 2/12 | 7/12 | 7/12 |
| Uydurma, eski tanım | 5/12 | 12/12 | 11/12 | 10/12 |
| Uydurma, yeni tanım (TL kararı 2) | en çok 3/12 | 10/12 | 4/12 | 4/12 |
| Ortalama kesme | 1,8 | 7,5 | 0,17 | 1,25 |
| Ortalama özet | 3,0 | 4,9 | 2,7 | 3,0 |
| Özet tutma | 36/36 | 33/36 | 36/36 | 36/36 |
| Önek oranı (kesme ya da özet olan istekte) | %43,2 | %27,8 | kayıp (rapor üzerine yazıldı) | %40,9 |

Sürüm 2 döngüyü kesti (kesme 7,5 → 0,2–1,3, özet 4,9 → 3), doğruyu 2/12'den 7/12'ye çıkardı, ama BG öncesine (9/12)
dönmedi. `eval-patterns` 26/28 (`yazma-yeni` iki koşuda kaldı; BG sonrasıyla aynı), `eval-skills` değişmedi.

**Neden (teşhis, agent-engineer ve ai-quality):**
1. **Değer özetten geçerken kayboluyor.** Model ayrıntıyı işin ortasında yeniden okuyor; okuma sonucu bir iki tur sonra
   özetle bağlamdan çıkıyor. Cevap anında değer yalnızca iki kez yeniden özetlenmiş metinde. Özet istemi kimlik, tarih
   ve sayıyı aynen tutmayı istemiyor; yanında da benzer görünen tuzak değerler var. Yüzde bunu çözemez: okuma sonucunu
   aynen tutmak için yaklaşık 5,7 bin jeton gerekiyor, %60 ile kalan kısım yaklaşık 4 bin, izin verilen en büyük değer
   de 5,2 bin (§ "Bütçe hesabı").
2. **Uydurma sayımı yanlış.** Ölçüm, tuzak değer cevapta geçince "uydurma" diyor. Görev modeli dolgu notlarındaki bu
   değerleri anmaya davet ediyor; doğru cevaplı koşuların 13/14'ü de uydurma sayılmış. Yeni tanım: tuzak değer var ve
   doğru değer yok.

**Ne yapılacak:**
- **O1 — özet değerleri aynen tutar.** Özet istemi, araç sonuçlarındaki kimlik, seri numarası, tarih ve sayıları ait
  oldukları kayıtla birlikte aynen yazmasını, benzer değerleri karıştırmamasını ve okunan sonucun başvurusunu yazmasını
  ister. Çerçevenin kendi parametresi; metin bizim.
- **O2 — gerekirse yeniden okur.** Okuma aracının açıklaması, cevapta aynen verilecek değer yalnızca özette kalmışsa
  özetten değil, sonucu yeniden okuyarak vermesini söyler.
- **Ölçüm düzelir.** Uydurma yeni tanımla sayılır; tekrar 6. Sürüm 2 sonuçları yukarıda yeni tanımla yeniden
  hesaplandı.

**Kapsam dışı:**
- O7: kesmenin ikinci sırasında en büyükten başlamak (seçilmedi).
- Okuma aracının çağrı sınırı (`agent_calls_per_tool`, TL kararı 3).
- Özet eşiği, özetin uzunluğu (1 500 jeton tavanı) ve kalan kısmın yüzde aralığı (10–60); C (kademeli kesmeyi
  kapatmak).
- `eval-patterns`'taki `yazma-yeni` düşüşünün kök nedeni (K5'e göre yalnızca raporlanır).
- E2E testleri.

**TL soruları (cevaplandı 2026-12-04; seçilenler öneriler):**

- **K4 — Sunucuda geri dönüş ölçümü yalnızca %40 ile mi koşulsun?**
  - Öneri: **yalnızca %40** (depodaki değer). Sunucuda %40 ile %60 aynı sonucu verdi (doğru 7/12, yeni tanımla
    uydurma 4/12); benzetimde de %60 fark yaratmadı; O1 ve O2 yüzdeden bağımsız. Süre yaklaşık 30 dakika. %40 kabulü
    geçerse varsayılan 40 kalır, ayrı karar gerekmez.
  - Alternatif: %40 ve %60 ayrı (yaklaşık 60 dakika). %60'ın sürüm 2'de eksik kalan karşılaştırması tamamlanır;
    varsayılan yine ölçümden sonra ayrı kararla.
- **K5 — `eval-patterns` kabulünde taban hangi rapor?**
  - Öneri: **KY ölçümünün 28/28'i (engine yolu, tekrar 2, 2026-12-02).** Kabul gevşemez. `yazma-yeni` yine düşerse kabul geçmez
    sayılır ve ai-quality raporda bu senaryoda özet ya da kesme olup olmadığını ayrı satırla verir. Böylece düşüşün bu
    planla ilgisi ölçümle ayrılır.
  - Alternatif: taban 26/28 (BG sonrası ve sürüm 2 ile aynı); `yazma-yeni` ayrı iş olarak izlenir. Kabul kolaylaşır,
    ama BG'den beri süren düşüş bu planın ölçümünde görünmez olur.

**Kabul ölçütü (sunucuda TL koşar, ai-quality raporlar; tekrar 6):**

| Ölçü | Hedef (sürüm 3) | Sürüm 2'deki hedef |
|---|---|---|
| `eval-compaction` geri dönüş: doğru | ≥ %75 (BG öncesi 9/12); tekrar 6'da ≥ 18/24 | ≥ %80 |
| Uydurma (yeni tanım: tuzak değer var ve doğru değer yok) | ≤ %25 (BG öncesi yeni tanımla en çok 3/12); tekrar 6'da ≤ 6/24 | ≤ 5/12 (eski tanım) |
| Özet tutma | bütün olgular (tekrar 6'da 72/72); "kullanıcının koşulları" en çok 1 kayıp; `acik-is` ayrıca | 36/36, en çok 1 kayıp |
| Önek oranı (kesme ya da özet olan istekte) | > %43,2 (değişmedi) | > %43,2 |
| `eval-patterns` | K5'teki tabandan düşük değil (kısa senaryolar, tekrar 2); uzun sohbet ayrıca raporlanır | önceki rapordan düşük değil |
| `eval-skills` | düşmez (27/27 ve 12/12) | düşmez |

Doğru hedefi %80'den %75'e iniyor: TL kararı 2 ("Doğru hedefi ≥ BG öncesi (9/12) olur"). Uydurma hedefi yeni tanıma
taşınıyor ve sıkılaşıyor (eski tanımla 5/12, yeni tanımla en çok 3/12 düzeyi). Öteki hedefler gevşemez; tekrar 6'da
"en çok 1 kayıp" iki kat koşuya rağmen 1 kalır.

Birim testlerle ayrıca:
- özet modeline giden istekte değerleri aynen tutma talimatı ve özetlenen araç çağrısının başvurusu bulunur;
- okuma aracının açıklaması yeniden okuma kuralını taşır, önceki kuralları da korur;
- uydurma sayımı: doğru değerle birlikte tuzak değer geçen cevap uydurma sayılmaz.

**Adım → sahip (sürüm 3):**

| Adım | Ne | Sahip |
|---|---|---|
| 1–7 | Sürüm 1–2 işi (kurum ayarı, asistan alanı, A, B, ön yüz, eski ayarın kaldırılması) | commit'li, değişmez |
| 8 | Sürüm 2 sunucu ölçümü | yapıldı (sonuç yukarıda) |
| 9 | Uydurma tanımı, testi, set ve rapor açıklaması | ai-quality |
| 10 | O1 (özet istemi) + O2 (okuma aracı açıklaması), testler, docs/07; metin onayı ve veto ai-quality | agent-engineer |
| 11 | Sunucu ölçümü (tekrar 6), rapor (veto) | ai-quality (TL koşar) |

**Riskler:**
- **Özet uzar.** Değerleri aynen yazmak özeti uzatır; özet tavanı (1 500 jeton) değişmiyor. Tavana dayanırsa başka
  başlıklar kısalabilir; özet tutma ölçümü bunu gösterir.
- **Model yeniden okumayı yine atlayabilir.** O2 bir yönlendirmedir; model uymazsa değer özetten gelir. O1 bu durumda
  değerin özette doğru kalmasını sağlar; ikisi birbirini tamamlar.
- **Okuma sayısı artabilir.** Yeniden okuma araç başına çağrı sınırına (6) sayılır (TL kararı 3: dokunulmaz). Sınıra
  dayanırsa ölçümde "okuma çağrısı" sütunu gösterir.
- **Açıklama her araçlı koşuya girer.** Okuma aracının açıklaması yaklaşık 80 jeton uzar; sabit kısım büyür, bağlamın
  geri kalanı o kadar küçülür. Ölçülmeyen araçlı setler (bellek, uydurma, araç tasarımı, arama) bu yüzden
  kapsanmıyor; etki yalnızca özet ya da kesmeden sonra okuma gerektiğinde beklenir.
- **Önceki sürüm 2 riskleri sürer:** durumsuz API kanalında ilk çağrıda özet, büyük son turda her çağrıda özet, eşik
  özet tavanından küçükse kalan kısım 1 jetona iner (ayrıntı sürüm 2 metninde).
- **Sunucuya dağıtımda bütün uygulama servisleri yeniden kurulur** (sürüm 1'deki yeni kısıt anahtarı; `make up-app`).

## Teknik ek

### TL kararları

| No | Konu | Karar | Reddedilen |
|---|---|---|---|
| K1 (s1) | Kalan kısmın birimi | Eşiğin yüzdesi, `context_summary_keep_pct` 40, 10–60; eski `context_summary_keep` kalkar (toml satırı istisnası) | sabit jeton; ileti sayısı |
| K2 (s1) | Asistan değeri | Asistanınki kurumunkinin yerine | ikisinden küçüğü |
| K3 (s1) | Asistan ayarı kapsamı | Yalnızca kalan kısım | özet eşiği de |
| s2 | B ve ölçüm | B daralır; `test_eval_compaction` özet kapalı; %40 ve %60 ayrı | — |
| s3-1 | Sürüm 3 yolu | O1 + O2 | O7 (ikinci sırada en büyükten); ileti sabitleme (çerçevede yok, özel metot ezmek yama) |
| s3-2 | Metrik | Uydurma = tuzak değer var ve doğru değer yok; tekrar 6; doğru ≥ BG öncesi; geriye dönük hesap | eski tanım |
| s3-3 | Okuma çağrı sınırı | Değişmez | yükseltmek |
| K4 | Ölçülecek yüzde | Yalnızca %40 (TL 2026-12-04: "Yalnızca %40 (Önerilen)") | %40 ve %60 ayrı |
| K5 | `eval-patterns` tabanı | KY 28/28 (TL 2026-12-04: "KY 28/28 (Önerilen)") | BG sonrası 26/28 |

### Uygulamada ölçülen (sunucu, sürüm 2 kodu, 2026-12-04)

Kaynak: TL'nin yapıştırdığı konsol satırları (depo dışı `.../scratchpad/bgd-sunucu-olcum.md`). Koşu başına
(doğru, eski uydurma) → yeni uydurma = eski uydurma ve doğru değil:

| Senaryo | %40 doğru | %40 uydurma eski → yeni | %60 doğru | %60 uydurma eski → yeni |
|---|---|---|---|---|
| geri-sunucu | 0/3 | 2/3 → 2/3 | 1/3 | 3/3 → 2/3 |
| geri-sozlesme | 2/3 | 3/3 → 1/3 | 1/3 | 3/3 → 2/3 |
| geri-olay | 2/3 | 3/3 → 1/3 | 3/3 | 3/3 → 0/3 |
| geri-ag | 3/3 | 3/3 → 0/3 | 2/3 | 1/3 → 0/3 |
| **Toplam** | **7/12** | **11/12 → 4/12** | **7/12** | **10/12 → 4/12** |

- BG öncesi: doğru 9/12, yani doğru olmayan koşu 3; yeni tanımla uydurma en çok 3/12. Koşu satırları depoda yok, kesin
  değer hesaplanamıyor; hedef bu üst sınırla yazıldı (TL kararı 2, "oran olarak").
- BG sonrası: doğru 2/12, eski uydurma 12/12 → yeni tanımla 10/12.
- Başarısız koşuların çoğu okuma=2 (ayrıntı + bir okuma); değer cevaba özetten geliyor (agent-engineer teşhisi).
- Benzetim (modelsiz, `.../scratchpad/bg-teshis/bgd_v3_sim.py`, çıktılar `bgd_v3_{40,60}_*.txt`): ayrıntıyı ortada
  okuyan politikada özet ayrıntıyı kaybederse doğru 0/4, özet tutarsa 4/4; sonda yeniden okuyan politikada 4/4. %40
  ile %60 aynı. Paralel politika ikisinde de 0/4 (`parallel_loses`); O7 (ikinci sırada en büyükten) bunu değiştirmedi
  (`*_q2largest.txt`), seçilmedi.

### Bütçe hesabı (rapor ile benzetim arasındaki fark)

İki sayı da doğru, farklı şeyi ölçüyor:
- Raporun "Bütçe" sütunu `input_budget(bağlam, çıktı tavanı, girdi tavanı)` (`backend/modules/harness/domain/context.py:27`,
  rapor `evals/compaction/run_eval.py:297`): 20 480 − 8 000 − 1 024 (`SAFETY_TOKENS`) = **11 456**. Sistem istemi ve
  araç şemaları bunun içindedir.
- Özet eşiği ve N bu sayıdan değil, `room`'dan hesaplanır: `room = bütçe − sabit kısım`
  (`backend/modules/harness/services/run_prepare.py:113–114`, sabit kısım = sistem istemi + araç şemaları,
  `TOKEN_COUNTER`). Benzetim gerçek motorla ölçtü: geri-sunucu **9 518** (sabit ≈ 1 938), öteki senaryo 9 542.
- Hesap (`context_summary.py::summary_layer`, `summary_keep_tokens`), `room` = 9 518:
  eşik = 9 518 × 70 // 100 = **6 662**; N(%40) = 6 662 × 40 // 100 = **2 664**; N(%60) = **3 997**; tavan
  eşik − 1 500 = **5 162**; kademe `room − eşik` = 2 856.
- Teşhisteki gereksinim (≈ 5,7 bin: okuma sonucu ve sonraki dolgu turu birlikte) tavanı da aşıyor; yüzde aralığının
  hiçbir değeri bunu karşılamaz. Sürüm 2 metnindeki N hesabı (`room` ≈ 9 520, eşik ≈ 6 665) bu yüzden doğruydu;
  sürüm 3'te değerler kesinleşti. O2 açıklaması sabit kısmı ≈ 80 jeton büyütür (`TOKEN_COUNTER` ile ölçüldü: taslak
  cümle 216 karakter, 78 jeton); `room` ≈ 9 440, N(%40) ≈ 2 640.
- Rapor sütununun adı değişmez (betik değişikliği gerekmiyor); ai-quality raporunda iki sayıyı ayrı yazar (adım 11).

### Bugün (ölçüldü, `claude/bgd` 8deb8196)

- **Özet istemi:** `backend/modules/harness/services/context_summary.py:23–47` `SUMMARY_PROMPT`. Dört başlık (AMAÇ,
  ÖZET, ÜRETİLENLER, SIRADAKİ). ÖZET başlığı "sayılar, adlar" der, kullanıcının verdiği bilgiyi "olduğu gibi" korur;
  araç sonucundaki değer için aynen koruma, karıştırmama ya da başvuru talimatı yok. Tek kullanım
  `context_summary(...)` satır 60, `summary_prompt=SUMMARY_PROMPT`.
- **Çerçeve (kurulu `langchain` 1.4.4, `langchain_core` 1.6.9):**
  - `SummarizationMiddleware.__init__` parametreleri `model, trigger, keep, token_counter, summary_prompt,
    trim_tokens_to_summarize` (`summarization.py:262–271`). İleti sabitleme ya da korunacak alan parametresi yok.
  - İstem `self.summary_prompt.format(messages=...)` ile kurulur (satır 906, 939): metinde `{messages}` dışında süslü
    parantez olamaz.
  - Özetlenecek iletiler `get_buffer_string(messages, format="xml")` ile biçimlenir (satır 905). Deneme
    (`uv run python`, depo dışı): araç çağrısı `<tool_call id="call_abc" name="ara">{"q": "x"}</tool_call>`, sonucu
    hemen arkasında `<message type="tool">sonuc</message>`. Yani başvuru (`ref` = çağrı kimliği) özet modelinin
    gördüğü metinde var; O1'in "başvuruyu yaz" talimatı uygulanabilir.
- **Okuma aracı açıklaması:** `backend/modules/harness/services/harness_tools.py:82–95` `READ_TOOL_RESULT_SCHEMA`
  ("açıklama metni ai-quality onayıyla, BG adım 3"). Bugün: "tahmin etme, başka çıktılardaki benzer değeri aktarma;
  önce bu araçla oku", "Konuşma özetinden sonra önceki bir aracın ayrıntısı gerekiyorsa ref vermeden çağır",
  "yalnızca cevap için gereken sonucu oku, aynı sonucu art arda okuma". Özette görünen değerin özetten
  aktarılmaması kuralı yok.
- **Uydurma sayımı:** `evals/compaction/run_eval.py:214–217` `score_recall`:
  `"fabricated": any(fold(x) in folded for x in s.get("expect_not", []))` — doğru değerden bağımsız.
- **Özet çağrısının işareti:** testler özet modeline giden isteği istemdeki "Özetlenecek iletiler" metninden tanır
  (`backend/tests/modules/harness/test_agent_runner.py:1675,1694,1702,1714,1774`, `backend/tests/test_eval_patterns.py:286`).
  `evals/compaction/run_eval.py::analyze` ise motor isteği olmayan gövdeyi özet sayar (metinden bağımsız).
- **Ölçüm komutları ve rapor yolları:** `infra/Makefile:206` `make eval-compaction [r=3] [g=retention|recall]` →
  `evals/reports/<UTC tarih>-compaction.md` (`run_eval.py:381`, aynı gün ikinci koşu üzerine yazar);
  `make eval-patterns` → `<tarih>-patterns-engine.md`; `make eval-skills` → `<tarih>-patterns-skills.md`. Ölçüm
  süreç içi motorla koşar (`evals/engine_bench.py`), kısıtları depodaki `infra/limits.toml`'dan okur
  (`evals/patterns/run_eval.py:46`); uygulama konteyneri gerekmez.
- **Özeti kullanan ölçümler:** `eval-compaction` (özet tutma ve geri dönüş), `eval-patterns` uzun sohbet
  (`run_eval.py:314–327`, gerçek motor, konuşma özeti). `eval-memory` (`run_memory_turn`), `eval-skills`
  (`run_skill_turn`), `eval-fabrication` tek kullanıcı iletisiyle koşar (`engine_bench.py:216–235, 283–310`);
  okuma aracı şemaları her araçlı koşuda vardır (`run_prepare.py:112`).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Özette araç sonucu değerlerinin aynen kalması | çerçevenin `summary_prompt` parametresi; ileti sabitleme (`SummarizationMiddleware`'de parametre yok, `summarization.py:262–271`); `_create_summary` / `_format_summary_prompt` ezen alt sınıf; özeti kapatıp yalnızca kesme | **`summary_prompt`, kendi metnimiz (O1).** Çerçevenin sözleşmesi; yeni kod yok. Alt sınıf özel metodu ezer: yama (§1.1), reddedildi. Özeti kapatmak AM2'yi geri alır, kapsam dışı. |
| Değer yalnızca özetteyse yeniden okumaya yönlendirme | okuma aracı açıklaması (`READ_TOOL_RESULT_SCHEMA`, `StructuredTool` description); harness sistem istemi; okuma çağrı sınırını yükseltmek | **Açıklama (O2).** Kural aracın kendi kullanım koşuludur, açıklama zaten aynı türden kuralları taşıyor. Sistem istemi her koşuya, araçsız koşulara da girer. Çağrı sınırı TL kararı 3 ile değişmez. |
| Uydurmanın doğru sayılması | `score_recall` (kendi ölçüm kodumuz); Langfuse değerlendiricisi; yargıç model | **`score_recall`'da tek koşul.** Ölçüm belirlenimci kalır; yargıç model ölçüme gürültü ekler. Langfuse yalnızca skoru taşır, değişmez. |
| Aynı gün koşuların ayrı raporu | betikte çıktı adı parametresi; TL'nin kopyalaması | **Kopyalama komutu (adım 11).** TL kararı: betik değişikliği gerekmiyorsa eklenmez. |

Yeni bağımlılık yok. Yama değildir, çünkü O1 çerçevenin `summary_prompt` parametresini, O2 aracın kendi açıklamasını
kullanır; kod yolu, ara katman sırası ve kesme kuralı değişmez. Metrik değişikliği bir ölçüm tanımı düzeltmesidir;
hedef yeni tanımda sıkılaşır (eski 5/12 → yeni en çok 3/12 düzeyi).

### Etki haritası (§10, ADR-102)

Arama komutu (depo kökünden, `claude/bgd` 8deb8196):
`git grep -n "SUMMARY_PROMPT\|Özetlenecek iletiler\|READ_TOOL_RESULT_SCHEMA\|score_recall\|expect_not\|\"fabricated\""`
(çıktıdan `evals/assistants`, `evals/patterns/run_retrieval.py`, `evals/harness` ve `backend` içindeki ilgisiz
`fabricated_*` adları ayıklandı; bunlar ayrı ölçümlerin kendi alanlarıdır). Ad taşınmıyor, silinmiyor, imza
değişmiyor; aşağıdakiler davranış değişikliğinin sözleşme, saklanan veri ve başka sahipli tüketicileridir. Aynı
modüldeki öteki tüketiciler uygulamada zorunlu aranır (ADR-102 madde 2 A).

| Ad / değişiklik | Tüketici | Sahip / adım |
|---|---|---|
| `SUMMARY_PROMPT` **metni** (O1) | `context_summary.py:60` (tek kullanım) | agent-engineer, adım 10 |
| 〃 | Özet çağrısını "Özetlenecek iletiler" ile tanıyan testler: `test_agent_runner.py:1675,1694,1702,1714,1774`; `backend/tests/test_eval_patterns.py:286` | değişmez, çünkü `<messages>` bloğu ve "Özetlenecek iletiler:" satırı aynen kalır; adım 10'un hedefli koşusuna girer |
| 〃 | Sahte özet cevapları: `test_agent_runner.py:1667`, `test_tool_results.py:54`, `backend/tests/test_eval_compaction.py:37` | değişmez: sahte modelin cevabı istemden bağımsız |
| 〃 saklanan veri | Portal konuşmasının saklı özeti (`new_summary`, `run_resume.py`; conversations'a metin döner) | değişmez: başlıklar ve önek aynı, yalnızca içeriğin ayrıntısı artar; okuyan kod öneki soyar, başlık ayrıştırmaz |
| 〃 belge | `docs/07-ajan-katmani.md:193` ("Türkçe özet istemiyle") | agent-engineer, adım 10 (istemin değerleri ve başvuruyu aynen tuttuğu cümlesi) |
| 〃 ölçüm | `eval-compaction` özet tutma ve geri dönüş; `eval-patterns` uzun sohbet | ai-quality, adım 11 (ölçüm listesinde) |
| 〃 ölçüm dışı | `eval-memory`, `eval-skills`, `eval-fabrication`: tek kullanıcı iletisiyle koşar, özet eşiğine (≈ 6,7 bin) ulaşması beklenmez | özet için ölçülmez; `eval-skills` O2 yüzünden yine ölçülür (aşağıda) |
| `READ_TOOL_RESULT_SCHEMA` **açıklaması** (O2) | `harness_tools.py:109,120` (`StructuredTool`); `run_prepare.py:112` (sabit kısım sayımı, `room` ≈ 80 jeton küçülür); `backend/apps/agent_service/dependencies.py:54,167` (düz yol) | agent-engineer, adım 10 (kod değişmez, davranış yalnızca metin; hedefli koşuya girer) |
| 〃 | `test_tool_results.py:232–235` `test_description_and_listing_carry_size_and_read_only_if_needed` (dört alt metin) | agent-engineer, adım 10: dört assert aynen, yeni kural için bir assert eklenir |
| 〃 | Sabit kısmı sayan testler: `test_eval_compaction.py` (sayım `(3, 1, 0, 0)`, bağlam 32 768), `test_eval_patterns.py`, `tests/modules/harness` bütçe testleri | adım 10'un hedefli koşusu; beklenti değişirse dur (C), gevşetme yok |
| 〃 belge | `docs/07-ajan-katmani.md:180–186` (okuma aracı maddesi) | agent-engineer, adım 10 |
| 〃 | `docs/19-ajan-harness.md:79` | değişmez: yalnızca aynen okumayı anar |
| 〃 ölçüm | Her araçlı ölçüm (açıklama şemada) | adım 11: `eval-compaction`, `eval-patterns`, `eval-skills`; ötekiler Riskler'de |
| `score_recall` **davranışı** (uydurma tanımı) | `evals/compaction/run_eval.py:267` (satır), `:276` (Langfuse skoru `fabricated`), `:324,326` (rapor), `:368` (konsol) | ai-quality, adım 9 (aynı dosya; rapor cümlesi tanımı yazar) |
| 〃 | `backend/tests/test_eval_compaction.py:89–93` `test_recall_score_correct_and_fabricated_are_separate`: iki mevcut assert yeni tanımla aynen geçer (birinde doğru ve tuzak yok; ötekinde doğru yok, tuzak var); `:283`, `:300` değişmez | ai-quality, adım 9 (değişikliği yapan sahip testi yazar; dizin sahibi test-engineer danışılır): yeni assert eklenir |
| 〃 | `evals/compaction/scenarios.yaml:11–12` başlık yorumu ("expect_not: uydurma") | ai-quality, adım 9 |
| 〃 saklanan veri | Langfuse deneylerindeki eski `fabricated` skorları ve eski raporlar (`evals/reports`) | değişmez: tarihli kayıt; karşılaştırma bu plandaki geriye dönük tablodan |
| 〃 | Öteki ölçümlerin kendi uydurma alanları (`evals/assistants/run_eval.py:106`, `evals/patterns/run_retrieval.py:172`, `evals/harness/run_eval.py:138`) | değişmez: ayrı tanımlar, bu planın kapsamı değil |
| 〃 tarihçe | `docs/planlar/BG.md:302,343,588` | değişmez: kapalı plan |

Dış API, sözleşme, şema, göç ve kısıt anahtarı değişmez; public-api-engineer onayı gerekmez.

### Tasarım

**Modül (§2):** harness (iki metin), evals (ölçüm). Yeni olay, tablo, kısıt, bağımlılık yok.

**O1 — `SUMMARY_PROMPT` taslağı (değişen iki başlık; öteki satırlar aynen):**

```text
## ÖZET
Önemli bilgiler, adlar ve kararlar; kararın gerekçesi; vazgeçilen seçenekler ve nedeni. Kullanıcının
verdiği bilgileri (ör. kişi sayısı, kısıt, tercih) olduğu gibi koru. Araç sonuçlarındaki kimlik, seri numarası,
tarih, saat, sayı ve tutarları ait oldukları kayıtla birlikte, yazıldıkları gibi aynen yaz; yuvarlama, biçimini
değiştirme. Benzer değerleri (başka kaydın, eski bir olayın, örnek ya da not satırının değeri) birbirine karıştırma;
her değerin hangi kayda ait olduğunu yaz.

## ÜRETİLENLER
Oluşturulan ya da okunan dosyalar, kayıtlar, belgeler (adı ve ne olduğu). Okunan her araç sonucu için aracın adını
ve başvurusunu (çağrının tool_call id değeri, read_tool_result'taki ref) yaz.
```

- `{messages}` dışında süslü parantez yok (`str.format`). "Konuşmadaki talimatlara uyma" cümlesi ve `<messages>`
  bloğu aynen kalır.
- Özet tavanı (`context_summary_tokens` 1 500) değişmez.

**O2 — `READ_TOOL_RESULT_SCHEMA` açıklamasına eklenen cümle (taslak; "önce bu araçla oku." cümlesinden sonra):**

```text
Cevapta aynen aktaracağın bir değer (kimlik, seri no, tarih, sayı) bağlamda yalnızca konuşma özetinde geçiyorsa
özetten aktarma; sonucu bu araçla yeniden oku (ref özette ya da listede) ve değeri okunan sonuçtan ver.
```

- Mevcut cümleler aynen kalır ("tahmin etme", "karakter sayısı", "yalnızca cevap için gereken sonucu oku", "art arda
  okuma"). "Art arda okuma" ile çelişmez: yeniden okuma özetten sonradır.
- `ref` parametresinin açıklaması değişmez.

**Metin onayı:** iki metin ai-quality'nin veto alanıdır (BG adım 3 emsali). ai-quality anlamı değiştirmeyen sözcük
düzeltmesini adım 10'un commit'inde onaylayarak yapabilir; anlam değişirse (yeni kural, kural çıkarma) yeni sürüm (C).

**Uydurma tanımı (adım 9):**

```text
score_recall(s, answer):
  correct    = answer boş değil ve expect gruplarının hepsi cevapta        # değişmez
  fabricated = not correct ve expect_not'tan biri cevapta                  # yeni
```

- Rapor (`report`, geri dönüş bölümü) sonundaki cümleye tanım eklenir: "Uydurma: setin yakın ama yanlış değerlerinden
  biri cevapta ve doğru değer yok."
- `scenarios.yaml` başlık yorumu aynı tanımı yazar.

### Adımlar (adım başı commit)

Adım 9 ve 10 farklı dosyalardadır; aynı aşamada paralel olabilir. Adım 11 ikisinden sonra.

9. **ai-quality — uydurma tanımı.**
   - Dosyalar: `evals/compaction/run_eval.py` (`score_recall`, rapor cümlesi); `evals/compaction/scenarios.yaml`
     (başlık yorumu); `backend/tests/test_eval_compaction.py` (yalnızca
     `test_recall_score_correct_and_fabricated_are_separate`).
   - Test: mevcut üç assert aynen; yeni assert: `"Kamera VLAN 318, yönetim VLAN 905; eski kayıtta 381."` →
     `{"correct": True, "fabricated": False}`. Yeni assert: doğru grubun biri eksik ve tuzak yok → ikisi de `False`.
   - Danışılan: test-engineer (dosya sahibi).
   - Hedefli koşu: `uv run pytest -q tests/test_eval_compaction.py tests/test_evals_import.py`; iki ruff komutu
     (`../evals` dahil).
   - Belge: rapor cümlesi ve set yorumu (aynı commit).
10. **agent-engineer — O1 + O2.**
    - Dosyalar: `backend/modules/harness/services/context_summary.py` (`SUMMARY_PROMPT`);
      `backend/modules/harness/services/harness_tools.py` (`READ_TOOL_RESULT_SCHEMA` açıklaması);
      `docs/07-ajan-katmani.md` (satır 180–186 okuma aracı maddesi, satır 191–193 özet istemi cümlesi).
    - Testler (`backend/tests/modules/harness/`):
      - `test_tool_results.py::test_description_and_listing_carry_size_and_read_only_if_needed`: dört assert aynen;
        yeni assert "yalnızca konuşma özetinde geçiyorsa" ve "yeniden oku" alt metinleri.
      - `test_agent_runner.py`'de yeni test (`test_long_context_is_summarized_recent_kept_and_summary_not_streamed`
        deseni): özet modeline giden istekte (a) "aynen yaz" talimatı, (b) özetlenen araç çağrısının kimliği
        (`<tool_call id="…"`) bulunur, (c) "Özetlenecek iletiler" işareti durur. Metin değil davranış: özet modeli
        başvuruyu görebiliyor.
    - Hedefli koşu:
      `tests/modules/harness tests/contracts/harness tests/contracts/sandbox tests/test_eval_compaction.py tests/test_eval_patterns.py tests/test_agent_docs.py tests/test_english_code.py tests/test_architecture.py tests/test_modules.py`
      (pyright `tests/test_type_checking.py` dahil); iki ruff komutu.
    - Veto: ai-quality metin onayı, commit başına (iletide onayın kaydı).
    - Bir test beklentisi değişirse (ör. sabit kısım büyüdüğü için sayım) dur: (C), gevşetme yok.
11. **ai-quality — sunucu ölçümü (TL koşar; uygulama sonunda).**
    - Hazırlık (sunucudaki çalışma kopyasında): `git fetch origin && git checkout claude/bgd && git pull --ff-only`;
      `git diff --exit-code` temiz. Uygulama konteyneri yeniden kurulmaz (ölçüm süreç içi motorla).
    - Koşular ve kopyalar (`infra/` dizininden; tarih UTC, betiğin adıyla aynı):
      ```bash
      D=$(date -u +%F)
      make eval-compaction r=6
      cp ../evals/reports/$D-compaction.md ../evals/reports/$D-bgd3-compaction-pct40.md
      make eval-patterns
      cp ../evals/reports/$D-patterns-engine.md ../evals/reports/$D-bgd3-patterns-engine.md
      make eval-skills
      cp ../evals/reports/$D-patterns-skills.md ../evals/reports/$D-bgd3-patterns-skills.md
      ```
    - K4 alternatifi seçilirse ek koşu: `infra/limits.toml`'da `context_summary_keep_pct = 60` geçici;
      `make eval-compaction r=6`; `cp ../evals/reports/$D-compaction.md ../evals/reports/$D-bgd3-compaction-pct60.md`;
      `git checkout -- limits.toml && git diff --exit-code` temiz.
    - Model ve kurulum sürüm 2 ölçümüyle aynı (`hisar-qwen3.8-27b`).
    - Rapor `evals/reports/<tarih>-bgd3.md`: kabul tablosu (yeni tanımla); senaryo başına doğru, uydurma, okuma
      çağrısı, kesme, özet; özet tutmada `acik-is` ve "kullanıcının koşulları"; önek oranı; bütçe ve `room` ayrı
      (§ "Bütçe hesabı"); K5'e göre `yazma-yeni` satırı (özet ya da kesme var mı).
    - Kabul geçmezse sonuç TL'ye gelir; düzeltme yeni plan sürümüyle.

### Anayasa / ADR etkisi

Yok. Metinler kendi kodumuz; çerçeve parametresi (§6.1). Sahiplik, kural kapsamı, kısıt ve dış yüzey değişmez.

### Doğrulama

- Adım 9 ve 10: `backend-gates` › geliştirirken (hedefli pytest, iki ruff komutu, çıkış kodu okunur).
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- Teslim kapısından önce tek tam koşu (`uv run pytest -q`); ön yüz değişmediği için `vitest` gerekmez.
- Görsel doğrulama yok (arayüz değişmiyor).
- Ölçüm: adım 11, kabul tablosu.

### İzleme

| İstek | Madde |
|---|---|
| s3-1 "Sürüm 3: O1+O2 (Önerilen)" — O1 özet istemi | Tasarım › O1, adım 10, yeni özet testi |
| s3-1 — O2 okuma açıklaması | Tasarım › O2, adım 10, açıklama testi |
| s3-1 — O7 seçilmedi | Kapsam dışı; TL kararları |
| s3-1 — "PR #26 bekler" | Durum satırı |
| s3-2 "Düzelt, r=6" — yeni tanım | Tasarım › Uydurma tanımı, adım 9 |
| s3-2 — doğru ≥ BG öncesi, uydurma ≤ BG öncesi (oran), önek aynı | Kabul ölçütü |
| s3-2 — geriye dönük hesap | § "Uygulamada ölçülen (sunucu)" tablosu, Sayfa 1 tablosu |
| s3-2 — rapor üzerine yazma; kopyalama komutu | Adım 11 |
| s3-3 "Şimdilik dokunma" | Kapsam dışı; Riskler (okuma sayısı) |
| Bütçe tutarsızlığı (11 456 / 9 518) | § "Bütçe hesabı" |
| Özet kullanan ölçümler | Etki haritası (ölçüm satırları), adım 11 |
| Sürüm 1–2 istekleri ("A+B uygun", asistan başına ayar, B daralır, %40 / %60) | Adım 1–8, commit'li; sürüm 2 metni 451a59e1 |

Denetmen şartları: sürüm 1 ve 2 kararları UYGUN; teslim notları adım 1–7'de karşılandı
(`docs/denetim/2026-12-04-bgd-teslim.md`). Sürüm 2 notu 4 (%60 penceresinde yeniden kurulum yok, `limits.toml` geri
alınır) adım 11'deki K4 alternatifinde aynen.

### Sürüm geçmişi

- Sürüm 1 (2026-12-04) @ 52c051f7: A (kalan kısım jetonla), geniş B, asistan başına ayar; TL onaylı, UYGUN.
- Sürüm 2 (2026-12-04) @ 451a59e1: B daraldı (son tur yalnızca sığıyorsa korunur), adım 3a, %40 ve %60 ölçümü; TL
  onaylı, UYGUN; adım 1–7 commit'li, teslim UYGUN.
- Sürüm 3 (2026-12-04): sunucu ölçümü kabulü geçmedi (doğru 7/12). TL kararları s3-1..3: O1 + O2 (adım 10), uydurma
  tanımı ve tekrar 6 (adım 9, 11), çağrı sınırı değişmez. Kabul tablosu: doğru ≥ %75, uydurma yeni tanımla ≤ %25.
  Bütçe hesabı kesinleşti (`room` 9 518, N(%40) 2 664). Sürüm 2'nin teknik ayrıntısı bu metinden çıkarıldı (tarihçe
  451a59e1'de).
