/**
 * Kod standardı kurallarının ortak tarayıcısı (ANAYASA §4.2 › Kod standardı, ADR-094).
 *
 * Her kural `root` (src köküne denk dizin) alır ve ihlalleri `Hit` olarak döner; anahtar satır numarası değil,
 * dosya + öğedir (kapsayan tanımın adı + değer; modül düzeyi `<module>`, §15). İçe aktarma ve çağrı tespiti
 * `typescript` derleyici API'siyle yapılır; dize ve şablon içi kod sayılmaz.
 */
import { readFileSync, readdirSync, statSync } from "node:fs"
import { join, relative, sep } from "node:path"
import ts from "typescript"

import type { Hit } from "@/baselines/check"

export type { Hit }

export interface Source {
  /** src köküne göre yol, `/` ayraçlı */
  rel: string
  path: string
  text: string
  ast: ts.SourceFile
}

/** Kural kapsamı dışı: testler, üretilmiş tipler, test altyapısı ve taban verisi. */
const EXCLUDED = /\.test\.tsx?$|\.gen\.ts$|^test\/|^baselines\//

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name)
    if (statSync(p).isDirectory()) return name === "node_modules" ? [] : walk(p)
    return /\.(ts|tsx)$/.test(name) ? [p] : []
  })
}

const parsed = new Map<string, Source>()

/** Tek dosyanın ayrıştırılmış hâli (önbellekli). */
export function load(root: string, path: string): Source {
  const cached = parsed.get(path)
  if (cached) return cached
  const text = readFileSync(path, "utf8")
  const kind = path.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS
  const source = {
    rel: relative(root, path).split(sep).join("/"),
    path,
    text,
    ast: ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true, kind),
  }
  parsed.set(path, source)
  return source
}

/** Kök altındaki uygulama kaynakları (test, `*.gen.ts`, `test/`, `baselines/` hariç). */
export function sources(root: string): Source[] {
  return walk(root)
    .map((p) => load(root, p))
    .filter((s) => !EXCLUDED.test(s.rel))
}

/** Ağaçtaki her düğümü ziyaret eder. */
export function visit(node: ts.Node, fn: (node: ts.Node) => void): void {
  fn(node)
  node.forEachChild((child) => visit(child, fn))
}

function declaredName(node: ts.Node): string | undefined {
  if (
    (ts.isFunctionDeclaration(node) ||
      ts.isClassDeclaration(node) ||
      ts.isMethodDeclaration(node) ||
      ts.isVariableDeclaration(node) ||
      ts.isInterfaceDeclaration(node) ||
      ts.isTypeAliasDeclaration(node)) &&
    node.name &&
    ts.isIdentifier(node.name)
  )
    return node.name.text
  return undefined
}

/** Konumu kapsayan en içteki adlı tanım (fonksiyon, sınıf, metot, değişken, tip); yoksa `<module>`. */
export function nameAt(source: Source, pos: number): string {
  let found = "<module>"
  const descend = (node: ts.Node) => {
    if (pos < node.getStart(source.ast) || pos >= node.getEnd()) return
    found = declaredName(node) ?? found
    node.forEachChild(descend)
  }
  source.ast.forEachChild(descend)
  return found
}

/** Metindeki düzenli ifade eşleşmeleri; öğe = kapsayan ad + eşleşen değer. */
export function textHits(source: Source, pattern: RegExp, value = (m: RegExpMatchArray) => m[0]): Hit[] {
  return [...source.text.matchAll(pattern)].map((m) => ({
    file: source.rel,
    item: `${nameAt(source, m.index ?? 0)} ${value(m)}`,
  }))
}

/** Düğüm için öğe: kapsayan ad + değer. */
export function nodeHit(source: Source, node: ts.Node, value: string): Hit {
  return { file: source.rel, item: `${nameAt(source, node.getStart(source.ast))} ${value}` }
}

/** Dosya anahtarlı kurallar (rota inceliği gibi) için tek öğe. */
export const fileHit = (source: Source): Hit => ({ file: source.rel, item: "<file>" })

export type ModuleDecl = ts.ImportDeclaration | ts.ExportDeclaration

/** Dosyanın içe / dışa aktarma bildirimleri (`import … from`, `export … from`). */
export function importsOf(source: Source): ModuleDecl[] {
  return source.ast.statements.filter(
    (st): st is ModuleDecl => ts.isImportDeclaration(st) || (ts.isExportDeclaration(st) && !!st.moduleSpecifier)
  )
}

export const moduleName = (decl: ModuleDecl) =>
  decl.moduleSpecifier && ts.isStringLiteral(decl.moduleSpecifier) ? decl.moduleSpecifier.text : ""

/** Bildirimin adıyla aldığı adlar (`import { a, b as c }` → `a`, `b`; kaynaktaki ad). */
export function importedNames(decl: ModuleDecl): string[] {
  const named = ts.isImportDeclaration(decl) ? decl.importClause?.namedBindings : decl.exportClause
  if (!named || !(ts.isNamedImports(named) || ts.isNamedExports(named))) return []
  return named.elements.map((e) => (e.propertyName ?? e.name).text)
}

/** Adı verilen tanıtıcıya yapılan çağrılar (`fetch(…)`, `setTimeout(…)`); dize içi sayılmaz. */
export function callsTo(source: Source, names: readonly string[]): ts.CallExpression[] {
  const calls: ts.CallExpression[] = []
  visit(source.ast, (node) => {
    if (ts.isCallExpression(node) && names.includes(calleeName(node))) calls.push(node)
  })
  return calls
}

/** `f(…)` → `f`, `a.b(…)` → `b`. */
export function calleeName(call: ts.CallExpression): string {
  const e = call.expression
  if (ts.isIdentifier(e)) return e.text
  if (ts.isPropertyAccessExpression(e)) return e.name.text
  return ""
}

/** Satır sayısı (son satır sonu sayılmaz; §4.1 madde 8 ile aynı ölçü). */
export const lineCount = (source: Source) => source.text.split("\n").length - 1
