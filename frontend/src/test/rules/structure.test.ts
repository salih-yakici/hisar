/**
 * S17 kopya blok kuralının içe aktarma ayrımı (ADR-094 ek 9): `ts.ImportDeclaration` aralığı sayılmaz, gerçek kopya
 * sayılmaya devam eder. Taban ve öteki kırmızı örnekler `src/code-standard.test.ts`'te.
 */
import { describe, expect, it } from "vitest"

import { inSample } from "./sample"
import { DUPLICATE_MIN_PLACES, DUPLICATE_WINDOW, duplicateBlocks } from "./structure"

const NAMES = Array.from({ length: DUPLICATE_WINDOW + 2 }, (_, i) => `DialogPart${i}`)
const longImport = `import {\n${NAMES.map((n) => `  ${n},`).join("\n")}\n} from "@/components/ui/dialog"\n`
const body = Array.from({ length: DUPLICATE_WINDOW }, (_, i) => `  const value${i} = compute(${i}, input)`)
const copied = `export function copied(input: number) {\n${body.join("\n")}\n}\n`
const own = (name: string) => `export function ${name}() {\n  return ${NAMES.join(" + ")}\n}\n`

const places = (text: (i: number) => string) =>
  Object.fromEntries(
    Array.from({ length: DUPLICATE_MIN_PLACES }, (_, i) => [`features/f${i}/components/c${i}.tsx`, text(i)])
  )

describe("S17 kopya blok: içe aktarma bildirimleri sayılmaz (ADR-094 ek 9)", () => {
  it("pencereden uzun, çok satırlı aynı içe aktarma her yerde olsa da ihlal değildir", () => {
    expect(NAMES.length).toBeGreaterThan(DUPLICATE_WINDOW)
    expect(
      inSample(
        places((i) => longImport + own(`Own${i}`)),
        duplicateBlocks
      )
    ).toEqual([])
  })

  it("aynı dosyalarda gerçek kopya blok hâlâ her yerde yakalanır", () => {
    const hits = inSample(
      places((i) => longImport + copied + own(`Own${i}`)),
      duplicateBlocks
    )
    expect(hits).toHaveLength(DUPLICATE_MIN_PLACES)
    expect(new Set(hits.map((h) => h.item))).toEqual(new Set(["copied kopya blok"]))
  })
})
