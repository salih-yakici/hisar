/** Genel bakış grafikleri (yeniden tasarım): kanala göre günlük kullanım (yığılı alan, yayın işaretleri), bu ayın
 * bütçe gidişatı (kümülatif harcama, bugünkü hızla tahmin, bütçe çizgisi), haftanın günü × saat yoğunluğu. */
import { useTranslation } from "react-i18next"
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

import { dateFormat } from "@/lib/format"
import { formatCompact } from "@/features/analytics/metrics"
import { CHANNEL_COLORS } from "@/features/analytics/overview"
import { lookup } from "@/lib/lookup"
import type { UsagePatterns } from "@/features/analytics/types"
import { ChartTooltip } from "@/features/analytics/components/chart-tooltip"
import { AXIS_TICK, GRID } from "@/features/analytics/chart-theme"

export function ChannelChart({
  rows,
  keys,
  label,
  events,
}: {
  rows: Record<string, number | string>[]
  keys: string[]
  label: (k: string) => string
  events: UsagePatterns["events"]
}) {
  const { t } = useTranslation()
  const short = dateFormat({ day: "numeric", month: "short" })
  const marks = eventMarks(events)
  return (
    <div>
      <div className="h-64" role="img" aria-label={t("Günlük asistan çağrısı, kanala göre yığılı alan grafiği")}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={rows} margin={{ top: 20, right: 8, left: -16, bottom: 0 }}>
            <CartesianGrid {...GRID} />
            <XAxis
              dataKey="day"
              tickFormatter={(d: string) => short.format(new Date(`${d}T00:00:00`))}
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
              minTickGap={28}
            />
            <YAxis tickFormatter={(v: number) => formatCompact(v)} tick={AXIS_TICK} axisLine={false} tickLine={false} />
            <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ stroke: "var(--border-strong)" }} />
            {keys.map((k) => (
              <Area
                key={k}
                type="monotone"
                dataKey={k}
                name={label(k)}
                stackId="c"
                stroke="var(--card)"
                strokeWidth={1.5}
                fill={lookup(CHANNEL_COLORS, k) ?? "var(--muted-foreground)"}
                fillOpacity={0.88}
                isAnimationActive={false}
              />
            ))}
            {marks.map((m) => (
              <ReferenceLine
                key={m.day}
                x={m.day}
                stroke="var(--foreground)"
                strokeOpacity={0.6}
                strokeDasharray="3 3"
                label={{
                  value: String(m.n),
                  position: "top",
                  fontSize: 11,
                  fontWeight: 600,
                  fill: "var(--foreground)",
                }}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </div>
      {marks.length > 0 && (
        <ol
          aria-label={t("Yayın işaretleri")}
          className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground"
        >
          {marks.map((m) => (
            <li key={m.day}>
              <span className="font-semibold text-foreground">{m.n}</span> ·{" "}
              {short.format(new Date(`${m.day}T00:00:00`))} · {m.labels.join(", ")}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}

/** Yayın işaretleri: aynı güne düşenler tek numarada (grafikte yalnızca numara, adlar altta listede). */
export function eventMarks(events: UsagePatterns["events"]) {
  const byDay = new Map<string, string[]>()
  for (const e of events) byDay.set(e.day, [...(byDay.get(e.day) ?? []), e.label])
  return [...byDay.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([day, labels], i) => ({ n: i + 1, day, labels }))
}

export function BurnChart({
  points,
  daysInMonth,
  today,
  spent,
  projected,
  budget,
  format,
}: {
  points: { day: number; spent: number }[]
  daysInMonth: number
  today: number
  spent: number
  projected: number
  budget: number | null
  format: (v: number) => string
}) {
  const { t } = useTranslation()
  const data = Array.from({ length: daysInMonth }, (_, i) => {
    const day = i + 1
    const actual = points.find((p) => p.day === day)?.spent
    return {
      day,
      spent: day <= today ? (actual ?? null) : null,
      forecast: day >= today ? spent + ((projected - spent) * (day - today)) / Math.max(1, daysInMonth - today) : null,
    }
  })
  return (
    <div
      className="h-56"
      role="img"
      aria-label={t("Bu ayın harcaması: bugün {{spent}}, ay sonu tahmini {{projected}}", {
        spent: format(spent),
        projected: format(projected),
      })}
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 16, right: 12, left: 4, bottom: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="day" tick={AXIS_TICK} axisLine={false} tickLine={false} minTickGap={24} />
          <YAxis
            tickFormatter={(v: number) => format(v)}
            tick={AXIS_TICK}
            axisLine={false}
            tickLine={false}
            width={64}
          />
          <Tooltip content={(p) => <ChartTooltip {...p} />} />
          {budget != null && budget > 0 && (
            <ReferenceLine
              y={budget}
              stroke="var(--destructive)"
              strokeDasharray="6 4"
              label={{
                value: t("Bütçe {{b}}", { b: format(budget) }),
                position: "insideTopRight",
                fontSize: 11,
                fill: "var(--destructive)",
              }}
            />
          )}
          <Line
            type="monotone"
            dataKey="spent"
            name={t("Harcama")}
            stroke="var(--chart-1)"
            strokeWidth={2.5}
            dot={false}
            connectNulls
            isAnimationActive={false}
          />
          <Line
            type="linear"
            dataKey="forecast"
            name={t("Tahmin")}
            stroke="var(--chart-1)"
            strokeWidth={2}
            strokeDasharray="5 4"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

const DAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]

export function ActivityGrid({ cells }: { cells: UsagePatterns["activity"] }) {
  const { t } = useTranslation()
  const max = Math.max(1, ...cells.map((c) => c.runs))
  const at = new Map(cells.map((c) => [`${c.dow}-${c.hour}`, c.runs]))
  return (
    <div
      role="img"
      aria-label={t("Haftanın günü ve saate göre asistan çağrısı yoğunluğu")}
      className="flex flex-col gap-1"
    >
      {DAYS.map((d, i) => (
        <div key={d} className="grid grid-cols-[2rem_repeat(24,minmax(0,1fr))] items-center gap-[3px]">
          <span className="text-2xs text-muted-foreground">{t(d)}</span>
          {Array.from({ length: 24 }, (_, h) => {
            const n = at.get(`${i + 1}-${h}`) ?? 0
            return (
              <span
                key={h}
                title={t("{{day}} {{hour}}:00 · {{n}} çağrı", { day: t(d), hour: String(h).padStart(2, "0"), n })}
                className="h-4 rounded-[3px]"
                style={{ background: "var(--chart-1)", opacity: n ? 0.12 + (n / max) * 0.88 : 0.06 }}
              />
            )
          })}
        </div>
      ))}
      <div className="mt-1 grid grid-cols-[2rem_repeat(4,minmax(0,1fr))] text-2xs text-muted-foreground">
        <span />
        <span>00</span>
        <span>06</span>
        <span>12</span>
        <span>18</span>
      </div>
    </div>
  )
}

/** Yoğunluğun yorumu: en yoğun iki saatlik dilim ve gün tipi. */
export function peakOf(cells: UsagePatterns["activity"]): { weekday: boolean; from: number } | null {
  if (cells.length === 0) return null
  const byHour = new Map<number, number>()
  let weekday = 0
  let weekend = 0
  for (const c of cells) {
    byHour.set(c.hour, (byHour.get(c.hour) ?? 0) + c.runs)
    if (c.dow <= 5) weekday += c.runs
    else weekend += c.runs
  }
  let best = 0
  let from = 0
  for (let h = 0; h < 23; h++) {
    const v = (byHour.get(h) ?? 0) + (byHour.get(h + 1) ?? 0)
    if (v > best) {
      best = v
      from = h
    }
  }
  return { weekday: weekday >= weekend * 2.5, from }
}
