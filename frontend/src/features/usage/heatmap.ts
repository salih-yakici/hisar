/**
 * Aktivite ısı haritası (DNA › Analitik): günler hafta sütunlarına, Pazartesi üstte. Seviye 0–4,
 * kullanımlı günlerin çeyrek dilimlerine göre (tek büyük gün haritayı soldurmasın).
 */
export interface HeatCell {
  day: string // YYYY-MM-DD
  value: number
  level: 0 | 1 | 2 | 3 | 4
}

export function levels(values: number[]): (v: number) => HeatCell["level"] {
  const used = values.filter((v) => v > 0).sort((a, b) => a - b)
  if (!used.length) return () => 0
  const q = (p: number) => used[Math.min(used.length - 1, Math.floor(p * used.length))]
  const [q1, q2, q3] = [q(0.25), q(0.5), q(0.75)]
  return (v) => (v <= 0 ? 0 : v <= q1 ? 1 : v <= q2 ? 2 : v <= q3 ? 3 : 4)
}

/** Haftalar (sütun) × 7 gün; ilk haftanın Pazartesi'den önceki günleri null (boş hücre). */
export function weeks(days: { day: string; value: number }[]): (HeatCell | null)[][] {
  const level = levels(days.map((d) => d.value))
  const cells = days.map((d) => ({ ...d, level: level(d.value) }))
  if (!cells.length) return []
  const first = new Date(`${cells[0].day}T00:00:00`)
  const offset = (first.getDay() + 6) % 7 // Pzt=0
  const padded: (HeatCell | null)[] = [...Array(offset).fill(null), ...cells]
  const out: (HeatCell | null)[][] = []
  for (let i = 0; i < padded.length; i += 7) out.push(padded.slice(i, i + 7))
  return out
}

export function summary(days: { day: string; value: number }[]) {
  const total = days.reduce((s, d) => s + d.value, 0)
  let longest = 0
  let run = 0
  for (const d of days) {
    run = d.value > 0 ? run + 1 : 0
    longest = Math.max(longest, run)
  }
  let current = 0
  for (let i = days.length - 1; i >= 0 && days[i].value > 0; i--) current++
  const busiest = days.reduce<{ day: string; value: number } | null>(
    (b, d) => (d.value > 0 && (!b || d.value > b.value) ? d : b),
    null
  )
  return { total, longest, current, busiest }
}
