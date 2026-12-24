/**
 * Grafiklerin tek tema dosyası (design-dna › Grafikler): recharts eksen, ızgara, ipucu ve renk sırası buradan; renkler
 * tema tokeni (`--chart-1…5`), açık / koyu tema kendiliğinden.
 */
export const AXIS_TICK = { fill: "var(--muted-foreground)", fontSize: 12 } as const

/** Yatay kılavuz çizgileri: `<CartesianGrid {...GRID} />` */
export const GRID = { stroke: "var(--border)", strokeDasharray: "3 3", vertical: false } as const

export const TOOLTIP_STYLE = {
  background: "var(--popover)",
  border: "1px solid var(--border)",
  borderRadius: 8,
  fontSize: 12,
} as const

export const CHART_PALETTE = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
] as const
