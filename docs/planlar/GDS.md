# GDS — Genel sohbette kişi kendi düşünme seviyesini seçer

**Durum: sürüm 5 (2026-12-24), TL onaylı: yalnızca K3 değişti, dağıtım ölçümü beklemez (`(s5)`); kod sürüm 4'teki gibi. Sürüm 4 (`047a3733`) UYGUN: sesli görüşme başlangıç ekranının düzeni (`(s4)`). Sürüm 3 (`8ef8a433`) UYGUN, `34716084` onunla yazıldı: yerleşim (`(s2)`), saklama simgesi ve iki adımlı sesli görüşme başlatma (`(s3)`); K1–K3 sürüm 1'deki gibi onaylı.** Sürüm 2 (`7aa63163`) YENİDEN. Sürüm 1 (2026-12-20, `00169ddc`) tasarım kapısında UYGUN; adım 1–2 onunla yazıldı ve değişmedi. Dal `claude/gds` (main b1c4bf76). Ekler
`docs/planlar/GDS-ekler.md`. **Ön koşul: GSA main'e birleşmiş olmalı** (seçici GSA'nın yazma alanına girer); "Bugün"
ve etki haritası GSA'lı HEAD'de yeniden ölçülür. RE'nin genel sohbet kararını (K1: "genel sohbet Kapalı", seviyeyi
kurum yöneticisi seçer) değiştirir: kişi seçer, kurumun seçimi kişinin ön değeri olur.

## Sayfa 1 — TL için

- **TL isteği (2026-12-20, aynen):** "Genel sohbete kişisel olarak reasoning level seçme de ekleyelim ya"
- **Amaç:** genel sohbette her kişi, modelin cevaptan önce ne kadar düşüneceğini kendisi seçer; seçimi kendisine kalır.
- **Kabul 1 — seçici:** **(s2)** Genel sohbette yazma kutusunun hemen altındaki satırda, "Kiminle"nin yanında "Düşünme" seçimi. "Kiminle" (GSA Kabul 1) ve proje sayfasındaki "Proje: …" etiketi de kutunun içinden bu satıra iner; kutuda yalnızca ekle, mikrofon, sesli görüşme ve gönder kalır. "Verilerin nasıl saklanır" aynı satırın sağında yalnızca "i" simgesidir (yazısı görünmez; erişilebilir adı, açtığı içerik ve çıkma koşulu aynı; **(s3)** SBN security şart 1, yalnız Sohbet ekranı ve proje sayfası için Kabul 1b ile değişir). Dar ekranda "Düşünme" yazısı gizlenir, erişilebilir adı tamdır. Dene paneli ve koleksiyon sohbeti değişmez. Maket: https://claude.ai/artifact/Vwj2uXxZxacqejqrvSZ1GB (proje etiketi makette yok, metinle onaylandı). Seçenekler modelden (bugün Kapalı, Düşük, Yüksek, Çok yüksek) ve en başta "Kurumun seçimi (…)". Model düşünmeyi desteklemiyorsa (yerel 14B) seçici görünmez. Asistan seçiliyken seçici görünmez; asistanın seviyesini tasarımcısı belirler (RE).
- **Kabul 1b — sesli görüşme iki adımda başlar (s3):** Sohbet ekranında (genel ve asistan hedefi, proje sayfası) "Sesli görüşme başlat" yalnızca sesli görünümü açar; saklama notu tam metniyle görünür, mikrofon ve bağlantı kapalıdır. "Görüşmeyi başlat"a basınca başlar. Görünüm yeni değil: bugün mikrofon hatasından sonra çıkan boşta ekranı. **(s4)** Başlangıç ekranı ortalanır: simge, başlık ("Genel asistanla sesli görüşme"; asistan hedefinde "<asistan adı> ile sesli görüşme"), iki düğme ve tam not alt alta. Görüşme başlayınca ekran bugünkü gibidir. Maket: https://claude.ai/artifact/CnHTrA934q8F31NaLXTK2R. Dene'nin mikrofon düğmesi değişmez. Ayarlar'daki soru konuları açıklaması bilginin yerini söyler: "Çalışanlar bu bilgiyi sohbet ekranındaki 'i' simgesinden okuyabilir; asıl bilgilendirme aydınlatma metninizde yer almalı."
- **Kabul 2 — kişiye kalır:** Seçim kişi başına saklanır, bütün cihazlarda ve yeni sohbetlerde geçerlidir (K2). Başkası göremez, değiştiremez. Üye silinince silinir; "Belleğim › tümünü sil" seçimi silmez.
- **Kabul 3 — uygulanma:** Kişi seçtiyse genel sohbet onunla çalışır (plan ve alt görev dahil, RE kuralı); seçmediyse kurumun Ayarlar › Genel asistan değeri, o da boşsa modelin varsayılanı (Kapalı). Model değişip seçim yeni modelde yoksa kurumun değeri uygulanır. Genel sohbetteki sesli görüşme, API anahtarıyla gelen çağrı, görev ve ölçüm koşusu kişi seçimini okumaz.
- **Kabul 4 — değişmeyenler:** Düşünme metni gösterilmez, saklanmaz, loglanmaz (RE K3). Düşünme jetonu kişinin aylık kullanımına sayılır. Desteklenmeyen seviye kaydında 422.
- **Riskli alanlar:** **(s3)** aydınlatma (security veto: GSA şart 10, SBN şart 1, ADR-033 madde 2; security görüşü kayıt §8) · güvenlik ve yetki (kişinin kendi tercihi; yeni uç `conversations.chat.use` izniyle) · veri (saklanan ad: kişisel ayar kaydına yeni alan, göç yok) · kalite veto alanı (genel sohbet ölçülmemiş seviyelerde çalışabilir, K3; ai-quality) · üretilen şema (portal). Dış API ve kiracı: yok (mevcut RLS deseni).
- **Kapsam dışı:** asistan hedefinde kişi seçimi · seste seviye · kurum tavanı (K1) · `/v1`'de istek başına seviye · düşünme metnini gösterme · düşünme jetonu üst sınırı · E2E.
- **K1 — Kurum yöneticisi kişinin seçimini sınırlasın mı?** Öneri: hayır; Ayarlar'daki kurum değeri kişinin ön değeri olur, kişi modelin bütün seviyelerinden seçer. RE K2 ("kurum üst sınırı yok") ile aynı; maliyeti kurumun kişi başına aylık token sınırı (`user_monthly_tokens`) zaten sınırlar. Alternatif: Ayarlar'a "Kişiler seçebilsin" anahtarı ya da "en yüksek seviye" (tavan); göç, ek ekran, RE K2'den sapma.
- **K2 — Seçim nerede saklansın?** Öneri: sunucuda, kişi başına kalıcı (her cihazda aynı), kişinin bugünkü ayar kaydında (bellek tercihinin kaydı); yeni tablo ve göç yok. Alternatif: tarayıcıda (cihaz başına), her iletiyle gönderilir (sohbet sözleşmesine yeni alan); ya da konuşma başına (her yeni sohbette baştan).
- **K3 — Sunucuya ne zaman?** Öneri: kod GSA'dan sonra yazılır, sunucuya RE adım 9 ölçümünden sonra gider; adım 9'da genel sohbet profilleri Düşük / Yüksek / Çok yüksek de bağlayıcı okunur (bugün "bilgi amaçlı"), geçmeyen seviye için TL'ye seçenek gelir (K1'in tavanı ya da listeden çıkarma). Alternatif: ölçümü beklemeden dağıtım; genel profiller bilgi amaçlı kalır. **(s5) TL kararı 2026-12-24:** önce dağıtım, sonra ölçüm. Main'e birleşir ve sunucuya çıkar; dar ölçüm (yalnız genel sohbet, dört seviye, `r=3`) dağıtımdan hemen sonra, aynı gece sunucuda başlar. Genel profiller bağlayıcı kalır (kayıt §15 GDS karar kuralı); geçmeyen ya da ölçülemeyen seviye için TL'ye seçenek gelir. O ana kadar risk yalnızca seviye seçen kişidedir; seçmeyen kurumun değeriyle, o da boşsa Kapalı ile sürer.
- **Adım → sahip:** 0 yönetici + TL (maket) · 1 agent (kişi tercihi: kayıt, uç, 422) · 2 agent (genel sohbet çözümünde uygulanma) · 3 frontend (seçici, ayar metni) · 4 ai-quality (ölçüm boyutu kişi yolunda) · 5 yönetici (ADR eki, TL onaylı) · 6 TL (sunucu, K3).
- **Risk:** düşük–orta. Yüksek seviyeyi çok kişi seçerse GPU yükü ve gecikme artar; uzun düşünme 8.000 jetonluk cevap sınırını doldurabilir (RE riski, ölçüm `length` oranını verir).

## Teknik ek

### Bugün (ölçüldü, HEAD b1c4bf76; GSA birleşince yeniden ölçülür)

- **RE mekanizması:** değer kümesi ve temizleme `inference/contract/reasoning.py::{ReasoningEffort, ReasoningSpec,
  clean_reasoning}`; kayıtta 422 ve saklı okuma `studio/contract/reasoning.py::{checked_reasoning, stored_reasoning}`;
  rol `studio/contract::GENERAL_ROLE` (`strong`); Qwen4 tablosu `infra/models.toml:112-115` (`levels` none/low/high/
  xhigh, `default` none, `suggested` high). Rol → yetenek: `apps/shared/wiring/catalog.py::assistant_reasoning`
  (portal), `apps/agent_service/wiring/infra.py::model_reasoning` (agent-service).
- **Genel sohbet seviyesi bugün:** `GeneralAssistantSettings.reasoning_effort` (`studio/contract/records.py:285`,
  `tenant_general_assistant`, göç 0125); `harness/services/assistant_resolver.py::_general` (`:86-107`) yalnızca
  portal kanalı + kurum belirteçli portal anahtarında `portal_general_assistant` kurar, seviye
  `harness/domain/assistant.py:276` kurum ayarından; öteki kanallarda `general_assistant` seviye taşımaz. Çağrıda
  temizleme `harness/services/run_graph.py::RunGraph.reasoning` (`:164-169`); planlayıcı aynı değeri alır (`:194`).
- **Kişisel tercih altyapısı:** harness `store` tablosu, ad alanı `long_memory.py::settings_namespace`
  (`("user_settings", tenant, özet(kişi))`), anahtar `SETTINGS_KEY = "settings"`; bugün `{off, general_chat}`
  (`harness/ports/memory.py::MemoryPreferences`, `adapters/pg_memory.py:58-72` jsonb `||` ile alan alan yazar).
  Portal `GET/PUT /memory/settings` (`api/harness/memory.py:30-39`, `Perm.MEMORY_PERSONAL`). Koşuda aynı kayıt
  `long_memory.py:252` okunur. Üye silinince kayıt silinir (`harness/workflows/events.py:58,102`; docs/02:774);
  "tümünü sil" yalnız not kökünü siler (`memory.py::forget_mine`). Kurumun ikinci tercih deposu yok; ön yüzde
  tema / dil yalnızca tarayıcıda (`lib/storage.ts`).
- **Ön yüz:** `lib/models/reasoning.ts` (`REASONING` etiketleri, `reasoningSpecFor`, `GENERAL_ASSISTANT_ROLE`),
  `components/shared/reasoning-options.tsx` (boş seçenek sabit "Model varsayılanı ({{level}})"; tüketiciler sihirbaz,
  ses kartı, `features/tenant/components/general-reasoning-field`). `GET /models` `Perm.CATALOG_VIEW`, `GET
  /tenants/me/general-assistant` `Perm.CHAT_USE`; ikisi de üye düzeyinde (`hisar_core/permissions.py:125,145`).
- **Erişim haritası:** her kurum ucu `apps/portal_api/api/platform/access_map.py`'de; `tests/test_access_map.py`
  iki yönlü (eksik uç da fazla satır da kırmızı) → uç ve satırı aynı commit'te.
- **Ölçüm:** `evals/engine_bench.py` genel sohbet portal profili `stores` ile kişinin ayar kaydını kullanır, seviye
  `thinking` boyutuyla (RE adım 7); RE kayıt §137: genel profiller low/high'da bilgi amaçlı.
- **GSA (dal `claude/sa` 61e11045, plan sürüm 2):** "Kiminle" seçimi yazma alanının alt çubuğuna taşınıyor (Kabul 1);
  genel sohbette sesli görüşme (Kabul 5). Maket TL onaylı.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Seviye kümesi, 422, temizleme | RE'nin `clean_reasoning` / `checked_reasoning` / `stored_reasoning` · yeni kural | RE'ninki (§6 madde 0); ikinci kopya yok. |
| Kişi başına saklama | (a) harness `user_settings` kaydı (bellek tercihi emsali) · (b) yeni tablo + göç · (c) `lib/storage.ts` + ileti başına alan · (d) konuşma `metadata` | (a), K2. Kayıt, RLS, KVKK silmesi ve koşuda okuma hazır. (b) aynı işi göçle tekrar eder. (c) cihaz başına, sohbet sözleşmesine alan ister. (d) kişisel değil. |
| Koşuda uygulama | çözücüde kurum değerinin yerine · istekte `metadata.hisar_*` | Çözücü (`_general`): yalnız portal kanalı ve portal anahtarı zaten orada ayrılıyor; dış çağıran etkileyemez. |
| Seçici | `ReasoningOptions` + `NativeSelect` · yeni bileşen | Mevcut; boş seçeneğin etiketi tüketiciye göre verilir (ötekilerde metin aynı kalır). |
| Kayıt / sorgu | TanStack Query + `api` · yerel durum | Mevcut desen (`features/memory` ayarı gibi). |

Yeni bağımlılık yok (§8).

### Modül ve sözleşme taslağı (alan düzeyi)

- **harness (port / adaptör / servis):** kişinin sohbet tercihi aynı kayıtta ayrı alan `reasoning_effort:
  ReasoningEffort | None`. `MemoryPreferences` tipi ve `/memory/settings` değişmez (ayrı okuma / yazma). Yazmada
  `checked_reasoning(value, rol → yetenek, GENERAL_ROLE, "reasoning_effort")`; denetim kaydı içeriksiz (yalnız seviye
  adı, `memory.user_setting` emsali).
- **Portal (yeni):** `GET` / `PUT /chat-preferences` → `{reasoning_effort: ReasoningEffort | None}` (girişte
  varsayılan değersiz `T | None = None`; `null` = kurumun seçimi). İzin `Perm.CHAT_USE`. Hata: 422 `validation_error`
  (`field: reasoning_effort`, `issue: unsupported`). docs/03'te satır. Daraltılmaz, çünkü boş değer "kurumun seçimi"dir.
- **Çözüm kuralı (`_general`, yalnız portal kanalı + portal anahtarı + kişi):** kişi değeri `clean_reasoning` ile
  `GENERAL_ROLE`'ün bugünkü listesinde ise kurum değerinin yerine; değilse kurum değeri. Düşen kişi değeri yalnızca
  adıyla loglanır (`agent.reasoning_dropped` emsali).
- **Dokunulmayan:** studio sözleşmesi ve `tenant_general_assistant`, inference, conversations, `/v1`, voice-agent,
  `infra/models.toml`.

### Etki haritası (§10, ADR-102 madde 4)

Ad taşınmaz, silinmez. Davranış değişikliği: genel sohbetin portal tanımındaki seviye (kişi > kurum).

| Tüketici | Adım (sahip) |
|---|---|
| `assistant_resolver.py::_general` çağıranları, `tests/modules/harness/{test_general_portal,test_reasoning_call}.py` | 2 (agent) |
| `tests/contracts/harness/fakes/memory.py` (sahte depo), `tests/db/test_task_store.py` (kayıt testi) | 1 (agent) |
| `access_map.py` (yeni uç satırı; sahip platform-engineer) | 1 — `TL istisnası` satırı, platform danışılır |
| `frontend/src/lib/{openapi.json,api-types.gen.ts}` | 1 (bağlı dosya) |
| `reasoning-options.tsx` ve üç tüketicisi; sohbet yazma alanı (GSA'lı hâli), `features/tenant` ayar yardımı | 3 (frontend) |
| `evals/engine_bench.py` portal profili (kişi kaydı) | 4 (ai-quality) |
| docs/03 (uç), docs/07 (çözüm kuralı), docs/10 (seçici), docs/02 (`store` satırına alan) | kodla aynı commit'te, değişen kodun sahibi |

### Yerleşim (s2)

- Asıl değişiklik `components/shared/chat/chat-conversation.tsx`: çerçeve, odak halkası ve sınır aşımı rengi `<form>`'dan içteki kutuya iner; form yapışkan kalır ve zemini olur (yazışma alt satırın arkasından görünmez). Alt satır form içinde kalır. Değişiklik `framed` koşuluna bağlı; çerçevesiz kullananlar (Dene, koleksiyon) etkilenmez.
- Tüketiciler (hepsi adım 3, frontend): `chat-composer.tsx` (`tools` yuvası çıkar, yerine boşluk), `storage-notice.tsx`, `target-chat.tsx`, `target-combobox.tsx` (düğme çerçevesiz), `chat-home.tsx`, `project-view.tsx`, `project-parts.tsx`; `ChatSettings.general.reasoning_effort` (`types.ts`, `use-chat-setup.ts`); testler `chat-layout`, `project-page`, `storage-notice`, `chat-page`, `project-chat`, `playground-notice`, `chat-panel`; docs/10 (Düzen, proje sayfası, saklama notu, seçici). `frontend/e2e/chat.spec.ts`'in eskiyen yorumu: test-engineer.
- Saklama notu yoksa düğme çizilmez, satır kalır. Kurum ayarı okunamadıysa seçici çizilmez (yanlış kurum seviyesi yazılmaz). Tercih okunamazsa hata ve "Tekrar dene".

### Saklama simgesi ve iki adımlı başlatma (s3)

- `components/shared/voice-call/use-chat-voice.tsx`: `voice.call` hedefinde düğme görünümü açar, `call.start()` çağırmaz. `voice-stage.tsx`'e dokunuş yalnız erişilebilirlik (başlat düğmesi nota `aria-describedby`, odak sesli görünüme) ve **(s4)** yalnız `idle` aşamasının ortalanmış düzeni (`voice-stage.tsx`, `voice-call-view.tsx`; başlık metni tr + en, docs/10, test). Notun metni ve öteki aşamalar değişmez; security şart 1–3 aynen geçerlidir. Hata iletisi varsa aynı ortalanmış ekranda görünür. `chat-surface.tsx`'teki not metinleri, `use-voice-call.ts` ve `transport.ts` değişmez.
- `features/tenant/components/question-insights-toggle.tsx` ve `locales/en/tenant.json`: açıklama cümlesi. Testler: `use-chat-voice.test.tsx` (`call: true` eklenir, Dene durumu kalır), `chat-page.test.tsx` şart 10 testi (c adımı sıkılaşır, a / b / d aynen). docs/10 saklama notu ve sesli görüşme cümleleri.
- Bağlayıcı ölçütler: kayıt §8 İş 2 şart 1–9; denetmenin sürüm 3 için yazdığı ek teslim notları 7–11 (kayıt §6).
- `chat-conversation.tsx` 397 satır: kutu altı satır ayrı bileşen olur, 400 sınırı ve taban değişmez.

### Adımlar

Sıra: 0 → 1 → 2 → 3 → 4 → 5 → teslim kapısı → push (TL) → 6. GSA main'de olmadan 1'e başlanmaz.

| # | Sahip | Ne | Dosya / dizin | Test (§9) |
|---|---|---|---|---|
| 0 | yönetici, TL | Maket: GSA maketine yeni pano (Design artifact): alt çubukta seçici, açık liste, "Kurumun seçimi", seçicisiz model, asistan hedefi, mobil. TL onayı kayda. | — | elle |
| 1 | agent | Kişi tercihi: port, adaptör, servis (422, denetim), `GET/PUT /chat-preferences`, `access_map` satırı, docs/03, docs/02 | `backend/modules/harness`, `backend/apps/portal_api/{api,wiring}/harness*`, `access_map.py` (istisna) | birim; DB (kayıt, bellek alanları korunur, başka kişi okunamaz); API (422, izin); `test_access_map.py`; ön yüz `tsc -b`, S18 |
| 2 | agent | `_general`'da kişi değeri, düşünce kurum değeri; kablolama; docs/07 | `backend/modules/harness/services`, `backend/apps/agent_service/wiring` | birim: kişi > kurum > boş; listede olmayan → kurum; ses, API, görev, değerlendirme kanalı okumaz; planlayıcı gövdesi |
| 3 | frontend | **(s2)** Seçici ve kutu altı satır (Yerleşim), **(s3)** saklama simgesi ve iki adımlı başlatma (security şart 1–9), kayıt ve hata, Ayarlar yardım metni, docs/10 | `frontend/src/{features/conversations,components/shared,lib/models,features/tenant}` | vitest (var / yok, asistanda yok, PUT, 422, kurum etiketi), RE tüketicilerinin testleri, kural testleri, ekran görüntüsü |
| 4 | ai-quality | Genel profilde seviyenin kişi kaydından da verilebilmesi (çözücüden geçen yol). Set, eşik, taban değişmez. | `evals/` | `--dry-run`, `test_eval_patterns.py`, `test_evals_import.py` |
| 5 | yönetici (TL onaylı) | ADR-026 eki GDS (`GDS-ekler.md` §1) | `docs/adr/README.md` | — |
| 6 | TL | Sunucu: **(s5)** dağıtım, ardından aynı gece dar ölçüm (K3) | sunucu | rapor |

- Göç yok. Yeni kısıt anahtarı yok. ADR-098 ek 2: adım 1 commit'inde ön yüz `npx tsc -b --noEmit` ve
  `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.

### Doğrulama

- Kabul 1: vitest + ekran görüntüsü. Kabul 2: DB ve API testleri (cihazdan bağımsız sunucu kaydı, kişi ayrımı, üye
  silmede kayıt gider). Kabul 3: çözücü birim testleri (kanal ve öncelik). Kabul 4: RE'nin düşünme metni testleri
  teslimde koşar. Kalite: sunucuda, TL, **(s5)** dağıtımdan sonra dar ölçümle (K3); yerelde ölçüm yok.

### İzleme

| İstek | Madde |
|---|---|
| "Genel sohbete" | Kabul 1 (yalnız genel hedef), adım 2–3 |
| "kişisel olarak" | Kabul 2, K2, adım 1 |
| "reasoning level seçme" | Kabul 1, 3; RE mekanizması (hazır çözüm), K1, K3 |

### Sürüm notu

- **Sürüm 2 (2026-12-24):** TL "Acaba asistan seçme ve düşünme kutuları chat kutusunun hemen altında mı olsa, yani kutunun içi yerine altta olması daha clean bir tasarım olmaz mı ?"; güncel maket ve iki ayrıntı (yalnız "i" simgesi, proje etiketi) için "Evet güncel maketler uygun beğendim". Arka uç, sözleşme, ölçüm ve K1–K3 değişmedi.
- **Sürüm 3 (2026-12-24):** denetmen sürüm 2'ye YENİDEN dedi (simge, SBN security şart 1 ile çelişiyordu; kayıt §6). TL "Yalnızca 'i' simgesi olsun" (§7); security'nin risk kabulü gerektirmeyen yolu iki adımlı başlatma (§8); TL "Uygun, önce not sonra başlat (Önerilen)" (§9). Arka uç, sözleşme, ölçüm ve K1–K3 değişmedi.
- **Sürüm 4 (2026-12-24):** gerçek ekran görüntüsünde başlangıç ekranı boş kaldı (denetmen notu 14 bunun için istemişti). TL maketi onayladı: "Uygun, maketteki gibi olsun (Önerilen)" (kayıt §11). Başka değişiklik yok.
- **Sürüm 5 (2026-12-24):** TL "tamam uyumadan arka planda koşalım, önce arayüzü güncelleyelim, sonra tam koşuyu başlatalım sürsün". Yalnız K3'ün sırası değişti; kabul 1–4, kod, sözleşme, set, eşik ve karar kuralı aynı.
