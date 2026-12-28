# IAK — Değerlendir: iki ayarı karşılaştır

**Durum: sürüm 1, TL onayladı (2026-12-28, "önerdiğin kararlarla ilerle"; S1–S3 önerildiği gibi).** Kayıt `docs/denetim/2026-12-28-iak.md`. Tasarım kapısı bekliyor. Dal `claude/iak`, main c99bc763.

## Sayfa 1 — TL için

**İstek:** "ya bu öçlüm özelliği ürünün bir özelliği olamaz mı bu arada ?" · "okey ben güncellerken sen bu plana çalış"

**Amaç.** Müşteri asistanının iki ayarını kendi sorularıyla karşılaştırsın: hangisi daha doğru, daha hızlı, daha az token harcıyor? Fark şans eseri olabilecek kadar küçükse ürün bunu açıkça söylesin.

**Yarısı zaten var.** Bugün ayarı değiştirip yeniden koşunca ekranda "önceki koşuya göre +7" yazıyor. İki eksiği var:
- **Bu sayı yanıltabiliyor.** Aynı ayarla iki kez koşsan bile, 30 soruluk sette yaklaşık yarı yarıya 5 puan ve üstü fark çıkar (kaba benzetim).
- Süre ve token farkı yok, hangi iki koşunun karşılaştırılacağı seçilemiyor.

**Önerim: iki aşama**
1. **Karşılaştırma ekranı (küçük, veritabanı değişikliği yok).** Bitmiş iki koşuyu seçersin. Ekran üç satır gösterir: puan, süre, token. Her satırda "daha iyi", "daha kötü" ya da "fark belirsiz" yazar. Yanıltan "+7" rozeti de bu karara bağlanır.
2. **Tek düğmeyle yan yana koşu.** Formdaki ayar ile kayıtlı ya da yayındaki ayar aynı sorularla, sırayla birer birer koşar. Böylece sunucunun o anki yoğunluğu ikisini benzer etkiler. Başlamadan tahmini süre ve token görünür.

**Ne karşılaştırılabilir?** Formdaki her asistan ayarı: talimat, düşünme, model, arama biçimi, araçlar. Birden çok ayar değiştiyse ekran "farkın hangisinden geldiği bilinemez" der.

**Kaç soru gerekir?** (asistan soruların %70'ini geçiyorsa; kaba)

| Soru, 3 tekrar | Gerçek 10 puanlık farkı görme | Gerçek 20 puanlık farkı görme |
|---|---|---|
| 10 | %2–3 | %8–13 |
| 30 | %29–38 | %83–86 |
| 50 | %48–66 | %98–99 |
| 100 | %83–94 | ~%100 |

10 soruluk set çoğu zaman "fark belirsiz" der; ekran bunu başlamadan söyler.

**Yargıç için düzeltme.** Sana söylenen %75, ekipteki **uydurma** yargıcının sonucuydu. Üründeki yargıç ayrı: cevabı müşterinin yazdığı doğru cevapla karşılaştırıyor ve insanla örtüşmesi hiç ölçülmemiş. Yani onarım ön koşul değil, **ölçüm** gerekiyor (S2). Uydurma oranı bu işte gösterilmez.

- **Kabul:** aynı ayarın iki koşusunda her ölçütte yanlış "daha iyi / kötü" en çok %5 çıkar · hatalı ya da değişmiş soru hesaba girmez ve sayısı yazılır · karşılaştırma yayın kuralını bozmaz · bağlı sistemde gerçek yazma olmaz.
- **Riskli alanlar:** kalite veto alanı (karar yöntemi, yargıç) · Aşama 2'de veri (tek sütun) ve güvenlik (internete çıkan kod). Kiracı sınırı aynı; dış API yok.
- **Kapsam dışı:** araç hakkı ve öteki kurum sınırları, ikiden çok ayar, uydurma oranı, otomatik ayar önerisi.
- **Adım → sahip:** ekran maketi (yönetici, senin onayın) · platform-engineer (karar ve uç) · frontend-engineer (ekran) · ai-quality (yöntem onayı, yargıç ölçümü). **Risk:** Aşama 1 düşük, Aşama 2 orta.

**Sorular**
- **S1 — İki aşamayı da onaylıyor musun, önce 1 çıkmak üzere?** Öneri: evet; Aşama 1 tek başına işe yarar. Alternatif: yalnız Aşama 1. Müşteri iki kez elle koşar; süre farkına yoğunluk karışabilir.
- **S2 — Yargıç ölçülene kadar yargıca dayanan puanda ne yazsın?** Öneri: iki puan görünsün, karar yerine "yargıç doğrulanmadı" yazsın; olmazsa olmaz ifade, kaynak, araç gibi kesin kontrollerde, sürede ve tokenda karar verilsin. Sonra 50 cevapta insanla örtüşme ölçülür, %85 ve üstüyse karar açılır. Alternatif: karar hemen açılsın; bugünkü ekran zaten bu yargıca dayanıyor, ama yanlış karar riski bilinmez.
- **S3 — Araç hakkı (15 / 30) dışarıda kalsın mı?** Öneri: evet. Bu sınırı müşteri değil platform yöneticisi koyar. Karşılaştırma için geçici aşma, müşteriye sınırı kendi başına aşan bir yol açar. Alternatif: yalnız platform yöneticisi başlatabilsin; ayrı iş ve güvenlik incelemesi.

## Teknik ek

### Bugün (ölçüldü, c99bc763)

- **Koşu:** `EvaluationService.start` formdaki taslağı, kayıtlı taslağı, test ya da yayın sürümünü koşar. Asistan başına tek etkin koşu, `eval_runs_per_day` 10, `eval_cases_per_assistant` 100, `eval_repeats_max` 5. Set koşu anında kopyalanır (`eval_runs.cases`). Sonuç satırında `passed`, kesin kontroller, `duration_ms`, `tokens`, `attempt` var.
- **Karşılaştırma yalnız ön yüzde** (`report.ts`): `previousDone` son biten koşuyu alır, seçilemez. `changes()` soru başına tek değer tutar; tekrarlı koşuda **son deneme** kalır, ötekiler yok sayılır. Setin ya da beklenen cevabın değiştiği denetlenmez.
- **Süre ölçümü bozulabilir:** `EvalRunner._evaluate` saati `_retrying`'den önce başlatıyor; dakikalık sınır dolunca beklenen 15 sn'ler `duration_ms`'e giriyor.
- **Hata geçmedi sayılır:** asistan ya da yargıç cevap veremezse `passed=false`; altyapı hatası puanı düşürür.
- **Yayın kapısı:** `latest_done` son biten koşuyu alır, parmak izi taslakla aynı değilse kural kalır. Yayındaki sürümün koşusu en son biterse taslağın geçerli değerlendirmesi görünmez olur. Bugün de var; yan yana koşu bunu sıklaştırır.
- **Kuyruk:** kurum başına tek koşu (`partition_concurrency=1`), toplam `eval_worker_jobs` 2; sorular sırayla.
- **Yazma güvenliği (değerlendirme kanalı):**
  - Bağlı sistem yazması kuru (`_WRITE_BY_CHANNEL`), okuması kayıtlı yanıttan; kayıt yoksa canlıya düşmez (`RecordedAnswers`). Dosya teslimi yok; kullanıcı belleği yalnız portal kanalında.
  - **Canlı kalanlar:** belge araması, web araması (kurumun aylık hakkından düşer), tarayıcının okuması, kod çalıştırma.
  - **Açık:** `code_network` açık asistanda kod, izin listesindeki adreslere değerlendirmede de gerçekten çıkar; kuru çalıştırma bunu kapsamıyor. Bugünkü davranış, iki kol bunu ikiye katlar.
- **Yargıç:** `domain/judge.py` cevabı beklenen cevapla karşılaştırır. %75, `evals/judging.py`'nin uydurma yargıcınındır (ayar bölmesi, n = 20). Ürün yargıcının örtüşme ölçümünü depoda bulamadım. Sunucuda cevaplayan ve yargıç aynı model.

### Karşılaştırılabilir ayarlar

| Tür | Örnek | Bu iş |
|---|---|---|
| Asistan tanımı (`Definition`) | talimat, `reasoning_effort`, model rolü, `retrieval_mode`, sıcaklık, araçlar, skill, plan modu, `max_tool_calls` (asistanın araç turu) | Evet; form ve taslak yolu zaten taşıyor |
| Asistanın sürümü | test, yayındaki | Evet |
| Kurum kısıtı | `agent_tool_calls_per_run`, `context_chunks`, bağlam özeti | Hayır (S3): operatör konsolundan değişir; istekle geçici değer taşımak yeni yetki yüzeyi |
| Koruma kapalı taslak | `guard_enabled` | Bugünkü izin denetimi (`require_guard_off_allowed`) aynen |

### Karar yöntemi (ai-quality onaylar)

**Soru başına eşli işaret testi.** Her sorunun iki koldaki geçme oranı (tekrarların ortalaması) karşılaştırılır. Eşit sorular sayılmaz; "B iyi" ve "A iyi" soru sayısına iki yönlü kesin binom testi uygulanır. p < 0,05 ise karar verilir, değilse "fark belirsiz". Süre ve token aynı kuralla, soru başına ortanca değerle.
- **Neden bu:** birim sorudur; aynı sorunun tekrarları bağımsız sayılmaz (KDT3 dersi). Dağılım varsayımı yok, birkaç satır.
- **Kesin alt sınır:** en az 6 soru farklı çıkmalı ve hepsi aynı yönde olmalı (6'da p = 0,03; 5'te 0,06). 6'dan az soruda karar **matematiksel olarak imkânsız**; ekran koşu kurulurken söyler.
- **Eşleşme:** soru ve beklentileri iki koşunun kopyasında aynıysa. Değişen, eksik ya da iki koldan birinde hatalı (`error`) soru dışarıda kalır, sayısı yazılır. Soruların %10'undan çoğu hatalıysa karar verilmez (önerilen değer).
- **Puan iki satır:** yalnız kesin kontroller ve yargıçlı geçme (S2). Kesin kontrolü olmayan soru ilk satıra girmez; hiç yoksa "bu sette kesin kontrol yok" yazar. Yalnız beklenen cevap yazılmış setlerde kararın değeri yargıç ölçülünce doğar.
- **Çoklu deneme:** çok sayıda karşılaştırmada birinin şansla çıkması beklenir; ekran "asıl ölçüt puandır" der. Karar kuralı ayar değildir, müşteri gevşetemez.

**Kaba benzetim** (öğe oynaklığı ρ 0,4 ve 0,7, taban %70; aralık iki değerdir):

| Soru × tekrar | Fark yokken ham fark ≥ 5 puan | Fark yokken test alarm verir | +10 / +20 puanı yakalar |
|---|---|---|---|
| 10 × 1 | %62–74 | ~%0 | ~%0 / %1–2 |
| 10 × 5 | %30–48 | <%1 | %4–7 / %13–30 |
| 30 × 1 | %44–58 | <%2 | %9–11 / %42–47 |
| 30 × 3 | %19–34 | %1–3 | %29–38 / %83–86 |
| 50 × 3 | %9–22 | %2–3 | %48–66 / %98–99 |
| 100 × 3 | %2–11 | %3–4 | %83–94 / ~%100 |

5 puanlık gerçek farkı 100 soru × 5 tekrar bile %45–70 yakalar. Tekrar artırmak yardım eder, ama soru eklemek daha değerlidir.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Koşu, tekrar, kopya, yargıç | `evaluation` modülü | Aynen kullanılır; ikinci koşucu yok |
| Karar | SciPy (backend yığınında yok); `evals/agreement.py` (ürün kodu değil, kappa / örtüşme); standart kütüphane `math.comb` | `math.comb` ile kesin binom; saf fonksiyon `evaluation/domain`'de |
| Yan yana koşu | iki ayrı kuyruk işi (art arda koşar, süre yoğunluktan etkilenir); yeni karşılaştırma tablosu; iki bağlı `eval_runs` satırı | İki bağlı satır, tek iş: rapor, iptal ve kurtarma mantığı yeniden kullanılır |
| İki ayarlı form | ikinci form; formdaki taslak ile kayıtlı / test / yayın sürümü | İkincisi: `StepEvaluate` taslağı zaten veriyor |

Yeni bağımlılık ve yama yok.

### Aşama 1 — karşılaştırma

- **Sözleşme:** `Evaluations.compare(actor, assistant_id, base_run, other_run) → Comparison`: eşleşen ve dışarıda kalan soru sayısı (nedeniyle); aynı parmak izi mi; ölçüt başına iki değer, iki yöndeki soru sayısı ve karar (`better`, `worse`, `unclear`, `not_measurable`); soru başına iki oran.
- **Uç:** `GET /assistants/{id}/eval/compare?base=&other=` (portal). `EVALUATION_VIEW`, asistanı kullanamayana 404; iki koşu da bu asistanın ve bitmiş olmalı.
- **Ön yüz:** `changes()` ve "önceki koşuya göre" rozeti bu uçtan beslenir; ön yüzde ikinci hesap kalmaz.
- **Düzeltme:** `duration_ms` yalnız cevap alınan son denemenin süresi olur. Eski koşularda süre "beklemeyi içerebilir" notu taşır.
- Göç yok; modül sınırı değişmez.

### Aşama 2 — yan yana koşu

- **Göç (geriye uyumlu):** `eval_runs.base_run_id uuid NULL`, aynı kiracıda bileşik FK. Taslak kolun satırı taban kolu gösterir. RLS tabloda var; sorgular `tenant_id` süzgecini taşır.
- **Başlatma:** `start` isteğe bağlı taban alır (kayıtlı, test, yayın). İki satır ve **tek iş** aynı işlemde yazılır. Günlük sınırdan 2 düşer; 1 hak kaldıysa başlamaz. Parmak izleri aynıysa başlamaz.
- **Tabanı dondurma:** kayıtlı taslak bugün kopyalanmadan koşuyor, koşu sırasında değişebilir. Taban kolda tanım kopyası saklanır; tanımı studio, `AssistantFacts` üzerinden verir.
- **Koşma:** `EvalRunner` soru soru iki kolu sırayla koşar; hangisinin önce sorulacağı her soruda değişir (önbellek ve sıra etkisi). İptal ve ölümcül hata iki kolu birden bitirir; kurtarma yazılmış satırları atlar.
- **Yayın kapısı:** `latest_done` taban kolu saymaz. `latest_done_matching` değişmez.
- **Tahmin:** bu asistanın son biten koşularındaki soru başına ortanca süre ve token × soru × tekrar × 2; süreye yargıç payı koşunun toplam süresinden eklenir. Token yargıcı içermez (bugün kaydedilmiyor), ekran yazar. Geçmiş koşu yoksa tahmin yok; ilk sorular bitince kalan süre gösterilir.
- **Canlı kullanıcı:** aynı anda yine tek soru koşar; anlık yük bugünkü değerlendirmeyle aynı, süresi iki katı. Dakikalık asistan sınırı portal sohbetiyle ortaktır.
- **İnternete çıkan kod:** iki koldan birinde `code_network` açıksa karşılaştırma başlamaz (security onaylar). Bugünkü tek koşudaki aynı açık ayrı iş olarak TL'ye önerilir.

### Ekran davranışı (Değerlendir adımı; maket için)

Yetki: sonuçları `evaluation.view`, başlatma ve durdurma `evaluation.manage` (bugün ikisi de kurum yöneticilerinde).

| Durum | Davranış |
|---|---|
| Boş: set yok | Bugünkü "önce soru ekle" |
| Boş: tek biten koşu | "Karşılaştırmak için ikinci bir koşu gerekir" |
| Seçim (A1) | İki biten koşu; etiket: tarih, taslak / test / yayın, tekrar. Varsayılan son iki koşu |
| Kurma (A2) | Sol: kayıtlı / test / yayın. Sağ: formdaki ayar. Değişen ayarların listesi, tekrar, tahmini süre ve token, düşecek hak |
| Uyarılar (kurma) | 6'dan az soru: "bu setle karar çıkmaz"; 30'dan az: "yalnız büyük fark görülür"; birden çok ayar değişti; web araması açık |
| Başlatılamaz | İki taraf aynı; günlük hak yetmiyor; başka koşu sürüyor; internete çıkan kod açık |
| Sırada / sürüyor | Tek ilerleme çubuğu, kalan süre, Durdur. Ara puan gösterilmez (erken karar verdirir) |
| Sonuç: fark var | Ölçüt satırları: iki değer, karar, "18 soruda B, 5 soruda A iyi". Altta soru soru liste, ayrışanlar önce |
| Sonuç: fark belirsiz | Nötr renk, ok yok: "Bu farkı şanstan ayıramıyoruz." Öneri: soru ya da tekrar ekle. "İkisi aynı" **denmez** |
| Karışık sonuç | Puan belirsiz, süre daha iyi olabilir; tek "kazanan" ilan edilmez |
| Yargıç doğrulanmadı (S2) | Yargıçlı satırda iki değer ve not, karar yok |
| Kesin kontrol yok | Satırda "bu sette kesin kontrol yok" ve nasıl ekleneceği |
| Dışarıda kalan soru | "3 soru hesaba girmedi: 2 hata, 1 değişmiş"; hata %10'u aşarsa karar yok |
| Aynı ayar (A1) | "İki koşu aynı ayarla yapılmış; fark rastgele oynamayı gösterir" |
| Hata / iptal | Koşu hatası Türkçe nedeniyle; yarım karşılaştırmada karar yok, biten sorular okunabilir |
| Yükleniyor / uç hatası | Bugünkü ortak bileşenler |

### Etki haritası, adımlar ve testler

| Adım | Sahip | Kapsam | Tüketici | Test |
|---|---|---|---|---|
| 0 | yönetici | Maket, TL onayı | — | — |
| 1a | platform-engineer | karar fonksiyonu, `compare`, uç, süre düzeltmesi, docs/03 | ön yüz tipleri (üretilir) | Birim: bilinen p değerleri, 5 / 6 soru, tekrar, hatalı ve değişmiş soru. Sözleşme ve API: başka kurum, başka asistan, bitmemiş koşu |
| 1b | frontend-engineer | seçim, sonuç; `report.ts`, `eval-panel`, `run-results` | asistan sayfası | vitest: yukarıdaki durumlar |
| 1c | ai-quality | yöntem onayı; ürün yargıcı için 50 cevaplık örtüşme ölçümü (sunucuda, TL koşturur) | — | — |
| 2a | platform-engineer | göç, `start`, `EvalRunner`, `latest_done`, tahmin, docs/02, docs/03 | studio yayın kuralları, `task_gate`, asistan içgörüsü, sahte depolar (`contracts/evaluation/fakes`) | Göç ileri / geri; kesilen koşu kaldığı yerden; iptal iki kol; yayın kapısı taban koldan etkilenmez; hak 2 düşer |
| 2b | frontend-engineer | kurma, ilerleme | — | vitest |

Kaynak adım önce, ön yüz sonra; şemada yalnız ekleme var. `security` Aşama 2'nin tasarımına bakar. Sonda tek tam koşu; E2E yok. Adım 1c Aşama 1'i bekletmez, yalnız yargıçlı kararı açar. ADR-024'e ek gerekir (karar yöntemi, bağlı koşu); taslağı onaydan sonra yazılır.

### İzleme

| İstek | Madde |
|---|---|
| Ölçüm ürünün özelliği olsun | Aşama 1, 2 |
| Düşünme, talimat karşılaştırması | Karşılaştırılabilir ayarlar |
| Araç hakkı 15 / 30 | S3, kapsam dışı |
| Küçük farkta "belirsiz" | Karar yöntemi |
| Uydurma oranı yok, önce yargıç | S2, adım 1c |
| Tahmini süre / token, günlük sınır | Aşama 2 |
