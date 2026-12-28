# KDT3 — Araç hakkı 15 mi 30 mu: sunucuda yan yana ölçüm

**Durum: sürüm 2, TL onayladı (2026-12-28, "onaylıyorum ölçümü böyle yapalım."; sürüm 1 aynı gün onaylandı).** Tasarım kapısı bekliyor. Değişen tek karar: 30'u eleyen kalite ölçütü (aşağıdaki soru). Görüşler: `docs/denetim/2026-12-28-kdt3.md` §2–§6. Dal `claude/kdt3`, KDT2'nin üstünde.

## Sayfa 1 — TL için

**Amaç (aynı).** Asistan bir işte en çok 15 araç çağrısı yapabiliyor. Bunu 30 yapmak "bir kısmı kaldı" notunu azaltıyor mu, neye mal oluyor? Sunucuda 15 ve 30 yan yana koşar, 2–3 saat. Ürünün 15 sınırı değişmez. 30 çıkarsa ayrıca onayını isterim.

**Ne değişti?** Onayladığın kuralda bir kusur çıktı. Asistan aynı soruya her seferinde aynı kalitede cevap vermiyor. Bu oynama yüzünden **30 hiç zarar vermese bile kural onu yaklaşık %45–50 olasılıkla elerdi**; yazı tura gibi.

**Yeni kural.** Hakkın 15 ya da 30 olması yalnız 15 çağrıya ulaşan işleri değiştirebilir. Bu yüzden "doğru cevap azaldı mı, uydurma arttı mı" sorusuna **o işlerde** bakılır. Kalan işlerdeki fark rastgele oynamadır. Yine de bütün işlerde büyük bir kötüleşme olursa 30 önerilmez.

| | Eski kural | Yeni kural |
|---|---|---|
| 30 zararsızken yanlışlıkla elenmesi | %45–50 | **%10–20** |
| 30, hakka ulaşan işlerin dörtte birini bozarsa yakalanması | %89–94 | %88–92 |
| 30, hakka ulaşan işlerin dörtte birinde yalnız uydurma eklerse yakalanması | %61–65 | %41–54 |
| Hakla ilgisi olmayan küçük bir kötüleşmenin (%3) yakalanması | %91 | %55–61 |

Sayılar son ölçümden yapılan kaba hesaptır ve yalnız cevap kalitesi şartlarını kapsar. Öteki şartlar da 30'u eleyebilir: zararsız olan ve kesilen işleri %60 azaltan bir 30'un önerilme olasılığı yaklaşık %70–77'dir (eski kuralda ~%45).

**Riske giren:** az sayıda işte artan uydurmayı ve hakla ilgisi görünmeyen küçük kötüleşmeyi kaçırma olasılığı büyür. İki tarafın ayrıştığı cevaplar hangi taraf olduğu gizlenerek elle de okunur ve gördüğümüz sana yazılır; ama bu okuma istatistiğin yerini tutmaz.

**Aynı kalan şartlar:** hakkı dolan iş ve "bir kısmı kaldı" notu en az yarıya iner; uzun işlerin %95'i 120 saniyenin altında biter; toplam jeton en çok %30 artar. Ölçüm yine cevapların iyileştiğini kanıtlamaya yetmez.

- **Riskli alanlar:** kalite veto alanı (karar kuralı, soru sayma kuralı); güvenlik (kayda içeriksiz işaret, sunucu betiği). Kiracı, veri / göç, dış API: yok.
- **Kapsam dışı:** kalıcı ayar değişikliği, tur sınırı, 15 ile 30 arası değerler.
- **Adım → sahip:** 1 ai-quality (ölçüm seçeneği, soru kuralı) · 2 agent-engineer (kayıt işareti) · 3 devops (betik) · 4 TL çalıştırır, ai-quality okur. **Risk:** düşük.
- **Koşu günü:** sen seçersin. Önerim, iş sunucuya kurulduktan sonra kullanımın az olduğu bir saat; koşu sırasında canlı kullanıcılar yavaşlık görebilir.

**Soru — Karar kuralının bu hâlini onaylıyor musun?** Öneri: evet. Alternatif: eski kural kalsın; hata güvenli yönde (15 kalır), ama ölçüm yarı yarıya boşa gidebilir.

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

1. **Ölçüm seçeneği (ai-quality).** `--tool-calls N` (1 ve üstü) iki koşucuda. Değer rapor başlığına, saklanan dosyaya, dosya adına ve koşu adına girer. `triage_answers` satırına yalnız üç sayı eklenir: süre, jeton, adım.
   - Bayrak `infra/limits.toml`'u yazmaz, kurum ayarına ve ürün servislerine ulaşmaz. Geçici kopya kullanılırsa geçici dizinde açılır, koşu bitince ya da hatada silinir.
2. **Soru kuralı, sürüm 3 (ai-quality; reviewer DÜŞÜK 1 ve 2).** Ölçümden önce donar.
   - **"yaz":** yalın biçim yalnız cümle ya da yan cümle sonunda sayılır; tire ve açılan parantez de sondur ("tek cümleyle yaz — örneğin…", "Konuyu yaz (tek cümle)").
   - **"-rsen":** "istersen / dilersen" bu fiilden **önce** geliyorsa cümle sayılmaz; sonra geliyorsa sayılır ("Bu bilgileri iletirseniz metni tamamlayayım, ayrıca göndermemi isterseniz…"). "varsa" bu listeye **girmez**: denemede gerçek bir isteği düşürdü ("varsa temel bilgileri iletirseniz hazırlayayım").
   - **Kalan sınır:** "Farklı dönem verirsen raporu güncellerim." sayılmaya devam eder; "Şunları verirsen hazırlarım." ile aynı kalıp, kuralla ayrılamaz. Raporun "elle okunacak" listesinde kalır.
   - Sürüm 2 ve 3 sayısı saklı cevaplarda yan yana verilir; değişen her cevap elle okunur. Kuralı teslimde `reviewer` inceler.
   - Sürüm 2'nin örnek cümleleri testte korunur; bilerek değişen örnekler commit iletisinde adıyla yazılır.
3. **Kayıt işareti (agent-engineer; ürün kodu).** `agent.plan` kaydının `phase=review` satırına, yalnız bütçe doluyken, kapalı bir `StrEnum`'dan kod: sonuçlar gönderildi, sığmadı ya da gönderilecek sonuç yok.
   - Değer sunucunun kararından gelir, modelin çıktısından ya da sonuç metninden değil. Sonuç metni, araç adı ve boyut yazılmaz; davranış değişmez. `docs/07` › "Bütçe doluyken" aynı commit'te güncellenir.
   - **Rapor (adım 2b, ai-quality; alan adı adım 2'de sabitlendikten sonra):** `plan_log.FIELDS` izin listesi yalnız bu alanla genişler. Payda, bütçe doluyken yapılan gözden geçirmedir; üç kod, "bilinmiyor" ve `revise_ignored` hak ve seviye başına ayrı sütundur. Yeni koşuda "bilinmiyor" 0 olmalı.
4. **Betik (devops).** `_sunucu-betikleri/` altında, tmux'ta tek komut:
   - Çıktı dizini varsa durur; kod sürümünü yazar; iki koşucuda iki değer için `--dry-run` yapar, hata varsa başlamaz.
   - Dört aşama: triage none, arama none, triage xhigh, arama xhigh. Her aşamada 15 ve 30 birlikte başlar, ikisi bitmeden sonrakine geçilmez.
   - arama xhigh, kendi hakkının none dosyasını taban alır. Dosyalar seviyeye **ve** hakka göre ayrılır (eski betiğin `*reasoning-<seviye>*` kalıbı iki hattı karıştırır).
   - `limits.toml`, `.env`, kurum ayarı ve konteynerleri değiştirmez; elle `git pull` yok, kod sunucuya `update.sh` ile gelir.
   - **Güvenlik:** `.env`'i ve sırrı okumaz, basmaz, komut satırına koymaz (`set -x`, `env`, `printenv`, `docker inspect`, `cat .env` yok); `umask 077`; `sudo`, `docker`, `make up*` yok; `uv run --frozen`; yalnız kendi başlattığı süreci durdurur; yarıda kesilince geçici dosya bırakmaz.
   - **Teslim:** son metni `security` ve denetmen okur. Kayda SHA-256 özeti yazılır; sunucuda koşan dosya onunla eşleşir.

### Karar kuralı (ölçümden önce donar; sahibi ai-quality)

Karar xhigh ile verilir. Sayımlar triage "Gerektiğinde" ve aramanın toplamıdır. Sonuç TL'ye tablonun bütün satırlarıyla sunulur.

**Hakka ulaşan öğe:** iki taraftan **herhangi birinde** en az bir tekrarı plan bütçesini dolduran ya da **en az 15 adım** atan öğe. Son veride arama xhigh'ta 18 öğe (28 koşu), triage'da 13 öğe (yalnız bütçe kaydından; adım saklı değil).
- Eşik iki tarafta da 15'tir. Hak modele söylenmediği için 15. çağrıya kadar iki taraf aynı koşullarda ilerler; bu eşik iki tarafı aynı ölçüyle seçer. "Kendi hakkı" 30'luk tarafta 15–29 adımla biten işi yalnız o taraftan çıkarır: hem yanlı olur hem yakalama gücünü düşürür (denemede arama ölçütü %63'ten %58'e, düzgün hesapta %75'ten %64'e; 30'da bu işlerin %30'unun yeni sınıra da dayandığı varsayıldı). `ai-quality` onayladı. Hesap triage'da hakka ulaşmayı yalnız bütçe kaydından okudu; koşuda adım da sayılacağı için gerçek yanlış eleme biraz daha yüksek olabilir.

| Ölçüt | 30 için şart | Son ölçüm (15) |
|---|---|---|
| Plan bütçesi dolan koşu (`budget` + `budget_stop`, bütün nedenler) | 15'lik koşunun en çok yarısı | 47 |
| "Bir kısmı kaldı" notu alan koşu (`budget`) | en çok yarısı | 44 |
| Çok adımlı işte geçen (triage `plan`, 36 koşu) | en çok 2 koşu eksik | 35 |
| Arama, **hakka ulaşan öğeler** | geçen en çok 5 eksik; uydurmalı en çok 5 fazla | — |
| Arama, **bütün öğeler** (büyük kötüleşme sınırı) | geçen en çok 12 eksik; uydurmalı en çok 15 fazla | 421 geçti, 81 uydurmalı |
| 15'te geçilen triage eşikleri | 30'da da geçilir, **karma hesapla** (aşağıda) | — |
| "Soru sonrası başarı", bütün belirsiz işler (büyük kötüleşme sınırı) | en çok 8 koşu eksik (54'te) | ~41 (soru kuralı sürüm 2) |
| p95 süre, araç eşiğiyle yükseltilen koşular | < 120 sn | 25 sn (arama) |
| Toplam jeton, iki set birlikte | en çok %30 fazla | — |
| `calls` dışı sınırdan kesilen plan | 30'da kesilenlerin en çok yarısı | 0 |

**Triage eşiklerinde karma hesap.** Aynı mantık uygulanabiliyor, ama eşik doğrudan alt kümede aranamıyor: hakka ulaşan belirsiz iş yalnız 3 öğe, onlarda "%80" anlamsız. Bunun yerine 30'un eşik değeri, **hakka ulaşan öğeler 30'dan, kalanlar 15'ten** alınarak hesaplanır. Bu değer eşiği geçiyorsa düz hesaptaki kalma gürültüdür: yazılır, 30'u elemez.
- Eşiklerin 15'te geçip 30'da şans eseri kalması (dört koşu sayımı eşiği): düz hesapta %15–25, karma hesapta %3–7. Tek başına "soru sonrası başarı" %8–11'den %3–5'e; "gereksiz soru (findable)" ham hesapta %19'dan 0'a iner.
- Karma hesap, hakka ulaşmayan belirsiz işlerdeki büyük düşüşü göremez. Bu yüzden 8 koşuluk sınır eklendi: fark yokken %1'in altında aşılır, belirsiz işlerin %40'ı bozulursa %98 yakalar. Yeni sınırdır, 30'u yalnız zorlaştırır; `ai-quality` onayladı.
- Gecikme eşikleri de (medyan, p90; `no_plan`) karma hesaplanır; oynaklıkları saklı veriden hesaplanamadı. Triage'da bir öğe, "Kapalı" ya da "Gerektiğinde" kipinden herhangi birinde hakka ulaştıysa ulaşmış sayılır; o öğenin iki kipi de 30'dan, kalan öğelerin iki kipi de 15'ten alınır.

**Sonucun adı**
- **"30 önerilir":** bütün şartlar tutar.
- **"15 kalır, kötüleşme görüldü":** çok adımlıda 3'ten çok eksik ya da arama ve "soru sonrası başarı" satırlarından biri aşılmış.
- **"15 kalır, fark gürültüden ayrılamadı":** çok adımlıda tam 3 eksik ya da karma hesapta triage eşiği kalmış, başka kötüleşme yok. Aynı veriden 30 önerilmez; yeni ölçüm ayrı iştir (hakka ulaşan öğelerde daha çok tekrar).
- **"Karar için az veri":** 15'lik koşuda dolan koşu 20'nin altında.
- Dolan koşu, not, süre, jeton ya da başka sınır tutmazsa 15 kalır ve neden kendi adıyla yazılır. Süre aşılırsa "nedeni yük olabilir" notu düşülür: yük süreyi yalnız uzatır, 120 sn'nin altı bu yüzden güvenle geçer.
- Birden çok ad tutarsa sıra: "karar için az veri", "kötüleşme görüldü", "fark gürültüden ayrılamadı". İlk tutan ad yazılır; tutmayan öteki şartların hepsi yanında listelenir.

**Okuma kuralları**
- **Ayrı satırlar:** geçen ve uydurmalı farkı hakka ulaşan öğelerde ve kalanlarda ayrı yazılır. Kalanlardaki fark gürültünün ölçüsüdür.
- **Elle okuma:** iki tarafın ayrıştığı öğelerin bütün cevapları, taraf gizlenerek okunur. Nedeni açıklar; tutmayan şartı geçmiş yapmaz. Şartlar tutup okumada kötüleşme görülürse öneriyle birlikte TL'ye yazılır. Uydurma satırı "yargıç kalibre değil (insanla örtüşme %75)" notunu taşır.
- **none:** paylar bilgidir. Çok adımlıda 5'ten çok ya da aramada 12'den çok eksik varsa 30 önerisi durur ve TL'ye yazılır.
- **Hatalı ya da eksik öğe** iki tarafta da 0 olmalı. Değilse o aşama iki tarafta birden yeniden koşulur.
- **Bilgi satırları:** araç çağrısı artışı; kendi hakkı kadar adım atıp (15'te en az 15, 30'da en az 30) bütçe kaydı olmayan koşu, "hakka ulaşmış olabilir" diye (son veride xhigh 5, none 2).
- Paylar koşudan sonra değişirse o koşu kanıt sayılmaz.

### Kuralın hatası ve gücü (saklı xhigh verisinden, kaba)

Yalnız kalite satırları: arama, çok adımlı iş ve dört triage eşiği. "Ham" tekrarları aynen yeniden örnekler; "düzgün" üç tekrarı aynı çıkan öğenin de oynayabileceğini varsayar.

| 30'un gerçek etkisi | Eski kural eler (ham / düzgün) | Yeni kural eler (ham / düzgün) |
|---|---|---|
| **Fark yok (yanlış eleme)** | %45 / %48 | **%11 / %20** |
| Hakka ulaşan koşuların %25'inde cevap bozulur | %94 / %89 | %92 / %88 |
| Hakka ulaşan koşuların %50'sinde cevap bozulur | ~%100 | ~%100 |
| Hakka ulaşan koşuların %25'ine yalnız uydurma eklenir | %61 / %65 | %41 / %54 |
| Hakka ulaşan koşuların %50'sine yalnız uydurma eklenir | %77 / %80 | %80 / %88 |
| Aramanın her yerinde koşuların %3'ü bozulur | %92 / %91 | %55 / %61 |
| Aramanın her yerinde koşuların %5'i bozulur | %99 / %98 | %90 / %90 |

- Yeni kuralın yanlış elemesinin çoğu aramadan gelir (%7 / %11); eskisinde yalnız arama %25 / %37 idi.
- **Kabalıklar:** gecikme eşikleri hesapta yok, gerçek yanlış eleme biraz daha yüksek olabilir; veri KDT2 öncesi; "düzgün" hesapta geçme ile hakka ulaşma bağımsız sayıldı; triage'da hakka ulaşma yalnız bütçe kaydından okundu. ai-quality'nin %40–50 birleştirmesiyle uyumlu.
- **Yarıya inme şartı ayrıca elenebilir (ai-quality):** gerçek düşüş %60 ise ~%86, tam yarı ise ~%52 olasılıkla tutar. Zararsız ve %60 düşüren bir 30'un önerilme olasılığı kabaca %70–77'dir (eski kuralda ~%45).
- **r=3 neye yeter:** set başına ~700 koşuda 47'den 23'e iniş ayırt edilir (p ≈ 0,005), 47'den 30'a iniş sınırda (p ≈ 0,06). Aynı sorunun tekrarları bağımsız değil; gerçek kanıt daha zayıf. Kalitede iyileşme görülemez.
- **Jeton payı sınırda kalabilir:** hakkı dolan koşular arama jetonunun %31'i; jetonları iki katına çıkarsa artış aramada ~%31 olur. Pay kalır, gerçek bedeli gösterir.

### Süre ve paralel hat

- Son koşu: none 27 dk, xhigh 69 dk; iki hat yan yana toplam 70 dk. Yeni düzende seviyeler sırayla: en az 96 dk. İki xhigh birlikte koşacağı ve 30 daha çok çağrı yapacağı için **2–3 saat** beklenir; kestirimdir.
- Yan yana koşu tek koşunun süresini uzatır. İki taraf aynı yükü gördüğü için **15 ile 30 farkı** okunur; mutlak saniye ve önceki koşuyla süre karşılaştırması kanıt sayılmaz.

### KDT2'nin okunacakları (aynı koşu, hak 15)

- **KDT2 planından aynen:** (a) `stop` + "hedefe ulaşıldı" koşularının tamamı eksik parça için elle; (b) notu kalan koşular gerçekten yarım mı; (c) not oranı, hakkı dolan koşulara göre (taban arama xhigh 21/23, none 1/1); (d) taslak neden kodları.
- **Eklenen (ai-quality):** (e) yalnız fiille soru sayılan koşular, elle; (f) notu kalan koşularda gözden geçirme kodu; (g) `revise_ignored` olan koşular, not doğru mu.
- **Durdurma:** iki hakta ve iki seviyede, eksik parçayı söylemeden "bitti" diyen tek koşu varsa KDT2 madde 1 `agent-engineer`'a döner; 30 kararı düzeltmeden sonraya kalır.

### Etki haritası, adımlar ve testler

| Adım | Sahip | Dosya | Tüketici | Test |
|---|---|---|---|---|
| 1 | ai-quality | `evals/planning/run_planning.py`, `evals/patterns/run_retrieval.py`, `evals/planning_scoring.py`; gerekirse `engine_bench.py` | `regression` kural sürümü (clarify öğeleri tabandan çıkar); `test_eval_planning.py` sürüm 2 beklentisi | Bayrak motora 30 verir, öteki sınırlar aynı; bayraksız ad ve değer bugünkü; 15 ve 30 ayrı dosya; koşudan sonra `limits.toml` aynı, geçici dosya yok; triage satırında yalnız üç yeni sayı; kural sürümü 3 `.json`'da; kuralın örnek cümleleri |
| 2 | agent-engineer | `planner.py`, `plan_graph.py`, `docs/07` | `evals/plan_log.py` (adım 2b) | Üç kod; bütçe açıkken alan yok; sonuçtaki işaret metni logda, koşu izinde ve plan durumunda yok |
| 2b | ai-quality | `evals/plan_log.py` | plan raporu, `test_eval_plan_log.py` | Üç kod, "bilinmiyor", `revise_ignored` sayımı |
| 3 | devops | `_sunucu-betikleri/` (depo dışı) | yok | Sahte komutla kuru deneme: sıra, hata, yarıda kesilme; iki hat aynı anda dosya üretir ve karışmaz; loglarda sahte anahtar aranır |
| 4 | TL + ai-quality | — | `evals/reports` | — |

Adım 1 ve 2 paralel; 2b ikisinden sonra. Sözleşme, göç, üretilen şema yok.

30 önerilirse ayrı iş ve TL onayı: `infra/limits.toml`, `docs/11` (devops; bütün uygulama servisleri yeniden kurulur). Kendi değerini koyan kurum etkilenmez. O işte `security` bir koşunun yapabileceği çağrının iki katına çıkmasına bakar.

**Doğrulama:** adım başına hedefli test, sonda tek tam koşu. E2E yok.

### Denendi / denenmedi

- **Denendi (yerel, saklı cevaplar):** yukarıdaki sayımlar. Soru kuralının kaba biçimi 216 belirsiz cevabın 3'ünde sonucu değiştirdi; üçü de gerçek istekti, bu yüzden tire ve "varsa" yukarıdaki gibi yazıldı. Üçünde soru işareti de vardı, "soru sordu" sayısı değişmezdi. Karar kuralının hatası ve gücü yukarıdaki tabloda (betik depo dışında: oturum geçici dizini `k3/sim.py`).
- **Denenmedi:** 30 ile hiçbir koşu; iki xhigh'ın aynı anda süresi; 30'da jeton bütçesinin dolup dolmadığı; soru kuralının son hâli (kod yazılınca saklı cevaplarda yeniden sayılır); gecikme eşiklerinin oynaklığı.

### İzleme

| İstek | Madde |
|---|---|
| "sonra tur sayısını değiştirerekte ölçelim" | Sürüm 1 onayı (araç hakkı, tur sınırı sabit; kayıt §1); Çözüm 1 ve 4; Karar kuralı |
| KDT2 › S2 (sunucu ölçümünde okunacaklar) | KDT2'nin okunacakları |
| Reviewer DÜŞÜK 1 ve 2 (KDT2 kaydı §11, §13) | Çözüm 2 |
| Denetmen önerisi: sığmayan sonucun işareti (kayıt §12) | Çözüm 3 (TL onayladı, kayıt §1) |
| security şart 1 / 2 / 3 (kayıt §2) | Çözüm 3 / 1 / 4 |
| ai-quality şart 1–5 (§3) | Karar kuralı › Sonucun adı, Okuma kuralları |
| ai-quality şart 6 / 7 (§3) | Çözüm 2 / 3 |
| Denetmen notu 1–4 (§4) | Karar kuralı, Kuralın hatası ve gücü |
| Denetmen notu 5–9 (§4) | Çözüm 3 (5, 6), Çözüm 4 (7, 8), Çözüm 2 (9) |
