import type { LucideIcon } from "lucide-react"
import { Line, LineChart, ResponsiveContainer } from "recharts"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { formatChange } from "../metrics"

/** Özet kart (DNA › Panel): büyük sayı, önceki döneme göre değişim rozeti, küçük trend çizgisi. */
export function StatCard({
  label,
  value,
  change,
  icon: Icon,
  spark,
  hint,
}: {
  label: string
  value: string
  change?: number | null
  icon: LucideIcon
  spark?: number[]
  hint?: string
}) {
  const { t } = useTranslation()
  const up = change != null && change > 0
  const down = change != null && change < 0
  return (
    <div className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-4 shadow-xs sm:p-5">
      <div className="flex min-w-0 items-center gap-2 text-label text-muted-foreground">
        <span className="flex size-8 items-center justify-center rounded-md bg-accent text-accent-foreground">
          <Icon aria-hidden className="size-4" />
        </span>
        {label}
      </div>
      <div className="flex items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <span className="truncate text-2xl leading-none font-semibold tracking-tight tabular-nums sm:text-display">
            {value}
          </span>
          {change !== undefined && (
            <span
              className={cn(
                "w-fit rounded-full px-2 py-0.5 text-xs font-medium tabular-nums",
                up && "bg-success/12 text-success",
                down && "bg-destructive/10 text-destructive",
                !up && !down && "bg-muted text-muted-foreground"
              )}
            >
              {formatChange(change)}
              <span className="sr-only"> {t("önceki döneme göre")}</span>
            </span>
          )}
          {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
        </div>
        {spark && spark.some((v) => v > 0) && (
          <div className="hidden h-12 w-28 shrink-0 sm:block" aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={spark.map((v, i) => ({ i, v }))}>
                <Line
                  type="monotone"
                  dataKey="v"
                  stroke="var(--chart-1)"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  )
}
