import { useTranslation } from "react-i18next"
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { dateFormat } from "@/lib/format"
import { formatCompact, modelKey, OTHER_MODEL_KEY } from "../metrics"
import type { UsageDay } from "../types"
import { ChartTooltip } from "./chart-tooltip"

const COLORS = ["var(--chart-1)", "var(--chart-2)", "var(--chart-4)", "var(--chart-5)", "var(--chart-3)"]

/** Haftalık istekler, modele göre yığın (model = LiteLLM adı: bp-…; adsız çağrılar "Diğer"). */
export function ModelStackChart({ daily }: { daily: UsageDay[] }) {
  const { t } = useTranslation()
  const shortDate = dateFormat({ day: "numeric", month: "short" })
  const models = [...new Set(daily.flatMap((d) => Object.keys(d.by_model).map(modelKey)))].sort()
  const weeksData: Record<string, number | string>[] = []
  daily.forEach((d, i) => {
    if (i % 7 === 0) weeksData.push({ week: d.day })
    const w = weeksData[weeksData.length - 1]
    for (const [name, n] of Object.entries(d.by_model)) w[modelKey(name)] = Number(w[modelKey(name)] ?? 0) + n
  })
  return (
    <section aria-labelledby="model-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div>
        <h2 id="model-baslik" className="text-base font-semibold">
          {t("Zaman içinde")}
        </h2>
        <p className="text-[13px] text-muted-foreground">{t("Haftalık istekler, modele göre")}</p>
      </div>
      {models.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted-foreground">{t("Bu dönemde model çağrısı yok.")}</p>
      ) : (
        <div className="h-60" role="img" aria-label={t("Modele göre haftalık istek grafiği")}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={weeksData} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
              <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="week"
                tickFormatter={(d: string) => shortDate.format(new Date(`${d}T00:00:00`))}
                tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(v: number) => formatCompact(v)}
                tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                allowDecimals={false}
              />
              <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ fill: "var(--accent)" }} />
              <Legend iconType="circle" wrapperStyle={{ fontSize: 12, color: "var(--muted-foreground)" }} />
              {models.map((m, i) => (
                <Bar
                  key={m}
                  dataKey={m}
                  name={m === OTHER_MODEL_KEY ? t("Diğer") : m}
                  stackId="m"
                  fill={COLORS[i % COLORS.length]}
                  radius={i === models.length - 1 ? [6, 6, 0, 0] : 0}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
