/**
 * Frontend katman kuralı (ANAYASA §4.1) — backend'deki tests/test_architecture.py'nin karşılığı.
 *
 * 1. Özellikler birbirini import etmez; ortak olan components/shared veya lib'e taşınır.
 * 2. Bileşen veri çekmez, hook çağırır: features/<x>/components ve components/ altında
 *    api-client / react-query import'u yok.
 * 3. components/ui (shadcn üretimi) ve lib özelliklere bağımlı olmaz.
 */
import { readFileSync, readdirSync, statSync } from "node:fs"
import { join, relative, sep } from "node:path"
import { describe, expect, it } from "vitest"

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
        const queryUse = /import\s*\{[^}]*\b(use[A-Z]\w*|queryOptions|infiniteQueryOptions|mutationOptions)\b[^}]*\}\s*from\s*["']@tanstack\/react-query["']/
        return [
          ...imports(p).filter((i) => i === "@/lib/api-client").map((i) => `${rel(p)} → ${i}`),
          ...(queryUse.test(src) ? [`${rel(p)} → @tanstack/react-query (sorgu / hook)`] : []),
        ]
      })
    expect(bad).toEqual([])
  })

  it("components/ui ve lib özelliklere bağımlı olmaz", () => {
    const bad = [...files(join(SRC, "components", "ui")), ...files(join(SRC, "lib"))].flatMap((p) =>
      imports(p)
        .filter((i) => i.startsWith("@/features") || i.startsWith("@/routes"))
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
const SIZE_BASELINE: Record<string, number> = {
  "features/assistants/components/assistant-wizard.tsx": 1538,
  "features/mcp/components/mcp-panel.tsx": 1059,
  "features/skills/components/skill-editor.tsx": 866,
  "features/mcp/components/tool-rules.tsx": 789,
  "features/mcp/components/api-connection.tsx": 734,
  "components/shared/chat/chat-conversation.tsx": 726,
  "features/assistants/components/lifecycle.tsx": 647,
  "routes/_app/analitik.tsx": 592,
  "features/assistants/components/playground.tsx": 587,
  "features/tenant/components/sso-wizard.tsx": 566,
  "features/guardrails/components/guardrails-panel.tsx": 530,
  "features/landing/components/landing-page.tsx": 419,
}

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
