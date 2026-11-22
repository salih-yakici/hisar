# TL yama izni (§1.1) — DZ2 izin listesi girdileri

Tarih: 2026-11-23

**Tür:** ANAYASA §1.1 yazılı izin kaydı (tek yol: ADR + `docs/denetim/` kaydı; adlandırma `docs/denetim/README.md`
`<tarih>-yama-izni-<konu>.md`). Bu dosya bir denetmen kararı değildir; `KARAR:` satırı taşımaz, `Denetim:` atfı
olarak kullanılmaz. İlk adı `2026-11-23-dz2-izin.md` idi (adım 4b incelemesi bulgu 5 ile yeniden adlandırıldı).

**TL'nin sözleri (2026-11-23):** "Daralt" · "İzin listesine al". Bağlam: DZ2 adım 7 ölçümü bazı ön yüz kural
tanımlarının kaynak tanımdan (`docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md:156-166`) farklı kurulduğunu
gösterdi; kaynağa dönen kalemler kural içi daraltma ya da kalıcı izin listesidir (ADR-094 ek 2, ek 3). Onaylı tanımda
(DZ2 sürüm 3 C2) ve kaynakta olmayan girdiler bu izinle izin listesine girer.

**Plan ve karar:** `docs/planlar/DZ2.md` C3 (sürüm 5 @ `eb95ddf1`), tasarım kapısı UYGUN
`docs/denetim/2026-11-23-dz2-v5-tasarim.md`; ADR-094 ek 2 ve ek 3; ANAYASA §15.34.

## Kalemler

| Kural | Girdi | Tavan | Gerekçe (özet; ayrıntı ADR-094 ek 2) |
|---|---|---|---|
| S12 dosya adı = ana bileşen | `*-charts.tsx` | 1 dosya: `frontend/src/features/analytics/components/voice-charts.tsx` | tek ekranın dört grafik bileşeni birlikte |
| S12 dosya adı = ana bileşen | `frontend/src/features/landing/components/sections/*.tsx` | 6 dosya (`catalog-developers`, `kit`, `models-agents`, `services`, `trust`, `vision-platform`) | dosya başına birden çok bölüm ya da ortak parça |

S5 playground girdileri (`components/shared/playground/layout.tsx`, `run-details.tsx`) bu izinde değildir: kaynak tanım
"izinli playground" dediği için kalıcı izin listesi girdisidir (ADR-094 ek 3).

## Kapsam

Yalnızca yukarıdaki dosyalar ve tavanlar. Yeni kullanımı yasak: tavan büyümez, kalıba yeni dosya giremez; başka
kural ve dosya bu izne dayanamaz. Kodda her girdinin yerinde
`YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md)` işareti bulunur (DZ2 adım 7b ile konur);
`code-standard.test.ts` izin listesini ve tavanı denetler.

## Kaldırma

- **Koşul:** `docs/planlar/DZ5.md` sürüm 10 @ `546ee33d` adım 11 "DZ2 izin listesi girdilerinin kaldırılması": dosyalar
  kaynak ad kalıbına (`parts`, `sections`, `fields`) ya da dosya başına tek bileşene bölününce girdi, kodda işaret,
  ADR-094 ek 2 satırı ve ANAYASA §15.34 kalkar.
- **Tarih:** DZ5 teslim kapısı, **en geç 2027-01-31**. O tarihte kalkmamışsa TL karar verir (uzatma ancak yeni izin
  kaydıyla).
