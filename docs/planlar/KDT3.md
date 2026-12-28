# KDT3 — Araç hakkı 15 mi 30 mu: sunucuda yan yana ölçüm

**Durum: sürüm 1, TL onayladı (2026-12-28, "günaydın onaylıyorum"; S2 evet).** Kayıt `docs/denetim/2026-12-28-kdt3.md`. Tasarım kapısı bekliyor. Dal `claude/kdt3`, KDT2'nin üstünde (b888ce09).

## Sayfa 1 — TL için

**Amaç.** Asistan bir işte en çok 15 araç çağrısı yapabiliyor (belge ara, web'de ara, belge oku gibi). Hak dolunca iş kesiliyor ve "bir kısmı kaldı" notu çıkabiliyor. Hakkı 30 yapmak işe yarıyor mu, neye mal oluyor?

**"Tur" ile "araç hakkı" ayrı şeyler.**
- **Tur:** asistanın bir kez düşünüp araç istemesi. Bir turda birkaç araç birden isteyebilir. Sınırı asistan ayarında, varsayılan 8.
- **Araç hakkı:** bütün işteki toplam araç çağrısı. Sınırı 15.
- **Önerim araç hakkını ölçmek.** Son ölçümde kesilen planların hepsi araç hakkından kesildi. Tur sınırı iki koşuda da aynı kalır.

**Ne yapılacak**
1. **Önce küçük hazırlık (kod).** Ölçüme "bu koşuda hak 30 olsun" seçeneği, soru sayma kuralında iki küçük düzeltme, bir de kayıt işareti (aşağıda S2). Ürünün 15 sınırı değişmez.
2. **Sunucuda tek betik.** 15 ve 30 aynı anda, yan yana koşar; sunucunun yoğunluğu ikisini aynı etkiler. Önce düşünme kapalı, sonra en yüksek. **Yaklaşık 2–3 saat.**
3. **KDT2'nin sonucu aynı koşuda okunur** (15'lik taraftan): "bir kısmı kaldı" notu gerçekten yarım işlerde mi çıkıyor, plan taslağı neden çıkmıyor.

**30'u ancak şunların hepsi olursa öneririm** (sonuç görülmeden yazıldı):
- Hakkı dolan iş ve "bir kısmı kaldı" notu en az yarıya iner.
- Doğru cevap azalmaz, uydurma artmaz.
- Uzun işlerin %95'i 120 saniyenin altında biter (son ölçümde 25 sn).
- Toplam jeton en çok %30 artar.

Biri olmazsa 15 kalır. 30 çıkarsa ayarı değiştirmek için **ayrıca onayını isterim**.

**Ölçüm neyi gösteremez?** Her soru 3 kez sorulur. Hakkı dolan iş sayısının yarıya inmesini görmeye yeter. **Cevapların iyileştiğini göstermeye yetmez:** hakkı dolan işlerin çoğu zaten doğru bitiyor (düşünme en yüksekken 47'de 42). Yalnız büyük bir bozulmayı yakalarız.

- **Riskli alanlar:** kalite veto alanı (soru sayma kuralı, karar kuralı). S2 kabul edilirse güvenlik (kayda yeni işaret, içerik yazılmaz). Kiracı, veri / göç, dış API: yok.
- **Kapsam dışı:** kalıcı ayar değişikliği, tur sınırı, 15 ile 30 arası değerler.
- **Adım → sahip:** 1 ai-quality (ölçüm seçeneği, soru kuralı) · 2 agent-engineer (kayıt işareti) · 3 devops (sunucu betiği) · 4 TL çalıştırır, ai-quality okur. **Risk:** düşük.

**Sorular**
- **S1 — Planı onaylıyor musun: ölçülen araç hakkı (15 / 30), tur sınırı sabit?** Öneri: evet. Alternatif: tur sınırını ölçmek; kesilmeler oradan gelmediği için fark beklemiyorum.
- **S2 — Küçük bir ürün değişikliği de girsin mi?** Asistan "iş bitti mi?" diye bakarken önceki sonuçlar çok uzunsa gönderilmiyor ve bu kayda düşmüyor. İşaret eklersek "not neden kaldı?" sorusunun cevabı okunur. Öneri: girsin. Alternatif: girmesin; o koşuların nedeni belirsiz kalır.
- **S3 — Ne zaman koşalım?** Öneri: KDT2 ve bu iş sunucuya kurulduktan sonra, kullanımın az olduğu bir saatte. Alternatif: hemen, yalnız KDT2 ile; o zaman 30 ölçülemez.

## Teknik ek

### Bugün (ölçüldü)

Kaynak: kod (b888ce09) ve `gns-paket/kdt/kdt-olcum/asil/` (sunucu, 2026-12-27, d5ae2582, r=3).

| Son ölçüm, hak 15 | Arama none | Arama xhigh | Triage none | Triage xhigh |
|---|---|---|---|---|
| Koşu | 519 | 519 | 360 | 360 |
| Hakkı dolan plan (not / `stop`) | 1 (1 / 0) | 23 (21 / 2) | 11 (11 / 0) | 24 (23 / 1) |
| Bunlardan geçen | 0 | 19 | 8 | 23 |
| Süre | 13 dk | 31 dk | 14 dk | 38 dk |

- Plan bütçesinin tek dolma nedeni `calls`; adım, süre ve jeton hiç dolmadı.
- Arama xhigh'ta hakkı dolan 23 koşu: süre medyan 22 sn, en uzun 38 sn; jeton medyan 72 bin, en çok 93 bin; setin jetonunun %31'i. Araç eşiğiyle yükseltilen 107 koşuda p95 25 sn.
- **Hak nerede uygulanıyor:** `run_layers.py::limit_layer` (kök; alt görevde kalan hak), `subtask_tool.py`, `plan.py::over_budget`. Sınır adım aralarında denetlendiği için 15'i aşan koşu var (en çok 21 adım).
- **Seçenek yok:** `run_planning.py` ve `run_retrieval.py` sınırları `patterns/run_eval.py::LIMITS` yolundan (`infra/limits.toml`) okuyor. `engine_bench.Limits` geçersiz kılma alıyor ama koşucularda bayrağı yok. Emsal: `test_eval_compaction.py::_without_summary`, dosyanın tek değeri değişmiş geçici kopyası.
- **Dosya adı çakışır:** ad gün ve düşünme seviyesinden kurulu; 15 ve 30 birbirinin üstüne yazar.
- **Triage'ın saklanan cevaplarında süre, jeton ve adım yok** (`triage_answers`); karar kuralı bunları ister.

### 30'da başka sınır araya girer mi?

| Sınır | Değer | 30'da |
|---|---|---|
| `agent_calls_per_tool` | 6 | Kökte ve her alt görevde ayrı sayılır (kaynak ve veri: tek koşuda aynı araç 15'e kadar). 15'te de devreye giriyor. Fazladan hakkın kullanımını kısabilir; ürünün gerçek hâli olduğu için değiştirilmez, sayılır |
| Araç turu | koşucuda triage 12; aramada `general` tanımının varsayılanı 8 (kodda ayrıca verilen bir değer bulunmadı); üründe varsayılan 8 | Kökte ve alt görevde ayrı. Bu sınırdan kesilme saklı veride ayrıca yazmıyor |
| `plan_token_budget` | 200 000 | **En olası engel:** çağrı başına ~4 bin jeton, 30 çağrıda kabaca 120–190 bin. Dolarsa kayıtta `tokens` yazar |
| `plan_steps_per_run` / `plan_timeout_s` | 8 / 600 sn | Beklenmiyor; dolarsa kayıtta yazar |

30'da hâlâ kesilen planların yarısından çoğu `calls` dışı nedenleyse sonuç "30 yetmedi" değil **"başka sınıra çarptı"** olur ve öneri çıkmaz.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Hakkı yalnız ölçümde değiştirmek | sunucuda `limits.toml` düzenlemek (kalıcı, `update.sh`'ı bozar); kurum ayarı (ölçüm motoru okumuyor); `engine_bench.Limits` geçersiz kılması; tek değeri değişmiş geçici kopya (test emsali) | Mevcut iki yoldan biri, iki koşucuda ortak `--tool-calls N` bayrağı. Bayraksız koşu bugünküyle aynı |
| Karşılaştırma tablosu | `regression.py` (öğe geçti / kaldı); `reasoning_dim` tablosu (yalnız düşünme seviyesi); yeni rapor kodu | Yeni rapor kodu yok: ai-quality saklanan dosyalardan sayar, sonucu `evals/reports`'a yazar |
| Aynı anda iki koşu | `kdt-kos-iki.sh` düzeni | Aynı düzen; hatlar düşünme seviyesine değil hakka göre ayrılır |

Yeni bağımlılık yok, yama yok.

### Çözüm

1. **Ölçüm seçeneği (ai-quality).** `--tool-calls N` (1 ve üstü) iki koşucuda. Değer rapor başlığına, saklanan dosyaya, dosya adına ve koşu adına girer. `triage_answers` satırına süre, jeton ve adım sayısı eklenir (içerik değil).
2. **Soru kuralı, sürüm 3 (ai-quality; reviewer DÜŞÜK 1 ve 2).** Ölçümden önce donar.
   - **"yaz":** yalın biçim yalnız cümle ya da yan cümle sonunda sayılır; tire de sondur ("tek cümleyle yaz — örneğin…").
   - **"-rsen":** cümlede ayrıca "istersen / dilersen" varsa sayılmaz. "varsa" bu listeye **girmez**: denemede gerçek bir isteği düşürdü ("varsa temel bilgileri iletirseniz hazırlayayım").
   - **Kalan sınır:** "Farklı dönem verirsen raporu güncellerim." sayılmaya devam eder; "Şunları verirsen hazırlarım." ile aynı kalıp, kuralla ayrılamaz. Raporun "elle okunacak" listesinde kalır.
   - Sürüm 2 ve 3 sayısı saklı cevaplarda yan yana verilir; değişen her cevap elle okunur.
3. **Kayıt işareti (agent-engineer; ürün kodu, S2).** `agent.plan` kaydının `review` satırına, yalnız bütçe doluyken, kapalı kümeden bir kod: sonuçlar gönderildi, sığmadı ya da gönderilecek sonuç yok. Sonuç metni, araç adı ve boyut yazılmaz; davranış değişmez. `plan_log.facts` ve rapor (ai-quality) kodu sayar; kodsuz eski kayıt "bilinmiyor" okunur.
4. **Betik (devops).** `_sunucu-betikleri/` altında, tmux'ta tek komut:
   - Çıktı dizini varsa durur; kod sürümünü yazar; iki koşucuda iki değer için `--dry-run` yapar, hata varsa başlamaz.
   - Dört aşama: triage none, arama none, triage xhigh, arama xhigh. Her aşamada 15 ve 30 birlikte başlar, ikisi bitmeden sonrakine geçilmez.
   - arama xhigh, kendi hakkının none dosyasını taban alır. Raporlar hak değerine göre ayrı dizine kopyalanır.
   - `limits.toml`, `.env`, kurum ayarı ve konteynerlere dokunmaz; elle `git pull` yok, kod sunucuya `update.sh` ile gelir.

### Karar kuralı (ölçümden önce donar; sahibi ai-quality)

Karar xhigh ile verilir; none'da hakkı dolan koşu az (son ölçümde 12), yalnız bozulma için bakılır. Sayımlar triage "Gerektiğinde" ve aramanın toplamıdır.

| Ölçüt | 30 için şart | Son ölçüm (15) |
|---|---|---|
| Plan bütçesi dolan koşu (`budget` + `budget_stop`, bütün nedenler) | 15'lik koşunun en çok yarısı | 47 |
| "Bir kısmı kaldı" notu alan koşu (`budget`) | en çok yarısı | 44 |
| Çok adımlı işte geçen (triage `plan`) | en çok 2 koşu eksik | 35/36 |
| Aramada geçen; uydurmalı cevap | en çok 5 koşu eksik; en çok 5 koşu fazla. Fark varsa cevaplar elle okunur | 421/519 geçti |
| 15'te geçilen triage eşikleri | 30'da da geçilir | — |
| p95 süre, araç eşiğiyle yükseltilen koşular | < 120 sn | 25 sn (arama) |
| Toplam jeton, iki set birlikte | en çok %30 fazla | — |
| `calls` dışı sınırdan kesilen plan | 30'da kesilenlerin en çok yarısı | 0 |

- **Hepsi tutarsa** 30 önerilir. **Biri tutmazsa** 15 kalır. 15'lik koşuda dolan koşu 20'nin altındaysa (KDT2 değiştirmiş olabilir) sonuç "karar için az veri" yazılır.
- 2, 5 ve %30 payları önerilen değerlerdir; `ai-quality` tasarımda onaylar ya da değiştirir. Koşudan sonra değişirse o koşu kanıt sayılmaz.
- Araç çağrısı artışı bilgi olarak yazılır; eşiği yok, bedeli süre ve jetonda görülür.
- **r=3 neye yeter:** set başına ~700 koşuda 47'den 23'e iniş ayırt edilir (p ≈ 0,005), 47'den 30'a iniş sınırda (p ≈ 0,06). Aynı sorunun tekrarları bağımsız değil (arama xhigh'ta 23 koşu 15 öğeden); gerçek kanıt daha zayıf. Geçme oranında küçük fark görülemez.
- Hakka ulaşmayan koşuda 15 ile 30 arasında fark beklenmez: sınır modele söylenmiyor. Oradaki fark rastgele oynamadır ve gürültünün ölçüsü olarak yazılır.

### Süre ve paralel hat

- Son koşu: none 27 dk, xhigh 69 dk; iki hat yan yana toplam 70 dk. Yeni düzende seviyeler sırayla: en az 96 dk. İki xhigh birlikte koşacağı ve 30 daha çok çağrı yapacağı için **2–3 saat** beklenir; kestirimdir.
- Yan yana koşu tek koşunun süresini uzatır. İki taraf aynı yükü gördüğü için **15 ile 30 farkı** okunur; mutlak saniye ve önceki koşuyla süre karşılaştırması kanıt sayılmaz.

### KDT2'nin okunacakları (aynı koşu, hak 15)

KDT2 planı › "Sunucu ölçümünde okunacaklar" aynen geçerli: (a) `stop` + "hedefe ulaşıldı" koşularının tamamı (30'dakiler de) eksik parça için elle; (b) notu kalan koşular gerçekten yarım mı; (c) not oranı, hakkı dolan koşulara göre (taban arama xhigh 21/23, none 1/1); (d) taslak neden kodları. Eksik parçayı söylemeden "bitti" diyen tek koşu varsa KDT2 madde 1 `agent-engineer`'a döner ve 30 kararı onun düzeltmesinden sonraya kalır.

### Etki haritası, adımlar ve testler

| Adım | Sahip | Dosya | Tüketici | Test |
|---|---|---|---|---|
| 1 | ai-quality | `evals/planning/run_planning.py`, `evals/patterns/run_retrieval.py`, `evals/planning_scoring.py`; gerekirse `engine_bench.py` | `regression` kural sürümü (clarify öğeleri tabandan çıkar); `test_eval_planning.py` sürüm 2 beklentisi | Bayrak motora 30 verir, öteki sınırlar aynı; bayraksız ad ve değer bugünkü; 15 ve 30 ayrı dosya; kuralın örnek cümleleri |
| 2 | agent-engineer | `planner.py`, `plan_graph.py` | `evals/plan_log.py` (adım 2b, ai-quality), `docs/07` kayıt satırı varsa sahibi | Üç kod; bütçe dolu değilken kod yok; kayıtta içerik yok |
| 3 | devops | `_sunucu-betikleri/` (depo dışı) | yok | Sahte komutla kuru deneme: sıra, hata, dosya kopyası |
| 4 | TL + ai-quality | — | `evals/reports` | — |

Adım 1 ve 2 paralel; 2b, 1'den sonra. Sözleşme, göç, üretilen şema yok.

30 önerilirse ayrı iş ve TL onayı: `infra/limits.toml`, `docs/11` (devops; bütün uygulama servisleri yeniden kurulur). Kendi değerini koyan kurum etkilenmez.

**Doğrulama:** adım başına hedefli test, sonda tek tam koşu. E2E yok.

### Denendi / denenmedi

- **Denendi (yerel, saklı cevaplar):** yukarıdaki sayımlar. Soru kuralının kaba biçimi 216 belirsiz cevabın 3'ünde sonucu değiştirdi; üçü de gerçek istekti, bu yüzden tire ve "varsa" yukarıdaki gibi yazıldı. Üçünde soru işareti de vardı, "soru sordu" sayısı değişmezdi.
- **Denenmedi:** 30 ile hiçbir koşu; iki xhigh'ın aynı anda süresi; 30'da jeton bütçesinin dolup dolmadığı; düzeltilmiş kuralın son hâli.

### İzleme

| İstek | Madde |
|---|---|
| "sonra tur sayısını değiştirerekte ölçelim" | Sayfa 1 tur / araç hakkı ayrımı, S1; Çözüm 1 ve 4; Karar kuralı |
| KDT2 › S2 (sunucu ölçümünde okunacaklar) | KDT2'nin okunacakları |
| Reviewer DÜŞÜK 1 ve 2 (KDT2 kaydı §11, §13) | Çözüm 2 |
| Denetmen önerisi: sığmayan sonucun işareti (kayıt §12) | Çözüm 3, S2 |
