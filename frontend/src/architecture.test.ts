/**
 * Frontend katman kuralı (ANAYASA §4.1) — backend'deki tests/test_architecture.py'nin karşılığı.
 *
 * 1. Özellikler birbirini import etmez; ortak olan components/shared veya lib'e taşınır.
 * 2. Bileşen veri çekmez, hook çağırır: features/<x>/components ve components/ altında
 *    api-client / react-query import'u yok.
 * 3. components/ui (shadcn üretimi), components/shared ve lib özelliklere bağımlı olmaz.
 * 4. DZ2 C1 kuralları (ADR-094): ince rota, ham fetch, tek tuş kısayolu, satır içi queryKey, ham izin denetimi,
 *    elle API tipi, gerekçesiz exhaustive-deps bastırması, `cn` tek yol, rol adıyla karşılaştırma (§7.18).
 *    Bugünkü ihlaller `src/baselines/<kural>.json`'da; bulunan küme tabanla tam eşit (§15). Her kural geçici
 *    dizinde ihlalli örnekle kırmızıyı da ölçer.
 */
import { readFileSync, readdirSync, statSync } from "node:fs"
import { join, relative, sep } from "node:path"
import { describe, expect, it } from "vitest"

import { type Hit, baselineDiff } from "@/baselines/check"
import * as rules from "@/test/rules/layers"
import { inSample } from "@/test/rules/sample"

const SRC = join(import.meta.dirname)

function files(dir: string): string[] {
  try {
    return readdirSync(dir).flatMap((name) => {
      const p = join(dir, name)
      return statSync(p).isDirectory() ? files(p) : /\.(ts|tsx)$/.test(name) ? [p] : []
    })
  } catch {
    return []
  }
}

function imports(path: string): string[] {
  const src = readFileSync(path, "utf8")
  return [...src.matchAll(/^\s*(?:import|export)[^"']*?from\s+["']([^"']+)["']/gm)].map((m) => m[1])
}

const rel = (p: string) => relative(SRC, p).split(sep).join("/")
const features = (() => {
  try {
    return readdirSync(join(SRC, "features")).filter((d) => statSync(join(SRC, "features", d)).isDirectory())
  } catch {
    return []
  }
})()

describe("frontend mimari kuralı", () => {
  it("özellikler birbirini import etmez", () => {
    const bad = features.flatMap((f) =>
      files(join(SRC, "features", f)).flatMap((p) =>
        imports(p)
          .filter((i) =>
            features.some((o) => o !== f && (i.startsWith(`@/features/${o}`) || i.includes(`features/${o}/`)))
          )
          .map((i) => `${rel(p)} → ${i}`)
      )
    )
    expect(bad).toEqual([])
  })

  it("bileşenler veri çekmez (api-client / react-query yalnızca hook ve api katmanında)", () => {
    const componentFiles = [
      ...files(join(SRC, "components")),
      ...features.flatMap((f) => files(join(SRC, "features", f, "components"))),
    ].filter((p) => !/\.test\.tsx?$/.test(p)) // testler sağlayıcı kurar; kural uygulama kodu için
    const bad = componentFiles.flatMap((p) =>
      imports(p)
        .filter((i) => i === "@/lib/api-client" || i.startsWith("@tanstack/react-query"))
        .map((i) => `${rel(p)} → ${i}`)
    )
    expect(bad).toEqual([])
  })

  it("veri katmanı: react-query ve api-client yalnızca api.ts, hooks.ts ya da hooks/ altında (F1)", () => {
    const dataFile = (p: string) => /(^|\/)(api|hooks)\.ts$|\/hooks\/[^/]+\.ts$/.test(rel(p))
    const bad = files(SRC)
      .filter((p) => !/\.test\.tsx?$/.test(p) && !rel(p).startsWith("lib/api-client") && !dataFile(p))
      .flatMap((p) => {
        const src = readFileSync(p, "utf8")
        // Uygulama kurulumu (QueryClient tipi / sağlayıcısı) serbest; sorgu ve hook tanımı yalnızca veri katmanında
        const queryUse =
          /import\s*\{[^}]*\b(use[A-Z]\w*|queryOptions|infiniteQueryOptions|mutationOptions)\b[^}]*\}\s*from\s*["']@tanstack\/react-query["']/
        return [
          ...imports(p)
            .filter((i) => i === "@/lib/api-client")
            .map((i) => `${rel(p)} → ${i}`),
          ...(queryUse.test(src) ? [`${rel(p)} → @tanstack/react-query (sorgu / hook)`] : []),
        ]
      })
    expect(bad).toEqual([])
  })

  it("components/ui, components/shared ve lib özelliklere bağımlı olmaz", () => {
    expect(rules.sharedLayerImports(SRC)).toEqual([])
  })

  it("motion yalnızca karşılama sayfasında (ADR-090)", () => {
    const bad = files(SRC)
      .filter((p) => !rel(p).startsWith("features/landing/"))
      .flatMap((p) =>
        imports(p)
          .filter((i) => i === "motion" || i.startsWith("motion/") || i.startsWith("framer-motion"))
          .map((i) => `${rel(p)} → ${i}`)
      )
    expect(bad).toEqual([])
  })

  it("çöplük modül yok (utils dışında helpers/common/misc)", () => {
    const junk = files(SRC).filter((p) => /(^|\/)(helpers|common|misc)\.(ts|tsx)$/.test(rel(p)))
    expect(junk.map(rel)).toEqual([])
  })
})

describe("tasarım DNA'sı (docs/design-dna.md › Yapılmayacaklar, Tipografi)", () => {
  const all = files(SRC).filter((p) => !p.endsWith(".test.ts") && !p.endsWith("routeTree.gen.ts"))

  it("transition-all yok — her zaman özellik adı yazılır", () => {
    expect(all.filter((p) => /\btransition-all\b|transition:\s*all/.test(readFileSync(p, "utf8"))).map(rel)).toEqual([])
  })

  it("800/900 ağırlık yok; 700 yalnızca landing", () => {
    const heaviest = /\bfont-(extrabold|black)\b|font-weight:\s*(800|900)/
    const bold = /\bfont-bold\b|font-weight:\s*700/
    expect(all.filter((p) => heaviest.test(readFileSync(p, "utf8"))).map(rel)).toEqual([])
    expect(all.filter((p) => bold.test(readFileSync(p, "utf8")) && !rel(p).includes("landing")).map(rel)).toEqual([])
  })

  it("büyük harf yalnızca harf aralıklı üst etiketlerde (uppercase + tracking-)", () => {
    const offenders = all.filter((p) =>
      readFileSync(p, "utf8")
        .split("\n")
        .some((line) => /\buppercase\b/.test(line) && !/\btracking-/.test(line))
    )
    expect(offenders.map(rel)).toEqual([])
  })
})

// ANAYASA §4.1: 400 satır sınır. Hariç: üretilmiş tipler (*.gen.ts) ve shadcn üretimi components/ui.
// Taban listesi yalnızca küçülür (cırcır, §15 → F1); yeni dosya sınırı aşamaz, listedeki dosya büyüyemez.
const MAX_LINES = 400
const SIZE_BASELINE: Record<string, number> = {} // §15.17 kapandı (F1)

describe("dosya boyutu", () => {
  const sized = files(SRC)
    .filter((p) => !p.endsWith(".gen.ts") && !rel(p).startsWith("components/ui/"))
    .map((p) => [rel(p), readFileSync(p, "utf8").split("\n").length - 1] as const)

  it("400 satırı aşan yeni dosya yok; taban listesindekiler büyümez", () => {
    const bad = sized
      .filter(([path, n]) => n > MAX_LINES && n > (SIZE_BASELINE[path] ?? MAX_LINES))
      .map(([path, n]) => `${path}: ${n}`)
    expect(bad).toEqual([])
  })

  it("taban listesinde sınırın altına inmiş dosya kalmaz (listeden sil)", () => {
    const now = Object.fromEntries(sized)
    const stale = Object.keys(SIZE_BASELINE).filter((p) => !(p in now) || now[p] <= MAX_LINES)
    expect(stale).toEqual([])
  })
})

/**
 * §7.18 izin listesi (kuralın parçası, taban değil; tavan ADR-094 eki: tek dosya). Hedef kaydın rol değeri veri
 * olarak yalnızca burada karşılaştırılır: sahip kaydını korumak (backend aynası modules/platform/domain/users.py
 * Role.OWNER); karar yine aktörün iznine (`platform.users.owner`) bağlı.
 */
const ROLE_ALLOWLIST = ["features/users/roles.ts"]

type Rule = (root: string) => Hit[]
interface Case {
  rule: Rule
  /** Taban dosyası (`src/baselines/<ad>.json`); yoksa kural tam yasak. */
  baseline?: string
  /** İhlalli örnek ağaç (src köküne göre yol → içerik) ve beklenen ihlal sayısı. */
  red: Record<string, string>
  redCount: number
}

const longRoute = `export const Route = 1\n${"// satır\n".repeat(rules.ROUTE_MAX_LINES)}`
const roleRule: Rule = (root) => rules.roleNameComparisons(root).filter((h) => !ROLE_ALLOWLIST.includes(h.file))

const CASES: Record<string, Case> = {
  "components/shared özelliklere bağımlı olmaz": {
    rule: rules.sharedLayerImports,
    red: { "components/shared/a.tsx": 'import { x } from "@/features/foo/api"\nexport { y } from "@/routes/z"\n' },
    redCount: 2,
  },
  "ince rota (satır ve hook sınırı; dosya anahtarlı)": {
    rule: rules.thickRoutes,
    baseline: "thick-routes",
    red: { "routes/a.tsx": longRoute, "routes/-part/b.tsx": longRoute },
    redCount: 1,
  },
  "ham fetch yalnızca lib/api-client.ts (dize içindeki kod örneği sayılmaz)": {
    rule: rules.rawFetchCalls,
    red: { "features/x/api.ts": 'const snippet = "fetch(url)"\nexport const go = () => fetch(snippet)\n' },
    redCount: 1,
  },
  "tek tuş kısayolu yok (§4.1 madde 6)": {
    rule: rules.singleKeyShortcuts,
    baseline: "single-key-shortcuts",
    red: {
      "routes/a.tsx": 'window.addEventListener("keydown", (e) => { if (e.key === "k") go() })\n',
      "routes/b.tsx": 'window.addEventListener("keydown", (e) => { if (e.ctrlKey && e.key === "k") go() })\n',
    },
    redCount: 1,
  },
  "satır içi queryKey yok (S14)": {
    rule: rules.inlineQueryKeys,
    baseline: "inline-query-keys",
    red: { "features/x/api.ts": 'export const q = () => queryOptions({ queryKey: ["x", 1] as const })\n' },
    redCount: 1,
  },
  "izin denetimi can() / hasPerm ile": {
    rule: rules.rawPermissionChecks,
    baseline: "raw-permission-checks",
    red: { "features/x/a.ts": 'export const ok = (p: string[]) => p.includes("platform.users.manage")\n' },
    redCount: 1,
  },
  "elle yazılmış API tipi yok (§4.1 madde 4)": {
    rule: rules.handwrittenApiTypes,
    baseline: "handwritten-api-types",
    red: {
      "features/x/types.ts": "export interface Foo { a: string }\n",
      "features/x/api.ts": [
        'import type { Foo } from "./types"',
        'type Gen = components["schemas"]["FooOut"]',
        'export const a = () => api.get<Foo[]>("/a")',
        'export const b = () => api.post<{ ok: boolean }>("/b")',
        'export const c = () => api.get<Gen>("/c")',
      ].join("\n"),
    },
    redCount: 2,
  },
  "exhaustive-deps bastırması gerekçeli": {
    rule: rules.unexplainedDepsSuppressions,
    baseline: "exhaustive-deps",
    red: {
      "features/x/a.ts": [
        "// eslint-disable-next-line react-hooks/exhaustive-deps",
        "// eslint-disable-next-line react-hooks/exhaustive-deps -- yalnızca ilk çizimde",
      ].join("\n"),
    },
    redCount: 1,
  },
  'cn yalnızca "cn" adından': {
    rule: rules.cnImports,
    baseline: "cn-imports",
    red: { "features/x/a.tsx": 'import { cn } from "@/lib/utils"\nimport { cn as c } from "cn"\n' },
    redCount: 1,
  },
  "rol adıyla karşılaştırma yalnızca izin listesindeki dosyada (§7.18)": {
    rule: roleRule,
    red: {
      "features/x/a.ts": 'export const f = (u: { role: string }) => u.role === "admin" || "owner" !== u.role\n',
      "features/users/roles.ts": 'export const g = (r: string) => r !== "owner"\n',
    },
    redCount: 2,
  },
}

describe("katman kuralları ve taban listeleri (DZ2 C1, ADR-094)", () => {
  for (const [title, { rule, baseline, red, redCount }] of Object.entries(CASES)) {
    it(`${title}: bulunan küme tabanla tam eşit`, () => {
      const hits = rule(SRC)
      if (baseline) expect(baselineDiff(baseline, hits)).toEqual([])
      else expect(hits).toEqual([])
    })

    it(`${title}: ihlalli örnek kırmızı`, () => {
      expect(inSample(red, rule)).toHaveLength(redCount)
    })
  }

  it("§7.18 izin listesi tavanı (ADR-094 eki: tek dosya) ve girdinin karşılığı var", () => {
    expect(ROLE_ALLOWLIST.length).toBeLessThanOrEqual(1)
    const hit = new Set(rules.roleNameComparisons(SRC).map((h) => h.file))
    expect(ROLE_ALLOWLIST.filter((f) => !hit.has(f))).toEqual([])
  })
})
