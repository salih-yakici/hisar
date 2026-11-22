PLAN SÜRÜMÜ: main HEAD f7631da57d5ba22bf3af73f2f5f92418f50afd24 (`git rev-parse HEAD` ile doğrulandı). Bu, düzenli denetimin ek turu (ANAYASA §12). Kapsam yalnızca `frontend/src` ve yalnızca kod standardı. Önceki ön yüz denetimi e194e39a'da yapılmıştı. `git diff e194e39a..f7631da5 -- frontend` boş, yani o denetimden beri ön yüzde değişiklik yok. O denetimin 1–19 numaralı bulguları burada tekrarlanmadı.

KARAR: ŞARTLI UYGUN

ÖZET: Otomatik kapılar yeşil: `architecture.test.ts` ve avatar testi geçti (2 dosya, 13 test). Ama mimari test ve eslint, kod standardını, yani sabitleri, tokenları, tekrarı ve tipleri hiç denetlemiyor. Bu yüzden şunlar birikmiş:
- Canlı bir görüntü hatası var: hazır avatarların 40'ı 3 görünüme düşüyor. Tipsiz `Record<string,…>` haritası ve yarım kalmış İngilizceye çevirme bunu gizliyor.
- `limits.toml` kısıtlarından altısı ön yüzde sabit yazılmış (§7.10).
- 13px yazı boyutunun tokeni yok; 329 kez keyfi değerle yazılmış.
- Satır içi hata ve onay diyaloğu kalıbı 20–87 kez kopyalanmış.
- Yüzde, saniye ve tarih yardımcıları 5–21 kez yeniden tanımlanmış.
- Ton ve durum tipleri çıplak `string`.

Hiçbiri geri dönüşü pahalı bir temel hatası değil. Şartlar şunlar:
- 1 (avatar) hemen düzeltilmeli.
- 2 (§7.10) düzeltilmeden asistan ya da skill formuna yeni alan eklenmemeli.
- 3–5 için "standart önerisi"ndeki kurallar mimari teste bağlanmalı. Yeni ihlal taban listesine eklenemez, liste yalnızca küçülür (cırcır, §15).

ÖLÇÜMLER (kaynak: test, `*.gen.ts`, `components/ui` ve `test/` hariç 544 dosya; betikler scratchpad'de):
| Ölçüt | Değer |
|---|---|
| Keyfi Tailwind değeri `x-[…]` | toplam 821 (194 dosya); karşılama sayfası dışında 562, karşılama sayfasında 259 |
| `text-[Npx]` (karşılama sayfası dışı) | 367 / 147 dosya: `text-[13px]` 329, `[15px]` 17, `[11px]` 11, `[28px]` 5, `[12px]` 3 (=`text-xs`), `[10px]` 2 (DNA'nın en küçüğü olan 11px'in altında) |
| Gömülü hex | toplam 75. Karşılama sayfası TSX'inde 52; buna karşın token dosyası `hero/landing.css` var. Karşılama dışı 12: logo, avatar tonları, yazdırma CSS'i |
| Ham Tailwind paleti (`text-white`, `slate-900` …) | 19, 9 dosya (çoğu üretilmiş görselin üstünde; kabul edilebilir) |
| `transition-[…]` | 31 (DNA özellik adı istiyor, uyumlu) |
| Sayısal sabit (heuristik, JSX ve SVG öznitelikleri hariç) | 438: zamanlama 70, eşik karşılaştırması 94, sınır 39, diğer 235 |
| `refetchInterval` / `staleTime` | 16 / 39; hepsi literal sayı, merkezi zamanlama sabiti yok |
| `maxLength={…}` | 78; 66'sı literal sayı. Zod `.max(<sayı>)`: 107. OpenAPI'de 151 `maxLength` var |
| Sayı gömülü çeviri metni ("En fazla 80 karakter.") | 71 |
| Kopya blok (normalize satır, 8 satırlık pencere) | 24 grup / 50 dosya. 6 satırda 55 grup / 95 dosya; 12 satırda 5 grup |
| En büyük kopyalar | `ops/central-lexicon-panel.tsx:149-212` ↔ `voice/lexicon-panel.tsx:144-211` (25 + form 9). `analytics/components/tenant-view.tsx` ↔ `routes/_app/-analytics/assistant-view.tsx`: 146 eşleşen satır, oran 0,39. `assistants/archive-controls.tsx:206-225` ↔ `collections/collection-archive.tsx:187-206` (15). `assistants/lifecycle/versions.tsx:97-120` ↔ `skills/skill-editor/versions.tsx:152-174` (15) |
| Aynı yardımcının tanım sayısı | yüzde (`pct`/`percent`) 21 tanım + 21 satır içi `numberFormat({style:"percent"})`; saniye 11; yerel ISO tarih (`YYYY-MM-DD`) 5; gün listesi 3 (`lib/series.daysBetween` varken); dosya indirme 3; ses blob'u çalma 2; güvenli localStorage sarmalayıcı 4; limit biçimleyici 2 |
| Satır içi hata `<p role="alert" …>{errorMessage(…)}` | 87 (en yaygın sınıf `text-sm text-destructive`, 89 kez) |
| `AlertDialog` doğrudan kullanan dosya | 25. "İstek sürerken kapanma" bekçisi (`onOpenChange={(next)=>{ if (…isPending) return`) 19 kez |
| Ton birleşimi `"success" \| "warning" \| …` yeniden bildirimi | 17 |
| `Record<string, …>` | 137. Durum ya da etiket haritası `Record<string,…>` ile ama üretilmiş union mevcut: 5 |
| `status: string` / `state: string` prop ve parametre | 10+ |
| Elle satır içi API tipi `api.get<{…}>` | 16 / 310 çağrı. Kök neden: `api.get<T>(path: string)` yanıt tipini yola bağlamıyor |
| Özellik klasör düzeni | `hooks/` klasörü 15, `hooks.ts` 7. Şema dosyası: `schemas.ts` 8, `schema.ts` 1 (skills), `sso-schema.ts` 1 (tenant), `form.ts` 1 (guardrails). `types.ts` 16 özellikte var, 7'sinde tipler `api.ts`'de |
| Dosya adı ↔ dışa aktarılan bileşen uyumsuzluğu | 68 dosya; çok bileşenli dosyalar düşülünce yaklaşık 25 |
| Sorgu anahtarı | satır içi `queryKey: [` 57, fabrika üzerinden 120. Örnek: `assistants/api.ts`'de 14 satır içi anahtar var, oysa `assistantKeys` fabrikası mevcut |
| Ölü dışa aktarım (`lib`, `components/shared`) | 3: `lib/groups.ts:24 groupAncestors`, `lib/voice-call/transport.ts:21 CLOSE_CODES`, `lib/series.ts:17 bucket` (yalnızca test kullanıyor) |
| Paylaşılan bileşen benimsenmesi (kullanan dosya) | ErrorState 96, LoadingSkeleton 100, StatusBadge 81, EmptyState 59, PageHeader 45, FormField 33, SidePanel 11. `PageHeader` dışında elle `<h1>` 18 |

BULGULAR (önem sırasıyla):

**Yüksek**

1. [ANAYASA §4.2.10 tipler; §4.2.1 kodda Türkçe ad yok; §4.2.8] `components/shared/assistant-avatar.tsx:25-44`: hazır avatarlar yanlış çiziliyor.
   - Kanıt: `lib/avatar-presets.json` ve backend (`modules/studio/contract/avatar.py:10-11`) 505bebb2 ("EN adım 2") ile İngilizceye geçmiş: `spark, brain, cpu, orbit, message, network, scan` / `navy, teal, purple, graphite`. Bileşendeki haritalar ise eski Türkçe anahtarlarla kalmış: `ICONS = { kivilcim, beyin, islemci, yorunge, mesaj, ag, tarama }`, `TONES = { lacivert, turkuaz, mor, grafit }`.
   - Sonuç: `ICONS[icon] ?? BotIcon` ve `TONES[tone] ?? TONES.lacivert` geri düşüşleriyle 10 simgenin 7'si Bot simgesi, 4 tonun 4'ü lacivert daire çiziliyor. 40 hazır avatar 3 görünüme iniyor. Avatar seçicide herkes aynı avatarı görüyor.
   - Neden yakalanmadı: harita tipi `Record<string, …>`; test (`assistant-avatar.test.tsx`) yalnızca dizeleri ölçüyor, çizilen simgeyi ve tonu ölçmüyor.
   - Düzeltme: haritaları `Record<(typeof presets.icons)[number], LucideIcon>` ve `Record<(typeof presets.tones)[number], …>` ile tiple. JSON'u `as const` ile içe aktarmak ya da bir `satisfies` kalıbı kullanmak gerekiyor. Böylece eksik ya da yanlış anahtarı tsc yakalar. Geri düşüşleri kaldır. Teste "her hazır avatarın simge ve tonu farklı" davranış iddiası ekle.

2. [ANAYASA §7.10 "Kısıtlar yapılandırmadan, kod sabitinden değil"; §4.2.3] Kurum bazında ayarlanabilen kısıtlar ön yüz şemasında sabit:
   - `features/assistants/schemas.ts:31,43` `.max(6, "En fazla 6 araç.")` → `tools_per_assistant = 6` (`infra/limits.toml:41`).
   - `features/assistants/schemas.ts:98` `.max(3, "En fazla 3 alt asistan.")` → `delegates_per_assistant = 3` (`limits.toml:68`).
   - `features/assistants/schemas.ts:44-45` `.max(100)` → gerçek değer `skills_per_assistant = 20`, `mcp_per_assistant = 25` (`limits.toml:42,72`). Sunucuyla çelişiyor.
   - `features/skills/schema.ts:6-8,42` `TASK_BODY_MAX = 20000`, `FILES_MAX = 10`, mesaj "En çok 10 ek dosya." → `skill_body_max_chars`, `skill_files_max` (`limits.toml:48-49`). `FORMAT_BODY_MAX = 1500` yalnızca toml yorumunda geçiyor.
   - Sonuç: kurumun değeri yükseltilince form yine eski sınırı uygular; düşürülünce yalnızca sunucu reddeder.
   - Doğru kalıp aynı kodda zaten var: talimat sınırı `/tenants/me limits.assistant_prompt_max_chars`'tan geliyor (`assistant-wizard.tsx:66,89`), grup sınırları `lib/tenant-limits/hooks.ts:12` `groupLimitsOf`'tan.
   - Düzeltme: `lib/tenant-limits`'i genel `useTenantLimits()` olarak genişlet, şemaları `wizardSchemaFor(limits)` gibi fabrikalarla kur. `*_DEFAULT` geri dönüş değerleri tek dosyada ve "önerilen varsayılan" olarak kalsın. Mesajlarda sayı interpolasyonla verilsin (bkz. 9).

3. [docs/design-dna.md "Değerler index.css'te birebir karşılığını bulur; yeni renk ya da ölçü uydurulmaz"; ANAYASA §4.1.7] Yazı ölçeğinin tokeni yok.
   - DNA "Etiket, yardım 12–13px" diyor; `index.css @theme`'de `--text-*` yok. Sonuç: `text-[13px]` 329 kez (147 dosya), shadcn `button.tsx:26` dahil.
   - Ölçek dışı değerler: `text-[13.5px]`, `[12.5px]`, `[11.5px]`, `[14.5px]`, `[15.5px]` (çoğu karşılama sayfasında). `text-[12px]` ise zaten var olan `text-xs`'in aynısı (`guardrails-panel/preview.tsx:106`, `chat/answer.tsx:225`, `voice-call-view.tsx:75`). `text-[10px]` DNA'nın alt sınırının altında (`analytics/components/health-heatmap.tsx:56`, `notification-bell.tsx:57`).
   - Karşılama sayfası: `hero/landing.css:7-30` token tanımlıyor, ama TSX'te 52 gömülü hex var. Örnek: `text-[#8d91a3]` 7 kez; bu tam olarak `--text-subtle` (`landing.css:26`), yani `text-subtle` sınıfı varken hex yazılmış (`sections/vision-platform.tsx:71,81`, `models-agents.tsx:37,80,231`, `catalog-developers.tsx:107`).
   - Pencere yüksekliği üç değerle yazılmış: `max-h-[90svh]` 5, `[90vh]` 3, `[85svh]` 2.
   - Düzeltme: `index.css @theme`'e `--text-label: 13px` (gerekirse `--text-card-title: 15px`) ekle; Tailwind v4 `--text-*` ad alanından `text-label` sınıfını üretir. `text-[13px]` toplu olarak bu sınıfa geçirilsin. Karşılama sayfasında hex yerine `landing.css` değişkenleri kullanılsın (gerekirse yeni token eklenip TL'ye gösterilsin). Diyalog yüksekliği tek token ya da `DialogContent` varsayılanı olsun.

4. [ANAYASA §4.2.7 üçlü kuralı; §4.1.3 "durumlar paylaşılan bileşenlerle"; §4.1 `components/shared`] Aynı UI kalıbı özelliklerde yeniden yazılmış:
   - (a) Satır içi hata `<p role="alert" className="text-sm text-destructive">{errorMessage(x.error)}</p>` 87 kez, 6 farklı sınıf varyantıyla. Örnekler: `api-keys/components/delete-key-dialog.tsx`, `users/components/remove-user-dialog.tsx`, `collections/components/delete-document-dialog.tsx`. `ErrorState` sayfa düzeyinde; satır içi karşılığı yok.
   - (b) Onay diyaloğu: 25 dosya `AlertDialog`'u doğrudan kuruyor; "istek sürerken kapanmaz, kapanınca sıfırla, düz destructive buton, `isPending` etiketi" iskeleti en az 19 kez aynı. `delete-key-dialog.tsx:37-75` ile `remove-user-dialog.tsx:34-70` yalnızca metinde ayrışıyor. Kopya tarayıcısında aynı `AlertDialog*` import bloğu 14 dosyada çıkıyor.
   - (c) Sayfa başlığı: `PageHeader` dışında 18 elle `<h1>`. Giriş sayfaları `font-medium` (500) kullanıyor, DNA sayfa başlığı için 600 diyor: `auth/components/entry-notices.tsx:13,36,53,71,97`, `auth/components/entry-page.tsx:33`, `components/shared/route-states.tsx:18,28`. `assistant-wizard.tsx:227` ve `skill-editor.tsx:100` PageHeader sınıflarını elle kopyalıyor.
   - Düzeltme: `components/shared/inline-error.tsx` (`<InlineError error={m.error} />`) ve `components/shared/confirm-dialog.tsx` (title, description, confirmLabel, pendingLabel, `mutation`, `trigger`). `AlertDialog` içe aktarması yalnızca orada olsun. Giriş sayfaları için `PageHeader` ya da `AuthHeading` varyantı.

5. [ANAYASA §4.1 "lib/ … format.ts"; §4.2.7; docs/10 kural 7 "elle Intl yazılmaz"] Biçim ve tarih yardımcıları tekrar tanımlanmış; lib'deki karşılık kullanılmıyor:
   - Yüzde: 21 yerel tanım (`const pct` / `const percent`). Örnekler: `analytics/components/entity-explorer.tsx:23`, `quality-ring.tsx:11`, `voice-charts.tsx:13`, `quality-vs-feedback-chart.tsx:19`, `tenant-view.tsx:32`, `assistants/components/satisfaction.tsx:17`, `ops/components/assistant-health-overview.tsx:26`, `components/shared/assistant-health.tsx:38`, `routes/_app/analytics_.outcome.$kind.tsx:54`, `routes/_app/-analytics/assistant-view.tsx:38`. Bunlara ek olarak 21 satır içi `numberFormat({ style: "percent" … })` var ve basamak sayısı 0 ile 1 arasında tutarsız. `features/analytics/components/format.ts:8` zaten `pct` ve `seconds` tanımlıyor, ama aynı özelliğin 6 bileşeni yine yerel tanım yazıyor.
   - Saniye (`ms / 1000`): 11 tanım. Örnekler: `run-timeline.tsx:10`, `runs-list.tsx:18`, `call-metrics.tsx:17`, `voice-charts.tsx:14`, `assistant-health.tsx:40`, `assistant-health-overview.tsx:30`. Dakika:saniye saati 3 kez: `voice/components/batch-items.tsx:12`, `stt-panel.tsx:20`, `analytics/calls.ts:41`.
   - Yerel ISO tarih 5 kez: `lib/series.ts:5`, `analytics/range.ts:13`, `analytics/hooks/use-patterns.ts:13`, `tenant-view.tsx:38`, `assistant-view.tsx:44`.
   - Gün listesi: `tenant-view.tsx:35` ve `assistant-view.tsx:41` `days()` fonksiyonu, `lib/series.ts:35 daysBetween`'in birebir yeniden yazımı. Tam olarak "lib'de olup kullanılmayan" örneği.
   - Dosya indirme 3 kez: `analytics/components/format.ts:11`, `assistants/components/lifecycle/export-template.tsx:18-20`, `evaluations/components/case-editor.tsx:106-108`. Blob sesi çalma 2 kez: `voice/components/lexicon-panel.tsx:236-241`, `voice-library-panel.tsx:335-340`.
   - Limit biçimleme 2 kez, davranışı farklı: `tenant/limits.ts:26 formatLimit` ve `ops/components/limit-labels.ts:113 show`. Yalnızca ops'taki 0'ı "sınırsız" gösteriyor. İkisi de `lib/format.ts:43 formatBytes` varken baytı elle MB'a çeviriyor.
   - Düzeltme: `lib/format.ts`'ye `formatPercent(value | part, whole?)`, `formatSeconds(ms)`, `formatClock(s)` ekle; `lib/dates.ts` `toLocalIsoDate`; `lib/download.ts` `downloadBlob(name, blob)`. Yerel tanımlar silinsin; `analytics/components/format.ts` bileşen klasöründen çıksın.

**Orta**

6. [ANAYASA §4.2.10; §5 "yeni tür = yeni kayıt"] Durum ve ton tipleri çıplak `string`:
   - `StatusBadge` ton tipini dışa açmıyor (`components/shared/status-badge.tsx:7`). Bu yüzden `"success" | "warning" | "danger" | "neutral"` 17 kez yeniden bildirilmiş. Örnekler: `tenant/components/tenant-summary.tsx:8`, `tasks/components/task-parts.tsx:24`, `evaluations/components/eval-panel.tsx:22`, `run-results.tsx:14`, `webhooks/components/webhooks-panel.tsx:33`, `analytics/runs.ts:4`, `ops/status.ts:4`, `collections/status.ts:4`, `lib/sso.ts:6`, `lib/answer-format.ts:17`.
   - Üretilmiş union varken `Record<string, …>` anahtarlı durum haritaları: `RUN_STATUS` (`task-parts.tsx:24`), `eval-panel.tsx:22`, `run-results.tsx:14`, `webhooks-panel.tsx:33`, `analytics/runs.ts:4`.
   - `status: string` prop: `api-keys/components/key-status.tsx:5`, `task-parts.tsx:32`, `voice/components/batch-status.tsx:24`, `voice/hooks/use-batches.ts:17` (`as BatchStatus` dönüştürmesiyle).
   - "Sürüyor" kümesi görevlerde üç farklı tanımla: `tasks/hooks.ts:37` `new Set(["queued","running"])` (`Set<string>`), `tasks/hooks.ts:68` satır içi, `tasks/components/task-detail.tsx:186` (`requires_action` dahil).
   - Düzeltme: `export type StatusTone = keyof typeof TONES`. Haritalar `Record<Type["status"], …>` ve `satisfies` ile tiplensin. Her özellikte tek `isLive(status)` yüklemi `status.ts`'de olsun.

7. [ANAYASA §4.2.3 "sihirli değer yok, sabitler adlandırılır"] Zamanlama sabitleri dağınık ve çelişkili:
   - `ACTIVE_POLL_MS` iki kez, iki farklı değerle: `collections/api.ts:28` = 2000, `evaluations/api.ts:7` = 3000.
   - 16 `refetchInterval` literali (2000, 3000, 5000, 10_000, 15_000, 30_000, 60_000). Örnekler: `tasks/hooks.ts:43,57,59,68,76`, `ops/api.ts:132`, `approvals/api.ts:15`, `overview/api.ts:9`, `lib/chat/hooks.ts:146`, `voice/hooks/use-batches.ts:30`.
   - 39 `staleTime` literali: `60_000` yaklaşık 15, `5 * 60_000` yaklaşık 13 kez.
   - `DAY_MS` 3 kez: `collections/components/trash-panel.tsx:29`, `assistants/components/template-picker.tsx:24`, `conversations/grouping.ts:21`.
   - Kopyalandı geri bildirimi `copy-button.tsx:18` (2000) ve diğer `setTimeout` gecikmeleri (`settings.tsx:100` 1600, `consent-page.tsx:263` 1200, `entry-notices.tsx:92` 800, `use-voice.ts:21` 400) adsız.
   - Düzeltme: `lib/query-timing.ts`, örneğin `POLL = { active: 2_000, running: 5_000, slow: 30_000 }`, `STALE = { short: 60_000, catalog: 5 * 60_000, immutable: Infinity }`, `DAY_MS`. Özellikler buradan alsın.

8. [ANAYASA §4.2.3, §4.2.7] Aynı sabitin birden çok tanımı:
   - Yerleşik asistan listesi iki kez: `analytics/components/format.ts:4-7` ve `routes/_app/analytics_.runs.index.tsx:31-34`. `"general-assistant"` / `"document-assistant"` slug'ları 10 yerde literal.
   - Varsayılan ses `"varsayilan"` 4 kez: `assistants/schemas.ts:156`, `assistants/components/wizard/voice-channel.tsx:59`, `voice/components/tts-panel.tsx:34`, `voice/components/lexicon-panel.tsx:234`. Backend'de `DEFAULT_VOICE` adıyla var.
   - Varsayılan aralık `"30d"` 8 kez, `DEFAULT_RANGE` yok. Örnekler: `routes/_app/analytics.tsx:46`, `analytics_.calls.index.tsx:56`, `routes/_app/index.tsx:47-48`.
   - `INSTRUCTIONS_MAX = 4000` iki kez: `tenant/components/general-assistant-settings.tsx:18`, `agent-instructions-settings.tsx:16`. `NOTE_MAX = 500` iki kez: `assistants/components/lifecycle/publish-dialog.tsx:29`, `skills/components/skill-editor/lifecycle.tsx:26`. 16 kHz iki adla: `lib/voice-call/transport.ts:17 MIC_RATE`, `voice/wav.ts:6 STT_SAMPLE_RATE`.
   - `ACCESS_LABEL` iki kez + bir benzeri: `assistants/components/assistants-list.tsx:22`, `collections/components/collection-card.tsx:12`, `users/components/user-resources.tsx:17`.
   - Tek dosya içinde tekrar: `assistants/schemas.ts:17,23,40` ad `max(80)` ×3; `18,32,42` koleksiyon `max(20)` ×3; `27,41` açıklama `max(500)` ×2.
   - Sayı gömülü çeviri metni 71 kez. Örnek `access/schemas.ts:22` `.max(DISPLAY_NAME_MAX, k("Ad en çok 80 karakter olabilir."))`: sabit değişirse metin yalan söyler.
   - Kısıt etiket kataloğu iki kez: `tenant/limits.ts:10-24` ve `ops/components/limit-labels.ts`. Aynı anahtarlar, ayrı etiket ve birim tabloları.
   - Düzeltme: `lib/builtin-assistants.ts`, `lib/voice.ts` (`DEFAULT_VOICE`), `features/analytics/range.ts` `DEFAULT_RANGE`, `lib/limits/labels.ts` (etiket + birim + tek biçimleyici). Şema alanları dosya başında adlandırılmış parça olsun (`const nameField = …`). Mesajlar `k("En fazla {{max}} karakter.")` ve parametreyle.

9. [ANAYASA §4.2.7; §4.2.1] Depolama erişimi dört kez elle sarmalanmış, anahtar biçimi tutarsız:
   - `try { localStorage… } catch` sarmalayıcısı 4 kez: `app/theme-provider.tsx:57-71`, `lib/i18n.ts:21-27`, `auth/components/login-form.tsx:15-21,36-40`, `onboarding/hooks/use-onboarding-dismissed.ts:9-27`. sessionStorage için `lib/session-state.ts` var.
   - Anahtarlar 4 biçimde: `"theme"` (öneksiz), `"hisar.lang"`, `"hisar.login-email"`, `"hisar:onboarding-gizli:<id>"` (iki nokta ayıracı ve Türkçe).
   - Düzeltme: `lib/storage.ts` (`readLocal` / `writeLocal`) ve tek `STORAGE_KEYS` kaydı (`hisar.<alan>.<ad>`, İngilizce). Önceki denetimdeki 13. bulgu (oturum anahtarları) ile birlikte ele alınabilir.

10. [ANAYASA §4.2.7; §4.1.1] Aynı özellik içinde büyük kopya: `features/analytics/components/tenant-view.tsx` (391 satır) ve `routes/_app/-analytics/assistant-view.tsx` (358 satır).
   - Kanıt: 146 normalize satır eşleşiyor (oran 0,39). İkisinde de yerel `percent`, `days`, `peak` saat aralığı ve KPI satırları var (`31↔37` 12 satır, `178↔165` 14, `228↔216` 11, `355↔280` 10).
   - İki dosya da 400 satır sınırına yakın.
   - Düzeltme: ortak gövde `features/analytics/components/kit/`'e alınsın; kiracı ve asistan görünümü yalnızca veri kaynağıyla ayrışsın.

11. [ANAYASA §4.2.7; DNA › Grafikler "eksenler muted-foreground, ızgara border"] Grafik stili merkezi değil.
   - `features/analytics/components/overview/charts.tsx:23` `AXIS` sabiti var, ama `tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}` 9 kez satır içi: `usage-trend-chart.tsx:55,62`, `voice-charts.tsx:137,143`, `quality-vs-feedback-chart.tsx:121,129,138`, `analytics_.outcome.$kind.tsx:253,260`.
   - Tooltip `contentStyle` 2 kez: `entity-explorer.tsx:221`, `quality-vs-feedback-chart.tsx:144`.
   - Düzeltme: recharts kullanan 8 dosya tek `kit/chart-theme.ts`'ten (`AXIS_TICK`, `GRID`, `TOOLTIP_STYLE`, `CHART_PALETTE`) alsın.

**Düşük**

12. [ANAYASA §4.1 özellik düzeni; §4.2.1 "ad anlatır"] Adlandırma ve düzen tutarsız:
   - `*-dialog.tsx` dosyası `*Button` dışa aktarıyor: `api-keys/components/delete-key-dialog.tsx` → `DeleteKeyButton`, `users/components/remove-user-dialog.tsx`, `edit-user-dialog.tsx`, `collections/components/delete-document-dialog.tsx`. Başka uyumsuzluklar: `voice/components/consent-link-dialog.tsx` → `LinkDialog`, `assistants/components/access-panel.tsx` → `AccessButton`, `playground.tsx` → `AssistantMode`, `wizard/connections.tsx` → `McpPicker`.
   - `*FormView` son eki: `voice/components/batch-form.tsx`, `voice-profile-form.tsx`. Aynı rol için Card / Section / Strip / Panel / Banner eşanlamlıları.
   - Aynı şema farklı takma adlarla: `McpConnection` / `McpConnectionChoice` (`mcp/types.ts:4`, `assistants/api.ts:177`); `Collection` / `CollectionChoice`; `TenantGroup` / `GroupChoice`; `AssistantHealthReport` / `OpsTenantAssistantHealth`.
   - Şema dosyası adı 4 biçimde: `schemas.ts`, `skills/schema.ts`, `tenant/sso-schema.ts`, `guardrails/form.ts`. `hooks.ts` ve `hooks/` karışık (7 / 15). `types.ts` olmayan 7 özellikte tipler `api.ts`'de. `features/analytics/components/format.ts` bileşen değil.
   - Mutasyon fiilleri karışık: `save` 18, `update` 11, `set` 13.
   - Düzeltme: aşağıdaki S12–S13 kurallarıyla tek kalıp: `schemas.ts`, `types.ts`, `hooks/use-<alan>.ts`, dosya adı = ana bileşen.

13. [ANAYASA §4.2.1] Önceki denetimde olmayan Türkçe kod değerleri:
   - Ön yüz kaynaklı: `analytics/metrics.ts:19` `OTHER_MODEL_KEY = "_diger"`; React key `"varsayilan"` (`tenant/components/general-assistant-settings.tsx:28`, `publish-rules-settings.tsx:45`, `agent-instructions-settings.tsx:26`, `skills/components/skill-editor/versions.tsx:117`).
   - Backend sözleşmesi kaynaklı (kök neden backend'de, ayrı ele alınmalı): koruma kuralı türü `"kelime" | "kalip"` (`api-types.gen.ts:7196`), merkezi sözlük alanları `kisaltma`, `kurum` … (`ops/components/central-lexicon-panel.tsx:23-31`), ses kimliği `"varsayilan"`, hesap bağlama dönüş sorgusu `hesap` / `kod` (`lib/account-link/api.ts:5`).

14. [ANAYASA §4.2.8 ölü kod yok] Kullanılmayan dışa aktarımlar: `lib/groups.ts:24 groupAncestors` (hiç kullanılmıyor), `lib/voice-call/transport.ts:21 CLOSE_CODES` (hiç kullanılmıyor), `lib/series.ts:17 bucket` (yalnızca test).
   - Düzeltme: sil ya da kullan.

15. [docs/design-dna.md › Renk] Token dışı renkler:
   - Avatar tonları gömülü hex (`assistant-avatar.tsx:40-43`); DNA'da avatar paleti yok.
   - `app/app-shell.tsx:72` `drop-shadow-[0_4px_12px_rgb(16_91_255/0.4)]`, `ops/components/tools-panel.tsx:40` `text-neutral-500`.
   - Düzeltme: avatar tonları `index.css`'e (`--avatar-navy-from` …) ya da DNA'ya bilinçli istisna olarak yazılsın. Gölge `--shadow-*`'tan, gri `text-muted-foreground`'dan gelsin.

STANDART ÖNERİSİ (yeni kütüphane yok; denetim `architecture.test.ts` regex taramasıyla ya da kurulu eslint 10 / typescript-eslint 8 çekirdek kurallarıyla; mevcut ihlaller taban listesine, liste yalnızca küçülür):

| No | Kural | Otomatik denetim |
|---|---|---|
| S1 | Yazı boyutu yalnızca tema tokeninden (`text-xs/sm/base/lg…`, yeni `text-label`). `text-\[\d` yasak; hariç `components/ui`, `features/landing` | architecture.test: dosya içeriğinde `/\btext-\[\d/`; ya da eslint `no-restricted-syntax` ile `Literal[value=/text-\[\d/]`, `TemplateElement` |
| S2 | Renk literali (`#hex`, `rgb(`, `oklch(`, `hsl(`) yalnızca `index.css`, `landing.css` ve izinli logo dosyalarında | architecture.test regex + izin listesi |
| S3 | Ham Tailwind paleti (`(text\|bg\|border\|ring\|fill\|stroke)-(white\|black\|<renk>-\d+)`) yalnızca izin listesinde (üretilmiş görsel üstü) | architecture.test regex |
| S4 | Satır içi hata yalnızca `InlineError`: `role="alert"` `components/shared` dışında yasak | architecture.test regex |
| S5 | `@/components/ui/alert-dialog` yalnızca `components/shared/confirm-dialog.tsx` (+ `unsaved-guard`). `@/components/ui/sheet` yalnızca `side-panel` ve izinli playground | eslint `no-restricted-imports` + `overrides`; ya da mevcut "motion yalnızca karşılama" testinin kopyası |
| S6 | `style: "percent"`, `new Intl.`, `toLocale…(`, `"tr-TR"`, `/ 1000`, `URL.createObjectURL(new Blob` yalnızca `lib/format.ts`, `lib/dates.ts`, `lib/download.ts` | architecture.test regex |
| S7 | `refetchInterval` / `staleTime` / `setTimeout` / `setInterval` değeri sayı literali olamaz; `lib/query-timing.ts`'ten | architecture.test: `/(refetchInterval\|staleTime)\s*:\s*[\d(]/` ve `/set(Timeout\|Interval)\([^)]*,\s*\d/`. Alternatif: `@typescript-eslint/no-magic-numbers` (kurulu), yalnızca `**/api.ts`, `**/hooks*.ts` için |
| S8 | `localStorage` / `sessionStorage` yalnızca `lib/storage.ts` ve `lib/session-state.ts`; anahtar `STORAGE_KEYS`'ten, biçim `^hisar\.[a-z0-9.-]+$` | architecture.test regex + `STORAGE_KEYS` değerleri için birim test |
| S9 | Durum, etiket ve ton haritası `Record<string,` olamaz; anahtar üretilmiş union ya da `as const` kaynağından. `StatusTone` tek tanım | architecture.test: `/const [A-Z_]*(STATUS\|LABELS?\|TONES?\|KINDS?\|VERDICT\|DELIVERY\|FINISHES)[A-Z_]*\s*:\s*Record<string,/` ve `/"success" \| "warning"/` yalnızca `status-badge.tsx` |
| S10 | `status` / `state` / `kind` / `tone` / `role` alanı ve prop'u çıplak `string` olamaz | architecture.test: `/\b(status\|state\|kind\|tone\|role)\??:\s*string\b/` (`*.gen.ts` hariç) |
| S11 | Kısıt kaynaklı sınır `useTenantLimits()` ile şema fabrikasına girer; doğrulama mesajında sayı gömülmez (`{{max}}`) | architecture.test: `k("…(en çok\|en fazla\|en az) \d…")` yasak. Kısıt anahtarının okunması: `lib/tenant-limits`'te anahtar listesi ve inceleme kapısı (tam otomasyon için anayasa boşluğu, TL kararı) |
| S12 | Tek bileşen dışa aktaran `.tsx` dosyasının ana dışa aktarımı = dosya adının PascalCase'i. Çok bileşenli dosyalar için ad kalıbı izin listesi (`parts`, `sections`, `fields`) | architecture.test: kebab → Pascal karşılaştırması (scratchpad `names.py` mantığı) |
| S13 | `features/<x>/` kökünde izinli adlar: `api.ts`, `hooks.ts` \| `hooks/use-*.ts`, `schemas.ts`, `types.ts`, `components/` ve alan modülleri. `schema.ts`, `*-schema.ts`, `form.ts` (zod) yasak. `components/` altında bileşen olmayan `.ts` yasak | architecture.test: dosya adı listesi |
| S14 | Sorgu anahtarı yalnızca `<alan>Keys` fabrikasında; `queryKey: [` satır içi yasak | architecture.test: `queryKey:\s*\[` (fabrika tanımı dışında) |
| S15 | JSON / katalogdan gelen anahtarlı haritalar `Record<(typeof x)[number], …>` ile | tsc (strict) kendiliğinden yakalar; kural belgeye (docs/10) yazılır |
| S16 | `lib/` ve `components/shared` dışa aktarımı üretim kodunda en az bir kez kullanılır | architecture.test (scratchpad `unused.py` mantığı, yalnızca bu iki klasör). Tüm depo için `knip`: yığında yok, **TL kararı** |
| S17 | Kopya kod eşiği | Kendi basit taramamız mümkün (scratchpad `dup.py`); `jscpd` yığında yok, **TL kararı** |

ÖNERİLER (karar etkilemez):
- Kök neden önerisi: `api.get<T>(path: string)` yanıt tipini serbest bırakıyor; elle tip yazımının (önceki denetim 1. bulgu, bu turda 16 satır içi tip) kapısı bu. `api-types.gen.ts`'deki `paths` tipiyle `api.get<P extends keyof paths>(path: P)` imzası kendi kodumuzla yazılabilir. `openapi-fetch` yığında yok, **TL kararı**.
- Zod sınırları OpenAPI'deki 151 `maxLength` ile elle senkron tutuluyor. Avatar testindeki gibi bir sözleşme testi (zod `.max` ↔ `openapi.json` `maxLength`) kaymayı yakalar. Şemadan zod üreten araç yığında yok, **TL kararı**.
- `components/shared/chat/chat-conversation.tsx:24` `HISTORY_MAX = 20 // sunucu sınırı`: sunucu sabitinin kopyası. Kaynağı OpenAPI'de görünmüyor; backend denetiminde doğrulanmalı.
- Gözlem listesi (şu an 2 kopya, üçlü kuralı henüz tetiklenmedi): sözlük satırı ve formu (ops ↔ voice), kalıcı silme (asistan ↔ koleksiyon), sürüm listesi ve yayın diyaloğu (asistan ↔ skill). Üçüncü kullanım gelince `components/shared/lifecycle/`'e alınmalı.
- `overview/components/today-strip.tsx:51-59` günleri UTC'yle, geri kalan analitik ise yerel tarihle sayıyor. Belgeli, ama Türkiye saatiyle 00:00–03:00 arasında "bugün" iki ekranda farklı gün olur.
- `lib/currency.tsx:6` ve `lib/format.ts:29` varsayılan para birimini (`"TRY"`) iki kez tanımlıyor.

Kaynak doğrulaması: Tailwind v4'te `@theme` içinde `--text-*` ad alanının yazı boyutu sınıfı ürettiği Tailwind v4 tema değişkenleri belgesine dayanıyor; projede `tailwindcss ^4` kurulu (`frontend/package.json:41`). eslint `no-restricted-syntax` ve `no-restricted-imports` çekirdek kurallar; `@typescript-eslint/no-magic-numbers` kurulu `typescript-eslint ^8`'de var.

Ölçüm betikleri (salt okur, depo dışında):
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/dup.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/magic.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/names.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/unused.py
- /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/layout.py

İlgili dosyalar (mutlak yol):
- /Users/salihyakici/Documents/hisar/frontend/src/components/shared/assistant-avatar.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/lib/avatar-presets.json
- /Users/salihyakici/Documents/hisar/frontend/src/features/assistants/schemas.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/skills/schema.ts
- /Users/salihyakici/Documents/hisar/frontend/src/lib/tenant-limits/hooks.ts
- /Users/salihyakici/Documents/hisar/frontend/src/index.css
- /Users/salihyakici/Documents/hisar/frontend/src/features/landing/components/hero/landing.css
- /Users/salihyakici/Documents/hisar/frontend/src/components/shared/status-badge.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/lib/format.ts
- /Users/salihyakici/Documents/hisar/frontend/src/lib/series.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/analytics/components/format.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/analytics/components/tenant-view.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/routes/_app/-analytics/assistant-view.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/features/collections/api.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/evaluations/api.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/tasks/hooks.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/tenant/limits.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/ops/components/limit-labels.ts
- /Users/salihyakici/Documents/hisar/frontend/src/features/api-keys/components/delete-key-dialog.tsx
- /Users/salihyakici/Documents/hisar/frontend/src/lib/session-state.ts
- /Users/salihyakici/Documents/hisar/frontend/src/architecture.test.ts
- /Users/salihyakici/Documents/hisar/frontend/eslint.config.js
- /Users/salihyakici/Documents/hisar/infra/limits.toml
