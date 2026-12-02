PLAN SÜRÜMÜ: `385183b78887ac229e9a690d077875b06a10e54b` — `docs/planlar/AKK.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Önceki kaydın (`docs/denetim/2026-12-02-akk-tasarim.md`) yedi şartının yedisi de plana doğru işlenmiş. Etki haritasındaki yeni tüketicileri kendim `git grep` ile ölçtüm; eksik yok. Tek şart yeni `eval-mode` adımında: plan kipi asistanın taslağından okuyor, oysa ölçüm yayındaki sürüm üzerinden koşuyor. Bu, bulgu 4'ün kapatmaya çalıştığı yanlış etiketi başka bir yoldan geri getirebilir. Şart plana işlenip TL'ye gösterilmeden kod yazılmaz.

BULGULAR (önem sırasıyla):

1. [ANAYASA §4.2.6 (sessiz yanlış kayıt), §1 amaç (K8: "Asistanın tanımından oku")] `eval-mode` kipi taslaktan okuyor, ölçülen ise yayındaki sürüm.
   - Yer: plan Tasarım §4 ve adım 5, `EvalSetupService.mode(actor, template)` "mevcut servis portlarıyla (`assistants.list`)".
   - Sorun: `AssistantDefinitions.list` taslak tanımı döndürür. `/v1/chat/completions` ise yayındaki sürümü koşar (`records.py:38` `published_version`; `test_version` ayrı tutuluyor).
   - Kanıt: `eval_setup_service.py:72–73` yalnızca kurulum anında yayınlıyor (`has_unpublished_changes` ise publish). Kurulumdan sonra portalda kip değiştirilip yayınlanmazsa rapor, koşulmayan kipi yazar.
   - Düzeltme: `mode` kipi yayındaki sürümden okur: `self._publishing.version(actor, a.id, a.published_version).definition.retrieval_mode`. Bu sözleşme yöntemi (`contract/services.py:92`, `AssistantVersion.definition` `records.py:158`) var ve `EvalSetupService` zaten `publishing` alıyor; yeni port gerekmez. Yayında sürüm yoksa çıkış 1. Test planına iki durum eklenir: "taslak kipi ≠ yayındaki kip → yayındaki döner" ve "yayınsız → hata".

2. [ANAYASA §7.4, §9] Anahtarın CLI çıktısına ve loguna düşmediği hiçbir testte doğrulanmıyor.
   - Yer: adım 5 testi.
   - Sorun: Planda yalnızca servis düzeyi `mode` testi var (`test_eval_setup.py`). "Anahtar stdin'den, argümanda / logda değil" iddiası test edilmiyor. `authenticate` hatalarında (`invalid_api_key`, `tenant_not_active`, `gateway_unavailable`) CLI'ın `HATA [kod]: ileti` biçimiyle anahtarı basmadığı da ölçülmüyor.
   - Düzeltme: CLI işlevine birim testi eklenir: stdin'den anahtar okunur, hata yolunda stdout ve stderr anahtarı içermez. Testte kimlik doğrulayıcı sahte olur.

3. [ANAYASA §6 madde 0] Kimlik doğrulama için hangi var olan bağlamanın kullanılacağı planda adıyla yazılmamış.
   - Yer: adım 5 bağlaması, `apps/ops_api/wiring/eval_setup.py`.
   - Sorun: `ApiKeys` yalnızca bir Protocol (`contract/core.py:107`). Tek uygulaması `LiteLLMApiKeys(http, PgTenantGuard(sessions))` (`platform/adapters/litellm_keys.py:22`); bugün agent-service, rag-service ve voice-service bu biçimde kuruyor.
   - Düzeltme: plan bu bağlamayı adıyla yazar. HTTP istemcisinin taban adresi, mevcut `litellm_admin_kwargs` ayarındaki geçit adresi olur. Yeni doğrulama kodu ya da ikinci bir anahtar sorgusu yazılmaz.

Doğrulananlar (sorun yok):
- `RunEventOut` zinciri:
  - Tüketiciler `git grep` ile ölçüldü: `views/schemas.py:212,229`, `usage.py:17,146`, `features/analytics/types.ts:12`, `run-timeline.tsx:8,90`.
  - Şema ops tarafına sızmıyor (`ops-openapi.json` ve `ops-api-types.gen.ts` içinde 0 eşleşme); yalnızca `openapi.json` ve `api-types.gen.ts` değişir, ikisi de Bağlı dosya satırıyla.
  - Belge satırları doğru yerde: docs/03:1246, docs/10:108. Yeni test gerekçesi doğru: `test_run_trace_api.py:21–24` yalnızca dört türü sınıyor.
- ADR-098 ek 3 sırası: madde 2'nin (1). adımı `enumMap` satırıdır. `runEventOutKValues` (`api-types.gen.ts:20027`) hiçbir `enumMap`'te kullanılmıyor; S18a'ya göre `default` dalı olan `switch`'te tanı çıkmaz. Kaynak commit'inde ölçüt (`tsc -b`, `i18n-keys`, `enum-maps`) sağlanıyor. `case "route"` tip `route`'u içermeden yazılırsa TS2678 verir; bu iddia doğru. Kural metnine aykırılık yok: ek 3 burada boş adımla zaten sağlanıyor, istisna değil.
- `test_eval_retrieval.py:311–319` sabitlemesinin kaldırılması §1.1 madde 4 değil. Sabitlediği davranış (TL 2026-11-24 "Etiket yoksa always say") TL'nin K8 kararıyla kalkıyor; §4.2.8 gereği testi de silinir. Yerine kipin zorunlu olduğunu sınayan test planlı.
- `--mode`, `DEFAULT_MODE`, `NO_LABEL_WARNING` tüketicileri planda: `run_eval.py:9,40–41,120,140,156,191`, `README.md:34`, `test_eval_retrieval.py:316–319`. `eval-assistant` tüketicilerinin kullanım biçimi değişmiyor; `.claude/agents/ai-quality.md:33,130` değişmez.
- Makefile: `EVAL_COMPOSE="$(COMPOSE)"` emsali `eval-voice-outcome` (`infra/Makefile:192`). Sahibi devops.
- Sahiplik: `views/schemas.py` ve `apps/ops_api` platform-engineer'da, `infra/` devops'ta, `evals/` ai-quality'de. Sahipler arası zincir (1 → 2) için reviewer önceden planlı (ek 5 madde 2).
- Sıra 1 → 2 → 3 → 4 → 5 → 6 → 7 tutarlı: kaynak önce, docs/03 için 1 → 4 → 5, docs/07 için 3 → 5.
- §8: yeni bağımlılık yok. Göç yok. Dış API alanı yok (ADR-099 madde 1: portal ve ops iç yüzey).

Şartların durumu (önceki kayıt `docs/denetim/2026-12-02-akk-tasarim.md`):

| Şart | Durum | Kanıt |
|---|---|---|
| 1. `route` olayı koşu detayını kırıyor | karşılandı | Yol (b): adım 1'de `RunEventOut.k += "route"`, `search` / `phase` alanları, HTTP testi (routed ve guard), docs/03:1246; adım 2'de `run-timeline.tsx` ve docs/10:108; sıra 1 → 3 |
| 2. "RM adım 10" araması dar | karşılandı | Arama `-- docs backend frontend/src` oldu; `definition.py:53` yorumu adım 5'te |
| 3. `needs_documents` varsayılanı | karşılandı | Anahtar sözcüklü, varsayılansız; `grounded()` → `self.needs_documents`, `run_resume` → `r.needs_documents`; test (f) |
| 4. Etiketsiz rapor yanlış "always" yazıyor | karşılandı (yeni adımda bulgu 1 açık) | K8 ve K9; `DEFAULT_MODE`, `NO_LABEL_WARNING`, `--mode` kalkıyor |
| 5. docs/03 sırası | karşılandı | Sıra 1 → 4 → 5 |
| 6. Hedefli test koşu detayını kapsamıyor | karşılandı | Adım 1 ve 3'ün hedefli komutlarında `tests/portal_api/api/test_run_trace_api.py` var |
| 7. Yönlendiricinin motora bağlantısı | karşılandı | `engine.__init__` içinde `self._router` tek örnek, `RunPreparation(router=self._router)`; `test_retrieval_router.py:48` değişmez |

ÖNERİLER (karar etkilemez):
- Adım 2'de `run-timeline.tsx` kesin karşılıklı yapılabilir: `case "fallback"` açıkça yazılır ve `default`'ta `never` denetimi konur (ya da `enumMap` kullanılır). Böylece ileride eklenen bir tür sessizce "Yedek modele geçildi" etiketine düşmez; bugünkü `default` dalı tam olarak bu hatayı saklıyordu.
- `apps/ops_api/cli.py:1–20` docstring'indeki komut listesine `eval-mode` aynı commit'te eklenmeli.
- Etki haritası yükü notundaki öneri yerinde. "Saklanan iz: yazan → saklayan → okuyan zinciri" satırı ve varsayılan arama kapsamı `-- docs backend frontend/src evals`, ADR-101 örneğine eklenmesi için TL'ye sunulabilir.

Koşulan ölçümler: `git show 385183b7:docs/planlar/AKK.md`; `git grep` (RunEventOut / RunEvent, runEventOutKValues, eval-assistant, eval-setup, `--mode` / DEFAULT_MODE / NO_LABEL_WARNING, LiteLLMApiKeys / TenantGuard); `ops-openapi` ve `ops-api-types.gen` içinde RunEventOut sayımı (0); `eval_setup_service.py`, `wiring/eval_setup.py`, `litellm_keys.py`, `run_outcome.py`, `enum-maps.test.ts` ve ADR-098 ek 3 okundu. Kod yazılmadı, git durumu değişmedi.

İlgili dosyalar:
/Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/views/eval_setup_service.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/wiring/eval_setup.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/cli.py
/Users/salihyakici/Documents/hisar/backend/modules/platform/adapters/litellm_keys.py
/Users/salihyakici/Documents/hisar/backend/modules/studio/contract/services.py
/Users/salihyakici/Documents/hisar/backend/modules/studio/contract/records.py
/Users/salihyakici/Documents/hisar/frontend/src/features/analytics/components/run-timeline.tsx
