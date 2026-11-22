/**
 * Ön yüz kod standardı: tasarım, biçim, sabit ve tip kuralları (ANAYASA §4.2 › Kod standardı S1–S11, saat dilimi;
 * DZ2 C2). Test: `src/code-standard.test.ts`; taban listeleri `src/baselines/*.json`.
 */
import ts from "typescript"

import { type Hit, type Source, calleeName, importsOf, moduleName, nodeHit, sources, textHits, visit } from "./scan"

const outside = (root: string, excluded: RegExp) => sources(root).filter((s) => !excluded.test(s.rel))

const isStringLike = (node: ts.Node): node is ts.StringLiteral | ts.NoSubstitutionTemplateLiteral =>
  ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)

/** Kaynaktaki dize ve şablon parçaları (kod örneği, sınıf adı, metin). */
function strings(source: Source): (ts.StringLiteral | ts.NoSubstitutionTemplateLiteral | ts.TemplateLiteralLikeNode)[] {
  const out: (ts.StringLiteral | ts.NoSubstitutionTemplateLiteral | ts.TemplateLiteralLikeNode)[] = []
  visit(source.ast, (node) => {
    if (isStringLike(node) || ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node))
      out.push(node)
  })
  return out
}

/** S1: yazı boyutu tema tokeninden; keyfi `text-[<sayı>…]` yok (`components/ui`, `features/landing` hariç). */
export function arbitraryTextSizes(root: string): Hit[] {
  return outside(root, /^(components\/ui|features\/landing)\//).flatMap((s) => textHits(s, /\btext-\[\d[^\]\s]*\]/g))
}

/** S2: renk değişmezi (`#hex`, `rgb(`, `hsl(`, `oklch(` …) yalnızca `index.css` / `landing.css` ve izinli logolarda (testte). */
export function colorLiterals(root: string): Hit[] {
  return outside(root, /^components\/ui\//).flatMap((s) =>
    textHits(
      s,
      /(?<![\w&/])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])|\b(?:rgba?|hsla?|oklch|oklab|lab|lch)\(/g
    )
  )
}

const PALETTE =
  "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose"

/** S3: ham Tailwind paleti (`text-white`, `bg-slate-900` …) yok; renk tema tokeninden (`components/ui`, landing hariç). */
export function rawPaletteClasses(root: string): Hit[] {
  const pattern = new RegExp(
    `(?<![\\w-])(?:text|bg|border|ring|fill|stroke|from|to|via|outline|divide|decoration|shadow)-(?:white|black|(?:${PALETTE})-\\d{2,3})(?![\\w-])`,
    "g"
  )
  return outside(root, /^(components\/ui|features\/landing)\//).flatMap((s) => textHits(s, pattern))
}

/** S4: satır içi hata paylaşılan bileşende; `role="alert"` yalnızca `components/shared` (ve shadcn `components/ui`). */
export function alertRoles(root: string): Hit[] {
  return outside(root, /^components\/(shared|ui)\//).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (!ts.isJsxAttribute(node) || node.name.getText() !== "role" || !node.initializer) return
      const value = node.initializer.getText().replace(/[{}'"`]/g, "")
      if (value === "alert") hits.push(nodeHit(s, node, 'role="alert"'))
    })
    return hits
  })
}

/**
 * S5: onay diyaloğu ve yan panel tek bileşende: `ui/alert-dialog` yalnızca `components/shared/confirm-dialog.tsx`,
 * `ui/sheet` yalnızca `components/shared/side-panel.tsx`. İzin listesi (ADR-094 eki) testte.
 */
const SINGLE_USE: Record<string, string> = {
  "@/components/ui/alert-dialog": "components/shared/confirm-dialog.tsx",
  "@/components/ui/sheet": "components/shared/side-panel.tsx",
}

export function dialogImports(root: string): Hit[] {
  return outside(root, /^components\/ui\//).flatMap((s) =>
    importsOf(s)
      .filter((d) => moduleName(d) in SINGLE_USE && SINGLE_USE[moduleName(d)] !== s.rel)
      .map((d) => nodeHit(s, d, moduleName(d)))
  )
}

/**
 * S6: `Intl`, `toLocale…`, `"tr-TR"`, `createObjectURL` yalnızca `lib/format.ts`, `lib/dates.ts`, `lib/download.ts`.
 * Harf katlama (`toLocaleLowerCase` / `toLocaleUpperCase`, arama) tarih / sayı biçimi değildir, sayılmaz; sabit
 * `"tr-TR"` ayrıca sayılır (ADR-094 ek 2).
 */
export function formatOutsideHelpers(root: string): Hit[] {
  return outside(root, /^lib\/(format|dates|download)\.ts$/).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (ts.isPropertyAccessExpression(node)) {
        const name = node.name.text
        if (node.expression.getText() === "Intl") hits.push(nodeHit(s, node, `Intl.${name}`))
        else if ((/^toLocale/.test(name) && !/^toLocale(Lower|Upper)Case$/.test(name)) || name === "createObjectURL")
          hits.push(nodeHit(s, node, name))
      } else if (isStringLike(node) && node.text === "tr-TR") hits.push(nodeHit(s, node, '"tr-TR"'))
    })
    return hits
  })
}

const numericLiterals = (node: ts.Node) => {
  const found: string[] = []
  visit(node, (n) => {
    if (ts.isNumericLiteral(n) && Number(n.text.replace(/_/g, "")) !== 0) found.push(n.text)
  })
  return found
}

/** S7: `refetchInterval` / `staleTime` / zamanlayıcı süresi sayı değişmezi almaz (adlı sabitten; 0 hariç). */
export function timingLiterals(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (ts.isPropertyAssignment(node) && /^(refetchInterval|staleTime)$/.test(node.name.getText()))
        for (const n of numericLiterals(node.initializer)) hits.push(nodeHit(s, node, `${node.name.getText()} ${n}`))
      if (ts.isCallExpression(node) && /^set(Timeout|Interval)$/.test(calleeName(node)) && node.arguments[1])
        for (const n of numericLiterals(node.arguments[1])) hits.push(nodeHit(s, node, `${calleeName(node)} ${n}`))
    })
    return hits
  })
}

const STORAGE_FILES = /^lib\/(storage|session-state)\.ts$/
const KEYED_CALLS = new Set([
  "getItem",
  "setItem",
  "removeItem",
  "readSession",
  "writeSession",
  "clearSession",
  "useSessionState",
  "readLocal",
  "writeLocal",
  "removeLocal",
])

/** S8: depolama yalnızca `lib/storage.ts` + `lib/session-state.ts`; anahtar `STORAGE_KEYS`'ten (dize değişmezi değil). */
export function storageAccess(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (ts.isIdentifier(node) && /^(localStorage|sessionStorage)$/.test(node.text) && !STORAGE_FILES.test(s.rel))
        hits.push(nodeHit(s, node, node.text))
      if (ts.isCallExpression(node) && KEYED_CALLS.has(calleeName(node))) {
        const key = node.arguments[0]
        const literal =
          key && (isStringLike(key) || (ts.isTemplateExpression(key) && !/STORAGE_KEYS/.test(key.getText())))
        if (literal) hits.push(nodeHit(s, node, `${calleeName(node)} anahtar değişmezi`))
      }
    })
    return hits
  })
}

const isRecordOfString = (type: ts.TypeNode | undefined) =>
  !!type &&
  ts.isTypeReferenceNode(type) &&
  type.typeName.getText() === "Record" &&
  type.typeArguments?.[0]?.kind === ts.SyntaxKind.StringKeyword

/** S9: durum / ton / etiket haritası `Record<string, …>` olamaz; anahtar üretilmiş union ya da `as const` kaynağından. */
export function stringKeyedStatusMaps(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (!ts.isVariableDeclaration(node) || !ts.isIdentifier(node.name)) return
      if (!/status|state|tone|kind|label|verdict|deliver|finish/i.test(node.name.text)) return
      const satisfied =
        node.initializer && ts.isSatisfiesExpression(node.initializer) ? node.initializer.type : undefined
      if (isRecordOfString(node.type) || isRecordOfString(satisfied)) hits.push(nodeHit(s, node, "Record<string,"))
    })
    return hits
  })
}

/** S10: `status` / `state` / `kind` / `tone` / `role` alanı ve parametresi çıplak `string` olamaz. */
export function bareStringStatusFields(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    visit(s.ast, (node) => {
      if (!(ts.isPropertySignature(node) || ts.isPropertyDeclaration(node) || ts.isParameter(node))) return
      if (!/^(status|state|kind|tone|role)$/.test(node.name.getText()) || !node.type) return
      const parts = ts.isUnionTypeNode(node.type) ? node.type.types : [node.type]
      if (parts.some((p) => p.kind === ts.SyntaxKind.StringKeyword))
        hits.push(nodeHit(s, node, `${node.name.getText()}: string`))
    })
    return hits
  })
}

/** Kısıt sınırı gömülü metin: "en fazla / en çok / en az <sayı>" (kaynak tanım, ADR-094 ek 2). */
const LIMIT_TEXT = /\ben (fazla|çok|az) \d/i

/**
 * S11 otomatik kısmı: kısıt mesajında sayı gömülmez — çeviri çağrısı (`t`, `k`, `translate`) metninde ve
 * `schemas.ts` zod mesajında "en fazla / en çok / en az <sayı>" yok (yer tutucu `{{max}}`); `schemas.ts`'te
 * `.max(<sayı>)` değişmezi taban listeli. `.min(0)` / `.min(1)` ve kısıtla ilgisiz rakamlı metin ("Son 30 gün")
 * sayılmaz (ADR-094 ek 2). Sayının kısıt kaynaklı olup olmadığı inceleme kapısında (docs/10 kontrol listesi).
 */
export function embeddedLimitNumbers(root: string): Hit[] {
  return sources(root).flatMap((s) => {
    const hits: Hit[] = []
    const schema = /(^|\/)schemas\.ts$/.test(s.rel)
    visit(s.ast, (node) => {
      if (ts.isCallExpression(node)) {
        const name = calleeName(node)
        const first = node.arguments[0]
        if (/^(t|k|translate)$/.test(name) && ts.isIdentifier(node.expression) && first && isStringLike(first)) {
          if (LIMIT_TEXT.test(first.text)) hits.push(nodeHit(s, node, `${name}("…") rakam`))
        } else if (schema && /^(max|min)$/.test(name) && first) {
          if (name === "max" && ts.isNumericLiteral(first)) hits.push(nodeHit(s, node, `.max(${first.text})`))
          const message = node.arguments[1]
          if (message && isStringLike(message) && LIMIT_TEXT.test(message.text))
            hits.push(nodeHit(s, node, "zod mesajı rakam"))
        }
      } else if (
        schema &&
        ts.isPropertyAssignment(node) &&
        node.name.getText() === "message" &&
        isStringLike(node.initializer) &&
        LIMIT_TEXT.test(node.initializer.text)
      )
        hits.push(nodeHit(s, node, "zod mesajı rakam"))
    })
    return hits
  })
}

/** Saat dilimi değişmezi (`Europe/Istanbul` …) yalnızca ayar tanımında; ön yüzde hiç yok (yorum sayılmaz). */
export function timezoneLiterals(root: string): Hit[] {
  return sources(root).flatMap((s) =>
    strings(s)
      .filter((n) => /\b(Europe|Asia|America|Africa|Australia|Pacific|Atlantic|Etc)\/[A-Z][A-Za-z_]+/.test(n.text))
      .map((n) => nodeHit(s, n, "saat dilimi"))
  )
}
