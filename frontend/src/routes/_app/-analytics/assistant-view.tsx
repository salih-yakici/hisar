/** Analitik › asistan görünümü: kullanım, sağlık, kalite, memnuniyet, soru konuları. */
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { ClockIcon, CoinsIcon, MessageSquareIcon, MessagesSquareIcon, SearchXIcon, SmileIcon } from "lucide-react"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { TrendPanel } from "@/components/shared/trend-panel"
import { Button } from "@/components/ui/button"
import { QualityRing } from "@/features/analytics/components/quality-ring"
import { QualityVsFeedbackChart } from "@/features/analytics/components/quality-vs-feedback-chart"
import { QuestionTopics } from "@/features/analytics/components/question-topics"
import { MissingKnowledge, Satisfaction } from "@/features/assistants/components/satisfaction"
import { useAssistantUsage } from "@/features/assistants/hooks/use-assistants"
import { QuestionInsightsToggle } from "@/features/tenant/components/question-insights-toggle"
import { useQuestionInsights } from "@/features/tenant/hooks/use-tenant"
import { HealthHeatmap } from "@/features/analytics/components/health-heatmap"
import { StatCard } from "@/features/analytics/components/stat-card"
import { formatCompact } from "@/features/analytics/metrics"
import { rangeFor } from "@/features/analytics/range"
import type { RangeKey } from "@/features/analytics/range"
import { useFormatSpend } from "@/lib/currency"
import { pct, seconds } from "@/features/analytics/components/format"

export function AssistantView({
  slug,
  range,
  assistantId,
  avatar,
  isOwner,
}: {
  slug: string
  range: RangeKey
  assistantId?: string
  avatar: string | null
  isOwner: boolean
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const { start, end } = rangeFor(range)
  const insights = useAssistantUsage(slug, start, end)
  const questionSetting = useQuestionInsights()
  if (insights.isPending) return <LoadingSkeleton rows={6} />
  if (insights.isError) return <ErrorState error={insights.error} onRetry={() => insights.refetch()} />
  const d = insights.data
  const h = d.health
  const { up, down } = d.satisfaction
  const healthByDay = new Map(d.health_daily.map((x) => [x.day, x]))
  const rows = d.daily.map((day) => {
    const hd = healthByDay.get(day.day)
    const errors = hd?.errors ?? 0
    const notFound = hd?.not_found ?? 0
    return {
      day: day.day,
      requests: day.metrics.requests,
      spend: day.metrics.spend,
      answered: Math.max(0, (hd?.runs ?? 0) - errors - notFound),
      not_found: notFound,
      errors,
    }
  })
  const chatTarget = d.builtin ? (slug === "general-assistant" ? "general" : undefined) : (assistantId ?? undefined)
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <AssistantAvatar avatar={avatar} seed={slug} name={d.name} assistantId={assistantId} size="lg" />
          <h2 className="truncate text-xl font-semibold">{d.name}</h2>
          <StatusBadge tone="neutral">{d.builtin ? t("Yerleşik") : t("Kurum asistanı")}</StatusBadge>
        </div>
        <div className="flex gap-2">
          {chatTarget && (
            <Button asChild variant="outline" size="sm">
              <Link to="/chat" search={{ assistant: chatTarget }}>
                <MessageSquareIcon aria-hidden /> {t("Sohbette dene")}
              </Link>
            </Button>
          )}
          {assistantId && (
            <Button asChild variant="outline" size="sm">
              <Link to="/assistants/$assistantId" params={{ assistantId }}>
                {t("Asistanı düzenle")}
              </Link>
            </Button>
          )}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
        <StatCard label={t("İstek")} icon={MessagesSquareIcon} value={formatCompact(d.totals.requests)} />
        <StatCard label={t("Harcama")} icon={CoinsIcon} value={formatSpend(d.totals.spend)} />
        <StatCard
          label={t("Ortalama süre")}
          icon={ClockIcon}
          value={h ? t("{{n}} sn", { n: seconds(h.avg_ms) }) : "—"}
          hint={h ? t("En yavaş %5: {{n}} sn", { n: seconds(h.p95_ms) }) : undefined}
        />
        <StatCard
          label={t("Bulamadım")}
          icon={SearchXIcon}
          value={h ? pct(h.not_found, h.runs) : "—"}
          hint={h ? t("Hata {{rate}}", { rate: pct(h.errors, h.runs) }) : undefined}
        />
        <StatCard
          label={t("Memnuniyet")}
          icon={SmileIcon}
          value={up + down ? pct(up, up + down) : "—"}
          hint={t("{{up}} beğeni · {{down}} beğenmeme", { up, down })}
        />
      </div>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <QualityRing
          evals={d.evals}
          empty={
            d.builtin ? (
              t("Yerleşik asistanın değerlendirme seti yok; kaliteyi kullanıcı geri bildirimiyle izle.")
            ) : (
              <span className="flex flex-col items-start gap-2">
                {t("Henüz ölçülmedi. Bir soru seti oluşturup değerlendirmeyi çalıştır.")}
                {assistantId && (
                  <Button asChild size="sm" variant="outline">
                    <Link to="/assistants/$assistantId" params={{ assistantId }} search={{ step: "try" }}>
                      {t("Değerlendirmeyi çalıştır")}
                    </Link>
                  </Button>
                )}
              </span>
            )
          }
        />
        <QualityVsFeedbackChart insights={d} />
      </div>
      <TrendPanel
        title={t("Trend")}
        rows={rows}
        metrics={[
          {
            value: "requests",
            label: t("İstek"),
            series: [{ key: "requests", label: t("İstek"), color: "var(--chart-1)" }],
          },
          {
            value: "health",
            label: t("Sonuç"),
            series: [
              { key: "answered", label: t("Cevaplandı"), color: "var(--success)", stack: "h" },
              { key: "not_found", label: t("Bulamadım"), color: "var(--warning)", stack: "h" },
              { key: "errors", label: t("Hata"), color: "var(--destructive)", stack: "h" },
            ],
          },
          {
            value: "spend",
            label: t("Harcama"),
            series: [{ key: "spend", label: t("Harcama"), color: "var(--chart-4)" }],
            format: (v) => formatSpend(v),
          },
        ]}
      />
      <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <h2 className="text-base font-semibold">{t("Günlük sağlık")}</h2>
        <HealthHeatmap start={start} end={end} rows={[{ slug: d.slug, name: d.name }]} daily={d.health_daily} />
      </section>
      <div className="grid gap-4 xl:grid-cols-2">
        <Satisfaction
          insights={d}
          candidates={
            assistantId ? (
              <Button asChild variant="outline" size="sm">
                <Link
                  to="/assistants/$assistantId"
                  params={{ assistantId }}
                  search={{ step: "try", tab: "candidates" }}
                >
                  {t("Adaylara bak")}
                </Link>
              </Button>
            ) : undefined
          }
        />
        <MissingKnowledge
          insights={d}
          upload={
            <Button asChild variant="outline" size="sm">
              <Link to="/collections">{t("Doküman yükle")}</Link>
            </Button>
          }
        />
      </div>
      {!d.builtin && (
        <QuestionTopics
          insights={d}
          minPeople={questionSetting.data?.min_people ?? 5}
          enable={<QuestionInsightsToggle isOwner={isOwner} />}
        />
      )}
      <AssistantHealthPanel
        report={{
          start: d.start,
          end: d.end,
          retention_days: d.retention_days,
          assistants: h ? [h] : [],
          guard_blocks: d.guard_blocks,
          connections: d.connections,
          recent_errors: d.recent_errors,
          daily: d.health_daily,
          pending_candidates: d.satisfaction.pending_candidates,
          reliability: d.reliability,
        }}
      />
    </>
  )
}
