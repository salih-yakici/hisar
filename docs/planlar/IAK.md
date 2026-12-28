# IAK — Değerlendir: iki ayarı karşılaştır

**Durum: sürüm 2, TL onayladı (2026-12-28, "başla uygundur."; S1 önerildiği gibi, S2 kişi sonra belirlenecek). Tasarım kapısı bekliyor.** Sürüm 1 onaylıydı (0dfbef1f); tasarım kapısı YENİDEN dedi. Görüşler: `docs/denetim/2026-12-28-iak.md` §2–§4. Dal `claude/iak`, main c99bc763. Önce DAK girer (`docs/planlar/DAK.md`).

## Sayfa 1 — TL için

**İstek:** "ya bu öçlüm özelliği ürünün bir özelliği olamaz mı bu arada ?" · "önerdiğin kararlarla ilerle, ayrı bulgu da sadece ölçme olsun yazma olmasın, bir kontrol edersin"

**Amaç.** Müşteri asistanının iki ayarını kendi sorularıyla karşılaştırsın: hangisi daha doğru, daha hızlı, daha az token harcıyor? Fark şans eseri olabilecek kadar küçükse ürün bunu söylesin.

**İki aşama (onayladığın gibi).** Aşama 1: bitmiş iki koşuyu seçip karşılaştırma ekranı, veritabanı değişikliği yok. Aşama 2: tek düğmeyle iki ayarı aynı anda, sorular dönüşümlü olarak koşma.

### Sürüm 1'e göre ne değişti
1. **Süre için karar yalnız Aşama 2'de.** Aşama 1'de iki koşu ayrı saatlerde yapılır; sunucu o an yoğunsa ayar yavaş sanılır. Ekran iki süreyi gösterir ve "koşular farklı zamanda yapıldı" yazar.
2. **Süre ve tokenda %5'ten küçük fark "fark çok küçük" yazar.** Böylece soru başına birkaç token artış "daha kötü" görünmez.
3. **Rozet yalnız kesin kontrollere bakar** (olmazsa olmaz ifade, kaynak, araç). Kesin kontrol yoksa rozet yok. Tek tek sorularda renkli "iyi" etiketi de yok; yalnız "eski 1/3, yeni 3/3" yazar.
4. **Karşılaştırma daha adil.** İki taraftan eşit sayıda deneme alınır, cevap alınamayan soru taraf taraf yazılır ("eski 0, yeni 4"), iki koşunun ayarı aynıysa karar yazılmaz.
5. **Yargıç ölçümü 50 yerine 100 cevapla,** iki ayardan 50'şer; doğru / yanlış etiketini bir insan koyar. Yargıçlı puanda karar, bu ölçüm geçince ayrı küçük bir işle açılır.
6. **Yazma aracı olan asistan iki yoldan da aynı ölçülür.** Bugün kaydedilmemiş formla ölçünce yazma araçları asistana hiç verilmiyor, kayıtlı taslakla ölçünce deneme olarak veriliyor. İkisinde de deneme olarak verilecek, gerçek yazma olmayacak. Bu asistanların form puanı değişir. "İnternete çıkan kod açıksa başlamaz" engeli de kalkıyor; DAK interneti değerlendirmede kapatıyor.

**Kabul:** gerçekte fark yokken, karar yazılan bir ölçütte tek bir karşılaştırmanın yanlış "daha iyi / kötü" deme olasılığı en çok %5 · birden çok ölçüte bakınca birinin şansla çıkması daha olasıdır, ekran asıl ölçütün puan olduğunu söyler · hesaba girmeyen sorular nedeniyle yazılır · yayın kuralı bozulmaz · bağlı sistemde gerçek yazma olmaz.
**Riskli alanlar:** kalite veto alanı (karar yöntemi, yargıç, form ölçümünün değişmesi) · güvenlik (yeni okuma ucu, form taslağında deneme yazma) · Aşama 2'de veri (tek sütun). Dış API yok.
**Kapsam dışı:** araç hakkı ve öteki kurum sınırları, ikiden çok ayar, uydurma oranı, yargıçlı kararı açma işi.
**Adım → sahip:** maket güncellemesi (yönetici) · agent-engineer (madde 6) · platform-engineer (hesap, uç, yan yana koşu) · frontend-engineer (ekran) · ai-quality (yöntem, yargıç ölçümü). **Risk:** Aşama 1 düşük, Aşama 2 orta.

**Sorular**
- **S1 — Yukarıdaki altı değişikliği ve ADR-024 eklerini onaylıyor musun?** Öneri: evet. Alternatif: hangi maddeyi istemediğini yaz. 1'i istemezsen süre kararında %5 sözünü veremeyiz.
- **S2 — 100 cevabı kim etiketlesin?** Öneri: soruların konusunu bilen bir kişi; en az 30 cevabı ikinci bir kişi de etiketler. Aşama 1'i bekletmez. Alternatif: şimdilik kimse; yargıçlı puan "yargıç doğrulanmadı" olarak kalır.

## Teknik ek

### Bugün (ölçüldü, c99bc763)

- **Koşu:** `EvaluationService.start`; asistan başına tek etkin koşu, `eval_runs_per_day` 10, `eval_cases_per_assistant` 100, `eval_repeats_max` 5. Set koşu anında kopyalanır (`eval_runs.cases`).
- **Karşılaştırma yalnız ön yüzde** (`report.ts`): `previousDone` seçilemez; `changes()` tekrarlı koşuda soru başına yalnız son denemeyi tutar.
- **Süre:** `EvalRunner` saati `_retrying`'den önce başlatır; dakikalık sınır beklemesi `duration_ms`'e girer.
- **Hata:** asistan ya da yargıç cevap veremezse `verdict=error`, `passed=false`. İkisi kayıttan ayrılır: asistan hatasında cevap boş ve bütün kontroller null (`_error_result`), yargıç hatasında cevap ve kontroller dolu.
- **Yayın kapısı:** `latest_done` (studio yayın servisinde dört kullanım) son biten koşuyu alır. `task_gate` parmak iziyle okur.
- **Kuyruk:** kurum başına tek koşu, sorular sırayla.
- **Yazma güvenliği:** bağlı sistem ve tarayıcı yazması kuru, okuması kayıtlı yanıttan; kayıt yoksa canlıya düşmez. Tarayıcı normal koşuda dışarı çıkmaz, "Kayıtlı yanıt yok" döner (sürüm 1'deki "tarayıcının okuması canlı" yanlıştı). Canlı kalan: belge araması, web araması. Kodun internete çıkması DAK ile kapanır.
- **Form taslağında yazma araçları yok** (`agent_runner.py:218`, `slug != DRAFT_SLUG`). Sahte istemciyle denedim (depo dışında):

| Yol | Yazma aracı modele verildi | Dışarı çağrı |
|---|---|---|
| Kayıtlı taslak, değerlendirme | Evet, kuru | 0 |
| Form taslağı, bugün | Hayır | 0 |
| Form taslağı, koşul kaldırılınca | Evet, kuru | 0 |

- **Yargıç:** `domain/judge.py`; insanla örtüşmesine dair kayıt bulamadım. Sunucuda cevaplayanla aynı model (`infra/models.toml`). %75 bu yargıcın değil, `evals/judging.py`'nin.

### Form taslağında yazma: neden böyle, çözüm ne

- **Gerekçe (git):** satır ADR-040'la geldi (0a800a1e). Yorumu: "API / gömme / değerlendirme / taslakta onay verecek doğrulanmış kişi yok → yazma aracı hiç verilmez". O gün değerlendirme de kapalıydı.
- **Sonra:** ADR-044 değerlendirmeyi "kuru" yaptı, çünkü "yazmalı asistan üretimden önce denenemiyordu". Taslak koşulu satırda kaldı; ADR'de ayrıca gerekçesi yok. Eski gerekçe düzeltmeyi **yasaklamıyor**: kuru çalıştırmada onay gerekmez.
- **Karar:** taslak istisnası yalnız değerlendirme kanalında kalkar. Formdaki "Dene" sohbeti portal kanalındadır; orada istisna **kalır**, yoksa yazma gerçek onay akışına girerdi.
- **Elenen:** farkı ekranda yazmak. İki kol farklı araçla koşar, karar yine yanlış olurdu.
- **Puana etkisi:** yazma aracı beklenen ya da "onay ister" davranışı aranan sorular formla bugün geçemez, artık geçebilir. İstemdeki "bu kanalda değişiklik yapılamaz" cümlesi de kalkar; yazma isteyen öteki soruların cevabı değişebilir, puan iki yöne de oynar. Yazma bağlantısı ve tarayıcısı olmayan asistan etkilenmez.
- **Eski koşular:** parmak izi aynı kalır, davranış değişir ve bu satırdan anlaşılamaz. Bu yüzden DAK ile aynı sunucu güncellemesinde girer; ölçüm tabanı bir kez kırılır, sürüm notuna yazılır.

### Karar yöntemi (ai-quality onaylar)

1. **Eşleşme:** soru metni; kimlik ve etiket dışındaki bütün soru kaydı (beklentiler ve `mocks` dahil) aynı olmalı. Değişmiş soru dışarıda kalır.
2. **Eşit deneme:** soru başına, iki kolda da geçerli olan aynı sıra numaralı (`attempt`) denemeler. Puan, süre ve tokenda aynı kural. Tekrarlar farklıysa ekran "ortak 1 tekrar kullanıldı" yazar.
3. **Hata:** asistan hatası o deneme çiftini bütün ölçütlerden, yargıç hatası yalnız yargıçlı satırdan düşürür. Ortak denemesi kalmayan soru dışarıda. Çiftlerin %10'undan çoğu düşerse o ölçütte karar yok (önerilen değer; değişmiş soru sayılmaz). Cevap alınamayan deneme sayısı kol kol yazılır.
4. **Test:** soru başına oran karşılaştırılır, eşitler atılır, iki yönlü kesin işaret testi (`math.comb`), p < 0,05. Birim sorudur.
5. **Yön denetimi:** kazanan yön ile gösterilen iki değerin yönü çelişirse "fark belirsiz".
6. **En az %5:** süre ve tokenda test karar verse de soru başına oranın ortancası %5'ten az değişmişse "fark çok küçük" (önerilen değer).
7. **Süre:** karar yalnız iki koşu yan yana koştuysa.
8. **Aynı parmak izi:** karar yok. Not: "belgeler, model ya da platform değiştiyse fark ondan da gelebilir."
9. **En az 6 farklı soru:** 6'ya 0'da p = 0,031, 5'e 0'da 0,063. Uyarılar ölçüt başına, o ölçüte giren soru sayısıyla hesaplanır (40 sorunun 4'ü kesin kontrollüyse puan kararı çıkmaz).

**Ölçütler**
- **Kesin kontroller:** `must_include_ok`, `source_ok`, `refuse_ok`, `tools_ok`, `behavior_ok`, `budget_ok`; tanımlı olanların hepsi geçerse deneme geçer. `passed` ve `verdict` kullanılmaz. Kapsam kopyadaki sorudan belirlenir; yalnız beklenen cevabı ya da kayıtlı yanıtı olan soru girmez.
- **Genel puan:** bugünkü `passed`, iki değer ve "yargıç doğrulanmadı". Hiçbir soru yargıç kullanmıyorsa satır çıkmaz.
- **Süre, token:** soru başına ortanca. Eşikler (0,05, %5, %10) yöntemin parçasıdır, kurum ayarı değildir; müşteri gevşetemez.

**Ne kadar soru gerekir** (kaba; taban %70, öğe oynaklığı 0,4–0,7, eşit tekrar; ai-quality 30 soru ve üstünü bağımsız benzetimle doğruladı):

| Soru × tekrar | Fark yokken yanlış karar | +10 / +20 puanı yakalar |
|---|---|---|
| 10 × 3 | <%1 | %2–3 / %8–13 |
| 30 × 1 | <%2 | %9–11 / %42–47 |
| 30 × 3 | %1–3 | %29–38 / %83–86 |
| 50 × 3 | %2–3 | %48–66 / %98–99 |
| 100 × 3 | %3–4 | %83–94 / ~%100 |

Bugünkü "önceki koşuya göre ±N" rozeti: aynı ayarda, 30 soru ve **tek tekrarda** %44–58 olasılıkla 5 puan ve üstü oynar; 3 tekrarda %19–34.

### Yargıç ölçümü ve kararın açılması

- **Ölçüm (1c):** sentetik setten 100 cevap, iki ayardan 50'şer; yaklaşık yarısı yanlış ya da eksik. İnsan, yargıcın kararını ve ayarı görmeden etiketler; en az 30'unu ikinci insan da. Kısmi cevap "geçmedi". Eşik 85/100; yanlış geçirme ve yanlış bırakma iki ayar için ayrı raporlanır. Müşteri verisi kullanılmaz.
- **Açma ayrı küçük iştir** (kendi planı). Açık olma durumu **yargıç modeli + istem sürümüne** bağlıdır; biri değişince kendiliğinden kapanır. Bunun için koşunun hangi yargıçla puanlandığı da saklanmalıdır; bugün saklanmıyor. O işe kadar Aşama 1 ve 2'de yargıçlı karar hep kapalıdır.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Koşu, tekrar, kopya, yargıç | `evaluation` modülü | Aynen; ikinci koşucu yok |
| Karar | SciPy (yığında yok); `evals/agreement.py` (ürün kodu değil); `math.comb` | `math.comb`; saf fonksiyon, `evaluation/domain` |
| Yan yana koşu | iki ayrı iş (süre yoğunluktan etkilenir); yeni tablo; iki bağlı `eval_runs` satırı | İki bağlı satır, tek iş |
| Form / kayıtlı eşitliği | ekranda uyarı; ADR-044'ün kuru kararı | Kuru kararı forma da uygulanır |

Yeni bağımlılık ve yama yok.

### Aşama 1 — karşılaştırma

- **Sözleşme:** `Evaluations.compare(actor, assistant_id, base_run, other_run) → Comparison`: aynı parmak izi mi, birlikte mi koştu, ortak tekrar, dışarıda kalan soru sayısı (nedeniyle), kol başına cevapsız deneme; ölçüt başına soru sayısı, iki değer, iki yöndeki soru sayısı, karar (`better`, `worse`, `unclear`, `too_small`, `not_decided`) ve kararsızsa nedeni; soru başına iki oran.
- **Uç:** `GET /assistants/{id}/eval/compare?base=&other=` (portal), `EVALUATION_VIEW`; `access_map_assistants.py`'ye eklenir. İki koşu ayrı ayrı `tenant_id` süzgeciyle okunur ve asistan aitliği ikisinde de denetlenir. Başka kurum, başka asistan ve olmayan koşu aynı 404; hangisi olduğu söylenmez. Bitmemiş koşu ve `base == other` açık hata koduyla döner (yeni kod docs/03 ve `errors.ts`'e).
- **Ön yüz:** rozet ve soru karşılaştırması bu uçtan; `changes()` kalkar, ön yüzde ikinci hesap kalmaz. Karşılaştırmaya giriş bugünkü gibi asistanı düzenleyebilene açılan panelde.
- **Düzeltme:** `duration_ms` yalnız cevap alınan denemenin süresi olur.
- Göç yok; modül sınırı değişmez.

### Aşama 2 — yan yana koşu

- **Göç:** `eval_runs.base_for_run_id uuid NULL`, **taban kolun** satırında; form kolunu gösterir. `(tenant_id, base_for_run_id) → eval_runs (tenant_id, id)`, `ON DELETE NO ACTION` (asistan ve kurum silmede iki satır aynı komutla gider). Aynı asistana ait olmayı servis denetler. Sürüm 1'deki yönün tersi: `latest_done`, asistan istatistiği ve "kaydedilmemiş" rozeti kendi satırına bakarak taban kolu ayırır.
- **Başlatma:** taban kayıtlı, test ya da yayındaki sürüm. İki satır ve tek iş aynı işlemde; `kullanılan + 2 <= sınır`. Parmak izleri aynıysa başlamaz.
- **Taban tanımı:** yalnız **kayıtlı taslak** kopyalanır (`draft` sütunu; loga, denetim kaydına ve uç yanıtına girmez). Test ve yayın `@vN` ile, kendi skill kopyasıyla koşar.
- **Yetki:** kopya taslak yolundan geçtiği için `CHAT_DRAFT` ve `require_guard_off_allowed` iki kol için **başlatırken** denetlenir; koşu ortasında düşmez.
- **Ekran ve istatistik:** taban kol "Kaydedilmemiş ayarlar" yazmaz; asistan istatistiğine girmez.
- **Koşma:** önce hangi kolun sorulacağı soru + tekrar sırasına göre değişir. Ölümcül hata iki kolu birden bitirir; kurtarma yazılmış satırları atlar.
- **İptal:** hangi kolun kimliğiyle gelirse gelsin asistan aitliği denetlenir, iki satır sabit sırayla kilitlenir ve birlikte biter.
- **Yayın kapısı:** `latest_done` taban kolu saymaz; `latest_done_matching` değişmez.
- **Tahmin:** son biten koşulardaki soru başına ortanca süre ve token × soru × tekrar × 2, yargıç süresi koşunun toplamından eklenir. Yargıç tokeni kaydedilmiyor, ekran yazar. Geçmiş yoksa tahmin yok.
- **Canlı kullanıcı:** aynı anda yine tek soru; dakikalık sınır portal sohbetiyle ortak.
- **Bilinen sınır:** kurumun yalnız bu asistanın adına yazılmış araç kuralı, form kolunda uygulanmaz (`ToolRules` kısa ada bakar, form `draft` adıyla koşar; kod okuması). Yazma yine kuru. Bugün de var; düzeltmesi modüller arası sözleşme ister, ayrı iştir.

### Ekran durumları ve maket

Yetki: uç `evaluation.view`; ekran, başlatma ve durdurma bugünkü gibi. **D** değişecek, **E** eklenecek, **=** aynı, **O** çizilmez, bugünkü ortak bileşenle.

| Maket | Durum | Ne yazar |
|---|---|---|
| D | Fark var | Aşama 1'de süre: iki değer, "koşular farklı zamanda yapıldı". Soru satırları renksiz "eski 1/3, yeni 3/3". Kesin kontrol açıklaması: "Yazdığın ifade, kaynak, araç, davranış ve sınır kuralları; anlam değerlendirilmez." Altta "Asıl ölçüt puandır" |
| D | Fark belirsiz | Süre satırı aynı. 3.100 / 3.150 token örneği "fark belirsiz" kalabilir |
| E | Fark çok küçük | Token satırı: "Fark çok küçük", ör. 3.100 / 3.160; 38 soruda yeni, 2 soruda eski daha çok |
| D | Sonuçlar'daki rozet | "Kesin kontrollerde: fark belirsiz"; ipucu: "Bu, iki ayarın aynı olduğu anlamına gelmez" |
| D | Hesaba girmeyen soru | Ayrıca "Cevap alınamadı: eski 0, yeni 4" ve "ortak 1 tekrar kullanıldı" örneği |
| D | Aynı ayar | Hiçbir satırda karar yok; belge / model / platform notu |
| = | Tek koşu var | — |
| E | Yan yana sonuç (Aşama 2) | Süre satırında karar var |
| D | Koşuyu kur | Web araması açıksa "aramalar gerçek yapılır, aylık haktan düşer"; tarayıcı varsa "sayfa açılmaz, kayıtlı yanıt kullanılır" |
| D | Uyarılı kurulum | 12 soru: "Bu sette büyük farklar bile çoğu zaman görülmez." |
| E | Kesin kontrol az | "Bu sette 4 soruda kesin kontrol var; karar için en az 6 gerekir." |
| = | Başlatılamaz (hak), Sürüyor | İnternete çıkan kod engeli yok |
| O | Set yok, iki taraf aynı, başka koşu sürüyor, iptal, koşu hatası, %10'dan çok hata, kesin kontrol hiç yok, yükleniyor, uç hatası | Boş durum, uyarı ve hata bileşenleri; satırda kısa neden |

### Etki haritası, adımlar ve testler

| Adım | Sahip | Kapsam | Tüketici | Test |
|---|---|---|---|---|
| 0a | yönetici | Maket (yukarıdaki D ve E satırları) | — | — |
| 0b | agent-engineer | Form taslağında değerlendirme yazması kuru; docs/07 | evaluation koşusu, "Dene" sohbeti (değişmemeli) | Değerlendirmede kuru ve 0 dış çağrı; "Dene"de yazma aracı hâlâ yok; tarayıcı yazması kuru |
| 1a | platform-engineer | karar fonksiyonu, `compare`, uç, süre düzeltmesi, docs/03 | `access_map_assistants.py`, `errors.ts`, üretilen tipler | Aşağıdaki liste |
| 1b | frontend-engineer | seçim, sonuç, rozet; `report.ts`, `eval-panel`, `run-results`; karar etiketleri | asistan sayfası | vitest: ekran durumları |
| 1c | ai-quality | yöntem onayı; 100 cevaplık yargıç ölçümü (sunucuda, TL koşturur) | — | — |
| 2a | platform-engineer | göç, `start`, `EvalRunner`, iptal, `latest_done`, tahmin; docs/02, docs/03, docs/11 (2 hak) | studio yayın kuralları, `studio/adapters/assistant_facts.py`, `assistant_insights_service.py`, `task_gate`, sahte depolar | Göç ileri / geri; asistan ve kurum silme; çapraz kiracı FK; iptal iki kol; yayın kapısı; hak 2 düşer; yetkisi yetmeyen başlatamaz; `test_assistant_facts.py`, `test_assistant_records.py` |
| 2b | frontend-engineer | kurma, ilerleme, yan yana sonuç | — | vitest |

**1a testleri.** Hesap: farklı tekrar (1'e 3) aynı davranışta %5'i aşmaz · yalnız yargıç hatası olan soru · tek denemesi hatalı soru · yön çelişkisi · aynı parmak izi · değişmiş `mocks` · kesin kontrolü 6'dan az büyük set · %5 altı fark · 5 ve 6 farklı soru. Uç: iki parametre için ayrı ayrı başka kurum ve başka asistan, yetkisiz üye, bitmemiş koşu, aynı koşu.

Şemada yalnız ekleme var; kaynak adım önce, ön yüz sonra. Sonda tek tam koşu, E2E yok. **ADR-024 ekleri** aşağıda; TL onayı bu planla birlikte istenir, 1a ve 2a'nın commit'lerine girer. 0b için ADR değişmez; ADR-044'ün kararı uygulanır.

**Ayrı bulgu (kapsam dışı):** `hisar_ro` kullanıcısı değerlendirme tablolarını okuyabiliyor görünüyor (güvenlik görüşü, veritabanında denenmedi); ayrı küçük iş.

### İzleme

| İstek / şart | Madde |
|---|---|
| Ölçüm ürünün özelliği olsun | Aşama 1, 2 |
| "sadece ölçme olsun yazma olmasın" | DAK; 0b kuru yazma |
| Denetmen bulgu 1 ve küçük 1–7 | Karar yöntemi 1, 7; yargıç ölçümü; Aşama 2; etki haritası; ADR eki. Eski koşu süre notu kalktı |
| ai-quality 1–13 | Karar yöntemi 1–9, ölçütler, maket tablosu, yargıç ölçümü |
| security 1–6 | Aşama 1 ucu; DAK; 0b; Aşama 2 |

### ADR-024 ekleri (taslak)

1. **Karar yöntemi (Aşama 1):** "İki koşu soru başına eşleştirilir ve iki yönlü kesin işaret testiyle karşılaştırılır (p < 0,05). İki koldan eşit sayıda ortak deneme alınır. Fark ayırt edilemiyorsa ürün 'fark belirsiz' der. Süre için karar yalnız yan yana koşuda yazılır. Yargıca dayanan puanda, yargıcın insanla örtüşmesi ölçülene kadar karar yazılmaz. Eşikler kurum ayarı değildir."
2. **Bağlı koşu (Aşama 2):** "Yan yana karşılaştırma iki bağlı `eval_runs` satırı ve tek iştir, günlük haktan 2 düşer; taban kol yayın kapısında sayılmaz."
