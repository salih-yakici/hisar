/** Sıralı yatay çubuklar (yeniden tasarım): ad, çubuk, değer. Ortalamanın belirgin altı amber (metinle de işaretli);
 * satır tıklanırsa o kesitin detayı. İsteğe bağlı hedef çizgisi (ör. kontrol listesi %90). */
import { useTranslation } from "react-i18next"
import { cn } from "cn"

export type RankRow = {
  key: string
  label: string
  value: number
  display: string
  low?: boolean
  onSelect?: () => void
}

export function RankBars({
  rows,
  max,
  target,
  color = "var(--chart-1)",
  label,
  lowLabel,
}: {
  rows: RankRow[]
  /** Ölçeğin üstü (verilmezse en büyük değer) */
  max?: number
  /** 0–1 arası hedef çizgisi (ölçeğe göre) */
  target?: number
  color?: string
  label: string
  /** Düşük satırın ekran okuyucu metni (varsayılan "ortalamanın altında") */
  lowLabel?: string
}) {
  const { t } = useTranslation()
  const top = max ?? Math.max(1, ...rows.map((r) => r.value))
  return (
    <ul aria-label={label} className="flex flex-col gap-1.5">
      {rows.map((r) => {
        const inner = (
          <>
            <span className="truncate text-left text-[13px]">{r.label}</span>
            <span className="relative block h-5 overflow-hidden rounded-md bg-muted">
              <span
                className="block h-full rounded-md"
                style={{
                  width: `${Math.max(1, Math.round((r.value / top) * 100))}%`,
                  background: r.low ? "var(--warning)" : color,
                }}
              />
              {target != null && (
                <span
                  aria-hidden
                  className="absolute inset-y-0 w-0.5 bg-foreground"
                  style={{ left: `${target * 100}%` }}
                />
              )}
            </span>
            <span className={cn("text-right text-[13px] font-semibold tabular-nums", r.low && "text-warning")}>
              {r.display}
              {r.low && <span className="sr-only"> {lowLabel ?? t("ortalamanın altında")}</span>}
            </span>
          </>
        )
        const grid =
          "grid w-full grid-cols-[minmax(0,11rem)_minmax(0,1fr)_4.5rem] items-center gap-3 rounded-lg px-1.5 py-1"
        return (
          <li key={r.key}>
            {r.onSelect ? (
              <button
                type="button"
                onClick={r.onSelect}
                className={cn(
                  grid,
                  "outline-none hover:bg-secondary/50 focus-visible:ring-3 focus-visible:ring-ring/50"
                )}
              >
                {inner}
              </button>
            ) : (
              <div className={grid}>{inner}</div>
            )}
          </li>
        )
      })}
    </ul>
  )
}
