# PY — Planla-yürüt çekirdeği, aşama A0.1: canlı plan

**Durum: sürüm 2 (2026-12-18), TL kararları işlendi (K1 alternatif, K2 ve K3 öneri), TL onayı bekliyor.** Girdi: TL onaylı ürün planı (2026-12-18; "Sunum, grafik ve
kişisel alan — ürün planı") ve kararları K4, K5, K10, K12, K13. Sonraki aşamalar (A0.2–A0.4) ayrı plandır.

## Sayfa 1 — TL için

- **TL isteği (ürün planı, A0.1):** "plan nesnesi, portalda plan görünümü (onaysız, durdurulabilir), netleştirme,
  asistan plan modu, talimatta iş akışı ve zorunlu adım, genel sohbette ön ayıklama ve plana yükseltme, alt görevle
  sıralı yürütme, bütçe."
- **Amaç:** Çok adımlı bir iş istendiğinde asistan önce planı çıkarır ve gösterir. Ardından adımları sırayla, her
  birini temiz bağlamda yürütür ve plan kartını canlı günceller. Basit soruda plan yapılmaz. Kullanıcı onay vermez,
  isterse durdurur. Yazma araçlarının onayı bugünkü gibi kalır. Yalnızca asistan sahibi "Planı önce bana sor"u
  açtıysa ilk plan onaya düşer (K1).
- **Kabul:**
  1. Asistan ayarında plan modu üç seçenekli: Kapalı / Gerektiğinde / Her zaman. Yeni asistanda varsayılan
     Gerektiğinde. Ses kanalında plan yok. "Planı önce bana sor" isteğe bağlı kalır, varsayılanı kapalı.
     Gerektiğinde ve Her zaman modlarında geçerlidir: plan çıkınca, ilk adımdan önce bugünkü plan onay kartı
     açılır. Kapalı modda seçilemez. Genel sohbette ve yeni asistanda plan onayı yok.
  2. Gerektiğinde modunda plan kararını modelin ilk çağrısı verir, ayrı sınıflandırıcı yok. Plansız başlayan iş,
     paneldeki çağrı sayısında bitmezse plana geçer.
  3. Plan kartında adım, durum, zorunluluk, sonuç ve varsayımlar görünür. Durdur koşuyu keser. Bir adım yazma
     onayına düşerse onaydan sonra kalan adımlar sürer, biten adımlar yeniden koşmaz.
  4. Kısa ya da belirsiz istekte plandan önce tek seferde en çok 3 soru sorulur, her birinin önerilen varsayılanı
     vardır. "devam" yazılırsa varsayılanlar kullanılır, ikinci kez sorulmaz. Kullanıcının olmadığı kanalda (görev,
     kimliksiz API) soru sorulmaz; varsayılanlar kullanılır ve cevapta yazılır.
  5. Asistanın iş akışındaki zorunlu adım planda yer alır ve atlanamaz. Zorunlu adım başarısız olursa plan durur ve
     durum söylenir.
  6. Bütçe kurum panelinden gelir: adım sayısı, süre ve jeton. Aşılırsa plan durur, yapılanı ve kalanı yazar,
     "devam edeyim mi?" diye sorar.
  7. Plan genel sohbette, asistan sohbetinde, önizlemede, `/v1/runs`'ta ve otonom görevde çalışır. `/v1/runs`'ta adım
     biçimine yalnızca ekleme yapılır.
  8. Ölçüm (teslim kapısı): OS planının çok adımlı iş setinde planlı başarı plansızdan yüksek olmalı. Basit iş ve
     kısa istek setinde gereksiz plan oranı ve gecikme artışı OS eşiğinin altında kalmalı. TL sunucuda güçlü modelle
     uygulama sonunda koşar.
- **Riskli alanlar:**
  - **Güvenlik ve yetki (veto, security):** plan içinde yazma onayı. Plan adımı asistanın yetkisini genişletmez.
  - **Dış API (public-api):** yalnızca ekleme. `/v1/runs` plan adımına ve plan onayı isteminin argümanlarına yeni
    alanlar ekleniyor, yeni adım değeri `clarify`. Daraltma ve duyuru yok (K1).
  - **Kalite veto (ai-quality):** ölçüm eşikleri ve katalog şablonu.
  - **Modüller arası sözleşme:** studio `Definition`.
  - **Kiracı ve veri:** yok. Yeni tablo ve göç yok, tanım JSON'una alan ekleniyor.
- **Kapsam dışı:** paralel adım ve çıktıların referansla aktarımı (A0.2). Kesintiden devam, arka plan ve planı göreve
  kaydetme (A0.3). Başka asistana devretme (A0.4). Genel sohbette kurum anahtarı (GY / A1). Gömülü pencerenin
  görünümü. Ses kanalı.
- **TL kararları (2026-12-18, "Planlar ve önerilerin uygun devam et"):**

| No | Konu | Karar |
|---|---|---|
| K1 | "Planı önce bana sor" (`plan_approval`) | Alternatif. Kaldırılmaz, isteğe bağlı kalır, varsayılanı kapalı. Gerektiğinde ve Her zaman modlarında, plan çıkınca onay ister. Reddedilen: kaldırmak (dış API daraltması ve duyuru gerekirdi). |
| K2 | İş akışının yeri | Öneri. Tanımda ayrı alan (satır + "zorunlu"), Talimat adımında yazılır, kodla denetlenir. Reddedilen: talimat metnini ayrıştırmak. |
| K3 | Bugün `planning: true` olan asistanlar | Öneri. Gerektiğinde moduna geçer, zafiyet senaryosunu TL sunucuda prova eder. Reddedilen: Kapalı. |

- **Adım → sahip:** 1 platform-engineer (tanım alanları, kısıtlar) · 2 agent-engineer (alt görev çağrısını paylaşma,
  davranışsız) · 3 agent-engineer (planla-yürüt çekirdeği, plan onayının yeni yere taşınması) · 4 public-api-engineer
  (docs/03 dış bölümünde ekleme satırı, dış testin onayı) · 5 frontend-engineer (sihirbaz, plan kartı, panel)
  · 6 platform-engineer (`planning` alanının şemadan kaldırılması, şablon)
  · 7 ai-quality (ölçüm betiği, OS setine bağlama) · 8 TL (sunucuda ölçüm).
- **Risk:** orta-yüksek. Çekirdek ajan yolu değişiyor (her kanal). Yerel 14B modelin plan kalitesi düşük olabilir,
  ölçüm sunucuda yapılır. İç içe grafikte devam davranışı ön denemede doğrulandı, gerçek yolda adım 3'te test edilir.

## Teknik ek

### Bugün (ölçüldü, HEAD 0f321a45)

- **Plan aracı:** `run_layers.py::plan_layer` → LangChain `TodoListMiddleware` (`write_todos`), istem
  `domain/prompt.py::PLAN_PROMPT` (satır 141–148). `engine.py:86` `r.plan_on = assistant.planning and sub.depth == 0`.
  Adım: `tool_middleware.py:323-327` `Step(PLAN_TOOL, {"todos": plan_items(...)})`. Sınırlar: en çok 20 madde, 200
  karakter, durumlar `pending | in_progress | completed` (`tool_middleware.py:178-188`). Araç başına sınır plan aracını
  saymaz (`run_layers.py::limit_layer`). Not defteri olarak çalışır: yürütmez, kalıcı değildir.
- **Çerçevenin sınırı (birincil kaynak):** `langchain 1.4.4`, `langchain/agents/middleware/todo.py:25-31`. `Todo`
  `TypedDict`'inde yalnızca `content` ve `status` var, `PlanningState` sabit. Adım, beceri, bağımlılık, zorunluluk ve
  beklenen çıktı alanları eklenemiyor. `types.py:68` `JumpTo = Literal["tools", "model", "end"]` ve ara katmanın
  model çağrısını sarma kancası, modeli çağırmadan yanıt döndürebiliyor.
- **Alt görev (ADR-083):** `domain/subtask.py::narrowed` kapsamı daraltır (skill `tool_scope` ∩ asistan araçları; plan,
  bellek, alt görev ve plan onayı kapalı). `services/subtask_tool.py::SubTaskTool.__call__` (satır 105–179) alt koşuyu
  aynı motorla iç içe grafik olarak koşar. Onay kartı kökün kartıdır (`ApprovalScope`, `GraphInterrupt` yukarı
  taşınır). Sonuç tiplidir (`SubTaskResult`: summary, findings, files, status `done|partial|needs_user`). Sınırlar:
  `subtasks_per_run`, `agent_tool_calls_per_run`, `run_token_budget`, `delegate_timeout_s`
  (`infra/limits.toml:35,76,98-100`). Genel alt görevin kapsamı `READ_SCOPE`'tur, içinde `code` olmadığı için
  `calculate` alt göreve geçmez.
- **Plan onayı (AM3):** `write_gate.py::needs_plan_approval` ilk `write_todos`'u kart olarak açar (`PLAN_BINDING`).
  Bu koşul `run_resume.py:60` (durdurulabilir koşu), `agent_runner.py:219` (karar kabulü) ve ön yüzde
  `action-approval.tsx:71` ile `behavior-toggles.tsx:60`'ta da kullanılıyor.
- **Durdurma:** portalda Durdur var (`chat-conversation.tsx:146`, `use-chat-run.ts:82`). Sunucuda istemci koparsa
  görev iptal edilir, koşu `cancelled` olur (`agent_runner.py:363-375`). `/v1/runs/{id}/cancel` var.
- **Portal plan kartı:** `steps.tsx::PlanCard`, `latestPlan`, `planItems` (`PLAN_TOOL = "write_todos"`). Aynı kartı
  playground (`work-panel.tsx`, `run-details-model.ts`) ve görev dökümü (`task-run-view`) de kullanıyor.
- **Dış yüz:** `/v1/runs` `output.steps`, SSE `step` ve Agent Protocol `hisar.steps` bugün `write_todos` adımını
  `{todos:[{content,status}]}` ile taşıyor. docs/03'te `write_todos` adı geçmiyor, ama değer dışarıdan görülebiliyor.
  `steps[].tool` açık metin alanı ve yeni değer ekleme türünde sayılıyor (docs/03:2748 emsali).
- **Tanım:** `studio/contract/definition.py` (400 satır, sınırda) içinde `planning`, `subtasks` ve `plan_approval`
  alanları `bool`. Kapalıyken sözlüğe yazılmıyor (parmak izi korunuyor). Tanım JSON olarak saklanıyor, göç
  gerekmiyor. `apps/shared/api/templates.py::DefinitionIO` portal ve ops şeması (dış API değil). Katalog:
  `catalog/vulnerability-impact-analysis.yaml:28` (`planning: true`, talimatta elle yazılmış 3 adımlı iş akışı).
- **Genel sohbet:** `domain/assistant.py:151-182`. `GENERAL_ASSISTANT` yalnızca `calculate` aracını kullanıyor,
  `planning` kapalı. Kurum ek talimatı (`general_assistant`).
- **Kesintili koşu:** checkpointer kiracı başına (`adapters/tenant_checkpointers.py`). Alt koşu kökün thread'inde
  ad alanıyla çalışıyor (`engine.py::run`). Süre tavanı `domain/gate.py::max_run_s`
  (`max_turns × tool_timeout + delegate_timeout`).
- **Ön deneme (oturumun geçici dizini, langgraph 1.2.12, `InMemorySaver`):** Dış düğüm araç gibi iç `StateGraph`'ı
  aynı yapılandırmayla çağırdı. İç grafikte s1 bitti, s2 `interrupt` verdi. `Command(resume)` ile devamda dış düğüm
  baştan koştu, iç grafikte s1 **yeniden koşmadı** (`s1: 1`), yalnızca s2 yeniden girdi. Plan yürütücüsünün iç içe
  `StateGraph` olması biten adımı onaydan sonra tekrarlatmaz.
- **Değerlendirme:** `evaluation/domain/checks.py:150` `asks_clarify` = cevapta "?" ve yazma yok. `max_steps` adım
  sayısını sayıyor, plan adımları sayıya girecek. `evals/engine_bench.py:182,210` `planning=True` kullanıyor.
- **Koşu kaydı:** `runs.tool_calls` ve `timeline` içeriksiz (`pg_run_log.py`). Plan adımı `write_todos` ve
  `sub_task:<beceri>` araç olayları olarak buraya zaten giriyor. Plan yapısının denetimi için yeni olay türü ya da
  göç gerekmiyor.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yapılandırılmış plan nesnesi | `TodoListMiddleware` (yalnızca content/status, `todo.py:25-31`); deepagents (K4 red); LangGraph durumu + tipli şema (pydantic, çerçevenin yapılandırılmış çıktısı) | Tipli şema seçildi. Çerçevenin aracı genişletilemiyor. Durum tipi ve yapılandırılmış çıktı LangChain / LangGraph'ın kendi mekanizması. |
| Sıralı yürütme, adım sonrası gözden geçirme, durma | Araç içinde düz döngü; model güdümlü `sub_task` çağrıları (bugünkü zafiyet şablonu); LangGraph `StateGraph` (planla → yürüt → gözden geçir), iç içe grafik | `StateGraph` seçildi (K4). Düz döngü onaydan sonra biten adımları yeniden koşar (ön deneme). Model güdümlü yolda zorunlu adım ve bütçe garanti edilemez. A0.2'de `Send` aynı grafiğe eklenir. |
| Adımın yürütülmesi | Yeni alt motor; `SubTaskTool` + `narrowed` (ADR-083) | Mevcut alt görev yolu kullanılacak (§6 madde 0). İkinci kullanıcı plan yürütücüsü olduğu için çağrı paylaşılır birime bölünür (adım 2, davranışsız). |
| Ön ayıklama | Ayrı sınıflandırıcı çağrısı (`RetrievalRouter` emsali); ilk model çağrısının araç seçimi | İlk çağrının seçimi kullanılacak (K13). Ek çağrı ve gecikme yok. |
| "Her zaman" ve plana yükseltme | `tool_choice` zorlaması; ara katmanın model çağrısını sarma kancası (modeli çağırmadan plan aracı çağrısı döner) | Kanca seçildi. `tool_choice`'un Ollama ve vLLM yolunda belirli bir aracı zorladığı doğrulanmadı. Kanca modelden bağımsız ve çerçevenin belgelenmiş yolu. |
| Kesinti ve onaydan devam | Yeni tablo; LangGraph checkpointer (iç içe ad alanı) | Checkpointer seçildi. A0.1'de tur ötesi kalıcılık gerekmiyor (A0.3). Onay devamı bugünkü thread'de. |
| Netleştirme | LangGraph `interrupt` kartı; turu bitiren cevap | Cevap seçildi. `asks_clarify` ölçümü cevaptaki soruya bakıyor, kullanıcısız kanallarda kart açılamıyor, TL "devam" mesajını tarif etti. Dış API'ye yeni istem türü eklenmiyor. |
| Bütçe | Mevcut `run_token_budget` (varsayılan 0 = sınırsız), `subtasks_per_run`, `delegate_timeout_s` | Adım başına mevcut sınırlar sürüyor. Plan düzeyinde yeni kısıt anahtarları eklenecek (aşağıda), çünkü planda bütçe zorunlu (çekince) ve 0 kabul edilmez. |
| Portal plan görünümü ve durdurma | `PlanCard`, Durdur, `enumMap`, `useTenantLimits`, react-hook-form `useFieldArray` | Hepsi var. Kart genişletilecek. Sürükle-bırak yok (ADR-006). Yeni kütüphane yok. |

### Yama şüphesi (§1.1)

- **Netleştirmenin bir kez kuralı:** Konuşma geçmişi harness'e yalnızca `role/content` olarak geliyor
  (`conversations/adapters/agent_client.py:104`). Kural, önceki asistan iletisinin netleştirme biçiminde olup
  olmadığına bakıyor. Bu biçimi kod üretiyor, model değil. Temiz alternatif ileti üst verisini harness'e taşımak, bu
  da modüller arası sözleşme değişikliği demek. A0.3'te kalıcı plan durumuyla birlikte ele alınır. Kararı tasarım
  kapısı verir.
- **Eski `planning` anahtarının okunması** geriye uyumdur (ekle → dağıt → kaldır), yama değildir. Dış adım adı
  `write_todos` sözleşme gereği korunuyor.

### Modül, sözleşme ve şema taslağı (alan düzeyi)

- **Sahiplik:** harness (agent-engineer). Plan, harness alanında saf bir tiptir. Yürütücü ve araç da harness
  servisindedir. Yeni modül ya da tablo yok. Plan koşu boyunca LangGraph durumunda yaşar (checkpointer'lı kanalda
  kökün thread'inde). Portala, `/v1/runs`'a ve konuşma geçmişine plan adımı olarak gider.
- **Plan:** amaç; adımlar (en çok `plan_steps_per_run`); varsayımlar (metin listesi); netleştirme yapıldı mı; durum
  (`running | done | stopped | budget | failed`); harcama (adım, saniye, jeton).
- **Plan adımı:** kimlik (s1…); içerik (amaç, ≤ 200 karakter); beceri (asistanın skill kısa adı ya da `general`);
  beklenen çıktı; bağımlılık (önceki adım kimlikleri; A0.1 sıralı yürütür ama alan doğrulanır, döngü ve ileri
  başvuru yok); zorunlu; iş akışı sırası (varsa); durum (`pending | in_progress | completed`); sonuç
  (`done | partial | failed | needs_user`, yoksa boş).
- **Dış adım biçimi (ekleme):** adım adı `write_todos` ve `todos[].content/status` aynen kalır. Her maddeye isteğe
  bağlı `id`, `skill`, `depends_on`, `required`, `outcome` eklenir, adıma `assumptions` eklenir. Netleştirme yeni
  `steps[].tool` değeri `clarify` olur (`{questions:[{question, default}]}`). Cevap metni soruları kendisi taşır.
  Mühürlü ajanda adım `ToolRun.add_step` → `run_trail.seal_step` ile ayıklanır, bugünkü yol değişmez.
- **studio sözleşmesi `Definition` (platform-engineer):**
  - `plan_mode`: yeni değer kümesi `off | when_needed | always`. Yoksa `off` sayılır ve sözlüğe yazılmaz. Eski
    `planning: true` `when_needed` okunur (K3).
  - `plan_approval` (K1) kalır. Kaydederken plan modu `off` ise 422 döner. Kayıtlı eski tanımda `off` ile birlikte
    geliyorsa etkisizdir: bugün de plan aracı olmadan çalışmıyor.
  - `workflow` (K2): `[{text ≤ 200, required}]`, en çok `plan_steps_per_run` satır. Plan modu `off` iken 422 döner.
    Kapalıyken sözlüğe yazılmaz.
  - `DefinitionIO`'ya `plan_mode: PlanMode | None = None` ve `workflow: list[...] | None = None` eklenir (varsayılan
    değersiz, ADR-098 ek 2). Yeni asistanın varsayılanı Gerektiğinde; bunu sihirbaz ve şablon verir.
- **Kısıtlar (yeni anahtar, `infra/limits.toml` + panel; değerler önerilen varsayılandır, OS ölçümüyle güncellenir):**
  - `plan_steps_per_run`: 8.
  - `plan_timeout_s`: 600. `sandbox_session_ttl_s` (900) değerini aşamaz, `max_run_s` hesabına girer.
  - `plan_token_budget`: ilk değeri OS ölçümünden önce TL verir. Öneri olarak 200000 yazılır.
  - `plan_escalate_after_calls`: 3.
  - Plan için 0 kabul edilmez. Yükseltme anahtarı için 0, yükseltme kapalı demektir.
- **Davranış (harness):**
  - **Kapalı:** plan aracı ve TodoList yok.
  - **Gerektiğinde:** kökte plan aracı var, modelin ilk çağrısı karar verir. Kökte plan dışı araç çağrısı
    `plan_escalate_after_calls` sayısına varınca sıradaki model çağrısı plan aracı çağrısına çevrilir.
  - **Her zaman:** ilk model çağrısı plan aracı çağrısıdır.
  - **Plan aracı:** planlayıcı `strong` rolüyle, asistanın koruma seçimi ve müşteri anahtarıyla çalışır. Çıktısı
    plan ya da netleştirmedir. Sıralı yürütmede her adım bir alt görevdir (`narrowed`; kapsam skill ∩ asistan araçları,
    yetki genişlemez). Her adımdan sonra `strong` rolüyle gözden geçirilir: sürdür, kalan adımları değiştir ya da dur.
    Zorunlu adım düşürülemez ve atlanamaz, bunu kod denetler. Bütçe her adım arasında denetlenir. Sonuç (adım
    sonuçları ve varsayımlar) köke döner, son cevabı kök yazar.
  - Plan aracı alt görevde yoktur (derinlik 1). Ses kanalında plan kapalıdır.
  - Plan modu açık asistan durdurulabilir koşu sayılır, `sub_task` ile aynı koşul geçerlidir.
- **Genel sohbet:** `GENERAL_ASSISTANT` Gerektiğinde modunda olur. A0.1'de genel adımın aracı yalnızca model ve
  `calculate`'tir. Araçları ve kurum anahtarını GY ekler (aşağıda çakışma).

### Etki haritası (§10, ADR-102 madde 4)

| Ad / davranış | Tüketici | Adım |
|---|---|---|
| `Definition.planning` → `plan_mode` (eski anahtar okunur) | `studio/contract/definition.py`, `studio/domain/template_export.py`, `apps/shared/api/templates.py`, `harness/domain/assistant.py::from_definition`, `harness/domain/subtask.py::narrowed`, `engine.py:86`; testler `tests/modules/studio/test_template_export.py`, `tests/contracts/studio`, `tests/modules/harness/test_subtask.py`, `test_task_autonomy.py`, `tests/portal_api/api/test_tasks_api.py` | 1, 3 |
| | ön yüz `features/assistants/{schemas,wizard-values,lifecycle}.ts`, `wizard/behavior-toggles.tsx`, `lifecycle/diff-view.tsx` ve testleri, `routes/_app/assistants/-assistant/assistant-page.test.tsx` | 5 |
| | `catalog/vulnerability-impact-analysis.yaml` | 6 |
| | `evals/engine_bench.py:182,210` | 7 |
| `plan_approval` kalıyor, tetiklendiği yer değişiyor (K1): `write_todos` model çağrısından plan yürütücüsünde planlayıcıdan sonraya | `write_gate.py` (`needs_plan_approval`, `PLAN_BINDING`, kart akışı aynı), `run_resume.py:60` ve `agent_runner.py:219` (koşul aynı kalır, plan modu eklenir), `subtask.py:51` (alt görevde kapalı, değişmez), docs/07:533 | 3 |
| | `action-approval.tsx:71` (yeni alanlar görünür; `edit` zorunlu adımı düşüremez), sihirbazda Kapalı modda pasif | 5 |
| `TodoListMiddleware`, `plan_layer`, `PLAN_PROMPT`, `PLAN_TOOL_DESCRIPTION` kalkıyor (`PLAN_TOOL` adı dış adım adı olarak kalıyor) | `run_layers.py`, `run_graph.py`, `tool_middleware.py:178-188,319-327`, `write_gate.py::_OWN_TOOLS`; testler `test_grounding.py`, `test_long_memory.py`, `test_wait_kind.py` | 3 |
| Plan adımının yeni alanları (ekleme) | `/v1/runs` `output.steps`, SSE `step`, Agent Protocol, konuşmada saklanan adım (`ChatStep.arguments` serbest sözlük, tip değişmiyor), görev dökümü `TaskStepOut`, değerlendirme `max_steps` sayımı | 3, 4 |
| | ön yüz `steps.tsx::planItems/PlanCard`, `work-panel.tsx`, `run-details-model.ts`, `task-run-view` | 5 |
| `SubTaskTool` alt koşu çağrısının bölünmesi (taşıma) | `run_graph.py:159-160`, `test_subtask.py` | 2 |
| `max_run_s` (plan süresi eklenir) | `domain/gate.py`, `services/gate_lease.py::run_limit_s`, testi | 3 |
| Yeni kısıt anahtarları | `hisar_core/limits/catalog.py`, `infra/limits.toml` (bağlı dosya), docs/11 | 1 |
| | `frontend/src/lib/limits/labels.ts`, `features/tasks/components/task-limits.tsx` | 5 |
| `GENERAL_ASSISTANT` Gerektiğinde modunda | `domain/assistant.py`, `assistant_resolver.py:48-50`, GY planı | 3 |
| Belgeler | docs/07 (plan bölümü 666 ve plan onayı 533), docs/mimari-harita.md (adım 3); docs/03 portal tanım alanları ve docs/11 (adım 1); docs/03 dış bölümleri, `/v1/runs` ve Dış sözleşme değişiklikleri (adım 4); docs/10 sihirbaz ve plan kartı (adım 5) | — |

### Adımlar

1. **platform-engineer.**
   - `studio/contract/definition.py` 400 satırda olduğu için önce davranışsız bölünür (ayrı commit, §4.2.12).
   - Sonra `plan_mode` (yeni `StrEnum`, sözleşmede) ve `workflow` alanları eklenir, eski `planning` okunur, doğrulama
     yapılır. Aynı değişiklik `template_export`, `DefinitionIO` ve şablon içe aktarmaya da girer.
   - Dört kısıt anahtarı eklenir: `catalog.py`, limits.toml satırı (`Bağlı dosya:`), docs/11.
   - Ardından `gen:api` koşulur. Kaynak commit'inde `npx tsc -b --noEmit` ile `i18n-keys` ve `enum-maps` yeşil olmalı.
   - Testler: sözleşme (`tests/contracts/studio`; eski sözlük → `when_needed`, alan yokken parmak izi aynı), birim
     (doğrulama: `off`'ta iş akışı 422, satır sınırı), portal_api (kayıt ve okuma, eski şablon YAML'ı).
2. **agent-engineer, davranışsız.** `SubTaskTool`'un tek alt görev koşturan kısmı paylaşılır bir birime bölünür.
   Testler değişmeden yeşil kalmalı (`test_subtask.py`).
3. **agent-engineer.** `modules/harness/{domain,services}`, `docs/07`, `docs/mimari-harita.md`.
   - Plan tipi; planlayıcı, gözden geçirici ve iç içe `StateGraph` yürütücü; plan aracı; ön ayıklama, "Her zaman" ve
     yükseltme ara katmanı; netleştirme; bütçe.
   - TodoList kaldırılır.
   - Plan onayı (K1) plan yürütücüsüne taşınır. Planlayıcıdan sonra, ilk adımdan önce bugünkü kart açılır: aynı
     `PLAN_BINDING`, istem biçimi `write_todos` ve `todos` (yeni alanlar ekleme). Kararlar onayla, reddet, düzenle ve
     yanıtla. Düzenlenen plan yeniden doğrulanır, zorunlu adım düşürülemez. Güncellemeler sorulmaz. Kullanıcısız
     kanalda ve otonom kademede bugünkü gibi sorulmaz.
   - `AssistantDefinition` alanları, genel asistan, ses kanalında kapalı plan, durdurulabilir koşu ve karar koşulu,
     `max_run_s`.
   - `agent_runner.py` (394 satır) satır eklemeyi gerektirirse önce davranışsız bölünür.
   - Birim testleri: plan doğrulaması (bilinmeyen beceri reddi, zorunlu adımın düşürülememesi, ileri bağımlılık,
     adım sınırı), netleştirme biçimi ve bir kez kuralı, bütçe kararı.
   - Servis testleri (sahte model geçidi):
     - Basit istekte plan yok. Çok adımlı istekte plan kartı çıkar ve alt adımlar sırayla koşar.
     - Her zaman ve yükseltme.
     - Yazma adımında onay sonrası devam: biten adım yeniden koşmaz (ön denemenin gerçek yoldaki karşılığı).
     - İptal → `cancelled`. Bütçe aşımında durur ve sorar. Kullanıcısız kanalda soru yok.
     - Ses kanalında plan yok. Mühürlü ajanda ayıklama.
     - Yetki: plan adımı asistanın sahip olmadığı aracı alamaz (security veto testi).
   - Dış sözleşme testi: `/v1/runs` `output.steps` plan adımı geriye uyumlu (`content`, `status`), yeni alanlar var,
     plan onayı istemi bugünkü biçimde (ekleme dışında aynı). Onayı public-api-engineer verir.
   - Plan onayı testi: açıkken ilk plan karta düşer. Onaydan sonra adımlar koşar. Ret plansız cevaba döner.
     Düzenlemede zorunlu adım düşürülemez. Kapalıyken kart yok. Genel asistanda kart yok.
   - Hedefli koşu: `tests/modules/harness`, `tests/agent_service`, `tests/contracts/harness`, `test_architecture.py`,
     `test_modules.py`. Teslimden önce tam takım.
4. **public-api-engineer.** docs/03 › Çalıştırmalar: plan adımının yeni alanları ve `clarify`. Dış sözleşme
   değişiklikleri tablosuna ekleme türünde satır (2026-12-10 emsali). Duyuru (ADR-099) gerekmez, daraltma yok. Adım 3'ün
   dış testini onaylar. Danışmanın yetmemesinin nedeni: docs/03 dış bölümleri bu ajanın yolu. Adım küçüktür ve adım
   3'ten sonra gelir.
5. **frontend-engineer.**
   - Sihirbaz: plan modu `enumMap(planModeValues)` ile, yeni asistanda Gerektiğinde. İş akışı satırları
     `useFieldArray` ile, zorunlu işaretiyle. "Planı önce bana sor" kalır, Kapalı modda pasif (K1). Fark görünümü
     ve lifecycle.
   - Plan kartı: beceri, zorunlu, sonuç, varsayımlar. Netleştirme adımı görünümü. Kısıt etiketleri.
   - Testler: vitest özellik dizinleri, `enum-maps`, `i18n-keys`, `tsc -b`. Görsel doğrulama tarayıcıda.
6. **platform-engineer.** `DefinitionIO`'dan yalnızca `planning` kaldırılır (portal şemasında daraltma; tüketici
   adım 5'te geçti; eski anahtar alan katmanında okunmaya devam eder). `plan_approval` kalır (K1). `catalog/vulnerability-impact-analysis.yaml` →
   `plan_mode` ve `workflow` (K2, K3), ai-quality vetosu.
7. **ai-quality.** `evals/engine_bench.py` güncellenir. OS setleri plansız (`off`) ve planlı (`when_needed`) koşu
   karşılaştırmasına bağlanır. Plan kullanımı adımlardaki `write_todos`'tan, gecikme koşu kaydından okunur.
8. **TL.** Sunucuda ölçüm (kabul 8) ve zafiyet senaryosu provası (K3).

### Doğrulama

- Adım başına hedefli test, ruff ve tsc. Teslimden önce tek tam koşu. Teslim kapısında reviewer ve auditor bakar;
  security (plan içi yazma onayı, yetki), public-api-engineer (dış adım) ve ai-quality (şablon, eşik) de katılır.
- Çapraz kiracı testi gerekmiyor: yeni tablo, sorgu ya da depo yok, checkpointer zaten kiracı başına.
- E2E yalnızca TL isterse.

### Çakışmalar (aynı dalga)

- **GY (A1):** aynı `GENERAL_ASSISTANT` ve `tenant_general_assistant` yolu. Sıra PY önce: PY genel asistanı
  Gerektiğinde moduna alır, GY bunu kurum anahtarına bağlar ve araç ekler. Genel adımın kapsamı (`READ_SCOPE`'ta
  `code` yok) GY'nin araçlarıyla yeniden ölçülür. ADR-037 değişikliği GY'nin. PY ADR'si yalnızca "genel sohbet plan
  modunu kullanır" der.
- **SM (A2, sunum motoru):** plan adımı becerisi `catalog/skills` üzerinden seçilir. Sunum becerisinin
  `tool_scope`'u plan adımında kullanılabilir olmalı. Ön yüzde aynı sohbet bileşenleri var (`steps.tsx` ve
  `answer-format.ts`), aynı sahip olduğu için sırayla yazılır.
- **OS (ölçüm setleri):** kabul 8'in eşikleri OS'ta. OS plan kullanımını `write_todos` adımından, netleştirmeyi
  `clarify` adımından okur. Dış adım adı bu yüzden korunuyor.

### ADR

Yeni ADR taslağı (planla-yürüt, ADR-083'ü genişletir; numara yönetici atar, main'de sıradaki ADR-108):
`docs/planlar/PY-ekler.md`. Yürürlük TL onaylı commit ile.

### İzleme

| İstek | Madde |
|---|---|
| Plan nesnesi | Şema taslağı › Plan ve Plan adımı; adım 3 |
| Portalda plan görünümü, onaysız, durdurulabilir (K5) | Kabul 3; adım 5; Bugün › Durdurma |
| "Planı önce bana sor" isteğe bağlı kalsın (K1, TL 2026-12-18) | Kabul 1; adım 3 (taşıma ve test), 5; etki haritası |
| Netleştirme (≤ 3 soru, varsayılan, bir kez) | Kabul 4; hazır çözüm › Netleştirme; yama şüphesi |
| Asistan plan modu (K12) | Kabul 1; `plan_mode`; adım 1 ve 5; K3 |
| Talimatta iş akışı ve zorunlu adım | Kabul 5; `workflow`; K2 |
| Genel sohbette ön ayıklama ve yükseltme (K13) | Kabul 2; Davranış; Çakışmalar › GY |
| Alt görevle sıralı yürütme; bağımlılık alanı A0.1'de de var | Hazır çözüm satır 2–3; adım 2; Plan adımı › bağımlılık |
| Bütçe (adım, süre, jeton; kurum kısıtı) | Kabul 6; Kısıtlar |
| Her yerde, ses hariç | Kabul 7; Davranış |
| Çerçeve LangGraph + sub_task, deepagents yok (K4) | Hazır çözüm notu |
| Planlayıcı en güçlü rol; plan yapısı denetimde, içerik loglanmaz | Davranış; Bugün › Koşu kaydı |
| Kapı: çok adımlı / basit iş setleri | Kabul 8; adım 7 ve 8; Çakışmalar › OS |
| Yeni ADR (K10) | `PY-ekler.md` |
