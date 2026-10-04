import { useState } from "react"
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { formatCompact } from "../metrics"
import type { UsageDay } from "../types"
import { ChartTooltip } from "./chart-tooltip"

const shortDate = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short" })

/** Günlük istek / token eğrisi (DNA › Grafikler: yalnızca --chart-*, eksen muted, ızgara border). */
export function UsageTrendChart({ daily, title = "Kullanım" }: { daily: UsageDay[]; title?: string }) {
  const [metric, setMetric] = useState<"requests" | "tokens">("requests")
  const data = daily.map((d) => ({ day: d.day, value: metric === "requests" ? d.metrics.requests : d.metrics.tokens }))
  const totalValue = data.reduce((s, d) => s + d.value, 0)
  return (
    <section aria-labelledby="trend-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="trend-baslik" className="text-base font-semibold">
            {title}
          </h2>
          <p className="text-[13px] text-muted-foreground tabular-nums">
            {formatCompact(totalValue)} {metric === "requests" ? "istek" : "token"} · son {daily.length} gün
          </p>
        </div>
        <Tabs value={metric} onValueChange={(v) => setMetric(v as typeof metric)}>
          <TabsList>
            <TabsTrigger value="requests">İstek</TabsTrigger>
            <TabsTrigger value="tokens">Token</TabsTrigger>
          </TabsList>
        </Tabs>
      </div>
      <div className="h-56" role="img" aria-label={`Günlük ${metric === "requests" ? "istek" : "token"} grafiği`}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
            <defs>
              <linearGradient id="trend-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--chart-1)" stopOpacity={0.35} />
                <stop offset="100%" stopColor="var(--chart-1)" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="day"
              tickFormatter={(d: string) => shortDate.format(new Date(`${d}T00:00:00`))}
              tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              minTickGap={24}
            />
            <YAxis
              tickFormatter={(v: number) => formatCompact(v)}
              tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
            />
            <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ stroke: "var(--border-strong)" }} />
            <Area
              type="monotone"
              dataKey="value"
              name={metric === "requests" ? "İstek" : "Token"}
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
