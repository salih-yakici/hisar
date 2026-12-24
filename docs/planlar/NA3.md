# NA3 — Ön yüz üretim ağacında es-toolkit açığı (GHSA-mc5p-3gj7-h877)

**Durum: sürüm 1 (2026-12-22), TL onayladı (2026-12-23, "Uygundur").** Dal `claude/na3` (main `7b3853e0`). NA / NA2 emsali.

## Sayfa 1 — TL için

**TL'nin sözü:** yöneticinin sorusu "es-toolkit yükseltmesini SBN'den sonra küçük ayrı bir iş olarak yapalım mı?",
TL'nin cevabı "Yap".

**Neden:** `npm audit --omit=dev --audit-level=high` bir yüksek önemli açık buluyor. Açık `es-toolkit` 1.52.0'da;
paket portala grafik kütüphanesi `recharts` ile geliyor. Açık yalnızca `template` işlevinde ve recharts bu işlevi
kullanmıyor, kendi kodumuz da es-toolkit'i doğrudan kullanmıyor. Yani bugün istismar edilebilir bir yol yok. Yine
de CI'daki üretim denetimi bu açık yüzünden kırmızı.

**Ne değişir:** Yalnızca kilit dosyasında tek paket değişiyor: es-toolkit 1.52.0 → 1.53.2. `package.json`,
`overrides` ve recharts sürümü aynı kalıyor. Ekranda ve davranışta değişiklik yok.

**Kabul ölçütü:** Üretim denetimi 0 açık raporluyor. Ön yüz kapılarının hepsi yeşil. Seçilen sürüm en az iki
haftalık.

**Riskli alanlar:** güvenlik (tedarik zinciri, §7 madde 14; üretim ağacında yama sürümü). Yetki, kiracı, veri, dış
API ve kalite veto alanı: yok.

**Kapsam dışı:** Tam denetim geliştirme araçlarında iki açık daha gösteriyor: `parse5` (yüksek, jsdom altında) ve
`postcss-selector-parser` (orta). Bunlar portala gitmiyor ve TL isteğinde yok; gecelik tam denetim bunları
raporlar. Bu plan onlara dokunmuyor.

**TL sorusu:** yok (yalnızca onay).

**Adım → sahip:** 1 frontend-engineer (kilit güncellemesi ve kapılar); 2 teslim kapısı (reviewer + auditor).
**Risk:** düşük. Geçici kopyada ölçüldü, sonuçlar aşağıda.

## Teknik ek — denetmen için

**Bugün (ölçüldü; `7b3853e0`, geçici kopyada; npm 11.6.0, Node 24.10):**
- `npm audit --omit=dev --audit-level=high` → çıkış 1. Bulgu: `es-toolkit >=1.26.0 <1.53.1`, yüksek,
  GHSA-mc5p-3gj7-h877. Zincir (`npm ls es-toolkit --package-lock-only --all`): `recharts@3.10.1` →
  `es-toolkit@1.52.0`, tek kopya. recharts'ın aralığı `^1.39.3` (`npm view recharts@3.10.1 dependencies.es-toolkit`).
- recharts'ın es-toolkit kullanımı (`npm pack recharts@3.10.1`, `lib` ve `es6` içinde içe aktarma sayımı): yalnızca
  `compat/{get,isEqual,last,maxBy,minBy,omit,range,sortBy,sumBy,throttle,uniqBy}`. `compat/template` yok.
  `git grep es-toolkit -- frontend ':!frontend/package-lock.json'` boş, yani doğrudan kullanım da yok.
- Yayın tarihleri (`npm view es-toolkit time`): 1.53.1 2026-10-30, 1.53.2 2026-11-06, 1.54.0 2026-12-11. 1.54.0 iki
  haftadan yeni (§7.14, docs/08 › Güvenlik taraması). 1.53.2 bu kurala uyan en yeni sürüm.
- 1.53.1 ve 1.53.2 yayın notları (paketteki `CHANGELOG.md`): 1.53.1 güvenlik düzeltmesi, `compat/template`,
  `defaultsDeep`, `unset`, `omit`, `pullAt` işlevlerinde `__proto__` / kod enjeksiyonu kapanıyor; değişen davranış
  Lodash ile aynı. 1.53.2'de `sortBy` / `orderBy` döngüsel içe aktarma uyarısı ile `truncate`, `isError` ve
  `reduceAsync` düzeltmeleri var. recharts'ın kullandığı `omit` ve `sortBy` bu listede; değişiklik yalnızca
  `__proto__` yoluyla ve paketleyici uyarısıyla ilgili. Lisans MIT, kurulum betiği yok, bağımlılığı yok.
- **Düzeltme yolu, iki deneme** (`package.json` ikisinde de değişmedi):
  - `npm update es-toolkit --package-lock-only --before=2026-12-08` → kilitte tek girdi değişiyor (6 satır:
    `version`, `resolved`, `integrity`); es-toolkit 1.53.2, kaynak `registry.npmjs.org`, `integrity` var.
    `--omit=dev --audit-level=high` → 0.
  - `npm audit fix --package-lock-only --before=2026-12-08` → aynı es-toolkit 1.53.2, ama ek olarak `parse5`
    8.0.1 → 8.1.1, `entities` 8.1.0 → 9.0.0, `postcss-selector-parser` 7.1.6 → 7.2.1 değişiyor, `cssesc` siliniyor
    (40 satır). Bunlar kapsam dışı, bu yüzden reddedildi.
- **Ön doğrulama** (`npm update` kilidiyle geçici kopya): `npm ci` 0; `npx tsc -b --noEmit` 0; `npm run lint` 0;
  `npx vitest run src/features/analytics src/components/shared/chat src/lib/charts src/routes` 50 dosya, 363 test
  geçti (grafik testleri `chart-spec`, `answer-chart` ve analitik ekranları dahil); `npx vite build` 0,
  `routeTree.gen.ts` aynı; `npm audit --omit=dev --audit-level=high` 0. Tam vitest koşusu teslim kapısında,
  depoda yapılacak.
- CI: `ci.yml:192` `npm audit --omit=dev --audit-level=high`, `security` işinde pip-audit'ten sonra çalışıyor.
  Pillow bulgusu pip-audit'i durdurduğu için bu adıma bugün sıra gelmiyor; bulguyu yönetici yerelde gördü.

**Hazır çözüm notu (§6):**

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| es-toolkit açığını kapatmak | `npm update es-toolkit --before=…`; `npm audit fix --before=…`; `overrides`; recharts 3.11 yükseltmesi | `npm update es-toolkit --package-lock-only --before=<koşu günü − 14>`. npm'in kendi aracı, recharts'ın aralığı içinde kalıyor, yalnızca bir kilit girdisini değiştiriyor. `audit fix` kapsam dışı geliştirme paketlerini de değiştiriyor. `overrides` kalıcı kural getirir ve yama riski taşır (§1.1). recharts yükseltmesi gerekmiyor. Hepsi reddedildi. |

**Modül / sözleşme:** yok. §2 modülü, şema, üretilen tip ve dış API değişmiyor.

**Etki haritası (§10, ADR-102 madde 4):** yok (yalnızca kilit içi yama sürümü; ad taşınmıyor). Çalışma zamanı
tüketicisi recharts. Onu kullanan dosyalar (`git grep -l 'from "recharts"' -- frontend/src`):
`components/shared/chat/answer-chart.tsx`, `lib/charts/chart-tooltip.tsx`,
`features/analytics/components/{entity-explorer,quality-vs-feedback-chart,stat-card,usage-trend-chart,voice-chart-parts}.tsx`,
`features/analytics/components/overview/charts-parts.tsx`, `routes/_app/-analytics/outcome-page.tsx`. Hepsi
frontend-engineer'ın; testleri adım 1'in hedefli koşusunda. `frontend/Dockerfile` ve CI aynı kilitle `npm ci`
yapıyor, değişiklik gerekmiyor.

**Adımlar:**
1. **frontend-engineer** — yalnızca `frontend/package-lock.json`.
   - Güncel HEAD'de `npm update es-toolkit --package-lock-only --before=<koşu günü − 14 gün>` koşulur.
   - Kilit farkı ölçülür. Beklenen: tek girdi, es-toolkit 1.53.2. Farklı bir sürüm çıkarsa sapma olarak rapora
     yazılır.
   - Şu durumlarda durulur (tetik): `package.json` değişirse, başka bir girdi değişirse, `overrides` gerekirse ya da
     açık kalırsa.
   - Commit iletisine 1.53.1 ve 1.53.2 yayın notlarının özeti ve recharts'ın kullandığı işlevlere etkisi yazılır
     (§7 madde 14).
   - Test seviyesi: `npm ci`; `npx tsc -b --noEmit`; `npm run lint`; `npx prettier --check src e2e`; grafik
     kullanan dizinlerde vitest (`src/features/analytics`, `src/components/shared/chat`, `src/lib/charts`,
     `src/routes`); `npx vite build` ve ardından `git diff --exit-code -- src/routeTree.gen.ts`;
     `npm audit --omit=dev --audit-level=high` (0). E2E yok.
2. **Teslim kapısı** — reviewer ve auditor. Öncesinde tam ön yüz koşusu: `frontend-gates` kapı komutlarının hepsi,
   tam `npx vitest run` dahil, çıkış kodlarıyla.

**Doğrulama:** Kapı komutları çıkış kodlarıyla rapora girer. Push sonrası CI `frontend` işi yeşil olur. CI'daki
`npm audit` adımı Pillow düzeltmesi gelene kadar koşmayabilir; bu yüzden yerel `--omit=dev` sonucu kanıttır. Kod ve
CSS değişmediği için görsel kontrol gerekmez.

**İzleme:**

| İstek | Madde |
|---|---|
| "es-toolkit yükseltmesini … küçük ayrı bir iş olarak" — "Yap" | Bu plan, adım 1 |
| recharts değişmez, `package.json` / `overrides` yok | Hazır çözüm notu, adım 1 tetikleri |
| recharts'ın `compat/template` kullanımı | Bugün › recharts'ın es-toolkit kullanımı |
| Kilit farkı sınırlı | Bugün › iki deneme (tek girdi) |
| Kapılar ve grafik testleri | Ön doğrulama, adım 1 ve 2 |
