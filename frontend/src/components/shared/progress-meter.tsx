import { cn } from "cn"

/** Etiketli ilerleme (ilk örnekteki "Timeline health"): oran, yüzde, durum tonu. */
export function ProgressMeter({
  label,
  value,
  max,
  detail,
  tone,
}: {
  label: string
  value: number
  max: number
  detail?: string
  tone?: "success" | "warning" | "danger" | "primary"
}) {
  const pct = max > 0 ? Math.round((value / max) * 100) : 0
  const t = tone ?? (pct >= 100 ? "success" : pct >= 50 ? "primary" : pct > 0 ? "warning" : "primary")
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3 text-[13px]">
        <span className="text-muted-foreground">{label}</span>
        {detail && <span className="text-muted-foreground tabular-nums">{detail}</span>}
      </div>
      <div className="flex items-center gap-3">
        <div
          className="h-2 flex-1 overflow-hidden rounded-full bg-muted"
          role="progressbar"
          aria-label={label}
          aria-valuemin={0}
          aria-valuemax={max}
          aria-valuenow={value}
        >
          <div
            className={cn(
              "h-full rounded-full transition-[width] duration-500",
              t === "success" && "bg-success",
              t === "warning" && "bg-warning",
              t === "danger" && "bg-destructive",
              t === "primary" && "bg-primary"
            )}
            style={{ width: `${Math.min(100, pct)}%` }}
          />
        </div>
        <span className="w-11 text-right text-sm font-semibold tabular-nums">{pct}%</span>
      </div>
    </div>
  )
}
