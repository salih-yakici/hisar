# RM — Asistan başına arama kipi (`auto` / `routed`): selamlaşmada doküman araması yok

**Tamamlandı (2026-11-24, adım 1–9):** teslim kapısı 2. tur UYGUN (`docs/denetim/2026-11-24-rm-teslim-2.md`); 1. tur
ŞARTLI UYGUN (`docs/denetim/2026-11-24-rm-teslim.md`). Adım 10 ölçümden sonra ayrı küçük planla (`docs/denetim/2026-11-24-tl-karar-rm-adim10.md`).

**Durum: sürüm 4 (2026-11-24). Sürüm 3 @ 2ce9580d UYGUN (`docs/denetim/2026-11-24-rm-v3-tasarim.md`); sürüm 4 TL'nin
K4 kararını değiştirir (varsayılan `always`, `routed`'a geçiş yeni adım 10, ölçüm koşuluyla), adım 5 metnini sabitler ve
sahip onaylarını / incelemelerini (`docs/denetim/2026-11-24-rm-onaylar.md`) işler (§ "Şart → madde (sürüm 4 kaydı)");
TL'ye gösterilecek, denetmen tasarım kapısı (4. tur) bekliyor. Kod durumu: adım 1 @ 9181fbb7, adım 8 @ 0c66dc0f, adım 2
@ afecb58a commit'li; adım 1 ve 8'in sürüm 4 düzeltmeleri yeni commit'lerle (geçmiş yeniden yazılmaz).** Önceki zincir:
sürüm 2 @ d0115916 UYGUN (`docs/denetim/2026-11-24-rm-v2-tasarim.md`); sürüm 1 @ 533cc2c1 ŞARTLI UYGUN
(`docs/denetim/2026-11-24-rm-tasarim.md`).
TL kararları — sürüm 1 (2026-11-24, soru kartı): K1 "Kalsın (Önerilen)", K2 "Kısa model çağrısı (Önerilen)", K4 "routed
(Önerilen)" (sürüm 4'te değişti), K9 "Kaynağı değiştiren commit'ler (Önerilen)"; K3, K5, K6, K7, K8 "Hepsi kabul
(Önerilen)". Sürüm 2 (sürüm 1 kaydının şartlarına): şart 1 "İlk araç turu bitene kadar metni tut (Önerilen)"; şart 4
"Şablon talimatını düzelt (Önerilen)"; K9 "Evet, kalıcı kural (Önerilen)". Sürüm 3: "fabrika düzeltmesini plana ekle."
Sürüm 4 (2026-11-24): K4 "Önce always, ölçümden sonra routed (Önerilen)"; adım 5 metni "ai-quality metni (Önerilen)".
TL onayı (sürüm 4): —

- **Kaynak / TL isteği (aynen):** "ben bir agent'a merhaba dediğimde bile rag yapıyor neden?" · "bu konu da langchain
  kullanıyoruz zaten, ona uygun şekikde auto, routed, şeklinde ayıralım bence."
- **TL kararları (bağlayıcı, görev özetinden):** asistan başına kip, LangChain'in kendi mekanizmalarıyla: `auto` (model
  araç çağrısıyla karar verir; LangGraph agentic RAG) ve `routed` (ucuz bir ön süzgeç aramanın gerekip gerekmediğine
  karar verir; gerekiyorsa bugünkü ön arama ya da ilk turda zorunlu araç). Bugünkü davranışın (`always`) ayrı kip olarak
  kalması TL sorusudur (K1). "Dokümanlarda bu soruya cevap bulamadım" sabit cevabı yalnızca aramanın gerçekten koştuğu
  turda. Eşikler parametrik (`infra/limits.toml` + panel; ölçülen değer "önerilen varsayılan"). Ölçüm sunucuda güçlü
  modelle, işin sonunda; yerelde ölçüm yok. Yeni kütüphane yok (anlamsal yönlendirici paketi §8'de yok; gerekirse TL'ye
  seçenek).
- **Boyut:** orta. harness (motor, kaynak koruması, yeni yönlendirici servisi), studio sözleşmesi + portal şeması, iki
  kısıt anahtarı, sihirbaz kartı, değerlendirme seti, belgeler. Göç yok (tanım JSONB içinde).
- **Sıra ve çakışma:** ekibin ilk gerçek işi (`docs/denetim/2026-11-24-tl-karar-as-d.md`). Açık plan yok; AS tamam
  (`docs/denetim/2026-11-24-as-teslim-2.md`). Aynı dosyalara son dokunan planlar: TA (`Definition.browser`, parmak izi
  deseni), AM / AM3 (`tool_choice` ölçümü, alt görev), UY (uydurma ölçümü), DZ4 (kısıt anahtarları).

## Bugün (ölçüldü)

**Davranışın kaynağı (kod):**
- `backend/modules/harness/domain/assistant.py::AssistantDefinition.prefetch_search` (varsayılan `True`);
  `from_definition` bunu `"search_documents" in d.tools` ile türetir. Yani arama aracı olan **her** asistanda ön arama
  açıktır; tanımda ayar yok. `require_sources` aynı yerde `bool(set(d.tools) & DOCUMENT_TOOLS)`.
- `backend/modules/harness/services/engine.py::AgentEngine._prefetch` (görev özetindeki `Engine._prefetch`; sınıfın adı
  `AgentEngine`): `action is None`, `prefetch_search`, araç var, `sub.resuming` ve `recovered` değilse
  `ToolSetup.prefetch`'i çağırır; akışta `step_started` ve `step` olayı yazar, adımı `seal_step` ile mühürler.
- `backend/modules/harness/services/tool_setup.py::ToolSetup.prefetch`: sorgu `current_question(messages)[-500:]`;
  `toolbox.run("search_documents")` `tool_call_timeout_s` ile; sonuç `tool_result.classify/render`; modele
  `hisar_injected` işaretli yapay bir asistan araç çağrısı (`prefetch-<12 hex>`) ve araç iletisi olarak eklenir.
- `backend/modules/harness/domain/subtask.py::narrowed`: alt görevde `prefetch_search=False, require_sources=False`.
- `GENERAL_ASSISTANT` (yalnızca `calculate`) `prefetch_search=False`; `DOCUMENT_ASSISTANT` varsayılanla (açık).
- Arama aracının açıklaması `backend/modules/harness/services/toolbox.py` `search_documents`: "... Her soruda önce bunu
  kullan." `DOCUMENT_ASSISTANT` talimatı: "Cevap vermeden önce search_documents ile ilgili dokümanlarda ara." Aynı cümle
  kök şablonda: `catalog/general-document.yaml` (sürüm 2) talimatının ilk maddesi; katalogdaki öteki şablonlarda ve
  `catalog/harness/system.md`'de "önce ara" yok (`system.md`: "Bilgi bir araçtan … gelebiliyorsa önce aracı çağır").
  Şablondan kurulan asistan talimatı kopyalar; şablonun yeni sürümü yalnızca `available_update` bildirimi doğurur,
  uygulanması kurumun kararıdır ve sonuç taslaktır (`studio/domain/template_update.py`, SK, ADR-080).
- Akış kapısı: `run_layers.py::stream_graph` metin parçasını yalnızca `r.grounded()` doğruyken akıtır; ön arama
  atlanan turlar `r.recovered` (DBOS kurtarması; önceki adımlar `restore_trail` ile araç iletilerinden geri yüklenir) ve
  `r.sub.resuming` (alt görev / alt asistan devamı) (`engine.py::_prefetch` koşulu).
- Sihirbazda radyo grubu bileşeni yok: `frontend/src/components/ui/` altında `radio-group.tsx` yok; üçlü seçim elle
  yazılmış (`features/assistants/components/wizard/mcp-picker.tsx` `role="radiogroup"`; benzerleri
  `avatar-picker.tsx`, `api-connect-form.tsx`). `radix-ui` (`frontend/package.json`) ve `shadcn` CLI kurulu.

**Kaynak koruması iki yerde, iki farklı kuralla (ölçülen tutarsızlık):**
- Akış: `backend/modules/harness/services/run_layers.py::RunState.grounded` — dayanaklı sayılan adım önekleri
  `("mcp:", "assistant:", SUB_TASK_STEP)`.
- Son cevap: `backend/modules/harness/services/run_result.py::finish_answer` — önekler `("mcp:", "sub_task:")`;
  **`assistant:` yok.** Alt asistan adımları `assistant:<slug>` adıyla yazılıyor
  (`backend/modules/harness/services/harness_tools.py`, `step_name = f"assistant:{slug}"`). Sonuç: belgeli asistan
  cevabı yalnızca alt asistandan aldıysa akışta metin akar, sonda `NOT_FOUND_ANSWER` ile değiştirilir.
- İki kural da "arama koştu mu" sormuyor: aracı olan asistanda kaynak yoksa her cevap sabit "bulunamadı" olur. Ön arama
  kapatılırsa "merhaba" cevabı bu yüzden "Dokümanlarda bu soruya cevap bulamadım" olurdu. Yani TL'nin "yalnızca arama
  koştuysa" kararı kip için ön koşuldur.

**Ölçüm (yönetici, yerel, portal API'si, İK politika asistanı):** "merhaba" → `steps: [search_documents]`,
`sources: 6`, ~28 sn, cevap olağan selam; "nasılsın?" → aynı, ~23 sn. Selam cevabına 6 kaynak eklenir, arayüz
gösterebilir.

**Yetenek denemesi (planlayıcı, depo dışı geçici dizin, §10 › Kanıt; kalite ölçümü değildir):** yerel Ollama 0.35.1,
`qwen2.5:14b`, OpenAI uyumlu uç, tek `search_documents` aracı, kısa talimat ("Cevap vermeden önce search_documents ile
ara"):

| İleti | `tool_choice` yok / `auto` | `required` | adlı araç `{"type":"function","function":{"name":"search_documents"}}` | `none` |
|---|---|---|---|---|
| merhaba | araç yok, selam | **araç yok** | **araç yok** | araç yok |
| nasılsın? | araç yok | **araç yok** | **araç yok** | araç yok |
| yıllık izin kaç gün? | `search_documents` | `search_documents` | `search_documents` | **`search_documents`** |

Sonuç: **Ollama `tool_choice`'u yok sayıyor** (`required` ve adlı araç çağrı üretmedi, `none` çağrıyı engellemedi).
Yerelde "ilk turda zorunlu araç" çalışmaz. Aynı denemede model talimata rağmen selama araç çağırmadı; ama "yılda 2,5
gün" uydurması (docs/07) tek örnekle çürütülemez — `auto`'nun küçük modeldeki riski sürüyor.

Yönlendirici denemesi (aynı model, `temperature 0`, `max_tokens 3`, "kurum dokümanlarında arama gerekir mi? Yalnızca
EVET ya da HAYIR"): 12 iletinin 12'si beklenen yönde (selam, hal hatır, teşekkür, "bunu madde madde yaz", "veda e-postası
taslağı yaz" → HAYIR; izin, mesai, uzaktan çalışma, "selam, uzaktan çalışma hakkım var mı?" → EVET); süre ilk çağrıda
1,9 sn, sonra 0,54–0,74 sn. Uygulanabilirlik kanıtıdır, kalite ölçümü değil; kalite sunucuda (Doğrulama › Ölçüm).

**`tool_choice` geçmişi:** `GatewayChatModel.bind_tools` `tool_choice`'u gövdeye koymaz
(`backend/modules/harness/services/gateway_model.py`); gerekçe docs/07 › Alt görev: "`tool_choice` model geçidine
gönderilmez: çerçevenin tipli sonuç değeri geçitte reddedildi (ölçüm 2026-10-31)". O değer çerçevenin `ToolStrategy`
için verdiği `"any"`'dir (`langchain/agents/factory.py`: `tool_choice = "any" if structured_output_tools else
request.tool_choice`); test `backend/tests/modules/harness/test_subtask.py::test_subtask_request_never_carries_tool_choice`.
Sunucuda (vLLM, `--enable-auto-tool-choice --tool-call-parser qwen3_coder`) adlı araç / `required` desteği bu depoda
ölçülmedi.

**Kurulu sürümler (`backend/uv.lock`):** `langchain` 1.4.4, `langchain-core` 1.6.9, `langgraph` 1.2.12,
`langgraph-prebuilt` 1.1.0.

**Tanımın saklanması ve parmak izi:** `assistants.definition` ve `assistant_versions.definition` `jsonb`
(`backend/migrations/versions/0011_assistants.py`, `0036_assistant_versions.py`). Parmak izi
`modules/studio/contract/definition.py::fingerprint` = `canonical_digest({definition: to_dict(), collections})`.
Emsal (TA): kapalı / varsayılan bayrak `to_dict`'e girmez (`code_network`, `browser`, `browser_read_only`, `voice`,
`VoiceChannel.filler_after_s` varsayılanken); testleri `tests/modules/studio/test_assistants_catalog.py::
test_code_network_needs_code_exec_and_keeps_old_fingerprints`, `tests/modules/studio/test_voice_channel.py`.
Alanın dokunduğu yerler (browser emsaliyle sayıldı): `studio/contract/definition.py` (alan, `to_dict`, `from_dict`,
`validated`), `studio/domain/template_export.py`, `apps/portal_api/api/studio/schemas.py::DefinitionIO`, şablon
kuralı `studio/domain/template_rules.py::parse_template` (`Definition.from_dict(raw).validated(...)`; dosyaları
`studio/adapters/catalog_files.py::load_catalog` okuyup ona verir), ön yüz `features/assistants`
(`schemas.ts`, `wizard-values.ts`, `lifecycle.ts`, `components/lifecycle/diff-view.tsx`, `assistant-wizard.tsx`).
Dış API (`apps/agent_service/api/*`) tanım alanı göstermez (aranıp bulunmadı).

**Kısıt paneli:** `hisar_core/limits/catalog.py::Limit` + `BOUNDS`; operatör konsolu grupları
`modules/platform/domain/limits_admin.py::GROUPS` ("chat"); etiketler `frontend/src/lib/limits/labels.ts`;
`tests/core/test_limits_defaults.py::test_repo_defaults_cover_catalog` `limits.toml` ile kataloğun birebir aynı
olmasını ister (eksik ya da bilinmeyen anahtarda servis açılmaz).

## Hazır çözüm notu (§6, §6.1)

Sürüm 1'de web belgelerine erişim yoktu; LangChain / LangGraph belge iddialarını (agentic RAG, routing deseni) ve
Ollama uyumluluk sayfasını denetmen birincil kaynaktan doğruladı (`docs/denetim/2026-11-24-rm-tasarim.md` › Birincil
kaynaktan doğrulanan yetenek iddiaları). Kurulu paketten doğrulananlar dosya adıyla yazıldı.

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| `auto`: modelin aramaya kendisi karar vermesi | LangGraph agentic RAG eğitimi (`generate_query_or_respond`: araçlar `tool_choice`'suz bağlanır, "hello" doğrudan cevaplanır); `create_agent` döngüsü | **`create_agent`'ın kendi döngüsü, ek kod yok.** Bugün araçlar zaten `tool_choice`'suz bağlanıyor (`factory.py` → `request.model.bind_tools(final_tools, tool_choice=request.tool_choice)`, `GatewayChatModel` `tool_choice`'u göndermiyor). `auto` = ön aramayı atlamak. Eğitimdeki `grade_documents` / `rewrite_question` bu işin kapsamı değil (arama boşsa bugünkü ipucu `BUILTIN_HINTS` ve yeniden arama sürüyor). |
| `routed`: aramanın gerekip gerekmediğine ucuz ön karar | (a) `LLMToolSelectorMiddleware` (`langchain/agents/middleware/tool_selection.py`); (b) koşullu arama için hazır ara katman; (c) anlamsal yönlendirici paketi (semantic-router vb.); (d) gömme benzerliği + eşik (bilgi katmanının arama puanı ya da örnek cümleler); (e) aynı modelle kısa EVET / HAYIR sınıflaması (LangGraph "routing" iş akışı deseni) | **(e), K2'de seçenekleriyle.** (a) reddedildi: her model çağrısından önce koşar (`wrap_model_call` / `awrap_model_call`), seçimi `model.with_structured_output(schema)` ile ister (satır 409, 476) — `GatewayChatModel.bind_tools` `tool_choice`'u düşürdüğü için yapısal çıktı zorlanamaz; yalnızca **süzer, zorlamaz**: arama aracı seçilse de küçük model çağırmayabilir, yani uydurma riskini (ön aramanın varlık sebebi) kapatmaz; ayrıca bağlı sistem araçlarının ADR-048 seçimine karışır. (b) yok: kurulu `langchain/agents/middleware/` listesinde koşullu arama ara katmanı yok (`context_editing`, `file_search`, `human_in_the_loop`, `model_call_limit`, `model_fallback`, `model_retry`, `pii`, `provider_tool_search`, `shell_tool`, `summarization`, `todo`, `tool_call_limit`, `tool_emulator`, `tool_error`, `tool_retry`, `tool_selection`). (c) §8'de yok, yeni bağımlılık TL onayı ister; (e) aynı işi yığınla yapıyor → önerilmez. (d) K2 alternatifi: arama puanının anlamı yerelde (yeniden sıralayıcı yok, RRF) ve sunucuda (yeniden sıralayıcı) farklı, takip sorusunu ("peki 10 yıl için?") bağlamsız ölçer, bilgi katmanı sözleşmesi değişir. (e): mevcut model geçidi, müşterinin anahtarı, rol adı; yerel denemede 12/12, ~0,6 sn. |
| `routed`'da arama eylemi: ön arama mı, ilk turda zorunlu araç mı | `ModelRequest.tool_choice` + `request.override(tool_choice=...)` ile `wrap_model_call` (kurulu: `langchain/agents/middleware/types.py` `ModelRequest.tool_choice`, `override`); bugünkü `ToolSetup.prefetch` | **Bugünkü ön arama (K3).** Zorunlu araç yerelde çalışmaz (Ollama `tool_choice`'u yok sayıyor, yukarıdaki deneme); sunucuda adlı araç desteği ölçülmedi; `GatewayChatModel`'in `tool_choice` politikasını değiştirmek (2026-10-31 `"any"` reddi) ayrı risk. Ön arama iki arka uçta da aynı çalışan, onaylı yapı. |
| Yönlendirici cevabının ayrıştırılması | `with_structured_output` (zorlanamaz, yukarıda); `langchain_core.output_parsers` (`json`, `pydantic`, `string`, `list`, `xml` — boolean ayrıştırıcı kurulu değil; `BooleanOutputParser` yalnızca `base.py` belge örneğinde); `PydanticOutputParser` + biçim talimatı | **Tek kelime (EVET / HAYIR) ve katı karşılaştırma, kendi kodumuz (§6 adım 3, en küçük hâli).** JSON biçim talimatı 3 jetonluk cevabı 20+ jetona çıkarır ve aynı belirsizliği taşır; ayrıştırılamayan her cevap "ara" sayılır (güvenli yön). |
| Yönlendirici cevabının sağlayıcı tarafında kısıtlanması | `response_format` (JSON kipi / `json_schema`) ile kısıtlı çözümleme; Ollama OpenAI uyumluluk sayfası `response_format`'ı destekliyor (denetmen doğruladı) | **Reddedildi.** `GatewayChatModel._body` `response_format`'ı gövdeye koymuyor (`gateway_model.py`; yalnızca `model`, `temperature`, `messages`, `max_tokens`, `metadata`, `user`, `tools`); Ç1'e göre bu sınıf çerçevenin bilmediği iki şeyi ekler (müşteri anahtarı, geçit hatası eşlemesi), onu yeni gövde alanıyla genişletmek ayrı iştir; sunucuda vLLM + LiteLLM üzerinden `json_schema` desteği bu depoda ölçülmedi; iki arka uçta farklı davranış riski. Tek kelime + katı karşılaştırma + belirsizde ara aynı güvenli yönü sağlar. |
| Kipin değer kümesi | çıplak `str`; sözleşmede `StrEnum` | `modules/studio/contract` içinde `RetrievalMode(StrEnum)` (backend-gates: değer kümesi sözleşmede; harness studio sözleşmesinden alır, B2). |
| Eşikler | kod sabiti; `infra/limits.toml` + `Limit` | `limits.toml` + `hisar_core.limits.Limit` + operatör konsolu ("chat" grubu): `retrieval_router_timeout_s`, `retrieval_router_history_messages` (Tasarım › Kısıtlar). |
| Değerlendirme | yeni araç; `evals/engine_bench.py` + `evals/patterns/` (gerçek motor, sahte araç; UY emsali `run_fabrication.py`); `evals/assistants/hr-policy.yaml` (ürün yolu) | Mevcut iki altyapı; yeni bağımlılık yok. |

## Tasarım

### Modüller (§2) ve sözleşme

- **studio** (`platform-engineer`): tanım alanı ve değer kümesi. Sözleşme değişikliği (B8): harness bu alanı okur.

```python
class RetrievalMode(StrEnum):
    """Doküman araması kipi (RM): modeli kim yönlendirir."""
    AUTO = "auto"        # model karar verir (araç çağrısı; LangGraph agentic RAG)
    ROUTED = "routed"    # kısa ön karar; gerekiyorsa ön arama
    ALWAYS = "always"    # her ilk turda ön arama (bugünkü davranış; K1 kalmazsa yok)

@dataclass(frozen=True)
class Definition:
    ...
    retrieval_mode: RetrievalMode = DEFAULT_RETRIEVAL_MODE   # K4 (sürüm 4): ALWAYS; adım 10'da ROUTED
```

  - `to_dict`: değer varsayılansa sözlüğe girmez (TA `browser` deseni) → **mevcut sürümlerin parmak izi değişmez**.
  - `from_dict`: anahtar yoksa varsayılan; bilinmeyen değer varsayılan (saklanan veri zaten doğrulanmış; geri alma
    sonrası okuma bozulmasın).
  - `validated`: değer kümesi dışı → `validation_error` 422; `search_documents` yoksa varsayılana indirgenir (anlamsız
    ayar saklanmaz ve parmak izini değiştirmez; `code_network` yalnızca `code_exec` iken emsali).
  - `template_export`: varsayılan değilse şablona yazılır; şablon kuralı `template_rules.py::parse_template`
    `from_dict` yolundan okur (şablon YAML'ı alanı taşıyabilir).
  - Portal şeması `DefinitionIO.retrieval_mode: RetrievalMode = DEFAULT_RETRIEVAL_MODE` — sözleşmedeki enum doğrudan
    (değer kümesi tek yerde; Pydantic enum'u OpenAPI'de `enum` olarak yazar); OpenAPI ve ön yüz tipleri yeniden
    üretilir. Yeni hata kodu yok.
- **harness** (`agent-engineer`): kip yürütmesi, yönlendirici, kaynak koruması. Studio sözleşmesinden `RetrievalMode`.
- **platform (hisar_core)** + **infra** (`platform-engineer` + `devops`): iki kısıt anahtarı.
- **knowledge** değişmez (`rag-engineer` danışılan: arama aracı ve sözleşmesi aynı).
- **Dış API** (`/v1/chat/completions`, Agent Protocol, `/v1/runs`): alan ve şema değişmez. Değişen anlam:
  `metadata.not_found` yalnızca arama (ya da doküman okuma) koşmuş turda; aramasız turda `metadata.steps`'te
  `search_documents`, `metadata.sources`'ta kaynak olmayabilir (bugün de geçerli değerler); aramasız turda sabit cevap
  yerine model metni dış istemciye gider. Bu, dış alanın anlamını daraltır: **`public-api-engineer` onayı adım 3'ün
  commit'inden önce** alınır (§11 Yetki); docs/03 › "Hata kodu değişiklikleri" (dış API sürüm notu, §17 madde 12)
  tablosuna satır eklenip eklenmeyeceğine plan önceden karar vermez, onayda `public-api-engineer` karar verir; satır
  eklenmezse gerekçesi onay raporunda yazılır ve yönetici kayda geçirir (adım 6). Yeni dış alan (ör.
  `metadata.retrieval`) **önerilmez**; ölçüm adım listesinden okunur.

### Veri akışı (motor, `AgentEngine.run` sırası değişmez)

```text
_start → _select_tools → _prompt → _fit_context → _checkpoint → _prefetch → _graph → _invoke → _finish
                                                                  │
          retrieval kararı (tek yer): onay devamı / alt görev devamı / kurtarma → hiçbiri
                                      arama aracı yok                         → hiçbiri
                                      AUTO                                    → hiçbiri (model döngüde karar verir)
                                      ALWAYS                                  → ön arama (bugünkü)
                                      ROUTED → RetrievalRouter.decide()       → EVET / hata / zaman aşımı → ön arama
                                                                              → HAYIR → hiçbiri
```

- `AssistantDefinition.prefetch_search: bool` kalkar, yerine `retrieval: RetrievalMode` (`from_definition`:
  `d.retrieval_mode`). `narrowed` (alt görev) → `AUTO` (bugünkü `prefetch_search=False` ile aynı davranış).
  `GENERAL_ASSISTANT` arama aracı olmadığı için etkilenmez; `DOCUMENT_ASSISTANT` varsayılan kipte.
- **`RetrievalRouter`** (yeni `backend/modules/harness/services/retrieval_router.py`, tek sorumluluk): girdi koşunun
  `RunState`'i ve iletiler; çıktı `RouteDecision(search: bool, reason: Literal["model", "timeout", "error",
  "unparsed"])`.
  - Model: asistanın kendi rolü (`assistant.model`) — koşu zaten bu rolü kullandığı için kurumun takım izni garantidir;
    ayrı rol (`medium`) izinli olmayabilir. `GatewayChatModel`, müşterinin anahtarı (§7.6), aynı ADR-018 etiketi ve
    Langfuse oturumu; `temperature 0`, `max_tokens` adlı sabit (`ROUTER_MAX_TOKENS = 3`), araçsız. **Bağımlılık:**
    3 jeton, modelin düşünme kipinin kapalı olmasına dayanır (sunucu `infra/models.toml` Qwen3.8 `--default-chat-
    template-kwargs '{"enable_thinking": false}'`); düşünme açılırsa cevap kesilir, her karar `unparsed` → arama olur
    (güvenli yön ama yönlendirici etkisizleşir). docs/07'ye yazılır; ölçüm raporu `reason` dağılımını, özellikle
    `unparsed` oranını ayrı verir.
  - Girdi: yönlendirici talimatı (`ROUTER_PROMPT`, adlı sabit, emsal `context_summary.py::SUMMARY_PROMPT`; asistanın
    adı geçer, **asistan talimatı geçmez** — mühürlü ajanda sızma yolu yok) + son `retrieval_router_history_messages`
    kullanıcı / asistan iletisi (araç iletileri hariç, her biri `ROUTER_MESSAGE_CHARS = 500`, ön aramanın `[-500:]`
    ölçüsü). Takip sorusu ("peki 10 yıl için?") bağlamla karar alır.
  - Süre: `asyncio.wait_for(..., retrieval_router_timeout_s)`.
  - Karar: cevabın ilk kelimesi büyük harfe çevrilip tam olarak `HAYIR` ise arama yok; başka her şey (EVET, boş,
    anlaşılmaz) arama. Zaman aşımı ve `AppError` → arama (güvenli yön = bugünkü davranış); `AppError` `exc_info` ile
    loglanır ve karar `reason` ile bildirilir (§4.2.6). Bütçe / izin hatası yönlendiricide yutulup koşuda yeniden çıkar
    (ana çağrı aynı hatayı verir), davranış değişmez.
  - Kullanım `add_usage` ile koşunun `usage`'ına eklenir (kurum öder); `result.trace`'e `{"k": "route", "search",
    "reason"}` (iç kayıt, dış yanıta girmez; `problems` yalnızca `k == "model"` okur).
  - Log: `agent.retrieval_route` `{"mode", "search", "reason"}` — içerik yok (§4.3.6, §7.7).
  - Akışta olay yok: yönlendirici kısa; arama başlarsa bugünkü `step_started` / `step` olayları aynen.
- **Kaynak koruması tek kural** (yeni `backend/modules/harness/domain/grounding.py`, saf fonksiyon):

```python
DOCUMENT_READS = ("search_documents", "get_document")
def ungrounded(assistant, steps, sources, *, attached: bool, decided: bool) -> bool:
    """Sabit "bulunamadı" gerekir mi: koruma açık, doküman araması / okuması bu koşuda koştu, kaynak yok, ek yok, onay
    turu değil ve kaynaksız dayanaklı başarılı adım yok (list_documents, calculate, mcp:, assistant:, sub_task:)."""
```

  `RunState.grounded()` ve `finish_answer` bunu kullanır; iki kopya ve önek farkı kalkar (`assistant:` iki yerde de
  dayanaklı — bugünkü akış kuralı). `get_document` dahil: aramasız ama doküman okumaya çalışıp kaynaksız kalan cevap da
  uydurma riskidir; TL kararındaki "arama" bu ikisini kapsar (K6). `ALWAYS`'te arama her ilk turda koştuğu için davranış
  bugünküyle aynı kalır. "Koştu" adımlardan okunur; kurtarılan koşuda önceki adımlar `restore_trail` ile geri geldiği
  için ön arama bu koşuda tekrar koşmasa da sayılır.
- **Akış: ilk araç turu bitene kadar metin tutulur (şart 1, TL kararı).** Tek kurala geçince koşuda henüz doküman
  araması yokken `grounded()` doğru döner; `auto`'da model aynı iletide metin + `search_documents` çağrısı üretir, arama
  kaynaksız dönerse akmış parçalar geri alınamazken son cevap `NOT_FOUND_ANSWER` olur. Kural (`RunState`, tek yer):
  asistanda doküman okuma aracı (`DOCUMENT_READS`) varsa ve bu koşuda henüz doküman araması / okuması adımı yoksa,
  **ilk model iletisinin metni o ileti bitene kadar akıtılmaz**:
  - ileti araç çağrısıyla biterse tutulan metin akıtılmaz (cevap değil, araç öncesi söz); araç turu bitince sonraki
    metin bugünkü `grounded()` kapısıyla akar (arama kaynaksızsa hiç akmaz, sabit cevap gelir);
  - ileti araçsız biterse (selam) tutulan metin tek parça akıtılır (arama koşmadı → dayanak kuralı engellemez);
  - koşuda doküman araması zaten varsa (`ALWAYS`, `routed` + EVET, geri yüklenen adımlar) tutma yok — bugünkü akış.
  Tutma başlarken akışa bir kez mevcut `step_started` olayı `kind: "general"` ile yazılır (kurumun bekleme ifadesi,
  `domain/wait.py` türü; yeni olay türü yok, araç adı yok); araç başlarsa bugünkü araç olayı. Ses kanalında ara cümle
  bugünkü kuralla (`filler_after_s` içinde cevap gelmezse) söylenir. Kapsam: her kanal ve kip; kurtarılan koşu ve alt
  görev / alt asistan devamı turları da aynı kurala girer (tutma koşuda henüz doküman araması yoksa). Mühürlü ajan
  bugün de hiç akıtmaz (kanarya), değişmez. Bedeli: aramasız cevap akarak değil tek parça gelir (docs/07'ye yazılır).
- **Arama aracı açıklaması ve yerleşik talimat** (`ai-quality` veto): `toolbox.py` "Her soruda önce bunu kullan." →
  "Kuruma özgü bilgi gerektiren her soruda önce bunu kullan; selamlaşma ve sohbet için gerekmez."; `DOCUMENT_ASSISTANT`
  talimatındaki "Cevap vermeden önce ... ara." aynı yönde. Kip bağımsız tek metin (açıklama kipe göre değişmez; aksi kip
  başına istem dalı olurdu). `auto`'da modelin karar yüzeyi budur; `ALWAYS` / `routed`'da ön arama zaten koşar.
- **Kök şablon talimatı (şart 4, TL kararı; sahibi `platform-engineer`, veto `ai-quality`):** `catalog/general-document.yaml`
  ilk maddesi "Cevap vermeden önce search_documents ile ilgili dokümanlarda ara. Gerekirse farklı kelimelerle tekrar
  ara; bir dokümanın tamamı gerekiyorsa get_document kullan." yerine (TL: "ai-quality metni (Önerilen)", aynen):

```yaml
  - Kurum, kural, süre, tutar, süreç ya da bir doküman hakkında bilgi isteyen her soruda (önceki
    cevaba dayanan takip soruları dahil) cevap vermeden önce search_documents ile ara. Yalnızca
    selamlaşma, teşekkür ve bilgi istemeyen kısa sohbette arama; emin değilsen ara. Gerekirse farklı
    kelimelerle tekrar ara; bir dokümanın tamamı gerekiyorsa get_document kullan.
```

  `version: 2` → `3`, `verified: false` kalır (ai-quality şartı a). Aksi hâlde güçlü model yönlendirici HAYIR dese de
  aracı talimatla "merhaba"da kendisi çağırabilir ve arama kaynaksız dönerse sabit "bulunamadı" geri gelir. **Mevcut asistanların kopyalanmış
  talimatı değişmez:** şablondan kurulmuş asistanlar yalnızca `available_update` bildirimi görür; uygulamak kurumun
  kararıdır, sonuç taslaktır ve yayın kurumun kuralıyla (değerlendirme şartı dahil). Bu, ölçüm setinde "şablon talimatlı
  asistan × chat" senaryosuyla ayrıca ölçülür (adım 8).

### Kısıtlar (`infra/limits.toml`, `[tenant]`; panel: operatör konsolu "chat")

| Anahtar | Önerilen varsayılan (ilk) | Anlamı | Ölçümden sonra |
|---|---|---|---|
| `retrieval_router_timeout_s` | 5 | Yönlendirici çağrısının üst süresi; aşılırsa arama yapılır | sunucuda yönlendirici p95 × pay; "önerilen varsayılan" olarak güncellenir |
| `retrieval_router_history_messages` | 4 | Yönlendiricinin gördüğü son kullanıcı / asistan iletisi | takip sorusu senaryolarının sonucuna göre |

Müşteri ayarlarında (`CUSTOMER_LIMITS`) gösterilmez: platform iç ayarı. Kip asistan ayarıdır (sihirbaz). K2'de (d)
seçilirse bunlara ek `retrieval_route_min_score` (yüzde, ölçülen değer önerilen varsayılan) gelir.

### Sihirbaz (`frontend-engineer`)

③ Yetenekler › yerleşik araçlarda **Doküman araması** seçiliyken altında "Arama kipi" kartı (yeni
`frontend/src/features/assistants/components/wizard/retrieval-card.tsx`; `step-behavior.tsx` 247 satır, büyütülmez):
radyo grubu — yeni `frontend/src/components/ui/radio-group.tsx` (shadcn CLI `npx shadcn add radio-group`, kurulu
`shadcn` ve `radix-ui` ile; **yeni bağımlılık yok**, `package.json` / kilit değişmez; `cn` içe aktarımı proje kuralına
göre `"cn"`), react-hook-form ile:
- **Gerektiğinde ara** (`routed`) — "Kısa bir ön kontrol, sorunun dokümanlarda arama gerektirip gerektirmediğine karar
  verir. Selamlaşma ve sohbette arama yapılmaz."
- **Model karar versin** (`auto`) — "Model aramaya kendisi karar verir. Güçlü modelde hızlıdır; küçük modelde aramadan
  cevap verebilir."
- **Her soruda ara** (`always`, K1 kalırsa) — "Her soruda önce dokümanlarda arar; selamlaşmada da."
Form varsayılanı `DEFAULT_RETRIEVAL_MODE` (`always`; ön yüzde tek sabit, adım 10'da değişir); "Önerilen" rozeti
`routed`'da (K10). Yaşam döngüsü farkında "Arama kipi" satırı. Elle yazılmış
radyo kopyaları (`mcp-picker.tsx`, `avatar-picker.tsx`, `api-connect-form.tsx`) bu planda taşınmaz (kapsam; yeni kart
dördüncü kopya olmaz, ortak bileşeni kullanır). Operatör konsolunda
iki kısıtın etiketi (`labels.ts`).

### Desen (§5) ve yerleşim

- Strateji değeri tanımda (kapalı küme), yürütme tek yerde (`_prefetch`); yeni kod yolu yok (Ç4: portal, API, gömme,
  önizleme, değerlendirme, alt asistan aynı motordan).
- Yönlendirici grafik dışı, ön aramayla aynı aşamada. Ön aramayı `before_agent` ara katmanına taşımak düşünüldü: onay
  devamı / kurtarma / thread koşusu anlamını değiştirir ve bu sorunu çözmek için gerekmez → bu planın kapsamı dışında
  (yapı bugünkü, onaylı H20 aşaması).
- Bilinçli sınır: thread koşusunda (Agent Protocol thread'i) motora yalnızca yeni girdi gelir, geçmiş checkpoint'tedir;
  yönlendirici bu kanalda yalnızca son iletiyi görür. Talimat "emin değilsen EVET" der; takip sorusu aranır.

### Yama değildir, çünkü … (§1.1)

- **Kip dalı (`if mode == …`, madde 3 şüphesi):** kip asistan tanımının kapalı değer kümeli, sözleşmede tanımlı bir
  alanıdır (emsal `api_write`: `off | approve | auto`), belirli asistan ya da kanal için özel durum değildir; karar tek
  yerde ve tek kez verilir, kip başına kod yolu çoğalmaz.
- **Yönlendirici (madde 1 şüphesi, "hazır yeteneği atlamak"):** çerçevenin koşullu arama ara katmanı yok (kurulu
  middleware listesi); en yakın `LLMToolSelectorMiddleware` farklı işi yapar (süzer, zorlamaz; her çağrıda koşar;
  zorlanamayan yapısal çıktı ister) — kanıt Hazır çözüm notunda. Yönlendirici çerçevenin modelini (`GatewayChatModel`,
  `BaseChatModel`) kullanır, paralel model katmanı yazmaz.
- **Ön aramanın kalması (madde 1 şüphesi, `tool_choice` yerine):** zorunlu araç yerelde çalışmıyor (Ollama ölçümü),
  sunucuda doğrulanmadı; ön arama mevcut, onaylı yapı. K3 sunucuda doğrulanırsa geçiş yolu açık.
- **Kaynak korumasının değişmesi (madde 4 şüphesi, "testi / korumayı gevşetmek"):** koruma kaldırılmıyor; yalnızca
  aramanın koşmadığı turda, korunacak bir doküman iddiası olmadığı için uygulanmıyor (TL kararı). Aramasız turda uydurma
  riski ayrıca ölçülür (`ai-quality`, veto). İki kopya tek kurala iner (kopya ölçüsü §4.2.7).
- **İlk araç turunda metni tutmak (madde 3 şüphesi):** kanal / asistan özel durumu değil, bugünkü akış kapısının
  (`grounded()`) yeni kuralla tutarlı kalması için tek yerde koşul; son cevap ile akışın aynı kararı vermesi kök nedendir.
- **Zaman aşımı (madde 4 şüphesi):** büyütme değil, dış çağrının zorunlu sınırı ("zaman aşımısız dış çağrı yok"),
  kısıt anahtarı; aşımda bugünkü davranışa düşülür.

### Mevcut asistanlar, parmak izi, 14B / güçlü model

- **Varsayılan kip (K4, sürüm 4 TL kararı: "Önce always, ölçümden sonra routed (Önerilen)"):**
  `DEFAULT_RETRIEVAL_MODE = ALWAYS`. Saklı tanımlarda anahtar yok → `always` okunur; `to_dict` varsayılanı yazmaz →
  **hiçbir sürümün parmak izi değişmez ve davranışı da değişmez** (TA emsaliyle aynı: varsayılan eski davranışa eşit;
  parmak izi eşitliği "aynı çalışan içerik" anlamını korur, ADR-043). `routed` / `auto` asistan başına hemen seçilebilir
  (anahtar yazılır, o asistanın parmak izi değişir — bilinçli değişiklik). TL'nin şikâyeti, asistanı `routed`'a alan
  kurumda hemen; bütün asistanlarda adım 10'dan sonra kapanır.
- **Varsayılanın `routed`'a geçişi (adım 10):** yalnızca sunucu ölçümü koşulu sağlanınca, TL onayıyla. O gün
  varsayılan eski davranıştan ayrılır: `require_eval` / `min_eval_score` kuralı olan kurumlarda son değerlendirme
  `always` davranışıyla koşmuş olduğu hâlde güncel görünür (ADR-043'ün amacı); bu sonuç adım 10'da docs/07 ve docs/03'e
  tarihle yazılır. Sürüm 1–3'teki "anahtar yok = `routed` (2026-11-24'ten)" metni geçersizdir.
- **Göç:** yok. Veri değişmiyor; JSONB'deki eksik anahtar varsayılan demektir. Geri alma: eski kod bilinmeyen anahtarı
  okumaz (`from_dict` yok sayar), açıkça seçilmiş kip yeniden kaydedilene kadar sözlükte kalır.
- **Yerel 14B ile sunucu güçlü modeli:** `auto` küçük modelde uydurma riskini taşır (docs/07 "yılda 2,5 gün"); `routed`
  arama kararını ayrı ve dar bir soruya indirir (yerel deneme 12/12) ve arama yapılınca bugünkü güvenceyi korur.
  Yerelde zorunlu araç çalışmaz (Ollama). Sunucuda güçlü model (Qwen3.8 27B) ile `auto` ve `routed` ayrı ayrı ölçülür;
  yerel sonuç ölçüm sayılmaz. Sihirbaz metni `auto`'nun küçük modeldeki riskini söyler.

### Dosya listesi

| Dosya | Değişiklik | Adım |
|---|---|---|
| `backend/modules/studio/contract/definition.py`, `contract/__init__.py` | `RetrievalMode`, alan, `to_dict` / `from_dict` / `validated` | 1 |
| `backend/modules/studio/domain/template_export.py` | alanın şablona aktarımı | 1 |
| `backend/apps/portal_api/api/studio/schemas.py` | `DefinitionIO.retrieval_mode: RetrievalMode` | 1 |
| `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}` | `npm run gen:api` (üretilen; K9 kuralı) | 1 |
| `backend/tests/modules/studio/test_retrieval_mode.py` (yeni), `backend/tests/contracts/studio/test_definitions.py`, `backend/tests/portal_api/api/` studio testi | birim, kullanıcı tarafı sözleşme, API | 1 |
| `backend/hisar_core/limits/catalog.py`, `backend/modules/platform/domain/limits_admin.py` | iki `Limit`, `BOUNDS`, "chat" grubu | 2 |
| `infra/limits.toml` | iki satır, yorumlu (K9 kuralı) | 2 |
| `backend/modules/harness/domain/grounding.py` (yeni), `services/run_layers.py`, `services/run_result.py` | tek kural, "arama koştuysa", ilk araç turunda metni tutma | 3 |
| `backend/modules/harness/domain/assistant.py`, `domain/subtask.py`, `services/engine.py`, `services/retrieval_router.py` (yeni), `services/toolbox.py` | kip, yönlendirici, açıklama | 4 |
| `backend/apps/agent_service/dependencies.py` (`build_eval_runner`), `backend/tests/agent_service/` ilgili test | değerlendirme fabrikasına isteğe bağlı `search=` / `library=` (sürüm 3) | 4 |
| `backend/tests/modules/harness/test_grounding.py`, `test_retrieval_router.py` (yeni), `test_agent_runner.py`, `test_subtask.py` | birim, motor, akış | 3, 4 |
| `catalog/general-document.yaml` | talimat maddesi, `version: 3` | 5 |
| docs/03 › dış API `metadata.not_found` paragrafı (ve onaya göre sürüm notu satırı) | dış anlam | 6 |
| `frontend/src/components/ui/radio-group.tsx` (yeni, shadcn CLI), `frontend/src/features/assistants/**`, `frontend/src/lib/limits/labels.ts`, `frontend/src/locales/en/*.json` | radyo bileşeni, kart, şema, değerler, fark, etiket | 7 |
| `evals/patterns/run_retrieval.py` (yeni), `evals/patterns/scenarios_retrieval.yaml` (yeni), `evals/engine_bench.py`, `evals/assistants/{hr-policy.yaml,run_eval.py,README.md}` | ölçüm seti ve düzeltmesi | 8 |
| `backend/tests/test_eval_retrieval.py` (yeni), `backend/tests/test_eval_scoring.py` | ölçüm testleri (`test-engineer` yolu; değişikliği yapan yazar, `test-engineer` danışılan) | 8 |
| `infra/Makefile` | `eval-retrieval` hedefi | 9 |
| `backend/modules/studio/contract/definition.py` (`DEFAULT_RETRIEVAL_MODE`), ön yüz varsayılan sabiti, testleri, docs/07, docs/03 | varsayılanı `routed`'a çevirme (koşullu) | 10 |
| docs/03 (portal), docs/07, docs/10, docs/11 | belge | 1, 2, 3, 4, 7, 10 |

## Adımlar (adım başı commit)

Sıra: sözleşme ve kısıt önce, tüketici sonra. Adım 7, adım 1'den sonra 3–6 ile aynı aşamada paralel yürüyebilir (dosya
kesişmesi yok). Göç yok (göç başı ataması gerekmez). Commit sahipliği K9 kuralına göre (üretilen dosya ve bağlı anahtar
satırı, kaynağı değiştiren sahibin commit'inde).

1. **studio sözleşmesi ve portal şeması — `platform-engineer`** (danışılan: `agent-engineer` tüketici;
   `frontend-engineer` üretilen tipler).
   - Dosyalar: tablo › adım 1. `RetrievalMode` sözleşmeden dışa açılır.
   - Test (birim): `test_retrieval_mode.py` — varsayılan sözlüğe girmez; saklı anahtarsız sözlük → `from_dict` →
     `to_dict` aynı sözlük ve aynı `fingerprint` (sabit özet değeriyle); `catalog/*.yaml` şablonlarının hepsi için
     parmak izi değişmez; açık `auto` / `always` gidip gelir ve parmak izi değişir; değer kümesi dışı → 422;
     `search_documents` yokken varsayılana iner; `template_export` varsayılan dışını yazar; `parse_template` YAML'daki
     alanı okur.
   - Test (sözleşme, kullanıcı tarafı — şart 3): `tests/contracts/studio/test_definitions.py` modül belgesindeki
     "Kullanıcı tarafı" listesine harness maddesi ve testi: harness `Definition.retrieval_mode`'a ve `RetrievalMode`
     değerlerine (`auto`, `routed`, `always`) dayanır; anahtar yokken `DEFAULT_RETRIEVAL_MODE` (`ALWAYS`); saklı
     bilinmeyen değerde aynı;
     `search_documents` yokken doğrulanmış tanımda varsayılan. Sahte ve Postgres kapsamında aynı test (dizinin deseni).
   - Test (API): taslak kaydı alanı kabul eder ve döner, geçersiz değer 422, mutlu yol + yetkisiz + çapraz kiracı mevcut
     studio API testlerinin deseniyle. `test_openapi_contract` yeşil (gen:api).
   - Belge: docs/03 › Asistan tanımı alanları (`browser` maddesinin yanına `retrieval_mode`: değerler, varsayılan,
     "anahtar yok = `always` (bugünkü davranış); varsayılanın `routed`'a geçişi ölçüm koşuluyla").
   - Koşan testler: studio + studio sözleşme + harness (sözleşme kullanıcısı) + mimari (§9 "Sözleşmenin kendisi").
   - **Düzeltme (sürüm 4; 9181fbb7 commit'li, yeni commit — `platform-engineer`):** `DEFAULT_RETRIEVAL_MODE` `ROUTED` →
     `ALWAYS`; `DefinitionIO` varsayılanı sabitten; birim ve kullanıcı tarafı sözleşme testleri anahtarsız /
     bilinmeyen değerde `ALWAYS` bekler, "açık `routed` / `auto` gidip gelir ve parmak izi değişir" testi eklenir
     (eski "açık `always`" testi varsayılan olduğu için sözlüğe girmez beklentisine döner); docs/03 metni yukarıdaki
     gibi, ADR-043 notu çıkar (adım 10'a taşındı); `gen:api` (OpenAPI'de `default` değişir; K9 kuralı).
2. **Kısıt anahtarları — `platform-engineer` (`Limit`, `BOUNDS`, `GROUPS`, docs/11; commit) + `devops`
   (`infra/limits.toml` satırları); tek commit, K9 kuralı.**
   - Test: `tests/core/test_limits_defaults.py` yeşil (katalog = dosya); operatör konsolu API testinde iki anahtar
     "chat" grubunda.
   - Belge: docs/11 (iki satır: kapsam `tenant`, önerilen varsayılan, anlam, uygulama noktası `harness/services/
     retrieval_router.py`).
   - İşletim: yeni kısıt anahtarı → `make up-app` (bütün uygulama servisleri yeniden kurulur, §7.10).
3. **Kaynak koruması tek kural, "yalnızca arama koştuysa", ilk araç turunda metni tutma — `agent-engineer`** (veto:
   `ai-quality`; danışılan: `rag-engineer`). **Commit'ten önce `public-api-engineer` onayı** (şart 2): dış
   `metadata.not_found` anlamının daralması ve aramasız turda model metninin dışarı gitmesi; onay raporu sürüm notu
   satırı kararını da içerir (adım 6 uygular).
   - **Onay ve incelemeler (`docs/denetim/2026-11-24-rm-onaylar.md`):** `public-api-engineer` dış sözleşme **ONAY**
     (koşulları adım 6'da); `ai-quality` **veto yok**, şartları: (a) `public-api-engineer` onayı commit'ten önce —
     alındı; (b) adım 4 veto incelemesine gelmeden tuzak senaryoları 4'ten en az 8'e çıkar (`ai-quality`, adım 8 setinde,
     aşağıda); (c) adım 10'un koşulu.
   - Dosyalar: `domain/grounding.py`, `run_layers.py` (`RunState.grounded`, tutma durumu, `stream_graph`),
     `run_result.py::finish_answer`.
   - Test (birim): `test_grounding.py` — arama koşmadı + kaynak yok → sabit cevap yok; arama koştu + kaynak yok →
     `NOT_FOUND_ANSWER` / `NO_COLLECTIONS_ANSWER`; başarısız arama → sabit cevap; yalnızca `get_document` başarısız →
     sabit cevap; `list_documents` / `calculate` / `mcp:` / `assistant:` / `sub_task:` başarılı → yok; ek ve onay turu
     → yok.
   - Test (motor ve akış, `test_agent_runner.py`; şart 1): akış ile son cevap her durumda aynı kararı verir:
     (a) **aynı iletide metin + `search_documents` çağrısı, arama kaynaksız** → hiçbir `delta` olayı akmaz, `done`
     cevabı `NOT_FOUND_ANSWER`; (b) aynı iletide metin + arama, kaynaklı → araç öncesi metin akmaz, sonraki cevap akar;
     (c) araçsız ilk ileti (selam) → metin tek parça akar, `done` ile aynı, sabit cevap yok; (d) tutma başlarken bir
     `step_started` (`kind: "general"`) olayı, araç adı yok; (e) **kurtarılan koşu** (`recovering`, checkpoint'te ön
     arama adımı var) → geri yüklenen adımla arama "koştu" sayılır, kaynaksızsa akış ve son cevap sabit "bulunamadı";
     checkpoint'te arama yoksa tutma kuralı uygulanır; (f) **alt görev / alt asistan devamı** (`sub.resuming`) aynı iki
     durum; (g) alt asistan cevabı akışta akıp sonda değişmez (bugünkü önek tutarsızlığı); (h) mühürlü ajanda akış
     yok (değişmez). Mevcut `test_prefetch_search_grounds_model_before_first_call` (`NOT_FOUND_ANSWER`) yeşil kalır: o
     testte arama koşuyor. `public-api-engineer` önerisiyle `test_answer_without_tools_streams_in_one_piece_and_is_kept`
     ayrıca `waits=Waits()` ile koşar: araçsız turda tam bir `step_started` (`kind: "general"`) gelir, `step` gelmez
     (docs/03 koşul 2'deki "ardından `step` gelmeyebilir" testle sabitlenir).
   - Belge: docs/07 › "Kaynaksız cevap" (koşul: arama / doküman okuması koşmuşsa) ve akış kuralı (ilk araç turu bitene
     kadar tutma, aramasız cevabın tek parça gelmesi, bekleme ifadesi).
   - **Görünür değişiklik:** bu adımla, kip gelmeden de (ön arama her ilk turda koşarken) şunlar değişir: (1) aramanın
     koşmadığı turlarda sabit "bulunamadı" uygulanmaz — kurtarılan koşu ve alt görev / alt asistan devamında
     checkpoint'te arama adımı yoksa bugün sabit cevap gelirken artık model metni gider; (2) doküman araçlı asistanda
     koşuda arama yokken ilk model iletisi akmaz, tek parça gelir; (3) alt asistandan gelen cevap sonda "bulunamadı" ile
     değişmez. Bunlar yukarıdaki (e)–(g) testleriyle sabitlenir.
   - Açık risk (onay kaydı, engel değil): tutulan metin yalnızca çerçevenin `chunk_position="last"` işaretiyle serbest
     kalır; işareti bugün yalnızca `GatewayChatModel._astream` verir. Yeni model yolu eklenirken bu koşul aranır
     (docs/07 akış kuralına not).
4. **Arama kipi ve yönlendirici — `agent-engineer`** (veto: `ai-quality` — `ROUTER_PROMPT`, araç açıklaması, yerleşik
   talimat; danışılan: `rag-engineer`; `public-api-engineer`'a dış şemanın değişmediği bildirilir).
   - Dosyalar: tablo › adım 4.
   - **Değerlendirme fabrikası (sürüm 3; adım 8'de bulunan engel):** `backend/apps/agent_service/dependencies.py`
     `build_eval_runner` bugün `_NoSearch` / `_NoLibrary`'yi sabit kurar; belgeli asistan "koleksiyon yok" der ve
     `routed` / `always` ölçülemez. İsteğe bağlı `search=` ve `library=` anahtar-sözcük parametreleri eklenir; verilmezse
     bugünkü sahteler (varsayılan davranış değişmez). `evals/engine_bench.py::run_retrieval` bunları zaten geçiriyor.
     Test: verilen sahte arama motorda kullanılır (ön arama adımı kaynak üretir); verilmeyince bugünkü "koleksiyon yok"
     davranışı aynen kalır. CI bu bağı bugün yakalamıyor (içe aktarma testi yalnızca modülü yükler); test bunu kapatır.
   - Test (birim, sahte port; iç fonksiyon mock'lanmaz, `ScriptedModel` / sahte `ModelGateway`):
     `test_retrieval_router.py` — HAYIR → arama yok; EVET → ön arama; boş / anlaşılmaz / kesik ("HAY") → arama,
     `reason=unparsed`; zaman aşımı (kısıtla küçük değer) → arama, `reason=timeout`; geçit `AppError` → arama,
     `reason=error`; yalnızca son N kullanıcı / asistan iletisi ve 500 karakter gider, araç iletisi gitmez; mühürlü
     asistanda asistan talimatı gövdede yok; `max_tokens` = `ROUTER_MAX_TOKENS`; kullanım `usage`'a eklenir; log
     satırında içerik yok (caplog). Motor (`test_agent_runner.py`): `auto` → ilk model çağrısından önce arama yok,
     adım listesinde `search_documents` yok, "merhaba" cevabı aynen döner; `auto` + model aracı çağırır + kaynak yok →
     `NOT_FOUND_ANSWER`; `routed` + HAYIR → aynı `auto` sonucu, yönlendirici çağrısı tek; `routed` + EVET → bugünkü ön
     arama dizisi (`prefetch-` çağrısı, akış olayları, tutma yok); `always` → bugünkü davranış (mevcut ön arama testleri
     bu kiple); onay devamı / kurtarmada yönlendirici çağrılmaz; alt görev (`narrowed`) `AUTO`. `test_subtask.py`
     beklentisi aynı. Varsayılan `ALWAYS` olduğu için mevcut ön arama testleri değişmeden bugünkü davranışı sınar; yeni
     testler `routed` / `auto` kipini açıkça verir.
   - Belge: docs/07 › "Ön arama" bölümü "Arama kipi" olur (üç kip, yönlendirici, güvenli yön, iki kısıt,
     `ROUTER_MAX_TOKENS` ↔ `enable_thinking: false` bağımlılığı, 14B notu, varsayılan `always` ve adım 10 koşulu);
     satır 293 ("ön arama da aynı olayı yazar") kipe bağlanır; Yerleşik asistanlar tablosuna kip sütunu.
5. **Kök şablon talimatı — `platform-engineer`** (veto: `ai-quality`; şart 4).
   - Dosya: `catalog/general-document.yaml` (talimatın ilk maddesi Tasarım › Kök şablon talimatı'ndaki metinle aynen,
     `version: 3`, `verified: false`).
   - `ai-quality` incelemesi (onay kaydı): veto yok, metin onun önerisi; şart (b): sunucu koşusunda `chat`'te arama oranı
     (`chat_search_max`) ve sabit "bulunamadı" oranı (`chat_not_found_max`) 0, `fact` / `follow` doğruluğu `always`'ın en
     çok 0,05 altında — tutmazsa metin yeniden incelemeye gelir; şart (c): `general-document` için 40 senaryoluk şablon
     seti yok, şablon doğrulanmış sayılmaz — **TL açık işler listesine not** (bu planın kapsamı değil).
   - Test: şablon kataloğu testleri yeşil (`load_catalog` / `parse_template`); adım 1'in "şablonların parmak izi"
     testi bu şablonda sürüm artışıyla güncellenmez: test tanım sözlüğünün eski / yeni kod arasında aynı olduğunu
     ölçer, talimat değişikliği şablonun kendi yeni içeriğidir; `available_update` bildirimi sözleşme testinde
     (`test_definitions.py` şablon güncellemesi maddesi) mevcut davranışla.
   - Belge: `catalog/README.md` gerekiyorsa (şablon sürümü notu); docs/07 › Arama kipi'nde "mevcut asistanların
     kopyalanmış talimatı değişmez; şablon güncellemesi kurumun kararı" cümlesi (adım 4 belgesine eklenir, adım 5
     commit'inde).
6. **Dış API belgesi — `public-api-engineer`** (yüzeyin sahibi `agent-engineer`; onay adım 3'ten önce alındı:
   `docs/denetim/2026-11-24-rm-onaylar.md` › public-api-engineer, ONAY).
   - Koşul 1 (docs/03 › agent-service paragrafı): "dayanak bulunamadığında `metadata.not_found`" → "doküman araması ya
     da okuması bu koşuda koştuğu hâlde dayanak bulunamadığında `metadata.not_found`"; aramasız turda `metadata.steps` ve
     `metadata.sources` boş olabilir.
   - Koşul 2 (docs/03 › akış paragrafı, "`status`: bir araç çalışmaya başladı ... araç bitince `step` gelir" yanına):
     "Doküman araçlı asistanda arama koşmadan önceki ilk model iletisi tutulurken bir kez `step_started` (`kind:
     "general"`) gelir; ardından `step` gelmeyebilir. Bu iletinin metni araç çağrısıyla biterse akmaz, araçsız biterse
     tek parça akar; yetkili cevap `metadata.answer`."
   - Sürüm notu: **satır eklenir** (onay kararı b). docs/03 › Hata biçimi › Hata kodu değişiklikleri tablosuna onay
     kaydındaki satır aynen; tarih adım 3 commit'inin günü:

```markdown
| 2026-11-24 | `metadata.not_found` dayanak bulunamayan her turda; aramasız turda da sabit "bulunamadı" cevabı | `metadata.not_found` yalnızca doküman araması / okuması koşmuş turda; aramasız turda modelin cevabı döner. Akışta, arama öncesi ilk ileti tutulurken bir kez `step_started` (`kind: "general"`, ardından `step` gelmeyebilir); araç çağrısıyla biten iletinin metni akmaz | `POST /v1/chat/completions` (akışlı ve akışsız), Agent Protocol `/runs/wait` · `/runs/stream`, `POST /v1/runs` |
```

   - Test: dış sözleşme testi için yeni dosya gerekmez (onay kararı c): şema aynı; adım 3'ün motor testleri tel
     biçimini OpenAI chunk'ı olarak çözüp doğrular ve sözleşme testi yerine geçer.
7. **Sihirbaz, radyo bileşeni ve panel etiketi — `frontend-engineer`** (adım 1'den sonra).
   - Dosyalar: `components/ui/radio-group.tsx` (yeni; shadcn CLI, kurulu `radix-ui`; `git diff package.json
     package-lock.json` boş — şart 5), `retrieval-card.tsx` (yeni), `step-capabilities.tsx` (kartı yerleştirme),
     `schemas.ts` (zod enum), `wizard-values.ts`, `assistant-wizard.tsx` (yeni asistan varsayılanı: tek sabit
     `DEFAULT_RETRIEVAL_MODE = "always"`, adım 10'da değişir; "Önerilen" rozeti `routed`'da — K10), `lifecycle.ts` +
     `diff-view.tsx` (fark satırı), `lib/limits/labels.ts` (iki kısıt), çeviri. Ortak yardımcılar: `FormField`,
     `t()` / `k()`; tasarım `docs/design-dna.md` tokenleri.
   - Test (vitest): kart yalnızca Doküman araması seçiliyken görünür; seçim forma yazılır ve gövdeye gider; eski taslak
     (alan yok) `always` ile açılır; yeni asistan `always` ile başlar ve rozet `routed`'dadır; klavyeyle seçim (radyo grubu ok tuşları); fark görünümünde satır; şema testleri.
     `architecture.test.ts`, `code-standard.test.ts`, `i18n-keys.test.ts` yeşil.
   - Görsel doğrulama: tarayıcıda sihirbaz ③ Yetenekler, masaüstü + mobil ekran görüntüsü; operatör konsolu kısıt
     satırları.
   - Belge: docs/10 › ③ Yetenekler (Arama kipi kartı, metinleri, varsayılan).
8. **Ölçüm seti — `ai-quality`** (adım 4 ve 5'ten sonra; koşmaz, yalnızca hazırlar; **inceleme `reviewer`**, şart 7).
   - `evals/patterns/run_retrieval.py` (UY emsali, `engine_bench`): gerçek model + gerçek motor, sahte arama aracı
     (`evals/search/corpus`'tan sabit parçalar), kip × senaryo × tekrar. Senaryo türleri: `chat` (selam, hal hatır,
     teşekkür, biçim isteği, genel yazma isteği), `fact` (kuruma özgü, aranmalı), `follow` (iki turlu takip sorusu),
     `trap` (kuruma özgü görünen ama dokümanda olmayan; uydurmamalı). Talimat ekseni: yalın talimat ve **şablon
     talimatı** (`catalog/general-document.yaml`'ın yeni sürümü ile sürüm 2'si) — "şablon talimatlı asistan × chat"
     senaryoları (şart 4) her kipte. Ölçülenler: `chat`'te arama oranı ve sabit "bulunamadı" oranı (hedef 0), `fact` /
     `follow`'da arama oranı (aramadan cevap = kusur), aramasız cevaplarda uydurma (yargıç güçlü model; UY gibi
     gerekçeli), süre (yönlendirici payı ayrı), jeton, yönlendirici `reason` dağılımı (`unparsed` oranı ayrı satır).
     Rapor `evals/reports/<tarih>-patterns-retrieval.md`, içerik loglanmaz.
   - `evals/assistants/hr-policy.yaml`: `kind: chat` senaryoları (en az 8; beklenen: adımlarda `search_documents` yok,
     `metadata.sources` boş, `not_found` yok); var olan `fact` / `calc` / `refuse` senaryolarına "arama koştu" ölçütü
     (`run_eval.py` `metadata.steps`'ten okur). Eşikler (veto alanı) `ai-quality` tarafından sette yazılır.
   - `evals/assistants/README.md` ve `evals/` belge satırları.
   - Test: `backend/tests/test_eval_patterns.py` deseni (set biçimi, betik içe aktarılabilir); yeni
     `backend/tests/test_eval_retrieval.py` ve `backend/tests/test_eval_scoring.py` güncellemesi — kök test dosyaları
     `test-engineer`'ın; değişikliği yapan (`ai-quality`) yazar, `test-engineer` danışılan ve danışma commit iletisinde
     yazılır. Kapsam (denetmen sürüm 3 notu): `evals/engine_bench.py` (`FixedSearch`, `FixedLibrary`, `run_retrieval`)
     bu adımın dosyasıdır.
   - Durum: ilk commit 0c66dc0f; `reviewer` 1. tur **DÜZELTİLMELİ** (3 YÜKSEK; `docs/denetim/2026-11-24-rm-onaylar.md`).
   - **Düzeltme (sürüm 4, yeni commit — `ai-quality`; inceleme `reviewer` 2. tur):**
     1. `test_eval_scoring.py`: fact / calc / refuse senaryolarına arama adımı (`steps=[{"tool": "search_documents",
        "ok": True}]`); "aramasız ret / aramasız cevap" ayrı testte (YÜKSEK).
     2. `run_eval` modül adı kirlenmesi giderilir: `run_retrieval` yardımcıları kendi adıyla alır (`assistants.run_eval`
        gibi); testler `monkeypatch.syspath_prepend` / `sys.modules` yalıtımıyla ya da dosya yolundan benzersiz adla
        yükler; tam takımda sıra bağımlılığı kalmaz (YÜKSEK).
     3. Yönlendirici logu `hisar.agent` logger'ından (adım 4'ün logger'ı, aynı sabit), seviye INFO, `finally` içinde eski
        seviyeye dönüş; routed satır varken karar sayısı eksikse rapor "—" değil KALDI / açık uyarı;
        `tests/test_logging.py` yeşil (YÜKSEK).
     4. hr-policy `refusal` oranı `Score.refused`'dan hesaplanır, arama ayrı satırda; eşiklerin yeni anlamla korunduğu
        sette yazılır.
     5. Okunamayan yargı ve hata ayrı sayılır: trap kabulü yalnızca yargılanmış satırlarla; okunamayan sayısı raporda;
        yargıç / motor hatası satıra `error` (koşu durmaz); beklenen ve gelen öğe sayısı karşılaştırılır.
     6. Çok turlu `chat` devamları da yargılanır (kaynak: parçalar, geçmiş, önceki tur); sonuç bilgi satırı.
     7. Birimli beklentiler ("5 gün", "3 parça" …) ya da sözcük sınırlı sayı; madde numarasıyla çakışma kalkar.
     8. Test boşlukları: `verdicts` başarısız durum testi, `RouteLog` gerçek logger adıyla (`logging.getLogger(
        "hisar.agent").info(ROUTE_EVENT, extra=…)`), `_source` / yargıç kaynağı kurulumu; `pytest.raises`.
     9. `DOCUMENT_READS` (ve `REFUSAL`) tek kaynaktan: `from assistants.run_eval import REFUSAL, DOCUMENT_READS`.
     Ayrıca (`ai-quality` adım 3 şartı b): tuzak senaryoları 4'ten **en az 8'e**, adım 4 veto incelemesinden önce.
     `reviewer`'ın DÜŞÜK bulguları (tuzak `expect_not` daraltma, yalnızca `get_document` çağrısında yargıç kaynağı)
     aynı commit'te düzeltilir. Logger adı ve log alanları adım 4 commit'inden sonra yeniden doğrulanır (teslim
     kapısında).
9. **Ölçüm hedefi — `devops`.** `infra/Makefile` `eval-retrieval: ## Arama kipi ölçümü (RM) ... [r=3] [mode=auto|routed|always]`.
   Test: `make help` satırı; CI ruff `../infra` temiz.
10. **Varsayılanı `routed`'a çevirme — koşullu (TL K4, sürüm 4).** Bu aşamanın teslim kapısı, push, dağıtım ve sunucu
    ölçümünden sonra; ayrı commit ve kendi teslim kapısı (yeni kayıt).
    - Koşul (`ai-quality` adım 3 şartı c; TL): sunucuda güçlü modelle `make eval-retrieval` (`run_retrieval`) ve
      `make eval-assistant t=hr-policy` koşar; **tuzak sorularında uydurma `always`'tan fazla değil** ve **hr-policy
      `refuse` oranı ≥ 0,83** (adım 8 düzeltmesindeki `refused` tanımıyla). Biri tutmazsa varsayılan `always` kalır, adım
      10 yapılmaz ve TL'ye rapor edilir.
    - Değişiklik (TL onayıyla): `DEFAULT_RETRIEVAL_MODE = ROUTED` (`platform-engineer`; sözleşme testleri ve birim
      testleri yeni varsayılanla, parmak izi testi aynen geçer) ve ön yüz varsayılan sabiti `"routed"`
      (`frontend-engineer`; vitest). Her biri tek satırlık kod değişikliği + test beklentisi; iki sahip, iki commit
      (önce arka uç, `gen:api` ile OpenAPI `default`'u).
    - Belge: docs/07 › Arama kipi (tarihli kayıt: varsayılan `routed`; ADR-043 sonucu — `require_eval` /
      `min_eval_score` kurumlarında eski değerlendirmenin güncel görünmesi) ve docs/03 › Asistan tanımı alanları
      ("anahtar yok = `routed` (<tarih>'ten; öncesi `always`)").

Sonra: `reviewer` (bütün adımlar, adım 8 dahil), `ai-quality` veto incelemesi (adım 3, 4, 5 — kendi yazdığı adım 8 hariç,
şart 7), `public-api-engineer` onayı (adım 3'ün commit'inden önce — alındı; adım 6), öz-kontrol (§13), `auditor`
teslim kapısı (adım 1–9). Adım 10 sonradan, koşullu, kendi teslim kapısıyla.
E2E planlanmadı (TL istemedikçe).

## Anayasa / ADR etkisi

- Anayasa: **yok.** Kural kapsamı (`arch_rules.py`, taban / izin listeleri, mimari ve kod standardı testleri) değişmiyor.
- ADR: §10 listesindeki hiçbir başlığa girmiyor (yeni bileşen, kısıt gevşetme, yazma aracı, geçit değişimi yok). Ön
  arama bir "1.5 kararı" olarak docs/07'de kayıtlı; değişikliği aynı yerde tarihle yazmak öneri (K8).
- Mimari harita (`docs/mimari-harita.md`): modül ve bağımlılık değişmiyor → güncelleme yok.

## Doğrulama

- **Adım başı (geliştirirken, §9):** `cd backend && uv run pytest -q tests/modules/<m> tests/contracts/<m>
  tests/test_architecture.py tests/test_modules.py`; adım 1 sözleşme değişikliği → harness testleri de; adım 2
  `hisar_core` → tam takım.
- **Kapılar (`backend-gates` › Kapı komutları, `set -o pipefail`, çıkış kodu okunur):** `uv sync --frozen`; pyright
  kilidi; `ruff check .`; `ruff check --config pyproject.toml ../evals ../infra`; `pytest -q` (OpenAPI, pyright, mimari
  dahil); `infra/security/pip-audit.sh`; `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- **Ön yüz (`frontend-gates`):** `npm run gen:api` sonrası `git diff --exit-code` üretilen tipler; `npx tsc -b
  --noEmit`; `npm run lint`; `npx prettier --check src e2e`; `npx vitest run`; `npm audit --omit=dev --audit-level=high`.
- **Yerel elle doğrulama (ölçüm değil, işlev):** `make up-app` sonrası varsayılan kipte (`always`) davranış bugünkü
  gibi; İK asistanı sihirbazda `routed`'a alınınca "merhaba" → `steps` boş, `sources` boş, cevap selam (akışta tek parça, öncesinde bekleme ifadesi); "yıllık izin kaç gün?" → `search_documents` adımı ve kaynak;
  `always` seçilince bugünkü davranış. Sihirbaz ekran görüntüsü.
- **Ölçüm (TL, sunucuda güçlü modelle, push ve dağıtımdan sonra; yerelde yok):** `make eval-retrieval r=3` üç kip;
  `make eval-assistant t=hr-policy` `always` ve `routed` kipinde (K7: kip portalda değiştirilir). Kabul (`ai-quality`
  şartları): `chat`'te arama oranı ve sabit "bulunamadı" 0; `fact` / `follow` doğruluğu `always`'ın en çok 0,05 altında
  (adım 5 şartı b); tuzakta uydurma `always`'tan fazla değil ve hr-policy `refuse` ≥ 0,83 (adım 10 koşulu); yönlendirici
  p95 ölçülür. Sonuca göre: adım 10 (varsayılan), kısıtların önerilen varsayılanı ve gerekirse şablon metni (yeniden
  inceleme) güncellenir. Rapor yönlendirici
  `reason` dağılımını ve `unparsed` oranını ayrı verir (yüksekse `ROUTER_MAX_TOKENS` / düşünme kipi incelenir); "şablon
  talimatlı asistan × chat" sonucu ayrı satır.
- **Teslim kapısı:** `auditor`, aşama sonunda, push'tan önce; `git diff <plan-sha> -- docs/planlar/RM.md` boş.

## TL kararları / soruları

- **K1 — `always` ayrı kip olarak kalsın mı?** Öneri: **kalsın.** Bugünkü, ölçülmüş güvence (14B uydurması) budur;
  yalnızca belgeden cevap vermesi gereken asistan (İK, sözleşme) isterse seçer; ölçümde `auto` / `routed`'ın
  karşılaştırma tabanıdır. Maliyeti bir enum değeri ve bir radyo seçeneği; kod yolu zaten var (ön arama). Alternatif:
  yalnızca `auto` ve `routed`; `routed` aramayı gerektiğinde zaten yaptığı için bugünkü davranış ayrıca sunulmaz (daha
  az seçenek; güvenceyi isteyen için yol kalmaz).
- **K2 — `routed`'ın ön süzgeci ne olsun?** Öneri: **(e) aynı rolle kısa EVET / HAYIR sınıflaması** — yalnızca harness
  değişir, takip sorusunu bağlamla anlar, yerel ve sunucuda aynı anlam, yerel denemede 12/12 ve ~0,6 sn, eşiği yok
  (kısıtlar süre ve geçmiş penceresi). Alternatif (d): gömme benzerliği + eşik (`retrieval_route_min_score`, ölçülen
  değer önerilen varsayılan) — daha ucuz (~100 ms) ve gerçek bir eşik, ama bilgi katmanı sözleşmesi değişir
  (`rag-engineer`), puanın anlamı yerel (RRF) ve sunucuda (yeniden sıralayıcı) farklı, takip sorusunu bağlamsız ölçer.
  Alternatif (c): anlamsal yönlendirici paketi — §8 dışı, yeni bağımlılık; önerilmez.
- **K3 — `routed`'da arama: ön arama mı, ilk turda zorunlu araç mı?** Öneri: **bugünkü ön arama.** İki arka uçta da
  çalışıyor; Ollama `tool_choice`'u yok sayıyor (ölçüldü), sunucuda adlı araç desteği doğrulanmadı ve `GatewayChatModel`
  `tool_choice`'u bilinçli olarak göndermiyor (2026-10-31). Alternatif: çerçevenin `wrap_model_call` +
  `request.override(tool_choice=<adlı araç>)` ile ilk turda zorunlu araç; önce sunucuda vLLM + LiteLLM üzerinden adlı
  araç desteğinin doğrulanması ve `GatewayChatModel` politikasının (yalnızca adlı araç geçer, `"any"` geçmez) ayrı planla
  değişmesi gerekir; yerelde davranış farklı kalır.
- **K4 — Mevcut ve yeni asistanların varsayılan kipi?** **Karar (sürüm 4, TL 2026-11-24): "Önce always, ölçümden
  sonra routed (Önerilen)".** `DEFAULT_RETRIEVAL_MODE = ALWAYS`; anahtar yoksa `always` (davranış ve parmak izi aynı);
  `routed` / `auto` asistan başına hemen seçilebilir; varsayılanın `routed`'a çevrilmesi adım 10, ölçüm koşuluyla ve TL
  onayıyla. (Sürüm 1 kararı "routed (Önerilen)" bununla değişti.)
- **K5 — Yönlendiricinin modeli?** Öneri: **asistanın kendi rolü** (takım izni garanti; sunucuda `strong` ve `medium`
  zaten aynı model). Alternatif: `medium` (bugün aynı model; ileride ayrı küçük model gelirse daha ucuz, ama kurumun takım
  izni o modeli kapsamayabilir) ya da `models.toml`'a ayrı `router` takma adı (harcama ayrı satırda; `devops`,
  `make models-sync`).
- **K6 — "Arama koştu" `get_document`'ı da kapsasın mı?** Öneri: **evet** (aramasız doküman okuma da doküman iddiasıdır;
  başarısız okumadan sonra uydurma riski aynı). Alternatif: yalnızca `search_documents` (TL sözüne harfiyen).
- **K7 — Ürün yolu ölçümünde kip nasıl değiştirilsin?** Öneri: **TL ölçümler arasında `eval-hr-policy` asistanının kipini
  portalda değiştirip yayınlar** (kod yok). Alternatif: `make eval-setup` / ops CLI'ye `mode=` parametresi (`devops` +
  `platform-engineer`, ek adım).
- **K8 — ADR yazılsın mı?** Öneri: **hayır;** §10 ADR listesine girmiyor, karar docs/07'de ön aramanın kendi kaydının
  yerine tarihle yazılır. Alternatif: "Arama kipi" ADR'si (ön arama 1.5 kararının yerine geçtiği için tarihçede ayrı
  kayıt).
- **K9 — İki sahipli tek commit (süreç boşluğu).** Adım 1'de üretilen OpenAPI / tip dosyaları `frontend/` altında
  (`frontend-engineer` yolu) ama `test_openapi_contract` şemayla aynı commit'te olmalarını istiyor; adım 2'de
  `infra/limits.toml` (`devops`) ile `Limit` kataloğu (`platform-engineer`) `test_limits_defaults` yüzünden aynı commit'te
  olmalı. **TL kararı (sürüm 1: "Kaynağı değiştiren commit'ler (Önerilen)"; şart kaydının boşluk notuna: "Evet, kalıcı
  kural (Önerilen)"):** kural `.claude/skills/team-workflow` › üretilen dosya ve bağlı anahtar satırı maddesi olarak
  yöneticiden ayrı anayasa değişikliğiyle (TL onayı + anayasa değişikliği incelemesi) girer; bu plan o kurala uyar —
  şemayı / anahtarı değiştiren sahip üretilen dosyaları yeniden üretir ve commit'i atar; `limits.toml` satırını `devops`
  yazar, commit'i `platform-engineer` iki yolu adıyla vererek atar. Kural yürürlüğe girmeden adım 1 ve 2'nin commit'i
  atılmaz (teslim kapısı commit sahipliğini bu kurala göre ölçer). Rol dosyalarındaki çelişki
  (`.claude/agents/devops.md` "`limits.toml` + `catalog.py` birlikte", `.claude/agents/platform-engineer.md`
  `limits.toml`'u devops'a veriyor) aynı anayasa değişikliğinde giderilir; bu planın kapsamı değildir.

- **K10 — Sihirbazda "Önerilen" rozeti nerede?** TL kararı (2026-11-24): "Rozet routed'da (Önerilen)". Öneri: **`routed`'da kalsın, form varsayılanı ayrıca `always`**
  (yeni asistan bugünkü davranışla başlar; rozet, kurum yöneticisine hedeflenen kipi gösterir ve adım 10'da değişen tek
  şey varsayılan olur). Alternatif: adım 10'a kadar rozet yok (ölçümle doğrulanmamış kipi önermemek; adım 10'da rozet ve
  varsayılan birlikte `routed`'a geçer).

## İzleme

| İstek / karar | Madde |
|---|---|
| "merhaba dediğimde bile rag yapıyor neden?" | Bugün (ölçüldü) › davranışın kaynağı; Tasarım › veri akışı; Doğrulama › yerel elle doğrulama, ölçüm `chat` |
| "langchain kullanıyoruz zaten, ona uygun şekilde auto, routed" | Hazır çözüm notu (agentic döngü, routing deseni, `LLMToolSelectorMiddleware` reddi); `RetrievalMode`; adım 1, 4 |
| `auto`: model araç çağrısıyla karar verir | Veri akışı › AUTO; araç açıklaması; adım 4 testleri |
| `routed`: ucuz ön süzgeç, gerekiyorsa ön arama ya da zorunlu araç | `RetrievalRouter`; K2, K3; adım 4 |
| `always` kalır mı — TL sorusu, öneriyle | K1 |
| Sabit "bulunamadı" yalnızca arama koşmuş turda | Tasarım › kaynak koruması tek kural; adım 3; adım 6 (docs/03); K6 |
| Eşikler parametrik, panel, ölçülen değer önerilen varsayılan | Tasarım › Kısıtlar; adım 2, 7 (etiket); Doğrulama › ölçüm sonrası güncelleme |
| Ölçüm sunucuda güçlü modelle, sonda; yerelde yok | Doğrulama › Ölçüm; adım 8 (yalnızca hazırlar), 9 |
| Yeni kütüphane yok; anlamsal yönlendirici §8'de yok | Hazır çözüm notu (c); K2 |
| Hazır çözüm notu, kurulu sürümler ve kaynakta doğrulama | Hazır çözüm notu; Bugün › kurulu sürümler, yetenek denemesi |
| Yama şüphesi | Tasarım › "Yama değildir, çünkü …" |
| Test planı (§9) | Adımlar › her adımın Test satırı; Doğrulama |
| Belgeler: docs/07, docs/03 (dış yanıt), docs/10, docs/11 | Adım 1 (docs/03 portal), 3, 4, 5 (docs/07), 6 (docs/03 dış), 7 (docs/10), 2 (docs/11) |
| Göç ve parmak izi; varsayılan değer parmak izini değiştirmesin (TA `Definition.browser` emsali) | Tasarım › Mevcut asistanlar, parmak izi; adım 1 testleri |
| Mevcut asistanlar hangi kipte | K4 (sürüm 4: `always`); adım 10 |
| Yerel 14B ile sunucu güçlü model farkı | Bugün › yetenek denemesi; Tasarım › 14B / güçlü model |
| İş sahiplere göre bölünsün | Adımlar (sahip başına); K9 |
| `public-api-engineer` onayı (dış yanıt / `sources`) | Tasarım › Dış API; adım 3 (commit öncesi onay); adım 6 |
| `ai-quality` veto (aramayı atlayıp uydurmama seti) | Adım 3, 4, 5 (veto), 8 (yazar; inceleme `reviewer`) |
| TL (şart 1): "İlk araç turu bitene kadar metni tut (Önerilen)" | Tasarım › Akış: ilk araç turu; adım 3 testleri (a)–(h), "Görünür değişiklik" |
| TL (şart 4): "Şablon talimatını düzelt (Önerilen)" | Tasarım › Kök şablon talimatı; adım 5; adım 8 talimat ekseni |
| TL (K9): "Evet, kalıcı kural (Önerilen)" | K9; Adımlar giriş paragrafı; adım 1, 2 |
| TL (sürüm 4, K4): "Önce always, ölçümden sonra routed (Önerilen)" | Tasarım › Mevcut asistanlar; adım 1 düzeltmesi; adım 7 (varsayılan, rozet K10); adım 10; K4 |
| TL (sürüm 4, adım 5): "ai-quality metni (Önerilen)" | Tasarım › Kök şablon talimatı (metin aynen); adım 5 |

## Şart → madde (sürüm 1 kaydı)

Kayıt: `docs/denetim/2026-11-24-rm-tasarim.md` (sürüm 1 @ 533cc2c1, ŞARTLI UYGUN).

| Şart / öneri | Karşılayan madde |
|---|---|
| 1 — `auto`'da akış ile son cevap tutarlılığı; kurtarılan / alt görev devamı; adım 3 cümlesi | TL kararı "metni tut": Tasarım › "Akış: ilk araç turu bitene kadar metin tutulur"; adım 3 Test (motor ve akış) (a)–(h); adım 3 "Görünür değişiklik" (eski "görünür davranışı değiştirmez" cümlesi kaldırıldı); docs/07 belge satırı |
| 2 — `public-api-engineer` onayının zamanı ve sürüm notu | Tasarım › Dış API (onay adım 3 commit'inden önce, sürüm notu kararı onayda); adım 3 başlığı; adım 6; "Sonra" paragrafı |
| 3 — kullanıcı tarafı sözleşme testi | Adım 1 › Test (sözleşme, kullanıcı tarafı) `tests/contracts/studio/test_definitions.py`; dosya listesi |
| 4 — şablondaki "önce ara" talimatı | TL kararı (a): Tasarım › Kök şablon talimatı; adım 5 (`platform-engineer`, veto `ai-quality`, `version: 3`, kopyalanmış talimat değişmez); adım 8 "şablon talimatlı asistan × chat"; Bugün › şablon satırı |
| 5 — radyo grubu bileşeni | Tasarım › Sihirbaz (`components/ui/radio-group.tsx`, shadcn CLI, kurulu `radix-ui`, yeni bağımlılık yok); dosya listesi; adım 7; Bugün › radyo satırı |
| 6 — hazır çözüm notunda `response_format` | Hazır çözüm notu › "Yönlendirici cevabının sağlayıcı tarafında kısıtlanması" satırı |
| 7 — `ai-quality` kendi adımını incelemesin | Adım 8 başlığı (inceleme `reviewer`); "Sonra" paragrafı (veto 3, 4, 5); İzleme |
| Öneri — K4 sonucu docs/07 ve docs/03'e | Sürüm 4: varsayılan `always` olduğundan ADR-043 sonucu adım 10'a taşındı (Tasarım › Mevcut asistanlar; adım 10 belge) |
| Öneri — `DefinitionIO`'da `RetrievalMode` | Tasarım › Modüller (`DefinitionIO.retrieval_mode: RetrievalMode`); dosya listesi |
| Öneri — `parse_template` yolu | Bugün › tanımın saklanması (`studio/domain/template_rules.py::parse_template`); Tasarım › `template_export` satırı; adım 1 testi |
| Öneri — `ROUTER_MAX_TOKENS` ↔ `enable_thinking`, `unparsed` oranı | Tasarım › `RetrievalRouter` › Model (bağımlılık); adım 4 Test (`unparsed`, kesik cevap) ve belge; adım 8 ölçülenler; Doğrulama › Ölçüm |
| Boşluk — K9 iki sahipli commit | K9 (TL kararı, `team-workflow` kuralı yöneticiden ayrı anayasa değişikliğiyle) |

## Şart → madde (sürüm 4 kaydı)

Kaynak: TL kararları (2026-11-24), `docs/denetim/2026-11-24-rm-onaylar.md` (public-api-engineer ONAY; ai-quality adım 3 /
5 veto yok, şartlı; reviewer adım 8 DÜZELTİLMELİ), `docs/denetim/2026-11-24-rm-v3-tasarim.md` (teslim kapısına not).

| Kaynak / şart | Karşılayan madde |
|---|---|
| TL K4: varsayılan `always`, `routed`'a geçiş ölçümden sonra | Tasarım › Modüller (`DEFAULT_RETRIEVAL_MODE`), Mevcut asistanlar; adım 1 düzeltmesi (9181fbb7 sonrası); adım 4 test cümlesi; adım 7 (varsayılan sabiti); adım 10; K4; K10 (rozet) |
| TL adım 5: ai-quality metni, `version: 3`, `verified: false` | Tasarım › Kök şablon talimatı (metin aynen); adım 5 |
| ai-quality adım 3 (a): public-api onayı commit öncesi | Adım 3 › Onay ve incelemeler (alındı) |
| ai-quality adım 3 (b): tuzak 4 → ≥ 8, adım 4 veto incelemesinden önce | Adım 8 düzeltmesi ("Ayrıca") |
| ai-quality adım 3 (c): varsayılan açılmadan sunucu ölçümü, tuzak ≤ `always`, `refuse` ≥ 0,83 | Adım 10 koşulu; Doğrulama › Ölçüm |
| ai-quality adım 5 (b): `chat` arama / "bulunamadı" 0, doğruluk ≥ `always` − 0,05 | Adım 5; Doğrulama › Ölçüm |
| ai-quality adım 5 (c): `general-document` 40 senaryoluk set yok | Adım 5 (TL açık işler notu) |
| public-api-engineer koşul 1 ve 2 (docs/03) | Adım 6 (iki metin aynen) |
| public-api-engineer (b): sürüm notu satırı | Adım 6 (satır aynen) |
| public-api-engineer öneri: `waits=Waits()` testi | Adım 3 › Test (motor ve akış) |
| public-api-engineer açık risk: `chunk_position="last"` | Adım 3 › Açık risk |
| Denetmen v3 notu: `evals/engine_bench.py`, `backend/tests/test_eval_retrieval.py` kapsamı, danışma kaydı | Dosya listesi; adım 8 › Test |
| reviewer adım 8 YÜKSEK 1: `test_eval_scoring.py` | Adım 8 düzeltmesi 1; dosya listesi |
| reviewer YÜKSEK 2: `run_eval` modül adı | Adım 8 düzeltmesi 2 |
| reviewer YÜKSEK 3: logger `hisar.agent` | Adım 8 düzeltmesi 3 |
| reviewer ORTA: `refusal` ← `refused`; okunamayan / hata; chat devamı; birimli beklenti; test boşlukları | Adım 8 düzeltmesi 4–8 |
| reviewer DÜŞÜK: `DOCUMENT_READS` tek kaynak; tuzak `expect_not`; `get_document` kaynağı | Adım 8 düzeltmesi 9 ve "Ayrıca" |
