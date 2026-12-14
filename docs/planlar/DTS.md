# DTS — Dar ekranda sayfa başlığındaki düğmeler yatay taşmasın

**Durum: sürüm 1 (2026-12-08). TL onayı 2026-12-08 ("Alt satıra geçsin, onaylı (Önerilen)"; K1 öneri); denetmen tasarım kapısı bekliyor.** Sürüm geçmişi sonda.

## Sayfa 1 — TL için

**TL isteği (aynen, yöneticinin görev özetinden):** "taşma işini aç".

**Ne:** Telefon genişliğinde (390 px) asistan düzenleme sayfası yana kayıyor. Nedeni başlıktaki Erişim, Şablon olarak
dışa aktar ve Arşivle düğmeleri. Düğmeler tek satıra sığmayınca alt satıra geçecek. Değişiklik bütün sayfaların
kullandığı ortak başlık bileşeninde, tek satırlık bir düzeltme. Düğmeler, sıraları ve yaptıkları aynı kalır. Değişen
yalnızca yerleşim.

**Neden (ölçüldü):**
- SAS işinde ölçüldü: 390 px'te sayfa genişliği 421 px. Bu sorun SAS'tan önce de vardı.
- Kök neden ortak başlık bileşeninde. Bileşen düğme grubunun daralmasını yasaklıyor. Bu yüzden grup kendi içinde alt
  satıra geçemiyor ve ekrandan taşıyor.
- Aynı bileşeni düğmeli başlıkla 18 dosya kullanıyor. Düğmeleri dar ekrana sığmayan her sayfada aynı taşma olur:
  koleksiyon ayrıntısı, analitik, operasyon şablon ayrıntısı gibi.
- Depo dışında, aynı yerleşimle tarayıcıda denendi:
  - bugünkü hâliyle 390 px'te genişlik 449 px (taşıyor);
  - düzeltmeyle 390 px'te genişlik 390 px, Arşivle alt satırda;
  - 1440 px'te önce de sonra da düğmeler aynı satırda, yerleri aynı.

**Kapsam dışı:**
- Düğmeleri menüye taşımak (K1'deki alternatif).
- Başlık dışındaki taşmalar. Adım çubuğu kendi içinde yana kayıyor, sayfayı taşırmıyor.
- Başka ekranların tasarım değişikliği.
- E2E koşusu.

**Kararlar:**
- **K1 — Sığmayan düğmeler ne olsun?** Öneri: ortak başlıkta alt satıra geçsinler.
  - Artısı: tek satır değişiklik; aynı sorun bütün sayfalarda biter; düğmeler, klavye sırası ve testler değişmez.
  - Eksisi: dar ekranda başlık bir satır uzar.

  Alternatif: dar ekranda ikincil düğmeler "Diğer" menüsüne girsin (kurulu `dropdown-menu`).
  - Artısı: başlık tek satır kalır.
  - Eksisi: yalnızca asistan sayfası düzelir. Arşivle / Kalıcı sil onay pencereleri ve Erişim yan paneli menüden
    açılacak biçimde yeniden kurulur. Bu davranış değişikliği demek. "Arşivle" ve "Kalıcı sil" düğmesini arayan
    birim ve E2E testleri de kırılır.

**Kabul ölçütü:**
1. Asistan düzenleme sayfası 390×844'te `scrollWidth` = `clientWidth` (yatay taşma yok). Ölçüm şu durumlarla yapılır:
   - üç düğmeli hâl;
   - arşivdeki asistanda Arşivden çıkar / Kalıcı sil hâli.
2. 1440×900'de başlık düğmeleri önceki gibi tek satırda, yerleri aynı (önce/sonra ekran görüntüsü).
3. Düğmeli başlığı olan öteki sayfalar 390×844'te yatay taşmıyor (ölçülen liste teknik ekte), 1440'ta değişmemiş.
4. Klavyeyle Sekme sırası başlık → Erişim → Şablon olarak dışa aktar → Arşivle; odak halkası görünür; düğmeler Enter /
   Boşluk ile açılıyor.
5. Ön yüz kapıları yeşil; eylem davranışı ve testler değişmemiş.

**Adım → sahip:**

| Adım | Sahip | İş |
|---|---|---|
| 1 | frontend-engineer | Ortak başlık bileşeninde düğme grubu alt satıra geçebilir; tarayıcıda 390 / 1440 önce/sonra ölçüm ve klavye denemesi |

**Risk:** Düğme grubu yalnızca kendisi tek satıra sığmadığında değişir. Geniş ekranda hiçbir sayfa etkilenmez. Dar
ekranda bazı sayfaların başlığı bir satır uzar; istenen de budur.

## Teknik ek

### Bugün (ölçüldü)

Ölçüm `claude/dts` @ 15288130 (origin/main).

- **`frontend/src/components/shared/page-header.tsx::PageHeader`** (26 satır). Dış kap
  `flex flex-wrap items-start justify-between gap-4`, başlık `min-w-0`. Eylem kabı:

  ```tsx
  {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
  ```

  Kök neden şöyle işliyor:
  - eylem kabı `flex-wrap` dış kapta kendi satırına iner;
  - `shrink-0` yüzünden genişliği içeriğin tek satırlık genişliği (max-content) olur, satır genişliğine daralmaz;
  - içteki `flex-wrap` kabı da genişliği sınırlanmadığı için hiç sarmaz;
  - kap `nowrap` olduğu için doğrudan çocukları da sarmaz.
- **`frontend/src/features/assistants/components/assistant-wizard.tsx:214`.** Düzenlemede `actions` prop'u
  `<div className="flex flex-wrap items-center gap-2">` sarmalıyla `PageHeader`'a verilir. Ebeveyn `shrink-0` olduğu için
  bu sarmal etkisiz.
- **`frontend/src/routes/_app/assistants/-assistant/assistant-page.tsx:87–102`.** Eylemler şunlar:
  - `AccessButton` ("Erişim", `features/assistants/components/access-button.tsx`, `SidePanel` tetikleyicisi);
  - `ExportTemplateButton` ("Şablon olarak dışa aktar", `lifecycle/export-template-button.tsx`);
  - `ArchiveControls` ("Arşivle"; arşivdeyse "Arşivden çıkar" + "Kalıcı sil", kendi `flex flex-wrap` kabında;
    `archive-controls.tsx`).
- **Ekran:** `scratchpad/sas-ekran/sonra-davranis-390.png` görüntüsünün genişliği 421 px. Arşivle düğmesi sağ kenardan
  taşıyor. Başlığın altındaki şeritler sığıyor. `Stepper` kendi kabında kayıyor (`components/shared/stepper.tsx:28`
  `overflow-x-auto`), sayfayı taşırmıyor.
- **Depo dışı deneme** (`scratchpad/dts/`). Aynı CSS düz HTML'e yazıldı; Playwright (kurulu `frontend/node_modules`,
  Chrome kanalı) ile `document.documentElement.scrollWidth` ve düğme `top` değerleri okundu:

  | Genişlik | Eylem kabı | scrollWidth | Düğme satırları |
  |---|---|---|---|
  | 390 | bugünkü `flex shrink-0` | 449 | tek satır (taşıyor) |
  | 390 | `flex min-w-0 flex-wrap` | 390 | 2 + 1 |
  | 390 | `flex min-w-0 flex-wrap`, iç sarmal yok (doğrudan çocuklar) | 390 | 2 + 1 |
  | 1440 | iki hâl | 1440 | tek satır, aynı `top` |

  Yazı tipi yaklaşık olduğu için 449 ile 421 farklı. Kök neden ve düzeltmenin etkisi aynı.
- **Tüketiciler.** `PageHeader` 48 dosyada kullanılıyor. `actions` verenler 18 dosya; `actions` yoksa eylem kabı hiç
  çizilmez:
  - `features/analytics/components/kit/drill-header.tsx`
  - `features/assistants/components/assistant-wizard.tsx`
  - `features/collections/components/collection-detail.tsx`
  - `features/ops/components/{template-detail,tenant-detail}.tsx`
  - `features/skills/components/skill-editor.tsx`
  - `routes/_app/-analytics/{analytics-page,calls-page,records-page}.tsx`
  - `routes/_app/analytics_.calls.$callId.tsx`
  - `routes/_app/analytics_.runs.$runId.tsx`
  - `routes/_app/analytics_.runs.index.tsx`
  - `routes/_app/assistants/index.tsx`
  - `routes/_app/skills/index.tsx`
  - `routes/_app/tasks.tsx`
  - `routes/_app/voice_.batches.$batchId.tsx`
  - `routes/ops/assistant-health.tsx`
  - `routes/ops/templates/index.tsx`
- **Testler.** `PageHeader`'ın kendi testi yok. Hiçbir test sınıf adını (`shrink-0`, `flex-wrap`) denetlemiyor
  (`git grep -n "shrink-0\|flex-wrap" -- 'frontend/src/**/*.test.*' 'frontend/e2e/**'` boş). jsdom yerleşim
  hesaplamaz.
- **Belge.** design-dna › Doğrulama: "Her ekran tarayıcıda 1440×900 ve 390×844 … yatay taşma yok". Kural yazılı, ihlal
  ediliyor. docs/10:882 yalnızca "Uygulama içi başlık `PageHeader`" der, yerleşim tarif etmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Sığmayan eylemlerin yerleşimi | (a) CSS flex sarma (Tailwind `flex-wrap`, `min-w-0`; yığında). (b) shadcn `dropdown-menu` (`components/ui/dropdown-menu.tsx`, kurulu) ile dar ekranda "Diğer" menüsü. (c) Yatay kaydırma (`overflow-x-auto`) | (a). Kök neden ortak bileşendeki tek sınıf. Tek satırla 18 tüketicinin hepsi düzelir. (b) dialog ve yan panel tetikleyicilerini menü öğesine çevirmeyi ister (odak dönüşü, `ConfirmDialog` `trigger` yapısı), yalnızca bir sayfayı düzeltir, rol değişince test seçicileri kırılır (K1). (c) düğmeleri gizler, design-dna'nın taşma kuralının ruhuna aykırı |
| Ortak kod (§6 madde 0) | `frontend-gates` › Ortak yardımcılar: `components/shared/page-header.tsx::PageHeader` | Düzeltme orada. Sayfada sarmal eklemek (assistant-wizard'ın bugünkü etkisiz sarmalı gibi) ikinci kopya olur ve kök nedeni bırakır. Yeni yardımcı yok |

Yeni bağımlılık yok.

### Etki haritası (§10)

Arama: `git grep -n "PageHeader" -- frontend/src docs .claude` ve 18 `actions` tüketicisi (yukarıda, `awk` ile
`<PageHeader` bloklarında `actions=` arandı).

| Ad | Değişiklik | Tüketiciler | Adım / sahip |
|---|---|---|---|
| `PageHeader` eylem kabının yerleşimi | Davranış (yalnızca görsel). Eylemler tek satıra sığmadığında kendi içinde sarar. Sığdığında değişmez. Ad, imza ve DOM sırası değişmez | Yukarıdaki 18 `actions` tüketicisi. Aynı sahip (frontend-engineer), aynı adımın görsel doğrulamasında 390 / 1440 ölçülür | 1, frontend-engineer |
| E2E seçicileri | Değişmez, çünkü düğmeler aynı rol ve adla aynı DOM'da kalır. `frontend/e2e/assistants.spec.ts:120,124,133` ve `evaluations.spec.ts:56–58` `getByRole("button", { name: "Arşivle" / "Kalıcı sil" })` | — | — |
| Birim testleri | Değişmez, çünkü sınıf denetleyen test yok. Ad seçicileri (`export-template.test.tsx:24,33`, `collection-archive.test.tsx:85–111`) aynı rol ve adı bulur | `npx vitest run src/features/assistants src/features/collections` adım 1'de koşulur | 1 |
| `assistant-wizard.tsx:214` iç sarmal | Değişmez. Düzeltmeden sonra etkisiz değil ama gereksiz; kaldırmak plan dışı temizlik olur | — | — |
| docs/10:882, ANAYASA:260, `.claude/skills/frontend-gates/SKILL.md:64` | Değişmez, çünkü bileşeni adıyla anar, yerleşim tarif etmez | — | — |

### Tasarım

Modül yok (ön yüz paylaşılan bileşeni). Sözleşme, API, veri ve olay değişmez. Desen: §4.1 `components/shared` tek
bileşen.

`frontend/src/components/shared/page-header.tsx`:

```tsx
// önce
{actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
// sonra
{actions && <div className="flex min-w-0 flex-wrap items-center gap-2">{actions}</div>}
```

- `flex-wrap`: dış kap eylem kabını yerleştirirken içeriğin tek satırlık genişliğini kullanır. Bu yüzden geniş ekranda
  başlıkla yan yana durma kuralı aynı kalır. Kap ancak kendi satırında da sığmazsa daralır ve doğrudan çocukları sarar.
- `min-w-0`: kabın içeriğin en geniş öğesinden de dar olabilmesini sağlar. En uzun düğme ("Şablon olarak dışa aktar")
  390'da sığıyor; sınıf, uzun etiketli bir düğmenin kabı yeniden taşırmasına karşı.
- `shrink-0` kaldırılır.

**Yama değildir, çünkü:**
- kök neden (daralma yasağı) kaldırılıyor;
- dar ekran için ayrı kural, gizleme ya da kaydırma eklenmiyor;
- Tailwind / flexbox'ın kendi sarma mekanizması kullanılıyor.

Klavye: DOM sırası değişmez, Sekme sırası aynı. Görsel sıra DOM sırasını izler (`order` / `flex-row-reverse` yok).

Dosya listesi: `frontend/src/components/shared/page-header.tsx` (1 satır).

### Adımlar (adım başı commit)

**Adım 1, frontend-engineer.**
- **Dosya:** `frontend/src/components/shared/page-header.tsx`.
- **Test (§9):**
  - jsdom yerleşim ölçmez, yerleşim için birim testi yazılmaz; kanıt tarayıcı ölçümü;
  - hedefli: `npx vitest run src/features/assistants src/features/collections src/architecture.test.ts src/code-standard.test.ts`;
  - ayrıca `npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`.
- **Görsel doğrulama** (yerel yığın, açık tema; koyu temada 390 bir kez):
  - asistan düzenleme 390×844 ve 1440×900, önce/sonra: düzenleme kademeli asistan (üç düğme) ve arşivdeki asistan
    (Arşivden çıkar + Kalıcı sil);
  - koleksiyon ayrıntısı, analitik genel bakış, operasyon şablon ayrıntısı (yayında, iki düğme), görevler ve skill
    listesi 390 / 1440;
  - her ekranda `document.documentElement.scrollWidth === clientWidth` konsoldan okunur, rapora sayıyla yazılır;
  - klavye: Sekme ile başlık düğmeleri sırayla, odak halkası görünür, Enter ile Erişim paneli ve Arşivle onayı
    açılır, Escape ile kapanınca odak düğmeye döner;
  - görüntüler `scratchpad/dts-ekran/` altına (depoya girmez).
- **Belge:** yok (yerleşim belgelenmiş kuralı yerine getiriyor; docs/10 değişmez).

Başka sayfada kök nedeni başlık dışında olan taşma bulunursa plan dışıdır. Ajan durur, yönetici türünü belirler.

### Anayasa / ADR etkisi

Yok.

### Doğrulama

- `frontend-gates` kapı komutları (adım 1'deki hedefli koşu). Tek tam `npx vitest run` teslim kapısından önce.
- Görsel doğrulama ve klavye (yukarıda), kabul ölçütü 1–4 sayılarla.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına.
- reviewer hat sonunda; teslim kapısı auditor. E2E yok (TL istemedi; seçiciler değişmiyor).

### İzleme

| İstek | Madde |
|---|---|
| "taşma işini aç" (asistan sayfası 390'da 421 px) | Kabul 1, adım 1 |
| Kök nedeni koddan ölç | Bugün (ölçüldü) › `page-header.tsx`, depo dışı deneme tablosu |
| Aynı desen başka sayfada taşıyor mu; ortak bileşende mi sayfada mı | Tüketiciler (18), Hazır çözüm notu › Ortak kod, kabul 3 |
| Hazır desen, yeni bağımlılık yok | Hazır çözüm notu (a) / (b) / (c), K1 |
| Davranış değişmez, yalnızca yerleşim | Tasarım (DOM ve sıra aynı), kabul 4–5 |
| 390×844 ve 1440×900 önce/sonra, taşma yok, klavye | Adım 1 görsel doğrulama, kabul 1–4 |
| Etki haritası, e2e seçicileri | Etki haritası › E2E seçicileri satırı |

### Sürüm geçmişi

- Sürüm 1 (2026-12-08): ilk sürüm.
