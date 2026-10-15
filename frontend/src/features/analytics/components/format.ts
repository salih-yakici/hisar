/** Analitik biçim yardımcıları: yüzde, saniye, yerleşik asistanlar, CSV indirme. */
import { numberFormat } from "@/lib/format"

export const BUILTIN = [
  { slug: "genel-asistan", key: "Genel asistan" },
  { slug: "dokuman-asistani", key: "Doküman asistanı" },
] as const
export const pct = (part: number, whole: number) =>
  whole ? numberFormat({ style: "percent", maximumFractionDigits: 1 }).format(part / whole) : "—"
export const seconds = (ms: number) => numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000)
export function download(name: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }))
  const a = Object.assign(document.createElement("a"), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}
