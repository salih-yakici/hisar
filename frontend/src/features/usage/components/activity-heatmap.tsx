import { useMemo, useState } from "react"
import { cn } from "cn"

import { formatDate } from "@/lib/format"
import { summary, weeks, type HeatCell } from "../heatmap"
import { formatCompact } from "../metrics"
import type { UsageDay } from "../types"

const LEVEL_CLASS = ["bg-muted", "bg-chart-4/25", "bg-chart-4/45", "bg-chart-4/70", "bg-chart-4"] as const
const ROW_LABELS = ["Pzt", "", "Çar", "", "Cum", "", ""]
const month = new Intl.DateTimeFormat("tr-TR", { month: "short" })

/** Aktivite ısı haritası (DNA › Analitik): gün gün istek; hücreye gelince/odaklanınca gün özeti. */
export function ActivityHeatmap({ daily }: { daily: UsageDay[] }) {
  const days = useMemo(() => daily.map((d) => ({ day: d.day, value: d.metrics.requests })), [daily])
  const grid = useMemo(() => weeks(days), [days])
  const s = useMemo(() => summary(days), [days])
  const [focused, setFocused] = useState<HeatCell | null>(null)
  const monthLabels = grid.map((w, i) => {
    const first = w.find(Boolean)
    if (!first) return ""
    const m = month.format(new Date(`${first.day}T00:00:00`))
    const prev = i > 0 ? grid[i - 1].find(Boolean) : null
    return !prev || month.format(new Date(`${prev.day}T00:00:00`)) !== m ? m : ""
  })
  return (
    <section aria-labelledby="aktivite-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div>
        <h2 id="aktivite-baslik" className="text-base font-semibold">
          Aktivite
        </h2>
        <p className="text-[13px] text-muted-foreground tabular-nums">
          Gün gün API istekleri · bu dönemde {formatCompact(s.total)}
        </p>
      </div>
      <div className="overflow-x-auto pb-1">
        <div className="inline-flex flex-col gap-1">
          <div className="ml-8 flex gap-1 text-[11px] text-muted-foreground" aria-hidden>
            {monthLabels.map((m, i) => (
              <span key={i} className="w-3 overflow-visible whitespace-nowrap">
                {m}
              </span>
            ))}
          </div>
          <div className="flex gap-1">
            <div className="flex w-7 flex-col gap-1 text-[11px] text-muted-foreground" aria-hidden>
              {ROW_LABELS.map((l, i) => (
                <span key={i} className="h-3 leading-3">
                  {l}
                </span>
              ))}
            </div>
            <div className="flex gap-1" role="grid" aria-label="Günlük istek yoğunluğu">
              {grid.map((week, wi) => (
                <div key={wi} className="flex flex-col gap-1" role="row">
                  {Array.from({ length: 7 }, (_, di) => {
                    const cell = week[di]
                    if (!cell) return <span key={di} className="size-3" aria-hidden />
                    return (
                      <button
                        key={di}
                        type="button"
                        role="gridcell"
                        className={cn(
                          "size-3 rounded-[3px] outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          LEVEL_CLASS[cell.level]
                        )}
                        aria-label={`${formatDate(cell.day)}: ${cell.value} istek`}
                        onMouseEnter={() => setFocused(cell)}
                        onFocus={() => setFocused(cell)}
                      />
                    )
                  })}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 text-[13px] text-muted-foreground">
        <span className="tabular-nums" aria-live="polite">
          {focused
            ? `${formatDate(focused.day)}: ${formatCompact(focused.value)} istek`
            : `${s.current} günlük seri · en uzun ${s.longest} gün${s.busiest ? ` · en yoğun ${formatDate(s.busiest.day)} (${formatCompact(s.busiest.value)})` : ""}`}
        </span>
        <span className="flex items-center gap-1" aria-hidden>
          Az
          {LEVEL_CLASS.map((c) => (
            <span key={c} className={cn("size-3 rounded-[3px]", c)} />
          ))}
          Çok
        </span>
      </div>
    </section>
  )
}
