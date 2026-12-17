# NA2 — Ön yüz npm audit düzeltmesi: geliştirme araçlarındaki 22 açık

**Durum: sürüm 1 (2026-12-17), TL onayı bekliyor.** Dal `claude/na2` (`origin/main` 211d48e5). NA'nın (main'de)
devamı; NA K1 kararı: "Ayrı plan NA2 (Önerilen)".

## Sayfa 1 — TL için

**TL'nin sözü:** "na2 planını başlat" (NA K1: "Ayrı plan NA2 (Önerilen)").

**Neden:** Tam `npm audit` 22 açık gösteriyor: 1 kritik, 6 yüksek, 15 orta. Hepsi yalnızca geliştirme araçlarında:
shadcn komut satırı aracı, eslint, typescript-eslint, jsdom. Portala giden paketlerde açık yok (`--omit=dev` → 0).
CI kapısı bunları saymıyor; geliştirici makinesinde ve CI'da yine de çalışıyorlar.

**Ne değişir:** Kilit dosyası değişiyor; üç doğrudan araç aynı ana sürüm içinde yükseliyor: eslint 10.11 → 10.16,
typescript-eslint 8.71 → 8.74, shadcn 4.21 → 4.23. Bir kural testinde tek satır tip uyarlaması var (eslint
10.16 kendi tip tanımını sıkılaştırdı). `package.json` değişmiyor, yeni `overrides` yok, ana sürüm atlaması yok.
Ekranda, davranışta ve sözleşmede değişiklik yok; portal derlemesi aynı.

**Kabul ölçütü:** Tam `npm audit` 0 açık raporlar ve `--omit=dev --audit-level=high` 0 kalır. Ön yüz kapılarının
hepsi yeşil. Seçilen her sürüm en az iki haftalık.

**Riskli alanlar:** güvenlik (tedarik zinciri, §7 madde 14); sürüm yükseltmesi, yalnızca geliştirme ağacında.
Yetki / kiracı / veri / dış API / kalite veto alanı: yok.

**Kapsam dışı:** mevcut `overrides` satırları (`ip-address`, `postcss`; ikisi de hâlâ etkin, dokunulmuyor),
üretim bağımlılıkları, en yeni sürümler (iki haftadan yeni oldukları için alınmıyor).

**TL sorusu:**
- **K1 — Geliştirme araçları otomatik denetlensin mi?** Öneri: PR kapısı değişmesin (yalnız üretim, HIGH ve
  üstü). Tam `npm audit --audit-level=high` gecelik güvenlik işine eklensin; bulgu çıkınca gece kırmızı olur, PR'ları
  engellemez (adım 2, devops). Gerekçe: geliştirme araçlarına sık uyarı geliyor ve bunların çoğu Windows'a özgü.
  Düzeltmesi çoğu zaman iki haftalık olmuyor, `npm audit`'in de istisna dosyası yok. PR kapısına alınırsa her yeni
  uyarı ilgisiz PR'ları kırar (NA'da WA #47 böyle beklemişti). Alternatif A: PR kapısı tam denetime genişlesin; en
  sıkı seçenek bu, ama ADR-079 eki ve `frontend-gates` değişikliği ister. Alternatif B: otomatik izleme olmasın,
  NA2 tek seferlik kalsın.

**Adım → sahip:** 1 frontend-engineer (kilit ve tek test satırı); 2 devops (yalnızca K1 öneriyle kabul edilirse).
**Risk:** düşük. Lint, tsc, vitest, derleme ve shadcn aracı geçici kopyada ölçüldü, sonuçlar aşağıda.

## Teknik ek — denetmen için

**Bugün (ölçüldü, 211d48e5, geçici kopyada; npm 11.6.0, Node 24.10):**
- `npm audit`: 22 (1 kritik, 6 yüksek, 15 orta); `--omit=dev`: 0. Hepsinde `fixAvailable: true`. Zincirler
  (`npm ls <paket> --package-lock-only --all`):

| Açık (önem) | Kilitteki sürüm | Zincir |
|---|---|---|
| `cross-spawn` (kritik; GHSA-ghv9, m6qr, w3gc, Windows) | 7.0.6 | `eslint`; `shadcn` → `@dotenvx/dotenvx` → `execa`, `@modelcontextprotocol/sdk`, `execa` |
| `body-parser` (yüksek), `qs` (orta) | 2.3.0, 6.16.0 | `shadcn` → `@modelcontextprotocol/sdk` 1.32.1 → `express` 5.2.1 |
| `hono`, `@hono/node-server` (orta) | 4.13.13, 2.1.3 | `shadcn` → `@modelcontextprotocol/sdk` |
| `systeminformation` (yüksek, Windows) | 5.33.15 | `shadcn` → `@dotenvx/dotenvx` |
| `undici` (yüksek) | 7.30.0 | `jsdom` 29.1.1; `shadcn`, `@shadcn/registry`, `@dotenvx/dotenvx` |
| `zod` (yüksek, `<4.6.6`) | **3.25.76** | yalnızca `shadcn/node_modules/zod` ve `@shadcn/registry/node_modules/zod`. Portaldaki `zod` 4.6.7 (`dependencies`, `^4.6.7`) açık aralığının dışında, etkilenmiyor |
| `shadcn` (doğrudan), `@shadcn/registry` (yüksek) | 4.21.1, 0.1.0 | yukarıdakiler + `ts-morph` |
| `ts-morph`, `@ts-morph/common` (orta) | 26.0.0, 0.27.0 | `shadcn` → `minimatch` |
| `minimatch` (orta) | 10.2.6 | `eslint`, `@eslint/config-array`, `@ts-morph/common`, `@typescript-eslint/typescript-estree` |
| `eslint` (doğrudan), `@eslint/config-array` (orta) | 10.11.0, 0.23.5 | `minimatch` |
| `typescript-eslint` (doğrudan) + 5 `@typescript-eslint/*` (orta) | 8.71.0 | `minimatch` |
| `semver` (orta) | 6.3.1, 7.8.5 | `@babel/core` (`@tanstack/router-plugin`), `shadcn` → `conf`, `typescript-estree` |

- **Düzeltme yolu, iki deneme** (`package.json` ikisinde de değişmedi, kök girdi aynı, `overrides` gerekmedi):
  - `npm audit fix --package-lock-only`: 0 açık. eslint 10.17.0 (12-11), typescript-eslint 8.76.0 (12-14), shadcn
    4.24.1 (12-04), `brace-expansion` 5.1.6 (bugün), `@babel/*` 7.29.20 (12-15). Bu sürümlerin birçoğu iki haftadan
    yeni, bu yüzden reddedildi.
  - **`npm audit fix --package-lock-only --before=2026-12-03`** (bugün − 14 gün): yine 0 açık ve `--omit=dev` 0.
    Değişen kilit girdileri: 54 değişen, 4 eklenen, 96 silinen. Silinenler `@modelcontextprotocol/sdk` ile
    express / hono zinciri ve shadcn'in `zod` 3 kopyaları.

| Paket | Önce | Sonra | Not |
|---|---|---|---|
| `eslint` (doğrudan, `^10`) | 10.11.0 | 10.16.0 | 2026-11-27 |
| `typescript-eslint` (doğrudan, `^8`) + `@typescript-eslint/*` | 8.71.0 | 8.74.0 | 2026-11-23 |
| `shadcn` (doğrudan, `^4.21.1`) | 4.21.1 | 4.23.1 | 2026-11-25; `@modelcontextprotocol/sdk` yerine `@modelcontextprotocol/server` 2.4.0 |
| `@shadcn/registry` | 0.1.0 | 0.2.2 | `zod` 3 kopyası kalkar |
| `ts-morph` / `@ts-morph/common` | 26.0.0 / 0.27.0 | 28.0.0 / 0.29.1 | dolaylı; shadcn'in aralığı, bizim doğrudan bağımlılığımız değil |
| `minimatch` | 10.2.6 | 11.0.10 | dolaylı (eslint / ts-eslint aralığı) |
| `cross-spawn`, `undici`, `systeminformation`, `semver` | 7.0.6, 7.30.0, 5.33.15, 6.3.1 / 7.8.5 | 7.1.2, 7.30.3, 5.33.31, 6.3.2 / 7.8.6 | yama sürümleri |
| `@babel/*` (22 girdi) | 7.29.7–7.29.9 | 7.29.17 | yama sürümleri; router eklentisi ve shadcn altında |
| yeni dolaylı: `@modelcontextprotocol/core` / `server` 2.4.0 (Apache-2.0), `@isaacs/nonrecursive-glob-match` 1.1.0 (BlueOak-1.0.0) | — | — | izin verici lisans; kurulum betiği yok |
| `postcss` | `vite/node_modules` 8.5.30 | kök 8.5.30 | sürüm aynı (override), yalnız yeri değişiyor; üretim ağacındaki tek fark bu |

  Değişen ve eklenen her girdi `registry.npmjs.org`'dan ve `integrity` alanı var. Kurulum betiği olan paket
  önceden yalnız `fsevents` idi, sonra da yalnız o. Doğrudan bağımlılıklarda ana sürüm atlaması yok.
- **Ön doğrulama** (bu kilitle geçici kopya, `npm ci` 0): `npm run lint` 0 (çıktısız, yeni uyarı yok);
  `npx prettier --check src e2e` 0; `npx vite build` 0, `routeTree.gen.ts` farkı boş; `npm audit` 0;
  `npx shadcn info` 0 (`components.json` okundu); `npx shadcn add button --dry-run` 0.
  **`npx tsc -b --noEmit` 2:** `src/code-standard.test.ts(355,28): TS2532`. Kaynak eslint 10.16.0
  `lib/types/index.d.ts`: `calculateConfigForFile` artık `Promise<ESLint.CalculatedConfig | undefined>` dönüyor; 10.11–10.15
  `Promise<any>` dönüyordu (paketler `npm pack` ile karşılaştırıldı). Satırda `?.` eklenince tsc 0 oldu ve
  `npx vitest run` 191 dosyada 864 testin hepsi geçti. Beklenti zayıflamıyor: yapılandırma `undefined` gelirse önem
  0 hesaplanır ve test 2'yi beklediği için kırmızı olur.
- **İki hafta kuralı:** docs/08 › Güvenlik taraması ("düzeltilmiş sürüm iki haftalık değil, §7.14") ve ADR-079
  ("sürümler en az iki haftalık"). Emsal GB adım 3 (`338e39e8`). npm'in kendi `--before` ayarıyla uygulanıyor.
- **Trivy (gecelik):** `security-nightly.yml` `locks` işi `frontend/package-lock.json`'ı `--include-dev-deps`
  olmadan tarıyor. Trivy'nin npm belgesine göre geliştirme bağımlılıkları varsayılan olarak raporlanmıyor, yani
  bugün geliştirme ağacına bakan otomatik bir tarama yok. Trivy yerelde kurulu olmadığı için bu koşturularak
  doğrulanmadı; K1'in gerekçesi bu bilgiye dayanıyor.

**Hazır çözüm notu (§6):**

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| 22 geliştirme açığını kapatmak | düz `npm audit fix`; `npm audit fix --before=<bugün−14>`; paket paket `npm update`; `overrides`; `package.json` aralık değişikliği | `npm audit fix --package-lock-only --before=…`. npm'in kendi aracı, yalnızca kilidi değiştiriyor ve iki hafta kuralına uyuyor. Düz fix iki haftadan yeni sürümler getiriyor. `overrides` ve aralık değişikliği gerekmedi; ikisi de kalıcı kural ve yama riski taşıyor (§1.1), reddedildi. |
| ESLint 10.16 tip sıkılaşması | eslint'i 10.15'te tutmak (`package.json` sabitlemesi); `as` dönüşümü; `?.` | `?.`: paketin yeni tipine dilin kendi aracıyla uyum. Sabitleme kalıcı kural getirir. `as` ürün kodunda yasak, testte gereksiz. |
| Geliştirme ağacını izlemek (K1) | PR kapısını genişletmek; gecelik işe `npm audit`; Trivy `--include-dev-deps`; izleme yok | Öneri gecelik `npm audit --audit-level=high`. Araç zaten yığında (§8, ADR-079), yeni araç gerekmiyor. Trivy'nin yolu ikinci bir tarayıcıyla aynı işi tekrarlıyor ve npm'in açık veritabanı farkını getiriyor. |

**Modül / sözleşme:** yok (§2 modülü yok; şema, üretilen tip, dış API değişmez).

**Etki haritası (§10, ADR-102 madde 4):** taşınan, silinen ya da adı değişen ad yok; tüketiciler araç zinciri:
- `frontend/src/code-standard.test.ts:12, 355` — `ESLint` API'sinin tek kod tüketicisi (`git grep
  calculateConfigForFile -- frontend` tek satır) → adım 1, tek satır.
- `frontend/eslint.config.js` — `typescript-eslint`, `eslint/config` → `npm run lint` (adım 1).
- `frontend/components.json` — shadcn aracı, elle `npx shadcn add`; derlemede yok → `npx shadcn info` ve
  `add --dry-run` (adım 1).
- `@tanstack/router-plugin` → `@babel/*` → `frontend/src/routeTree.gen.ts` → `vite build` sonrası `git diff` boş (adım 1).
- `frontend/Dockerfile` — derleme aşamasında `npm ci`; son imaj statik dosya, üretim ağacı değişmiyor (postcss
  yalnızca yer değiştiriyor) → devops işi yok.
- `.github/workflows/ci.yml` ön yüz işleri aynı kilitle `npm ci` → değişmiyor. `tools/pyright` ayrı kilitte, etkilenmiyor.
- Yalnız K1 öneriyle kabul edilirse: `.github/workflows/security-nightly.yml` ve docs/08 › Güvenlik taraması → adım 2.
  Alternatif A seçilirse plan sürüm 2 olur: `ci.yml`, docs/08:734 ve 754, `.claude/skills/frontend-gates/SKILL.md:26`
  (taslak) ve ADR-079 eki.

**Adımlar:**
1. **frontend-engineer** — `frontend/package-lock.json`, `frontend/src/code-standard.test.ts`.
   - Güncel HEAD'de `npm audit fix --package-lock-only --before=<koşu günü − 14 gün>` koşulur.
   - Şu durumlarda durulur (tetik): `package.json` değişirse, `overrides` gerekirse, doğrudan bağımlılık ana sürüm
     atlarsa ya da sonuçta açık kalırsa.
   - Tablodan farklı bir yama sürümü çıkarsa sapma olarak rapora yazılır.
   - Test dosyasındaki tek satır ESLint tipine uyarlanır.
   - eslint 10.12–10.16, typescript-eslint 8.72–8.74 ve shadcn 4.22–4.23.1 yayın notları okunur; kırıcı değişiklik
     notu commit iletisine yazılır (§7 madde 14).
   - Test seviyesi: ön yüz kapılarının tamamı. `npm ci`; `npm run gen:types` ardından `git diff --exit-code`;
     `npx tsc -b --noEmit`; `npm run lint`; `npx prettier --check src e2e`; `npx vitest run`; `npx vite build` ardından
     `git diff --exit-code -- src/routeTree.gen.ts`; `npm audit` (0) ve `npm audit --omit=dev --audit-level=high`
     (0); `npx shadcn info`. E2E yok.
2. **devops** (yalnız K1 öneriyle kabul edilirse) — `.github/workflows/security-nightly.yml`: `frontend`'de tam
   `npm audit --audit-level=high` adımı, bulguda iş kırmızı. Aynı commit'te docs/08 › Güvenlik taraması satırı
   güncellenir. Test seviyesi: `backend/tests/test_pip_audit_ignore.py` (iş akışını YAML olarak okur; hedefli koşu)
   ve push sonrası iş akışını `workflow_dispatch` ile elle koşmak.

**Doğrulama:** kapı komutları çıkış kodlarıyla rapora girer ve CI `security` ile `frontend` işleri yeşil olur. Adım
2 varsa elle koşulan gecelik iş yeşil olur. Kod ve CSS değişmediği için görsel kontrol gerekmez.

**Tetik ve risk:**
- Tetik: kapı kırmızıysa ve düzeltmesi tek test satırının ötesinde kod, `package.json` ya da `overrides`
  istiyorsa iş durur, TL'ye seçenek götürülür.
- Risk, lint kuralları: lint şu an çıktısız 0, yeni uyarı yok; minor sürümlerde varsayılan kural seti değişmiyor.
- Risk, shadcn 4.23: MCP sunucusu kütüphanesi değişiyor (`sdk` → `server`). `shadcn mcp`'yi kullanmıyoruz;
  `info` ve `add --dry-run` çalıştı.
- Risk, minimatch 11: yalnızca eslint ve ts-morph içinde kullanılıyor; lint ve tsc yeşil.

**İzleme:**

| İstek | Madde |
|---|---|
| "na2 planını başlat" / NA K1 "Ayrı plan NA2" | Bu plan, adım 1 |
| Açık başına zincir ve düzeltme yolu | Bugün › zincir tablosu, iki deneme, kilit tablosu |
| `package.json`, ana sürüm, `overrides` | Bugün (hiçbiri gerekmiyor), hazır çözüm notu |
| Kabul: tam `npm audit` 0 | Sayfa 1 kabul ölçütü, adım 1 |
| CI kapısını genişletme sorusu | K1, adım 2 |
| Risk: lint, shadcn, tsc | Ön doğrulama, Tetik ve risk |
