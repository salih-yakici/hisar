# DZ5 — Düzenli denetim düzeltmeleri, 5. dalga: ön yüz kod düzeni (token, paylaşılan bileşen, tip, tekrar)

**Durum: sürüm 8 — denetmen şartları işlendi (sürüm 1 @ 7e1bc911, sürüm 2 @ d71a1af0, ikisi ŞARTLI UYGUN;
`docs/denetim/2026-11-22-dz5-tasarim.md`, `docs/denetim/2026-11-22-dz5-v2-tasarim.md`; sürüm 3 @ acad9a07 ve sürüm 4 @
e590580a ŞARTLI UYGUN: `-dz5-v3-tasarim.md`, `-dz5-v4-tasarim.md`; sürüm 5 @ 8f308a37 UYGUN, ardından DZ4 sürüm 5
kaydına göre Traefik gerekçesi düzeltildi ve boşaltmanın pencereyi açtığı yazıldı; sürüm 6 @ d0907573 ŞARTLI UYGUN:
`-dz5-v6-tasarim.md`; sürüm 7 @ dea2f45b, DZ4 sürüm 6 kaydına göre tek imaj kaydı). TL onayı: 2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ." TL kararları
(2026-11-22): Türkçe depolama anahtarları ve URL değerleri için geçiş kodu yazılmaz, bir kez sıfırlanır (tema / dil
tercihi bir kez varsayılana döner, eski URL varsayılan sekmeye düşer; §15 kaydı gerekmez, docs/10'a not);
`@tanstack/react-table` eklenir. TL kararları (2026-11-22, ikinci tur): K1 `cn` için Vite
`resolve.alias` + tsconfig `paths` (A) · K2 sağlık eşikleri ürün sabiti (docs/10; bütçe uyarısı 0.8, kapasite 0.7 /
0.9) · K3 §4.1 `lib/` listesi örnek sayılır, ADR yok · K4 dış API'ye değen Türkçe değerler (12b) ayrı plan DZ6'da,
bu dalgada ertelendiği kayıtlı · K5 yalnızca `embed.spec.ts` ve `four-eyes.spec.ts` koşulur · K6 form cırcır kuralı
DZ2'ye eklendi. TL kararı (2026-11-22, üçüncü tur): `cn` için yol (b), her yer `from "cn"`, K1-A takma adı tek
giriş; **12a bakım penceresi**: sunucu güncellemesinde göçten önce uygulama servisleri durdurulur, sonra göç ve yeni
kod; geçiş kodu yok. Denetmen tasarım kapısı bekliyor.**

Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md` (2–15) ve `-duzenli-onyuz.md` (1–3, 5–16, 18, 19,
düşük notlar); bulgu → dalga eşlemesi DZ1 §E. TL (2026-11-22): "Tüm hepsini düzelt". Görsel değişen her adım
tarayıcıda ekran görüntüsüyle (1440×900, 390×844; açık / koyu) doğrulanır, portal-screen akışı.

**Sıra ve çakışma.** DZ1 → DZ2 → DZ3 → DZ4 → **DZ5**. DZ5 şunların üstüne kurulur, onları yeniden yapmaz:
- DZ2 C / C2: S1–S17 kuralları, taban listeleri, `cn` tek yol kuralı ("`cn` yalnızca `"cn"` paketinden"; tabanı
  bugün `@/lib/utils`'ten içe aktaran 4 dosya), form kuralı (yalnızca `<form` öğesini sayar), "elle sıralanan `<table>` yasak" kuralı,
  ANAYASA §8 "TanStack Table kurulu" satırı. DZ5 her adımda ilgili taban listesini boşaltır ya da küçültür; listeye
  satır eklemez (§1.1 madde 5).
- DZ3 adım 6: `lib/session-state.ts` anahtarlarına kullanıcı öneki, `lib/csv.ts`, onaylayıcı seçicinin hata durumu,
  `use-chat-run.ts` koşu deposunun bağlama taşınması. DZ5 bu dosyalara DZ3 sonrası hâliyle dokunur; onaylayıcı seçici
  DZ5 adım 3'te yoktur.
- DZ4 adım 2 (hata kataloğu ve ön yüz eşlemesi), adım 5 (`StrEnum` / `Literal` durum alanları). DZ5 adım 5 ve 11
  bunların sonucunu kullanır; `TaskTranscriptOut.status` DZ4 5'te `Literal` olduysa DZ5 yalnızca listeleri tipler.
  DZ4 adım 9'un `infra/host/drain-required` işaret dosyası + `affected.py` + `update.sh` "Kuyruk boşaltma" adımı ve
  adım 10'un `update.sh` değişken adları (İngilizce) DZ5 adım 12a-1'in temelidir; 12a-1 aynı mekanizmayı kullanır.
- DZ1 §E'deki "`cn` → DZ5 11" eşlemesi bu sürümde **adım 0**'a geçti (bulgu 1).

Yeni bağımlılık: yalnızca `@tanstack/react-table` **9.3.1** (TL 2026-11-22 "Ekle ve taşı"; ayrıntı adım 10).

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yeni yazı tokeninin `cn` birleştirmesi | `cn/config` `createCn({ extend })` (README "Custom themes"); `cn build` / `cn/vite` (`@theme` ölçeğini kendisi okur, `cn/engine` `createCn(tables)`); Tailwind `text-(length:--text-label)` sözdizimi (varsayılan `cn` font-size sayar, ölçtüm) | `createCn({ extend })`; tek giriş K1-A: Vite `resolve.alias` + tsconfig `paths` ile `"cn"` → `src/lib/utils.ts` (paketleyicinin modül eşleme mekanizması). `cn build` reddedildi: üretilmiş tablo modülü tsc / eslint / vitest'ten önce var olmalı ve kaynak taramasıyla alt küme kurar (dinamik sınıf için safelist, README "Gotchas"). Değişken sözdizimi K1 seçeneği C |
| Kurum kısıtından doğrulama | zod şema fabrikası + `zodResolver`; react-hook-form 7.89.0 her çizimde seçenekleri yeniden okur (`index.esm.mjs:3699`); i18next yerleşik `{{max}}` interpolasyonu (bugün `assistants/schemas.ts:13` kullanıyor) | Hepsi kurulu; ek kod yok |
| Onay diyaloğu | shadcn kaydı: `npx shadcn search @shadcn -q confirm` → "No items found" (2026-11-22); Radix `AlertDialog` (kurulu) | `components/shared/confirm-dialog.tsx`: Radix `AlertDialog` bileşimi, davranış Radix'te; kendi kodu yalnızca ortak iskelet |
| Satır içi hata | yığında karşılığı yok; `ErrorState` sayfa düzeyi | `components/shared/inline-error.tsx` (5 satır) |
| Biçim yardımcıları | mevcut `lib/format.ts` `numberFormat` / `dateFormat` (Intl, seçili dil); `Intl.DurationFormat` (Baseline 2025, Firefox 136+; Node 24'te `digital` + `hoursDisplay:"auto"` → `01:05`) | `lib/format.ts`'yi genişlet. `Intl.DurationFormat` reddedildi: docs/10'da tarayıcı desteği politikası yok ve çıktı bugünkü `1:05`'ten farklı |
| Tarih | mevcut `lib/series.ts` `daysBetween`; date-fns yığında yok | `lib/dates.ts` `toLocalIsoDate` + `daysBetween` taşınır |
| Dosya indirme | `file-saver` yığında yok; tarayıcı `URL.createObjectURL` + `<a download>` | `lib/download.ts` `downloadBlob(name, blob)` (tek kullanımlık iş için bağımlılık yok, §6 son paragraf) |
| Sorgu zamanlaması | TanStack Query `defaultOptions.queries.staleTime` (bugün `app/query-client.ts`'de 30_000) | Varsayılanla aynı 3 `staleTime: 30_000` silinir; kalanlar `lib/query-timing.ts` adlı sabitleri |
| Yerel depolama | usehooks-ts / `@uidotdev/usehooks` yığında yok; mevcut `lib/session-state.ts` kalıbı | `lib/storage.ts` (`readLocal` / `writeLocal` / `removeLocal`, try/catch) + `STORAGE_KEYS` |
| Sıralanabilir tablo | `@tanstack/react-table` (§8 "yürürlükte"); shadcn "Data Table" kılavuzu aynı kitaplığı `components/ui/table.tsx` ile kullanır | 9.3.1, adım 10 |
| `{{max}}` mesajları | i18next interpolasyonu | `k("En fazla {{max}} araç.")` + parametre |

## Adımlar (adım başı commit; her adımda **Test** ve **Belge** maddesi)

0. **`cn` tek yol ve token birleştirmesi (denetmen 1; ön yüz notu `cn`).** Adım 2'den önce.
   - (a) `lib/utils.ts` `createCn` (`cn/config`) ile kurulur; adım 2'deki her yeni `--text-*` tokeni `font-size` sınıf
     grubuna eklenir: `{ extend: { classGroups: { "font-size": [{ text: ["label", "card-title", "display", "2xs"] }] } } }`.
     (`text-2xs` varsayılan `cn`'de de font-size sayılıyor, ölçtüm; listede açıkça durur.)
   - (b) **Tek giriş: `"cn"` takma adı (TL kararı, yol b; K1-A).** Her yer `import { cn } from "cn"` olarak kalır;
     `"cn"` yapılandırılmış `src/lib/utils.ts`'e çözülür:
     - `vite.config.ts` `resolve.alias` dizi biçimine geçer: `[{ find: /^cn$/, replacement: <src/lib/utils.ts> },
       { find: "@", … }]`. Nesne biçimi kullanılmaz: dize anahtarı `"cn/…"` önekini de eşler ve `cn/config`'i
       bozardı. Düzenli ifade yalnızca tam `"cn"`'i eşler. Vitest aynı `resolve`'u kullanır.
     - `tsconfig.app.json` ve `tsconfig.json` `paths`'e `"cn": ["./src/lib/utils.ts"]` (joker yok, yalnızca tam ad).
     - `lib/utils.ts` yalnızca `cn/config`'i içe aktarır. Döngü yok: `cn/dist/config.js` ve `index.js` yalnızca göreli
       dosyaları içe aktarıyor (denetmen ölçtü); `node_modules`'ta `"cn"` içe aktaran başka bağımlılık yok.
     - Bugün `@/lib/utils`'ten içe aktaran 4 dosya `"cn"`e döner: `voice-design-panel.tsx`, `detect-panel.tsx`,
       `voice-orb.tsx`, `answer-summary.tsx`. DZ2 C "`cn` yalnızca `"cn"` paketinden" tabanı boşalır.
     - `components/ui`'deki 18 dosya shadcn çıktısı olarak kalır ve takma adla yapılandırılmış `cn`'i kullanır.
       Ölçüm: `aliases.utils = "@/lib/utils"` iken `npx shadcn add button --diff` içe aktarma satırını değiştirmiyor,
       yani kayıt `from "cn"` yazıyor (kayıt çıktısı: `ui.shadcn.com/r/styles/radix-nova/button.json`). İleride
       `shadcn add` ile gelen bileşen de kendiliğinden doğru birleştirir.
     - Yama değildir, çünkü paketin kendi uzantı noktası (`createCn`) ve paketleyicinin modül eşleme mekanizması
       kullanılır; kod yazılmaz, shadcn çıktısı değişmez. Dolaylılık `lib/utils.ts` başında ve docs/10'da yazılı.
     - Bu olmadan risk: çağıranın `className="text-label"` değeri ui bileşenindeki düz `cn` ile birleşince boyut sınıfı
       düşer ya da çakışma çözülmez (tek satırlık taramada 9 yer).
   - (c) Birim testi `lib/utils.test.ts` (`import { cn } from "cn"`, yani takma ad üzerinden):
     `cn("text-label","text-muted-foreground")` → ikisi kalır; `cn("text-sm","text-label")` → `text-label`. Bir
     `components/ui` bileşeni (`Button size="sm" className="text-label"`) çizildiğinde `text-[13px]` düşer. Ayrıca `index.css @theme`'deki her `--text-*` adı yapılandırmada var
     (dosya okunur; yeni token eklenip gruba yazılmazsa kırmızı).
   - (d) Satır yüksekliği eşi (`--text-label--line-height`) eklenmez. Çıktı `text-[13px]` ile birebir aynı kalır
     (tailwindcss 4.3.3 `compile` ile denetmen ölçtü). Eklenmesi gerekirse görsel fark TL'ye gösterilir.
   - `components/ui/button.tsx:26` (`sm` boyutu `text-[13px]`) olduğu gibi kalır: S1 `components/ui`'yi kapsam dışı
     bırakır, dosya elle düzenlenmez. Keyfi değer `cn`'de font-size sayıldığı için çağıranın `text-label`'ı ile
     çakışma K1 çözümüyle doğru birleşir.
   - **Test:** yukarıdaki birim testi; `tsc -b`, `vite build`, vitest. **Belge:** docs/10 › Yığın: "`cn` yalnızca
     `"cn"`'den; `"cn"` Vite / tsconfig takma adıyla `src/lib/utils.ts`'e (`createCn`, font-size grubu index.css
     tokenleriyle aynı) çözülür, shadcn bileşenleri dahil".

1. **Kısıtlar yapılandırmadan (kod standardı 2; denetmen 4).**
   - **Backend (platform portal şeması):** `TenantLimitsOut` (`apps/portal_api/api/platform/schemas.py:50`) şu alanları
     adıyla alır: `tools_per_assistant`, `delegates_per_assistant`, `skills_per_assistant`, `mcp_per_assistant`,
     `skill_body_max_chars`, `skill_files_max`. Hepsi `limits.toml`'da var; yeni kısıt anahtarı yok, `make up-app`
     gerekmez.
   - `FORMAT_BODY_MAX = 1500` (`modules/studio/contract/skills.py:24`) §7.10 ölçütüne göre **ürün sabiti** kalır:
     biçim skill'i her turda talimata girer, kurumdan kuruma değişmez. Eşleme: ön yüz sabiti kopyalamaz. `TenantLimitsOut`
     türetilmiş adlı alan `skill_format_body_max_chars` alır; sunucunun uyguladığı etkin değer
     `min(skill_body_max_chars, FORMAT_BODY_MAX)` (`skills.py:107` ile aynı kural, studio sözleşmesinden tek
     fonksiyon). Şema belgesi "anahtar = kısıt adı; tek türetilmiş alan" olarak güncellenir.
   - `npm run gen:api`; `tests/portal_api/api/test_auth_api.py` `test_tenants_me_limits_named_in_openapi` adlı küme
     genişler, değer testi yeni alanları da ölçer; `test_openapi_contract` yeşil.
   - **Ön yüz:** `lib/tenant-limits` → `useTenantLimits()`: tipli `TenantLimits` döner. Değer yüklenene kadar
     `lib/tenant-limits/defaults.ts`'teki `*_DEFAULT` kullanılır (tek dosya, "önerilen varsayılan" yorumu);
     `groupLimitsOf` buna katılır.
   - Şemalar fabrikayla kurulur: `assistantSchemaFor(limits)`, `wizardSchemaFor(limits)`, `skillSchemaFor(limits)`.
     `zodResolver(useMemo(() => …, [limits]))`. Mesajlar `{{max}}` ile: "En fazla {{max}} araç." vb.
   - Sihirbazdaki seçim sınırı sunucuyla aynı olur (bugün `.max(100)`, gerçekte 20 / 25). Ürün sabitleri (ad 80,
     açıklama 500, koleksiyon 20) `assistants/schemas.ts` başında adlı alan parçaları olur (`const nameField = …`;
     kod standardı 8 "şema içi tekrar").
   - **Test:** `wizardSchemaFor({ …, tools_per_assistant: 2 })` üç aracı "En fazla 2 araç." ile reddeder;
     `skillSchemaFor` biçim skill'inde `skill_format_body_max_chars` sınırını uygular; `useTenantLimits` yüklenmeden
     varsayılanı, yüklenince kurum değerini döner (renderHook + sahte `/tenants/me`); backend API testi yukarıda.
   - **Belge:** docs/03 `GET /tenants/me` satırı (adlı alanlar ve türetilmiş alan); docs/10 › Asistanlar sihirbaz
     sınırlarının kaynağı. S11 tabanı bu dosyalar için boşalır.

2. **Tasarım tokenleri (kod standardı 3, 15; denetmen 7 yazı / diyalog kalemleri).**
   - `index.css @theme`:
     - `--text-label: 13px`: `text-[13px]` 329 yer (139 dosya; `features/landing` 5, `components/ui` 1 hariç).
     - `--text-card-title: 15px`: `text-[15px]` 17 yer (DNA kart başlığı 15–16px).
     - `--text-display: 28px`: `text-[28px]` 5 yer (`page-header.tsx:19`, `kpi-tile.tsx:51` …; DNA sayfa başlığı
       24–28, büyük sayı 28–32).
     - `--text-2xs: 11px`: `text-[11px]` 11 yer (üst etiket, grafik etiketi; DNA 11–12px).
     - `text-[12px]` 3 yer → mevcut `text-xs`. Not: `text-xs` satır yüksekliği eşini de taşır, yani küçük görsel
       fark olur; ekran görüntüsü alınır.
     - `text-[10px]` 2 yer (`health-heatmap.tsx:56`, `notification-bell.tsx:57`) → `text-2xs`. DNA alt sınırı;
       görsel değişir, ekran görüntüsü TL'ye.
   - Diyalog yüksekliği: üç değer (`max-h-[90svh]` 7, `[90vh]` 3, `[85svh]` 2; 10 dosya) tek değere iner:
     `index.css`'te `--dialog-max-height: 90svh`, kullanım `max-h-(--dialog-max-height)`. `svh` seçildi: mobilde
     adres çubuğu payı. 85svh'li iki yer ekran görüntüsüyle karşılaştırılır.
   - Karşılama hex'leri (TSX'te bugün 57) `landing.css` değişkenlerine geçer (`text-[#8d91a3]` → `text-subtle` …).
     Eksik değer yeni değişken olur ve TL'ye gösterilir.
   - Avatar tonları (`assistant-avatar.tsx` `TONES`): `--avatar-navy-from` … tokenleri. Gölge
     (`app-shell.tsx:72` `drop-shadow-[…]`) `--shadow-*`'tan, `tools-panel.tsx:40` `text-neutral-500` →
     `text-muted-foreground`.
   - Yeni tokenler TL'ye ekran görüntüsüyle gösterilir.
   - **Test:** adım 0 testi yeni token adlarıyla; görsel doğrulama. S1–S3 tabanı boşalır.
   - **Belge:** design-dna › Tipografi tablosuna token adları (`text-2xs`, `text-label`, `text-card-title`,
     `text-display`); › Renk: avatar paleti tokenleri; › Yüzey: diyalog yüksekliği.

3. **Paylaşılan bileşenler (kod standardı 4; ön yüz 12'nin DZ5 kısmı).**
   - `components/shared/inline-error.tsx` (`<InlineError error={m.error} />`): `role="alert"` taşıyan satırlar
     (bugün `components/shared` dışında 111) buna geçer.
   - `components/shared/confirm-dialog.tsx` (title, description, confirmLabel, pendingLabel, `mutation`, `trigger`):
     istek sürerken kapanmaz, kapanınca sıfırlanır. `AlertDialog` doğrudan kullanan 25 dosyadan onay iskeletli
     olanlar buna geçer; `unsaved-guard` S5 izin listesinde kalır.
   - `PageHeader` / `AuthHeading`: 18 elle `<h1>`. Giriş sayfaları DNA'daki 600 ağırlığa çıkar;
     `assistant-wizard.tsx:227` ve `skill-editor.tsx:100` PageHeader'a geçer.
   - Hata ≠ boş: `wizard/connections.tsx:47-50`, `wizard/step-capabilities.tsx:102`, `routes/_app/index.tsx`
     (7 sorgu) `isError` dalı alır. `approver-picker` DZ3 adım 6'da.
   - **Test:** `ConfirmDialog`: istek sürerken Esc ve dış tıklama kapatmaz, başarıda kapanır, yeniden açılınca hata
     temiz; `InlineError`: hata yokken hiçbir şey çizmez, `ApiError` kodunu çeviriyle gösterir; sihirbaz bağlantı
     listesi: sorgu hatasında "bağlantın yok" metni değil hata görünür.
   - S4 / S5 tabanı boşalır. **Belge:** docs/10 › Tasarım kuralları: "Satır içi hata `InlineError`, onay
     `ConfirmDialog`; hata durumu boş durum gibi görünmez".

4. **Biçim yardımcıları (kod standardı 5; ön yüz 11).**
   - `lib/format.ts`: `formatPercent(value | part, whole?, digits)`, `formatSeconds(ms)`, `formatClock(s)`. Basamak
     sayısı tek kural: yüzde 0 basamak, 10'un altında 1.
   - `lib/dates.ts`: `toLocalIsoDate`, `daysBetween` (`lib/series.ts`'ten taşınır).
   - `lib/download.ts`: `downloadBlob`. DZ3'ün `lib/csv.ts`'i bunu kullanır; ses blob'u çalma iki yer, kopya olarak
     gerekçeli kalır (üçlü kuralı).
   - Sabit `"tr-TR"` (11 yer) ve görünen ondalıkta `toFixed` (4 yer) kalkar. `analytics/components/format.ts` bileşen
     klasöründen çıkar. Limit biçimleyicisi adım 6'da (`lib/limits/labels.ts`).
   - **Test:** `format.test.ts` tr ve en'de `formatPercent(0.123)` / `(3, 4)`, `formatSeconds(1500)`, `formatClock(65)`;
     `dates.test.ts` yerel gece yarısı sınırında `toLocalIsoDate`.
   - S6 tabanı boşalır. **Belge:** docs/10 kural 7 "biçim `lib/format` / `lib/dates` yardımcılarıyla".

5. **Tipler (kod standardı 6; ön yüz 1, 7, 19; denetmen 4).**
   - **Backend (harness portal şeması):** `TaskTranscriptOut` (`apps/portal_api/api/harness/schemas.py:92`) tiplenir:
     - `status` görev koşusu durum tipiyle (DZ4 5 sonrası `Literal` / enum).
     - `steps: list[TaskStepOut]`; `TaskStepOut(ChatStepOut)` iki alan ekler ve iç içe `steps`'i kendi tipiyle taşır:
       - `running: bool = False`: süren alt görev (`task_transcript.py:52-56`).
       - `auto: bool = False`: görevin kendisi yaptığı, kurala uyan onaysız yazma (OT O3, kademe 3). Kaynak:
         `harness/services/run_result.py:44` `step_out()` `auto` anahtarı üretiyor, `ChatStepOut`'ta yok; alan
         eklenmezse Pydantic varsayılanı bunu sessizce düşürür.
     - Sohbet tarafı: `ChatStepOut`'ta `auto` düşmüyor, çünkü hiç yok. Sohbet adımı `conversations/contract/chat.py:34`
       `ChatStep`'ten gelir; bu tipte `auto` alanı yok ve `api/conversations/chat_io.py:68` `step_out` alanları tek
       tek eşler (ek alan taşımaz). `auto` yalnızca görev koşusunda doğar. Bu yüzden `ChatStepOut` değişmez;
       değerlendirme şemaları (`api/evaluation/schemas.py:77,124`) da aynı `ChatStepOut`'u kullanır.
     - `files: list[ChatFileOut]`, `sources: list[ChatSourceOut]` (`api/conversations/schemas.py`'dekiler).
   - `running` / `pending` eşlemesi: eşleme yapılmaz, çünkü anlamları farklı. `running` = alt görev sürüyor
     (`harness/services/task_transcript.py:52`), `pending` = yazma önerildi, onay bekliyor (ADR-040). Döküm adımı
     ikisini ayrı alan olarak taşır.
   - `gen:api`; API testi: süren koşuda iç içe ve `running` adımlı, biten koşuda `auto` adımlı döküm şemaya uyar;
     `step_out()`'un üretebildiği her anahtar `TaskStepOut`'ta var (düşen alan testi kırar).
   - **Ön yüz:**
     - `lib/chat/types.ts` → `components["schemas"][…]` takma adları (`ChatSourceOut`, `ChatStepOut`, `ChatFileOut`,
       `ChatPendingActionOut`, `TaskStepOut`).
     - `task-run-view.tsx`'teki 3 `as unknown as` ve `features/mcp/api.ts:111` `RuleApprover` elle tipi kalkar.
     - `StatusTone` `status-badge.tsx`'ten dışa açılır (17 yeniden bildirim kalkar).
     - Haritalar `Record<Type["status"], …>` + `satisfies` ile tiplenir.
     - Her özellikte tek `isLive(status)` `status.ts`'de; görevlerdeki üç tanım tek olur.
     - İzin denetimi `can()` / `hasPerm(perms, p: Perm)`.
     - `consent-page.tsx:48` `instanceof ApiError`.
   - **Test:** `task-run-view.test.tsx` dönüştürmesiz geçer; `isLive` tablosu (`queued`, `running`,
     `requires_action`); `hasPerm` tip testi (`// @ts-expect-error` yazım hatalı izin — yalnızca test dosyasında);
     backend API testi yukarıda.
   - S9 / S10 tabanı boşalır. **Belge:** docs/03 görev dökümü yanıtı (`steps[].running`, tipli listeler); docs/10'a
     S15 kuralı (JSON kaynaklı haritalar `Record<(typeof x)[number], …>`).

6. **Sabitler, depolama ve eşikler (kod standardı 7, 8, 9; ön yüz 9; denetmen 2, 3, 7).**
   - `lib/query-timing.ts`: `POLL` (`active` 2_000, `running` 5_000, `slow` 30_000), `STALE` (`short` 60_000,
     `catalog` 5 × 60_000, `immutable` Infinity), `DAY_MS`. İki farklı `ACTIVE_POLL_MS` (2000 / 3000) tek değere iner,
     16 `refetchInterval` ve 39 `staleTime` buradan alır. Tek kullanımlık arayüz gecikmeleri (`copy-button` 2000,
     `settings` 1600 …) yerinde adlı sabit olur.
   - `lib/builtin-assistants.ts` (iki liste + 10 slug literali); `features/analytics/range.ts` `DEFAULT_RANGE`
     (`"30d"` 8 yer).
   - `lib/voice.ts`: `DEFAULT_VOICE` (bugünkü değeriyle; değerin kendisi 12b / K4) ve `SPEECH_SAMPLE_RATE = 16_000`.
     `lib/voice-call/transport.ts` `MIC_RATE` ile `voice/wav.ts` `STT_SAMPLE_RATE` bunu kullanır.
   - `lib/limits/labels.ts`: etiket + birim + tek biçimleyici (0 → "sınırsız", bayt `formatBytes`);
     `tenant/limits.ts` ve `ops/components/limit-labels.ts` kopyaları kalkar.
   - `INSTRUCTIONS_MAX` ×2 (`tenant` içinde) → `features/tenant/schemas.ts` tek tanım. `NOTE_MAX` ×2 (asistan ve skill
     yayın notu) → `lib/publish.ts` `PUBLISH_NOTE_MAX`. `ACCESS_LABEL` ×3 → `lib/access-labels.ts`.
   - Sayı gömülü 71 doğrulama mesajı `{{max}}` ile parametreli (S11 tabanı).
   - **Depolama:** `lib/storage.ts` + `STORAGE_KEYS` (`hisar.<alan>.<ad>`, İngilizce; local ve session anahtarlarının
     tek kaydı; DZ3'ün kullanıcı öneki `session-state` içinde kalır). Tema, dil, son e-posta ve onboarding sarmalayıcıları
     (4 kopya) kalkar.
   - **Geçiş kodu yok (TL kararı):** eski anahtar okunmaz ve silinmez (silme de geçiş kodu olurdu). Tema / dil bir kez
     varsayılana döner; eski anahtarlar tarayıcıda sahipsiz kalır.
   - **Sağlık eşikleri:** `lib/health-thresholds.ts` (§4.1 madde 1: analitik, ops, panel ve
     `components/shared/assistant-health` ortak okur). İçerik: hata oranı (uyarı 0,05 / kötü 0,15), memnuniyet
     (iyi 0,8 / uyarı 0,6), bütçe ve kapasite kullanımı, gecikme p50 (1500 ms), en az örnek (20 çağrı / 10
     oy), `CHECK_TARGET` (metindeki "%90" `formatPercent(CHECK_TARGET)` olur).
   - Bugünkü çelişkiler tek değere iner, değerler K2 ile:
     - bütçe uyarısı: `index.tsx:100,111` 0,8 ↔ `overview.ts:150` 0,9;
     - kapasite: `capacity-panel.tsx:50` 0,8 ↔ `cockpit.tsx:247` 0,9 / 0,7.
   - §7.10 sınıfı K2: öneri **ürün sabiti**, docs/10'da belgelenir.
   - **Test:** `STORAGE_KEYS` değerleri `^hisar\.[a-z0-9.-]+$` ve tekil; `readLocal` erişim istisna fırlatınca
     varsayılanı döner, `writeLocal` sessizce geçer; `health-thresholds` sınır değerlerinde ton (0,05 tam sınır);
     `limits/labels` 0 → "sınırsız" ve MB biçimi.
   - S7 / S8 / S11 tabanı boşalır.
   - **Belge:** docs/10 › Ekran durumu: `STORAGE_KEYS` ve "anahtar adı değişince tercih bir kez varsayılana döner
     (DZ5, TL 2026-11-22; geçiş kodu yok)"; docs/10 › Panel / Analitik: eşikler tablosu (K2'ye göre).

7. **Sorgu anahtarları, rotalar, URL değerleri, takma adlar (ön yüz 2, 6, 13, 14; kod standardı 12–13; denetmen 2).**
   - **Ortak veri:** özellikler arası kullanılan uçlar `lib/` altına (api + hooks + `<alan>Keys`):
     - `lib/assistants/`: `["assistants"]`, `["assistants","usage"]`. `tasks` ayrı `["tasks","assistants"]`
       anahtarını bırakır.
     - `lib/mcp-connections/` (bağlantılar ve katalog), `lib/collections/`, `lib/users/`, `lib/voices/`.
     - Satır içi 57 `queryKey: [` fabrikaya geçer (S14).
   - **Takma adlar:** aynı şemaya tek ad, `lib/<alan>/types.ts`'de:
     - `McpConnection` (`McpConnectionChoice` kalkar), `Collection` (`CollectionChoice` kalkar);
     - `Group` (`TenantGroup` ve `GroupChoice` yerine);
     - `AssistantHealthReport` `components/shared/assistant-health`'ten dışa açılır (`OpsTenantAssistantHealth`
       kalkar).
   - **Mutasyon fiili:** PUT / PATCH kancaları `useUpdate<Kaynak>`, POST `useCreate`, DELETE `useDelete` (bugün
     `useSave` 8, `useSet` 3).
   - **İnce rotalar:** altı kalın rota gövdesi taşınır: `analytics_.calls.index`, `analytics_.outcome.$kind`,
     `analytics_.calls.list`, `analytics_.records`, `settings`, `_app/index`. Tek özelliğe aitse
     `features/<x>/components/<ad>-page.tsx`, birden çok özelliği birleştiriyorsa rotanın yanında `-<ad>/` (§4.1).
     Rotada `validateSearch` ve bileşim kalır.
   - **Arama parametreleri:** tek `rangeSearch` zod parçası (`features/analytics/range.ts`, 6 kopya kalkar). Beş ops
     rotası zod'a geçer: `ops_.login`, `ops/assistant-health`, `ops/tenants/$slug`, `ops/tenants/index`,
     `_app/tasks_.$taskId`.
   - **Türkçe değerler (ön yüz kaynaklı):**
     - URL: `ops/tenants/$slug` sekmeleri `ozet/saglik/ayarlar/faturalama` → `overview/health/settings/billing`.
       Geçiş kodu yok (TL kararı): eski değer zod `.catch` ile varsayılan sekmeye düşer.
     - Oturum anahtarları: `katalog:*`, `asistanlar:ara`, `mcp:*`, `sohbet:gecmis-ara`, `koleksiyonlar:ara`,
       `koleksiyon:<id>:…` → `STORAGE_KEYS`.
     - Koşu anahtarları: `sohbet:…:genel:…:yeni`, `playground:…:deneme`, `koleksiyon:…:yeni` → `chat.general.new`,
       `playground.<id>.trial`, `collection.<id>.<id|new>`; `lib/chat/hooks.ts:65` `setChatKey(\`yeni-${Date.now()}\`)`
       → `new-${Date.now()}` (aynı dosyadaki `c-${id}` ile tutarlı).
     - DOM özniteliği `data-vurgu` → `data-highlight` (`settings.tsx`, `index.css:273`).
     - `analytics/metrics.ts:19` `"_diger"` → `"_other"`; React key `"varsayilan"` (4 dosya) → `"default"`.
     - Hesap bağlama dönüşü: backend zaten `account=connected` / `account=error&code=…` yazıyor
       (`api/connections/mcp.py:125`), `hooks.ts` de `account` okuyor. Ama `lib/account-link/api.ts:5`
       `RESULT_KEYS = ["hesap","kod"]` eski adlarla kaldığı için `currentPath()` sonucu sorgudan silmiyor (yenilemede
       bildirim tekrar çıkar) → `["account","code"]`. Backend değişikliği gerekmez.
   - **Test:** taşınan sayfa bileşenleri için birer davranış testi (dört durum; analitik çağrı sayfasında eşik tonu);
     `rangeSearch` geçersiz değerde varsayılan; ops kurum sayfası `?tab=ozet` ile varsayılan sekme; `currentPath()`
     `account` / `code`'u siler; `lib/assistants` geçersiz kılması görev formu listesini tazeler.
   - DZ2 C ince rota / S14 tabanı boşalır.
   - **Belge:** docs/10 › Ayarlar: `?bolum=` → `?section=` (kod zaten böyle; belge eski), `#kimlik` → `#<id>`, eski adres
     `/assistants?tab=settings`; › Asistanlar `?sekme=ayarlar` → `?tab=settings`; › Operatör konsolu kurum sekmeleri ve
     sıfırlama notu; › Kullanıcı başına hesap: dönüş sorgusu `account` / `code`.

8. **Formlar (ön yüz 3; denetmen 7).** `useForm` + `zodResolver` + `schemas.ts` + `applyServerError`; izole yeniden
   çizim için `watch()` yerine `useWatch` (öneri 1: `watch` lint kuralında "knownIncompatible"; `eslint src` uyarısız
   kalır). Ölçüm (2026-11-22): `<form` öğesi taşıyıp `useForm` kullanmayan 14 dosya (DZ2 form kuralının saydığı
   küme); `<form|onSubmit=` ile 18. Aradaki 4 dosya `<form>` öğesi taşımıyor, alt bileşene `onSubmit=` prop'u
   geçiriyor; onlar aşağıda ayrıca. 14 dosyanın ayrımı:
   - **Forma geçen (11):**
     - `mcp/components/mcp-panel/connect-form.tsx`, `mcp/components/api-connection.tsx`;
     - `mcp/components/tool-rules/rule-editor.tsx`, `tasks/components/task-form.tsx`;
     - `webhooks/components/webhooks-panel.tsx` (ekleme formu), `ops/components/limit-dialog.tsx`;
     - `sandbox/components/sandbox-domains-panel.tsx` (alan ekleme);
     - `mcp/components/mcp-panel/credentials-form.tsx`, `mcp/components/api-connection/credentials.tsx`
       (kimlik ve "Dene" alt formu);
     - `evaluations/components/candidate-list.tsx` (aday düzenleyici: soru, beklenen, terimler, etiket);
     - `components/shared/chat/answer-feedback.tsx` (neden, not, paylaşım; elle `busy` / `error` durumu mutasyona
       geçer).
   - **Kapsam dışı (3, planlı ayrım):**
     - `collections/components/search-panel.tsx`: tek alanlı arama, `role="search"`;
     - `evaluations/components/record-panel.tsx`: tek soru alanı, çalıştır denetimi;
     - `components/shared/chat/chat-conversation.tsx`: sohbet giriş kutusu, akış ve ek dosya; form değil.
   - **`onSubmit=` prop'u geçiren 4 dosya:** alt form bileşeni doğrulanır (kullanmıyorsa forma geçer):
     - `features/voice/components/batches-panel.tsx` → `batch-form.tsx` `BatchFormView`: `useForm` + `<form>` var.
       Değişmez.
     - `features/voice/components/lexicon-panel.tsx` → `lexicon-entry-form.tsx` `LexiconEntryForm`: `useForm` +
       `<form>` var. Değişmez.
     - `features/voice/components/voice-library-panel.tsx` → `voice-profile-form.tsx` `VoiceProfileFormView`:
       `useForm` + `<form>` var. Değişmez.
     - `components/shared/chat/action-approval.tsx` → `action-edit.tsx`: `useForm` yok, `<form>` öğesi de yok
       (4 `useState`, elle doğrulama).
       - `ActionEdit` **forma geçer**: araç argümanlarından türeyen alanlar; zod şeması argüman tiplerinden kurulur,
         `<form>` + `useForm`.
       - `ActionNote` **kapsam dışı**: tek alanlı not ve tek düğme; ölçüt search-panel ile aynı.
   - Sonuç: forma geçen 12 dosya; `<form` sayan kuralın tabanı 14 → 3.
   - **Test:** her geçen form için istemci doğrulaması (zorunlu alan, sınır) ve `applyServerError` alan eşlemesi
     (sahte 422 → alanın altında mesaj). MCP / webhook / sandbox ekranlarının DZ3 adım 7 testleri yeşil kalır.
   - **Belge:** docs/10 › Yığın "Form": kapsam dışı üçlü + `ActionNote` ve ölçütü (tek alanlı denetim, sohbet girişi).

9. **Analitik ve grafik (kod standardı 10, 11).**
   - `tenant-view` / `assistant-view` ortak gövdesi `features/analytics/components/kit/`'e alınır; iki görünüm
     yalnızca veri kaynağıyla ayrışır.
   - recharts kullanan 8 dosya `kit/chart-theme.ts`'ten alır (`AXIS_TICK`, `GRID`, `TOOLTIP_STYLE`, `CHART_PALETTE`).
   - **Test:** kit gövdesi kiracı ve asistan verisiyle aynı KPI satırlarını çizer; ekran görüntüsü öncesi / sonrası.
   - **Belge:** design-dna › Grafikler: tek tema dosyası.

10. **Tablo (ön yüz 8; denetmen 5).**
    - `npm i -E @tanstack/react-table@9.3.1`. Sürüm bilgileri (`npm view`):
      - 2026-10-12 yayın, en az 2 haftalık;
      - MIT; `peerDependencies: react >=18`;
      - bağımlılıklar `@tanstack/table-core` 9.3.1 ve `@tanstack/react-store ^0.11.2` (kurulu 0.11.2, yinelenme yok).
    - §7.14 kontrolleri: lisans MIT; bakım sürüyor (9.2.x → 9.3.1 Ağustos–Ekim 2026); güvenlik geçmişi GitHub
      advisories ve `npm audit` (DZ2 C2) bulgusuz.
    - `npm pack @tanstack/react-table@9.3.1` içeriği plana kanıt olarak yazılır: dış CDN, `blob:` ya da `eval` yok
      (CSP `default-src 'self'`).
    - API: v9 `useTable` + sıralama özelliği ve sıralı satır modeli; özellik ve model adları `npm pack` içindeki
      `dist/useTable.d.ts`'ten alınır. v8'in `useReactTable`'ı (`useLegacyTable`) **kullanılmaz**:
      eslint-plugin-react-hooks 7.1.1 `incompatible-library` uyarısı verir.
    - Taşınacak tablo (ölçümde tek): `components/shared/assistant-health.tsx:218` `AssistantTable` (`COLUMNS`, elle
      `useState<{key,desc}>` ve `[...rows].sort`). Metin sıralaması `compareText`, sayısal sütunlar sayı.
      `analytics_.outcome.$kind.tsx`'teki `sort` çağrıları veri hazırlığıdır, taşınmaz.
    - **Doğrulama:** `eslint src` (`--quiet` olmadan) sıfır uyarı; DZ2 C2 tablo kuralının tabanı boşalır.
    - **Test:** başlığa tıklayınca sıralama yönü değişir (`aria-sort` artan / azalan), metin sütunu Türkçe harf
      sırasıyla.
    - **Belge:** docs/10 › Yığın "Tablo: `@tanstack/react-table` 9 (`useTable`)" (§8 satırı DZ2'de).

11. **Düzen ve artıklar (kod standardı 12–14; ön yüz 5, 15, 16, düşük notlar; denetmen 6, 7, 9).**
    - Adlandırma: S12 dosya adı = ana bileşen (`delete-key-dialog.tsx` → `DeleteKeyButton` uyumsuzlukları …), S13
      özellik kök adları (`skills/schema.ts` → `schemas.ts`, `tenant/sso-schema.ts`, `guardrails/form.ts`,
      `hooks.ts` / `hooks/` tek kalıp).
    - Ölü dışa aktarımlar: `groupAncestors`, `CLOSE_CODES`, `bucket` (S16).
    - `mutateAsync` + boş `catch {}` (70 yer): `mutate(vars, { onSuccess })`'a geçer. Hata mutasyon durumunda
      `InlineError` ile görünür kalır (§4.2.6).
    - `settings.tsx:84` tek tuş `/` kısayolu → `Ctrl/⌘+K`, `aria-keyshortcuts="Control+K Meta+K"`. Yer tutucu
      platforma göre "Ctrl+K" / "⌘K". Tarayıcı denemesi (öneri 3): Chrome ve Firefox'ta (Windows / Linux davranışı
      Playwright `ControlOrMeta+K`) sayfa `preventDefault` ile alır, adres çubuğu araması açılmaz; ekran okuyucuyla
      odak duyurusu.
    - `lib/errors.ts` dört `if (error.code === …)` dalı → `code → (details) => mesaj` kayıt defteri, alan dosyalarına
      (`errors-access.ts`, `errors-voice.ts` kalıbı); DZ4 2'nin kod listesiyle.
    - Emoji (`satisfaction.tsx:39`, `quality-vs-feedback-chart.tsx:104`) → lucide `ThumbsUp` / `ThumbsDown`.
    - `chat-conversation.tsx:152-158` bağımlılıksız `useEffect` → bağımlılık dizili.
    - `index.css:272` yorumu (`ayarlar.tsx` → `settings.tsx`, `data-highlight`).
    - Vitest `pool: 'vmThreads'`: önce / sonra süre ve geçen test sayısı ölçülür, kısalmıyorsa alınmaz; sonuç commit
      iletisinde.
    - **`useEffectEvent` dosya dosya (denetmen 9; React 19.3.0, react.dev: yalnızca efektten tetiklenen olay için):**
      - `components/shared/chat/use-chat-run.ts:138` → `useEffectEvent`. `onConversation` geri çağırmadır; efekt
        yalnızca `store`'a bağlı kalır. Dosya DZ3 adım 6 sonrası hâliyle değişir.
      - `features/assistants/components/playground.tsx:152` → `useEffectEvent`. "Konuşma değişti → adrese yaz" olayı
        `onConversation` ve `conversationId`'yi son değeriyle okur; efektin tek tepkisel girdisi `activeId`.
      - `features/conversations/components/chat-home.tsx:316` → `useEffectEvent`. Aynı kalıp (`onActive` geri
        çağırması, tepkisel girdi `activeId`).
      - `chat-home.tsx:311` → `useEffectEvent`. Tepkisel girdi yalnızca URL'deki `conversationId`. Okunan `activeId`,
        `open` ve `startNew` tepkisel değil. Kanıt: `open` / `startNew` her çizimde yeni fonksiyon
        (`lib/chat/hooks.ts:57,62`, `useCallback` yok); bağımlılığa eklemek her çizimde konuşmayı yeniden açar.
        `activeId` eklemek ise iki yönlü eşitlemeyi döngüye sokar.
      - `api-keys-panel.tsx:27` ve `collections-panel.tsx:51` → `useEffectEvent`. `onCreateOpened` geri çağırma
        (rota `?create`'i temizler). Diyalog durumu `useState` başlatıcısında bir kez `openCreate`'ten kurulduğu
        için "ilk çizimde bir kez" davranışı tasarımın kendisi; `openCreate` olay içinde okunur.
      - Denetmen bu iki yeri bağımlılık gizleme sayarsa gerekçeli bastırma olarak kalırlar (DZ2 kuralı).
      - Sonuç: 6 bastırmanın hepsi kalkar ya da gerekçesiyle kalır; yeni bastırma yok.
    - **E2E:** `e2e/embed.spec.ts:92` `waitForTimeout(1500)` → koşullu bekleme: iframe `load` olayından sonra içerik
      yokluğu `expect(...).toHaveCount(0)`. `e2e/support.ts:186` (`signInInvited`) → döngü koşulu `expect.poll`.
      Değişen iki dosyanın koşulması K5.
    - **Test:** kısayol: `Ctrl+K` ve `Meta+K` aramaya odaklar, `/` odaklamaz, yazarken tetiklenmez; hata kayıt
      defteri: dört kod eski mesajlarla aynı (`errors.test.ts`); emoji yerine simge erişilebilir adla; `useEffectEvent`
      geçen dosyaların mevcut testleri yeşil.
    - S12 / S13 / S16 tabanı boşalır.
    - **Belge:** docs/10 › Ayarlar "`/` ile odak" → "Ctrl/⌘+K"; kural 3 "eşleme `lib/errors.ts` kayıt defterinde, alan
      mesajları `lib/errors-*.ts`".

12. **Backend sözleşmesi kaynaklı Türkçe değerler (kod standardı 13, ön yüz 13'ün backend kısmı; denetmen 7; v2
    bulgu 3).** §4.2.1 (JSON değeri, katalog kısa adı, betik bayrağı İngilizce).
    - **12a-1 — Bakım penceresi mekanizması (TL kararı 2026-11-22; 12a-2'den önce, ayrı commit).** DZ4 adım 9'un
      boşaltma mekanizmasıyla aynı kalıp; değişken adları DZ4 adım 10 sonrası İngilizce hâliyle:
      - İşaret dosyası `infra/host/maintenance-required` (tek satır gerekçe). `infra/host/affected.py`, `PREV..HEAD`
        aralığında bu dosya değiştiyse `PLAN_MAINTENANCE=1` verir (`drain-required` → `PLAN_DRAIN` ile aynı yol).
        `update.sh --maintenance` aynı adımı elle zorlar; `--clean`'de atlanır (veri zaten sıfırdan). 12a-2'nin
        commit'i bu dosyayı değiştirir.
      - `update.sh` içindeki yer (denetmen sürüm 4 kaydı): Plan → Yedek (pencere dışı, ek güvence olarak kalır) →
        Traefik üretim ayarı → Çekirdek (`make up`; pencere bundan sonra, göçten önce açılır. Not: `traefik`
        `profiles: [app]` taşır, `make up` onu başlatmaz; Traefik'i yeniden başlatan `make up-app`'tir ve pencerede
        bütün uygulama servisleri durdurulduğu için Traefik açıldığında yalnızca yeni kod vardır — denetmen DZ4
        sürüm 5 kaydı) → (DZ4 boşaltması, varsa; `PLAN_DRAIN=1` her zaman bu
        pencereyi de açar) → **Bakım penceresi** → `db-service-roles` + `migrate` → `bao-bootstrap` → `make up-app` → Traefik açılır →
        (boşaltma varsa) zamanlamalar sürdürülür. Normal "Uygulama" adımı bakım yolunda ayrıca çalışmaz.
      - Adımlar, `PLAN_MAINTENANCE=1` iken:
        1. Yeni uygulama imajları ve sandbox imajı eski kod çalışırken derlenir (`dc --profile app build`,
           `make sandbox-image`), böylece pencere derleme süresi kadar uzamaz.
        2. `PLAN_DRAIN=1` de varsa önce DZ4'ün "Kuyruk boşaltma" adımı çalışır (işçiler açıkken). Boşaltma
           Traefik'i zaten kapatır.
        3. "Bakım penceresi" adımı: Traefik kapalı değilse `dc stop traefik`; ardından `dc --profile app stop`
           (portal-api, ops-api, işçiler, voice-agent …; Postgres, Redis, Keycloak, OpenBao açık kalır).
           "Uygulama servisleri durdu; göç eski kod çalışmadan uygulanacak" yazılır.
        4. Pencere içinde yedek (durdurmadan sonraki yazımsız an) → `db-service-roles` + `make migrate` →
           `bao-bootstrap` → `make up-app` (1. maddedeki uygulama imajları önbellekten gelir; sandbox imajı da 1.
           maddede pencere dışında `make sandbox-image` ile kurulur;
           `up-app` sandbox imajını ve küme adımlarını da içerir — `up-app-nobuild` bunları atlardı) → Traefik
           açılır; boşaltma da yapıldıysa zamanlamalar DZ4'teki gibi sürdürülür. Bakım yolunda normal "Uygulama"
           adımı ayrıca çalışmaz (açılış bu maddedir).
        5. **Hata dalı (denetmen sürüm 3 kaydı, bulgu 1-b):** eski imaj kimliği DZ4 adım 9'daki **tek kayıttan**
           gelir: 1. maddeden önce bir kez ortak durum dosyasına (`infra/.drain-state.json`) yazılır, sonraki
           derlemeler üzerine yazmaz (DZ4 sürüm 6 kaydı).
           - Durdurmadan (3. madde) önceki hatada (1. maddedeki derleme etiketi zaten değiştirmiştir) etiket bu tek
             kayda geri alınır; boşaltma yolundaysa DZ4'ün `drain_restore`'u aynı kaydı kullanır ve Traefik ile
             zamanlamaları da geri açar; boşaltma yoksa yalnızca etiket geri alınır (servisler eski kodla çalışmayı
             sürdürür).
           - Durdurmadan sonraki her hatada (yedek, göç, açılış) `maintenance_restore` çalışır: etiket
             `docker tag <eski kimlik> hisar-backend:local` ile geri alınır, ardından `dc --profile app stop` ile
             servisler **kapalı tutulur** (Traefik de app profilinde; `make up-app`'in `compose up` kısmı geçip sandbox
             küme adımı başarısız olduysa açılmış olan yeni konteynerler de durur — çalışan konteyner ile etiket
             ayrışmaz), Traefik ve zamanlamalar **açılmaz** (yarım göçlü veritabanında iş yürümesin), "geri alma: docs/08 › Geri alma"
             yazılır (downgrade + önceki imaj, yine pencere içinde).
           - `trap` sırası: 3. maddeden itibaren `trap 'maintenance_restore' ERR EXIT` DZ4'ün boşaltma `trap`'inin
             yerini alır (boşaltma o noktada başarıyla bitmiştir; DZ4'ün `up-app` sonrası ikinci `trap`'i bu yolda
             kurulmaz); 4. madde başarıyla bitince kaldırılır.
      - Süren DBOS iş akışları durdurmada kesilir, açılışta yeni kodla kurtarılır. DZ5 sınıf / iş akışı adı
        değiştirmez; adı değiştiren bir iş varsa boşaltma (DZ4) zaten aynı güncellemede önce çalışır.
      - **Test (sıra):** sahte `dc` / `make` çağrı günlüğüyle (DZ4 adım 9 ile aynı ölçüt): `make up-app`'ten önce
        `dc --profile app stop` var; Traefik'i başlatan ilk çağrı (`make up-app` dahil) uygulama servisleri
        durdurulduktan sonra; `dc stop traefik` ile `make up-app` arasında `dc start traefik` ya da `make up` yok;
        `bao-bootstrap` `up-app`'ten önce; durdurma öncesi hatada `docker tag` argümanı 1. maddeden önce okunan
        kimlik.
      - **Test:** `backend/tests/test_update_plan.py`: işaret dosyası değişince `PLAN_MAINTENANCE=1`, değişmeyince 0;
        `--clean`'de atlandığı; sahte `dc` / `make` / `docker` ile yedek hatası verdirildiğinde `dc start traefik` ve
        `resume-schedules` çağrılmaz, `docker tag <eski kimlik>` çağrılır, çıkış ≠ 0; aynı ölçüm "`make up-app` hata
        verince" dalında da yapılır ve `docker tag`'den sonra `dc --profile app stop` çağrıldığı doğrulanır; durdurmadan önceki hatada
        `dc --profile app stop` çağrılmamıştır. `bash -n update.sh`; yerelde `update.sh` kuru akışıyla adım sırası.
      - **Belge:** docs/08 › Dağıtım akışı ve › Geri alma: bakım penceresi adımı, ne zaman açıldığı (işaret dosyası),
        süre (derleme hariç: durdurma + yedek + göç + açılış), kullanıcıya etkisi (`dc stop traefik` dış girişin hepsini kapatır: portal, ops, Keycloak giriş sayfaları,
        genel `/v1` API ve gömülü sohbet erişilemez);
        docs/16 "Sürüm yükseltme".
    - **12a-2 — yalnızca portal / ops API değerleri (bu planda):**
      - Koruma kuralı türü `"kelime" | "kalip"` → `"keyword" | "pattern"`. Yerleri:
        - `platform/contract/guardrails.py` `RuleKind`, `portal_api/api/platform/schemas.py:156`;
        - `tenant_guardrails.settings` JSONB; ön yüz `custom-rules.tsx`;
        - `evals/guardrails/run_eval.py:117` (`CustomRule("kelime", …)`);
        - aynı dosyanın `:315,320` sınıflandırıcı adı `kelime` → `keyword`, `infra/Makefile:200` `eval-guard`
          yardım metni ve `evals/guardrails/README.md` (satır 4, 9, 14). Not: Langfuse deney adı
          (`experiments.run_name(classifier)`) değişir; eski koşularla karşılaştırmada ad farkı rapora yazılır.
      - Merkezi sözlük alanı `kisaltma, kurum, finans, hukuk, birim, teknoloji, kelime` → `abbreviation, organization,
        finance, law, unit, technology, word`. Yerleri: `voice/contract/core.py:150`, `ops_api/api/voice_lexicon.py:20`,
        `voice_central_lexicon.domain` CHECK, ön yüz `ops/schemas.ts:106`, `central-lexicon-panel.tsx`.
      - **Göçler, ikisi aynı commit'te ve aynı bakım penceresinde:**
        - **N (genişlet + dönüştür):** `voice_central_lexicon.domain` CHECK eski + yeni kümeyi kabul eder; veri
          `UPDATE … SET domain = CASE …` ile çevrilir; `tenant_guardrails.settings` içinde `custom[].kind` `jsonb`
          güncellemesiyle çevrilir. Downgrade ters eşler.
        - **N+1 (daralt):** CHECK yalnızca yeni kümeyi kabul eder. Downgrade genişletir.
      - **§7.9 gerekçesi:** "ekle → dağıt → kaldır" sırasının amacı, göç sırasında ve sonrasında çalışan hiçbir kodun
        anlamadığı şemayı görmemesi. `update.sh`'nin bugünkü "önce göç, sonra uygulama" düzeninde eski kod göç
        sırasında çalıştığı için bu sıra gerekiyordu (v2 bulgu 3). Bakım penceresinde eski kod göçten önce durur ve
        yeni kod göçten sonra başlar; hiçbir an iki sürüm ve iki değer kümesi birlikte yaşamaz. Bu yüzden genişletme,
        dönüştürme ve daraltma aynı pencerede yapılabilir.
      - N ile N+1'in ayrı kalması downgrade'i adım adım geri alınabilir yapar. Pencere dışında eski kodun JSONB'ye
        `"kelime"` yazacağı bir aralık yoktur; bu yüzden JSONB için ayrıca CHECK gerekmez.
      - Kod yalnızca yeni değeri yazar ve okur; Pydantic `Literal` yalnızca yeni küme; ön yüz aynı commit'te.
      - Geçiş kodu değildir, çünkü kodda eski değeri okuyan dal yok; §15 kaydı gerekmez.
      - **Test:** göç testi (eski değerli satır → yeni değer; N+1 sonrası eski değer eklenemez; downgrade iki adımda
        geri); API testi (yeni değer 200, eski değer 422); ön yüz `central-lexicon-panel.test.tsx` ve koruma kuralı
        paneli yeni değerlerle; `evals` ruff ve `run_eval.py keyword -n 1` kuru koşu.
      - **Belge:** docs/02 (CHECK ve JSONB biçimi), docs/03 (`custom.kind`, merkezi sözlük `domain`) ve değişiklik
        notu.
    - **12b — dış `/v1` API'ye ya da model çıktısına değenler: DZ6'ya ertelendi (K4, TL kararı).** Envanter DZ6
      planının girdisidir:
      - Ses kimliği `"varsayilan"`: `voice/contract/core.py:20` `DEFAULT_VOICE`, `catalog/voices/varsayilan.yaml`,
        `studio/contract/definition.py:56,103`, `infra/voice-agent/agent/session.py:73`. Dış API'de
        `POST /v1/audio/speech` `voice` varsayılanı. Değişmez sürümlerin tanım JSON'unda da duruyor ve
        `assistant_versions_immutable` tetikleyicisi güncellemeyi reddeder.
      - Duygu `olumlu / notr / olumsuz`: `voice_batches` / `voice_calls` CHECK, `/v1/audio/batches`
        `BatchItem.sentiment`, portal `weekly` alanları ve `?sentiment=`. Model çıktısı enum'u
        (`call_analysis.py:61`, `batches.py:79`).
      - Kontrol sonucu `uydu / uymadi / gecersiz`: `voice/contract/calls.py:17`, `voice_calls.checklist`,
        `?check_result=`; model çıktısı enum'u.
      - DZ5'teki `lib/voice.ts` `DEFAULT_VOICE` bugünkü değeriyle kalır.

## Doğrulama

- Her adım: `prettier --check src e2e`, (rota ya da arama parametresi değiştiyse önce `vite build`),
  `npx tsc -b --noEmit`, `npx eslint src` (**`--quiet` olmadan**, sıfır uyarı), `npx vitest run`
  (`architecture.test.ts` ve DZ2 taban listeleri dahil; liste yalnızca kısalır).
- Görsel adımlarda (0, 2, 3, 7, 9, 10, 11) tarayıcıda ekran görüntüsü ve temiz konsol.
- Backend dokunan adımlarda (1, 5, 12): `uv run ruff check . ../evals`, `API_SECRETS_KEY= uv run pytest -q`
  (pipefail), `npm run gen:api` + `test_openapi_contract`. 12a-1'de ayrıca `bash -n infra/host/update.sh` ve
  `test_update_plan.py`.
- Sunucu: 12a-2'yi içeren güncelleme bakım penceresiyle çalışır (işaret dosyası); TL'nin sunucu güncellemesi.
- Teslimde denetmen teslim kapısı. E2E yalnızca TL isterse (K5).

## K. TL kararları (2026-11-22; sürüm 2'de öneriyle sunuldu, Durum satırında karar)

| No | Konu | Karar |
|---|---|---|
| K1 | `"cn"` içe aktarmasının yapılandırılmış `cn`'e gitmesi | **A + yol (b):** Vite `resolve.alias` (`/^cn$/`) + tsconfig `paths` `"cn"` → `src/lib/utils.ts`; her yer `from "cn"`; `@/lib/utils`'ten içe aktaran 4 dosya `"cn"`e döner (adım 0). Reddedilenler: B (ui bileşenine `className` ile token geçmeme; denetlenmesi zor), C (`text-(length:--text-label)`; 329 yerde okunurluk) |
| K2 | Sağlık eşiklerinin sınıfı ve değerleri | Ürün sabiti, `lib/health-thresholds.ts`, docs/10'da tablo. Bütçe uyarısı 0,8; kapasite uyarı 0,7, kritik 0,9 |
| K3 | ANAYASA §4.1 `lib/` satırı | Örnek liste; anayasa değişmez, ADR yok; yeni dosyalar docs/10 › Yığın'da |
| K4 | Dış API'ye ya da model çıktısına değen Türkçe değerler (12b) | DZ6 ayrı plan; bu dalgada ertelendiği kayıtlı |
| K5 | Değişen e2e dosyaları | Yalnızca `embed.spec.ts` ve `four-eyes.spec.ts` koşulur |
| K6 | DZ2 C form cırcır kuralı | Eklendi. Kural yalnızca `<form` öğesini sayar ("`<form` taşıyan dosya `useForm` kullanır"). Ölçüm (2026-11-22): bugün 14 dosya; adım 8 sonrası taban **3**: `search-panel.tsx`, `record-panel.tsx`, `chat-conversation.tsx`. `onSubmit=` prop'u geçiren 4 dosya `<form` taşımadığı için kural dışı. Üçünün alt formu zaten `useForm`'lu, `action-edit.tsx`'teki `ActionEdit` adım 8'de forma geçer |
| 12a | Göç sırası | Bakım penceresi (adım 12a-1); geçiş kodu yok; N ve N+1 aynı pencerede |

## Bulgu → plan maddesi izleme tablosu

| Denetmen kaydı (2026-11-22-dz5-tasarim) | Plan maddesi |
|---|---|
| 1 `text-label` `cn`'de kayboluyor; tek içe aktarma yolu; satır yüksekliği; `button.tsx:26` | Adım 0 (a)–(d), `button.tsx` maddesi; K1; hazır çözüm notu 1. satır |
| 2 Geçiş kodunda §15 kaydı yok | TL kararı (durum satırı): geçiş kodu yok, bir kez sıfırla. Adım 6 depolama maddesi, adım 7 URL maddesi; docs/10 notları |
| 3 Sağlık eşiklerinin konumu ve §7.10 kararı | Adım 6 `lib/health-thresholds.ts`; K2 |
| 4 Adım 1 ve 5'in backend sözleşme değişikliği | Adım 1 backend (`TenantLimitsOut` adlı alanlar, `skill_format_body_max_chars`, gen:api, docs/03, `test_auth_api` / `test_openapi_contract`); adım 5 backend (`TaskTranscriptOut`, `TaskStepOut.running`, API testi) |
| 5 Hazır çözüm notu; TanStack Table sürümü ve API'si | "Hazır çözüm notu" bölümü; adım 10 (9.3.1, `useTable`, v8 / `useLegacyTable` yok, `eslint src` uyarısız, §7.14, `npm pack`, `assistant-health.tsx:218`) |
| 6 Test planı | Her adımda **Test** maddesi; e2e K5 |
| 7 DZ1 §E kalemlerinin adıyla geçmemesi | `mutateAsync` → adım 11; ön yüz Türkçe değerler → adım 7; backend Türkçe değerler → adım 12a / 12b, K4; takma ad ve mutasyon fiili → adım 7; diyalog yüksekliği ve `text-[15/11/28/10px]` → adım 2; `INSTRUCTIONS_MAX`, `NOTE_MAX`, 16 kHz, `ACCESS_LABEL`, 71 mesaj → adım 6; 14 formun ayrımı → adım 8 |
| 8 Belge karşılıkları | Her adımda **Belge** maddesi (docs/10, design-dna, docs/03, docs/02); ANAYASA §4.1 → K3 |
| 9 `useEffectEvent` dosya dosya | Adım 11, altı bastırmanın tek tek kararı |
| Öneri: `useWatch` | Adım 8 |
| Öneri: DZ2 form cırcır kuralı | K6 |
| Öneri: Ctrl/⌘+K tarayıcı denemesi | Adım 11 kısayol maddesi |

| Denetmen kaydı (2026-11-22-dz5-v2-tasarim) | Plan maddesi |
|---|---|
| 1 DZ5 adım 0 ile DZ2 C1 `cn` yönü zıt | TL kararı yol (b): adım 0 (b) her yer `from "cn"`, takma ad tek giriş, 4 dosya `"cn"`e döner; "Sıra ve çakışma" DZ2 kuralı; K1. DZ2 metni ve §15.12 atfı koordinatörce DZ2'de düzeltilir |
| 2 Form tabanında sınıflanmamış 4 dosya; K6 sayısı | Adım 8 "`onSubmit=` prop'u geçiren 4 dosya" (3'ü alt formda `useForm`'lu; `ActionEdit` forma geçer, `ActionNote` kapsam dışı); K6 gerçek sayıyla (14 → 3, kural `<form` öğesini sayar) |
| 3 12a göç sırası §7.9'u karşılamıyor | TL kararı bakım penceresi: adım 12a-1 (`maintenance-required` işareti, `affected.py` `PLAN_MAINTENANCE`, `update.sh` sırası, DZ4 boşaltmasıyla birlikte, docs/08 / docs/16), 12a-2 §7.9 gerekçesi; eski adım 13 (ayrı sürümde N+1) kalktı |
| 4 `TaskStepOut` `auto` alanı | Adım 5: `auto: bool = False`; sohbet tarafında `ChatStep` / `chat_io.step_out` `auto` taşımıyor, `ChatStepOut` değişmez; test `step_out()` anahtarlarını ölçer |
| 5 `lib/chat/hooks.ts:65` `yeni-` | Adım 7 koşu anahtarları → `new-${Date.now()}` |
| Öneri: "K. TL kararları" başlığı | K bölümü başlığı ve içeriği karar olarak |
| Öneri: `run_eval.py:320` ve README | Adım 12a-2 (sınıflandırıcı adı `keyword`, `infra/Makefile:200`, `evals/guardrails/README.md`) |

Ek bulgu (bu sürümde ölçüldü): `lib/account-link/api.ts:5` `RESULT_KEYS = ["hesap","kod"]` backend'in yazdığı
`account` / `code` ile uyuşmuyor; dönüş sorgusu temizlenmiyor. Adım 7'de düzelir, backend değişmez.
