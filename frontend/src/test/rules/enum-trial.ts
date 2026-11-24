/**
 * S18 — üretilen değer kümesi tüketimi (ANAYASA §4.2 › Kod standardı, ADR-094 ek 8; EN2 adım 5).
 *
 * - S18a (sonuç denemesi): `tsconfig.app.json` ve `tsconfig.test.json` programları, iki üretilen tip dosyası bellekte
 *   değiştirilerek kurulur. Her çok değerli dize birleşimine, tek değerli adlı şemaya (`components.schemas` altında
 *   `Ad: "x"`) ve bunlara karşılık gelen `<ad>Values` dizilerine `"zz__"` eklenir. Çıkan her tanı ancak bir
 *   `enumMap(…)(rows)` çağrısının `rows` argümanında olabilir; dışarıdaki her tanı ihlaldir. Anahtar dosya + kapsayan
 *   tanımın adı + tanı kodu (§15; satır değil). Depo dosyası değişmez.
 * - S18b (bekleyen raporu): uygulama kaynağındaki (testler hariç, `scan.ts` ile aynı) her `enumMap(values)<…>({…})`
 *   çağrısında değer kümesinde olmayan satır anahtarı. Değer kümesi sözdizimsel okunur: üretilen dizi, aynı dosyadaki
 *   yerel `as const` liste ya da bunların yayıldığı dizi değişmezi; okunamazsa hata fırlatılır.
 * - Kaldırma denemesi (planlayıcı aracı `scripts/enum-trial.ts`, kural değil): değeri bellekte çıkarır ve kırılan
 *   yerleri (EN2 › Sıra kuralları, kaldırma adımı 1'in iş listesi) döner.
 *
 * Araçtan Node ile doğrudan yüklendiği için yalnızca `typescript` ve `node:*` içe aktarılır (`@/` takma adı yok).
 * `root`: ön yüz proje kökü (`tsconfig.app.json`, `tsconfig.test.json` ve `src/` burada); dönen yollar `src`'ye göre.
 */
import { existsSync, readFileSync } from "node:fs"
import { join, relative, sep } from "node:path"
import ts from "typescript"

/** Bellekte değiştirilen üretilen tip dosyaları (`routeTree.gen.ts` değer kümesi taşımaz). */
const GENERATED = ["src/lib/api-types.gen.ts", "src/lib/ops-api-types.gen.ts"]
const CONFIGS = ["tsconfig.app.json", "tsconfig.test.json"]
/** Denemede eklenen değer. */
const PROBE = JSON.stringify("zz__")
/** S18b kapsamı dışı: `scan.ts` hariç tutmalarıyla aynı (testler, üretilmiş tipler, test altyapısı, taban verisi). */
const EXCLUDED = /\.test\.tsx?$|\.gen\.ts$|^test\/|^baselines\//
/** Adlı şemaya karşılık gelen değer dizisinin tipi (`--enum-values` çıktısı). */
const NAMED_ARRAY = /^ReadonlyArray<FlattenedDeepRequired<components>\["schemas"\]\["(\w+)"\]>$/

/** `src/baselines/check.ts` `Hit` ile aynı biçim (taban karşılaştırıcısına doğrudan verilir). */
export interface Hit {
  file: string
  item: string
}

/** Denemenin bulduğu tanı; `item` = kapsayan tanım + tanı kodu (taban anahtarı). */
export interface Violation extends Hit {
  line: number
  code: number
  message: string
}

interface Finding extends Violation {
  inRows: boolean
}

interface Edit {
  start: number
  end: number
  text: string
}

/** Üretilen dosyanın bellekte nasıl değişeceği. */
type Rewrite = (gen: ts.SourceFile) => Edit[]

const parse = (path: string, text: string) => ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true)
const srcRel = (root: string, path: string) => relative(join(root, "src"), path).split(sep).join("/")
const insert = (at: number, text: string): Edit => ({ start: at, end: at, text })
const sameSet = (a: readonly string[], b: readonly string[]) =>
  a.length === b.length && [...a].sort().join("\0") === [...b].sort().join("\0")

function apply(text: string, edits: readonly Edit[]): string {
  return [...edits]
    .sort((a, b) => b.start - a.start)
    .reduce((out, e) => out.slice(0, e.start) + e.text + out.slice(e.end), text)
}

function visit(node: ts.Node, fn: (node: ts.Node) => void): void {
  fn(node)
  node.forEachChild((child) => visit(child, fn))
}

function keyOf(name: ts.PropertyName): string | undefined {
  return ts.isIdentifier(name) || ts.isStringLiteral(name) || ts.isNumericLiteral(name) ? name.text : undefined
}

const literal = (t: ts.TypeNode) =>
  ts.isLiteralTypeNode(t) && ts.isStringLiteral(t.literal) ? t.literal.text : undefined
const literals = (u: ts.UnionTypeNode) => u.types.map(literal).filter((x): x is string => x !== undefined)

/** `components.schemas` altındaki adlı şemalar. */
function schemaMembers(gen: ts.SourceFile): ts.PropertySignature[] {
  for (const st of gen.statements) {
    if (!ts.isInterfaceDeclaration(st) || st.name.text !== "components") continue
    const schemas = st.members.find((m) => m.name && keyOf(m.name) === "schemas")
    if (schemas && ts.isPropertySignature(schemas) && schemas.type && ts.isTypeLiteralNode(schemas.type))
      return schemas.type.members.filter(ts.isPropertySignature)
  }
  return []
}

interface ValuesArray {
  name: string
  /** Adlı şemanın dizisiyse şemanın adı. */
  schema?: string
  list: ts.ArrayLiteralExpression
  values: string[]
}

/** Üretilen `export const <ad>Values … = [ … ]` dizileri. */
function valuesArrays(gen: ts.SourceFile): ValuesArray[] {
  return gen.statements.filter(ts.isVariableStatement).flatMap((st) =>
    st.declarationList.declarations.flatMap((d) => {
      const init = d.initializer
      if (!ts.isIdentifier(d.name) || !d.name.text.endsWith("Values") || !init || !ts.isArrayLiteralExpression(init))
        return []
      const values = init.elements.filter(ts.isStringLiteral).map((e) => e.text)
      const schema = d.type ? NAMED_ARRAY.exec(d.type.getText(gen))?.[1] : undefined
      return [{ name: d.name.text, schema, list: init, values }]
    })
  )
}

/** S18a: her çok değerli dize birleşimine, tek değerli adlı şemaya ve karşılık gelen dizilere `"zz__"`. */
const addition: Rewrite = (gen) => {
  const edits: Edit[] = []
  const single = new Set<string>()
  for (const m of schemaMembers(gen)) {
    const name = keyOf(m.name)
    if (m.type && name && literal(m.type) !== undefined) {
      single.add(name)
      edits.push(insert(m.type.end, ` | ${PROBE}`))
    }
  }
  visit(gen, (n) => {
    if (ts.isUnionTypeNode(n) && literals(n).length >= 2) edits.push(insert(n.end, ` | ${PROBE}`))
  })
  for (const a of valuesArrays(gen)) {
    if (a.values.length >= 2 || (a.schema && single.has(a.schema)))
      edits.push(insert(a.list.elements.end, `, ${PROBE}`))
  }
  return edits
}

/** Tipin dize değer kümesi (dizi ve parantez açılır; `null` gibi değişmez olmayan üyeler sayılmaz). */
function literalSet(t: ts.TypeNode): string[] {
  if (ts.isArrayTypeNode(t)) return literalSet(t.elementType)
  if (ts.isParenthesizedTypeNode(t)) return literalSet(t.type)
  if (ts.isUnionTypeNode(t)) return literals(t)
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

function parseConfig(path: string): ts.ParsedCommandLine {
  const fail = (d: ts.Diagnostic) => {
    throw new Error(`${path}: ${ts.flattenDiagnosticMessageText(d.messageText, " ")}`)
  }
  const parsed = ts.getParsedCommandLineOfConfigFile(
    path,
    { noEmit: true },
    {
      ...ts.sys,
      onUnRecoverableConfigFileDiagnostic: fail,
    }
  )
  if (!parsed) throw new Error(`${path} okunamadı`)
  parsed.errors.forEach(fail)
  return parsed
}

function isEnumMapCall(node: ts.Node): node is ts.CallExpression {
  return (
    ts.isCallExpression(node) &&
    ts.isCallExpression(node.expression) &&
    ts.isIdentifier(node.expression.expression) &&
    node.expression.expression.text === "enumMap"
  )
}

function declaredName(node: ts.Node): string | undefined {
  const named =
    ts.isFunctionDeclaration(node) ||
    ts.isClassDeclaration(node) ||
    ts.isMethodDeclaration(node) ||
    ts.isVariableDeclaration(node) ||
    ts.isInterfaceDeclaration(node) ||
    ts.isTypeAliasDeclaration(node)
  return named && node.name && ts.isIdentifier(node.name) ? node.name.text : undefined
}

/** Konumu kapsayan en içteki adlı tanım (`scan.ts::nameAt` ile aynı ölçü) ve konumun bir `rows` içinde olup olmadığı. */
function locate(sf: ts.SourceFile, pos: number): { name: string; inRows: boolean } {
  let name = "<module>"
  let inRows = false
  const descend = (node: ts.Node) => {
    if (pos < node.getStart(sf) || pos >= node.end) return
    name = declaredName(node) ?? name
    const rows = isEnumMapCall(node) ? node.arguments[0] : undefined
    if (rows && pos >= rows.getStart(sf) && pos < rows.end) inRows = true
    node.forEachChild(descend)
  }
  sf.forEachChild(descend)
  return { name, inRows }
}

/** İki program, üretilen dosyalar `rewrite` ile bellekte değişmiş; uygulama ve test kaynağındaki her tanı. */
function diagnose(root: string, rewrite: Rewrite): Finding[] {
  const texts = new Map<string, string>()
  for (const rel of GENERATED) {
    const path = join(root, rel)
    if (!existsSync(path)) continue
    const text = readFileSync(path, "utf8")
    texts.set(path, apply(text, rewrite(parse(path, text))))
  }
  const files = new Map<string, ts.SourceFile>()
  const found = new Map<string, Finding>()
  for (const config of CONFIGS) {
    const parsed = parseConfig(join(root, config))
    const host = ts.createCompilerHost(parsed.options, true)
    const read = (path: string) => texts.get(path) ?? ts.sys.readFile(path)
    host.readFile = read
    host.getSourceFile = (path, language) => {
      const cached = files.get(path)
      if (cached) return cached
      const text = read(path)
      const sf = text === undefined ? undefined : ts.createSourceFile(path, text, language, true)
      if (sf) files.set(path, sf)
      return sf
    }
    const program = ts.createProgram({ rootNames: parsed.fileNames, options: parsed.options, host })
    const global = [...program.getOptionsDiagnostics(), ...program.getGlobalDiagnostics()]
    if (global.length > 0) throw new Error(`${config}: ${ts.flattenDiagnosticMessageText(global[0].messageText, " ")}`)
    for (const sf of program.getSourceFiles()) {
      if (sf.isDeclarationFile || program.isSourceFileFromExternalLibrary(sf)) continue
      const diagnostics = [...program.getSyntacticDiagnostics(sf), ...program.getSemanticDiagnostics(sf)]
      if (texts.has(sf.fileName) && diagnostics.length > 0)
        throw new Error(`deneme üretilen dosyayı bozdu: ${sf.fileName} TS${diagnostics[0].code}`)
      for (const d of diagnostics) {
        const start = d.start ?? 0
        const { name, inRows } = locate(sf, start)
        const file = srcRel(root, sf.fileName)
        found.set(`${sf.fileName}:${start}:${d.code}`, {
          file,
          item: `${name} TS${d.code}`,
          line: sf.getLineAndCharacterOfPosition(start).line + 1,
          code: d.code,
          message: ts.flattenDiagnosticMessageText(d.messageText, " "),
          inRows,
        })
      }
    }
  }
  return [...found.values()].sort((a, b) => a.file.localeCompare(b.file, "en") || a.line - b.line)
}

const strip = ({ file, item, line, code, message }: Finding): Violation => ({ file, item, line, code, message })

/** S18a: yeni değer eklendiğinde `enumMap` satırı dışında kırılan her yer. */
export function enumAdditionViolations(root: string): Violation[] {
  return diagnose(root, addition)
    .filter((f) => !f.inRows)
    .map(strip)
}

/**
 * Kaldırma denemesi: `spec` (`Şema` ya da `Şema.alan`) kümesinden `value` bellekte çıkarılır; aynı kümenin üretilen
 * her kopyası (birleşim ve `<ad>Values`, küme eşitliğiyle) birlikte değişir. `breaks` kaldırma adımı 1'in iş listesi;
 * `inRows` bir `enumMap` satırında çıkan tanı (beklenmez, ayrıca bildirilir).
 */
export function enumRemovalBreaks(
  root: string,
  spec: string,
  value: string
): { breaks: Violation[]; inRows: Violation[] } {
  const gens = GENERATED.map((rel) => join(root, rel))
    .filter((path) => existsSync(path))
    .map((path) => parse(path, readFileSync(path, "utf8")))
  const set = targetSet(gens, spec)
  if (!set.includes(value)) throw new Error(`kaldırma denemesi: ${spec} kümesinde "${value}" yok (${set.join(", ")})`)
  if (set.length === 1) throw new Error(`kaldırma denemesi: ${spec} tek değerli; şemanın kaldırılması ayrı iştir`)
  const found = diagnose(root, removal(set, value))
  return { breaks: found.filter((f) => !f.inRows).map(strip), inRows: found.filter((f) => f.inRows).map(strip) }
}

/** Dosyadaki yerel dize listeleri (`const X = ["a", "b"] as const`). */
function localLists(sf: ts.SourceFile): Map<string, string[]> {
  const lists = new Map<string, string[]>()
  visit(sf, (n) => {
    if (!ts.isVariableDeclaration(n) || !ts.isIdentifier(n.name) || !n.initializer) return
    const init = ts.isAsExpression(n.initializer) ? n.initializer.expression : n.initializer
    if (!ts.isArrayLiteralExpression(init)) return
    const values = init.elements.filter(ts.isStringLiteral).map((e) => e.text)
    if (values.length === init.elements.length) lists.set(n.name.text, values)
  })
  return lists
}

/** S18b: `enumMap` çağrısının değer kümesinde olmayan satırları; öğe `<harita>.<anahtar>`. */
export function pendingEnumRows(root: string): Hit[] {
  const known = new Map<string, string[]>()
  for (const rel of GENERATED) {
    const path = join(root, rel)
    if (existsSync(path))
      for (const a of valuesArrays(parse(path, readFileSync(path, "utf8")))) known.set(a.name, a.values)
  }
  const pending: Hit[] = []
  for (const path of parseConfig(join(root, CONFIGS[0])).fileNames) {
    const file = srcRel(root, path)
    if (EXCLUDED.test(file)) continue
    const sf = parse(path, readFileSync(path, "utf8"))
    const local = localLists(sf)
    const unreadable = (node: ts.Node, what: string) =>
      new Error(`S18b: ${file}:${sf.getLineAndCharacterOfPosition(node.getStart(sf)).line + 1} ${what} okunamadı`)
    const listOf = (e: ts.Expression): string[] => {
      if (ts.isIdentifier(e)) {
        const list = known.get(e.text) ?? local.get(e.text)
        if (list) return list
      }
      if (ts.isStringLiteral(e)) return [e.text]
      if (ts.isArrayLiteralExpression(e))
        return e.elements.flatMap((x) => (ts.isSpreadElement(x) ? listOf(x.expression) : listOf(x)))
      throw unreadable(e, "değer kümesi")
    }
    visit(sf, (n) => {
      if (!isEnumMapCall(n) || !ts.isCallExpression(n.expression)) return
      const values = n.expression.arguments[0]
      const rows = n.arguments[0]
      if (!values) throw unreadable(n, "değer kümesi")
      if (!rows || !ts.isObjectLiteralExpression(rows)) throw unreadable(n, "satırlar")
      const set = new Set(listOf(values))
      const map = locate(sf, n.getStart(sf)).name
      for (const p of rows.properties) {
        const key = p.name ? keyOf(p.name) : undefined
        if (key === undefined) throw unreadable(p, "satır anahtarı")
        if (!set.has(key)) pending.push({ file, item: `${map}.${key}` })
      }
    })
  }
  return pending
}
