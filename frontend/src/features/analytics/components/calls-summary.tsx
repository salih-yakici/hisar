/** Sesli görüşmelerin özeti (SES S6b): özet kartları, günlük çağrı ve hata grafiği, konuşma ölçüleri, duygu, konular,
 * kontrol listesi uyumu. Veri çekmez (özet çağırandan). */
import type { ReactNode } from "react"
import { BadgeCheckIcon, GaugeIcon, MessagesSquareIcon, PhoneIcon, TimerIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { dateFormat, formatNumber, numberFormat } from "@/lib/format"
import { CHECK_RESULTS, END_REASONS, SENTIMENTS, STAGES, formatSeconds, percent } from "../calls"
import type { VoiceCallStats } from "../types"
import { ChartTooltip } from "./chart-tooltip"
import { StatCard } from "./stat-card"

const one = (v: number | null | undefined) => (v == null ? "—" : numberFormat({ maximumFractionDigits: 1 }).format(v))
const ms = (v: number | null | undefined) => (v == null ? "—" : `${formatNumber(v)} ms`)

function Panel({ title, children, id }: { title: string; children: ReactNode; id: string }) {
  return (
    <section aria-labelledby={id} className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id={id} className="text-base font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

/** Yatay oran çubuğu: etiket, sayı, dolu kısım (renk yalnızca yanında etiketle). */
function Meter({
  label,
  value,
  total,
  tone,
  count = true,
}: {
  label: string
  value: number
  total: number
  tone: string
  count?: boolean
}) {
  const share = total > 0 ? value / total : 0
  return (
    <li className="flex flex-col gap-1">
      <div className="flex items-baseline justify-between gap-3 text-[13px]">
        <span className="min-w-0 truncate">{label}</span>
        <span className="shrink-0 text-muted-foreground tabular-nums">
          {count ? `${formatNumber(value)} · ${percent(share)}` : percent(share)}
        </span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden>
        <div className={`h-full rounded-full ${tone}`} style={{ width: `${Math.round(share * 100)}%` }} />
      </div>
    </li>
  )
}

export function CallsSummary({ stats }: { stats: VoiceCallStats }) {
  const { t } = useTranslation()
  const shortDate = dateFormat({ day: "numeric", month: "short" })
  const stages = Object.entries(stats.errors_by_stage)
    .map(([k, n]) => `${t(STAGES[k] ?? k)} ${n}`)
    .join(" · ")
  const daily = stats.daily.map((d) => ({ day: d.day, ok: d.calls - d.errored, errored: d.errored }))
  const moods = Object.values(stats.sentiments).reduce((s, n) => s + n, 0)
  const reasons = Object.values(stats.end_reasons).reduce((s, n) => s + n, 0)
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard
          label={t("Çağrı")}
          value={formatNumber(stats.calls)}
          icon={PhoneIcon}
          spark={stats.daily.map((d) => d.calls)}
        />
        <StatCard label={t("Ortalama süre")} value={formatSeconds(stats.avg_duration_s, t)} icon={TimerIcon} />
        <StatCard
          label={t("Ortalama soru-cevap")}
          value={one(stats.avg_turns)}
          icon={MessagesSquareIcon}
          hint={t("Görüşme başına asistan cevabı")}
        />
        <StatCard
          label={t("Hata oranı")}
          value={percent(stats.error_rate)}
          icon={TriangleAlertIcon}
          hint={stages || t("En az bir hatası olan görüşme")}
        />
        <StatCard
          label={t("Yanıt gecikmesi")}
          value={ms(stats.avg_latency_ms)}
          icon={GaugeIcon}
          hint={t("Kullanıcı susunca ilk ses · STT {{stt}} · LLM {{llm}} · TTS {{tts}}", {
            stt: ms(stats.avg_stt_ms),
            llm: ms(stats.avg_llm_ms),
            tts: ms(stats.avg_tts_ms),
          })}
        />
        <StatCard
          label={t("Kalite puanı")}
          value={percent(stats.avg_quality)}
          icon={BadgeCheckIcon}
          hint={t("{{count}} görüşme analiz edildi", { count: stats.analyzed })}
        />
      </div>

      <Panel title={t("Günlük çağrı")} id="calls-daily">
        <div className="flex flex-wrap gap-4 text-[13px] text-muted-foreground">
          <span className="flex items-center gap-2">
            <span aria-hidden className="size-2.5 rounded-sm bg-[var(--chart-1)]" /> {t("Hatasız")}
          </span>
          <span className="flex items-center gap-2">
            <span aria-hidden className="size-2.5 rounded-sm bg-destructive" /> {t("Hatalı")}
          </span>
        </div>
        <div className="h-56" role="img" aria-label={t("Günlük çağrı grafiği: hatasız ve hatalı görüşmeler")}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={daily} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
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
                tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                allowDecimals={false}
              />
              <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ fill: "var(--muted)", opacity: 0.4 }} />
              <Bar
                dataKey="ok"
                name={t("Hatasız")}
                stackId="c"
                fill="var(--chart-1)"
                stroke="var(--card)"
                strokeWidth={2}
                maxBarSize={28}
                isAnimationActive={false}
              />
              <Bar
                dataKey="errored"
                name={t("Hatalı")}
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
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title={t("Konuşma ölçüleri")} id="calls-speech">
          <ul className="flex flex-col gap-3">
            <Meter
              count={false}
              label={t("Kullanıcı konuştu")}
              value={stats.talk_user_pct ?? 0}
              total={1}
              tone="bg-primary"
            />
            <Meter
              count={false}
              label={t("Asistan konuştu")}
              value={stats.talk_bot_pct ?? 0}
              total={1}
              tone="bg-voice"
            />
            <Meter
              count={false}
              label={t("Sessizlik")}
              value={stats.silence_pct ?? 0}
              total={1}
              tone="bg-muted-foreground/50"
            />
          </ul>
          <dl className="grid grid-cols-2 gap-3 border-t pt-3 text-[13px]">
            <div>
              <dt className="text-muted-foreground">{t("Görüşme başına araya girme")}</dt>
              <dd className="font-medium tabular-nums">{one(stats.avg_interruptions)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">{t("Bitiş nedeni")}</dt>
              <dd className="flex flex-col">
                {Object.entries(stats.end_reasons).map(([k, n]) => (
                  <span key={k} className="tabular-nums">
                    {t(END_REASONS[k] ?? k)}: {percent(reasons ? n / reasons : 0)}
                  </span>
                ))}
              </dd>
            </div>
          </dl>
          {stats.talk_user_pct == null && (
            <p className="text-xs text-muted-foreground">{t("Konuşma süreleri yeni görüşmelerden ölçülür.")}</p>
          )}
        </Panel>

        <Panel title={t("Kullanıcının tonu")} id="calls-sentiment">
          {moods === 0 ? (
            <p className="text-[13px] text-muted-foreground">{t("Analiz edilen görüşme yok.")}</p>
          ) : (
            <ul className="flex flex-col gap-3">
              <Meter
                label={t(SENTIMENTS.olumlu)}
                value={stats.sentiments.olumlu ?? 0}
                total={moods}
                tone="bg-success"
              />
              <Meter
                label={t(SENTIMENTS.notr)}
                value={stats.sentiments.notr ?? 0}
                total={moods}
                tone="bg-muted-foreground/50"
              />
              <Meter
                label={t(SENTIMENTS.olumsuz)}
                value={stats.sentiments.olumsuz ?? 0}
                total={moods}
                tone="bg-destructive"
              />
            </ul>
          )}
        </Panel>

        <Panel title={t("En sık konular")} id="calls-topics">
          {stats.topics.length === 0 ? (
            <p className="text-[13px] text-muted-foreground">{t("Analiz edilen görüşme yok.")}</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {stats.topics.map(([topic, n]) => (
                <Meter key={topic} label={topic} value={n} total={stats.analyzed || n} tone="bg-primary" />
              ))}
            </ul>
          )}
        </Panel>

        <Panel title={t("Kontrol listesi uyumu")} id="calls-checks">
          {stats.checks.length === 0 ? (
            <p className="text-[13px] text-muted-foreground">
              {t("Asistanın ses kanalı ayarlarına kalite kontrol listesi eklenince madde madde uyum burada görünür.")}
            </p>
          ) : (
            <ul className="flex flex-col gap-3">
              {stats.checks.map((c) => {
                const judged = c.met + c.failed
                return (
                  <li key={c.item} className="flex flex-col gap-1">
                    <div className="flex items-baseline justify-between gap-3 text-[13px]">
                      <span className="min-w-0 break-words">{c.item}</span>
                      <span className="shrink-0 font-medium tabular-nums">
                        {percent(judged ? c.met / judged : null)}
                      </span>
                    </div>
                    <div className="flex h-1.5 gap-0.5 overflow-hidden rounded-full bg-muted" aria-hidden>
                      <div className="bg-success" style={{ flexGrow: c.met }} />
                      <div className="bg-destructive" style={{ flexGrow: c.failed }} />
                      <div className="bg-muted-foreground/30" style={{ flexGrow: c.not_applicable }} />
                    </div>
                    <span className="text-xs text-muted-foreground tabular-nums">
                      {t(CHECK_RESULTS.uydu)} {c.met} · {t(CHECK_RESULTS.uymadi)} {c.failed} ·{" "}
                      {t(CHECK_RESULTS.gecersiz)} {c.not_applicable}
                    </span>
                  </li>
                )
              })}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  )
}
