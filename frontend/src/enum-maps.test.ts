// @vitest-environment node
/**
 * S18 — üretilen değer kümesi tüketimi (ANAYASA §4.2 › Kod standardı, ADR-094 ek 8; EN2 adım 6).
 *
 * - S18a: iki üretilen tip dosyasındaki her değer kümesine bellekte `"zz__"` eklenir; çıkan tanı yalnızca bir
 *   `enumMap(…)(rows)` satır argümanında olabilir. Taban yok (EN2 3g'de boşalıp silindi): her bulgu ihlaldir.
 * - S18b: `enumMap` çağrısında değer kümesinde olmayan satır her biri bir `it.todo("bekleyen: …")`; çıkış 0. Teslim
 *   kapısında bekleyen 0 ya da planda değer adıyla yazılı (K4).
 *
 * - Kaldırma denemesi (`enumRemovalBreaks`, planlayıcı aracı): örnek ağaçta kırılma ve hata yolları.
 *
 * Deneme iki tam tür denetleyici programı kurar (`tsc -b` kadar sürer); bu yüzden `code-standard.test.ts`'ten ayrı
 * dosyada ve açık zaman aşımıyla koşar (K7). DOM gerekmez, ortam `node`.
 */
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { enumRemovalBreaks } from "@/test/rules/enum-removal"
import { enumAdditionTrial, enumAdditionViolations, pendingEnumRows } from "@/test/rules/enum-trial"
import { inSample } from "@/test/rules/sample"

/** Ön yüz proje kökü (`tsconfig.app.json`, `tsconfig.test.json` burada). */
const ROOT = join(import.meta.dirname, "..")

/**
 * Denemenin zaman aşımı. Ölçüm (EN2 adım 6, 10 çekirdek): tek başına ≈ 14 sn, tam `vitest run` içinde ≈ 33 sn.
 * CI (4 vCPU) tahmini 45–75 sn; ilk CI koşusunda ölçülür, pay bırakılarak burada ayarlanır.
 */
const TRIAL_TIMEOUT_MS = 120_000

/** Örnek ağaçların en küçük iskeleti: iki program yapılandırması, gerçek `enumMap`, boş ops üretilen dosyası. */
const COMPILER_OPTIONS = {
  target: "es2023",
  lib: ["ES2023"],
  module: "esnext",
  moduleResolution: "bundler",
  strict: true,
  noEmit: true,
  skipLibCheck: true,
  types: [],
}

const BASE: Record<string, string> = {
  "tsconfig.app.json": JSON.stringify({
    compilerOptions: COMPILER_OPTIONS,
    include: ["src"],
    exclude: ["src/**/*.test.ts"],
  }),
  // Test programının `include`'u en az bir dosya bulmalı (yoksa TS18003)
  "tsconfig.test.json": JSON.stringify({ extends: "./tsconfig.app.json", include: ["src/**/*.test.ts"], exclude: [] }),
  "src/smoke.test.ts": "export {}\n",
  "src/lib/enum-map.ts": readFileSync(join(ROOT, "src/lib/enum-map.ts"), "utf8"),
  "src/lib/ops-api-types.gen.ts": "export {}\n",
}

/** `openapi-typescript --enum-values` çıktısının biçimi: `components.schemas` ve `<ad>Values` dizileri. */
const generated = (schemas: string[], arrays: string[]) =>
  [
    "export interface components {",
    "  schemas: {",
    ...schemas.map((x) => `    ${x}`),
    "  };",
    "}",
    "type FlattenedDeepRequired<T> = {",
    "  [K in keyof T]-?: FlattenedDeepRequired<T[K] extends unknown[] | undefined | null ? Extract<T[K], unknown[]>[number] : T[K]>;",
    "};",
    "type ReadonlyArray<T> = [Exclude<T, undefined>] extends [unknown[]] ? Readonly<Exclude<T, undefined>> : Readonly<Exclude<T, undefined>[]>;",
    ...arrays,
    "",
  ].join("\n")

const RED: Record<string, string> = {
  ...BASE,
  "src/lib/api-types.gen.ts": generated(
    ['Mode: "a" | "b";'],
    ['export const modeValues: ReadonlyArray<FlattenedDeepRequired<components>["schemas"]["Mode"]> = ["a", "b"];']
  ),
  // Form değer kümesi elle kopya: yeni değer atamayı kırar → 1 ihlal
  "src/features/x/form.ts": [
    'import type { components } from "../../lib/api-types.gen"',
    'const FORM = ["a", "b"] as const',
    'export const toForm = (m: components["schemas"]["Mode"]): (typeof FORM)[number] => m',
    "",
  ].join("\n"),
  // `enumMap`: yeni değerin eksik satırı yalnızca `rows` içinde → 0 ihlal; fazla `c` satırı → 1 bekleyen
  "src/features/x/labels.ts": [
    'import { modeValues } from "../../lib/api-types.gen"',
    'import { enumMap } from "../../lib/enum-map"',
    'export const LABEL = enumMap(modeValues)<string>({ a: "A", b: "B", c: "C" })',
    "",
  ].join("\n"),
}

/** Kaldırma örneği: çok değerli şema, tek değerli şema, satır içi `(…) | null` alan; değişmez ve `enumMap` başvurusu. */
const REMOVAL: Record<string, string> = {
  ...BASE,
  "src/lib/api-types.gen.ts": generated(
    ['Mode: "a" | "b" | "c";', 'Single: "x";', 'CheckOut: { result?: ("u" | "m" | "g") | null; };'],
    [
      'export const modeValues: ReadonlyArray<FlattenedDeepRequired<components>["schemas"]["Mode"]> = ["a", "b", "c"];',
      'export const singleValues: ReadonlyArray<FlattenedDeepRequired<components>["schemas"]["Single"]> = ["x"];',
      'export const checkOutResultAnyOf0Values: ReadonlyArray<FlattenedDeepRequired<components>["schemas"]["CheckOut"]["result"]> = ["u", "m", "g"];',
    ]
  ),
  "src/features/x/uses.ts": [
    'import type { components } from "../../lib/api-types.gen"',
    'export const MODE: components["schemas"]["Mode"] = "c"',
    'export const RESULT: components["schemas"]["CheckOut"]["result"] = "g"',
    "",
  ].join("\n"),
  "src/features/x/labels.ts": [
    'import { checkOutResultAnyOf0Values, modeValues } from "../../lib/api-types.gen"',
    'import { enumMap } from "../../lib/enum-map"',
    'export const MODES = enumMap(modeValues)<string>({ a: "A", b: "B", c: "C" })',
    'export const RESULTS = enumMap(checkOutResultAnyOf0Values)<string>({ u: "U", m: "M", g: "G" })',
    "",
  ].join("\n"),
}

const brief = (vs: readonly { file: string; item: string }[]) => vs.map(({ file, item }) => ({ file, item }))

describe("S18 üretilen değer kümesi tüketimi (ADR-094 ek 8)", () => {
  it(
    "S18a ekleme denemesi: enumMap satırı dışında kırılan yer yok; üretilen diziyle kurulan her enumMap rows'ta tanı verir",
    () => {
      const trial = enumAdditionTrial(ROOT)
      expect(trial.violations.map(({ file, item, message }) => `${file} › ${item}: ${message}`)).toEqual([])
      // Deneme gerçekten değer ekledi: çağrı var ve her biri (tam sayı) rows içinde en az bir tanı üretti
      expect(trial.enumMapCalls).toBeGreaterThan(0)
      expect(trial.silent).toEqual([])
      expect(trial.rowDiagnostics).toBeGreaterThanOrEqual(trial.enumMapCalls)
    },
    TRIAL_TIMEOUT_MS
  )

  it(
    "S18a ve S18b ihlalli örnek kırmızı: elle kopya form 1 ihlal, enumMap 0 ihlal ve 1 bekleyen",
    () => {
      const { trial, pending } = inSample(RED, (root) => ({
        trial: enumAdditionTrial(root),
        pending: pendingEnumRows(root),
      }))
      expect(brief(trial.violations)).toEqual([{ file: "features/x/form.ts", item: "toForm TS2322" }])
      expect([trial.enumMapCalls, trial.silent]).toEqual([1, []])
      expect(pending).toEqual([{ file: "features/x/labels.ts", item: "LABEL.c" }])
    },
    TRIAL_TIMEOUT_MS
  )

  it("üretilen dosya eksikse deneme ve S18b hata fırlatır (sessizce daralmaz)", () => {
    const missing = Object.fromEntries(Object.entries(RED).filter(([path]) => !path.endsWith("ops-api-types.gen.ts")))
    inSample(missing, (root) => {
      expect(() => enumAdditionViolations(root)).toThrow(/ops-api-types\.gen\.ts/)
      expect(() => pendingEnumRows(root)).toThrow(/ops-api-types\.gen\.ts/)
    })
  })

  it("S18b aynı adlı dizi iki üretilen dosyada farklı değerlerle gelirse hata fırlatır", () => {
    const clash = {
      ...RED,
      "src/lib/ops-api-types.gen.ts": generated(
        ['Mode: "a" | "z";'],
        ['export const modeValues: ReadonlyArray<FlattenedDeepRequired<components>["schemas"]["Mode"]> = ["a", "z"];']
      ),
    }
    inSample(clash, (root) => expect(() => pendingEnumRows(root)).toThrow(/modeValues/))
  })

  it(
    "kaldırma denemesi: değişmez başvuru kırılır, enumMap satırı kırılmaz; null'lı satır içi alan; hata yolları",
    () => {
      inSample(REMOVAL, (root) => {
        const mode = enumRemovalBreaks(root, "Mode", "c")
        expect(brief(mode.breaks)).toEqual([{ file: "features/x/uses.ts", item: "MODE TS2322" }])
        expect(mode.inRows).toEqual([])
        const result = enumRemovalBreaks(root, "CheckOut.result", "g")
        expect(brief(result.breaks)).toEqual([{ file: "features/x/uses.ts", item: "RESULT TS2322" }])
        expect(result.inRows).toEqual([])
        expect(() => enumRemovalBreaks(root, "Single", "x")).toThrow("Single tek değerli")
        expect(() => enumRemovalBreaks(root, "Mode", "zz")).toThrow('Mode kümesinde "zz" yok (a, b, c)')
      })
    },
    TRIAL_TIMEOUT_MS
  )

  // S18b: bekleyen yoksa todo da yok (boş `describe` vitest'te hatadır, bu yüzden üst blokta)
  for (const { file, item } of pendingEnumRows(ROOT)) it.todo(`bekleyen: ${file} ${item}`)
})
