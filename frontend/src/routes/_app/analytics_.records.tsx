import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon, DownloadIcon, ListIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { EntityExplorer } from "@/features/analytics/components/entity-explorer"
import { download } from "@/features/analytics/components/format"
import { usageCsv } from "@/features/analytics/csv"
import { HealthHeatmap } from "@/features/analytics/components/health-heatmap"
import { RangeTabs } from "@/features/analytics/components/range-tabs"
import { UsersPanel } from "@/features/analytics/components/users-panel"
import { ValuePanel } from "@/features/analytics/components/value-panel"
import { useAssistantHealth } from "@/features/analytics/hooks/use-assistant-health"
import { useUsage } from "@/features/analytics/hooks/use-usage"
import { RANGES, rangeFor, type RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

const searchSchema = z.object({
  range: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  tab: z.enum(["assistants", "keys", "models"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/analytics_/records")({
  validateSearch: searchSchema,
  component: RecordsPage,
})

/** Analitik › Kayıtlar (yeniden tasarım, seviye 3): genel bakıştan taşınan satır satır tablolar — asistan / anahtar /
 * model kırılımı, kişiler, tahmini değer raporu, asistan sağlığı ayrıntısı; koşu izine bağlantı. Kurum yöneticisine. */
function RecordsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Kayıtlar"))
  const me = useMe()
  const canManage = can(me, "analytics.view")
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const range = search.range ?? "30d"
  const usage = useUsage(range, canManage)
  const health = useAssistantHealth(range, canManage)
  const { start, end } = rangeFor(range)
  const go = (next: Partial<z.infer<typeof searchSchema>>) =>
    void navigate({ search: (cur) => ({ ...cur, ...next }), replace: true, resetScroll: false })
  const openAssistant = (assistant: string) => void navigate({ to: "/analytics", search: { range, assistant } })
  const header = (
    <PageHeader
      title={t("Kayıtlar")}
      description={t(
        "Satır satır kullanım: asistan, anahtar ve model kırılımı, kişiler, değer raporu, sağlık ayrıntısı."
      )}
      actions={
        canManage ? (
          <div className="flex flex-wrap items-center gap-2">
            <Button asChild variant="ghost" size="sm">
              <Link to="/analytics" search={{ range }}>
                <ArrowLeftIcon aria-hidden /> {t("Genel bakış")}
              </Link>
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link to="/analytics/runs" search={{ range }}>
                <ListIcon aria-hidden /> {t("Koşular")}
              </Link>
            </Button>
            {usage.data && (
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  usage.data &&
                  download(`hisar-kullanim-${usage.data.start}-${usage.data.end}.csv`, usageCsv(usage.data))
                }
              >
                <DownloadIcon aria-hidden /> {t("CSV olarak indir")}
              </Button>
            )}
            <RangeTabs value={range} onChange={(range) => go({ range })} />
          </div>
        ) : undefined
      }
    />
  )
  if (!canManage) {
    return (
      <>
        {header}
        <EmptyState description={t("Kullanım ve harcama bilgisini kurum yöneticileri görür.")} />
      </>
    )
  }
  return (
    <div className="flex flex-col gap-6">
      {header}
      {usage.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : usage.isError ? (
        <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
      ) : (
        <EntityExplorer
          assistants={usage.data.by_assistant}
          keys={usage.data.by_key}
          models={usage.data.by_model}
          daily={usage.data.daily}
          tab={search.tab ?? "assistants"}
          onTab={(tab) => go({ tab })}
          onAssistant={openAssistant}
        />
      )}
      <UsersPanel range={range} />
      <ValuePanel range={range} />
      {health.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : health.isError ? (
        <ErrorState error={health.error} onRetry={() => health.refetch()} />
      ) : (
        <AssistantHealthPanel
          report={health.data}
          overview={
            <section className="rounded-xl border bg-card p-5 shadow-xs">
              <HealthHeatmap
                start={start}
                end={end}
                rows={health.data.assistants.map((a) => ({ slug: a.slug, name: a.name }))}
                daily={health.data.daily}
                onSelect={openAssistant}
              />
            </section>
          }
        />
      )}
    </div>
  )
}
