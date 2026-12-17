# NA — Ön yüz npm audit düzeltmesi: üretim bağımlılıklarında vite, seroval, fast-uri

**Durum: sürüm 1 (2026-12-17), TL onayı bekliyor.** Dal `claude/na` (`origin/main` 73cff6f8). Yalnızca kilit dosyası.

## Sayfa 1 — TL için

**TL'nin sözü:** "audit'i ayrı düzelt".

**Neden:** CI güvenlik adımı (`npm audit --omit=dev --audit-level=high`) main'de kırmızı; WA PR'ı (#47) bunu bekliyor.
Üç paket açıklı: `vite` 8.3.4 (kritik, GHSA-p4f5-76q4-ffq7, geliştirme sunucusu ağdan erişilince uzaktan kod
çalıştırma), `seroval` 1.6.8 (orta), `fast-uri` 3.1.8 (orta).

**Ne değişir:** yalnızca `frontend/package-lock.json`; üç paket mevcut sürüm aralığı içinde yamalı sürüme çıkar.
`package.json` değişmez. Ekran, davranış, sözleşme değişmez.

**Kabul ölçütü:** `npm audit --omit=dev --audit-level=high` 0 ile çıkar ve 0 açık raporlar; ön yüz kapılarının hepsi
yeşil; üretilen portal derlemesi aynı biçimde kurulur.

**Riskli alanlar:** güvenlik (tedarik zinciri, §7 madde 14) — sürüm yükseltmesi; yetki / kiracı / veri / dış API /
kalite veto alanı: yok.

**Kapsam dışı:** geliştirme bağımlılıklarındaki 22 açık (CI kapısı bunları saymaz; aşağıda K1); yeni bağımlılık; kod.

**TL sorusu:**
- **K1 — Geliştirme bağımlılıklarındaki açıklar ayrı iş olsun mu?** Tam `npm audit` 25 açık gösteriyor (2 kritik:
  `cross-spawn`, `vite`; 6 yüksek: `body-parser`, `systeminformation`, `undici`, `zod` 3 vb.); 22'si yalnızca
  geliştirme araçlarında (`shadcn` CLI zinciri, eslint, ts-morph). Öneri: bu PR dar kalsın, WA'yı açsın; geliştirme
  açıkları ayrı plan (NA2) olsun. Alternatif: tam `npm audit fix` bu PR'a girsin (eslint 10.11 → 10.17,
  typescript-eslint 8.71 → 8.76, shadcn 4.21 → 4.24, ts-morph 26 → 28; ~150 kilit girdisi; lint kuralı ve tip farkı
  riski).

**Adım → sahip:** 1 adım, frontend-engineer. **Risk:** düşük; vite ve seroval küçük sürüm atlıyor (yayın notu okunur).

## Teknik ek — denetmen için

**Bugün (ölçüldü, 73cff6f8, geçici kopyada):**
- `vite` `devDependencies`'te (`^8.3.4`) ama `@tailwindcss/vite` (`dependencies`) üzerinden üretim ağacında; kilitte
  `dev` işaretsiz — `--omit=dev` bu yüzden yakalıyor. `seroval` `@tanstack/react-router` → `router-core` (`^1.6.7`)
  üzerinden; `fast-uri` `@hookform/resolvers` → `ajv` 8.20.0 üzerinden.
- `npm audit fix --omit=dev --package-lock-only` ile `npm update vite seroval fast-uri --package-lock-only` **aynı**
  sonucu verir: `package.json` değişmez, kökteki aralıklar aynı, 28 kilit girdisi değişir:

| Paket | Önce | Sonra | Not |
|---|---|---|---|
| `vite` | 8.3.4 | 8.4.4 | kritik açık 8.3.7'de kapalı; aralık `^8.3.4` içinde en yeni |
| `rolldown` (+ 14 platform ikilisi, `@oxc-project/types` 0.152.0 → 0.163.0) | 1.2.12 | 1.5.1 | vite 8.4 `~1.5.0` istiyor |
| `seroval` | 1.6.8 | 1.9.4 | `seroval-plugins` 1.6.8 kalır (eş bağımlılığı `^1.0`) |
| `fast-uri` | 3.1.8 | 3.1.9 | yama sürümü |
| `postcss` | `vite/node_modules` altında 8.5.30 | kök düzeyde 8.5.30 | sürüm aynı, yalnızca yer |
| yeni: `@rolldown/binding-wasm32-wasi`, `napi-windows-process-start-time`, `@tailwindcss/oxide-wasm32-wasi` altı 6 wasm yardımcısı | — | — | isteğe bağlı platform paketleri; macOS / Linux'ta kurulmaz |

- Ön doğrulama (aynı kilitle geçici kopya, Node 24): `npm ci` 0, `npx tsc -b --noEmit` 0, `npx vite build` 0
  (`vite/8.4.4`), `npx vitest run` 191 dosya / 864 test geçti, `npm audit --omit=dev --audit-level=high` 0.
- Tam `npm audit fix` (seçeneksiz) `package.json`'ı değiştirmez ama geliştirme ağacında ~150 girdiyi değiştirir (K1).
- §8 › Paket ve kilit: npm (`package-lock.json`); §7 madde 14: JS bağımlılığı kilitle kurulur, "yükseltme önce yayın
  notu ve bilinen olaylar okunarak, testle yapılır". Sürüm aralığını daraltma ya da tam sabitleme kuralı yok
  (`package.json` `^` aralıkları kullanıyor); sabit sürüm kilit dosyasındadır.
- `frontend/vite.config.ts` `server` bloğunda `host` yok: geliştirme sunucusu yalnızca yerelde dinliyor; açık
  üretimi etkilemez (portal imajı nginx'te statik dosya sunar), ama CI kapısı kırmızı.

**Hazır çözüm notu (§6):**

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Üç üretim açığını kapatmak | `npm audit fix` (tam); `npm audit fix --omit=dev`; `npm update <3 paket>`; `overrides`; yama hattına sabitleme (`vite` 8.3.8, `seroval` 1.6.12) | `npm update vite seroval fast-uri --package-lock-only` (= `audit fix --omit=dev`): npm'in kendi aracı, yalnızca kilit, 28 girdi. Tam fix kapsamı aşar (K1). `overrides` ve yama hattı sabitlemesi `package.json` değiştirir, kalıcı kural ekler; gerek yok. |

**Modül / sözleşme:** yok (§2 modülü yok; şema, üretilen tip, dış API değişmez).

**Etki haritası (§10, ADR-102 madde 4):** ad taşınmıyor, sözleşme değişmiyor; tüketici araç zinciridir:
- `frontend/vite.config.ts` — `vite`, `@tailwindcss/vite`, `@tanstack/router-plugin/vite`, `@vitejs/plugin-react`,
  vitest `test` bloğu → `vite build`, `vitest run` ile doğrulanır (adım 1).
- `frontend/src/routeTree.gen.ts` — router eklentisi üretir; `vite build` sonrası `git diff` boş olmalı (adım 1).
- `frontend/Dockerfile` — `npm ci` + `npm run build`; dosya değişmez, portal imajı sonraki güncellemede yeni kilitle
  kurulur (devops işi yok; `update.sh` kilit değişikliğini görür).
- `.github/workflows/ci.yml` — `security`, ön yüz ve vitest parçaları aynı kilitle `npm ci`; değişiklik yok.
- `tools/pyright` ayrı kilit, etkilenmez. `seroval` doğrudan kullanılmıyor (`git grep seroval -- frontend/src` boş).

**Adımlar:**
1. **frontend-engineer** — `frontend/package-lock.json`: güncel HEAD'de yukarıdaki `npm update` komutunu koşar;
   `package.json` değişirse ya da 28 girdiden farklı bir paket değişirse durur (tetik). `vite` 8.4 ve `seroval`
   1.7–1.9 yayın notlarını okur, kırıcı değişiklik notunu commit iletisine yazar. Test seviyesi: ön yüz kapılarının
   tamamı (kilit bütün araç zincirini etkiler): `npm ci`, `npm run gen:types` + `git diff --exit-code`,
   `npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`, `npx vitest run`, `npx vite build` (sonra
   `git diff --exit-code -- src/routeTree.gen.ts`), `npm audit --omit=dev --audit-level=high`. E2E yok.

**Doğrulama:** kapı komutları çıkış kodlarıyla rapora; CI'da `security` işi yeşil; portalın görsel kontrolü gerekmez
(kod ve CSS değişmez; derleme çıktısı rolldown sürümüyle değişebilir, davranış değil).

**Tetik ve risk:** kapı kırmızıysa ve düzeltmesi kod ya da `package.json` istiyorsa → tetik (kapsam), dur, TL'ye
seçenek (ör. yama hattına sabitleme). Risk: rolldown 1.2 → 1.5 paketleme farkı (derleme + vitest ölçüldü, yeşil);
seroval 1.9 yalnızca router'ın SSR serileştirmesinde, portal SPA.

**İzleme:**

| İstek | Madde |
|---|---|
| "audit'i ayrı düzelt" | Sayfa 1, adım 1 (ayrı dal, yalnızca kilit) |
| CI `npm audit --omit=dev --audit-level=high` → 0 | Kabul ölçütü, Doğrulama |
| WA (#47) beklemesin | Kapsam dar (K1 önerisi) |
