/** Gösterge kartı (yeniden tasarım, seviye 1): büyük sayı, değişim rozeti (iyi / kötü / nötr; renk tek başına
 * anlam taşımaz, metin de söyler), küçük trend çizgisi, bir cümle bağlam. Tıklanırsa detaya gider. */
import type { ReactNode } from "react"
import { cn } from "cn"

export type Delta = { text: string; tone: "good" | "bad" | "neutral" }

function Sparkline({ values, color }: { values: number[]; color: string }) {
  if (values.length < 2) return null
  const min = Math.min(...values)
  const span = Math.max(...values) - min || 1
  const points = values
    .map((v, i) => `${((i / (values.length - 1)) * 120).toFixed(1)},${(34 - ((v - min) / span) * 32).toFixed(1)}`)
    .join(" ")
  return (
    <svg aria-hidden width="120" height="36" viewBox="0 0 120 36" className="shrink-0">
      <polyline
        points={points}
        fill="none"
        stroke={color}
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  )
}

export function KpiTile({
  label,
  value,
  delta,
  hint,
  spark,
  sparkColor = "var(--chart-1)",
  onSelect,
}: {
  label: string
  value: string
  delta?: Delta
  hint?: ReactNode
  spark?: number[]
  sparkColor?: string
  onSelect?: () => void
}) {
  const body = (
    <>
      <span className="text-label text-muted-foreground">{label}</span>
      <span className="flex items-end justify-between gap-3">
        <span className="flex min-w-0 flex-col gap-1.5">
          <span className="truncate text-display leading-none font-semibold tracking-tight tabular-nums">{value}</span>
          {delta && (
            <span
              className={cn(
                "w-fit rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums",
                delta.tone === "good" && "bg-success/12 text-success",
                delta.tone === "bad" && "bg-destructive/10 text-destructive",
                delta.tone === "neutral" && "bg-muted text-muted-foreground"
              )}
            >
              {delta.text}
            </span>
          )}
        </span>
        {spark && <Sparkline values={spark} color={sparkColor} />}
      </span>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </>
  )
  const box = "flex min-w-0 flex-col gap-2.5 rounded-xl border bg-card p-4 text-left shadow-xs sm:p-5"
  return onSelect ? (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        box,
        "transition-[box-shadow,translate] outline-none hover:-translate-y-0.5 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50"
      )}
    >
      {body}
    </button>
  ) : (
    <div className={box}>{body}</div>
  )
}
