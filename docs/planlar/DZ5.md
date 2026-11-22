# DZ5 — Düzenli denetim düzeltmeleri, 5. dalga: ön yüz kod düzeni (token, paylaşılan bileşen, tip, tekrar)

**Durum: TL onaylı (2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."), denetmen tasarım kapısı bekliyor.** Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md` (2–15) ve
`-duzenli-onyuz.md` (1–3, 5–16, 18, 19, düşük notlar). TL (2026-11-22): "Tüm hepsini düzelt". DZ2 kuralları
yerinde; her adım ilgili taban listesini kısaltır. Görsel değişen her adım tarayıcıda ekran görüntüsüyle
(1440×900, 390×844; açık / koyu) doğrulanır, portal-screen akışı.

Yeni bağımlılık: yalnızca `@tanstack/react-table` (§8'de "yürürlükte", kurulu değil; TL 2026-11-22 "Ekle ve taşı").

## Adımlar (adım başı commit)

1. **Kısıtlar yapılandırmadan (2).** `lib/tenant-limits` → `useTenantLimits()`; şemalar fabrikayla
   (`wizardSchemaFor(limits)`); `*_DEFAULT` tek dosyada "önerilen varsayılan"; mesajlarda `{{max}}`. Sihirbazda
   seçim sınırı sunucuyla aynı (20 / 25).
2. **Tasarım tokenleri (3, 15).** `index.css @theme` `--text-label: 13px` (gerekirse `--text-card-title`),
   `text-[13px]` ×329 → `text-label`; karşılama hex'leri `landing.css` değişkenlerine; avatar tonları token;
   gölge / gri tokenden. Yeni token TL'ye ekran görüntüsüyle gösterilir. S1–S3 tabanı boşalır.
3. **Paylaşılan bileşenler (4, ön yüz 12).** `components/shared/inline-error.tsx`, `confirm-dialog.tsx`,
   `PageHeader` / `AuthHeading`; 87 satır içi hata, 19–25 onay diyaloğu, 18 elle h1 bunlara geçer; hata durumu
   boş durum gibi görünmez. S4 / S5 tabanı boşalır.
4. **Biçim yardımcıları (5, ön yüz 11).** `lib/format.ts` `formatPercent`, `formatSeconds`, `formatClock`,
   `formatNumber`; `lib/dates.ts` `toLocalIsoDate`, `daysBetween`; `lib/download.ts` `downloadBlob`. Sabit
   `"tr-TR"` kalkar (İngilizce arayüzde doğru biçim). S6 tabanı boşalır.
5. **Tipler (6, ön yüz 1, 7, 19).** `StatusTone` tek tanım, haritalar `Record<Type["status"], …>` + `satisfies`,
   `isLive(status)` tek yüklem; `lib/chat/types.ts` üretilmiş şema takma adlarına (gevşek backend şeması varsa
   backend'de düzeltilir); izin denetimi `can()` / `hasPerm(perms, p: Perm)`; `consent-page` `instanceof ApiError`.
   S9 / S10 tabanı boşalır.
6. **Sabitler ve depolama (7, 8, 9).** `lib/query-timing.ts` (`POLL`, `STALE`, `DAY_MS`); `DEFAULT_VOICE`,
   `DEFAULT_RANGE`, `lib/builtin-assistants.ts`, `lib/limits/labels.ts`; `lib/storage.ts` + `STORAGE_KEYS`
   (`hisar.<alan>.<ad>`; eski anahtardan tek seferlik okuma geçişi). Sağlık eşikleri tek
   `features/analytics/thresholds.ts` (ön yüz 9). S7 / S8 tabanı boşalır.
7. **Sorgu anahtarları ve rotalar (ön yüz 2, 6, 14, 13).** `lib/assistants/`, `lib/mcp-connections/` … (api +
   hooks + `<alan>Keys`); altı kalın rota sayfası özellik bileşenine, rotada `validateSearch` + bileşim; tek
   `rangeSearch` zod parçası; Türkçe URL / JSON değerleri İngilizceye, eski değer `validateSearch`'te eşlenir.
8. **Formlar (ön yüz 3).** Veri girişi formları (MCP bağlantısı, API bağlantısı, araç kuralı, görev, webhook,
   kısıt ve kalan 14'ün diğerleri) `useForm` + `zodResolver` + `schemas.ts` + `applyServerError`; tek alanlı arama
   denetimleri kapsam dışı (planlı ayrım).
9. **Analitik ve grafik (10, 11).** `tenant-view` / `assistant-view` ortak gövdesi `features/analytics/components/kit/`;
   recharts kullanan 8 dosya `kit/chart-theme.ts`'ten.
10. **Tablo (ön yüz 8).** `@tanstack/react-table` eklenir (sabit sürüm, en az 2 haftalık; `npm pack` ile içerik
    incelenir), elle sıralanan tablolar ona taşınır.
11. **Düzen ve artıklar (12, 13, 14, ön yüz 5, 15, 16, düşük notlar).** S12 / S13 adlandırma; ölü dışa aktarımlar
    (`groupAncestors`, `CLOSE_CODES`, `bucket`); `settings.tsx` tek tuş kısayolu → `Ctrl/⌘+K`; `errors.ts` kod →
    mesaj kayıt defteri; emoji → lucide simgesi; `cn` tek yol; `useEffectEvent` ile bastırmaların kaldırılması;
    `chat-conversation.tsx` bağımlılıksız `useEffect`; e2e `waitForTimeout` → koşullu bekleme; `index.css:272`
    yorumu; Vitest `pool: 'vmThreads'` (ölçerek).

## Doğrulama

Her adım: `prettier --check src e2e`, (rota değiştiyse `vite build`), `tsc -b --noEmit`, `eslint src --quiet`,
`vitest run`; görsel adımlarda tarayıcıda ekran görüntüsü ve konsol temiz. Teslimde denetmen teslim kapısı.
E2E yalnızca TL isterse.
