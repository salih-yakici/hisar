PLAN SÜRÜMÜ: `35ac14e140f77f7c2555d73c3fc0a280af82fde5` — `docs/planlar/GS.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Modül ve tablo sahipliği doğru: şema studio'da (asistan sürümünde), sonuç voice'ta (JSONB), teslim harness webhook'unda, voice → harness yolu B4 outbox ile. Hazır çözüm notu da yığına uygun. Ancak planda kod izni verilmeyecek kadar boşluk var: dış API için öngörülen anahtar izni mekanizması bugün yok, olay tüketicisinin idempotency tasarımı eksik, webhook olay değeri ön yüz derlemesini kıracak sırada ekleniyor, Traefik yolu, §2 anayasa düzenlemesi ve iki veto rolü planda yer almıyor. Şartlar plana işlenip TL'ye gösterildikten sonra yeniden denetlenecek.

Plan commit'i `35ac14e1`, iletisinde `TL onayı: 2026-11-27 — "Onayla (Önerilen)"` satırı var. `git diff 35ac14e1 -- docs/planlar/GS.md` boş.

BULGULAR (önem sırasıyla):

1. [YÜKSEK] [ANAYASA §10 ADR gerekenler "yetki modeli değişikliği", §11 security veto "kimlik doğrulama değişikliği", §12 kanıt yükümlülüğü] GS.md › Tasarım §5 "Dış API" ve K4. Plan "yeni izin `voice.outcomes.read`; mevcut anahtarlarda kapalı, kurum yöneticisi açar" diyor, ama API anahtarında izin taşıyan bir mekanizma yok. Kanıt: `backend/modules/platform/contract/core.py:75-79` `ApiKeyIdentity.permissions`: "Anahtar meta verisi izin taşımaz (master key yazmaz); yoksa boş". Mevcut `/v1/audio/batches` uçları izinsiz; kurumun her anahtarı erişiyor (`modules/voice/api/batches.py`'de `require` yok). Plan, olmayan bir yeteneğe dayanıyor. Düzeltme: TL'ye iki seçenek sunulsun: (a) anahtar kapsamı mekanizması (LiteLLM anahtar meta verisine izin yazımı, yazan uç, portal arayüzü), ADR-100'de yetki modeli kalemi ve `security` veto turu ile; (b) bugünkü `/v1/audio/batches` deseni (kurum anahtarı yeter), izinsiz. Seçim plana yazılsın; K4 buna göre düzeltilsin.

2. [YÜKSEK] [ANAYASA §5 Idempotency "olay tüketicileri olay kimliğiyle", §13 Modüller arası "tüketici idempotent", B4] GS.md › §5 "Olay" ve dosya tablosunun 3. adımı. Harness tüketicisinin teslim kaydı nasıl tekil açacağı yazmıyor. Bugünkü yol tekil değil. Kanıt: `modules/harness/services/webhook_service.py:37-41` her hedef için ayrı `add_delivery` çağırıyor; `modules/harness/domain/webhook_delivery.py:26` olay kimliği `evt_{uuid4}` ile rastgele; `webhook_deliveries` tablosunda kaynak anahtarı yok (göç 0041:75-88). Tüketici iş akışı yeniden denerse müşteri aynı sonucu farklı `Idempotency-Key` ile iki kez alır. Düzeltme: tekilleştirme planda belirlensin: deterministik teslim kimliği ya da `(tenant_id, webhook_id, event, source_key)` tekil kısıtı ile `ON CONFLICT DO NOTHING`, gövde kimliği de olaydan türetilsin. Gerekiyorsa harness göçüne sütun eklensin. Test planına "olay iki kez işlenirse tek teslim" testi girsin.

3. [YÜKSEK] [ADR-098 ek 3, `team-workflow` › Kaynak adımı tüketicinin derlemesini kırmaz] GS.md › Adımlar (Faz 1: 3. adım, Faz 2: 5. adım). 3. adım `WebhookIn.events` `Literal` listesine yeni değer ekliyor. Ön yüzde bu kümenin `enumMap` tüketicisi var, ama ön yüz adımı Faz 2'de. Kanıt: `backend/apps/portal_api/api/harness/schemas.py:15` `events: list[Literal["run.requires_action", "run.completed", "run.failed"]] = Field(min_length=1, max_length=3)`; `frontend/src/features/webhooks/components/webhooks-panel.tsx:35-39` `enumMap(webhookInEventsValues)`. 3. adım commit'inde `tsc -b` ve S18a kırılır. Düzeltme: Faz 1'e 3. adımdan önce bir ön yüz adımı eklensin (`EVENT_LABEL` satırı, `locales/en` çevirisi). `max_length=3` de güncellensin.

4. [YÜKSEK] [ANAYASA §11 security veto "yeni dış erişim", ai-quality veto "set ve eşik olmadan şablon değişikliği"; §10 adım 7] GS.md › Testler son madde ve dosya tablosunun 6. adımı.
   - Yeni dış okuma API'si ve dışarı giden yeni webhook olayı yeni dış erişimdir. Planda `security` turu yok.
   - ai-quality ölçümü "10 örnek döküm, eşik TL'ye" diye geçiyor. Setin `evals/` altındaki yolu, sahibi, hangi adımda yazılacağı ve eşiğin hangi adımdan önce konacağı yazmıyor. Analiz istemi (`domain/call_analysis.py` SYSTEM ve şema) ile memnuniyet şablonu (`catalog/`) ancak set ve eşikten sonra girebilir.
   Düzeltme: plana `security` veto turu (dış uç, webhook olayı, anahtar mekanizması) ve ai-quality adımı eklensin: set yolu, 6. adımdan önce eşik ya da TL'nin yazılı "eşik sonda" kararı ve kaydı.

5. [YÜKSEK] [ANAYASA §2 son cümle, §13 "yeni tablo bir modüle atanmış", §10 Kapsam (anayasa ajan dışı, ADR + inceleme)] GS.md › Anayasa / ADR etkisi ve dosya tablosunun 0. adımı. Tablo sahipliği testi sahipliği §2 tablosundan okur (`backend/tests/test_modules.py:92-93`). `voice_call_outcomes` §2'ye eklenmezse `test_every_table_has_exactly_one_owner_module` kırılır. Ayrıca harness'ın §2'deki sorumluluğu "çalıştırma bildirimi (webhook)"; voice olayı teslimiyle genişliyor (`docs/ANAYASA.md:87`, ADR-048 madde 5 yalnızca `run.*`). Planın 0. adımı yalnızca ADR-100'ü yazıyor. Düzeltme: 0. adıma şunlar eklensin: `docs/ANAYASA.md` §2'de voice tablo listesine `voice_call_outcomes` ve harness sorumluluğunun "kurum webhook'u (çalıştırma ve ses olayları)" olarak genişlemesi; ADR-100'de ADR-048 eki kalemi; anayasa değişikliği incelemesi. ADR taslağının sahibi `planner` (`team-workflow` › Ajan dışı).

6. [YÜKSEK] [ANAYASA §4 › `apps/` yol tablosu, §13 Altyapı; sahiplik `infra/` devops] GS.md › §5 Dış API ve dosya tablosunun 4. adımı. Traefik `api.*` altında voice-service'e yalnızca `/v1/audio/*` yollarını yönlendiriyor; `/v1/voice/calls/...` hiçbir sürece ulaşmaz. Kanıt: `infra/traefik/dynamic.yml:210-212`, `modules/voice/api/public.py:2` "yalnızca `/v1/audio/*` bu sürece gelir". Düzeltme: plana devops adımı eklensin (`infra/traefik/dynamic.yml`, `infra/traefik/check-routes.sh`). Yol öneki (`/v1/voice` mi, `/v1/audio` altı mı) public-api-engineer onayıyla planda sabitlensin.

7. [ORTA] [B2, §5 Ports & adapters, §12 kanıt] GS.md › §3 "`StorageMasker`, platform sözleşmesi". Bu iddia yanlış: `StorageMasker` conversations sözleşmesidir. Kanıt: `backend/modules/conversations/contract/services.py:29`; `modules/platform/adapters/guardrail_storage_masker.py:1` "conversations'ın `StorageMasker` sözleşmesinin uygulaması". Voice'un platform yeteneği için `modules.conversations.contract`'a bağlanması yanlış yönde bir modül bağımlılığı olur. Arayüz `uow: Any` alıp `uow.guardrails` okuyor; voice biriminin bunu nasıl sağlayacağı da yazılmamış. Düzeltme: iki yoldan biri plana yazılsın: voice kendi portunu `modules/voice/ports.py`'de tanımlar ve platform bağdaştırıcısı voice-worker bağlamasında enjekte edilir; ya da Protocol platform sözleşmesine taşınır (B8: ekle → conversations'ı geçir → kaldır). Voice biriminin koruma kuralı okuması (platform dar okuma sözleşmesi) belirtilsin.

8. [ORTA] [B4, §4 bağlama, `backend/tests/test_workflow_wiring.py`] GS.md › dosya tablosu, 2. ve 3. adımlar. Olayın yayın ve abonelik yerleşimi eksik. Voice bugün hiç olay yayımlamıyor; voice-worker'da `JobEvents` yok (`JobEvents` kullanan bağlamalar: `apps/{portal_api,agent_service,ingest_worker}/dependencies.py`, `apps/shared/wiring/transaction.py`). Planda şunlar yazılmalı:
   - Olay sınıfının yeri: `modules/voice/contract`.
   - `Subscription` satırının dosyası: voice-worker bağlaması.
   - Tüketicinin süreci ve kuyruğu: `WEBHOOK_APP` ya da `RUNS_APP`.
   - Webhook gövdesindeki `assistant` ve `schema {name, version}` alanlarının kaynağı. Ya olay argümanında (yalnızca kimlik ya da sürüm; §2 DBOS kuralı) taşınır, ya harness voice sözleşmesinden okur. İkinci yolda `infra/openbao/db-roles.toml`'da webhook-worker'a `voice` rolü gerekir; bu durumda `Güvenlik danışması:` satırı da gerekir.
   Ayrıca `PgCallLog` her yöntemde ayrı `tenant_session` açıyor (`modules/voice/adapters/pg_calls.py:76`). "Aynı transaction" için analiz güncellemesi, sonuç satırı ve outbox kuyruklaması tek oturumda yapılmalı (ayrı `pg_call_outcomes.py` oturumu olmamalı). Olay yalnızca `analysis_status = 'pending'` güncellemesi satır etkilediğinde yayımlanmalı. Webhook gövdesi kayıt defteriyle kurulmalı, `if/elif` ile değil (§5 O).

9. [ORTA] [ANAYASA §7.2, §7.7; göç 0092 deseni] GS.md › §4 Saklama. Yeni tablo içerik taşıyor, ama planda `REVOKE ALL ON voice_call_outcomes FROM hisar_ro` ve DB testi yok. Emsal: `migrations/versions/0092_voice_call_turns.py:57`, `tests/db/test_*` "hisar_ro okuyamaz". Düzeltme: göç ve test planına eklensin (RLS, FORCE, politika, hisar_ro kapalı, upgrade → downgrade → upgrade).

10. [ORTA] [Amaç doğruluğu; §5 Tasarım "schema_version (asistan sürümü)"] Bilet asistanın taslak tanımından kuruluyor (`backend/apps/portal_api/api/voice/agent.py:76, :94` `assistant.definition.voice`), yayın sürümünden değil. Şema da aynı yoldan alınırsa `schema_version`, çalışan şemayla uyuşmayabilir. CSV'nin "şema sürümüne göre sütunlar" sözü bozulur. Düzeltme: plan, şemanın ve sürüm numarasının kaynağını açıkça yazsın (yayın sürümünün tanımı ve `published_version`). Plandaki bilet yolu da düzeltilsin: bilet `wiring/voice.py`'de değil, `api/voice/agent.py`'de kuruluyor.

11. [ORTA] [ADR-098 ek 2; §13 Uç nokta; `team-workflow` › Kaynağa bağlı dosyalar] 1. ve 5. adımlar.
   - `DefinitionIO.outcome` ve görüşme detay şeması (`apps/portal_api/api/voice/calls.py`) yeni alan alıyor; planda `T | None = None` biçimi, `openapi.json` / `api-types.gen.ts` yeniden üretimi ve `Bağlı dosya:` satırı yok.
   - 5. adımda arka uç detay ucu (`calls.py`) ile ön yüz aynı satırda; arka ucun ön yüzden önce geleceği yazılmalı.
   - Yeni hata kodu `analysis_pending` (409) için docs/03 hata tablosu satırı (`tests/test_error_codes.py`) ve `frontend/src/lib/errors.ts` karşılığı planda yok.
   - CSV ucu için `access_map.py` satırı planda yok.
   - Liste ucunun `limit` tavanı kısıttan mı, sabitten mi gelecek, yazılmamış (§7.10).

12. [ORTA] [§9 Sözleşme, §13 Modüller arası, §13 Uç nokta dört test] GS.md › Testler. Eksikler:
   - Voice → harness olayı için sağlayıcı ve kullanıcı tarafı sözleşme testi (`tests/contracts/voice`, `tests/contracts/harness`).
   - Workflow bağlama testi.
   - Dış uçta "yetkisiz" (anahtarsız / geçersiz anahtar) ve "geçersiz girdi" (bozuk `cursor`, `since > until`) testleri.
   - `outcome=None` iken `Definition.to_dict` ve parmak izinin değişmediğini gösteren test.
   - `enabled=false` iken analiz istemi ve şemasının bayt bayt aynı kaldığını gösteren gerileme testi.

13. [ORTA] [ANAYASA §4 dosya boyutu (400 sınırı)] GS.md › dosya tablosu, 1. adım: "`modules/studio/contract/definition.py` (+ `OutcomeSchema`, doğrulama)". Dosya bugün 322 satır. Yedi tür, kural ve doğrulama eklenince 400'ü aşar. Düzeltme: ayrı sözleşme dosyası (ör. `modules/studio/contract/outcome.py`). Değer doğrulamasının yeri belirtilsin: §3'teki "platform her değeri denetler" ifadesi belirsiz. Kanaldan bağımsız olacağı için saf fonksiyon olarak studio sözleşmesinde ya da voice domain'inde olabilir; tek yer seçilmeli.

14. [DÜŞÜK] [§5 "desen ilk gerçek tüketiciyle", §12 gereksiz karmaşıklık] GS.md › §4: "`values` üzerinde GIN". Plandaki hiçbir sorgu `values` içinde arama yapmıyor (liste süzgeci `assistant`, `since`, `until`). Düzeltme: dizin kaldırılsın ya da onu kullanan sorgu plana yazılsın.

15. [DÜŞÜK] [ADR-099 madde 2, dış ad kalıcılığı] Webhook olay adı `voice.call.analyzed`, ama olay yalnızca sonuç yazıldığında tetikleniyor, her analizde değil. Dış ad yayımlandıktan sonra değiştirmek duyuru ister. Düzeltme: ad anlamla hizalansın (ör. `voice.call.outcome_recorded`), public-api-engineer onayıyla.

16. [DÜŞÜK] [§11 Dış API, `team-workflow` matrisi] Dosya tablosunun 4. adımı "Sahip: public-api-engineer" diyor. `modules/voice/api/public.py` voice-engineer'ındır; public-api-engineer onay verir. K1 kaydı "sahipler plandaki dosya tablosundaki gibi" dediği için tablo matrisle hizalanmalı. Göç numaraları: voice `0113` doğru (baş `0112`, `migrations/versions/0112_dz6_voice_values_narrow.py:14`); harness göçünün numarası (`0114`) da yazılsın.

Şartların durumu (önceki kayıt varsa): ilk kayıt; önceki şart yok.

ŞARTLAR (UYGUN için plana işlenecek): 1 (TL seçimi dahil), 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13. 14–16 düzeltilsin ya da gerekçe yazılsın.

ÖNERİLER (karar etkilemez):
- K3 uyarınca maskeli metin değerleri süresiz kalıyor (görüşme satırı saklamada silinmiyor, CASCADE tetiklenmez). Ayrı bir saklama kısıtı (`voice_call_outcome_retention_days`) değerlendirilsin.
- Dış okuma ve CSV dışa aktarım, mevcut görüşme detayı gibi (`wiring/voice.py:206-208` `PgAuditLog`) denetim kaydına yazılsın.
- `docs/mimari-harita.md` ve harita yeni voice → harness olay yoluyla güncellensin.
- Kayıt gövdesindeki şema voice-agent'tan geliyor (kontrol listesi emsali). İleride voice-service'in şemayı studio sözleşmesinden doğrulaması değerlendirilsin.
- "Kod ana oturumda" TL kararı (`docs/denetim/2026-11-27-tl-karar-gs-ana-oturum.md`) §10'daki "kodu sahip ajan yazar" kuralının plan başına istisnası; emsalleri var (CK, KG, KV, KT). Anayasada bu istisnanın genel bir maddesi yok; anayasa boşluğu olarak TL'ye bildirilir.

Koşulan testler: koşulmadı (tasarım kapısı). Yaptığım ölçümler:
- `git show 35ac14e1` ile plan, TL kararı kaydı ve onay satırı okundu; `git diff 35ac14e1 -- docs/planlar/GS.md` boş.
- Göç başı `0112`, `0113`'e bağlı göç yok.
- Kaynakta okunanlar: `hisar_core/jobs.py` (`JobEvents` abonesiz olayı reddediyor), `modules/harness/{domain/webhook*.py,services/webhook_service.py,adapters/pg_webhooks.py}`, göç 0041, `modules/platform/contract/core.py` (`ApiKeyIdentity.permissions`), `infra/traefik/dynamic.yml`, `apps/portal_api/api/{voice/agent.py,harness/schemas.py}`, `frontend/src/features/webhooks/components/webhooks-panel.tsx`, `infra/openbao/db-roles.toml`, `tests/test_modules.py:92`.

Doğrulanamayan risk: Yerel (Ollama) ve sunucu (vLLM) modellerinin, kuruma göre değişen katı JSON şemasında `["integer","null"]` gibi null olabilen birleşim tiplerini ve kurumun Türkçe `enum` değerlerini doğru zorladığı doğrulanmadı. Mevcut analiz şemasında null olabilen alan yok. 2. adımda yerelde bir denemeyle, ai-quality ölçümünde sunucuda doğrulanmalı.
