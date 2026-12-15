# TEL — Telefon denemesi: Asterisk ile dahili numaradan sesli asistan

Sürüm 4 · 2026-12-15 · ADR-105 tek sayfa plan · **TL kararıyla sürüm 4** ("Sahip fonksiyonları, sürüm 4
(Önerilen)": denetim kaydını platformun, asistan denetimini studio'nun dar fonksiyonu yapar; voice'un yazma
fonksiyonu ikisini tek işlemde çağırır; ayrıntı "Sürüm geçmişi"nde). Sürüm 1'in (4fc22497) tasarım kapısı YENİDEN
ve security vetosu verdi (`docs/denetim/2026-12-15-tel.md`). Sürüm 2 denetmen bulgularını 1–5'i, security P1–P3'ü ve
planı etkileyen teslim notlarını işler; ayrıntı "Sürüm geçmişi"nde. Kardeş plan: `docs/planlar/SESI.md`. Ek metin:
`docs/planlar/TEL-ekler.md` (ADR-106 taslağı, §2 ve §8 metni).

TL isteği (2026-12-15, aynen): "artık asteriks ile telefon görüşmesi deneme, ses tarafını iyileştirme ( süre ,
doğruluk ve diğer açılardan ) bu aşamaya geçmek istiyorum".

## Amaç

SES S7'nin en küçük dilimi. Hisar operatörünün deneme softphone'u bir dahili numarayı arar. Asterisk çağrıyı
voice-agent'a verir. Numara bir kuruma ve o kurumun yayındaki asistanına eşlidir. Görüşme tarayıcıdaki "Sesli dene" ile
aynı Pipecat hattında yürür: harness, sözlük, filigran, döküm ve analiz aynen kalır. Arayan kişisizdir: kimliği yoktur,
grubu yoktur, yalnızca herkese açık içeriği görür ve yazma yapamaz. Bu dilimde gerçek operatör hattı (trunk / DID),
insana aktarma ve ses kaydı yok.

## Kabul ölçütleri

1. **Görüşme:** sunucuda, izin listesindeki softphone TLS + SRTP ile kayıt olur ve eşli dahiliyi arar.
   - Asistan karşılama cümlesiyle açar, iki yönlü konuşma olur.
   - Bot konuşurken söze girilince bot susar.
   - Arayan kapatınca görüşme kaydı `channel = phone`, `end_reason = client_left` ve kişi `phone:<numara kimliği>` ile
     yazılır; Analitik › Sesli görüşmeler'de dökümüyle görünür.
   - Harness'ta koşu kanalı VOICE'tur: yazma aracı yoktur.
2. **Karşılanmayan çağrı (kayıt yazılmaz):**
   - eşsiz ya da kapalı numara;
   - silinmiş, yayında olmayan ya da ses kanalı kapalı asistan;
   - **gruba kısıtlı asistan ya da gruba kısıtlı ses** (arayanın grubu yok);
   - etkin olmayan kurum;
   - kurumun dakikalık asistan sınırı (`agent_calls_per_minute`) dolmuş;
   - eşzamanlı görüşme sınırı dolmuş.
   - Dış numara biçimi (`+…`, `00…`) dialplan'de eşleşmez.
3. **Ortak sınır:** telefon görüşmesi `voice_calls_concurrent_per_tenant` sınırına tarayıcıyla ortak sayılır.
4. **Güvenlik** (ölçülebilir; V1–V3 ve teslimde security):
   - **Ağ:** izin listesi dışından gelen SIP (TLS) ve RTP (UDP aralığı) paketleri düşer. İzin listesi boşsa
     `telephony` profili açılmaz ve güvenlik duvarı betiği hata verir. Asterisk köprüsünden dışarı yeni bağlantı
     düşer. UDP/TCP 5060 dinlenmez.
   - **Modül ve dinleyici:** ARI, AMI, CDR ve CEL yüklenmez ya da kapalıdır. HTTP sunucusu dinlemez (`http.conf`
     kapalı, dinleyen HTTP portu yok). `res_http_websocket` yalnızca `chan_websocket` bağımlılığı olarak yüklüdür.
     Kayıt, aktarma, kabuk, dış arama ve `PJSIP` arama uygulama ve fonksiyonları yüklenmez.
   - **Kimlik:** kimliksiz INVITE ve yanlış parolalı kayıt reddedilir. voice-agent'ın telefon yolu Traefik'ten
     erişilemez. Bu yol yanlış ya da boş parolayı, parola yapılandırılmamışsa da her bağlantıyı reddeder.
   - **Veri:** arayanın numarası bizim logumuza, Asterisk loguna ve görüşme kaydına yazılmaz (verbose / full log
     dosyası yok, CDR kapalı, PJSIP kayıt dökümü kapalı). Ses kaydı yok.
   - **Kayıt ve denetim izi:** numaranın atanması ve kapatılması operatör işlem kaydına ve kurumun denetim kaydına
     (`audit_log`) aynı işlemde yazılır; asistanın kurumda var olduğu da aynı işlemde denetlenir. Denetim kaydını
     platformun fonksiyonu yazar, voice `audit_log`'a doğrudan yazmaz.
5. **Mevcut kurulum:** `telephony` profili kapalıyken bugünkü kurulum değişmez (`make up-app` aynı servisleri kurar).
6. **Kapılar:** hepsi yeşil.
   - Backend: tam takım bir kez, teslimden önce. `test_rls`, `test_modules` ve `test_cross_tenant_fk` dahil.
   - voice-agent: pytest ve ruff.
   - `pip-audit.sh`.
   - Ön yüz: `gen:types` farksız, `npx tsc -b --noEmit`.

## Ön doğrulama

**Koşuldu (2026-12-15, depo dışında, `scratchpad/tel-dl`; commit yok).**

Kaynak, imaj ve sürümler:
- Resmî Docker imajı yok (`hub.docker.com/v2/repositories/library/asterisk` 404).
- `asterisk-22.12.0.tar.gz` SHA-256 `f8b2ba98aac6c4ff3376bc0a2868bea6ed577ca684efb7ec739ae6e8ce6e35e2`, yayımlanan
  `.sha256` ile aynı.
- 22.x LTS: tam destek 2028-10-16'ya kadar, yaşam sonu 2029-10-16.
- Sürüm iddiaları (kaynaktaki `ChangeLogs/`):
  - `chan_websocket` 22.6.0'da geldi; `v()` adres parametreleri de aynı sürümde.
  - JSON denetim iletileri 22.8.0'da geldi.
  - Seçilen 22.12.0 ikisini de içerir.

V1'in kaynaktan yapılabilen kısmı (derleme yok):
- **Bağımlılık zinciri:**
  - `channels/chan_websocket.c:2236` → `.requires = "res_http_websocket,res_websocket_client"`.
  - `res/res_websocket_client.c:910` → `res_http_websocket`.
  - `res/res_http_websocket.c:2219` → `http`.
- **HTTP, AMI, CDR, CEL çekirdekte:** `http` modül değil, çekirdekteki `main/http.c`; AMI (`main/manager.c`), CDR
  (`main/cdr.c`) ve CEL (`main/cel.c`) de öyle. Bu yüzden "yüklenmez" değil, yapılandırmayla kapalı tutulur:
  - HTTP sunucusu yalnızca `http.conf` `enabled=yes` ise dinler; örnekte satır yorumlu (`http.conf.sample:29`),
    `bindaddr=127.0.0.1`.
  - AMI `manager.conf` örneğinde `enabled = no`.
  - CDR varsayılanı açık (`cdr.c:289` `DEFAULT_ENABLED "1"`): `cdr.conf` `enable=no` ve `cdr_*` modülleri yüklenmez.
  - CEL örnekte yorumlu, yani kapalı; `cel.conf` açıkça `enable=no` yazılır.
- **JSON `MEDIA_START` içeriği** (`chan_websocket.c:229–247`): `connection_id`, `channel`, `channel_id`, `format`,
  `optimal_frame_size`, `ptime`, `passthrough`, `unbuffered` ve **`channel_variables`** (kanaldaki bütün
  değişkenler). Arayan kimliği varsayılan değişken değildir. Yine de serileştirici yalnızca `format`,
  `optimal_frame_size` ve `ptime` alanlarını okur; dialplan kanala arayan bilgisi taşıyan değişken koymaz.
- **Denetim komutları:** `MEDIA_START`, `FLUSH_MEDIA`, `HANGUP`, `MEDIA_XOFF` / `MEDIA_XON`, `DTMF_END`.
- **`websocket_client.conf`:** `username`, `password`, `tls_enabled`, `verify_server_cert` seçenekleri var.
- **Pipecat 1.14.0:** Asterisk serileştiricisi yok. `FrameSerializer` belgeli genişleme noktası; Twilio emsali
  araya girmede tamponu temizliyor.
- **Mevcut kod:** `portal-job` amaçlı anahtar harness'ta yalnızca değerlendirme kanalında geçiyor
  (`backend/modules/harness/domain/run_context.py:57`, SG-F2 §10.1). Bu, P1 için seçilen yolu belirledi (K1).

**Plan onayından sonra koşulacak (adım 1).** İmaj çekme ve derleme, sunucu erişimi ve çalışan bir santral gerekiyor;
bunlar TL onayı olmadan koşulamıyor.
- **V1 (derleme):**
  - Yalnızca gerekli modüllerin yüklü olduğu `module show` ile görülür.
  - `http show status` "Server Disabled" gösterir; `manager show settings` kapalıdır; `cdr show status` kapalıdır.
  - T4 ve T8'deki yasak modüllerin yüklü olmadığı listelenir.
- **V2 (sunucu):**
  - Dar RTP aralığı özel IP'ye yayımlanır.
  - Asterisk'in gerçek kaynak IP'yi gördüğü doğrulanır; PJSIP ACL buna dayanır, userland-proxy etkisi burada ölçülür.
  - DOCKER-USER izin listesi TCP ve UDP için sınanır; köprüden dışarı yeni bağlantının düştüğü görülür.
- **V3 (softphone):**
  - TLS + SRTP ile kayıt olunur.
  - İzin listesi dışından `nmap -sU -sT` ile SIP ve RTP filtreli görünür; izinli adresten 5060 UDP/TCP kapalıdır.
  - Yanlış parolalı kayıt ve kimliksiz INVITE reddedilir.
  - Eşsiz numara ve dış numara biçimi karşılanmaz.
- **V4 (kareler):** gerçek WebSocket kareleri (JSON denetim + slin16) içeriksiz bir sınama çağrısından (sessizlik /
  ton) yakalanır. Bunlar serileştirici testinin örneğidir.

V1–V4'ten biri tasarımı değiştirirse bu bir tetiktir: dur, TL'ye sor.

## Etki haritası (§10, ADR-102 madde 4)

**voice tabloları:**
- `voice_phone_numbers` ve `voice_phone_number_events` yeni tablolar.
- `voice_calls.channel` yeni sütun. Okuyanlar:
  - `backend/modules/voice/adapters/{pg_calls,pg_call_insights}.py`;
  - iç kayıt ucu `backend/modules/voice/api/internal.py`;
  - portal `/voice/calls` şeması (`backend/apps/portal_api/api/voice/`);
  - üretilen `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya; ön yüz kullanmaz).
  - Hepsi adım 3 ve 7'de.

**Meta-testler:**
- `backend/tests/db/test_rls.py`: `NO_RLS_BY_DESIGN` girdisi ve "hisar_app tabloyu okuyamaz, fonksiyonu çağırır"
  testi (adım 4).
- `backend/tests/db/test_rls.py` (adım 4): sürüm 4'ün dört fonksiyonunun EXECUTE kapsamı (aşağıda "Güvenlik
  şartları" U5).
- `backend/tests/db/test_cross_tenant_fk.py`: kaskat; FK'yla karşılanır, test değişmez.
- `backend/tests/test_modules.py`: §2 hücresi, adım 2.

**platform göçü 0117 (adım 2a):** `audit_append_ops` fonksiyonu. Tutarlılık: `audit_log` sütunları ve biçimi
(`actor_type`, `action`, `resource`, `detail.by`) `backend/modules/platform/adapters/pg_audit.py` `PgAuditLog.append` ve
0018 `set_tenant_billing` ile aynı; biçimin tek kaynağı platformdur. Yeni eylem adları docs/02 › `audit_log` eylem
listesine (adım 2a). Okuyan `PgAuditLog.recent` / `history` değişmez (eylem adına göre süzer).

**studio göçü 0118 (adım 2b):** `studio_assistant_exists` fonksiyonu; `assistants` tablosu ve yetkileri değişmez.

**platform sözleşmesi:** `CallKeys` yeni yöntem, `records.py` yeni amaç ve `INTERNAL_PURPOSES` (adım 5).
- Uygulayıcılar: `backend/modules/platform/adapters/{call_keys,litellm_admin}.py`.
- Sözleşme fakeleri: `backend/apps/guard_service/dependencies.py`, `backend/apps/portal_api/wiring/voice.py`,
  `backend/tests/modules/guard/test_guard_service_wiring.py`, `backend/tests/portal_api/unit/test_voice_ticket_service.py`,
  `backend/tests/modules/voice/test_call_log.py`.
- Anahtar listesi süzgeci `backend/modules/platform/services/api_keys.py:114` (davranış değişmez; yeni amaç listede
  görünmez).
- Kullanım raporu `backend/apps/portal_api/views/usage_service.py`: telefon anahtarı ayrı anahtar satırı olarak
  görünür, bu dilimde gruplanmaz.
- `litellm_gate` değişmez (portal-api yargıç dışı amaç basabilir).

**harness (adım 6):**
- `backend/modules/harness/services/caller_service.py` (`_purpose`, bağlı asistan);
- `backend/modules/harness/domain/caller.py` (`CallerKey`, `may_use`);
- `backend/modules/harness/domain/run_context.py` (`channel_of`);
- bağlı asistan denetimi `backend/modules/harness/services/{chat_service,assistant_directory}.py` (gömme emsali);
- ilgili harness testleri.

**portal-api:**
- `backend/apps/portal_api/views/voice_ticket_service.py` (telefon yolu) ve `api/platform/security.py` (CSRF muaf
  listesi): adım 7.
- `backend/apps/portal_api/views/integrity_service.py` (`REFERENCES`): adım 7.
- Router `api/voice/agent.py`: adım 8.

**ops-api:** `backend/apps/ops_api/commands/` (yeni komut), adım 4b.

**voice-agent:** `agent/session.py` (`Ticket`, `run_call`, `finish_call`) ve `agent/main.py` (yeni yol), adım 9.
Tarayıcı yolu (`/voice-agent/ws`) davranışı değişmez.

**infra:**
- `infra/compose.yml`;
- `infra/traefik/dynamic.yml` (değişmez; testle);
- `infra/host/{affected.py,compose_services.py,docker-firewall.sh}`;
- `infra/openbao/services.toml`;
- `infra/Makefile`;
- `infra/asterisk/` (yeni).
- Hepsi adım 10.

**Testler:** `backend/tests/test_compose_{networks,hardening,services}.py`, adım 11.

**Belgeler:**
- `docs/02`, `docs/03` (iç uç), `docs/08` (Ağlar, güvenlik duvarı, telefon profili);
- `docs/mimari-harita.md` + artifact;
- `docs/ANAYASA.md` §2 (voice satırı ve süreç listesi) ve §8 (ADR-106).
- Adım 2 ve 12.

Uygulamada, davranış değişikliğinin aynı modüldeki çağıran, test, eval ve belge tüketicileri ayrıca `git grep` ile
aranır (ADR-105 madde 5).

## Riskli alanlar

**Güvenlik ve yetki (veto: security, tasarım ve teslimde):**
- Yeni dış yüzey: SIP TLS ve RTP aralığı. İzin listesi kapalı varsayılanla çalışır; yeni köprüde dışarı çıkış DROP.
- Ücret dolandırıcılığı: dışarı arama bağlamı yok, köprüde çıkış yok.
- Sırlar kasadan (T5).
- Telefon yolunda parola reddi (T6).
- Kişisiz görüşme anahtarının amacı yeni: `voice-phone` (K1). Anahtar tek asistana bağlı, kanalı VOICE, grubu ve
  yönetici yetkisi yok.
- Servis belirteçli iç uç kurumun dakikalık sınırını uygular. Bu, belirteç sızarsa basılabilecek anahtar sayısını
  sınırlar.

**Kiracı:**
- Numara kurumdan önce çözülür. `tenant_directory` deseni uygulanır (0003): tabloları `hisar_app` ve `hisar_ro`
  doğrudan okuyamaz.
- Çözümleme SECURITY DEFINER fonksiyonla, tam eşleşmeyle, tek satır ve dar alanla yapılır.
- `NO_RLS_BY_DESIGN` girdisi gerekçesiyle girer (security onayı).
- Kurumun kendi verisi yine RLS'li oturumdan okunur.

**Veri:**
- Göç: üç göç (0117 platform, 0118 studio, 0119 voice); iki yeni tablo, bir yeni sütun, altı fonksiyon. `tenant_id` FK
  `ON DELETE CASCADE`.
- Arayan numarası ve ses saklanmaz. Döküm bugünkü saklama süresiyle tutulur.

**Modüller arası bağ:**
- `assistant_id` (studio) yazılırken, aynı işlemde studio'nun kendi fonksiyonuyla denetlenir (§2).
- Her tabloya sahibinin kodu yazar (B1): `audit_log`'a platformun fonksiyonu, `assistants`'ı studio'nun fonksiyonu
  okur.
- Silmeye abonelik yok (gerekçe aşağıda); yetim bağ gösterge ile izlenir.

**Dış API:** dokunuş yok. **Kalite veto alanı:** yok; ölçüm SESI'de.

## Modül ve sözleşme taslağı (alan düzeyi)

**voice tabloları (tenant_directory deseni):**
- `voice_phone_numbers`:
  - `id`, `number` (benzersiz; yalnızca rakam, 3–15 hane, ilk hane 1–9: veritabanında CHECK, voice domain'inde
    doğrulama), `tenant_id` (FK `tenants` `ON DELETE CASCADE`),
    `assistant_id`, `enabled`, `created_by`, `created_at`, `updated_at`.
  - Gruplar sütunu yok.
  - `REVOKE ALL … FROM hisar_app, hisar_ro`; `hisar_ops` yalnızca SELECT (list). Doğrudan yazma yok: yazma
    yalnızca aşağıdaki iki yazma fonksiyonuyla.
- `voice_phone_number_events` (operatör işlem kaydı; `voice_central_lexicon_events` emsali):
  - `number_id`, `tenant_id`, `action` (`assigned | reassigned | disabled`), `actor`, `at`.
  - İçerik ve arayan bilgisi yok. Yalnızca eklenir.
  - `hisar_ops` yalnızca SELECT; `hisar_app` ve `hisar_ro` kapalı. Satırı yalnızca yazma fonksiyonları ekler.
- Okuma fonksiyonları (`SECURITY DEFINER SET search_path = public, pg_temp`, `GRANT EXECUTE` `hisar_app`'e; modül
  rolüne `db_roles` kopyalar):
  - `voice_phone_route(number text)`: tam eşleşme, `enabled` süzülmüş, tek satır `(number_id, tenant_id,
    assistant_id)`.
  - `voice_phone_assistant_refs(tenant uuid)`: yalnızca o kurumun eşli `assistant_id` kümesi, gösterge için.
- Yazma fonksiyonları (göç 0119; TL kararı A, sürüm 3; sürüm 4'te sahip fonksiyonlarını çağırır. `SECURITY DEFINER
  SET search_path = public, pg_temp`; `REVOKE ALL … FROM PUBLIC`, `GRANT EXECUTE` yalnızca `hisar_ops`'a; emsal 0018
  `set_tenant_billing`):
  - `voice_phone_assign(p_number, p_tenant, p_assistant, p_actor)`, tek işlemde:
    1. `studio_assistant_exists(p_tenant, p_assistant)` yanlışsa sabit ERRCODE ile hata (ops-api `not_found`);
    2. numara satırı: ekleme ya da aynı kurumda yeniden atama; başka kurumdaysa sabit ERRCODE (ops-api
       `phone_number_taken`, 409);
    3. olay satırı (`assigned | reassigned`);
    4. `audit_append_ops(p_tenant, 'voice.phone_assigned' | 'voice.phone_reassigned', <numara kimliği>,
       p_assistant, p_actor)`.
  - `voice_phone_disable(p_number, p_actor)`, tek işlemde: numara satırı kilitlenir (yoksa `not_found`),
    `enabled = false`, olay satırı (`disabled`), `audit_append_ops(<satırın tenant_id'si>, 'voice.phone_disabled',
    <numara kimliği>, <satırın assistant_id'si>, p_actor)`.
  - voice `audit_log`'a ve `assistants`'a doğrudan dokunmaz; kurum bağlamını da kurmaz (bağlamı sahip fonksiyonlar
    kendisi kurar ve geri yükler).
- `voice_calls.channel`: `browser | phone`, mevcut satırlar `browser`.

**platform fonksiyonu (göç 0117, platform-engineer):**
- `audit_append_ops(p_tenant uuid, p_action text, p_resource text, p_ref uuid, p_by text) RETURNS void`; `SECURITY
  DEFINER SET search_path = public, pg_temp`; 0018 deseni:
  - kurum `tenant_directory`'de yoksa `P0002`;
  - `p_action` platformun izin verdiği sabit küme içinde olmalı: bu dilimde yalnızca `voice.phone_assigned`,
    `voice.phone_reassigned`, `voice.phone_disabled`; kümeyi yalnızca platform göçü genişletir; dışı hata;
  - `p_by` boş olamaz, en çok 200 karakter;
  - kurum bağlamını kendisi kurar (`set_config('app.tenant_id', …, true)`), tek satır ekler (`actor_type 'system'`,
    `resource = p_resource`, `detail = {by, ref}`), önceki değeri geri yükler. FORCE RLS altında yalnızca o kuruma
    yazabilir.
- **Kim çağırabilir (en dar):** `REVOKE ALL … FROM PUBLIC`, hiçbir role `GRANT EXECUTE` yok. Yalnızca fonksiyonun
  sahibi (göç rolü `hisar_owner`) çalıştırabilir; bu da yalnızca göçle kurulmuş SECURITY DEFINER fonksiyonların
  içinden olur. Bugün tek çağıranı voice'un iki yazma fonksiyonudur. Çalışma zamanı rolleri (`hisar_app`, `hisar_ro`,
  `hisar_ops`, `hisar_m_*`) doğrudan çağıramaz.

**studio fonksiyonu (göç 0118, platform-engineer):**
- `studio_assistant_exists(p_tenant uuid, p_assistant uuid) RETURNS boolean`; `SECURITY DEFINER SET search_path =
  public, pg_temp`. Kurum bağlamını kendisi kurar, `assistants` satırını `FOR KEY SHARE` ile kilitleyip tek
  boolean döner (ad, tanım ya da başka alan dönmez), önceki bağlamı geri yükler. Kilit, işlem bitene kadar asistanın
  silinmesini bekletir: denetim ile yazma arasında yarış yok.
- Kim çağırabilir: `audit_append_ops` ile aynı (PUBLIC'ten geri alınır, GRANT yok, yalnızca sahip).

**voice sözleşmesi:**
- `PhoneDirectory`:
  - `resolve(number) → PhoneRoute | None` (`number_id`, `tenant_id`, `assistant_id`);
  - `assistant_refs(tenant_id) → set[UUID]`.
- `PhoneNumbers` (yönetim; yalnızca ops-api, `hisar_ops`):
  - `assign(actor, number, tenant_id, assistant_id) → PhoneNumber`. Numara başka kurumdaysa `phone_number_taken`
    (409). Aynı kurumda yeniden atama `reassigned` olayıdır.
  - `list(tenant_id | None) → list[PhoneNumber]`.
  - `disable(actor, number) → PhoneNumber`.
  - `assign` / `disable` yalnızca yazma fonksiyonlarını çağırır: asistan denetimi, numara, olay ve kurumun
    `audit_log` kaydı fonksiyonun tek işleminde (T10, §2). Denetim kaydında yalnızca eylem, numara kimliği ve asistan
    kimliği bulunur.
- `CallChannel` StrEnum.
- Kayıt girdisinde `channel: CallChannel | None = None` (yoksa `browser`). Bu alan daraltılmayacak, çünkü tarayıcı
  yolu alanı göndermiyor ve göndermesi gerekmiyor.

**Bağ denetimi ve silme (§2 modüller arası bağ):**
- `assign`, asistanın o kurumda var olduğunu yazmayla aynı işlemde, studio'nun kendi fonksiyonuyla
  (`studio_assistant_exists`, kilitli) denetler (§2). ops-api ayrıca bir uygulama bağlantısı ya da `assistants`
  okuması yapmaz.
- Atamadan sonra asistan silinirse: çağrı anında red ve `hisar_dangling_references` (aşağıda).
- **Abonelik yok, gerekçesi:** tablo yalnızca operatöre yazılabilir (P3). `AssistantDeleted` tüketicisi
  `hisar_app` ile çalışır; satırı temizlemesi için kiracılar arası tabloya uygulama rolü yazma yetkisi gerekirdi, bu
  P3'ü tersine çevirir.
- Bunun yerine:
  - çağrı anında silinmiş asistan reddedilir (kabul ölçütü 2);
  - `integrity_service` `REFERENCES`'a `voice_phone_numbers.assistant` eklenir; `hisar_dangling_references` bu bağı
    `voice_phone_assistant_refs` ile sayar;
  - operatör uyarıda numarayı `disable` eder.

**Güvenlik şartları (security U1–U6, sürüm 4 yapısına göre):**
- **U1 bağlam:**
  - Kurum bağlamını yalnızca sahip fonksiyonlar (`audit_append_ops`, `studio_assistant_exists`) kurar, işlem yerel
    (`true`) kurar ve önceki değeri geri yükler (`coalesce(previous, '')`). voice fonksiyonları bağlam kurmaz.
  - Kurum `assign`'da parametreden (`p_tenant`), `disable`'da kilitlenen satırın `tenant_id`'sinden gelir.
  - Kurum `tenant_directory`'de yoksa `P0002`.
- **U2 yarış:**
  - Numara `INSERT … ON CONFLICT (number) DO UPDATE … WHERE voice_phone_numbers.tenant_id = p_tenant` ile yazılır,
    etkilenen satır yoksa sabit ERRCODE (`phone_number_taken`). Kapalı numara da başka kuruma geçmez.
  - `disable` satırı `FOR UPDATE` ile kilitler.
  - Asistan `FOR KEY SHARE` ile kilitlenir; işlem bitene kadar silinemez.
- **U3 gövde:**
  - Dört fonksiyonda da `search_path` sabit, dinamik SQL yok.
  - Parametre adları `p_` önekli.
  - Olay eylemi ve `audit_log` eylemi voice fonksiyonunda sabittir; `audit_append_ops` ayrıca izinli küme dışını
    reddeder.
  - Numara biçimi CHECK ile korunur.
- **U4 actor kaynağı:**
  - `p_actor`, ops-api'nin kimliği doğrulanmış operatör principal'ının `subject`'idir; gövdeden ya da komut
    argümanından alınmaz (§7.17).
  - `audit_append_ops` boşu ve 200 karakterden uzunu reddeder.
  - `actor_type 'system'`, kişi `detail.by`'da (0018 gibi).
- **U5 kim çağırır:**
  - `voice_phone_assign` / `voice_phone_disable`: yalnızca `hisar_ops`.
  - `audit_append_ops` / `studio_assistant_exists`: hiçbir çalışma zamanı rolü (yalnızca sahip, definer içinden).
  - `hisar_app`, `hisar_ro`, `hisar_ops` ve `db_roles` çıktısındaki her `hisar_m_*` rolü için "çağıramaz" testleri
    yazılır (sahip fonksiyonlarında `hisar_ops` da dahil).
  - `hisar_ops` iki voice tablosuna doğrudan INSERT, UPDATE ya da DELETE yapamaz.
  - Hiçbir `hisar_m_*` rolüne yazma ya da sahip fonksiyonu yetkisi geçmez (`infra/openbao/db-roles.toml` çıktısı).
- **U6 aynı işlem:**
  - Asistan denetimi artık yazmayla aynı işlemde ve kilitli. Başka kurumun asistan kimliği `studio_assistant_exists`
    kurum bağlamında görünmediği için reddedilir.
  - Adım 7'deki "eşlemedeki asistan başka kuruma ait" testi yine yazılır (operatör psql ile fonksiyonu atlasa
    bile bilet asistanı yalnızca eşlemenin kurumunda okur).
- **Başka kuruma yazamaz testleri:**
  - `audit_append_ops` yalnızca `p_tenant` kurumuna satır ekler (RLS `WITH CHECK`), önceki bağlamı bozmaz.
  - `studio_assistant_exists(A, <B'nin asistanı>)` yanlış döner.

**platform sözleşmesi (K1 önerisi):**
- `PHONE_PURPOSE = "voice-phone"`, `INTERNAL_PURPOSES`'a girer.
- `CallKeys.phone_key(tenant_id, team, slug, assistant_slug, number_id) → str`:
  - önbelleksiz, `CALL_KEY_TTL_S` ömürlü;
  - üst veri `purpose = voice-phone`, `phone.assistant = <slug>`, `user = phone:<number_id>`, `user_groups = []`;
    yönetici yok.

**harness (agent-engineer):**
- `voice-phone` amacı tanınır. `CallerKey` bağlı asistanı taşır.
- Kurum belirteci istenmez; kişi, grup ve yönetici yok; izin kümesi boş.
- `channel_of` bu amaçta her zaman VOICE döner (yazma aracı yok). Üst veri kanalı genişletemez.
- Yalnızca bağlı asistan çağrılabilir (gömme emsali).
- `may_use` boş olmayan grup listesinde `False` döner.

**portal-api:**
- İç uç `POST /voice/agent/phone-sessions` `{number}`:
  - Yalnızca `match_service_token` (voice-agent servis belirteci) kullanır; oturum ve çerez bağımlılığı yok (T7).
  - Sıra: dakikalık sınır (`CallKeys.admit`, `agent_calls_per_minute`; 429 `rate_limited`) → numara (`not_found`;
    numaranın başka kurumda var olup olmadığını sızdırmaz) → kurum etkin (403 `tenant_not_active`) → asistan
    (silinmiş: `not_found`; yayın 409 `assistant_not_published`; ses kanalı 409 `voice_channel_off`) → kısıt
    (gruba kısıtlı asistan ya da ses 403 `forbidden`) → anahtar (`phone_key`).
  - Asistan kişisiz yoldan (kurum + kimlik / slug + yayın sürümü) okunur, kısıt listesini görünüm kendisi denetler.
    Bugün var olan studio okuma yolları kullanılır; yeni studio sözleşmesi gerekirse tetiktir.
  - Döndürdüğü gövde tarayıcı biletiyle aynı alanları taşır, ek olarak `channel: phone`. Redis'e yazılmaz. Anahtar
    loglanmaz.
- `/voice/calls` liste ve ayrıntı çıkışına `channel` alanı (ön yüz kullanmaz).

**ops-api:** komut `voice-phone assign | list | disable`. `actor` operatör kimliğidir; ekran yok.

**voice-agent:**
- `WS /voice-agent/sip` (yalnızca `sip` iç ağında Asterisk'ten). Temel kimlik doğrulama `accept()`'ten önce;
  kullanıcı ve parola birlikte, `secrets.compare_digest` ile bayt üzerinde karşılaştırılır. Parola yapılandırılmamışsa
  her bağlantı reddedilir. `number` yalnızca rakam, 3–15 hane ve ilk hane 1–9 olabilir.
- Asterisk serileştiricisi (Pipecat `FrameSerializer`):
  - slin16 ikili ↔ ses karesi;
  - araya girme → `FLUSH_MEDIA`, bitiş → `HANGUP`;
  - `MEDIA_XOFF` / `MEDIA_XON` akış denetimi;
  - JSON biçimi; `MEDIA_START`'tan yalnızca biçim ve kare alanları okunur, kanal adı ve değişkenleri loglanmaz.
- Giriş ve çıkış 16 kHz; 8 kHz dönüşümünü Asterisk yapar. Karşılama bağlantıda söylenir.

**Asterisk (`infra/asterisk`):**
- **Taşıma:**
  - PJSIP yalnızca `transport-tls` (en az TLS 1.2).
  - `media_encryption=sdes`, `media_encryption_optimistic=no`.
  - Uç başına `acl` / `contact_acl`. İzin listesi DOCKER-USER ile tek kaynaktan.
  - `anonymous` uç ve `identify` yok; `allow_unauthenticated_options=no`.
  - `strictrtp=yes`; ICE / STUN / TURN kapalı.
- **Dialplan:**
  - Uçların `context` değeri yalnızca gelen bağlamdır, `[default]` yoktur.
  - Desen yalnızca rakam ve sabit uzunluk aralığıdır.
  - `Dial(WebSocket/hisar/c(slin16)f(json)v(number=…))`.
  - Kanala arayan değişkeni konmaz.
- **Kapalı tutulanlar:**
  - `http.conf` kapalı, `manager.conf` kapalı;
  - `cdr.conf` / `cel.conf` `enable=no`;
  - `cdr_*`, `cel_*`, `res_ari*`, `app_mixmonitor`, `app_record`, `app_transfer`, `app_originate`, `app_system`,
    `func_shell`, `func_curl`, `res_pjsip_logger` yüklenmez;
  - `logger.conf` yalnızca konsol, `notice,warning,error,security`; çekirdek dökümü kapalı.
- **Sırlar:**
  - softphone parolaları (≥ 32 bayt rastgele), TLS sunucu anahtarı ve voice-agent parolası kasadan, yan konteyner
    tmpfs'inden `#include` ile okunur;
  - `execincludes=no`;
  - imajda, depoda ve compose ortamında sır yok.
- **Kullanıcı ve hesaplar:**
  - Asterisk root olmayan kullanıcıyla, `*hardened` çapasıyla çalışır.
  - Softphone hesapları yalnızca operatörün deneme hesaplarıdır.
- **Ağ (T1):**
  - `sip` ağı `internal: true` (asterisk ↔ voice-agent).
  - Yayın için tek üyeli, köprü adı sabit `pub-asterisk` ağı.
  - `network_mode: host` yok.

## Adımlar (adım başı commit)

| # | İş | Sahip | Test (§9) |
|---|---|---|---|
| 1 | `infra/asterisk/` imajı ve yapılandırması (commit'lendi, f6069f4e) + V1 yerel derleme ve doğrulama; V2–V4 ön doğrulaması (sunucu, softphone, kareler) adım 10 ve 9'dan önce, çıktısı bu plana "Ön doğrulama" eki olarak | devops (imaj, V1–V3), voice-engineer (V4) | V1 çıktısı (commit iletisinde) |
| 2a | Göç 0117 (platform): `audit_append_ops` (izinli eylem kümesi, EXECUTE yok); docs/02 › `audit_log` eylem listesi | platform-engineer (göç başı) | db: izinli küme dışı red, kurum yok `P0002`, bağlam geri yüklenir, başka kuruma yazamaz |
| 2b | Göç 0118 (studio): `studio_assistant_exists` (EXECUTE yok); docs/02 | platform-engineer (göç başı) | db: var / yok / başka kurumun asistanı yanlış, bağlam geri yüklenir |
| 2 | ADR-106, §2 voice satırı ve süreç listesi, §8 satırı (`TEL-ekler.md` metni aynen; d52f4154'te yapıldı). Sürüm 4: ADR-106 eki (`TEL-ekler.md` §6), 2a'dan önce | yönetici commit'ler, TL onayı | — |
| 3 | Göç 0119 (iki tablo, iki okuma ve iki yazma fonksiyonu, `voice_calls.channel`); `PhoneDirectory`, `PhoneNumbers`, `CallChannel`; bağdaştırıcılar; iç kayıt ucu alanı; portal `/voice/calls` çıkış alanı; docs/02 | voice-engineer (göç başı) | modül + sözleşme (gerçek Postgres): tam eşleşme, kapalı numara, yeniden atama, yazma fonksiyonlarında asistan denetimi + numara + olay + `audit_log` tek işlemde (biri hata verirse hiçbiri yazılmaz), olmayan / başka kurumun asistanı red, numara biçimi CHECK; göç geri alma; `test_openapi_contract`; ön yüz tsc + `enum-maps` |
| 4 | `NO_RLS_BY_DESIGN` girdisi (gerekçe satırı = security onayı); `hisar_app` tabloları okuyamaz ama okuma fonksiyonlarını çağırabilir testi; EXECUTE kapsamı testleri (U5): `voice_phone_assign` / `voice_phone_disable`'ı `hisar_app`, `hisar_ro` ve `hisar_m_*` çağıramaz; `audit_append_ops` / `studio_assistant_exists`'i `hisar_app`, `hisar_ro`, `hisar_ops` ve `hisar_m_*` çağıramaz; `hisar_ops` tablolara doğrudan yazamaz (emsal 0018 `set_tenant_billing`) | test-engineer (danışılan security, voice-engineer) | `test_rls.py` |
| 4a | Yeni hata kodu `phone_number_taken` için `frontend/src/lib/errors.ts` Türkçe satırı (kaynaktan önce) | frontend-engineer | `test_error_codes` 3'te, vitest |
| 4b | ops-api `voice-phone assign / list / disable` (yazma fonksiyonlar üzerinden; bağ denetimi fonksiyonun içinde; `p_actor` operatör principal'ından) | platform-engineer (danışılan voice-engineer) | birim + db: başka kurumun numarası 409, olmayan asistan red |
| 5 | `voice-phone` amacı, `CallKeys.phone_key`, `INTERNAL_PURPOSES`, LiteLLM üst verisi, sözleşme fakeleri | platform-engineer | `tests/contracts/platform/test_call_keys.py`, adaptör testi |
| 6 | harness: amaç, bağlı asistan, `channel_of` VOICE, `may_use`, belirteçsiz | agent-engineer | harness birim: VOICE dışına çıkamaz, başka asistan red, yazma aracı yok, kısıtlı asistan red |
| 7 | Telefon bileti görünümü (sıra yukarıda), CSRF muaf listesi, `integrity_service` `REFERENCES` | platform-engineer | birim (sahte portlar): her ret dalı, sınır, gruba kısıtlı ses / asistan |
| 8 | `POST /voice/agent/phone-sessions` router'ı (servis belirteci; oturum bağımlılığı yok), docs/03 iç uç satırı | voice-engineer | api testi: belirteçsiz 401, oturum çerezi tek başına red, dönen anahtar logda yok |
| 9 | voice-agent: `/voice-agent/sip`, serileştirici, telefon bileti istemcisi, `channel` kaydı | voice-engineer | pytest: V4 kareleriyle bayt uyumu; boş yapılandırma / boş Basic / yanlış parola red; numara biçimi; araya girme → `FLUSH_MEDIA`; kapanış → `HANGUP` |
| 10 | Compose `telephony` profili (imaj adım 1'de); `sip` ve `pub-asterisk` ağları; kasa sırları ve yan konteyner; `docker-firewall.sh` (TCP + UDP aralığı, boş liste → hata, köprüden çıkış DROP); `affected.py`; Makefile; docs/08 | devops (danışılan security) | betik testleri (boş liste, UDP kuralı), `docker compose config` |
| 11 | Compose kök testleri: yeni servis, ağlar, sertleştirme; Traefik yalnızca `/voice-agent/ws` | test-engineer (danışılan devops) | kendisi |
| 12 | `docs/mimari-harita.md` + artifact | voice-engineer (belge), yönetici (artifact) | — |
| 13 | Sunucu denemesi: kabul ölçütleri 1–4, kontrol listesiyle (V3 maddeleri dahil) | TL | elle |

Sıra:
- Göçler: 2a (0117, platform) → 2b (0118, studio) → 3 (0119, voice); göç başı her birinde tek baş.
- 4a, 3'ten önce gelir (yeni hata kodu, docs/03 hata tablosu satırı 3'te).
- Sözleşme ve göç (3) tüketicilerden (4b, 7, 8, 9) önce gelir.
- 5, 6 ve 7'den önce gelir.
- 4 ile 3 aynı aşamada ama ayrı dosyalarda; `test_rls` 3'ün commit'inde kırmızı kalmasın diye 4, 3'le birlikte
  teslim edilir (yönetici sıralar).
- 10 ve 11 aynı aşamada ama ayrı dosyalarda.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Santral | Asterisk (SES.md ADR taslağı; ADR-089 reddedilenlerinde "S7'de değerlendirilir"); FreeSWITCH | Asterisk 22 LTS, ayrı süreç. Gerekçe ve FreeSWITCH reddi ADR-106'da |
| Asterisk → Pipecat ses | `pipecat-asterisk` (lisans belirsiz); AudioSocket (TCP; Pipecat'te TCP taşıyıcı yok); `chan_websocket` + `FastAPIWebsocketTransport` | `chan_websocket`. Yalnızca serileştirici yazılır, çerçevenin belgeli genişleme noktasıdır |
| Asterisk imajı | Resmî imaj yok (ölçüldü); topluluk imajı; dağıtım paketi | Resmî kaynaktan kendi imajımız, SHA-256 sabit |
| Arama kontrolü | ARI | Gerekmiyor, yüklenmez |
| Numara → kurum | Asterisk yapılandırması; RLS'li tablo + definer; `tenant_directory` deseni | `tenant_directory` deseni (yönetici kararı, security P3) |
| Kişisiz anahtar | `fresh_key` (`portal-chat`: kurum belirteci ister, 401); `portal-job` (harness'ta yalnızca değerlendirme kanalı, `run_context.py:57`); gömme anahtarı (oturum deposu); yeni amaç | Yeni amaç `voice-phone`, gömme emsaliyle tek asistana bağlı (K1) |
| Yetim bağ | `AssistantDeleted` aboneliği | Çağrı anında red + `hisar_dangling_references` (gerekçe sözleşme taslağında) |
| Eşzamanlılık, hız | Yeni kısıt | Mevcut `voice_calls_concurrent_per_tenant`, `agent_calls_per_minute` (`CallKeys.admit`) |

Yama değildir, çünkü:
- Asterisk ve Pipecat kendi mekanizmalarıyla kullanılıyor (dialplan, `websocket_client.conf`, `FrameSerializer`).
- Amaç ve bağlı asistan kuralı harness'ın var olan gömme desenini izliyor.

## TL soruları

- **K1 — Telefon anahtarının amacı?** Yönetici önerisi `portal-job`'du. Ölçüm şunu gösterdi: `portal-job` anahtarı
  harness'ta yalnızca değerlendirme kanalında geçiyor (`run_context.py:57`; SG-F2 §10.1: "agent-service'te yalnızca
  değerlendirme kanalında geçer").
  - **Öneri: yeni amaç `voice-phone`.**
    - Anahtar tek asistana bağlı (gömme emsali), kanalı her zaman VOICE; grubu, kişisi ve yöneticisi yok.
    - Ele geçse bile yalnızca o asistanla, yazmasız konuşabilir.
    - Bedeli: platform ve harness'ta yeni amaç (adım 5–6).
  - **Alternatif: `portal-job`.**
    - `run_context.py:57` kuralı VOICE kanalını da kapsayacak biçimde genişletilir.
    - Daha az kod. Ancak bu, her `portal-job` anahtarına (değerlendirme, toplu ses) sesli kanalda sohbet yolunu açar.
      Ayrıca anahtar asistana bağlı olmaz.
    - SG-F2 §10.1 kararının değişmesi demektir.

## TL kararları (2026-12-15)

- Sıra: "Faz 0 ölçüm → TEL → SESI Faz 1 (Önerilen)".
- TEL K1 (sürüm 1), deneme yeri: "Sunucuda, yalnızca dahili (Önerilen)". SIP yalnızca VPN ya da ofis IP'sinden.
- TEL K2 (sürüm 1), numara eşleme: önerilen (operatör, ops-api komutu; bu dilimde ekran yok). Yönetici kararı, TL'ye
  raporlandı.
- TEL K3 (sürüm 1), Asterisk kaynağı: "22.12.0 LTS, kendi imajımız (Önerilen)".
- TEL K1 (sürüm 2), telefon anahtarının amacı: "Yeni 'voice-phone' amacı + onay (Önerilen)" — plan sürüm 2 onayı.
- SESI S2, gerçek ses kaydı: "En az 3 gönüllü, yazılı onayla (Önerilen)". Kayıtlar yalnızca GPU sunucusunda.
- SESI S3, söz sırası ayarlarının yeri: önerilen (kurum kısıtı). Yönetici kararı, TL'ye raporlandı.

**Sürüm 2 yönetici kararları** (teknik; TL'ye raporlanacak):
- numara tablosu `tenant_directory` deseniyle;
- `groups` sütunu yok, gruba kısıtlı asistan ya da ses telefonda karşılanmaz;
- telefon ucunda dakikalık sınır;
- yetim bağ için abonelik yerine çağrı anında red + gösterge.

## İzleme

| İstek | Madde |
|---|---|
| "asteriks ile telefon görüşmesi deneme" | Amaç, kabul ölçütleri 1–5, adımlar 1–13 |
| (görev özeti) aktarma ve kayıt kapalı; SIP yüzeyi, ARI kapalı, izin listesi | Kabul ölçütü 4, Asterisk taslağı, adım 10 |
| (görev özeti) Asterisk §8'de mi? | Değil (ölçüldü) → ADR-106, `TEL-ekler.md` |

## Sürüm geçmişi

**Sürüm 1 (4fc22497):** tasarım kapısı YENİDEN, security veto (`docs/denetim/2026-12-15-tel.md`).

**Sürüm 2, bulgu → madde:**

| Bulgu | Madde |
|---|---|
| Denetmen 1, security P3 (kiracı tablosu) | Sözleşme taslağı › voice tabloları ve fonksiyonlar; adım 3–4; riskli alanlar › Kiracı |
| Denetmen 2 (§2 hücresi) | `TEL-ekler.md` › §2 voice satırı; adım 2 |
| Denetmen 3 (HTTP bağımlılığı, sürümler) | Kabul ölçütü 4 › Modül ve dinleyici; Ön doğrulama › V1'in kaynak kısmı; ADR-106 Karar |
| Denetmen 4 (ADR metni) | `TEL-ekler.md` › ADR-106: Bağlam, Gerekçe, Reddedilenler, Geri dönüş, Durum |
| Denetmen 5 (modüller arası bağ, yönetim sözleşmesi) | Sözleşme taslağı › `PhoneNumbers`, bağ denetimi ve silme; adım 4b, 7 |
| Security P1 (anahtar amacı) | Sözleşme taslağı › platform ve harness; adım 5–6; K1 |
| Security P2 (gruplar, kısıtlar) | `groups` kaldırıldı; kabul ölçütü 2; telefon bileti sırası |
| Security T1, T2, T5, T6, T10, T11 | Asterisk taslağı (ağ, sırlar); kabul ölçütü 4; adım 3, 9, 10; Ön doğrulama V1–V3 |
| Security T3, T4, T7, T8, T9 | Asterisk taslağı, iç uç, adım 8 (teslim notu olarak da geçer) |
| Security önerisi (`CallKeys.admit`) | Telefon bileti sırası, kabul ölçütü 2 |
| Denetmen önerisi (Asterisk logları) | Kabul ölçütü 4 › Veri |

**Sürüm 3 (2026-12-15; adım 3 tetiği, voice-engineer):** `hisar_ops`'un `audit_log`'a (RLS'li, platform) yetkisi yok
ve `assistants`'ı okuyamıyor. TL kararı (aynen): "A: iki dar yazma fonksiyonu (Önerilen)" → sözleşme taslağı ›
yazma fonksiyonları, `hisar_ops` yalnızca SELECT, `PhoneNumbers`, bağ denetimi (yazmadan hemen önce, ayrı işlem);
adım 3, 4, 4b testleri. V1 keşfi: numara biçimi 3–15 hane, ilk hane 1–9 (CHECK + domain doğrulaması, voice-agent).
ADR-106 metni (d52f4154) değişmez: "yazan `hisar_ops`", "`audit_log`'una da yazılır" ve "bağı yazılırken studio
sözleşmesiyle denetlenir" ifadeleri yeni yolla da doğru.

**Sürüm 4 (2026-12-15; 4. tasarım kapısı YENİDEN, bulgu 1 B1 ve bulgu 2 §2; security UYGUN + U1–U6):** TL kararı
(aynen): "Sahip fonksiyonları, sürüm 4 (Önerilen)". Platform göçü 0117 `audit_append_ops`, studio göçü 0118
`studio_assistant_exists`; voice göçü 0119'a kaydı; voice yazma fonksiyonları ikisini tek işlemde çağırır (B1, §2,
T10). Sürüm 3'teki "ADR-106 metni değişmez" notu geri alındı: ADR-106 eki `TEL-ekler.md` §6. U1–U6 yeni yapıya göre
"Güvenlik şartları"nda; EXECUTE kapsamı testleri adım 2a, 2b, 4. Adım 1 tanımı gerçeğe uyduruldu (imaj ve
yapılandırma f6069f4e'de commit'lendi); adım 10 compose, ağ, kasa ve güvenlik duvarı. §2 hücresindeki ters tırnak
düzeltmesi (d52f4154) `TEL-ekler.md` §3'e harfiyen işlendi (anayasa değişikliği olarak TL'ye).
