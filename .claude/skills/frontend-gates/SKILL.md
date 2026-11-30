---
name: frontend-gates
description: Ön yüz kapı komutları (CI ile aynı; tsc -b, vitest, prettier src e2e, eslint, vite build koşulu, gen:api, npm audit), ortak yardımcılar (lib, components/shared, can(), StatusTone, isLive, useTenantLimits — ne için, nerede) ve ön yüz sık hataları. TypeScript yazan, test eden ve inceleyen ajanlara önyüklenir.
---

# Ön yüz kapıları ve ortak yardımcılar

Kurallar `docs/ANAYASA.md` §4.1 (düzen ve yedi kural), §4.2 (temiz kod, kod standardı), §13 Ekran; tasarım
`docs/design-dna.md`; ayrıntılı ön yüz kod standardı `docs/10-portal-tasarim.md` › Kod standardı. Denetleyen testler
`frontend/src/architecture.test.ts`, `frontend/src/code-standard.test.ts`, `frontend/src/i18n-keys.test.ts`,
`frontend/src/enum-maps.test.ts`.

## Kapı komutları (`.github/workflows/ci.yml` ile aynı)

```bash
set -o pipefail
cd frontend
npm ci --no-audit --no-fund
# API tipleri openapi.json ile aynı mı
npm run gen:types                    # iki *.gen.ts, openapi-typescript 7.13.0 --enum-values (CI ile aynı)
git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts
npx tsc -b --noEmit                  # test dosyaları dahil (tsc --noEmit tek başına yetmez)
npm run lint                         # eslint .
npx prettier --check src e2e         # e2e dahil (npm run format:check yalnızca src)
npx vitest run
npm audit --omit=dev --audit-level=high
```

- **Arka uç şeması değiştiyse:** `npm run gen:api` (`openapi.json`, `ops-openapi.json` ve iki `*.gen.ts`'i backend'den
  üretir). Üretilen dosyalar commit'ten hemen önce güncel HEAD'den yeniden üretilir; elle düzenlenmez.
- **Rota dosyası ya da arama parametresi değiştiyse:** önce `npx vite build` (`frontend/src/routeTree.gen.ts` yalnızca
  `vite build` / `vite dev` ile yenilenir), sonra `npx tsc -b --noEmit`; eski parametre adını `src` genelinde ara.
- **Geliştirirken:** `npx vitest run src/features/<özellik>` ve kural testleri
  `npx vitest run src/architecture.test.ts src/code-standard.test.ts src/i18n-keys.test.ts`; üretilen değer kümesine
  dokunduysan `npx vitest run src/enum-maps.test.ts` (S18, ≈ 15 sn). Enum değeri kaldıran planın iş listesi:
  `npm run enum-trial -- --remove <Şema>=<değer>`. Bileşen, hook ya da `lib` dışa aktarımı taşındı, yeniden
  adlandırıldı ya da silindiyse etki haritasındaki (§10) tüketicilerin vitest dizinleri ve `npx tsc -b --noEmit`.
- **Çıkış kodu:** her komut 0 değilse kapı kırmızıdır; `| tail` ile zincirleyip commit etme. `git diff --exit-code` 1
  ise üretilmiş tip eskimiş demektir.
- E2E (`npm run e2e`, Playwright) yalnızca TL isteyince ve `test-engineer` sahipliğinde.

## Ortak yardımcılar (özellik kendi kopyasını yazmaz)

§6 madde 0: kod yazmadan önce bu tabloda karşılık aranır; başka özelliğin kodu `lib` / `components/shared`'e
taşınarak kullanılır (§4.1 madde 1, taşıma davranışsız §4.2.12).

| Yardımcı | Ne için |
|---|---|
| `frontend/src/lib/api-client.ts::api` | Tek HTTP yolu; ham `fetch` yalnızca burada (§4.1.4) |
| `frontend/src/lib/errors.ts::messageForCode` | Hata kodu → Türkçe mesaj, tek yerde; ham İngilizce mesaj gösterilmez |
| `frontend/src/lib/form-errors.ts::applyServerError` | Sunucu hatasını form alanına yazar |
| `frontend/src/lib/format.ts` | Tarih, sayı, para, yüzde biçimi yalnızca burada (`tr-TR`, kurum para birimi) |
| `frontend/src/lib/storage.ts` | Tarayıcı depolama anahtarları ve okuma / yazma tek yerde |
| `frontend/src/lib/i18n.ts` | `t("…")`, sabit listede `k("…")`; anahtar Türkçe metin (ADR-023) |
| `frontend/src/lib/permissions.ts::can` | Arayüzde izin denetimi; rol adıyla karar yok (§7.18) |
| `frontend/src/lib/tenant-limits/hooks.ts::useTenantLimits` | Kısıt kaynaklı sayı; yüklenene kadar önerilen varsayılan |
| `frontend/src/lib/tenant-limits/hooks.ts::useTenantTimezone` | Kurumun saat dilimi; kodda saat dilimi sabiti yok |
| `frontend/src/components/shared/status-badge.tsx::StatusTone` | Durum rozeti tonu; ton haritaları bu tipi kullanır |
| `frontend/src/lib/enum-map.ts::enumMap` | Üretilen değer kümesine anahtarlı harita: `enumMap(xValues)<V>({…})`; eksik satır derleme hatası, fazla (bekleyen) satır haritaya girmez (S18) |
| `frontend/src/lib/enum-map.ts::nonNullValues` | `*AnyOf0Values` dizisinden null'ı atar; form `z.enum(nonNullValues(x))`; boş alan kullanım yerinde denetlenir (K9) |
| `frontend/src/features/tasks/status.ts::isLive` | Görev koşusu durum kuralının tek tanımı (yoklama, döküm, geçmiş) |
| `frontend/src/components/shared/empty-state.tsx::EmptyState`, `frontend/src/components/shared/error-state.tsx::ErrorState`, `frontend/src/components/shared/loading-skeleton.tsx::LoadingSkeleton` | Dört durumun üçü (§4.1.3) |
| `frontend/src/components/shared/inline-error.tsx::InlineError`, `frontend/src/components/shared/confirm-dialog.tsx::ConfirmDialog` | Uyarı ve onay diyaloğu tek bileşende |
| `frontend/src/components/shared/form-field.tsx::FormField`, `frontend/src/components/shared/page-header.tsx::PageHeader` | Etiketli form alanı, sayfa başlığı |
| `frontend/src/test/app-router.tsx::renderRoute` | Rota sayfası testi: gerçek rota ağacı ve yola göre sahte yanıt (dört durum testi) |

Örnekler:

`frontend/src/lib/tenant-limits/api.ts` — sorgu anahtarı ve sorgu `api.ts`'te, bileşende satır içi `queryKey` yok:

```ts
export const tenantMeKeys = {
  me: ["tenant", "me"] as const,
}
```

`frontend/src/features/api-keys/components/api-keys-panel.tsx` — dört durum paylaşılan bileşenlerle:

```tsx
  if (keys.isPending) return <LoadingSkeleton rows={3} />
  if (keys.isError) return <ErrorState error={keys.error} onRetry={() => keys.refetch()} />
  if (keys.data.length === 0) {
```

`frontend/src/features/api-keys/components/create-key-dialog.tsx` — `mutate` + `onSuccess` / `onError`, sunucu hatası
alana:

```tsx
    create.mutate(
      { body: toCreateBody(values), idempotencyKey },
      {
        onSuccess: setCreated,
        onError: (error) => {
          setIdempotencyKey(crypto.randomUUID())
          applyServerError(form, error, { key_name_taken: "name" }, FIELDS)
        },
      }
    )
```

`frontend/src/features/skills/components/skill-editor.tsx` — kısıt kurumdan, şema kısıtla kurulur:

```tsx
  // Gövde ve ek dosya sınırları kurumdan; yüklenince şema yeniden kurulur
  const limits = useTenantLimits()
  const resolver = useMemo(() => zodResolver(skillSchemaFor(limits)), [limits])
```

`frontend/src/routes/-app/app-layout.tsx` — izinle karar:

```tsx
  const canReview = can(me, "platform.approvals.review")
```

`frontend/src/features/collections/status.ts` — üretilen değer kümesine anahtarlı harita `enumMap` ile, ton `StatusTone`:

```ts
export const STATUS = enumMap(documentStatusValues)<{ label: string; tone: StatusTone }>({
  pending: { label: k("Sırada"), tone: "neutral" },
  processing: { label: k("İşleniyor"), tone: "warning" },
  ready: { label: k("Hazır"), tone: "success" },
  failed: { label: k("İşlenemedi"), tone: "danger" },
})
```

Form listesi üretilen diziden (`frontend/src/features/users/schemas.ts`):

```ts
const roleField = z.enum(roleValues)
```

`frontend/src/features/tasks/hooks.ts` — yoklama kuralı `isLive`'dan:

```ts
    refetchInterval: (q) => (q.state.data?.some((x) => isLive(x.last_run_status)) ? POLL.running : idleMs),
```

## Sık hatalar ve dersler

- **Yığın dışı kütüphane yok.** Plana kütüphane yazmadan önce `frontend/package.json` ve §8'e bak; yoksa TL'ye sor
  (`nuqs` dersi: URL durumu TanStack Router arama parametresiyle, `validateSearch` + zod). Onaylı paketin bile içine
  kurmadan `npm pack` ile bak: dış CDN, telemetri, `blob:` / `eval` ile kod yükleme CSP'yi bozar → TL'ye seçenek.
- **Önce yığın:** shadcn/ui (`docs/vendor/shadcn-llms.txt`), TanStack Table (sıralanan tablo elle yazılmaz),
  react-hook-form + zod (veri girişi formu), TanStack Query (sunucu durumu), `useState` (yerel durum); Redux yok.
- **Satır içi `queryKey`, ham `fetch`, elle yazılmış API tipi** yok (§4.1.2, §4.1.4; `architecture.test.ts`).
- **Özellikler birbirini import etmez;** ortak olan `frontend/src/lib` ya da `frontend/src/components/shared`'e;
  `components/shared` → `features` / `routes` yasak. Rota ince; birden çok özelliği birleştiren bölüm `-<ad>/`
  klasöründe.
- **Görünen her metin `t("…")`'den;** kısıt mesajına sayı gömülmez (`{{max}}` yer tutucu, değer `useTenantLimits()`).
- **Biçim yalnızca `frontend/src/lib/format.ts`;** depolama yalnızca `frontend/src/lib/storage.ts`; zamanlayıcı süresi
  adlı sabit; sihirli sayı yok.
- **Rol adı değişmeziyle karşılaştırma** (`"owner"`, `"admin"`, `"member"`) yalnızca `frontend/src/features/users/roles.ts`'te;
  rol etiketi `frontend/src/lib/roles.ts`'ten (`enumMap(roleValues)`); öteki yerde izin `can()` ile.
- **Tasarım:** renk, boşluk, tipografi `docs/design-dna.md` tokenlerinden; `transition-all` yok; tek tuş kısayolu yok
  (WCAG 2.1.4); `components/ui/` elle düzenlenmez; `cn` yalnızca `"cn"` adından içe aktarılır.
- **Dosya 400 satırı aşmaz** (`*.gen.ts` ve `components/ui/` hariç); dosya adı bileşen adıyla aynı.
- **Hata gösterimi:** ham API hatası ya da İngilizce mesaj gösterilmez; yeni hata kodu `frontend/src/lib/errors.ts`'e.
- **Taban listesine yeni ihlal eklenmez** (`frontend/src/baselines/`); giderdiğin ihlali tabandan sil.
- **Push öncesi** `npx tsc -b --noEmit` ve `npx prettier --check src e2e` yerelde koşulur (CI ikisini de koşar).
- **`!` ve güvensiz `as` yok** (ürün kodu; ADR-094 ek 9): boş alan daraltma, erken dönüş ya da `?.` ile ele alınır;
  değer kümesinde arama tip yüklemli denetimle (`lib/sso.ts` deseni); form değeri `useWatch({ control, compute })`.
  Güvensiz tip dönüşümü tabanı SON'da sıfırlanır ve dosya silinir (ADR-094 ek 10); dış sınırda yalnızca izinli
  dosyada, tavanlı ve `-- izin (ADR-094 ek 10): <gerekçe>` etiketli satır içi bastırma; `--suppress-rule` /
  `--suppress-all` yok.
