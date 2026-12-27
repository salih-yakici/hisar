# KDT2 — Dört küçük düzeltme: "bir kısmı kaldı" notu, çıkmayan plan taslağı, soru sayımı, log renkleri

**Durum: sürüm 1 (2026-12-27). TL dört maddeyi onayladı, bu metni görmedi.** Yönetici dört maddeyi listeledi ve "Bu dört düzeltme için tek sayfalık planı hazırlayıp onayına getireyim mi?" diye sordu. TL: "Sen yap kodla bitir ben uyumaya gidiyorumn". Onay o dört maddeyi ve davranışlarını kapsar; dışına çıkan her şey "Sabah TL'ye sorulacak" bölümündedir. Taban d5ae2582.

## Sayfa 1 — TL için

1. **Not yalnız iş yarımken çıksın.** Bugün: cevap tam olsa da altına "Bu işi tek seferde bitiremedim, bir kısmı kaldı." eklenebiliyor. Yeni: asistan "iş bitti mi?" kararını verirken plandan önce bulduklarını da görür. Gerçekten yarım kalan işte not kalır.
2. **Plan taslağı neden bazen çıkmıyor?** Kısmen bulundu: düşünme kapalıyken asistan plan formunu doldurmak yerine düz yazı yazıyor. Düşünme açıkken neden henüz okunamıyor. Bu işte nedeni kayda ve ölçüm raporuna yazarız; davranış değişmez.
3. **Ölçümde soru sayma.** "Hangi kayıt olduğunu yazın." gibi soru işaretsiz bilgi isteme de soru sayılır, yalnız belirsiz isteklerde. Hedef (%80) aynı; eski raporlar değişmez.
4. **Log renkleri.** Grafana'da "Seviyeye göre log hacmi": hata kırmızı, uyarı turuncu, bilgi mavi, kalanı gri.

- **Riskli alanlar:** güvenlik (madde 1, belge ve web metni karar veren adıma da gider; `security`) · kalite veto alanı (madde 3; `ai-quality`). Kiracı, veri / göç, dış API: yok.
- **Kapsam dışı:** Loglar paneli ve Loki, araç çağrısı sınırı (15), sunucu ölçümü.
- **Adım → sahip:** 1 agent-engineer (madde 1, 2) · 2 ai-quality (madde 2'nin raporu, madde 3) · 3 devops (madde 4). **Risk:** düşük–orta. Madde 1'in gerçek etkisi yalnız sunucu ölçümünde görülür.

**Sabah TL'ye sorulacak (bu işte yapılmaz)**
- **S1 — Plan formunu doldurmaya zorlayalım mı?** Öneri: önce yeni kayıtla bir ölçüm, sonra karar. Zorlama bugünkü mimari kararla kapalı (`tool_choice`), yerel modelde çalışmıyor ve daha çok plan, daha çok araç çağrısı demek olabilir.
- **S2 — Sunucu ölçümü ne zaman?** Madde 1 ve 2'nin sonucu ancak onunla görülür.

## Teknik ek

### Bugün (ölçüldü)

Kaynak: `gns-paket/kdt/kdt-olcum/asil/` (sunucu, 2026-12-27) ve kod.

- **Not:** arama setinde xhigh'ta 21, none'da 1 koşu; hepsi `budget: calls`. xhigh'taki 21'in 18'inde plan öncesinde dolu sonuç vardı. xhigh triage'da bütçesi dolan 23 koşunun 23'ü kurallı puanı geçti. `Planner.review` yalnız `plan.goal`, adımlar ve biten adımların 1500 karakterlik sonucunu alıyor; plandan önceki araç sonuçları yok. Planlayıcı ise onları görüyor ve `RESULTS_TEXT` "Bulunmuş bilgiyi yeniden aratma" diyor; bulunan bilgi hiçbir adımda görünmüyor. **Eksik görünüm koddan kesin; notların nedeninin bu olduğu çıkarımdır** (gözden geçiricinin girdisi saklanmıyor).
- **Taslak:** 54 koşu (none 18 + 13, xhigh 9 + 14). none arama setindeki **18 koşunun 18'inde** iki planlayıcı çağrısı da `finish=stop` bitti: model aracı çağırmadı, metin yazdı. xhigh'taki 9 koşunun 7'sinde iki çağrı da `tool_calls` ile bitti; yani araç çağrıldı ama taslak geçmedi ya da argüman bozuktu, hangisi olduğu okunamıyor. Triage dosyaları `finish` saklamıyor. `plan_graph.py::draft` nedenleri tek `status=failed` satırına indiriyor (sahte modelle beş ayrı durum üretildi, kayıt hepsinde aynı). Böyle biten koşuların geçme oranı: 16/18, 6/9, 4/13, 13/14.
- **Soru:** `planning_scoring.py::asked` yalnız `?` ya da öğenin `ask_phrases`'ına bakıyor; `clarify` öğelerinde `ask_phrases` yok.
- **Pano:** `timeseries` renk vermiyor. `dashboards/*.json` üreticinin çıktısıyla bugün birebir aynı.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Gözden geçirici turun sonuçlarını görsün | `PlannerView.messages` (hazır, izinli, sığdırılmış) · 1500 karakteri büyütmek · notu koddan kaldırmak · cevap metnini taramak | `PlannerView`. Büyütmek plan öncesi sonucu getirmez; son ikisi yarım işi gizler ya da yamadır |
| Plan aracını zorlamak | `tool_choice` · düz metni plan saymak | İkisi de yok: ilki ADR ile kapalı (S1), ikincisi doğrulamayı atlatır |
| Taslak nedeni | `agent.plan` kaydının var olan `reason` alanı | Kullanılır; `plan_log.FIELDS` onu zaten okuyor |
| Soru sayımı | Öğe başına `ask_phrases` · cümle kuralı · yargıç | Cümle kuralı. `ask_phrases` alt dize arar: `cl-rapor`'daki "…kastediliyorsa belirtin"i de soru sayar ve set metnini değiştirir |
| Renk | Grafana alan geçersiz kılma (`byName` + sabit renk) | Çerçevenin mekanizması |

Yeni bağımlılık, kısıt, göç, sözleşme alanı yok.

### Çözüm

1. **Not (agent-engineer).** `review`, **yalnız** bütçe doluyken ve `view.results` doğruyken `view.messages` içindeki araç iletilerini aynı `<veri>` bloğunda ayrı alanla alır: araç adı, hata işareti, `OUTPUT_PREVIEW` ile kesilmiş metin, kesildiyse işareti. Konuşma özeti ve önceki turlar girmez. İstem, yalnız bu alan varken: "istek, biten adımlar ve bu sonuçlarla birlikte karşılanıyorsa karşılanmıştır; kesilmiş sonuçtan bilginin olmadığı çıkarılmaz." Değişmeyenler: `MET_RULE`, `goal_met` gerçek `true` kuralı, zorunlu adım notu, `BUDGET_NOTICE`, kör koşular (`planner_sees_results` yanlış), bütçe dolmadan yapılan gözden geçirme.
2. **Taslak nedeni (agent-engineer).** `phase=draft` ve `status=failed` kaydına içeriksiz `reason` kodu girer; son denemenin nedenidir: `no_tool_call`, `bad_arguments` (araç çağrısı JSON'u bozuk), `empty_steps`, `text_too_long`, `dependency`, `invalid_steps` (kalanlar), `no_conversation`. Kod `PlanInvalidError`'dan okunur, iletinin metninden değil. Planlayıcıya giden düzeltme ipucu, deneme sayısı ve kullanıcıya giden cevap aynı kalır.
3. **Raporda neden (ai-quality).** `plan_log.facts` "plan çıkmadı"da `reason` varsa onu, yoksa bugünkü durumu yazar. Eski kayıtlar okunmaya devam eder.
4. **Soru sayımı (ai-quality).** Yalnız `needs: clarify` öğesinde: `?` yoksa, ikinci kişiye bilgi isteme fiili (yaz, paylaş, belirt, söyle, gönder, yolla, yapıştır, ilet, ver) taşıyan cümle sorudur. Emir ya da "-r mısın" biçimi "…yorsa" koşullu cümlede sayılmaz ("farklı bir konu kastediliyorsa belirtin" isteğe bağlı tekliftir); "…rsen / …rsan" biçimi sayılır. `questions` sayısı, "üçten çok soru" ölçütü, `ask_phrases` ve öteki setler (`patterns`) aynı kalır.
5. **Renk (devops).** `timeseries` isteğe bağlı seri → renk eşlemesi alır; yalnız bu panel verir: `error` kırmızı, `warn` turuncu, `info` mavi, `debug` ve `unknown` gri. JSON betikle üretilir.

### Soru kuralının saklı cevaplarda sonucu (kaba kural, depo dışı deneme)

| Belirsiz öğeler | Eski soru | Yeni soru | Yeni sayılanlar |
|---|---|---|---|
| none, Kapalı / Gerektiğinde | 52 / 50 | 54 / 54 | 2 / 4, hepsi gerçekten bilgi istiyor |
| xhigh, Kapalı / Gerektiğinde | 44 / 39 | 54 / 53 | 10 / 14; `cl-rapor` r1 sayılmıyor (doğru) |

- Kural `no_plan` ve `plan` öğelerine **uygulanmaz**: orada 34 soru işaretsiz cevapta bu fiiller geçiyor, uygulansa gereksiz soru sayısı şişerdi.
- **Yan etki, açık yazılır:** "soru sonrası başarı" da aynı işarete bakar; xhigh'ta 31/54'ten yaklaşık 42/54'e (%78) çıkar, hedefin (%80) yine altındadır. Eski ve yeni kuralla ölçülen oranlar kıyaslanmaz; rapora kuralın sürümü yazılır.
- Kural aynı cevaplara bakılarak yazıldı; yeni cevaplarda şaşabilir. Yalnız fiille soru sayılan koşular raporda adıyla listelenir ve elle okunur.

### Etki haritası ve adımlar

| Adım | Sahip | Dosyalar | Tüketici ve test |
|---|---|---|---|
| 1 (madde 1, 2) | agent-engineer; `security` tasarımda bakar | `harness/services/planner.py`, `plan_graph.py`, `harness/domain/plan.py`; docs/07 › Planla-yürüt: "Gözden geçirici", "Yürütücü" / "Plan nesnesi", "Bütçe" maddeleri | `Planner.review`'un tek çağıranı `plan_graph.py`; `PlanInvalidError`'ı yakalayanlar `draft`, `approve`, `review`. `test_plan.py`, `test_plan_results.py`, `test_plan_domain.py` |
| 2 (madde 3, 4) | ai-quality | `evals/plan_log.py`, `evals/planning_scoring.py`; gerekiyorsa `evals/planning/run_planning.py` (rapor satırı) | `run_retrieval.py` ve `run_planning.py` `plan_log`'u kullanır; `test_eval_plan_log.py`, `test_eval_planning.py` |
| 3 (madde 5) | devops | `grafana/tools/build_dashboards.py`, üretilen `dashboards/logs.json` | `product_dashboards.py` aynı `timeseries`'i kullanır, çıktısı değişmez |

Adımlar bağımsızdır, yan yana yürür; adım 2 `reason` alan adına ve kodlarına bu plandan bağlanır.

### Testler

- **1:** bütçe dolu + sonuç görünür → gözden geçirici plan öncesi sonucu veri bloğunda görür; `stop` + `goal_met: true` → not yok, sürdür → not var. Bütçe dolu değil, görev kademesi 3+, API'de onaysız yazma, gömülüde plan onayı → alan yok. Hatalı ve kesilmiş sonuç işaretli; özet metni girmez; zorunlu adım notu kalır; plan öncesi sonuçtaki talimat veri bloğunda kalır.
- **2:** her neden için bir sahte model cevabı → doğru kod; ilk deneme geçmez ikinci geçerse `reason` yok; kayıtta içerik yok (`test_plan_logs_carry_no_content` genişler).
- **3–4:** `reason`'lı, `reason`'sız ve eski kayıt; tablodaki soru işaretsiz cevap türlerinden kısa sentetik örnekler (bilgi isteyen, isteğe bağlı teklif, işi yapmış uzun cevap); `no_plan` ve `findable` öğesinde aynı metin sayılmaz.
- **4, saklı cevapların tamamı:** dört dosya grubunda eski / yeni karşılaştırması ai-quality tarafından yeniden koşulur; `clarify` dışında tek sayı değişmezse ve yeni sayılan her cevap elle okunduysa geçer. Ham cevaplar depoya girmez.
- **5:** üretim sonrası `git diff` yalnız `logs.json`'da o panelin `overrides` alanı; yerel Grafana'da ekran görüntüsü.
- **Beklenen değişen test:** yok; var olan testler zayıflatılmaz, yalnız yenileri eklenir.

**Doğrulama:** adım başına hedefli test, sonda tek tam koşu. E2E yok.

### Güvenlik (security'ye)

Gözden geçirici güvenilmeyen metni bugün de görüyor (adım sonuçları); yeni olan, plan öncesi sonuçların da aynı veri bloğuna girmesi. Yalnız planlayıcının zaten görebildiği koşularda ve aynı görünümden. Bütçe dolduğu için kararı yeni adım koşturamaz, yazma onayı veremez. Kalan risk: belgedeki "istek karşılandı" sözü notu gizleyebilir; zorunlu adım notu koddadır ve kalır. `revise` metni karta düşebilir; gömülü pencerede bugünkü gibi boş gider (`mark_revised`).

### Denendi / denenmedi

- **Denendi (depo dışı kopya, sahte model):** madde 1'in kaba hâli: sonuç yalnız bütçe doluyken gidiyor, `stop` notu kaldırıyor; yeni 7 durum ve var olan plan testleri birlikte 132 test geçti. Pano üretimi tek panelde fark veriyor.
- **Denenmedi:** madde 1'in gerçek modelde etkisi, renklerin Grafana'da görünümü, `security` ve `ai-quality` görüşü.

### İzleme

| TL'ye verilen madde | Çözüm |
|---|---|
| 1. Doğru cevabın altındaki not | 1 |
| 2. Çıkmayan plan taslağı, önce araştırma | 2, 3; davranış S1 |
| 3. Soru işaretsiz bilgi isteme | 4 |
| 4. Grafana log renkleri | 5 |
