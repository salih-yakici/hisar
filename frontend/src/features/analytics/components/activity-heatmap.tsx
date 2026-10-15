import { useMemo, useState } from "react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { dateFormat, formatDate } from "@/lib/format"
import { summary, weeks, type HeatCell } from "../heatmap"
import { formatCompact } from "../metrics"
import type { UsageDay } from "../types"

const LEVEL_CLASS = ["bg-muted", "bg-chart-4/25", "bg-chart-4/45", "bg-chart-4/70", "bg-chart-4"] as const
/** Pazartesi, Çarşamba, Cuma kısaltmaları seçili dilde (2024-01-01 bir Pazartesi). */
const rowLabels = () =>
  [0, 2, 4].reduce<string[]>(
    (labels, i) => {
      labels[i] = dateFormat({ weekday: "short" }).format(new Date(2024, 0, 1 + i))
      return labels
    },
    ["", "", "", "", "", "", ""]
  )

/** Aktivite ısı haritası (DNA › Analitik): gün gün istek; hücreye gelince/odaklanınca gün özeti. */
export function ActivityHeatmap({ daily }: { daily: UsageDay[] }) {
  const days = useMemo(() => daily.map((d) => ({ day: d.day, value: d.metrics.requests })), [daily])
  const grid = useMemo(() => weeks(days), [days])
  const s = useMemo(() => summary(days), [days])
  const [focused, setFocused] = useState<HeatCell | null>(null)
  const roomy = grid.length <= 14 // ~3 aya kadar: geniş hücre ve gün numarası
  const { t } = useTranslation()
  const month = dateFormat({ month: "short" })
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
          {t("Aktivite")}
        </h2>
        <p className="text-[13px] text-muted-foreground tabular-nums">
          {t("Gün gün API istekleri · bu dönemde {{total}}", { total: formatCompact(s.total) })}
        </p>
      </div>
      {/* Genişliği doldurur: sütun = hafta (eşit pay), satır = gün. Kısa dönemde hücreler geniş ve gün numaralı */}
      <div
        className="grid gap-1"
        style={{ gridTemplateColumns: `2rem repeat(${Math.max(grid.length, 1)}, minmax(0, 1fr))` }}
        role="grid"
        aria-label={t("Günlük istek yoğunluğu")}
      >
        <span aria-hidden />
        {monthLabels.map((m, i) => (
          <span key={i} className="truncate text-[11px] text-muted-foreground" aria-hidden>
            {m}
          </span>
        ))}
        {Array.from({ length: 7 }, (_, di) => (
          <div key={di} role="row" className="contents">
            <span className="self-center text-[11px] text-muted-foreground" aria-hidden>
              {rowLabels()[di]}
            </span>
            {grid.map((week, wi) => {
              const cell = week[di]
              if (!cell) return <span key={wi} className={roomy ? "h-9" : "h-4"} aria-hidden />
              return (
                <button
                  key={wi}
                  type="button"
                  role="gridcell"
                  className={cn(
                    "flex items-center justify-center rounded-[4px] text-[11px] tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    roomy ? "h-9" : "h-4",
                    LEVEL_CLASS[cell.level],
                    cell.level >= 3 ? "text-primary-foreground" : "text-muted-foreground"
                  )}
                  aria-label={t("{{date}}: {{count}} istek", { date: formatDate(cell.day), count: cell.value })}
                  onMouseEnter={() => setFocused(cell)}
                  onFocus={() => setFocused(cell)}
                >
                  {roomy && <span aria-hidden>{Number(cell.day.slice(8))}</span>}
                </button>
              )
            })}
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 text-[13px] text-muted-foreground">
        <span className="tabular-nums" aria-live="polite">
          {focused
            ? t("{{date}}: {{n}} istek", {
                date: formatDate(focused.day),
                n: formatCompact(focused.value),
                count: focused.value,
              })
            : t("{{current}} günlük seri · en uzun {{longest}} gün", { current: s.current, longest: s.longest }) +
              (s.busiest
                ? " · " +
                  t("en yoğun {{date}} ({{n}})", { date: formatDate(s.busiest.day), n: formatCompact(s.busiest.value) })
                : "")}
        </span>
        <span className="flex items-center gap-1" aria-hidden>
          {t("Az")}
          {LEVEL_CLASS.map((c) => (
            <span key={c} className={cn("size-3 rounded-[3px]", c)} />
          ))}
          {t("Çok")}
        </span>
      </div>
    </section>
  )
}
