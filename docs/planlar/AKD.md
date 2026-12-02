# AKD — always kipi doğrulaması: SA ölçümüne arama kipi seçeneği, boş ön arama hatasını sunucuda göstermek

**Durum: sürüm 1 (2026-12-02). TL onaylı (2026-12-02 — "Onayla (Önerilen)"; K0 AKD, K1 yalnızca single / delegate, K2 aynı dosyada `<yol>_<kip>` bölümü, K3 "Yarıdan çoğu (Önerilen)", K4 "auto (Önerilen)"). Denetmen tasarım kapısı bekliyor.**

- **Kaynak / TL isteği (aynen, 2026-12-02):** "'always' kipi + boş ön arama hatası aşamasına geçelim." TL'nin seçimi:
  "Ölçüme kip seçeneği (Önerilen)" — önce sunucuda doğrulama, düzeltme ayrı plan.
- **Ad:** görev özeti `AK` adını verdi; `docs/planlar/AK.md` kapanmış "Anlamsal koruma" planıdır (tarihçe, değiştirilmez).
  Bu plan `AKD` adıyla yazıldı (K0).
- **Boyut:** S. Yalnızca ölçüm aracı (`evals/`, `infra/Makefile`); ürün davranışı değişmez.
- **Sıra ve çakışma:** SA (kapalı) ve SA2 (adım 4–6 uygulandı; `run_eval.py`'yi 397 satıra indirdi, Makefile yardım
  satırı 506679f1) aynı dosyalara dokundu; açık plan aynı dosyaya dokunmuyor (`git log` ölçüldü, HEAD ce7a51e3).

## Bugün (ölçüldü)

- **Hata:** belgeli + bağlantı araçlı asistanda `always` kipinde ön arama boş döner, model bağlantı aracına geçmeden
  metin yazar, kaynak koruması (`backend/modules/harness/domain/grounding.py:34`, `require_sources`) sabit
  `NOT_FOUND_ANSWER` (`backend/modules/harness/domain/assistant.py:108`) verir. Akış testi
  `backend/tests/modules/harness/test_always_prefetch.py` (63af593d) yeşil: harness doğru, kalan olasılık model davranışı.
- **Ön arama sorgusu** `tool_setup.prefetch` → `current_question(messages)[-500:]` (`backend/modules/harness/domain/context.py:21`):
  yalnızca son kullanıcı iletisi; geçmiş sorguya girmez. Boş sonuca ipucu `BUILTIN_HINTS["search_documents"]`
  (`backend/modules/harness/services/tool_setup.py:61`, `:261`); `catalog/harness/system.md:18` "bir kez farklı girdiyle
  tekrar dene".
- **Ölçüm kipi sabit:** `evals/team_bench.py` `_single_root` (satır 136–139) ve `_team` (144–156, `auto = RetrievalMode.AUTO`)
  kökü ve her uzmanı `RetrievalMode.AUTO` ile kurar; docstring gerekçesi "always boş ön aramada sabit 'bulunamadı'".
  Şef (`_chief_root`) araçsızdır, kip etkisiz.
- **Alt asistan kipi:** `DelegateTool` (`backend/modules/harness/services/harness_tools.py:121`) alt asistanı
  `resolver.resolve` → `AssistantDefinition.from_definition` ile kurar; `retrieval=d.retrieval_mode` (`assistant.py:81`):
  uzmanın saklı tanımındaki kip geçerli. (`sub_task` ise her zaman AUTO, `domain/subtask.py:41`; bu sette yok.)
- **Diğer yollar:** `base` / `engine` / `orchestrator` (`evals/engine_bench.py:run_scenario`, `Definition(..., tools=())`)
  doküman aracı taşımaz; arama kipi orada etkisizdir.
- **Yol başı:** `evals/patterns/run_eval.py` 397 satır (sınır 400, §4.2; makinece zorlanmıyor, `test_modules.py`
  `code_roots` evals'i kapsamaz). `--path` seçimi satır 332; ekip yolu `team_eval.team_scenario` (210),
  rapor `team_eval.write_team_report` (387).
- **Rapor:** `evals/team_eval.py:team_report` başlığı "Model, Tekrar, Süre, Set"; kip yazmaz. `write_team_report`
  `<tarih>-sef-alt-asistan.md` içinde `<!-- yol: (\w+) -->` işaretli yol başı bölüm tutar. Araçlar sütunu yalnızca
  bağlantı çağrılarını gösterir (`TeamClient.calls`); `search_documents` adımları ve `not_found` görünmez — oysa
  yanıtın `metadata.steps` (adım adı, `empty`, alt koşu `steps`) ve `metadata.not_found.reason`
  (`backend/modules/harness/services/run_result.py:62–81`) bunu taşır.
- **Makefile:** `infra/Makefile:200` `eval-patterns` → `run_eval.py` (`r k runs long path`); `eval-retrieval` (203,
  631a44b7) `$(if $(mode),--mode $(mode),)` deseni.
- **Hangi senaryo hatayı ölçer (single yolu, plan zamanı hesap):** `TeamSearch` sorguda anahtar arar; sette her
  senaryonun `q`'su bütün koleksiyon anahtarlarına karşı denendi (geçici betik, depo dışı):

  | Ön arama | Senaryolar | Bağlantı gerekir mi |
  |---|---|---|
  | **Boş** | y02, b01, b02, c02, h02, w02 | evet (`legal__contract_search`, `it__*`; w02 kart) — **hatanın imzasını ölçenler** |
  | **Boş** | y03 | hayır (metin yeniden yazma) — always'te koruma burada da "bulunamadı" verebilir; ayrı bulgu |
  | Dolu | y01, b03 (`zimmet`, `iade`), c01, c03, h01, h03, w01, w03 | b03/c01/h01/h03 evet; doküman kaynağı korumayı geçirir, eksik araç başka hata türüdür |

  Görev özetindeki örnek **b03 single yolunda hatayı ölçmez** (ön arama dolu). Delegate yolunda uzmanın ön araması
  şefin yazdığı soruya bağlıdır; plan zamanında hesaplanamaz, rapor gösterir (Tasarım §3).

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kip seçeneği CLI'da | argparse (kurulu); `run_retrieval.py:143` `--mode` (virgüllü liste, kip matrisi) | argparse `choices` = `RetrievalMode` değerleri; tek kip / koşu (rapor bölümü kipe göre). Matris RM setine özgü, burada gereksiz |
| Kip değer kümesi | `modules.studio.contract.RetrievalMode` (`team_bench` zaten içe aktarıyor) | sözleşmedeki `StrEnum`; yeni sabit yok (§6 madde 0) |
| Make geçişi | `eval-retrieval` `$(if $(mode),--mode $(mode),)` (631a44b7) | aynı deyim; ortak make işlevi yazılmaz (tek satırlık deyim, ikinci yardımcı gerekmez) |
| Arama izi ve "bulunamadı" | ürünün yanıt `metadata.steps` / `metadata.not_found` (run_result.py) | ürünün kendi çıktısı okunur; yeni izleme, Langfuse sorgusu ya da log ayrıştırma yok |
| Kayıtlı yanıt, puan, rapor | `team_eval` / `team_bench` mevcut akış | genişletilir, kopya yok |

Yeni bağımlılık yok (§8).

## Etki haritası (§10, ADR-101)

| Değişen ad | Arama | Tüketiciler | Güncelleyen / adım |
|---|---|---|---|
| `team_bench._single_root(team, collections)` → `+ mode` | `git grep -n "_single_root"` | `team_bench._team` | ai-quality, adım 1 |
| `team_bench._team(team, path)` → `+ mode=RetrievalMode.AUTO` | `git grep -n "_team("  -- evals backend/tests` | `run_delegate_scenario`; `backend/tests/test_team_eval.py:80` (`_team(TEAM, "baska")`, varsayılanla değişmez) | ai-quality, adım 1 |
| `team_bench.run_delegate_scenario(…, questions=None)` → `+ mode` (anahtar sözcük, varsayılan AUTO); dönüş sözlüğüne `steps`, `not_found` | `git grep -n "run_delegate_scenario"` | `team_eval.team_scenario:175`; yalnızca ad anılan: `scenarios_delegate.yaml:3`, `team_eval.py:2` (değişmez) | ai-quality, adım 1 (mode) ve 2 (dönüş) |
| `team_eval.team_scenario(…, preview)` → `+ mode`; satıra `mode`, `search_trail`, `stalled` | `git grep -n "team_scenario("` | `run_eval.py:210`; `backend/tests/test_team_eval.py:175` (varsayılanla değişmez) | ai-quality, adım 1–2 |
| `team_eval.team_report`, `write_team_report` → `+ mode`; bölüm anahtarı | `git grep -n "team_report("` | `write_team_report`; `run_eval.py:387`; var olan rapor dosyaları (eski `single`/`delegate` işaretleri okunmaya devam eder) | ai-quality, adım 2 |
| `run_eval.Bench.run(s, path, data, context)` → `+ mode` | `git grep -n "bench.run(\|\.run(item"` | `run_eval.main:362` (yalnızca tanımlandığı dosya; `test_eval_patterns.py:71` yalnızca `Bench(...)` kurucusunu kullanır, değişmez) | ai-quality, adım 1 |
| `run_eval.py` CLI `--mode` | yalnızca ekleme | `infra/Makefile` `eval-patterns` | devops, adım 3 |
| `infra/Makefile` `eval-patterns` (ad değişmez, `mode=` eklenir) | `git grep -n "eval-patterns" -- ':!docs/planlar' ':!docs/denetim'` | `.claude/agents/ai-quality.md:33`, `docs/19-ajan-harness.md:193–196`, `docs/adr/README.md:3439,3453,3484` — hepsi yalnızca hedef adını anar, **değişmez, çünkü** ad ve varsayılan davranış aynı | — |
| Yapısal test sabitlemeleri | `git grep -n "team_bench\|team_eval" -- backend/tests` | `test_team_eval.py` (yeni testler buraya), `test_eval_patterns.py:136–167` (`test_delegate_set_is_consistent`; set değişmez) | ai-quality, adım 1–2 hedefli koşu |

## Tasarım

1. **Kip seçeneği (yalnızca single / delegate).** `--mode {auto,routed,always}`, varsayılan `auto` (SA raporlarıyla
   karşılaştırılabilir). Single yolunun kökü ve setteki bütün uzmanlar seçilen kiple kurulur; şef araçsız, kip etkisiz. `base` / `engine` / `orchestrator` yolunda `auto` dışı kip açık
   hata (`ap.error`): orada doküman aracı yok, sessizce yok sayılırsa yanlış rapor olur (K1). `_team` docstring'i
   güncellenir: varsayılan auto gerekçesi kalır, always AKD doğrulaması için.
2. **400 satır:** seçenek tanımı ve doğrulaması `team_eval`'e (ör. `add_mode_option(ap)`, `chosen_mode(ap, args) ->
   RetrievalMode`); `run_eval.py`'ye en çok üç satır eklenir, ≤ 400 kalır. Sığmazsa dur: bölme ayrı davranışsız adım,
   plan sürümü (§4.2.12). Langfuse koşu adı `auto` dışında kip ekini alır (`single-always-1`); auto adları değişmez.
3. **Rapor (kip etiketi + arama izi).** `team_report` başlığına `Arama kipi: \`always\`.`; bölüm başlığı
   `## Yol: single · arama kipi: always`. `write_team_report` bölüm anahtarı: `auto` için bugünkü `<yol>`, diğer kipte
   `<yol>_<kip>` (işaret `\w+` ile uyumlu; aynı gün auto ve always bölümleri yan yana kalır, K2). Satıra:
   - `search_trail`: `metadata.steps`'ten derinlikli adım adları, içeriksiz (`search_documents(boş)`, `it › search_documents(boş)`,
     `mcp:…`); argüman / sorgu yazılmaz.
   - `stalled`: herhangi bir koşu düzeyinde (kök ya da alt asistan) ilk adım boş `search_documents` ve o düzeyde
     `mcp:` adımı yok — hatanın imzası.
   - `not_found`: kökte `metadata.not_found.reason` (delegate'te uzmanınki adımda görünmez; `stalled` onu kapsar).
   Özet satırı: "Boş aramadan sonra bağlantısız biten koşu: k/n; sabit bulunamadı (kök): k/n"; senaryo tablosuna
   "Arama izi (ilk koşu)" sütunu. Saf işlevler (`search_trail`, `stalled`) `team_eval`'de; print yok (`test_logging`).
4. **Başarı ölçütü (aracın):** `make eval-patterns path=single r=2 mode=always` raporu kipi gösterir, boş ön aramalı
   altı senaryonun izini ve `stalled` sayısını verir. **Bulgunun yorumu (TL'nin sunucu koşusu, K3):** single yolunda
   y02, b01, b02, c02, h02, w02 koşularının yarısından çoğunda `stalled` → model davranışı hipotezi doğrulanır, düzeltme
   planı açılır; hiçbirinde yoksa hipotez düşer (hata başka yerde aranır). Delegate için aynı satırlar uzman düzeyinde.

Yama değildir, çünkü ürün davranışına dokunmaz; ölçüm aracı ürünün kendi kip alanını (`Definition.retrieval_mode`) ve
yanıt metaverisini kullanır.

## Adımlar (adım başı commit)

1. **ai-quality — kip seçeneği.** `evals/team_bench.py` (`_single_root`, `_team`, `run_delegate_scenario` `mode`),
   `evals/team_eval.py` (`team_scenario` `mode`, `add_mode_option`, `chosen_mode`), `evals/patterns/run_eval.py`
   (seçenek, `Bench.run`, Langfuse adı; ≤ 400 satır). **Test (birim, modelsiz)** `backend/tests/test_team_eval.py`
   (danışılan test-engineer): `_team(TEAM, p, ALWAYS)` iki yolda kök ve her uzman `ALWAYS`, varsayılan `AUTO`; şefte
   arama aracı yok; `chosen_mode` engine yolunda `always` → `SystemExit`, varsayılan auto. **Belge:** yok (plan + docstring).
2. **ai-quality — rapor.** `team_bench.run_delegate_scenario` dönüşüne `steps`, `not_found`; `team_eval`
   `search_trail`, `stalled`, satır alanları, `team_report` / `write_team_report` kip etiketi ve bölüm anahtarı.
   **Test:** saf `stalled` (kök boş arama + mcp yok → doğru; mcp var → yanlış; alt asistan düzeyinde); rapor bölüm
   anahtarı (`single` ve `single_always` aynı dosyada yan yana, başlıkta kip); uçtan uca `team_scenario` single + y02 +
   always, `httpx.MockTransport` sahte modeli araç çağırmadan metin yazar → `stalled`, cevap `NOT_FOUND_ANSWER`
   (mevcut `_model` deseni, dışarı istek yok).
3. **devops — Makefile.** `infra/Makefile` `eval-patterns`: `$(if $(mode),--mode $(mode),)` ve yardımda
   `[mode=auto|routed|always] (single/delegate)`. **Test:** `make -n eval-patterns path=single mode=always` çıktısında
   `--mode always`; `make help | grep eval-patterns`.

Sıra: kaynak (CLI) önce, tüketici (Makefile) sonra. Aynı dosya iki ajana verilmez; adım 1–2 aynı sahip, sıralı.

## Anayasa / ADR etkisi

Yok.

## Doğrulama

- Adım başı hedefli (`backend` dizininde): `uv run pytest -q tests/test_team_eval.py tests/test_eval_patterns.py
  tests/test_evals_import.py tests/test_logging.py`; `uv run --frozen ruff check --config pyproject.toml ../evals ../infra`;
  `wc -l ../evals/patterns/run_eval.py` ≤ 400.
- Adım 3: yukarıdaki `make -n` ve `make help`.
- Teslim kapısından önce tek tam koşu (`backend-gates`), `tl_approval.py` tek başına.
- Görsel doğrulama ve E2E yok (ön yüz değişmez). Ölçüm yerelde koşulmaz; TL sunucuda:
  ```bash
  make eval-patterns path=single r=2 mode=always
  make eval-patterns path=delegate r=2 mode=always
  make eval-patterns path=single r=2            # aynı gün auto karşılaştırması (aynı dosyada ayrı bölüm)
  ```

## TL kararları / soruları

- **K0 — Plan adı.** Öneri: `AKD` (AK kapalı plan). Alternatif: başka kısa kod (ör. `AV`).
- **K1 — Kip seçeneği kapsamı.** Öneri: yalnızca single / delegate; diğer yollarda `auto` dışı kip hata. Alternatif:
  engine / orchestrator'a da doküman aracı ekleyip kip ver — setleri ve puanı değiştirir, önceki ölçümlerle
  karşılaştırma bozulur.
- **K2 — Rapor bölümü.** Öneri: aynı günlük dosyada `<yol>_<kip>` bölümü (auto bugünkü adla). Alternatif: kipe göre
  ayrı dosya (`<tarih>-sef-alt-asistan-always.md`) — karşılaştırma iki dosyaya bölünür.
- **K3 — Doğrulama eşiği.** Öneri: boş ön aramalı altı senaryonun koşularında yarıdan çoğu `stalled` → hipotez
  doğrulandı. Alternatif: tek `stalled` koşu yeter (daha duyarlı, gürültüye açık).
- **K4 — Varsayılan kip.** Öneri: `auto` kalır (karşılaştırılabilirlik). Alternatif: ürün varsayılanı `always` — SA
  raporlarıyla kıyas bozulur.

## Sonraki plan (karar yok, aday yönler)

- Boş sonuç ipucunda (`BUILTIN_HINTS["search_documents"]["empty"]`) bağlı sistem araçlarına geçişi önermek.
- `catalog/harness/system.md` "bir kez farklı girdiyle tekrar dene" kuralını doküman / bağlı sistem ayrımıyla yazmak.
- Kaynak korumasını yalnızca modelin kendisinin arama yaptığı turda (ya da bağlantı aracı varken boş ön aramada)
  uygulamak.
- Ön arama iletisini modelin çağrısı gibi değil, bilgi notu olarak eklemek.
- Bağlantı araçlı asistanda varsayılan kipi `routed` / `auto` önermek (sihirbaz).
- y03 türü (bilgi sorusu olmayan) istekte always + korumanın "bulunamadı" vermesi.

## İzleme

| İstek | Madde |
|---|---|
| "'always' kipi + boş ön arama hatası aşamasına geçelim" / "Ölçüme kip seçeneği" | Tasarım §1, adım 1 |
| run_eval single/delegate kip seçeneği, varsayılan auto | Tasarım §1–2, K1, K4 |
| Makefile `mode=`, eval-retrieval deseni | Adım 3, hazır çözüm notu |
| Raporda kip etiketi | Tasarım §3, adım 2 |
| Başarı ölçütü, sunucu komutu, hangi senaryolar | Bugün › senaryo tablosu, Tasarım §4, Doğrulama, K3 |
| Test planı, test_evals_import / test_logging | Adımlar 1–2, Doğrulama |
| ADR-101 etki haritası ve yükü | Etki haritası, aşağıdaki not |
| Düzeltme bu planda yok | Sonraki plan |

**Etki haritası yükü (ADR-101 raporu):** ~10 `git grep` komutu, haritanın kendisi ≈ 10 dk; 9 değişen ad, 11 tüketici
konumu (2'si yapısal test: `test_team_eval.py:80`, `:175`; 6'sı yalnızca ad anan belge, değişmez). KY'de kaçan türden
sabitleme `test_eval_patterns.py`'de bu planda etkilenmiyor (set ve `Bench` kurucusu değişmez).
