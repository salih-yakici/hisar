/**
 * Sohbet grafik bloğu (`hisar-chart`, SM adım 13): doğrulanmış `ChartSpec` Recharts ile çizilir. Etiketler yalnızca
 * React metni; renkler tema paletinden (`--chart-*`), modelden renk alınmaz. Ekran okuyucu için veriler tabloda.
 */
import { useId } from "react"
import { useTranslation } from "react-i18next"
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

import type { CategoryChartSpec, ChartSpec, ScatterChartSpec } from "@/lib/charts/chart-spec"
import { AXIS_TICK, CHART_PALETTE, GRID } from "@/lib/charts/chart-theme"
import { ChartTooltip } from "@/lib/charts/chart-tooltip"
import { formatChartValue } from "@/lib/format"

type Format = (n: number) => string

const color = (i: number) => CHART_PALETTE[i % CHART_PALETTE.length]
const isPie = (spec: ChartSpec) => spec.type === "pie" || spec.type === "doughnut"
const seriesKey = (j: number) => `s${j}`
const CATEGORY_AXIS_WIDTH = 96

export function AnswerChart({ spec }: { spec: ChartSpec }) {
  const { t } = useTranslation()
  const titleId = useId()
  const format: Format = (n) => formatChartValue(n, spec.number_format)
  const caption = spec.title ? (spec.unit ? `${spec.title} (${spec.unit})` : spec.title) : null
  const legend =
    spec.type === "scatter"
      ? spec.series.map((s) => s.name)
      : isPie(spec)
        ? spec.categories
        : spec.series.map((s) => s.name)
  return (
    <figure
      className="flex flex-col gap-2 rounded-lg border p-4"
      aria-labelledby={caption ? titleId : undefined}
      aria-label={caption ? undefined : t("Grafik")}
    >
      {caption && (
        <figcaption id={titleId} className="text-sm font-semibold">
          {caption}
        </figcaption>
      )}
      {legend.length >= 2 && (
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-label text-muted-foreground" aria-hidden>
          {legend.map((name, i) => (
            <li key={i} className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-sm" style={{ background: color(i) }} />
              {name}
            </li>
          ))}
        </ul>
      )}
      <div className="h-64" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          {spec.type === "scatter" ? (
            <ScatterPlot spec={spec} format={format} />
          ) : (
            <CategoryPlot spec={spec} format={format} />
          )}
        </ResponsiveContainer>
      </div>
      <DataTable spec={spec} format={format} />
    </figure>
  )
}

function CategoryPlot({ spec, format }: { spec: CategoryChartSpec; format: Format }) {
  const tooltip = (
    <Tooltip
      content={(p) => <ChartTooltip {...p} unit={spec.unit ?? undefined} format={format} />}
      cursor={{ fill: "var(--muted)", opacity: 0.4 }}
    />
  )
  if (isPie(spec)) {
    const data = spec.categories.map((name, i) => ({ name, value: spec.series[0].values[i] }))
    return (
      <PieChart>
        {tooltip}
        <Pie data={data} dataKey="value" nameKey="name" innerRadius={spec.type === "doughnut" ? "55%" : 0}>
          {data.map((d, i) => (
            <Cell key={d.name} fill={color(i)} />
          ))}
        </Pie>
      </PieChart>
    )
  }
  const data = spec.categories.map((category, i) => ({
    category,
    ...Object.fromEntries(spec.series.map((s, j) => [seriesKey(j), s.values[i]])),
  }))
  const valueAxis = { tick: AXIS_TICK, axisLine: false, tickLine: false, tickFormatter: format } as const
  const categoryAxis = { dataKey: "category", tick: AXIS_TICK, axisLine: false, tickLine: false } as const
  if (spec.type === "bar") {
    return (
      <BarChart data={data} layout="vertical">
        <CartesianGrid {...GRID} vertical horizontal={false} />
        <XAxis type="number" {...valueAxis} />
        <YAxis type="category" width={CATEGORY_AXIS_WIDTH} {...categoryAxis} />
        {tooltip}
        {spec.series.map((s, j) => (
          <Bar key={seriesKey(j)} dataKey={seriesKey(j)} name={s.name} fill={color(j)} radius={[0, 4, 4, 0]} />
        ))}
      </BarChart>
    )
  }
  const axes = (
    <>
      <CartesianGrid {...GRID} />
      <XAxis {...categoryAxis} />
      <YAxis {...valueAxis} />
      {tooltip}
    </>
  )
  if (spec.type === "line") {
    return (
      <LineChart data={data}>
        {axes}
        {spec.series.map((s, j) => (
          <Line
            key={seriesKey(j)}
            type="monotone"
            dataKey={seriesKey(j)}
            name={s.name}
            stroke={color(j)}
            strokeWidth={2}
          />
        ))}
      </LineChart>
    )
  }
  if (spec.type === "area") {
    return (
      <AreaChart data={data}>
        {axes}
        {spec.series.map((s, j) => (
          <Area
            key={seriesKey(j)}
            type="monotone"
            dataKey={seriesKey(j)}
            name={s.name}
            stroke={color(j)}
            fill={color(j)}
            fillOpacity={0.15}
          />
        ))}
      </AreaChart>
    )
  }
  const stacked = spec.type === "stacked_column"
  return (
    <BarChart data={data}>
      {axes}
      {spec.series.map((s, j) => (
        <Bar
          key={seriesKey(j)}
          dataKey={seriesKey(j)}
          name={s.name}
          fill={color(j)}
          stackId={stacked ? "stack" : undefined}
          radius={stacked ? undefined : [4, 4, 0, 0]}
        />
      ))}
    </BarChart>
  )
}

function ScatterPlot({ spec, format }: { spec: ScatterChartSpec; format: Format }) {
  return (
    <ScatterChart>
      <CartesianGrid {...GRID} vertical />
      <XAxis
        type="number"
        dataKey="x"
        name="x"
        tick={AXIS_TICK}
        axisLine={false}
        tickLine={false}
        tickFormatter={format}
      />
      <YAxis
        type="number"
        dataKey="y"
        name="y"
        tick={AXIS_TICK}
        axisLine={false}
        tickLine={false}
        tickFormatter={format}
      />
      <Tooltip content={(p) => <ChartTooltip {...p} unit={spec.unit ?? undefined} format={format} />} />
      {spec.series.map((s, j) => (
        <Scatter key={j} name={s.name} data={s.points} fill={color(j)} />
      ))}
    </ScatterChart>
  )
}

/** Grafiğin metin karşılığı (ekran okuyucu): aynı veri, aynı sayı biçimiyle. */
function DataTable({ spec, format }: { spec: ChartSpec; format: Format }) {
  const { t } = useTranslation()
  if (spec.type === "scatter") {
    return (
      <table className="sr-only">
        <caption>{t("Grafiğin verileri")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("Seri")}</th>
            <th scope="col">x</th>
            <th scope="col">y</th>
          </tr>
        </thead>
        <tbody>
          {spec.series.flatMap((s, j) =>
            s.points.map((p, i) => (
              <tr key={`${j}-${i}`}>
                <th scope="row">{s.name}</th>
                <td>{format(p.x)}</td>
                <td>{format(p.y)}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    )
  }
  return (
    <table className="sr-only">
      <caption>{t("Grafiğin verileri")}</caption>
      <thead>
        <tr>
          <th scope="col">{t("Kategori")}</th>
          {spec.series.map((s, j) => (
            <th key={j} scope="col">
              {s.name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {spec.categories.map((category, i) => (
          <tr key={category}>
            <th scope="row">{category}</th>
            {spec.series.map((s, j) => (
              <td key={j}>{format(s.values[i])}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
