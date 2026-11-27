# GS adım 2d + 2e — hedefli kod incelemesi (reviewer, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: çalışma ağacı (commit öncesi), plan `docs/planlar/GS.md` sürüm 5

---

Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok. Dört ORTA bulgu düzeltilmeli ya da TL gerekçesiyle ertelenmeli; ayrıca DÜŞÜK bulgular ve denetmene notlar var.

Kapsam: GS adım 2d + 2e (`docs/planlar/GS.md` sürüm 5, "3. Bilet ve kayıt", "4. Çıkarma, doğrulama, maske", "5. Saklama", adım tablosundaki 2d/2e satırları). Çalışma ağacındaki 25 değişen dosya ve 4 yeni dosya incelendi. `evals/reports/...` ve `hazir-sesler/` dışarıda bırakıldı.

Kendim doğruladıklarım (bulgu değil, kanıt):
- **Gerileme testi HEAD'e bağlı:** HEAD'deki `call_analysis.py`'yi (`git show HEAD:`) ayrı yükleyip aynı TURNS/CHECKS ile sha256 hesapladım: `f30ff4f9…3f88`, testteki `BEFORE_GS` ile aynı. Şemasız görüşmede istem ve şema gerçekten bayt bayt aynı.
- **Tek transaction:** analiz UPDATE'i (`affected`), sonuç INSERT'i ve `JobEvents.publish` aynı `tenant_session` içinde. Olay yalnızca bekleyen analiz bu çağrıyla kapandıysa ve sonuç varsa yayınlanıyor. Yeniden denemede ikinci kayıt ve ikinci olay yok; yayın düşerse hepsi geri alınıyor. Üçü de DB testinde var.
- **Olay ve gizlilik:** olay yalnızca `(tenant_id, call_id)` taşıyor. Yeni bir log noktası yok.
- **Maske atlanamıyor:** yalnızca `ok` durumundaki metin değerine uygulanıyor; geçersiz metin hiç saklanmıyor (değer None). Maske bağlanmamışsa RuntimeError çıkıyor; iş akışı bunu `log.exception` ile kaydedip analizi `call_analysis_error` olarak kapatıyor, sessiz değil.
- **Göç 0114:** RLS + FORCE, `USING` ve `WITH CHECK`, `REVOKE hisar_ro`, `(tenant_id, …)` dizini, aynı kurum içinde FK CASCADE var. Downgrade yazılı ve tur testi geçiyor. `alembic heads` tek baş (0114) gösteriyor.
- **Bilet:** yayınlanmamış asistan bileti zaten 409 ile reddediliyor, bu yüzden `catalog.get` her zaman açık bir int sürümle çağrılıyor.

---

[ORTA] Biletten gelen geçersiz sonuç şeması sessizce düşüyor
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/voice/domain/calls.py:534-543
Sorun: `parse_outcome_schema` `AppError`'ı yakalayıp hiçbir iz bırakmadan None dönüyor. Kurum asistanında sonucu açmış olsa bile (ör. voice-agent ile portal arasında sürüm farkı) hiçbir görüşmede sonuç çıkmaz; log, sayaç ve durum alanı bunu göstermez. Bu §4.2.6 (varsayılanla hatayı örtme) ve review-format › Sessiz hata maddelerine aykırı. Planın "görüşme yine kaydedilir" kuralı korunmalı, ama düşme görünür olmalı.
Çözüm: saf alan fonksiyonu bir ayrım dönsün (ör. `(şema | None, geçersiz_mi)`). `CallRecorder` sınırında içeriksiz bir uyarı yazılsın, ör. `log.warning("voice.call_outcome_schema_invalid", extra={"tenant_id": …})`, ve bunu sabitleyen bir test eklensin.

[ORTA] Saklama işinde iki silme aynı `try` içinde
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/voice/services/call_service.py:140-145
Sorun: `purge_transcripts` ya da kısıt okuması bir kurumda sürekli hata verirse o kurumun `purge_outcomes` adımı hiç koşmaz. Süresi dolan sonuç belgesi her gece saklanmaya devam eder; bu K8 saklama süresine ve KVKK silme yükümlülüğüne aykırı. Hata loglanıyor, ama ikinci adımın atlandığı görünmüyor. Ayrıca `purged` toplamı görüşme ve sonuç sayılarını karıştırıyor; `voice.call_retention` metriği artık tek bir şeyi ölçmüyor.
Çözüm: her adım kendi try/except'i ve kendi olay adıyla koşsun (ör. `voice.call_outcome_retention_failed`). İki ayrı sayı loglansın. Test, transkript silme düşse de sonuç silmenin koştuğunu sabitlesin.

[ORTA] `CallAnalyzer` bağımlılıkları isteğe bağlı, eksikse çalışma anında hata veriyor
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/voice/services/call_service.py:662-668, 698-711
Sorun: `timezones` ve `masker` `None` varsayılanlı; eksikliği ancak şemalı ilk görüşmede RuntimeError olarak ortaya çıkıyor. `CallAnalyzer`'ı yalnızca voice-worker kuruyor (`worker.py:62`), yani isteğe bağlı olmalarının bir gerekçesi yok. Bu §4.2.5 / §4.2.10 tip tasarımına aykırı: eksik bağlama derleme ya da kurulum anında değil, bir müşterinin görüşmesinde patlıyor ve o görüşmenin analizi de kaybolıyor.
Çözüm: iki parametre zorunlu olsun (`TenantTimezones`, `TextMasker`), `_timezone` / `_outcome` içindeki RuntimeError dalları kalksın; testler sahte nesne geçiyor zaten. `PgCallLog(events=None)` voice-service API'sinde gerçekten olmadığı için orada isteğe bağlı kalması doğru.

[ORTA] Yeni kiracı tablosu `TENANT_TABLES` listesinde yok
Dosya: /Users/salihyakici/Documents/hisar/backend/tests/fixtures/db.py:23-32
Sorun: multi-tenancy kontrol listesi yeni tablonun bu listede olmasını istiyor. Liste olmadan `test_app_without_context_sees_zero_rows` ve kendi-kurum testleri `voice_call_outcomes` için koşmuyor. Yeni DB testi başka kurumun okumasını, yazmasını ve `hisar_ro`'yu kapsıyor, ama bağlamsız sıfır satırı kapsamıyor.
Çözüm: listeye `"voice_call_outcomes"` eklensin. Dosyanın sahibi test-engineer; yönetici ona ya da TL istisnasıyla yazdırmalı.

[DÜŞÜK] API testindeki sahte katalog dünyanın iç yapısını okuyor
Dosya: /Users/salihyakici/Documents/hisar/backend/tests/portal_api/api/test_voice_agent_api.py:42-53
Sorun: `self._w.__dict__.get("assistant_versions", {})` ve varsayılansız `next(...)` kullanılıyor; sürüm bulunmazsa StopIteration ile test hatası verir. Gerçek `PgAssistantCatalog` sürüm seçimi bu testte koşmuyor.
Çözüm: sözleşmedeki sahte katalog (`tests/contracts/studio`) varsa o kullanılsın, ya da `world`'ün açık bir erişimcisi eklensin.

[DÜŞÜK] Sonuç INSERT'inin satır yazıp yazmadığı denetlenmiyor
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/voice/adapters/pg_calls.py:330-339
Sorun: `INSERT … SELECT` 0 satır yazsa da olay yayınlanır. Uygulamada olmaz (aynı transaction'da az önce güncellenen satır), ama plan "sonuç yazıldıysa yayımlanır" diyor.
Çözüm: `affected(...)` ile sayı alınsın; 0 ise yayın yapılmasın ya da hata yükseltilsin.

[DÜŞÜK] Saat dilimi boşsa sonuç iz bırakmadan çıkmıyor
Dosya: /Users/salihyakici/Documents/hisar/backend/modules/voice/services/call_service.py:679-680, 706
Sorun: `zone` boş string ise `call_day` None oluyor ve sonuç iz bırakmadan atlanıyor. Kurulum varsayılanı olduğu için düşük olasılık.
Çözüm: boş bölgeyi hata say ya da içeriksiz bir uyarı yaz.

[DÜŞÜK] Biçim
Dosya: /Users/salihyakici/Documents/hisar/backend/apps/voice_service/dependencies.py:160-169; /Users/salihyakici/Documents/hisar/docs/03-api-sozlesmesi.md:1840-1842
Sorun: `build_call_analysis`'ten sonra üç boş satır var; iç `close_client` tanımından sonra boş satır yok. docs/03'e eklenen cümle var olan cümlenin ortasına girdiği için tek satır çok uzun ve okunması zor.
Çözüm: boş satırlar düzeltilsin; docs/03 cümlesi ayrı bir maddeye alınsın.

[DÜŞÜK] Göç: ADD COLUMN ile birlikte CHECK
Dosya: /Users/salihyakici/Documents/hisar/backend/migrations/versions/0114_gs_voice_call_outcomes.py:26-30
Sorun: `voice_calls`'a CHECK'li sütun eklemek kısıtı doğrulamak için tabloyu ACCESS EXCLUSIVE kilit altında tarayabilir. Tablo bugün küçük, risk düşük.
Çözüm: büyümesi bekleniyorsa sütun CHECK'siz eklensin, kısıt `NOT VALID` + `VALIDATE` ile verilsin; ya da gerekçe göç notuna yazılsın.

---

Denetmene (auditor):
- `/Users/salihyakici/Documents/hisar/backend/modules/voice/ports.py` 381 satır oldu: 400'e yakın, 300 bölünme sinyalinin üstünde (§4.2).
- `/Users/salihyakici/Documents/hisar/backend/apps/portal_api/api/voice/agent.py:103-108`: yayın sürümünü okuma ve `enabled` kararı router'da. Plan bu dosyayı adlandırıyor, bilet zaten burada kuruluyordu; ince router kuralına (§4) uygunluk denetmenin takdiri.
- voice `domain/calls.py`, `domain/call_analysis.py` ve `ports.py` artık studio sözleşmesini (`OutcomeSchema`) içe aktarıyor. B2'ye uygun ve mimari testi yeşil; alan katmanının başka modülün sözleşmesine bağlanmasını katman kuralı (§4) açısından değerlendirin.
- `GuardrailTextMasker` bağlamada (`apps/voice_service/dependencies.py`) platform bağdaştırıcılarını (`mask_for_storage`, `load_pack`) kullanıyor. Plan bunu öngörüyor (bağlama katmanı bağdaştırıcıyı içe aktarabilir).

Sahiplik (çalışma ağacından doğrulayamadım; commit'te denetlenmeli):
- `infra/compose.yml` devops'un, `hisar_core/limits/catalog.py` platform-engineer'ın, `frontend/src/lib/limits/labels.ts` ve `frontend/src/locales/en/ops.json` frontend-engineer'ın (2e).
- Kapalı listede yalnızca `infra/limits.toml`'daki yeni kısıt satırı var; onun için commit'te `Bağlı dosya:` satırı gerekir. Diğerleri sahibinin commit'iyle ya da `TL istisnası:` satırıyla girmeli.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/voice tests/contracts/voice tests/db/test_voice_call_outcomes.py tests/portal_api/api/test_voice_agent_api.py tests/test_workflow_wiring.py tests/portal_api/api/test_use_access_api.py tests/db/test_rls.py` → çıkış 1, "394 passed, 3 errors". Üç hata `test_use_access_api.py` kurulumunda `fixture 'client' not found`. Bu değişiklikle ilgisiz bir pytest argüman sırası sorunu: dokunulmamış dosyalarla da aynen çıkıyor (`test_webhooks_api.py tests/test_modules.py test_use_access_api.py` → aynı 3 hata). Dosya tek başına → `test_use_access_api.py test_voice_agent_api.py` → çıkış 0, 8 passed.
- `uv run --frozen pytest -q tests/test_*.py tests/core tests/contracts/studio tests/contracts/platform tests/contracts/harness tests/db/test_rls.py` → çıkış 0, "1208 passed, 11 skipped, 1 deselected". Mimari, modüller, kod standardı, pyright (`test_type_checking`), OpenAPI ve hata kodları bunun içinde.
- `uv run --frozen pytest -q tests/db/test_module_roles.py` → çıkış 0, 7 passed.
- HEAD özeti doğrulama betiği → `f30ff4f9…3f88 True`.
- `cd backend && uv run --frozen ruff check .` → 0; `uv run --frozen alembic heads` → `0114 (head)`.
- `cd infra/voice-agent && uv run --frozen pytest -q tests/test_agent.py` → 0, 31 passed; `uv run --frozen ruff check .` → 0.
- `cd frontend && npx tsc -b --noEmit` → 0; `npx vitest run src/i18n-keys.test.ts src/lib/limits` → 9 passed.
- Koşulmayanlar: backend tam takımı (kural: tam koşu teslimden önce), `ruff check ../evals ../infra`, pip-audit, E2E (istenmedi).

Doğrulanamayan risk:
- Tek transaction'ın bir yan etkisi: DBOS istemcisinin kuyruğa koyması ya da kısa bir DB hatası artık analizin tamamını yeniden denemesiz `call_analysis_error` ile kapatıyor; daha önce bu yalnızca `save_analysis` hatasında oluyordu. Bu adımın yeniden denemesi yalnızca `TransientCallError` için var.
- Asıl model çağrısında (katı şema, null olabilen birleşim, `enum` içinde null) yerel 14B ile göreli tarih yanlış çözüldü; güçlü modelle ölçüm sonda yapılacak (TL kararı).
- Kurum maskeleme kurallarını kapatmışsa metin alanları maskesiz saklanır. Tasarım gereği kurum tercihi, ama security vetosunun "içerik taşıyan yeni tablo" turunda görülmeli.
- voice-worker'da `launch` ile ayrı bir DBOS istemcisinin (`make_client`) birlikte kullanılması sunucuda koşulmadı; zincir testi yalnızca test ortamında koştu.
