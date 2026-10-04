/**
 * Asistan cevabını güvenli parçalara ayırır: paragraf, madde listesi, **kalın**, [n] atıf.
 * HTML üretmez; React düğümlerini bileşen kurar (enjeksiyon yok).
 */
export type Inline = { kind: "text"; text: string } | { kind: "bold"; text: string } | { kind: "cite"; n: number }
export type Block = { kind: "paragraph"; parts: Inline[] } | { kind: "list"; items: Inline[][] }

const INLINE = /\*\*([^*]+)\*\*|\[(\d{1,3})\]/g
const BULLET = /^\s*(?:[-*•]|\d+[.)])\s+/

export function parseInline(text: string): Inline[] {
  const parts: Inline[] = []
  let last = 0
  for (const m of text.matchAll(INLINE)) {
    if (m.index > last) parts.push({ kind: "text", text: text.slice(last, m.index) })
    parts.push(m[1] !== undefined ? { kind: "bold", text: m[1] } : { kind: "cite", n: Number(m[2]) })
    last = m.index + m[0].length
  }
  if (last < text.length) parts.push({ kind: "text", text: text.slice(last) })
  return parts
}

export function parseAnswer(answer: string): Block[] {
  const blocks: Block[] = []
  for (const chunk of answer.trim().split(/\n\s*\n/)) {
    const lines = chunk.split("\n").filter((l) => l.trim())
    if (!lines.length) continue
    if (lines.every((l) => BULLET.test(l))) {
      blocks.push({ kind: "list", items: lines.map((l) => parseInline(l.replace(BULLET, ""))) })
    } else {
      blocks.push({ kind: "paragraph", parts: parseInline(lines.join("\n")) })
    }
  }
  return blocks
}

export function citedNumbers(answer: string): Set<number> {
  return new Set([...answer.matchAll(/\[(\d{1,3})\]/g)].map((m) => Number(m[1])))
}
