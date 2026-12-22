# GSS — Genel sohbet sesi: görüşmede tek, sabit ses (Duru); kurum genel sohbet için sesini seçer

**Durum: sürüm 1 (2026-12-22), TL onayı 2026-12-22 "Hepsi uygundur ." — maket onaylı; K1 = b (yönetici önerisi: önizleme okuma ucu, adım 5 bu işte); K2 = öneri (dış ses API'si değişmez).** Dal `claude/gss` (main fa961428). Maket hazır
(`scratchpad/gss-maket/index.html`), TL onayı bekliyor; ön yüz kodu maket onayından sonra. Göç 1 (0129).

## Sayfa 1 — TL için

- **TL isteği (2026-12-22, aynen):** "genel sohbette TTS her cümlede başka asistan sesi ile konuşuyor böyle bir bug var" · "görüşme varsayalına Duru olabilir, ancak müşteri yeni ses tanımladığında bunu değiştirmek isteyebilir. Dolayısı ile genel asistan ayarına ses özelliği açıldığında ses seçme hakkı da vermek lazım."
- **Sorun:** genel sohbetin sesli görüşmesi "Varsayılan" sesi kullanıyor; bu ses kayıt örneği olmayan, modelin her istekte rastgele konuşmacı ürettiği ses. Görüşme her cümleyi ayrı seslendirdiği için her cümle başka ses. Aynı hata sesi "Varsayılan" kalan her asistanda ve memnuniyet anketi şablonunda da var.
- **Kabul 1 — tek ses:** genel sohbette ve sesi "Varsayılan" olan her asistanda (telefon dahil) görüşme baştan sona aynı sesle konuşur: Duru. Rastgele ses görüşmede hiç kullanılmaz; yalnız ses tasarlamada (aday üretme) ve dış ses API'sinde bugünkü gibi kalır (K2).
- **Kabul 2 — ses seçimi:** Ayarlar › Genel sohbet'te "Sesli görüşme" açıkken altında ses seçici: hazır sesler ve kurumun herkese açık onaylı sesleri. Seçilmemişse Duru. Anahtar kapalıyken seçici gizli, seçim saklanır. Yetkisi olmayan kişi salt okunur görür.
- **Kabul 3 — geçersiz ses:** "Varsayılan", bilinmeyen ses, onaysız ya da gruba kısıtlı kurum sesi kaydedilmez (alan hatası). Seçili kurum sesi sonradan silinir, askıya alınır, geri çekilir ya da kısıtlanırsa görüşme kesilmez, Duru ile konuşur; ayar ekranında "Seçili ses kullanılamıyor, görüşmede Duru kullanılıyor" uyarısı; sunucu kaydına içeriksiz uyarı satırı.
- **Kabul 4 — yeni asistan:** sihirbazda ses kanalı açılınca seçili ses Duru; listede "Varsayılan" görünmez. Memnuniyet anketi şablonu Duru ile gelir.
- **Kabul 5 — tekrarı önleme:** ses kataloğunda görüşme sesi yoksa ya da örneksizse servis açılmaz (test ve açılış denetimi).
- **Riskli alanlar:** güvenlik ve yetki (yeni ayar alanı, kurum sesinin genel sohbette herkese açılması; **security** tasarımda bakar) · veri (göç: genel asistan ayarına bir sütun, geri alınabilir; RLS mevcut tablo) · modüller arası sözleşme (voice: görüşme sesi kuralı ve ses uygunluğu; studio: genel asistan ayarı) · dış API: dokunulmaz (`/v1/audio` varsayılanı aynı kalır, K2) · kalite veto alanı: katalog şablon dosyası (`ai-quality` danışılır, talimat değişmez) · kiracı: mevcut desen.
- **Kapsam dışı:** sihirbaz ses seçicisinin yeni seçiciye geçmesi (ayrı takip) · var olan asistan tanımlarının göçle değiştirilmesi (bilette çözülür, teknik ek Y2) · "Dinle" önizlemesi (K1'e bağlı) · ses stüdyosu ve sözlük önizlemesinin "Varsayılan" kullanımı · E2E.
- **K1 — Seçicide "Dinle" olsun mu?** Öneri: bu işte yok; seçici adı ve açıklamayla çalışır, gerekirse ayrı küçük işte yeni okuma ucu (hazır sesin katalog örneği + kurum sesinin kısa önizlemesi). Alternatif a: var olan seslendirme ucuyla sabit cümle (her dinleme kotaya ve ses kaydına yazılır, ses izni ister). Alternatif b: bu planda yeni okuma ucu (adım 5, "TL seçerse").
- **K2 — Dış ses API'sinin varsayılan sesi de Duru olsun mu?** Öneri: bu işte değişmez (dış sözleşme; cümle cümle isteyen dış istemci sesi kendisi seçer); istenirse ayrı iş, public-api-engineer onayı ve duyuruyla. Alternatif: bu planda Duru yapılır (dış sözleşme değişikliği, yeni tasarım kapısında public-api).
- **Adım → sahip:** 1 voice (görüşme sesi kuralı, katalog denetimi, ses uygunluğu) · 2 platform (göç, ayar, uçlar, bilet, şablon) · 3 frontend (maket onayından sonra: seçici, sihirbaz varsayılanı) · 4 yönetici (teslim kapısı) · 5 voice "TL seçerse" (K1 b) · 6 TL (sunucu, kulakla doğrulama).
- **Risk:** düşük-orta. Duru örnek kaydı modelin ses kayıt defterine yüklenemeyen kurulumda Duru seslendirilemez (bugün sunucuda kayıt defteri açık; yerelde ses rolü yok).

## Teknik ek

### Yönetici kararları (2026-12-22, koordinatör)

| No | Konu | Karar |
|---|---|---|
| Y1 | Anahtar kapalıyken | Seçici gizli, seçim saklanır |
| Y2 | Seçici bileşeni | Yeni paylaşılan ses seçici (shadcn radio-group); sihirbazın geçişi bu işte yok (ayrı takip) |
| Y3 | "Dinle" | Plan "Dinle"siz çalışır; K1 b seçilirse adım 5 |
| Y4 | "Varsayılan" | Genel ayarda sunucu reddeder, ön yüz listeden süzer; kayıtlı asistan tanımlarındaki "default" bilette Duru'ya çözülür, göç yok (gerekçe aşağıda) |
| Y5 | Kullanılamayan seçili ses | Görüşme Duru; ekranda uyarı ses listesi karşılaştırmasıyla (yanıt şeması uyarı alanı taşımaz) |
| Y6 | Kısıtlı kurum sesi | Genel sohbette seçilemez: yalnız grupsuz (herkese açık) onaylı kurum sesi; security noktası |
| Y7 | Yetkisiz kişi | Salt okunur görür (bugünkü ayar ekranı deseni) |

Y4 gerekçesi: yayımlanmış sürüm satırları değişmez (`assistant_versions_immutable`, göç 0036); tanımı değiştirmek parmak
izini ve değerlendirme şartını (ADR-043) etkiler, kurumun taslaklarına izinsiz dokunur. Bilette çözmek tek kural
(voice sözleşmesinde), bütün biletlerde aynı, geri alınabilir.

### Bugün (ölçüldü, main fa961428)

- Genel bilet: `apps/portal_api/views/voice_ticket_service.py:77` `general_ticket`, `:88` `VoiceChannel()` →
  `modules/studio/contract/voice_channel.py:26` `DEFAULT_VOICE`; `modules/voice/contract/core.py:29`
  `DEFAULT_VOICE = "default"`. Asistan ve telefon biletleri tanımın sesini aynen taşır (`_ticket`, aynı dosya).
- `catalog/voices/default.yaml`: örneksiz, `engine_voice: default`. `services/speech_service.py:176-182` örneksiz
  hazır seste kayıt defterine yükleme yapmaz → VoxCPM2'ye referanssız `default` → istek başına rastgele konuşmacı
  (`design_service.py:57-58` ses tasarlama bunu bilerek kullanır; `contract/core.py:325`). `duru.yaml` örnekli
  (`samples/duru.wav`, `engine_voice: hpduru`, aile `voxcpm`).
- `domain/voices.py::for_family` (:74) yalnız `DEFAULT_VOICE`'un varlığını denetler; örnekli hazır ses yalnız kayıt
  defteri varsa listelenir (`speech_service.py:90-95`) ve seslendirilir (`:176-178`, yoksa 503).
- `Speech.usable` (`core.py:371`, `speech_service.py:97-103`): hazır seste her zaman True, kurum sesinde yalnız varlık +
  grup; durum (onay, askı, geri çekme) seslendirmede denetlenir (`_clone_record` :198-215, 409 `voice_unavailable`).
  `Speech.voices(caller)` (:89-95) = kullanılabilir hazır sesler + çağırana açık onaylı kurum sesleri.
- Genel ayar: `tenant_general_assistant` (docs/02:557), `studio/contract/records.py::GeneralAssistantSettings` (:285;
  ses alanı yok; `reasoning_effort` boş olabilen sütun emsali, göç 0125), adaptör `adapters/pg_general_assistant.py`,
  servis `services/settings.py::GeneralAssistantService.save` (`Perm.ASSISTANTS_MANAGE`, denetim
  `general_assistant.changed` içeriksiz), uçlar `api/studio/tenant_settings.py:43,52` (GET `chat.use`, PUT
  `studio.assistants.manage`, `access_map.py:261-262`), şema `GeneralAssistantIn/Out`; docs/03:529-545. Son göç
  `0128_kpa_projects.py`. Studio'nun ses okuması bugün yalnız `VoiceAccess.groups()` (`voice/contract/access.py:46`,
  aynı işlemde; adaptör `voice/adapters/pg_tables.py`).
- Kurum sesi kısıtı: `may_use_voice` (`access.py:27`): portal kişisinde yalnız `allowed_groups`; `allowed_keys` API
  anahtarına.
- Şablon: `catalog/satisfaction-survey.yaml:17-22` (`version: 2`) ses vermez → `apps/shared/api/templates.py:82`
  `VoiceChannelIO.voice` varsayılanı `default`. **SGT (`claude/sgt`, adım 2) aynı katalog dosyalarına dokunur**: bu
  dosyanın adımı SGT main'e birleştikten sonra.
- Ön yüz: `lib/voice.ts:4` `DEFAULT_VOICE`; `features/assistants/wizard-values.ts:39` (`VOICE_OFF.voice`);
  `wizard/voice-channel-card.tsx:47-62` (liste boşsa "Varsayılan" seçeneği); ayar ekranı
  `features/tenant/components/general-capability-switches.tsx:67-73` (sesli görüşme anahtarı; web araması alt alanı
  deseni `:133`); ses listesi `lib/voices/api.ts:14-18` (`GET /voice/voices`, `voice.use`; `VoiceOut` kısıt bilgisi
  taşımaz).
- GSA kararı K2 (2026-12-20) genel sohbette ses seçimini reddetmişti; bu iş TL'nin yeni isteğiyle açar.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Görüşme varsayılan sesi | (a) voice sözleşmesinde adlı sabit (`DEFAULT_VOICE` emsali) + katalog denetimi; (b) katalog YAML'ında işaret alanı | (a). (b) yükleyici, şema ve ön yüze yeni alan ister; tek ses için gereksiz. Ön yüz sabiti `lib/voice.ts`'te sunucuyla aynı değerle (bugünkü desen) |
| Örneksiz sesin görüşmede kullanılmaması | VoxCPM2'ye sabit tohum / ayar; kayıt defteri (mevcut) | Modelin referanssız sesi rastgele; tutarlılık yalnız örnek kaydıyla (mevcut kayıt defteri yolu, `speakers.ensure_preset`). Yeni teknoloji yok |
| Kayıtlı "default" sesler | göç / bilette çözme | Bilette çözme (Y4); tek sözleşme kuralı |
| Kaydederken ses doğrulama | portal router'da `Speech.voices` / studio'da `Speech` / voice sözleşmesine aynı işlemde uygunluk | Sözleşmede aynı işlem: `VoiceAccess`'e uygunluk sorusu (studio zaten aynı işlemde `uow.voices` kullanır; router'a iş kuralı yok, kişi anahtarı gerekmez) |
| Bilette kullanılabilirlik | `Speech.usable` (durum bakmaz) / `Speech.voices` (mevcut) | `Speech.voices(identity)` üyeliği: onay, askı, grup ve kayıt defteri tek yerde; sözleşme değişmez |
| Ses seçici | sihirbazın `NativeSelect`'i / shadcn `radio-group` (`components/ui/`) | radio-group (Y2); yeni bağımlılık yok |
| Uyarı | yanıt şemasına alan / liste karşılaştırması | Liste karşılaştırması (Y5), şema değişmez |

Yama şüphesi (§1.1): yok. "default" → Duru çözümü özel durum dalı değil, sözleşmede adlı kural ("görüşmede örneksiz
hazır ses kullanılmaz"); açılış denetimiyle korunur.

### Modül (§2) ve sözleşme taslağı (alan düzeyi)

- **voice sözleşmesi:** görüşme sesi sabiti (`duru`); saf kural: görüşme için ses kimliği → `default` ise görüşme sesi,
  değilse aynen. `VoiceAccess`'e: ses kimliği genel sohbete uygun mu (örnekli hazır ses ya da onaylı ve
  `allowed_groups` boş kurum sesi; `default` hayır). Katalog: `for_family` görüşme sesinin ailede ve örnekli olduğunu
  denetler (yoksa süreç açılmaz). `DEFAULT_VOICE`, `/v1/audio` ve ses tasarlama değişmez.
- **studio:** `GeneralAssistantSettings.voice: str | None` (boş = görüşme sesi); kaydetmede `uow.voices` ile uygunluk,
  değilse 422 `validation_error` (`field: voice`; yeni hata kodu yok); denetim ayrıntısına `voice` (kimlik, içerik değil).
- **Veri:** `tenant_general_assistant.voice TEXT NULL` (≤ 40, CHECK), göç 0129, downgrade sütunu siler; RLS mevcut.
- **Portal:** `GeneralAssistantIn.voice: str | None = None` (gönderilmezse değişmez, `null` boşaltır;
  `model_fields_set`, RE emsali); `GeneralAssistantOut.voice: str | None = None` (varsayılan değersiz → üretilen tipte
  `?:`; daraltılmayacak, çünkü `null` "varsayılan ses" anlamında). İzinler değişmez (PUT `studio.assistants.manage`).
- **Bilet:** genel: ayardaki ses `Speech.voices(identity)` içindeyse o, değilse görüşme sesi + `hisar.voice` uyarı satırı
  `voice.general_voice_fallback` (kurum kimliği, neden kodu; içerik yok). Bütün biletler (asistan, genel, telefon)
  sesi sözleşme kuralından geçirir. `VoiceChannel` ve `VoiceChannelIO` varsayılanları değişmez (parmak izi, portal ve
  operatör şeması aynı kalır; kural bilette).
- voice-agent (`infra/voice-agent/agent/session.py:88` `or "default"` yedeği) değişmez: bilet sesi her zaman portal
  doldurur (bilet testleri).

### Etki haritası (§10, ADR-102 madde 4)

- `DEFAULT_VOICE` tüketicileri (`git grep -n DEFAULT_VOICE`): değişen `voice/domain/voices.py` (adım 1),
  `voice_ticket_service.py` (adım 2), `lib/voice.ts`, `wizard-values.ts`, `voice-channel-card.tsx` (adım 3);
  değişmeyen `voice/api/public.py:81`, `core.py:66`, `design_service.py:58`, `api/voice/studio.py:65`,
  `voice_channel.py:26,82`, `templates.py:82`, `tts-panel.tsx:39`, `lexicon-panel.tsx:238`, göç 0111.
- Testler: `tests/portal_api/unit/test_voice_ticket_service.py:159,181`, `tests/portal_api/api/test_voice_agent_general_api.py:56`
  (bugün `DEFAULT_VOICE` bekler → Duru; adım 2), `tests/modules/voice/test_voice_domain.py` (adım 1),
  `tests/db/test_dz6_voice_id_migration.py` (değişmez), `tests/contracts/voice`, `tests/contracts/studio`,
  ayar API testleri (adım 1–2), `general-assistant-settings.test.tsx`, sihirbaz testleri (adım 3).
- `GeneralAssistantSettings` tüketicileri: `harness/services/assistant_resolver.py`, `studio/adapters/pg_assistant_catalog.py`,
  `pg_general_assistant.py`, `contract/services.py` — eklemeli alan, okuyan değişmez; ön yüz
  `features/tenant/schemas.ts` (adım 3).
- Belgeler: docs/02 (sütun, :912 ses cümlesi), docs/03 (genel asistan uçları, bilette ses kuralı), docs/10 (ayar
  ekranı), `catalog/voices/default.yaml` yorumu (yalnız ses tasarlama ve dış API).
- Eval: yok.

### Adımlar

1. **voice-engineer** — `backend/modules/voice/{contract,domain,adapters}` (görüşme sesi sabiti ve kuralı, `for_family`
   denetimi, `VoiceAccess` uygunluğu), `catalog/voices/default.yaml` yorumu, docs/03 ses bölümü cümlesi. Testler: birim
   (kural; katalogda görüşme sesi yok / örneksiz → hata; gerçek `catalog/voices` yüklenir), sözleşme (gerçek Postgres:
   hazır, onaylı grupsuz, gruplu, onaysız, geri çekilmiş, başka kurumun sesi, `default`).
2. **platform-engineer** (göç başı) — göç 0129; `studio` ayar alanı, adaptör, servis doğrulaması ve denetimi; portal
   şemaları ve uçlar; `voice_ticket_service.py` (genel ses ve sözleşme kuralı bütün biletlerde); `npm run gen:api`
   (bağlı dosyalar); docs/02, docs/03. Ön yüz kaynak commit'inde `tsc -b` ve S18 testleri yeşil. Testler: kırmızı →
   yeşil `test_general_ticket_is_the_general_assistant_without_version_or_outcome` (ses Duru), seçili ses / düşme +
   log / asistanda `default` → Duru / telefon; API (PUT kabul ve 422 dalları, `null`, yetkisiz 403, GET alan); göç
   upgrade → downgrade → upgrade (fikstür kendisi). **Ayrıca, SGT main'e birleştikten sonra:**
   `catalog/satisfaction-survey.yaml` `voice: duru`, `version: 3` (var olan kurulumlara "şablonda v3" bildirimi gider;
   ai-quality danışılır); `tests/modules/studio/test_assistants_catalog.py`.
3. **frontend-engineer** (maket TL onayından sonra) — `components/shared` ya da `lib/voices` altında ses seçici,
   `general-capability-switches.tsx` (anahtar altında; Y1, Y5, Y7), `features/tenant/schemas.ts`, `lib/voice.ts`
   görüşme sesi sabiti, `wizard-values.ts` ve `voice-channel-card.tsx` (Duru varsayılan, `default` süzülür; tanımı
   `default` olan asistan açılınca Duru seçili görünür, kaydedilince Duru yazılır), docs/10. Vitest: dört durum,
   gizli / görünür, uyarı, salt okunur, 422 alana; sihirbaz varsayılanı; 1440 / 390, açık / koyu ekran görüntüsü.
4. **Yönetici** — teslim kapısı: reviewer + auditor + **security** (yeni alan, kurum sesi uygunluğu, düşme); ai-quality
   danışma (şablon); tam koşu bir kez (`backend-gates`, `frontend-gates`).
5. **voice-engineer, yalnız TL K1 b'yi seçerse** — sesin kısa önizleme okuma ucu (portal iç ucu; şema, izin, kota);
   ön yüz "Dinle" frontend-engineer. Seçilmezse yapılmaz.
6. **TL** — push; sunucuda `infra/host/update.sh` (göç 0129; kısıt ve kasa yok); kulakla: genel sohbette 5+ cümle tek
   ses (Duru), başka hazır ses seçip tekrar, sesi "Varsayılan" kalmış bir asistanla görüşme, seçili kurum sesini geri
   çekip görüşme (Duru + ekranda uyarı).

### Doğrulama

- Kapılar `backend-gates` / `frontend-gates`; `uv run alembic heads` tek baş; `test_openapi_contract.py`.
- Sunucuda bilet kayıtlarında ses alanı `duru` ya da seçili ses; `voice.general_voice_fallback` yalnız düşmede.

### İzleme

| İstek | Madde |
|---|---|
| "her cümlede başka asistan sesi ile konuşuyor" | Sorun; Kabul 1, 5; adım 1–2 |
| "görüşme varsayılanı Duru olabilir" | Görüşme sesi sabiti; Kabul 1, 4 |
| "müşteri yeni ses tanımladığında bunu değiştirmek isteyebilir" | Kabul 2, 3; Y6; adım 2–3 |
| "ses özelliği açıldığında ses seçme hakkı da vermek lazım" | Kabul 2; Y1; adım 3 |
