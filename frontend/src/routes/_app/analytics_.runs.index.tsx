import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { AnalyticsNav } from "@/features/analytics/components/analytics-nav"
import { RangeTabs } from "@/features/analytics/components/range-tabs"
import { RunsList } from "@/features/analytics/components/runs-list"
import { RANGES, rangeFor, type RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

const searchSchema = z.object({
  range: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  assistant: z.string().max(80).optional().catch(undefined),
  channel: z.string().max(20).optional().catch(undefined),
  outcome: z.string().max(20).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/analytics_/runs/")({
  validateSearch: searchSchema,
  component: RunsPage,
})

const BUILTIN = [
  { slug: "general-assistant", key: "Genel asistan" },
  { slug: "document-assistant", key: "Doküman asistanı" },
] as const

/** Koşu izi (ADR-050): asistan koşuları ve süzgeçler; süzgeç adreste (paylaşılabilir). Kurum yöneticisine. */
function RunsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Koşular"))
  const me = useMe()
  const canManage = can(me, "analytics.view")
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const assistants = useAssistants()
  const range = search.range ?? "7d"
  const { start, end } = rangeFor(range)
  const header = (
    <PageHeader
      title={t("Koşular")}
      description={t("Her asistan çalışmasının adımları, süreleri ve sonucu. Soru ve cevap içeriği burada yer almaz.")}
      actions={
        canManage ? (
          <div className="flex flex-wrap items-center gap-2">
            <AnalyticsNav current="runs" range={range} assistant={search.assistant} />
            <RangeTabs
              value={range}
              onChange={(range) => void navigate({ search: (cur) => ({ ...cur, range }), replace: true })}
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
        <EmptyState description={t("Koşu ayrıntısını kurum yöneticileri görür.")} />
      </>
    )
  }
  const options = [
    ...BUILTIN.map((b) => ({ slug: b.slug, name: t(b.key) })),
    ...(assistants.data ?? []).map((a) => ({ slug: a.slug, name: a.name })),
  ]
  return (
    <div className="flex flex-col gap-6">
      {header}
      <RunsList
        filters={{ start, end, assistant: search.assistant, channel: search.channel, finish: search.outcome }}
        assistants={options}
        onFilters={(next) =>
          void navigate({
            search: (cur) => ({
              ...cur,
              ...("assistant" in next ? { assistant: next.assistant } : {}),
              ...("channel" in next ? { channel: next.channel } : {}),
              ...("finish" in next ? { outcome: next.finish } : {}),
            }),
            replace: true,
          })
        }
      />
    </div>
  )
}
