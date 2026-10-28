/** Toplu ekleme girdisi (IE): satır, virgül, noktalı virgül ya da boşlukla ayrılmış alan adları; CSV'de tırnaklar
 * atılır, `#` ile başlayan satır yorumdur. Biçim backend'de denetlenir (geçersizler nedeniyle döner). */
export const BULK_MAX = 500

export function parseDomainList(text: string): string[] {
  return text
    .split(/\r?\n/)
    .filter((line) => !line.trim().startsWith("#"))
    .flatMap((line) => line.split(/[\s,;]+/))
    .map((s) => s.trim().replace(/^["']+|["']+$/g, ""))
    .filter(Boolean)
}
