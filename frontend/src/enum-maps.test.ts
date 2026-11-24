// @vitest-environment node
/**
 * S18 — üretilen değer kümesi tüketimi (ANAYASA §4.2 › Kod standardı, ADR-094 ek 8; EN2 adım 6).
 *
 * - S18a: iki üretilen tip dosyasındaki her değer kümesine bellekte `"zz__"` eklenir; çıkan tanı yalnızca bir
 *   `enumMap(…)(rows)` satır argümanında olabilir. Bulunan küme `src/baselines/s18-enum-trial.json` ile tam eşit
 *   (§15); taban yalnızca küçülür, EN2 3a–3f'te boşalır.
 * - S18b: `enumMap` çağrısında değer kümesinde olmayan satır her biri bir `it.todo("bekleyen: …")`; çıkış 0. Teslim
 *   kapısında bekleyen 0 ya da planda değer adıyla yazılı (K4).
 *
 * Deneme iki tam tür denetleyici programı kurar (`tsc -b` kadar sürer); bu yüzden `code-standard.test.ts`'ten ayrı
 * dosyada ve açık zaman aşımıyla koşar (K7). DOM gerekmez, ortam `node`.
 */
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { baselineDiff } from "@/baselines/check"
import { enumAdditionViolations, pendingEnumRows } from "@/test/rules/enum-trial"
import { inSample } from "@/test/rules/sample"

/** Ön yüz proje kökü (`tsconfig.app.json`, `tsconfig.test.json` burada). */
const ROOT = join(import.meta.dirname, "..")

/**
 * Denemenin zaman aşımı. Ölçüm (EN2 adım 6, 10 çekirdek): tek başına ≈ 14 sn, tam `vitest run` içinde ≈ 33 sn.
 * CI (4 vCPU) tahmini 45–75 sn; ilk CI koşusunda ölçülür, pay bırakılarak burada ayarlanır.
 */
const TRIAL_TIMEOUT_MS = 120_000

/** Kırmızı örneğin en küçük ağacı: sahte üretilen dosya, `enumMap`, iki program yapılandırması. */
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

const RED: Record<string, string> = {
  "tsconfig.app.json": JSON.stringify({
    compilerOptions: COMPILER_OPTIONS,
    include: ["src"],
    exclude: ["src/**/*.test.ts"],
  }),
  // Test programının `include`'u en az bir dosya bulmalı (yoksa TS18003)
  "tsconfig.test.json": JSON.stringify({ extends: "./tsconfig.app.json", include: ["src/**/*.test.ts"], exclude: [] }),
  "src/smoke.test.ts": "export {}\n",
  "src/lib/api-types.gen.ts": [
    "export interface components {",
    "  schemas: {",
    '    Mode: "a" | "b";',
    "  };",
    "}",
    "type FlattenedDeepRequired<T> = {",
    "  [K in keyof T]-?: FlattenedDeepRequired<T[K] extends unknown[] | undefined | null ? Extract<T[K], unknown[]>[number] : T[K]>;",
    "};",
    'export const modeValues: ReadonlyArray<FlattenedDeepRequired<components>["schemas"]["Mode"]> = ["a", "b"];',
    "",
  ].join("\n"),
  "src/lib/enum-map.ts":
    "export const enumMap = <E extends string>(_values: ReadonlyArray<E>) => <R extends Record<E, unknown>>(rows: R) => rows\n",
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
    'export const LABEL = enumMap(modeValues)({ a: "A", b: "B", c: "C" })',
    "",
  ].join("\n"),
}

describe("S18 üretilen değer kümesi tüketimi (ADR-094 ek 8)", () => {
  it(
    "S18a ekleme denemesi: bulunan küme tabanla tam eşit",
    () => {
      expect(baselineDiff("s18-enum-trial", enumAdditionViolations(ROOT))).toEqual([])
    },
    TRIAL_TIMEOUT_MS
  )

  it(
    "S18a ve S18b ihlalli örnek kırmızı: elle kopya form 1 ihlal, enumMap 0 ihlal ve 1 bekleyen",
    () => {
      const { violations, pending } = inSample(RED, (root) => ({
        violations: enumAdditionViolations(root),
        pending: pendingEnumRows(root),
      }))
      expect(violations.map(({ file, item }) => ({ file, item }))).toEqual([
        { file: "features/x/form.ts", item: "toForm TS2322" },
      ])
      expect(pending).toEqual([{ file: "features/x/labels.ts", item: "LABEL.c" }])
    },
    TRIAL_TIMEOUT_MS
  )

  // S18b: bekleyen yoksa todo da yok (boş `describe` vitest'te hatadır, bu yüzden üst blokta)
  for (const { file, item } of pendingEnumRows(ROOT)) it.todo(`bekleyen: ${file} ${item}`)
})
