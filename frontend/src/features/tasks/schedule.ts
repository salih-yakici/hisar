/**
 * Zamanlama kalıpları → cron (OT O1). Cron'u DBOS doğrular ve çalıştırır (kurumun saat dilimi, /tenants/me); burada yalnızca
 * kullanıcının seçtiği kalıp ifadeye çevrilir ve geri okunur. En sık saatte bir (dakika tek sayı, backend kuralı).
 */
export type Preset = "daily" | "weekdays" | "weekly" | "hourly" | "custom"

export interface Schedule {
  preset: Preset
  time: string // HH:MM
  weekday: string // 1–7 (Pazartesi = 1, Pazar = 0 cron'da; burada 1–7, 7 = Pazar)
  everyHours: number // 1–24
  cron: string
}

export const DEFAULT_SCHEDULE: Schedule = { preset: "weekdays", time: "08:30", weekday: "1", everyHours: 2, cron: "" }

function hm(time: string): [number, number] {
  const [h, m] = time.split(":").map((x) => Number.parseInt(x, 10))
  return [Number.isFinite(h) ? h : 8, Number.isFinite(m) ? m : 0]
}

export function toCron(s: Schedule): string {
  const [h, m] = hm(s.time)
  switch (s.preset) {
    case "daily":
      return `${m} ${h} * * *`
    case "weekdays":
      return `${m} ${h} * * 1-5`
    case "weekly":
      return `${m} ${h} * * ${s.weekday === "7" ? "0" : s.weekday}`
    case "hourly":
      return s.everyHours <= 1 ? "0 * * * *" : `0 */${s.everyHours} * * *`
    case "custom":
      return s.cron.trim()
  }
}

const pad = (n: string) => n.padStart(2, "0")

/** Kayıtlı cron → form (kalıba uymuyorsa "custom"). */
export function fromCron(cron: string): Schedule {
  const f = cron.split(/\s+/)
  const base = { ...DEFAULT_SCHEDULE, cron }
  if (f.length !== 5) return { ...base, preset: "custom" }
  const [m, h, dom, mon, dow] = f
  const plain = /^\d{1,2}$/
  if (dom !== "*" || mon !== "*") return { ...base, preset: "custom" }
  if (m === "0" && (h === "*" || /^\*\/\d{1,2}$/.test(h)) && dow === "*")
    return { ...base, preset: "hourly", everyHours: h === "*" ? 1 : Number(h.slice(2)) }
  if (!plain.test(m) || !plain.test(h)) return { ...base, preset: "custom" }
  const time = `${pad(h)}:${pad(m)}`
  if (dow === "*") return { ...base, preset: "daily", time }
  if (dow === "1-5") return { ...base, preset: "weekdays", time }
  if (/^[0-6]$/.test(dow)) return { ...base, preset: "weekly", time, weekday: dow === "0" ? "7" : dow }
  return { ...base, preset: "custom" }
}
