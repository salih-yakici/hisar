/**
 * Kaldırma denemesi (planlayıcı aracı `scripts/enum-trial.ts`, kural değil; ADR-094 ek 8, EN2 › Sıra kuralları).
 *
 * Değeri üretilen tiplerden bellekte çıkarır ve kırılan yerleri (kaldırma adımı 1'in iş listesi) döner. Deneme
 * altyapısı (`diagnose`, üretilen dosya okuyucuları) `enum-trial.ts`'te. Araçtan Node ile doğrudan yüklendiği için
 * yalnızca `typescript`, `node:*` ve göreli `.ts` yolu içe aktarılır (`@/` takma adı yok).
 */
import ts from "typescript"

import {
  type Edit,
  type Rewrite,
  type Violation,
  diagnose,
  generatedTexts,
  keyOf,
  literal,
  literals,
  parse,
  sameSet,
  schemaMembers,
  strip,
  valuesArrays,
  visit,
} from "./enum-trial.ts"

/** Tipin dize değer kümesi (dizi, parantez ve iç içe bileşim açılır; `null` gibi değişmez olmayan üyeler sayılmaz). */
function literalSet(t: ts.TypeNode): string[] {
  if (ts.isArrayTypeNode(t)) return literalSet(t.elementType)
  if (ts.isParenthesizedTypeNode(t)) return literalSet(t.type)
  if (ts.isUnionTypeNode(t)) return t.types.flatMap(literalSet)
  const one = literal(t)
  return one === undefined ? [] : [one]
}

/** `Şema` ya da `Şema.alan` için üretilen değer kümesi. */
function targetSet(gens: readonly ts.SourceFile[], spec: string): string[] {
  const [schema, field] = spec.split(".")
  for (const gen of gens) {
    let type = schemaMembers(gen).find((m) => m.name && keyOf(m.name) === schema)?.type
    if (type && field) {
      const owner = type
      type = ts.isTypeLiteralNode(owner)
        ? owner.members.find((m): m is ts.PropertySignature => ts.isPropertySignature(m) && keyOf(m.name) === field)
            ?.type
        : undefined
    }
    const set = type ? literalSet(type) : []
    if (set.length > 0) return set
  }
  throw new Error(`kaldırma denemesi: ${spec} üretilen tiplerde dize değer kümesi değil`)
}

/** Aynı sunucu kümesinin her kopyasından (birleşim ve dizi, küme eşitliğiyle) değeri çıkarır. */
function removal(set: readonly string[], value: string): Rewrite {
  return (gen) => {
    const edits: Edit[] = []
    visit(gen, (n) => {
      if (!ts.isUnionTypeNode(n) || !sameSet(literals(n), set)) return
      const kept = n.types.filter((t) => literal(t) !== value).map((t) => t.getText(gen))
      edits.push({ start: n.getStart(gen), end: n.end, text: kept.join(" | ") })
    })
    for (const a of valuesArrays(gen)) {
      if (!sameSet(a.values, set)) continue
      const kept = a.values.filter((v) => v !== value).map((v) => JSON.stringify(v))
      edits.push({ start: a.list.getStart(gen), end: a.list.end, text: `[${kept.join(", ")}]` })
    }
    return edits
  }
}

/**
 * `spec` (`Şema` ya da `Şema.alan`) kümesinden `value` bellekte çıkarılır; aynı kümenin üretilen her kopyası
 * (birleşim ve `<ad>Values`, küme eşitliğiyle) birlikte değişir. `breaks` kaldırma adımı 1'in iş listesi; `inRows`
 * bir `enumMap` satırında çıkan tanı (beklenmez, ayrıca bildirilir).
 */
export function enumRemovalBreaks(
  root: string,
  spec: string,
  value: string
): { breaks: Violation[]; inRows: Violation[] } {
  const gens = [...generatedTexts(root)].map(([path, text]) => parse(path, text))
  const set = targetSet(gens, spec)
  if (!set.includes(value)) throw new Error(`kaldırma denemesi: ${spec} kümesinde "${value}" yok (${set.join(", ")})`)
  if (set.length === 1) throw new Error(`kaldırma denemesi: ${spec} tek değerli; şemanın kaldırılması ayrı iştir`)
  const { findings } = diagnose(root, removal(set, value))
  return {
    breaks: findings.filter((f) => f.rows === undefined).map(strip),
    inRows: findings.filter((f) => f.rows !== undefined).map(strip),
  }
}
