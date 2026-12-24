# GSS — Genel sohbet sesi: görüşmede tek, sabit ses (Duru); kurum genel sohbet için sesini seçer ve dinler

**Durum: sürüm 2 (2026-12-22), TL onayı 2026-12-22 "Hepsine evet diyorum" (plan sürüm 2, K1 = b teyit, K3 istisnası verildi).** Sürüm 1 (2727df6e) TL onaylı ("Hepsi uygundur ."; maket
onaylı, K2 = dış ses API'si değişmez); tasarım kapısı: security Veto YOK (sekiz şart), denetmen YENİDEN (kayıt
`docs/denetim/2026-12-22-gss.md` §4–§5). Sürüm 2 dört bulguyu kapatır: önizleme ucu alan düzeyinde (adım 5), Kabul 3
sunucudan, katalog bilgisinin kaynağı, örneksizlik kuralı; şablon dosyası değişikliği çıkarıldı. Dal `claude/gss`
(main fa961428). Göç 1 (0129), yeni kısıt anahtarı 1.

## Sayfa 1 — TL için

- **TL isteği (2026-12-22, aynen):** "genel sohbette TTS her cümlede başka asistan sesi ile konuşuyor böyle bir bug var" · "görüşme varsayalına Duru olabilir, ancak müşteri yeni ses tanımladığında bunu değiştirmek isteyebilir. Dolayısı ile genel asistan ayarına ses özelliği açıldığında ses seçme hakkı da vermek lazım." · "Hepsi uygundur ." (sürüm 1, maket, K1 b, K2)
- **Sorun:** genel sohbetin sesli görüşmesi "Varsayılan" sesi kullanıyor; bu ses kayıt örneği olmayan, modelin her istekte rastgele konuşmacı ürettiği ses. Görüşme her cümleyi ayrı seslendirdiği için her cümle başka ses. Aynı hata sesi "Varsayılan" kalan her asistanda ve sesi verilmemiş memnuniyet anketi şablonunda da var.
- **Kabul 1 — tek ses:** genel sohbette ve sesi örneksiz hazır ses ("Varsayılan") olan her asistanda (telefon dahil) görüşme baştan sona aynı sesle konuşur: Duru. Örneksiz ses görüşmede hiç kullanılmaz; yalnız ses tasarlamada (aday üretme) ve dış ses API'sinde bugünkü gibi kalır (K2).
- **Kabul 2 — ses seçimi:** Ayarlar › Genel sohbet'te "Sesli görüşme" açıkken altında ses seçici: kullanılabilir hazır sesler ve kurumun herkese açık (gruba kısıtsız) onaylı sesleri. Seçilmemişse Duru. Anahtar kapalıyken seçici gizli, seçim saklanır. Yetkisi olmayan kişi salt okunur görür.
- **Kabul 3 — geçersiz ses:** "Varsayılan", bilinmeyen ses, başka kurumun sesi, onaysız, askıda, geri çekilmiş ya da gruba kısıtlı kurum sesi kaydedilmez (tek, ayırt etmeyen alan hatası). Seçili ses sonradan silinir, askıya alınır, geri çekilir, gruba kısıtlanır ya da kurulumda seslendirilemez olursa genel sohbet görüşmesi herkes için Duru ile konuşur; ayar ekranında "Seçili ses kullanılamıyor, görüşmede Duru kullanılıyor" uyarısı sunucunun bildirdiği duruma göre çıkar; sunucu kaydına içeriksiz uyarı satırı.
- **Kabul 4 — yeni asistan:** sihirbazda ses kanalı açılınca seçili ses Duru; listede "Varsayılan" görünmez. Sesi verilmemiş şablonlar (memnuniyet anketi) ve kayıtlı "Varsayılan" sesli asistanlar görüşmede Kabul 1 kuralıyla Duru konuşur; şablon dosyası ve asistan tanımları değişmez.
- **Kabul 5 — dinleme:** seçicide her sesin yanında "Dinle": hazır seste katalogdaki örnek kayıt, kurum sesinde sabit bir cümlenin filigranlı seslendirmesi; kişi başına saatlik sınır kurumdan.
- **Kabul 6 — tekrarı önleme:** ses kataloğunda görüşme sesi yoksa, örneksizse ya da "Varsayılan" dışında örneksiz hazır ses varsa servis açılmaz (test ve açılış denetimi).
- **Riskli alanlar:** güvenlik ve yetki — yeni ayar alanı, kurum sesinin genel sohbette herkese açılması ve **yeni dinleme ucu** (gerçek kişinin rızalı ses kaydına komşu; **security** bakar, sekiz şart teknik ekte) · veri (göç: genel asistan ayarına bir sütun, geri alınabilir; RLS mevcut tablo) · modüller arası sözleşme (voice: görüşme sesi kuralı, ses uygunluğu, dinleme; studio: genel asistan ayarı) · üretilen şema (genel asistan yanıtına iki alan, isteğe bir alan, yeni uç) · dış API: dokunulmaz (`/v1/audio` aynı, K2) · kalite veto alanı: şablon dosyasına dokunulmaz, parmak izi ve değerlendirme şartı değişmez (`ai-quality` bu turda bakar) · kiracı: mevcut desen, çapraz kurum testleri.
- **Kapsam dışı:** sihirbaz ses seçicisinin yeni seçiciye geçmesi (ayrı takip) · var olan asistan tanımlarının ya da şablon dosyalarının değiştirilmesi · ses stüdyosu ve sözlük önizlemesinin "Varsayılan" kullanımı · onay bekleyen sesin önizlemesi (mevcut kütüphane ucunda kalır) · E2E.
- **K1 — "Dinle" sürüm 1'deki okumayla mı?** TL "Hepsi uygundur ." dedi; yönetici okuması (b): bu işte yeni dinleme ucu. Öneri: (b) teyit (Kabul 5, adım 5). Alternatif: dinleme ayrı işe kalır, Kabul 5 ve adım 5–6 çıkar (yeni kısıt anahtarı ve istisna da düşer).
- **K3 — Erişim haritası satırı için tek seferlik sahiplik istisnası:** yeni dinleme ucunun izin satırı platform'un dosyasında (`access_map.py`) ve CI "her uç haritada" testi yüzünden aynı commit'te olmalı. Öneri: voice-engineer'ın uç commit'ine bu tek satır için TL istisnası (platform-engineer danışılır; GS adım 5a emsali). Alternatif: ucun yönlendiricisi ve satırı platform-engineer'a verilir (voice yolu başka sahipte yazılır; aynı istisnanın tersi).
- **Adım → sahip:** 1 platform (hazırlık: kısıt anahtarı, boş ses kapsamı) · 2 voice (görüşme sesi kuralı, katalog denetimi, uygunluk, dinleme servisi) · 3 platform (göç, ayar, uçlar, bilet, bağlama) · 4 frontend (seçici, uyarı, sihirbaz varsayılanı) · 5 voice (dinleme ucu, K3) · 6 frontend ("Dinle") · 7 yönetici (teslim kapısı) · 8 TL (sunucu, kulakla doğrulama).
- **Risk:** orta. Dinleme ucu ses verisine yeni okuma yolu (şartlarla sınırlı); kayıt defteri olmayan kurulumda Duru seslendirilemez (sunucuda açık, yerelde ses rolü yok).

## Teknik ek

### Kararlar

| No | Konu | Karar |
|---|---|---|
| Y1 | Anahtar kapalıyken | Seçici gizli, seçim saklanır |
| Y2 | Seçici bileşeni | Yeni paylaşılan ses seçici (shadcn `radio-group`); sihirbazın geçişi bu işte yok |
| Y3 | "Dinle" | Sürüm 1 TL onayı, yönetici okuması (b): bu işte yeni uç (K1 teyit) |
| Y4 | Kayıtlı "default" | Tanımlar ve şablon dosyası değişmez, bilette örneksizlik kuralıyla Duru'ya çözülür. Gerekçe: yayımlanmış sürüm satırı değişmez (göç 0036), tanım değişikliği parmak izini ve değerlendirme şartını (ADR-043) etkiler; şablon `version` artışı bütün kurulumlara gereksiz "şablonda v3" bildirimi gönderir (denetmen önerisi) |
| Y5 | Kullanılamayan seçili ses | Genel bilet Duru (herkes için aynı); uyarı sunucudan (`voice_available`, bulgu 2 seçenek i) |
| Y6 | Kısıtlı kurum sesi | Genel sohbette seçilemez: yalnız onaylı ve `allowed_groups` boş kurum sesi |
| Y7 | Yetkisiz kişi | Salt okunur; izin `can(me, "studio.assistants.manage")` ile, ses listesine bağlı değil |
| Y8 | Örneksizlik kuralı (bulgu 4) | İkisi birden: kural "örneksiz hazır ses → görüşme sesi" (adlı değere bağlı değil) **ve** katalog denetimi "örneksiz hazır ses yalnız `DEFAULT_VOICE`, görüşme sesi örnekli" (testli). Gerekçe: kural geleceğe dayanıklı, denetim katalog sürprizini açılışta yakalar; biri diğerinin testidir |
| Y9 | Katalog bilgisinin kaynağı (bulgu 3) | Portal açılışında voice'un katalog yükleyicisi + ailesi + kayıt defteri durumundan "hazır ses → örnekli mi, seslendirilebilir mi" bilgisi bir kez; `PgVoiceTables`'a `partial` ile (`VoiceTablesFor` imzası değişmez). Bağlanmayan süreçte soru `_NoVoices` deseniyle hata verir, sessiz boş küme yok |

### Bugün (ölçüldü, main fa961428)

- Genel bilet: `apps/portal_api/views/voice_ticket_service.py:77` `general_ticket`, `:88-91` `VoiceChannel()` →
  `studio/contract/voice_channel.py:26` `DEFAULT_VOICE`; `voice/contract/core.py:29` `DEFAULT_VOICE = "default"`.
  Asistan ve telefon biletleri tanımın sesini aynen taşır (`_ticket`); `usable` reddi 403 `voice_not_allowed`.
- `catalog/voices/default.yaml` örneksiz; `services/speech_service.py:176-182` örneksiz hazır seste kayıt defterine
  yükleme yok → VoxCPM2'ye referanssız `default` → istek başına rastgele konuşmacı (`design_service.py:57-58` bilerek
  kullanır, sabit cümlesi `SAMPLE_TEXT` :36). `duru.yaml` örnekli (`samples/duru.wav`, `hpduru`, `voxcpm`).
- `domain/voices.py::for_family` (:74) yalnız `DEFAULT_VOICE`'un varlığını denetler. Örnekli hazır ses yalnız kayıt
  defteri varsa listelenir ve seslendirilir (`speech_service.py:89-95`, `:176-178`); `SpeakerSync.available`
  (`services/speakers.py:26`) yapılandırmadan (kayıt defteri tanımlı mı).
- `Speech.usable` (`core.py:371`): hazır seste her zaman True, kurum sesinde varlık + grup; durum seslendirmede
  (`_clone_record` :198-215). `Speech.voices(caller)` gruplu sesi grup üyesine ve modül iznine de listeler
  (`may_use_voice`, `access.py:27-37`). `synthesize(preview=True)` hem kanal `preview` yazar hem onay bekleyeni kabul
  eder (`_clone_record(preview=True)`); onay bekleyen önizlemesi `POST /voice/library/{id}/preview`
  (`api/voice/library.py:189`, `voice.library.manage`).
- Genel ayar: `tenant_general_assistant` (docs/02:557), `studio/contract/records.py::GeneralAssistantSettings` (:285;
  `reasoning_effort` boş olabilen sütun emsali, göç 0125), `adapters/pg_general_assistant.py`,
  `services/settings.py::GeneralAssistantService` (`ASSISTANTS_MANAGE`, `general_assistant.changed`), uçlar
  `api/studio/tenant_settings.py:43,52` (GET `chat.use`, PUT `studio.assistants.manage`, `access_map.py:261-262`);
  docs/03:529-545. Son göç `0128_kpa_projects.py`.
- Studio'nun aynı işlemdeki ses okuması `VoiceAccess.groups()` (`access.py:46`); uygulayıcı
  `voice/adapters/pg_tables.py::PgVoiceAccess` (:44) `(session, tenant_id)`; bağlama
  `apps/shared/wiring/transaction.py:208` `voice=PgVoiceTables`, boş kapsam `_NoVoices` (:66). Görünüm birimi
  `apps/shared/views/ports.py::ViewUnit` sesleri taşımıyor.
- Ses listesi `GET /voice/voices` (`voice.use`, `access_map.py:360`); `VoiceOut` grup bilgisi taşımaz.
- Hız sınırı deseni `hisar_core.ratelimit.RateBucket` (ör. `conversations/services/attachments.py:30` kişi başına).
- Şablon `catalog/satisfaction-survey.yaml:17-22` ses vermez → `VoiceChannelIO.voice` varsayılanı `default`; SGT aynı
  dosyaya yalnız `listed: false` ekler (bu plan dosyaya dokunmaz).
- Ön yüz: `lib/voice.ts:4`, `wizard-values.ts:39`, `voice-channel-card.tsx:47-62`,
  `features/tenant/components/general-capability-switches.tsx:67-73` (`:133` alt alan deseni), `lib/voices/api.ts:14-18`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Görüşme varsayılan sesi | (a) voice sözleşmesinde adlı sabit (`DEFAULT_VOICE` emsali) + katalog denetimi; (b) YAML'da işaret alanı | (a); (b) yükleyici, şema ve ön yüze yeni alan ister. Ön yüz sabiti `lib/voice.ts`'te aynı değerle (bugünkü desen) |
| Tutarlı ses | modele tohum / ayar; mevcut kayıt defteri | Tutarlılık yalnız örnek kaydıyla (`ensure_preset`); yeni teknoloji yok |
| Kayıtlı "default" | göç / şablon sürümü / bilette kural | Bilette kural (Y4, Y8) |
| Uygunluk (kaydetme, okuma, bilet) | router'da `Speech.voices` / `Speech.usable` / `VoiceAccess`'e aynı işlemde tek soru | Tek soru `VoiceAccess`'te (studio zaten `uow.voices` kullanır; görünüm birimine de eklenir). `voices()` grup üyesine gruplu sesi de verdiği için tek başına yetmez (bulgu 2); bilette ayrıca üyelik (şart 2) |
| Ekrandaki uyarı | liste karşılaştırması / sunucu alanı | Sunucu alanı `voice_available` (liste grup bilgisi taşımaz) |
| Dinleme | `/voice/speech` serbest metin / kütüphane önizleme ucu / yeni uç | Yeni uç: sabit cümle (`SAMPLE_TEXT`, mevcut), hazır seste katalog örneği (yükleyici zaten okuyor), kurum sesinde mevcut `SpeechService` filigran + kayıt yolu; kota `RateBucket` |
| Ses seçici | `NativeSelect` / `components/ui/radio-group` | radio-group (Y2); yeni bağımlılık yok |

Yama şüphesi (§1.1): yok. Kural sözleşmede adlı ve örneksizlik üzerinden (Y8), açılış denetimi ve testle korunur.

### Modül (§2) ve sözleşme taslağı (alan düzeyi)

- **voice sözleşmesi:** görüşme sesi sabiti (`duru`). `VoiceAccess`'e iki soru (aynı işlem): (1) görüşme için ses
  kimliği → örneksiz hazır sesse görüşme sesi, değilse aynen; (2) ses kimliği genel sohbete uygun mu → uygunsa boş,
  değilse sabit neden kodu (`StrEnum`: `not_found`, `not_approved`, `restricted`, `unavailable`, `sampleless`). Uygun:
  ailede, örnekli ve kayıt defteri hazır hazır ses; ya da aynı kurumda `approved`, `allowed_groups` boş ve kayıt defteri
  hazır kurum sesi. `Speech`'e dinleme: (çağıran, ses kimliği) → ses akışı (servis adım 2, uç adım 5). `DEFAULT_VOICE`, `/v1/audio`,
  ses tasarlama değişmez.
- **Katalog:** `for_family` görüşme sesinin ailede ve örnekli olduğunu, örneksiz hazır sesin yalnız `DEFAULT_VOICE`
  olduğunu denetler (yoksa süreç açılmaz). Hazır ses bilgisi (Y9) voice adaptöründe, bağlama platform'da.
- **studio:** `GeneralAssistantSettings.voice: str | None` (boş = görüşme sesi). Kaydetmede soru (2), uygun değilse
  422 `validation_error` (`field: voice`, tek ileti; varlık ya da durum sızmaz). Okumada `voice_available` aynı sorudan
  (ayarlanmamışsa görüşme sesi için). Denetim ayrıntısına yalnız ses kimliği.
- **Veri:** `tenant_general_assistant.voice TEXT NULL`, `CHECK (length(voice) BETWEEN 1 AND 40)`, göç 0129, downgrade
  sütunu siler; RLS ve FORCE mevcut, FK yok.
- **Portal (üretilen şema; ADR-098 ek 2):** `GeneralAssistantIn.voice: str | None`, varsayılanı `None`, gönderilmezse
  değişmez, `null` boşaltır (`model_fields_set`, RE emsali). `GeneralAssistantOut.voice: str | None` ve
  `voice_available: bool | None`, ikisinin de varsayılanı `None` ve başka varsayılan değeri yok → üretilen tipte
  `voice?: string | null`, `voice_available?: boolean | null`; kaynak adımında ön yüz derlemesi kırılmaz. Daraltılmayacak,
  çünkü `voice: null` "seçilmedi, görüşme sesi", `voice_available: null` "değerlendirilmedi (kurulumda seslendirme
  rolü kapalı)" anlamında. İzinler değişmez.
- **Bilet:** genel → ayardaki ses (boşsa görüşme sesi) soru (2)'den geçer **ve** `Speech.voices(identity)` içindeyse o;
  değilse görüşme sesi + log (şart 5). Asistan ve telefon → yalnız soru (1) (`usable`'dan önce); 403 / 409 dalları
  bugünkü gibi (şart 3). Biletin sesi istekten gelmez (şart 4). `VoiceChannel` / `VoiceChannelIO` varsayılanları
  değişmez. voice-agent `session.py:88` yedeği değişmez (bilet sesi her zaman dolu, testle).

### Güvenlik şartları (security §4, teslimde denetlenir)

1. Kaydetmede uygunluk sözleşmede, aynı işlemde; tek, ayırt etmeyen 422 `validation_error` `field: voice` ("default",
   bilinmeyen, başka kurumun sesi, taslak, rıza bekleyen, onay bekleyen, askıda, geri çekilmiş, gruplu); ileti varlık
   ya da durum sızdırmaz; gerçek Postgres sözleşme testi bütün dallar, başka kurumun onaylı grupsuz sesi ve `allowed_keys`
   dolu grupsuz ses (kişi kanalında uygun) dahil.
2. Bilette aynı kural: soru (2) **ve** `Speech.voices(identity)` üyeliği; yalnız üyelik yetmez. Test: onaylı grupsuz ses
   kayıtlı → gruba kısıtlanır → grup üyesi bilet alır → ses Duru.
3. Duru'ya düşüş yalnız genel bilette; asistan / telefon biletinde yalnız örneksiz ses çözülür (`usable`'dan önce),
   kısıtlı ses 403, kanal kapalı 409 kalır; üç bilet türü için test.
4. Biletin ses alanı istekten gelmez; kurum ve kişi `principal`'dan, ses sunucudaki ayardan (§7.17).
5. `voice.general_voice_fallback`: logger `hisar.voice`, `extra=` yalnız kurum kimliği, ses kimliği, sabit neden kodu
   (`StrEnum`); ses adı, açıklama, kişi adı / kimliği yok; biçim testle sabit.
6. `general_assistant.changed` ayrıntısına yalnız ses kimliği; ayarı yazan işlemle aynı işlemde; `by` korunur.
7. Göç 0129: RLS ve FORCE değişmez, `TEXT NULL` + uzunluk CHECK, FK yok, `hisar_ro` değişmez, downgrade yazılı.
8. Dinleme ucu (adım 5): a) yol portal `/voice/…` (dışarıda `/api/voice/`, mevcut Traefik kuralı), izin `voice.use`,
   `access_map.py` satırı (K3); b) serbest metin yok, cümle sunucuda sabit (`SAMPLE_TEXT`); c) hazır seste katalog örneği,
   yalnız açılışta yüklenen katalog sözlüğünden, istek değeri dosya yoluna girmez; d) kurum sesinde ham örnek
   (`sample_key`) **asla**; sabit cümlenin `SpeechService` seslendirme yolundan filigranlı çıktısı, seslendirme kaydı
   (kanal `preview`, aktör); e) kurum sesinde yalnız `approved` ve `may_use_voice` uyan ses (`_clone_record(preview=False)`),
   onay bekleyen yalnız mevcut kütüphane önizleme ucunda; erişilemeyen / başka kurumun sesi `unknown_voice`; f) kişi
   başına `RateBucket`, yeni kısıt anahtarı (adım 1), seslendirme kurumun ses kullanımına sayılır; g) kurum sesi
   yanıtında `Cache-Control: private, no-store`; ses, metin, bayt boyutu loga ya da metriğe girmez, yalnız ses kimliği
   ve sonuç; h) testler: mutlu yol, yetkisiz 403, geçersiz ses, çapraz kurum; ayrıca onay bekleyen reddi, hazır seste
   gövde = katalog örneği, kurum sesinde ham örnek yok + filigran + seslendirme kaydı.

### Etki haritası (§10, ADR-102 madde 4)

- `DEFAULT_VOICE` (`git grep -n DEFAULT_VOICE`): değişen `voice/domain/voices.py` (adım 2), `voice_ticket_service.py`
  (adım 3), `lib/voice.ts`, `wizard-values.ts`, `voice-channel-card.tsx` (adım 4). Değişmeyen (bilet kuralı ya da dış
  sözleşme): `voice/api/public.py:81`, `core.py:66`, `design_service.py:58`, `api/voice/studio.py:65`,
  `voice_channel.py:26,82`, `apps/shared/api/templates.py:82`, `tts-panel.tsx:39`, `lexicon-panel.tsx:238`, göç 0111,
  `.claude/agents/voice-engineer.md:125` (anlatım doğru kalır).
- `VoiceAccess` uygulayıcıları: `PgVoiceAccess` (adım 2), `tests/contracts/voice/fakes/voice_access.py::FakeVoiceAccess`
  (adım 2, voice sahibi), `apps/shared/wiring/transaction.py::_NoVoices` (adım 1, platform; protokolden önce eklenir ki
  adım 2 commit'i yeşil kalsın), bağlama `tenant_scope` ve `ViewUnit.voices` (adım 3).
- Testler: `tests/portal_api/unit/test_voice_ticket_service.py:159` (kırmızı → yeşil), `:181-185` (`speech.seen`
  beklentisi görüşme sesi), `tests/portal_api/api/test_voice_agent_general_api.py:56` (adım 3);
  `tests/modules/voice/test_voice_domain.py`, `tests/contracts/voice` (adım 2); `tests/contracts/studio`, ayar API
  testleri (adım 3). Değişmeyen (asistan tanımında `default` saklama, bilete girmiyor):
  `tests/portal_api/api/test_assistant_levels_api.py:211`, `tests/modules/studio/test_dependencies.py:113`,
  `tests/modules/voice/test_watermark_use.py:59`, `tests/db/test_dz6_voice_id_migration.py`.
- `GeneralAssistantSettings` okuyanları (`harness/services/assistant_resolver.py`, `pg_assistant_catalog.py`,
  `contract/services.py`): eklemeli alan, değişmez. Ön yüz `features/tenant/schemas.ts`,
  `general-assistant-settings.test.tsx` (adım 4).
- Belgeler: docs/02 (sütun; :912 ses cümlesi), docs/03 (genel asistan uçları, bilette ses kuralı, dinleme ucu), docs/10
  (ayar ekranı), docs/11 (yeni kısıt), `catalog/voices/default.yaml` yorumu.
- Eval: yok; şablon dosyası değişmez (ai-quality: parmak izi ve değerlendirme şartı etkilenmez).

### Adımlar

1. **platform-engineer** — `hisar_core.limits.Limit` + `infra/limits.toml` satırı `voice_previews_per_hour` (kişi
   başına, önerilen varsayılan 30; `Bağlı dosya:` devops danışıldı; panel grubu "voice"; yeni anahtar → `make up-app`,
   bütün uygulama servisleri yeniden kurulur), docs/11; `_NoVoices` yeni sorularda "bağlanmadı" hatası. Test: kısıt
   tablosu testleri, hedefli.
2. **voice-engineer** — `backend/modules/voice/{contract,domain,adapters,services}`: görüşme sesi sabiti, sorular (1)
   ve (2), `for_family` denetimi (Y8), hazır ses bilgisi (Y9), `Speech`'e dinleme servisi (şart 8 b–g; uç adım 5'te);
   `FakeVoiceAccess`; `catalog/voices/default.yaml` yorumu. Testler: birim (kural; katalogda görüşme sesi yok, örneksiz,
   ikinci örneksiz hazır ses → hata; gerçek `catalog/voices` yüklenir), sözleşme (gerçek Postgres + sahte; şart 1 dalları,
   çapraz kurum), dinleme servisi (şart 8 h servis düzeyi).
3. **platform-engineer** (göç başı) — göç 0129; studio ayar alanı, adaptör, servis doğrulaması, `voice_available`,
   denetim; portal şemaları ve uçlar; `ViewUnit.voices`, `tenant_scope` bağlaması (Y9); `voice_ticket_service.py`
   (şart 2–5); `npm run gen:api` (`Bağlı dosya:`); ön yüz `tsc -b` ve S18 testleri yeşil; docs/02, docs/03. Testler:
   kırmızı → yeşil `test_general_ticket_is_the_general_assistant_without_version_or_outcome` (ses Duru); bilet dalları
   (şart 2, 3, 5); API: PUT kabul, `null`, 422 dalları **başka kurumun ses UUID'si dahil**, yetkisiz 403, GET
   `voice` / `voice_available`; göç upgrade → downgrade → upgrade (fikstür).
4. **frontend-engineer** (maket onaylı) — ses seçici (`components/shared` ya da `lib/voices`), `general-capability-
   switches.tsx`, `features/tenant/schemas.ts`, `lib/voice.ts`, `wizard-values.ts`, `voice-channel-card.tsx`, docs/10.
   Davranış: Y1, Y5 (uyarı `voice_available === false`), Y7; ses listesi 403 / hata verirse (`voice.use`'suz yönetici,
   teslim notu a) seçici yerine bilgi satırı ve tekrar dene, uyarı ve öteki alanların kaydı çalışır; süzülmüş liste
   boşsa (kayıt defteri kapalı, teslim notu b) bugünkü "ses modelleri kapalı" notu ve tek seçenek Duru, sihirbazda da
   aynı; tanımı `default` olan asistan sihirbazda Duru seçili görünür, kaydedilince Duru yazılır. Vitest: dört durum,
   gizli / görünür, uyarı, salt okunur, liste 403, 422 alana, sihirbaz varsayılanı; 1440 / 390, açık / koyu.
5. **voice-engineer** (K1 teyidi ve K3 istisnasıyla) — `apps/portal_api/api/voice` altında
   `POST /voice/voices/{voice_id}/preview` (gövdesiz; `voice_id` hazır ses kimliği ya da kurum sesi UUID'si, ≤ 40):
   yanıt `audio/wav` (mevcut ses yanıtı yardımcısı), `Cache-Control: private, no-store` (hazır ve kurum sesinde tek
   kural); hız sınırı kişi başına (adım 1 anahtarı); hatalar mevcut kodlar (`unknown_voice` 422, `voice_unavailable` 409,
   `speech_disabled` 503, hız sınırı 429); `access_map.py` satırı `voice.use`; `npm run gen:api`; docs/03. Testler:
   şart 8 h API düzeyinde.
6. **frontend-engineer** — seçicide "Dinle" (oynat / durdur, yükleniyor, hata ve 429 Türkçe; bir anda tek ses),
   vitest (başarı, 403, 429, ağ hatası).
7. **Yönetici** — teslim kapısı: reviewer + auditor + **security** (şart 1–8; voice-agent'ın bilet sesini voice-service
   `_prepare` yolundan seslendirdiğinin okunması) + ai-quality; tam koşu bir kez (`backend-gates`, `frontend-gates`).
8. **TL** — push; sunucuda `infra/host/update.sh` (göç 0129 + yeni kısıt anahtarı: bütün uygulama servisleri);
   kulakla: genel sohbette 5+ cümle tek ses (Duru), başka hazır ses seçip dinle + görüşme, "Varsayılan" sesli eski bir
   asistanla görüşme, seçili kurum sesini gruba kısıtla / geri çek → ekranda uyarı + görüşme Duru.

### Doğrulama

- Kapılar `backend-gates` / `frontend-gates`; `uv run alembic heads` tek baş; `test_openapi_contract.py`;
  `test_access_map.py`.
- Sunucuda bilet ses alanı `duru` ya da seçili ses; `voice.general_voice_fallback` yalnız düşmede; dinleme kayıtları
  seslendirme kaydında kanal `preview`.

### İzleme

| İstek | Madde |
|---|---|
| "her cümlede başka asistan sesi ile konuşuyor" | Sorun; Kabul 1, 4, 6; Y8; adım 2–3 |
| "görüşme varsayılanı Duru olabilir" | Görüşme sesi sabiti; Kabul 1, 4 |
| "müşteri yeni ses tanımladığında bunu değiştirmek isteyebilir" | Kabul 2, 3; Y5, Y6; adım 3–4 |
| "ses özelliği açıldığında ses seçme hakkı da vermek lazım" | Kabul 2; Y1; adım 4 |
| "Hepsi uygundur ." (K1 b) | Kabul 5; K1 teyit; adım 5–6 |
