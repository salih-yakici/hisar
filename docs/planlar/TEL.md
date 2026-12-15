# TEL — Telefon denemesi: Asterisk ile dahili numaradan sesli asistan

Sürüm 1 · 2026-12-15 · ADR-105 tek sayfa plan · **TL onayı bekliyor.** Kardeş plan: `docs/planlar/SESI.md` (ses
iyileştirme). Ek metin: `docs/planlar/TEL-ekler.md` (ADR-106 taslağı, §2 ve §8 satırları).

TL isteği (2026-12-15, aynen): "artık asteriks ile telefon görüşmesi deneme, ses tarafını iyileştirme ( süre ,
doğruluk ve diğer açılardan ) bu aşamaya geçmek istiyorum".

## Amaç

SES S7'nin en küçük dilimi. Bir softphone'dan (dahili) gelen çağrı Asterisk'e ulaşır. Asterisk, aranan numarayı
voice-agent'a iletir. Numara bir kuruma ve o kurumun yayındaki asistanına eşlidir. Görüşme, tarayıcıdaki "Sesli dene"
ile aynı Pipecat hattında yürür: harness, sözlük, filigran, döküm ve analiz aynen kalır. Bu dilimde gerçek operatör
hattı (trunk / DID), insana aktarma ve ses kaydı yok.

## Kabul ölçütleri

1. Sunucuda, izin listesindeki bir softphone TLS + SRTP ile kayıt olur ve eşli dahiliyi arar. Asistan karşılama
   cümlesiyle açar ve iki yönlü konuşma olur. Bot konuşurken söze girilince bot susar. Arayan kapatınca görüşme kaydı
   `channel = phone` ve `end_reason = client_left` ile yazılır, Analitik › Sesli görüşmeler'de dökümüyle görünür.
2. Eşsiz ya da kapalı numara, yayında olmayan ya da ses kanalı kapalı asistan, etkin olmayan kurum: çağrı karşılanmaz
   ve kayıt yazılmaz.
3. Telefon görüşmesi kurumun eşzamanlı görüşme sınırına (`voice_calls_concurrent_per_tenant`) tarayıcıyla ortak sayılır.
4. Güvenlik:
   - İzin listesi dışından gelen SIP ve RTP paketleri düşer.
   - Şifresiz SIP dinlenmez.
   - ARI, AMI ve Asterisk HTTP modülleri yüklenmez.
   - Dialplan dışarı arama yapamaz; ses kaydı ve aktarma uygulaması yoktur.
   - voice-agent'ın telefon yolu Traefik'ten erişilemez ve parolasız bağlantıyı reddeder.
   - Arayanın numarası loglanmaz ve kayda yazılmaz.
5. `telephony` profili kapalıyken bugünkü kurulum değişmez (`make up-app` aynı servisleri kurar).
6. Kapılar yeşil: backend tam takım (bir kez, teslimden önce), voice-agent pytest ve ruff, `pip-audit.sh`, ön yüzde
   `gen:types` farksız ve `npx tsc -b --noEmit`.

## Ön doğrulama

**Koşuldu (2026-12-15, depo dışında, `scratchpad/tel-dl`; commit yok):**

- Asterisk'in resmî Docker imajı yok: `hub.docker.com/v2/repositories/library/asterisk` 404 döndü, `asterisk`
  kuruluşunda 0 depo var.
- Resmî kaynak dosyası `downloads.asterisk.org` › `asterisk-22.12.0.tar.gz` (2026-11-05). SHA-256
  `f8b2ba98aac6c4ff3376bc0a2868bea6ed577ca684efb7ec739ae6e8ce6e35e2`, yayımlanan `.sha256` dosyasıyla aynı.
- 22.x LTS sürümü: tam destek 2028-10-16'ya kadar, yaşam sonu 2029-10-16 (docs.asterisk.org › Asterisk Versions).
  24.0.0 LTS 2026-11-05'te çıktı (ilk sürüm).
- `channels/chan_websocket.c` 22.8.0'dan beri var. JSON denetim iletisi biçimi (`f(json)`) 22.12.0'da geldi.
  Arama dizgisi `Dial(WebSocket/<bağlantı>/c(slin16)v(<ad>=<değer>))`: `v()` aranan numarayı adrese parametre olarak
  ekler.
- Denetim komutları arasında `MEDIA_START`, `FLUSH_MEDIA` (araya girmede tamponu boşaltma), `HANGUP`, `MEDIA_XOFF` /
  `MEDIA_XON` ve `DTMF_END` var.
- `websocket_client.conf` kullanıcı adı / parola ve TLS destekliyor (`username`, `password`, `tls_enabled`,
  `verify_server_cert`).
- Lisans GPLv2. Asterisk ayrı süreç ve yalnızca ağ üzerinden kullanılıyor; kodumuza bağlanmıyor.
- Kurulu Pipecat 1.14.0'da Asterisk serileştiricisi yok (`serializers/`: exotel, genesys, plivo, protobuf, telnyx,
  twilio, vonage). Taban sınıfı `FrameSerializer` (`serialize` / `deserialize`) belgeli genişleme noktası; Twilio
  serileştiricisi aynı deseni izliyor ve araya girmede tampon temizleme iletisi gönderiyor.

**Plan onayından sonra koşulacak (adım 1):** bunlar imaj çekme / derleme ve sunucu erişimi gerektiriyor, bu yüzden TL
onayı olmadan koşulamıyor.

- V1: taban imaj çekilir ve Asterisk derlenir. `module show` yalnızca gerekli modülleri gösterir; `res_ari*`,
  `manager` ve `http` yüklü değildir. `res_websocket_client`'ın HTTP sunucusu açılmadan çalıştığı doğrulanır.
- V2: sunucuda dar bir RTP aralığı özel IP'ye yayımlanır ve NAT adresi ayarlanır. DOCKER-USER izin listesi sınanır.
- V3: softphone TLS + SRTP ile kayıt olur. İzin listesi dışından gelen paketin düştüğü görülür.
- V4: Asterisk'in voice-agent'a gönderdiği gerçek WebSocket kareleri (JSON denetim + slin16) içeriksiz bir sınama
  çağrısından yakalanır. Bunlar serileştirici testinin örneğidir; sesin kendisi değil, sessizlik / ton kullanılır.

V1–V4'ten biri tasarımı değiştirirse (ör. HTTP modülü zorunlu çıkarsa) bu bir tetiktir: dur, TL'ye sor.

## Etki haritası (§10, ADR-102 madde 4)

- `voice_calls` tablosuna yeni `channel` sütunu. Okuyanlar: `backend/modules/voice/adapters/pg_calls.py`,
  `pg_call_insights.py`; iç kayıt ucu `backend/modules/voice/api/internal.py`; portal `/voice/calls` liste ve ayrıntı
  şeması (`backend/apps/portal_api/api/voice/`); üretilen `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı
  dosya). Ön yüz alanı kullanmaz. Hepsi adım 3 ve 6'da.
- voice-agent `session.py` (`Ticket`, `run_call`, `finish_call`) ve `main.py` (yeni yol): adım 7. Tarayıcı yolu
  (`/voice-agent/ws`) davranışı değişmez.
- `backend/apps/portal_api/views/voice_ticket_service.py` telefon yolu, `api/platform/security.py` CSRF muaf
  listesi: adım 5. Router `api/voice/agent.py`: adım 6.
- `infra/compose.yml`, `infra/traefik/dynamic.yml` (değişmez; yalnızca `/voice-agent/ws` kalır, testle),
  `infra/host/{affected.py,compose_services.py,docker-firewall.sh}`, `infra/openbao` servis sırları, `infra/Makefile`:
  adım 8.
- `backend/tests/test_compose_{networks,hardening,services}.py`: adım 9.
- `docs/02`, `docs/03` (iç uç), `docs/08` (Ağlar, güvenlik duvarı, telefon profili), `docs/mimari-harita.md` ve
  artifact, `docs/ANAYASA.md` §2 süreç listesi ve §8 satırı (ADR-106): adım 2 ve 10.
- Davranış değişikliğinin aynı modüldeki çağıran, test, eval ve belge tüketicileri uygulamada `git grep` ile ayrıca
  aranır (ADR-105 madde 5).

## Riskli alanlar

- **Güvenlik (veto: security, tasarım ve teslimde):**
  - Yeni dış yüzey: SIP TLS portu ve RTP aralığı.
  - Ücret dolandırıcılığı: dışarı arama bağlamı yok.
  - Kimlik doğrulama: softphone parolası ve Asterisk → voice-agent parolası kasadan.
  - Ağ: yeni iç ağ `sip`; Traefik dışı yol.
  - Görüşme anahtarı kişisiz: konu `phone:<numara kimliği>`, gruplar eşlemeden.
- **Kiracı:** numara kurumdan önce çözülür. Bu yüzden numara tablosu kiracısızdır (`voice_central_lexicon` emsali):
  yalnızca operatör (hisar_ops) yazar, uygulama okur. Kurumun kendi verisi yine RLS'li oturumdan okunur.
- **Veri:** göç (yeni tablo ve yeni sütun). Arayan numarası saklanmaz, ses saklanmaz. Döküm bugünkü saklama
  süresiyle tutulur (ADR-089 ek 3).
- **Dış API:** dokunuş yok. Yeni uç yalnızca servis belirteçli iç uçtur (`/voice/agent/org-token` emsali).
- **Kalite veto alanı:** yok. Ölçüm SESI'de.

## Modül ve sözleşme taslağı (alan düzeyi)

- **voice (tablolar):**
  - `voice_phone_numbers` (kiracısız): `id`, `number` (benzersiz; dahili rakamlar ya da E.164), `tenant_id`,
    `assistant_id`, `groups` (görüşme anahtarının erişim grupları), `enabled`, `created_by`, `created_at`.
    Yetkiler: hisar_app SELECT, hisar_ops yazma, hisar_ro kapalı.
  - `voice_calls.channel`: `browser | phone`. Mevcut satırlar `browser` olur.
- **voice (sözleşme):**
  - `PhoneDirectory.resolve(number) → PhoneRoute | None` (kurum, asistan, gruplar, numara kimliği).
  - `CallChannel` StrEnum.
  - Kayıt girdisinde `channel: CallChannel | None = None` (yoksa `browser`). Bu alan daraltılmayacak, çünkü tarayıcı
    yolu alanı göndermiyor ve göndermesi gerekmiyor.
- **portal-api (iç uç):** `POST /voice/agent/phone-sessions` `{number}`. Yalnızca voice-agent servis belirteciyle,
  oturumsuz. Döndürdüğü bilet gövdesi tarayıcı biletiyle aynı alanları taşır, ek olarak `channel: phone`. Redis'e
  yazılmaz, doğrudan döner. Hatalar mevcut kodlarla: `not_found` (numara), `voice_channel_off`,
  `assistant_not_published`, `tenant_not_active`.
- **portal-api (çıkış):** `/voice/calls` liste ve ayrıntıya `channel` alanı (çıkış; ön yüz kullanmaz).
- **ops-api:** komut ile numara ata / listele / kapat. Operatör yazar, işlem denetim kaydına girer. Ekran yok.
- **voice-agent:**
  - Yeni yol `WS /voice-agent/sip`: temel kimlik doğrulama, sabit zamanlı karşılaştırma.
  - Asterisk serileştiricisi (Pipecat `FrameSerializer`): slin16 ikili ↔ ses karesi; araya girme → `FLUSH_MEDIA`;
    bitiş → `HANGUP`; `MEDIA_XOFF` / `MEDIA_XON` akış denetimi; JSON denetim biçimi.
  - Görüşme giriş ve çıkışı 16 kHz; 8 kHz dönüşümünü Asterisk yapar.
  - Karşılama bağlantı kurulunca söylenir.

## Adımlar (adım başı commit)

| # | İş | Sahip | Test (§9) |
|---|---|---|---|
| 1 | Ön doğrulama V1–V4 (TL imaj onayıyla; depo dışında); çıktı bu plana "Ön doğrulama" ekiyle | devops (V1–V3), voice-engineer (V4) | — |
| 2 | ADR-106, §2 süreç listesi, §8 satırı (`TEL-ekler.md` metni aynen) | yönetici commit'ler, TL onayı | — |
| 3 | Göç 0117 (`voice_phone_numbers`, `voice_calls.channel`), sözleşme, bağdaştırıcı, iç kayıt ucu alanı, portal `/voice/calls` çıkış alanı, docs/02 | voice-engineer (göç başı) | modül + sözleşme (gerçek Postgres), göç geri alma, `test_openapi_contract`, ön yüz tsc + `enum-maps` |
| 4 | ops-api numara komutu (ata / listele / kapat, denetim kaydı) | platform-engineer (danışılan voice-engineer) | birim + db |
| 5 | Telefon bileti görünümü (`VoiceTicketService`), CSRF muaf listesi | platform-engineer | birim (sahte portlar): eşsiz numara, yayın, ses kanalı, kurum durumu |
| 6 | `POST /voice/agent/phone-sessions` router'ı, docs/03 iç uç satırı | voice-engineer | portal-api api testi (servis belirteci yoksa 401) |
| 7 | voice-agent: `/voice-agent/sip`, serileştirici, telefon bileti istemcisi, `channel` kaydı | voice-engineer | voice-agent pytest: V4 kareleriyle bayt uyumu, parola reddi, araya girme → `FLUSH_MEDIA`, kapanış → `HANGUP` |
| 8 | `infra/asterisk/` (çok aşamalı imaj, SHA-256, yalnızca gerekli modüller; pjsip TLS + SRTP ve izinli adres; yalnızca gelen çağrı için dialplan; `websocket_client.conf`), compose `telephony` profili, `sip` iç ağı, kasa sırları ve yan konteyner, DOCKER-USER izin listesi, `affected.py`, Makefile hedefi, docs/08 | devops | `docker compose config`, betik testleri |
| 9 | Compose kök testleri: yeni servis, ağ, sertleştirme; Traefik kuralı yalnızca `/voice-agent/ws` | test-engineer (danışılan devops) | kendisi |
| 10 | `docs/mimari-harita.md` + artifact | voice-engineer (belge), yönetici (artifact) | — |
| 11 | Sunucu denemesi: kabul ölçütleri 1–4, kontrol listesiyle | TL | elle |

Adım sırası: sözleşme ve göç (3) tüketicilerden (4–7) önce gelir. 8 ve 9 aynı aşamada ama ayrı dosyalarda.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Santral | Asterisk (ADR-088 seçimi), FreeSWITCH (ADR-088'de reddedildi) | Asterisk 22 LTS; ayrı süreç |
| Asterisk → Pipecat ses | `pipecat-asterisk` (lisansı belirsiz, SES.md: kullanılmaz); AudioSocket (TCP; Pipecat'te TCP taşıyıcı yok, taşıyıcıyı kendimiz yazmamız gerekirdi); `chan_websocket` + Pipecat `FastAPIWebsocketTransport` | `chan_websocket`: Pipecat'in var olan WebSocket taşıyıcısı kullanılır, yalnızca serileştirici yazılır. Bu, çerçevenin belgeli genişleme noktası (Twilio / Vonage emsali) |
| Asterisk imajı | Resmî imaj yok (ölçüldü); topluluk imajları (tedarik zinciri belirsiz); Ubuntu / Debian paketi | Resmî kaynaktan kendi imajımız, SHA-256 sabit (DPDFNet ağırlığı emsali). Seçim K3'te |
| Arama kontrolü | ARI (REST + olay) | Bu dilimde gerekmiyor: dialplan `Dial(WebSocket…)` yeterli. ARI yüklenmez (SES "ARI dışa kapalı" şartından daha sıkı) |
| Numara → kurum | Asterisk yapılandırmasında eşleme (kurum bilgisi santral dosyasına girer, denetim izi olmaz) | voice tablosu, operatör yazar |
| Kişisiz görüşme anahtarı | Gömülü pencere anahtarı (`create_embed_key`; oturum deposuna bağlı); `CallKeys.fresh_key` | `fresh_key`, konu `phone:<numara kimliği>`: sözleşme değişmez |
| Eşzamanlılık | Yeni kısıt | Mevcut `voice_calls_concurrent_per_tenant` ve `VOICE_AGENT_MAX_SESSIONS` |

Yama değildir, çünkü:

- Asterisk ve Pipecat kendi mekanizmalarıyla kullanılıyor (dialplan, `websocket_client.conf`, `FrameSerializer`).
- Yazılan tek protokol kodu, Asterisk'in belgeli WebSocket biçiminin serileştiricisi.

## TL soruları

- **K1 — Deneme nerede, hangi hatla?** **Öneri:** sunucuda, yalnızca dahili (softphone). SIP TLS + SRTP yalnızca
  VPN ya da ofis IP'si izin listesinden. Gerçek operatör hattı (trunk / DID) ayrı dilim olur; operatör ve müşteri
  SIP bilgisi gerekir. **Alternatif a:** yerelde. Ancak yerelde STT / TTS rolü yok (`models.toml` `[ollama.roles]`'da
  `stt` / `tts` yok); uçtan uca görüşme olmaz, yalnızca bağlantı sınanır. **Alternatif b:** baştan gerçek trunk. Daha
  geniş dış yüzey gerektirir ve operatör anlaşmasını bekler.
- **K2 — Numarayı kuruma ve asistana kim eşler?** **Öneri:** operatör, ops-api komutuyla (kiracısız tablo; bir numara
  tek kurumda). Bu dilimde ekran yok. **Alternatif:** kurum yöneticisi portalda, asistanın Ses kanalı ayarından. Bu
  ekran, yetki ve numara sahipliği denetimi gerektirir; trunk dilimine uygun.
- **K3 — Asterisk sürümü ve kaynağı?** **Öneri:** resmî kaynaktan 22.12.0 (LTS, yaşam sonu 2029-10). Kendi çok aşamalı
  imajımız, SHA-256 sabit, yalnızca gereken modüller. **Alternatif a:** 24.0.0 LTS (daha uzun destek, ama ilk sürüm,
  2026-11-05). **Alternatif b:** topluluk imajı (derleme yok, tedarik zinciri ve modül seçimi bizde değil).

## İzleme

| İstek | Madde |
|---|---|
| "asteriks ile telefon görüşmesi deneme" | Amaç, kabul ölçütleri 1–5, adımlar 1–11, K1 |
| (görev özeti) aktarma ve kayıt kapalı; SIP yüzeyi, ARI kapalı, izin listesi | Kabul ölçütü 4, riskli alanlar, adım 8 |
| (görev özeti) Asterisk §8'de mi? | Değil (ölçüldü) → ADR-106, `TEL-ekler.md` |

## TL kararları (2026-12-15)

- Sıra: "Faz 0 ölçüm → TEL → SESI Faz 1 (Önerilen)".
- TEL K1, deneme yeri: "Sunucuda, yalnızca dahili (Önerilen)". SIP yalnızca VPN ya da ofis IP'sinden.
- TEL K2, numara eşleme: önerilen (operatör, ops-api komutu; bu dilimde ekran yok) — yönetici kararı, TL'ye raporlandı.
- TEL K3, Asterisk kaynağı: "22.12.0 LTS, kendi imajımız (Önerilen)".
- SESI S2, gerçek ses kaydı: "En az 3 gönüllü, yazılı onayla (Önerilen)". Kayıtlar yalnızca GPU sunucusunda.
- SESI S3, söz sırası ayarlarının yeri: önerilen (kurum kısıtı) — yönetici kararı, TL'ye raporlandı.
