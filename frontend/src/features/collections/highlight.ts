/**
 * Arama sonucunda eşleşen kelimeleri işaretler. rag-service'in köksüz listesiyle aynı kural (docs/06 › F5):
 * sorgu kelimesinin ilk 5 harfiyle başlayan kelimeler; 3 harften kısa kelimeler alınmaz.
 * Karşılaştırma Türkçe küçük harfle (İ→i, I→ı): uzunluk korunur, konumlar asıl metne denk gelir.
 */
export interface Segment {
  text: string
  match: boolean
}

const WORD = /[\p{L}\p{N}]+/gu

export function queryPrefixes(query: string): string[] {
  const words = query.toLocaleLowerCase("tr").match(WORD) ?? []
  return [...new Set(words.filter((w) => w.length >= 3).map((w) => w.slice(0, 5)))]
}

export function highlight(text: string, prefixes: string[]): Segment[] {
  if (!prefixes.length) return [{ text, match: false }]
  const lower = text.toLocaleLowerCase("tr")
  if (lower.length !== text.length) return [{ text, match: false }] // beklenmeyen katlama: işaretleme yok
  const segments: Segment[] = []
  let last = 0
  for (const m of lower.matchAll(WORD)) {
    if (!prefixes.some((p) => m[0].startsWith(p))) continue
    const start = m.index
    if (start > last) segments.push({ text: text.slice(last, start), match: false })
    segments.push({ text: text.slice(start, start + m[0].length), match: true })
    last = start + m[0].length
  }
  if (last < text.length) segments.push({ text: text.slice(last), match: false })
  return segments
}
