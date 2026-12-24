import { useState } from "react"
import { useTranslation } from "react-i18next"
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { dateFormat } from "@/lib/format"
import { oneOf } from "@/lib/lookup"
import { formatCompact } from "../metrics"
import type { UsageDay } from "../types"
import { ChartTooltip } from "@/lib/charts/chart-tooltip"
import { AXIS_TICK, GRID } from "@/lib/charts/chart-theme"

/** Günlük istek / token eğrisi (DNA › Grafikler: yalnızca --chart-*, eksen muted, ızgara border). */
const METRICS = ["requests", "tokens"] as const

export function UsageTrendChart({ daily, title }: { daily: UsageDay[]; title?: string }) {
  const { t } = useTranslation()
  const shortDate = dateFormat({ day: "numeric", month: "short" })
  const [metric, setMetric] = useState<(typeof METRICS)[number]>("requests")
  const data = daily.map((d) => ({ day: d.day, value: metric === "requests" ? d.metrics.requests : d.metrics.tokens }))
  const totalValue = data.reduce((s, d) => s + d.value, 0)
  return (
    <section aria-labelledby="trend-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="trend-title" className="text-base font-semibold">
            {title ?? t("Kullanım")}
          </h2>
          <p className="text-label text-muted-foreground tabular-nums">
            {metric === "requests"
              ? t("{{n}} istek · son {{days}} gün", { n: formatCompact(totalValue), days: daily.length })
              : t("{{n}} token · son {{days}} gün", { n: formatCompact(totalValue), days: daily.length })}
          </p>
        </div>
        <Tabs
          value={metric}
          onValueChange={(v) => {
            if (oneOf(METRICS, v)) setMetric(v)
          }}
        >
          <TabsList>
            <TabsTrigger value="requests">{t("İstek")}</TabsTrigger>
            <TabsTrigger value="tokens">{t("Token")}</TabsTrigger>
          </TabsList>
        </Tabs>
      </div>
      <div
        className="h-56"
        role="img"
        aria-label={metric === "requests" ? t("Günlük istek grafiği") : t("Günlük token grafiği")}
      >
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
            <defs>
              <linearGradient id="trend-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--chart-1)" stopOpacity={0.35} />
                <stop offset="100%" stopColor="var(--chart-1)" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid {...GRID} />
            <XAxis
              dataKey="day"
              tickFormatter={(d: string) => shortDate.format(new Date(`${d}T00:00:00`))}
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
              minTickGap={24}
            />
            <YAxis
              tickFormatter={(v: number) => formatCompact(v)}
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
            />
            <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ stroke: "var(--border-strong)" }} />
            <Area
              type="monotone"
              dataKey="value"
              name={metric === "requests" ? t("İstek") : t("Token")}
              stroke="var(--chart-1)"
              strokeWidth={2}
              fill="url(#trend-fill)"
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
