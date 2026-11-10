import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { CallsList } from "@/features/analytics/components/calls-list"
import { CallsSummary } from "@/features/analytics/components/calls-summary"
import { RangeTabs } from "@/features/analytics/components/range-tabs"
import { useCallStats } from "@/features/analytics/hooks/use-calls"
import { RANGES, rangeFor, type RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"

const searchSchema = z.object({
  range: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  assistant: z.string().max(80).optional().catch(undefined),
  reason: z.enum(["client_left", "silence", "max_duration", "error"]).optional().catch(undefined),
  sentiment: z.enum(["olumlu", "notr", "olumsuz"]).optional().catch(undefined),
  errors: z.boolean().optional().catch(undefined),
  page: z.number().int().min(0).max(4000).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/analytics_/calls/")({
  validateSearch: searchSchema,
  component: CallsPage,
})

/** Analitik › Sesli görüşmeler (SES S6b): özet, eğilim, görüşme listesi; süzgeç adreste (paylaşılabilir). Kurum
 * yöneticisine. Görüşmenin yazısı denetim için saklanır (kurum kısıtı kadar), ses saklanmaz. */
function CallsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Sesli görüşmeler"))
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const assistants = useAssistants()
  const range = search.range ?? "30d"
  const { start, end } = rangeFor(range)
  const stats = useCallStats(start, end, search.assistant, canManage)
  const header = (
    <PageHeader
      title={t("Sesli görüşmeler")}
      description={t(
        "Sanal temsilcinin sesli görüşmeleri: çağrı sayısı, süre, hata, kalite; her görüşmenin yazısı ve analizi."
      )}
      actions={
        canManage ? (
          <div className="flex flex-wrap items-center gap-2">
            <Button asChild variant="ghost" size="sm">
              <Link to="/analytics">
                <ArrowLeftIcon aria-hidden /> {t("Analitik")}
              </Link>
            </Button>
            <RangeTabs
              value={range}
              onChange={(range) =>
                void navigate({ search: (cur) => ({ ...cur, range, page: undefined }), replace: true })
              }
            />
          </div>
        ) : undefined
      }
    />
  )
  if (!canManage) {
    return (
      <>
        {header}
        <EmptyState description={t("Sesli görüşmeleri kurum yöneticileri görür.")} />
      </>
    )
  }
  const options = (assistants.data ?? [])
    .filter((a) => a.definition.voice || a.slug === search.assistant)
    .map((a) => ({ slug: a.slug, name: a.name }))
  return (
    <div className="flex flex-col gap-6">
      {header}
      {stats.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : stats.isError ? (
        <ErrorState error={stats.error} onRetry={() => stats.refetch()} />
      ) : (
        stats.data.calls > 0 && <CallsSummary stats={stats.data} />
      )}
      <CallsList
        filters={{
          start,
          end,
          assistant: search.assistant,
          end_reason: search.reason,
          sentiment: search.sentiment,
          errors: search.errors,
          page: search.page,
        }}
        assistants={options}
        onFilters={(next) =>
          void navigate({
            search: (cur) => ({
              ...cur,
              ...("assistant" in next ? { assistant: next.assistant } : {}),
              ...("end_reason" in next ? { reason: next.end_reason as typeof cur.reason } : {}),
              ...("sentiment" in next ? { sentiment: next.sentiment as typeof cur.sentiment } : {}),
              ...("errors" in next ? { errors: next.errors } : {}),
              ...("page" in next ? { page: next.page || undefined } : {}),
            }),
            replace: true,
          })
        }
      />
    </div>
  )
}
