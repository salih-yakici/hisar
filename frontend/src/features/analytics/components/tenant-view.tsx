/** Analitik › kurum görünümü: kullanım, sağlık, kâşif sekmeleri (ADR-018, ADR-031). */
import { useTranslation } from "react-i18next"
import { CoinsIcon, DownloadIcon, MessagesSquareIcon, SmileIcon, SparklesIcon, TriangleAlertIcon } from "lucide-react"
import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ProgressMeter } from "@/components/shared/progress-meter"
import { TrendPanel } from "@/components/shared/trend-panel"
import { Button } from "@/components/ui/button"
import { ActivityHeatmap } from "@/features/analytics/components/activity-heatmap"
import { AttentionStrip } from "@/features/analytics/components/attention-strip"
import type { Attention } from "@/features/analytics/components/attention-strip"
import { EntityExplorer } from "@/features/analytics/components/entity-explorer"
import type { ExplorerTab } from "@/features/analytics/components/entity-explorer"
import { HealthHeatmap } from "@/features/analytics/components/health-heatmap"
import { StatCard } from "@/features/analytics/components/stat-card"
import { UsersPanel } from "@/features/analytics/components/users-panel"
import { ValuePanel } from "@/features/analytics/components/value-panel"
import { usageCsv } from "@/features/analytics/csv"
import { flaggedAssistants, satisfactionRate } from "@/features/analytics/health"
import { useAssistantHealth } from "@/features/analytics/hooks/use-assistant-health"
import { useUsage } from "@/features/analytics/hooks/use-usage"
import { formatCompact, percentChange } from "@/features/analytics/metrics"
import { rangeFor } from "@/features/analytics/range"
import type { RangeKey } from "@/features/analytics/range"
import { useFormatSpend } from "@/lib/currency"
import { numberFormat } from "@/lib/format"
import { pct, download } from "./format"

export function TenantView({
  range,
  tab,
  onTab,
  onAssistant,
}: {
  range: RangeKey
  tab: ExplorerTab
  onTab: (tab: ExplorerTab) => void
  onAssistant: (slug: string) => void
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const usage = useUsage(range)
  const health = useAssistantHealth(range)
  if (usage.isPending) return <LoadingSkeleton rows={6} />
  if (usage.isError) return <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
  const u = usage.data
  const h = health.data
  const rate = h ? satisfactionRate(h.assistants) : null
  const today = new Date()
  const daysInMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0).getDate()
  const projection = (u.month_spend / today.getDate()) * daysInMonth
  const failedNow = u.totals.requests ? u.totals.failed / u.totals.requests : 0
  const failedBefore = u.previous.requests ? u.previous.failed / u.previous.requests : 0
  const spendChange = percentChange(u.totals.spend, u.previous.spend)
  const attention: Attention[] = [
    ...(spendChange != null && spendChange > 0.5 && u.totals.spend > 0
      ? [
          {
            tone: "warn" as const,
            text: t("Harcama önceki döneme göre %{{n}} arttı.", { n: Math.round(spendChange * 100) }),
          },
        ]
      : []),
    ...(failedNow > 0.05 && failedNow > failedBefore * 1.5
      ? [
          {
            tone: "bad" as const,
            text: t("Hatalı istek oranı {{rate}} — önceki dönemde {{before}}.", {
              rate: pct(u.totals.failed, u.totals.requests),
              before: pct(u.previous.failed, u.previous.requests),
            }),
          },
        ]
      : []),
    ...(u.monthly_budget && projection > u.monthly_budget
      ? [
          {
            tone: "warn" as const,
            text: t("Bu hızla ay sonu harcaması {{p}}; aylık bütçe {{b}}.", {
              p: formatSpend(projection),
              b: formatSpend(u.monthly_budget),
            }),
          },
        ]
      : []),
    ...(h ? flaggedAssistants(h.assistants) : []).map((a) => ({
      tone: "warn" as const,
      text: t("{{name}}: hata ya da bulamadım oranı yüksek.", { name: a.name }),
      action: () => onAssistant(a.slug),
    })),
  ]
  const rows = u.daily.map((d) => ({
    day: d.day,
    requests: d.metrics.requests,
    prompt: d.metrics.prompt_tokens,
    completion: d.metrics.completion_tokens,
    spend: d.metrics.spend,
    failed: d.metrics.failed,
    ok: d.metrics.requests - d.metrics.failed,
  }))
  const { start, end } = rangeFor(range)
  return (
    <>
      <AttentionStrip items={attention} />
      <ValuePanel range={range} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
        <StatCard
          label={t("İstek")}
          icon={MessagesSquareIcon}
          value={formatCompact(u.totals.requests)}
          change={percentChange(u.totals.requests, u.previous.requests)}
        />
        <StatCard
          label={t("Token")}
          icon={SparklesIcon}
          value={formatCompact(u.totals.tokens)}
          change={percentChange(u.totals.tokens, u.previous.tokens)}
          hint={t("{{input}} girdi · {{output}} çıktı", {
            input: formatCompact(u.totals.prompt_tokens),
            output: formatCompact(u.totals.completion_tokens),
          })}
        />
        <StatCard
          label={t("Harcama")}
          icon={CoinsIcon}
          value={formatSpend(u.totals.spend)}
          change={spendChange}
          hint={t("Ay sonu tahmini {{p}}", { p: formatSpend(projection) })}
        />
        <StatCard
          label={t("Hatalı istek")}
          icon={TriangleAlertIcon}
          value={pct(u.totals.failed, u.totals.requests)}
          hint={t("{{n}} istek", { n: formatCompact(u.totals.failed) })}
        />
        <StatCard
          label={t("Memnuniyet")}
          icon={SmileIcon}
          value={rate == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(rate)}
          hint={
            h
              ? t("{{up}} beğeni · {{down}} beğenmeme", {
                  up: h.assistants.reduce((n, a) => n + a.liked, 0),
                  down: h.assistants.reduce((n, a) => n + a.disliked, 0),
                })
              : undefined
          }
        />
      </div>
      {u.monthly_budget != null && u.monthly_budget > 0 && (
        <div className="rounded-xl border bg-card p-4 shadow-xs sm:p-5">
          <ProgressMeter
            label={t("Aylık bütçe")}
            value={u.month_spend}
            max={u.monthly_budget}
            tone={
              u.month_spend >= u.monthly_budget * 0.9
                ? "danger"
                : u.month_spend >= u.monthly_budget * 0.7
                  ? "warning"
                  : "primary"
            }
            detail={t("{{spent}} / {{budget}} · ayın 1'inde yenilenir", {
              spent: formatSpend(u.month_spend),
              budget: formatSpend(u.monthly_budget),
            })}
          />
        </div>
      )}
      <TrendPanel
        title={t("Trend")}
        description={t(
          "Kurumun bütün model çağrıları: API anahtarları, asistanlar, gömme. Asistan sağlığı yalnızca asistan çağrılarını sayar; doğrudan API'den gelen hatalar orada görünmez."
        )}
        rows={rows}
        actions={
          <Button
            variant="outline"
            size="icon"
            aria-label={t("CSV olarak indir")}
            onClick={() => download(`hisar-kullanim-${u.start}-${u.end}.csv`, usageCsv(u))}
          >
            <DownloadIcon aria-hidden />
          </Button>
        }
        metrics={[
          {
            value: "requests",
            label: t("İstek"),
            series: [
              { key: "ok", label: t("Başarılı"), color: "var(--chart-1)", stack: "r" },
              { key: "failed", label: t("Hatalı"), color: "var(--destructive)", stack: "r" },
            ],
          },
          {
            value: "tokens",
            label: t("Token"),
            series: [
              { key: "prompt", label: t("Girdi"), color: "var(--chart-1)", stack: "t" },
              { key: "completion", label: t("Çıktı"), color: "var(--chart-2)", stack: "t" },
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
      <ActivityHeatmap daily={u.daily} />
      <EntityExplorer
        assistants={u.by_assistant}
        keys={u.by_key}
        models={u.by_model}
        daily={u.daily}
        tab={tab}
        onTab={onTab}
        onAssistant={onAssistant}
      />
      <UsersPanel range={range} />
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
                onSelect={onAssistant}
              />
            </section>
          }
        />
      )}
    </>
  )
}
