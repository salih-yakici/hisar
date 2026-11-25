# EN2 — Ön yüzde üretilen değer kümesine bağlı her tüketici tek desende: yeni değer yalnızca harita satırı ister, bütünlük derleyicide kalır

**Durum: sürüm 5 (2026-11-24). Sürüm 4'ün iki şartı ve iki önerisi işlendi; TL kararı K10. TL'ye gösterilecek,
denetmen tasarım kapısı (5. tur) bekliyor. Adım 3g ve 7b bu sürümün UYGUN kararını bekler.**
- **Sürüm 9 (2026-11-24).** Yalnızca adım 7c metni değişti.
  - 7c anayasa incelemesi (plan sürüm 8 @ e81a0f04) ŞARTLI UYGUN
    (`docs/denetim/2026-11-24-en2-7c-anayasa-incelemesi.md`, kayıt 58ae1945). İki şart ve üç öneri işlendi
    (§ "Sürüm 8 → 9").
  - Sürüm 8 @ e81a0f04 tasarım kapısı UYGUN (`docs/denetim/2026-11-24-en2-v8-tasarim.md`, kayıt adef0075).
  - 3i @ b565e7a4 reviewer GEÇER.
  - 7c anayasa incelemesi (2. tur) bekliyor.
- **Sürüm 8 (2026-11-24).** Sürüm 7 @ 14329308 ŞARTLI UYGUN (`docs/denetim/2026-11-24-en2-v7-tasarim.md`, kayıt 479a0ff0).
  - Üç şart ve dört öneri işlendi (§ "Sürüm 7 → 8").
  - Denetmen tasarım kapısı (8. tur) bekliyor; adım 3i ve 7c bu sürümün UYGUN kararını bekler.
- **Sürüm 7 (2026-11-24), taslak.** TL kararı (2026-11-24): "EN2'de adım 3i (Önerilen)".
  - Yeni adım 3i: reviewer'ın EN2 1–3g incelemesinde bulduğu elle kopya değer listeleri ve In / Out karışıklıkları.
    Bunlar yeni değerde derlemeyi kırmadığı için S18a'nın dışında kalıyor ve yeni değer sessizce görünmüyor.
  - Yeni adım 7c: ADR-098 ek 3 ve ADR-094 ek 8'in S18a kanıt ve kapsam cümlelerine kapsam notu (anayasa değişikliği).
    Denetmen notu: "S18a 0 ihlal" kanıtı enum haritası satırları için doğru, değer listeleri için eksik.
  - Uygulama durumu:
    - 3h @ 2be668dd, düzeltmesi @ 2265b183; 7b yürürlük @ 64ddff35.
    - Sürüm 6 kaydıyla iki düzeltme commit'i atıldı: 88ab6808 (frontend-engineer, as-lookup'lar) ve ba729d60
      (test-engineer, S18 araçları).
    - 3i'nin satır numaraları HEAD ba729d60'ta yeniden ölçülür; aşağıdaki tablo HEAD 64ddff35 ölçümüdür.
  - TL kararı K12 (2026-11-24): "Hepsi, üretilen diziden (Önerilen)".
  - Sürüm 6 @ ff679b3a UYGUN (`docs/denetim/2026-11-24-en2-v6-tasarim.md`). Denetmen tasarım kapısı (7. tur) bekliyor;
    adım 3i ve 7c bu sürümün UYGUN kararını bekler.
- **Sürüm 6 (2026-11-24).** TL kararı (2026-11-24): "Adım 3h ekle (Önerilen)".
  - Yeni adım 3h: `features/assistants/retrieval.ts` `RETRIEVAL_MODES` → `enumMap`. Sebep: 7b kanıt denemesi
    (`docs/planlar/EN2-anayasa-7b.md` § 1) ekleme senaryosu (C)'de `retrieval.test.ts`'in kırmızı olduğunu gösterdi.
  - "İleride" listesine `features/users/roles.ts` `ROLES` eklendi.
  - Sürüm 5 @ 46998d0d UYGUN (`docs/denetim/2026-11-24-en2-v5-tasarim.md`, kayıt baaa0f22). Adım 3g @ 8002faa8:
    S18 tabanı silindi, `enum-maps.test.ts` 0 ihlal / 0 todo.
  - Denetmen tasarım kapısı (6. tur) bekliyor. Adım 3h ve 7b bu sürümün UYGUN kararını bekler.
- Sürüm 4 @ de679a2e ŞARTLI UYGUN (`docs/denetim/2026-11-24-en2-v4-tasarim.md`). İki şart: null gerekçesi
  düzeltilecekti, `tsconfig.node.json` strict olacaktı. İşlendikleri yer: § "Sürüm 4 → 5". Sürüm 4'ün kendi kararı
  K9: "Yardımcı null satırı istemesin (Önerilen)".
- TL kararı K10 (2026-11-24): "Lint kuralı, ayrı iş (Önerilen)". EN2'den hemen sonra ayrı küçük bir plan açılır:
  `@typescript-eslint/no-non-null-assertion` (ADR-094 eki) ve bugünkü 8 `!` yeri. O plan yürürlüğe girene kadar
  `enumMap` aramasında `!` / `as` kullanımı bir inceleme maddesidir (reviewer ve teslim kapısı).
- **Uygulama durumu:**
  - 7a @ 6b2b84e1; düzeltmesi @ 50f9b01f; anayasa incelemesi 2. tur UYGUN @ 16d4e5f6.
  - Adım 1 @ 5f5b8296, adım 2 @ a42210e1, adım 5 @ 264ae452, adım 6 @ 0bafeeb0.
  - Adım 3a–3f @ fce46b6f, 97d40655, e915258c, d52a3ddb, 09b946a7, bff09793. 3f kısmi.
  - S18 tabanı 54 anahtardan 1'e indi (`call-detail.tsx` `CallDetail TS7053`).
  - Kalan dört yer yeni adım 3g'de (§ "Null kuralı"). 7b bekliyor.
- Sürüm 3 @ 9f901cfb UYGUN (`docs/denetim/2026-11-24-en2-v3-tasarim.md`). TL onayı: 2026-11-24 — "Onaylıyorum
  (Önerilen)".
- Sürüm 2 @ f688f91c ŞARTLI UYGUN (`docs/denetim/2026-11-24-en2-v2-tasarim.md`). Dört şart ve iki öneri işlendi
  (§ "Şart → madde (sürüm 2 kaydı)"). Şartlar mekanik; yeni TL kararı gerekmedi.
- Sürüm 1 @ d7c21b5c UYGUN DEĞİL (`docs/denetim/2026-11-24-en2-tasarim.md`). Dört bulgu ve iki öneri işlendi (§ "Şart →
  madde (sürüm 1 kaydı)").
- TL kararı (2026-11-24): "Kapsamı genişlet (Önerilen)". Form `z.enum` listeleri, dar parametre tipleri ve üretilen
  değerle indekslenen `as const` haritalar kapsama girer. Sürüm 1'deki K5'in öncülü ("E yeni değerde kırılmaz")
  ölçümle düştü; K5 kapandı.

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
| `features/mcp/schemas.ts:35` `MCP_AUTHS`, `:37` `IDENTITY_MODES`, `:100` `API_AUTHS` | `mcp/components/mcp-panel/connect-form.tsx:29`, `api-connection/credentials-parts.tsx:33` | `mcpConnectInAuthValues`, `identityModeValues`, `apiConnectInAuthValues` (üçü de eşit küme; `API_AUTHS` beş değerin beşini içerir, alt küme değil — sürüm 2 şartı 3) |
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
- Bilinçli alt kümeler (Tasarım › Desen 3). Ölçüm kopyasında yeniden doğrulandı: üretilen diziyle karşılaştırıldı ve
  derlendi.
  - `routes/_app/-analytics/outcome-page.tsx:26` `KINDS` = `runOutcomeValues` eksi `cancelled`. Sıra üretilen sırayla
    aynı.
  - `features/mcp/components/api-connection/manual-operations.tsx:13` `METHODS` = `apiManualOperationInMethodValues`
    eksi `head`. Sıra aynı.
  - `features/analytics/overview.ts:8` `CHANNEL_ORDER` (+ `:9` `CHANNEL_COLORS: Record<string, string>`) =
    `channelValues` eksi `eval`, `preview`. Sıra farklı (portal, api, task, voice, embed); grafik sırası ve rengi
    korunmalı.
  - `features/mcp/schemas.ts:100` `API_AUTHS` alt küme değil. Ölçüldü: `apiConnectInAuthValues` =
    `["none","bearer","api_key_header","api_key_query","basic"]`, `API_AUTHS` bu beşini içerir; hiçbir üretilen auth
    kümesinde `"oauth"` yok. Doğrudan `apiConnectInAuthValues` olur.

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
Yalnızca ön yüz. Yardımcı `frontend/src/lib/enum-map.ts`'de. Planlayıcı aracı `frontend/scripts/enum-trial.ts`'de
(`tsconfig.node.json` ve eslint kapsamında).
Kural işlevi `frontend/src/test/rules/enum-trial.ts`'de. Sözleşme, göç, olay ve dış API değişikliği yok.

### Desen

**1) Harita: `enumMap`** (tek `as`, bulgu 4).

```ts
/**
 * Üretilen değer kümesine anahtarlı harita (S18; ADR-094 ek 8). Eksik satır derleme hatasıdır. Kümede olmayan
 * (bekleyen) satır derlenir ama dönen haritaya girmez; sıra satırların yazıldığı sıradır.
 * `values`: üretilen `<ad>Values` dizisi (openapi-typescript `--enum-values`), elle liste değil.
 */
export function enumMap<A extends string>(values: ReadonlyArray<A | null>) {
  const known = new Set<string>(nonNullValues(values))
  return <V, E extends A = A>(rows: Record<E, V> & Record<string, V>): Record<E, V> =>
    // Tek tip dönüşümü: rows E'nin bütün anahtarlarını içerir (derleyici denetledi); süzgeç yalnızca fazlayı atar
    Object.fromEntries(Object.entries(rows).filter(([key]) => known.has(key))) as Record<E, V>
}

/** Üretilen dizideki null üyeyi atar (satır içi `(…) | null` alanlarının `*AnyOf0Values` dizisi); `as` yok. */
export function nonNullValues<A extends string>(values: ReadonlyArray<A | null>): A[] {
  return values.filter((v): v is A => v !== null)
}
```

Sürüm 4'te `values` `ReadonlyArray<A | null>` oldu ve `nonNullValues` eklendi (K9; § "Null kuralı"). Null'sız
dizilerde davranış aynıdır: `A` aynı çıkarılır, süzgeç hiçbir şey atmaz.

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
- Dizi null içeriyorsa (`*AnyOf0Values`): `z.enum(nonNullValues(xValues))`. Null, `as` ile değil, tip yüklemli
  süzgeçle atılır (K9).
- Seçenek listeleri ve `WEBHOOK_EVENTS` gibi değer listeleri doğrudan `xValues` kullanır.

**3) Alt küme: tip yüklemli süzgeç ve gerekçe yorumu** (sürüm 2 örneği yanlıştı; aşağıdakiler gerçek alt küme).

```ts
// İptal edilen koşunun sonuç sayfası yok; yeni sonuç türü kendiliğinden sayfa kümesine girer
const KINDS = runOutcomeValues.filter((o): o is Exclude<RunOutcome, "cancelled"> => o !== "cancelled")
// Elle işlem formunda HEAD sunulmaz
const METHODS = apiManualOperationInMethodValues.filter((m): m is Exclude<Method, "head"> => m !== "head")
// Grafik kanalları: sıra ve renk satır sırasından; değerlendirme ve önizleme grafikte yok; yeni kanal renk satırı ister
export const CHANNEL_COLORS = enumMap(channelValues)<string, Exclude<Channel, "eval" | "preview">>({
  portal: "var(--chart-1)", api: "var(--chart-2)", task: "var(--chart-3)", voice: "var(--chart-5)", embed: "var(--chart-4)",
})
```

Ölçüm kopyasında `tsconfig.app.json` ile denendi (gerçek `--enum-values` çıktısı, `enumMap`):
- üç biçim tanısız derlendi;
- `(typeof KINDS)[number]`'a `"cancelled"` ataması `@ts-expect-error` ile reddedildi;
- `API_AUTHS: ReadonlyArray<ApiAuth> = apiConnectInAuthValues` tanısız derlendi;
- sürüm 2 örneği (`apiConnectInAuthValues.filter((a) => a !== "oauth")`) `TS2367 … have no overlap` verdi; bu,
  denetmenin bulgusunu doğruluyor.

`Exclude` anlamı açıktır: dışlanan adla yazılır, yeni değer kendiliğinden kümeye girer ve sessizce düşmez (K8).
`CHANNEL_ORDER` `CHANNEL_COLORS`'ın satır sırasından türetilir. `enumMap` satır sırasını korur, yeni kanal için de renk
satırı derleme zamanında istenir.

**4) Dar tip → üretilen takma ad.** D ve E'deki yerel birleşimler ve elle kopyalar
`components["schemas"][…]` takma adına geçer. Ölçüldü: değerler birebir aynı, davranış değişmez.

**5) Yedekli arama (F):** `DELIVERY[d.status]`, `KIND[price.kind]`. `w.last_status` (`string | null`) `lookup`'la
kalır.

### Null kuralı (K9, sürüm 4)

**Durum (3f'te ölçüldü).** Dört yer desene girmedi:
- `CheckOut.result`: `features/analytics/components/call-detail.tsx` `RESULT_TONE` ve `features/analytics/calls.ts`
  `CHECK_RESULTS`. S18 tabanında kalan tek satır budur.
- URL parametreleri: `routes/_app/-analytics/calls-list-page.tsx:28,29,32` (`reason`, `sentiment`, `check_result`) ve
  `routes/_app/voice_.batches.$batchId.tsx:14` (`sentiment`).
- `features/voice/types.ts:25` `Sentiment` ve `features/voice/components/batch-status-parts.tsx:21` `SENTIMENT`.
- `components/shared/chat/answer-feedback.tsx:15` `REASON_VALUES`.

Dördünde de arka uç alanı satır içi `("a" | "b") | null` birleşimi. Üretici bunun için yalnızca `*AnyOf0Values` adlı bir
dizi veriyor ve tipi null içeriyor (`api-types.gen.ts:19804` `checkOutResultAnyOf0Values`, `:19819`, `:19783`).
Sürüm 3 imzası `ReadonlyArray<A>` bunu reddediyor. Ölçüldü: `TS2345 … readonly ("uydu" | "uymadi" | "gecersiz" |
null)[]' is not assignable to parameter of type 'readonly string[]'`. `z.enum` de reddediyor (`TS2769`).

**Kural (TL kararı K9, 2026-11-24: "Yardımcı null satırı istemesin (Önerilen)"):**
- `enumMap(values: ReadonlyArray<A | null>)` null üyeyi eşleme anahtarı saymaz. Harita null için satır istemez ve
  null ile indekslenemez.
- Form ve seçenek listesi null'ı `nonNullValues` ile, tip yüklemli süzgeçle atar (`as` yok).
- **Alanın kendi tipi null'ı taşımaya devam eder.** Her kullanım yerinde boş durum, derleyicinin zorladığı bir
  denetimle ele alınır.

**Gerekçe (TL'nin sorusu: "null değeri neden atlıyoruz, sonradan nullpointer gibi hatalar olmasın"):**
1. Null bir küme üyesi değil, "değer yok" durumudur. Arayüzdeki karşılığı bir etiket değil, ayrı bir boş durum
   dalıdır; ör. `call-detail.tsx:177-181` bugün `c.result ? … : "Değerlendirilmedi"` yazıyor. Haritaya `null` satırı
   koymak bu dalı haritaya gömerdi. Ayrıca `Record` anahtarı `null` olamaz; bir dize vekili (`"null"`) gerekirdi ve bu
   yeni bir sihirli değer olurdu.
2. **Null atlanmıyor, derleyiciye devrediliyor.** Harita null'ı anahtar saymadığı için `MAP[alan]` yazımı, alan
   denetlenmeden derlenmez. Ölçüldü (ölçüm kopyası, gerçek `api-types.gen.ts`, `tsconfig.app.json`):
   - `TONE[c.result]` → `TS2538: Type 'null' cannot be used as an index type` ve
     `TS2538: Type 'undefined' cannot be used as an index type`;
   - `c.result ? TONE[c.result] : "neutral"` tanısız derlenir.

   Yani boş alanı denetlemeden haritaya bakmak derleme hatasıdır (TS2538). Bu, "boş alana haritadan bakıp `undefined`
   almak"tır; TL'nin sorduğu nullpointer'ın karşılığı. **Bu hata yalnızca `!` ya da `as` ile atlatılabilir.** Denetmen
   ölçtü: `TONE[c.result!]` ve `TONE[c.result as R]` tanısız derleniyor, alan boşsa çalışma anında `undefined`
   dönüyor. **Bu iki yazım bugün kuralla yasak değil:**
   - `eslint.config.js` yalnızca `tseslint.configs.recommended` kullanıyor, `no-non-null-assertion` kuralı yok;
   - üretim kodunda 8 `!` kullanımı var.

   Kalan risk TL kararı K10 ile kapanır:
   - EN2'den hemen sonra ayrı bir plan `@typescript-eslint/no-non-null-assertion` kuralını (ADR-094 eki) ve bugünkü
     8 yeri ele alır (§ "İleride").
   - O plan yürürlüğe girene kadar `enumMap` aramasında `!` / `as` bir inceleme maddesidir. reviewer her incelemede,
     denetmen teslim kapısında bakar.
3. Form tarafında `z.enum(nonNullValues(x))` çıktısının tipinde null yok. Ölçüldü: null ataması `@ts-expect-error`
   ile reddedildi. Alanın boş olabilmesi formda `.optional()` / `.nullable()` ile **açıkça** yazılır, sessizce değil.
4. Geçicidir: DZ6 bu kümeleri adlı enum'a aldığında üretici null'sız `<ad>Values` verir, çağrı yeri yalnızca dizi
   adını değiştirir. `nonNullValues` null'sız dizide hiçbir şey atmaz.

**Test** (`frontend/src/lib/enum-map.test.ts`, adım 3g; `tsc -b` test dosyalarını derlediği için tip denetimleri
`// @ts-expect-error` ile kalıcıdır, hata kaybolursa test kırılır):
- (a) null'lı diziyle `enumMap`: yalnızca null olmayan değerlerin satırları yeterli, null satırı istenmez (derlenir).
- (b) **boş alan denetlenmeden haritaya bakmak derleme hatası:** `T | null | undefined` tipli alanla
  `MAP[alan]` → `@ts-expect-error` (TS2538).
  - Bilgi satırı (testte yorum olarak): `MAP[alan!]` derlenir. Bu yazım kuralla değil incelemeyle yakalanır (K10);
    lint planı yürürlüğe girince eslint yakalar.
- (c) denetimle (`alan ? MAP[alan] : …`) derlenir ve doğru değeri verir.
- (d) eksik satır hâlâ hata (`@ts-expect-error`).
- (e) **null içeren sentetik bir diziyle** (ör. `const values: ReadonlyArray<"a" | "b" | null> = ["a", null, "b"]`):
  - `nonNullValues(values)` çalışma anında null'ı atar ve sırayı korur (`["a", "b"]`);
  - `z.enum(nonNullValues(values))` null'ı reddeder: hem `safeParse(null).success === false`, hem tipte
    `@ts-expect-error`.

  Not: üretilen `*AnyOf0Values` dizilerinde null çalışma anında yoktur, yalnızca tiptedir. Ör.
  `checkOutResultAnyOf0Values` değeri `["uydu","uymadi","gecersiz"]`. `nonNullValues` orada yalnızca tipi daraltır,
  bir şey atmaz. Çalışma anı davranışı bu yüzden sentetik diziyle sınanır.

Ön ölçüm: (a)–(e)'nin tip kısmı ölçüm kopyasında `tsconfig.app.json` ile tanısız derlendi; bütün `@ts-expect-error`
satırları gerçekten hata verdi.

### Mevcut davranış / görünür değişiklik

| Yer | Önce | Sonra | Ne zaman görünür |
|---|---|---|---|
| `webhooks-panel.tsx:278` `DELIVERY[d.status]` (K3) | Bilinmeyen durumda yedek "Bekliyor" rozeti (`?? DELIVERY.pending`) | Tip `d.status: DeliveryStatus`; bilinmeyen değer tipte yok. Çalışma anında gelirse `DELIVERY[x]` `undefined`, `s.tone` okuması hata verir ve rota hata ekranı (`__root.tsx` `errorComponent: RouteError`) görünür | Yalnızca sürüm kayması: açık sekmede eski ön yüz paketi, yeni değeri gönderen yeni arka uç. Aynı dağıtımda üretilen tip ile arka uç aynı olduğu için olmaz |
| `prices-panel.tsx:91` `t(KIND[price.kind])` (K3) | Bilinmeyen türde ham değer (`?? price.kind`) | Tip `ModelKind`; çalışma anında bilinmeyen değerde `t(undefined)` ve rozet boş kalır | Aynı (sürüm kayması) |
| Bütün `enumMap` haritaları (A, B) | EN2'den önce de `Record<E,V>` aramalarında aynıydı | Değişmez | Aynı |

- Değerlendirme: bu davranış A grubundaki 20 `Record` haritasının EN2'den önceki davranışıyla aynıdır. K3 yalnızca iki
  istisnayı genel desene çekti. Tip bilinmeyen değeri yasaklıyor: sessiz yedek kalktı.
- Sürüm kaymasındaki çökme riski TL'ye açıkça yazılır. EN2 bunu çözmez. Paket önbelleği ve sürüm uyarısı ayrı bir
  dağıtım konusudur; EN2 kapsamı genişlemez.
- Arayüzde görünür değişiklik normal kullanımda yok. Sıra ve etiketler 3a–3f'te korundu (görsel duman denetimi).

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
- **Kaldırma denemesi aracı (planlayıcı için, kural değil):** `npm run enum-trial -- --remove <Şema>=<değer>`.
  - Dosya `frontend/scripts/enum-trial.ts`; Node 24 `.ts` dosyasını tip ayıklamayla doğrudan koşar (CI Node 24,
    `ci.yml:120`).
  - **Denetim kapsamı (sürüm 2 şartı 2):** `frontend/tsconfig.node.json` `include`'a `"scripts"` eklenir, böylece
    `tsc -b` görür. eslint `files: ['**/*.{ts,tsx}']` `.ts`'i zaten kapsar.
  - Ölçüm kopyasında denendi: `include`'a `"scripts"` eklenip `scripts/enum-trial.ts`, `src/test/rules/…` modülünü
    `.ts` uzantısıyla içe aktardı. Sonuçlar:
    - `tsc -b` çıkış 0;
    - geçici `scripts/bad.ts` (`const x: number = "a"`) `TS2322` ve `TS6133` verdi, yani kapsamda;
    - eslint çıkış 0; kullanılmayan değişkenli dosyada 2 hata, yani kapsamda;
    - `node scripts/enum-trial.ts` çıkış 0.

  Aynı işlev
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
| `docs/adr/README.md` (ADR-094 ek 8), `docs/ANAYASA.md` §4.2 ve §15.32 | S18 kuralı | 7a |
| `docs/10-portal-tasarim.md` | Yığın › API tipleri (1); S18 satırı ve taban (6); S9 desen metni (3a) — frontend-engineer, kodla aynı commit'te, `Denetim:` satırıyla | 1, 6, 3a |
| `frontend/tsconfig.node.json` | `include`'a `"scripts"` | 6 |
| `frontend/src/test/rules/enum-trial.ts`, gerekirse `sample.ts` | S18a / S18b / kaldırma işlevi | 5 |
| `frontend/src/test/rules/enum-removal.ts` (sürüm 8 kaydı; ba729d60) | kaldırma denemesi ayrı modülde | 5 düzeltmesi |
| `frontend/src/enum-maps.test.ts`, `frontend/src/baselines/s18-enum-trial.json`, `frontend/scripts/enum-trial.ts` | kayıt, taban, araç | 6 |
| `frontend/src/lib/enum-map.ts` (+ test) ve A–F'nin dosyaları | desen | 3a–3f |
| `enum-map.ts` null kuralı (+ test), null'lı dört yer, taban silinir, docs/10 S9 | null kuralı | 3g |
| ADR-098 ek 3, `team-workflow`, `planner.md`, `auditor.md`, `backend-gates`, `frontend-gates` | kalem çıkışı, sıra | 7b |

## Adımlar (adım başı commit)

**Sıra:** 1 → 2 → 7a → 5 → 6 → 3a → 3b → 3c → 3d → 3e → 3f → 3g → 3h → 7b → 3i → 7c (sürüm 7). Uygulanan sıra için bkz. § "Uygulamadaki sapmalar".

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
- Belge (aynı commit, `Denetim:` satırıyla): `docs/10-portal-tasarim.md` Yığın › API tipleri: "`--enum-values`:
  değer kümeleri `<ad>Values` dizisi; form `z.enum(xValues)`".
- Not: adım 2'ye kadar `ci.yml` eski komutu taşır. Push aşama sonunda olduğu için zararsız (denetmen doğruladı).

**Adım 2 — CI aynı betiği koşar.** Sahip: devops.
- Dosya: `.github/workflows/ci.yml:126-127` → `npm run gen:types` (`git diff --exit-code` satırı aynı).
- Test: yerelde aynı komut → 0.

**Adım 7a — S18'in anayasa metni (anayasa değişikliği, koddan önce; bulgu 3).**
- Taslak: planner, `docs/planlar/EN2-anayasa-7a.md` (plan onayından sonra).
- Yürürlük: TL onaylı commit ve anayasa değişikliği incelemesi UYGUN; commit'i yönetici atar. Yalnızca anayasa / ADR
  yollarına dokunur, docs/10 içermez (sürüm 2 şartı 1). docs/10 frontend-engineer'ın alan belgesidir ve kodla aynı
  commit'lerde değişir: Yığın adım 1'de, S18 adım 6'da, S9 adım 3a'da.
- İçerik:
  - **ADR-094 ek 8:** S18a / S18b tanımı, tür denetleyicili tespit, test dosyası kapsamı, taban ve boşaltma
    (`EN2 3a–3f`), süre.
  - **ANAYASA §4.2 › Kod standardı tablosu**, ön yüz satırı: "S1–S17" → "S1–S18", "üretilen değer kümesi tüketimi
    `enumMap` / `xValues` ile (S18)"; denetleyen sütununa `frontend/src/enum-maps.test.ts`.
  - **§15.32** ön yüz listesine "S18 → EN2 3a–3f".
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
  - **tek değerli adlı şemalar ayrı sayılır (denetmen önerisi 1):** ayrımcı (discriminator) olarak kullanılan tek
    değerli şemaya `zz__` eklemek daralmayı kırıp yanlış ihlal üretebilir. Rapor tek değerli şemalardan gelen ihlalleri
    ayrı listeler, her birinin ayrımcı olup olmadığını söyler. Ayrımcıysa kapsamdan çıkarılması ADR-094 ek 8
    tanımına göre yapılır ve gerekçesi yazılır;
  - kırmızı örnek;
  - süre.

**Adım 6 — S18 kaydı ve araç.** Sahip: frontend-engineer (danışılan test-engineer).
- Dosyalar:
  - `frontend/src/enum-maps.test.ts`: S18a taban eşitliği ve kırmızı örnek; S18b `it.todo` bloğu; açık zaman aşımı.
  - `frontend/src/baselines/s18-enum-trial.json`: adım 5'te ölçülen bugünkü ihlaller.
  - `frontend/scripts/enum-trial.ts`, `frontend/tsconfig.node.json` (`include`'a `"scripts"`) ve `package.json`
    `enum-trial` betiği (`node scripts/enum-trial.ts`).
  - `docs/10-portal-tasarim.md` › Kod standardı: S18 satırı (tanım, bekleyen, test dosyası kapsamı, taban
    `s18-enum-trial`) ve tespitin tür denetleyicisiyle yapıldığı notu. Aynı commit, `Denetim:` satırıyla.
- Test:
  - `npx vitest run src/enum-maps.test.ts` → yeşil, 0 todo. Süre ve açık zaman aşımı yerelde ölçülür. **CI'daki süre
    teslim kapısından önce ilk CI koşusunda ölçülür (denetmen önerisi 2).** Zaman aşımı ölçülen değerin üstünde pay
    bırakacak biçimde ayarlanır, sayı adlı sabittir. Gerekirse ayar teslimden önce aynı aşamada düzeltilir.
  - Elle: bir haritaya fazla satır ekle → 1 todo, çıkış 0; geri al.
  - **Aracın denetim kapsamı (sürüm 2 şartı 2):**
    - `npx tsc -b --noEmit` çıkış 0;
    - `npm run lint` çıkış 0;
    - geçici olarak `scripts/enum-trial.ts`'e tip hatası koy → `tsc -b` kırmızı; kullanılmayan değişken koy →
      `npm run lint` kırmızı; geri al. Sonuçlar rapora yazılır.
  - `npm run enum-trial -- --remove Role=member` → planlayıcının ölçtüğü listeyle aynı.

**Adım 3a — yardımcı, paylaşılan bileşenler, kimlik ve kullanıcılar.** Sahip: frontend-engineer.
- Dosyalar:
  - `frontend/src/lib/enum-map.ts`, `frontend/src/lib/enum-map.test.ts`;
  - `components/shared/wait-phrases/wait-phrase-row.tsx` (A1);
  - `components/shared/chat/{action-approval,chat-conversation,answer-feedback}.tsx` (A2, D, C);
  - `lib/access-labels.ts` (B7), `lib/sso.ts` (B5);
  - `features/auth/components/user-menu.tsx` (B1);
  - `features/users/{schemas.ts, components/edit-user-dialog.tsx, components/user-resources.tsx, components/users-panel.test.tsx}` (C, A16, A21);
  - `src/baselines/s18-enum-trial.json` (bu dosyaların satırları silinir);
  - `docs/10-portal-tasarim.md` › Kod standardı S9 satırı: "üretilen kümeye anahtarlı harita `enumMap(xValues)<V>({…})`;
    `satisfies Record<…>` yalnızca yerel `as const` kümelerde; `lookup` yalnızca `string` anahtarda; taşınmamış yerler
    S18 tabanında (3f'te boşalır)". `Denetim:` satırıyla. Desen ilk kez bu commit'te kullanıldığı için belge koddan
    önce gelmez.
- Test:
  - `enum-map.test.ts`, davranış: eksik satır `// @ts-expect-error` (tsc -b test dosyalarını derler, hata kaybolursa
    kırılır); bekleyen satır derlenir ve dönen haritada yok; alt küme; sıra korunur.
  - `npx vitest run src/components/shared src/features/{auth,users}`.
  - S16 yeşil: `enumMap` üretimde kullanılıyor.
- Görsel: kullanıcı menüsü, kullanıcı düzenleme, bekleme ifadeleri (ekran görüntüsü).

**Adım 3b — bağlantılar (MCP / API).** Sahip: frontend-engineer.
- Dosyalar:
  - `features/mcp/tool-rule-labels.ts` (A8–A10), `features/mcp/connection-status.ts` (A13, A14);
  - `features/mcp/schemas.ts` (`MCP_AUTHS`, `IDENTITY_MODES`, `API_AUTHS` → doğrudan üretilen dizi);
  - `features/mcp/components/api-connection/manual-operations.tsx` `METHODS` → `Exclude<…, "head">` süzgeci (Desen 3);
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
  - taban dosyası boşalır ve silinir (S18a tam yasak). **Uygulamada kısmi kaldı:** 1 anahtar ve 4 yer 3g'ye geçti.
- Rota değişikliği için `npx vite build` önce.
- Test: `npx vitest run src/features/{ops,voice,analytics} src/routes/ops src/routes/_app`; `src/enum-maps.test.ts` →
  taban yok, 0 ihlal, 0 todo.
- Görsel: şablon ayrıntısı, ses kayıt listesi, çağrı ayrıntısı.

**Adım 3g — null'lı satır içi kümeler (sürüm 4).** Sahip: frontend-engineer.
- Dosyalar:
  - `frontend/src/lib/enum-map.ts`: `values: ReadonlyArray<A | null>`, `nonNullValues`.
  - `frontend/src/lib/enum-map.test.ts`: § "Null kuralı" testi (a)–(e).
  - `features/analytics/components/call-detail.tsx` (`RESULT_TONE` → `enumMap(checkOutResultAnyOf0Values)`; boş dal
    aynı kalır).
  - `features/analytics/calls.ts` (`CHECK_RESULTS: Record<string, string>` → `enumMap`).
  - `routes/_app/-analytics/calls-list-page.tsx:28,29,32` ve `routes/_app/voice_.batches.$batchId.tsx:14`:
    `z.enum(nonNullValues(<…AnyOf0Values>)).optional().catch(undefined)`.
  - `features/voice/types.ts:25` `Sentiment` → `NonNullable<…["query"]["sentiment"]>` takma adı;
    `features/voice/components/batch-status-parts.tsx:21` `SENTIMENT` → `enumMap`.

    Yanıt alanı `sentiment: string | null` (adlı enum değil). Bu yüzden yanıttan gelen değerin `SENTIMENT`'te
    araması `lookup`'la kalır (docs/10 S9 "serbest anahtar").
  - `components/shared/chat/answer-feedback.tsx:15` `REASON_VALUES` → `nonNullValues(feedbackInReasonAnyOf0Values)`.
  - `frontend/src/baselines/s18-enum-trial.json`: son satır silinir, dosya silinir (S18a tam yasak).
  - `frontend/tsconfig.node.json`: `"strict": true` (sürüm 4 şartı 2). Denetmen ölçtü:
    `tsc --noEmit -p tsconfig.node.json --strict` 0 hata (`vite.config.ts`, `playwright.config.ts`, `e2e`, `scripts`).
  - `docs/10-portal-tasarim.md` › Kod standardı S9: null kuralı ("satır içi `(…) | null` kümesinde `enumMap` null
    satırı istemez, form listesi `nonNullValues`; boş durum kullanım yerinde derleyicinin zorladığı denetimle") ve
    "taşınmamış yerler S18 tabanında" ifadesinin kaldırılması. Aynı commit, `Denetim:` satırıyla.
- Rota arama parametresi değiştiği için önce `npx vite build`, sonra `tsc -b`.
- Test:
  - `npx tsc -b --noEmit` → 0 (`tsconfig.node.json` strict dahil);
  - `npx vitest run src/lib/enum-map.test.ts src/features/{analytics,voice} src/components/shared/chat src/routes/_app`;
  - `src/enum-maps.test.ts` → taban yok, 0 ihlal, 0 todo;
  - ortak kapı.
- Görsel: çağrı ayrıntısı (kalite listesi; "Değerlendirilmedi" dalı), çağrı listesi süzgeçleri, kayıt ayrıntısı
  duygu süzgeci.

**Adım 3h — arama kipi seçenekleri desende (sürüm 6; TL kararı "Adım 3h ekle (Önerilen)").** Sahip: frontend-engineer.
- **Neden:** 7b kanıt denemesi (HEAD 8002faa8 kopyası) `RetrievalMode`'a değer eklenince kaynak commit'inde (C) şunu
  gösterdi:
  - `tsc -b`, `i18n-keys` ve `enum-maps` yeşil;
  - ama `features/assistants/retrieval.test.ts` kırmızı.

  `RETRIEVAL_MODES: readonly { value: RetrievalMode; … }[]` elle yazılmış bir değer listesidir; testi `openapi.json` ile
  küme eşitliği ister. Ön yüz önce davranamaz (yeni değer listede `TS2322`), kaynak önce davranınca test kırılır. Bu,
  ek 2 düzeltme 2'nin `Record` çıkmazının test düzeyindeki karşılığıdır. S18a görmez, çünkü kırılma derlemede değil
  (`docs/planlar/EN2-anayasa-7b.md` § 1).
- **Dosyalar:**
  - `frontend/src/features/assistants/retrieval.ts`:
    - `RETRIEVAL_MODE_ROWS = enumMap(retrievalModeValues)<{ rank: number; label: string; help: string }>({ routed, auto, always })`;
    - `RETRIEVAL_MODES = retrievalModeValues.map((value) => ({ value, ...RETRIEVAL_MODE_ROWS[value] })).sort((a, b) => a.rank - b.rank)`.
    - Sihirbaz sırası (`routed`, `auto`, `always`) `rank`'la korunur.
    - `DEFAULT_RETRIEVAL_MODE`, `RECOMMENDED_RETRIEVAL_MODE` ve `retrievalLabel` aynı kalır.
  - `frontend/src/features/assistants/retrieval.test.ts`: `openapi.json` küme eşitliği yerine desen testi. Seçenekler
    `retrievalModeValues` ile aynı, sıra `rank`'tan. Varsayılan / önerilen denetimleri ve `DefinitionIO.retrieval_mode`
    varsayılan eşitliği kalır. Ölçümde test değiştirilmeden de yeşildi; desen testi, kaynağı dosyadan okumak yerine
    üretilen diziye bağlar.
  - `docs/10-portal-tasarim.md`: değişiklik gerekmez (S9 metni `enumMap` desenini zaten anlatıyor).
- **Kanıt** (oturum kopyasında ön ölçüm, HEAD 8002faa8 + yukarıdaki değişiklik; kapı `tsc -b` +
  `vitest run src/i18n-keys.test.ts src/enum-maps.test.ts src/features/{assistants,users,auth}`; kaynak değişikliği
  `openapi.json` / `ops-openapi.json` + `--enum-values` ile yeniden üretim):

  | Senaryo | `tsc -b` | vitest |
  |---|---|---|
  | 3h tabanı (değer değişikliği yok) | 0 | 0 (85 passed; `retrieval-card.test.tsx` klavye sırası testi yeşil) |
  | (A) önce kaynak (`RetrievalMode` += `hybrid`, `Role` += `auditor`), satır yok | 2: yalnızca `enumMap` satırları `TS2345` (`retrieval.ts`, `user-menu.tsx`, `users-panel.test.tsx`) | 0 |
  | (B) önce ön yüz (satırlar + `locales/en` çevirileri), kaynak değişmeden | 0 | 0, 2 todo (`RETRIEVAL_MODE_ROWS.hybrid`, `ROLE_LABEL.auditor`) |
  | (C) ardından kaynak | 0 | 0, 0 todo |

- **Test:**
  - `npx tsc -b --noEmit` → 0;
  - `npx vitest run src/features/assistants src/enum-maps.test.ts src/i18n-keys.test.ts` → 0, 0 todo;
  - ortak kapı.
- **Görsel:** asistan sihirbazı › arama kipi kartı (sıra, "Önerilen" rozeti, klavyeyle seçim).

**Adım 7b — kapalı listenin daralması (anayasa değişikliği, adım 3h'den sonra).**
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

**Adım 3i — elle kopya değer listeleri ve In / Out dizileri (sürüm 7; TL kararı "EN2'de adım 3i (Önerilen)").** Sahip:
frontend-engineer.

**Neden.** reviewer'ın EN2 1–3g incelemesi (ORTA / DÜŞÜK) elle yazılmış değer listeleri buldu. Bu listeler yeni
değerde derlemeyi kırmaz; S18a bu yüzden onları görmez ve yeni değer seçeneklerde sessizce görünmez (§4.2.6). Ayrıca
iki form, Out şemasının dizisini kullanıyor. 3h dersi: hedef üretilen dizi ya da `Exclude` alt kümesidir; sıra
korunacaksa `rank` / `enumMap` satır sırası kullanılır; testte sabit tam dizi yoktur.

**Yerler ve hedef** (HEAD 64ddff35'te ölçüldü; uygulamada HEAD ba729d60'ta, yani 88ab6808 ve ba729d60 düzeltme commit'lerinden sonra, yeniden ölçülür):

| Yer | Bugün | Hedef | Görünen davranış |
|---|---|---|---|
| `frontend/src/features/ops/components/tenants-panel.tsx:19` `FILTERS` (+ `frontend/src/features/ops/status.ts` `STATUS`) | `(TenantStatus \| "")[]` değişmez listesi (ops) | `["", ...tenantStatusValues sıralı]`; sıra mevcut `ops/status.ts` `STATUS` satırlarına eklenen `rank` alanından (`active` 1, `suspended` 2, `pending_approval` 3, `provisioning` 4, `rejected` 5). Ayrı bir `FILTER_RANK` haritası yok (sürüm 7 önerisi 1) | Sıra korunur (etkin, askıda, onay bekliyor, kuruluyor, reddedildi). Yeni durum tek satır ister: `STATUS` satırı (etiket, ton, `rank`), önce ön yüz |
| `frontend/src/features/mcp/components/api-connection/operation-picker.tsx:15` `ORDER` (`:79` `ORDER.slice(ORDER.indexOf(op.kind))`) | `ApiKind[]` değişmez listesi. Yeni türde `indexOf` → −1, `slice(-1)` yalnızca `destructive` döner (yanlış) | `KINDS` satırına `rank`; seçenekler `operationKindValues.filter((kk) => KINDS[kk].rank >= KINDS[kind].rank)`, `rank`'a göre sıralı | Sınıf yalnızca yükseltilebilir kuralı korunur; yeni tür `KINDS` satırı (`rank`, etiket, ton) ister; −1 hatası kalkar |
| `frontend/src/features/skills/schemas.ts:18` `TOOL_SCOPES` (+ `skill-editor/fields-parts.tsx:108` `Record<(typeof TOOL_SCOPES)[number], string>`, `skill-editor.tsx:39` `as SkillValues["tool_scope"]`) | Değişmez `as const` liste; etiketler `Record`; Out değerleri (`string[]`) `as` ile daraltılıyor | `TOOL_SCOPES = skillInTool_scopeValues` (sıra aynı); etiketler `enumMap(skillInTool_scopeValues)<string>`; `as` yerine tip yüklemli süzgeç `isToolScope` (`schemas.ts`, `new Set<string>(skillInTool_scopeValues)`) | Sıra aynı. `TenantSkillOut.tool_scope` üretilen tipte `string[]`; saklanan değer `SkillIn` ile doğrulandığı için kümededir. **Kümede olmayan kapsamın düzenlemede düşmesi bilinçlidir, uyarı konmaz** (sürüm 7 önerisi 2). Gerekçe: böyle bir değer yalnızca kümeden kaldırılmış bir kapsamdır. Kaldırma, ek 3 madde 3'ün planlı akışıdır ve adım 1'i bu durumu iş listesine yazar. Sunucu `SkillIn` doğrulamasında kümede olmayan kapsamı zaten reddeder; tutmak kaydı kırar, düşürmek sunucunun yeni kümesiyle tutarlıdır. Yön de güvenlidir: daha az araç yetkisi |
| `frontend/src/features/guardrails/components/guardrails-panel/custom-rules.tsx:91` `["keyword","pattern"]` (+ `:61`, `:102`, `:114`, `:121`, `:124`, `:138-140` ikili üçlü ifadeler; `features/guardrails/schemas.ts:40` `if (rule.kind === "keyword") … else`) | Değişmez liste; tür başına metin ve doğrulama `keyword ? … : …` ile. Yeni tür sessizce "kalıp" gibi davranır | `RULE_KINDS = guardrailCustomRuleIOKindValues`; tür başına satır `enumMap(guardrailCustomRuleIOKindValues)<{ button; badge; valueLabel; help; placeholder; maxLength; mono; check }>` (doğrulama işlevi satırda) | Sıra aynı (keyword, pattern). Yeni tür satır ister: metin, sınır ve doğrulama açıkça yazılır |
| `frontend/src/features/webhooks/components/webhooks-panel.tsx:118` varsayılan olaylar | Değişmez üç olay | `events: [...webhookInEventsValues]` (K12, TL kararı "Hepsi, üretilen diziden (Önerilen)") | Bugünkü davranışla aynı (üç olayın hepsi seçili). Yeni olay varsayılan seçili gelir |
| `frontend/src/features/tenant/schemas.ts:18-19` | `z.enum(ssoConfigOutProtocolValues / ssoConfigOutProviderValues)` (Out) | `ssoInProtocolValues`, `ssoInProviderValues` (form `SsoIn` gönderir) | Değerler bugün aynı; In / Out ayrışırsa form doğru kümeyi kullanır |
| `frontend/src/features/mcp/schemas.ts:91` kimlik yenileme formu | `z.enum(mcpConnectInAuthValues)`; uç `McpCredentialsIn` alır | `z.enum(nonNullValues(mcpCredentialsInAuthAnyOf0Values))` (K9 null kuralı) | Değerler bugün aynı; null formda yok |

**K12 — webhook varsayılan olayları.** TL kararı (2026-11-24): "Hepsi, üretilen diziden (Önerilen)". Bugün de bütün
olaylar varsayılan seçili; yeni olay da seçili gelir ve kullanıcı formda çıkarabilir. Reddedilen: bilinçli alt küme
(`Exclude` ve gerekçe).

**Kanıt (oturum kopyasında, HEAD 64ddff35 + yukarıdaki değişiklikler).**

Yöntem 7b kanıt denemesiyle aynı. Ön yüz kopyası kuruldu. `openapi.json` / `ops-openapi.json`'da aynı değer kümesini
taşıyan her `enum` listesine yeni değer eklendi, ardından `--enum-values` ile yeniden üretildi. Eklenen değerler:

| Küme | Yeni değer |
|---|---|
| `TenantStatus` (api ve ops) | `archived` |
| `OperationKind` | `admin` |
| skill `tool_scope` | `memory` |
| guardrail özel kural türü | `regex` |
| webhook olayları | `run.cancelled` |
| SSO sağlayıcı (api ve ops) | `keycloak` |
| MCP kimlik türü | `oauth2` |

Kapı: `tsc -b`, ardından vitest. vitest kümesi: `i18n-keys`, `enum-maps`, ops / mcp / skills / guardrails / webhooks /
tenant özellik testleri ve bir sonda testi. Sonda şunları denetler:
- `FILTERS`, `kindOptions("read")`, `TOOL_SCOPES`, `RULE_KINDS` ve webhook dizisinde yeni değer var mı;
- `z.enum(ssoInProviderValues)` ve `mcpCredentialsSchemaFor(null)` yeni değeri kabul ediyor mu.

Sonuçlar:

| Senaryo | `tsc -b` | vitest | Ayrıntı |
|---|---|---|---|
| 3i tabanı | 0 | 0 | `18 passed`, `61 passed` |
| (A) önce kaynak, ön yüz satırı yok | 2 | 1 | `tsc` yalnızca yedi `enumMap` `rows` argümanında `TS2345` (`operation-picker.tsx`, `tenants-panel.tsx`, `ops/status.ts`, `fields-parts.tsx`, `tenant-summary.tsx`, `webhooks-panel.tsx`, `lib/sso.ts`). Beklenen: sıra "önce ön yüz" |
| (B) önce ön yüz: yedi haritaya satır + `locales/en` çevirileri | **0** | **0** | `61 passed`, 7 todo (bekleyen satırlar); sonda: yeni değerler henüz seçeneklerde yok |
| (C) ardından kaynak | **0** | **0** | `61 passed`, 0 todo; **sonda: yeni değerler seçeneklerde görünüyor** (`FILTERS` `archived`, `kindOptions("read")` `admin`, `TOOL_SCOPES` `memory`, `RULE_KINDS` `regex`, varsayılan olaylarda `run.cancelled`, SSO `keycloak` ve MCP `oauth2` form doğrulamasında kabul) |

Ölçümde çıkan test dersi (3h dersinin tekrarı): `features/webhooks/components/webhooks-panel.test.tsx` iki yerde sabit
tam liste kullanıyor, bu yüzden (C)'de kırmızı:
- `:65` gövde `["run.requires_action", "run.failed"]`;
- `:78-79` üç adın tek tek seçimden çıkarılması.

Kopyada şöyle düzeltildi ve yeşil oldu:
- gövde `webhookInEventsValues.filter((e) => e !== "run.completed")`;
- grup içindeki bütün onay kutuları `within(group).getAllByRole("checkbox")` ile.

Bu iki düzeltme 3i'nin parçasıdır. Kanıt sürüm 7 tasarımıyla ölçüldü (ayrı `FILTER_RANK` haritası). Sürüm 8'de `rank` `ops/status.ts` `STATUS` satırına taşındı; bu yüzden (A)'da `tenants-panel.tsx` ile `ops/status.ts` ayrı ayrı değil, tek satır kırılır. Uygulamada HEAD ba729d60 üzerindeki yeniden ölçüm bunu gösterecek. Guardrail tür satırı (metin ve doğrulama) kanıtta yalnızca `RULE_KINDS` görünürlüğüyle
denendi; satır haritasının kendisi 3i'de yazılır ve testi aşağıdadır.

**Test planı** (§9 birim; değişikliği yapan sahip yazar):
- Sürüm 8 taraması: test planındaki bütün beklentiler küme eşitliği, göreli sıra ya da `rank` kuralıyla yazıldı. Tek
  sabit beklenti ("`destructive` için tek seçenek") `rank` kuralına çevrildi.
- Değer listesi denetimleri sabit tam liste kullanmaz: küme eşitliği üretilen diziyle, göreli sıra bilinen değerlerle
  yapılır, `rank` farklı ve artan olur (3h biçimi).
- `features/ops`: `FILTERS` ilk öğe `""`; kalan küme `tenantStatusValues` ile eşit; sıra `STATUS[x].rank` artan; bilinen
  beşin göreli sırası korunuyor.
- `features/mcp`: `kindOptions(kind)` her tür için, `rank`'ı o türünkinden küçük olmayan türleri `rank` sırasıyla verir;
  en yüksek `rank`'lı tür yalnızca kendisini verir. Test türleri `operationKindValues` ve `KINDS` satırlarından türetir,
  `destructive` adı yalnızca bilinen türlerin göreli sırasında geçer (sabit beklenti yok, 3h dersi; sürüm 7 şartı 2).
  Bugünkü −1 hatasının regresyon testi bilinmeyen tür yerine `rank` kuralıyla yazılır.
- `features/skills`: `TOOL_SCOPES` küme eşitliği; `isToolScope` kümedeki değeri kabul eder, kümede olmayanı süzer;
  `skill-editor` formuna yükleme `as` olmadan derlenir.
- `features/guardrails`: `checkRule` tür satırıyla; `keyword` ve `pattern` için bugünkü iletiler ve sınırlar aynı
  (mevcut `schemas.test.ts` yeşil kalır); tür düğmeleri `RULE_KINDS`'tan.
- `features/webhooks`: yukarıdaki iki test düzeltmesi; varsayılan seçili olaylar `webhookInEventsValues` ile eşit.
- `features/tenant`, `features/mcp/schemas.test.ts`: form şeması In dizileriyle; null kimlik türü formda reddedilir.
- Kapılar: `npx tsc -b --noEmit`; `npx vitest run src/enum-maps.test.ts src/i18n-keys.test.ts src/features/{ops,mcp,skills,guardrails,webhooks,tenant}`;
  ortak kapı; `src/enum-maps.test.ts` 0 ihlal, 0 todo.
- Görsel: kurum süzgeci, işlem sınıfı seçimi, skill araç kapsamı, özel kural türleri, webhook ekleme formu (ekran
  görüntüsü). Sıra ve metin değişmemeli.
- Belge (aynı commit, `Denetim:` satırıyla): `docs/10-portal-tasarim.md` S18a satırındaki "elle kopya tip … yakalanır"
  ifadesi daraltılır: S18a yalnızca yeni değerde derlemeyi kıran tüketiciyi yakalar; değer listeleri `xValues`'tan
  türetilir (S9 / S18 deseni) ve kalan elle kopyalar "İleride" kural adayıdır.

**Adım 7c — ek 3 ve ADR-094 ek 8 kapsam notu (anayasa değişikliği, 3i'den sonra; ayrı taslak dosyası yok, metin burada).**
- Yürürlük: TL onaylı commit ve anayasa değişikliği incelemesi.
- `docs/adr/README.md`, ADR-098 ek 3 › Gerekçe'nin "adım 1 atlanınca kırmızı (`TS2367`)." cümlesinin ardına (sürüm 9, inceleme
  önerisi 1: not (a) ile (b) arasına girmez):

  ```markdown
  [**kapsam notu (EN2 adım 7c):** S18a yalnızca yeni değerde derlemeyi kıran tüketiciyi ölçer. Yeni değerde
  derlemeyi kırmayan elle kopya değer listeleri (değişmez dizi, ikili üçlü ifade) S18a'nın dışındadır. EN2 3i'deki yedi
  yeri üretilen diziye (`<ad>Values`) ya da `Exclude` alt kümesine çekti; kalan bilinen elle kopyalar (`ROLES`,
  `CollectionAccess`) EN2 › İleride'de. Ek 3'ün kararı (kalem çıkışı, sıra kuralları) değişmez; yeni elle kopya için
  kural adayı EN2 › İleride'dedir. Geri dönüş koşulundaki "S18a dışına çıkan tüketici deseni" yeni değerde derlemeyi
  kıran desendir; derlemeyi kırmayan elle kopya kaynak commit'ini kırmadığı için kalemin geri dönüşünü gerektirmez.]
  ```

- `docs/adr/README.md`, ADR-094 ek 8 › S18a maddesindeki "Biçimden bağımsızdır (`Record`, `satisfies`, `as const` +
  indeksleme, form `z.enum`, dar parametre, elle kopya tip)." cümlesinin ardına:

  ```markdown
  [**kapsam notu (EN2 adım 7c):** "biçimden bağımsız" yalnızca yeni değerde derlemeyi kıran biçimler içindir; yeni
  değerde kırılmayan elle kopya değer listesini S18a görmez (ADR-098 ek 3 kapsam notu). S18a, denemenin değer eklemediği
  `enumMap` çağrısını da ihlal sayar: üretilen `<ad>Values`'a başvuran (yayma dahil) her `enumMap` çağrısının `rows`'unda
  deneme tanı üretmelidir, üretmeyen çağrı ihlaldir; tamamen elle değer dizisiyle kurulan çağrıyı S18a görmez
  (`enum-map.ts` belge yorumundaki "elle liste değil" koşulu inceleme maddesidir). Üretilen dosya eksikse ya da aynı
  adlı dizi iki dosyada farklıysa S18 hata verir (EN2 ba729d60, reviewer düzeltmesi).]
  ```

- Gerekçe: denetmen notu ve reviewer bulguları. Ek 3'ün geri dönüş koşulu ("yeni değer derlemeyi kırmadan
  eklenebilir") hâlâ sağlanıyor. Eksik olan, "tek desen" iddiasının kapsamının yazılmamış olmasıydı.
- Reddedilenler:
  - ek 3 kararını geri almak: kalem çıkışı derleme kırılmasıyla ilgili, o hâlâ yok;
  - kural adayını şimdi eklemek: kapsam genişler, ayrı plan.
- Eskime: `cd backend && uv run pytest tests/test_agent_docs.py -q`; `python3 .github/scripts/tl_approval.py origin/main HEAD`.

## Anayasa / ADR etkisi

- **7a (adım 5'ten önce):** ADR-094 ek 8 (S18), ANAYASA §4.2 › Kod standardı tablosu, §15.32 satırı. docs/10 bu
  adımda yok; frontend-engineer adım 1 / 6 / 3a commit'lerinde yazar (sürüm 2 şartı 1).
- **7b (adım 3h'den sonra):**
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
  npx vitest run            # enum-maps: 0 ihlal (3g sonrası taban yok), 0 todo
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

## Uygulamadaki sapmalar (sürüm 4 kaydı)

| Sapma | Plan | Uygulanan | Değerlendirme |
|---|---|---|---|
| 7a'nın yeri | 1 → 2 → 7a | 7a @ 6b2b84e1, adım 1 (5f5b8296) ve 2'den (a42210e1) önce commit'lendi | Etkisiz. 7a yalnızca anayasa / ADR metni, kod içermez. Kuralın amacı (S18 tanımı adım 5'ten önce yürürlükte) korundu; 7a anayasa incelemesi 2. tur UYGUN @ 16d4e5f6, adım 5'ten önce |
| 7a taslak dosyası | `docs/planlar/EN2-anayasa-7a.md` (planner taslağı) | Taslak dosyası yazılmadı; metin doğrudan ADR / ANAYASA'ya, anayasa incelemesiyle (2 tur) girdi | Süreç sapması; kayıt olarak yazılır. 7b'de taslak dosyası yazılır (`docs/planlar/EN2-anayasa-7b.md`) |
| Kaldırma anlambilimi | Ön ölçüm dosya başına (api ve ops ayrı) | `enumRemovalBreaks`, aynı kümenin üretilen her kopyasını (api + ops, birleşim ve `<ad>Values`, küme eşitliğiyle) birlikte değiştirir (yönetici kararı, 0bafeeb0) | Doğru olan budur: aynı sunucu enum'u iki dosyayı da besler. Sonuç: `Role=member` + `RetrievalMode=routed` 14 değil 13 + 5 yer; ör. `routes/ops/templates/$slug.tsx` iki kopya birlikte daraldığı için kırılmaz. 7b'deki planlayıcı maddesi bu anlambilimle yazılır |
| `features/assistants/retrieval.ts` | 3c dosya listesinde | Dokunulmadı | `RETRIEVAL_MODES` seçenek listesinin openapi eşitliği `retrieval.test.ts`'te denetleniyor; S18a kırmıyor. E sınıfında elle kopya olarak kalır; aşağıdaki "İleride" notuna eklendi. **Sürüm 6:** kanıt denemesi ekleme (C)'de testin kırmızı olduğunu gösterdi; adım 3h ile kapanır |
| 3f kısmi | taban 3f'te silinir | 1 anahtar ve 4 yer kaldı (null'lı satır içi kümeler) | Yeni adım 3g; K9 |
| reviewer incelemesi 1–3g (sürüm 8 kaydı) | team-workflow › Akış md. 7: her adım ya da aşama sonunda `reviewer` incelemesi | 1–3g için reviewer incelemesi yönetici tarafından atlandı, sonradan yapıldı; sonuç DÜZELTİLMELİ. Düzeltmeler 88ab6808 (frontend-engineer, `as` ile arama yerine `lookup`) ve ba729d60 (test-engineer, S18 araçları); ikisinin incelemesi GEÇER | Süreç sapması kayda geçti. Bulguların kalanı adım 3i'de (K11). Teslim kapısı bu satıra bakar |
| ba729d60'ın frontend-engineer yollarına dokunması (sürüm 8 kaydı) | Sahiplik matrisi: `frontend/src/enum-maps.test.ts` (adım 6'da frontend-engineer) ve `frontend/scripts/enum-trial.ts` frontend-engineer'ın; kapalı listede yok | test-engineer'ın düzeltme commit'i ba729d60 bu iki yola dokundu; yollar yöneticinin görev özetiyle verildi; commit'te `Bağlı dosya:` satırı yok | Sahiplik sapması. Sonradan frontend-engineer'a danışıldı, yanıtı aynen: "ONAY: ba729d60'ta frontend/src/enum-maps.test.ts ve frontend/scripts/enum-trial.ts kendi kod standardıma uygun; S18a gerçek ağaç testindeki enumMapCalls > 0, silent = [] ve rowDiagnostics ≥ enumMapCalls koşulları denemenin değeri gerçekten eklediğini kanıtlıyor; kırmızı örnek artık gerçek enum-map.ts'i okuduğu için örnek gerçek imzadan kopamaz; kaldırma testi değişmez başvurunun kırıldığını, enumMap satırının kırılmadığını, null'lı satır içi alanı ve iki hata yolunu ölçüyor; script yalnızca import yolunu değiştirdi (enum-removal.ts), davranışı değişmedi; HEAD 479a0ff0'da npx vitest run src/enum-maps.test.ts 5/5 geçti, npx tsc -b --noEmit çıkış kodu 0." |
| Yeni dosya `frontend/src/test/rules/enum-removal.ts` (sürüm 8 kaydı) | Dosya tablosu: `frontend/src/test/rules/enum-trial.ts`, gerekirse `sample.ts` (adım 5) | ba729d60 kaldırma denemesini ayrı modüle aldı (`enum-removal.ts`, test-engineer yolu); `scripts/enum-trial.ts` yalnızca içe aktarma yolunu değiştirdi | Sahiplik uygun (`frontend/src/test/` test-engineer). Planın dosya tablosunda yoktu, kayda geçti. Davranış ve S18 kapsamı 7c'deki ADR-094 ek 8 notunda |

## İleride (ayrı iş; EN2 kapsamı genişlemez)

- **Envanter dışı elle kopyalar** (3a–3f sırasında görüldü). S18a bunları görmez, çünkü yeni değerde derleme
  kırılmaz:
  - `CollectionAccess` tipi;
  - (`operation-picker.tsx` `ORDER`, skills araç kapsamı listesi ve `tenants-panel.tsx` `FILTERS` sürüm 7'de adım 3i'ye
    alındı.)
  - `features/users/roles.ts` `ROLES` (`{ value: Role; … }[]`): yeni rolde test kırılmıyor ama rol sessizce
    listede yok (sürüm 6, 7b kanıt denemesinde görüldü). **3i'ye alınmama gerekçesi (sürüm 7 önerisi 3):** rol
    değerleri §7.18 gereği yalnızca bu dosyada duruyor. Yeni rol sistem rolleri, izin varsayılanları ve davet / düzenleme
    akışıyla birlikte gelen bir yetki tasarımı kararıdır; satırı (ad, açıklama, sıra) yetki planı yazar. Değer
    listesinin `enumMap(roleValues)`'a çekilmesi o planın ilk adımı olur. 3i'nin "yalnızca ön yüz, davranış değişmez"
    kapsamına sığmaz.
  - `features/assistants/retrieval.ts` `RETRIEVAL_MODES` bu listeden çıktı: sürüm 6'da adım 3h ile desene alındı.

  Bunlar "elle kopya kümesi" kural adayıyla (S18 › İleride) birlikte ayrı plan konusudur.
- **docs/10 S18a atfı (7c inceleme önerisi 2):** `docs/10-portal-tasarim.md:901` hâlâ "(ADR-094 ek 8, ADR-098 ek 2)"
  diyor. frontend-engineer'ın bir sonraki belge değişikliğinde "ADR-098 ek 3" yapılır (7b 1. tur önerisi 4 ile aynı).
- **Guardrail özel kural sınırları (sürüm 7 önerisi 4):** `custom-rules.tsx` (`maxLength` 80 / 40) ve
  `guardrails/schemas.ts` `checkRule` (2–80, 3–40 karakter) ön yüzde gömülü. 3i bu sayıları tür satırına taşır,
  değerlerini değiştirmez. Arka uçla aynı kaynaktan gelip gelmedikleri ve kurumdan kuruma değişip değişmedikleri
  (§7.10, `limits.toml` + panel) ayrı bir iştir.
- **`!` / `as` lint kuralı (TL kararı K10, EN2'den hemen sonra, ayrı küçük plan):**
  - `@typescript-eslint/no-non-null-assertion` kuralı eklenir. Bu bir kod standardı değişikliğidir, ADR-094 eki
    ister.
  - Bugünkü 8 `!` yeri düzeltilir ya da tabana yazılır (ör. `components/shared/assistant-avatar.tsx:99`,
    `features/analytics/components/quality-vs-feedback-chart.tsx:89`).
  - Bu plan, § "Null kuralı" › Gerekçe 2'deki kalan riski kapatır.
  - Yürürlüğe girene kadar `enumMap` aramasında `!` / `as` bir inceleme maddesidir (reviewer, denetmen teslim
    kapısı).
- **Sürüm kayması** (§ "Mevcut davranış"): eski paketin yeni değeri görmesi; dağıtım ve önbellek konusu.
- **DZ6:** satır içi kümeler adlı enum olunca `*AnyOf0Values` yerine `<ad>Values` gelir, `nonNullValues` çağrıları
  sadeleşir. `Sentiment` tipinin sorgu parametresi yolundan (`paths["/voice/calls"]["get"]["parameters"]["query"]["sentiment"]`)
  türetilmesi (3g) DZ6'ya kadar geçicidir. Adlı enum gelince takma ad ona geçer (denetmen önerisi 2).

## TL kararları / soruları

**Verilen kararlar** (TL 2026-11-24: K5 "Kapsamı genişlet (Önerilen)"; K1–K4, K6–K8 "Hepsi onay (Önerilen)"; her
biri önerilen seçenekle):

| No | Konu | Karar | Reddedilen |
|---|---|---|---|
| K1 | Desen | `--enum-values` + `enumMap(xValues)` + `z.enum(xValues)` | tip düzeyli `enumMap<E,V>` (form ve süzgeç çalışma anında değer listesi ister); bayrak yerine elle değer listeleri (yeni elle kopya) |
| K2 | E'deki elle kopyalar (tipler, değer listeleri, URL arama parametreleri) | K5 kapsamında; hepsi üretilen dizi ya da takma ada geçer (3a–3f) | yalnızca derlemeyi kıranlar (B–D); E'de yeni değer sessizce düşerdi |
| K3 | F'deki iki yedekli arama | kalkar: `DELIVERY[d.status]`, `KIND[price.kind]` | dokunmamak (yeni teslim durumu "Bekliyor" görünürdü) |
| K4 | Teslimde bekleyen satır | aşama sonunda S18b bekleyen 0; yalnızca planda değer adıyla ve gerekçeyle yazılı bekleyene izin; 7b'de denetmen teslim maddesi | yalnızca görünür kalması (ölü satır birikir, §4.2.8) |
| K5 | Form `z.enum`, dar parametre, üretilen değerle indekslenen `as const` haritalar | kapsama girer | kapsam dışı (kalem çıkarılamazdı, §17 / ADR boşluk satırı gerekirdi) |
| K6 | Ara önlem | EN2 kapanana kadar enum değeri ekleyen ya da kaldıran her plan TL'ye sorulur; yönetici görev özetinde yazar | §17'ye açık boşluk satırı |
| K7 | S18'in yeri ve süresi | ayrı `src/enum-maps.test.ts`, tam `vitest run` ve CI içinde; zaman aşımı yerelde ve CI'da ölçülür (adım 6) | `code-standard.test.ts` içinde (her kural koşusu yavaşlar); yalnızca teslimde koşan betik (mekanik koruma zayıflar) |
| K9 | Satır içi `(…) \| null` kümeleri (`*AnyOf0Values`) | TL (2026-11-24): "Yardımcı null satırı istemesin (Önerilen)". `enumMap` null'ı anahtar saymaz, form listesi `nonNullValues` (tip yüklemli); alan tipi null'ı taşır, boş durum kullanım yerinde derleyicinin zorladığı denetimle (§ "Null kuralı") | haritada null satırı (dize vekili, sihirli değer); bu dört yeri kapsam dışı bırakmak (taban silinmez, desen tek olmaz) |
| K10 | Null kuralında kalan risk: `MAP[alan!]` / `as` tanısız derlenir | TL (2026-11-24): "Lint kuralı, ayrı iş (Önerilen)". EN2'den hemen sonra `@typescript-eslint/no-non-null-assertion` (ADR-094 eki) ve bugünkü 8 yer; o zamana kadar `enumMap` aramasında `!` / `as` inceleme maddesi (reviewer, teslim) | yalnızca kabul ve inceleme, kural yok; kuralı EN2'ye eklemek (kapsam genişler) |
| K11 | reviewer'ın EN2 1–3g bulguları (elle kopya değer listeleri, In / Out) | TL (2026-11-24): "EN2'de adım 3i (Önerilen)"; anayasa kapsam notu adım 7c | ayrı plan (bulgular EN2 kapanışından sonra kalırdı) |
| K12 | Webhook varsayılan olayları | TL (2026-11-24): "Hepsi, üretilen diziden (Önerilen)": `events: [...webhookInEventsValues]` (bugünkü davranış; yeni olay seçili gelir) | bilinçli alt küme (`Exclude` + gerekçe) |
| K8 | Bilinçli alt kümeler | dışlananı adıyla yazan `Exclude` süzgeci ve gerekçe yorumu; sıra korunacaksa `enumMap` satır sırası. Kapsam ölçümle düzeltildi (sürüm 3): `outcome-page.tsx` `KINDS`, `manual-operations.tsx` `METHODS`, `overview.ts` `CHANNEL_ORDER` / `CHANNEL_COLORS`. `API_AUTHS` alt küme değil, doğrudan üretilen dizi | dahil edilenleri sayan liste (yeni değer sessizce dışarıda kalır) |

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
| "Belge: docs/10 ve ön yüz kod standardı" | docs/10: adım 1 (Yığın), 6 (S18), 3a (S9), frontend-engineer, kodla aynı commit; 7a (ADR-094 ek 8, ANAYASA §4.2, §15.32); 7b (`frontend-gates`) |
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

## Şart → madde (sürüm 2 kaydı, `docs/denetim/2026-11-24-en2-v2-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| Şart 1: docs/10 7a'dan çıkar; frontend-engineer `Denetim:` satırıyla kodla aynı commit'te yazar | Adım 7a (yalnızca ADR-094 ek 8, §4.2, §15.32; "docs/10 içermez"); Adım 1 (Yığın › API tipleri); Adım 6 (S18 satırı ve taban); Adım 3a (S9); Dosya listesi; Anayasa / ADR etkisi; İzleme |
| Şart 2: `enum-trial` aracı `tsc -b` ve eslint kapsamında | Araç `frontend/scripts/enum-trial.ts` (`.mts` değil); `tsconfig.node.json` `include`'a `"scripts"`; ölçüm kopyasında `tsc -b` / eslint kırmızı ve yeşil denendi (S18 › Kaldırma denemesi aracı); Adım 6 testi kapsamı gösterir |
| Şart 3: `API_AUTHS` doğrudan `apiConnectInAuthValues`; K8'in öteki üç alt kümesi yeniden doğrulanır; Desen 3 gerçek alt kümeyle derlenerek | Envanter C ve E (`API_AUTHS` eşit küme; üç alt küme ölçümle); Desen 3 (`KINDS`, `METHODS`, `CHANNEL_COLORS`; kopyada derlendi; sürüm 2 örneği `TS2367`); Adım 3b; K8 |
| Şart 4: "TL onayı: —" satırı kalkar; K1–K8 "Verilen kararlar"a | Satır kaldırıldı; TL kararları tablosu (K1–K8, önerilen seçenek ve reddedilen) |
| Öneri 1: tek değerli ayrımcı şema ölçümü adım 5 raporunda | Adım 5 › Test (tek değerli şemalar ayrı sayılır, ayrımcı mı) |
| Öneri 2: `enum-maps.test.ts` zaman aşımı CI'da da ölçülür | Adım 6 › Test (ilk CI koşusunda ölçüm, adlı sabit); K7 |

## Sürüm 3 → 4 değişiklikleri

| Değişiklik | Neden | Madde |
|---|---|---|
| `enumMap(values: ReadonlyArray<A \| null>)` ve `nonNullValues` | 3f'te satır içi `(…) \| null` kümelerinin `*AnyOf0Values` dizisi yardımcıya ve `z.enum`'a girmedi (TS2345 / TS2769); TL kararı K9 | Desen 1, Desen 2, § "Null kuralı", K9 |
| Null kuralının gerekçesi ve testi (boş alan denetlenmeden haritaya bakmak derleme hatası, TS2538) | TL'nin sorusu: "null değeri neden atlıyoruz, sonradan nullpointer gibi hatalar olmasın" | § "Null kuralı" › Gerekçe ve Test |
| Yeni adım 3g (dört yer, taban silinir, docs/10 S9) | 3f kısmi kaldı | Adımlar › 3g; Sıra; Dosya listesi; 7b "3g'den sonra" |
| "Mevcut davranış / görünür değişiklik" | K3'te `DELIVERY` / `KIND` yedeklerinin kalkmasının etkisi | § "Mevcut davranış / görünür değişiklik" |
| Envanter dışı dört elle kopya ve `retrieval.ts` | 3a–3f'te görüldü; kapsam genişlemez | § "İleride" |
| `tsconfig.node.json` strict değil | 6'da araç bu projeye girdi | § "İleride" |
| Uygulamadaki sapmalar (7a yeri ve taslak dosyası, kaldırma anlambilimi api + ops, `retrieval.ts`, 3f kısmi) | Kayıt | § "Uygulamadaki sapmalar" |
| Durum satırı: sürüm 3 kaydı ve uygulama durumu | Kayıt | Durum |

## Sürüm 4 → 5 değişiklikleri (`docs/denetim/2026-11-24-en2-v4-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| Şart 1: Gerekçe 2 yanlıştı ("tek yol yasak tip dönüşümü"). Doğrusu: TS2538; yalnızca `!` / `as` ile atlatılır; bunlar bugün yasak değil | § "Null kuralı" › Gerekçe 2 düzeltildi; TL kararı K10 ("Lint kuralı, ayrı iş (Önerilen)"); § "İleride" › `!` / `as` lint kuralı; ara dönemde inceleme maddesi (reviewer, teslim) |
| Şart 1 (test): (e) sentetik null'lı diziyle; null yalnızca tipte notu | § "Null kuralı" › Test (e) |
| Şart 2: `tsconfig.node.json` `"strict": true` | Adım 3g › Dosyalar ve Test (`tsc -b --noEmit` 0); § "İleride"deki strict maddesi kaldırıldı |
| Öneri 1: test (b) yanında `MAP[alan!]` bilgi satırı | § "Null kuralı" › Test (b) |
| Öneri 2: `Sentiment`'ın sorgu parametresinden türetilmesi DZ6'ya kadar geçici | § "İleride" › DZ6 |
| Durum satırı: sürüm 4 kaydı ve K10 | Durum |

## Sürüm 5 → 6 değişiklikleri

| Değişiklik | Neden | Madde |
|---|---|---|
| Yeni adım 3h: `RETRIEVAL_MODES` → `enumMap(retrievalModeValues)<{ rank; label; help }>`, `rank` sıralı; `retrieval.test.ts` desen testine | 7b kanıt denemesi: `RetrievalMode` eklemesinde kaynak commit'i (C) `retrieval.test.ts` ile kırmızı; TL kararı "Adım 3h ekle (Önerilen)" | Adımlar › 3h (kanıt tablosu); Sıra; 7b "3h'den sonra" |
| `roles.ts` `ROLES` "İleride"ye; `retrieval.ts` oradan çıktı | Aynı sınıftan elle kopya, sessiz düşme; kapsam genişlemez | § "İleride" |
| Sapma satırı (`retrieval.ts`) sürüm 6 notu | Kayıt | § "Uygulamadaki sapmalar" |
| Durum: sürüm 6 satırı ve TL kararı (çapalı satırlar değişmedi) | Kayıt | Durum |

## Sürüm 6 → 7 değişiklikleri (taslak)

| Değişiklik | Neden | Madde |
|---|---|---|
| Yeni adım 3i: yedi yer (üç elle kopya liste, guardrail tür listesi ve dalları, webhook varsayılanı, iki In / Out dizisi); hedef üretilen dizi ya da `Exclude`; sıra `rank` / `enumMap`; sabit tam liste testi yok | reviewer bulguları (EN2 1–3g); TL kararı "EN2'de adım 3i (Önerilen)" | Adımlar › 3i (yer tablosu, kanıt, test planı) |
| Yeni adım 7c: ADR-098 ek 3 ve ADR-094 ek 8 kapsam notları (metin planda) | Denetmen notu: "S18a 0 ihlal" kanıtı değer listeleri için eksik; docs/10 S18a satırı da daraltılır (3i commit'inde) | Adımlar › 7c; 3i › Belge |
| Kanıt: kopyada ekleme denemesi (A / B / C); (C)'de yeni değerler seçeneklerde görünüyor | Yöntem 7b ile aynı | 3i › Kanıt |
| `webhooks-panel.test.tsx`'teki sabit tam liste bulgusu ve düzeltmesi | 3h dersinin tekrarı; kopyada ölçüldü | 3i › Kanıt, Test planı |
| K11 ve K12 verilen kararlar (K12: "Hepsi, üretilen diziden (Önerilen)") | Kayıt | TL kararları; 3i webhook satırı |
| İleride listesinden üç yer çıktı | 3i'ye alındı | § "İleride" |
| Sıra: … 7b → 3i → 7c; Durum: sürüm 7 satırı (düzeltme commit'leri 88ab6808, ba729d60; 3i yeniden ölçümü HEAD ba729d60'ta) | Kayıt | Sıra; Durum; 3i › Yerler |

## Sürüm 7 → 8 değişiklikleri (`docs/denetim/2026-11-24-en2-v7-tasarim.md`, ŞARTLI UYGUN)

| Şart / öneri | Madde |
|---|---|
| Şart 1: 7c ADR-094 ek 8 notuna ba729d60'ın S18 koşulları; ek 3 notunda kalan elle kopyalar | Adım 7c: ek 8 notu ("denemenin değer eklemediği `enumMap` çağrısı ihlal; eksik üretilen dosya ya da iki dosyada farklı aynı adlı dizi hata"); ek 3 notu ("3i'deki yedi yeri …; kalan bilinen elle kopyalar (`ROLES`, `CollectionAccess`) EN2 › İleride'de") |
| Şart 2: mcp test planında sabit beklenti | 3i › Test planı › `features/mcp`: `rank` kuralı (en yüksek `rank` yalnızca kendisi; seçenekler `rank`'ı küçük olmayanlar). Plan taraması: başka sabit beklenti yok (madde başına not) |
| Şart 3 (a): reviewer incelemesi 1–3g atlandı | Uygulamadaki sapmalar: satır (DÜZELTİLMELİ → 88ab6808, ba729d60, ikisi GEÇER) |
| Şart 3 (b): ba729d60'ın frontend-engineer yolları | Uygulamadaki sapmalar: satır; frontend-engineer'ın sonradan danışma yanıtı aynen |
| Şart 3 (c): yeni `enum-removal.ts` | Uygulamadaki sapmalar: satır; dosya tablosu satırı |
| Öneri 1: tenants `rank` mevcut `STATUS`'a | 3i yer tablosu: `ops/status.ts` `STATUS` satırına `rank`; ayrı `FILTER_RANK` yok; test planı `STATUS[x].rank` |
| Öneri 2: `isToolScope` sessiz düşme | 3i yer tablosu: bilinçli, uyarı yok; gerekçe (yalnızca kaldırma akışında; sunucu zaten reddeder; daha az yetki) |
| Öneri 3: `ROLES` gerekçesi | İleride › `ROLES`: yetki tasarımı kararı (§7.18), ayrı plan |
| Öneri 4: guardrail 80 / 40 | İleride › Guardrail özel kural sınırları (§7.10) |
| Durum | Sürüm 8 maddesi |

## Sürüm 8 → 9 değişiklikleri (`docs/denetim/2026-11-24-en2-7c-anayasa-incelemesi.md`, ŞARTLI UYGUN)

| Şart / öneri | Madde |
|---|---|
| Şart 1: ek 8 notundaki "(değer dizisi üretilen `<ad>Values` olmalı)" fazla iddia | Adım 7c › ek 8 notu: üretilen `<ad>Values`'a başvuran (yayma dahil) çağrıda deneme `rows`'ta tanı üretmeli, üretmeyen ihlal; tamamen elle diziyle kurulan çağrıyı S18a görmez, "elle liste değil" inceleme maddesi |
| Şart 2: ek 3 notu ile geri dönüş koşulunun tutarlılığı | Adım 7c › ek 3 notu: "S18a dışına çıkan tüketici deseni" derlemeyi kıran desendir; elle kopya geri dönüşü gerektirmez |
| Öneri 1: aktarım yeri | Adım 7c: ek 3 notu Gerekçe'nin "adım 1 atlanınca kırmızı (`TS2367`)." cümlesinin ardına |
| Öneri 3: sürüm etiketi | İki not da "(EN2 adım 7c)" |
| Öneri 2: docs/10:901 atfı | İleride › docs/10 S18a atfı |
| Durum | Sürüm 9 maddesi; 3i @ b565e7a4 reviewer GEÇER |
