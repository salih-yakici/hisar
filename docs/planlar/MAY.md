# MAY — Model ayarları: ekranda yalnızca model adı, asistan başına gelişmiş model parametreleri (model başına şema)

**Durum: sürüm 1 (2026-12-06), TL onayı ve denetmen tasarım kapısı bekliyor.** Dal `claude/ma` (main 1a7f5c32'den;
MY main'de). Kod `MA` kapanmış bir planın adı (`docs/planlar/MA.md`, merkezi ayarlar, 2026-10-28) olduğu için bu
plan **MAY** (Model AYarları) adını taşır; dal adı değişmez. Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (2026-12-06, aynen):** "modellerde strong medium vs bunları kaldıralım direkt model ismi ne ise o
gözüksün, ayrıca modelin temperature ayarı, top-k ayarı ve diğer advanced ayarlarını da seçebilmemiz lazım
arayüzden, qwen 4'te farklı parametreler vs var, model bazında dinamik olabileceği için ileride ona göre tasarla
bunu". Geri bildirim (Q4, 2026-12-06): "çok basit, temel şeyler; çok döngüye giriyoruz."

**Ne:**
1. **Ad:** portalda ve operatör konsolunda "strong", "medium", "judge" gibi rol adları görünmez; her yerde modelin
   adı (ör. `hisar-qwen4-35b-a3b`) görünür.
2. **Gelişmiş ayarlar:** asistan sihirbazının Davranış adımında açılır kapanır "Gelişmiş" bölümü. İçindeki alanlar
   modelin kendi listesinden gelir (ör. Qwen için top_p, top_k, min_p, presence_penalty); her alan modelin izin
   verdiği aralıkta, yanında modelin önerdiği değer yazar. Boş bırakılan alan modele gönderilmez, model kendi
   önerisiyle çalışır. Değer asistanın sürümünde saklanır, her konuşmada modele gider.
3. **Model başına, ileriye dönük:** hangi parametrenin hangi aralıkla açık olduğu model kataloğunda
   (`infra/models.toml`) model başına yazılır. Qwen4 farklı parametre ya da farklı öneri getirirse yalnızca o modelin
   satırları değişir, kod değişmez. Model değişince yeni modelde olmayan ya da aralık dışı kalan değer düşer, asistan
   çalışmaya devam eder.

**Neden (ölçüldü):**
- Asistan ekranları modelin adını zaten gösteriyor (H18). Rol adı bugün şu yerlerde görünüyor: konsolun Modeller
  tablosundaki "Roller" sütunu, model listesi yüklenmeden ya da asistanın rolü artık yokken gösterilen yedek metin,
  şablon dosyaları (`model: strong`).
- Sıcaklık bugün var: sihirbazda "Yaratıcılık" (0–1). Öteki örnekleme ayarları hiç yok; model sunucusu bugün
  kendi önerisini uyguluyor.

**Yönetici önerisi (ad konusu, seçenek açılmadı):** asistan içeride yine **rolü** saklar; ekranda yalnızca modelin
adı görünür. Gerekçe: Q4'te strong rolü Qwen 3.8'den Qwen4'e geçince bütün asistanlar kendiliğinden yeni modele geçer.
Asistan modeli doğrudan adla tutsaydı Qwen 3.8 beklemeye alınınca her asistan "Bu model şu an kapalı" hatası verirdi
ve tek tek taşınması gerekirdi. Bu yol anayasadaki "kod model adını bilmez, rolü bilir" kuralını bozmaz. Şablon
dosyasında `model: strong` kalır (dosya kod gibidir; model değişince şablon değişmesin).

**Kapsam dışı:** düşünme kipi (Qwen "thinking"; ajan akışını etkiler, ayrı iş), en çok çıktı tokeni (kurum
kısıtıdır), Playground'un model sekmesi, şablon ve pazaryeri paketinde gelişmiş ayar, dış API (`/v1`; müşteri bu
parametreleri kendi isteğinde zaten gönderebilir), kurum bazlı sınır.

**TL kararları (öneriyle):**
- **K1 — Sıcaklık nerede kalsın?** Öneri: bugünkü "Yaratıcılık" alanı aynen kalır (0–1; şablon, Playground ve
  değerlendirme de onu kullanıyor), etiketi "Yaratıcılık (temperature)" olur ki bulunsun; Gelişmiş bölüm öteki
  parametreleri gösterir. Alternatif: sıcaklık da modelin listesine girer (aralık ve öneri modelden, ör. 0–2);
  şablon, Playground ve değerlendirme sözleşmesi değişir, iş yaklaşık iki katı.
- **K2 — Boş bırakılan alan ne yapsın?** Öneri: modele gönderilmez, model sunucusu modelin kendi önerisini uygular
  (bugünkü davranış); ekranda "Önerilen: 20" yazar. Mevcut asistanların cevabı değişmez, kalite ölçümü gerekmez.
  Alternatif: katalogdaki önerilen değer her istekte gönderilir; bütün asistanların davranışı değişebilir (ör.
  tekrar cezası), sunucuda ölçüm gerekir.

**Kabul ölçütü:**
- Portalda ve konsolda rol adı (strong, medium, judge …) görünmez; model seçiminde, asistan listesinde, sürüm
  farkında ve konsol Modeller tablosunda model adı görünür.
- Sihirbazda Gelişmiş bölümü seçili modelin parametrelerini, aralığını ve önerisini gösterir; parametresi olmayan
  modelde "Bu model için ayarlanabilir parametre yok" yazar.
- Kaydedilen değer bir sonraki konuşmada modele gider (birim testte istek gövdesinde görülür); boş alan gitmez.
- Asistanın modeli değişince (ya da rolün modeli değişince) yeni modelde olmayan değer gönderilmez, asistan hata
  vermez; asistan yeniden kaydedilince değer düşer.
- Aralık dışı ya da bilinmeyen parametreyle kayıt 422 alanlı hata verir.
- Mevcut asistanların kayıtlı sürümü ve parmak izi değişmez.

| Adım | Ne | Sahip |
|---|---|---|
| 1 | Model kataloğunda parametre şeması; kurumun model listesinde şema | platform-engineer |
| 2 | Asistan tanımında `sampling`; kayıtta denetim | platform-engineer |
| 3 | Ajan çağrısında değerleri modele geçirme | agent-engineer |
| 4a | Ekranda rol adı yerine model adı | frontend-engineer |
| 4b | Sihirbazda Gelişmiş bölümü, sürüm farkında gösterim | frontend-engineer |
| 5a | Qwen 3.8 ve yerel modelin parametre satırları | devops |
| 5b | Qwen4'ün parametre satırları (Q4 main'e girince) | devops |
| 6 | ADR-026 eki (MAY) | yönetici (TL onaylı) |

Sıra: Q4'ün kod adımları ve teslim kapısı biter → 1 → 2 → (3 ∥ 4a ∥ 4b) → 5a → 6 → inceleme → teslim kapısı →
push (TL). 5b: Q4 ve MAY'den hangisi main'e sonra girerse o dalda (Teknik ek › Q4 ile sıra).

**Riskler:**
- Önerilen değerler (katalogdaki `default`) modelin kendi yapılandırma dosyasından alınır; dosya erişimi olmazsa
  TL'den sunucuda tek komut çıktısı istenir (adım 5a).
- Ön yüz şema dosyası tam 400 satırda; yeni alan ayrı dosyaya yazılır (adım 4b).
- Q4 kabulü gecikirse Qwen4'ün satırları (5b) gecikir; Gelişmiş bölüm o modelde boş görünür, başka etkisi yok.

## Teknik ek

### Bugün (ölçüldü)

- **Rol ve ad (H18 K1):** `backend/modules/inference/contract.py::AvailableModel` "rol saklanır, ekranda modelin gerçek
  adı görünür"; `ModelCatalog.available_models` yalnızca `ASSISTANT_ROLES = ("strong", "medium")`. Portal `GET /models`
  (`backend/apps/portal_api/api/inference/models.py`, `AvailableModelOut`) `{role, name, context}` döner.
  - Ön yüz: `frontend/src/lib/models/hooks.ts::useModelLabel` (bilinmeyen rolde `?? role` → rol adı görünür),
    `frontend/src/lib/models/distinct.ts::distinctModels` (aynı modele giden roller tek satır),
    `frontend/src/features/assistants/components/wizard/step-behavior.tsx:51` ve
    `frontend/src/components/shared/playground/controls-parts.tsx:41` (liste boşken `{ role: model, name: model }` →
    rol adı seçenek metni). `useModelLabel` tüketicileri: `assistant-mode.tsx:257`, `assistants-list.tsx:251`,
    `lifecycle/diff-view.tsx:49`, `wizard/step-try.tsx:229`.
  - Konsol: `frontend/src/features/ops/components/models-panel.tsx` "Roller" sütunu (masaüstü tablo `TableHead`
    "Roller", dar ekran kartı `[k("Roller"), listOrDash(m.roles)]`); `models-panel.test.tsx:96` `getByText("strong")`.
  - Hızlı başlangıç `frontend/src/features/api-keys/quickstart.ts::MODEL_ROLES` rolü yalnızca adı seçmek için kullanır;
    ekranda ad ve açıklama görünür.
  - Şablon: `catalog/*.yaml` (9 dosya + `catalog/marketplace/hisar-sample/package.yaml`) `model: strong`;
    `frontend/src/features/ops/components/template-draft-editor.tsx:112` yer tutucu; docs/03:571, :2325.
- **Sıcaklık:** `backend/modules/studio/contract/definition.py::Definition.temperature` (0–1, `_basics`),
  `backend/apps/shared/api/templates.py::DefinitionIO.temperature` (`ge=0, le=1`),
  `backend/modules/harness/domain/assistant.py::AssistantDefinition.temperature`,
  `backend/modules/harness/services/run_graph.py:64-66` → `GatewayChatModel(temperature=assistant.temperature)`.
  Ön yüz "Yaratıcılık" (`step-behavior.tsx:76-87`, `controls-parts.tsx::TemperatureRange`). top_k vb. hiçbir yerde yok
  (`git grep -n -i "top_p\|top_k\|min_p\|presence_penalty" -- backend frontend/src` yalnızca arama `top_k`'sı).
- **Ajan isteği:** `backend/modules/harness/services/gateway_model.py::GatewayChatModel` (kendi `BaseChatModel`'imiz,
  ADR-041; `ChatOpenAI` değil) gövdeyi `_body`'de kurar: `model`, `temperature`, `messages`, `max_tokens?`,
  `metadata`, `user?`, `tools?`. Yedek model `run_graph.py:76` `model_copy(update={"model_name": fallback_name})`.
- **LiteLLM (birincil kaynak, imaj `v1.103.4@sha256:8a372e5c…` içinde `litellm/utils.py:4898`
  `add_provider_specific_params_to_optional_params`):** sohbet modelleri `openai/` sağlayıcısıyla kayıtlı
  (`backend/modules/inference/domain/providers.py:66`); bu sağlayıcıda OpenAI dışı her parametre (`top_k`, `min_p`,
  `repetition_penalty`) `extra_body`'ye konur (`drop_params: true` yalnızca desteklenmeyen OpenAI parametresini
  düşürür). Ollama'da (`ollama_chat`) aynı parametreler istek `options`'ına gider
  (`llms/ollama/chat/transformation.py` `"options": optional_params`); Ollama'nın adı `repeat_penalty`'dir,
  `repetition_penalty` değil.
- **vLLM (birincil kaynak, yerel `vllm/vllm-omni` imajındaki vLLM 0.26.0; sunucu imajı v0.30.0, aynı mekanizma
  adım 5a'da sunucu logunda doğrulanır):** `vllm/config/model.py:294` `generation_config: str = "auto"` (modelin
  `generation_config.json`'ı varsayılan örnekleme olur); `entrypoints/openai/chat_completion/protocol.py:250-252`
  `top_k`, `min_p`, `repetition_penalty`, `:219` `top_p`; istek bunları vermezse `default_sampling_params`'tan
  (temperature, top_p, top_k, min_p, repetition_penalty). `presence_penalty` istekte yoksa 0.0.
- **Kayıtlı tanım:** `Definition.to_dict` varsayılan alanı yazmaz ("eski tanımların parmak izi değişmesin");
  emsal `context_keep_pct` (BGD): sözleşmede `int | None`, `DefinitionIO`'da `None` varsayılanlı, harness'a taşınır,
  şablon dışa aktarmada yalnızca doluysa.
- **Boyutlar:** `definition.py` 364, `contract.py` (inference) 288, `catalog.py` 216, `gateway_model.py` 193,
  `run_graph.py` 175, `frontend/src/features/assistants/schemas.ts` **400** (sınır), `step-behavior.tsx` 271,
  `wizard-values.ts` 240 satır.
- **Q4 (dal `claude/q4`, sürüm 3 @ c2da12a9 UYGUN, `03b0ded2`):** kod adımları (0–6) henüz yazılmadı; `models.toml`'a
  `qwen4-35b-a3b` (active, 8008) bloğu ekler, `qwen3.8-27b` ve `qwen3guard-8b` beklemeye alınır, roller qwen4'e. Q4
  main'e yalnızca sunucu kabulünde (S6) girer.
- `components/ui`'da açılır kapanır bileşen yok; ön yüzde `<details>` emsali `features/evaluations/components/
  agent-expectations.tsx:44`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Ek parametreyi modele iletmek | (a) LangChain `ChatOpenAI(model_kwargs / extra_body)`; (b) kendi `GatewayChatModel`'imize alan; (c) LiteLLM'de model başına sabit `litellm_params` | (b), adı LangChain'deki gibi `model_kwargs`. `ChatOpenAI` kullanılmıyor (ADR-041: müşteri anahtarı, hata eşlemesi, koruma kendi geçidimizde); (c) asistan başına değer veremez. Gövdeye düz alan yazmak yeter: LiteLLM `openai/` sağlayıcısında OpenAI dışı adı kendisi `extra_body`'ye taşır (kaynak: Bugün). |
| Boş alanda modelin önerisi | (a) katalog önerisini her istekte göndermek; (b) göndermemek, vLLM'in `generation_config: auto`'su | (b) (K2 önerisi): vLLM'in kendi mekanizması, davranış değişmez. |
| Parametre şeması nerede | (a) `infra/models.toml` model bloğunda alt tablo; (b) `limits.toml`; (c) veritabanı + konsol | (a): modelin özelliğidir, modelle birlikte değişir; tek kaynak §7.5 / ADR-026. Kurumdan kuruma değişmez, kısıt değildir (§7.10 ölçütü). |
| İzinli ad listesi | (a) serbest ad; (b) sözleşmede kapalı liste (vLLM örnekleme sözlüğü), model hangilerini açtığını seçer | (b): gövdeye serbest anahtar yazmak `model`, `metadata`, `api_base` gibi denetim alanlarını ezebilir; liste değer kümesi (`StrEnum`) olunca ön yüz etiketi `enumMap` ile derleme zamanında eksiksiz. Yeni ad = sözleşmede bir değer + ön yüzde bir satır (enum ekleme kuralı). Model başına dinamiklik (hangi parametre, aralık, öneri) katalogda. |
| Form | (a) react-hook-form içinde şemadan üretilen alanlar; (b) yeni form kütüphanesi | (a): yığında (§8). Açılır bölüm `<details>` (emsal var), yeni shadcn bileşeni yok. |
| Değer temizleme | ortak yardımcı tablosu | Karşılığı yok; tek kural `modules.inference.contract.clean_sampling` (studio katı, harness yumuşak kullanır), ön yüzde aynası `lib/models/sampling.ts`. İkinci kullanıcı var (studio + harness). |

### Etki haritası (§10)

Arama (depo kökünden): `git grep -n "AvailableModel\b\|available_models\|AvailableModelOut" -- backend frontend/src`,
`git grep -n "DefinitionIO\|Definition(\|from_definition\|validated(" -- backend`,
`git grep -n "GatewayChatModel(\|model_copy(update" -- backend evals`,
`git grep -n "useModelLabel\|distinctModels\|name: model }\|name: value }" -- frontend/src`,
`git grep -n "roles" -- frontend/src/features/ops`.

| Değişen ad | Tür | Tüketici → güncelleyen / adım |
|---|---|---|
| `inference.contract.AvailableModel` (+`sampling`), `Model` (+`sampling`) | ekleme (varsayılanlı) | `ModelCatalog.available_models`, `apps/shared/wiring/catalog.py` (yeni `assistant_sampling`), `apps/agent_service/wiring/infra.py`, portal `AvailableModelOut` → platform-engineer, adım 1; harness bağlaması → agent-engineer, adım 3 |
| Portal `GET /models` yanıtı (+`sampling`) | üretilen şema | `openapi.json`, `api-types.gen.ts` (bağlı dosya, adım 1); ön yüz `lib/models` → frontend-engineer, 4b; docs/03:526 → adım 1 |
| `studio.contract.Definition` (+`sampling`), `validated(…, sampling_params=)` | ekleme + saklanan veri | `DefinitionIO` (portal ve ops şeması: `openapi.json`, `ops-openapi.json`, iki `*.gen.ts`), `AssistantDefinitionsService._validated`, `template_rules.parse_template` (ret), `template_export` (yazmaz), `apply_template` (asistanın değeri korunur), pazaryeri `package.py:156` (ret) → platform-engineer, adım 2; `AssistantDefinition.from_definition`, `assistant_resolver.py:104` → agent-engineer, adım 3; ön yüz `wizard-values.ts`, `schemas.ts`, `lifecycle.ts`, `diff-view.tsx` → 4b; docs/03:571 → adım 2 |
| Kayıtlı `definition` JSON (`studio` sürümleri) | saklanan veri | göç yok: anahtar yoksa yazılmaz, parmak izi aynı (`context_keep_pct` emsali); `evaluation/services/runner.py:53`, `harness/services/agent_sources.py:130` `from_dict` ile okur → değişmez, çünkü ekleme |
| `GatewayChatModel` (+`model_kwargs`), `RunGraph` / `AgentRunner` (+`model_sampling`) | ekleme | `run_graph.py`, `agent_runner.py`, `apps/agent_service/dependencies.py` → agent-engineer, adım 3; `retrieval_router.py:115`, `dependencies.py:161` (ölçüm ajanı) → değişmez, çünkü alan varsayılanı boş; docs/07 → adım 3 |
| `useModelLabel` / seçim yedeği (rol metni yerine) | davranış (yalnızca ön yüz) | `assistant-mode.tsx`, `assistants-list.tsx`, `diff-view.tsx`, `step-try.tsx`, `step-behavior.tsx`, `controls-parts.tsx` → frontend-engineer, 4a |
| Konsol Modeller "Roller" sütunu | görünüm | `models-panel.tsx`, `models-panel.test.tsx`, docs/10 → 4a. `OpsModelOut.roles` (ops şeması, docs/03:1303) değişmez, çünkü alan kaldırma ayrı daraltma olur; ekran kullanmasa da şema durur |
| `infra/models.toml` (+`[…models."x".sampling]`) | yapılandırma | `inference/domain/catalog.py` ayrıştırır (adım 1); `gpu_compose.py`, `litellm_deployments.py`, `hisar_guard.py`, `gpu/model_states.py`, `smoke.py`, `gpu_targets.py` → değişmez, çünkü bilinmeyen alt tabloyu okumaz (`spec.get` ile tek tek alan); `update.sh` `infra/models.toml` değişince APP yeniden kurar (`infra/host/affected.py:26`) → değişmez |
| "Yaratıcılık" etiketi | görünen metin | `step-behavior.tsx`, `controls-parts.tsx`, `diff-view.tsx`, `locales/en` → 4b (K1 kararına bağlı) |

Dış yüzey (`/v1`, Agent Protocol, `/v1/runs`, docs/03 dış bölümler): **değişmez**; `GET /models` ve asistan tanımı
portal API'sidir. public-api-engineer onayı gerekmez.

### Tasarım

**Modül (§2):** şema ve temizleme kuralı **inference**'ın (model kataloğu); asistan alanı **studio**'nun; çağrı
**harness**'ın. Yeni tablo, göç, olay yok.

**Sözleşme taslağı (`backend/modules/inference/contract.py`):**

```python
class SamplingName(StrEnum):
    """Asistanda ayarlanabilen örnekleme parametresi (vLLM / OpenAI sözlüğü; MAY). Model hangilerini açtığını
    models.toml'da seçer; yeni ad önce ön yüz satırı, sonra burada (enum ekleme kuralı)."""
    TOP_P = "top_p"
    TOP_K = "top_k"
    MIN_P = "min_p"
    PRESENCE_PENALTY = "presence_penalty"
    FREQUENCY_PENALTY = "frequency_penalty"
    REPETITION_PENALTY = "repetition_penalty"

# Ad → (tamsayı mı, alt sınır, üst sınır): vLLM'in geçerli aralığı; models.toml aralığı bunun içinde olmalı
SAMPLING_BOUNDS: dict[SamplingName, tuple[bool, float, float]] = {...}

@dataclass(frozen=True)
class SamplingParam:
    name: SamplingName
    integer: bool
    low: float
    high: float
    default: float          # modelin önerisi (generation_config.json / model kartı); ekranda "Önerilen"
    step: float | None = None

def clean_sampling(values: Mapping[str, object], params: Sequence[SamplingParam]
                   ) -> tuple[dict[str, float | int], tuple[str, ...]]:
    """(geçerli değerler, düşenlerin adları): şemada olmayan ad, sayı olmayan (bool dahil), aralık dışı ya da
    tamsayı alanda kesirli değer düşer."""
```

`Model.sampling: tuple[SamplingParam, ...] = ()`, `AvailableModel.sampling: tuple[SamplingParam, ...] = ()`.

**Katalog (`infra/models.toml`, adım 5a / 5b):**

```toml
[vllm.models."qwen3.8-27b".sampling]          # asistanın Gelişmiş bölümü (MAY); default = modelin önerisi
top_p = { min = 0.05, max = 1.0, default = <generation_config>, step = 0.05 }
top_k = { min = 1, max = 100, default = <generation_config> }
min_p = { min = 0.0, max = 0.5, default = <generation_config>, step = 0.01 }
presence_penalty = { min = 0.0, max = 2.0, default = <model kartı>, step = 0.1 }
```

Ayrıştırma (`backend/modules/inference/domain/sampling.py`, `catalog.py::_model` çağırır): yalnızca `kind = "chat"`
modelde; ad `SamplingName`'de; `min ≤ default ≤ max`, aralık `SAMPLING_BOUNDS` içinde; tamsayı adda değerler
tamsayı; aksi `ModelCatalogError` (açılışta yakalanır). Emekli modelde aranmaz.

**Asistan tanımı (`Definition.sampling`, saklanan biçim `{"top_k": 20, "top_p": 0.8}`):** boşken sözlükte yok
(parmak izi). `validated(…, sampling_params: Mapping[str, Sequence[SamplingParam]] | None = None)` (rol → şema):
verilmişse `clean_sampling` düşen ad döndürürse 422 `validation_error`, `details[].field = "sampling.<ad>"`;
verilmemişse (taslak, ölçüm kurulumu) yalnızca `SamplingName` ve `SAMPLING_BOUNDS` denetimi. Portal kaydında
`AssistantDefinitionsService` kurumun şemasını `assistant_sampling(catalog)` bağlamasından alır. Şablon
(`parse_template`) ve pazaryeri paketi `sampling` taşımaz (ret); şablon güncellemesi (`apply_template`) asistanın
değerini korur; dışa aktarma yazmaz. `DefinitionIO.sampling: dict[str, float] | None = None` (varsayılan değersiz,
üretilen tipte `?:`; daraltılmayacak, çünkü `None` ile boş aynı anlam).

**Çağrı (harness):** `AssistantDefinition.sampling`; `RunGraph` rolün güncel şemasını `model_sampling(role)` ile alır,
`clean_sampling(assistant.sampling, şema)[0]` → `GatewayChatModel(model_kwargs=…)`; `_body` bu anahtarları gövdeye
yazar (ad listesi kapalı olduğu için denetim alanlarıyla çakışmaz). Yedek model kopyasında `model_kwargs={}` (yedek
başka model olabilir; kendi önerisiyle çalışır). Özet katmanı aynı modeli kullanır (bugünkü sıcaklık gibi).

**Veri akışı:** sihirbaz (şema `GET /models`'tan) → `PUT /assistants/{id}` `definition.sampling` → studio denetler,
sürüme yazar → agent-service koşusu → `clean_sampling` (rolün bugünkü modeli) → LiteLLM `/chat/completions` gövdesi →
`openai/` sağlayıcısı `extra_body` → vLLM. Boş alan hiç gitmez → vLLM `generation_config`.

**Ön yüz:** `frontend/src/lib/models/sampling.ts` (ad → etiket ve kısa açıklama `enumMap(samplingNameValues)`,
`cleanSampling` aynası), `frontend/src/features/assistants/components/wizard/sampling-card.tsx` (`<details>`
"Gelişmiş"; seçili modelin şemasından sayı alanları; yer tutucu "Önerilen: {{value}}"; "Önerilene dön" alanı boşaltır;
model değişince form değeri yeni şemayla temizlenir), `wizard-values.ts` gövdeye yalnızca temiz değeri yazar,
`lifecycle.ts` / `diff-view.tsx` `sampling` farkını "top_k 20 → 40" biçiminde gösterir. `schemas.ts` 400 satırda:
alan şeması `sampling.ts`'ten tek satırla gelir; satır sayısı aşılırsa önce davranışsız bölme (ayrı commit, §4.2.12).

**Yama değildir, çünkü:** parametre LiteLLM'in kendi `extra_body` yolundan, boş alan vLLM'in kendi
`generation_config` mekanizmasından; ad listesi değer kümesi deseni (§5, kayıt defteri); rol → ad ayrımı ADR-026'nın
kendisi. Model başına özel kod yok.

### Adımlar (adım başı commit)

**Adım 1 — platform-engineer.** `backend/modules/inference/contract.py`, `backend/modules/inference/domain/sampling.py`
(yeni), `backend/modules/inference/domain/catalog.py`, `backend/apps/portal_api/api/inference/{models,schemas}.py`
(`AvailableModelOut.sampling: list[SamplingParamOut] | None = None`, ad `SamplingName`), `apps/shared/wiring/catalog.py`
(`assistant_sampling`); docs/03:526; üretilen `openapi.json` + `api-types.gen.ts` (bağlı dosya).
- **Test (§9 birim + sözleşme):** `tests/modules/inference` (ayrıştırma: bilinmeyen ad, sınır dışı aralık, default
  aralık dışı, tamsayı adda kesir, sohbet dışı modelde tablo, emekli modelde yok sayılır; `clean_sampling` düşürme
  durumları, `True` sayı sayılmaz), `tests/contracts/inference/test_model_catalog.py` (`available_models` şemayı
  taşır), portal `GET /models` testi. Ön yüz `npx tsc -b --noEmit` + `npx vitest run src/i18n-keys.test.ts
  src/enum-maps.test.ts` yeşil (ADR-098 ek 2).

**Adım 2 — platform-engineer.** `backend/modules/studio/contract/definition.py` (alan, `to_dict` / `from_dict`,
`validated`), `backend/modules/studio/domain/{template_rules,template_export,template_update}.py`,
`backend/modules/studio/services/definitions.py`, `backend/modules/marketplace/domain/package.py`,
`backend/apps/shared/api/templates.py` (`DefinitionIO.sampling`), `backend/apps/portal_api/wiring/studio.py`;
docs/03:571 (tanım maddesi: `sampling`, boş = modelin önerisi; "`model` rol, ekranda model adı"); üretilen dört dosya.
`definition.py` 400'ü geçecekse doğrulama `clean_sampling`'e yaslanır (yeni yardımcı yok).
- **Test:** `tests/modules/studio`, `tests/contracts/studio` (boş `sampling` sözlükte yok ve eski parmak izi aynı;
  gidiş-dönüş; şemalı kayıtta bilinmeyen ad / aralık dışı 422 `sampling.<ad>`; şemasız denetimde ad ve sınır; şablon
  ve paket reddi; dışa aktarma yazmaz; şablon güncellemesi korur), portal asistan kayıt testi (PUT ile saklanır,
  422 alanı), `tests/test_openapi_contract.py`. Ön yüz tsc + iki kural testi yeşil.

**Adım 3 — agent-engineer** (1–2'den sonra; sahipler arası zincir: 1–2 incelemesi önce, ADR-098 ek 5 madde 2).
`backend/modules/harness/domain/assistant.py`, `backend/modules/harness/services/{gateway_model,run_graph,
agent_runner}.py`, `backend/apps/agent_service/{dependencies.py,wiring/infra.py}`; docs/07 (ajan isteği: gelişmiş
parametreler, yedekte gönderilmez).
- **Test:** `tests/modules/harness` (gövdede `top_k` var; rolün modeli şemasız → yok; aralık dışı → yok; yedek
  kopyada yok; boş → anahtar yok), `tests/agent_service` (taslak koşusu `sampling` ile), `tests/modules/harness/
  test_chat_service.py`.

**Adım 4a — frontend-engineer** (bağımsız; 1'i beklemez). `frontend/src/lib/models/hooks.ts` (yüklenirken boş,
yüklenip bulunamayınca "Kullanılamayan model"), `step-behavior.tsx` ve `controls-parts.tsx` seçim yedeği (rol metni
yok), `frontend/src/features/ops/components/models-panel.tsx` ("Roller" sütunu ve kart satırı kalkar),
`locales/en`; docs/10 (Modeller tablosu).
- **Test:** `models-panel.test.tsx` (rol metni yok, ad var), `lib/models` testleri (yedek metin), etkilenen dört
  bileşenin vitest dizinleri; `npx tsc -b --noEmit`.

**Adım 4b — frontend-engineer** (1–2'den sonra). `frontend/src/lib/models/sampling.ts` (yeni),
`frontend/src/features/assistants/components/wizard/sampling-card.tsx` (yeni), `step-behavior.tsx`,
`frontend/src/features/assistants/{wizard-values,schemas,lifecycle}.ts`, `lifecycle/diff-view.tsx`,
`assistant-wizard.tsx` (yeni asistanda `sampling` boş), K1'e göre "Yaratıcılık (temperature)" etiketi, `locales/en`;
docs/10 (Davranış adımı › Gelişmiş). Görsel doğrulama: sihirbaz Davranış adımı açık / kapalı, dar ekran, ekran
görüntüsü.
- **Test:** `sampling.test.ts` (temizleme), `sampling-card.test.tsx` (şemadan alanlar, öneri metni, parametresiz
  model metni, model değişince değer düşer), `wizard-values.test.ts` (boş gitmez), `lifecycle.test.ts`,
  `src/features/assistants`, kural testleri, `enum-maps.test.ts`.

**Adım 5a — devops** (1'den sonra). `infra/models.toml`: başlık yorumuna `sampling` tablosu (ne, kim okur, default
kaynağı); `qwen3.8-27b` (vLLM) ve `qwen2.5-14b` (Ollama; `repetition_penalty` yok, Ollama adı farklı) tabloları.
`default` değerleri modelin sabitlenmiş sürümdeki `generation_config.json`'ından (yoksa model kartından), kaynak
yorumda; dosyaya erişilemezse TL'den GPU'da `cat /data/models/<dir>/generation_config.json` çıktısı (Ollama:
`ollama show qwen2.5:14b --parameters`). docs/15 › Yaşam döngüsü › Ekle'ye "sohbet modelinde `sampling` tablosu"
satırı; docs/05 model parametreleri cümlesi.
- **Test:** `tests/modules/inference`, `tests/contracts/inference` (gerçek katalog ayrışır), `tests/test_gpu_*`,
  `tests/test_update_plan.py`; `make models` çıktısı değişmez (`git diff --exit-code infra/compose.gpu.models.yml`).

**Adım 5b — devops** (Q4 ile sıra aşağıda). `qwen4-35b-a3b` bloğuna `sampling` tablosu, aynı kaynak kuralıyla;
aynı testler. Sunucuda açılış logundaki "default sampling parameters" satırı TL'nin Q4 S4 kontrolünde zaten okunuyor;
değer tabloyla karşılaştırılır.

**Adım 6 — yönetici (ajan dışı, TL onaylı commit, anayasa değişikliği incelemesi).** `docs/adr/README.md` ADR-026'ya
ek (taslak aşağıda).

**Q4 ile sıra:** Q4'ün kod adımları ve teslim kapısı önce (aynı anda tek aşama kodu, §10); MAY kodu Q4 sunucu
adımları sürerken yazılabilir (sunucu adımı kod aşaması değil). 5b: Q4 main'e önce girerse MAY dalı main'i birleştirir
ve 5b'yi yazar; MAY önce girerse 5b `claude/q4` dalında, main birleştirildikten sonra, bu planın adımı olarak (Denetim
satırı MAY kaydı). Q4 reddedilirse 5b düşer.

### Anayasa / ADR etkisi

Anayasa değişmez (§7.5 korunur: kod rolü bilir, ad yalnızca `models.toml`'da). ADR-026 eki (taslak):

> **Ek (MAY, 2026-12-xx): model başına örnekleme parametreleri ve ekranda ad.** Sohbet modeli `models.toml`'da
> `[…models."<anahtar>".sampling]` alt tablosuyla asistanda ayarlanabilen parametreleri, aralığını ve önerisini
> (modelin `generation_config.json`'ı ya da model kartı) bildirir; adlar sözleşmedeki kapalı listeden
> (`SamplingName`). Asistan değeri sürümünde `definition.sampling` olarak saklar; boş alan gönderilmez (vLLM
> `generation_config`). Asistan modeli rolle tutmayı sürdürür (H18 K1); ekranda yalnızca modelin adı görünür.
> Model ya da rolün modeli değişince yeni şemada olmayan değer gönderilmez. Reddedilenler: asistanın modeli adla
> tutması (beklemeye alınan modelde bütün asistanlar durur); serbest parametre adı (denetim alanlarını ezebilir);
> önerinin her istekte gönderilmesi (bütün asistanların davranışı değişir, K2). Geri dönüş: tablolar silinirse
> Gelişmiş bölüm boşalır, kayıtlı değerler gönderilmez.

### Doğrulama

- Arka uç (`backend-gates`): adım başı hedefli testler (yukarıda), `uv run --frozen ruff check .` ve
  `ruff check --config pyproject.toml ../evals ../infra`; şema değişen adımda `npm run gen:api` ve ön yüz tsc + iki
  kural testi. Tam `pytest -q` yalnızca teslim kapısından önce.
- Ön yüz (`frontend-gates`): `gen:types` + `git diff --exit-code` üretilen tipler, `npx tsc -b --noEmit`, `npm run lint`,
  `npx prettier --check src e2e`, `npx vitest run`.
- Görsel: sihirbaz Davranış › Gelişmiş (açık / kapalı, parametresiz model, dar ekran), konsol Modeller tablosu.
- E2E yok (TL istemedi); kalite ölçümü yok (K2 önerisinde davranış değişmez).
- Teslim kapısı (`auditor`), `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.

### İzleme

| İstek | Madde |
|---|---|
| "strong medium vs bunları kaldıralım direkt model ismi ne ise o gözüksün" | Yönetici önerisi, adım 4a, kabul 1 |
| "temperature ayarı" | K1, adım 4b (etiket) |
| "top-k ayarı ve diğer advanced ayarlarını da seçebilmemiz lazım arayüzden" | Tasarım › Sözleşme, adım 1–4b |
| "qwen 4'te farklı parametreler vs var, model bazında dinamik" | `models.toml` model başına `sampling`, adım 5a / 5b, ADR-026 eki |
| "ileride ona göre tasarla" | Model değişince temizleme (`clean_sampling`), yeni ad = enum ekleme kuralı |
| "çok basit, temel şeyler" | Göç yok, yeni bağımlılık yok, dış API yok, iki karar sorusu |

### Sürüm geçmişi

- Sürüm 1 (2026-12-06): ilk sürüm.
