# GSA — Sohbet ekranı: ortada yazma alanı, katlanır geçmiş, "+" menüsü, mikrofonla yazdırma, genel sohbette sesli görüşme

**Durum: sürüm 1 (2026-12-20), TL onaylı (K1 sekmede hatırlanır, K2 anahtar varsayılan kapalı, K3 GR'den sonra); tasarım kapısı bekliyor.** Dal `claude/sa` (main b1c4bf76). Kayıt
`docs/denetim/2026-12-20-gsa.md`. **Ön koşul: GR teslim edilip main'e birleşmiş olmalı (TL K10 "teker teker").** "Bugün"
ve etki haritası GR'li HEAD'de yeniden ölçülür (GR adım 13 aynı dosyalara dokunuyor).

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "genel sohbet arayüzünü de beğenmiyorum. Claude benzeri yap, yazma alanı ilk başta ortada olsun, eski sohbetleri default kapalı getir, açılır kapanır olsun. Sohbet konuşma aracılığı ile de yazabilsin, yine konuşabilme özelliği genel sohbette de de olsun. + butonu ile dosya vs ekleme yapabilsin."
- **Amaç:** Sohbet ekranı sade, odaklı bir düzene geçer (Claude'a benzer akış, Hisar'ın kendi görünümü, docs/design-dna.md).
- **Kabul 1 — ortada yazma alanı:** Boş sohbette karşılama cümlesi, yazma alanı ve örnek sorular ekranın ortasında; ilk iletiden sonra yazışma akar, yazma alanı alta yapışır. "Kiminle" seçimi yazma alanının alt çubuğuna taşınır.
- **Kabul 2 — katlanır geçmiş:** Eski sohbetler paneli (yeni sohbet, arama, liste) varsayılan kapalı; tek düğmeyle açılır / kapanır, klavyeyle ve ekran okuyucuyla kullanılır; mobilde çekmece. Yükleniyor / boş / hata / dolu durumları bugünkü gibi.
- **Kabul 3 — "+" menüsü:** Ataç düğmesi yerine "+"; menüde "Dosya veya resim ekle" (GR'nin kabul ettiği türler, aynı sınırlar ve kurum anahtarları). Kapalıysa menü satırı yok; sürükle-bırak sürer.
- **Kabul 4 — mikrofonla yazdırma:** Mikrofon düğmesi konuşmayı yazıya döker, metin yazma alanına düşer; kullanıcı düzeltip gönderir (kendiliğinden gönderilmez). Ses ve döküm saklanmaz. Yalnızca ses izni olan kişide ve konuşma tanıma kurulumda açıksa; mikrofon izni reddedilirse açık mesaj.
- **Kabul 5 — genel sohbette sesli görüşme:** Asistanlardaki sesli görüşme genel sohbette de olur; kurum yöneticisi Ayarlar › Asistanlar › Genel asistan'da açar (K2). Bugünkü kurallar aynı: süre ve eşzamanlılık kurumdan, yazısı denetim için saklanır, ses saklanmaz, sohbete yazılmaz.
- **Riskli alanlar:** güvenlik ve yetki (yeni ses bileti yolu: genel sohbet için görüşme anahtarı basılır; security danışır) · veri (göç: genel asistan ayarına bir sütun) · modüller arası sözleşme (studio genel asistan ayarı) · dış API yok · kalite veto alanı yok · kiracı: mevcut desen.
- **Kapsam dışı:** asistan sihirbazı / Dene / koleksiyon sohbeti / Playground görünümü (aynı kalır; hizalama ayrı iş) · genel sohbet için ses seçimi ve ses kartı ayarları (K2 alternatifi) · canlı (akışlı) yazdırma · resim ekinin kendisi (GR) · uygulama kabuğu (sol menü) · E2E.
- **K1 — Geçmiş paneli açık bırakılırsa hatırlansın mı?** Öneri: sekme boyunca hatırlanır, yeni oturumda yine kapalı ("varsayılan kapalı" korunur). Alternatif: kalıcı tercih (tarayıcı kapanınca da açık kalır) ya da hiç hatırlanmaz.
- **K2 — Genel sohbette sesli görüşme nasıl açılsın?** Öneri: genel asistan ayarına "Sesli görüşme" anahtarı, varsayılan kapalı; kurumun hazır varsayılan sesiyle. Alternatif: anahtar + ses seçimi ve karşılama cümlesi (asistan ses kartı gibi; daha büyük iş).
- **K3 — Sıra:** Öneri: GR teslim edilip birleştikten sonra (K10). Alternatif: GR adım 0 durursa GSA önce koşar, GR adım 13 kendi resim satırını GSA'nın "+" menüsüne ekler (GR planı değişmez, yalnızca düğme yeri).
- **Adım → sahip:** 1 frontend (davranışsız taşıma / bölme) · 2 platform (genel asistan ses anahtarı, göç) · 3 platform + voice (genel sohbet ses bileti) · 4 frontend (düzen ve geçmiş paneli) · 5 frontend (yazma alanı: "+", yazdırma, sesli görüşme, ayar anahtarı) · 6 TL (sunucuda elle bakış).
- **Risk:** orta. Ortak sohbet bileşeni Dene ve koleksiyon sohbetinde de kullanılıyor; onların görünümü değişmemeli (testle korunur). GR ile aynı dosyalar: sıra K3.

## Teknik ek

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

Mimari harita değişmez (yeni modül, servis, kova yok).

### Adımlar

Sıra 1 → 2 → 3 → 4 → 5 → teslim kapısı → push (TL) → 6. Aynı dosya iki ajana verilmez; göç başı platform (adım 2;
`down_revision` GR'li HEAD'in başına, `alembic heads` tek baş). Kaynak adımlarında (2, 3) ön yüz `npx tsc -b --noEmit`
ve `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil; yeni enum yok.

| # | Sahip | Ne | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 1 | frontend | Davranışsız taşıma / bölme (§4.2.12): kayıt kancası ve konuşma tanıma API'si `lib`'e; yazma alanı ve `TargetChat` ayrı dosyalara | `frontend/src/{lib,components/shared/chat,features/voice,features/conversations}` | mevcut testler değişmeden: `vitest src/features/voice src/features/conversations src/components/shared src/routes/_app/-chat`, kural testleri, `tsc -b` |
| 2 | platform | `voice_call` anahtarı: sözleşme, göç, adaptör, portal şeması, docs/02, docs/03 | `backend/modules/studio`, `backend/migrations`, `backend/apps/portal_api/api/studio`, `backend/tests/{modules,contracts}/studio`, `backend/tests/portal_api` | birim, sözleşme (sahte + gerçek kapsam; varsayılan kapalı; yazılmayan anahtar değişmez; denetim ayrıntısı), göç (upgrade / downgrade fikstürde), API |
| 3 | platform (görünüm), voice (router, voice-agent testi); security danışır | Genel hedef bileti; `SessionIn`; docs/03 | `backend/apps/portal_api/views/voice_ticket_service.py`, `backend/apps/portal_api/api/voice/agent.py`, `backend/tests/portal_api`, `infra/voice-agent/tests` | birim / API: açık → bilet (`general-assistant`, sürüm boş, kurum tavanı); anahtar kapalı 409; genel kapalı 403; ses izinsiz 403; `voice.use` yok 403; iki alan / hiç alan 422; ret dallarında anahtar basılmaz; voice-agent genel bileti ayrıştırır |
| 4 | frontend | Düzen: boşta ortada karşılama + yazma alanı + örnekler, sonra alta yapışma; geçmiş paneli varsayılan kapalı, aç/kapa düğmesi (`aria-expanded`, `aria-controls`), K1 durumu; "kiminle" yazma alanının alt çubuğunda; mobil çekmece; docs/10 | `frontend/src/features/conversations`, `frontend/src/routes/_app/chat.tsx`, `frontend/src/lib/storage.ts`, `frontend/src/components/shared/chat` (yalnızca seçenek) | vitest `renderRoute`: dört durum; boşta yazma alanı karşılama bölgesinde, ilk iletiden sonra altta; panel kapalı başlar, açılır / kapanır, sekmede hatırlanır (K1); Dene ve koleksiyon sohbeti testleri değişmeden geçer; ekran görüntüsü (masaüstü, mobil, koyu tema) |
| 5 | frontend | "+" menüsü (Dosya veya resim ekle; GR kabul kararı aynen), yazdırma düğmesi (kayıt süresi göstergesi, canlı bölge duyurusu, iptal; döküm yazma alanına eklenir, gönderilmez), genel sohbette sesli görüşme düğmesi (`voice_call` + `can(me, "voice.use")`), Ayarlar'da "Sesli görüşme" anahtarı; docs/10 | `frontend/src/components/shared/{chat,voice-call}`, `frontend/src/features/{conversations,tenant}`, `frontend/src/routes/_app/chat.tsx`, `frontend/src/lib` | vitest: menü klavyeyle açılır, satır anahtar kapalıyken yok, dosya seçimi yüklemeyi başlatır; yazdırma: desteklenmeyen tarayıcı, izin reddi, kayıt → döküm taslağa eklenir ve gönderilmez, 503 / 413 Türkçe hata, `voice.use` yoksa düğme yok; ses düğmesi yalnızca anahtar açık + izinliyken; ayar formu anahtarı gönderir; kural testleri, `tsc -b`, prettier |
| 6 | TL → devops | Dağıtım (göç; `update.sh`, bakım penceresi gerekmez) ve sunucuda elle bakış: yazdırma Türkçe, genel sohbette sesli görüşme | sunucu | rapor |

### Doğrulama

- Kapılar: `frontend-gates` (adım 1, 4, 5), `backend-gates` (adım 2, 3; `infra/voice-agent` kendi kilidiyle);
  teslimden önce tek tam koşu. E2E yok (TL istemedikçe). Ölçüm yok (model davranışı değişmez).
- Erişilebilirlik: bütün düğmeler adlı ve klavyeyle; tek tuş kısayolu yok (WCAG 2.1.4); odak panel kapanınca düğmeye
  döner; kayıt durumu `aria-live`; `prefers-reduced-motion` altında geçiş yok; Türkçe metinler `t("…")`.
- Tasarım: `docs/design-dna.md` tokenleri; PR öncesi `docs/vendor/vercel-web-interface-guidelines.md`; ekran görüntüleri
  teslim kaydına.

### ADR / anayasa etkisi

Yok. Yeni anahtar GY deseninin (ADR-037 eki) örneği; ses kuralları SES (ADR-089) içinde. `docs/02`, `docs/03`,
`docs/10` kodla aynı commit'te.

### İzleme

| İstek | Madde |
|---|---|
| "Claude benzeri yap, yazma alanı ilk başta ortada olsun" | Kabul 1, adım 4 |
| "eski sohbetleri default kapalı getir, açılır kapanır olsun" | Kabul 2, K1, adım 4 |
| "Sohbet konuşma aracılığı ile de yazabilsin" | Kabul 4, adım 1 (taşıma), 5 |
| "konuşabilme özelliği genel sohbette de de olsun" | Kabul 5, K2, adım 2, 3, 5 |
| "+ butonu ile dosya vs ekleme yapabilsin" | Kabul 3, K3, adım 5 (GR resim eki aynen) |
