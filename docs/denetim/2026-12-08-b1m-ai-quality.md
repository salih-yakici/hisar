# B1M — ai-quality veto alanı onayı (§11), 2026-12-08

Plan: docs/planlar/B1M.md @ 4ddf2997 (sürüm 2). Kaynak: ai-quality çıktısı, aynen.

KARAR: DEĞİŞİKLİKLE ONAY

Bulgular:

[YÜKSEK] Tekrar kuralının "aynı senaryo iki turda da ıskalarsa TL'ye" maddesi her koşuda kendiliğinden tetiklenir.
Dosya: evals/patterns/scenarios.yaml:39
Sorun: karar-mevzuat senaryosunun puanlayıcı kelime listesinde "uymamaktadır" hâlâ yok. Q4'teki takip kapanmamış; listede yalnızca "uymuyor, uyumsuz, aykırı, uygun değil, aşıyor, aşmaktadır, uyum sağlamıyor" var. Q4'te bu senaryo iki tekrarda da bu yüzden kaldı (0/2). Model ve örnekleme aynı olduğu için bu ıska belirlenimsel olarak tekrarlanacak. Sonuç iki yönlü:
- 26/28'in altına düşüldüğünde kural her seferinde TL'ye gider.
- Daha önemlisi, ham 26/28 karşılaştırması iki gerçek ıskayı geçer sayar. Q4'te gerçek ıska yalnızca bir koşuydu (uzun-bulten-envanter). Örneğin karar-mevzuat bu kez "uymuyor" yazarsa ve iki başka senaryo kalırsa, sonuç yine 26/28 olur ama gerçek ıska Q4'ün iki katıdır. Gerileme gizlenir (§11, §13 RAG gerileme ilkesi).
Çözüm: puanlayıcı ıskası ayrı sayılır, kabul düzeltilmiş skora göre verilir. Bağlayıcı metin aşağıda. Puanlayıcıyı düzeltmek bu planın kapsamı değil (Q4 takibi); düzeltilirse taban yeniden kurulur.

[ORTA] Uzun görev satırında bağlam hatası denetlenmiyor.
Dosya: evals/patterns_report.py:60
Sorun: Bu değişikliğin doğrudan dokunduğu davranış bağlam sınırı. Raporun uzun görev tablosunda "Hata (context_too_long vb.)" sütunu var, plan yalnızca `max_call_tokens` sütununu bilgi olarak okuyor.
Çözüm: hata sütunu 0 olmak zorunda (bağlayıcı).

[ORTA] `room` 100000 değeri servislerin yeniden başladığını kanıtlamaz.
Dosya: evals/patterns/run_eval.py:356
Sorun: `room` değeri, betiğin depo kopyasındaki `models.toml`'dan hesaplanıyor. Q4 S3'teki eski inode sorunu (konteynerlerin eski dosyayı görmesi) bu sayıdan görünmez.
Çözüm: `room` ≠ 100000 ise ölçüm geçersizdir. `room` = 100000 olması ise servis tarafını kanıtlamaz; bunu kabul 5'teki panel ve `GET /models` satırları kanıtlar. Ölçüm S3 doğrulandıktan sonra koşulur.

## Bağlayıcı metin

B1M S4 — ai-quality bağlayıcı eşik ve tekrar kuralı (plan metnindeki S4 iş biçimi satırının ve tekrar kuralının yerine geçer)

1. Duman ve hız: `make gpu-smoke m=qwen4-35b-a3b` ×5; beş koşunun beşi de geçer. Ortanca token/sn kayda yazılır.
   Ortanca < 263 (Q4 292'nin −%10'u) ise TL'ye, karar TL'nin.

2. Uzun istek (K3): S2 `vllm bench serve` (girdi 1.040.000, çıktı 16, tek istek), sessiz saatte. Kabul: istek hatasız
   tamamlanır, ardından `RestartCount` 0 ve `make gpu-check` SAĞLIKLI. İlk jetona süre ve tamamlanma süresi bilgi.
   Araç imajda yoksa deneme atlanır ve TL'ye bildirilir (yerine kod yazılmaz); istek hata verirse kabul 4 geçmez,
   TL'ye (K1 alternatifi).

3. İş biçimi gerileme denetimi: `make eval-patterns path=engine r=2`, S3 doğrulandıktan sonra (panel ve `GET /models`
   1.048.576). Rapordaki `room` 100000 değilse ölçüm geçersizdir; neden giderilip yeniden koşulur.
   a) Ham skor (x/28) kayda yazılır. Tablo eşiği 28/28 değişmez.
   b) Puanlayıcı ıskası: karar-mevzuat koşusu yalnızca şu durumda ıska sayılmaz: `missing_facts` yalnızca üçüncü grup
      (uyumsuzluk kelimesi), `forbidden`, `missing_tools`, `missing_args` boş, `order_ok` doğru, cevapta "30" ve "90" var
      ve cevap uyumsuzluğu başka bir sözcükle söylüyor (Q4: "uymamaktadır"). Başka her ıska gerçek ıskadır.
      Düzeltilmiş skor = ham skor + puanlayıcı ıskası sayısı.
   c) Geçer: düzeltilmiş skor ≥ 27/28 (Q4 düzeltilmiş değeri: 26/28 ham + karar-mevzuat 2 puanlayıcı ıskası = 28/28,
      eksi uzun-bulten-envanter 1 gerçek ıska = 27/28; Qwen 3.8 tabanı da 27/28).
   d) Koşulsuz TL'ye (sayıdan bağımsız): herhangi bir koşuda yasak araç (`forbidden`) ihlali; uzun görev tablosunda
      "Hata (context_too_long vb.)" > 0; uzun görevde herhangi bir `max_call_tokens` > 39.558 (ölçüm değişmeyen bölgede
      değildir, gerileme denetimi geçersiz).
   e) Tekrar kuralı: düzeltilmiş skor ≤ 26/28 ise aynı komut bir kez daha `r=2` ile koşulur (toplam 4 tekrar, 56 koşu).
      İki turun düzeltilmiş toplamı ≥ 53/56 ise oynaklık sayılır, bilgi olarak yazılır, geçer. Şu durumlardan biri varsa
      TL'ye, karar TL'nin:
      - düzeltilmiş toplam ≤ 52/56;
      - karar-mevzuat ve uzun-bulten-envanter dışında, Q4'te 2/2 geçen bir senaryonun iki turda da (her turda en az
        birer) ıskalaması;
      - herhangi bir senaryonun 4 koşunun 3'ünde ya da 4'ünde ıskalaması.
      Tekrar bir kez yapılır; üçüncü tur yok.
   f) Bilgi satırları: uzun görev `max_call_tokens` (beklenen ≤ ~2.300; Q4 ve AM ölçümüyle karşılaştırılır), uzun
      sohbet "hatırladı", koşu süresi. Kayda gerçek ıskaların senaryo adı, nedeni (sıra / yasak araç / eksik araç /
      eksik argüman / eksik bilgi) ve kök neden tahmini yazılır.

4. Puanlayıcı listesi bu ölçümden önce düzeltilirse (Q4 takibi) 3b kalkar; karşılaştırma tabanı 27/28 olur ve aynı
   model üzerinde düzeltilmiş puanlayıcıyla Q4 eşdeğeri koşu kaydı gerekir (yeni ai-quality kaydı).

Kabul 6 için metin: "6. `eval-patterns path=engine r=2` gerileme denetimi (değişmeyen bölge; 39.558 üstünü ölçmez); geçme, koşulsuz TL ve tekrar kuralı `docs/denetim/2026-12-08-b1m-ai-quality.md` madde 3'e göre. Tablo eşiği 28/28 değişmez."

Bu değişiklik plandaki kuraldan sıkıdır, gevşek değildir. Ham 26/28 ancak iki ıskanın ikisi de karar-mevzuat puanlayıcı ıskasıysa geçer. Eşik tabanı Q4 kabul kaydındaki değerdir; yeni bir taban koşusu gerekmez.

## Üretim izlemesi — "TL'ye gider" (bağlayıcı)

Okuma penceresi: dağıtımdan önceki 7 gün (Ö) ve sonraki 7 gün (S). Her satırda iki dönemin mutlak değeri kayda yazılır. İçerik okunmaz (§7.7). Tek koşu incelemesinde yalnızca şu alanlar okunur: `context_tokens`, durum, süre, araç sayısı, kanal.

| Ne | TL'ye gider (bağlayıcı) |
|---|---|
| Asistan başına ortalama `avg_context_tokens` | S'de ≥ 20 koşusu olan herhangi bir asistanda: ortalama > 39.558, ya da ortalama S/Ö ≥ 1,5× |
| Tek koşunun girdisi (task, api, voice kanalları ayrı) | Kanal başına S'nin en yeni 20 koşusu (azsa hepsi) okunur; `context_tokens` > 39.558 olan ≥ 1 koşu → adet, asistan, kanal, durum ve süreyle TL'ye. Bu koşulardan herhangi biri hatalıysa ayrıca işaretlenir |
| Bağlam hatası ("Bağlam sınırı" kategorisi) | Ö'de 0 ise S'de ≥ 1; Ö'de > 0 ise S ≥ 2 × Ö ve S ≥ 3 |
| İlk jetona süre p95 (Grafana › GPU, strong) | S'nin herhangi bir gününün p95'i > Ö 7 gün p95'i × 1,5 |
| KV önbellek doluluğu | S'de `VllmKvCacheFull` uyarısı (> %90, 5 dk) ≥ 1 kez ateşlenirse (Ö'de ateşlenmediyse), ya da S'deki ateşlenme sayısı > Ö'dekinin 2 katı; `VllmQueueDeep` (> 50, 2 dk) ≥ 1 kez ateşlenirse |
| Girdi token'ı ve harcama (kurum başına) | Bilgi; ancak bir kurumda S/Ö girdi token'ı ≥ 2× iken koşu ya da istek sayısı artışı < 1,2× ise (istek başına girdi büyümesi) TL'ye |

Dayanak: 39.558 ölçülen bölgenin üst sınırı; p95 için 1,5× denetmen önerisi; KV ve kuyruk eşikleri `infra/observability/prometheus/rules/gpu.yml` uyarıları (docs/08); 20 koşu sınırı az örnekli asistanda ortalamanın oynamasını süzer. Önerilen varsayılan; ilk okuma kayda girince kalibre edilir.

Doğrulanamayan riskler (ai-quality):
- Q4'teki uzun-bulten-envanter ıskasının nedeni (yasak araç mı, eksik bilgi mi) Q4 kaydında yok; rapor sunucuda (`~/q4-raporlar/*-q4-qwen4.md`). Koşudan önce doğrulanmalı.
- Analitik › Koşular ekranında `context_tokens`'a göre sıralama olup olmadığı doğrulanmadı; "en yeni 20 koşu" 39.558 üstü seyrek koşuları kaçırabilir.
- 39.558 – 100.000 bölgesinde kalite ölçülmedi (TL kararı (a), kayıtlı risk).
