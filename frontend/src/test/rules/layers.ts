/**
 * Ön yüz katman kuralları (ANAYASA §4.1, §7.18; DZ2 C1). Test: `src/architecture.test.ts`.
 * Her kural `root` alır ve ihlalleri döner; taban listeleri `src/baselines/*.json`.
 */
import { dirname, join, resolve } from "node:path"
import { existsSync } from "node:fs"
import ts from "typescript"

import {
  type Hit,
  type Source,
  calleeName,
  callsTo,
  fileHit,
  importedNames,
  importsOf,
  lineCount,
  load,
  moduleName,
  nameAt,
  nodeHit,
  sources,
  visit,
} from "./scan"

/** components/ui, components/shared ve lib özelliklere ya da rotalara bağımlı olmaz. */
export function sharedLayerImports(root: string): Hit[] {
  return sources(root)
    .filter((s) => /^(components\/(ui|shared)|lib)\//.test(s.rel))
    .flatMap((s) =>
      importsOf(s)
        .filter((d) => /^@\/(features|routes)(\/|$)/.test(moduleName(d)))
        .map((d) => nodeHit(s, d, moduleName(d)))
    )
}

/** İnce rota sınırları: rota dosyası yalnızca özellik bileşenlerini birleştirir (§4.1; `-<ad>/` bölümleri rota sayılmaz). */
export const ROUTE_MAX_LINES = 120
export const ROUTE_MAX_HOOKS = 8

export function thickRoutes(root: string): Hit[] {
  return sources(root)
    .filter((s) => s.rel.startsWith("routes/") && !s.rel.split("/").some((part) => part.startsWith("-")))
    .filter((s) => lineCount(s) > ROUTE_MAX_LINES || [...s.text.matchAll(/\buse[A-Z]\w*\(/g)].length > ROUTE_MAX_HOOKS)
    .map(fileHit)
}

/** Ham `fetch` yalnızca `lib/api-client.ts`'te (§4.1 madde 4); dize ve şablon içindeki kod örneği sayılmaz. */
export function rawFetchCalls(root: string): Hit[] {
  return sources(root)
    .filter((s) => s.rel !== "lib/api-client.ts")
    .flatMap((s) =>
      callsTo(s, ["fetch"])
        .filter(
          (c) => ts.isIdentifier(c.expression) || /^(window|globalThis|self)\.fetch$/.test(c.expression.getText())
        )
        .map((c) => nodeHit(s, c, "fetch"))
    )
}

const isStringLike = (node: ts.Node): node is ts.StringLiteral | ts.NoSubstitutionTemplateLiteral =>
  ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)

const EQUALITY = new Set([
  ts.SyntaxKind.EqualsEqualsEqualsToken,
  ts.SyntaxKind.ExclamationEqualsEqualsToken,
  ts.SyntaxKind.EqualsEqualsToken,
  ts.SyntaxKind.ExclamationEqualsToken,
])

/** `a === "x"` ya da `"x" !== a` karşılaştırmaları: [diğer taraf, dize]. */
function literalComparisons(source: Source): [ts.Expression, string, ts.BinaryExpression][] {
  const out: [ts.Expression, string, ts.BinaryExpression][] = []
  visit(source.ast, (node) => {
    if (!ts.isBinaryExpression(node) || !EQUALITY.has(node.operatorToken.kind)) return
    if (isStringLike(node.right)) out.push([node.left, node.right.text, node])
    else if (isStringLike(node.left)) out.push([node.right, node.left.text, node])
  })
  return out
}

/**
 * Tek tuş kısayolu yok (§4.1 madde 6, WCAG 2.1.4): `keydown` dinleyen dosyada değiştirici tuş denetimi
 * (`ctrlKey` / `metaKey` / `altKey`) olmadan tek karakterlik `key` karşılaştırması. `components/ui` hariç.
 */
export function singleKeyShortcuts(root: string): Hit[] {
  return sources(root)
    .filter((s) => !s.rel.startsWith("components/ui/"))
    .filter((s) =>
      callsTo(s, ["addEventListener"]).some((c) => c.arguments[0]?.getText().replace(/['"`]/g, "") === "keydown")
    )
    .filter((s) => !/\b(ctrlKey|metaKey|altKey)\b/.test(s.text))
    .flatMap((s) =>
      literalComparisons(s)
        .filter(([other, value]) => [...value].length === 1 && /\.key$/.test(other.getText()))
        .map(([, value, node]) => nodeHit(s, node, `key ${JSON.stringify(value)}`))
    )
}

/** `x as const`, `x satisfies T`, `(x)` → `x`. */
function unwrap(node: ts.Expression): ts.Expression {
  while (ts.isAsExpression(node) || ts.isSatisfiesExpression(node) || ts.isParenthesizedExpression(node))
    node = node.expression
  return node
}

/** Sorgu anahtarı `<alan>Keys` fabrikasından (S14): satır içi `queryKey: [` yok. */
export function inlineQueryKeys(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (
        ts.isPropertyAssignment(node) &&
        node.name.getText() === "queryKey" &&
        ts.isArrayLiteralExpression(unwrap(node.initializer))
      )
        hits.push(nodeHit(s, node, "queryKey"))
    })
    return hits
  })
}

/** İzin denetimi yalnızca `can()` / `hasPerm` ile: ham `includes("platform.…")` yok. */
export function rawPermissionChecks(root: string): Hit[] {
  return sources(root).flatMap((s) =>
    callsTo(s, ["includes"])
      .filter((c) => {
        const arg = c.arguments[0]
        return arg !== undefined && isStringLike(arg) && arg.text.startsWith("platform.")
      })
      .map((c) => nodeHit(s, c, (c.arguments[0] as ts.StringLiteral).text))
  )
}

const API_VERBS = new Set(["get", "post", "put", "patch", "delete"])

/** Yerel `interface T` ya da `type T = { … }` (elle yazılmış şekil); üretilmiş şema takma adı değil. */
function declaresShape(source: Source, name: string): boolean {
  return source.ast.statements.some(
    (st) =>
      (ts.isInterfaceDeclaration(st) && st.name.text === name) ||
      (ts.isTypeAliasDeclaration(st) && st.name.text === name && ts.isTypeLiteralNode(st.type))
  )
}

/** Tipin tanımlandığı dosya: aynı dosya ya da `@/…` / göreli içe aktarma (tek adım). */
function shapeSource(root: string, source: Source, name: string): Source | undefined {
  if (declaresShape(source, name)) return source
  const decl = importsOf(source).find((d) => ts.isImportDeclaration(d) && importedNames(d).includes(name))
  if (!decl) return undefined
  const spec = moduleName(decl)
  const base = spec.startsWith("@/")
    ? join(root, spec.slice(2))
    : spec.startsWith(".")
      ? resolve(dirname(source.path), spec)
      : ""
  const path = ["", ".ts", ".tsx", "/index.ts"].map((ext) => base + ext).find((p) => base && existsSync(p))
  const target = path ? load(root, path) : undefined
  return target && declaresShape(target, name) ? target : undefined
}

/**
 * Elle yazılmış API tipi yok (§4.1 madde 4): `api.<fiil><T>`'de (a) satır içi tip, (b) `T` yerel interface /
 * `type T = {` (üretilmiş şema takma adı olmalı: `components["schemas"][…]`).
 */
export function handwrittenApiTypes(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (!ts.isCallExpression(node) || !node.typeArguments?.length) return
      const callee = node.expression
      if (!ts.isPropertyAccessExpression(callee) || callee.expression.getText() !== "api") return
      if (!API_VERBS.has(calleeName(node))) return
      let type = node.typeArguments[0]
      while (ts.isArrayTypeNode(type)) type = type.elementType
      if (ts.isTypeLiteralNode(type)) hits.push(nodeHit(s, node, `api.${calleeName(node)}<{…}>`))
      else if (ts.isTypeReferenceNode(type) && ts.isIdentifier(type.typeName)) {
        const name = type.typeName.text
        const where = shapeSource(root, s, name)
        if (where) hits.push(nodeHit(s, node, `api.${calleeName(node)}<${name}> (${where.rel})`))
      }
    })
    return hits
  })
}

/**
 * `react-hooks/exhaustive-deps` bastırması gerekçeli: aynı satırda `-- <açıklama>` olmalı (eslint çekirdeğinde
 * açıklamayı zorunlu kılan kural yok; ADR-094). Kullanılmayan bastırmayı eslint `reportUnusedDisableDirectives` yakalar.
 */
const DEPS_SUPPRESSION = /eslint-disable(?:-next-line|-line)?\s[^\n]*react-hooks\/exhaustive-deps[^\n]*/g

export function unexplainedDepsSuppressions(root: string): Hit[] {
  return sources(root).flatMap((s) =>
    [...s.text.matchAll(DEPS_SUPPRESSION)]
      .filter((m) => !/\s--\s*\S/.test(m[0]))
      .map((m) => ({ file: s.rel, item: `${nameAt(s, m.index ?? 0)} exhaustive-deps` }))
  )
}

/** `cn` tek yoldan: yalnızca `"cn"` adından (Vite / tsconfig takma adı yapılandırılmış `createCn`'e çözer; DZ5 adım 0). */
export function cnImports(root: string): Hit[] {
  return sources(root).flatMap((s) =>
    importsOf(s)
      .filter((d) => moduleName(d) !== "cn")
      .filter((d) => importedNames(d).includes("cn"))
      .map((d) => nodeHit(s, d, moduleName(d)))
  )
}

/**
 * Rol adıyla karar yok (§7.18): rol adı değişmezine (`"owner"`, `"admin"`, `"member"`) her eşitlik karşılaştırması.
 * Hedef kaydın rol değeri yalnızca izin listesindeki dosyada karşılaştırılır (test dosyasında, gerekçeli).
 */
export function roleNameComparisons(root: string): Hit[] {
  return sources(root).flatMap((s) =>
    literalComparisons(s)
      .filter(([, value]) => ["owner", "admin", "member"].includes(value))
      .map(([, value, node]) => nodeHit(s, node, JSON.stringify(value)))
  )
}
