import { Trans, useTranslation } from "react-i18next"
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

import { dateFormat, formatPercent } from "@/lib/format"
import { daysBetween } from "@/lib/dates"
import { bucketKey } from "@/lib/series"
import type { AssistantInsights } from "../api"
import { AXIS_TICK, GRID, TOOLTIP_STYLE } from "@/features/analytics/chart-theme"
import { ThumbsDownIcon, ThumbsUpIcon } from "lucide-react"

const pct = (v: number) => formatPercent(v)

export interface WeekPoint {
  day: string
  up: number
  down: number
  /** Kullanıcı memnuniyeti % (o hafta geri bildirim varsa) */
  rate: number | null
  /** O haftaki değerlendirme skoru % (son ölçüm) */
  quality: number | null
}

/** Haftalık birleştirme: 👍/👎 sayıları ve oran; değerlendirme skorları bittiği haftaya. */
export function weeklyQuality(
  start: string,
  end: string,
  ratings: AssistantInsights["satisfaction_daily"],
  evals: AssistantInsights["evals"]
): WeekPoint[] {
  const weeks = new Map<string, WeekPoint>()
  for (const day of daysBetween(start, end)) {
    const key = bucketKey(day, "week")
    if (!weeks.has(key)) weeks.set(key, { day: key, up: 0, down: 0, rate: null, quality: null })
  }
  for (const r of ratings) {
    const w = weeks.get(bucketKey(r.day, "week"))
    if (w) {
      w.up += r.up
      w.down += r.down
    }
  }
  for (const e of [...evals].reverse()) {
    if (!e.finished_at) continue
    const w = weeks.get(bucketKey(e.finished_at.slice(0, 10), "week"))
    if (w) w.quality = Math.round(e.score * 100)
  }
  for (const w of weeks.values()) w.rate = w.up + w.down ? Math.round((w.up / (w.up + w.down)) * 100) : null
  return [...weeks.values()]
}

/**
 * Ölçülen kalite ve kullanıcı memnuniyeti (ADR-024 + ADR-036): haftalık 👍/👎 sütunları, memnuniyet % çizgisi,
 * değerlendirme skorları nokta. İkisi ayrışıyorsa (fark ≥ 15 puan) bunu söyler: değerlendirme seti gerçek
 * soruları yansıtmıyor olabilir. Veri eksikse ne yapılacağı yazar.
 */
export function QualityVsFeedbackChart({ insights }: { insights: AssistantInsights }) {
  const { t } = useTranslation()
  const short = dateFormat({ day: "numeric", month: "short" })
  const data = weeklyQuality(insights.start, insights.end, insights.satisfaction_daily, insights.evals)
  const { up, down } = insights.satisfaction
  const rate = up + down ? up / (up + down) : null
  const quality = insights.evals[0]?.score ?? null
  const hasFeedback = rate != null
  const hasQuality = quality != null
  const pair = hasFeedback && hasQuality ? { quality: pct(quality), rate: pct(rate), gap: quality - rate } : null
  return (
    <section aria-labelledby="comparison-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h2 id="comparison-title" className="text-base font-semibold">
          {t("Ölçülen kalite ve kullanıcı memnuniyeti")}
        </h2>
        <p className="text-label text-muted-foreground" aria-live="polite">
          {pair ? (
            Math.abs(pair.gap) >= 0.15 ? (
              pair.gap > 0 ? (
                t(
                  "Ölçüm {{quality}}, kullanıcı memnuniyeti {{rate}}: {{gap}} puan fark. Değerlendirme seti kullanıcıların gerçek sorularını yansıtmıyor olabilir; paylaşılan geri bildirimleri sete ekle.",
                  { quality: pair.quality, rate: pair.rate, gap: Math.round(Math.abs(pair.gap) * 100) }
                )
              ) : (
                t(
                  "Kullanıcı memnuniyeti {{rate}}, ölçüm {{quality}}: kullanıcılar ölçümden daha memnun. Değerlendirme seti gereğinden zor olabilir.",
                  { quality: pair.quality, rate: pair.rate }
                )
              )
            ) : (
              t("Ölçüm {{quality}} ve kullanıcı memnuniyeti {{rate}} uyumlu.", {
                quality: pair.quality,
                rate: pair.rate,
              })
            )
          ) : hasFeedback ? (
            insights.builtin ? (
              t("Bu yerleşik asistanın değerlendirme seti yok; yalnızca kullanıcı geri bildirimi gösteriliyor.")
            ) : (
              t("Henüz ölçüm yok. Değerlendirmeyi çalıştırınca skor burada kullanıcı memnuniyetiyle karşılaştırılır.")
            )
          ) : hasQuality ? (
            <Trans
              i18nKey="Bu dönemde kullanıcı geri bildirimi yok. Sohbette <up/>/<down/> verildikçe burada ölçümle karşılaştırılır."
              components={{
                up: <ThumbsUpIcon aria-label={t("Beğendim")} className="inline size-3.5 align-[-2px]" />,
                down: <ThumbsDownIcon aria-label={t("Beğenmedim")} className="inline size-3.5 align-[-2px]" />,
              }}
            />
          ) : (
            t("Bu dönemde ne ölçüm ne de kullanıcı geri bildirimi var.")
          )}
        </p>
      </div>
      {(hasFeedback || hasQuality) && (
        <div
          className="h-64"
          role="img"
          aria-label={t("Haftalık beğeni, beğenmeme, memnuniyet ve kalite skoru grafiği")}
        >
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data} margin={{ top: 4, right: 0, left: -12, bottom: 0 }}>
              <CartesianGrid {...GRID} />
              <XAxis
                dataKey="day"
                tickFormatter={(d: string) => short.format(new Date(`${d}T00:00:00`))}
                tick={AXIS_TICK}
                axisLine={false}
                tickLine={false}
                minTickGap={16}
              />
              <YAxis yAxisId="count" allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
              <YAxis
                yAxisId="pct"
                orientation="right"
                domain={[0, 100]}
                tickFormatter={(v: number) => `%${v}`}
                tick={AXIS_TICK}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                labelFormatter={(d) => t("{{day}} haftası", { day: short.format(new Date(`${String(d)}T00:00:00`)) })}
                contentStyle={TOOLTIP_STYLE}
              />
              <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
              <Bar
                yAxisId="count"
                dataKey="up"
                name={t("Beğeni")}
                stackId="fb"
                fill="var(--success)"
                isAnimationActive={false}
              />
              <Bar
                yAxisId="count"
                dataKey="down"
                name={t("Beğenmeme")}
                stackId="fb"
                fill="var(--destructive)"
                radius={[3, 3, 0, 0]}
                isAnimationActive={false}
              />
              <Line
                yAxisId="pct"
                dataKey="rate"
                name={t("Memnuniyet %")}
                stroke="var(--chart-2)"
                strokeWidth={2}
                dot={{ r: 3 }}
                connectNulls
                isAnimationActive={false}
              />
              <Scatter
                yAxisId="pct"
                dataKey="quality"
                name={t("Kalite skoru %")}
                fill="var(--chart-1)"
                shape="diamond"
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
