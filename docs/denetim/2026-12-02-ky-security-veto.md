Veto: YOK

**Kayıt satırı:** `Veto: YOK` — a195aa73 tek bir koşulu kaldırıyor: `run_prepare.py:71`'de `allow_write`'tan `and not assistant.subtasks` düştü. Bundan sonra orkestratör kökü, `subtasks` kapalı kökle aynı yoldan geçiyor: `mcp_bindings`, sonra `ToolRules`, sonra `WriteGate`. Yeni bir onay yolu, otomatik onay kipi ya da izin girdisi eklenmedi. Tarayıcı kodu değişmedi; değişen tek şey belge dizesi. Yeni bir risk sınıfı açılmıyor (gerekçe aşağıda, madde 7).

Kararım kodun okunmasına dayanıyor; yeni testlerin geçmesi kanıtım değil.

## A2 listesi, madde madde

1. **Kökte yazma yalnızca `approve` / `dry_run` iken; API `off` ve gömmede kökte yazma aracı yok.**
   - `allow_write = r.write != "deny" and assistant.mcp_write` (`run_prepare.py:71`).
   - `r.write`, `agent_runner.py:206-209`'da `write_mode` ile bulunuyor. `policy.decide` API'de `api_write ∉ {approve, auto}` ise, gömmede `embed_write` kapalıysa, onaylayacak özne yoksa `deny` döner (`domain/policy.py:46-62`).
   - Yazma araçları `mcp_bindings` içinde `if write and not allow_write: continue` satırında atılıyor (`tool_setup.py:196-197`). Bu süzgeç `search_tools` yedeğinden önce çalışıyor, yani yedekte de yazma aracı yok.
   - Kanıt: `test_channel_without_write_gives_root_no_write_tool`.
   - `mcp_write` kapalıyken aynı birleşik koşul `False` olur. `subtasks` dalı artık yok; aynı satır `test_mcp_write.py:234` parametresiyle de deneniyor.

2. **Görev kademesi ve API `auto` kökte de `WriteGate`'ten.**
   - `tool_layers.py:16-17` her koşuda `ToolRules` ve `WriteGate`'i kuruyor; `subtasks` koşulu yok.
   - `WriteGate.awrap_tool_call` (`write_gate.py:83-118`) sırası: önce `dry_run`, sonra `_task_auto` (`task_auto`: yalnızca TASK kanalı, kullanıcı kimlikli bağlantı, kademe 4 ya da kademe 3 + `auto` kuralı; bütçe ve tekrar koruması), sonra `auto_approved` (API `auto` + yöneticinin seçtiği araç, `record_auto` ile denetime yazılır), en son `_await_approval`.
   - `confirmed` aracı yalnızca kapıdan geçen çağrıda kullanılıyor.

3. **Dört göz ve kurum kuralı kökte uygulanıyor.**
   - `ToolRules.awrap_tool_call` (`tool_middleware.py:271-300`) `evaluate_rules(..., run.assistant.slug, ctx.channel, write=binding.write)` çağırıyor. `deny` olursa çağrı çalışmıyor; `approve` / `second` olursa çağrı `forced` sayılıyor, yani otomatik yol kapanıyor.
   - Dört göz `self._rules.second[raw_id]`'den geliyor; kökte `prefix` boş, `raw_id` doğrudan çağrı kimliği.
   - Düzenlenen argüman `_denied` ile yeniden denetleniyor.

4. **YT3 grup süzgeci kökte.** `mcp_bindings` çağıranın kullanamadığı bağlantıyı (`caller.may_use(s.allowed_groups)`) modele de yedeğe de vermiyor (`tool_setup.py:170-171`). Kod değişmedi; kök de aynı fonksiyondan geçiyor.

5. **Aynı turda kök yazması ile alt görev yazması tek öneri veriyor.**
   - Alt görevin `ApprovalScope`'u kökün `approvals.claimed` listesini paylaşıyor (`subtask_tool.py:137-138`).
   - `_await_approval` listeyi `await`'ten önce denetleyip ekliyor (`write_gate.py:207-212`). Böylece paralel çağrıda ilk gelen kartı alıyor, öteki "Bu cevapta zaten onay bekleyen bir işlem var…" iletisini alıyor.
   - Kanıt: `test_root_write_and_writing_subtask_in_same_turn_make_one_card` (`pending.proposed == 1`, kart kökün çağrısından, alt görevin cevabında ret iletisi).
   - Aynı tasarımda ikinci bir `interrupt` doğmuyor; ikinci yazma ancak sonraki turda yeni kartla önerilebilir.

6. **Taslak (`DRAFT_SLUG`) asistanda kökte yazma yok.** `own_write = (...) and assistant.slug != DRAFT_SLUG` (`agent_runner.py:206`). Bunun sonucu `write == "deny"`, o da `allow_write = False`.

7. **Kökte güvenilmez içerik ile yazma aracı aynı bağlamda; risk `subtasks` kapalı asistandakiyle aynı mı?** Evet, aynı.
   - `subtasks` kapalı ve `mcp_write` açık asistanın kökü bugün de tarayıcı okumasını, eki (yalnızca portal), RAG'ı ve araç sonucunu yazma araçlarıyla aynı bağlamda görüyor. API `auto` ve görev kademesi 3–4'te onaysız yazabiliyor.
   - Değişiklikten önce de `subtasks` açık asistanda güvenilmez içerikten yazmaya giden bir yol vardı. Kök, alt görev çıktısını görüp `connections_write` kapsamlı alt görev açabiliyordu. O alt görev `sub_write` ile aynı kanal ve kademe kararını alıyor (`api_write` kapsamla taşınıyor, `narrowed`), yani otomatik kiplerde de yazıyordu.
   - Kökün yazması aynı denetimlerden geçiyor: kurum kuralı, dört göz, kademe bütçesi, tekrar koruması, `auto` araç listesi, denetim kaydı.
   - Gerçek fark: yazma skill'i olmayan, `subtasks` + `mcp_write` açık asistan eskiden hiç yazamıyordu, artık kökte yazabilir. Bu, yöneticinin açtığı "Onaylı yazma" ayarının `subtasks` kapalıdaki anlamına dönmesi; yeni bir sınıf değil (aşağıda DÜŞÜK-1).

8. **Tarayıcı yazması kökte kapalı.**
   - `scoped_browser` (`subtask_tool.py:64-71`) kökte (`shared is None`, `assistant.subtasks`) `own.scoped(write=False)` döndürüyor. Gövde değişmedi.
   - `r.web_write`, kısıtlanmış görünümün `tools()` çıktısından hesaplanıyor (`run_prepare.py:85`).
   - Alt göreve yazmalı tarayıcı yalnızca `browser_write` kapsamıyla gidiyor (`shared.browser_write`).
   - Kanıt: `test_orchestrator_root_browser_stays_read_only`.

## Bulgular (önem sırasıyla)

KRİTİK ve YÜKSEK bulgu yok. ORTA bulgu yok.

```text
[DÜŞÜK] Var olan asistanlarda yetenek genişlemesi dağıtımla birlikte gelir
Dosya: backend/modules/harness/services/run_prepare.py:71
Sorun: `subtasks` + `mcp_write` açık olup yazma kapsamlı skill'i olmayan kurum asistanları dağıtımdan sonra kökte
yazma aracı alır. API'de `api_write=auto` ve `api_auto_tools` seçiliyse ya da görev kademesi 3–4 ise bu yazma onaysız
çalışabilir. Davranış ADR-083 ekinde ve §7.8'e uygun (onay ve otomatik kip yöneticinin ayarı), ama bugün o asistan
fiilen yazamıyordu.
Çözüm: Kod değişikliği gerekmez. Sürüm notunda ya da sunucu dağıtım notunda belirtilsin. İsteğe bağlı: dağıtımdan önce
`subtasks AND mcp_write AND (api_write='auto' OR görev kademesi>=3)` asistanları sayılsın (salt okunur sorgu, TL).
```

```text
[DÜŞÜK] Aynı turdaki çift yazmada onaydan sonraki devam testle sabitlenmemiş
Dosya: backend/tests/modules/harness/test_subtask_write.py:57-71
Sorun: Plan A2 "devamda sıra" maddesini istiyor. Test ilk geçişi (tek kart) sabitliyor; kart onaylandıktan sonra
aynı süper adımdaki biten `sub_task`'ın yeniden çalışmadığı ve yazmanın bir kez yürüdüğü denenmiyor. Mekanizma
LangGraph'ın süper adım devamı ve `resuming` bayrağı; alt asistan yolunda (ADR-054) bugün de aynı, güvenlik açığı
görmedim.
Çözüm: İsteğe bağlı ek test: aynı senaryoda kartı onayla, `client.calls`'ın tek kayıt olduğunu ve alt görev modelinin
yeniden çağrılmadığını doğrula (agent-engineer).
```

## Koşulan testler

- `cd backend && uv run --frozen pytest -q tests/modules/harness tests/test_eval_patterns.py` → çıkış kodu 0, `505 passed in 11.97s` (`set -o pipefail`, çıktı dosyaya yazılıp okundu).
- Başka rolün koşusu: A1 commit iletisi ve planın commit koşuluna göre agent-engineer hedefli koşuyu yeşil bildirdi; ayrıntısını görmedim.

## Doğrulanamayan risk

- Kökte güvenilmez içerikten gelen istem enjeksiyonu otomatik kiplerde (API `auto`, görev 3–4) onaysız yazmaya dönüşebilir. Bu, `subtasks` kapalı asistanla aynı ve önceden var olan bir risk; denetimi kurum kuralı, `auto` araç listesi, kademe bütçesi ve tekrar koruması. Bu değişiklik riski büyütmüyor ama gidermiyor da. Modelin "önce ara" kuralına uyumu ölçümle izlenecek (ADR-083 eki, geri dönüş koşulu).
- Paralel çağrıda `claimed` yarışının güvenliği, `ToolNode` çağrılarının tek olay döngüsünde çalışmasına dayanıyor. Kod yorumu ve test bunu gösteriyor; çok süreçli bir yürütmede denemedim.

## İlgili dosyalar

- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_prepare.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/write_gate.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/tool_middleware.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/tool_setup.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/subtask_tool.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/policy.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/subtask.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/agent_runner.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_subtask_write.py

Kod ya da dosya değiştirmedim. Kaydı plan metnine göre yönetici `docs/denetim/2026-12-02-ky-security-veto.md` adıyla yazar. `Veto: YOK` kaydı commit'lendikten sonra A3 ve A4 commit'lenebilir.
