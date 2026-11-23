/** Takvim günü yardımcıları (yerel saat; YYYY-MM-DD). Biçimli tarih metni `lib/format.ts`'te. */

/** Yerel takvim günü: gece yarısından sonra da o günün tarihi (UTC'ye kaymaz). */
export const toLocalIsoDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`

/** [start, end] arası bütün günler (boş günler de görünsün). */
export function daysBetween(start: string, end: string): string[] {
  const out: string[] = []
  const d = new Date(`${start}T00:00:00`)
  const last = new Date(`${end}T00:00:00`)
  while (d <= last) {
    out.push(toLocalIsoDate(d))
    d.setDate(d.getDate() + 1)
  }
  return out
}
