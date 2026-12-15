# TEL ekleri — harfiyen metin (taslak; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

## 1. `docs/adr/README.md` › dizin satırı

```markdown
| 106 | Telefon: Asterisk santrali, chan_websocket ile voice-agent (TEL, 2026-12-15) | geçerli |  |
```

## 2. `docs/adr/README.md` › ADR-106

```markdown
## ADR-106 — Telefon: Asterisk santrali, chan_websocket ile voice-agent (TEL, 2026-12-15)

**Durum:** taslak (TL onayı bekliyor).

**Bağlam.** ADR-088 santral olarak Asterisk'i seçti ve §8'e girmesini öngördü, ama satır yazılmadı. SES S7'nin ilk
dilimi, sesli asistanı telefondan (önce dahili) aranabilir yapar. Görüşmenin beyni, STT / TTS'si ve kaydı tarayıcıdaki
görüşmeyle aynı kalır (ADR-089).

**Karar.**
- **Asterisk 22.12.0 (LTS, GPLv2):** ayrı süreç ve imaj (`infra/asterisk`), resmî kaynaktan derlenir (SHA-256 sabit).
  Yalnızca PJSIP, `chan_websocket`, `res_websocket_client` ve kodekler yüklenir. ARI, AMI ve Asterisk HTTP sunucusu
  yüklenmez. Compose `telephony` profili: varsayılan kurulumda kapalı.
- **Medya:** dialplan çağrıyı `Dial(WebSocket/…/c(slin16))` ile voice-agent'ın iç yoluna (`/voice-agent/sip`, yalnızca
  `sip` iç ağı, parola kasadan) verir. Aranan numara adres parametresiyle gider. voice-agent, Pipecat'in WebSocket
  taşıyıcısını Asterisk serileştiricisiyle (`FrameSerializer`) kullanır. Araya girmede `FLUSH_MEDIA`, kapanışta
  `HANGUP` gönderilir.
- **Numara → asistan:** voice modülünde kiracısız `voice_phone_numbers` tablosu (operatör yazar). portal-api servis
  belirteçli iç uçla tarayıcı biletiyle aynı bileti üretir. Kişisiz görüşme anahtarının konusu `phone:<numara
  kimliği>`, grupları eşlemeden gelir.
- **Güvenlik:** SIP yalnızca TLS, medya SRTP. Adres izin listesi hem PJSIP'te hem DOCKER-USER'da. Dar RTP aralığı
  özel IP'ye yayımlanır. Dışarı arama bağlamı yok. Ses kaydı ve aktarma bu dilimde yok. Arayan numarası loglanmaz ve
  saklanmaz.

**Reddedilenler.** `pipecat-asterisk` (lisans belirsiz) · AudioSocket (TCP taşıyıcıyı kendimiz yazmamız gerekirdi) ·
ARI ile arama kontrolü (bu dilimde gereksiz yüzey) · topluluk Asterisk imajı (tedarik zinciri) · numara eşlemesini
Asterisk yapılandırmasına yazmak (kiracı bilgisi santralde, denetim izi yok).

**Sonuçlar.** Yeni süreç `asterisk`, yeni iç ağ `sip`, yeni dış port (SIP TLS + RTP aralığı, izin listeli). İşletme
yükü: Asterisk güvenlik sürümleri izlenir. Gerçek operatör hattı (trunk / DID), aktarma ve kayıt ayrı dilimler ve ADR
ekiyle gelir.
```

## 3. `docs/ANAYASA.md` › §2 süreç listesi (voice-agent cümlesinin ardına)

```markdown
`asterisk` (voice: telefon santrali, ayrı imaj `infra/asterisk`, `telephony` profili; iş kuralı yok — medyayı
`chan_websocket` ile voice-agent'a verir, ADR-106),
```

## 4. `docs/ANAYASA.md` › §8 tablosu (ses ajanı oturumu satırının altına)

```markdown
| | Telefon santrali | Asterisk 22.12.0 LTS (GPLv2, ayrı süreç; resmî kaynaktan kendi imajımız, SHA-256 sabit; PJSIP TLS + SRTP, `chan_websocket`; ARI / AMI / HTTP yüklenmez) | yürürlükte (TEL, ADR-106) | voice-agent Asterisk serileştiricisi (Pipecat `FrameSerializer`) |
```
