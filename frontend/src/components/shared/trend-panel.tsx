import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { dateFormat, numberFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import { bucket, type Granularity } from "@/lib/series"

export const GRANULARITIES: { value: Granularity; label: string }[] = [
  { value: "day", label: k("Günlük") },
  { value: "week", label: k("Haftalık") },
  { value: "month", label: k("Aylık") },
]

export interface TrendSeries {
  key: string
  label: string
  color: string
  /** Aynı gruptakiler üst üste yığılır */
  stack?: string
}

/**
 * Trend (Analitik): günlük / haftalık / aylık anahtarı; gün verisi istemcide toplanır. Seriler çağırandan; isteğe
 * bağlı ölçü seçici (`metrics`) ile aynı panelde istek / token / harcama gibi farklı seriler gösterilir.
 */
export function TrendPanel({
  title,
  description,
  rows,
  metrics,
  actions,
  format = (v) => numberFormat({ notation: "compact", maximumFractionDigits: 1 }).format(v),
}: {
  title: string
  /** Neyin sayıldığı (ör. kapsam farkı) */
  description?: string
  rows: ({ day: string } & Record<string, number | string>)[]
  /** Ölçü sekmeleri: her biri kendi seri listesiyle */
  metrics: { value: string; label: string; series: TrendSeries[]; format?: (v: number) => string }[]
  actions?: ReactNode
  format?: (v: number) => string
}) {
  const { t } = useTranslation()
  const [granularity, setGranularity] = useState<Granularity>("day")
  const [metric, setMetric] = useState(metrics[0].value)
  const active = metrics.find((m) => m.value === metric) ?? metrics[0]
  const fmt = active.format ?? format
  const data = bucket(rows, granularity)
  const label = (d: string) =>
    granularity === "month"
      ? dateFormat({ month: "short", year: "2-digit" }).format(new Date(`${d}T00:00:00`))
      : dateFormat({ day: "numeric", month: "short" }).format(new Date(`${d}T00:00:00`))
  return (
    <section className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 className="text-base font-semibold">{title}</h2>
          {description && <p className="max-w-2xl text-[13px] text-muted-foreground">{description}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {metrics.length > 1 && (
            <Tabs value={active.value} onValueChange={setMetric}>
              <TabsList aria-label={t("Ölçü")}>
                {metrics.map((m) => (
                  <TabsTrigger key={m.value} value={m.value}>
                    {m.label}
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
          )}
          <Tabs value={granularity} onValueChange={(v) => setGranularity(v as Granularity)}>
            <TabsList aria-label={t("Zaman aralığı")}>
              {GRANULARITIES.map((g) => (
                <TabsTrigger key={g.value} value={g.value}>
                  {t(g.label)}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
          {actions}
        </div>
      </div>
      <div className="h-60" role="img" aria-label={`${title} · ${active.label}`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 4, right: 4, left: -12, bottom: 0 }}>
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="day"
              tickFormatter={label}
              tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              minTickGap={16}
            />
            <YAxis
              tickFormatter={fmt}
              tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
            />
            <Tooltip
              labelFormatter={(d) => label(String(d))}
              formatter={(v) => fmt(Number(v))}
              contentStyle={{
                background: "var(--popover)",
                border: "1px solid var(--border)",
                borderRadius: 8,
                fontSize: 12,
              }}
              cursor={{ fill: "var(--accent)", opacity: 0.4 }}
            />
            {active.series.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />}
            {active.series.map((s) => (
              <Bar
                key={s.key}
                dataKey={s.key}
                name={s.label}
                fill={s.color}
                stackId={s.stack}
                radius={s.stack ? 0 : [3, 3, 0, 0]}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
