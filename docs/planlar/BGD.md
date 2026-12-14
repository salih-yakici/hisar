# BGD — BG gerilemesinin düzeltmesi: özetten sonra kalan kısım jetonla; özet değerleri aynen tutar, gerekirse yeniden okunur

**Durum: sürüm 6 (2026-12-04): sürüm 5 @ 7484a2bd (TL onaylı, tasarım-5 UYGUN) + tek madde (§ "Sürüm 6"); TL
onayı 2026-12-04 — "Onaylıyorum, push dahil (Önerilen)"; tasarım kapısı bekleniyor.** Dal `claude/bgd`, PR #26. Sürüm 5 kodu 47512422; hat sonu inceleme
`docs/denetim/2026-12-04-bgd-inceleme-hat-3.md` (YÜKSEK: okuma sonucu istisnası (A) değil, plan sürümü ister).

## Sürüm 6 — okuma sonucu temizlenmez (tek madde)

- **Değişen:** sürüm 5 madde 1'e istisna: `read_tool_result` sonuçları durum temizlemesine girmez (son tur ve önceki
  koşu gibi). Bütçe kesmesi (istek düzeyi) onları yine keser; bağlam taşmaz.
- **Neden:** modelsiz benzetimde (gerçek motor) model ayrıntıyı ortada yeniden okuyunca okuma sonucu sonraki iki
  dolgu turundan sonra yeniden temizleniyordu: `notice` 0/4. İstisnayla `notice`, `listing`, `early` 4/4, koşu içi
  özet 0. Anthropic context editing'in `exclude_tools` deseni; okuma → temizleme döngüsü yok.
- **Etki:** okuma sonuçları durumda kalır; temizleme hedefe inemezse özet (sürüm 5 madde 3) yine çalışır.
- **Savunma (davranışsız bugünkü yollarda):** `ToolResultStore` temizlenmiş iletiyi kopyalamaz (yer tutucu "kopya"
  olmasın; kopyası sıfırlanıp `this_run` aynı kalan bir girdi bugün yok).
- **Testler:** okuma sonucu kalır (var); hat-3 inceleme bulguları: yeniden temizleme / bütçe kesmesi korumasını
  ölçen büyük çıktı ve `count == 0`; gerçek koşuda kimlik ve `artifact` checkpoint'ten; tarayıcı iletisi temizlenince
  `BROWSER_REF`; eşik sınırı `<` (özetle aynı: toplam eşiğe eşitse önce temizleme).
- Kabul, ölçüm, sahiplik: sürüm 5 ile aynı. Yönetici kararı kaydı (`2026-12-04-yonetici-karar-BGD-okuma-sonucu.md`)
  bu maddeyle plana bağlanır.

## Sürüm 5 — best practice'e hizalama (tek sayfa)

**Sürüm 4 ölçümü (sunucu 2026-12-04, r=6, `%40`):** doğru 12/24 (%50), özet tutma 51/72 (%71; sürüm 2'de 36/36),
önek (kesme/özetli) %35,8, kesme ort. 0,5, okuma ort. 3,3; `eval-patterns` engine 28/28, `eval-skills` 27/27 ve 12/12.
O1 özet tutmayı bozdu (iki koşuda olguların çoğu kayboldu, en büyük özet ≈1394/1500), O2 yeniden okutmadı.

**Kök neden (kodla doğrulandı):** özet (`SummarizationMiddleware`, `before_model`) ham **durumu** sayar ve eşikte
(%70) durumu kalıcı yeniden yazar; kayıpsız kesme (`BudgetEdit`, `ContextEditingMiddleware`) yalnızca **isteği**
küçültür. Durum hep ham kaldığı için özet her zaman önce tetiklenir, kayıpsız kesme neredeyse hiç devreye girmez
(sunucuda kesme ≈0). Okunan değer özetle silinir. BG öncesi (9/12, 36/36) son 8 iletiyi aynen tuttuğu için bu daha az
görünüyordu.

**Best practice:** önce kayıpsız boşaltma / araç sonucu temizleme (eski `tool_result` yer tutucuyla, çağrı ve konuşma
kalır, son sonuçlar korunur, tamamı geri okunabilir), özet ancak bundan sonra hâlâ sınıra yakınsa
(Anthropic "Effective context engineering" ve context editing; LangChain Deep Agents context management).

**Tasarım (sürüm 5):**
1. **Durum düzeyinde kayıpsız temizleme (yeni `ResultClearing` ara katmanı, `token_budget.py`).** `ToolResultStore`'dan
   sonra, özetten önce `before_model`'da: durum (iletiler) özet eşiğini aşınca **bu koşunun** son turdan (son
   `AIMessage`'tan sonraki araç iletileri) önceki araç iletileri, en eskiden, kalan kısım hedefine
   (`summary_keep_tokens`, asistanın / kurumun `keep_pct`'si) inene kadar durumda başvurulu yer tutucuya çevrilir
   (aynı ileti kimliğiyle; LangGraph `add_messages` kimlikle değiştirir). Yer tutucu `BudgetEdit`'inkiyle aynıdır
   (`compacted`; tarayıcı `PAGE_CLEARED`; okuma sonucu özgün başvuruyu gösterir) ve iletide çerçevenin işareti
   (`response_metadata.context_editing.cleared`) bulunur; `BudgetEdit` bu iletileri yeniden kesmez. Özgün metin
   kopya deposunda (`ToolResultStore`, aynı adımda önce yazar). Son tur ve önceki koşuların iletileri temizlenmez.
   Özet katmanı yoksa (eşik 0) temizleme de yok.
2. **Okuma önceliği:** `read_result`, temizlenmiş iletide kopyayı verir; listede temizlenmiş ileti "bağlamdan çıktı"
   görünür. Kopyası olmayan temizlenmiş ileti (önceki koşu) açık hata (`UNKNOWN_REF`).
3. **Özet aynen kalır** (eşik %70, kalan kısım `keep_pct`): temizlemeden sonra durum küçüldüğü için koşu içinde ancak
   araç dışı içerik büyükse tetiklenir. Portal konuşması (araç iletisi yok) değişmez.
4. **O1 ve O2 geri alınır** (`SUMMARY_PROMPT` ve `READ_TOOL_RESULT_SCHEMA` sürüm 2 metnine); O1/O2 metin
   testleri ve docs/07 cümleleri kalkar. Sonraki tur davranış testleri (açık hata) kalır, açıklama assert'i çıkar.
5. Bağlam (`run_graph`, `agent_service/dependencies.py` ölçüm ajanı): `ResultClearing(eşik, kalan kısım)`
   `ToolResultStore`'dan hemen sonra; ölçüm ajanında özet yok → temizleme yok (bugünkü gibi).
6. Adım 9'daki ölçüt değişiklikleri kalır.

**Çerçeve:** LangChain'in `ClearToolUsesEdit`'i yalnızca isteği düzenler (durumu değil), özetin tetiğini etkilemez;
bu yüzden durum düzeyinde kendi ara katmanımız (çerçevenin `AgentMiddleware.before_model` sözleşmesi ve
`add_messages`'ın kimlikle değiştirme kuralı). Yama yok, yeni bağımlılık yok, kısıt anahtarı yok.

**Benzetim (modelsiz, `scratchpad/bg-teshis/bgd_v5_sim.py`, özetin tetiğini temizleme sonrası boyla sayan
yaklaşık):** ortada okuyan politika 0/4 → 4/4, koşu içi özet 0, okuma 2 → 1; paralel (5 sonucu birden okuyan) 0/4
kalır (sınır 6, kapsam dışı).

**Etki haritası:** `ToolResultStore` / `read_result` / `_listing` (`tool_results.py`); `compact_tool_results`
temizlenmiş işareti (aynı helper); `run_graph.py:96–98`; `agent_service/dependencies.py:171` (ölçüm ajanı, özetsiz →
değişmez, yalnızca imza); testler `test_tool_results.py`, `test_context_budget.py`, `test_agent_runner.py`
(O1 testi kalkar), `test_eval_compaction.py` beklentileri (temizleme durumu değiştirdiği için kesme sayımı değişebilir:
**ölçülür, gevşetilmez; amaç korunur**); docs/07 (bağlam yönetimi sırası).

**Testler:** temizleme eşik altı dokunmaz; eşik üstü en eskiden hedefe kadar, son tur ve önceki koşu korunur;
durumda kimlikle değişir (gerçek koşu, `InMemorySaver`); temizlenen `ref` okununca özgün metin; liste "bağlamdan
çıktı"; özet koşu içinde tetiklenmez (eşik aşımı yalnızca araç çıktısındansa); `BudgetEdit` temizlenmişi kesmez.

**Kabul ve ölçüm:** sürüm 4 ile aynı (doğru ≥ %75, özet tutma 72/72, önek > %43,2, `eval-patterns` engine 28/28,
`eval-skills` düşmez), r=6, yalnızca %40, adım 11 komutları (`EVAL_LANGFUSE=0` ile). Taban BG öncesi: geçmezse BG'nin
özet kısmı BG öncesine döndürülür (TL'ye sonuç).

**Sahiplik:** kodu TL kararıyla ana oturum (yönetici) yazar; denetmen, reviewer, tam koşu ve teslim kapısı aynen.

## Sayfa 1 — TL için

**TL'nin sözü (2026-12-04, sürüm 4 kararı, aynen):** "O2 koşullu + test (Önerilen)" — "O2: \"Sonuç okunabilir
listede varsa yeniden oku, yoksa özetteki değeri ver.\" O1: ref'in yalnızca o koşuda geçerli olduğunu yazar. Sonraki
turda önceki ref'le okuma için birim testi eklenir. Plan sürüm 4 olur, denetmen 2. tur."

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
  ister; başvurunun yalnızca o koşuda (o kullanıcı iletisine verilen cevap sırasında) okunabildiğini de yazdırır.
  Çerçevenin kendi parametresi; metin bizim.
- **O2 — gerekirse yeniden okur, okuyamazsa özetteki değeri verir.** Okuma aracının açıklaması: cevapta aynen
  verilecek değer yalnızca özette kalmışsa, sonuç okunabilir listede varsa yeniden okuyup değeri okunan sonuçtan
  versin; listede yoksa (önceki bir turun sonucu) özetteki değeri versin.
- **Sonraki tur.** Okunabilir sonuçlar yalnızca o koşunundur; sohbetin sonraki turunda önceki turun değerleri yalnızca
  özettedir. O2'nin ikinci yarısı bu durum içindir; bir birim testi önceki turun başvurusuyla okumanın bugünkü açık
  hatayı verdiğini ve açıklamanın geri dönüşü taşıdığını doğrular.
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

| Ölçü | Hedef (sürüm 4) | Sürüm 2'deki hedef |
|---|---|---|
| `eval-compaction` geri dönüş: doğru | ≥ %75 (BG öncesi 9/12); tekrar 6'da ≥ 18/24 | ≥ %80 |
| Uydurma (yeni tanım: tuzak değer var ve doğru değer yok) | bilgi amaçlı, doğru hedefinden türer (doğru ≥ 18/24 ise ≤ 6/24 kendiliğinden); "yanlış, tuzaksız" sayısı yanında ayrıca | ≤ 5/12 (eski tanım) |
| Özet tutma | bütün olgular (tekrar 6'da 72/72); "kullanıcının koşulları" en çok 1 kayıp; `acik-is` ayrıca | 36/36, en çok 1 kayıp |
| Önek oranı (kesme ya da özet olan istekte) | > %43,2 (değişmedi) | > %43,2 |
| `eval-patterns` (engine yolu, `path=engine`) | K5'teki tabandan düşük değil (kısa senaryolar, tekrar 2); uzun sohbet ayrıca raporlanır | önceki rapordan düşük değil |
| `eval-skills` | düşmez (27/27 ve 12/12) | düşmez |

Doğru hedefi %80'den %75'e iniyor: TL kararı 2 ("Doğru hedefi ≥ BG öncesi (9/12) olur"). Geri dönüşte bağımsız tek
ölçüt doğru oranıdır. Yeni tanımla uydurma sayılan her koşu zaten doğru olmayan koşudur; doğru ≥ 18/24 tutarsa uydurma
≤ 6/24 kendiliğinden tutar. Bu yüzden uydurma sütunu ayrı bir hedef değil, bilgi amaçlıdır: doğru olmayan koşunun
tuzak değerden mi geldiğini gösterir. Yanında "yanlış, tuzaksız" sayısı (doğru değil, tuzak değer de yok: değer eksik,
başka yanlış değer ya da cevap yok) ayrıca verilir. Öteki hedefler gevşemez; tekrar 6'da "en çok 1 kayıp" iki kat
koşuya rağmen 1 kalır.

Birim testlerle ayrıca:
- özet modeline giden istekte değerleri aynen tutma talimatı, başvurunun yalnızca o koşuda geçerli olduğu talimatı ve
  özetlenen araç çağrısının başvurusu bulunur;
- okuma aracının açıklaması koşullu yeniden okuma kuralını ve geri dönüşü ("özetteki değeri ver") taşır, önceki
  kuralları da korur;
- sonraki turda önceki turun başvurusuyla okuma bugünkü açık hatayı verir (portal konuşması ve aynı thread);
- uydurma sayımı: doğru değerle birlikte tuzak değer geçen cevap uydurma sayılmaz.

**Adım → sahip (sürüm 3):**

| Adım | Ne | Sahip |
|---|---|---|
| 1–7 | Sürüm 1–2 işi (kurum ayarı, asistan alanı, A, B, ön yüz, eski ayarın kaldırılması) | commit'li, değişmez |
| 8 | Sürüm 2 sunucu ölçümü | yapıldı (sonuç yukarıda) |
| 9 | Uydurma tanımı, testi, set ve rapor açıklaması; raporda "yanlış, tuzaksız" ve özet uzunluğu (jeton) sütunları | ai-quality |
| 10 | O1 (özet istemi) + O2 (okuma aracı açıklaması, koşullu), sonraki tur testleri, docs/07; metin onayı ve veto ai-quality | agent-engineer |
| 11 | Sunucu ölçümü (tekrar 6; `eval-patterns` engine yolu), rapor (veto); sonra sunucu `main`'e döner | ai-quality (TL koşar) |

**Riskler:**
- **Özet uzar.** Değerleri ve başvuruları aynen yazmak özeti uzatır; özet tavanı (1 500 jeton) değişmiyor. Tavana
  dayanırsa başka başlıklar kısalabilir; özet tutma ölçümü ve rapordaki yeni özet uzunluğu (jeton) sütunu bunu
  gösterir.
- **Sonraki turda önceki değer.** Portal konuşmasında saklı özet ve aynı thread'deki özet sonraki tura taşınır; önceki
  turun sonuçları artık okunamaz. Model özetteki eski başvuruyla okumayı denerse açık hata alır ("bu başvuruyla
  saklanan bir araç sonucu yok"), portalda başarısız bir okuma adımı görünür ve bu çağrı araç başına sınıra (6)
  sayılır; sonra O2'nin ikinci yarısıyla özetteki değeri verir. O1 başvurunun yalnızca o koşuda geçerli olduğunu
  yazdırdığı için bu denemenin seyrek olması beklenir. Ölçüm setinde bu yol yoktur (geri dönüş tek koşu); birim testi
  açık hatayı ve açıklamadaki geri dönüşü doğrular, modelin seçimini ölçmez.
- **Model yeniden okumayı yine atlayabilir.** O2 bir yönlendirmedir; model uymazsa değer özetten gelir. O1 bu durumda
  değerin özette doğru kalmasını sağlar; ikisi birbirini tamamlar.
- **Okuma sayısı artabilir.** Yeniden okuma araç başına çağrı sınırına (6) sayılır (TL kararı 3: dokunulmaz). Sınıra
  dayanırsa ölçümde "okuma çağrısı" sütunu gösterir.
- **Açıklama her araçlı koşuya girer.** Okuma aracının açıklaması yaklaşık 110 jeton uzar; sabit kısım büyür, bağlamın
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
| s4 | Sonraki turda önceki başvuru (denetim bulgu 1) | O2 koşullu ("listede varsa yeniden oku, yoksa özetteki değeri ver"); O1 başvurunun yalnızca o koşuda geçerli olduğunu yazdırır; sonraki tur için birim testi (TL 2026-12-04: "O2 koşullu + test (Önerilen)") | yalnızca O1'de başvuruyu kaldırmak; bilinçli kabul (yalnızca Riskler + TL kararı); sonraki tur ölçüm senaryosu |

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
  sürüm 3'te değerler kesinleşti. O2 açıklaması sabit kısmı ≈ 110 jeton büyütür (`TOKEN_COUNTER` ile ölçüldü:
  sürüm 4 taslağı 332 karakter, 110 jeton; sürüm 3 taslağı 216 karakter, 78 jetondu); `room` ≈ 9 408, eşik ≈ 6 585,
  N(%40) ≈ 2 634.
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
  `make eval-patterns` → `<UTC tarih>-patterns-<path>.md` (`evals/patterns/run_eval.py:401`); `--path` varsayılanı
  `base` (çerçeve + sistem talimatı, gerçek motor değil; `run_eval.py:343`) ve `infra/Makefile:200–201` `path=`
  verilmezse bayrağı geçmez. K5 tabanı (KY 28/28) engine yolunun ölçümüdür (`docs/planlar/KY.md:7`,
  `make eval-patterns r=2 long=0`, `path=engine`); bu planın komutu `make eval-patterns path=engine` (tekrar
  varsayılanı 2, `run_eval.py:338`; uzun sohbet raporlanacağı için `long=0` verilmez) →
  `<UTC tarih>-patterns-engine.md`. `make eval-skills` → `<UTC tarih>-patterns-skills.md` (`run_skills.py:127`). Üç
  betik de raporun yolunu son satır olarak basar (`print(out)`: `evals/compaction/run_eval.py:383`,
  `evals/patterns/run_eval.py:404`, `evals/patterns/run_skills.py:129`); tarih koşu sonundaki UTC günüdür. Ölçüm
  süreç içi motorla koşar (`evals/engine_bench.py`), kısıtları depodaki `infra/limits.toml`'dan okur
  (`evals/patterns/run_eval.py:46`); uygulama konteyneri gerekmez.
- **Özeti kullanan ölçümler:** `eval-compaction` (özet tutma ve geri dönüş), `eval-patterns` uzun sohbet
  (`run_eval.py:314–327`, gerçek motor, konuşma özeti). `eval-memory` (`run_memory_turn`), `eval-skills`
  (`run_skill_turn`), `eval-fabrication` tek kullanıcı iletisiyle koşar (`engine_bench.py:216–235, 283–310`);
  okuma aracı şemaları her araçlı koşuda vardır (`run_prepare.py:112`).
- **Okunabilir sonuçlar koşuya bağlı (sürüm 4, denetim bulgu 1):** `backend/modules/harness/services/tool_results.py`
  - kopya deposu her yeni girdiyle sıfırlanır: `ToolResultStore.abefore_agent` → `{RESULTS_KEY: Overwrite({})}`
    (:89–91); liste ve kopya yalnızca bu koşunun iletilerinden (`this_run`, :68–75);
  - `read_result` (:107–126): `ref` ne durumdaki iletilerde ne kopyada varsa `UNKNOWN_REF` ("Araç başarısız: bu
    başvuruyla saklanan bir araç sonucu yok (…). Okunabilir sonuçları görmek için ref vermeden çağır.", :34–35),
    `found=False`; `ref` yoksa ve satır yoksa `NOTHING_SAVED` ("Bu koşuda okunabilir araç sonucu yok.", :36);
  - portal konuşmasında saklı özet sonraki koşuya başta gider (`context_summary.py::with_summary`, :107–112,
    `PREVIOUS_SUMMARY_ID`); konuşma geçmişinde araç iletisi yok. Aynı thread'de (durumlu kanal) özet eski iletileri
    durumdan siler, kopya yeni girdiyle sıfırlanır. Sonuç: sonraki turda önceki turun değeri yalnızca özettedir.
  - Mevcut testler: `backend/tests/modules/harness/test_tool_results.py::test_unknown_and_browser_refs_get_explicit_errors`
    (bilinmeyen başvuru, tek koşu), `::test_new_run_in_thread_starts_with_an_empty_copy` (ikinci koşuda kopya boş;
    özet yok, ileti thread'de durduğu için okuma yine bulur). Özet + sonraki tur birleşimini test eden yok.
- **Özet uzunluğu ölçülmüyor:** `evals/compaction/run_eval.py::Capture` (:101–109) yalnızca istek gövdelerini tutar;
  özet modelinin cevabı (ve `usage`) yakalanmaz; rapor özet sayısını verir, uzunluğunu vermez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Özette araç sonucu değerlerinin aynen kalması | çerçevenin `summary_prompt` parametresi; ileti sabitleme (`SummarizationMiddleware`'de parametre yok, `summarization.py:262–271`); `_create_summary` / `_format_summary_prompt` ezen alt sınıf; özeti kapatıp yalnızca kesme | **`summary_prompt`, kendi metnimiz (O1).** Çerçevenin sözleşmesi; yeni kod yok. Alt sınıf özel metodu ezer: yama (§1.1), reddedildi. Özeti kapatmak AM2'yi geri alır, kapsam dışı. |
| Değer yalnızca özetteyse yeniden okumaya yönlendirme | okuma aracı açıklaması (`READ_TOOL_RESULT_SCHEMA`, `StructuredTool` description); harness sistem istemi; okuma çağrı sınırını yükseltmek | **Açıklama (O2).** Kural aracın kendi kullanım koşuludur, açıklama zaten aynı türden kuralları taşıyor. Sistem istemi her koşuya, araçsız koşulara da girer. Çağrı sınırı TL kararı 3 ile değişmez. |
| Uydurmanın doğru sayılması | `score_recall` (kendi ölçüm kodumuz); Langfuse değerlendiricisi; yargıç model | **`score_recall`'da tek koşul.** Ölçüm belirlenimci kalır; yargıç model ölçüme gürültü ekler. Langfuse yalnızca skoru taşır, değişmez. |
| Aynı gün koşuların ayrı raporu | betikte çıktı adı parametresi; TL'nin kopyalaması (sabit tarihle ya da betiğin bastığı yoldan) | **Kopyalama, betiğin son satırda bastığı yoldan (adım 11).** Betik değişikliği gerekmez; koşu UTC gece yarısını geçse de doğru dosya kopyalanır (sabit `D` bunu kaçırır, denetim önerisi). |
| Sonraki turda önceki başvuru (denetim bulgu 1) | O2'yi koşullu yazmak; O1'den başvuruyu kaldırmak; başvuruları koşular arasında saklamak (kopya deposunu thread / konuşma boyunca tutmak) | **O2 koşullu + O1 "yalnızca o koşuda" (TL s4).** Metin değişikliği; kopya deposunun koşuya bağlı tasarımı (BG Ş4, K2) değişmez. Başvuruları koşular arasında saklamak saklanan veriyi ve depolamayı büyütür, TL'ye sorulmadı, kapsam dışı. |
| Özet uzunluğunun ölçümü (denetim önerisi) | özet modeli cevabının `usage`'ı (çağrı akışlı, `backend/modules/harness/adapters/litellm.py:41` `stream: True`; istek kancası cevabı görmez); çerçeve önekine göre istek gövdesinde arama (önek `langchain` içinde dışa açık değil, `summarization.py:767`); `engine_bench.run_chat`'in zaten tuttuğu saklı özet metni | **`run_chat`'in saklı özet metninin uzunluğu (adım 9).** Metin bellekte zaten var (`evals/engine_bench.py:192–208`); yalnızca en büyük uzunluk (karakter) döner, jeton karşılığı mevcut `CHARS_PER_TOKEN` (`evals/patterns/run_eval.py:53`, ürünün `TOKEN_CHARS` 3'ü) ile. İçerik rapora ve loga girmez. Geri dönüş grubundaki koşu içi özet ölçülmez (yukarıdaki iki yol yeni yakalama kodu ister; küçük ek değil). |

Yeni bağımlılık yok. Yama değildir, çünkü O1 çerçevenin `summary_prompt` parametresini, O2 aracın kendi açıklamasını
kullanır; kod yolu, ara katman sırası ve kesme kuralı değişmez. Metrik değişikliği bir ölçüm tanımı düzeltmesidir;
yeni tanımla uydurma doğru olmayan koşuların alt kümesidir, hedefi doğru hedefinden türer ve bilgi amaçlıdır (Sayfa 1
› Kabul ölçütü). Bağımsız ölçüt doğru oranıdır (%80 → %75, TL kararı 2).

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
| 〃 saklanan veri | Portal konuşmasının saklı özeti (`new_summary`, `run_resume.py`; conversations'a metin döner) | biçim değişmez: başlıklar ve önek aynı, okuyan kod öneki soyar, başlık ayrıştırmaz. **İçerik değişir:** ÜRETİLENLER başvuruları ve "yalnızca o koşuda okunabilir" notunu taşır; saklı özet sonraki koşuya başta gider (`with_summary`), o koşuda bu başvurular okunamaz (`UNKNOWN_REF`; liste `NOTHING_SAVED`). Model için yol O2'nin ikinci yarısı (özetteki değeri ver); Riskler › "Sonraki turda önceki değer"; test adım 10 |
| 〃 saklanan veri (thread) | Durumlu kanalda checkpoint'teki özet iletisi (aynı thread'in sonraki koşusu) | aynı etki: özet eski araç iletilerini durumdan sildi, kopya deposu yeni girdiyle sıfırlanır (`abefore_agent`); okuma açık hata verir; agent-engineer, adım 10 (thread testi) |
| 〃 belge | `docs/07-ajan-katmani.md:193` ("Türkçe özet istemiyle") | agent-engineer, adım 10 (istemin değerleri ve başvuruyu aynen tuttuğu cümlesi) |
| 〃 ölçüm | `eval-compaction` özet tutma ve geri dönüş; `eval-patterns` uzun sohbet | ai-quality, adım 11 (ölçüm listesinde) |
| 〃 ölçüm dışı | `eval-memory`, `eval-skills`, `eval-fabrication`: tek kullanıcı iletisiyle koşar, özet eşiğine (≈ 6,7 bin) ulaşması beklenmez | özet için ölçülmez; `eval-skills` O2 yüzünden yine ölçülür (aşağıda) |
| `READ_TOOL_RESULT_SCHEMA` **açıklaması** (O2) | `harness_tools.py:109,120` (`StructuredTool`); `run_prepare.py:112` (sabit kısım sayımı, `room` ≈ 110 jeton küçülür); `backend/apps/agent_service/dependencies.py:54,167` (düz yol) | agent-engineer, adım 10 (kod değişmez, davranış yalnızca metin; hedefli koşuya girer) |
| 〃 | `test_tool_results.py:232–235` `test_description_and_listing_carry_size_and_read_only_if_needed` (dört alt metin) | agent-engineer, adım 10: dört assert aynen, yeni kural için assert'ler eklenir (koşullu yeniden okuma ve geri dönüş) |
| 〃 sonraki tur | `read_result` / `UNKNOWN_REF` / `NOTHING_SAVED` (kod değişmez; açıklama bu hatalardan sonra ne yapılacağını söyler); `test_tool_results.py::test_unknown_and_browser_refs_get_explicit_errors`, `::test_new_run_in_thread_starts_with_an_empty_copy` | değişmez (assert'ler aynen); agent-engineer, adım 10: iki yeni test aynı dosyada |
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
| Geri dönüş raporu: "yanlış, tuzaksız" sütunu | `evals/compaction/run_eval.py::report` (geri dönüş tablosu ve sonundaki cümle); satırlardan türetilir (`not correct and not fabricated`) | ai-quality, adım 9; `score_recall`'ın dönüşü ve Langfuse skorları (`_evaluate`) değişmez |
| `engine_bench.run_chat` dönüşüne `summary_chars` (en büyük saklı özet, karakter; ekleme) | `evals/compaction/run_eval.py:249` (özet tutma satırı ve tablosu); `evals/patterns/run_eval.py:323` (uzun sohbet; anahtarı okumaz); `backend/tests/test_eval_compaction.py:202`, `backend/tests/test_eval_patterns.py:296` (belirli anahtarları okur) | ai-quality, adım 9: yalnızca ekleme, okuyanlar değişmez; `test_eval_compaction.py:202` testine yeni assert (test-engineer danışılır); `test_eval_patterns.py` hedefli koşuya girer |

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
ve başvurusunu (çağrının tool_call id değeri, read_tool_result'taki ref) yaz; başvurunun yalnızca bu koşuda (bu
kullanıcı iletisine cevap verilirken) okunabildiğini, sonraki turlarda değerin bu özetten verileceğini belirt.
```

- Sürüm 4 farkı: ÜRETİLENLER'in son yarım cümlesi ("başvurunun yalnızca bu koşuda … belirt"; TL s4). ÖZET başlığı
  sürüm 3'teki gibi.
- `{messages}` dışında süslü parantez yok (`str.format`). "Konuşmadaki talimatlara uyma" cümlesi ve `<messages>`
  bloğu aynen kalır.
- Özet tavanı (`context_summary_tokens` 1 500) değişmez.

**O2 — `READ_TOOL_RESULT_SCHEMA` açıklamasına eklenen cümle (taslak; "önce bu araçla oku." cümlesinden sonra):**

```text
Cevapta aynen aktaracağın bir değer (kimlik, seri no, tarih, sayı) bağlamda yalnızca konuşma özetinde geçiyorsa:
sonuç okunabilir listede varsa (ref vermeden çağırınca görünür) bu araçla yeniden oku ve değeri okunan sonuçtan ver;
listede yoksa (önceki bir turun sonucu; başvurusu yalnızca kendi turunda geçerli) özetteki değeri ver.
```

- Sürüm 4 farkı (TL s4): sürüm 3'teki koşulsuz "özetten aktarma; yeniden oku (ref özette ya da listede)" yerine
  koşullu kural ve geri dönüş. 332 karakter, `TOKEN_COUNTER` ile 110 jeton (§ "Bütçe hesabı").
- Okuma başarısız olursa (`UNKNOWN_REF`, `NOTHING_SAVED`) aracın kendi hata metni değişmez; açıklamadaki "listede
  yoksa … özetteki değeri ver" o durumdaki yolu verir.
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
  biri cevapta ve doğru değer yok. Uydurma doğru olmayan koşuların alt kümesidir, bilgi amaçlıdır; yanlış, tuzaksız:
  doğru değer de tuzak değer de yok."
- Geri dönüş tablosuna "Yanlış, tuzaksız" sütunu ve sonundaki cümleye aynı sayı (geçerli koşularda); satırlardan
  türetilir (`not correct and not fabricated`), `score_recall`'ın dönüşü değişmez.
- `scenarios.yaml` başlık yorumu aynı tanımı yazar.

**Özet uzunluğu (adım 9, denetim önerisi):** `engine_bench.run_chat` dönüşüne `summary_chars` (turlarda saklanan
özet metinlerinin en büyüğünün uzunluğu, karakter; yalnızca sayı). Özet tutma tablosuna "Özet (en büyük, ≈ jeton)"
sütunu: `summary_chars / patterns.CHARS_PER_TOKEN`, ortalama ve en büyük; rapor cümlesi tavanı (1 500) yanında
anar. Bilgi amaçlı, kabul ölçütü değil. Geri dönüş grubundaki koşu içi özet bu sütunda yok (Hazır çözüm notu).

### Adımlar (adım başı commit)

Adım 9 ve 10 farklı dosyalardadır; aynı aşamada paralel olabilir. Adım 11 ikisinden sonra.

9. **ai-quality — uydurma tanımı.**
   - Dosyalar: `evals/compaction/run_eval.py` (`score_recall`, rapor cümlesi, "Yanlış, tuzaksız" sütunu, özet
     uzunluğu sütunu); `evals/engine_bench.py` (`run_chat` dönüşüne `summary_chars`); `evals/compaction/scenarios.yaml`
     (başlık yorumu); `backend/tests/test_eval_compaction.py` (yalnızca
     `test_recall_score_correct_and_fabricated_are_separate` ve `engine_bench.run_chat`'i koşan test, :202).
   - Test: mevcut üç assert aynen; yeni assert: `"Kamera VLAN 318, yönetim VLAN 905; eski kayıtta 381."` →
     `{"correct": True, "fabricated": False}`. Yeni assert: doğru grubun biri eksik ve tuzak yok → ikisi de `False`.
     `run_chat` testinde (:202) mevcut assert'ler aynen; yeni assert: `summary_chars` sahte özet metninin uzunluğuna
     eşit. Rapor için yeni assert (`report` çıktısı): "Yanlış, tuzaksız" sütunu ve özet uzunluğu sütunu var, içerik
     yok (`:281` `test_evaluator_scores_have_no_content` deseni).
   - Danışılan: test-engineer (dosya sahibi).
   - Hedefli koşu: `uv run pytest -q tests/test_eval_compaction.py tests/test_eval_patterns.py tests/test_evals_import.py`;
     iki ruff komutu (`../evals` dahil).
   - Belge: rapor cümlesi ve set yorumu (aynı commit).
10. **agent-engineer — O1 + O2.**
    - Dosyalar: `backend/modules/harness/services/context_summary.py` (`SUMMARY_PROMPT`);
      `backend/modules/harness/services/harness_tools.py` (`READ_TOOL_RESULT_SCHEMA` açıklaması);
      `docs/07-ajan-katmani.md` (satır 180–186 okuma aracı maddesi: koşullu yeniden okuma, sonraki turda önceki
      başvurunun okunamadığı ve özetteki değerin verildiği; satır 191–193 özet istemi cümlesi).
    - Testler (`backend/tests/modules/harness/`; sahip agent-engineer, modül testleri):
      - `test_tool_results.py::test_description_and_listing_carry_size_and_read_only_if_needed`: dört assert aynen;
        yeni assert'ler "yalnızca konuşma özetinde geçiyorsa", "okunabilir listede varsa", "yeniden oku" ve geri dönüş
        "özetteki değeri ver" alt metinleri.
      - `test_tool_results.py`'de yeni test (portal konuşması, saf fonksiyon;
        `test_unknown_and_browser_refs_get_explicit_errors` deseni), ör.
        `test_previous_turn_ref_fails_openly_and_description_falls_back_to_summary`: sonraki koşunun durumu =
        `summary_message(<"ref=c1" geçen özet>, PREVIOUS_SUMMARY_ID)` + yeni `HumanMessage`, `RESULTS_KEY` boş;
        `read_result(state, "c1")` → metin `UNKNOWN_REF.format(ref="c1")`, `found` `False`;
        `read_result(state, "")` → `(NOTHING_SAVED, True)`; aynı testte açıklama geri dönüşü taşır ("listede yoksa",
        "özetteki değeri ver").
      - `test_tool_results.py`'de yeni test (aynı thread, ajan düzeyi;
        `test_output_dropped_by_summary_is_read_back_from_the_copy` ve
        `test_new_run_in_thread_starts_with_an_empty_copy` desenleri, `InMemorySaver`): ilk koşuda özet `c1`'i
        durumdan siler; aynı thread'in ikinci koşusunda model `read_tool_result(ref="c1")` çağırır → okuma
        `ToolMessage`'ı "Araç başarısız" ile başlar, `c1` metni içermez, `RESULTS_KEY`'de `c1` yok.
      - Bu iki test bugünkü davranışı sabitler (kod değişmez); kırmızıya dönerse kopya deposunun koşuya bağlı
        tasarımı değişmiş demektir, dur (C).
      - `test_agent_runner.py`'de yeni test (`test_long_context_is_summarized_recent_kept_and_summary_not_streamed`
        deseni): özet modeline giden istekte (a) "aynen yaz" talimatı, (b) "yalnızca bu koşuda" talimatı,
        (c) özetlenen araç çağrısının kimliği (`<tool_call id="…"`) bulunur, (d) "Özetlenecek iletiler" işareti
        durur. Metin değil davranış: özet modeli başvuruyu görebiliyor.
    - Hedefli koşu:
      `tests/modules/harness tests/contracts/harness tests/contracts/sandbox tests/test_eval_compaction.py tests/test_eval_patterns.py tests/test_agent_docs.py tests/test_english_code.py tests/test_architecture.py tests/test_modules.py`
      (pyright `tests/test_type_checking.py` dahil); iki ruff komutu.
    - Veto: ai-quality metin onayı, commit başına (iletide onayın kaydı).
    - Bir test beklentisi değişirse (ör. sabit kısım büyüdüğü için sayım) dur: (C), gevşetme yok.
11. **ai-quality — sunucu ölçümü (TL koşar; uygulama sonunda).**
    - Hazırlık (sunucudaki çalışma kopyasında): `git fetch origin && git checkout claude/bgd && git pull --ff-only`;
      `git diff --exit-code` temiz. Uygulama konteyneri yeniden kurulmaz (ölçüm süreç içi motorla).
    - Koşular ve kopyalar (`infra/` dizininden). Kopya, betiğin son satırda bastığı rapor yolundan alınır (tarih koşu
      sonundaki UTC günü; sabit `D` gece yarısını geçen koşuda yanlış dosyayı arar). `pipefail` ile `make`'in çıkış
      kodu `tee`'de kaybolmaz; koşu başarısızsa kopya yapılmaz:
      ```bash
      set -o pipefail
      L=$(mktemp -d)
      make eval-compaction r=6 | tee "$L/c.log" \
        && out=$(tail -n 1 "$L/c.log") && cp "$out" "${out%-compaction.md}-bgd4-compaction-pct40.md"
      make eval-patterns path=engine | tee "$L/p.log" \
        && out=$(tail -n 1 "$L/p.log") && cp "$out" "${out%-patterns-engine.md}-bgd4-patterns-engine.md"
      make eval-skills | tee "$L/s.log" \
        && out=$(tail -n 1 "$L/s.log") && cp "$out" "${out%-patterns-skills.md}-bgd4-patterns-skills.md"
      ```
    - `eval-patterns` yalnızca `path=engine` ile (K5 tabanı KY 28/28 engine yolunun ölçümü; varsayılan `base` gerçek
      motoru koşmaz, § "Bugün"); tekrar varsayılanı 2 (K5 "tekrar 2"); `long=0` verilmez, uzun görev ve uzun sohbet
      ayrıca raporlanır. Kabul satırı kısa senaryolardır (KY ile aynı küme).
    - K4 alternatifi seçilirse ek koşu: `infra/limits.toml`'da `context_summary_keep_pct = 60` geçici;
      `make eval-compaction r=6` yukarıdaki gibi `tee` ve basılan yoldan kopya (`…-bgd4-compaction-pct60.md`);
      `git checkout -- limits.toml && git diff --exit-code` temiz. (K4 kararı "yalnızca %40": uygulanmaz.)
    - Model ve kurulum sürüm 2 ölçümüyle aynı (`hisar-qwen3.8-27b`).
    - Rapor `evals/reports/<tarih>-bgd4.md`: kabul tablosu (yeni tanımla); senaryo başına doğru, uydurma (bilgi
      amaçlı), yanlış-tuzaksız, okuma çağrısı, kesme, özet; özet tutmada `acik-is` ve "kullanıcının koşulları";
      özet uzunluğu (≈ jeton, ortalama ve en büyük; tavan 1 500 ile; § "Özet uzunluğu"); önek oranı; bütçe ve `room`
      ayrı (§ "Bütçe hesabı"); K5'e göre `yazma-yeni` satırı (özet ya da kesme var mı).
    - Ölçümden sonra (sunucu çalışma kopyası): `git checkout main && git pull --ff-only && git diff --exit-code`
      temiz (rapor dosyaları izlenmeyen dosyadır, dal değişiminde yerinde kalır). PR #26 birleşmediyse bu kadar; sunucuda
      kod `main`'de kalır, `claude/bgd` dağıtılmaz. PR birleştiyse aynı komutlarla `main`'e dönülür ve dağıtım
      `infra/host/update.sh` ile (bütün uygulama servisleri yeniden kurulur; Riskler, sürüm 1'deki kısıt anahtarı).
      Bir sonraki `update.sh` ya da dağıtım `claude/bgd`'den koşmaz.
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
| s4 "O2 koşullu + test (Önerilen)" — O2: "Sonuç okunabilir listede varsa yeniden oku, yoksa özetteki değeri ver." | Sayfa 1 › Ne yapılacak; Tasarım › O2 taslağı; adım 10 açıklama testi |
| s4 — O1: "ref'in yalnızca o koşuda geçerli olduğunu yazar" | Tasarım › O1 taslağı (ÜRETİLENLER); adım 10 özet testi (b) |
| s4 — "Sonraki turda önceki ref'le okuma için birim testi eklenir" | Adım 10: `test_tool_results.py`'de iki yeni test (portal ve thread) |
| s4 — "Plan sürüm 4 olur, denetmen 2. tur" | Durum satırı; Sürüm geçmişi |
| s3-1 "Sürüm 3: O1+O2 (Önerilen)" — O1 özet istemi | Tasarım › O1, adım 10, yeni özet testi |
| s3-1 — O2 okuma açıklaması | Tasarım › O2, adım 10, açıklama testi |
| s3-1 — O7 seçilmedi | Kapsam dışı; TL kararları |
| s3-1 — "PR #26 bekler" | Durum satırı |
| s3-2 "Düzelt, r=6" — yeni tanım | Tasarım › Uydurma tanımı, adım 9 |
| s3-2 — doğru ≥ BG öncesi, uydurma ≤ BG öncesi (oran), önek aynı | Kabul ölçütü (uydurma sürüm 4'te bilgi amaçlı: doğru hedefinden türer, denetim bulgu 3) |
| s3-2 — geriye dönük hesap | § "Uygulamada ölçülen (sunucu)" tablosu, Sayfa 1 tablosu |
| s3-2 — rapor üzerine yazma; kopyalama komutu | Adım 11 |
| s3-3 "Şimdilik dokunma" | Kapsam dışı; Riskler (okuma sayısı) |
| Bütçe tutarsızlığı (11 456 / 9 518) | § "Bütçe hesabı" |
| Özet kullanan ölçümler | Etki haritası (ölçüm satırları), adım 11 |
| Sürüm 1–2 istekleri ("A+B uygun", asistan başına ayar, B daralır, %40 / %60) | Adım 1–8, commit'li; sürüm 2 metni 451a59e1 |

#### Şart → madde (sürüm 3 kaydı, `docs/denetim/2026-12-04-bgd-tasarim-3.md`)

| Şart / öneri | Madde |
|---|---|
| Bulgu 1 (YÜKSEK) — saklı özetteki ref sonraki koşuda okunamaz | TL s4; Tasarım › O1 ve O2 taslakları; Etki haritası › "saklanan veri" ve "saklanan veri (thread)" ile "sonraki tur" satırları; Bugün › "Okunabilir sonuçlar koşuya bağlı"; Riskler › "Sonraki turda önceki değer"; adım 10 iki yeni test ve docs/07 cümlesi; Hazır çözüm notu satırı |
| Bulgu 2 (YÜKSEK) — `make eval-patterns` engine yolunu koşmuyor | Bugün › "Ölçüm komutları ve rapor yolları" (iddia düzeltildi); adım 11 `make eval-patterns path=engine` (`long=0` yok); kopya basılan yoldan |
| Bulgu 3 (ORTA) — "uydurma hedefi sıkılaşıyor" yanıltıcı | Sayfa 1 › Kabul ölçütü (uydurma doğru hedefinden türer, bilgi amaçlı; "yanlış, tuzaksız" ayrıca); Hazır çözüm notu son paragrafı; Tasarım › Uydurma tanımı (rapor sütunu) |
| Öneri — sabit `D` | Adım 11: kopya betiğin bastığı yoldan (`tee` + `tail -n 1`, `pipefail`); Hazır çözüm notu satırı |
| Öneri — ölçüm sonrası `git checkout main` | Adım 11 son madde (PR birleşmediyse `main`; birleştiyse `main` + `update.sh`) |
| Öneri — özet uzunluğu (jeton) sütunu | Betik değişikliği gerekiyor; adım 9 kapsamında küçük ek (`run_chat` → `summary_chars`, özet tutma tablosunda ≈ jeton); geri dönüş grubundaki koşu içi özet kapsam dışı (Hazır çözüm notu) |

Denetmen şartları (önceki): sürüm 1 ve 2 kararları UYGUN; teslim notları adım 1–7'de karşılandı
(`docs/denetim/2026-12-04-bgd-teslim.md`). Sürüm 2 notu 4 (%60 penceresinde yeniden kurulum yok, `limits.toml` geri
alınır) adım 11'deki K4 alternatifinde aynen.

### Sürüm geçmişi

- Sürüm 1 (2026-12-04) @ 52c051f7: A (kalan kısım jetonla), geniş B, asistan başına ayar; TL onaylı, UYGUN.
- Sürüm 2 (2026-12-04) @ 451a59e1: B daraldı (son tur yalnızca sığıyorsa korunur), adım 3a, %40 ve %60 ölçümü; TL
  onaylı, UYGUN; adım 1–7 commit'li, teslim UYGUN.
- Sürüm 3 (2026-12-04) @ 4bcc24dd: sunucu ölçümü kabulü geçmedi (doğru 7/12). TL kararları s3-1..3: O1 + O2 (adım 10), uydurma
  tanımı ve tekrar 6 (adım 9, 11), çağrı sınırı değişmez. Kabul tablosu: doğru ≥ %75, uydurma yeni tanımla ≤ %25.
  Bütçe hesabı kesinleşti (`room` 9 518, N(%40) 2 664). Sürüm 2'nin teknik ayrıntısı bu metinden çıkarıldı (tarihçe
  451a59e1'de). TL onaylı; denetmen ŞARTLI UYGUN (`docs/denetim/2026-12-04-bgd-tasarim-3.md`).
- Sürüm 4 (2026-12-04): TL s4 "O2 koşullu + test (Önerilen)". O2 koşullu (listede varsa yeniden oku, yoksa özetteki
  değer); O1 başvurunun yalnızca o koşuda geçerli olduğunu yazdırır; sonraki tur için iki birim testi (adım 10);
  etki haritasında saklı özetin sonraki koşudaki etkisi; adım 11 `eval-patterns path=engine`, kopya basılan yoldan,
  ölçüm sonrası `main`; uydurma bilgi amaçlı, "yanlış, tuzaksız" ayrıca; özet uzunluğu sütunu (adım 9). Rapor adı
  `bgd4`.
