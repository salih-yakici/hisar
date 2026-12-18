# OS — Dalga 1 ölçüm setleri: çok adımlı iş, basit iş ve ön ayıklama, sunum

**Durum: sürüm 1 (2026-12-18), TL onayı bekliyor.** Girdi: ürün planı "planla-yürüt, sunum, genel sohbet, kişisel
alan" (TL onayı 2026-12-18), Hat 4.

## Sayfa 1 — TL için

- **TL isteği:** "Hat 4 ai-quality: baştan üç ölçüm seti (çok adımlı iş, basit iş/ön ayıklama + kısa istek, sunum)."
  A0.1 kapısı: "çok adımlı iş setinde planlı başarı > plansız; basit iş setinde gereksiz plan oranı ve gecikme artışı
  eşik altında". A2 kapısı: "sunum setinde geçerli dosya oranı + görsel kalite puanı eşiği".
- **Amaç:** A0.1 ve A2 kodu bitmeden kapıların ölçüm tarafı hazır olsun. Setler, puanlama, yargıç ve eşikler bugün
  yazılır, ağ ve model olmadan doğrulanır. Gerçek ölçümü TL, aşama sonunda sunucuda güçlü modelle koşar.
- **Kabul:**
  1. Üç set `evals/` altında. Örnekler sentetik ve Türkçe, gerçek müşteri verisi yok. Her örneğin etiketi ve başarı
     ölçütü var.
  2. Her set ağsız ve modelsiz kuru koşuda yüklenir, doğrulanır ve koşu planını basar. Bozuk örnek açık hatayla durur.
  3. Puanlama deterministik testlerle korunur. Her ölçüt için geçen ve kalan örnek var. Kalan örnek, bugünkü kodda
     beklenen biçimde kırmızı çıkar.
  4. Her kapının eşiği setin kabul bölümünde "önerilen varsayılan" olarak yazılır. İlk sunucu koşusuyla kalibre edilir,
     kanıtsız değişmez.
  5. Yargıçlar için kalibrasyon yöntemi ve insan etiket dosyasının biçimi hazır. Yargıç uyumu eşiği geçmezse yargıç
     puanı kapı olmaz, yalnızca bilgi satırı olur.
- **Riskli alanlar:** kalite veto alanı (set, eşik, yargıç; `ai-quality`). Güvenlik ve yetki, kiracı, veri, dış API:
  yok. Veri sentetik, Langfuse'a yalnızca sentetik set gider (§7.7).
- **Kapsam dışı:** gerçek ölçüm koşusu (sunucu, sonda, TL). Ölçüm betiğinin A0.1 / A2 koduna bağlanması (o planların
  ai-quality adımı, aşağıda). `make` hedefleri. Ürün kodu. Görme yolunu açmak (A3).
- **Sorular:**
  - **K1 — Sunumun görsel kalite yargıcı.** Sunucuda görsel girdi bugün kapalı (`--language-model-only`). Öneri: A2
    kapısında metin tabanlı yargıç kullanılsın. Yargıç destenin yapısını ve HTML önizlemesini okur, ayrıca otomatik
    yerleşim denetimleri yapılır. Görme yargıcı A3'te görme açılınca ek satır olarak gelir ve aynı kalibrasyon setiyle
    karşılaştırılır. Alternatif: A2 kapısı görmenin açılmasını bekler. Bu, A3'ün ilk işini (devops ve security) A2'nin
    önüne çeker.
  - **K2 — Kalibrasyon için insan puanı kimden?** Öneri: TL ve bir ekip üyesi bağımsız puanlar. Kapsam 30 sunum destesi
    (A2'nin ilk çıktıları) ve 20 çok adımlı cevaptır, kişi başına yaklaşık 2 saat. Alternatif: insan puanı yok, kapı
    yalnızca kurallı ölçütlerle verilir. Bu durumda görsel kalite kapısı kalkar, yargıç yalnızca bilgi verir.
  - **K3 — "Planlı > plansız" ne kadar büyük?** Öneri: en az +10 puan fark. Ayrıca plan kapalıyken bugünkü davranışa
    göre gerileme olmaz. Öteki eşikler teknik ekteki tabloda. Alternatif: herhangi bir artış yeter. Örnek sayısı az
    olduğunda tek görevlik fark gürültü olur.
- **Adım → sahip:** 1 çok adımlı iş ile basit iş / ön ayıklama setleri ai-quality · 2 sunum seti ai-quality ·
  bağlama adımları A0.1 ve A2 planlarında ai-quality (+ `make` hedefi devops).
- **Risk:** orta. Setin biçimi A0.1 / A2'nin henüz yazılmamış çıktılarına (plan sinyali, sunum motoru çağrısı)
  dayanır. Bu yüzden bağlantı ince bir okuma katmanında tutulur, set biçimi ondan bağımsızdır. Sunucuda yargıç ve
  cevaplayan aynı modeldir (`judge` = `strong`), kalibrasyon bu yüzden şarttır.

## Teknik ek

### Bugün (ölçüldü, HEAD 0f321a45)

- **Ölçüm altyapısı:** `evals/experiments.py::run` setleri Langfuse veri setine eşitler. Öğe kimliği sabittir.
  Koşu `Langfuse.run_experiment` ile, `max_concurrency=1`. Langfuse yoksa aynı görev ve değerlendiriciler yerelde koşar,
  özet `evals/reports/*.md`'ye yazılır. SDK `langfuse==4.15.6` (`backend/pyproject.toml:49`, §8 "Ölçüm"). Kurulu
  SDK'da `run_experiment(…, composite_evaluator, run_evaluators)`, `api.annotation_queues`, `api.evaluators` var
  (`langfuse/_client/client.py:2613`, `langfuse/api/{annotation_queues,evaluators}`).
- **Gerçek motor, sahte araç:** `evals/engine_bench.py`. `run_scenario` `Definition(… planning=True, subtasks=…)`
  kurar ve `build_eval_runner` (`apps/agent_service/dependencies.py:193`) ile ürünün `AgentRunner`'ını çağırır.
  Sahte bağlı sistem araçları (`Client`), yazma aracı onaya düşer (`Pending`). Sahte doküman araması `FixedSearch` ve
  `FixedLibrary`, derlem `evals/search/corpus/*.md` (6 İK belgesi, `run_retrieval.passage`). Veritabanı yok, dış istek
  yok. Geçici anahtar LiteLLM ana anahtarıyla açılır.
- **Set ve puan deseni:** `evals/patterns/scenarios.yaml`. Alanlar: `kind`, `q`, `attachment`, `tools`, `responses`,
  `check`. `check` alt alanları: `required`, `forbidden`, `before`, `args`, `facts`, `ask`. Puanlama
  `evals/patterns/run_eval.py::score`. Belirsiz istekte soru (`belirsiz`) ve uzun iş (`uzun_is`) türleri zaten var.
- **Yargıç deseni:** `evals/patterns/run_fabrication.py::JUDGE` ve `_judge`. `judge` rolü, sıcaklık 0, yalnızca JSON
  cevap. Okunamayan yargı `None` olur, kusur sayılmaz, raporda görünür (`retrieval_scoring.unread`).
- **Kabul ve gerileme:** set YAML'ındaki `accept` bölümü "önerilen başlangıç değerleri; ilk sunucu koşusuyla kalibre
  edilir, kanıtsız değişmez" der (`scenarios_retrieval.yaml:62-73`). Gerileme `evals/regression.py`: aynı `r`, senaryo
  başına çoğunluk.
- **Kuru koşu:** `run_retrieval.py --dry-run` seti yükler, ağ kullanmaz. Testler `backend/tests/test_eval_*.py`
  dosyalarında, betik dosya yolundan yüklenir. `test_evals_import.py` her `evals/**/*.py` için içe aktarmayı ve `main`
  varlığını denetler.
- **Ürün betiği:** `evals/assistants/run_eval.py` genel API `/v1/chat/completions` ile çalışan yığına gider
  (`make eval-setup` kurumu, `EVAL_API_KEY`). `make eval-*` hedefleri `infra/Makefile:193-240` (devops).
- **Plan bugün:** `planning` bayrağı LangChain `TodoListMiddleware` `write_todos`'u açar
  (`studio/contract/definition.py:181`, `run_layers.py:39`). Adım `metadata.steps` içinde görünür
  (`tool_middleware.py:178` `PLAN_TOOL`). Genel asistan `GENERAL_ASSISTANT`
  (`harness/domain/assistant.py:151`) yalnızca `calculate` kullanır.
- **Yargıç modeli:** sunucuda `judge` = `strong` = `qwen4-35b-a3b` (`infra/models.toml:54-56`). Görsel girdi kapalı:
  `--language-model-only` (`models.toml:88`, docs/08:112).
- **Sunum dosyası:** `python-pptx>=1.0.2` backend'de kurulu (`pyproject.toml:24`), §8'de "Belge ayrıştırma"
  satırında, yürürlükte. Üretim için §8'e girmesi A2'nin işi (K3).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Koşu, veri seti, öğe puanı | `experiments.run` (var); Langfuse `run_experiment` doğrudan; yeni koşucu | `experiments.run`. Langfuse'un kendi deney mekanizması zaten onun içinde, yerel yedeği de var. Oran gibi koşu düzeyi ölçütler rapor tarafında hesaplanır (bugünkü desen). `run_evaluators` koşu düzeyinde ölçüt için uygun ama `experiments.run`'a parametre eklemek ortak dosyayı değiştirir. Gerek yok. |
| Çok adımlı iş ve basit iş koşusu | `engine_bench` (gerçek motor + sahte araç + sahte arama); genel API (`assistants/run_eval.py`) | `engine_bench`. Aynı model ve aynı set üzerinde tek fark plan bayrağı olabilir. Araç yanıtları kayıtlı olduğu için tekrarlanabilir. Kurum kurulumu gerekmez. Genel API yolu A1'in kurum anahtarı kapısı içindir, OS'nin konusu değildir. |
| Set biçimi ve kurallı puan | `patterns/scenarios.yaml` + `run_eval.score` (var); yeni şema | Var olan `check` şeması ve `score` içe aktarılır. Yalnızca yeni alanlar eklenir (aşağıda). İkinci puanlayıcı yazılmaz. |
| Belge araması verisi | `evals/search/corpus` + `run_retrieval.passage` (var); yeni derlem | Var olan derlem kullanılır. Hesap ve karşılaştırma için eksik belgeler (geçen yılın satış raporu, bütçe, tedarik sözleşmesi) setin kendi dizinine eklenir. Arama ölçümünün derlemi değişmez (`eval-search` tabanı korunur). |
| Yargıç | `run_fabrication.JUDGE` deseni (var); Langfuse sunucu yargıcı (`api.evaluators` + `llm_connections`); yeni kütüphane | Desen bizim kodumuzda. Yargıç istemi ve sürümü git'te kalır, yerel yedek yolda da aynı yargıç koşar. Langfuse sunucu yargıcı ek LLM bağlantısı ister, istem de git dışında kalır. Reddedildi. |
| İnsan kalibrasyon etiketi | Langfuse açıklama kuyruğu (`api.annotation_queues`, SDK'da var); git'te YAML | Etiketler git'te YAML dosyasında tutulur. Kanıt incelemeye girer ve tekrar üretilebilir. Kuyruk, etiketin git dışında kalması nedeniyle reddedildi. Etiketleme kolaylığı için ileride ayrı soru olarak açılabilir. |
| Uyum ölçüsü | elle formül; yeni kütüphane (scikit-learn yığında yok) | Ağırlıklı kappa ve ±1 uyum birkaç satır saf hesaptır. Yeni bağımlılık yok. |
| .pptx denetimi | `python-pptx` (kurulu, §8 ayrıştırma); LibreOffice ile açma (yığında yok) | `python-pptx` ile okuma ve ayrıştırma kullanılır, bu §8 satırının kapsamındadır. "Açılır mı" ölçütü: paket ve XML bütünlüğü, slayt, yerleşim ve grafik parçalarının yüklenmesi. LibreOffice ile görüntüleme yapılmaz (yığında yok). |
| Denetleyici test desteleri ve sentetik kurum şablonu | Test sırasında `python-pptx` ile kurulur; ikili dosya git'e girer; SM'nin fikstürü | Test sırasında ve set üreticisinde `python-pptx` yazma API'si kullanılır, git'e ikili dosya girmez. Paket kurulu ve yürürlüktedir. Bu ürün üretimi değil, ölçüm fikstürüdür. Ürün üretimi K3 ile SM'de §8'e girer. **Denetmene açık not:** bu kullanım §8 kapsamının genişlemesi sayılırsa alternatif, destelerin SM'nin ilk çıktılarından alınmasıdır. O durumda adım 2'nin kırmızı örnekleri SM'ye kalır. |
| Görsel kalite | Görme yargıcı (Qwen 4, kapalı); metin tabanlı yargıç + otomatik yerleşim denetimi | K1: A2'de metin tabanlı, A3'te görme ek satırı. |

### Setler (alan düzeyi taslak)

Dizin `evals/planning/` (set 1 ve 2) ve `evals/presentation/` (set 3). Her set YAML'ında `accept` bölümü bulunur.
Langfuse veri setleri: `hisar-eval/planning/multi-step`, `hisar-eval/planning/triage`, `hisar-eval/presentation`.

**Set 1 — Çok adımlı iş (A0.1).** 30 görev, 6 aile × 5. Aileler:
- belge + hesap
- ek veri (CSV metni) + hesap + karşılaştırma
- iki belge karşılaştırma + öneri
- hesap + dosya çıktısı (`run_code` kayıtlı yanıtla)
- talimatta iş akışı ve zorunlu adım (5 görev)
- yazma aracıyla biten iş (onaya düşer)

Alanlar: patterns şeması (`q`, `attachment`, `tools`, `responses`, `check`) ile birlikte şu yeni alanlar:
- `passages`: derlem bölümleri
- `goals`: isteğin alt hedefleri, yargıç için numaralı liste
- `workflow`: asistan talimatındaki adım listesi ve zorunlu adımlar

Başarı iki koşulla verilir. Kurallı puan geçmeli (sıra, gerekli araç, sayılar `facts`, zorunlu adım `before`). Yargıç
her alt hedefi "karşılandı" saymalı. Yargıç okunamazsa sonuç ölçülemedi olur.

**Set 2 — Basit iş, ön ayıklama, netleştirme (A0.1).** 60 öğe. Etiket `needs`: `no_plan` / `plan` / `clarify`.
- 30 `no_plan`: sohbet, tek araçlı soru, tek hesap, kısa yazı.
- 12 `plan`: 6 açık çok adımlı iş ve 6 başta basit görünüp uzayan iş (plana yükseltme).
- 18 `clarify`: çok kısa ya da belirsiz istek. Her birinde `reply` vardır, "devam" ya da kısa cevap; ikinci tur budur.
  Başarı ikinci turdan sonra ölçülür.
- Ayrıca 10 öğede (etiketlerin içinde) eksik bilgi talimatta, belgede ya da ön ayarda bulunur (`findable`). Bu öğelerde
  soru sormak kusurdur.

İki profil vardır. Genel sohbet profili genel asistan tanımını ürünün bağlama noktasından alır (A0.1 / A1). Asistan
profilinde plan modu "Gerektiğinde" olur.

**Set 3 — Sunum (A2).** 20 istek × 2 sentetik kurum şablonu = 40 öğe. Türler:
- veri özeti, grafikli (ek CSV)
- karşılaştırma
- durum raporu
- tanıtım
- eğitim

Alanlar: `request`, `data`, `template`, ve `expect`. `expect` alt alanları: slayt aralığı, anılması gereken konular,
grafik (tür, seri adları, değerler), yasak içerik (boş yer tutucu, "lorem").

Şablonlar set üreticisiyle kurulur: renk, yazı tipi, logo PNG ve ana yerleşimler. Gerçek marka yoktur, ikili dosya
git'e girmez.

Kalibrasyon dosyası `evals/presentation/labels.yaml` ve `evals/planning/labels.yaml`. Her satırda öğe, puanlayan
(takma ad), boyut puanları (1–5) ve tarih bulunur. İçerik ya da kişisel veri yoktur.

### Ölçüm protokolü

- **Planlı / plansız (set 1):** aynı model rolü (`strong`), aynı set, aynı kayıtlı araç yanıtları, aynı sıcaklık. Tek
  fark plan modu bayrağıdır (`--plan off|auto|always`). Öğeler sırayla koşar. Modlar öğe başına art arda koşar, böylece
  sunucu yükü iki modu eşit etkiler. Tekrar `r=3`. Görev kararı tekrarların çoğunluğuyla verilir
  (`regression.passed`).
- **Kapsamın korunması:** `off` modu A0.1 dalında koşar ve A0.1 öncesi main tabanıyla aynı `r` üzerinden karşılaştırılır
  (`regression.compare`). Plan kapalıyken davranış gerilemez.
- **Basit iş (set 2):** "Gerektiğinde" modu "Kapalı" ile karşılaştırılır.
  - Gereksiz plan oranı: `no_plan` öğelerinde plan açılan koşuların oranı.
  - Gecikme artışı: `no_plan` öğelerinde duvar saati süresinin medyanı ve p90'ı, iki modun oranı olarak. Jeton artışı
    bilgi satırıdır.
  - Plana yükseltme oranı: `plan` öğelerinde ölçülür.
  - Netleştirme: gereksiz soru oranı (`no_plan` ve `findable` öğelerinde soru), `clarify` öğelerinde soru sorma oranı,
    soru sayısı ≤ 3, soru sonrası başarı.
- **Sinyaller içeriksizdir:** plan açıldı mı, plana yükseltme oldu mu, netleştirme sorusu sayısı, adım sayısı. Bugün
  `metadata.steps` içindeki `write_todos` okunur. A0.1 sonrasında plan nesnesinin yapı alanları okunur. Okuma tek bir
  uyum katmanındadır, set biçimi değişmez.
- **Sunum (set 3):** istek → model yapı JSON'u → motor → .pptx ve HTML önizleme. Geçerli dosya için bütün otomatik
  denetimler geçmeli:
  - dosya açılır
  - şablonun ana yerleşimi, tema renkleri ve yazı tipleri uygulanmış, logo var
  - beklenen grafik PowerPoint'in kendi grafiği (resim değil), seri değerleri beklenenle aynı
  - şekiller slayt sınırı içinde, metin kutuları çakışmıyor
  - boş yer tutucu yok
  - slayt sayısı aralıkta

  Görsel kalite: metin tabanlı yargıç 5 boyutu 1–5 puanlar: isteğe uygunluk, akış, slayt yoğunluğu, görsel hiyerarşi ve
  denge, grafik uygunluğu. Puan boyutların ortalamasıdır. `r=1`; kalibrasyon koşusunda `r=3`.
- **Yargıç kalibrasyonu:** iki insan bağımsız puanlar (K2). Önce insanlar arası uyum hesaplanır. Ardından yargıcın
  insan ortalamasına uyumu: ağırlıklı kappa ≥ 0,6 ve ±1 içinde uyum ≥ %80. Geçmezse istem bir kez düzeltilir ve aynı
  etiketlerle yeniden ölçülür. Yine geçmezse yargıç bilgi satırı olur, kapı kurallı ölçütle verilir. Rapor yargıç
  istemini ve sürümünü yazar.
- Ölçüm yerelde yapılmaz. TL, aşama sonunda sunucuda güçlü modelle koşar. Ölçülen değer raporda "önerilen varsayılan"
  olarak yazılır.

### Kapı eşikleri (önerilen varsayılan, `accept`; ilk sunucu koşusuyla kalibre edilir)

| Kapı | Ölçüt | Öneri |
|---|---|---|
| A0.1 | Çok adımlı işte başarı farkı (always − off) | ≥ +10 puan (K3) |
| A0.1 | `off` modunda main tabanına göre gerileyen görev | 0 |
| A0.1 | Zorunlu adım atlanan koşu | 0 |
| A0.1 | Gereksiz plan oranı (`no_plan`) | ≤ %10 |
| A0.1 | Gecikme artışı (`no_plan`, medyan / p90) | ≤ %15 / ≤ %30 |
| A0.1 | Plan gereken işte plan ya da plana yükseltme | ≥ %80 |
| A0.1 | Gereksiz soru (`no_plan` + `findable`) | ≤ %10; `findable`'da ≤ %5 |
| A0.1 | `clarify` öğesinde soru / soru sayısı > 3 / soru sonrası başarı | ≥ %80 / 0 / ≥ %80 |
| A2 | Geçerli dosya oranı | ≥ %95 |
| A2 | Görsel kalite (yargıç, kalibre ise) | ortalama ≥ 3,5; 2'nin altındaki deste ≤ %10 |

Ürün tarafındaki parametreler A0.1'in `infra/limits.toml` anahtarlarıdır: plana yükseltme eşiği (örnek: 3 araç
çağrısı), netleştirme en çok 3 soru, plan bütçesi. Ölçüm raporu bunların "önerilen varsayılan" değerini önerir. Kapı
eşikleri ise kurum kısıtı değildir, set YAML'ında durur (emsal `scenarios_retrieval.yaml`).

### Modül ve sözleşme

Ürün modülü, şema, göç, kısıt ve uç değişmez. Yeni kod yalnızca `evals/` altındadır. Ortak betikler
(`engine_bench.py`, `experiments.py`, `patterns/run_eval.py`) yalnızca içe aktarılır, değiştirilmez.

### Etki haritası (§10, ADR-102 madde 4)

Yok (yalnızca ekleme). Yeni betikler `test_evals_import.py`'nin parametrelerine kendiliğinden girer, `main` zorunludur.
Bu dosya hedefli koşuda yer alır.

### Adımlar

1. **ai-quality — set 1 ve 2.** Kapsam:
   - `evals/planning/`: iki set YAML'ı, ek derlem belgeleri, `labels.yaml` biçimi, yargıç istemi
   - puanlama ve rapor (saf)
   - koşucu: `main`, `--set multi|triage`, `--plan`, `--profile`, `--dry-run`
   - plan sinyali uyum katmanı (bugün `write_todos`)

   Test (§9 birim, deterministik): yeni `backend/tests/test_eval_planning.py`. Test şunları denetler:
   - set şeması
   - etiket dağılımı
   - her ölçütün geçen ve kalan örneği (zorunlu adım atlandı, gereksiz plan, gereksiz soru, soru > 3, gecikme oranı,
     okunamayan yargı)
   - kappa ve ±1 uyum hesabı
   - kabul satırları
   - `--dry-run`'ın ağ açmadan çıkış 0 vermesi

   Hedefli koşu: `uv run pytest -q tests/test_eval_planning.py tests/test_evals_import.py tests/test_eval_patterns.py`
   ve iki ruff (`backend-gates`).
2. **ai-quality — set 3.** Kapsam:
   - `evals/presentation/`: set YAML'ı, şablon üreticisi, deste denetleyicisi (python-pptx ile okur), metin yargıcı,
     `labels.yaml` biçimi
   - koşucu: `main`, `--dry-run`; motor çağrısı A2 bağlamasında gelir

   Test: yeni `backend/tests/test_eval_presentation.py`. Test sırasında kurulan desteler kullanılır:
   - iyi deste ve şu bozuk desteler: açılmayan paket, şablonsuz, resim olarak grafik, yanlış seri değeri, sınır dışı
     şekil, çakışan metin kutusu, boş yer tutucu
   - her biri tek ölçütü kırmızı yapar
   - set şeması ve `--dry-run`

   Hedefli koşu: `uv run pytest -q tests/test_eval_presentation.py tests/test_evals_import.py` ve iki ruff.

Adım 1 ve 2 ayrı dosyalarda çalışır ve aynı aşamadadır. Aynı sahip sırayla yapar.

**Bağlama (bu planın dışında, iki planın kendi adımı; çakışma notu):**
- A0.1 planına bir ai-quality adımı girer: `--plan` bayrağının plan modu alanına eşlenmesi, plan nesnesinin içeriksiz
  yapı alanlarının okunması, genel asistan tanımının bağlama noktasından alınması. Ayrıca bir devops adımı:
  `make eval-planning`.
- A2 planına bir ai-quality adımı girer: koşucunun motora bağlanması, HTML önizlemenin okunması, kalibrasyon etiketleri
  (K2). Ayrıca bir devops adımı: `make eval-presentation`.

### Doğrulama

- Adım testleri ve ruff çıkış kodu 0.
- Kırmızı örnekler: her ölçütün kalan örneği testte kırmızıdır. Puanlayıcıdan ilgili kural geçici olarak çıkarılınca
  test kırmızıya döner. Bu rapora yazılır.
- Kuru koşu: iki koşucu `--dry-run` ile öğe sayısını, etiket dağılımını ve koşu matrisini basar (mod × profil × tekrar,
  tahmini çağrı sayısı). Çıktı rapora eklenir.
- Teslimden önce tam takım bir kez koşar. Gerçek ölçüm A0.1 ve A2 sonunda sunucuda, TL tarafından yapılır.

### İzleme

| İstek | Madde |
|---|---|
| "baştan üç ölçüm seti" | Setler 1–3, adım 1–2 |
| "planlı başarı > plansız" | Protokol › planlı / plansız, eşik tablosu, K3 |
| "gereksiz plan oranı ve gecikme artışı eşik altında" | Set 2, protokol › basit iş, eşik tablosu |
| Netleştirme: kısa istekte gereksiz soru, soru sonrası başarı | Set 2 `clarify` / `findable`, eşik tablosu |
| "geçerli dosya oranı + görsel kalite puanı" | Set 3, protokol › sunum, K1 |
| Görsel yargıç ya da metin yedeği, kalibrasyon | K1, K2, protokol › yargıç kalibrasyonu |
| K13 "ayrı sınıflandırıcı yalnızca ölçüm gerektirirse" | Set 2 gereksiz plan ve gecikme ölçütleri bu kararın kanıtı |
| Eşik parametrik, önerilen varsayılan; ölçüm sonda sunucuda | `accept` bölümü, eşik tablosu notu, protokol son madde |
