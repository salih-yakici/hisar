// YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md): S12 izin listesi (ADR-094 ek 2, §15.34) — dosya
// birden çok bileşen dışa aktarır; DZ5 adım 11 kaynak ad kalıbına böler, en geç 2027-01-31.
/** Sesli görüşme grafikleri (yeniden tasarım): görüşme hunisi, gecikme bütçesi (aşama payları, hedef çizgisi), günlük
 * sonuç (yığılı çubuk), haftalık ton (yüzde çubukları). Renk tek başına anlam taşımaz: ad ve sayı yanında. */
import { useTranslation } from "react-i18next"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { cn } from "cn"

import { dateFormat, formatNumber, numberFormat } from "@/lib/format"
import { LATENCY_TARGET_MS } from "../calls"
import type { VoiceCallStats } from "../types"
import { PercentileTip } from "./call-metrics"
import { ChartTooltip } from "./chart-tooltip"

const pct = (v: number) => numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)
const sec = (ms: number) => numberFormat({ maximumFractionDigits: 2 }).format(ms / 1000)

export function FunnelBars({ funnel, onStep }: { funnel: VoiceCallStats["funnel"]; onStep?: (step: string) => void }) {
  const { t } = useTranslation()
  const steps = [
    ["started", t("Başladı"), funnel.started],
    ["user_spoke", t("Kullanıcı konuştu"), funnel.user_spoke],
    ["answered", t("Cevap aldı"), funnel.answered],
    ["clean", t("Hatasız bitti"), funnel.clean],
    ["positive", t("Olumlu tonla bitti"), funnel.positive],
  ] as const
  const top = Math.max(1, funnel.started)
  const drops = steps.map((s, i) => (i ? Math.max(0, steps[i - 1][2] - s[2]) : 0))
  // Her basamağın kaybı ne olduğunu söyler (basamak i'ye geçemeyenler)
  const lost = (i: number, n: number) =>
    [
      "",
      t("{{n}} görüşmede kullanıcı hiç konuşmadı", { n }),
      t("{{n}} görüşmede cevap alınamadı", { n }),
      t("{{n}} görüşme hatayla bitti", { n }),
      t("{{n}} görüşmede ton olumlu değildi ya da analiz yok", { n }),
    ][i]
  const worst = drops.indexOf(Math.max(...drops.slice(1)))
  return (
    <ol className="flex flex-col gap-1">
      {steps.map(([key, label, n], i) => (
        <li key={key} className="flex flex-col gap-0.5">
          {i > 0 && (
            <span
              className={cn(
                "pl-[11.5rem] text-[11px]",
                i === worst && drops[i] > 0 ? "font-semibold text-warning" : "text-muted-foreground"
              )}
            >
              ↓ {lost(i, drops[i])}
            </span>
          )}
          <button
            type="button"
            disabled={!onStep}
            onClick={() => onStep?.(key)}
            className="grid w-full grid-cols-[11rem_minmax(0,1fr)_5rem] items-center gap-3 rounded-lg px-1 py-0.5 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring/50 enabled:hover:bg-secondary/50"
          >
            <span className="text-[13px]">{label}</span>
            <span className="block h-7 rounded-md bg-muted/60">
              <span
                className={cn("block h-full rounded-md", i === steps.length - 1 ? "bg-voice/60" : "bg-voice")}
                style={{ width: `${Math.max(1, (n / top) * 100)}%` }}
              />
            </span>
            <span className="text-right text-sm font-semibold tabular-nums">
              {formatNumber(n)} <span className="text-xs font-normal text-muted-foreground">{pct(n / top)}</span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  )
}

const STAGE_COLORS = { stt: "var(--chart-2)", llm: "var(--chart-1)", tts: "var(--voice)" } as const

export function LatencyBudget({ pct: p }: { pct: VoiceCallStats["latency_pct"] }) {
  const { t } = useTranslation()
  const row = (which: "p50_ms" | "p95_ms") =>
    (["stt", "llm", "tts"] as const).map((k) => ({ k, ms: p[k]?.[which] ?? 0 }))
  const rows = [
    { key: "p50" as const, label: t("Tipik (p50)"), parts: row("p50_ms"), total: p.total?.p50_ms },
    { key: "p95" as const, label: t("Yavaş (p95)"), parts: row("p95_ms"), total: p.total?.p95_ms },
  ]
  const scale = Math.max(LATENCY_TARGET_MS * 1.6, ...rows.map((r) => r.parts.reduce((s, x) => s + x.ms, 0))) || 1
  return (
    <div className="flex flex-col gap-4" role="img" aria-label={t("Gecikme bütçesi: aşama payları ve 2,5 sn hedef")}>
      {rows.map((r) => {
        const sum = r.parts.reduce((s, x) => s + x.ms, 0)
        return (
          <div key={r.key} className="grid grid-cols-[7.5rem_minmax(0,1fr)_4.5rem] items-center gap-3">
            <span className="inline-flex items-center gap-0.5 text-[13px] text-muted-foreground">
              {r.label} <PercentileTip which={r.key} />
            </span>
            <span className="relative flex h-7 gap-0.5">
              {r.parts.map((x) => (
                <span
                  key={x.k}
                  title={`${x.k.toUpperCase()} ${sec(x.ms)} sn`}
                  className="h-full first:rounded-l-md last:rounded-r-md"
                  style={{ width: `${(x.ms / scale) * 100}%`, background: STAGE_COLORS[x.k] }}
                />
              ))}
              <span
                aria-hidden
                className="absolute -inset-y-1.5 w-0.5 bg-foreground"
                style={{ left: `${(LATENCY_TARGET_MS / scale) * 100}%` }}
              />
            </span>
            <span
              className={cn(
                "text-right text-sm font-semibold tabular-nums",
                (r.total ?? sum) > LATENCY_TARGET_MS && "text-destructive"
              )}
            >
              {t("{{n}} sn", { n: sec(r.total ?? sum) })}
            </span>
          </div>
        )
      })}
      <p className="text-xs text-muted-foreground">{t("Siyah çizgi: hedef 2,5 sn (kullanıcı susunca ilk ses).")}</p>
    </div>
  )
}

export function DailyOutcome({ daily }: { daily: VoiceCallStats["daily"] }) {
  const { t } = useTranslation()
  const short = dateFormat({ day: "numeric", month: "short" })
  const data = daily.map((d) => ({ day: d.day, done: d.calls - d.errored - d.left, left: d.left, errored: d.errored }))
  return (
    <div className="h-56" role="img" aria-label={t("Günlük çağrı, sonuca göre yığılı çubuklar")}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
          <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="day"
            tickFormatter={(d: string) => short.format(new Date(`${d}T00:00:00`))}
            tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
            minTickGap={24}
          />
          <YAxis
            tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
            allowDecimals={false}
          />
          <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ fill: "var(--muted)", opacity: 0.4 }} />
          <Bar
            dataKey="done"
            name={t("Tamamlandı")}
            stackId="c"
            fill="var(--chart-1)"
            stroke="var(--card)"
            strokeWidth={2}
            maxBarSize={28}
            isAnimationActive={false}
          />
          <Bar
            dataKey="left"
            name={t("Kullanıcı kapattı")}
            stackId="c"
            fill="var(--muted-foreground)"
            stroke="var(--card)"
            strokeWidth={2}
            maxBarSize={28}
            isAnimationActive={false}
          />
          <Bar
            dataKey="errored"
            name={t("Hata")}
            stackId="c"
            fill="var(--destructive)"
            stroke="var(--card)"
            strokeWidth={2}
            radius={[4, 4, 0, 0]}
            maxBarSize={28}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function WeeklyMood({ weekly }: { weekly: VoiceCallStats["weekly"] }) {
  const { t } = useTranslation()
  const short = dateFormat({ day: "numeric", month: "short" })
  return (
    <ul className="flex flex-col gap-2.5">
      {weekly.map((w) => {
        const total = w.olumlu + w.notr + w.olumsuz || 1
        return (
          <li key={w.week} className="grid grid-cols-[4.5rem_minmax(0,1fr)_3rem] items-center gap-3">
            <span className="text-xs text-muted-foreground">{short.format(new Date(`${w.week}T00:00:00`))}</span>
            <span
              className="flex h-5 gap-0.5"
              title={t("Olumlu {{a}} · nötr {{b}} · olumsuz {{c}}", { a: w.olumlu, b: w.notr, c: w.olumsuz })}
            >
              <span className="h-full rounded-l-md bg-success" style={{ flex: `${w.olumlu} 1 0` }} />
              <span className="h-full bg-muted-foreground/30" style={{ flex: `${w.notr} 1 0` }} />
              <span className="h-full rounded-r-md bg-destructive" style={{ flex: `${w.olumsuz} 1 0` }} />
            </span>
            <span className="text-right text-xs text-destructive tabular-nums">{pct(w.olumsuz / total)}</span>
          </li>
        )
      })}
    </ul>
  )
}
