import { useState } from "react"
import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { CoinsIcon, DownloadIcon, MessagesSquareIcon, SparklesIcon, TriangleAlertIcon } from "lucide-react"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { ProgressMeter } from "@/components/shared/progress-meter"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { ActivityHeatmap } from "@/features/usage/components/activity-heatmap"
import { AssistantHealthPanel } from "@/features/usage/components/assistant-health"
import { ModelStackChart } from "@/features/usage/components/model-stack-chart"
import { RangeTabs } from "@/features/usage/components/range-tabs"
import { StatCard } from "@/features/usage/components/stat-card"
import { UsageBreakdown } from "@/features/usage/components/usage-breakdown"
import { UsageTrendChart } from "@/features/usage/components/usage-trend-chart"
import { usageCsv } from "@/features/usage/csv"
import { useAssistantHealth } from "@/features/usage/hooks/use-assistant-health"
import { useUsage } from "@/features/usage/hooks/use-usage"
import { formatCompact, percentChange } from "@/features/usage/metrics"
import type { RangeKey } from "@/features/usage/range"
import { numberFormat } from "@/lib/format"
import { useFormatSpend } from "@/lib/currency"

export const Route = createFileRoute("/_app/analitik")({
  component: AnalyticsPage,
})

function download(name: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }))
  const a = Object.assign(document.createElement("a"), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}

function AnalyticsPage() {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const [range, setRange] = useState<RangeKey>("90g")
  const usage = useUsage(range, canManage)
  const health = useAssistantHealth(range, canManage)
  if (!canManage) {
    return (
      <>
        <PageHeader title={t("Analitik")} />
        <EmptyState description={t("Kullanım ve harcama bilgisini kurum yöneticileri görür.")} />
      </>
    )
  }
  const u = usage.data
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Analitik")}
        description={t("Kurumunun yapay zekâ kullanımı: istekler, token, modeller, asistanlar ve anahtarlar.")}
        actions={
          <>
            <RangeTabs value={range} onChange={setRange} />
            <Button
              variant="outline"
              size="icon"
              aria-label={t("CSV olarak indir")}
              disabled={!u}
              onClick={() => u && download(`hisar-kullanim-${u.start}-${u.end}.csv`, usageCsv(u))}
            >
              <DownloadIcon aria-hidden />
            </Button>
          </>
        }
      />
      {usage.isPending ? (
        <LoadingSkeleton rows={6} />
      ) : usage.isError ? (
        <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <StatCard
              label={t("İstek")}
              icon={MessagesSquareIcon}
              value={formatCompact(u!.totals.requests)}
              change={percentChange(u!.totals.requests, u!.previous.requests)}
            />
            <StatCard
              label={t("Token")}
              icon={SparklesIcon}
              value={formatCompact(u!.totals.tokens)}
              change={percentChange(u!.totals.tokens, u!.previous.tokens)}
              hint={t("{{input}} girdi · {{output}} çıktı", {
                input: formatCompact(u!.totals.prompt_tokens),
                output: formatCompact(u!.totals.completion_tokens),
              })}
            />
            <StatCard
              label={t("Harcama")}
              icon={CoinsIcon}
              value={formatSpend(u!.totals.spend)}
              change={percentChange(u!.totals.spend, u!.previous.spend)}
              hint={
                u!.monthly_budget == null
                  ? t("Bu ay {{spent}} · aylık bütçe sınırsız", { spent: formatSpend(u!.month_spend) })
                  : t("Bu ay {{spent}} / {{budget}}", {
                      spent: formatSpend(u!.month_spend),
                      budget: formatSpend(u!.monthly_budget),
                    })
              }
            />
            <StatCard
              label={t("Hatalı istek")}
              icon={TriangleAlertIcon}
              value={formatCompact(u!.totals.failed)}
              hint={
                u!.totals.requests
                  ? t("{{rate}} hata oranı", {
                      rate: numberFormat({ style: "percent", maximumFractionDigits: 1 }).format(
                        u!.totals.failed / u!.totals.requests
                      ),
                    })
                  : undefined
              }
            />
          </div>
          {u!.monthly_budget != null && u!.monthly_budget > 0 && (
            <div className="rounded-xl border bg-card p-4 shadow-xs sm:p-5">
              <ProgressMeter
                label={t("Aylık bütçe")}
                value={u!.month_spend}
                max={u!.monthly_budget}
                tone={
                  u!.month_spend >= u!.monthly_budget * 0.9
                    ? "danger"
                    : u!.month_spend >= u!.monthly_budget * 0.7
                      ? "warning"
                      : "primary"
                }
                detail={t("{{spent}} / {{budget}} · ayın 1'inde yenilenir", {
                  spent: formatSpend(u!.month_spend),
                  budget: formatSpend(u!.monthly_budget),
                })}
              />
            </div>
          )}
          <ActivityHeatmap daily={u!.daily} />
          <div className="grid gap-4 xl:grid-cols-2">
            <ModelStackChart daily={u!.daily} />
            <UsageTrendChart daily={u!.daily} title={t("Günlük")} />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <UsageBreakdown
              title={t("Asistanlar")}
              items={u!.by_assistant}
              empty={t("Bu dönemde asistan çağrısı yok.")}
            />
            <UsageBreakdown
              title={t("API anahtarları")}
              items={u!.by_key}
              empty={t("Bu dönemde anahtar kullanımı yok.")}
            />
            <UsageBreakdown title={t("Modeller")} items={u!.by_model} empty={t("Bu dönemde model çağrısı yok.")} />
          </div>
        </>
      )}
      {health.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : health.isError ? (
        <ErrorState error={health.error} onRetry={() => health.refetch()} />
      ) : (
        <AssistantHealthPanel report={health.data} />
      )}
    </div>
  )
}
