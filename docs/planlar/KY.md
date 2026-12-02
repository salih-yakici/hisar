# KY — alt görev açıkken ana koşunun (kökün) yazması

**Durum: sürüm 3 (2026-12-02). Sürüm 2 @ 5d165ecb UYGUN (`docs/denetim/2026-12-02-ky-tasarim-2.md`); A0 commit'li (53cb7e0d). Sürüm 3: A1 uygulayıcısının bulduğu, etki haritasında olmayan tüketici (`backend/tests/test_eval_patterns.py:208`, ADR-101 dur noktası) A1t adımıyla ve A1'in iki sapması işlendi; denetmen yeniden incelemesi bekliyor. Sürüm 1 @ c46d45e6 ŞARTLI UYGUN (`docs/denetim/2026-12-02-ky-tasarim.md`); şartlar sürüm 2'de işlendi (§ "Şart → madde (sürüm 1 kaydı)").** TL onayı: 2026-12-02 — plan "Onayla (Önerilen)"; K1 "Hayır, yalnızca MCP (Önerilen)"; K2 "Planla birlikte incelensin (Önerilen)"; K3 (katalog şablonu çelişkisi) "Araç açıklaması çözsün (Önerilen)". K4 (A1t aynı commit) "İstisna ver, tek commit (Önerilen)" — kayıt `docs/denetim/2026-12-02-tl-karar-ky-istisna.md`.

Kod: `AY` dolu (`docs/planlar/AY.md`, asistana grup erişimi, kapalı); bu plan **KY** ("kökte yazma").

**Kaynak / TL isteği (2026-12-02, aynen):** "1. seçenekle başla" — alt görev (`sub_task`, AM3 / ADR-083) açıkken de
basit yazma işlerini (kayıt açma, güncelleme, e-posta gönderme vb.) ana koşu kendisi yapsın; onay kartı ana koşudan
çıksın. Alt görev büyük, ayrı araç gerektiren, bağımsız toplama işleri için kalsın.

**Boyut:** S (davranış tek koşulda; açıklama metni, test, belge). **Sıra ve çakışma:** açık plan yok; aynı dosyalara
dokunan açık iş yok (`git log -3` HEAD `c74c1cd0`, ET kapandı). AM3 / AM kapalı planlardır, değişmez.

## Bugün (ölçüldü, HEAD `c74c1cd0`)

**Bulgu (sunucu, TL, 2026-12-02, `hisar-qwen3.8-27b`, `make eval-patterns r=2 long=0`):** `path=engine` 28/28;
`path=orchestrator` 25/28 — `yazma-yeni` 0/2 (model `jira_search` yaptı, `jira_create_issue` çağırmadan cevaba
"Önerilen kayıt: …" yazdı, alt görev 0), `uzun-tedarikci-tavan` 1/2 (son adımda kayıt açılmadı).

**Kısıt nerede (üç yer, hepsi `backend/modules/harness`, sahibi agent-engineer):**

| Yer | Ne yapıyor |
|---|---|
| `services/run_prepare.py` › `RunPreparation.select_tools`, satır 71: `allow_write=r.write != "deny" and assistant.mcp_write and not assistant.subtasks` | Orkestratörde kök bağlı sistemin (MCP) yazma araçlarını hiç almaz. **Asıl araç süzgeci.** |
| `services/subtask_tool.py` › `scoped_browser`, satır 68–69: `if own is not None and assistant.subtasks: return own.scoped(write=False)` | Orkestratörde kökün tarayıcısı salt okunur. |
| `domain/subtask.py` › `tool_schema`, satır 73–74 (`sub_task` açıklaması): "Yazma işlemleri (kayıt açma, güncelleme, form gönderme) yalnızca alt görevde yapılır: … işi alt göreve ver; onay kartı oradan çıkar." | Modele talimat. Model tek kayıt için alt görev açmıyor, metinle öneri yazıyor (bulgu). |

Ara katman ya da sistem talimatında (`catalog/harness/system.md` v4 › "Değişiklik (yazma)") orkestratöre özgü kısıt
**yok**: talimat genel ("yeni kayıt açmadan önce ara", "onay kartı gösterilir", "yazma aracı yoksa nerede
yapılabildiğini söyle").

**Onay yolu bugün (değişmez):**
- Kanal kararı: `services/agent_runner.py` satır 206–209, `write_mode(channel, assistant_write=own_write, …)` →
  `approve | dry_run | deny`; `own_write = (mcp_write or browser) and slug != DRAFT_SLUG`. `subtasks`'tan bağımsız.
- Araç çağrısı: `ToolRun` → `services/write_gate.py` (`interrupt`, onay kartı, kurum kuralları ADR-049, dört göz
  ADR-085, görev kademesi ADR-086, API `auto` kipi `auto_approved`). Alt görev değil, `subtasks` kapalı asistanın kökü
  bugün bu yoldan yazar (engine yolu 28/28).
- Devam: `agent_runner.py` satır 212–215 kararı `write == "approve"` iken zaten kabul eder; `run_resume.py` satır 60.
- YT3 K9 grup süzgeci: `services/tool_setup.py` › `ToolSetup.mcp_bindings` (çağıranın kullanamadığı bağlantının aracı
  verilmez) — `allow_write`'tan önce, kökte de geçerli.
- Alt görevde yazma: `subtask_tool.py` satır 130–133, `resolver.sub_write(...)` aynı `write_mode`; kapsam
  `domain/subtask.py` › `narrowed` (`connections_write`). Değişmez.

**Kısıtın gerekçesi (ADR'den):** ADR-083 "Kökte yazma aracı yok" — gerekçe metni ADR'de yok; plan
`docs/planlar/AM3.md` › Kararlar: "Sırayı zorlamaz ama 'araştırmadan önce yazma'yı yapı gereği zorlaştırır";
`docs/planlar/AM.md` §3.2: "okuma adımı yazma sistemini yapı gereği erken çağıramaz". Yani gerekçe **kalite (sıra)**,
güvenlik ya da onay değil. Onay her durumda `WriteGate`'te; kökün yazması da aynı kapıdan geçer. "Önce ara" kuralı o
tarihten sonra `system.md`'ye girdi (AM ikinci ölçüm, TL onayı 2026-10-31) ve engine yolu (kök yazar) bu kuralla
28/28.

**Tüketiciler ve metinler (etki haritasının ölçümü aşağıda):** `docs/07-ajan-katmani.md` satır 359; sihirbaz metni
`frontend/src/features/assistants/components/wizard/step-behavior.tsx` satır 199 ve `frontend/src/locales/en/assistants.json`
satır 435; `backend/modules/studio/contract/definition.py` satır 168 yorumu; testler
`backend/tests/modules/harness/test_subtask.py` (244 satır; satır 1 belge dizesi, satır 74
`test_orchestrator_has_no_write_tool_…`).

**Ölçüm yolu:** `evals/engine_bench.py` › `run_scenario` (`Definition(..., mcp_write=True, subtasks=orchestrator)`,
`SKILLS["record"]` `tool_scope=("connections_write",)`); senaryolar `evals/patterns/scenarios.yaml` satır 143
(`yazma-yeni`), 246 (`uzun-tedarikci-tavan`). Bench sahte araçlarının hepsi bağlantı (MCP) aracıdır
(`browser_navigate` dahil); değişiklik gerektirmez.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Kökte onaylı yazma | (a) kendi kodumuz: `subtasks` kapalı kökün bugünkü yolu (`mcp_bindings(allow_write=…)` + `ToolRun` + `WriteGate` `interrupt`); (b) LangChain `HumanInTheLoopMiddleware`; (c) yeni "orkestratör yazma" kodu | (a). §6 madde 0: yol zaten var ve engine yolunda ölçülü. (b) bizim `WriteGate`'in yerine geçer (kurum kuralı, dört göz, kademe yok) — ikinci onay yolu olur, reddedildi. (c) gereksiz. Değişiklik bir koşulun kalkması. |
| Modelin alt görev / doğrudan yazma seçimi | (a) `sub_task` açıklama metni (bugünkü yer); (b) yeni ara katman / araç süzgeci (yazma niyetinde `sub_task`'ı gizle); (c) `system.md`'ye orkestratör paragrafı | (a). Yanlış davranışın kaynağı bu metin; düzeltme aynı yerde. Asistan talimatıyla çelişki (katalog şablonu, K3) de aynı metinde bir cümleyle çözülür. (b) kalıpla niyet okuma — yama şüphesi (§1.1). (c) her asistanın talimatına girer, `subtasks` kapalı asistan da görür; gereksiz. |
| Tarayıcı yazması | bkz. K1 | TL K1: kökte açılmaz (bugünkü gibi alt görevde). |

Yeni bağımlılık yok.

## Etki haritası (§10, ADR-101)

| Değişen ad / davranış | Arama komutu (depo kökünden) | Tüketiciler | Güncelleyen (adım) |
|---|---|---|---|
| `RunPreparation.select_tools` › `allow_write` koşulu (`not assistant.subtasks` kalkar) | `git grep -n "not assistant.subtasks" -- backend` | yalnızca `run_prepare.py:71` | agent-engineer, A1 |
| Davranış "orkestratörde kökte yazma yok" | `git grep -n -i "yazma yalnızca alt görev\|kökte yazma\|yazma izni olan skill\|orkestratörde yazma" -- . ':!docs/planlar' ':!docs/denetim' ':!evals/reports'` | `subtask_tool.py:65` (belge dizesi), `test_subtask.py:1`, `docs/07:359` → A1; `studio/contract/definition.py:168` → A3; `step-behavior.tsx:199`, `locales/en/assistants.json:435` → A4; `docs/adr/README.md:3447` → A0 (ADR eki; metin yerinde kalır, ek düzeltir); `docs/19-ajan-harness.md:194` → **değişmez**, çünkü "yapıldı 2026-10-30" tarihli tarihçe satırı (güncel davranış docs/07'de) | A0, A1, A3, A4 |
| `domain/subtask.py` › `tool_schema` açıklama metni (ad değişmez) | `git grep -n "yalnızca alt görevde\|onay kartı oradan\|subtask_schema" -- backend evals` | `run_prepare.py:19,108` (çağıran; değişmez); metni doğrulayan test yok | agent-engineer, A1 |
| `scoped_browser` | `git grep -n "scoped_browser" -- backend` | `run_prepare.py` (çağıran) — K1 önerisinde kod **değişmez**, yalnızca belge dizesi | agent-engineer, A1 |
| Test `test_orchestrator_has_no_write_tool_subtask_has_scoped_tools_and_clean_context` (yeniden adlanır) | `git grep -n "test_orchestrator_has_no_write_tool" -- backend` | yalnızca kendi dosyası (hafif yol) | agent-engineer, A1 |
| Davranışı yapısal sabitleyen test: kökün araç kümesi (sürüm 3, A1 uygulamasında bulundu) | `git grep -n "bench__jira_create_issue\|not in root" -- backend/tests evals` | `backend/tests/test_eval_patterns.py:208` `test_engine_path_runs_orchestrator_and_counts_proposed_write`: `assert "sub_task" in root and "bench__jira_create_issue" not in root` — yeni davranışta kırmızı. Sürüm 1–2 desenleri kaçırdı, çünkü test davranışı sözcükle ya da değişen adla değil, araç adı kümesiyle (yapısal) sabitliyor; Türkçe metin, `not assistant.subtasks`, `scoped_browser` aramaları ona değmez | test-engineer, A1t |
| Katalog şablonu `catalog/vulnerability-impact-analysis.yaml` (`subtasks: true`; `system_prompt` satır 32–37 son Jira kaydını `jira-issue-management` alt görevine verir) ve şablondan kurulmuş kurum asistanlarının kopyaları | `git grep -n "sub_task" -- catalog`; kopyalar `git grep` ile ölçülemez (aşağıda) | **değişmez** (TL K3, denetmen seçeneği c). Yeni açıklama "tek yazma işinde alt görev açma" derken şablon talimatı yazmayı alt göreve veriyor; çelişkiyi `sub_task` açıklamasındaki öncelik cümlesi çözer: "Asistan talimatı bir yazma işini belirli bir alt göreve veriyorsa talimata uy" (Tasarım 5). İki yol da kökte tek kart verir (alt görev kartı köke taşınır, ADR-054); şablonun davranışı bugünküyle aynı kalır. İzleme: Doğrulama › şablon kontrolü | A1 (açıklama cümlesi) |
| Ölçüm yolu `evals/engine_bench.py`, `evals/patterns` | `git grep -n "subtasks\|connections_write" -- evals` | **değişmez**, çünkü ölçüm aynı tanımla koşar; değişen yalnızca motor | — |

**Saklanan veri:** şablondan kurulmuş asistanların `system_prompt` kopyası veritabanında, studio asistan tanımının
`definition` jsonb alanında (`docs/02-veri-modeli.md` satır 261–263, `template_slug` ile). Bu kopyalar `git grep` ile
ölçülemez ve **değişmez**: göç ya da veri düzeltmesi yok, çünkü çelişki asistanın verisinde değil, motorun her koşuda
ürettiği `sub_task` açıklamasında çözülür; öncelik cümlesi kopyaya da, kurumun kendi yazdığı talimata da aynı biçimde
uygulanır. Asistan tanımının biçimi, `Definition.to_dict` ve parmak izi değişmez (`subtasks` alanı ve anlamı aynı,
yalnızca kökün araç listesi ve açıklama metni değişir). Dinamik ad yok. Mimari harita (`docs/mimari-harita.md`) değişmez: modül, süreç,
akış aynı.

## Tasarım

**Modül:** yalnızca `harness` (§2). Sözleşme (`modules.harness.contract`), docs/02, docs/03, OpenAPI, göç, kısıt
anahtarı yok. Olay yok.

**Davranış (K1 önerisiyle):**
1. `subtasks` açıkken kök, asistanın kendi `mcp_write` ayarı ve kanalın `write_mode` kararıyla bağlı sistem yazma
   araçlarını alır — `subtasks` kapalı kökle aynı. `run_prepare.py:71` koşulu
   `allow_write=r.write != "deny" and assistant.mcp_write` olur. Ortam bölümü (`PromptEnvironment.write_tools`)
   kendiliğinden "Onaylı yazma araçları: …" satırını yazar (`run_prepare.py:96`).
2. Kökün yazması `ToolRun` → `WriteGate` yolundan geçer: `interrupt`, onay kartı, kurum kuralı, dört göz, görev kademesi,
   API `auto` — hepsi bugünkü kod. Yeni onay kodu yok.
3. Alt görev değişmez: kapsamı `connections_write` olan skill'in alt görevi yazmaya devam eder; kart kökte tek kart
   (ADR-054). Kökte yazma ve alt görevde yazmanın aynı koşuda bir arada olması yeni değil: alt asistanlı (`delegates`)
   ve `mcp_write`'lı asistanda bugün de böyle (A2'de security bu noktaya ayrıca bakar).
4. Tarayıcı kökte salt okunur kalır (K1); tarayıcıda form doldurma çok adımlı iş, alt görevde.
5. `sub_task` açıklaması (öneri metni, A1'de ince ayar sahibinde):
   > İşin bir parçasını ayrı, temiz bağlamlı bir alt ajana yaptırır; sonucu tipli döner. Farklı araç gerektiren büyük
   > adımlar, bağımsız toplama işleri ve bağlamı şişirecek büyük okumalar için kullan. İstek belirsizse (kapsam, hedef
   > ya da alıcı belli değilse) alt görev açma, önce kullanıcıya sor. Bağlı sistemde tek yazma işi (kayıt açma,
   > güncelleme, yorum, e-posta) için alt görev açma: yazma aracın varsa kendin çağır, onay kartı çıkar; kullanıcıdan
   > metinle onay isteme. Tarayıcıda form doldurma gibi çok adımlı yazmaları alt göreve ver. Asistan talimatı bir
   > yazma işini belirli bir alt göreve (skill) veriyorsa talimata uy. Skill'ler: …

   Son cümle (TL K3) asistan talimatıyla araç açıklaması arasındaki çelişkiyi çözer: talimat katmanı asistana
   özgüdür ve açıkça istediği yol geçerlidir; talimat bir şey demiyorsa kök tek yazma işini kendisi yapar.

   Metin statiktir; kanalda yazma kapalıysa kökte yazma aracı yoktur ve `system.md` "yazma araçları bu kanalda yoksa"
   kuralı geçerlidir (bugünkü davranış).

**Yama değildir, çünkü** yeni kural, kalıp ya da düzeltme katmanı eklenmiyor; AM3'te konan bir yapı kısıtı kaldırılıyor
ve kök, `subtasks` kapalı asistanın zaten kullandığı yazma yolunu kullanıyor. Modele giden metin, yanlış davranışı
üreten cümlenin kendisi değiştirilerek düzeltiliyor.

**Gerekçe bozuluyor mu:** ADR-083 kısıtının gerekçesi sıra ("araştırmadan önce yazma"yı yapı gereği zorlaştırmak).
Değişiklik bu yapısal korumayı kaldırır; yerine `system.md` "yeni kayıt açmadan önce ara" kuralı ve onay kartı kalır —
engine yolu bu ikisiyle 28/28. Güvenlik (kanal izni, grup süzgeci, kurum kuralları, dört göz) ve onay değişmezi
bozulmaz: hepsi `WriteGate` / `mcp_bindings`'te ve köke de uygulanır. Ölçümde orchestrator yolunda "okumadan yazma"
yasak örüntüsü artarsa (senaryo `check`'leri) geri dönüş koşulu budur (ADR eki).

**Dosya listesi:** `backend/modules/harness/services/run_prepare.py`, `backend/modules/harness/domain/subtask.py`,
`backend/modules/harness/services/subtask_tool.py` (yalnızca belge dizesi),
`backend/tests/modules/harness/test_subtask.py`, `docs/07-ajan-katmani.md`,
`backend/modules/studio/contract/definition.py` (yalnızca yorum),
`frontend/src/features/assistants/components/wizard/step-behavior.tsx`, `frontend/src/locales/en/assistants.json`,
`docs/adr/README.md` (ADR-083 eki).

## Adımlar (adım başı commit)

**A0 — ADR-083 eki (yönetici, TL onaylı commit).** Taslak aşağıda (§ Anayasa / ADR etkisi). Kod commit'lerinden önce
yürürlüğe girer (K2). A0, A2'den önce yürürlükte olduğundan: security vetosu tasarımı değiştirirse ek, yeni plan
sürümüyle birlikte düzeltilir. Yalnızca ADR değiştiren commit: `TL onayı:` satırı, `Denetim:` istemez.

**A1 — Kökte bağlı sistem yazması (agent-engineer).** Dosyalar: `run_prepare.py` (satır 71 koşulu),
`domain/subtask.py` (`tool_schema` açıklaması), `subtask_tool.py` (`scoped_browser` belge dizesi: "orkestratörde
tarayıcı yazması yok"), `test_subtask.py`, `docs/07-ajan-katmani.md` satır 359 ("Yazma: kök, asistanın onaylı yazma
araçlarını kanal izniyle alır ve tek yazma işini kendisi yapar; tarayıcı yazması ve büyük yazma işleri kapsamı yazma
içeren alt görevde; onay her durumda `WriteGate`'te, kökte tek kart (ADR-054, ADR-083 eki)").
- **Test (§9, birim, `test_subtask.py`):**
  - `test_orchestrator_has_no_write_tool_…` → `test_orchestrator_root_has_write_tool_and_subtask_keeps_scope`: kökte
    `sub_task` **ve** `jira__createJiraIssue` var; alt görevin kapsamı ve temiz bağlamı aynı.
  - Yeni: kök yazma aracını doğrudan çağırır → `pending_action.tool == "createJiraIssue"`, `steps[0].tool` yazma aracı
    (alt görev değil), onay ile devam eder ve yazma bir kez çalışır (mevcut `test_approval_resumes_inside_subtask_…`
    deseni, sahte `Client` çağrı sayısı).
  - Yeni: yazma izni olmayan kanalda (API, `api_write="off"`) orkestratör kökü yazma aracı almaz (kanal kararı köke
    uygulanır).
  - Yeni: orkestratör kökünün tarayıcısı salt okunur kalır (`scoped_browser`, K1).
  - Yeni (denetmen önerisi): kök yazma aracı ve kapsamı yazma içeren `sub_task` aynı turda çağrılır → tek
    `pending_action`; öteki çağrı öneri hakkı dolu iletisini alır ("Bu cevapta zaten onay bekleyen bir işlem var…",
    `write_gate.py` `approvals.claimed`). ADR-054 "kökte tek kart" orkestratör kökü için testle sabitlenir.
  - Yeni: `sub_task` açıklaması asistan talimatına öncelik cümlesini taşır (`tool_schema` çıktısında; tek satır
    denetim, metnin tamamı sabitlenmez).
  - Değişmeden geçmeli: `test_read_skill_cannot_write_…`, `test_write_in_subtask_stops_at_root_card_…`,
    `test_approval_resumes_inside_subtask_…`, `test_setting_off_changes_nothing`.
  - Dosya belge dizesi (satır 1) güncellenir. Dosya ≈ 300 satır; 300'ü aşarsa yeni testler `test_subtask_write.py`'ye (aynı sahip) alınır.
- **Uygulama sapmaları (sürüm 3'te işlendi):** (1) öncelik cümlesi `domain/subtask.py`'de modül değişmezi
  `INSTRUCTION_FIRST` olarak durur, `tool_schema` açıklaması onu ekler; açıklama testi bu değişmezin metinde
  bulunduğunu denetler. Yalnızca tanımlandığı dosyada ve testinde kullanılan yeni ad, tüketicisi yok
  (`git grep -n "INSTRUCTION_FIRST" -- backend`). (2) Yeni testler planın 300 satır koşuluyla
  `backend/tests/modules/harness/test_subtask_write.py`'ye ayrıldı (sahip agent-engineer, modül testi);
  `test_subtask.py`'de yeniden adlanan test ve belge dizesi kalır.
- **Hedefli koşu:** `cd backend && uv run pytest -q tests/modules/harness tests/contracts/harness
  tests/test_architecture.py tests/test_modules.py tests/test_eval_patterns.py tests/test_evals_import.py`; ruff.
- **Danış / onay:** security (A2) — commit başına veto onayı.
- **Commit koşulu:** A1 commit'i hedefli koşu (yukarıda, `tests/test_eval_patterns.py` dahil) yeşil olmadan
  atılmaz; bu yüzden A1t ile birlikte girer (aşağıda).

**A1t — Ölçüm yolu testinin beklentisi (test-engineer).** Dosya: `backend/tests/test_eval_patterns.py` satır 208
(sahibi test-engineer, `backend/tests` kök `test_*.py`). Değişiklik: `assert {"sub_task", "bench__jira_create_issue"}
<= root` (kökte alt görev **ve** yazma aracı); testin geri kalanı değişmez. Davranış değişmez, yalnızca beklenti
yeni davranışa geçer. Test: `cd backend && uv run pytest -q tests/test_eval_patterns.py`.
**Sıra / sahiplik:** A1t tek başına HEAD'de kırmızıdır (kök henüz yazma aracı almıyor), A1 de A1t olmadan kırmızıdır;
ikisi aynı commit'e girer. Kapalı listede olmadığı için (team-workflow › Kaynağa bağlı dosyalar) bu, TL'nin yazılı
kararıyla tek seferlik istisnadır: A1 commit'inde `TL istisnası: <tarih> — "<söz>" — backend/tests/test_eval_patterns.py
(sahip: test-engineer, danışıldı; kayıt docs/denetim/<kayıt>.md)` (ADR-098 ek 5 madde 4). Satırı test-engineer yazar ya
da onaylar; agent-engineer commit'e alır. İstisna verilmezse sıra: A1t önce yalnızca olumsuz koşulu kaldırır
(`assert "sub_task" in root`, HEAD'de yeşil) → A1 → A1t' kümeyi sıkılaştırır (`<=`); bir commit fazla.

**A2 — Security incelemesi (security, veto alanı: yazma aracı, §11).** A1 commit'ini okur; kod yazmaz. Bakılacaklar:
kökte yazma yalnızca `write_mode` `approve`/`dry_run` iken; API `off` ve gömmede kökte yazma aracı yok; görev
kademesi ve API `auto` kökte de `WriteGate`'ten; dört göz ve kurum kuralı kökte uygulanıyor; YT3 grup süzgeci kökte;
aynı koşuda kök yazması + alt görev yazması (iki `interrupt`, tek kart, devamda sıra); taslak (`DRAFT_SLUG`) asistanda
kökte yazma yok; kökte güvenilmez içerik (tarayıcı okuması, ek, araç sonucu) ile yazma aracı artık aynı bağlamda —
otomatik onay kiplerinde (API `auto`, görev kademesi 3–4) risk `subtasks` kapalı asistandakiyle aynı mı (yeni risk
sınıfı olmadığı kayıtta açıkça yazılsın). Karar `docs/denetim/2026-12-xx-ky-security-veto.md` (yönetici, metni değiştirmeden). Kayıtta `Veto: YOK`
çıkmadan A3 / A4 commit'lenmez; veto varsa düzeltme A1'in sahibine, plan sürümü artar.

**A3 — Sözleşme yorumu (platform-engineer).** `backend/modules/studio/contract/definition.py` satır 168 yorumu:
"yazma yalnızca alt görevde" → "kök tek yazma işini kendisi yapar, büyük işleri alt göreve böler". Davranışsız.
Test: `cd backend && uv run pytest -q tests/contracts/studio tests/test_architecture.py`; ruff. Yazımı A1 ile paralel
olabilir (ayrı dosya, aynı aşama); **commit'i A2 kaydında `Veto: YOK` çıktıktan sonra**.

**A4 — Sihirbaz metni (frontend-engineer).** `step-behavior.tsx` satır 199 metni ve `locales/en/assistants.json`
karşılığı. Öneri: "Çok adımlı işte büyük parçaları ayrı alt ajanlara verir; her alt ajan yalnızca skill'inin izin
verdiği araçları görür. Tek kayıt açma gibi yazma işlerini asistan kendisi yapar; her yazma onay ister." (EN:
"In multi-step work, large parts go to separate sub-agents that see only the tools their skill allows. Single write
actions such as creating a ticket are done by the assistant itself; every write asks for approval.") Test:
`cd frontend && npx vitest run src/i18n-keys.test.ts src/features/assistants && npx tsc -b --noEmit && npx prettier
--check src e2e && npm run lint`. Görsel doğrulama: sihirbaz › Davranış, ekran görüntüsü (kısa). Yazımı A1 ile paralel olabilir; **commit'i A2
kaydında `Veto: YOK` çıktıktan sonra**.

**Hat sonu:** reviewer toplu inceleme (A1, A3, A4); teslim kapısı (auditor); push TL isteyince.

| Adım | Sahip | Danış / onay |
|---|---|---|
| A0 | yönetici (TL onaylı commit) | denetmen tasarım kapısında taslağı okur (K2) |
| A1 | agent-engineer | security (A2) |
| A1t | test-engineer (A1 commit'ine TL istisnasıyla) | agent-engineer |
| A2 | security | — |
| A3 | platform-engineer | agent-engineer |
| A4 | frontend-engineer | — |

## Anayasa / ADR etkisi

Anayasa: yok. **ADR-083 eki (taslak):**

> **Ek (2026-12-xx, KY — `docs/planlar/KY.md`).** "Kökte yazma aracı yok" kararı daraltıldı: `subtasks` açıkken kök,
> asistanın onaylı yazma araçlarını (bağlı sistem, ADR-040) kanalın izin kararıyla (ADR-044) alır ve tek yazma işini
> (kayıt açma, güncelleme, yorum, e-posta) kendisi yapar; onay `WriteGate`'te, kökte tek kart (ADR-054) — `subtasks`
> kapalı asistanla aynı yol. Asistan talimatı bir yazma işini belirli bir alt göreve veriyorsa talimat geçerlidir
> (`sub_task` açıklamasında öncelik cümlesi; ör. katalog şablonu `vulnerability-impact-analysis`). Alt görev büyük, farklı araç gerektiren ve bağımsız toplama işleri içindir; kapsamı yazma
> içeren alt görev yazmaya devam eder. Tarayıcıda yazma kökte kapalı kalır (çok adımlı iş, alt görevde).
> **Gerekçe.** Kısıtın amacı sıraydı ("araştırmadan önce yazma"yı yapı gereği zorlaştırmak), güvenlik değil. Ölçüm
> (2026-12-02, `hisar-qwen3.8-27b`): model tek kayıt için alt görev açmadı, metinle öneri yazdı (`orchestrator`
> `yazma-yeni` 0/2; `engine` 28/28). Sıra `system.md` "önce ara" kuralı ve onay kartıyla korunur.
> **Reddedilen.** Tarayıcı yazmasını da köke açmak (TL K1: çok adımlı, ortak oturumlu iş; alt görevde kalır);
> LangChain `HumanInTheLoopMiddleware` ile ikinci onay yolu (`WriteGate`'in kurum kuralı, dört göz ve görev kademesi
> onda yok; iki onay yolu ayrışır); yazma niyetinde `sub_task`'ı gizleyen ara katman (kalıpla niyet okuma);
> `system.md`'ye orkestratör paragrafı (her asistana girer); katalog şablonunun talimatını değiştirmek (kurumdaki
> kopyalar eski kalır, öncelik cümlesi ikisini de kapsar).
> **Geri dönüş koşulu.** Orchestrator yolunda okumadan yazma ya da mükerrer kayıt örüntüsü engine yolundan fazla
> çıkarsa yeniden değerlendirilir.

## Doğrulama

- Adım başı hedefli testler (yukarıda); tek tam koşu teslim kapısından önce: `backend-gates` (ruff iki komut,
  `uv run --frozen pytest -q`), `frontend-gates` (`npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`,
  `npx vitest run`), `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına, çıkış koduyla.
- OpenAPI / üretilen tip değişmez (`gen:types` farkı yok).
- **Ölçüm (sunucu, TL, uygulama sonunda; yerelde yok):** `make eval-patterns path=orchestrator r=2 long=0` ve
  `path=engine r=2 long=0`. **Başarı ölçütü:** orchestrator yolunda `yazma-yeni` 2/2 ve `uzun-tedarikci-tavan` 2/2;
  engine yolu 28/28'den gerilemez; orchestrator'da diğer senaryolar düşmez (25/28'in geri kalanı).
- **Şablon kontrolü (sunucu, TL, aynı turda; yerelde yok):** demo kurumundaki, `vulnerability-impact-analysis`
  şablonundan kurulmuş "zafiyet kulesi" asistanıyla portal sohbetinde prova akışı (`docs/demo/sov-bt.md` 6:30–7:30:
  "… Jira'ya cihazları açıklamada yazan tek ana kayıt aç") koşulur. Ölçüt: koşu adımlarında (sohbetteki adım
  ayrıntısı / `metadata.steps`) Jira kaydı `sub_task:jira-issue-management` adımından gelir, tek onay kartı çıkar,
  okumadan yazma yok — bugünkü davranışla aynı. Kök yazarsa (talimata uymazsa) sapma olarak kaydedilir; düzeltme
  açıklama metninde, ayrı plan sürümüyle. Kalırsa düzeltme
  ayrı plan sürümünde (ölçüm sonda, §10).
- E2E yok (TL istemedi).

## TL kararları / soruları

| No | Konu | Karar (2026-12-02) |
|---|---|---|
| K1 | Tarayıcı yazması kökte | "Hayır, yalnızca MCP (Önerilen)"; reddedilen: tarayıcı yazması da kökte (ADR eki Reddedilen) |
| K2 | ADR eki yürürlüğü | "Planla birlikte incelensin (Önerilen)"; reddedilen: ayrı ADR incelemesi turu |
| K3 | Katalog şablonu çelişkisi (denetmen bulgu 1) | "Araç açıklaması çözsün (Önerilen)" = seçenek (c); reddedilenler: (a) şablon değişmez, çelişki açık kalır; (b) şablon metni değişir (platform-engineer, ai-quality veto, kopyalar eski kalır) |

Sürüm 1 soruları (kayıt için):

- **K1 — Tarayıcıda yazma da kökte açılsın mı?** Öneri: hayır; yalnızca bağlı sistem (MCP) yazması kökte açılır.
  Tarayıcıda form doldurma çok adımlı, ortak tarayıcı oturumunu alt görevlerle paylaşan iş; tanımınızdaki "basit
  yazma" (kayıt, güncelleme, e-posta) MCP araçları. Kod: tek koşul. Alternatif: tarayıcı yazması da kökte açılır
  (`scoped_browser`'daki orkestratör satırı kalkar; security incelemesine tarayıcı yazması ve oturum paylaşımı
  eklenir).
- **K2 — ADR-083 eki nasıl yürürlüğe girsin?** Öneri: taslak bu planda; denetmen tasarım kapısında planla birlikte
  okur, onaylanan metni yönetici kod adımlarından önce (A0) TL onaylı commit'ler — tek tur. Alternatif: ayrı ADR
  incelemesi turu (bir kapı turu daha, ≈ yarım saat).

## İzleme

| İstek | Madde |
|---|---|
| "1. seçenekle başla": basit yazmayı ana koşu yapsın, onay kartı ana koşudan | Tasarım 1–2, A1, ADR eki |
| Alt görev büyük / ayrı araç / bağımsız toplama için kalsın | Tasarım 3 ve 5 (açıklama metni), ADR eki |
| Kısıtın yeri ve gerekçesi; gerekçe bozuluyorsa söyle | Bugün › Kısıt nerede, Gerekçe; Tasarım › Gerekçe bozuluyor mu |
| En az kod, önce kendi kodumuz / LangChain | Hazır çözüm notu |
| Onaylı yazma değişmezi korunur | Bugün › Onay yolu; Tasarım 2; A1 testleri; A2 |
| Security incelemesi adımı | A2 |
| ADR-101 etki haritası ve yük notu | Etki haritası; § ADR-101 yük notu |
| Test planı, ölçüm sunucuda TL, başarı ölçütü | A1 testleri, Doğrulama |
| Kapsam dar; b03 tarih hatası dışarıda | İleride |
| K3 "Araç açıklaması çözsün" (2026-12-02) | Tasarım 5, Etki haritası şablon satırı, A1, Doğrulama › şablon kontrolü |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-12-02-ky-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| 1 — katalog şablonu çelişkisi, saklanan veri cümlesi, şablonun izlenmesi | Tasarım 5 (öncelik cümlesi), Etki haritası şablon satırı ve "Saklanan veri", A1 testi, Doğrulama › şablon kontrolü, ADR eki, K3 |
| 2 — A3 / A4 commit'i veto kaydından sonra; A0 ve veto | A0 son cümle, A2, A3, A4 |
| 3 — ADR eki Reddedilen | ADR-083 eki › Reddedilen (tarayıcı yazması, `HumanInTheLoopMiddleware`) |
| Öneri — aynı turda kök yazma + yazma kapsamlı `sub_task` | A1 testi (tek `pending_action`, `claimed` iletisi) |
| Öneri — kökte güvenilmez içerik + yazma aracı | A2 listesi |

## İleride

- b03 senaryosundaki tarih hatası ("12 Aralık 2026 Cumartesi"; takvimde 12 Aralık 2026 Cumartesidir, hata tarihin
  kendisinde ya da bağlamında — ayrı işte ölçülür): bu planın dışında; ayrı iş (ai-quality / agent-engineer).

## ADR-101 yük notu (ET sonrası ilk planlardan)

Etki haritası ölçümü ≈ 10 `git grep` ve ≈ 15 dakika. Yakaladığı ve görev özetinde olmayan tüketiciler: sihirbaz metni
ve İngilizce çevirisi (frontend-engineer, ayrı adım A4), studio sözleşmesindeki yorum (platform-engineer, A3),
`subtask_tool.py` belge dizesi; "değişmez" kararı gerekçeli üç yer (docs/19 tarihçe satırı, katalog şablonu, ölçüm
yolu). Ölçmeden yazılsaydı sihirbaz kullanıcıya yanlış davranışı anlatmaya devam edecekti.
**Yakalanmayan tüketici: 1, yapısal test sabitlemesi** (`backend/tests/test_eval_patterns.py:208`, araç adı kümesiyle
sabitlenen davranış; plan desenleri sözcük ve ad aradı). A1'in hedefli koşusu yakaladı, uygulayıcı ADR-101 gereği
durdu; maliyet bir plan sürümü (sürüm 3). Ders: davranış değişikliğinde, değişen davranışı kuran araç / alan adlarıyla
(burada yazma aracı adı ve `not in`) test dizinlerinde ayrıca aranır.
