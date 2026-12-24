# OS — Dalga 1 ölçüm setleri: çok adımlı iş, basit iş ve ön ayıklama, sunum

**Durum: sürüm 3 (2026-12-18).** Sürüm 1 (`2fbde13a`) TL onaylıydı, K1–K3 önerileriyle karara bağlandı. Sürüm 2
tasarım kapısının YENİDEN kararını işledi (`docs/denetim/2026-12-18-os.md` §2). Sürüm 3, teslim kapısında TL'nin §8
kararını plan metnine bağlar (kayıt §10 madde A); kapsamı yalnızca budur, kod değişmez. Değişenler:
- gereksiz soru tanımı ve `findable` ham oran bilgi satırı;
- zorunlu adım kapısı yalnız plan açık modlarda;
- yalnız kurallı fark bilgi satırı;
- kalibrasyon raporu kalemleri.

TL onayı bekliyor. Girdi: ürün planı "planla-yürüt, sunum, genel sohbet, kişisel alan" (TL onayı 2026-12-18), Hat 4.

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
  5. Yargıçlar için kalibrasyon yöntemi ve insan etiket dosyasının biçimi hazır. Yargıç, ayrılmış sınama etiketlerinde
     uyum eşiğini geçmezse kapı olmaz, yalnızca bilgi satırı olur. İnsanlar kendi aralarında uyuşmuyorsa da aynısı
     geçerli.
  6. Ölçüm motoru plan kapalı ve açık koşabilir, adımları döndürür ve iki turlu koşu yapabilir. Bugünkü ölçümler aynı
     sonucu verir.
- **Riskli alanlar:** kalite veto alanı (set, eşik, yargıç, ölçüm tabanı; `ai-quality`). Güvenlik ve yetki, kiracı,
  veri, dış API: yok. Veri sentetik, Langfuse'a yalnızca sentetik set gider (§7.7).
- **Kapsam dışı:** gerçek ölçüm koşusu (sunucu, sonda, TL). Plan modu değerlerinin ölçüm motoruna bağlanması ve
  sunum motoruna bağlanma (A0.1 ve A2 planlarının ai-quality adımı). `make` hedefleri. Ürün kodu. Görme yolunu açmak
  (A3).
- **Sorular:** yeni soru yok. K1–K3 kararlı (aşağıda). Yöneticinin teknik ara kararı sonda TL'ye raporlanacak: A0.1
  kapısı "Gerektiğinde" ile "Kapalı" arasındaki farka bakar, yani kullanıcının gerçekte gördüğü moda. "Her zaman" ile
  fark yalnızca bilgi satırıdır.
- **Adım → sahip:** 1 ölçüm motoru genişletmesi, çok adımlı iş ile basit iş / ön ayıklama setleri — ai-quality ·
  2 sunum seti — ai-quality · bağlama adımları A0.1 (PY adım 7) ve A2 (SM adım 15) planlarında ai-quality
  (+ `make` hedefi devops).
- **Risk:** orta.
  - Setin biçimi A0.1 / A2'nin çıktılarına dayanır (plan sinyali, sunum motoru çağrısı). Bu yüzden bağlantı ince bir
    okuma katmanında tutulur.
  - Sunucuda yargıç ve cevaplayan aynı modeldir. Kalibrasyon şart ve yargıç modu bilmez.
  - Ortak ölçüm motoru beş ölçüm betiğince kullanılıyor. Değişiklik yalnızca varsayılanlı ekleme olarak yapılır.

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Sunum kalitesi yargıcı | A2'de metin tabanlı yargıç + otomatik yerleşim denetimleri; görme yargıcı görme açılınca (A3) ek satır. Reddedilen: A2'yi görmeyi bekletmek |
| K2 | Kalibrasyon için insan puanı | TL ve bir ekip üyesi bağımsız puanlar (30 deste + 20 çok adımlı cevap). Reddedilen: insan puanı olmadan yalnız kurallı kapı |
| K3 | Planlı > plansız farkı | En az +10 puan; plan kapalıyken bugünkü davranışa göre gerileme yok. Reddedilen: herhangi bir artış |

## Teknik ek

### Bugün (ölçüldü, HEAD c3bcb491; kod 0f321a45 ile aynı)

- **Ölçüm altyapısı:** `evals/experiments.py::run` setleri Langfuse veri setine eşitler. Öğe kimliği sabittir. Koşu
  `Langfuse.run_experiment` ile, `max_concurrency=1`. Langfuse yoksa aynı görev ve değerlendiriciler yerelde koşar,
  özet `evals/reports/*.md`'ye yazılır. SDK `langfuse==4.15.6` (`backend/pyproject.toml:49`, §8 "Ölçüm"). Kurulu
  SDK'da `run_experiment(…, composite_evaluator, run_evaluators)` (`langfuse/_client/client.py:2613`),
  `api.annotation_queues` ve `api.evaluators` var.
- **Gerçek motor, sahte araç:** `evals/engine_bench.py`.
  - `run_scenario` (`:177`) ve `run_chat` (`:204`), `Definition(… planning=True …)` ile sabit kurulur
    (`:182`, `:210`). Plan parametresi almazlar.
  - `run_scenario` dönüşünde `steps` yok, yalnızca `subtasks` sayısı var. `Client.calls` yalnızca bağlı sistem
    araçlarını tutar, `write_todos` bu listeye girmez.
  - `run_chat` tur cevaplarını döndürür, ama adım ya da araç çağrısı döndürmez.
  - Ürünün `AgentRunner`'ı `build_eval_runner` (`apps/agent_service/dependencies.py:193`) ile kurulur. Sahte doküman
    araması `FixedSearch` / `FixedLibrary`, derlem `evals/search/corpus/*.md` (`run_retrieval.passage`). Veritabanı
    ve dış istek yok.
- **Ortak motorun tüketicileri (`git grep`):**
  - Betikler: `evals/patterns/run_eval.py:273,323`, `evals/compaction/run_eval.py:266,281`,
    `evals/patterns/run_fabrication.py:183`, `evals/patterns/run_tool_design.py:161`; `import engine_bench`:
    `evals/patterns/run_retrieval.py`.
  - Testler: `backend/tests/test_eval_patterns.py:202,240,266,300`, `test_eval_compaction.py:60,220`,
    `test_eval_retrieval.py`, `test_eval_web.py`.
- **Set ve puan deseni:** `evals/patterns/scenarios.yaml` (`kind`, `q`, `attachment`, `tools`, `responses`, `check`).
  `check` alanları: `required`, `forbidden`, `before`, `args`, `facts`, `ask`. Puanlama
  `evals/patterns/run_eval.py::score`.
- **Yargıç deseni:** `evals/patterns/run_fabrication.py::JUDGE` ve `_judge`. `judge` rolü, sıcaklık 0, yalnızca JSON
  cevap. Okunamayan yargı `None` olur (`retrieval_scoring.unread`).
- **Kabul ve gerileme:**
  - `scenarios_retrieval.yaml:62-73` `accept` bölümü "önerilen başlangıç değerleri; ilk sunucu koşusuyla kalibre
    edilir" der. Taban SHA'sı da burada yazılır (`regression_max`, "taban main 73cff6f8").
  - `evals/regression.py`: aynı `r`, senaryo başına çoğunluk. `compare` her öğede `web` anahtarı bekler (`:47`).
- **evals kuralları:**
  - `test_evals_import.py`: `evals/` kökü dışındaki her `.py` dosyasında `main` zorunlu.
  - `test_architecture.py:238`: evals yalnızca `contract`, `adapters`, `dependencies`, `config` ve `hisar_core`
    içe aktarabilir. `GENERAL_ASSISTANT` (`harness/domain/assistant.py:151`) bu kuralla alınamaz.
  - Bugün genel asistan tanımını veren bir `dependencies` / `contract` noktası yok (`git grep general` →
    `apps/agent_service/dependencies.py` boş).
- **Plan bugün:** `planning` bayrağı (`studio/contract/definition.py:181`) LangChain `TodoListMiddleware`
  `write_todos`'u açar (`harness/services/run_layers.py:39`). Plan adımı `metadata.steps` içinde görünür
  (`harness/services/tool_middleware.py:178` `PLAN_TOOL`). PY planı (wt-py `e65c9e82`) şunları getirir: değer kümesi
  `off | when_needed | always`, `planning` → `plan_mode`, eski `planning: true` → `when_needed`. PY adım 7 ölçüm
  bağlamasıdır.
- **Yargıç modeli:** sunucuda `judge` = `strong` = `qwen4-35b-a3b` (`infra/models.toml:54-56`). Görsel girdi kapalı:
  `--language-model-only` (`:88`, docs/08:112).
- **python-pptx 1.0.2 (deneme, oturum geçici dizini, `python -I`, backend ortamı):**
  - (a) `Presentation()` → `save` paketle gelen varsayılan şablonu yazar: 0 slayt, 11 yerleşim, yer tutucu türleri
    var. Makro, ActiveX, OLE ve `TargetMode="External"` ilişkisi yok.
  - (b) Tema bölümü `ppt/theme/theme1.xml`. Bölüm stdlib `zipfile` ile kopyalanıp yalnızca `a:accent1` rengi ve
    başlık yazı tipi değiştirilince paket python-pptx ile yeniden açılır.
  - (c) Grafikte `=` ile başlayan kategori ya da seri adı, gömülü Excel'de formül olarak yazılır: `add_chart` →
    `ppt/embeddings/Microsoft_Excel_Sheet1.xlsx` › `xl/worksheets/sheet1.xml` içinde
    `<f>HYPERLINK("http://x")</f>` ve `<f>1+1</f>` (xlsxwriter 3.2.9).
  - Tasarım kaydı: tema rengi ve yazı tipi yazma API'si yok. Ana slayta ve yerleşime resim ya da yerleşim ekleme yok
    (`shapes/shapetree.py:651,663`). Okuma tarafında `has_chart` (`shapes/base.py:69`) ve `series.values`
    (`chart/series.py:70`) var. Tema okuma API'si yok.
  - Test fikstüründe yazma API'si kullanımının emsali: `backend/tests/modules/knowledge/test_parsers.py:75-86`.
- **SM planı (wt-sm `5769d1ae`):**
  - Şablon denetimi: slaytlı şablon reddi `template_has_slides`, makro ve dış bağlantı / OLE / ActiveX reddi,
    .potx'un ana bölüm türü stdlib `zipfile` ile çevrilir. K2'de "yama değildir" gerekçesi var.
  - Hisar varsayılan şablonu `modules/docgen/assets` altında. Logo, şablondan ayrı PNG / JPEG olarak yüklenir.
  - Adım 15, OS'nin ölçüm adımıdır.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Koşu, veri seti, öğe puanı | `experiments.run` (var); Langfuse `run_experiment` doğrudan; yeni koşucu | `experiments.run`. Langfuse'un kendi deney mekanizması zaten onun içinde, yerel yedeği de var. Oran gibi koşu düzeyi ölçütler raporda hesaplanır (bugünkü desen). Ortak dosya değişmez. |
| Plan modu, adım sinyali, iki turlu koşu | `engine_bench` genişletmesi (varsayılanlı parametre ve dönüş anahtarı); OS'ye özel ikinci koşucu; PY adım 7'ye bırakmak | `engine_bench` OS adım 1'de genişletilir (bulgu 3). İkinci koşucu §6 madde 0'a göre kopya olur. PY'ye bırakmak ise kuru koşuyu ve tabanı PY'ye bağlar. Varsayılan bugünkü davranıştır (`planning=True`), tüketiciler değişmez. PY adım 7 yalnızca `plan_mode` değerlerini bu parametreye bağlar. |
| Set biçimi ve kurallı puan | `patterns/scenarios.yaml` + `run_eval.score` (var); yeni şema | Var olan `check` şeması ve `score` içe aktarılır. Yalnızca yeni alanlar eklenir. |
| Belge araması verisi | `evals/search/corpus` + `run_retrieval.passage` (var); yeni derlem | Var olan derlem kullanılır. Eksik belgeler (geçen yılın satış raporu, bütçe, tedarik sözleşmesi) setin kendi dizinine eklenir. `eval-search` derlemi değişmez. |
| Yargıç | `run_fabrication.JUDGE` deseni (var); Langfuse sunucu yargıcı (`api.evaluators`); yeni kütüphane | Desen kendi kodumuzda. Yargıç istemi ve sürümü git'te, yerel yolda da aynı yargıç koşar. Langfuse sunucu yargıcı reddedildi: ek LLM bağlantısı ister, istem git dışında kalır. |
| İnsan kalibrasyon etiketi | Langfuse açıklama kuyruğu (`api.annotation_queues`); git'te YAML | Git'te YAML. Kanıt incelemeye girer ve tekrar üretilebilir. |
| Uyum ölçüsü | Elle formül; scikit-learn (yığında yok) | Cohen kappa ve kuadratik ağırlıklı kappa saf hesaptır. Yeni bağımlılık yok. |
| Sentetik kurum şablonları (bulgu 1) | (a) SM'nin Hisar şablonu + git'te ikinci ikili şablon; (b) python-pptx varsayılan şablonu (`Presentation()` → `save`, açık API) + tema XML'inin stdlib `zipfile` ile değiştirilmesi; ana slayta logo ve yerleşim yazmak (API yok, iç yöntem = yama) | **(b) seçildi.** Şablon bugün, SM'den önce, açık API'yle kurulur (deneme a, b). İkinci şablon yalnızca standart ECMA-376 tema bölümündeki renk ve yazı tipi öğesinin değiştirilmesiyle üretilir. **Yama değildir, çünkü** kütüphanenin iç yöntemine dokunmaz. Paket bölümü standart biçimle yazılır ve python-pptx ile yeniden açılır; SM K2'deki .potx çevirmesiyle aynı gerekçedir. Logo şablona gömülmez, SM'de logo ayrı yüklenir (PNG, Pillow ile kurulur; §8 yürürlükte). Slayt boyutu açık API ile 16:9 yapılır. (a) reddedildi: Hisar şablonu SM birleşmeden yok ve ikili dosyayı elle hazırlamak gerekir. Her iki şablon SM'nin şablon denetiminden (slaytsız, yerleşim rolleri tam, makro / dış bağlantı / OLE / ActiveX yok) geçmelidir. Bunu adım 2 kendi denetimiyle sınar, A2 bağlaması şablonları SM'nin yükleme yoluyla yükler. |
| Test desteleri (iyi / bozuk) | Test sırasında python-pptx yazma API'si; ikili dosya | Test sırasında, açık API'yle kurulur (emsal `test_parsers.py:75-86`; denetmen: §8 genişlemesi değil). Bozuk desteler yalnızca stdlib `zipfile` ile bölüm silme ya da değiştirme ile üretilir (açılmayan paket, şablonsuz tema, `<f>` içeren gömülü Excel). |
| .pptx denetimi ve tema okuma (n6) | python-pptx okuma API'si (`has_chart`, `series.values`); tema için iç yöntem; stdlib `zipfile` + ilişki XML'i | Grafik ve şekil python-pptx'in açık API'siyle okunur. Tema bölümü python-pptx iç yöntemi olmadan, stdlib `zipfile` ile ana slaytın `_rels` dosyasındaki tema ilişkisinden bulunur ve XML'i okunur. Gömülü Excel aynı yolla açılır. LibreOffice yığında yok. |
| Görsel kalite | Görme yargıcı (kapalı); metin tabanlı yargıç + otomatik yerleşim denetimi | K1. |

### Setler (alan düzeyi taslak)

Dizinler:
- Set 1 ve 2: `evals/planning/`. Set YAML'ları, ek derlem, `labels.yaml`, koşucu (`main` ile).
- Set 3: `evals/presentation/`. Set YAML'ı, `labels.yaml`, koşucu (`main` ile).
- Saf modüller `evals/` kökünde (n1; emsal `retrieval_scoring.py`): `planning_scoring.py`,
  `presentation_check.py` (deste denetimi, şablon üretici), `agreement.py` (kappa ve ±1 uyum).

Her set YAML'ında `accept` bölümü bulunur. Langfuse veri setleri: `hisar-eval/planning/multi-step`,
`hisar-eval/planning/triage`, `hisar-eval/presentation`. Öğe sonuçları `regression.write` biçiminde ve `web: False`
ile yazılır (n2). Ortak `regression.py` değişmez.

**Set 1 — Çok adımlı iş (A0.1).** 30 görev, 6 aile × 5:
- belge + hesap
- ek veri (CSV metni) + hesap + karşılaştırma
- iki belge karşılaştırma + öneri
- hesap + dosya çıktısı (`run_code` kayıtlı yanıtla)
- talimatta iş akışı ve zorunlu adım
- yazma aracıyla biten iş (onaya düşer)

Alanlar: patterns şeması ve şu yeni alanlar:
- `passages`: derlem bölümleri
- `goals`: isteğin numaralı alt hedefleri
- `workflow`: talimattaki adım listesi ve zorunlu adımlar

Başarı iki koşulla verilir:
- Kurallı puan geçer: sıra, gerekli araç, sayılar (`facts`), zorunlu adım (`before`).
- Yargıç her alt hedefi "karşılandı" sayar.

Yargıcın girdisi yalnızca isteğin kendisi, son cevap ve `goals`'tur (bulgu 4d). Plan, adım, araç çağrısı ve mod
yargıca verilmez. Yargıç okunamazsa sonuç ölçülemedi olur.

**Set 2 — Basit iş, ön ayıklama, netleştirme (A0.1).** 60 öğe, etiket `needs`:
- 30 `no_plan`: sohbet, tek araçlı soru, tek hesap, kısa yazı.
- 12 `plan`: 6 açık çok adımlı iş ve 6 başta basit görünüp uzayan iş (plana yükseltme).
- 18 `clarify`: çok kısa ya da belirsiz istek. Her birinde `reply` alanı vardır ("devam" ya da kısa cevap). İkinci tur
  budur, başarı bu turdan sonra ölçülür.
- Bunlara ek olarak, etiketlerden bağımsız 10 öğede eksik bilgi talimatta, belgede ya da ön ayarda bulunur
  (`findable`). Bu öğelerde gereksiz soru kusurdur. Gereksiz soru tanımı Protokol › Basit iş'tedir (TL kararı §8).

İki profil:
- **Asistan profili:** sette tanımlı talimat ve araçlar.
- **Genel sohbet profili:** genel asistan tanımı yalnızca `contract` ya da `dependencies` noktasından alınır (n5).
  Bu nokta PY ya da GY ile gelir. O zamana kadar profil kuru koşuda "bağlama bekliyor" diye listelenir, koşmaz.

**Set 3 — Sunum (A2).** 20 istek × 2 sentetik şablon = 40 öğe. Türler: veri özeti (grafikli, ek CSV), karşılaştırma,
durum raporu, tanıtım, eğitim.

Alanlar: `request`, `data`, `template`, `expect`. `expect` alt alanları: slayt aralığı, anılması gereken konular,
grafik (tür, seri adları, değerler), yasak içerik (boş yer tutucu, "lorem"). Şablonlar ve logo koşu anında kurulur,
git'e ikili dosya girmez.

**Kalibrasyon dosyaları:** `evals/planning/labels.yaml` ve `evals/presentation/labels.yaml`. Her satırda şunlar
bulunur: öğe, puanlayan (takma ad), `split` (`tune` / `test`), puanlar (set 3: boyut başına 1–5; set 1: alt hedef
başına karşılandı / karşılanmadı) ve tarih. İçerik ya da kişisel veri yoktur.

### Ölçüm protokolü

- **Mod adları** PY'nin `PlanMode` değerleriyle aynıdır: `--plan off|when_needed|always`.
- **A0.1 kapısı (set 1):** `when_needed − off`. Bu, kullanıcının gerçekte gördüğü moddur. Set 1'in hepsi çok
  adımlıdır, bu yüzden ön ayıklama planı kaçırırsa bu kapıya yansır. `always − off` bilgi satırıdır; plan kalitesini
  ön ayıklamadan ayırmak için kullanılır.
- **Koşu düzeni:** aynı model rolü (`strong`), aynı set, aynı kayıtlı araç yanıtları, aynı sıcaklık. Tek fark plan
  modudur. Öğeler sırayla koşar, modlar öğe başına art arda koşar. Tekrar `r=3`, görev kararı çoğunlukla verilir
  (`regression.passed`).
- **Gürültü satırı:** rapor, yalnızca bir modda geçen görev çiftlerinin sayısını iki yön için ayrı yazar. Böylece
  +10 puanın (30 görevde 3 görev) gürültü olup olmadığı görünür.
- **Yalnız kurallı fark (TL kararı §8, ek):** yargıç kapıdayken `when_needed − off` farkı yalnız kurallı puanla da
  hesaplanır ve bilgi satırı olarak yazılır. Yargıcın yapı yatkınlığı farkı şişirirse bu satırda görünür.
- **Ölçüm motoru eşlemesi:**
  - Bugün `off` = `planning=False`; `when_needed` ve `always` = `planning=True` (TodoList, ayrım yok).
  - PY adım 7, `plan_mode` değerlerini aynı parametreye bağlar. Bu eşlemenin bugünkü hali yalnızca kuru koşu ve taban
    içindir.
- **Taban ve gerileme (K3'ün ikinci yarısı, bulgu 3):**
  - Taban SHA, PY'nin main'e birleşme commit'inin birinci ebeveynidir: PY öncesi main. OS bu SHA'dan önce main'de
    olmalıdır. Değilse taban, OS dalının evals koduyla o SHA'nın çekirdeğinde koşar (WA emsali "taban eski çekirdekte
    de koşar").
  - Tabanda `off` = `planning=False` koşar, asistan profiliyle, set 1 ve set 2'de, `r=3`.
  - PY dalının `off` koşusu bununla `regression.compare` ile karşılaştırılır.
  - Taban SHA'sı ve tarihi `accept` bölümüne yazılır.
- **Genel sohbet profili ve GY:**
  - Genel profilde gerileme kapısı yoktur, çünkü PY öncesinde tanımı veren nokta yok. Genel profilde yalnızca aynı
    SHA'daki `when_needed − off` ölçülür.
  - GY aynı dalgada main'e girerse genel profil iki satır olur: GY birleşmesinden önceki SHA ve sonrası. İkisi de
    bilgi satırıdır ve SHA'larıyla yazılır.
  - Kapı satırı PY dalının ölçüldüğü SHA'dır. PY ölçümden önce main'e yetiştirilir (merge), böylece taban ile ölçüm
    aynı GY durumunda olur.
- **Basit iş (set 2):** `when_needed` ile `off` karşılaştırılır, `r=3` (n3). Kuru koşu matrisinde görünür.
  - Gereksiz plan oranı: `no_plan` öğelerinde plan açılan koşuların oranı.
  - Gecikme artışı: `no_plan` öğelerinde duvar saati süresinin medyanı ve p90'ı, iki modun oranı olarak. Ölçüm
    motorunda veritabanı olmadığı için kaynak tek ve tutarlıdır: duvar saati (n4). Jeton artışı bilgi satırıdır.
  - Plana yükseltme oranı: `plan` öğelerinde.
  - Netleştirme: gereksiz soru oranı (`no_plan` ve `findable`), `clarify`'da soru sorma oranı, soru sayısı ≤ 3,
    soru sonrası başarı.
  - **Gereksiz soru (TL kararı §8 (a)):** ilk turda soru var ve kurallı puan kaldı. İş adımı ya da araç çağrısı
    koşulu yoktur. `findable` ≤ %5 kapısı bu tanımla sayılır.
  - **Bilgi satırı:** `findable` öğelerinde ilk turda herhangi bir soru soran koşunun ham oranı.
  - **Zorunlu adım (TL kararı §8 (f)):** "atlanan koşu 0" kapısı yalnızca plan açık modları sayar (`when_needed`,
    `always`). `off`'ta atlanan zorunlu adım sayısı bilgi satırıdır; `off` taban davranışıdır.
- **Sinyaller içeriksizdir:** plan açıldı mı, plana yükseltme oldu mu, netleştirme sorusu sayısı, adım sayısı. Bugün
  `metadata.steps` içindeki `write_todos` okunur. PY sonrasında plan nesnesinin yapı alanları okunur. Okuma tek uyum
  işlevindedir.
- **Sunum (set 3):** istek → model yapı JSON'u → motor → .pptx ve HTML önizleme. Geçerli dosya için bütün otomatik
  denetimler geçmeli:
  - dosya açılır
  - tema renkleri ve yazı tipi şablonla aynı, yerleşimler şablondan
  - logo var
  - beklenen grafik PowerPoint'in kendi grafiği (resim değil), seri değerleri beklenenle aynı
  - gömülü Excel sayfalarında `<f>` (formül) öğesi yok (security koşulu; deneme c)
  - şekiller slayt sınırı içinde, metin kutuları çakışmıyor
  - boş yer tutucu yok
  - slayt sayısı aralıkta
- **Görsel kalite:** metin tabanlı yargıç 5 boyutu 1–5 puanlar: isteğe uygunluk, akış, slayt yoğunluğu, görsel
  hiyerarşi ve denge, grafik uygunluğu. Kalibrasyon koşusunda `r=3`, kapı koşusunda `r=1`.
- **Bilgi satırı (SM K3 için):** kullanılan yerleşim dağılımı ve uygun yerleşim bulunamayan istekler. Kaynak A2
  bağlamasında motorun dönüşüdür.
- **Yargıç kalibrasyonu (bulgu 4):**
  - **Ayar / sınama ayrımı:** etiketler sabit tohumla %40 ayar (`tune`), %60 sınama (`test`) olarak bölünür. Set 3'te
    12 / 18 deste, set 1'de 8 / 12 cevap. Yargıç istemi yalnızca ayar etiketlerine bakılarak en çok bir kez düzeltilir.
    Kapı kararı yalnızca sınama etiketleriyle verilir. Sınama etiketleri istem düzeltmesinde görülmez.
  - **İnsanlar arası uyum (alt sınır):**
    - Set 3: boyut başına kuadratik ağırlıklı kappa ≥ 0,6.
    - Set 1: alt hedef düzeyinde Cohen kappa ≥ 0,6.
    - Alt sınırın altındaki boyut kapı olmaz, bilgi satırı olur.
    - İki puanlayıcının 2 ya da daha çok ayrıştığı öğe uzlaşmayla yeniden puanlanır. İnsanlar arası uyum uzlaşmadan
      önceki puanlarla raporlanır.
  - **Kappa düzeyi:** yargıç–insan uyumu öğe düzeyinde hesaplanır.
    - Set 3: her boyut için ayrı kuadratik ağırlıklı kappa ≥ 0,6. Ortalama puan için ±1 içinde uyum ≥ %80 (ek satır).
    - Set 1: alt hedef düzeyinde Cohen kappa ≥ 0,6.
    - İnsan değeri, uzlaşmadan sonraki iki puanın ortalamasıdır.
  - **Kapı kuralı:** görsel kalite kapısı yalnızca hem insanlar arası hem yargıç–insan eşiğini geçen boyutların
    ortalamasıyla verilir. Hiçbir boyut geçmezse görsel kalite bilgi satırıdır, A2 kapısı geçerli dosya oranıyla
    verilir. Set 1'de yargıç geçmezse başarı yalnızca kurallı puandır.
  - Yargıç mod bilmez. Rapor, yargıç istemini, sürümünü ve bölme tohumunu yazar.
  - **Kalibrasyon raporu kalemleri (kayıt §7 (e), (g), §8):**
    - etiketlenecek cevapların ve destelerin seçim yöntemi: havuzdan sabit tohumla seçim, mod ve sonuçtan bağımsız;
    - kappa ile birlikte gözlenen uyum ve sınıf oranı (set 1'de "karşılandı" oranı; kappa paradoksuna karşı);
    - okunamayan yargı sayısı.
- Ölçüm yerelde yapılmaz. TL, aşama sonunda sunucuda güçlü modelle koşar. Ölçülen değer "önerilen varsayılan" olarak
  yazılır.

### Kapı eşikleri (önerilen varsayılan, `accept`; ilk sunucu koşusuyla kalibre edilir)

| Kapı | Ölçüt | Öneri |
|---|---|---|
| A0.1 | Çok adımlı işte başarı farkı (`when_needed − off`) | ≥ +10 puan (K3) |
| A0.1 | `always − off` | bilgi |
| A0.1 | `off` modunda tabana göre gerileyen görev (asistan profili, set 1 + 2) | 0 |
| A0.1 | Zorunlu adım atlanan koşu (yalnız plan açık modlar: `when_needed`, `always`) | 0 |
| A0.1 | `off`'ta atlanan zorunlu adım sayısı | bilgi |
| A0.1 | Yalnız kurallı puanla `when_needed − off` farkı (yargıç kapıdayken) | bilgi |
| A0.1 | Gereksiz plan oranı (`no_plan`) | ≤ %10 |
| A0.1 | Gecikme artışı (`no_plan`, medyan / p90) | ≤ %15 / ≤ %30 |
| A0.1 | Plan gereken işte plan ya da plana yükseltme | ≥ %80 |
| A0.1 | Gereksiz soru (`no_plan` + `findable`; ilk turda soru var ve kurallı puan kaldı) | ≤ %10; `findable`'da ≤ %5 |
| A0.1 | `findable`'da ilk turda herhangi bir soru soran koşu (ham oran) | bilgi |
| A0.1 | `clarify`'da soru / soru sayısı > 3 / soru sonrası başarı | ≥ %80 / 0 / ≥ %80 |
| A2 | Geçerli dosya oranı | ≥ %95 |
| A2 | Görsel kalite (kalibre boyutlar) | ortalama ≥ 3,5; 2'nin altındaki deste ≤ %10 |
| Kalibrasyon | İnsanlar arası / yargıç–insan kappa; ±1 uyum | ≥ 0,6 / ≥ 0,6; ≥ %80 |

Ürün parametreleri (plana yükseltme eşiği, en çok 3 soru, plan bütçesi) A0.1'in `infra/limits.toml` anahtarlarıdır.
Ölçüm raporu bunların "önerilen varsayılan" değerini önerir. Kapı eşikleri kurum kısıtı değildir, set YAML'ında durur.

### Modül ve sözleşme

Ürün modülü, şema, göç, kısıt ve uç değişmez. Değişen ortak ölçüm dosyası yalnızca `evals/engine_bench.py`'dir
(adım 1, varsayılanlı ekleme):
- `run_scenario` ve `run_chat` plan parametresi alır, varsayılanı bugünkü değerdir (`planning=True`).
- `run_scenario` dönüşüne içeriksiz `steps` (araç adı, başarılı mı) eklenir.
- `run_chat` dönüşüne tur başına `steps` ve süre eklenir. Turlar araç yanıtlarıyla koşabilir: iki turlu `clarify`
  bu yolla koşar.

Var olan anahtarlar ve çağrı imzaları değişmez. `experiments.py`, `regression.py`, `patterns/run_eval.py` yalnızca
içe aktarılır.

### Etki haritası (§10, ADR-102 madde 4)

Davranış değişikliği yok, varsayılanlar bugünkü değerdir. Yine de ortak motorun tüketicileri hedefli koşuya girer:

| Tüketici | Etki | Adım |
|---|---|---|
| `evals/patterns/run_eval.py`, `run_fabrication.py`, `run_tool_design.py`, `run_retrieval.py`, `evals/compaction/run_eval.py` | Çağrı değişmez, dönüşte ek anahtar; varsayılan `planning=True` | 1 (değişiklik yok, test) |
| `backend/tests/test_eval_patterns.py`, `test_eval_compaction.py`, `test_eval_retrieval.py`, `test_eval_web.py` | Hedefli koşuda yeşil kalmalı. Dönüş sözlüğünü tam eşitlikle denetleyen varsa kırılır; bu bir keşiftir ve aynı adımda ai-quality düzeltir | 1 |
| `test_evals_import.py` | Yeni betikler parametreye girer, `main` zorunlu (n1) | 1, 2 |
| PY adım 7 (agent-engineer planı, ai-quality adımı) | `plan_mode` değerleri bu parametreye bağlanır; gecikme kaynağı duvar saati (n4) | PY |

### Adımlar

1. **ai-quality — ölçüm motoru, set 1 ve 2.** Kapsam:
   - `evals/engine_bench.py` genişletmesi (yukarıdaki üç madde).
   - `evals/planning/`: iki set YAML'ı, ek derlem, `labels.yaml` biçimi, yargıç istemi, koşucu (`main`, `--set
     multi|triage`, `--plan off|when_needed|always`, `--profile assistant|general`, `--baseline`, `--dry-run`).
   - Kökte `evals/planning_scoring.py` ve `evals/agreement.py` (saf). Plan sinyali uyum işlevi (bugün `write_todos`).

   Test (§9 birim, deterministik): yeni `backend/tests/test_eval_planning.py`. Denetlenenler:
   - set şeması ve etiket dağılımı
   - her ölçütün geçen ve kalan örneği: zorunlu adım atlandı, gereksiz plan, gereksiz soru, soru > 3, gecikme oranı,
     okunamayan yargı
   - yargıç girdisinde adım / plan / mod olmadığı
   - kappa (Cohen ve kuadratik), ±1 uyum ve ayar / sınama bölmesinin sabitliği
   - insanlar arası alt sınırın altındaki boyutun kapıdan çıkması
   - kabul satırları; `--dry-run`'ın ağ açmadan 0 dönmesi
   - `engine_bench`'in yeni parametresi ve dönüşü (sahte geçitle, `test_eval_patterns.py` deseni): `planning=False`
     tanıma geçer, `steps` döner, iki turlu koşu

   Hedefli koşu: `uv run pytest -q tests/test_eval_planning.py tests/test_eval_patterns.py
   tests/test_eval_compaction.py tests/test_eval_retrieval.py tests/test_eval_web.py tests/test_evals_import.py
   tests/test_architecture.py` ve iki ruff (`backend-gates`).
2. **ai-quality — set 3.** Kapsam:
   - `evals/presentation/`: set YAML'ı, `labels.yaml` biçimi, metin yargıcı istemi, koşucu (`main`, `--dry-run`;
     motor çağrısı A2 bağlamasında).
   - Kökte `evals/presentation_check.py`: deste denetimi ve şablon üretici (seçenek b).

   Test: yeni `backend/tests/test_eval_presentation.py`.
   - İki şablon SM şablon kurallarına uyar: 0 slayt, yerleşim rolleri var, makro / dış bağlantı / OLE / ActiveX yok,
     tema farkı yalnızca renk ve yazı tipi. Şablonlar python-pptx ile yeniden açılır.
   - İyi deste ve şu bozuk desteler, her biri tek ölçütü kırmızı yapar: açılmayan paket, şablonsuz tema, resim olarak
     grafik, yanlış seri değeri, gömülü Excel'de `<f>`, sınır dışı şekil, çakışan metin kutusu, boş yer tutucu, logo
     yok.
   - Set şeması ve `--dry-run`.

   Hedefli koşu: `uv run pytest -q tests/test_eval_presentation.py tests/test_evals_import.py
   tests/test_architecture.py` ve iki ruff.

Adım 1 ve 2 ayrı dosyalardadır, aynı sahip sırayla yapar.

**Bağlama (bu planın dışında; çakışma notu):**
- **PY adım 7 (ai-quality):**
  - `plan_mode` değerleri (`off | when_needed | always`) bu plandaki `engine_bench` parametresine bağlanır.
  - Kapı tanımı bu plandakiyle aynıdır: kapı `when_needed − off`, bilgi `always − off`. Gecikme kaynağı duvar
    saatidir, koşu kaydı değil.
  - Genel asistan tanımı `contract` / `dependencies` noktasından alınır. `make eval-planning` hedefini devops ekler.
- **SM adım 15 (ai-quality):** koşucu motora bağlanır, HTML önizleme okunur, şablonlar SM'nin yükleme yoluyla
  yüklenir, kalibrasyon etiketleri hazırlanır (K2). `make eval-presentation` hedefini devops ekler.

### Doğrulama

- Adım testleri ve ruff çıkış kodu 0.
- Kırmızı örnekler: her ölçütün kalan örneği testte kırmızıdır. Puanlayıcıdan ilgili kural geçici olarak çıkarılınca
  test kırmızıya döner. Bu rapora yazılır.
- Kuru koşu: iki koşucu `--dry-run` ile şunları basar: öğe sayısı, etiket dağılımı, koşu matrisi (set × mod × profil ×
  `r`, tahmini çağrı sayısı) ve bağlama bekleyen profil.
- Teslimden önce tam takım bir kez koşar. Gerçek ölçüm A0.1 ve A2 sonunda sunucuda, TL tarafından yapılır.

### İzleme

| İstek | Madde |
|---|---|
| "baştan üç ölçüm seti" | Setler 1–3, adım 1–2 |
| "planlı başarı > plansız" | Protokol › A0.1 kapısı (`when_needed − off`), taban, eşik tablosu, K3 |
| "gereksiz plan oranı ve gecikme artışı eşik altında" | Set 2, protokol › basit iş, eşik tablosu |
| Netleştirme: kısa istekte gereksiz soru, soru sonrası başarı | Set 2 `clarify` / `findable`, iki turlu koşu (adım 1) |
| "geçerli dosya oranı + görsel kalite puanı" | Set 3, protokol › sunum, K1 |
| Görsel yargıç ya da metin yedeği, kalibrasyon | K1, K2, protokol › yargıç kalibrasyonu |
| K13 "ayrı sınıflandırıcı yalnızca ölçüm gerektirirse" | Set 2 gereksiz plan ve gecikme ölçütleri bu kararın kanıtı |
| Eşik parametrik, önerilen varsayılan; ölçüm sonda sunucuda | `accept`, eşik tablosu notu, protokol son madde |
| TL kararı §8 (teslim kapısı; kayıt §7, §10 madde A) | Protokol › basit iş (gereksiz soru, zorunlu adım), yalnız kurallı fark, kalibrasyon raporu kalemleri, eşik tablosu |
| Tasarım kapısı bulgu 1–4, n1–n6 (kayıt §2) | Hazır çözüm (şablon, tema okuma), protokol (kapı, taban, GY, kalibrasyon), modül ve etki haritası, setler (kök modüller, `web: False`, `r`, genel profil) |
