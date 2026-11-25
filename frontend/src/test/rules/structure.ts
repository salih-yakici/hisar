/**
 * Ön yüz kod standardı: dosya düzeni, ölü dışa aktarım, kopya blok, form ve tablo kuralları (ANAYASA §4.2 ›
 * Kod standardı S12, S13, S16, S17, veri girişi formu, sıralanan tablo; DZ2 C2). Test: `src/code-standard.test.ts`.
 */
import { existsSync } from "node:fs"
import { dirname, join, resolve } from "node:path"
import ts from "typescript"

import {
  type Hit,
  type Source,
  callsTo,
  importedNames,
  importsOf,
  moduleName,
  nameAt,
  nodeHit,
  sources,
  visit,
} from "./scan"

const pascal = (kebab: string) =>
  kebab
    .split("-")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join("")

const hasExport = (node: ts.Node) =>
  ts.canHaveModifiers(node) && !!ts.getModifiers(node)?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword)

/** Dosyanın dışa aktardığı adlar (bildirimler, `export { … }`, `export default` → `default`). */
function exportedNames(source: Source): string[] {
  return source.ast.statements.flatMap((st) => {
    if (ts.isExportAssignment(st)) return ["default"]
    if (ts.isExportDeclaration(st)) return importedNames(st).length ? importedNames(st) : []
    if (!hasExport(st)) return []
    if (ts.isVariableStatement(st))
      return st.declarationList.declarations.flatMap((d) => (ts.isIdentifier(d.name) ? [d.name.text] : []))
    const isDefault = ts.getModifiers(st as ts.HasModifiers)?.some((m) => m.kind === ts.SyntaxKind.DefaultKeyword)
    const name = (st as ts.DeclarationStatement).name
    return [isDefault ? "default" : name && ts.isIdentifier(name) ? name.text : "default"]
  })
}

/**
 * S12: `.tsx` dosyasının dışa aktardığı bileşenler arasında dosya adının PascalCase'i bulunur (rotalar, ui hariç).
 * Çok bileşenli dosyalar için kaynak ad kalıpları kural içidir: `*-parts.tsx`, `*-sections.tsx`, `*-fields.tsx`
 * (ADR-094 ek 2).
 */
export function fileComponentNames(root: string): Hit[] {
  return sources(root)
    .filter((s) => s.rel.endsWith(".tsx") && !/^(routes|components\/ui)\//.test(s.rel))
    .filter((s) => !/-(parts|sections|fields)\.tsx$/.test(s.rel))
    .flatMap((s) => {
      const components = exportedNames(s).filter((n) => /^[A-Z]/.test(n))
      const expected = pascal(s.rel.replace(/^.*\//, "").replace(/\.tsx$/, ""))
      return components.length && !components.includes(expected) ? [{ file: s.rel, item: `<module> ${expected}` }] : []
    })
}

/**
 * S13: `features/<x>/` kök adları — zod şeması `schemas.ts`'te (`schema.ts`, `*-schema.ts`, `form.ts` yok), hook'lar
 * ya `hooks.ts` ya `hooks/` (ikisi birden değil), `components/` altında bileşen olmayan `.ts` yok.
 */
export function featureLayout(root: string): Hit[] {
  const feature = sources(root).filter((s) => s.rel.startsWith("features/"))
  const hits = feature.flatMap((s): Hit[] => {
    const parts = s.rel.split("/")
    if (parts.length === 3 && /^(schema|form|[\w-]+-schema)\.ts$/.test(parts[2]))
      return [{ file: s.rel, item: "<module> schemas.ts dışında şema dosyası" }]
    if (parts[2] === "components" && s.rel.endsWith(".ts") && !/\/use-[\w-]+\.ts$/.test(s.rel))
      return [{ file: s.rel, item: "<module> components altında bileşen olmayan .ts" }]
    return []
  })
  const roots = new Set(feature.map((s) => s.rel.split("/").slice(0, 2).join("/")))
  for (const f of roots) {
    if (existsSync(join(root, f, "hooks.ts")) && existsSync(join(root, f, "hooks")))
      hits.push({ file: `${f}/hooks.ts`, item: "<module> hooks.ts ile hooks/ birlikte" })
  }
  return hits
}

/**
 * İçe aktarma kaynağını dosyaya çözer (`@/…`, göreli; uzantısız ya da `/index`). Tam `"cn"` adı Vite / tsconfig
 * takma adıyla `lib/utils.ts`'tir (DZ5 adım 0).
 */
function resolveImport(root: string, from: Source, spec: string): string | undefined {
  if (spec === "cn") return join(root, "lib/utils.ts")
  const base = spec.startsWith("@/")
    ? join(root, spec.slice(2))
    : spec.startsWith(".")
      ? resolve(dirname(from.path), spec)
      : ""
  return base
    ? ["", ".ts", ".tsx", "/index.ts", "/index.tsx"].map((e) => base + e).find((p) => existsSync(p))
    : undefined
}

/**
 * S16: `lib/` ve `components/shared` dışa aktarımının her adı uygulama kodunda (test dışı) başka bir dosyada içe
 * aktarılır. `import * as` hedefin bütün adlarını kullanılmış sayar.
 */
export function unusedExports(root: string): Hit[] {
  const all = sources(root)
  const used = new Map<string, Set<string>>()
  for (const s of all) {
    for (const d of importsOf(s)) {
      const target = resolveImport(root, s, moduleName(d))
      if (!target || target === s.path) continue
      const names = used.get(target) ?? new Set<string>()
      importedNames(d).forEach((n) => names.add(n))
      const clause = ts.isImportDeclaration(d) ? d.importClause : undefined
      if (clause?.name) names.add("default")
      if (clause?.namedBindings && ts.isNamespaceImport(clause.namedBindings)) names.add("*")
      if (ts.isExportDeclaration(d) && !d.exportClause) names.add("*")
      used.set(target, names)
    }
  }
  return all
    .filter((s) => /^(lib|components\/shared)\//.test(s.rel) && !/\.fixture\.ts$/.test(s.rel))
    .flatMap((s) => {
      const names = used.get(s.path) ?? new Set<string>()
      return exportedNames(s)
        .filter((n) => !names.has(n) && !names.has("*"))
        .map((n) => ({ file: s.rel, item: `<module> ${n}` }))
    })
}

/** S17 eşikleri: normalleştirilmiş 8 satırlık pencere 3 ya da daha çok yerde (§4.2.7; TSX öznitelik satırları kısa). */
export const DUPLICATE_WINDOW = 8
export const DUPLICATE_MIN_PLACES = 3

const TRIVIAL = new Set([")", "}", "})", "]", "),", "},", "</div>", ")}", "/>", ">", "<>", "</>", "];", ");"])

/**
 * Karşılaştırılan satırlar: boşluk sadeleşir; boş, yorum ve tek ayraç satırı atlanır. İçe aktarma bildirimleri
 * (`ts.ImportDeclaration` aralığı, çok satırlı ad listesi dahil) sayılmaz (ADR-094 ek 9).
 */
function significantLines(source: Source): { text: string; offset: number }[] {
  const imports = source.ast.statements
    .filter(ts.isImportDeclaration)
    .map((d) => [d.getStart(source.ast), d.getEnd()] as const)
  const inImport = (at: number) => imports.some(([start, end]) => at >= start && at < end)
  const out: { text: string; offset: number }[] = []
  let offset = 0
  for (const raw of source.text.split("\n")) {
    const text = raw.trim().replace(/\s+/g, " ")
    const at = offset + raw.indexOf(raw.trim())
    const skip = text.length < 4 || TRIVIAL.has(text) || /^(export \{|\/\/|\/\*|\*)/.test(text) || inImport(at)
    if (!skip) out.push({ text, offset: at })
    offset += raw.length + 1
  }
  return out
}

/**
 * S17: aynı normalleştirilmiş pencere en az `DUPLICATE_MIN_PLACES` yerde. Ardışık pencereler tek blokta birleşir;
 * öğe bloğun başladığı tanımın adı.
 */
export function duplicateBlocks(root: string): Hit[] {
  const files = sources(root).filter((s) => !s.rel.startsWith("components/ui/"))
  const places = new Map<string, [Source, number][]>()
  const lines = new Map(files.map((s) => [s, significantLines(s)]))
  for (const [s, ls] of lines)
    for (let i = 0; i + DUPLICATE_WINDOW <= ls.length; i++) {
      const key = ls
        .slice(i, i + DUPLICATE_WINDOW)
        .map((l) => l.text)
        .join("\n")
      places.set(key, [...(places.get(key) ?? []), [s, i]])
    }
  const duplicated = new Map<Source, Set<number>>()
  for (const at of places.values())
    if (at.length >= DUPLICATE_MIN_PLACES)
      for (const [s, i] of at) duplicated.set(s, (duplicated.get(s) ?? new Set()).add(i))
  return [...duplicated].flatMap(([s, starts]) =>
    [...starts]
      .filter((i) => !starts.has(i - 1))
      .map((i) => ({ file: s.rel, item: `${nameAt(s, lines.get(s)![i].offset)} kopya blok` }))
  )
}

const jsxTag = (node: ts.Node) =>
  ts.isJsxElement(node)
    ? node.openingElement.tagName.getText()
    : ts.isJsxSelfClosingElement(node)
      ? node.tagName.getText()
      : undefined

/** Veri girişi formu react-hook-form ile: `<form` öğesi olan, `useForm` içe aktarmayan dosya (öğe = bileşen adı). */
export function formsWithoutHookForm(root: string): Hit[] {
  return sources(root)
    .filter((s) => /^(features|components|routes)\//.test(s.rel))
    .filter((s) => !importsOf(s).some((d) => importedNames(d).includes("useForm")))
    .flatMap((s) => {
      const hits: Hit[] = []
      visit(s.ast, (node) => {
        if (jsxTag(node) === "form") hits.push(nodeHit(s, node, "<form>"))
      })
      return hits
    })
}

/** Sıralanan tablo TanStack Table ile: tablo + `.sort(` + başlıkta tıklama olup `@tanstack/react-table` almayan dosya. */
export function handSortedTables(root: string): Hit[] {
  return sources(root)
    .filter((s) => !s.rel.startsWith("components/ui/"))
    .filter((s) => !importsOf(s).some((d) => moduleName(d).startsWith("@tanstack/react-table")))
    .filter((s) => callsTo(s, ["sort"]).length > 0)
    .flatMap((s) => {
      let table = false
      const clickable: ts.Node[] = []
      visit(s.ast, (node) => {
        const tag = jsxTag(node)
        if (tag === "table" || tag === "Table") table = true
        if (tag === "th" || tag === "TableHead")
          visit(node, (n) => {
            if (ts.isJsxAttribute(n) && n.name.getText() === "onClick") clickable.push(node)
          })
      })
      return table && clickable.length ? [nodeHit(s, clickable[0], "elle sıralanan tablo")] : []
    })
}
