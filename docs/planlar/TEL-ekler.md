# TEL ekleri — harfiyen metin (sürüm 4; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Durum: §1–§5 d52f4154'te (TEL adım 2) yürürlüğe girdi. §3, yürürlükteki metne göre düzeltildi (aşağıdaki not). §6
sürüm 4'ün ADR-106 ekidir, henüz yürürlükte değil.

Yürürlük commit'inde ADR-106'nın Durum satırı ile dizin satırı aynı olur: TL onayı gelince ikisi de "kabul" /
"geçerli" yazılır. Aşağıdaki metin onaydan önceki taslaktır.

## 1. `docs/adr/README.md` › dizin satırı

```markdown
| 106 | Telefon: Asterisk santrali, chan_websocket ile voice-agent (TEL, 2026-12-15) | geçerli |  |
```

## 2. `docs/adr/README.md` › ADR-106

```markdown
## ADR-106 — Telefon: Asterisk santrali, chan_websocket ile voice-agent (TEL, 2026-12-15)

**Durum:** kabul (TL: "<TL'nin onay sözü>").

**Bağlam.** SES planının ADR taslağı (`docs/planlar/SES.md`, "ADR-088 taslağı") santral olarak Asterisk'i öneriyordu,
FreeSWITCH'i reddediyordu. Ancak yürürlükteki ADR-088 metni santrali kapsamıyor. ADR-089, Asterisk'i "S7'de
değerlendirilir" notuyla reddedilenler arasında bıraktı. §8'de santral satırı yok. SES S7'nin ilk dilimi, sesli
asistanı telefondan (önce operatörün deneme dahilisinden) aranabilir yapar. Görüşmenin beyni, STT / TTS'si ve kaydı
tarayıcıdaki görüşmeyle aynı kalır (ADR-089).

**Karar.**
- **Asterisk 22.12.0 (LTS, GPLv2):**
  - Ayrı süreç ve imaj (`infra/asterisk`); resmî kaynaktan derlenir, SHA-256 sabit. Compose `telephony` profili,
    varsayılan kurulumda kapalı.
  - Yüklenen modüller: PJSIP, `chan_websocket`, `res_websocket_client` ve kodekler. `res_http_websocket` yalnızca
    `chan_websocket`'in bağımlılığı olarak yüklenir (çekirdekteki `http`'yi ister).
  - HTTP sunucusu dinlemez (`http.conf` kapalı), AMI kapalı (`manager.conf`), CDR ve CEL kapalı.
  - ARI, kayıt, aktarma, kabuk ve dış arama modülleri yüklenmez.
- **Medya:**
  - Dialplan çağrıyı `Dial(WebSocket/…/c(slin16)f(json)v(number=…))` ile voice-agent'ın iç yoluna verir:
    `/voice-agent/sip`, yalnızca `sip` iç ağında, parolası kasadan.
  - voice-agent, Pipecat'in WebSocket taşıyıcısını Asterisk serileştiricisiyle (`FrameSerializer`) kullanır. Araya
    girmede `FLUSH_MEDIA`, kapanışta `HANGUP` gönderir.
- **Numara → asistan:**
  - voice modülünde `voice_phone_numbers` ve işlem kaydı `voice_phone_number_events`, `tenant_directory` deseniyle
    (ADR-014 emsali): `hisar_app` ve `hisar_ro` tabloları okuyamaz, yazan `hisar_ops` (operatör).
  - Çözümleme `SECURITY DEFINER` `voice_phone_route(number)` ile yapılır: tam eşleşme, tek satır, dar alan. Bu,
    §7.2'nin adıyla yazılmış istisnasıdır (`NO_RLS_BY_DESIGN`, security onayı).
  - Atama ve kapatma kurumun `audit_log`'una da yazılır.
  - `assistant_id` bağı yazılırken studio sözleşmesiyle denetlenir. Silmeye abonelik yoktur: tablo uygulama rolüne
    yazılamaz. Silinmiş asistan çağrı anında reddedilir, yetim bağ `hisar_dangling_references` ile izlenir.
- **Kişisiz görüşme anahtarı:**
  - Yeni amaç `voice-phone`: tek asistana bağlıdır (gömme emsali), kanalı her zaman VOICE'tur (yazma aracı yok).
  - Kişisi `phone:<numara kimliği>`; grubu, yöneticisi ve izni yoktur; kurum belirteci istenmez.
  - Gruba kısıtlı asistan ya da ses telefonda karşılanmaz.
  - Basan iç uç (`POST /voice/agent/phone-sessions`) yalnızca voice-agent servis belirteciyle çalışır ve kurumun
    dakikalık asistan sınırını uygular.
- **Güvenlik:**
  - SIP yalnızca TLS, medya SRTP.
  - Adres izin listesi hem PJSIP ACL'de hem DOCKER-USER'da (TCP + UDP aralığı) uygulanır. Liste boşsa profil açılmaz.
  - Asterisk'in yayın köprüsünden dışarı yeni bağlantı düşer.
  - Dışarı arama bağlamı yok. Ses kaydı ve aktarma bu dilimde yok.
  - Arayan numarası bizim logumuza, Asterisk loguna ve görüşme kaydına yazılmaz.
  - Sırlar kasadan.

**Gerekçe.**
- Asterisk'in yerleşik `chan_websocket`'i, Pipecat'in var olan WebSocket taşıyıcısıyla buluşur: yalnızca belgeli
  bir serileştirici yazılır. Ayrı medya sunucusu, ARI uygulaması ya da TCP taşıyıcı gerekmez.
- 22.x LTS'in tam desteği 2028-10'a, güvenlik desteği 2029-10'a kadar sürer.
- Numara tablosu kurumdan önce çözüldüğü için `tenant_directory` deseni, RLS'nin olmadığı tek yeri dar bir
  fonksiyona indirir.
- Yeni amaç, kişisiz arayanın anahtarını tek asistan ve yazmasız kanalla sınırlar. Değerlendirme işinin `portal-job`
  kuralı (SG-F2 §10.1) genişletilmez.

**Reddedilenler.**
- FreeSWITCH: Asterisk'in WebSocket medya kanalı yeterli; ekipte bilinirlik ve SES taslağındaki seçim.
- `pipecat-asterisk`: lisans belirsiz.
- AudioSocket: TCP taşıyıcıyı kendimiz yazmamız gerekirdi.
- ARI ile arama kontrolü: bu dilimde gereksiz yüzey.
- Topluluk Asterisk imajı: tedarik zinciri belirsiz.
- Numara eşlemesini Asterisk yapılandırmasına yazmak: kiracı bilgisi santrale girer, denetim izi olmaz.
- RLS'li tablo + `hisar_app` SELECT: bütün kurumların eşlemesi uygulama rolüne açılırdı.
- `portal-job` anahtarı: değerlendirme kuralını genişletir ve anahtar asistana bağlı olmaz.
- Eşlemede erişim grupları: operatör kurum adına grup yetkisi verirdi.

**Sonuçlar.**
- Yeni süreç `asterisk`; yeni ağlar `sip` (iç) ve `pub-asterisk`; yeni dış port (SIP TLS + RTP aralığı, izin
  listeli).
- Yeni anahtar amacı `voice-phone`; iki yeni voice tablosu ve iki definer fonksiyonu.
- İşletme yükü: Asterisk güvenlik sürümleri izlenir.
- Gerçek operatör hattı (trunk / DID), aktarma, kayıt, kurum yöneticisinin numara ekranı ve telefon için erişim
  grupları ayrı dilimler ve ADR ekiyle gelir.

**Geri dönüş koşulu.** Şu durumlarda ADR eki ve TL kararıyla yeniden değerlendirilir:
- 22.x için güvenlik sürümü çıkmaz ya da bir açık zamanında kapanmaz;
- `chan_websocket` ileti biçimi uyumsuz değişir;
- 22.x yaşam sonu yaklaşır (24.x LTS'e geçiş).

Telefon kapatılmak istenirse `telephony` profili kapatılır; uygulama ve tarayıcı yolu etkilenmez.
```

## 3. `docs/ANAYASA.md` › §2 voice satırı, "Sahip olduğu tablolar" hücresi

Bugünkü hücrenin sonu:

```markdown
`voice_call_outcomes` (görüşme sonucu, ADR-100); sonraki tablolar aşamasında eklenir (S7, docs/planlar/SES.md)
```

Yeni hücre sonu:

```markdown
`voice_call_outcomes` (görüşme sonucu, ADR-100), `voice_phone_numbers`, `voice_phone_number_events` (telefon numarası → asistan eşlemesi ve operatör işlem kaydı; kiracısız, tenant_directory deseni — TEL, ADR-106); sonraki tablolar aşamasında eklenir (S7, docs/planlar/SES.md)
```

Not (sürüm 4): bu metin d52f4154'te yürürlüğe giren hâldir. Sürüm 2 metnindeki ters tırnaklı `tenant_directory`,
`backend/tests/test_modules.py`'nin §2 tablo ayrıştırıcısında `tenant_directory` tablosunu voice'a da sahiplendiriyordu
(5 test kırmızı). Bu yüzden adın ters tırnakları kaldırıldı; anlam aynı. Bu bir anayasa metni değişikliğidir ve TL
onayıyla bu biçimde kayda geçer.

## 4. `docs/ANAYASA.md` › §2 süreç listesi (voice-agent cümlesinin ardına)

```markdown
`asterisk` (voice: telefon santrali, ayrı imaj `infra/asterisk`, `telephony` profili; iş kuralı yok — medyayı
`chan_websocket` ile voice-agent'a verir, ADR-106),
```

## 5. `docs/ANAYASA.md` › §8 tablosu (ses ajanı oturumu satırının altına)

```markdown
| | Telefon santrali | Asterisk 22.12.0 LTS (GPLv2, ayrı süreç; resmî kaynaktan kendi imajımız, SHA-256 sabit; PJSIP TLS + SRTP, `chan_websocket`; ARI yüklenmez, HTTP sunucusu / AMI / CDR / CEL kapalı) | yürürlükte (TEL, ADR-106) | voice-agent Asterisk serileştiricisi (Pipecat `FrameSerializer`) |
```

## 6. `docs/adr/README.md` › ADR-106 eki (sürüm 4; Sonuçlar'ın ardına, Geri dönüş koşulu'ndan önce)

```markdown
**Ek (2026-12-15, TEL sürüm 4; TL: "Sahip fonksiyonları, sürüm 4 (Önerilen)"): operatör yazması sahip
fonksiyonlarıyla.**
- **Sorun:** `hisar_ops` kurumun `audit_log`'una yazamıyor ve `assistants`'ı okuyamıyor. Voice'un fonksiyonunun bu
  tablolara doğrudan dokunması §3 B1'i bozar; asistan denetimini ayrı işleme almak §2'yi ("bağ yazılırken sahibin
  kaydı aynı işlemde denetlenir") bozar.
- **Karar:** her tabloya sahibinin kodu dokunur.
  - Platform (göç 0117): `audit_append_ops(tenant, action, resource, ref, by)`, SECURITY DEFINER. Kurum bağlamını
    kendisi kurar ve geri yükler, tek denetim satırı ekler (`actor_type 'system'`, `detail = {by, ref}`). Eylem
    platformun izin verdiği sabit kümededir (bu dilimde `voice.phone_assigned`, `voice.phone_reassigned`,
    `voice.phone_disabled`).
  - Studio (göç 0118): `studio_assistant_exists(tenant, assistant)`, SECURITY DEFINER. Satırı kilitler (`FOR KEY
    SHARE`) ve tek boolean döner.
  - İkisinin de EXECUTE yetkisi hiçbir çalışma zamanı rolünde yoktur (`REVOKE ALL FROM PUBLIC`, GRANT yok). Yalnızca
    göçle kurulmuş SECURITY DEFINER fonksiyonların içinden çağrılır.
  - Voice (göç 0119): `voice_phone_assign` / `voice_phone_disable` yalnızca `hisar_ops`'a açıktır (`hisar_ops`
    tablolarda yalnızca SELECT yapar). Asistan denetimini, numara satırını, olay satırını ve denetim kaydını tek
    işlemde yapar; `audit_log`'a ve `assistants`'a doğrudan dokunmaz.
- Bu, Karar › "Numara → asistan"daki "yazan `hisar_ops`", "`audit_log`'una da yazılır" ve "bağı yazılırken studio
  sözleşmesiyle denetlenir" maddelerinin uygulama biçimidir: `hisar_ops` yalnızca voice'un yazma fonksiyonlarıyla
  yazar; denetim kaydı platformun, asistan denetimi studio'nun fonksiyonuyla ve aynı işlemde yapılır.
- **Reddedilenler:** voice fonksiyonunun `audit_log`'a doğrudan yazması (B1); asistan denetimini servis katmanında
  ayrı işlemde yapmak (§2); `hisar_ops`'a `audit_log` / `assistants` yetkisi vermek (operatör rolü bütün kurumların
  verisine açılırdı).
```
