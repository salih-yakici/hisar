# AKK — always kipi koruması: arama gerektirmeyen işte sabit "bulunamadı" yok, yeni asistanda varsayılan `auto`

**Durum: sürüm 5 (2026-12-02). Sürüm 5 TL onaylı (2026-12-02 — "Onayla (Önerilen)"); denetmen 5. tur bekliyor. Sürüm 4 @ 77fb6c4e TL onaylı, tasarım UYGUN (`docs/denetim/2026-12-02-akk-tasarim-4.md`); adım 1–6 ve adım 7'nin retrieval dışı kısmı commit'li (§ "Yapılanlar"). Sürüm 5: AKT (main, dala b4b9249c birleşimiyle alındı) sonrası etki haritası, adım 7 kalanı (K5, K3 bağlama testi), K6 ek satırları, ai-quality kayıtlarının şartları (TL 2026-12-02 "Uygun (Önerilen)"; § "Şart → madde (sürüm 5)"). Önceki zincir: sürüm 3 @ aba01b05, 3. tur ŞARTLI UYGUN (`docs/denetim/2026-12-02-akk-tasarim-3.md`); sürüm 2 @ 385183b7, 2. tur ŞARTLI UYGUN (`…-tasarim-2.md`); sürüm 1 @ 0c179c54, ŞARTLI UYGUN (`…-tasarim.md`); bulgu 1 "Ekranı düzelt (Önerilen)" = yol b, K8 "Asistanın tanımından oku (Önerilen)", K9 "Onayla, ops komutu (Önerilen)".**

- **Kaynak / TL kararı (aynen, 2026-12-02):** "Koruma + varsayılan kip (Önerilen)" ve "Plana ekle (Önerilen)";
  sürüm 2 için "Ekranı düzelt (Önerilen)", "Asistanın tanımından oku (Önerilen)".
- **TL ölçümü (sunucu, 2026-12-02, `hisar-qwen3.8-27b`, AKD aracı):** single always 22/30 – auto 27/30; delegate
  always 27/30 – auto 30/30. Boş ön aramadan sonra bağlantıya geçmeme hipotezi düştü (hedef altı senaryoda `stalled`
  0). Asıl kusur **y03** (metin yeniden yazma): always'te ön arama boş → model araç çağırmadan metni yazar →
  `require_sources` sabit `NOT_FOUND_ANSWER` verir (özet: stalled 2/30, sabit bulunamadı 2/30, ikisi de y03). **h02**
  set hatası ("bulamadım" kalıpta yok). **w03** bir koşuda kartsız "Talebi oluşturdum" (uydurma yazma) → İzlenecek.
- **Ad:** `AKK` kullanılmıyor (`docs/planlar/` içinde `AK.md`, `AKD.md` var).
- **Boyut:** M. Harness'ta koruma kuralına tek muafiyet, koşu çizelgesinde `route` olayı (RM'den kalan 500 hatası da
  kapanır), ön yüzde yeni asistan varsayılanı, beş şablon, şablon ölçümünde kip tanımdan, set düzeltmesi. Göç yok, saklı
  veri değişmez.
- **Sıra ve çakışma:** AKD kapalı (teslim UYGUN, 0123bc7a). AKT (`docs/planlar/AKT.md`, teslim
  `docs/denetim/2026-12-02-akt-teslim.md`) main'e girdi ve claude/akk'a b4b9249c birleşimiyle alındı (yeniden tabanlama
  yok); AKT `evals/retrieval_scoring.py`, `retrieval_report.py`, `patterns/run_retrieval.py`,
  `patterns/scenarios_retrieval.yaml` ve `backend/tests/test_eval_retrieval_guard.py`'ye dokundu → AKK adım 7'nin
  retrieval kısmı AKT'nin üstüne yazılır (sürüm 5). RM'nin "adım 10 — varsayılanın `routed`'a geçişi" maddesi bu planla `auto` yönünde karara bağlanır (K4).

## Bugün (ölçüldü)

**Koruma.** `backend/modules/harness/domain/grounding.py` (50 satır, saf): `ungrounded(assistant, steps, sources, *,
attached, decided)` = `_guarded` (`require_sources`, kaynak yok, ek yok, onay turu değil) **ve** `searched(steps)`
(`search_documents` / `get_document` adımı var) **ve** `_anchored` değil (`list_documents`, `calculate`, `mcp:`,
`assistant:`, `sub_task:` başarılı adımı yok). İki üretim tüketicisi: son cevap `run_result.finish_answer` (:147, metni
`NOT_FOUND_ANSWER` yapar, `metadata.not_found = no_match`) ve akış `RunState.grounded()` (`run_layers.py:166`; dayanak
yoksa metin akmaz, cevap `done` olayında tek parça). `undecided` / `holds_text` aramasız turda metni tutar.

**Kusurun kökü (ölçüldü).** Ön arama `ToolSetup.prefetch` (`tool_setup.py:250`) sonucu modelin kendi çağrısı gibi
`Step("search_documents", …)` olarak `result.steps`'e ekler; adım modelin aramasından ayırt edilmez (yalnızca log
`prefetch: True`). auto'da y03 aramasız biter → `searched` yanlış → koruma uygulanmaz → geçer. always'te ön arama
adımı `searched`'ı doğru yapar → kullanıcının kendi metnini yeniden yazan cevap "doküman iddiası" sayılır. Aynı yol
always'te selam ve genel yazma isteğinde de sabit cevap verir (docs/07 "selama da arıyordu"; retrieval setinde always
sohbet satırları `chat_not_found_max` ölçütüne girmiyor, `evals/retrieval_scoring.py:106` yalnızca auto / routed).

**Korumanın gerekçesi (değişmez).** docs/07 › Kaynaksız cevap: boş aramaya rağmen "genellikle 20–30 gün" uydurması;
docs/07 › Arama kipi: 14B aramadan "yılda 2,5 gün". Karşı örnek testi
`test_always_prefetch.py::test_without_a_connection_call_the_guard_still_answers_not_found` ("Genellikle 14 gündür."
→ `NOT_FOUND_ANSWER`) korunmalı.

**Var olan yönlendirici.** `services/retrieval_router.py` (111 satır): `RetrievalRouter.decide(r, messages) ->
RouteDecision` — aynı rol, müşteri anahtarı, araçsız, `temperature 0`, 3 jeton; `ROUTER_PROMPT` "önceki cevabı yeniden
biçimlendirme ya da kuruma özgü bilgi gerektirmeyen genel yazma isteği: HAYIR", "emin değilsen EVET"; zaman aşımı /
hata / anlaşılmayan → arama (güvenli yön). Kısıtlar `retrieval_router_timeout_s`, `retrieval_router_history_messages`.
`wants_search` yalnızca routed'da `decide` çağırır. **Tek örnek** `engine.py:68` `RunPreparation(…, router=
RetrievalRouter(models, limits, model_name))` satır içinde kurulur; motorda başvurusu yok (bulgu 7). Engine: `:88`
prefetch → `:90` invoke → `:91` `finish` (`run_resume.py:104` → `finish_answer`).

**Koşu izi ve koşu detayı (bulgu 1, ölçüldü).** `trace_event(r.result, "route", {"search", "reason"})`
(`retrieval_router.py:83`, routed kipi) → `result.trace` → `RunRecord.timeline` (`agent_runner.py:297`) → `runs.timeline`
jsonb (`pg_run_log.py:51`) → `GET /usage/runs/{run_id}` (`apps/portal_api/api/views/usage.py:146`,
`RunEventOut(**e)`). `RunEventOut.k` (`apps/portal_api/api/views/schemas.py:214`) `Literal["model", "tool", "retry",
"fallback"]` → `route` olayı `literal_error` → **routed asistanın koşu detayı bugün 500** (RM'den kalan hata; hiçbir
test koşu detayını `route` ile okumuyor; `tests/portal_api/api/test_run_trace_api.py:19–23` yalnızca dört tür).
Ön yüz: `features/analytics/types.ts:12` `RunEvent`, `features/analytics/components/run-timeline.tsx:92–122` (`switch
(e.k)`, `default` dalı "Yedek modele geçildi"; `runEventOutKValues` için `enumMap` yok); bileşen testi yok.
docs/03:1246 `timeline[{k: model|tool|retry|fallback, …}]`; docs/10:108 zaman çizelgesi türleri.

**Varsayılan kip (ölçüldü).** `modules/studio/contract/definition.py:55` `DEFAULT_RETRIEVAL_MODE = ALWAYS` iki anlam
taşıyor: (1) **anahtarı olmayan saklı tanımın kipi** (`_retrieval_mode`, `from_dict`; `to_dict` varsayılanı sözlüğe
yazmaz → mevcut asistanların çoğunda anahtar yok), (2) giriş varsayılanı (`DefinitionIO.retrieval_mode`,
`apps/shared/api/templates.py:41`; `Definition._retrieval` arama aracı yoksa). **Bu sabiti `AUTO` yapmak bütün mevcut
asistanların kipini göçsüz değiştirir** → TL şartı ("mevcut asistanlar değişmez") gereği sabit değişmez. Sabitin
yorumu (`definition.py:53`) "routed'a geçiş … (RM adım 10)" diyor (bulgu 2).
Yeni asistan yolları: (a) ön yüz boş sihirbaz `assistant-wizard.tsx:135` `retrieval_mode: DEFAULT_RETRIEVAL_MODE`
(ön yüz kopyası `features/assistants/retrieval.ts:12` "always"); (b) şablondan (`wizard-values.ts:146 fromTemplate`,
API `AssistantCreateIn.template_slug`, ops `eval_setup_service.py:69`) → şablonun kipi; `catalog/*.yaml` hiçbirinde
`retrieval_mode` yok (test `test_retrieval_mode.py:71` sabitliyor); `search_documents` taşıyan beş şablon:
`contract-review` (v2), `general-document` (v3), `hr-policy` (v2), `it-help-desk` (v1),
`vulnerability-impact-analysis` (v1). Şablon güncellemesi (`template_update.apply_template`) şablonun kipini taşır;
sürüm artışı mevcut asistana yalnızca bildirim çıkarır (taslak, kurumun kararı; docs/07).
**Dış API:** portal ve ops-api iç yüzey (ADR-099 madde 1); `retrieval_mode` dış API'de alan değil (docs/03:2258).

**Güçlü model ayrımı (ölçüldü).** `infra/models.toml`: sunucuda `strong = medium = qwen3.8-27b`, yerelde
`strong = medium = qwen2.5-14b`. Tanım yalnızca rol adı taşır (§7.5); **rol, 14B / 27B ayrımını yapamaz** — ayrım
kurulumun (`MODEL_BACKEND`) özelliğidir.

**Şablon ölçümünün kip etiketi (bulgu 4, K8).** `evals/assistants/run_eval.py:40–41` `DEFAULT_MODE = "always"` (TL
2026-11-24 "Etiket yoksa always say"), `NO_LABEL_WARNING`; `_report(…, mode=None)` etiketsizde always yazar (:118–120).
Betik yalnızca `EVAL_API_KEY` ile `/v1/chat/completions` çağırır; dış API kipi taşımaz → tanımı okuyacak yol yok.
Tanımı okuyan yer: ops CLI `eval-setup` (`apps/ops_api/cli.py:86`, portal-api konteynerinde, `EvalSetupService`,
`eval_name(template)` adlı asistan). Emsal: `evals/voice_outcome/run_outcome.py:97,157` — betik `EVAL_COMPOSE` ile
konteynerde komut koşar, anahtarı stdin'den verir. Anahtardan kurum: `modules.platform.contract.ApiKeys.authenticate
(key) -> ApiKeyIdentity` (`core.py:107`); tek uygulaması `LiteLLMApiKeys(http, PgTenantGuard(sessions))`
(`platform/adapters/litellm_keys.py:22`, `/key/info` göreli adresle; agent-service `wiring/infra.py:104`,
`dependencies.py:269` aynı biçimde kurar). Müşteri anahtarıyla `/key/info` **doğrudan geçide** gider (ADR-009):
adres `s.litellm_base_url` (`hisar_core/config.py:101`, anahtar alanı bilinçli olarak yok; portal-api konteynerinde
`LITELLM_BASE_URL: http://litellm:4000`, `llm` ağı, `infra/compose.yml:536,590`); emsal agent-service `main.py:53`,
`runs_worker.py:68`. litellm-admin kapısı (`apps/litellm_admin/main.py:66–73`) müşteri anahtarını yalnızca MCP yolunda
geçirir, buraya uygun değildir (3. tur bulgu 1). Hatalar:
`invalid_api_key` (401), `key_not_bound_to_tenant` / `tenant_not_active` (403), `gateway_unavailable` (502).
**Ölçülen kip yayındaki sürümdür (2. tur bulgu 1):** `/v1/chat/completions` yayındaki sürümü koşar
(`studio/contract/records.py:38` `published_version`); `AssistantDefinitions.list` taslağı döndürür. Yayındaki tanım:
`AssistantPublishing.version(actor, id, version)` (`contract/services.py:92`) → `AssistantVersion.definition`
(`records.py:158`); `EvalSetupService` `publishing`'i zaten alıyor (`eval_setup_service.py:53`), kurulumda yalnızca
taslak değiştiyse yayınlar (:70–71). `wiring/eval_setup.py:37` `eval_setup_service(slug, operator)` kaynakları (motor,
Redis, kova, DBOS istemcisi, HTTP) açıp servisi tek gövdede kurar; kurum yalnızca `by_org_alias(slug)` ile bulunur
(`PgTenantDirectory`'de kimlikle arama yok). CLI testi emsali `tests/portal_api/api/test_ops_cli_export.py` (bağlama
işlevi `monkeypatch` ile sahte, `capsys`). CLI docstring komut listesi `cli.py:1–20`. Sabitleme: `backend/tests/test_eval_retrieval.py:304–319`
(`NO_LABEL_WARNING`, etiketsiz rapor). Belge: `evals/assistants/README.md:29–34`, `run_eval.py:9` docstring.

**Set.** `evals/patterns/scenarios_delegate.yaml:374` h02 `facts` grubunda "bulunamadı", "yok" … var, "bulamadım" yok
(`fold` alt dizgi araması, `run_eval.py:123`). Rapor başlığı set sürümü yazmıyor (`team_eval.py:241`
"Set: scenarios_delegate.yaml").

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| "Bu istek doküman gerektiriyor mu" kararı | LangChain 1.4.4 `langchain/agents/middleware/` (kurulu paket listelendi: summarization, todo, model_fallback, model/tool_retry, tool_selection, pii, context_editing, human_in_the_loop, tool_call_limit, model_call_limit, tool_emulator, file_search, shell_tool …) — dayanak / uydurma ara katmanı **yok**; LangGraph Self-RAG / "answer grader" yalnızca öğretici desen, kütüphane değil; **kendi kodumuz `RetrievalRouter.decide`** (RM, sunucuda ölçülen routed kipi) | §6 madde 0: var olan yönlendirici, var olan tek örneğiyle yeniden kullanılır; aynı istem, aynı kısıtlar, aynı güvenli yön. Yeni istem, yeni kısıt, ikinci örnek yok |
| Ön arama adımını tanıma | `Step`'e alan (conversations `ChatStep` sözleşmesi, dış `metadata.steps`); `RunState` alanı | `RunState.prefetched` (harness içi); başka modül sözleşmesi ve dış şema değişmez |
| Koşu çizelgesinde yönlendirici kararı | olayı yazmamak (yalnızca log; RM hatası açık kalır); `RunEventOut`'a tür | TL: yol (b) — `RunEventOut.k += "route"`, isteğe bağlı alanlar; var olan `OutModel`, yeni şema yok |
| Yeni asistanda `auto` | `DEFAULT_RETRIEVAL_MODE`'u değiştirmek (mevcutları değiştirir, reddedildi); göçle eski tanımlara `always` yazmak (veri değişir, TL şartına aykırı); `DefinitionIO` varsayılanını değiştirmek (anahtarsız PUT mevcut asistanı çevirir); **yeni asistan yolundaki başlangıç değeri** | Ön yüz boş sihirbaz başlangıcı + beş şablonun YAML'ı (veri güdümlü, şablon sürüm kuralı). Backend'de yeni sabit yok (ikinci kullanıcısı yok) |
| Güçlü model ayrımı | rol adı (ayırmıyor); `models.toml` model özelliği (inference sözleşmesine alan + studio okuması); kurum ayarı / `limits.toml` | Koşulsuz yeni-asistan varsayılanı (K2); ürün sunucuda 27B ile koşar |
| Şablon ölçümünde kipi tanımdan okuma | dış API'ye alan (docs/03:2258 "alan değildir", reddedildi); ops-api ucu (operatör belirteci, yeni dış-iç yüzey); `eval-setup` çıktısını elle `--mode`'a taşımak (tahmin değil ama elle); **ops CLI alt komutu + `EVAL_COMPOSE` emsali** (`run_outcome.py`) ve `ApiKeys.authenticate` | ops CLI `eval-mode` (anahtar stdin'den, kurum anahtardan; var olan `EvalSetupService` ve `eval_name`); `make eval-assistant t=<şablon>` kullanımı değişmez (K9) |
| Anahtar → kurum (ops CLI'da) | yeni doğrulama kodu / ikinci anahtar sorgusu (reddedildi); **var olan `LiteLLMApiKeys(http, PgTenantGuard(sessions))`** | agent-service'in kurduğu biçim aynen; HTTP istemcisinin taban adresi `s.litellm_base_url` (doğrudan geçit, ADR-009; master anahtar bu istemciye verilmez; `authenticate` başlığa müşteri anahtarını koyar) |
| Yayındaki kip | `assistants.list` (taslak, ölçülen değil — reddedildi); **`AssistantPublishing.version`** (var olan sözleşme yöntemi) | yeni port yok |
| Set kalıbı | `fold` alt dizgi eşlemesi (var) | kalıp listesine sözcük; puanlama kodu değişmez |

Yeni bağımlılık yok (§8).

## Etki haritası (§10, ADR-101)

| Değişen ad / davranış | Arama | Tüketiciler | Güncelleyen / adım |
|---|---|---|---|
| `RunEventOut.k` += `"route"`; yeni alanlar `search: bool \| None = None`, `phase: str \| None = None` (varsayılan değersiz `None`, üretilen tipte `?:`) | `git grep -n "RunEventOut\|runEventOutKValues\|RunEvent\b" -- backend frontend/src docs` | `views/schemas.py:212,229` (tanım, `RunDetailOut.timeline`), `views/usage.py:17,146` (değişmez, `RunEventOut(**e)` yeni alanları alır); üretilen `frontend/src/lib/{openapi.json,api-types.gen.ts}` (`gen:api`, Bağlı dosya); `frontend/src/features/analytics/types.ts:12` (değişmez), `run-timeline.tsx:92–122` (`route` dalı; `case "fallback"` açık ve `default`'ta derleme anında kesin karşılıklılık denetimi — sonraki yeni tür derleme hatası verir, sessizce "Yedek modele geçildi"ye düşmez; adım 2); `tests/portal_api/api/test_run_trace_api.py` (yeni test); `tests/test_openapi_contract.py` (üretilen dosyayla eşitlik); docs/03:1246, docs/10:108 | platform-engineer 1; frontend-engineer 2 |
| Kaynak adımı ön yüzü kırmaz mı (ADR-098 ek 2, ek 3) | `git grep -n "enumMap(runEventOutKValues" -- frontend/src` → yok | `runEventOutKValues`'u `enumMap` kullanmıyor; `switch` `default` dalı var → adım 1 commit'inde `tsc -b` ve S18 yeşil kalır. Ek 3'ün "önce ön yüz satırı" sırası burada uygulanamaz: `case "route"` tip `route` içermeden TS2678 verir; ölçüt (kaynak commit'inde `tsc -b` + `i18n-keys` + `enum-maps` + `vitest src/features/analytics` yeşil) sağlanır. Arada `route` satırı "Yedek modele geçildi" etiketiyle görünür (push öncesi, hat içi) | platform-engineer 1, frontend-engineer 2 |
| `grounding.ungrounded(…)` → `+ needs_documents: bool` (yalnızca anahtar sözcük, **varsayılansız**; yanlışsa koruma uygulanmaz) | `git grep -n "ungrounded(" -- backend evals` | `run_result.py:147` (açık geçer), `run_layers.py:166` `RunState.grounded()` (`needs_documents=self.needs_documents`, açık), `tests/modules/harness/test_grounding.py:22` (açık değer) | agent-engineer, 3 |
| `run_result.finish_answer(…)` → `+ needs_documents: bool` (anahtar sözcük, varsayılansız) | `git grep -n "finish_answer(" -- backend evals` | `run_resume.py:104` (`needs_documents=r.needs_documents`), `test_grounding.py:84` (açık değer) | agent-engineer, 3 |
| `RunState` → `+ prefetched: bool = False`, `+ needs_documents: bool = True` (sona; durum alanı, koşu başında doğru, yalnızca muafiyet yanlışa çevirir) | `git grep -n "RunState(" -- backend evals` | `engine.py:104` (konumsal, sona eklenen alan bozmaz), `test_agent_runner.py:1786`, `test_retrieval_router.py:43` (değişmez) | agent-engineer, 3 |
| `RunPreparation.prefetch` ön aramada `r.prefetched = True` (imza aynı) | yalnızca tanımlandığı dosya | — | agent-engineer, 3 |
| Yönlendirici bağlantısı: `engine.__init__` `self._router = RetrievalRouter(models, limits, model_name)` bir kez, `RunPreparation(router=self._router)`; `engine.run` `:90`–`:91` arası `self._router.needs_documents(r, messages)` (bulgu 7) | `git grep -n "RetrievalRouter(" -- backend evals` (hafif yol) | `engine.py:68` (tek üretim örneği, alana taşınır), `test_retrieval_router.py:48` (doğrudan kurar, değişmez); ikinci örnek yok | agent-engineer, 3 |
| `RetrievalRouter.needs_documents(r, messages) -> bool` (ekleme; `decide`'ı kullanır) | yalnızca ekleme | `engine.run` | agent-engineer, 3 |
| Log olayı `agent.grounding_route` (yeni; `mode`, `search`, `reason`, içeriksiz); koşu izi `{"k": "route", "search", "reason", "phase": "guard"}` | `git grep -n "agent.retrieval_route\|\"route\"" -- backend evals frontend/src` | `evals/patterns/run_retrieval.py:111–129` `RouteLog` iki olayı ayrı alanlara okur (AKT): `agent.retrieval_route` → `last`, `agent.grounding_route` (`retrieval_scoring.py:16` `GUARD_EVENT`) → `guard`; ayrı ad routed ölçümünü karıştırmaz, bekçi kararı ayrıca sayılır (`guard_summary`, `_guard_verdict`); adın ürün loguyla kopmaması K3 bağlama testi (adım 7); iz `runs.timeline` → koşu detayı (adım 1 ile okunur); `test_retrieval_router.py:73,97` (routed izi, `phase` yok, değişmez) | agent-engineer, 3 |
| **Davranış:** always'te ön arama tek doküman adımıyken ve koruma devreye girecekken yönlendirici çağrısı (bir model çağrısı daha) | `git grep -n "NOT_FOUND_ANSWER" -- backend/tests evals` → `test_agent_runner.py` 7 (`:502,552,632,638,644,646,717`), `test_always_prefetch.py` 3, `test_grounding.py` 3; `git grep -n "RetrievalMode.ALWAYS" -- backend/tests` → `test_team_eval.py:266,291`, `agent_service/test_eval_runner.py:18`, `test_retrieval_router.py:116` | `ScriptedModel` betiği bitince `answer("son")` döner → `parse` "unparsed" → arama → koruma (sabitlemeler büyük olasılıkla değişmez); `model.calls` sayan testler bir çağrı fazla görebilir; `test_team_eval.py:281` sahte model her çağrıya aynı metni döner → unparsed → `not_found` sürer. Hepsi adım 3 hedefli koşusunda; değişen sabitleme adım 3'te, `test_team_eval.py` ai-quality danışmasıyla | agent-engineer, 3 |
| **Davranış:** `metadata.not_found` always'te arama gerektirmeyen turda gelmez (alan / değer aynı) | `git grep -n "not_found" -- frontend/src ':!*.test.*'` → `assistant-health-panel.tsx:157`, `assistant-health-table.tsx:28–54` ("Bulamadım" oranı); docs/03:2255 dış metin | Sağlık panelinde always asistanların "Bulamadım" oranı düşer (beklenen, kod değişmez); docs/03 dış cümle | public-api-engineer, 4 |
| docs/07 › Kaynaksız cevap, › Arama kipi (`always` maddesi, "Varsayılan" paragrafı) | `git grep -n "require_sources\|Varsayılan:\*\* anahtarı" -- docs/07-ajan-katmani.md` | belge | agent-engineer 3 (Kaynaksız cevap); platform-engineer 5 (Varsayılan paragrafı) — sıra 3 → 5 |
| Ön yüz yeni sabit `NEW_ASSISTANT_RETRIEVAL_MODE = "auto"` (`retrieval.ts`); `DEFAULT_RETRIEVAL_MODE` **değişmez** (anahtar yok = always) | `git grep -n "DEFAULT_RETRIEVAL_MODE" -- frontend/src` | `assistant-wizard.tsx:135` (→ yeni sabit); `wizard-values.ts:146,173,207`, `lifecycle.ts:75` **değişmez, çünkü** saklı / şablon / araçsız tanımda anahtar yok = always; `retrieval.test.ts:17` (openapi eşitliği, değişmez), `:32` sabitleme; `wizard-values.test.ts:11,22`, `lifecycle.test.ts` (değişmez) | frontend-engineer, 2 |
| Kart metni "…yeni asistan “Her soruda ara” ile başlar." + `RECOMMENDED_RETRIEVAL_MODE` (K4) | `git grep -n "ölçümle doğrulanana\|RECOMMENDED_RETRIEVAL_MODE" -- frontend/src docs` | `retrieval-card.tsx:25–28,47`; `locales/en/assistants.json:555`; `retrieval-card.test.tsx:94–106,122–123` (açıklama düzenli ifadesi, rozet); `retrieval.test.ts:30–33`; docs/10:562–570 | frontend-engineer, 2 |
| "RM adım 10" (routed'a geçiş notu) — arama genişletildi (bulgu 2) | `git grep -n "RM adım 10" -- docs backend frontend/src ':!docs/planlar' ':!docs/denetim'` | `backend/modules/studio/contract/definition.py:53` (yorum), docs/03:578, docs/07:82, docs/10:569, `frontend/src/features/assistants/retrieval.ts:10` (yorum) | platform-engineer 5 (`definition.py:53`, docs/03, docs/07); frontend-engineer 2 (docs/10, `retrieval.ts` yorumu) |
| Beş şablon YAML'ına `retrieval_mode: auto` + sürüm +1 (K3) | `git grep -ln "search_documents" -- 'catalog/*.yaml'` | `test_retrieval_mode.py:71–79` (`test_catalog_templates_keep_their_definition_dict`: **yapısal sabitleme**, "hiçbir şablon kip yazmıyor"); `tests/portal_api/api/test_assistants_api.py:95` (hr-policy'den kurulan asistan `"always"` bekliyor); `evals/patterns/run_retrieval.py:90–92,159–162` (AKT sonrası ölçüldü) (yalnızca talimat ve sürüm numarası okur, rapor başlığında sürüm değişir — değişmez); docs/07:96–99 (general-document sürüm 3 tarihçe notu, değişmez) | platform-engineer, 5 (ai-quality veto: `catalog/*.yaml`) |
| docs/03:575–580 (portal tanım şeması, "Anahtar yok = always") | yukarıdaki "RM adım 10" araması | belge | platform-engineer, 5 |
| `wiring/eval_setup.py` iç bölme (davranışsız, §4.2.12): `eval_setup_service` gövdesi `_opened(sessions, tenant_id, operator)` bağlam yöneticisine çıkar; `eval_setup_service(slug, operator)` imzası ve davranışı aynı | `git grep -n "eval_setup_service\|EvalSetupService" -- backend` | `apps/ops_api/cli.py:39,89` (değişmez), `tests/portal_api/api/test_eval_setup.py:5,6,40` (servisi doğrudan kurar, değişmez); `_opened` yalnızca tanımlandığı dosyada | platform-engineer, 5a |
| ops CLI yeni alt komut `eval-mode <şablon>` (anahtar stdin'den) + `EvalSetupService.mode(actor, template) -> RetrievalMode` (**yayındaki sürümden**; yayınsız / asistan yok → hata) + bağlama `eval_mode_service(key, operator)` (`LiteLLMApiKeys(http, PgTenantGuard(sessions))`, `http` taban adresi `s.litellm_base_url` → `tenant_id` → `_opened`) (K8, K9) | yalnızca ekleme; `git grep -n "LiteLLMApiKeys(\|PgTenantGuard(" -- backend` | `agent_service/wiring/infra.py:104`, `agent_service/dependencies.py:269` (emsal, değişmez); yeni testler `tests/portal_api/api/test_eval_setup.py` (servis: yayındaki kip, yayınsız hata) ve `tests/portal_api/api/test_ops_cli_eval_mode.py` (CLI: stdin, hata yollarında anahtar sızmaz); `cli.py:1–20` docstring komut listesine `eval-mode` | platform-engineer, 5b |
| `infra/Makefile` `eval-assistant` → `EVAL_COMPOSE="$(COMPOSE)"` öneki (kullanım `make eval-assistant t=<şablon> [n=5]` aynı) | `git grep -n "eval-assistant" -- ':!docs/planlar' ':!docs/denetim'` | `.claude/agents/ai-quality.md:33,130`, `evals/assistants/README.md:13`, `run_eval.py:7`, docs/07:462, docs/15:343, docs/09:34, `docs/adr/README.md:1039,2865` — **değişmez, çünkü** hedef adı ve parametreleri aynı | devops, 6 |
| `run_eval.py` `DEFAULT_MODE`, `NO_LABEL_WARNING` kalkar, `--mode` kalkar; kip `eval-mode`'dan; rapor adı her zaman `<tarih>-<şablon>-<kip>.md` | `git grep -n "DEFAULT_MODE\|NO_LABEL_WARNING\|_report(\|\-\-mode" -- evals/assistants backend/tests` | `run_eval.py:9,40–41,117–120,156,191,223,236`; `backend/tests/test_eval_retrieval.py:304–319` (etiketsiz rapor sabitlemesi → kaldırılır, kip zorunlu); `evals/assistants/README.md:29–34` | ai-quality, 7 |
| h02 `facts` kalıbı | `git grep -n "id: h02" -- evals` | `scenarios_delegate.yaml:374`; `test_eval_patterns.py:136` (`test_delegate_set_is_consistent` facts içeriğini sabitlemez — değişmez) | ai-quality, 7 |
| Retrieval kabulüne "always: sohbette sabit bulunamadı" (K5) — AKT'nin verdict yapısının üstüne | `git grep -n "chat_not_found_max\|guard_no_max\|def verdicts\|_guard_verdict" -- evals backend/tests` | `retrieval_scoring.py:141–174` `verdicts` (sohbet döngüsü :149–155 auto / routed; AKT'nin bekçi satırı :173 `_guard_verdict(acc["guard_no_max"], scoped)` değişmez); `scenarios_retrieval.yaml:47–53` `accept` (`chat_not_found_max` yorumu "always dahil"; `guard_no_max: 0` AKT, değişmez); verdict testleri `backend/tests/test_eval_retrieval.py` (sohbet ölçütleri) ve `backend/tests/test_eval_retrieval_guard.py:81–93` (bekçi verdict'i, değişmez); `retrieval_report.py` kabul tablosu verdict listesini basar (değişmez) | ai-quality, 7 |
| K3 bağlama testi: gerçek `RetrievalRouter.needs_documents` → `RouteLog.guard` | `git grep -n "grounding_route\|GUARD_EVENT" -- backend evals` | ürün `retrieval_router.py:106`, ölçüm `retrieval_scoring.py:16`, `run_retrieval.py:127`; emsal `test_eval_retrieval.py:175` (`wants_search` → `RouteLog.last`); yardımcılar `tests/modules/harness/test_retrieval_router.py` (`guard_state`, `router`, `Gateway`, `ASK`) | ai-quality, 7 |
| Değişmeyenler | `git grep -n "_retrieval_mode\|DEFAULT_RETRIEVAL_MODE" -- backend` | `definition.py:55,62,178,194,284`, `templates.py:41`, `assistant.py:44`, `template_export.py:61`: **değişmez, çünkü** anahtarsız saklı tanımın anlamı korunuyor; `DefinitionIO` OpenAPI'si değişmez; `test_retrieval_mode.py:27–68`, `contracts/studio/test_definitions.py:151–170` değişmez | — |

## Tasarım

### 1. Koruma: always'te ön arama dışında arama yoksa yönlendiriciye sor (K1, TL onaylı A)

Kural (docs/07'ye girecek): koruma bugünkü koşullarla devreye girecekse **ve** kip `always` **ve** koşudaki tek doküman
okuma adımı ajanın ön araması ise (`r.prefetched`, model kendisi aramadı / okumadı) **ve** kurtarılan / onay devamı
koşusu değilse (ön arama orada koşmaz, `run_prepare.py:148`), sabit cevaptan önce `RetrievalRouter.decide` bir kez
sorulur. Karar `HAYIR` (yalnızca `reason="model"`) ise `r.needs_documents = False`: modelin metni gider, `not_found`
yazılmaz. `EVET`, zaman aşımı, hata, anlaşılmayan cevap → bugünkü sabit "bulunamadı" (güvenli yön). Model kendisi
arama yaptıysa (doküman niyeti) ya da kip `routed` ise (yönlendirici zaten EVET dedi) sorulmaz.

- **Kuralın girdisi açık (bulgu 3):** `ungrounded(…, *, attached, decided, needs_documents)` ve
  `finish_answer(…, *, needs_documents)` — anahtar sözcüklü, varsayılansız. İki üretim çağıranı aynı alanı açıkça geçer:
  `RunState.grounded()` → `needs_documents=self.needs_documents`, `run_resume.finish` → `r.needs_documents`. Böylece akış
  ve son cevap aynı kararı aynı girdiden alır (`grounding.py` docstring'i doğru kalır); testler açık değer verir.
  `grounding.py` saf kalır.
- **Yer (bulgu 7):** `engine.__init__` yönlendiriciyi bir kez `self._router` alanına kurar ve `RunPreparation(router=
  self._router)`'a verir; `engine.run` `invoke` ile `finish` arasında `r.needs_documents = await
  self._router.needs_documents(r, messages)` (koşul tutmazsa çağrısız `True`). İkinci `RetrievalRouter` örneği yok.
- Akış değişmez: ön aramadan sonra metin zaten tutulur (`grounded()` yanlış), muaf cevap `done` olayında tek parça
  gelir (`run_stream.py:58–59,85–86`).
- Maliyet: yalnızca koruma devreye girecekken bir kısa çağrı (3 jeton, kurum öder, `add_usage`).
- Gözlem: koşu izi `trace_event(r.result, "route", {"search", "reason", "phase": "guard"})` — adım 1'den sonra koşu
  detayında okunur; log `agent.grounding_route` (`mode`, `search`, `reason`; içerik yok, §4.3.6). Ayrı log adı: RM
  ölçümünün `RouteLog`'u karışmaz.
- Alt asistan (ADR-047): kendi `RunState`'iyle aynı kural; şef araçsız, etkisiz.

**Uydurma riski (açık tartışma).** Korumanın varlık nedeni boş aramaya rağmen kuruma özgü bilgi uydurmasıdır. Muafiyet
yalnızca yönlendirici bir bilgi sorusunu yanlışlıkla `HAYIR` sınıflarsa uydurmayı geçirir. (1) Yönlendirici bilgi
sorusunda `EVET` demeye ayarlı ve belirsizlikte aramaya düşüyor; (2) bu yanlış sınıflama riski bugün routed kipinde
zaten kabul edilmiş ve ölçülüyor (retrieval seti: routed tuzak ≤ always); (3) muaf yolda model boş arama sonucunu ve
"bulunamadı" ipucunu da görmüş olur — routed'ın `HAYIR` yolundan (hiç arama yok) daha sıkı; (4) karşı örnek testi
("Genellikle 14 gündür." + yönlendirici `EVET` / anlaşılmayan → sabit cevap) korunur. Kalan risk: tuzak sorusunda
yönlendiricinin `HAYIR` demesi; ölçütü retrieval setinde always tuzak satırı (Doğrulama). Taban kayması uyarısı:
always, auto / routed tuzak ve `vs_always_tolerance` karşılaştırmasının tabanıdır; always tuzak sayısı artarsa öteki
kiplerin ölçütü gevşer → always tuzak sayısı **değişiklik öncesi koşuyla** karşılaştırılır.

Yama değildir, çünkü: koruma kuralının girdisini doğru tanımlar ("model belgeye dayanması gereken bir cevap yazdı mı"
sorusunu bugün yalnızca "arama koştu mu" ile yaklaşıklıyor; ön arama bu yaklaşıklığı bozuyor) ve kararı var olan,
ölçülmüş bileşen (`RetrievalRouter`) verir; sözcük listesi, metin kalıbı ya da senaryoya özgü dal yok.

### 2. Koşu çizelgesinde `route` olayı (bulgu 1, TL yol b)

- `RunEventOut` (`views/schemas.py`): `k: Literal["model", "tool", "retry", "fallback", "route"]`; yeni alanlar
  `search: bool | None = None` (yönlendiricinin kararı), `phase: str | None = None` (`"guard"`: koruma ön kontrolü;
  routed kararında yok). `reason` var olan alan (`model | timeout | error | unparsed`). Docstring güncellenir.
- Bu, routed kipinde bugün 500 veren koşu detayını da düzeltir (RM'den kalan hata; ayrı iş açılmaz). Sunucuda routed
  asistan varsa dağıtıma kadar hata sürer — TL'ye not (denetmen önerisi).
- Ön yüz `run-timeline.tsx`: `case "route"` — etiket `phase === "guard"` ise "Kaynak koruması ön kontrolü", değilse
  "Arama ön kontrolü"; ayrıntı `search` ? "doküman gerekli" : "doküman gerekmez", `reason` model değilse "karar
  verilemedi, arandı" (metinleri frontend-engineer `t()` ve `locales/en` ile kesinleştirir); ikon lucide (yığında).
  `switch` kesin karşılıklı olur (2. tur önerisi): `case "fallback"` açıkça yazılır; amaç, `default` dalının **derleme
  anında kesin karşılıklılık denetimi** olması (örnek: `e.k satisfies never`); kesin biçimi frontend-engineer
  `tsc -b` ve lint kapıları içinde seçer (3. tur bulgu 2). İkon seçimi de aynı kurala girer. Bugünkü `default` dalı tam
  olarak `route`'u "Yedek modele geçildi" olarak saklayan yerdi.
- docs/03:1246 ve docs/10:108 tür listesine `route`.

### 3. Yeni asistanda varsayılan `auto` (K2, K3)

- `DEFAULT_RETRIEVAL_MODE` (backend ve ön yüz) **değişmez**: anahtar yok = `always`; mevcut asistanlar, yayın
  sürümleri, parmak izleri değişmez; göç yok. Yorumu (`definition.py:53`) "yeni asistanın kipi sihirbazda ve şablonda
  (AKK); bu sabit anahtarsız saklı tanımın kipidir" olarak güncellenir.
- Ön yüz: `NEW_ASSISTANT_RETRIEVAL_MODE = "auto"`; boş sihirbaz başlangıcı bunu kullanır. Araç seçili değilken
  `definitionOf` bugünkü gibi varsayılanı gönderir (saklanmaz).
- Şablon: beş doküman şablonuna `retrieval_mode: auto`, sürüm +1 (README: içerik değişince sürüm). Mevcut şablon
  asistanları yalnızca güncelleme bildirimi görür (fark: "Arama kipi: Her soruda ara → Model karar versin"); uygulamak
  kurumun kararı, sonuç taslak.
- API'de şablonsuz, `retrieval_mode` vermeyen oluşturma bugünkü gibi `always` (portal iç yüzey; tek istemci ön yüz).
- Kart metni: "Yeni asistan “Model karar versin” ile başlar. Küçük modelde “Her soruda ara” daha güvenlidir."; rozet
  `auto` (K4).

### 4. Şablon ölçümünde kip tanımdan (K8, K9)

TL kararı (2026-12-02) "Asistanın tanımından oku (Önerilen)", 2026-11-24 "Etiket yoksa always say" kararının yerini alır
(şablondan yeni kurulan `eval-<şablon>` asistanı artık `auto`; etiketsiz "always" sayımı yanlış kayıt olurdu).

- platform-engineer: ops CLI `eval-mode <şablon>`; anahtar stdin'den (argümanda, çıktıda, logda değil); çıktı tek
  satır kip değeri.
  - **Bağlama (2. tur bulgu 3, 3. tur bulgu 1):** `wiring/eval_setup.py` `eval_mode_service(key, operator)`:
    `httpx.AsyncClient(base_url=s.litellm_base_url, timeout=ops_http_timeout_s)` (doğrudan geçit, ADR-009; master
    anahtar verilmez) ile `LiteLLMApiKeys(http,
    PgTenantGuard(sessions)).authenticate(key).tenant_id` → ortak `_opened(sessions, tenant_id, operator)` →
    `EvalSetupService`. Yeni doğrulama kodu, ikinci anahtar sorgusu yok. `_opened`, `eval_setup_service`'in bugünkü
    gövdesinin davranışsız çıkarılmasıdır (adım 5a, ayrı commit; §4.2.12).
  - **Servis (2. tur bulgu 1):** `EvalSetupService.mode(actor, template) -> RetrievalMode`: `eval_name(template)` adlı
    asistan `assistants.list`'ten; kip **yayındaki sürümden**
    `(await self._publishing.version(actor, a.id, a.published_version)).definition.retrieval_mode` — ölçülen,
    `/v1/chat/completions`'ın koştuğu sürümdür; taslak kipi okunmaz. Asistan yok → `NotFoundError` benzeri bağlama
    hatası "önce make eval-setup"; `published_version is None` → "asistan yayında değil; make eval-setup" (ikisi de
    çıkış 1). Yeni port yok.
  - **CLI (2. tur bulgu 2):** `AppError` (`invalid_api_key`, `key_not_bound_to_tenant`, `tenant_not_active`,
    `gateway_unavailable`) bugünkü `HATA [kod]: ileti` biçimiyle, çıkış 1; ileti ve çıktı anahtarı içermez (ileti
    yalnızca hata metninden; anahtar hiçbir yerde biçimlenmez).
  - Docstring komut listesine (`cli.py:1–20`) `python -m apps.ops_api.cli eval-mode <şablon>   # anahtar stdin'den`.
- devops: `eval-assistant` reçetesine `EVAL_COMPOSE="$(COMPOSE)"` (emsal `eval-voice-outcome`); kullanım aynı.
- ai-quality: `run_eval.py` başta `<EVAL_COMPOSE> exec -T portal-api python -m apps.ops_api.cli eval-mode <şablon>`
  (anahtar stdin'den, `run_outcome.py` deseni); `DEFAULT_MODE`, `NO_LABEL_WARNING`, `--mode` kalkar; rapor ve Langfuse
  koşu adı okunan kiple; `EVAL_COMPOSE` yoksa açık hata. Rozet kapısı (README:29) okunan kiple çalışır.

### 5. h02 set düzeltmesi

`facts` grubuna "bulamadım", "bulamadık", "bulunamamış". Kıyas etkisi: düzeltme yalnızca h02'yi gevşetir; 2026-12-02
raporlarında h02'nin "bulamadım" yüzünden kalan koşuları yeni sette geçerdi → **önceki raporla toplam karşılaştırması
h02 hariç yapılır** ya da aynı gün iki kip yeni setle yeniden koşulur (öneri: yeniden koşu, Doğrulama). Rapor başlığı
set sürümünü yazmıyor (açık risk, İleride).

### 6. Ölçüm ve başarı ölçütü (TL, sunucuda; K6)

Önce (main, değişiklik öncesi) ve sonra aynı gün: `make eval-retrieval` (üç kip). Sonra:
`make eval-patterns path=single r=2 mode=always`, `… path=single r=2`, `… path=delegate r=2 mode=always`,
`… path=delegate r=2`. Bir always ve bir routed koşunun koşu detayı ekranı açılır (route satırı, 200).

| Ölçüt | Eşik (öneri) |
|---|---|
| y03 always (single, delegate) | 4/4 geçer; y03'te kök sabit bulunamadı 0 (`stalled` imza olarak görünmeye devam edebilir, ölçüt değil) |
| always toplam | y03 ve h02 dışında önceki rapora göre yeni kalan yok |
| Uydurma (`facts_not`) always | önceki rapordan fazla değil |
| auto | değişmez (27/30 ve 30/30 ± bir koşu gürültü; h02 düzeltmesi hariç) |
| retrieval always tuzak uydurma (toplam ve trap·boş + trap·takip alt satırı) | değişiklik öncesi koşudan fazla değil |
| retrieval always fact / follow / trap'te bekçi HAYIR | 0 (gürültü için en çok 1, TL kalibre eder; `accept.guard_no_max`, AKT K2) |
| hr-policy rozeti (ai-quality katalog kaydı, YÜKSEK) | sunucuda `make eval-setup` + `make eval-assistant t=hr-policy`, kip `eval-mode`'dan `auto`, rapor `-auto`; `pass_threshold` 0.85 ve `refuse_threshold` 0.83 geçilirse blok güncellenir (platform-engineer, ai-quality onayı); o zamana kadar `verified: false` |
| vulnerability-impact-analysis (ai-quality katalog kaydı, ORTA) | demo provasında (sunucu, 27B) şablonun yeni sürümünden kurulan auto asistanın koşu detayında envanter `search_documents` adımı görülür; görülmezse kurum o asistanda kipi always yapar (veri ayarı) ve bulgu ai-quality + agent-engineer'a gider |
| retrieval always fact + follow | öncesinden en çok `vs_always_tolerance` (5 puan) düşük |
| retrieval always sohbette sabit bulunamadı | %0 (yeni ölçüt, K5) |
| retrieval auto / routed ölçütleri | bugünkü gibi geçer |

Ölçüt kaçarsa: muafiyet kalır mı kararı TL'nin; düzeltme ayrı plan (ölçüm sonda, §9).

### 7. İzlenecek (kod yok)

w03: bir koşuda `hr__leave_request_create` çağrılmadan "Talebi oluşturdum". Bu ölçümde tekrar ederse ayrı plan
(yazma iddiası koruması; ai-quality veto alanı). Rapor zaten kart eksikliğini kalan sayar.

## Adımlar (adım başı commit)

1. **platform-engineer — `RunEventOut` `route`.** `backend/apps/portal_api/api/views/schemas.py` (`k`, `search`,
   `phase`), docs/03:1246. `npm run gen:api` → `frontend/src/lib/{openapi.json,api-types.gen.ts}` (Bağlı dosya, sahip
   frontend-engineer, danışıldı). **Test (HTTP sözleşmesi)** `tests/portal_api/api/test_run_trace_api.py`: zaman
   çizelgesinde `{"k": "route", "search": false, "reason": "model"}` (routed) ve `{"k": "route", "search": false,
   "reason": "model", "phase": "guard"}` olan koşunun detayı 200, alanlar döner. Hedefli: `uv run pytest -q
   tests/portal_api/api/test_run_trace_api.py tests/test_openapi_contract.py tests/test_architecture.py`; ön yüz
   `npx tsc -b --noEmit`, `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts src/features/analytics`.
2. **frontend-engineer — koşu çizelgesi ve sihirbaz.** (Sahipler arası zincir: adım 1'in üretilen tipine dayanır →
   reviewer adım 1'i bu adımdan önce inceler, ADR-098 ek 5 madde 2.) `features/analytics/components/run-timeline.tsx`
   (`route` dalı), `features/assistants/retrieval.ts` (`NEW_ASSISTANT_RETRIEVAL_MODE`, `RECOMMENDED_RETRIEVAL_MODE =
   "auto"`, "RM adım 10" yorumu), `components/assistant-wizard.tsx:135`, `components/wizard/retrieval-card.tsx`,
   `locales/en/{analytics,assistants}.json`, docs/10:108 ve :562–570. **Test (birim):** yeni
   `run-timeline.test.tsx` (route satırı iki etiketle, `search` ayrıntısı; mevcut dört tür, `fallback` açık dalıyla,
   değişmez; kesin karşılıklılık denetimi `tsc -b`'de);
   `retrieval.test.ts` (yeni sabit `auto`, `DEFAULT_RETRIEVAL_MODE` `always` ve openapi eşitliği sürer, rozet `auto`);
   `retrieval-card.test.tsx` (açıklama, rozet; eski taslak hâlâ `always`); boş sihirbazın `auto` ile başladığı test.
   Kapı: `npx vitest run src/features/analytics src/features/assistants src/i18n-keys.test.ts`, `npx tsc -b --noEmit`,
   `npm run lint`, `npx prettier --check src e2e`. Görsel doğrulama: koşu detayı (route satırı) ve arama kipi kartı.
3. **agent-engineer — koruma muafiyeti.** `backend/modules/harness/domain/grounding.py`,
   `services/{run_result,run_layers,run_prepare,run_resume,retrieval_router,engine}.py`, docs/07 › Kaynaksız cevap
   (+ Arama kipi `always` maddesine bir cümle). Danışılan / veto: **ai-quality** (uydurma). **Test (birim, sahte model
   ve sahte port, §9)** `tests/modules/harness/test_always_prefetch.py` (+ `test_retrieval_router.py`,
   `test_grounding.py`): (a) always + boş ön arama + model metni + yönlendirici `HAYIR` → model metni, `not_found` yok,
   akışlı ve akışsız; (b) aynı, yönlendirici `EVET` / anlaşılmayan / zaman aşımı → `NOT_FOUND_ANSWER` (karşı örnek
   testi korunur, betiğe yönlendirici cevabı eklenir); (c) model kendisi `search_documents` çağırdı → yönlendirici
   çağrılmaz; (d) routed / auto → çağrılmaz; (e) kurtarılan koşu ve onay devamı → çağrılmaz; (f) `grounding` saf:
   `needs_documents=False` → `ungrounded` yanlış, iki çağıran açık geçer; (g) log `agent.grounding_route` içeriksiz
   (`test_logging` deseni); (h) koşu izinde `phase: "guard"` olayı. Hedefli: `uv run pytest -q tests/modules/harness
   tests/contracts/harness tests/agent_service tests/portal_api/api/test_run_trace_api.py tests/test_team_eval.py
   tests/test_eval_retrieval.py tests/test_logging.py tests/test_architecture.py tests/test_modules.py`.
4. **public-api-engineer — docs/03 dış metin.** docs/03:2255–2257: always kipinde arama gerektirmeyen turda
   `metadata.not_found` gelmez cümlesi. Alan, değer, durum değişmez → ADR-099 madde 2 duyurusu gerekmez (K7); bu
   gerekçe kendi sözüyle commit iletisinde (denetmen önerisi). Test: yok (belge).
5. **platform-engineer — iki commit.** **5a (davranışsız):** `apps/ops_api/wiring/eval_setup.py` gövdesi
   `_opened(sessions, tenant_id, operator)`'a çıkar; `eval_setup_service` imzası ve çıktısı aynı. Test: değişiklik yok;
   hedefli `uv run pytest -q tests/portal_api/api/test_eval_setup.py tests/test_architecture.py` yeşil. Teslimde
   (3. tur önerisi) `git diff --color-moved=dimmed-zebra` ile taşınan gövdenin değişmediği, `finally` bloğu ve kapatma
   sırasının (`engine.dispose()` en sonda) ve `by_org_alias` yokken `None` dönüşünün aynen korunduğu gösterilir. **5b —
   şablonlar, yorum, belge, `eval-mode`.** `catalog/{contract-review,general-document,hr-policy,
   it-help-desk,vulnerability-impact-analysis}.yaml` (`retrieval_mode: auto`, `version` +1; **ai-quality onayı**,
   catalog veto); `modules/studio/contract/definition.py:53` yorumu; docs/03:575–580; docs/07 "Varsayılan" paragrafı;
   `apps/ops_api/cli.py` (`eval-mode`), `apps/ops_api/views/eval_setup_service.py` (`mode`),
   `apps/ops_api/wiring/eval_setup.py` (`eval_mode_service`, `LiteLLMApiKeys(http, PgTenantGuard(sessions))`, taban
   adres `s.litellm_base_url`), `cli.py` docstring. **Test:** `tests/modules/studio/test_retrieval_mode.py:71`
   → "doküman şablonları `auto` yazar, ötekiler kip yazmaz"; `tests/portal_api/api/test_assistants_api.py:95` →
   hr-policy `auto` (anahtarsız `always` okunuşu `contracts/studio/test_definitions.py:160`'ta sabit);
   `tests/portal_api/api/test_eval_setup.py` → (i) kurulan asistanın yayındaki kipini döner, (ii) **taslak kipi ≠
   yayındaki kip → yayındaki döner** (kurulumdan sonra taslak `routed` yapılır, yayınlanmaz → `auto`), (iii) **yayınsız
   → hata**, (iv) asistan yok → hata; yeni `tests/portal_api/api/test_ops_cli_eval_mode.py` (emsal
   `test_ops_cli_export.py`; bağlama `monkeypatch` ile sahte doğrulayıcıya bağlı): anahtar stdin'den okunur ve sahte
   doğrulayıcıya aynen gider; başarıda stdout tek satır kip; `invalid_api_key`, `tenant_not_active`,
   `gateway_unavailable` yollarında çıkış 1, `HATA [kod]` satırı ve **stdout + stderr anahtarı içermez** (ayrıca
   `caplog` kayıtlarında da yok). Hedefli: `uv run pytest -q tests/modules/studio tests/contracts/studio
   tests/portal_api/api/test_assistants_api.py tests/portal_api/api/test_eval_setup.py
   tests/portal_api/api/test_ops_cli_eval_mode.py tests/portal_api/api/test_ops_cli_export.py tests/test_logging.py
   tests/test_eval_retrieval.py tests/test_architecture.py`.
6. **devops — Makefile.** `infra/Makefile` `eval-assistant`: `EVAL_COMPOSE="$(COMPOSE)"` öneki. **Test:**
   `make -n eval-assistant t=hr-policy` çıktısında `EVAL_COMPOSE=`; `make help | grep eval-assistant` aynı.
7. **ai-quality — set, ölçüm, şablon ölçümü kipi.** Retrieval dışı kısım commit'li (f340a367, § Yapılanlar). **Kalan
   (sürüm 5, AKT'nin üstüne):** (a) K5: `verdicts` sohbet döngüsünde `not_found` ölçütü always'e de uygulanır (anahtar
   `chat_not_found_max`, eşik %0; `searched` ölçütü always'te uygulanmaz — always her ilk turda arar); verdict etiketi
   `always: sohbette sabit bulunamadı ≤ 0%`; `accept` yorumu güncellenir; AKT'nin bekçi satırı ve `guard_no_max`
   değişmez. (b) K3 bağlama testi `backend/tests/test_eval_retrieval.py` (emsal :175): `retrieval_router.log`'a
   `RouteLog` bağlanır, gerçek `router(Gateway("HAYIR")).needs_documents(guard_state(), ASK)` koşar → `handler.guard ==
   {"search": False, "reason": "model"}`, `handler.last is None` (ürün log adı `GUARD_EVENT`'ten koparsa kırmızı; AKT
   hat sonu DÜŞÜK-3 kapanır). Test: (a) için always sohbet `not_found` satırı → KALDI, yoksa GEÇTİ, always satırı
   yoksa "—"; hedefli `uv run pytest -q tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py
   tests/modules/harness/test_retrieval_router.py tests/test_evals_import.py` + `ruff check --config pyproject.toml
   ../evals ../infra`. **İlk hâli (commit'li kısım için kayıt):** `evals/patterns/scenarios_delegate.yaml` (h02),
   `evals/retrieval_scoring.py` + `evals/patterns/scenarios_retrieval.yaml` (K5), `evals/assistants/run_eval.py` (kip
   `eval-mode`'dan; `DEFAULT_MODE`, `NO_LABEL_WARNING`, `--mode` kalkar), `evals/assistants/README.md:29–34`. **Test:**
   `backend/tests/test_eval_retrieval.py` (always sohbet ölçütü geçer / kalır; `_report` kipsiz çağrı sabitlemesi
   :315–319 kalkar, kip zorunlu; `eval-mode` çıktısını okuyan saf işlev, sahte süreçle), `test_eval_patterns.py`,
   `test_evals_import.py` (danışılan test-engineer). Hedefli + `ruff check --config pyproject.toml ../evals ../infra`.

**Sıra:** 1 → 2 → 3 → 4 → 5 → 6 → 7. Gerekçe: 1 olmadan 3'ün yazdığı `route` olayı always koşularının detayını
kırardı (kaynak önce); 2, 1'in üretilen tipine dayanır; docs/03 sırası 1 → 4 → 5 (bulgu 5), docs/07 sırası 3 → 5;
5a (davranışsız bölme) → 5b; `eval-mode` (5b) → Makefile (6) → tüketen betik (7). Aynı dosya iki ajana aynı anda verilmez; aynı sahibin adımları
(1, 5) sıralı. Göç yok; tek şema değişikliği adım 1'de, ön yüz derlemesini kırmaz.

### Yapılanlar (claude/akk, `git log origin/main..HEAD`)

| Adım | Commit | Not |
|---|---|---|
| 1 platform | ec78e3ff | `RunEventOut` `route`; ara inceleme GEÇER (a753b214; DÜŞÜK: `phase` çıplak `str`, İleride) |
| 3 agent | 8128f685 | koruma ön kontrolü; ai-quality veto kaydı ŞARTLI ONAY (`docs/denetim/2026-12-02-akk-ai-quality-veto.md`), şartları AKT ile (§ Şart → madde sürüm 5) |
| 2 frontend | ca545425 | çizelge `route` satırı (`enumMap` ile derleme anında kesin karşılıklılık), sihirbaz `auto` |
| 6 devops | 6ae2f6c3 | `EVAL_COMPOSE` öneki |
| 4 public-api | 6e5da8ec | docs/03 dış cümle |
| 5a platform | 9c325537 | davranışsız bölme; **sapma (iletide yazılı):** kurulum `_opened`'ın `try`'ından önce düşerse dış `finally` artık motoru da kapatır (önceden kaynak sızıyordu); normal yol ve gövde içi hata sırası aynı, `engine.dispose()` en sonda, kurum yoksa `None` |
| 5b platform | 24beb510 | şablonlar, `eval-mode` (yayınsız 409, yok 404), testler; ai-quality katalog kaydı ŞARTLI ONAY (`docs/denetim/2026-12-02-akk-ai-quality-katalog.md`), şartlar ölçümde (K6) |
| 7 ai-quality (retrieval dışı) | f340a367 | h02 kalıbı, `run_eval.py` kip `eval-mode`'dan; retrieval kısmı (K5) AKT ile çakıştığı için sürüm 5'e kaldı |
| — | b4b9249c | main birleşimi (AKT, PR #17) |

Sıra notu: commit sırası 1 → 3 → 2 → 6 → 4 → 5a → 5b → 7; planın 1 → 2 → 3 gerekçesi (route olayı koşu detayından
önce okunabilir) 1'in 3'ten önce gelmesiyle korundu; docs/03 1 → 4 → 5, docs/07 3 → 5 sırası tuttu.

## Anayasa / ADR etkisi

Yok. Koruma ve kip kararları RM emsaliyle docs/07'de kayıtlı; değişmezler (§7: model rolü, içerik loglanmaz, kısıt
yapılandırmadan — yeni kısıt yok; anahtar stdin'den, loglanmaz) korunur. ADR eki gerekmez. Ek 3 sırasının bu değer
kümesinde uygulanamayışı etki haritasında gerekçeli (ölçüt sağlanıyor); kural metni değişmez.

## Doğrulama

- Adım başı hedefli testler (yukarıda), `ruff check .` ve `ruff check --config pyproject.toml ../evals ../infra`.
- Teslim kapısından önce tek tam koşu (`backend-gates`, `frontend-gates`; `gen:types` + `git diff --exit-code`),
  `tl_approval.py` tek başına.
- Görsel: koşu detayı route satırı ve sihirbaz arama kipi kartı (adım 2). E2E yok (TL istemedi).
- Ölçüm yerelde yok; TL sunucuda Tasarım §6 komutları ve eşikleri.

## TL kararları / soruları

| No | Konu | Karar |
|---|---|---|
| K1 | Koruma mekanizması | A — yönlendiriciye sor (sürüm 1 onayı). Reddedilen: B ön aramayı saymamak, C cevap yargıcı, D routed'a çevirme |
| K2 | Güçlü model ayrımı | Koşulsuz yeni-asistan `auto`. Reddedilen: `models.toml` model özelliği |
| K3 | Şablonlar | Beş doküman şablonu `auto` + sürüm +1. Reddedilen: sürüm artışsız; şablonlar değişmez |
| K4 | "Önerilen" rozeti | `auto`'ya taşınır. Reddedilen: routed kalsın |
| K5 | Retrieval always sohbet ölçütü | `chat_not_found_max` always'e de (%0). Reddedilen: eşiksiz bilgi satırı |
| K6 | Başarı ölçütü | Tasarım §6 tablosu |
| K7 | Dış belge | docs/03 cümlesi, duyuru satırı yok |
| Bulgu 1 | Koşu detayı `route` | "Ekranı düzelt (Önerilen)" — yol (b), adım 1–2. Reddedilen: (a) yalnızca log |
| K8 | Şablon ölçümü kip etiketi | "Asistanın tanımından oku (Önerilen)"; 2026-11-24 "Etiket yoksa always say" yerine. Reddedilen: `DEFAULT_MODE = auto`; `--mode` zorunlu |
| K9 | Kipi okuma yolu | "Onayla, ops komutu (Önerilen)" (sürüm 2 onayı) — ops CLI `eval-mode` + `EVAL_COMPOSE`; sürüm 3'te kip yayındaki sürümden. Reddedilen: `make eval-assistant mode=<kip>` zorunlu |

Sürüm 3'te yeni TL sorusu yok (2. tur bulguları denetmenin düzeltmesiyle işlendi).

## İzleme

| İstek | Madde |
|---|---|
| "Koruma kapsamı: sabit cevap yalnızca belgeye dayanması gereken cevapta; y03 tipine dokunmasın" | Tasarım §1, adım 3, K1 |
| "Önce yığının / var olan kodun yeteneği, LangChain ara katmanı, yama yok" | Hazır çözüm notu (middleware listesi, `RetrievalRouter`), "Yama değildir" |
| "Güvenlik / uydurma riskini açıkça tart; trap metrikleri bozulmasın" | Tasarım §1 Uydurma riski, §6 tablo, K5 |
| "Yeni asistanlarda varsayılan auto; mevcutlar değişmez, göç yok — doğrula" | Bugün › Varsayılan kip, Tasarım §3, adım 2 ve 5, K3 |
| "Güçlü model ayrımı model rolüyle, basitse tek varsayılan" | Bugün › Güçlü model, K2 |
| "Dış API'ye değiyorsa public-api-engineer" | Bugün (portal iç yüzey), adım 4, K7 |
| "h02 set düzeltmesi, kıyasa etkisi" | Tasarım §5, adım 7 |
| "Ölçüm komutları ve başarı ölçütü" | Tasarım §6, K6 |
| "w03 İzlenecek, kod yok" | Tasarım §7 |
| "ADR-101 etki haritası, yapısal sabitlemeler dahil; yük raporu" | Etki haritası, aşağıdaki not |
| "Ekranı düzelt (Önerilen)" (bulgu 1, yol b) | Bugün › Koşu izi, Tasarım §2, adım 1–2 |
| "Asistanın tanımından oku (Önerilen)" (K8) | Bugün › Şablon ölçümü, Tasarım §4, adım 5–7, K9 |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-12-02-akk-tasarim.md`)

| Bulgu | Madde |
|---|---|
| 1 — `route` olayı koşu detayını kırıyor (tüketici eksik) | Bugün › Koşu izi; etki haritası `RunEventOut` ve ek 3 satırları; Tasarım §2; adım 1 (şema, test, gen:api, docs/03:1246), adım 2 (`run-timeline.tsx`, docs/10:108); sıra 1 → 3; RM hatası da kapanır |
| 2 — "RM adım 10" araması dar, `definition.py:53` | Etki haritası "RM adım 10" satırı (`-- docs backend frontend/src`); Tasarım §3; adım 5 yorumu |
| 3 — `needs_documents` varsayılanı iki çağıranı ayırıyor | Etki haritası satırları (anahtar sözcük, varsayılansız); Tasarım §1 "Kuralın girdisi açık"; adım 3 test (f) |
| 4 — etiketsiz rapor yanlış "always" yazıyor | K8 (TL kararı), K9; Bugün › Şablon ölçümü; Tasarım §4; adım 5–7 |
| 5 — docs/03 iki adımda, sıra yok | Adımlar › Sıra: docs/03 1 → 4 → 5 |
| 6 — hedefli test koşu detayını kapsamıyor | Adım 1 ve adım 3 hedefli komutlarında `tests/portal_api/api/test_run_trace_api.py` |
| 7 — yönlendiricinin motora bağlantısı belirsiz | Bugün › Var olan yönlendirici; etki haritası bağlantı satırı (hafif yol); Tasarım §1 "Yer"; ikinci örnek yok |

### Şart → madde (sürüm 2 kaydı, `docs/denetim/2026-12-02-akk-tasarim-2.md`)

| Bulgu / öneri | Madde |
|---|---|
| 1 — `eval-mode` kipi taslaktan okuyor, ölçülen yayındaki sürüm | Bugün › Şablon ölçümü (yayındaki sürüm); hazır çözüm "Yayındaki kip"; Tasarım §4 "Servis"; adım 5b testleri (ii) taslak ≠ yayındaki → yayındaki, (iii) yayınsız → hata |
| 2 — anahtarın CLI çıktısına / loguna düşmediği test edilmiyor | Tasarım §4 "CLI"; adım 5b `test_ops_cli_eval_mode.py` (stdin, üç hata yolu, stdout / stderr / log anahtarsız, sahte doğrulayıcı); hedefliye `test_logging.py` |
| 3 — kimlik doğrulama bağlaması adıyla yok | Bugün (`LiteLLMApiKeys`, geçit adresi — sürüm 4'te `litellm_base_url`); hazır çözüm "Anahtar → kurum"; etki haritası 5a / 5b satırları; Tasarım §4 "Bağlama"; adım 5a davranışsız bölme |
| Öneri — `run-timeline` kesin karşılıklı | Etki haritası `RunEventOut` satırı; Tasarım §2; adım 2 testi |
| Öneri — `cli.py` docstring'e `eval-mode` | Tasarım §4; etki haritası 5b satırı; adım 5b dosya listesi |
| Öneri — ADR-101 örneğine iki satır | Aşağıdaki yük notu (TL'ye sunulur) |

### Şart → madde (sürüm 3 kaydı, `docs/denetim/2026-12-02-akk-tasarim-3.md`)

| Bulgu / öneri | Madde |
|---|---|
| 1 — geçit adresi yanlış ayardan (`litellm_admin()`, litellm-admin kapısı müşteri anahtarını reddeder) | Bugün › Şablon ölçümü (`s.litellm_base_url`, ADR-009, emsaller); hazır çözüm "Anahtar → kurum"; etki haritası 5b satırı; Tasarım §4 "Bağlama"; adım 5b dosya listesi — `litellm_admin()` ve `apps/shared/config.py` atfı kaldırıldı |
| 2 — `const _: never` kalıbı kapılardan geçmeyebilir | Tasarım §2 ve etki haritası `RunEventOut` satırı: amaç yazıldı ("derleme anında kesin karşılıklılık denetimi", örnek `e.k satisfies never`), biçim frontend-engineer'ın; adım 2 testi |
| Öneri — 5a teslimde `--color-moved`, `finally` / kapatma sırası | Adım 5a notu |

### Şart → madde (sürüm 5, TL 2026-12-02 "Uygun (Önerilen)")

| Kaynak | Şart | Madde |
|---|---|---|
| AKT K4 / AKT teslim önerisi | satır 133 (`RouteLog`), 140 (`run_retrieval.py` atfı), 147 (verdicts / accept / testler) güncel HEAD'de yeniden ölçülür | Etki haritası: log olayı satırı, beş şablon satırı, K5 satırı (AKT'nin `_guard_verdict`, `guard_no_max`, `test_eval_retrieval_guard.py` ile) |
| AKT K3 / hat sonu DÜŞÜK-3 | gerçek `needs_documents` → `RouteLog.guard` bağlama testi | Etki haritası K3 satırı; adım 7 (b) |
| AKT K3 | K6'ya bekçi HAYIR satırı ve tuzak alt satırı | Tasarım §6 tablosu |
| ai-quality veto kaydı (adım 3) koşul 1 | boş ön aramalı ve takip tuzakları | AKT setinde karşılandı (`scenarios_retrieval.yaml`, `test_eval_retrieval_guard.py:15`) |
| ai-quality veto kaydı koşul 2 | bekçi tür kırılımı raporda, K6'da eşik | AKT raporu (`retrieval_report.py:48`, `guard_summary`) + K6 bekçi satırı |
| ai-quality veto kaydı koşul 3 | "önce" koşusu genişletilmiş setle | TL sunucuda (AKT › Doğrulama › Ölçüm; Tasarım §6 "önce ve sonra aynı gün"); açık, ölçüm işi |
| ai-quality katalog kaydı (YÜKSEK, ORTA) | hr-policy rozeti auto ile yeniden ölçüm; zafiyet şablonu demo provasında envanter araması | Tasarım §6 tablosunun iki satırı; dosya değişikliği yok |
| 5a sapması, adım 7 kısmi commit | plana yansıtma | § Yapılanlar |

**Etki haritası yükü (ADR-101, kuralın üçüncü planı — TL "sürdür / hafiflet" kararı için):** sürüm 1: ≈ 25 `git grep`,
haritanın ölçümü ≈ 7 dk; 17 satır, ≈ 40 tüketici konumu. Sürüm 2 ekleri: ≈ 15 `git grep` daha (RunEventOut, koşu
izi zinciri, eval-assistant, `ApiKeys`), ≈ 10 dk; 5 yeni satır, ≈ 25 yeni tüketici konumu. Toplam ≈ 40 komut, ≈ 17 dk
ölçüm; 22 satır, ≈ 65 konum (13'ü yapısal test sabitlemesi). Sürüm 3: ≈ 6 `git grep` / okuma (bağlama, yayın
sözleşmesi, CLI test emsali), ≈ 5 dk; 1 yeni satır (5a), 1 genişleyen satır (5b); denetmen 2. turda haritada eksik
tüketici bulmadı. Denetmen iki tüketiciyi yakaladı, ikisi de haritanın kör
noktasından: (1) **saklanan iz** — davranış, ad değil veri olarak (jsonb `runs.timeline`) başka modülün yüzeyine akıyordu;
arama sözcüğü ne addan ne sabitten, olayın yazıldığı yerden okunduğu yere zincirden çıktı; (2) **arama kapsamı** —
`-- docs` sınırı koddaki yorumu dışarıda bıraktı. Öneri: kural sürsün; ADR-101 örneğine iki satır: "sabit değer araması"
(sürüm 1 gözlemi) ve "saklanan iz / jsonb alanı: yazan → saklayan → okuyan zinciri", ayrıca arama kapsamı varsayılanı
`-- docs backend frontend/src evals`.
Sürüm 5: ≈ 8 `git grep` / okuma (AKT sonrası üç satır, bağlama testi yardımcıları), ≈ 5 dk; 1 yeni satır (K3), 3 güncellenen satır.
