import { useState } from "react"
import { Link, createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { ClockIcon, CoinsIcon, MessagesSquareIcon, SearchXIcon } from "lucide-react"

import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { QualityScores } from "@/features/assistants/components/quality-scores"
import { QuestionTopics } from "@/features/assistants/components/question-topics"
import { MissingKnowledge, Satisfaction } from "@/features/assistants/components/satisfaction"
import { useAssistantInsights } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { QuestionInsightsToggle } from "@/features/tenant/components/question-insights-toggle"
import { useQuestionInsights } from "@/features/tenant/hooks/use-tenant"
import { RangeTabs } from "@/features/usage/components/range-tabs"
import { StatCard } from "@/features/usage/components/stat-card"
import { UsageTrendChart } from "@/features/usage/components/usage-trend-chart"
import { rangeFor, type RangeKey } from "@/features/usage/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { useFormatSpend } from "@/lib/currency"
import { formatCompact, numberFormat } from "@/lib/format"

export const Route = createFileRoute("/_app/asistanlar/$assistantId_/istatistik")({ component: InsightsPage })

/**
 * Asistan istatistiği (kurum sahibi / yöneticisi): kullanım, kalite skoru, memnuniyet, eksik bilgi, sağlık ve en çok
 * sorulan konular.
 * Üye görmez; çalışanların tek tek soruları hiçbir yerde gösterilmez (ADR-033).
 */
function InsightsPage() {
  const { t } = useTranslation()
  const { assistantId } = Route.useParams()
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const [range, setRange] = useState<RangeKey>("30g")
  const { start, end } = rangeFor(range)
  const insights = useAssistantInsights(assistantId, start, end, canManage)
  const questionSetting = useQuestionInsights(canManage)
  const formatSpend = useFormatSpend()
  useDocumentTitle(insights.data ? t("{{name}} · istatistik", { name: insights.data.name }) : t("Asistan istatistiği"))
  if (!canManage) {
    return <EmptyState description={t("Asistan istatistiğini kurum yöneticileri görür.")} />
  }
  if (insights.isPending) return <LoadingSkeleton rows={6} />
  if (insights.isError) return <ErrorState error={insights.error} onRetry={() => void insights.refetch()} />
  const d = insights.data
  const h = d.health
  const pct = (part: number, whole: number) =>
    whole ? numberFormat({ style: "percent", maximumFractionDigits: 1 }).format(part / whole) : "—"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={d.name}
        description={t("Kullanım, kalite, sağlık ve en çok sorulan konular.")}
        actions={
          <>
            <RangeTabs value={range} onChange={setRange} />
            <Button asChild variant="outline">
              <Link to="/asistanlar/$assistantId" params={{ assistantId }}>
                {t("Düzenle")}
              </Link>
            </Button>
          </>
        }
      />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard label={t("İstek")} icon={MessagesSquareIcon} value={formatCompact(d.totals.requests)} />
        <StatCard label={t("Harcama")} icon={CoinsIcon} value={formatSpend(d.totals.spend)} />
        <StatCard
          label={t("Ortalama süre")}
          icon={ClockIcon}
          value={h ? t("{{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(h.avg_ms / 1000) }) : "—"}
          hint={
            h
              ? t("En yavaş %5: {{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(h.p95_ms / 1000) })
              : undefined
          }
        />
        <StatCard
          label={t("Bulamadım")}
          icon={SearchXIcon}
          value={h ? pct(h.not_found, h.runs) : "—"}
          hint={h ? t("Hata {{rate}}", { rate: pct(h.errors, h.runs) }) : undefined}
        />
      </div>
      <div className="grid gap-4 xl:grid-cols-[2fr_1fr]">
        <UsageTrendChart daily={d.daily} title={t("Günlük")} />
        <QualityScores
          evals={d.evals}
          action={
            <Button asChild variant="ghost" size="sm">
              <Link to="/asistanlar/$assistantId" params={{ assistantId }} search={{ adim: "dene" }}>
                {t("Değerlendir")}
              </Link>
            </Button>
          }
        />
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <Satisfaction
          insights={d}
          candidates={
            <Button asChild variant="outline" size="sm">
              <Link to="/asistanlar/$assistantId" params={{ assistantId }} search={{ adim: "dene", sekme: "adaylar" }}>
                {t("Adaylara bak")}
              </Link>
            </Button>
          }
        />
        <MissingKnowledge
          insights={d}
          upload={
            <Button asChild variant="outline" size="sm">
              <Link to="/koleksiyonlar">{t("Doküman yükle")}</Link>
            </Button>
          }
        />
      </div>
      <QuestionTopics
        insights={d}
        minPeople={questionSetting.data?.min_people ?? 5}
        enable={<QuestionInsightsToggle isOwner={me.role === "owner"} />}
      />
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
        }}
      />
    </div>
  )
}
