import type { StatusTone } from "@/components/shared/status-badge"
import { parseChartSpec } from "@/lib/charts/chart-spec"
import type { ChartSpec } from "@/lib/charts/chart-spec"
import { isRecord } from "@/lib/lookup"
/**
 * Asistan cevabını güvenli parçalara ayırır: paragraf, madde listesi, başlık, tablo, kod, grafik, **kalın**, [n] atıf.
 * HTML üretmez; React düğümlerini bileşen kurar (enjeksiyon yok).
 */
export type Inline =
  | { kind: "text"; text: string }
  | { kind: "bold"; text: string }
  | { kind: "code"; text: string }
  | { kind: "cite"; n: number }
export type Block =
  | { kind: "paragraph"; parts: Inline[] }
  | { kind: "list"; items: Inline[][] }
  | { kind: "heading"; parts: Inline[] }
  | { kind: "table"; head: Inline[][]; rows: Inline[][][] }
  | { kind: "code"; text: string }
  | { kind: "chart"; spec: ChartSpec }

export interface SummaryCard {
  label: string
  value: number | string
  tone: StatusTone
}
const SUMMARY_FENCE = "hisar-summary"
const NEXT_FENCE = "hisar-next"
const CHART_FENCE = "hisar-chart"
const UI_FENCES = [SUMMARY_FENCE, NEXT_FENCE, CHART_FENCE]
const MAX_NEXT = 3
const NEXT_CHARS = 120
const TONES: readonly StatusTone[] = ["danger", "warning", "success", "neutral"]
const MAX_CARDS = 6

const INLINE = /\*\*([^*]+)\*\*|\[(\d{1,3})\]|`([^`\n]+)`/g
const BULLET = /^\s*(?:[-*•]|\d+[.)])\s+/

function parseInline(text: string): Inline[] {
  const parts: Inline[] = []
  let last = 0
  for (const m of text.matchAll(INLINE)) {
    if (m.index > last) parts.push({ kind: "text", text: text.slice(last, m.index) })
    parts.push(
      m[1] !== undefined
        ? { kind: "bold", text: m[1] }
        : m[3] !== undefined
          ? { kind: "code", text: m[3] }
          : { kind: "cite", n: Number(m[2]) }
    )
    last = m.index + m[0].length
  }
  if (last < text.length) parts.push({ kind: "text", text: text.slice(last) })
  return parts
}

const FENCE = /```([\w-]*)[^\n]*\n([\s\S]*?)```/g
const HEADING = /^\s*#{1,6}\s+(.+?)\s*#*\s*$/
const TABLE_RULE = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/
const LINE_RULE = /^\s*(?:-{3,}|\*{3,})\s*$/
const cells = (line: string) =>
  line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((c) => parseInline(c.trim()))

function textBlocks(chunk: string): Block[] {
  const blocks: Block[] = []
  let rest: string[] = []
  const flush = () => {
    if (rest.length && rest.every((l) => BULLET.test(l))) {
      blocks.push({ kind: "list", items: rest.map((l) => parseInline(l.replace(BULLET, ""))) })
    } else if (rest.length) {
      blocks.push({ kind: "paragraph", parts: parseInline(rest.join("\n")) })
    }
    rest = []
  }
  const lines = chunk.split("\n").filter((l) => l.trim())
  for (let i = 0; i < lines.length; i++) {
    const heading = HEADING.exec(lines[i])
    if (heading) {
      flush()
      blocks.push({ kind: "heading", parts: parseInline(heading[1]) })
    } else if (LINE_RULE.test(lines[i])) {
      flush()
    } else if (lines[i].includes("|") && i + 1 < lines.length && TABLE_RULE.test(lines[i + 1])) {
      flush()
      const head = cells(lines[i])
      const rows: Inline[][][] = []
      for (i += 2; i < lines.length && lines[i].includes("|"); i++) rows.push(cells(lines[i]))
      i--
      blocks.push({ kind: "table", head, rows })
    } else {
      rest.push(lines[i])
    }
  }
  flush()
  return blocks
}

/** Grafik bloğu çizilir (bozuksa kartsız düşer); öteki arayüz blokları burada yok sayılır: `parseSummary` ve
 * `parseNextSteps` okur. */
export function parseAnswer(answer: string): Block[] {
  const blocks: Block[] = []
  const text = (part: string) => {
    for (const chunk of part.trim().split(/\n\s*\n/)) blocks.push(...textBlocks(chunk))
  }
  let last = 0
  for (const m of answer.matchAll(FENCE)) {
    text(answer.slice(last, m.index))
    if (m[1] === CHART_FENCE) {
      const spec = parseChartSpec(m[2])
      if (spec) blocks.push({ kind: "chart", spec })
    } else if (!UI_FENCES.includes(m[1])) {
      blocks.push({ kind: "code", text: m[2].replace(/\n$/, "") })
    }
    last = m.index + m[0].length
  }
  text(answer.slice(last))
  return blocks
}

/** Yazılmakta olan cevapta arayüz blokları ham görünmesin (henüz kapanmamış olabilir; birden çok grafik olabilir). */
export function withoutSummary(answer: string): string {
  let text = answer
  for (const fence of UI_FENCES) {
    for (let start = text.indexOf("```" + fence); start >= 0; start = text.indexOf("```" + fence, start)) {
      const end = text.indexOf("```", start + 3)
      text = text.slice(0, start) + (end < 0 ? "" : text.slice(end + 3))
    }
  }
  return text
}

/** Cevaptaki sonraki adım önerileri (skill: result-summary). Bozuksa boş: düğme çıkmaz. */
export function parseNextSteps(text: string): string[] {
  for (const m of text.matchAll(FENCE)) {
    if (m[1] !== NEXT_FENCE) continue
    try {
      const parsed: unknown = JSON.parse(m[2])
      const raw = isRecord(parsed) ? parsed.next : undefined
      if (!Array.isArray(raw)) return []
      const steps = raw.flatMap((s) => (typeof s === "string" && s.trim() ? [s.trim().slice(0, NEXT_CHARS)] : []))
      return [...new Set(steps)].slice(0, MAX_NEXT)
    } catch {
      return []
    }
  }
  return []
}

/** Metindeki özet bloğu (skill: result-summary). Bozuksa null: cevap kartsız görünür. */
export function parseSummary(text: string | null | undefined): SummaryCard[] | null {
  if (!text) return null
  for (const m of text.matchAll(FENCE)) {
    if (m[1] !== SUMMARY_FENCE) continue
    try {
      const parsed: unknown = JSON.parse(m[2])
      const raw = isRecord(parsed) ? parsed.cards : undefined
      if (!Array.isArray(raw)) return null
      const cards = raw.flatMap((c: Partial<SummaryCard>) =>
        typeof c?.label === "string" && (typeof c.value === "number" || typeof c.value === "string")
          ? [{ label: c.label, value: c.value, tone: c.tone && TONES.includes(c.tone) ? c.tone : "neutral" }]
          : []
      )
      return cards.length ? cards.slice(0, MAX_CARDS) : null
    } catch {
      return null
    }
  }
  return null
}

export function citedNumbers(answer: string): Set<number> {
  return new Set([...answer.matchAll(/\[(\d{1,3})\]/g)].map((m) => Number(m[1])))
}
