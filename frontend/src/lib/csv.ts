/**
 * CSV dışa aktarımı (tek yer, DZ3 B6): Excel'in Türkçe yerelinde açılsın diye `;` ayraç, CRLF satır sonu ve UTF-8 BOM.
 * Ayraç, tırnak ya da satır sonu içeren hücre tırnaklanır. Formül enjeksiyonuna karşı (OWASP CSV Injection) `=`, `+`,
 * `-`, `@`, sekme ya da CR ile başlayan **metin** hücresinin başına `'` konur ve hücre tırnaklanır; sayı hücreleri
 * (`-5` dahil) olduğu gibi yazılır, ondalık ayracı virgül.
 */
import { downloadBlob } from "@/lib/download"

const BOM = "\uFEFF"
const SEPARATOR = ";"
const LINE_END = "\r\n"
const FORMULA_START = /^[=+\-@\t\r]/
const NEEDS_QUOTES = /[;"\r\n]/

type CsvCell = string | number | null | undefined

function cell(value: CsvCell): string {
  if (value === null || value === undefined) return ""
  if (typeof value === "number") return String(value).replace(".", ",")
  const formula = FORMULA_START.test(value)
  const text = formula ? `'${value}` : value
  return formula || NEEDS_QUOTES.test(text) ? `"${text.replaceAll('"', '""')}"` : text
}

export function toCsv(headers: readonly string[], rows: readonly (readonly CsvCell[])[]): string {
  return BOM + [headers, ...rows].map((row) => row.map(cell).join(SEPARATOR)).join(LINE_END) + LINE_END
}

/** CSV metnini dosya olarak indirir (`lib/download`). */
export const downloadCsv = (name: string, csv: string) =>
  downloadBlob(name, new Blob([csv], { type: "text/csv;charset=utf-8" }))
