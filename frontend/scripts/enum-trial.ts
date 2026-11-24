/**
 * Kaldırma denemesi aracı (planlayıcı için, kural değil; ADR-094 ek 8, EN2 › Sıra kuralları).
 *
 *   npm run enum-trial -- --remove <Şema>=<değer>        ör. --remove Role=member, --remove Şema.alan=değer
 *
 * Değer üretilen tiplerden bellekte çıkarılır; aynı sunucu kümesinin her kopyası (api ve ops dosyası, birleşim ve
 * `<ad>Values`) birlikte değişir. Yazdırılan liste kaldırma adımı 1'in iş listesidir (değişmez başvurular). Bir
 * `enumMap` satırında çıkan tanı beklenmez, ayrıca bildirilir. Depo dosyası değişmez.
 */
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

import { enumRemovalBreaks } from "../src/test/rules/enum-removal.ts"
import type { Violation } from "../src/test/rules/enum-trial.ts"

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..")
const USAGE = "kullanım: npm run enum-trial -- --remove <Şema>=<değer>"
/** Hatalı kullanım çıkış kodu (deneme sonucu çıkış kodunu değiştirmez). */
const EXIT_USAGE = 2

const line = (v: Violation) => `  ${v.file}:${v.line}  ${v.item}  ${v.message}`

function main(args: readonly string[]): number {
  const at = args.indexOf("--remove")
  const target = at >= 0 ? args[at + 1] : undefined
  const eq = target?.indexOf("=") ?? -1
  if (!target || eq <= 0 || eq === target.length - 1) {
    console.error(USAGE)
    return EXIT_USAGE
  }
  const spec = target.slice(0, eq)
  const value = target.slice(eq + 1)
  const { breaks, inRows } = enumRemovalBreaks(ROOT, spec, value)
  console.log(`${spec} kümesinden "${value}" kaldırılırsa kırılan yer: ${breaks.length}`)
  breaks.forEach((v) => console.log(line(v)))
  if (inRows.length > 0) {
    console.log(`enumMap satırında tanı (beklenmez): ${inRows.length}`)
    inRows.forEach((v) => console.log(line(v)))
  }
  return 0
}

process.exitCode = main(process.argv.slice(2))
