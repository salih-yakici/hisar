# GSA — Sohbet ekranı: ortada yazma alanı, katlanır geçmiş, "+" menüsü, mikrofonla yazdırma, genel sohbette sesli görüşme, uzun ileti

**Durum: sürüm 2 (2026-12-20), TL onayı bekliyor.** Sürüm 1 (9adda1fc) TL onaylı (K1 sekmede hatırlanır, K2 anahtar
varsayılan kapalı, K3 GR'den sonra), tasarım kapısı UYGUN (kayıt §3–§4), maket TL onaylı (§6). Sürüm 2 yeni kabul
ölçütü (Kabul 6, uzun ileti) ekler: yeni tasarım turu (§10 tetik 1). Sürüm 1'in kararları, teslim notları ve security
şartları aynen geçerli; adım numaraları değişmedi, yeni adımlar 3b ve 5b. Dal `claude/sa` (main b1c4bf76). Kayıt
`docs/denetim/2026-12-20-gsa.md`. **Ön koşul: GR teslim edilip main'e birleşmiş olmalı (TL K10 "teker teker").** "Bugün"
ve etki haritası GR'li HEAD'de yeniden ölçülür (GR adım 13 aynı dosyalara dokunuyor).

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "genel sohbet arayüzünü de beğenmiyorum. Claude benzeri yap, yazma alanı ilk başta ortada olsun, eski sohbetleri default kapalı getir, açılır kapanır olsun. Sohbet konuşma aracılığı ile de yazabilsin, yine konuşabilme özelliği genel sohbette de de olsun. + butonu ile dosya vs ekleme yapabilsin." **Sürüm 2 (2026-12-20, aynen):** "Bu arada genel sohbet alanında bir text limiti var onu da baya geniş yap . Ayrıntılı birşey istediğimizde text yazma yetmiyor . Tasarım yaparken bunu da genişlet çünkü artık bağlam pencerimiz büyük"
- **Amaç:** Sohbet ekranı sade, odaklı bir düzene geçer (Claude'a benzer akış, Hisar'ın kendi görünümü, docs/design-dna.md); uzun, ayrıntılı istekler tek iletiye sığar.
- **Kabul 1 — ortada yazma alanı:** Boş sohbette karşılama cümlesi, yazma alanı ve örnek sorular ekranın ortasında; ilk iletiden sonra yazışma akar, yazma alanı alta yapışır. "Kiminle" seçimi yazma alanının alt çubuğuna taşınır.
- **Kabul 2 — katlanır geçmiş:** Eski sohbetler paneli (yeni sohbet, arama, liste) varsayılan kapalı; tek düğmeyle açılır / kapanır, klavyeyle ve ekran okuyucuyla kullanılır; mobilde çekmece. Yükleniyor / boş / hata / dolu durumları bugünkü gibi.
- **Kabul 3 — "+" menüsü:** Ataç düğmesi yerine "+"; menüde "Dosya veya resim ekle" (GR'nin kabul ettiği türler, aynı sınırlar ve kurum anahtarları). Kapalıysa menü satırı yok; sürükle-bırak sürer.
- **Kabul 4 — mikrofonla yazdırma:** Mikrofon düğmesi konuşmayı yazıya döker, metin yazma alanına düşer; kullanıcı düzeltip gönderir (kendiliğinden gönderilmez). Ses ve döküm saklanmaz. Yalnızca ses izni olan kişide ve konuşma tanıma kurulumda açıksa; mikrofon izni reddedilirse açık mesaj.
- **Kabul 5 — genel sohbette sesli görüşme:** Asistanlardaki sesli görüşme genel sohbette de olur; kurum yöneticisi Ayarlar › Asistanlar › Genel asistan'da açar (K2). Bugünkü kurallar aynı: süre ve eşzamanlılık kurumdan, yazısı denetim için saklanır, ses saklanmaz, sohbete yazılmaz.
- **Kabul 6 — uzun ileti (sürüm 2'de eklenen):** **Bir iletinin sınırı bugünkü 4.000 karakterden kurumun ayarına çıkar (önerilen varsayılan 60.000 karakter, yaklaşık 40 sayfa; operatör panelinden kurum başına en çok 100.000; K4). Portaldaki bütün sohbet alanlarında aynı sınır (genel sohbet, asistan sohbeti ve Dene, koleksiyon sohbeti; aynı yazma alanı). Yazma alanı yazdıkça büyür, ekranın yaklaşık yarısına gelince içinde kayar. Sınıra yaklaşınca kalan karakter, aşınca "kaç karakter fazla" Türkçe gösterilir ve Gönder kapanır; yapıştırılan uzun metin sessizce kesilmez. Önceki uzun iletiler sonraki sorularda 4.000 karakterde kesilmez; geçmiş penceresine sığmayan kısım bugünkü gibi özetlenir (K5). Gömülü sohbet penceresi ve dış API değişmez.**
- **Riskli alanlar:** güvenlik ve yetki (yeni ses bileti yolu; uzun iletide içerik denetiminin kapsamı, K6; security danışır) · veri (göç: genel asistan ayarına bir sütun; uzun ileti için göç gerekmez, saklanan ileti sınırı zaten 100.000) · modüller arası sözleşme (studio genel asistan ayarı; sohbet ileti doğrulaması) · dış API: dokunulmaz, ama gömülü pencereyle ortak giriş şeması ayrılır (public-api-engineer danışır) · kalite veto alanı yok (modele giden geçmiş uzar; ölçüm K5) · kiracı: mevcut desen.
- **Kapsam dışı:** asistan sihirbazı / Dene / koleksiyon sohbeti / Playground görünümü (aynı kalır; yalnızca ortak yazma alanının uzun metin davranışı onlara da gelir) · genel sohbet için ses seçimi ve ses kartı ayarları · canlı (akışlı) yazdırma · resim ekinin kendisi (GR) · uygulama kabuğu · gömülü pencere ve dış API'nin ileti sınırı · sohbet geçmişi penceresinin büyütülmesi (K5) · E2E.
- **K4 — Uzun ileti sınırı kaç olsun?** Öneri: önerilen varsayılan 60.000 karakter (eklenen dosyanın metin sınırıyla aynı ölçek: yapıştırılan metin ile eklenen dosya aynı sınırda), operatör panelinde kurum başına 1.000–100.000. Alternatif: varsayılan doğrudan 100.000 (en geniş; çok uzun iletide sonraki sorular özetlenmiş geçmişle cevaplanır) ya da 20.000 (koruma Dene sınırıyla aynı; "baya geniş" için dar).
- **K5 — Sohbet geçmişi penceresi bu işte büyüsün mü?** Bugün sonraki sorularda modele en çok ~12 bin tokenlik geçmiş gider, fazlası özetlenir; 60.000 karakterlik bir iletinin ayrıntısı bir sonraki soruda özete dönüşür. Öneri: bu planda değişmez; operatör panelinden kurum başına zaten büyütülebilir; yeni önerilen varsayılan ayrı küçük işte sunucuda güçlü modelle ölçülerek belirlenir. Alternatif: bu planda 12.000 → 40.000 token (ölçümsüz; her uzun konuşmada model yükü büyür, özet ölçümünün tabanı değişir).
- **K6 — Uzun iletide içerik denetimi:** Bugün iletinin tamamı hem kural denetiminden (kişisel veri maskesi, yasak ifade) hem anlam denetiminden geçiyor; 6.000 karakteri aşan iletide anlam denetimi yalnızca baştan ve sondan 3.000'er karaktere bakar (eklenen dosyalar bugün de anlam denetimine girmiyor). Öneri: kural kalsın, kural denetimi tamamına bakmayı sürdürür; security tasarım kapısında görüş verir. Alternatif: uzun ileti parça parça anlam denetiminden geçsin (her parça ayrı denetim; gecikme ve GPU maliyeti; koruma modülünde ayrı iş).
- **Adım → sahip:** 1 frontend (davranışsız taşıma / bölme) · 2 platform (genel asistan ses anahtarı, göç) · 3 platform + voice (genel sohbet ses bileti) · 3b platform (uzun ileti: kurum sınırı, şema, doğrulama; devops satırı danışır) · maket eki (yönetici, TL onayı) · 4 frontend (düzen ve geçmiş paneli) · 5 frontend ("+", yazdırma, sesli görüşme, ayar anahtarı) · 5b frontend (yazma alanı: büyüme, sayaç, sınır) · 6 TL (sunucuda elle bakış). Risk orta: ortak sohbet bileşeni Dene ve koleksiyon sohbetinde de kullanılıyor (düzenleri değişmemeli, testle korunur); GR ile aynı dosyalar (K3).

## Teknik ek

### TL kararları

| No | Konu | Karar |
|---|---|---|
| K1 | Geçmiş paneli durumu | Sekme boyunca hatırlanır, yeni oturumda kapalı (sürüm 1, TL "onaylıyorum"). Reddedilen: kalıcı tercih, hiç hatırlamama |
| K2 | Genel sohbette sesli görüşme | Genel asistan ayarında "Sesli görüşme" anahtarı, varsayılan kapalı, hazır varsayılan ses. Reddedilen: anahtar + ses seçimi ve karşılama cümlesi |
| K3 | Sıra | GR teslim edilip birleştikten sonra. Reddedilen: GR durursa GSA önce |
| Maket | Ön yüz önce maket | Kayıt §5–§6: maket TL onaylı ("Gsa maketi uygun …"); Kabul 6'nın yeni görünümü için maket eki (adım 5b öncesi) |
| K4–K6 | Sürüm 2 | Bekliyor |

### Bugün (ölçüldü, HEAD b1c4bf76; GR birleşince yeniden ölçülür)

**Ekran ve bileşenler**
- Rota `frontend/src/routes/_app/chat.tsx` (`ChatPage`): arama parametresi `assistant`, `conversation`; genel sohbet
  yetenekleri `useGeneralAssistant` → `generalCapabilities`; ses bileti `useVoiceSession` (`features/assistants`).
- `features/conversations/components/chat-home.tsx` (394 satır, sınır 400): `md:grid-cols-[17rem_minmax(0,1fr)]`
  sabit sol panel (`<aside>`, `hidden md:flex`), mobilde `SidePanel` çekmecesi ("Asistanlar ve geçmiş"); `TargetChat`
  aynı dosyada; ek kararı `attach` / `rawUpload` (`:253-254`), ses yalnızca `current?.voice && startVoice` (asistan
  hedefi; genel hedefte hiç yok).
- `chat-sidebar.tsx` (96): "Yeni sohbet", `TargetCombobox` ("kiminle"), geçmiş arama, liste.
  `conversation-list.tsx` (103): dört durum (`loading` / `error` / boş / liste).
- `components/shared/chat/chat-conversation.tsx` (395, sınır 400): boş sohbette kesikli kutuda giriş metni + örnekler,
  yazma alanı `sticky bottom-0 mt-auto` hep altta; ataç düğmesi (`PaperclipIcon`, gizli `input[type=file]`,
  `ATTACHMENT_ACCEPT`), `useChatVoice` düğmesi. Tüketiciler (`git grep -ln ChatConversation`):
  `features/assistants/components/assistant-mode.tsx` (Dene), `features/collections/components/chat-panel.tsx`,
  `chat-home.tsx`; testler `chat-conversation.test.tsx`, `chat-conversation-refusal.test.tsx`, `use-chat-run.test.tsx`.
- `conversation-bar.tsx` (geçmiş çekmecesi deseni, `SidePanel` + `ConfirmDialog`) Playground'da; GSA'da değişmez.
- Sesli görüşme: `components/shared/voice-call/use-chat-voice.tsx` (mikrofon düğmesi + `VoiceStage`),
  `use-voice-call.ts`, `lib/voice-call/transport.ts` (`VoiceTicket`).
- Testler: `routes/_app/-chat/chat-page.test.tsx` (`renderRoute`, genel sohbette ek düğmesi kurum anahtarından;
  düğme `/Dosya ekle/` adıyla aranıyor), `conversation-list.test.tsx`, `use-chat-voice.test.tsx` ("Sesli konuş").
- Depolama: `lib/storage.ts` `STORAGE_KEYS` (`chatHistorySearch`, `chatDraft` sekme belleği), `lib/session-state.ts::useSessionState`.
- UI parçaları (`components/ui/`): `dropdown-menu`, `sheet`, `sidebar`, `tooltip`, `textarea`, `button` hazır.
  `ui/sidebar.tsx` uygulama kabuğunda (`app/app-shell.tsx`) tek sağlayıcıyla, `sidebar_state` çerezi (`:18,76`) ve
  Ctrl/Cmd+B kısayolu (`:23,89`) ile: ikinci bir `SidebarProvider` sohbet içinde aynı çerezi ve kısayolu paylaşır.

**Konuşmadan yazıya (yazdırma için)**
- `POST /voice/transcriptions` (`apps/portal_api/api/voice/studio.py:102-124`), izin `voice.use`
  (`access_map.py:351`, `Perm.VOICE_USE` üye düzeyi, `permissions.py:165`); `SpeechService.transcribe`
  (`modules/voice/services/speech_service.py:110-116`) kurum sözlüğünü istem olarak ekler, dosya sınırı
  `stt_file_max_bytes`, kaydetmez; rol yoksa 503 `speech_disabled`. Kurulum durumu `GET /voice/availability`.
- Ön yüzde yalnızca Ses stüdyosunda: `features/voice/api.ts::transcribe` (`:61`), `availabilityQueryOptions`
  (`:44`), kayıt `features/voice/hooks/use-recorder.ts` (MediaRecorder, bağımlılık yok); kullanan
  `features/voice/components/{stt-panel,consent-page}.tsx`. `components/shared` `features`'ı içe aktaramaz (§4.1).

**Sesli görüşme bileti**
- `POST /voice/agent/sessions` `{assistant_id: UUID}` (`apps/portal_api/api/voice/agent.py:45-46,69-85`; izin
  `voice.use`, `access_map.py:313`); kurgu `apps/portal_api/views/voice_ticket_service.py::VoiceTicketService.ticket`
  (`:47-70`): asistan erişimi → ses kanalı (409 `voice_channel_off`) → yayın → ses kişiye açık mı (403
  `voice_not_allowed`) → kurum (403) → taze anahtar → `_ticket` (kurum tavanlı süre, eşzamanlılık, bekleme
  ifadeleri, konuşmacı doğrulama). Genel asistan için yol yok.
- voice-agent biletin `assistant` kısa adını `assistant:<ad>` model adıyla agent-service'e gönderir
  (`infra/voice-agent/agent/clients.py:163-169`); `assistant_version` boş olabilir (`session.py:88-97`, `_version`).
- agent-service genel asistanı ses kanalında zaten çözer: `harness/services/assistant_resolver.py::_general`
  (`:85-99`): kurumda kapalıysa 403 `general_assistant_disabled`; portal dışı kanalda "bugünkü tanım" (hesap aracı,
  koleksiyon yok).
- Genel asistan ayarı: `studio/contract/records.py::GeneralSwitch` (`:271-281`, sütun adı = anahtar adı, göç
  0122–0124 emsali), `GeneralAssistantSettings` (`:285`), adaptör `studio/adapters/pg_general_assistant.py`
  (`_COLUMNS = ", ".join(GeneralSwitch)`), portal `api/studio/schemas.py:24,54`, `tenant_settings.py:41-57`.
  Ön yüz `features/tenant/schemas.ts::GENERAL_CAPABILITY_DEFAULTS`, `generalCapabilities`,
  `generalAssistantSchema`; ayar ekranı `features/tenant/components/general-assistant-settings.tsx` (+ test).
- Son göç `0125_re_general_reasoning_effort.py`; GR adım 6 bir göç ekler (GSA göçü onun ardına bağlanır).

**GR ile çakışma (GR planı `claude/gr` 0a18f7f8, kod yok):** GR adım 13 `components/shared/chat`
(`ATTACHMENT_ACCEPT`, kabul listesi, `data:` önizleme, ad çipi simgesi), `chat-home.tsx:253-254,378`,
`assistant-mode.tsx:356`, `features/tenant` (kurum anahtarı) dosyalarına dokunur.

**Uzun ileti (sürüm 2; ölçüldü HEAD 79b10485, kod b1c4bf76 ile aynı)**
- Sabit 4.000 üç katmanda: portal şemaları `apps/portal_api/api/conversations/schemas.py:15` (`GeneralChatIn.message`),
  `:30` (`ChatMessageIn.content`), `:42` (`PortalChatIn.message`); sözleşme `modules/conversations/contract/chat.py:15`
  `MAX_CONTENT = 4000` ve `clean_messages` (`:148-158`, 422 `validation_error` "İleti boş olamaz, en fazla 4000
  karakter"); alan `domain/conversation.py::clean_message` (`:16-20`) ve `history_for_model` (`:28-32`: **geçmişteki
  her ileti, kullanıcının ve asistanın, modele giderken 4.000'de kesiliyor**). Ön yüz
  `components/shared/chat/chat-conversation.tsx:24` `CONTENT_MAX = 4000`, `:311` `maxLength` (yapıştırılan uzun metin
  sessizce kesiliyor, sayaç yok), `:315-317` `rows={2}` + `max-h-40`. Otomatik büyüme `components/ui/textarea.tsx`'te
  zaten var (`field-sizing-content`); tavan 10rem.
- `clean_messages` tüketicileri (`git grep`): `services/chat_calls.py:77,89,141,154` (koleksiyon, asistan, önizleme /
  Dene, genel; durumsuz portal), `apps/portal_api/views/embed_service.py:212` (gömülü pencere, dış yüzey);
  `clean_message`: `services/conversations.py:157` (kayıtlı konuşma). `ChatIn` / `ChatMessageIn` portal ve gömme
  arasında ortak: `api/views/embed.py:16,140,201` (dış, public-api-engineer) ve `api/studio/schemas.py:282`
  (`AssistantPreviewChatIn(ChatIn)`), `PortalChatIn.messages`. Ön yüzün `lib/chat/types.ts::ChatMessageIn` elle
  tanımlı arayüz (üretilen tipe bağlı değil).
- Saklama: `conversation_messages.content` CHECK `length(content) BETWEEN 1 AND 100000` (göç 0022:49); sonraki
  göçlerde değişmemiş. agent-service ileti tavanı `modules/harness/domain/run.py:25` `CONTENT_MAX = 100_000`
  (`apps/agent_service/api/schemas.py:17`). **100.000'e kadar göç gerekmez.**
- Gövde: portal-api akış yollarında `stream_max_body_bytes = 10_485_760` (`apps/shared/config.py:114`), Traefik
  `chat-body-limit` 10 MiB, öteki yollar 100 MB; agent-service `max_body_bytes` 10 MiB. Durumsuz Dene en kötü durum
  20 × 100.000 karakter (Türkçe UTF-8 ≈ 2–4 MB) sınırın altında.
- Bağlam: `TOKEN_CHARS = 3` (`harness/services/token_budget.py:34`); 60.000 karakter ≈ 20 bin token.
  `request_input_tokens = 100000`, `chat_history_tokens = 12000` (`infra/limits.toml:31,33`; panel grubu "chat",
  `platform/domain/limits_admin.py:21`). `fit_history` son soruyu her zaman tutar
  (`harness/services/context_summary.py:77-86`); kayıtlı konuşmada özet eşiği `min(room × %70, chat_history_tokens)`
  (`:139`), o turun sorusu özete girmez (KSD2 K1). Sonuç: 12 bin tokeni aşan bir iletinin ayrıntısı sonraki turda
  özete döner; durumsuz kanalda (Dene) önceki geçmiş düşer (K5). Model: sunucuda `strong` 1.048.576 token
  (`infra/models.toml:76`), yerelde Ollama 16.384: yerelde ~25 bin karakteri aşan ileti bugünkü `context_too_long`
  hatasını alır.
- Koruma: `guard_check_max_chars = 20000` yalnızca koruma Dene'si ve dış koruma API'si (`guard/services/checks.py:46`,
  `public_api.py:31`); **sohbet yolunda kullanılmıyor**. Sohbet LiteLLM geçidinden geçer
  (`infra/litellm/config.*.yaml` `guardrails`): kural katmanı her metnin tamamına (`guard/services/gateway.py:244-260`),
  anlam yargıcı yalnızca son kullanıcı iletisine (`guard/domain/messages.py::input_text`) ve `judge_excerpt` ile en çok
  `JUDGE_MAX_CHARS = 6000` (baş + son; `guard/domain/segments.py:20,90-96`). Bugün ileti ≤ 4.000 olduğu için tamamı
  yargılanıyor; ek metni ayrı ileti (`harness/domain/attachments.py::attachment_message`, son sorudan önce) olduğundan
  anlam yargısına hiç girmiyor (K6).
- Öteki kırpmalar (değişmez): soru konuları `QUESTION_MAX = 1000` maskeyle kırpılır
  (`services/conversations.py:244`); paylaşılan geri bildirim sorusu `SHARED_QUESTION_MAX = 2000`
  (`services/feedback.py:65`).
- Kısıt kalıbı: `hisar_core/limits/catalog.py` (`Limit`, kapsam, `BOUNDS` `:272`), panel artışı tek seferde en çok
  2× (`limits/service.py:8`), `infra/limits.toml` `[tenant]`, docs/11 satırı. Ön yüze `/tenants/me` `limits`
  (`TenantLimitsOut`, `extra="allow"`, `additionalProperties: integer`; `api/platform/schemas.py`): koruma anahtarları
  şemaya ad eklemeden ek alan olarak gidiyor (`frontend/src/lib/tenant-limits/defaults.ts`,
  `features/guardrails/schemas.ts:75`). Panel etiketi `frontend/src/lib/limits/labels.ts`.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Katlanır geçmiş paneli | (a) shadcn `ui/sidebar` ikinci sağlayıcı; (b) Radix `Collapsible`; (c) mevcut düzen + açık/kapalı durumu `useSessionState` + `SidePanel` (mobil) | (c). (a) kabuktaki sağlayıcıyla çerez ve Ctrl+B kısayolunu paylaşır (`ui/sidebar.tsx:18-23,76,89`); (b) yalnızca içerik gizler, ızgara sütununu yönetmez. Durum `lib/storage.ts` anahtarıyla (K1). |
| "+" menüsü | `components/ui/dropdown-menu` (Radix; `user-menu.tsx`, `notification-bell.tsx` emsali) / elle açılır kutu | Hazır bileşen: klavye, odak, Esc ve ARIA Radix'te. |
| Mikrofonla kayıt | `features/voice/hooks/use-recorder.ts` (MediaRecorder) / Web Speech API / yeni paket | Mevcut kanca `lib`'e taşınır (§6 madde 0; ikinci kullanıcı var). Web Speech API sesi tarayıcı satıcısının bulutuna gönderir: "veri binadan çıkmaz" ilkesine aykırı. Paket yok. |
| Yazıya dökme | `POST /voice/transcriptions` (Whisper, LiteLLM) / yeni uç | Mevcut uç; sözlük istemi ve kurum sınırı onda. `transcribe` ve `availabilityQueryOptions` `lib`'e taşınır. |
| Genel sohbette ses | (a) `VoiceTicketService`'e genel hedef; (b) genel asistanı gizli asistan kaydı yapmak; (c) ayrı uç | (a): bilet kuralları tek yerde kalır, agent-service genel sesi zaten çözer (`_general`). (b) yapay veri; (c) kopya kural. |
| Ses açma anahtarı | `GeneralSwitch` yeni değer + sütun (GY deseni) / kurum kısıtı (`limits.toml`) | GY deseni: genel sohbet yetenekleri aynı yerde, denetim ayrıntısı hazır, ayar ekranı hazır. Kısıt değil: sayı değil, genel asistana özgü yetenek. |
| Karşılama ve düzen | Mevcut `EmptyState`, `AssistantAvatar`, tasarım tokenleri | Yeni bileşen yok; yalnızca yerleşim. |
| İleti sınırının kaynağı (sürüm 2) | (a) sabiti büyütmek (4.000 → N); (b) mevcut bir kısıta bağlamak (`guard_check_max_chars`, `chat_attachment_chars`); (c) yeni kurum kısıtı `hisar_core.limits.Limit` + `infra/limits.toml` + panel, şemada sabit tavan ve asıl sınır kurumdan 422 (`guard_check_max_chars` / `TEXT_MAX` emsali, `api/guard/schemas.py:43`) | (c). (a) §7.10'a aykırı (kısıt yapılandırmadan). (b) anlamları başka: biri koruma Dene'sinin metni, öteki eklerin toplam metni; birini değiştirmek ötekini değiştirir. Tavan 100.000: saklama CHECK'i ve agent-service ileti tavanıyla aynı, göçsüz. |
| İleti sınırının ön yüze gelişi | (a) `TenantLimitsOut`'a adlı alan; (b) mevcut ek alan yolu (`extra="allow"`, koruma anahtarları emsali) + `useTenantLimits` + `TENANT_LIMITS_DEFAULT` | (b): şema ve üretilen tip değişmez, kaynak adımı ön yüzü kırmaz; yüklenene kadar önerilen varsayılan (`frontend-gates` › `useTenantLimits`). |
| Gömülü pencere ayrımı | (a) ortak `ChatMessageIn` tavanını büyütüp gömmede servisle 4.000 tutmak; (b) portal girdileri için ayrı ileti şeması, gömmenin `ChatIn` / `ChatMessageIn`'i aynen; `clean_messages` sınırı parametreyle, varsayılanı bugünkü `MAX_CONTENT` | (b): (a) dış şemanın belgelenen sınırını gerçek davranıştan ayırır ve dış şemayı değiştirir. (b)'de `embed_service.py` ve dış OpenAPI bölümü değişmez. |
| Yazma alanının büyümesi | `ui/textarea` `field-sizing-content` (kurulu) / yığın dışı otomatik boy paketi / kendi ölçüm kodu | Kurulu yetenek; yalnızca tavan sınıfı değişir. Paket yok (§8). Bu CSS özelliğini desteklemeyen tarayıcıda bugünkü sabit yükseklik + kaydırma kalır; destek uygulamada ekran görüntüsüyle doğrulanır. |
| Kalan karakter ve aşım | Yazma alanının `maxLength`'i (bugün; sessiz kesme) / form kütüphanesi doğrulaması / küçük gösterge + `lib/format.ts` sayı biçimi + `aria-live` | Gösterge: yazma alanı react-hook-form formu değil (`<form>` izinli tek dosya, `code-standard.test.ts:49`), sınır kurumdan; metin `t("…")` + `{{max}}` yer tutucu (`lib/form-errors.ts::limitError` dili). `maxLength` kalkar: yapıştırma kesilmez, Gönder kapanır. |

Yeni bağımlılık yok (§8); `frontend/package.json` ve `backend/pyproject.toml` değişmez.

### Modül ve sözleşme taslağı (alan düzeyi)

- **studio:** `GeneralSwitch.VOICE_CALL = "voice_call"`; `GeneralAssistantSettings.voice_call: bool = False`;
  göç: `tenant_general_assistant.voice_call BOOLEAN NOT NULL DEFAULT false` (satır yoksa varsayılan eşitliği testte).
  Portal `GeneralAssistantIn.voice_call: bool | None = None` (gönderilmezse değişmez), `GeneralAssistantOut.voice_call:
  bool | None = None` (varsayılan değersiz; sunucu doldurur; daraltılmayacak, çünkü öteki GY anahtarlarıyla aynı
  biçim ve ön yüz eksik alanı varsayılanla okur). Denetim ayrıntısı mevcut mekanizmadan.
- **Bilet (görünüm, `apps/portal_api/views`):** genel hedef dalı: genel asistan kurumda açık (değilse 403
  `general_assistant_disabled`), `voice_call` açık (değilse 409 `voice_channel_off`, Türkçe metin genel sohbete göre),
  varsayılan ses kişiye açık (403 `voice_not_allowed`), kurum hazır (403), taze anahtar; `_ticket` aynı (süre ve
  eşzamanlılık kurumdan, `assistant` = `general-assistant`, sürüm boş, sonuç şeması yok). Sözleşme değişmez:
  studio'nun `GeneralAssistant` okuma yolu kullanılır. Yeni hata kodu yok.
- **Portal uç:** `SessionIn`: `assistant_id: UUID | None = None`, `general: bool | None = None`; tam biri zorunlu
  (ikisi ya da hiçbiri 422 `validation_error`). Portal iç uç; dış API değil. docs/03 portal bölümü.
- **voice-agent:** değişiklik beklenmiyor (bilet alanları aynı); genel bilet ayrıştırma testi eklenir.
- **Ön yüz:** yeni `lib` modülleri taşımayla (konuşma tanıma API'si, kayıt kancası); `STORAGE_KEYS` yeni sekme belleği
  anahtarı (K1); sohbet bileşeni Sohbet ekranına özgü düzeni bir seçenekle açar, öteki tüketicilerde varsayılan
  bugünkü düzen.
- **Uzun ileti (sürüm 2):**
  - Kısıt `chat_message_max_chars`, kapsam tenant, önerilen varsayılan 60.000 (K4); panel aralığı 1.000–100.000
    (`BOUNDS`), panel grubu "chat". docs/11 satırı.
  - conversations: sözleşmedeki `MAX_CONTENT = 4000` gömülü pencerenin sınırı olarak kalır; `clean_messages`'a
    isteğe bağlı sınır (verilmezse `MAX_CONTENT`; geriye uyumlu, `embed_service.py` değişmez). Kayıtlı konuşma
    (`clean_message`) ve durumsuz portal çağrıları (koleksiyon, asistan, önizleme / Dene, genel) sınırı kurumun etkin
    kısıtından alır; geçmişin modele giden kırpması (`history_for_model`) da aynı kurum sınırıyla. Hata bugünkü 422
    `validation_error`, Türkçe ileti sınır değeriyle; yeni hata kodu yok.
  - Portal şemaları: `GeneralChatIn.message`, `PortalChatIn.message` ve portal ileti şeması (ayrı model;
    `PortalChatIn.messages` ve `AssistantPreviewChatIn` bunu kullanır) şema tavanı 100.000; asıl sınır kurumdan.
    Gömmenin `ChatIn` / `ChatMessageIn`'i 4.000 ile aynen. Alan eklenmez ve kaldırılmaz; üretilen tipte yalnızca yeni
    portal ileti modeli belirir.
  - Ön yüz: `TENANT_LIMITS_DEFAULT`'a anahtar (60.000); yazma alanı sınırı `useTenantLimits`'ten; panel etiketi
    `lib/limits/labels.ts`. Sayaç sınırın yüzde 90'ını geçince görünür (eşik adlı sabit, maket ekinde kesinleşir).

### Etki haritası (§10, ADR-102 madde 4)

| Değişiklik | Tüketici (dosya) | Adım (sahip) |
|---|---|---|
| `use-recorder` ve `transcribe` / `availabilityQueryOptions` `lib`'e taşınır | `features/voice/components/{stt-panel,consent-page}.tsx`, `features/voice/api.ts` (öteki dışa aktarımlar kalır), `features/voice` testleri | 1 (frontend) |
| `chat-conversation.tsx` yazma alanı ayrı dosyaya, `chat-home.tsx` `TargetChat` ayrı dosyaya (davranışsız) | `assistant-mode.tsx`, `collections/components/chat-panel.tsx`, `chat-home.tsx`, `chat-conversation*.test.tsx`, `use-chat-run.test.tsx`, `chat-page.test.tsx` | 1 (frontend) |
| `GeneralSwitch` yeni değer, sütun | `pg_general_assistant.py`, `studio/services` (kayıt), `api/studio/{schemas,tenant_settings}.py`, `harness/services/assistant_resolver.py` (okur, değişmez), `tests/{modules,contracts}/studio`, `tests/portal_api` genel asistan testleri, docs/02, docs/03; `frontend/src/lib/{openapi.json,api-types.gen.ts}` (bağlı dosya) | 2 (platform; göç başı) |
| Bilet genel hedef, `SessionIn` | `views/voice_ticket_service.py` (platform), `api/voice/agent.py` (voice), `features/assistants/api.ts::startVoiceSession` (ön yüz, adım 5), `infra/voice-agent` testi, `tests/portal_api` ses bileti testleri, docs/03; bağlı dosya `openapi.json`, `api-types.gen.ts` | 3 (platform, voice) |
| Sohbet düzeni, geçmiş paneli, "kiminle" yerinin değişmesi | `chat-home.tsx`, `chat-sidebar.tsx`, `target-combobox.tsx`, `chat.tsx`, `lib/storage.ts`, `chat-page.test.tsx`, `conversation-list.test.tsx`, docs/10 › Sohbet | 4 (frontend) |
| Ataç → "+" menüsü, yazdırma, genel sohbette ses düğmesi, ayar anahtarı | `chat-conversation` yazma alanı, `attachment-chips-parts.tsx` (GR kabul listesi aynen), `use-chat-voice.tsx`, `chat-page.test.tsx` (`/Dosya ekle/` sorgusu), `features/tenant/{schemas.ts,components/general-assistant-settings.tsx}` (+ test), `lib/errors.ts` (mevcut kodlar), docs/10 | 5 (frontend) |
| Ses görüşmesi analitiği genel asistanla | `routes/_app/analytics_.calls.*`, `lib/builtin-assistants.ts` (yerleşik ad zaten var) | 5 (frontend; uygulamada aranır, değişiklik beklenmiyor) |
| Yeni kısıt `chat_message_max_chars` | `hisar_core/limits/catalog.py` (`Limit`, `BOUNDS`), `modules/platform/domain/limits_admin.py` (`GROUPS["chat"]`), `infra/limits.toml` (bağlı dosya; sahip devops), docs/11, `tests/core/test_limits_defaults.py` ve panel testleri | 3b (platform) |
| İleti doğrulaması kurumdan, geçmiş kırpması | `conversations/contract/{chat,__init__}.py`, `domain/conversation.py`, `services/{conversations,chat_calls}.py`, `tests/{modules,contracts}/conversations`; `views/embed_service.py` (değişmez, varsayılan sınır; public-api-engineer teslimde doğrular); `services/feedback.py` ve soru konuları kırpması (değişmez) | 3b (platform) |
| Portal girdi şemaları, ortak şemanın ayrılması | `api/conversations/schemas.py`, `api/studio/schemas.py` (`AssistantPreviewChatIn`), `api/knowledge/collections.py` ve `general_chat.py` (aynı şemayı kullanır, değişmez), `api/views/embed.py` (değişmez), `tests/portal_api`, `test_openapi_contract.py`; bağlı dosya `frontend/src/lib/{openapi.json,api-types.gen.ts}`; docs/03 (`:359` ve portal sohbet bölümleri, üretilen bölüm) | 3b (platform) |
| Yazma alanı: büyüme tavanı, sayaç, aşım, `maxLength`'in kalkması | adım 1'in yazma alanı dosyası ve `chat-conversation.tsx` (`CONTENT_MAX`), tüketiciler `assistant-mode.tsx`, `collections/components/chat-panel.tsx`, `chat-home.tsx` (değişmez, aynı davranışı alır), `chat-conversation*.test.tsx`, `chat-page.test.tsx`, `lib/tenant-limits/defaults.ts`, `lib/limits/labels.ts` (+ `labels.test.ts`), `locales/en/*.json`, docs/10 › Sohbet; `frontend/e2e/chat.spec.ts` (test-engineer, teslim notu 3 kapsamında; uzun metin senaryosu yok) | 5b (frontend) |

Mimari harita değişmez (yeni modül, servis, kova yok).

### Adımlar

Sıra 1 → 2 → 3 → 3b → maket eki (TL onayı) → 4 → 5 → 5b → teslim kapısı → push (TL) → 6. Aynı dosya iki ajana
verilmez; göç başı platform (adım 2; `down_revision` GR'li HEAD'in başına, `alembic heads` tek baş); 3b göç yazmaz.
Kaynak adımlarında (2, 3, 3b) ön yüz `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts
src/enum-maps.test.ts` yeşil; yeni enum yok. 3b'den 5b'ye kadar sunucu 60.000'i kabul eder, ön yüz 4.000'de kalır
(zararsız ara durum).

| # | Sahip | Ne | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 1 | frontend | Davranışsız taşıma / bölme (§4.2.12): kayıt kancası ve konuşma tanıma API'si `lib`'e; yazma alanı ve `TargetChat` ayrı dosyalara | `frontend/src/{lib,components/shared/chat,features/voice,features/conversations}` | mevcut testler değişmeden: `vitest src/features/voice src/features/conversations src/components/shared src/routes/_app/-chat`, kural testleri, `tsc -b` |
| 2 | platform | `voice_call` anahtarı: sözleşme, göç, adaptör, portal şeması, docs/02, docs/03 | `backend/modules/studio`, `backend/migrations`, `backend/apps/portal_api/api/studio`, `backend/tests/{modules,contracts}/studio`, `backend/tests/portal_api` | birim, sözleşme (sahte + gerçek kapsam; varsayılan kapalı; yazılmayan anahtar değişmez; denetim ayrıntısı), göç (upgrade / downgrade fikstürde), API |
| 3 | platform (görünüm), voice (router, voice-agent testi); security danışır | Genel hedef bileti; `SessionIn`; docs/03 | `backend/apps/portal_api/views/voice_ticket_service.py`, `backend/apps/portal_api/api/voice/agent.py`, `backend/tests/portal_api`, `infra/voice-agent/tests` | birim / API: açık → bilet (`general-assistant`, sürüm boş, kurum tavanı); anahtar kapalı 409; genel kapalı 403; ses izinsiz 403; `voice.use` yok 403; iki alan / hiç alan 422; ret dallarında anahtar basılmaz; voice-agent genel bileti ayrıştırır |
| 3b | platform; devops (`limits.toml` satırı) ve public-api-engineer (gömme şeması aynı) danışır, security K6'da | Uzun ileti: kısıt anahtarı, panel aralığı ve grubu, kurumdan doğrulama (kayıtlı ve durumsuz portal), geçmiş kırpması kurum sınırıyla, portal ileti şemasının ayrılması, docs/03, docs/11 | `backend/hisar_core/limits`, `backend/modules/{platform,conversations}`, `backend/apps/portal_api/api/{conversations,studio}`, `infra/limits.toml` (bağlı), `backend/tests/{core,modules,contracts,portal_api}` | birim: varsayılanda 60.000 kabul, 60.001 → 422 Türkçe ileti; kurum istisnası (düşük ve yüksek) uygulanır; şema tavanı 100.001 → 422; durumsuz Dene'de her ileti kurum sınırıyla; geçmiş kırpması kurum sınırıyla (4.000'i aşan önceki ileti kesilmez); gömme 4.001 → 422 (değişmez); panel 999 ve 100.001'i reddeder; `limits.toml` ↔ katalog testi. Sözleşme (sahte + gerçek kapsam): 100.000 karakterlik ileti gerçek Postgres'te saklanır (CHECK sınırı, göç yok). OpenAPI: gömme bölümü değişmez |
| maket eki | yönetici → TL | GSA maketine yazma alanının uzun metin hâli: büyümüş alan ve kaydırma, sayaç (kalan), aşım ("N karakter fazla", Gönder kapalı); masaüstü ve mobil. TL onay satırı kayda aynen | Design artifact | TL görsel onayı (5b'den önce; onaysız ön yüz kodu yok, kayıt §5) |
| 4 | frontend | Düzen: boşta ortada karşılama + yazma alanı + örnekler, sonra alta yapışma; geçmiş paneli varsayılan kapalı, aç/kapa düğmesi (`aria-expanded`, `aria-controls`), K1 durumu; "kiminle" yazma alanının alt çubuğunda; mobil çekmece; docs/10 | `frontend/src/features/conversations`, `frontend/src/routes/_app/chat.tsx`, `frontend/src/lib/storage.ts`, `frontend/src/components/shared/chat` (yalnızca seçenek) | vitest `renderRoute`: dört durum; boşta yazma alanı karşılama bölgesinde, ilk iletiden sonra altta; panel kapalı başlar, açılır / kapanır, sekmede hatırlanır (K1); Dene ve koleksiyon sohbeti testleri değişmeden geçer; ekran görüntüsü (masaüstü, mobil, koyu tema) |
| 5 | frontend | "+" menüsü (Dosya veya resim ekle; GR kabul kararı aynen), yazdırma düğmesi (kayıt süresi göstergesi, canlı bölge duyurusu, iptal; döküm yazma alanına eklenir, gönderilmez), genel sohbette sesli görüşme düğmesi (`voice_call` + `can(me, "voice.use")`), Ayarlar'da "Sesli görüşme" anahtarı; docs/10 | `frontend/src/components/shared/{chat,voice-call}`, `frontend/src/features/{conversations,tenant}`, `frontend/src/routes/_app/chat.tsx`, `frontend/src/lib` | vitest: menü klavyeyle açılır, satır anahtar kapalıyken yok, dosya seçimi yüklemeyi başlatır; yazdırma: desteklenmeyen tarayıcı, izin reddi, kayıt → döküm taslağa eklenir ve gönderilmez, 503 / 413 Türkçe hata, `voice.use` yoksa düğme yok; ses düğmesi yalnızca anahtar açık + izinliyken; ayar formu anahtarı gönderir; kural testleri, `tsc -b`, prettier |
| 5b | frontend | Yazma alanı uzun metin: sınır `useTenantLimits`'ten (yüklenene kadar önerilen varsayılan), `maxLength` kalkar, büyüme tavanı ekranın yaklaşık yarısı sonra iç kaydırma, sayaç ve aşım iletisi (`aria-live`, Türkçe, `{{max}}`), aşımda Gönder ve Enter göndermez; panel etiketi; docs/10 › Sohbet (sınır kurumdan, aşımda Gönder kapalı) | adım 1'in yazma alanı dosyası, `frontend/src/components/shared/chat`, `frontend/src/lib/{tenant-limits,limits}`, `frontend/src/locales/en` | vitest: sınır kurum değerinden (ör. 10.000 ve 60.000 ile); sınır altında sayaç yok, eşikte "kalan N", aşımda "N karakter fazla" ve Gönder kapalı, Enter göndermez; uzun metin yapıştırılınca kesilmez; Dene ve koleksiyon sohbetinde aynı davranış, düzen testleri değişmeden geçer; `labels.test.ts`; kural testleri, `tsc -b`, prettier; ekran görüntüsü (uzun metin, masaüstü ve mobil) |
| 6 | TL → devops | Dağıtım (göç; `update.sh`, bakım penceresi gerekmez; yeni kısıt anahtarı: bütün uygulama servisleri yeniden kurulur) ve sunucuda elle bakış: yazdırma Türkçe, genel sohbette sesli görüşme, genel sohbette ~50.000 karakterlik ileti gönderilip cevaplanır ve bir sonraki soruda konuşma sürer | sunucu | rapor |

### Doğrulama

- Kapılar: `frontend-gates` (adım 1, 4, 5, 5b), `backend-gates` (adım 2, 3, 3b; `infra/voice-agent` kendi
  kilidiyle); teslimden önce tek tam koşu. E2E yok (TL istemedikçe). Ölçüm yok: model ve ölçüm setleri değişmez;
  uzun geçmişin etkisi K5'in ayrı işinde sunucuda ölçülür. Yerelde (Ollama 16 bin token) ~25 bin karakteri aşan ileti
  bugünkü `context_too_long` hatasını alır; bu beklenen davranıştır.
- Erişilebilirlik: bütün düğmeler adlı ve klavyeyle; tek tuş kısayolu yok (WCAG 2.1.4); odak panel kapanınca düğmeye
  döner; kayıt durumu `aria-live`; `prefers-reduced-motion` altında geçiş yok; Türkçe metinler `t("…")`.
- Tasarım: `docs/design-dna.md` tokenleri; PR öncesi `docs/vendor/vercel-web-interface-guidelines.md`; ekran görüntüleri
  teslim kaydına.

### ADR / anayasa etkisi

Yok. Yeni anahtar GY deseninin (ADR-037 eki) örneği; ses kuralları SES (ADR-089) içinde. Uzun ileti §7.10'un
(kısıt yapılandırmadan) uygulamasıdır; koruma kuralı (K6 önerisi) KS / ADR-104 içinde değişmez. `docs/02`, `docs/03`,
`docs/10`, `docs/11` kodla aynı commit'te.

### İzleme

| İstek | Madde |
|---|---|
| "Claude benzeri yap, yazma alanı ilk başta ortada olsun" | Kabul 1, adım 4 |
| "eski sohbetleri default kapalı getir, açılır kapanır olsun" | Kabul 2, K1, adım 4 |
| "Sohbet konuşma aracılığı ile de yazabilsin" | Kabul 4, adım 1 (taşıma), 5 |
| "konuşabilme özelliği genel sohbette de de olsun" | Kabul 5, K2, adım 2, 3, 5 |
| "+ butonu ile dosya vs ekleme yapabilsin" | Kabul 3, K3, adım 5 (GR resim eki aynen) |
| "genel sohbet alanında bir text limiti var onu da baya geniş yap" | Kabul 6, K4, adım 3b, 5b |
| "Ayrıntılı birşey istediğimizde text yazma yetmiyor" | Kabul 6 (yapıştırma kesilmez, büyüyen alan, sayaç), maket eki, adım 5b |
| "Tasarım yaparken bunu da genişlet çünkü artık bağlam pencerimiz büyük" | Kabul 6 (geçmiş kırpması kurum sınırıyla), K5 (geçmiş penceresi), K6 (koruma), adım 3b |
