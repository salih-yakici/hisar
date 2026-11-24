# EN2 — Ön yüzde üretilen değer kümesine anahtarlı haritalar tek desende: yeni değer derlemeyi kırmaz, bütünlük derleyicide kalır

**Durum: sürüm 1 (2026-11-24). TL onaylı; denetmen tasarım kapısı bekliyor.** TL kararları (2026-11-24, soru kartı):
K1 "Önerilen desen (Önerilen)"; K2–K6 "Hepsi kabul (Önerilen)".

**Kaynak / TL isteği (aynen):** "frontend-engineer bunu da yap" — denetmenin ADR-098 ek 2 anayasa incelemesi
önerisine atıf: "ön yüzde üretilen enum'u anahtar alan eşlemeleri tek bir desene bağlansın"
(`docs/denetim/2026-11-24-ek2-anayasa-incelemesi-2.md` öneri 1, `-3.md` öneri 2, `-4.md` öneri 3). Hedef ADR-098 ek 2
düzeltme 2'nin geri dönüş koşulu: "ön yüzde üretilen enum'a anahtarlı eşlemeler tek bir desene bağlanır ve yeni değer
derlemeyi kırmadan eklenebilir hâle gelirse kalem listeden çıkar".

**Boyut:** orta. Ön yüzde yaklaşık 25 dosya, bir yardımcı, bir kod standardı kuralı (S18), üretici bayrağı ve CI satırı,
ardından anayasa / ADR metinleri. Arka uç, göç, sözleşme ve dış API değişikliği yok.

**Sıra ve çakışma:**
- ADR-098 ek 2 zinciri (79f83b1c … 4a13a6f3) kapandı (4. tur UYGUN). Bu plan onun geri dönüş koşulunu uygular.
- DZ5 adım 5 (5854b08b) S9'u, `satisfies Record<…>` desenini ve `lib/lookup`'ı getirdi. Bu plan S9'un desen metnini
  değiştirir (docs/10).
- Açık bir ön yüz planı aynı dosyalara dokunmuyor (`git status` temiz, RM tamamlandı).
- Aynı aşamada `frontend/src/lib/*.gen.ts` dosyalarına dokunan başka iş olmamalı (adım 1 bunları yeniden üretir).

## Bugün (ölçüldü)

### Kırık: iki yön de derlenmiyor (denetmen kanıtı yeniden ölçüldü)

Deneme oturumun geçici dizininde yapıldı. Kullanılan derleyici `frontend/node_modules/.bin/tsc` (TypeScript 6.0.3),
bayraklar `tsconfig.app.json`'daki gibi: `--strict --erasableSyntaxOnly --verbatimModuleSyntax --moduleDetection force`.
`type Old = "a"|"b"`, `type New = "a"|"b"|"c"`, `Record<…, Row>` taze nesne değişmeziyle:

| Durum | Sonuç |
|---|---|
| Önce tüketici: tip `c`'yi içermiyor, satır yazılır | `TS2353 … 'c' does not exist in type 'Record<Old, Row>'` |
| Önce kaynak: tip `c`'yi içeriyor, satır yok | `TS2741 Property 'c' is missing` |
| `satisfies Record<Old, Row>` ile önce tüketici | `TS2353` (aynı) |
| **Değer kaldırma:** kaynak `c`'yi çıkardı, satır duruyor | `TS2353` (**yeni bulgu**, aşağıda B1) |

**B1 (bulgu, TL'ye):** ADR-098 ek 2'nin "kaldırma / daraltma → önce tüketici" maddesi bir enum değerinin
kaldırılmasında da uygulanamıyor. Tüketici satırı önce silerse `TS2741` alır (tip değeri hâlâ içeriyor). Kaynak önce
kaldırırsa taze nesne `TS2353` verir. Kapalı listedeki kalem yalnızca "yeni değer"i kapsıyor, değer kaldırmanın kurala
uygun yolu bugün yok. Bu plan iki yönü birlikte kapatır (Tasarım › Sıra kuralları). Plan uygulanana kadar enum değeri
kaldıran bir iş çıkarsa planlayıcı durup TL'ye sormalıdır.

### Envanter

Tarama yöntemi: `git grep` metin taraması desenleri kaçırdığı için, oturum dizinindeki betik TypeScript derleyici
API'siyle `tsconfig.app.json` ve `tsconfig.test.json` programlarını kurdu. Bütün `Record<K, …>` ve eşlenmiş tip düğümlerini
taradı. `K` değişmez birleşimiyse takma ad zincirini (`type X = components["schemas"][…]`, `T["alan"]`, `NonNullable`,
`Exclude`, dosyalar arası içe aktarma) izleyip `*.gen.ts`'e inip inmediğine baktı. Süre 1,6 sn. Sonuç 59 `Record`
düğümü: 22'sinin anahtarı üretilmiş, gerisi yerel.

**A. Üretilen enum'a anahtarlı harita (taze nesne; ekleme ve kaldırmada kırılır) — 16 dosya, 20 harita + 1 test fikstürü**

| # | Dosya:satır | Harita | Anahtar tipi → üretilen kaynak | Üretilecek dizi (adım 1) |
|---|---|---|---|---|
| A1 | `src/components/shared/wait-phrases/wait-phrase-row.tsx:18` | `WAIT_KIND_LABELS` | `WaitKind` → `schemas["WaitKind"]` | `waitKindValues` |
| A2 | `src/components/shared/chat/action-approval.tsx:189` | `note` (bileşen içinde, `t()`) | `DecisionState` = `ChatActionOut["status"]` (`ActionOutcome`) ∪ 4 yerel durum | `actionOutcomeValues` + yerel liste |
| A3 | `src/features/tenant/components/tenant-summary.tsx:9` | `STATUS` | `TenantMe["status"]` → `TenantStatus` | `tenantStatusValues` |
| A4 | `src/features/webhooks/components/webhooks-panel.tsx:32` | `EVENT_LABEL` | `WebhookIn["events"][number]` | `webhookInEventsValues` |
| A5 | `src/features/approvals/components/approvals-panel.tsx:22` | `KINDS` | `ChangeRequest["kind"]` → `ChangeKind` | `changeKindValues` |
| A6 | aynı dosya `:33` | `STATUSES` | `ChangeRequest["status"]` → `ChangeStatus` | `changeStatusValues` |
| A7 | `src/features/sandbox/components/bulk-domains-dialog.tsx:25` | `REASONS` | `SkippedDomainOut["reason"]` (satır içi) | `skippedDomainOutReasonValues` |
| A8 | `src/features/mcp/tool-rule-labels.ts:7` | `EFFECTS` | `ToolRuleIn["effect"]` (satır içi) | `toolRuleInEffectValues` |
| A9 | aynı dosya `:14` | `OPS` | `ToolRuleConditionIO["op"]` | `toolRuleConditionIOOpValues` |
| A10 | aynı dosya `:29` | `CHANNELS` | `NonNullable<ToolRuleIn["channels"]>[number]` | `toolRuleInChannelsValues` |
| A11 | `src/features/mcp/components/api-connection/auth-fields.tsx:10` | `AUTHS` | `ApiConnectIn["auth"]` | `apiConnectInAuthValues` |
| A12 | `src/features/mcp/components/api-connection/operation-picker.tsx:8` | `KINDS` | `ApiOperation["kind"]` → `OperationKind` | `operationKindValues` |
| A13 | `src/features/mcp/connection-status.ts:7` | `STATUS` | `McpConnection["status"]` → `ConnectionStatus` | `connectionStatusValues` |
| A14 | aynı dosya `:13` | `PROVISION` (**alt küme**) | `Exclude<…["provision_status"], "ready">` → `ProvisionStatus` | `provisionStatusValues` |
| A15 | `src/features/tasks/components/task-parts.tsx:35` | `RUN_STATUS` (`satisfies`) | `AgentRunStatus` | `agentRunStatusValues` |
| A16 | `src/features/users/components/user-resources.tsx:9` | `KIND` | `ResourceAccessOut["kind"]` (satır içi) | `resourceAccessOutKindValues` |
| A17 | `src/features/ops/components/central-lexicon-panel.tsx:24` | `DOMAIN_LABELS` | `OpsCentralLexiconOut["domain"]` (ops) | `opsCentralLexiconOutDomainValues` |
| A18 | `src/features/assistants/components/dependency-issues-parts.tsx:25` | `STEP` (**`Partial`**) | `DependencyIssueOut["kind"]` → `IssueKind` | `issueKindValues` |
| A19 | `src/features/evaluations/components/eval-panel.tsx:30` | `STATUS` (`satisfies`) | `EvalRun["status"]` → `RunStatus` | `runStatusValues` |
| A20 | `src/features/skills/components/skill-editor/skill-lifecycle-strip.tsx:169` | `labels` (bileşen içinde, `t()`) | `ScanWarningOut["rule"]` (satır içi) | `scanWarningOutRuleValues` |
| A21 | `src/features/users/components/users-panel.test.tsx:40` (test fikstürü) | `PERMS` | `Role` | `roleValues` |

Notlar:
- A18'deki `STEP` `Partial` ama bugün 13 `IssueKind` değerinin 13'ünü de içeriyor. `Partial` olduğu için yeni tür
  adımsız kalır ve bu sessizce olur (§4.2.6). Tam haritaya çevrilir.
- `src/lib/models/hooks.ts:8` `useModelNames(): Partial<Record<ModelRole, string>>` harita değişmezi değil; veriden
  kurulan dönüş tipi, kırılmaz. Kapsam dışı.

**B. Sunucu değer kümesinin elle yazılmış kopyası (üretilen tipe bağlı değil; yeni değer sessizce `undefined`) — 5 tip, 5 harita**

| Tip (dosya:satır) | Elle yazılmış birleşim | Üretilen karşılığı (birebir aynı, ölçüldü) | Harita |
|---|---|---|---|
| `DocumentStatus` (`src/features/collections/types.ts:10`) | `"pending" \| "processing" \| "ready" \| "failed"` | `schemas["DocumentStatus"]` | `src/features/collections/status.ts:6` `STATUS` |
| `TenantStatus` (`src/features/ops/types.ts:7`) | 5 değer | ops `schemas["TenantStatus"]` | `src/features/ops/status.ts:5` `STATUS` |
| `BatchStatus` (`src/features/voice/types.ts:24`) | 7 değer | `schemas["BatchStatus"]` | `src/features/voice/components/batch-status-parts.tsx:9` `STATUS` |
| `VoiceStatus` (`src/features/voice/types.ts:33`) | 6 değer | `schemas["VoiceStatus"]` | `src/features/voice/components/voice-library-panel.tsx:34` `STATUS` |
| `IdentityMode` (`src/features/mcp/components/mcp-panel/identity-fields.tsx:7`) | 3 değer | `schemas["IdentityMode"]` | aynı dosya `:39` `help` |

Kapsam dışı (adlı üretilen şema yok ya da küme türetilmiş): `Sentiment`, `DetectOrigin` (`voice/types.ts`) ve
`SsoStatus` (`lib/sso.ts`). Sonuncusu üretilen `SsoStatus`'un (4 değer) üstüne `none` / `live*` / `disabled` ekleyen,
görünüm için türetilmiş bir küme.

**C. Üretilen enum tipli alanda yedekli arama (`lookup(…) ?? …`; ek 2'nin reddettiği sessiz yedek bugün var) — 2**

| Yer | Anahtar | Yedek |
|---|---|---|
| `src/features/webhooks/components/webhooks-panel.tsx:275` `lookup(DELIVERY, d.status) ?? DELIVERY.pending` | `d.status`: `DeliveryStatus` (üretilen) | yeni değer "Bekliyor" görünür |
| `src/features/ops/components/prices-panel.tsx:90` `lookup(KIND, price.kind) ?? price.kind` | `price.kind`: ops `ModelKind` (üretilen) | ham değer görünür |

Öteki 15 `lookup` çağrısının anahtarı üretilen tipte `string`. Bu, docs/10 S9'un "serbest anahtarlı harita" durumu ve
meşru; kapsam dışı. Aynı `DELIVERY` haritasının `w.last_status` (`string | null`) araması `lookup`'la kalır.

**D. Harita anahtarlarından seçenek listesi (`Object.keys(MAP) as X[]`) — 5 yer.** `auth-fields.tsx:44` (`AUTHS`),
`tool-rules/rule-editor.tsx:195` (`OPS`), `:243` (`EFFECTS`), `:315` (`CHANNELS`), `tool-rules/try-rule.tsx:107`
(`CHANNELS`). Yeni desende harita yalnızca güncel değerleri taşıdığı için bunlar doğru kalır (Tasarım). Değişiklik
gerekmez.

**E. Kapsam dışı, bilgi için.** Seçenek alt kümeleri (`src/features/mcp/schemas.ts:106`
`as const satisfies readonly ApiAuth[]`; `z.enum([...])` değişmez listeleri) yeni değerde kırılmaz ama değeri sessizce
dışarıda bırakır. Bazıları bilinçli alt küme. Ayrı karar: K5.

### İlgili mekanizmalar

- **Üretici:** `frontend/package.json` `gen:api` → `npx -y openapi-typescript@7.13.0` (bayraksız). Üretilen dosya
  yalnızca tip içerir; çalışma anında değer kümesi yok.
- **CI:** `.github/workflows/ci.yml:126-127` aynı iki komutu koşar, ardından `git diff --exit-code`. `frontend-gates`
  skill'i de aynı komutları yazar.
- **Kural altyapısı:** `src/test/rules/scan.ts` (`ts.createSourceFile`, `*.gen.ts` / test / `test/` hariç),
  `src/test/rules/style.ts::stringKeyedStatusMaps` (S9, `Record<string,` yasağı), taban `src/baselines/check.ts`.
- **docs/10 › Kod standardı:** S9 satırı bugünkü deseni yazıyor: "Durum haritası `{…} satisfies Record<Tip["status"], …>`;
  serbest anahtarlı harita … `as const` + `lib/lookup`". S15 satırında ise "eksik ya da fazla anahtar `tsc` ile
  yakalanır" yazıyor.
- **Çeviri:** satırların hepsi `k("…")` / `t("…")`. `src/i18n-keys.test.ts` her anahtarın İngilizcesini
  `src/locales/en/*.json`'da arar (ADR-023).
- **Kapalı liste kalemi:** `team-workflow` › Kaynağa bağlı dosyalar ve ADR-098 ek 1 Karar metni (ek 2 düzeltme 2–3).
  Kalem metni: "yeni değer satırları ve … çeviri anahtarlarının `locales/en/*.json` karşılıkları". `planner.md` › İş
  bölümü enum maddesi, `auditor.md` madde 11 ve `backend-gates` › Kapı komutları aynı kuralı söyler.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Haritada eksik değer derleyicide yakalansın, fazla (henüz / artık kümede olmayan) satır derlemeyi kırmasın | **TypeScript `satisfies Record<E,V>`**: taze nesnede `TS2353` (ölçüldü, tablo yukarıda). **`Partial<Record<E,V>>`**: eksik satır derlenir, ama her arama `V \| undefined` döner ve her çağıran yedek yazar (ek 2'nin reddettiği sessiz yedek, §4.2.6). **Tip düzeyinde üst küme:** parametre tipi `Record<E,V> & Record<string,V>`. Dizin imzası her anahtarı "bilinen" yaptığı için fazlalık denetimi (`TS2353`) düşer, `Record<E,V>` parçası eksik anahtarı (`TS2345 / missing`) yakalar | **Tip düzeyinde üst küme, TypeScript'in kendi atanabilirlik kuralıyla.** Ölçüldü (TS 6.0.3, strict): fazla satır derlenir; eksik satır, yanlış ton değeri ve yazım hatası (`bb` → `b` eksik) hata verir; `E` anahtarıyla arama `V` döner, `string` anahtarla arama tip hatası verir. Yeni bağımlılık yok |
| Değer kümesinin çalışma anındaki listesi (harita yalnızca güncel değerleri taşısın; bekleyen satır raporu) | **openapi-typescript `--enum`**: gerçek TS `enum` üretir. `erasableSyntaxOnly` bunu reddeder (`TS1294`, ölçüldü). Üstelik bizim şemada `UsageKind` içindeki `""` değeri geçersiz üye üretiyor (`TS1132`, ölçüldü: `enum.gen.ts:20415`). **openapi-typescript `--enum-values`**: kurulu 7.13.0'ın CLI yardımında "Export enum values as arrays". Ölçüldü: mevcut çıktıya yalnızca ekleme yapar (`diff`'te silinen satır 0); `api-types.gen.ts`'e 121, `ops-api-types.gen.ts`'e 22 `export const <ad>Values` dizisi gelir (ör. `waitKindValues`), `--strict --noUnusedLocals` ile derlenir, eslint temiz. **zod `z.enum` / `z.record(z.enum(…))`**: zod 4.6.7'de `z.record(enum)` çalışma anında tam ve fazlasız ister (ölçüldü: `false false`), ama değer listesini yine elle yazdırır ve derleme denetimi vermez. **`redocly.yaml` ile bayrak**: CLI kaynağında `x-openapi-ts` yalnızca giriş / çıkış alır, üretim seçenekleri yalnızca CLI bayrağıyla verilir (`bin/cli.js`) | **`--enum-values`** (kullandığımız üreticinin kendi yeteneği). Değer listesi elle yazılmaz, sunucu şemasından gelir |
| "Bekleyen" satırın görünmesi (kırmızı değil, görünür) | Vitest 5.0.3 `todo` kipi (`RunMode … "todo"`, "task is marked as a todo, alias for skip"; `node_modules/vitest/dist/chunks/config.d.*.d.ts`). Ayrıca bkz. TL'nin önerdiği "eksik anahtar testte bekleyen" yönü, aşağıda | `it.todo(...)`: bekleyen satır başına bir todo satırı yazılır, çıkış kodu 0 |
| Desenin zorunlu tutulması | Mevcut kural altyapısı (`src/test/rules`, taban) | Yeni kural S18, aynı altyapıda. Anahtar tipi dosyalar arası takma adla geldiği için tespit TypeScript tür denetleyicisiyle yapılır (`typescript` zaten bağımlılık; envanter betiği 1,6 sn ölçüldü) |

**TL'nin önerdiği yön ("eşleme TS'te tam; eksik anahtar derlemeyi kırmaz, testte bekleyen görünür") değerlendirmesi.**
Bu yön eksik satırı derleyiciden teste taşıyor. Üç noktada tutmuyor:
1. Eksik satırı derlemeden geçirmenin tek yolu tipi gevşetmek (`Partial`). Bu durumda her arama `undefined` döner ve
   çağıran yedek yazar. Ek 2 düzeltme 2'nin reddettiği seçenek budur.
2. Test eksik satırda katı olursa kaynak commit'i kırmızı olur (bugünkü durum). Gevşek olursa bekleyen satırı kimin
   "katı"ya çevireceği belirsiz kalır. Ya ortama bağlı test (CI'da katı, yerelde gevşek) ya da kaynak commit'inde ön yüz
   dosyasına yazılan bir "bekleyen listesi" gerekir. İkincisi kapalı listeyi geri getirir.
3. Bekleme aralığında eksik değer çalışma anında boş görünür (sessiz).

**Önerilen desen bekleme kavramını korur, ama zararsız yöne taşır:** eksik satır her zaman derleme hatası kalır. "Bekleyen"
olan yalnızca fazla satırdır: değer gelmeden önce yazılmış satır ya da kaldırılmış değerin silinmemiş satırı. Fazla
satır çalışma anında haritaya girmez (Tasarım). Sıra da buna göre çevrilir: yeni değerde önce ön yüz satırı, sonra
kaynak; kaldırmada önce kaynak, sonra ön yüz. İki commit de yeşil kalır.

## Tasarım

### Modül ve sınır (§2, §4.1)
Yalnızca ön yüz. Yardımcı `frontend/src/lib/enum-map.ts`'de; `lib` katmanı, özellikler ve `components/shared` kullanır
(§4.1 madde 1). Sözleşme, göç, olay ve dış API değişikliği yok.

### Desen: `enumMap`

```ts
/**
 * Üretilen değer kümesine anahtarlı harita (S18; ADR-098 ek 3). Eksik satır derleme hatasıdır. Kümede olmayan
 * (bekleyen) satır derlenir ama dönen haritaya girmez; sıra satırların yazıldığı sıradır.
 * `values`: üretilen `<ad>Values` dizisi (openapi-typescript `--enum-values`), elle liste değil.
 */
export function enumMap<A extends string>(values: ReadonlyArray<A>) {
  return <V, E extends A = A>(rows: Record<E, V> & Record<string, V>): Record<E, V> =>
    // Tek tip dönüşümü: rows E'nin bütün anahtarlarını içerir (derleyici denetledi), süzgeç yalnızca fazlayı atar
    Object.fromEntries(Object.entries(rows).filter(([key]) => (values as ReadonlyArray<string>).includes(key))) as Record<E, V>
}
```

Kullanım (A1 örneği; satırlar değişmez):

```ts
const WAIT_KIND_LABELS = enumMap(waitKindValues)<{ name: string; hint: string }>({
  documents: { name: k("Belge arama"), hint: k("Asistan belgelerde ararken") },
  …
})
```

- **Tam harita:** `enumMap(xValues)<V>({...})`. `E` diziden çıkar.
- **Alt küme (A14):** `enumMap(provisionStatusValues)<Row, Exclude<ProvisionStatus, "ready">>({...})`. Dışlanmayan yeni
  değer yine eksik satır hatası verir. Bu bugünkü davranışla aynı ve doğru.
- **Üretilen ∪ yerel durum (A2):** `enumMap([...actionOutcomeValues, ...LOCAL_DECISION_STATES])<…>(…)`.
  `LOCAL_DECISION_STATES` `as const` yerel liste.
- **`Partial` kalkar (A18):** harita tam olur. Yeni sorun türü adımsız kalacaksa bu, satırda açıkça yazılır.
- **Seçenek listeleri (D)** değişmez. Dönen harita yalnızca güncel değerleri taşıdığından `Object.keys(MAP)` bekleyen
  satırı göstermez, sıra korunur.
- **Arama** `MAP[value]` olarak kalır (`Record<E,V>`, `undefined` yok). `lookup` yalnızca üretilen tipi `string` olan
  anahtarda kullanılır (docs/10 S9).

**Ölçülen davranış** (oturum dizini, TS 6.0.3, `--strict --noUnusedLocals --noUnusedParameters --erasableSyntaxOnly`,
gerçek `--enum-values` çıktısıyla):

| Deneme | Sonuç |
|---|---|
| `enumMap(waitKindValues)<…>` 11 değer + `upcoming_kind` satırı | derlenir |
| aynı, yalnızca `documents` satırı | `TS2345 … missing the following properties: code, waiting, …` |
| `ton: "bogus"` | `TS2322 Type '"bogus"' is not assignable to type 'Tone'` |
| `b` yerine `bb` | `TS2345 … Property 'b' is missing` (yazım hatası, eksik anahtar olarak yakalanır) |
| `PROVISION` alt kümesi (`Exclude<…, "ready">`) | derlenir |
| çalışma anı (derlenip `node` ile koşuldu) | `Object.keys(W).length` → 11 (bekleyen satır yok), alt küme → `['provisioning','failed']` |

**Yama değildir, çünkü:**
- Bütünlük denetimi gevşemez. Eksik satır bugünkü gibi derleme hatasıdır, yedek değer ve `undefined` dönüşü yoktur.
- Gevşeyen tek şey fazla satırdır. Fazla satır çalışma anında haritaya girmez ve S18 testinde "bekleyen" olarak
  görünür.
- Değer listesi üreticinin kendi bayrağından gelir, elle kopya yok.
- Tek tip dönüşümü (`as Record<E, V>`) tek yerdedir ve gerekçesi yorumda yazılıdır.
- Mekanizma TypeScript'in belgeli fazlalık denetimi kuralıdır: dizin imzalı hedefte fazla özellik bilinen sayılır.

### Sıra kuralları (ADR-098 ek 3 taslağının özü)

| Değişiklik | Sıra (aynı aşama) | Her commit yeşil mi |
|---|---|---|
| Yeni enum değeri | **1)** frontend-engineer satırı ve `locales/en` karşılığını yazar (fazla satır, S18'de bekleyen). **2)** Kaynağın sahibi değeri ekler. Kaynak commit'inde ön yüz yalnızca üretilen dosyalar (ek 1'in ilk kalemi) | 1: `tsc` yeşil (fazla serbest), i18n yeşil. 2: satır zaten var, `tsc` yeşil |
| Enum değeri kaldırma | **1)** Kaynağın sahibi değeri kaldırır (satır bekleyen olur; dönen haritada yok, seçenek listesinden düşer). **2)** frontend-engineer satırı ve çevirisini siler | 1: fazla serbest, yeşil. 2: yeşil |
| Teslim kapısı | S18 bekleyen = 0. Ya da bekleyen satır planda değer adıyla ve gerekçeyle yazılı (K4) | — |

Bu sırayla ADR-098 ek 1'in kapalı listesindeki "yeni değer satırları ve çeviri karşılıkları" kalemi gereksizleşir ve
listeden çıkar (geri dönüş koşulu). Kalan istisna yalnızca üretilen dosyalardır. Değer kaldırmada §7.9 "önce tüketici"
sırasının ters görünmesinin gerekçesi şu: geriye uyumun yönü tüketicinin üreticiden geniş olmasıdır. Kaynak önce
daraltınca ön yüz hâlâ eski değeri tanır, yani bu §7.9 ile uyumludur. Metin ADR ekinde açıkça yazılır.

### S18 kuralı (kod standardı)

- **S18a (ihlal, taban yok, tam yasak):** anahtar tipi `*.gen.ts`'ten gelen (takma ad zinciriyle) bir nesne değişmezi
  `enumMap` dışında yazılamaz. Kapsanan biçimler: `Record<K,…>` / `Partial<Record<K,…>>` ile tiplenmiş ya da
  `satisfies Record<K,…>` ile kurulmuş değişmez. `enumMap`'in ilk argümanı da denetlenir: `*.gen` modülünden içe
  aktarılmış bir `…Values` tanıtıcısı ya da onun yerel `as const` listeyle yayılmış hâli olmalı.
- **S18b (bekleyen, todo):** her `enumMap(values)<…>({…})` çağrısında nesne anahtarlarından değer dizisini (üretilen
  dosyadaki dizi değişmezi ve yayılan yerel liste, sözdizimsel) çıkarır. Kalan her anahtar için
  `it.todo("bekleyen: <dosya> <harita>.<anahtar> — üretilen kümede yok")` yazılır, çıkış kodu 0.
- **Tespit:** `ts.createProgram` + tür denetleyicisi (`tsconfig.app.json`). Kapsam uygulama kaynakları (`scan.ts`
  hariç tutmalarıyla aynı). Kırmızı örnek geçici dizinde, küçük bir sahte `*.gen.ts` ile ölçülür (her kuralda olduğu
  gibi).
- **Taban:** yok. Adım 3–4 bütün A / B / C yerlerini taşıdıktan sonra kural tam yasak olarak açılır.

### Dosya listesi

| Dosya | Değişiklik | Adım |
|---|---|---|
| `frontend/package.json` | `gen:types` betiği (iki `openapi-typescript@7.13.0 … --enum-values`); `gen:api` onu çağırır | 1 |
| `frontend/src/lib/api-types.gen.ts`, `frontend/src/lib/ops-api-types.gen.ts` | yeniden üretim (yalnızca ekleme) | 1 |
| `.github/workflows/ci.yml` (126–127) | iki satır → `npm run gen:types` | 2 |
| `frontend/src/lib/enum-map.ts` (+ `enum-map.test.ts`) | yardımcı | 3 |
| A1–A21'in 17 dosyası | `enumMap`'e geçiş | 3 |
| B'nin 5 tipi ve 5 haritası (`collections/{types,status}.ts`, `ops/{types,status}.ts`, `voice/types.ts`, `voice/components/{batch-status-parts,voice-library-panel}.tsx`, `mcp/components/mcp-panel/identity-fields.tsx`) | üretilen takma ad + `enumMap` | 4 (K2) |
| C: `webhooks-panel.tsx` (`DELIVERY`), `ops/components/prices-panel.tsx` (`KIND`) | `enumMap`; `d.status` / `price.kind` doğrudan arama | 4 (K3) |
| `frontend/src/test/rules/enum-maps.ts` (+ gerekirse `sample.ts` desteği) | S18a / S18b kural işlevleri | 5 |
| `frontend/src/code-standard.test.ts` | S18a kaydı + kırmızı örnek; S18b todo bloğu | 6 |
| `docs/10-portal-tasarim.md` | Yığın "API tipleri" satırı (1); S9 desen metni (3); S18 satırı, tespit yöntemi notu (6) | 1, 3, 6 |
| ANAYASA, ADR, `.claude/` | taslak; anayasa adımı | 7 |

## Adımlar (adım başı commit)

**Adım 1 — üretici değer dizilerini de üretir.** Sahip: frontend-engineer.
- Dosyalar: `frontend/package.json`, iki `*.gen.ts`, `docs/10-portal-tasarim.md` (Yığın › API tipleri:
  "`--enum-values`: değer kümeleri `<ad>Values` dizisi olarak").
- Test: `npx tsc -b --noEmit`, `npm run lint`, `npx vitest run` (davranış değişmez; üretilen dosyaya yalnızca ekleme).
  `npm run gen:types && git diff --exit-code` → 0.
- Not: bu commit ile adım 2 arasında `ci.yml` eski komutu taşır. Push yalnızca aşama sonunda olduğu için CI kırılmaz.
  Aşama boyunca kapı komutu bu planın Doğrulama bölümündekidir.

**Adım 2 — CI aynı betiği koşar.** Sahip: devops.
- Dosya: `.github/workflows/ci.yml` (iki `npx` satırı → `npm run gen:types`; `git diff --exit-code` satırı aynı).
- Test: yerelde `cd frontend && npm run gen:types && git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts` → 0.

**Adım 3 — `enumMap` ve A'nın taşınması.** Sahip: frontend-engineer.
- Dosyalar: `frontend/src/lib/enum-map.ts`, `frontend/src/lib/enum-map.test.ts`, A1–A21'in dosyaları;
  `docs/10-portal-tasarim.md` S9 satırı ("üretilen değer kümesine anahtarlı harita `enumMap(xValues)<V>({…})`;
  `satisfies Record<…>` yalnızca yerel `as const` kümelerde; `lookup` yalnızca `string` anahtarda").
- Test (birim, §9):
  - `enum-map.test.ts`, davranış: eksik satır `// @ts-expect-error` ile (tsc -b test dosyalarını da derler, yani hata
    kaybolursa test kırılır); bekleyen satır derlenir ve dönen haritada yok; alt küme; sıra korunur.
  - Değişen özelliklerin mevcut testleri (`npx vitest run src/features/{mcp,approvals,webhooks,tasks,evaluations,assistants,skills,users,sandbox,tenant,ops} src/components/shared`).
  - Kural testleri (`architecture`, `code-standard`, `i18n-keys`). S16: `lib/enum-map.ts` dışa aktarımı üretimde
    kullanıldığı için yeşil.
- Görsel: davranış ve sıra değişmez. Bekleme ifadeleri, araç kuralı düzenleyicisi ve onaylar ekranında tarayıcıda
  ekran görüntüsüyle duman denetimi.

**Adım 4 — B ve C (K2, K3 onaylanırsa).** Sahip: frontend-engineer.
- Dosyalar: B ve C tablolarındaki dosyalar. Elle yazılmış birleşim üretilen takma ada çevrilir (ölçüldü: değerler
  birebir aynı, davranış değişmez). Haritalar `enumMap`'e geçer. `DELIVERY` `d.status` için doğrudan arama
  (`DELIVERY[d.status]`), `w.last_status` için `lookup` kalır. `prices-panel` `KIND[price.kind]`.
- Test: değişen özelliklerin testleri, `tsc -b`, kural testleri. Görsel: koleksiyon belge durumu, ses kütüphanesi,
  webhook teslimleri duman denetimi.

**Adım 5 — S18 kural işlevleri.** Sahip: test-engineer (danışılan frontend-engineer).
- Dosyalar: `frontend/src/test/rules/enum-maps.ts` (`rawEnumKeyedMaps(root)`, `pendingEnumRows(root)`), gerekiyorsa
  `frontend/src/test/rules/sample.ts`'e sahte `*.gen.ts` desteği.
- Test: işlevler bu commit'te kayıtlı değil. test-engineer bugünkü ağaçta S18a için 0 ihlal, S18b için 0 bekleyen
  olduğunu ve sahte örnekte kırmızıyı, commit'lenmeyen bir koşuyla ölçer ve raporuna yazar. Tür denetleyicili
  programın süresi raporda.

**Adım 6 — S18 kaydı.** Sahip: frontend-engineer (danışılan test-engineer).
- Dosyalar: `frontend/src/code-standard.test.ts` (S18a tam yasak + kırmızı örnek, `redCount`; S18b `it.todo` bloğu),
  `docs/10-portal-tasarim.md` (S18 satırı; tespit tür denetleyicisiyle notu; "bekleyen" tanımı ve teslim ölçütü).
- Test: `npx vitest run src/code-standard.test.ts` → S18a yeşil, S18b 0 todo. Elle kırmızı ölçümü: geçici olarak
  bir haritayı `Record<…> = {…}`'a çevir → S18a kırmızı; bir haritaya fazla satır ekle → 1 todo, çıkış 0. Geri al.

**Adım 7 — anayasa ve süreç metinleri (anayasa değişikliği).** Taslak: planner (ayrı taslak, bu planın eki olarak
`docs/planlar/EN2-anayasa.md`, plan onayından sonra). Yürürlük: TL onaylı commit + anayasa değişikliği incelemesi
(§10). Adım 6'dan sonra, çünkü geri dönüş koşulu mekanizma yerindeyken sağlanır.
- `docs/adr/README.md`:
  - **ADR-098 ek 3:** kapalı listeden "yeni değer satırları ve çeviri karşılıkları" kalemi çıkar (ek 2 düzeltme 2'nin
    geri dönüş koşulu, kanıt S18).
  - Sıra kuralları (yeni değer: önce ön yüz; kaldırma: önce kaynak; teslimde bekleyen 0 / K4); B1 bulgusunun kapanışı.
  - Ek 1 ve ek 2 düzeltme 2–3 metinleri silinmez, "ek 3 ile daraldı / geçersiz kılındı" işareti alır
    (`docs/adr/README.md:4-5`).
  - **ADR-094 ek 8:** S18 kuralı ve tür denetleyicili tespit.
- `docs/ANAYASA.md` §4.2 › Kod standardı tablosu, ön yüz satırı: "S1–S17" → "S1–S18", "üretilen değer kümesine
  anahtarlı harita `enumMap` ile".
- `.claude/skills/team-workflow/SKILL.md`: kapalı listeden kalem çıkar; "Kaynak adımı tüketicinin derlemesini kırmaz"
  maddesinde enum sırası.
- `.claude/agents/planner.md` › İş bölümü enum maddesi; `.claude/agents/auditor.md` madde 11 ve teslim kapısına "S18
  bekleyen 0 ya da planda adıyla" maddesi; `.claude/skills/backend-gates/SKILL.md` (ölçüt aynı kalır, enum cümlesi
  güncellenir).
- `.claude/skills/frontend-gates/SKILL.md`: kapı komutunda iki `npx` satırı → `npm run gen:types`; Ortak yardımcılar
  tablosuna `frontend/src/lib/enum-map.ts::enumMap`; `features/collections/status.ts` örneği yeni desenle.
- Test: `cd backend && uv run pytest tests/test_agent_docs.py -q` (eskime testi), `python3 .github/scripts/tl_approval.py origin/main HEAD`.

## Anayasa / ADR etkisi

- ADR-098 ek 3 (kapalı liste daralır; enum değeri ekleme / kaldırma sırası; B1). Ek 1 ve ek 2 düzeltme 2–3 işaretlenir,
  silinmez.
- ADR-094 ek 8 (S18). ANAYASA §4.2 › Kod standardı tablosunda S18 ve süreç metinleri (adım 7).
- §11 madde 1 metni değişmez (istisna hâlâ "kapalı liste"; liste kısalır).
- Yeni bağımlılık yok, §8 tablosu değişmez. openapi-typescript zaten tabloda; yalnızca bayrak eklenir.
- Değişmezler (kiracı, model rolü, kısıt, saat dilimi, içerik logu) etkilenmez.

## Doğrulama

- Ön yüz (`frontend-gates`; bu aşamada üretim komutu `npm run gen:types`):

  ```bash
  set -o pipefail
  cd frontend
  npm ci --no-audit --no-fund
  npm run gen:types && git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts
  npx tsc -b --noEmit
  npm run lint
  npx prettier --check src e2e
  npx vitest run            # özet satırında S18 todo sayısı 0
  npm audit --omit=dev --audit-level=high
  ```

- Kanıt denemesi (teslim kapısı için, oturum dizininde): kopya ağaçta `WaitKind`'e yeni değer ekleyip yalnızca
  üretilen dosyaları güncelle; önce satır olmadan `tsc` kırmızı (eksik). Ardından "önce ön yüz" sırasını uygula
  (satır + çeviri, sonra değer): iki commit karşılığı da `tsc -b` ve `vitest run src/i18n-keys.test.ts src/code-standard.test.ts`
  yeşil. Aynısını değer kaldırma için yap. Bu, ADR-098 ek 3'ün kanıtıdır.
- Arka uç kapısı gerekmez (backend değişmiyor). `backend/tests/test_openapi_contract.py` `openapi.json`'u denetler;
  `openapi.json` değişmez.
- Görsel doğrulama: adım 3 ve 4'teki duman ekranları (ekran görüntüsü).
- E2E yok (TL istemedikçe). Ölçüm (RAG, asistan) yok.
- Teslim kapısı: denetmen, aşama sonunda push'tan önce. Adım 7 ayrı anayasa incelemesiyle.

## TL kararları / soruları

- **K1 — Desen hangisi?** Öneri: **(A)** `--enum-values` + `enumMap(xValues)<V>({...})`. Değer listesi üreticiden gelir.
  Dönen harita yalnızca güncel değerleri taşır, bu yüzden seçenek listeleri doğru kalır. Bekleyen rapor sözdizimseldir.
  Bedeli üretici bayrağı, CI satırı ve skill komutu.
  - Alternatif (B): yalnızca tip `enumMap<E, V>({...})`, üretici değişmez. Bekleyen rapor tür denetleyicisiyle çıkar.
    Ama çalışma anında fazla satır haritada kalır ve `Object.keys(MAP)` seçenek listelerinde bekleyen değer görünür
    (D'deki 5 yer ayrıca değişmeli).
  - Alternatif (C): TL'nin önerdiği yön (`Partial` + testte bekleyen). Önermiyorum, gerekçe Hazır çözüm notunda: sessiz
    yedek ya da kırmızı kaynak commit'i.
- **K2 — Elle yazılmış değer kümesi kopyaları (B, 5 tip) kapsama girsin mi?** Öneri: girsin (adım 4). Bugün yeni sunucu
  değerinde derleme kırılmıyor ama değer sessizce `undefined` görünüyor; üretilen takma ada geçince bütünlük derleyicide
  olur. Alternatif: ayrı plan. O zaman bu 5 harita S18 dışında kalır, desen "tek" olmaz.
- **K3 — Üretilen enum'da yedekli arama (C, 2 yer) kalksın mı?** Öneri: kalksın (`DELIVERY[d.status]`,
  `KIND[price.kind]`). Ek 2'nin reddettiği sessiz yedeğin bugünkü örnekleri bunlar. Alternatif: dokunma. Yeni teslim
  durumu "Bekliyor" görünmeye devam eder.
- **K4 — Teslim kapısında bekleyen satır.** Öneri: aşama sonunda S18 bekleyen 0 olmalı. Yalnızca planda değer adıyla
  ve gerekçeyle yazılmış bekleyene izin verilir (ör. ön yüz satırı bu aşamada, kaynak değeri sonraki aşamada).
  Denetmen teslim maddesi olarak adım 7'de yazılır. Alternatif: bekleyen yalnızca görünür kalsın, kapı aramasın
  (ölü satır birikebilir, §4.2.8).
- **K5 — Seçenek alt kümeleri ve `z.enum([...])` değişmez listeleri (E).** Öneri: bu planın kapsamı dışında. Bir kısmı
  bilinçli alt küme ve ayrı tasarım ister (ör. `z.enum(xValues)` ile üretilen diziden doğrulama). Alternatif: bu plana
  ekle (boyut büyür).
- **K6 — B1 (enum değeri kaldırmanın bugün kurala uygun yolu yok).** Öneri: EN2 yürürlüğe girene kadar enum değeri
  kaldıran iş planlanırsa planlayıcı durup TL'ye sorar. Kalıcı çözüm adım 7'deki ADR-098 ek 3. Alternatif: §17'ye açık
  boşluk satırı (anayasa değişikliği; EN2 kısa süreceği için önermiyorum).

## İzleme

| İstek / girdi | Madde |
|---|---|
| "frontend-engineer bunu da yap" (denetmen öneri 1 / 2 / 3: tek desen) | Tasarım › Desen; adım 3–6 (frontend-engineer) |
| Geri dönüş koşulu: "tek desene bağlanır ve yeni değer derlemeyi kırmadan eklenebilir" | S18a (tek desen, tam yasak); Sıra kuralları (yeni değer derlemeyi kırmaz); adım 7 (kalem listeden çıkar) |
| "Tamlığı sessizce gevşetme (§4.2.6)" | Desen: eksik satır derleme hatası; C'deki yedekler kalkar (K3); `Partial` kalkar (A18) |
| "Önerilen yön … değerlendir, uygun değilse alternatif" | Hazır çözüm notu › TL yönünün değerlendirmesi; K1 (A / B / C) |
| "Önce TypeScript, zod, openapi-typescript; yetenek iddiası kaynaktan" | Hazır çözüm notu (TS ölçümleri, `--enum` TS1294 / TS1132, `--enum-values` CLI kaynağı ve çıktısı, zod 4.6.7 denemesi, vitest todo tipi) |
| "Envanter: hepsini listele" | Bugün › Envanter A–E (tür denetleyicili tarama, 59 → 22) |
| "Sahipler: frontend-engineer, test-engineer; anayasa ayrı adım" | Adım 1, 3, 4, 6 frontend-engineer; adım 5 test-engineer; adım 2 devops (`ci.yml` sahibi); adım 7 anayasa |
| "Belge: docs/10 ve ön yüz kod standardı" | Adım 1, 3, 6 docs/10; adım 7 ANAYASA §4.2 tablosu, `frontend-gates` |
| `i18n-keys.test.ts` ilişkisi (denetim 3. tur) | Sıra kuralları: çeviri ön yüz adımında, satırla birlikte; Doğrulama › Kanıt denemesi |
