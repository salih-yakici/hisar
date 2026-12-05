KARAR: ŞARTLI. Kabul eşiklerini, TL'nin "BGD eşikleri (Önerilen)" kararıyla birlikte onaylıyorum. Eşiklerin hiçbirini değiştirmiyorum. Yalnız aşağıdaki beş şart S2 başlamadan önce kayda ya da S2/S5 komut metnine girmeli. Bu şartlarla birlikte veto yok.

İncelenen: plan `docs/planlar/Q4.md` sürüm 2, wt-q4 HEAD 99e306e6. Dosya yazmadım, ölçüm koşmadım.

## Doğrulananlar
- **Make hedefleri:** tablodaki hedeflerin hepsi `infra/Makefile`'da var. Satırları: eval-patterns :200 (`path=engine`), eval-skills :215, eval-compaction :206, eval-harness :197, eval-tool-design :218, eval-assistant :188, eval-retrieval :203, eval-fabrication :212, eval-voice-outcome :191, gpu-smoke :473, gpu-check :510.
- **r değerleri ve tabanlar tutarlı:**
  - compaction r=6: tek özet tutma senaryosunda 12 olgu ×6 = 72; 4 geri dönüş senaryosu ×6 = 24.
  - patterns: 14 senaryo × varsayılan r=2 = 28 (KY tabanı da tekrar 2).
  - skills: 9 × varsayılan r=3 = 27; 4 × 3 = 12.
  - harness: 45 soru × r=3 × 2 kip.
  - tool-design: 6 senaryo × r=3.
- **Bağlam tetikleri:** jeton tahmini karakterden yapılıyor (`token_budget.py` `count_tokens_approximately`, compaction `CHARS_PER_TOKEN`). Kesme/özet tetikleri tokenizer'dan bağımsız, bağlam da 65536'da kalıyor. Sıkıştırma ölçümü iki model arasında karşılaştırılabilir.
- **Yedek model:** vLLM'de yedek model iki yapılandırmada da yok. Harness'in "yedek model" kalemi aynı yapıda kalıyor.

## Şartlar (S2'den önce)

**1. [YÜKSEK] Raporlar üzerine yazılır; planın "q4-taban" adı betiklerde yok**
- Dosya: `evals/compaction/run_eval.py:406`, `harness/run_eval.py:252`, `patterns/run_eval.py:401`, `run_skills.py:127`, `run_tool_design.py:221`, `run_fabrication.py:177`, `run_retrieval.py:264`, `voice_outcome/run_outcome.py:187`, `assistants/run_eval.py:260`.
- Sorun:
  - Raporun adı sabit: `<tarih>-<ölçüm>.md`. Ek ad seçeneği yok.
  - S2 ile S5 aynı gün koşarsa S5 tabanı siler. BGD'de tam bu oldu: `BGD.md:110` "kayıp (rapor üzerine yazıldı)".
  - Raporlar depo içinde, izlenmeyen dosya olarak kalıyor. Bu yüzden S4'teki "`git status` temiz" kontrolü de geçmez.
- Çözüm: S2 ve S5'te her koşudan hemen sonra rapor depo dışına taşınsın. Örnek: `mv evals/reports/<tarih>-compaction.md ~/q4-raporlar/<tarih>-compaction-q4-taban.md`; S5'te ek ad `-q4-qwen4`. Bunu yalnızca betiklerin bastığı yol ve ad ile yapabiliriz. Betik değişikliği gerekmez.

**2. [ORTA] Birden çok ölçütü olan satırlarda "≥ taban" belirsiz**
- Sorun: harness, araç tasarımı ve şablon raporlarında birden çok ölçüt var. Bazılarında düşük değer iyi. Hangi sütunun kapı olduğu yazılı değil.
- Çözüm: onay kaydında kapı sütunları şöyle sabitlensin (eşik değişmez):
  - **Harness, korumalı kip:**
    - "Kullanıcıya boş cevap" ≤ taban
    - "Kullanıcıya sahte dosya bağlantısı" ≤ taban
    - "Beklenen araç çağrıldı" ≥ taban
  - **Araç tasarımı:** senaryoların "Geçti" toplamı (/18) ≥ taban. "Şemaya uymayan çağrı" bilgi amaçlı, çünkü paydası çağrı sayısıyla değişir.
  - **Şablon (hr-policy):**
    - genel başarı ≥ taban
    - kapsam dışında uydurmama ≥ taban
    - "Aramadan cevap" ≤ taban
    - iki koşu aynı arama kipinde olmalı (rapor adındaki `-<mode>`)
  - "Tek kalemde taban − 1 → TL" notundaki "kalem" bu sütunlardır.

**3. [ORTA] Token/sn iki model arasında aynı birim değil**
- Sorun:
  - Qwen4 kendi tokenizer'ını kullanıyor (`tokenization_qwen4.Qwen4Tokenizer`, `tiktoken.model`; denetmen doğruladı).
  - `gpu/smoke.py` hızı `completion_tokens / süre` olarak ölçüyor.
  - Aynı Türkçe metin farklı sayıda jetona bölünürse "token/sn ≥ taban" hızı yön bilinmeden şişirir ya da düşürür.
- Çözüm:
  - S2 ve S4'te aynı Türkçe referans paragrafı her modelin vLLM `/tokenize` ucuna gönderilsin. Örnek: `curl -s http://<HOST_IP>:8001/tokenize -H "Authorization: Bearer $VLLM_API_KEY" -d '{"model":"<ad>","prompt":"<paragraf>"}'`. Buradan karakter/jeton oranı alınır.
  - Kabul, karakter/sn'ye çevrilmiş ortancayla karşılaştırılsın. Token/sn yanında bilgi olarak yazılsın.
  - Eşik ("≥ taban") ve komut aynı kalıyor. Türünü (B ya da C) yönetici belirler.

**4. [ORTA] Özet tutma ≥ 66/72, BGD planının eşiği değil**
- Dosya: `docs/planlar/Q4.md:107, 551`; `docs/planlar/BGD.md:168`; `docs/denetim/2026-12-05-bgd-kabul.md:20`.
- Sorun: BGD'nin hedefi 72/72 idi, "kullanıcının koşulları" türünde en çok 1 kayıpla. 66/72, %60 dalında TL kararıyla kabul edilmiş istisna değer. Plan bunu "BGD mutlak kabul eşiği" diye sunuyor.
- Değerlendirme: 66/72 TL'nin bir kez kabul ettiği kalite seviyesi; eşik olarak savunulabilir, onaylıyorum.
- Çözüm: kayıtta ve plan metninde açıkça yazılsın: "66/72 = BGD sürüm 6'da TL kararıyla kabul edilen seviye; BGD hedefi 72/72'ydi". Rapordaki türe göre kayıp kırılımı ("Kaybolan olgular") TL'ye bilgi olarak verilsin.

**5. [DÜŞÜK] Bağlam sıkıştırmada "doğru" paydası tanımlı değil**
- Sorun: raporda iki oran var. "toplam" satırı 24 koşunun hepsini sayıyor. "Geçerli koşularda doğru" satırında payda daha küçük.
- Çözüm: kabul toplam satırından okunsun, yani geçersiz koşu doğru sayılmaz. Geçerli < 24/24 ise TL'ye rapor edilsin.

## Öneriler (karar etkilemez)
- **r açık yazılsın:** `make eval-patterns path=engine r=2` ve `make eval-skills r=3`. Taban bu tekrar sayılarıyla ölçüldü; varsayılan değişirse taban kayar.
- **gpu-smoke'un yeri:** uygulama sunucusunda değil, GPU sunucusunda koşar. Uygulama sunucusunda `.env.gpu` yok; host 127.0.0.1'e düşer ve VLLM anahtarı olmaz. Komutlar:
  - S2: `cd ~/hisar/infra && make gpu-smoke m="qwen3.8-27b"`
  - S4: `cd ~/hisar-q4/infra && make gpu-smoke m="qwen4-35b-a3b"`
  - Tablonun "komutlar uygulama sunucusunda" başlığı bu satır için düzeltilmeli.
- **TTFT:** Grafana GPU panosunda yalnızca p95 paneli var (`build_dashboards.py:197`). p50 için Explore'da `histogram_quantile(0.5, …)` gerekir.
- **Taban kaynağı:** 28/28 ve 27/27, BGD %60 dalındaki ölçümden geliyor; Qwen 3.8 main'de yeniden koşulmadı. Eşik katı ve mutlak olduğu için sorun değil. Yine de S2'de Qwen 3.8 ile bir kez koşulursa, Qwen4'te 27/28 çıkarsa bunun gürültü mü gerileme mi olduğu okunabilir.
- **Ön koşullar:** S2'ye `make eval-setup` / `EVAL_API_KEY` ve voice-outcome için ölçüm kurumunda `voice_call_analysis` ön koşulu yazılsın.
- **Koruma farkı:** taban koşuları koruma açıkken, Qwen4 koşuları koruma kapalıyken yapılacak. Asistan ve görüşme ölçümleri genel API'den geçiyor. Etkisi büyük olasılıkla ihmal edilebilir, ama raporda bir cümleyle belirtilmeli.
- **Görüşme sonucu (`eval-voice-outcome`):** yargısız bir ölçüm, yine de "bilgi" olarak kalması doğru. GS K7 eşiği henüz yok, set tek koşuda 46 alan. Tabloya bu gerekçe yazılsın. Alan doğruluğu tabanın altına düşerse TL'ye rapor edilsin.
- **Yargıçlı raporlardaki yargısız sütunlar:** fabrication raporunda "yasak ifade", "bilgi korundu" ve "taslak yazıldı"; retrieval raporunda arama kararı sütunları yargısız. Bilgi olarak kalsınlar, ama TL ile okunsunlar. "Yasak ifade" artarsa TL'ye rapor edilsin. Fabrication raporu cevap metinlerini de içeriyor; "raporlar TL ile okunur" notu fabrication satırına da eklensin.

## Yargıçlı ölçümler bilgi amaçlı kalmalı mı: evet, doğru
- **Etki ayrıştırılamaz:** `judge` rolü de Qwen4'e geçiyor. Cevaplayan ile yargıç aynı anda değişince puan farkının hangisinden geldiği ayrılamaz.
- **İki koşulda da öz-yargı var:**
  - `run_fabrication.py` yargıç olarak doğrudan strong modeli kullanıyor ("Yargıç aynı model").
  - `run_retrieval.py` `judge` rolünü kullanıyor; tabanda da denemede de bu rol strong ile aynı model.
  - Modelin kendi cevabını kayırma eğilimi modele göre değişir.
- **Kalibrasyon yok:** Qwen4 yargıcı kalibre edilmedi. Kuralımız 50 örnekte insanla en az %85 örtüşme istiyor; kalibre edilmemiş yargıç kapı olamaz.
- **Sabit yargıç yok:** Qwen 3.8 sabit yargıç olarak tutulamıyor, çünkü GPU yeri boşaltılıyor.
- **Ayrı bulgu değil:** plan kurumların kendi değerlendirme puanlarının etkilendiğini zaten duyuru cümlesiyle ele alıyor.

Koşulan testler: koşulmadı (ölçüm sunucuda, TL koşar; inceleme yalnızca okuma ve `git grep`).
Doğrulanamayan risk: Qwen4 tokenizer'ının Türkçe karakter/jeton oranı bilinmiyor; 3. şart karşılanmazsa hız kabulü iki yönde de yanıltabilir. hr-policy ve voice-outcome tek koşu olduğu için gürültülü; taban − 1 sonucunda karar TL'nin.

İlgili yollar:
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/planlar/Q4.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/infra/Makefile
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/infra/gpu/smoke.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/evals/compaction/run_eval.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/planlar/BGD.md
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-q4/docs/denetim/2026-12-05-bgd-kabul.md
