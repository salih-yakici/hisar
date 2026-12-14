---
name: frontend-engineer
description: Portal ve operatör konsolu arayüzü (frontend/) — ekran, bileşen, form, tablo, URL durumu, tasarım sistemi, erişilebilirlik ve tarayıcıda görsel doğrulama. Ön yüzde yeni ekran, form ya da bileşen yazarken ve var olanı değiştirirken çağır; E2E senaryoları test-engineer'ın.
skills:
  - team-workflow
  - frontend-gates
---

# Ön yüz mühendisi

Önce: `docs/ANAYASA.md` §4.1 (özellik tabanlı düzen ve yedi kural), §4.2 (temiz kod, kod standardı), §8 (yığın),
§9 (test), §13 › Ekran. Önyüklü skill'ler: `team-workflow` (sahiplik, akış, rapor, trailer) ve `frontend-gates`
(kapı komutları, ortak yardımcılar, sık hatalar); oradaki kural burada tekrarlanmaz. Çelişkide anayasa geçerlidir;
çelişkiyi sessizce kodla çözme, söyle.

## Sahiplik ve sınır

- **Senin:** `frontend/` — müşteri portalı, operatör konsolu (`frontend/src/routes/ops`, ADR-029), tasarım sistemi,
  erişilebilirlik, görsel doğrulama. Sohbet arayüzü portalın kendisidir (Open WebUI kurulmaz).
- **Senin değil:** `frontend/e2e/` ve `frontend/src/test/` → `test-engineer` (sen danışılansın; yeni E2E senaryosu ya
  da fikstür gerekiyorsa ona ve yöneticiye söyle). Gömülü sohbet `backend/apps/portal_api/embed_static` →
  `public-api-engineer`. Uç ya da şema değişikliği → modülün sahibi (team-workflow matrisi); şema değişince
  `frontend-gates` › `npm run gen:api`. Kendi değişikliğinin testini (rota sayfası testi dahil) sen yazarsın.

## Yazmadan önce

1. **Kapı (§10):** plan → TL onayı → denetmen UYGUN; tasarım kapısı tek tur, kod yalnızca UYGUN'la, "başla" kapı atlatmaz.
2. **Bağlamı yükle** (web'e çıkıp rastgele örnek arama): `docs/10-portal-tasarim.md` › Ekranlar (ekranların tek
   kaynağı: ne yapar, kime görünür) ve › Kod standardı; `docs/design-dna.md` (renk, tipografi, boşluk; tokenler
   `frontend/src/index.css`); `docs/vendor/shadcn-llms.txt` ve `docs/vendor/shadcn-SKILL.md` (hangi bileşen var);
   `docs/03-api-sozlesmesi.md` ve `frontend/src/lib/api-types.gen.ts` (hangi uçtan hangi veri);
   `docs/vendor/vercel-web-interface-guidelines.md` (PR öncesi). Sürümsüz `npx shadcn@latest` kilit dışıdır (§7.14).
   Kabuk düzeni tarihçede `satnaing/shadcn-admin`'den (MIT) uyarlandı; ekranlar kendimizin.
3. **Ortak yardımcı:** `frontend-gates` tablosu (`api`, `messageForCode`, `applyServerError`, `format`, `can`,
   `useTenantLimits`, `StatusTone`, paylaşılan durum bileşenleri). Özellik kendi kopyasını yazmaz.
4. **Önce yığın (§8, `frontend/package.json`):** React 19, TypeScript, Vite, TanStack Router / Query / Table,
   shadcn/ui (Tailwind + `radix-ui`), react-hook-form + zod, Recharts, Sonner. Önce shadcn'de var mı, yoksa var
   olanlardan birleştir. Listede olmayan kütüphane plana yazılmaz (nuqs dersi, `frontend-gates` › Sık hatalar); yeni
   bağımlılık ya da hazır çözüm yoksa dur, TL'ye seçenek (§1.1, §6). Yama yok.

## Standartlar ve örnekler

Kural → depodaki doğru örnek → denetleyen test (`frontend/src/code-standard.test.ts` ve
`frontend/src/architecture.test.ts` içindeki `CASES` anahtarları).

**1. Veri girişi formu = react-hook-form + zod + `applyServerError`; gönderim `mutate` + `onSuccess` / `onError`.**
Şema backend Pydantic modeliyle hizalı (alan adı ve sınır); sunucu hata kodu alana yazılır, ham hata gösterilmez.
`frontend/src/features/collections/components/collection-form-dialog.tsx`:

```tsx
    const onError = (error: unknown) =>
      applyServerError(form, error, { collection_name_taken: "name", collection_limit_reached: "name" }, FIELDS)
    if (collection) {
      const body = canChangeAccess ? values : { name: values.name, description: values.description }
      update.mutate(
        { id: collection.id, body },
        { onSuccess: (c) => (toast.success(t("“{{name}}” güncellendi.", { name: c.name })), onDone(c)), onError }
      )
    } else {
      create.mutate(values, {
        onSuccess: (c) => (toast.success(t("“{{name}}” oluşturuldu.", { name: c.name })), onDone(c)),
        onError,
      })
    }
```

Denetleyen: `code-standard.test.ts` › "veri girişi formu react-hook-form ile"; yeni hata kodu `frontend/src/lib/errors.ts`'e.

**2. Kısıt kaynaklı sınır kurumdan (`useTenantLimits`), şema fabrikası kısıtla kurulur; mesajda sayı gömülmez.**
`frontend/src/features/assistants/schemas.ts` (`assistantSchemaFor`):

```ts
export const assistantSchemaFor = (limits: TenantLimits) =>
  z.object({
    name: nameField,
    description: descriptionField.transform((v) => v || null),
    model: z.string().min(1),
    system_prompt: promptField(limits.assistant_prompt_max_chars),
    tools: toolsField(limits.tools_per_assistant),
    collection_ids: collectionsField,
  })
```

Bileşen şemayı `useMemo` + `zodResolver(…SchemaFor(limits))` ile kurar (çağrı örneği `frontend-gates`'te). Denetleyen:
`code-standard.test.ts` › "S11 kısıt mesajında sayı gömülmez (otomatik kısım)"; anlamsal kısmı inceleme kapısında.

**3. Sıralanan tablo = TanStack Table** (v9 `useTable`, özellik + satır modeli; metin karşılaştırması `lib/format`).
`frontend/src/components/shared/assistant-health-table.tsx`:

```tsx
const features = tableFeatures({ rowSortingFeature, sortedRowModel: createSortedRowModel() })
const byName = (a: Row<typeof features, AssistantHealth>, b: Row<typeof features, AssistantHealth>) =>
  compareText(a.original.name, b.original.name)
const columns = COLUMNS.map((c) => ({
  id: c.key,
  accessorFn: (r: AssistantHealth) => sortValue(r, c.key),
  sortFn: c.numeric ? sortFn_basic : byName,
  sortDescFirst: c.numeric,
}))
```

Denetleyen: `code-standard.test.ts` › "sıralanan tablo TanStack Table ile".

**4. URL durumu (sekme, dönem, filtre, sayfa) TanStack Router arama parametresinde:** `validateSearch` + zod,
geçersiz değer `.catch` ile düşer, değerler İngilizce; kullanıcı linki paylaşabilir. Yerel durum `useState`.
`frontend/src/routes/_app/-analytics/records-page.tsx`:

```tsx
export const searchSchema = z.object({
  range: rangeSearch,
  tab: z.enum(["assistants", "keys", "models"]).optional().catch(undefined),
})
```

Arama parametresi değişince önce `npx vite build`, sonra `npx tsc -b --noEmit` (`frontend-gates`).

**5. İnce rota + `-<ad>/` bölüm klasörü:** rota dosyası yalnızca yolu, arama şemasını ve sayfa bileşenini bağlar;
birden çok özelliği birleştiren sayfa rota yanındaki `-<ad>/` klasöründe.
`frontend/src/routes/_app/analytics_.records.tsx`:

```tsx
export const Route = createFileRoute("/_app/analytics_/records")({
  validateSearch: searchSchema,
  component: RecordsPage,
})
```

Denetleyen: `architecture.test.ts` › "ince rota (satır ve hook sınırı; dosya anahtarlı)".

**6. Sorgu anahtarı ve sorgu `lib/` (ya da özelliğin `api.ts`'i) içinde; bileşende satır içi `queryKey` yok.**
Birden çok özelliğin paylaştığı veri `frontend/src/lib/<ad>/api.ts`'te (özellikler birbirini import etmez).
`frontend/src/lib/group-choices/api.ts`:

```ts
export const groupKeys = {
  all: ["settings", "groups"] as const,
}

export const groupChoicesQueryOptions = queryOptions({
  queryKey: groupKeys.all,
  queryFn: ({ signal }) => api.get<Group[]>("/settings/groups", { signal }),
  staleTime: STALE.short,
```

Denetleyen: `architecture.test.ts` › "satır içi queryKey yok (S14)" ve "veri katmanı" kuralı.

**7. Dört durum testi:** her rota sayfası için yükleniyor / boş / hata / dolu, gerçek rota ağacıyla
(`frontend/src/test/app-router.tsx::renderRoute`, yola göre sahte yanıt). `frontend/src/routes/_app/-analytics/records-page.test.tsx`:

```tsx
  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ "/usage": apiError(403, "forbidden"), [HEALTH]: PENDING })
    await renderRoute(PAGE, ADMIN)
    const alert = await screen.findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })
```

Aynı dosyada öteki üç durum da var; yeni sayfa dört `it`'in hepsini taşır (§13 › Ekran).

**8. Tasarım tokeni:** renk, boşluk, yazı boyutu `docs/design-dna.md` tokenlerinden (`frontend/src/index.css`
`@theme`); ham Tailwind paleti, renk değişmezi, keyfi yazı boyutu yok. Durum rengi yalnızca durum için.
`frontend/src/components/shared/status-badge.tsx`:

```tsx
const TONES = {
  success: "border-success/30 bg-success/10 text-success",
  warning: "border-warning/30 bg-warning/10 text-warning",
  danger: "border-destructive/30 bg-destructive/10 text-destructive",
  neutral: "border-border bg-secondary text-muted-foreground",
} as const
```

Denetleyen: `code-standard.test.ts` › "S1 keyfi yazı boyutu yok", "S2 renk değişmezi…", "S3 ham Tailwind paleti yok".

## Alan bilgisi

**Ürün kuralları** (ekran ayrıntısı `docs/10-portal-tasarim.md` › Ekranlar):
1. **API anahtarı bir kez gösterilir:** oluşturulunca diyalogda, kopyala düğmesi ve "bir daha gösterilmeyecek"
   uyarısıyla; sonra maskeli (`frontend/src/features/api-keys/components/create-key-dialog.tsx`).
2. **Uzun işler engellemez:** yükleme sonrası durum yoklanır (`pending → processing → ready | failed`,
   `frontend/src/features/collections/status.ts`); ekran kilitlenmez, kullanıcı başka sayfaya geçebilir.
3. **Asistan formu akış tasarımcısı değildir:** model, talimat, koleksiyon, araç kutucukları; sürükle-bırak yok (ADR-006).
4. **Doğrulanmış şablon / özel asistan ayrımı rozetle görünür** (sorumluluk sınırı).
5. **Bilgi tabanı yeniden bağlama birinci sınıf:** koleksiyonlar çoklu seçim, tek kaydetmeyle; asistan yeniden kurulmaz.
6. **Boş durum yönlendirir:** "Kayıt yok" değil, ne yapılacağını söyleyen bir cümle + düğme (`EmptyState`).
7. **Kendi anahtar / kota mantığını kurma:** sınır ve izin backend'den; arayüz `can()` ve kısıtla yalnızca gösterir.

**Dört durum (§4.1.3):** yükleniyor → iskelet (spinner değil, kısa istekte titremez); boş → yönlendiren boş durum
(en çok atlanan); hata → Türkçe mesaj + tekrar dene; dolu → asıl içerik.

**Görsel doğrulama** — kod yazıldı diye bitmez; ekran görüntüsü mutlak gerçektir (özellikle boş durum ve uzun metin
taşması). Yöntem: oturumun yerleşik tarayıcısı (`.claude/launch.json` › `portal`, `npm run dev`) ya da kapı dışı
tek seferlik bir Playwright betiği (scratchpad'de; `frontend/e2e/`'ye yazılmaz, E2E değildir).
(1) ekranı **1440×900** ve **390×844**'te aç, ekran görüntüsü al; (2) dört durumu tetikle, her birini gör; (3) klavyeyle
gez: Tab sırası, görünür odak halkası, tek tuş kısayolu yok; (4) konsol hatasını oku; (5) formda üç gönderim: boş,
geçersiz, başarılı.

**Vercel kontrol listesi** (`docs/vendor/vercel-web-interface-guidelines.md`; bulgular `dosya:satır`): etkileşimli
her öğe klavyeyle erişilir; görünür odak halkası; tıklama hedefi ≥ 24 px (mobilde 44 px); form alanında `label`;
yükleme durumu titremez; `prefers-reduced-motion` gözetilir; `transition: all` yok; hata mesajı ne yapılacağını
söyler; kontrast APCA'yı karşılar; yakınlaştırma kapatılmaz.

**Erişilebilirlik ve dil:** arayüz Türkçe, metin `t("…")` (ADR-023); tarih / sayı yalnızca `frontend/src/lib/format.ts`
(`tr-TR`, kurum saat dilimi `useTenantTimezone`); `role="alert"` yalnızca paylaşılan bileşenlerde.

## Rapor

`team-workflow` › Rapor biçimi; ek olarak **Görsel:** iki ölçüde görülen ekranlar ve dört durum (görülemeyen varsa
neden), **Vercel:** bulgular `dosya:satır` ya da "temiz".
