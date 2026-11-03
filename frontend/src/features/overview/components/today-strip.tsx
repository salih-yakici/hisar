/** Panelin üstü: bugünün dört sayısı ve son 7 günün eğilimi. Veri çağırandan (rota); ayrıntı Analitik'te. */
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { Sparkline } from "@/components/shared/sparkline"

export interface TodayItem {
  label: string
  value: string
  hint?: string
  tone?: "neutral" | "good" | "warn" | "bad"
  /** Son 7 gün (eskiden yeniye) */
  series?: number[]
  to: "/analytics" | "/approvals" | "/tasks"
}

const TONE = {
  neutral: "text-foreground",
  good: "text-success",
  warn: "text-warning",
  bad: "text-destructive",
} as const

export function TodayStrip({ items, loading }: { items: TodayItem[]; loading?: boolean }) {
  const { t } = useTranslation()
  return (
    <section aria-label={t("Bugün")} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {items.map((item) => (
        <Link
          key={item.label}
          to={item.to}
          className="flex min-w-0 flex-col gap-1 rounded-xl border bg-card p-4 shadow-xs outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <span className="truncate text-xs text-muted-foreground">{item.label}</span>
          {loading ? (
            <span aria-hidden className="h-7 w-16 animate-pulse rounded bg-muted motion-reduce:animate-none" />
          ) : (
            <span className={cn("text-2xl font-semibold tabular-nums", TONE[item.tone ?? "neutral"])}>
              {item.value}
            </span>
          )}
          {item.hint && <span className="truncate text-xs text-muted-foreground">{item.hint}</span>}
          {!loading && item.series && <Sparkline values={item.series} className="mt-1 h-7 w-full" />}
        </Link>
      ))}
    </section>
  )
}

/** Son `days` gün (UTC, bugün dahil) için güne göre toplam; veri olmayan gün 0. */
export function lastDays<T extends { day: string }>(rows: T[], value: (row: T) => number, days = 7): number[] {
  const sums = new Map<string, number>()
  for (const row of rows) sums.set(row.day, (sums.get(row.day) ?? 0) + value(row))
  const today = new Date()
  return Array.from({ length: days }, (_, i) => {
    const d = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - (days - 1 - i)))
    return sums.get(d.toISOString().slice(0, 10)) ?? 0
  })
}
