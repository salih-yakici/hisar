/** Halka grafik ve tıklanır açıklama listesi (yeniden tasarım): ortada büyük oran, dilimler aynı sırayla listede
 * (renk tek başına anlam taşımaz: ad ve sayı yanında). Dilim seçilince detaya gider. */
import { formatNumber, numberFormat } from "@/lib/format"
import { cn } from "cn"

export type DonutSlice = { key: string; label: string; value: number; color: string; onSelect?: () => void }

const R = 70
const C = 2 * Math.PI * R

export function Donut({
  slices,
  center,
  centerLabel,
  label,
  highlight,
}: {
  slices: DonutSlice[]
  center: string
  centerLabel: string
  label: string
  /** Vurgulanan dilim (ör. dikkat isteyen) */
  highlight?: string
}) {
  const total = slices.reduce((s, x) => s + x.value, 0) || 1
  const pct = numberFormat({ style: "percent", maximumFractionDigits: 0 })
  const starts = slices.map((_, i) => slices.slice(0, i).reduce((sum, x) => sum + (x.value / total) * C, 0))
  const arcs = slices.map((s, i) => {
    const len = (s.value / total) * C
    const gap = slices.length > 1 && len > 4 ? 2 : 0
    return { ...s, dash: `${Math.max(0, len - gap)} ${C}`, offset: -starts[i] }
  })
  return (
    <div className="flex flex-wrap items-center gap-5">
      <svg role="img" aria-label={label} width="168" height="168" viewBox="0 0 168 168" className="shrink-0">
        <circle cx="84" cy="84" r={R} fill="none" stroke="var(--muted)" strokeWidth="22" />
        <g transform="rotate(-90 84 84)" fill="none" strokeWidth="22">
          {arcs.map((a) => (
            <circle
              key={a.key}
              cx="84"
              cy="84"
              r={R}
              stroke={a.color}
              strokeDasharray={a.dash}
              strokeDashoffset={a.offset}
            />
          ))}
        </g>
        <text x="84" y="82" textAnchor="middle" fontSize="28" fontWeight="600" fill="var(--foreground)">
          {center}
        </text>
        <text x="84" y="103" textAnchor="middle" fontSize="12" fill="var(--muted-foreground)">
          {centerLabel}
        </text>
      </svg>
      <ul className="flex min-w-[10rem] flex-1 flex-col gap-1.5">
        {slices.map((s) => {
          const inner = (
            <>
              <span aria-hidden className="size-2.5 shrink-0 rounded-full" style={{ background: s.color }} />
              <span className="flex-1 text-left">{s.label}</span>
              <span className="text-xs text-muted-foreground tabular-nums">{pct.format(s.value / total)}</span>
              <strong className="w-16 text-right font-semibold tabular-nums">{formatNumber(s.value)}</strong>
            </>
          )
          const row = cn(
            "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm",
            highlight === s.key ? "bg-warning/10 ring-2 ring-warning/40" : "bg-secondary/40"
          )
          return (
            <li key={s.key}>
              {s.onSelect ? (
                <button
                  type="button"
                  onClick={s.onSelect}
                  className={cn(row, "outline-none hover:bg-secondary focus-visible:ring-3 focus-visible:ring-ring/50")}
                >
                  {inner}
                </button>
              ) : (
                <div className={row}>{inner}</div>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
