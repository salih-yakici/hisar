PLAN SÜRÜMÜ: `c46d45e63646096e98d18d1310fc2dc5356ef863` — `docs/planlar/KY.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Tasarım doğru. Tek koşul kalkıyor; kök, `subtasks` kapalı asistanın zaten kullandığı `mcp_bindings(allow_write)` → `ToolRun` → `WriteGate` yolundan yazıyor. §7.8 onaylı yazma değişmezi korunuyor, ADR-083 kısıtının gerekçesi (sıra, güvenlik değil) birincil kaynakta doğrulandı. Yama yok. Kod izni için üç şart var: etki haritasında katalog şablonuyla doğacak talimat çelişkisi gerekçesiz geçilmiş, A3/A4 adım sırası veto adımıyla çelişiyor, ADR ekinin "Reddedilen" kısmı eksik.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Etki haritası, ADR-101; §4.2.12 kalıcı ad / saklanan veri cümlesi] `docs/planlar/KY.md` Etki haritası, "Katalog şablonu `catalog/vulnerability-impact-analysis.yaml`" satırı — satır "değişmez, çünkü alt görevde yazma kalır; şablon bugünkü gibi çalışır" diyor. Bu gerekçe eksik.
   Kanıt: şablonda `subtasks: true` var. `system_prompt` işi `sub_task` ile sıraya koyuyor: "3. İstenirse … en son "jira-issue-management" (kayıt)" (`catalog/vulnerability-impact-analysis.yaml:32-37`). Plandaki yeni `sub_task` açıklaması ise "Bağlı sistemde tek yazma işi (kayıt açma, …) için alt görev açma: yazma aracın varsa kendin çağır" diyor. Şablonun son adımı tam olarak tek bir Jira kaydı. Değişiklikten sonra model, asistan talimatıyla araç açıklamasında birbirine ters iki yönerge görecek.
   Ayrıca şablondan kurulmuş kurum asistanları bu `system_prompt`'un kopyasını veritabanında taşıyor. Bu, `git grep` ile ölçülemeyen saklanan veri. Plan ise "Saklanan veri ya da dinamik ad yok" diyor.
   Ölçüm yolu (`evals/engine_bench.py`, kendi `Definition`'ı) bu şablonu ölçmüyor. Şablon demo şovunda kullanılan asistanlardan biri ("zafiyet kulesi", `docs/demo/sov-bt.md:60`).
   Düzeltme: plan bu tüketici için açık karar yazsın. Seçenekler:
   (a) Şablon değişmez. Gerekçe: talimat katmanında asistan talimatı araç açıklamasından önce gelir; iki yol da kökte tek kart verir. Kurumdaki kopyalar için de aynı cümle yazılır.
   (b) Şablonun 3. adım metni değişir. Sahibi platform-engineer'dır, ai-quality veto alanındadır; ayrı adım ve set/eşik notu gerekir.
   (c) `sub_task` açıklamasına çelişkiyi çözen bir cümle eklenir.
   Hangisi seçilirse seçilsin, saklanan veri cümlesi düzeltilsin ve başarı ölçütünde bu şablonun davranışının nasıl izleneceği yazılsın.

2. [ANAYASA §11 Veto (security: yazma aracı), §10 adım 7; team-workflow › Akış 7] `docs/planlar/KY.md` A2 ve A3 / A4 — adım sırası kendi içinde çelişiyor. A2 "Veto varsa A3/A4 başlamaz" diyor; A3 ve A4 ise "A1 ile paralel olabilir" diyor. Paralel başlayan A3/A4 commit'leri veto kararından önce düşebilir.
   Kanıt: plandaki iki cümle aynı belgede birbirini dışlıyor.
   Düzeltme: A3/A4'ün commit'i A2 kaydında `Veto: YOK` çıktıktan sonra atılsın, bu açıkça yazılsın. Paralellik yalnızca yazım için kalabilir. A0 ADR eki A2'den önce yürürlüğe giriyor; veto tasarımı değiştirirse ADR ekinin yeni plan sürümüyle birlikte düzeltileceği de bir cümleyle yazılsın.

3. [ANAYASA §10 › ADR gerekenler: "yazma yetkili araç … Biçim: karar, gerekçe, reddedilenler, geri dönüş koşulu"] `docs/planlar/KY.md` § Anayasa / ADR etkisi, ADR-083 eki taslağı — "Reddedilen" kısmında yalnızca ara katman ve `system.md` paragrafı var. TL'nin K1'de reddettiği seçenek, yani tarayıcı yazmasını da köke açmak, ADR'de yok. Ek, kökte yazma yetkisinin sınırını çiziyor; reddedilen sınır genişletmesi kayda geçmezse ileride gerekçesiz yeniden açılabilir.
   Düzeltme: Reddedilen'e "tarayıcı yazmasını köke açmak (K1: çok adımlı, ortak oturumlu iş; alt görevde kalır)" eklensin. İsteğe bağlı olarak "LangChain `HumanInTheLoopMiddleware` ile ikinci onay yolu" da eklenebilir.

Doğrulananlar (karar etkilemez, kayıt için):
- §1.1 / §6: `run_prepare.py:71` koşulu ve `scoped_browser` (`subtask_tool.py:64-70`) plandaki gibi. `subtasks` dışındaki yazma yolu `WriteGate` (`write_gate.py`). Tek öneri hakkı `approvals.claimed` (`write_gate.py:208-212`) ile kök ve alt görev arasında paylaşılıyor (`subtask_tool.py:130-131`). Kök ile alt görevin aynı koşuda yazması yeni bir mekanizma gerektirmiyor. "Yama değildir" gerekçesi doğru.
- ADR-083 gerekçesi: ADR metninde gerekçe yok (`docs/adr/README.md:3446-3449`). `docs/planlar/AM3.md:13-15` ("Sırayı zorlamaz ama 'araştırmadan önce yazma'yı yapı gereği zorlaştırır") ve `docs/planlar/AM.md:208` plandaki gibi.
- §7.8: `mcp_write` varsayılan kapalı. `write_mode` kanal kararı `subtasks`'tan bağımsız (`agent_runner.py:206-209`). YT3 grup süzgeci `allow_write`'tan önce çalışıyor (`tool_setup.py:171-175`). `r.write != "deny"` koşulu korunuyor.
- Etki haritası `git grep` komutları yeniden koşuldu; plandaki liste doğru: `subtask_tool.py:65`, `definition.py:168`, `test_subtask.py:1,74`, `docs/07:359`, `docs/19:194` (tarihçe), `docs/adr/README.md:3447`, `step-behavior.tsx:199`, `locales/en/assistants.json:435`. Sihirbaz metnine başvuran test yok. `subtasks=True` kullanan öteki test `test_delegate_chain.py:158` `mcp_write`'sız, etkilenmez.
- Sahiplik: A1 harness, docs/07 ve harness testleri agent-engineer'da; A3 studio sözleşme yorumu platform-engineer'da; A4 frontend-engineer'da; A0 yönetici + TL. Hepsi doğru. Security veto yeri doğru (§11 tablo, `docs/ANAYASA.md:809`); yalnızca 2. bulgudaki sıra şart.
- §2, §3, §8, §16: tek modül, yeni sözleşme / tablo / göç / olay / bağımlılık yok.
- §9: birim testleri yeterli; E2E yok. Başarı ölçütü ölçülebilir (orchestrator `yazma-yeni` 2/2, `uzun-tedarikci-tavan` 2/2; engine 28/28 gerilemez).

Şartların durumu: önceki kayıt yok.

ÖNERİLER (karar etkilemez):
- A1 testlerine bir senaryo daha: kök yazma aracı ve kapsamı yazma içeren `sub_task` aynı turda çağrılıyor → tek `pending_action`, öteki çağrı öneri hakkı dolu iletisini alıyor (`claimed`). ADR-054'teki "tek kart" iddiası orkestratör kökü için böylece testle sabitlenir; A2'nin yalnızca kod okumasına kalmaz.
- A2 listesine eklenebilir: kökte güvenilmez içerik (tarayıcı okuması, ek) ile yazma aracı artık aynı bağlamda. Bu, otomatik onay kiplerinde (API `auto`, görev kademesi 3) `subtasks` kapalı asistandakiyle aynı mı? Yeni bir risk sınıfı değil, ama veto kaydında açıkça yazılması iyi olur.
- `sub_task` açıklamasındaki skill listesi `jira-issue-management` ("kayıt açmak … istediğinde yükle") gibi tek yazma skill'lerini de alt görev adayı olarak sunuyor. Ölçümde kararsızlık görülürse metin ince ayarı A1 sahibinin alanında.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/KY.md (@ c46d45e6), /Users/salihyakici/Documents/hisar/catalog/vulnerability-impact-analysis.yaml, /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_prepare.py, /Users/salihyakici/Documents/hisar/backend/modules/harness/services/subtask_tool.py, /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/subtask.py, /Users/salihyakici/Documents/hisar/backend/modules/harness/services/write_gate.py, /Users/salihyakici/Documents/hisar/docs/adr/README.md
