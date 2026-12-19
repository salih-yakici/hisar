# RE — Düşünme seviyesi: asistan başına seçilir, seçenekler modelin yeteneğinden

**Durum: sürüm 3 (2026-12-19), TL onaylı (K1–K3; K7 bölme).**
- Dal `claude/re`. Kayıt `docs/denetim/2026-12-19-re.md`. Ekler `docs/planlar/RE-ekler.md`.
- Sürüm 2'nin görme bölümü K7 ile ayrı plana taşındı: `docs/planlar/GR.md`.
- Sürüm 3, sürüm 2'nin düşünme bölümüdür (denetmen: tek başına UYGUN). Kayıt §4'ün bulgu 5'i (düşünme kısmı) ve teslim notu işlendi. §2 public-api ve §3 security koşul 8 de düşünme kısmıyla işlendi.

## Sayfa 1 — TL için

- **TL isteği (2026-12-19, aynen):** "modelin bu effort seviyesini açalım. Asistan özelinde seçilebilsin. Bu model bazında ki özellikler modele göre değişeceği için bunu arayüzde de dinamik yönetibilmeliyiz. Yazılı asistanlarda süre kritik değil. Sesli asistanlarda kritik orada da duruma göre reasoning off yapılabilir zaten."
- **Amaç:** asistan sahibi, modelin cevaptan önce ne kadar düşüneceğini seçer. Seçenekler modelin desteklediği seviyelerden gelir; desteklemeyen modelde alan görünmez.
- **Kabul 1–2:** Davranış adımında Model alanının yanında "Düşünme" seçimi var. Seçenekler modelden gelir (Qwen4: Kapalı, Düşük, Yüksek, Çok yüksek). Yerel 14B modelde alan yok. Seçilen seviye modele gider. Boşsa gönderilmez. Mevcut asistanların sürümü, parmak izi ve davranışı değişmez.
- **Kabul 3–4:** Sesin kendi seçimi vardır, varsayılanı Kapalı. Arama ön kararı, bağlam özeti, yedek model ve yargıçlar hep düşünmesizdir.
- **Kabul 5–6:** Düşünme metni hiçbir yerde gösterilmez, saklanmaz, loglanmaz. Jetonu kullanımda sayılır. Desteklenmeyen seviyeyle kayıt alanlı 422 verir. Model değişirse o seviye gönderilmez.
- **Kabul 7–8:** Genel sohbetin seviyesini kurum yöneticisi seçer, varsayılanı Kapalı. Sunucuda GY ve PY setleri Kapalı, Düşük ve Yüksek ile ölçülür. Yeni asistanın ön değeri bu ölçümle doğrulanır.
- **Riskli alanlar:** veri (genel asistan tablosuna sütun, göç) · kalite veto (ölçüm, ön değer) · güvenlik (düşünme metni) · modüller arası sözleşme (katalog, tanım). Dış API'de şema değişmez, docs/03'e not düşülür. Kiracı riski yok.
- **Kapsam dışı:** görme (GR) · düşünme metnini gösterme · düşünme jetonu üst sınırı · şablon ve pakette seviye · `/v1`'de istek başına seviye · sihirbazdaki araç / skill düzeni.
- **Kararlar:** K1: yeni yazılı asistan model önerisiyle açılır (Qwen4 Yüksek); mevcut asistan, genel sohbet ve ses Kapalı. K2: kurum üst sınırı yok, sınır katalog listesidir. K3: düşünme metni gösterilmez. K7: görme ayrı plandır. Soru yok.
- **Adım → sahip:** 0 TL + devops (sunucuda ön doğrulama) · 1 platform (sözleşme dosyasını bölme) · 2 platform (katalog yeteneği) · 3 devops (katalog satırı) · 4 platform (tanım, ses, genel asistan, göç) · 5 agent (modele gönderme) · 6 frontend · 7 ai-quality (ölçüm) · 8 yönetici (ADR eki) · 9 TL → devops (ölçüm, ön değer).
- **Risk:** orta. Uzun düşünme 8.000 jetonluk cevap sınırını doldurup cevabı kesebilir. Gecikme, GPU yükü ve maliyet artar. Adım 0 başarısız olursa iş durur.

## Teknik ek

### Bugün (ölçüldü, HEAD 4baf0985)

- **Sunucu:**
  - İmaj: `infra/models.toml:84` `vllm/vllm-openai:qwen4@sha256:63a160daa7b2…`.
  - Argümanlar (`:88-93`): `--reasoning-parser qwen4`, `--default-chat-template-kwargs {"enable_thinking": false}`. Düşünme bugün sunucu varsayılanıyla kapalı.
  - Uygulanan örnekleme `generation_config` (0.95 / 20). presence_penalty 0 (Q4).
- **MAY emsali:**
  - Akış: `[…".sampling]` → `inference/domain/sampling.py::parse_sampling` → `contract.py::Model.sampling`, `AvailableModel.sampling` → `GET /models` (`apps/portal_api/api/inference/schemas.py::AvailableModelOut`).
  - Kayıtta katı denetim: `studio/contract/definition.py::Definition._sampling` (422 `sampling.<ad>`).
  - Çağrıda yumuşak denetim: `harness/services/run_graph.py::RunGraph.sampling`.
  - Şablon ve paket reddeder (`template_rules.py:48`, `marketplace/domain/package.py:152`). Şablon güncellemesi taşır (`template_update.py:19`).
- **Gövde ve çağrı türleri:**
  - Gövde: `harness/services/gateway_model.py::GatewayChatModel._body`.
  - Ana koşu `run_graph.py:83`. Yedek modelin `model_kwargs`'ı boşaltılır (`:98`).
  - Özet `r.model`'i kopyalar (`:112`, `context_summary.py:59`).
  - PY planlayıcısı `strong` ile ve `model_kwargs={}` ile kurulur (`:177`).
  - Ön karar kendi modelini kurar, `max_tokens=3` (`retrieval_router.py:32,114`; docs/07:129-130).
- **Düşünme metninin bugünkü yolu:**
  - Akışta `harness/domain/streaming.py::ChunkAccumulator.feed` yalnızca `content` ve `tool_calls` toplar.
  - Akışsızda `gateway_model.py::from_openai` yalnızca `content` ve `tool_calls` okur.
  - Geçmişe dönüşümde `to_openai` düşünme metni yazmaz.
  - Sonuç: `reasoning_content` cevaba, checkpoint'e, `conversation_messages`'a ve log alanlarına girmez. LiteLLM `turn_off_message_logging: true` (`infra/litellm/config.vllm.yaml`), Langfuse'a içerik gitmez.
  - Bekleme iskeleti `components/shared/chat/live-answer.tsx:49`.
- **Kanal ve genel sohbet:**
  - Ses kanalı `engine.py:89`; ayarları `studio/contract/voice_channel.py::VoiceChannel`.
  - Genel sohbet ayarı: `studio/contract/records.py::GeneralAssistantSettings` (tablo `tenant_general_assistant`, göç 0122–0124).
  - Tanım `harness/domain/assistant.py::portal_general_assistant` ile kurulur.
- **Ölçüm koşucusu:**
  - `apps/agent_service/dependencies.py::build_eval_runner` `model_sampling` vermiyor. Ölçümde gelişmiş değerler bugün düşüyor; aynı yol seviyeyi de düşürürdü.
  - Ölçüm betikleri: `evals/engine_bench.py::task_definition`, `evals/planning/run_planning.py`, `evals/patterns/run_retrieval.py`.
- **Kısıtlar:** `request_output_tokens 8000` (`infra/limits.toml:32`) · `delegate_timeout_s 180` · `plan_timeout_s 600` · `litellm_timeout_s 120` (`hisar_core/config.py:102`).
- **Dış API (kayıt §2):**
  - Asistan yolu (`assistant:<slug>`) istekteki `reasoning_effort`'u yok sayar. `reasoning_content` dışarı çıkmaz.
  - Düz model yolu alanı LiteLLM'e "aynen" geçirir (docs/03:2439-2441). Bu bugünkü davranıştır.
- **LiteLLM v1.103.4 (imajda `get_optional_params`, `openai/` sağlayıcısı):**
  - `reasoning_effort` üst düzey alan olarak aynen geçer.
  - Ollama'da `think`'e çevrilir; yerel modele tablo yazılmadığı için hiç gönderilmez.
- **vLLM — yerel kanıt (omni imajındaki 0.26.0, `entrypoints/openai/chat_completion/protocol.py`):**
  - Değerler `none | minimal | low | medium | high | xhigh | max` (:228).
  - Seviye şablona geçer. İstekte `enable_thinking` yoksa `enable_thinking = effort != "none"` olur (:546-547).
  - İstek değeri sunucu varsayılanını ezer (`renderers/params.py:110`).
  - Bu kanıt sunucu imajından değildir (kayıt §4 bulgu 5); asıl doğrulama adım 0'dadır.
- **Boyutlar ve yol başvuruları:**
  - Satır sayıları: `inference/contract.py` 379 (eklemeyle 400'ü aşar → adım 1) · `studio/contract/definition.py` 357 · `gateway_model.py` 208 · `run_graph.py` 223 · `wizard-values.ts` 351.
  - `.claude/agents/rag-engineer.md:122` `backend/modules/inference/contract.py::ModelCatalog.dimensions` yoluna başvurur.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Seviyeyi modele iletmek | (a) standart `reasoning_effort`; (b) `chat_template_kwargs` (`extra_body`); (c) LiteLLM'de model başına sabit parametre; (d) sunucu varsayılanını açmak | (a). LiteLLM aynen geçirir, vLLM şablona ve `enable_thinking`'e kendisi çevirir; eşleme kodu yok. (b) kodun modele özgü bilgi taşıması demektir. (c) ve (d) asistan başına değer veremez. (d) ön kararı ve yargıçları da bozar. |
| Kapalı seviye | `none` göndermek / hiç göndermemek | Boş alan → gönderilmez (bugünkü davranış, parmak izi aynı). Açıkça seçilen Kapalı → `none`. |
| Model yeteneği | Katalog tablosu (MAY) / kodda model adı / LiteLLM `supports_reasoning` | Katalog tablosu (§7.5). LiteLLM bilgisi kendi modelimiz için yok, seviye listesi de vermez. |
| Değer temizleme | MAY kuralı (kayıtta katı, çağrıda yumuşak) | Aynı desen. Tek kural sözleşmede durur, studio ve harness onu kullanır (§6 madde 0). |
| Düşünme metni | Akıtmak / atmak | Atmak, bugünkü kod. Değişmez; testle sabitlenir (security koşul 8). |
| Ön yüz | `NativeSelect` (Model alanı), `enumMap` | Mevcut bileşenler, kütüphane yok. |

Yeni bağımlılık yok (§8).

### Modül ve sözleşme taslağı (alan düzeyi)

- **inference (sözleşme paketi):**
  - `ReasoningEffort`: kapalı değer kümesi, OpenAI / vLLM sözlüğü. Yeni değer önce ön yüz satırını ister.
  - `ReasoningSpec`: `levels` (sıralı), `default` (alan boşken sunucunun uyguladığı), `suggested` (yeni asistanın ön değeri; ölçülen önerilen varsayılan).
  - `Model.reasoning`, `AvailableModel.reasoning`: `ReasoningSpec | None`. Temizleme kuralı da burada.
  - Katalog tablosu `[<arka uç>.models."<anahtar>".reasoning]`. Yalnızca sohbet modelinde olur. `default` ve `suggested` listede olmalı, değilse açılış hatası. Tablo GPU compose'una girmez.
- **Portal `GET /models`:** `AvailableModelOut.reasoning: ReasoningOut | None = None` (varsayılan değersiz).
- **studio:**
  - Alanlar: `Definition.reasoning_effort`, `VoiceChannel.reasoning_effort`, `GeneralAssistantSettings.reasoning_effort`. Üçü de `ReasoningEffort | None = None`; boşken sözlükte yok.
  - Genel asistan ayarı için `tenant_general_assistant`'a nullable sütun (göç).
  - IO şemalarında aynı alan.
  - Kayıtta rolün modelinin listesinde değilse 422 `reasoning_effort` / `voice.reasoning_effort`.
  - Şablon ve paket alanı reddeder. Şablon güncellemesi alanı taşır.
- **harness:**
  - `AssistantDefinition.reasoning_effort`: ses kanalında ses kartının değeri, diğer kanallarda tanımın değeri.
  - Gövdeye yalnızca ana koşu modelinde ve PY planlayıcısında girer. Alt görev kökün değerini devralır. Alt asistan kendi tanımını kullanır.
  - Özet, yedek ve ön karar alanı göndermez; sunucu varsayılanı kapalı.
  - Çağrıda rolün bugünkü listesiyle temizlenir. Düşen değer yalnızca adıyla loglanır.
  - Kablolama `model_reasoning`: üründe ve `build_eval_runner`'da.
- **Dokunulmayan:** guard-service, evaluation yargıcı, voice-agent, LiteLLM yapılandırması, vLLM argümanları (sunucu varsayılanı kapalı kalır, docs/07:129-130 bağımlılığı korunur), `/v1` şemaları.

### docs/03 notları (public-api, kayıt §2)

- **Asistan yolu (agent-service › `assistant:<slug>`), bir satır:**
  - Düşünme seviyesi asistanın tanımından gelir. İstekteki `reasoning_effort` yok sayılır. Düşünme metni yanıtta yer almaz.
  - Düşünme açık asistanda gecikme artar ve düşünme, istekteki `max_tokens` payından harcar.
  - `finish_reason` davranışı (hep `stop`) ayrı iş adayıdır. Bu planda değişmez.
- **Düz model bölümüne not yazılmaz.** Gerekçe:
  - Bugünkü davranış ("LiteLLM'e aynen geçirilir", docs/03:2439) zaten doğru ve yeterli.
  - Düşünmeyi o yolda adıyla belgelemek, müşteriyi `reasoning_content`'in çıkış korumasından geçmediği yola yönlendirir (kayıt §3 kapsam dışı [YÜKSEK]). RE bu yolu ne kötüleştirir ne önerir.
  - Düzeltme ayrı plan; belge o planla yazılır.
- **Dış sözleşme değişiklikleri:** satır yok. Şema değişmez, davranış notu yalnız ekleme.

### Yerleşim önerisi

- Davranış adımında Model alanının yanına, aynı ızgarada "Düşünme". Yetenekler adımına (araç, skill) ve Gelişmiş bölümüne girmez.
- Model değişince desteklenmeyen seçim temizlenir, yeni modelin ön değeri gelir.
- Ses kanalı kartında "Seste düşünme". Ayarlar › Genel asistan'da tek seçim. Sürüm farkında tek satır.
- Metinler `RE-ekler.md` §2'de.

### Etki haritası (§10, ADR-102 madde 4)

Yalnızca ekleme; adı taşınan, silinen ya da değişen yok. Tek istisna adım 1'deki dosya bölmesi; davranışsız taşımadır.
- `from modules.inference.contract import` kullanan 83 dosya (`git grep -l … -- backend evals`) aynı yolu kullanmaya devam eder; paket kökü dışa aktarır. Doğrulama: tam `pytest` ve `ruff`.
- Yol başvurusu `.claude/agents/rag-engineer.md:122` aynı commit'te güncellenir. İleti satırı: `Anayasa metni: ADR-098 ek 5 madde 5 .claude/agents/rag-engineer.md:122 backend/modules/inference/contract.py → backend/modules/inference/contract/<dosya>.py`.

Alan boşken davranış değişmez.

| Tüketici | Adım (sahip) |
|---|---|
| `frontend/src/lib/{openapi.json,api-types.gen.ts}` | 2, 4 (bağlı dosya) |
| Sihirbaz, ses kartı, Ayarlar, sürüm farkı, `wizard-steps.ts`, `lib/models` | 6 (frontend) |
| `build_eval_runner`, `agent_service/wiring/infra.py` | 5 (agent) |
| `evals/engine_bench.py`, `evals/planning/run_planning.py`, `evals/patterns/run_retrieval.py` | 7 (ai-quality) |
| `infra/models.toml` | 3 (devops) |
| docs/02 (sütun), docs/03 (portal şemaları, asistan yolu notu), docs/05 (geçiş notu), docs/07 (ajan), docs/10 (portal) | kodla aynı commit'te, değişen kodun sahibi; docs/03 asistan yolu satırı adım 5'te, public-api onayıyla |

### Adımlar

Sıra: 0 → 1 → 2 → 3 → 4 → (5 ∥ 6) → 7 → 8 → teslim kapısı → push (TL) → 9.

| # | Sahip | Ne | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 0 | TL (sunucu), devops | Ön doğrulama, sunucu imajında (aşağıda). Çıktı kayda ve "Bugün"e. | — | elle, kayda |
| 1 | platform | `inference/contract.py` → `contract/` paketi. Kök dışa aktarır. `.claude/agents/rag-engineer.md:122` yolu aynı commit'te. Davranışsız. | `backend/modules/inference/contract*`, `.claude/agents/rag-engineer.md` (yalnız yol) | tam `pytest`, `ruff` |
| 2 | platform | `ReasoningEffort`, `ReasoningSpec`, ayrıştırma ve açılış denetimi, temizleme kuralı, `GET /models` alanı, docs/03 portal şeması | `backend/modules/inference`, `backend/apps/portal_api/api/inference`, `backend/tests/{modules,contracts}/inference` | birim (ayrıştırma, geçersiz tablo), sözleşme, API; ön yüz `tsc -b`, S18 |
| 3 | devops | Qwen4 `reasoning` tablosu (`levels = ["none","low","high","xhigh"]`, `default = "none"`, `suggested = "high"`; adım 0'da `xhigh` desteklenmiyorsa listeden çıkar). qwen3.8 ve yerel modele tablo yok. | `infra/models.toml` | `test_litellm_config.py`, katalog testleri |
| 4 | platform | Üç alan, 422, şablon ve paket reddi, şablon güncellemesinde taşıma, göç (tek sütun), docs/02, docs/03 | `backend/modules/{studio,marketplace}`, `backend/apps/shared/api/templates.py`, `backend/apps/portal_api/api/studio`, `backend/migrations` | birim; sözleşme (`tests/contracts/studio`: parmak izi değişmez, 422); göç (upgrade / downgrade); API |
| 5 | agent | Tanımdan koşu tanımına, kanal kuralı, gövde, çağrı türleri, çağrıda temizleme, kablolama ve `build_eval_runner`, genel sohbet ayarı, docs/07, docs/03 asistan yolu satırı | `backend/modules/harness`, `backend/apps/agent_service` | birim (çağrı türü başına gövde: ana koşu, planlayıcı, özet, yedek, ön karar, ses); düşünme metni testleri (aşağıda); `test_runner_wiring.py` |
| 6 | frontend | Etiket haritası, sihirbaz seçimi, model değişince temizleme, ön değer, ses kartı, Ayarlar, sürüm farkı, docs/10 | `frontend/src/features/{assistants,tenant}`, `frontend/src/lib/models` | vitest (alan var / yok, model değişimi, 422 alana), kural testleri, ekran görüntüsü |
| 7 | ai-quality | Ölçüm boyutu `--reasoning none,low,high` (PY seti, GY profilleri). Rapor: başarı, p50 / p95 süre, jeton, `length` ile biten cevap oranı, gönderilen seviye (kanıt). Set, eşik ve taban değişmez. | `evals/` | `--dry-run`, `test_eval_patterns.py`, `test_evals_import.py` |
| 8 | yönetici (TL onaylı) | ADR-026 eki RE (`RE-ekler.md` §1) | `docs/adr/README.md` | — |
| 9 | TL → devops | Sunucuda ölçüm; ardından `suggested` ölçülen değerle | sunucu; `infra/models.toml` | rapor |

- **Göç başı:** adım 4. Commit'ten önce `alembic heads` tek baş göstermeli.
- **ADR-098 ek 2:**
  - Adım 2 ve 4'ün commit'inde ön yüz `npx tsc -b --noEmit` ile `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil olmalı.
  - Yeni alanlar varsayılan değersiz `T | None = None` yazılır. Daraltılmazlar, çünkü boş değer "gönderme, sunucu varsayılanı" demektir.
  - Yeni değer kümesinin ilk tüketicisi adım 6'dır.
- **Dağıtım notu:** yeni kısıt anahtarı yok. Sunucuda `update.sh` yeterli. vLLM yeniden başlamaz: seviye istek alanıdır, `infra/models.toml`'daki tablo GPU compose'una girmez.

### Adım 0 — ön doğrulama (kayıt §4 bulgu 5)

- **Neden plan onayından önce koşulmadı:**
  - Sunucu imajı (`vllm-openai:qwen4@sha256:63a1…`, yapı f247de72) yalnızca GPU sunucusunda çalışır (amd64, H200).
  - Sunucuya erişim TL üzerindendir; yerelde koşulamaz.
  - Yerel kanıt başka bir vLLM'den (omni 0.26.0). Bu yüzden ilk iş adımıdır ve sonucu adım 1'den önce kayda girer.
- **Bakım penceresi:** gerekmez. vLLM argümanları değişmez, yeniden başlatma yoktur. İstekler uygulama sunucusundan, açık modele, kurum dışı bir deneme anahtarıyla atılır. Yük birkaç kısa istektir.
- **Okunan (her seviye için `none`, `low`, `high`, `xhigh`):**
  - `reasoning_content` uzunluğu, `completion_tokens`, `content`'in bozulmaması.
  - Araç tanımlı istekte `tool_calls`'ın ayrışması (düşünme açık ve kapalı).
  - `/tokenize` ile seviyenin istemin başını değiştirip değiştirmediği (önek önbelleği).
  - LiteLLM ve koruma üzerinden akışlı istekte cevabın bozulmaması.
- **Durdurma koşulları (biri olursa iş durur, TL'ye seçenek gider):**
  1. `reasoning_effort` yok sayılıyor: `high` ile `none` arasında `reasoning_content` ve `completion_tokens` farkı yok.
  2. `none` düşünmeyi kapatmıyor.
  3. Düşünme açıkken araç çağrısı ayrıştırıcısı bozuluyor: çağrı `content` ya da `reasoning_content` içinde kalıyor, `tool_calls` boş.
  4. LiteLLM ya da koruma, düşünmeli akışı bozuyor: hata, boş cevap ya da kesik çerçeve.
- **Durdurmayan:** bir seviye desteklenmiyorsa (ör. `xhigh`) adım 3'te listeden çıkar. Seviye istemin başını değiştiriyorsa risk notu yazılır.

### Düşünme metni testleri (security koşul 8)

Adım 5'te yazılır. Sahte geçit, hem akışlı hem akışsız yanıtta `reasoning_content` döner. Metin şu yerlerde yer almamalı:
- yanıt (cevap metni, `metadata`, akış parçaları; asistan yolu ve portal);
- checkpoint durumu (thread iletileri);
- `conversation_messages`'a giden kayıt (conversations sözleşme tarafı, platform adım 4'ün sözleşme testine bir satır);
- log kayıtları (yakalanan log alanlarında metin parçası aranır);
- Langfuse: LiteLLM `turn_off_message_logging: true` yapılandırma testinde zaten sabit (`backend/tests/test_litellm_config.py:21`); RE bunu değiştirmez, teslimde aynı test koşar.

### Doğrulama

- Hedefli testler adım tablosundaki gibi. Tam koşu teslim kapısından önce bir kez.
- **Kabul 2:** gövde testi; kayıtlı eski tanımın parmak izi testi.
- **Kabul 4:** çağrı türü başına gövde testi.
- **Kabul 5:** yukarıdaki testler.
- **Kabul 8 ve önek önbelleği:** adım 0 ve 9; sunucu, TL. Yerelde ölçüm yok.

### Riskler

- **Cevap kesilmesi:** düşünme 8.000 jetonluk çıktı sınırının içinde harcanır. Ölçüm `length` oranını verir. Gerekirse kurum panelinden sınır ya da `thinking_token_budget` ayrı işte gelir.
- **Gecikme:** alt asistan (180 sn), plan (600 sn) ve akışsız çağrı (120 sn) sınırları ölçümde izlenir.
- **GPU ve maliyet:** düşünme üretilen jetonu katlar, eşzamanlılık düşer. Düşünme jetonu çıktı fiyatından faturalanır. Platform sınırı katalogdaki listedir (K2).
- **Plan kalitesi:** PY sunucu ölçümünde plan modları zayıf çıktı. Düşünme planlayıcıda yardımcı da olabilir, bozabilir de; ölçüm ayırır.
- **Kapsam dışı, mevcut durum (kayıt §3):** doğrudan model API'sinde `reasoning_content` çıkış korumasından geçmiyor. RE bu durumu kötüleştirmez ve bu yolu duyurmaz. Düzeltme ayrı plan.

### İzleme

| İstek | Madde |
|---|---|
| "modelin bu effort seviyesini açalım" | Hazır çözüm (`reasoning_effort`), adım 0–5 |
| "Asistan özelinde seçilebilsin" | Kabul 1–2, `Definition.reasoning_effort`, adım 4, 6 |
| "model bazında … arayüzde de dinamik" | Katalog `reasoning` tablosu, `GET /models`, adım 2, 3, 6 |
| "Yazılı asistanlarda süre kritik değil" | K1 (yeni yazılı asistan Yüksek), ölçüm adım 7, 9 |
| "Sesli asistanlarda … reasoning off yapılabilir" | Kabul 3, `VoiceChannel.reasoning_effort` (Kapalı) |
| Görme ("image işleme … ekle") | K7: `docs/planlar/GR.md` |
