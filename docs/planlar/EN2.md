# EN2 — Ön yüzde üretilen değer kümesine bağlı her tüketici tek desende: yeni değer yalnızca harita satırı ister, bütünlük derleyicide kalır

**Durum: sürüm 2 (2026-11-24). TL onaylı ("Hepsi onay (Önerilen)", K1–K8); denetmen tasarım kapısı (2. tur) bekliyor.**
- Sürüm 1 @ d7c21b5c UYGUN DEĞİL (`docs/denetim/2026-11-24-en2-tasarim.md`). Dört bulgu ve iki öneri işlendi (§ "Şart →
  madde (sürüm 1 kaydı)").
- TL kararı (2026-11-24): "Kapsamı genişlet (Önerilen)". Form `z.enum` listeleri, dar parametre tipleri ve üretilen
  değerle indekslenen `as const` haritalar kapsama girer. Sürüm 1'deki K5'in öncülü ("E yeni değerde kırılmaz")
  ölçümle düştü; K5 kapandı.

TL onayı: —.

**Kaynak / TL isteği (aynen):**
- "frontend-engineer bunu da yap": denetmen önerisi "ön yüzde üretilen enum'u anahtar alan eşlemeleri tek bir desene
  bağlansın" (`docs/denetim/2026-11-24-ek2-anayasa-incelemesi-2.md` öneri 1, `-3.md` öneri 2, `-4.md` öneri 3).
- TL (2026-11-24): "Kapsamı genişlet (Önerilen)".
- Hedef ADR-098 ek 2 düzeltme 2'nin geri dönüş koşulu: "ön yüzde üretilen enum'a anahtarlı eşlemeler tek bir desene
  bağlanır ve yeni değer derlemeyi kırmadan eklenebilir hâle gelirse kalem listeden çıkar".

**Boyut:** büyük.
- Ön yüzde yaklaşık 70 dosya, altı özellik grubu commit'i.
- Bir yardımcı (`enumMap`) ve bir kod standardı kuralı (S18: ekleme denemesi ve bekleyen raporu).
- Bir planlayıcı aracı (kaldırma denemesi), üretici bayrağı ve CI satırı.
- İki anayasa adımı (7a, 7b).
- Arka uç, göç, sözleşme ve dış API değişikliği yok.

**Sıra ve çakışma:**
- ADR-098 ek 2 zinciri (79f83b1c … 4a13a6f3) kapandı. Bu plan ek 2'nin geri dönüş koşulunu uygular.
- DZ5 adım 5 (5854b08b) S9'u, `satisfies Record<…>`'i ve `lib/lookup`'ı getirdi. S9 metni 7a'da değişir.
- Açık ön yüz planı yok.
- Aşama boyunca `frontend/src/lib/*.gen.ts`'e ve aşağıdaki dosyalara başka iş dokunmamalı.
- **Ara önlem (denetmen önerisi 1, K6):** EN2 kapanana kadar enum değeri **ekleyen ya da kaldıran** her plan TL'ye
  sorulur. Yönetici bunu görev özetlerinde yazar.

## Bugün (ölçüldü)

### Yöntem: tür denetleyicili ekleme / kaldırma denemesi

Ölçüm oturum geçici dizininde, ön yüz kopyasında yapıldı. Kopyada `src` ve `tsconfig*` var, `node_modules`
bağlantılı, `tsBuildInfoFile` kopyanın içine yönlendirildi. Değişmemiş kopyada `npx tsc -b --noEmit` çıkış kodu 0,
süre ≈ 13 sn (TS 6.0.3).

İki `*.gen.ts`'te değişen yerler:
- her çok değerli dize birleşimi: api 115, ops 22;
- tek değerli **adlı** şemalar (`schemas` altında `Ad: "x";`).

Koşular:
- **Ekleme (tek tip):** her birleşime aynı `"zz__"` değeri eklendi (denetmenin yöntemi; aynı sunucu enum'unun satır
  içi kopyaları birlikte değişir).
- **Ekleme (atıf için):** her birleşime `"zz__L<satır>"` eklendi. Hata iletisindeki etiketten hangi şemanın kırdığı
  okundu.
- **Kaldırma:** iki koşu. Önce her birleşimin ilk değeri, sonra son değeri çıkarıldı.

| Koşu | `error TS` satırı | Dosya | Baskın kodlar |
|---|---|---|---|
| Ekleme, tek tip | 119 | 39 | TS2741 (Record), TS2322 (form / dar alan), TS7053 (`as const` indeksleme), TS2345 (dar parametre) |
| Kaldırma, ilk değer | 359 | 94 | TS2367 (169), TS2322 (100), TS2353 (41), TS2345 (32), TS7053 (8), TS2678 (4) |
| Kaldırma, son değer | 273 | 77 | TS2367 (115), TS2322 (78), TS2353 (41), TS2345 (27), TS7053 (8), TS2678 (4) |

Denetmenin koşusu 98 satır / 36 dosya buldu. Fark tek değerli adlı şemalardan ve satır içi birleşimlerden geliyor.
Sayılar alt sınırdır: bir yer düzeltilince arkasındaki ikinci hata görünebilir. Bu yüzden son ölçüt sayı değil, S18a
denemesinin sıfır ihlali (Tasarım).

**B1 (sürüm 1 bulgusu, genişledi):** ekleme yönünde de kural yolu yok. Kırılan yerlerin çoğu `Record` değil (aşağıdaki
B–E). Kaldırmada kaynak önce davranırsa harita dışındaki değişmez başvurular kırılıyor: karşılaştırma `TS2367`, `switch`
`case` `TS2678`, değişmez atama `TS2322`.

### Envanter (ekleme denemesinin kırdığı her yer + aynı türden kırılmayan kopyalar)

Sütunlar: yer (`src/` altında, satır), kırılma kodu, kaynak üretilen küme → kullanılacak `<ad>Values` dizisi.

**A. `Record` / `satisfies Record` haritaları (TS2741 / TS1360) — 20 harita + 1 test fikstürü**

| # | Yer | Harita | Küme → dizi |
|---|---|---|---|
| A1 | `components/shared/wait-phrases/wait-phrase-row.tsx:18` | `WAIT_KIND_LABELS` | `WaitKind` → `waitKindValues` |
| A2 | `components/shared/chat/action-approval.tsx:189` | `note` | `ActionOutcome` ∪ yerel 4 durum → `actionOutcomeValues` + yerel `as const` |
| A3 | `features/tenant/components/tenant-summary.tsx:9` | `STATUS` | `TenantStatus` → `tenantStatusValues` |
| A4 | `features/webhooks/components/webhooks-panel.tsx:32` | `EVENT_LABEL` | `WebhookIn.events` → `webhookInEventsValues` |
| A5, A6 | `features/approvals/components/approvals-panel.tsx:22`, `:33` | `KINDS`, `STATUSES` | `ChangeKind`, `ChangeStatus` |
| A7 | `features/sandbox/components/bulk-domains-dialog.tsx:25` | `REASONS` | `skippedDomainOutReasonValues` |
| A8–A10 | `features/mcp/tool-rule-labels.ts:7`, `:14`, `:29` | `EFFECTS`, `OPS`, `CHANNELS` | `toolRuleInEffectValues`, `toolRuleConditionIOOpValues`, `toolRuleInChannelsValues` |
| A11 | `features/mcp/components/api-connection/auth-fields.tsx:10` | `AUTHS` | `apiConnectInAuthValues` |
| A12 | `features/mcp/components/api-connection/operation-picker.tsx:8` | `KINDS` | `operationKindValues` |
| A13, A14 | `features/mcp/connection-status.ts:7`, `:13` | `STATUS`, `PROVISION` (alt küme `Exclude<…,"ready">`) | `connectionStatusValues`, `provisionStatusValues` |
| A15 | `features/tasks/components/task-parts.tsx:35` (+ `:39` TS7053) | `RUN_STATUS` | `agentRunStatusValues` |
| A16 | `features/users/components/user-resources.tsx:9` | `KIND` | `resourceAccessOutKindValues` |
| A17 | `features/ops/components/central-lexicon-panel.tsx:24` | `DOMAIN_LABELS` | `opsCentralLexiconOutDomainValues` |
| A18 | `features/assistants/components/dependency-issues-parts.tsx:25` | `STEP` (`Partial`, ama 13 değerin 13'ü var) | `issueKindValues` |
| A19 | `features/evaluations/components/eval-panel.tsx:30` (+ `:183`, `:256` TS7053) | `STATUS` | `runStatusValues` |
| A20 | `features/skills/components/skill-editor/skill-lifecycle-strip.tsx:169` | `labels` | `scanWarningOutRuleValues` |
| A21 | `features/users/components/users-panel.test.tsx:40` (test) | `PERMS` | `roleValues` |

**B. Üretilen değerle indekslenen `as const` / satır içi haritalar (TS7053 / TS2339) — 9 harita**

| # | Tanım | Kırılan yer | Küme |
|---|---|---|---|
| B1 | `features/auth/components/user-menu.tsx:18` `ROLE_LABEL` | `:39` | `roleValues` |
| B2 | `features/guardrails/schemas.ts:5` `ACTION_LABELS` | `guardrails-panel/controls-parts.tsx:31` | guardrail `action` dizisi |
| B3 | `features/ops/components/template-detail.tsx:20` `ACTIONS` | `:195` | ops `OpsTemplateEventOut.action` dizisi |
| B4 | `features/ops/components/templates-panel.tsx:15` `TEMPLATE_STATUS` | `templates-panel.tsx:79`, `template-detail.tsx:47` | ops şablon `status` dizisi |
| B5 | `lib/sso.ts:20` `SSO_PROVIDERS` | `tenant/components/sso-wizard/summary-parts.tsx:20` | `ssoConfigOutProviderValues` |
| B6 | `features/tasks/components/task-trigger-section.tsx:21` satır içi `{…}[task.trigger]` | aynı yer (TS2339) | `TaskOut.trigger` dizisi |
| B7 | `lib/access-labels.ts:4` `ACCESS_LABEL` | `users/components/user-resources.tsx:68` | `resourceAccessOutLevelValues` |
| B8 | `features/analytics/components/call-detail.tsx:26` `RESULT_TONE` | `:179` | `CheckOut.result` dizisi |
| B9 | `features/analytics/calls.ts:17` `CHECK_RESULTS: Record<string, string>` | kırılmaz, yeni değerde `undefined` | aynı küme (sessiz; B8 ile birlikte) |

**C. Form `z.enum` ve form alanı atamaları (TS2322 / TS2719)**

| Liste (tanım) | Kırılan yer | Dizi |
|---|---|---|
| `features/assistants/schemas.ts:100` `retrieval_mode`, `:131` `api_write`, `:144` `output_format` | `assistants/wizard-values.ts:33,34,59,70,77`; `assistants/components/assistant-wizard.tsx:113` | `retrievalModeValues`, `definitionIOApi_writeValues`, `definitionIOOutput_formatValues` |
| `features/tasks/schemas.ts:38` `notify` | `tasks/components/task-form.tsx:46` | `taskInNotifyValues` |
| `features/tenant/schemas.ts:17-18` `protocol`, `provider` | `tenant/components/sso-wizard/connection-form.tsx:27-28` | `ssoConfigOutProtocolValues`, `ssoConfigOutProviderValues` |
| `features/users/schemas.ts:9` `roleField` | `users/components/edit-user-dialog.tsx:49` | `roleValues` |
| `features/skills/schemas.ts:42` `kind` | `skills/components/skill-editor.tsx:35` | `skillKindValues` |
| `features/mcp/schemas.ts:35` `MCP_AUTHS`, `:37` `IDENTITY_MODES`, `:100` `API_AUTHS` (alt küme) | `mcp/components/mcp-panel/connect-form.tsx:29`, `api-connection/credentials-parts.tsx:33` | `mcpConnectInAuthValues`, `identityModeValues`, `apiConnectInAuthValues` süzgeçli |
| `features/ops/schemas.ts:122` `CENTRAL_DOMAINS` | `ops/components/central-lexicon-panel.tsx:152` | `opsCentralLexiconInDomainValues` |
| ops şablon `audience` form tipi | `ops/components/template-detail.tsx:112,161` | ops `audience` dizisi |
| `features/voice/schemas.ts:18` `kind` | kırılmaz (sessiz) | `lexiconKindValues` |
| `components/shared/chat/answer-feedback.tsx:15` `REASON_VALUES` | kırılmaz (sessiz) | `feedbackInReasonAnyOf0Values` |

**D. Dar parametre / yerel tip (TS2345 / TS2322)**

| Yer | Dar tip | Yeni tip |
|---|---|---|
| `components/shared/chat/chat-conversation.tsx:184-186` | `Map<string, "approved" \| "rejected" \| "failed">` | `ActionOutcome` |
| `features/mcp/components/api-connect-form.tsx:263`, `api-connection/credentials-parts.tsx:65`, `mcp-panel/credentials-form.tsx:23,38` | form alanı tipi (C'deki listeler) | C ile birlikte düzelir |
| `features/sandbox/components/sandbox-domains-panel.tsx:61` (`DomainLists` `mode: "allowlist" \| "open"`, `:76`) | yerel birleşim | `InternetMode` |
| `features/skills/components/skills-panel.tsx:34-41` (`SkillItem.kind: "task" \| "format"`) → `:54,66` | yerel birleşim | `SkillKind` |
| `features/voice/types.ts:24` `BatchStatus` (elle kopya) → `voice/hooks/use-batches.ts:25,31`, `components/batches-panel.tsx:77`, `batch-detail-panel.tsx:75` | elle kopya | üretilen `BatchStatus` |

**E. Elle yazılmış değer kümesi kopyaları (ekleme denemesinde kırılmaz, yeni değer sessizce düşer).** TL kararı gereği
kapsamda; hepsi üretilen dizi ya da takma ada geçer.
- Tipler: `features/collections/types.ts:10` `DocumentStatus` (+ `collections/status.ts:6` `STATUS`),
  `features/ops/types.ts:7` `TenantStatus` (+ `ops/status.ts:5`), `features/voice/types.ts:33` `VoiceStatus`
  (+ `voice-library-panel.tsx:34`), `features/voice/types.ts:25` `Sentiment` (+ `batch-status-parts.tsx:19`),
  `features/mcp/components/mcp-panel/identity-fields.tsx:7` `IdentityMode` (+ `:39`).
- Değer listeleri: `features/webhooks/api.ts:11` `WEBHOOK_EVENTS`.
- URL arama parametresi listeleri: `routes/_app/skills/index.tsx:17,19`, `routes/ops/tenants/index.tsx:8`,
  `routes/_app/-analytics/calls-list-page.tsx:28,29,32`, `routes/_app/voice_.batches.$batchId.tsx:14`.
- Yöntem: `git grep` ile bulunan değişmez listelerin değer kümesi, üretilen dizilerle küme eşitliği ya da alt kümesi
  olarak karşılaştırıldı.
- Bilinçli alt kümeler (Tasarım › Alt küme): `features/analytics/overview.ts:8` (kanallar),
  `features/mcp/components/api-connection/manual-operations.tsx:13` (HTTP yöntemleri),
  `routes/_app/-analytics/outcome-page.tsx:26` (sonuçlar), `features/mcp/schemas.ts:100` `API_AUTHS`.

**F. Yedekli arama (`lookup(…) ?? …`) — 2.** `features/webhooks/components/webhooks-panel.tsx:275` (`DELIVERY`,
`d.status`: `DeliveryStatus`) ve `features/ops/components/prices-panel.tsx:90` (`KIND`, `price.kind`: ops `ModelKind`).

**Kapsam dışı (gerekçeli):**
- `lib/models/hooks.ts:8` `useModelNames(): Partial<Record<…>>`: veriden kurulan dönüş tipi, kırılmaz.
- `lib/i18n.ts:10` `LANGUAGES`: arayüz dil kümesi bir ürün kararı. Çeviri dosyası olmadan yeni dil desteklenemez,
  `lang` sorgu parametresiyle eşitliği tesadüf.
- `voice/types.ts:19` `DetectOrigin`: üretilen karşılığı yok.
- `lib/sso.ts:5` `SsoStatus`: üretilen `SsoStatus`'tan türetilmiş görünüm kümesi.
- `string` anahtarlı 15 `lookup` çağrısı (docs/10 S9 "serbest anahtar").

**Kaldırma yönü:** kaldırmada kırılan yerler değerden değere değişir. Bu yüzden toplu liste yerine plan zamanında
ölçülür (Tasarım › Kaldırma denemesi aracı). Örnek ölçüm: `Role`'den `member`, `RetrievalMode`'dan `routed`
çıkarılınca harita satırları kırılmadı, 14 değişmez başvuru kırıldı:
- `features/users/roles.ts:10`
- `features/assistants/retrieval.ts:12,18`
- `features/users/components/invite-user-dialog.tsx:49`
- `routes/ops/templates/$slug.tsx:11`
- 8 test dosyası

### İlgili mekanizmalar

- Üretici: `frontend/package.json` `gen:api` → `npx -y openapi-typescript@7.13.0` (bayraksız; üretilen dosya yalnızca
  tip içerir).
- CI: `.github/workflows/ci.yml:126-127` aynı iki komut, ardından `git diff --exit-code`. `frontend-gates` aynı
  komutları yazar.
- Kural altyapısı:
  - `src/test/rules/scan.ts`: `ts.createSourceFile`; `*.gen.ts`, test dosyaları, `test/` ve `baselines/` hariç.
  - `src/test/rules/style.ts::stringKeyedStatusMaps` (S9).
  - Taban `src/baselines/check.ts`, tam eşitlik (§15).
- docs/10 › Kod standardı: S9 satırı "Durum haritası `{…} satisfies Record<Tip["status"], …>` … `as const` +
  `lib/lookup`".
- Çeviri: satırlar `k("…")` / `t("…")`; `src/i18n-keys.test.ts` İngilizceyi `src/locales/en/*.json`'da arar.
- Kapalı liste kalemi: `team-workflow:126-133` ve ADR-098 ek 1 Karar metni (ek 2 düzeltme 2–3).
- Kaldırma cümlesi:
  - ADR-098 ek 2 düzeltme: "kaldırma / yeniden adlandırma / daraltma → önce tüketici";
  - `team-workflow:128`;
  - `planner.md` › İş bölümü ("alan kaldırma / tip daraltma → önce tüketici");
  - `auditor.md:71-74` madde 11.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Haritada eksik değer derleyicide yakalansın, fazla satır derlemeyi kırmasın | `satisfies Record<E,V>`: fazla satırda `TS2353`, eksikte `TS1360` (denetmen ve planlayıcı ölçtü). `Partial<Record>`: her arama `V \| undefined`, çağıran yedek yazar (ek 2'nin reddettiği yol). Parametre tipi `Record<E,V> & Record<string,V>`: dizin imzası fazlalık denetimini düşürür, `Record<E,V>` parçası eksik anahtarı yakalar | **`enumMap`** (TypeScript'in kendi atanabilirlik kuralı). Ölçüldü: fazla satır derlenir; eksik satır `TS2345 … missing`; yanlış değer `TS2322`; yazım hatası eksik anahtar olarak yakalanır; `Exclude` alt kümesi derlenir; `string` anahtarla indeksleme `TS7053` |
| Çalışma anında değer kümesi (harita süzgeci, `z.enum`, seçenek ve arama parametresi listeleri) | openapi-typescript `--enum`: gerçek enum üretir; `erasableSyntaxOnly` reddeder (`TS1294`), `UsageKind` `""` üyesi `TS1132` verir. **`--enum-values`**: 7.13.0 CLI "Export enum values as arrays" (`bin/cli.js:84,152`). Yalnızca ekleme yapar (silinen 0, eklenen 129; api 121, ops 22 dizi; strict derlenir, eslint temiz; denetmen doğruladı). `redocly.yaml` üretim seçeneği taşımaz (`bin/cli.js:45,141-167`) | **`--enum-values`** |
| Form doğrulaması üretilen kümeden | zod 4.6.7 `z.enum` dizi kabul eder. Ölçüldü: `z.enum(retrievalModeValues)` çıktı tipi üretilen `RetrievalMode` ile karşılıklı atanabilir. Tip yüklemli süzgeçle alt küme (`filter((x): x is Exclude<McpAuth,"oauth"> => …)`) çalışır; `"oauth"` ataması `@ts-expect-error` ile reddedilir. Çalışma anı (`node`, tip ayıklama): `true false false` | **`z.enum(xValues)`**, alt kümede tip yüklemli süzgeç. Yeni bağımlılık yok |
| "Bekleyen" satırın görünmesi | Vitest 5.0.3 `todo` kipi (`RunMode … "todo"`) | `it.todo(…)` |
| Desenin ve sonucun makineyle denetimi | Sözdizimsel kural (sürüm 1: yalnızca `Record` biçimini görüyordu, `as const` / form / parametre kaçtı). Tür denetleyicili sonuç denemesi: `typescript` derleyici API'si, `CompilerHost.readFile` üretilen dosyaları bellekte değiştirir, depo dosyası değişmez | **Sonuç denemesi (S18a).** Hangi biçimde yazılmış olursa olsun "yeni değer yalnızca `enumMap` satırı ister" iddiasını doğrudan ölçer |

**TL'nin sürüm 1'de önerdiği yön** (`Partial` + testte bekleyen) sürüm 1'deki gerekçeyle reddedildi. Denetmen
"fazla satırın bekleyen sayılması K4 ölçütüyle kabul edilebilir" dedi.

## Tasarım

### Modül ve sınır (§2, §4.1)
Yalnızca ön yüz. Yardımcı `frontend/src/lib/enum-map.ts`'de. Planlayıcı aracı `frontend/scripts/enum-trial.mts`'de.
Kural işlevi `frontend/src/test/rules/enum-trial.ts`'de. Sözleşme, göç, olay ve dış API değişikliği yok.

### Desen

**1) Harita: `enumMap`** (tek `as`, bulgu 4).

```ts
/**
 * Üretilen değer kümesine anahtarlı harita (S18; ADR-094 ek 8). Eksik satır derleme hatasıdır. Kümede olmayan
 * (bekleyen) satır derlenir ama dönen haritaya girmez; sıra satırların yazıldığı sıradır.
 * `values`: üretilen `<ad>Values` dizisi (openapi-typescript `--enum-values`), elle liste değil.
 */
export function enumMap<A extends string>(values: ReadonlyArray<A>) {
  const known = new Set<string>(values)
  return <V, E extends A = A>(rows: Record<E, V> & Record<string, V>): Record<E, V> =>
    // Tek tip dönüşümü: rows E'nin bütün anahtarlarını içerir (derleyici denetledi); süzgeç yalnızca fazlayı atar
    Object.fromEntries(Object.entries(rows).filter(([key]) => known.has(key))) as Record<E, V>
}
```

Bu metin, ölçüm kopyasında `--strict --noUnusedLocals --noUnusedParameters --erasableSyntaxOnly` ile `tsc -b` çıkış 0
verdi. `as` sayısı birdir: `Object.fromEntries` sonucunun `Record<E, V>`'ye daraltılması. Gerekçesi şu: eksik satırı
derleyici reddetti, süzgeç yalnızca kümede olmayanı atar. Sürüm 1'deki ikinci dönüşüm
(`values as ReadonlyArray<string>`) `new Set<string>(values)` genişletmesiyle kalktı.

Biçimler:
- tam harita: `enumMap(xValues)<V>({...})`;
- alt küme: `enumMap(xValues)<V, Exclude<X, "…">>({...})`;
- üretilen ∪ yerel küme: `enumMap([...xValues, ...LOCAL] )<V>({...})`;
- B6'daki satır içi `{…}[x]` adlı `enumMap` sabitine çevrilir; `Partial` (A18) kalkar.
- `Record<string,…>` olup üretilen kümeyle indekslenen harita (B9) `enumMap`'e geçer.

**2) Form ve liste: üretilen dizi.**
- `z.enum(xValues)`; URL arama parametresinde `z.enum(xValues).optional().catch(undefined)`.
- Seçenek listeleri ve `WEBHOOK_EVENTS` gibi değer listeleri doğrudan `xValues` kullanır.

**3) Alt küme: tip yüklemli süzgeç ve gerekçe yorumu.**

```ts
// API bağlantısında OAuth yok (ADR-…): katalogdaki "oauth" form kümesinden dışlanır; yeni yöntem kendiliğinden girer
export const API_AUTHS = apiConnectInAuthValues.filter((a): a is Exclude<ApiAuth, "oauth"> => a !== "oauth")
```

`Exclude` anlamı açıktır: dışlanan adla yazılır, yeni değer kendiliğinden kümeye girer ve sessizce düşmez. Kapsama
alınış biçimi E listesindeki dört alt küme için K8'de soruluyor.

**4) Dar tip → üretilen takma ad.** D ve E'deki yerel birleşimler ve elle kopyalar
`components["schemas"][…]` takma adına geçer. Ölçüldü: değerler birebir aynı, davranış değişmez.

**5) Yedekli arama (F):** `DELIVERY[d.status]`, `KIND[price.kind]`. `w.last_status` (`string | null`) `lookup`'la
kalır.

**Yama değildir, çünkü:**
- Bütünlük gevşemez. Eksik satır derleme hatasıdır; yedek değer ve `undefined` dönüşü yok.
- Gevşeyen tek şey fazla satırdır. Fazla satır çalışma anında haritaya girmez ve "bekleyen" olarak raporlanır.
- Değer listeleri üreticinin kendi bayrağından gelir. Form doğrulaması zod'un kendi `z.enum`'udur.
- Tek tip dönüşümü yardımcının içindedir ve gerekçesi yorumda yazılıdır.

### Sıra kuralları (ADR-098 ek 3 taslağının özü)

| Değişiklik | Sıra (aynı aşama) | Her commit yeşil mi |
|---|---|---|
| Yeni enum değeri | **1)** frontend-engineer `enumMap` satırını ve `locales/en` karşılığını yazar. Satır fazla sayılır, S18b'de bekleyen görünür. **2)** Kaynağın sahibi değeri ekler. Kaynak commit'inde ön yüz yalnızca üretilen dosyaları içerir (ek 1'in ilk kalemi) | 1: `tsc` yeşil (fazla satır serbest), i18n yeşil. 2: S18a garantisi: yeni değerin kırabileceği tek yer `enumMap` satırı, o da yazıldı |
| Enum değeri kaldırma (bulgu 2, üç adım) | **1)** Tüketici değerin harita dışı değişmez başvurularını kaldırır: karşılaştırma, `case`, varsayılan, test fikstürü, alt küme süzgecindeki ad. Değer tipte durduğu için yeşil. İş listesi plan zamanında kaldırma denemesiyle çıkar. **2)** Kaynağın sahibi değeri kaldırır; harita satırı bekleyen olur, değer `xValues`'tan düştüğü için seçenek / form listelerinden kendiliğinden kalkar. **3)** Tüketici satırı ve çevirisini siler | 1, 2, 3 yeşil (ölçüldü: `member` / `routed` kaldırılınca `enumMap` satırları kırılmadı; kırılan 14 yer adım 1'in işi) |
| Teslim kapısı | S18b bekleyen 0; ya da bekleyen satır planda değer adıyla ve gerekçeyle yazılı (K4) | — |

Gerekçe (§7.9):
- Geriye uyum tüketicinin üreticiden geniş olmasıdır. Eklemede tüketici önce genişler. Kaldırmada tüketici önce
  değişmez başvuruyu bırakır, üretici sonra daralır.
- Harita satırı en son silinir, çünkü eski değer veride kalmış olabilir.
- Ek 2 düzeltmesindeki "kaldırma → önce tüketici" cümlesi enum değeri için bu üç adıma daralır. Alan kaldırma ve tip
  daraltma için olduğu gibi kalır.

### S18 kuralı (ADR-094 ek 8 taslağı, 7a)

- **S18a — ekleme denemesi (sonuç kuralı).** `ts.createProgram`, `tsconfig.app.json` ve `tsconfig.test.json`
  programlarıyla kurulur. Özel `CompilerHost` iki `*.gen.ts`'i bellekte değiştirir:
  - her çok değerli dize birleşimine ve tek değerli adlı şemaya `"zz__"` eklenir;
  - `<ad>Values` dizilerine de eklenir.

  Ortaya çıkan her tanı (`getSemanticDiagnostics`) yalnızca bir `enumMap(…)(rows)` çağrısının `rows` argümanı içinde
  olabilir; dışarıdaki her tanı ihlaldir. Taban anahtarı `dosya` + kapsayan tanımın adı + tanı kodu (§15; satır
  numarası değil). Bu kural biçimden bağımsızdır: `Record`, `satisfies`, `as const` + indeksleme, satır içi `{…}[x]`,
  form `z.enum`, dar parametre ve elle kopya tip, yeni değerde kırıldığı sürece yakalanır.
- **S18b — bekleyen raporu.** Her `enumMap(values)<…>({…})` çağrısında satır anahtarlarından değer kümesi çıkarılır.
  Değer kümesi ya üretilen dizi değişmezidir ya da yayılan yerel `as const` listedir; sözdizimsel olarak okunur. Kalan
  her anahtar için `it.todo("bekleyen: <dosya> <harita>.<anahtar>")` yazılır, çıkış kodu 0.
- **Test dosyaları (denetmen önerisi 2, açıkça):**
  - S18a test programını da derler. Kaynak commit'inin ölçütü `tsc -b`'dir ve `tsc -b` test dosyalarını derler; bu
    yüzden A21 gibi fikstürler de korunur.
  - S18b ve sözdizimsel kalıp kuralları, `scan.ts` hariç tutmalarıyla test dosyalarını dışarıda bırakır. Testteki
    `enumMap`'in bekleyen satırı raporlanmaz. Bu satır kaldırma adımı 3'te planın iş listesine yazılır.
- **Kırmızı örnek:** geçici dizinde küçük bir sahte `*.gen.ts` ile iki dosya. Birinde `z.enum(["a","b"])` formu
  üretilen değerden atanır: 1 ihlal. Öbüründe `enumMap`: 0 ihlal, 1 bekleyen.
- **Süre:** ölçüm kopyasında tam `tsc -b` ≈ 13 sn. S18 ayrı test dosyasındadır (`src/enum-maps.test.ts`), açık zaman
  aşımıyla; `code-standard.test.ts`'in hızlı koşusu bozulmaz (K7).
- **Kaldırma denemesi aracı (planlayıcı için, kural değil):** `npm run enum-trial -- --remove <Şema>=<değer>`
  (`frontend/scripts/enum-trial.mts`, Node 24 tip ayıklama; CI Node 24, `ci.yml:120`). Aynı işlev
  (`src/test/rules/enum-trial.ts`) değeri bellekte çıkarır ve kaldırma adımı 1'in iş listesini yazdırır. `enumMap`
  `rows` içinde tanı çıkarsa bunu ayrıca bildirir (beklenmez). Planlayıcı enum değeri kaldıran her planda bu listeyi
  "Bugün (ölçüldü)"ye yazar. 7b'de `planner.md`'ye eklenir.
- **İleride (denetmen önerisi 3, not):** S18a elle kopyalanmış bir değer kümesini görmez, çünkü yeni değerde kırılmaz.
  Envanter E'deki yöntem bir kural adayıdır: değişmez liste ya da birleşimin, üretilen bir diziyle küme eşitliği ya da
  ≥ 2 üyeli alt kümesi. Bu plan E'yi temizler ama kuralı eklemez. Ayrı ADR-094 eki konusudur.

### Dosya listesi (özet; grup ayrıntısı Adımlar'da)

| Dosya | Değişiklik | Adım |
|---|---|---|
| `frontend/package.json` | `gen:types` (iki `openapi-typescript@7.13.0 … --enum-values`), `gen:api` onu çağırır; `enum-trial` betiği (6) | 1, 6 |
| `frontend/src/lib/{api-types,ops-api-types}.gen.ts` | yeniden üretim (yalnızca ekleme) | 1 |
| `.github/workflows/ci.yml:126-127` | `npm run gen:types` | 2 |
| `docs/adr/README.md`, `docs/ANAYASA.md` §4.2 ve §15.32, `docs/10-portal-tasarim.md` S9 / S18 | S18 kuralı | 7a |
| `frontend/src/test/rules/enum-trial.ts`, gerekirse `sample.ts` | S18a / S18b / kaldırma işlevi | 5 |
| `frontend/src/enum-maps.test.ts`, `frontend/src/baselines/s18-enum-trial.json`, `frontend/scripts/enum-trial.mts` | kayıt, taban, araç | 6 |
| `frontend/src/lib/enum-map.ts` (+ test) ve A–F'nin dosyaları | desen | 3a–3f |
| ADR-098 ek 3, `team-workflow`, `planner.md`, `auditor.md`, `backend-gates`, `frontend-gates` | kalem çıkışı, sıra | 7b |

## Adımlar (adım başı commit)

**Sıra:** 1 → 2 → 7a → 5 → 6 → 3a → 3b → 3c → 3d → 3e → 3f → 7b.

S18 önce gelir: bugünkü ihlaller tabana yazılır, her grup kendi satırlarını siler (§15, taban yalnızca küçülür).
Böylece her grup commit'inin ilerlemesi makineyle ölçülür. Sürüm 1'deki adım 4 (B / C) gruplara katıldı.

Her frontend-engineer commit'inin kapısı:
- `npx tsc -b --noEmit`
- `npm run lint`
- `npx prettier --check src e2e`
- `npx vitest run src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts src/enum-maps.test.ts`
  (6'dan sonra) ve değişen özelliklerin testleri

Hepsi çıkış 0 olmalı. Tabandan silinmemiş giderilmiş ihlal testi kırar (§15).

**Adım 1 — üretici değer dizilerini de üretir.** Sahip: frontend-engineer.
- Dosyalar: `frontend/package.json` (`gen:types`), iki `*.gen.ts`.
- Test: `npm run gen:types && git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts` → 0;
  ortak kapı.
- Belge: docs/10 Yığın › API tipleri satırı 7a'da.
- Not: adım 2'ye kadar `ci.yml` eski komutu taşır. Push aşama sonunda olduğu için zararsız (denetmen doğruladı).

**Adım 2 — CI aynı betiği koşar.** Sahip: devops.
- Dosya: `.github/workflows/ci.yml:126-127` → `npm run gen:types` (`git diff --exit-code` satırı aynı).
- Test: yerelde aynı komut → 0.

**Adım 7a — S18'in anayasa metni (anayasa değişikliği, koddan önce; bulgu 3).**
- Taslak: planner, `docs/planlar/EN2-anayasa-7a.md` (plan onayından sonra).
- Yürürlük: TL onaylı commit ve anayasa değişikliği incelemesi UYGUN. Commit'i yönetici atar; docs/10 için
  frontend-engineer danışılır.
- İçerik:
  - **ADR-094 ek 8:** S18a / S18b tanımı, tür denetleyicili tespit, test dosyası kapsamı, taban ve boşaltma
    (`EN2 3a–3f`), süre.
  - **ANAYASA §4.2 › Kod standardı tablosu**, ön yüz satırı: "S1–S17" → "S1–S18", "üretilen değer kümesi tüketimi
    `enumMap` / `xValues` ile (S18)"; denetleyen sütununa `frontend/src/enum-maps.test.ts`.
  - **§15.32** ön yüz listesine "S18 → EN2 3a–3f".
  - **docs/10 › Kod standardı:** S9 satırı ("üretilen kümeye anahtarlı harita `enumMap(xValues)<V>({…})`;
    `satisfies Record<…>` yalnızca yerel `as const` kümelerde; `lookup` yalnızca `string` anahtarda"), S18 satırı
    (tanım, bekleyen, taban `s18-enum-trial`), Yığın › API tipleri ("`--enum-values`: değer kümeleri `<ad>Values`
    dizisi; form `z.enum(xValues)`").
- Test: `cd backend && uv run pytest tests/test_agent_docs.py -q`; `python3 .github/scripts/tl_approval.py origin/main HEAD`.

**Adım 5 — S18 işlevleri.** Sahip: test-engineer (danışılan frontend-engineer).
- Dosyalar: `frontend/src/test/rules/enum-trial.ts`:
  - `enumAdditionViolations(root)` (S18a);
  - `pendingEnumRows(root)` (S18b);
  - `enumRemovalBreaks(root, schema, value)` (araç).

  Modül yalnızca `typescript` ve `node:*` içe aktarır (`@/` takma adı yok), çünkü araçtan Node ile doğrudan yüklenir.
  Gerekirse `src/test/rules/sample.ts`'e sahte `*.gen.ts` desteği.
- Test: işlevler bu commit'te kayıtlı değil. test-engineer ölçümü commit'lenmeyen bir koşuyla raporuna yazar:
  - bugünkü ağaçta S18a ihlal listesi (planlayıcının 60 yerlik listesiyle karşılaştırma);
  - kırmızı örnek;
  - süre.

**Adım 6 — S18 kaydı ve araç.** Sahip: frontend-engineer (danışılan test-engineer).
- Dosyalar:
  - `frontend/src/enum-maps.test.ts`: S18a taban eşitliği ve kırmızı örnek; S18b `it.todo` bloğu; açık zaman aşımı.
  - `frontend/src/baselines/s18-enum-trial.json`: adım 5'te ölçülen bugünkü ihlaller.
  - `frontend/scripts/enum-trial.mts` ve `package.json` `enum-trial` betiği.
- Test:
  - `npx vitest run src/enum-maps.test.ts` → yeşil, 0 todo.
  - Elle: bir haritaya fazla satır ekle → 1 todo, çıkış 0; geri al.
  - `npm run enum-trial -- --remove Role=member` → planlayıcının ölçtüğü listeyle aynı.

**Adım 3a — yardımcı, paylaşılan bileşenler, kimlik ve kullanıcılar.** Sahip: frontend-engineer.
- Dosyalar:
  - `frontend/src/lib/enum-map.ts`, `frontend/src/lib/enum-map.test.ts`;
  - `components/shared/wait-phrases/wait-phrase-row.tsx` (A1);
  - `components/shared/chat/{action-approval,chat-conversation,answer-feedback}.tsx` (A2, D, C);
  - `lib/access-labels.ts` (B7), `lib/sso.ts` (B5);
  - `features/auth/components/user-menu.tsx` (B1);
  - `features/users/{schemas.ts, components/edit-user-dialog.tsx, components/user-resources.tsx, components/users-panel.test.tsx}` (C, A16, A21);
  - `src/baselines/s18-enum-trial.json` (bu dosyaların satırları silinir).
- Test:
  - `enum-map.test.ts`, davranış: eksik satır `// @ts-expect-error` (tsc -b test dosyalarını derler, hata kaybolursa
    kırılır); bekleyen satır derlenir ve dönen haritada yok; alt küme; sıra korunur.
  - `npx vitest run src/components/shared src/features/{auth,users}`.
  - S16 yeşil: `enumMap` üretimde kullanılıyor.
- Görsel: kullanıcı menüsü, kullanıcı düzenleme, bekleme ifadeleri (ekran görüntüsü).

**Adım 3b — bağlantılar (MCP / API).** Sahip: frontend-engineer.
- Dosyalar:
  - `features/mcp/tool-rule-labels.ts` (A8–A10), `features/mcp/connection-status.ts` (A13, A14);
  - `features/mcp/schemas.ts` (`MCP_AUTHS`, `IDENTITY_MODES` → dizi; `API_AUTHS` süzgeçli alt küme);
  - `features/mcp/components/api-connect-form.tsx`;
  - `features/mcp/components/api-connection/{auth-fields,operation-picker,credentials-parts,manual-operations}.tsx`;
  - `features/mcp/components/mcp-panel/{connect-form,credentials-form,identity-fields}.tsx` (`IdentityMode`, E);
  - `features/mcp/components/tool-rules/{rule-editor,rule-row,try-rule}.tsx` (yalnızca tip etkisi varsa); taban
    satırları.
- Test: `npx vitest run src/features/mcp` ve ortak kapı.
- Görsel: araç kuralı düzenleyicisi, API bağlantısı kimlik alanları.

**Adım 3c — asistanlar ve görevler.** Sahip: frontend-engineer.
- Dosyalar:
  - `features/assistants/{schemas.ts, wizard-values.ts, retrieval.ts, components/assistant-wizard.tsx, components/dependency-issues-parts.tsx}` (C, A18);
  - `features/tasks/{schemas.ts, components/task-form.tsx, components/task-parts.tsx, components/task-trigger-section.tsx}` (C, A15, B6);
  - taban satırları.
- Test: `npx vitest run src/features/{assistants,tasks} src/routes/_app/assistants`.
- Görsel: asistan sihirbazı (arama kipi), görev formu.

**Adım 3d — kurum, onaylar, webhook, sandbox.** Sahip: frontend-engineer.
- Dosyalar:
  - `features/approvals/components/approvals-panel.tsx` (A5, A6);
  - `features/tenant/{schemas.ts, components/tenant-summary.tsx, components/sso-wizard/connection-form.tsx, components/sso-wizard/summary-parts.tsx}`;
  - `features/webhooks/{api.ts, components/webhooks-panel.tsx}` (A4, E, F);
  - `features/sandbox/components/{bulk-domains-dialog,sandbox-domains-panel}.tsx` (A7, D);
  - taban satırları.
- Test: `npx vitest run src/features/{approvals,tenant,webhooks,sandbox}`.
- Görsel: onaylar, SSO sihirbazı, webhook teslimleri.

**Adım 3e — içerik ve kalite.** Sahip: frontend-engineer.
- Dosyalar:
  - `features/skills/{schemas.ts, components/skill-editor.tsx, components/skills-panel.tsx, components/skill-editor/skill-lifecycle-strip.tsx}`, `routes/_app/skills/index.tsx`;
  - `features/evaluations/components/eval-panel.tsx` (A19);
  - `features/collections/{types,status}.ts` (E);
  - `features/guardrails/{schemas.ts, components/guardrails-panel.tsx, components/guardrails-panel/controls-parts.tsx}` (B2);
  - taban satırları.
- Rota arama parametresi değiştiği için önce `npx vite build`, sonra `tsc -b`.
- Test: `npx vitest run src/features/{skills,evaluations,collections,guardrails} src/routes/_app/skills`.

**Adım 3f — operatör, ses, analitik.** Sahip: frontend-engineer.
- Dosyalar:
  - `features/ops/{schemas.ts, types.ts, status.ts, components/central-lexicon-panel.tsx, components/template-detail.tsx, components/templates-panel.tsx, components/prices-panel.tsx}`, `routes/ops/tenants/index.tsx`;
  - `features/voice/{types.ts, schemas.ts, hooks/use-batches.ts, components/batch-status-parts.tsx, components/voice-library-panel.tsx, components/batches-panel.tsx, components/batch-detail-panel.tsx}`, `routes/_app/voice_.batches.$batchId.tsx`;
  - `features/analytics/{calls.ts, overview.ts, components/call-detail.tsx}`, `routes/_app/-analytics/{calls-list-page,outcome-page}.tsx`;
  - taban dosyası boşalır ve silinir (S18a tam yasak).
- Rota değişikliği için `npx vite build` önce.
- Test: `npx vitest run src/features/{ops,voice,analytics} src/routes/ops src/routes/_app`; `src/enum-maps.test.ts` →
  taban yok, 0 ihlal, 0 todo.
- Görsel: şablon ayrıntısı, ses kayıt listesi, çağrı ayrıntısı.

**Adım 7b — kapalı listenin daralması (anayasa değişikliği, adım 3f'ten sonra).**
- Taslak: planner, `docs/planlar/EN2-anayasa-7b.md`.
- Yürürlük: TL onaylı commit ve anayasa değişikliği incelemesi.
- İçerik:
  - **ADR-098 ek 3:**
    - kapalı listeden "yeni değer satırları ve çeviri karşılıkları" kalemi çıkar; kanıt S18a 0 ihlal ve aşağıdaki
      kanıt denemesi;
    - sıra kuralları: ekleme iki adım; kaldırma üç adım; teslimde bekleyen 0 ya da planda adıyla (K4);
    - kaldırma denemesi aracı planlayıcının ölçüm yöntemi olur;
    - B1 kapanışı.
  - **"Ek 3 ile daraldı" işaretleri, silmeden** (`docs/adr/README.md:4-5`):
    - ek 1 Karar listesi;
    - ek 2 düzeltme 2 ve 3;
    - **ek 2 düzeltmedeki "kaldırma / yeniden adlandırma / daraltma → önce tüketici" cümlesi** (enum değeri için üç
      adıma daralır; alan için geçerli kalır).
  - `.claude/skills/team-workflow/SKILL.md`: kapalı liste kalemi çıkar; `:128` kaynak adımı maddesinde enum ekleme /
    kaldırma sırası.
  - `.claude/agents/planner.md` › İş bölümü:
    - enum maddesi ve kaldırma cümlesinin enum karşılığı;
    - "enum değeri kaldıran planda `npm run enum-trial -- --remove …` listesi Bugün'e".
  - `.claude/agents/auditor.md`: madde 11 (ekleme / kaldırma sırası) ve teslim kapısına "S18b bekleyen 0 ya da planda
    adıyla".
  - `.claude/skills/backend-gates/SKILL.md`: üretilen tip değişince ön yüz kapısı (`tsc -b`, `i18n-keys`) aynı kalır,
    enum cümlesi güncellenir.
  - `.claude/skills/frontend-gates/SKILL.md`:
    - kapı komutunda iki `npx` satırı → `npm run gen:types`;
    - Ortak yardımcılar tablosuna `frontend/src/lib/enum-map.ts::enumMap` ve "form `z.enum(xValues)`";
    - `features/collections/status.ts` örneği yeni desenle;
    - geliştirme komutuna `src/enum-maps.test.ts`.
- Test: eskime testi, `tl_approval.py`.

## Anayasa / ADR etkisi

- **7a (adım 5'ten önce):** ADR-094 ek 8 (S18), ANAYASA §4.2 › Kod standardı tablosu, §15.32 satırı, docs/10 S9 /
  S18 / Yığın metni.
- **7b (adım 3f'ten sonra):**
  - ADR-098 ek 3: kapalı liste daralır; enum ekleme / kaldırma sırası; B1.
  - Ek 1 ile ek 2 düzeltme, düzeltme 2 ve düzeltme 3'teki ilgili cümleler "ek 3 ile daraldı" işaretini alır.
  - Süreç metinleri güncellenir.
- §11 madde 1 değişmez: istisna hâlâ kapalı listedir, liste kısalır.
- Yeni bağımlılık yok, §8 değişmez. openapi-typescript ve zod zaten yığında; yalnızca bayrak ve API'leri kullanılır.
- Değişmezler (kiracı, model rolü, kısıt, saat dilimi, içerik logu) etkilenmez. Rol değişmezleri (`"owner"` …)
  `users/schemas.ts`'ten kalkar ve `roleValues`'tan gelir. Bu §7.18 ile uyumlu ve daha sıkı.

## Doğrulama

- Ön yüz kapısı (bu aşamada üretim komutu `npm run gen:types`):

  ```bash
  set -o pipefail
  cd frontend
  npm ci --no-audit --no-fund
  npm run gen:types && git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts
  npx vite build            # rota arama parametresi değişen adımlarda (3e, 3f)
  npx tsc -b --noEmit
  npm run lint
  npx prettier --check src e2e
  npx vitest run            # enum-maps: 0 ihlal (3f sonrası taban yok), 0 todo
  npm audit --omit=dev --audit-level=high
  ```

- **Kanıt denemesi (7b için; oturum dizininde, ön yüz kopyasında, plan zamanında ön ölçüm yapıldı):**
  - **Ekleme, `Role` (`as const` harita B1 ve test fikstürü A21) ve `RetrievalMode` (form, C).** Ön ölçüm kopyada
    yapıldı: `--enum-values`, `enumMap`, `z.enum(retrievalModeValues)`, `z.enum(roleValues)`, `ROLE_LABEL` ve `PERMS`
    `enumMap`'te.
    - (A) Önce kaynak, satır yok → yalnızca `user-menu.tsx:20` ve `users-panel.test.tsx:42` `TS2345` (ikisi de
      `enumMap` satır argümanı). Form kırılmadı.
    - (B) Önce ön yüz satırları (`zz__`), kaynak değişmeden → `tsc -b` 0.
    - (C) Ardından kaynak değeri ekler → `tsc -b` 0.
  - **Kaldırma, `Role` `member` ve `RetrievalMode` `routed`, üç adım.**
    - Kaynak önce kaldırırsa `enumMap` satırları kırılmıyor. Kırılan 14 değişmez başvuru (Bugün) adım 1'in işi.
    - Teslim kapısında aynı deneme bitmiş ağaçta tekrarlanır: (1) değişmez başvurular kaldırılır → yeşil; (2) değer
      çıkarılır → yeşil, S18b 2 bekleyen; (3) satırlar ve çeviri silinir → yeşil, 0 bekleyen. Her aşamada
      `tsc -b` + `vitest run src/i18n-keys.test.ts src/enum-maps.test.ts`.
  - `npm run enum-trial -- --remove Role=member` çıktısı ön ölçümdeki listeyle karşılaştırılır.
- Arka uç kapısı gerekmez (backend değişmiyor; `openapi.json` değişmez).
- Görsel doğrulama: 3a–3f'teki ekranlar (ekran görüntüsü). E2E yok (TL istemedikçe). Ölçüm (RAG / asistan) yok.
- Teslim kapısı: denetmen, aşama sonunda push'tan önce. 7a ve 7b ayrı anayasa incelemesiyle.

## TL kararları / soruları

**Verilen kararlar:**

| No | Konu | Karar |
|---|---|---|
| K5 | Form `z.enum`, dar parametre, üretilen değerle indekslenen `as const` haritalar | TL (2026-11-24): "Kapsamı genişlet (Önerilen)". Kapsama girer. Reddedilen: kapsam dışı bırakmak (kalem çıkarılamazdı, kalanlar için §17 / ADR boşluk satırı gerekirdi) |

**Açık sorular:**

- **K1 — Desen.** Öneri: `--enum-values` + `enumMap(xValues)` + `z.enum(xValues)`. Sürüm 2'de tip düzeyli
  alternatif (B) elendi, çünkü form doğrulaması ve süzgeç çalışma anında değer listesi ister. Alternatif: bayrak yerine
  elle değer listeleri. Önermiyorum: yeni elle kopya kümesi olur ve E'nin sorunu geri gelir.
- **K2 — E'deki elle kopyalar (tipler, değer listeleri, URL arama parametreleri).** Öneri: K5 kararının kapsamında
  sayılsın ve hepsi geçsin (3a–3f). Alternatif: yalnızca derlemeyi kıranlar (B–D) geçsin, E ayrı plana kalsın. O zaman
  yeni değer bu yerlerde sessizce düşmeye devam eder.
- **K3 — F'deki iki yedekli arama.** Öneri: kalksın (`DELIVERY[d.status]`, `KIND[price.kind]`). Alternatif: dokunma.
  Yeni teslim durumu "Bekliyor" görünür.
- **K4 — Teslim kapısında bekleyen satır.** Öneri: aşama sonunda S18b bekleyen 0. Yalnızca planda değer adıyla ve
  gerekçeyle yazılı bekleyene izin verilir. 7b'de denetmen teslim maddesi olur. Alternatif: yalnızca görünür kalsın
  (ölü satır birikebilir, §4.2.8).
- **K6 — Ara önlem.** Öneri: EN2 kapanana kadar enum değeri ekleyen ya da kaldıran her plan TL'ye sorulur. Yönetici
  görev özetinde yazar (denetmen önerisi 1). Alternatif: §17'ye açık boşluk satırı (anayasa değişikliği; EN2 süresince
  gereksiz).
- **K7 — S18'in yeri ve süresi.** Öneri: ayrı `src/enum-maps.test.ts` (≈ 13 sn tür denetimi), tam `vitest run` ve CI
  içinde. Geliştirirken kural testleri hızlı kalır. Alternatif: `code-standard.test.ts` içinde (her kural koşusu
  yavaşlar) ya da yalnızca teslimde koşan betik (mekanik koruma zayıflar).
- **K8 — Bilinçli alt kümeler** (`analytics/overview.ts` kanallar, `manual-operations.tsx` HTTP yöntemleri,
  `outcome-page.tsx` sonuçlar, `mcp/schemas.ts` `API_AUTHS`). Öneri: dışlananı adıyla yazan `Exclude` süzgeci ve
  gerekçe yorumu. Yeni değer kendiliğinden görünür, sessiz düşmez. Alternatif: dahil edilenleri sayan liste
  (`as const satisfies readonly X[]`). Yeni değer sessizce dışarıda kalır, kaldırmada adım 1'in işine girer.

## İzleme

| İstek / girdi | Madde |
|---|---|
| "frontend-engineer bunu da yap" (tek desen) | Tasarım › Desen 1–5; adım 3a–3f, 6 |
| "Kapsamı genişlet (Önerilen)" | K5 kararı; envanter B–E; Desen 2–4; 3a–3f |
| Geri dönüş: "tek desene bağlanır ve yeni değer derlemeyi kırmadan eklenebilir" | S18a (yeni değer yalnızca `enumMap` satırını kırar); Sıra kuralları; Kanıt denemesi; 7b |
| "Tamlığı sessizce gevşetme (§4.2.6)" | Eksik satır derleme hatası; F kalkar; `Partial` kalkar; alt kümeler `Exclude` (K8) |
| "Önce TS, zod, openapi-typescript; iddia kaynaktan" | Hazır çözüm notu (TS, `--enum` / `--enum-values`, zod `z.enum` tip + çalışma anı ölçümü, vitest todo) |
| "Envanter: hepsini listele" | Bugün › yöntem (ekleme / kaldırma denemesi) ve A–F |
| "Sahipler; anayasa ayrı adım" | 1, 3a–3f, 6 frontend-engineer; 5 test-engineer; 2 devops; 7a, 7b anayasa |
| "Belge: docs/10 ve ön yüz kod standardı" | 7a (docs/10 S9 / S18 / Yığın, ANAYASA §4.2); 7b (`frontend-gates`) |
| "Adımları alan / özellik grubu başına böl; her commit yeşil" | Adımlar › Sıra; 3a–3f, her biri taban satırlarını siler |

## Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-11-24-en2-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| Bulgu 1 (a): envanter tür denetleyicili ekleme / kaldırma denemesiyle | Bugün › Yöntem (119 / 359 / 273 satır), A–F |
| Bulgu 1 (b): `as const` + indeksleme envanterde ve S18a'da | Envanter B; S18a sonuç kuralı (biçimden bağımsız); Desen 1 |
| Bulgu 1 (c): form `z.enum` ve dar parametre için çözüm | Desen 2–4; envanter C / D; 3a–3f |
| Bulgu 1 (d): K5 doğru öncülle TL'ye | TL kararı "Kapsamı genişlet" (K5 kapandı); E için K2, alt kümeler için K8 |
| Bulgu 1 (e): kanıt denemesine `RetrievalMode` (form) ve `Role` (`as const`) | Doğrulama › Kanıt denemesi (ön ölçüm A / B / C ve kaldırma) |
| Bulgu 2: kaldırma üç adım; ek 2 düzeltme (1) cümlesi ve süreç karşılıkları işaretlenir | Sıra kuralları; 7b (ek 3, "ek 3 ile daraldı" işaretleri, `team-workflow:128`, planner, auditor madde 11); Kanıt denemesi; kaldırma aracı |
| Bulgu 3: adım 7 bölünür, S18 anayasası koddan önce | 7a (adım 5'ten önce), 7b (3f'ten sonra); Sıra satırı |
| Bulgu 4: ikinci `as` kalkar, gerekçe doğru sayı | Desen 1 (`new Set<string>(values)`, "`as` sayısı birdir") |
| Öneri 1: ara önlem görev özetlerinde, ekleme dahil | Sıra ve çakışma › Ara önlem; K6 |
| Öneri 2: test dosyaları ve S18a açıkça | S18 › Test dosyaları (S18a test programını derler; S18b ve kalıp kuralları dışarıda) |
| Öneri 3: elle kopya için ileride kural | S18 › İleride (not; ayrı ADR-094 eki) |
| Öneri 4: `--check` bayrağı | Değişiklik yok (mevcut `git diff --exit-code` yeterli; denetmen de değişiklik istemedi) |
