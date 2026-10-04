import { useState } from "react"
import { createFileRoute } from "@tanstack/react-router"
import { CoinsIcon, DownloadIcon, MessagesSquareIcon, SparklesIcon, TriangleAlertIcon } from "lucide-react"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { ActivityHeatmap } from "@/features/usage/components/activity-heatmap"
import { ModelStackChart } from "@/features/usage/components/model-stack-chart"
import { RangeTabs } from "@/features/usage/components/range-tabs"
import { StatCard } from "@/features/usage/components/stat-card"
import { UsageBreakdown } from "@/features/usage/components/usage-breakdown"
import { UsageTrendChart } from "@/features/usage/components/usage-trend-chart"
import { usageCsv } from "@/features/usage/csv"
import { useUsage } from "@/features/usage/hooks/use-usage"
import { formatCompact, percentChange } from "@/features/usage/metrics"
import type { RangeKey } from "@/features/usage/range"
import { formatSpend } from "@/lib/format"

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
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const [range, setRange] = useState<RangeKey>("90g")
  const usage = useUsage(range, canManage)
  if (!canManage) {
    return (
      <>
        <PageHeader title="Analitik" />
        <EmptyState description="Kullanım ve harcama bilgisini kurum yöneticileri görür." />
      </>
    )
  }
  const u = usage.data
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Analitik"
        description="Kurumunun yapay zekâ kullanımı: istekler, token, modeller, asistanlar ve anahtarlar."
        actions={
          <>
            <RangeTabs value={range} onChange={setRange} />
            <Button
              variant="outline"
              size="icon"
              aria-label="CSV olarak indir"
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
              label="İstek"
              icon={MessagesSquareIcon}
              value={formatCompact(u!.totals.requests)}
              change={percentChange(u!.totals.requests, u!.previous.requests)}
            />
            <StatCard
              label="Token"
              icon={SparklesIcon}
              value={formatCompact(u!.totals.tokens)}
              change={percentChange(u!.totals.tokens, u!.previous.tokens)}
              hint={`${formatCompact(u!.totals.prompt_tokens)} girdi · ${formatCompact(u!.totals.completion_tokens)} çıktı`}
            />
            <StatCard
              label="Harcama"
              icon={CoinsIcon}
              value={formatSpend(u!.totals.spend)}
              change={percentChange(u!.totals.spend, u!.previous.spend)}
            />
            <StatCard
              label="Hatalı istek"
              icon={TriangleAlertIcon}
              value={formatCompact(u!.totals.failed)}
              hint={
                u!.totals.requests
                  ? `%${((u!.totals.failed / u!.totals.requests) * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} hata oranı`
                  : undefined
              }
            />
          </div>
          <ActivityHeatmap daily={u!.daily} />
          <div className="grid gap-4 xl:grid-cols-2">
            <ModelStackChart daily={u!.daily} />
            <UsageTrendChart daily={u!.daily} title="Günlük" />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <UsageBreakdown title="Asistanlar" items={u!.by_assistant} empty="Bu dönemde asistan çağrısı yok." />
            <UsageBreakdown title="API anahtarları" items={u!.by_key} empty="Bu dönemde anahtar kullanımı yok." />
            <UsageBreakdown title="Modeller" items={u!.by_model} empty="Bu dönemde model çağrısı yok." />
          </div>
        </>
      )}
    </div>
  )
}
