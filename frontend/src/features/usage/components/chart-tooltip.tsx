import type { TooltipContentProps, TooltipValueType } from "recharts"

import { formatDate } from "@/lib/format"
import { formatCompact } from "../metrics"

/** Grafik ipucu: tema yüzeyinde, Türkçe tarih ve sayı. */
export function ChartTooltip({
  active,
  payload,
  label,
  unit,
}: TooltipContentProps<TooltipValueType, number | string> & { unit?: string }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg border bg-popover px-3 py-2 text-xs shadow-lg">
      <div className="mb-1 font-medium">
        {typeof label === "string" && /^\d{4}-/.test(label) ? formatDate(label) : label}
      </div>
      {payload.map((p) => (
        <div key={String(p.dataKey)} className="flex items-center gap-2 tabular-nums">
          <span className="size-2 rounded-full" style={{ background: p.color }} aria-hidden />
          <span className="text-muted-foreground">{p.name}</span>
          <span className="ml-auto font-medium">
            {formatCompact(Number(p.value))}
            {unit ? ` ${unit}` : ""}
          </span>
        </div>
      ))}
    </div>
  )
}
