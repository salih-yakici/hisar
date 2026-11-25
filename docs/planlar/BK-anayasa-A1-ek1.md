# BK — A1 eki 1: `.claude` çapalarının ve ANAYASA yol atfının `apps/shared`'e çevrilmesi (BK sürüm 6, K18)

**Durum: taslak sürüm 2 (2026-11-25), planner. Sürüm 2: TL kararı K19 (2026-11-25): "Evet, genel kural (Önerilen)" — § 0 kural, § 4 tam tarama.**
- Kaynak: `docs/planlar/BK.md` sürüm 6, § "Sürüm 5 → 6", § D1 › "Taşınan tanımların kapanışı". TL kararı K18
  (2026-11-25): "Önerilerle sürüm 6 (Önerilen)".
- Anayasa incelemesi BK sürüm 6 tasarım kapısıyla aynı turda yapılır.
- Ana taslak `docs/planlar/BK-anayasa-A1.md` (@ `5d64ba53`, inceleme UYGUN) değişmez. Bu ek ayrı dosyadadır, çünkü
  ana taslağı değiştirmek onun inceleme kaydına atıf veren commit'leri bozar.

## 0. Genel kural (K19, TL 2026-11-25: "Evet, genel kural (Önerilen)")

BK'de kodu taşıyan ya da bölen her commit, `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md` içindeki ilgili yol ve
çapa başvurusunu aynı commit'te günceller:
- **Ne değişir:** yalnızca yol. Gerekirse `dosya::Sembol` çapasının dosya kısmı ya da örnek çitinden önceki atıf yolu
  değişir.
- **Ne değişmez:** metin, örnek çitinin içeriği, sembol adı, kural.
- **Kapsam:** `test_agent_docs`'un denetlediği üç tür başvuru:
  - yol (`test_paths_exist`);
  - `dosya::Sembol` (`py_symbol` / `test_dotted_helpers_resolve` ve çapa çözümü);
  - örnek çitinin atfı (`test_example_anchors_resolve`: çit metni atıf dosyasında geçmeli).
- **Commit iletisi:** her değişen satır için `Anayasa metni: docs/planlar/BK-anayasa-A1-ek1.md § 0 (K19) <dosya>:<satır>
  <eski yol> → <yeni yol>`.
- **Sınır:** metin değişikliği, yeni örnek ya da kural değişikliği bu kurala girmez. Ayrı anayasa değişikliğidir.
- **Gerekçe:** `test_agent_docs` aynı commit'te kırmızı olur. Yol düzeltmesini ayrı anayasa commit'ine bırakmak ara
  commit'i kırmızı bırakır. Yol, kodun nerede durduğunun kaydıdır; anlamı değişmez.
- **Kapı atlatma riski:** yol değişikliğini fırsat bilip metni değiştirmek. Sınırı yukarıdaki "yalnızca yol" koşulu
  çizer. İnceleme commit diff'inde `.claude/` satırlarının yalnızca yol belirtecinde değiştiğine bakar (reviewer, teslim
  kapısı).

§ 1 ve § 2 bu kuralın ilk uygulamalarıdır. § 4 planın tamamına yönelik taramadır.

**Neden ayrı commit'lerde.** `test_agent_docs`:
- `test_paths_exist`: `.claude` içindeki her yol var olmalı;
- `test_example_anchors_resolve`: `dosya::Sembol` çapası çözülmeli;
- `test_ownership_matrix`: matris yolları var olmalı.

Bu yüzden her satır, yolun doğduğu ya da silindiği kod commit'ine girer:
- § 1 ve § 2 a adım 3'ün commit'inde;
- § 2 b adım 5'in commit'inde.

Joker ya da `<…>` ile yolu denetim dışına almak yama sayılır (§1.1 madde 5).

Her commit iletisinde şu satır bulunur:
`Anayasa metni: docs/planlar/BK-anayasa-A1-ek1.md § <n> (inceleme docs/denetim/<kayıt>.md)`.
`.claude/` değişikliği yalnızca bu satırlarla sınırlı kalır.

`test_agent_docs` etkisi: değişen satırların üçü `dosya::Sembol` çapası, biri matris satırı. Örnek çitine (alıntı
bloğu) dokunulmaz. Her yeni çapa, commit anında var olan dosyada tanımlı sembolü gösterir.

---

## 1. Adım 3'ün commit'inde (platform-engineer; dosyalar o commit'te doğar)

### 1.1 `.claude/agents/platform-engineer.md`

**Konum:** `**`Pg*` depo + UoW (§5, ADR-097).**` paragrafı, `:136`.

Eski: `` bileşim tek `tenant_session` içinde kurar (`backend/apps/portal_api/wiring/transaction.py::PgTenantScope`). ``

Yeni: `` bileşim tek `tenant_session` içinde kurar (`backend/apps/shared/wiring/transaction.py::PgTenantScope`). ``

### 1.2 `.claude/skills/multi-tenancy/SKILL.md`

**Konum:** `Oturumu kendin açma:` cümlesi, `:46`.

Eski: `` Oturumu kendin açma: portal bileşimi `backend/apps/portal_api/wiring/transaction.py::PgTenantScope` tek ``

Yeni: `` Oturumu kendin açma: bileşim (portal-api, ops-api) `backend/apps/shared/wiring/transaction.py::PgTenantScope` tek ``

Satırın devamı (`` `tenant_session` içinde modül birimlerini kurar; … ``) aynı.

### 1.3 `.claude/skills/backend-gates/SKILL.md`

**Konum:** `## Ortak yardımcılar` tablosu, `:94`.

Eski satır:
```text
| `backend/apps/portal_api/api/schemas.py::OutModel.of` | Çıkış şeması: görünümden `from_attributes`; yalnızca değişen alan açık |
```
Yeni satır:
```text
| `backend/apps/shared/api/schemas.py::OutModel.of` | Çıkış şeması: görünümden `from_attributes`; yalnızca değişen alan açık (portal yönlendiricileri `apps/portal_api/api/schemas.py`'den alır; o modül kalıcı yeniden dışa aktarır, BK İlke › tek istisna) |
```
`:95` (`Page`, `page`) değişmez; ikisi portal `api/schemas.py`'de kalır.

## 2. `.claude/skills/team-workflow/SKILL.md` — "Ortak" matris satırı (`:60`)

Bugünkü satır:
```text
| Ortak `backend/apps/portal_api/api/{__init__,health,schemas,uploads}.py`, `backend/apps/portal_api/api/views/{__init__,overview,schemas,usage}.py`, `backend/apps/portal_api/wiring/{__init__,events,jobs,transaction,views}.py` | platform-engineer | ilgili modül sahibi |
```

**(a) Adım 3'ün commit'inde.** `api/health.py` portalda silinir (`apps/shared/api/health.py`).
`backend/apps/portal_api/api/{__init__,health,schemas,uploads}.py` → `backend/apps/portal_api/api/{__init__,schemas,uploads}.py`.

**(b) Adım 5'in commit'inde.** `wiring/events.py` ve `wiring/transaction.py` (yeniden dışa aktarım dosyaları) silinir.
`backend/apps/portal_api/wiring/{__init__,events,jobs,transaction,views}.py` → `backend/apps/portal_api/wiring/{__init__,jobs,views}.py`.

Adım 5'ten sonraki satır:
```text
| Ortak `backend/apps/portal_api/api/{__init__,schemas,uploads}.py`, `backend/apps/portal_api/api/views/{__init__,overview,schemas,usage}.py`, `backend/apps/portal_api/wiring/{__init__,jobs,views}.py` | platform-engineer | ilgili modül sahibi |
```
`backend/apps/shared` satırı ana taslak § 4.1'deki metinle adım 3'te girer; bu ek onu değiştirmez.

## 3. ANAYASA §15 madde 7 yol atfı (TL; adım 5'ten sonra, madde 9 kapanış commit'iyle)

**Konum:** `docs/ANAYASA.md` §15 madde 7: `` (`apps/portal_api/wiring/transaction.py`); her modül yalnızca kendi `*Unit`'ini görür ``.

Değişiklik: `` `apps/portal_api/wiring/transaction.py` `` → `` `apps/shared/wiring/transaction.py` ``. Cümlenin geri kalanı aynı.

Neden adım 5'ten sonra: dosya portalda adım 5'e kadar (yeniden dışa aktarımla) duruyor. ANAYASA'yı `test_agent_docs`
taramıyor, yine de atıf dosyanın gerçekten silindiği andan sonra değişir. Ana taslak § 2.4 (b)'deki madde 9 kapanış
commit'iyle birlikte girer.

## 4. Kapsam dışı (alan belgesi; sahibin kod commit'inde)

`docs/02-veri-modeli.md:1202` (`` `apps/portal_api/wiring/transaction.py` ``) → `` `apps/shared/wiring/transaction.py` ``. Bu
satırı platform-engineer adım 3'te yazar (alan belgesi, kodla aynı commit). Anayasa incelemesine girmez.

## 5. İnceleme için

- Değişiklikler yalnızca yol atfı. Kural, sahip ya da kapsam değişmez.
- Sahiplik: "Ortak" satırından silinen yollar silinen dosyalardır. Yeni sahipsiz yol doğmaz. Shared yollar ana taslak
  § 4.1 satırıyla platform-engineer'ın.
- `backend-gates` satırındaki "kalıcı yeniden dışa aktarım" ifadesi BK İlke › tek istisna'ya dayanır (K18). Bu ifade
  `OutModel`'den başka bir adı kapsamaz.

## 4. Tam tarama (K19): plandaki her taşınan / bölünen / silinen dosyanın `.claude` başvuruları

**Yöntem.** `backend/tests/test_agent_docs.py`'nin kendi ayrıştırıcısı (`docs`, `spans`, `split_symbol`, `expand`,
`Fence.anchor`) kullanıldı. Hedef dosya listesi BK sürüm 6'nın D1, D2, D3, D4 kalemleri ve adım 2, 5b, 16'nın test
dosyalarıdır. Betik oturum geçici dizininde (`scratchpad/bk6/claude_refs.py`); ölçüm HEAD `6c6f30d0` + çalışma ağacıdır.

### 4.1 Değişmesi gerekenler

| Başvuru | Tür | Neden | Adım (commit) | Değişiklik |
|---|---|---|---|---|
| `.claude/agents/agent-engineer.md:151` atıf yolu, `:153` çiti (`checkpointer=r.saver, context_schema=RunContext, response_format=r.sub.response_format)`) | örnek çiti atfı | Satır `RunGraph.graph`'a taşınıyor (çalışma ağacında `run_graph.py:88`) | 9 | `` `backend/modules/harness/services/engine.py`: `` → `` `backend/modules/harness/services/run_graph.py`: `` (çit aynı) |
| `.claude/agents/platform-engineer.md:136` `…/wiring/transaction.py::PgTenantScope` | `dosya::Sembol` | `wiring/transaction.py` shared'e | 3 | § 1.1 |
| `.claude/skills/multi-tenancy/SKILL.md:46` aynı çapa | `dosya::Sembol` | aynı | 3 | § 1.2 |
| `.claude/skills/backend-gates/SKILL.md:94` `…/api/schemas.py::OutModel.of` | `dosya::Sembol` | `OutModel` shared'e | 3 | § 1.3 |
| `.claude/skills/team-workflow/SKILL.md:60` `api/{…,health,…}.py` | yol (matris) | `api/health.py` silinir | 3 | § 2 a |
| `.claude/skills/team-workflow/SKILL.md:60` `wiring/{…,events,…,transaction,…}.py` | yol (matris) | iki dosya silinir | 5 | § 2 b |
| `.claude/skills/team-workflow/SKILL.md:62` `backend/apps/ops_api/{api,commands,views}` | yol (matris, kapsama) | Adım 6 yeni `apps/ops_api/wiring/` dizinini açar. `apps/ops_api` dosya düzeyinde sahipli olduğundan (`REQUIRED` `backend/apps/*`) yeni dizin sahipsiz kalır, `test_ownership_matrix` kırılır | 6 | `` `backend/apps/ops_api/{api,commands,views}` `` → `` `backend/apps/ops_api/{api,commands,views,wiring}` `` (satırın geri kalanı aynı) |
| `backend/apps/shared` matris satırı | yol (matris, kapsama) | yeni dizin | 3 | ana taslak § 4.1 |

### 4.2 Değişmesi gerekmeyenler (dosya ya da sembol yerinde kalıyor; ölçüldü)

| Başvuru | Neden yerinde |
|---|---|
| `agent-engineer.md:65` / `:67` `run_layers.py` çiti (`ToolCallLimitMiddleware`) | `run_layers.py` bölünmüyor (D2: birleştirme yok); çalışma ağacında değişmemiş |
| `integrations-engineer.md:92` / `:94` `connections/contract/rules.py` çiti, `reviewer.md:47` `rules.py::Verdict`, `reviewer.md:62` ve `backend-gates/SKILL.md:126` / `:128` `contract/values.py` | Adım 12 (commit'lendi) yalnızca `__init__.py`'den `services.py` / `jobs.py` ayırdı; `rules.py`, `values.py` değişmedi |
| `integrations-engineer.md:122` `connections/domain/api_tools.py` (`DESCRIPTION_MIN`) | Adım 11 (commit'lendi) `DESCRIPTION_MIN`'i `api_tools.py`'de bıraktı (HEAD `:29`) |
| `frontend-gates/SKILL.md:46` `frontend/src/lib/errors.ts::messageForCode`; `frontend-engineer.md:67`, `platform-engineer.md:109`, `backend-gates/SKILL.md:174`, `frontend-gates/SKILL.md:153`, `review-format/SKILL.md:67` (`errors.ts` yolu) | Adım 18 (commit'lendi) `messageForCode`'u `errors.ts`'te bıraktı (HEAD `:217`) |
| `backend-gates/SKILL.md:95` `api/schemas.py::Page`, `::page` | `Page`, `page` portalda kalır |
| `security.md:94` / `:96` `hisar_core/config.py` çiti (`vault_values`) | Adım 5 yalnızca belge dizesini değiştirir |
| `team-workflow/SKILL.md:59` `portal_api/{…,config,dependencies,…}.py`, `:62` `ops_api/{…,cli}.py` | Dosyalar kalır (`cli.py` ve `dependencies.py` bölünür, silinmez) |
| `platform-engineer.md:23`, `team-workflow/SKILL.md:53` `wiring/{platform,…}.py` | Dosyalar kalır |
| `platform-engineer.md:31` `views/embed.py`, `views/embed_service.py` | Kalır |
| `auditor.md:65`, `:67`, `ai-quality.md:35`, `planner.md:107`, `test-engineer.md:17`, `:24`, `team-workflow/SKILL.md:44` (`tests/arch_rules.py`, `tests/test_architecture.py`) | Dosyalar kalır (adım 2, 5b içerik değiştirir) |
| Harness `contract.py` → `contract/` (adım 8, commit'lendi), `agent_service/dependencies.py` (10), `portal_api/dependencies.py` (7), `ops_api/cli.py` (6, yol), `sandbox_service/dependencies.py` ve `k8s_cluster.py` (16), `pg_run_stats.py`, `pg_feedback.py`, `conversations/ports.py` (13–15), `eslint.config.js` (19), `test/rules/structure.ts` (20), `api-connect-form.tsx` (17), `features/voice`, `collections/types.ts`, `guardrails` (18) | `.claude` içinde başvuru yok (tarama 0) |

### 4.3 Commit'lenmiş adımların denetimi (8, 11, 12, 17–20)

Hiçbirinde `.claude` başvurusu kırılmadı:
- adım 8'in sildiği `modules/harness/contract.py`'ye `.claude` başvurusu yok;
- adım 11 ve 12'nin dokunmadığı semboller yerinde;
- adım 18'in böldüğü `errors.ts` çapası (`messageForCode`) yerinde;
- adım 17, 19 ve 20'nin dosyalarına başvuru yok.

Ek commit gerekmez.
