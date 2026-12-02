Sonuç: GEÇER

KRİTİK, YÜKSEK ya da ORTA bulgu yok. İki DÜŞÜK bulgu var. Plan dışına çıkan tek şey 5f871f47, aşağıda Sapmalar bölümünde.

Kapsam: a195aa73 (A1 + A1t), 7ae508be (A3), 4c8139c4 (A4), 5f871f47 (A1 testi). Ölçüt: `docs/planlar/KY.md` sürüm 3 @ 322cb9db ve kayıtlar (tasarım-3 UYGUN, tl-karar istisna, security `Veto: YOK`).

**Doğruluk (dosyada kendim baktım)**
- `run_prepare.py:71`: yalnızca `and not assistant.subtasks` düşmüş. `r.write != "deny"` ve `assistant.mcp_write` koşulları yerinde. Alt görevin kapsamı değişmedi: `narrowed`, `subtasks=False` ve skill kapsamıyla yazma iznini ayrıca daraltıyor, alt görev köke dönüşemiyor.
- `scoped_browser`: kod değişmemiş, yalnızca belge dizesi değişmiş. Çocukta `own_browser` zaten yok (yalnız `depth == 0`), bu yüzden `assistant.subtasks` dalı yalnızca kökü etkiliyor. K1'e uygun.
- `sub_task` açıklaması planın Tasarım 5 metniyle birebir aynı. `INSTRUCTION_FIRST` modül sabiti, plandaki sapma (1) olarak kayıtlı. Tüketicisi yalnızca kendi dosyası ve testi.
- Ortam bölümü artık kökte "Onaylı yazma araçları" satırını yazıyor (`run_prepare.py:96`). Test bunu doğruluyor.

**Test kalitesi**
- Davranışı sabitliyorlar. Değişiklik geri alınırsa `test_orchestrator_root_has_write_tool_and_subtask_keeps_scope` ve `test_eval_patterns.py:208` kırmızıya döner. Koşul kanal kararından koparılırsa `test_channel_without_write_gives_root_no_write_tool` kırmızıya döner.
- Sahte nesneler mevcut portları uyguluyor: `Client`, `Pending`, `ScriptedModel`, checkpoint. İç fonksiyon mock'lanmamış.
- Onaydan sonra yazmanın tam bir kez yürüdüğü `client.calls` eşitliğiyle, biten alt görevin yeniden koşmadığı da `len(model.calls) == 4` ve `not model.script` ile ölçülüyor.
- `test_orchestrator_root_browser_stays_read_only` yalnızca saf fonksiyonu sınıyor, `select_tools` bütünleşmesini sınamıyor. Plan bunu öngörüyordu, bulgu yazmadım.

**Metin tutarlılığı**
docs/07, ADR-083 eki, studio yorumu, sihirbaz TR/EN ve `sub_task` açıklaması aynı modeli anlatıyor: bağlı sistemde tek yazmayı kök kendisi yapar, tarayıcı yazması alt görevde, onay `WriteGate`'te ve kökte tek kart. Eski metin kalıntısı için aradım. Kalan iki yer gerekçeli: `docs/19:194` tarihçe satırı (plan: değişmez) ve `docs/adr/README.md:3447` (ek bunu düzeltiyor).

**Dosya listesi**
Planla aynı. Plandaki tek ek dosya `test_subtask_write.py`, sapma (2) olarak kayıtlı. A1t, TL istisnası satırıyla A1 commit'inde.
- `test_subtask.py` 245 satır, `test_subtask_write.py` 101 satır.
- A3 ve A4 commit'leri veto kaydından (514d2472) sonra atılmış, plandaki sıra kuralına uygun.

**Bulgular**

[DÜŞÜK] Sihirbaz metni "her yazma onay kartıyla sorulur" diyor ama otomatik onay kiplerinde kart çıkmıyor
Dosya: frontend/src/features/assistants/components/wizard/step-behavior.tsx:199, frontend/src/locales/en/assistants.json:435
Sorun: API `auto` kipinde ve görev kademesi 3–4'te kart çıkmıyor (`auto_approved`, ADR-086). Aynı adımdaki plan onayı metni bu istisnayı açıkça yazıyor ("Otonom görevlerde (kademe 3–4) sorulmaz"), bu metin yazmıyor. Plandaki öneri metninde de aynı genelleme vardı. Davranış etkisi yok, kullanıcıya eksik bilgi veriyor.
Çözüm: İstenirse "…onay kartıyla sorulur (otonom görevlerde kurum kuralına göre)" gibi bir ek, TR ve EN birlikte. Yazana bırakıldı.

[DÜŞÜK] Tarayıcı yönlendirmesi statik
Dosya: backend/modules/harness/domain/subtask.py:77
Sorun: "Tarayıcıda form doldurma gibi çok adımlı yazmaları alt göreve ver" cümlesi, asistanda tarayıcı ya da `browser_write` kapsamlı skill olmasa da modele gidiyor. Plan metni statik tutmayı bilerek seçti (Tasarım 5). Bu durumda model yazamayan bir alt görev açabilir. `WriteGate` ve kapsam yine engeller, güvenlik etkisi yok.
Çözüm: Ölçümde böyle bir örüntü görülürse cümle koşullu yapılabilir (`when` ile aynı yerde). Şimdilik eylem gerekmez.

**Sapmalar**
- 5f871f47 (`test_same_turn_approval_runs_root_write_once_and_finished_subtask_is_not_rerun`) planın adım listesinde yok. Security DÜŞÜK-2'nin karşılığı olarak, agent-engineer'ın kendi A1 test dosyasına yalnızca test eklemiş. Davranış ve kapsam değişmiyor. Bulgu yazmadım, bilginize.

**Denetmene notlar:** yok.

**Koşulan testler**
- `cd backend && uv run --frozen pytest -q tests/modules/harness tests/contracts/harness tests/contracts/studio tests/test_eval_patterns.py tests/test_architecture.py tests/test_modules.py` → 0; 729 passed, 11 skipped.
- `uv run --frozen ruff check modules/harness modules/studio tests/modules/harness tests/test_eval_patterns.py` → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` (tek başına) → 0; 12 commit denetlendi, 0 sorunlu.
- `cd frontend && npx vitest run src/i18n-keys.test.ts src/features/assistants` → 0; 19 dosya, 61 test geçti.
- `npx prettier --check` (değişen iki dosya) → 0.
- Koşulmadı: tam backend takımı, `npx tsc -b --noEmit`, `npm run lint`, sihirbazın görsel doğrulaması. Tam koşu teslim kapısından önce yapılacak. A4 yalnızca bir metin dizesini ve çevirisini değiştiriyor.

**Doğrulanamayan risk**
- Asıl hedef olan ölçüm `orchestrator` `yazma-yeni` 0/2'nin düzelmesi ve geri dönüş koşulu olan okumadan yazma / mükerrer kayıt örüntüsü yerelde doğrulanamaz. TL'nin sunucuda güçlü modelle koşacağı `make eval-patterns path=orchestrator` ölçümüne bağlı.
- `subtasks` + `mcp_write` açık ama yazma skill'i olmayan mevcut asistanlarda dağıtımla yetenek genişliyor (security DÜŞÜK-1). Sunucu dağıtım notuna girmeli.
- Katalog şablonu `vulnerability-impact-analysis` ve kurumdaki kopyalarında öncelik cümlesinin modelce gerçekten uygulanıp uygulanmadığı ancak sunucudaki şablon kontrolüyle görülür.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_prepare.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/subtask.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/subtask_tool.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_subtask_write.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_subtask.py
- /Users/salihyakici/Documents/hisar/backend/tests/test_eval_patterns.py
- /Users/salihyakici/Documents/hisar/backend/modules/studio/contract/definition.py
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/components/wizard/step-behavior.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/locales/en/assistants.json
- /Users/salihyakici/Documents/hisar/docs/07-ajan-katmani.md
