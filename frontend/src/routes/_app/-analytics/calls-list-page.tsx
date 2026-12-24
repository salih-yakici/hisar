import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { CHECK_RESULTS, END_REASONS, SENTIMENTS, percent } from "@/features/analytics/calls"
import { CallDetail } from "@/features/analytics/components/call-detail"
import { CallsList } from "@/features/analytics/components/calls-list"
import { ChartCard } from "@/features/analytics/components/kit/chart-card"
import { DrillHeader, type FilterChip } from "@/features/analytics/components/kit/drill-header"
import { RankBars } from "@/features/analytics/components/kit/rank-bars"
import { useCall, useCallStats } from "@/features/analytics/hooks/use-calls"
import { RANGES, rangeFor, DEFAULT_RANGE, rangeSearch } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import {
  pathsVoiceCallsGetParametersQueryCheck_resultAnyOf0Values,
  pathsVoiceCallsGetParametersQueryEnd_reasonAnyOf0Values,
  pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values,
} from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { oneOf } from "@/lib/lookup"
import { formatNumber } from "@/lib/format"
import { can } from "@/lib/permissions"
import { BUILTIN_ASSISTANTS } from "@/lib/builtin-assistants"
import { getRouteApi } from "@tanstack/react-router"

const route = getRouteApi("/_app/analytics_/calls/list")

const REASONS = nonNullValues(pathsVoiceCallsGetParametersQueryEnd_reasonAnyOf0Values)
const MOODS = nonNullValues(pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values)
/** Liste süzgecinden adrese: değer kümesinde değilse süzgeç kalkar. */
const reasonOf = (v: string | undefined) => (oneOf(REASONS, v) ? v : undefined)
const sentimentOf = (v: string | undefined) => (oneOf(MOODS, v) ? v : undefined)

export const searchSchema = z.object({
  range: rangeSearch,
  assistant: z.string().max(80).optional().catch(undefined),
  reason: z.enum(REASONS).optional().catch(undefined),
  sentiment: z.enum(MOODS).optional().catch(undefined),
  errors: z.boolean().optional().catch(undefined),
  check: z.string().max(200).optional().catch(undefined),
  check_result: z
    .enum(nonNullValues(pathsVoiceCallsGetParametersQueryCheck_resultAnyOf0Values))
    .optional()
    .catch(undefined),
  page: z.number().int().min(0).max(4000).optional().catch(undefined),
  call: z.string().uuid().optional().catch(undefined),
})

/** Sesli görüşmeler › kayıtlar (yeniden tasarım, seviye 2–3): grafikten gelen süzgeç (kontrol maddesi ve sonucu,
 * hatalılar, ton, bitiş nedeni) çip olarak; madde süzgecinde o görüşmelerin konu kırılımı; solda liste, sağda seçilen
 * görüşmenin transkripti ve analizi (açmak denetim kaydına yazılır). Kurum yöneticisine. */
export function CallsListPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Görüşmeler"))
  const me = useMe()
  const canManage = can(me, "voice.calls.view")
  const search = route.useSearch()
  const navigate = route.useNavigate()
  const assistants = useAssistants()
  const range = search.range ?? DEFAULT_RANGE
  const { start, end } = rangeFor(range)
  const stats = useCallStats(
    start,
    end,
    search.assistant,
    canManage && !!search.check,
    search.check,
    search.check_result
  )
  const set = (next: Partial<z.infer<typeof searchSchema>>) =>
    void navigate({ search: (cur) => ({ ...cur, ...next }), replace: true, resetScroll: false })
  if (!canManage) {
    return (
      <>
        <PageHeader title={t("Görüşmeler")} />
        <EmptyState description={t("Sesli görüşmeleri kurum yöneticileri görür.")} />
      </>
    )
  }
  // Yerleşik asistanlar da (genel sohbette sesli görüşme, GSA): ham ad yerine okunur ad
  const names = [
    ...BUILTIN_ASSISTANTS.map((b) => ({ slug: b.slug, name: t(b.key) })),
    ...(assistants.data ?? []).map((a) => ({ slug: a.slug, name: a.name })),
  ]
  const chips: FilterChip[] = [
    ...(search.check
      ? [
          {
            key: "check",
            label: `${search.check}${search.check_result ? ` · ${t(CHECK_RESULTS[search.check_result])}` : ""}`,
            onRemove: () => set({ check: undefined, check_result: undefined, page: undefined, call: undefined }),
          },
        ]
      : []),
    ...(search.errors
      ? [{ key: "errors", label: t("Yalnızca hatalılar"), onRemove: () => set({ errors: undefined, page: undefined }) }]
      : []),
  ]
  const title = search.check
    ? search.check_result === "not_met"
      ? t("“{{item}}” maddesine uyulmayan görüşmeler", { item: search.check })
      : t("“{{item}}” maddesi", { item: search.check })
    : search.errors
      ? t("Hatalı görüşmeler")
      : search.sentiment
        ? t("{{s}} tonlu görüşmeler", { s: t(SENTIMENTS[search.sentiment]) })
        : search.reason
          ? t("{{r}}: görüşmeler", { r: t(END_REASONS[search.reason]) })
          : t("Görüşmeler")
  return (
    <div className="flex flex-col gap-6">
      <DrillHeader
        crumbs={[
          {
            label: t("Sesli görüşmeler"),
            onSelect: () => void navigate({ to: "/analytics/calls", search: { range, assistant: search.assistant } }),
          },
          { label: title },
        ]}
        title={title}
        subtitle={
          stats.data && search.check
            ? t("{{n}} görüşme · {{range}}", {
                n: formatNumber(stats.data.calls),
                range: t(RANGES.find((r) => r.key === range)?.label ?? ""),
              })
            : t(RANGES.find((r) => r.key === range)?.label ?? "")
        }
        chips={chips}
      />

      {search.check && stats.data && stats.data.topics.length > 0 && (
        <ChartCard
          id="cl-topics"
          title={t("Hangi aramalarda?")}
          takeaway={t("En çok “{{label}}” konusunda ({{p}}).", {
            label: stats.data.topics[0][0],
            p: percent(stats.data.topics[0][1] / Math.max(1, stats.data.calls)),
          })}
        >
          <RankBars
            label={t("Konular")}
            color="var(--warning)"
            rows={stats.data.topics.slice(0, 5).map(([label, n]) => ({
              key: label,
              label,
              value: n,
              display: formatNumber(n),
            }))}
          />
        </ChartCard>
      )}

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <CallsList
          filters={{
            start,
            end,
            assistant: search.assistant,
            end_reason: search.reason,
            sentiment: search.sentiment,
            errors: search.errors,
            check: search.check,
            check_result: search.check_result,
            page: search.page,
          }}
          assistants={names}
          selectedId={search.call}
          onSelect={(call) => set({ call })}
          onFilters={(next) =>
            set({
              ...("assistant" in next ? { assistant: next.assistant } : {}),
              ...("end_reason" in next ? { reason: reasonOf(next.end_reason) } : {}),
              ...("sentiment" in next ? { sentiment: sentimentOf(next.sentiment) } : {}),
              ...("errors" in next ? { errors: next.errors } : {}),
              ...("page" in next ? { page: next.page || undefined } : {}),
            })
          }
        />
        <div className="xl:sticky xl:top-20">
          {search.call ? (
            <SelectedCall id={search.call} names={names} />
          ) : (
            <div className="rounded-xl border border-dashed bg-card p-6 text-label text-muted-foreground">
              {t("Bir görüşme seç: transkripti, analizi ve kontrol listesi sonucu burada açılır.")}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
function SelectedCall({ id, names }: { id: string; names: { slug: string; name: string }[] }) {
  const { t } = useTranslation()
  const call = useCall(id)
  if (call.isPending) return <LoadingSkeleton rows={6} />
  if (call.isError) return <ErrorState error={call.error} onRetry={() => call.refetch()} />
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-3 text-xs text-muted-foreground">
        <span>{t("Bu görüşmeyi açman denetim kaydına yazılır.")}</span>
        <Link
          to="/analytics/calls/$callId"
          params={{ callId: id }}
          className="font-semibold text-primary hover:underline"
        >
          {t("Tam sayfa")}
        </Link>
      </div>
      <CallDetail
        compact
        call={call.data}
        assistantName={names.find((a) => a.slug === call.data.assistant)?.name ?? call.data.assistant}
      />
    </div>
  )
}
