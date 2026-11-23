import { createFileRoute, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { useDocumentTitle } from "@/hooks/use-document-title"
import { useApiKeys } from "@/features/api-keys/hooks/use-api-keys"
import { AttentionCard } from "@/features/assistants/components/attention-card"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { meQueryOptions } from "@/features/auth/api"
import { useMe } from "@/features/auth/hooks/use-me"
import { useCollections } from "@/features/collections/hooks/use-collections"
import { OnboardingCard } from "@/features/onboarding/components/onboarding-card"
import { QuickActions } from "@/features/overview/components/quick-actions"
import { RecentActivity } from "@/features/overview/components/recent-activity"
import { SummaryRail, type SummaryItem } from "@/features/overview/components/summary-rail"
import { TodayStrip, lastDays, type TodayItem } from "@/features/overview/components/today-strip"
import { useApprovals } from "@/features/approvals/hooks"
import { useTaskApprovals } from "@/features/tasks/hooks"
import { WelcomeBanner } from "@/features/overview/components/welcome-banner"
import { TenantPanel } from "@/features/tenant/components/tenant-panel"
import { flaggedAssistants, satisfactionRate } from "@/features/analytics/health"
import { useAssistantHealth } from "@/features/analytics/hooks/use-assistant-health"
import { useUsage } from "@/features/analytics/hooks/use-usage"
import { formatChange, formatCompact, percentChange } from "@/features/analytics/metrics"
import { ErrorState } from "@/components/shared/error-state"
import { ProgressMeter } from "@/components/shared/progress-meter"
import { numberFormat } from "@/lib/format"
import { useFormatSpend } from "@/lib/currency"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/")({
  // Üyeler girişte Sohbet'e düşer (ADR-037); Panel yöneticinin özeti
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(meQueryOptions)
    if (!can(me, "analytics.view")) throw redirect({ to: "/chat", replace: true })
  },
  component: OverviewPage,
})

function OverviewPage() {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  useDocumentTitle(t("Panel"))
  const me = useMe()
  const canManage = can(me, "analytics.view")
  const keys = useApiKeys()
  const collections = useCollections()
  const assistants = useAssistants()
  const usage = useUsage("30d", canManage)
  const health = useAssistantHealth("30d", canManage)
  const u = usage.data
  const h = health.data
  const flagged = h ? flaggedAssistants(h.assistants).length : 0
  const rate = h ? satisfactionRate(h.assistants) : null
  const change = u ? percentChange(u.totals.requests, u.previous.requests) : null
  // Bugün ve son 7 gün (UTC; sunucunun günleri): koşu, hata oranı, onay bekleyen, jeton
  const approvals = useApprovals(true, canManage)
  const taskApprovals = useTaskApprovals()
  const runs7 = h ? lastDays(h.daily, (d) => d.runs) : []
  const errors7 = h ? lastDays(h.daily, (d) => d.errors) : []
  const runSum = runs7.reduce((a, b) => a + b, 0)
  const errorRate = runSum ? errors7.reduce((a, b) => a + b, 0) / runSum : null
  const tokens7 = u ? lastDays(u.daily, (d) => d.metrics.tokens) : []
  const waiting = (approvals.data ?? []).filter((r) => !r.mine).length + (taskApprovals.data?.length ?? 0)
  // Hata boş durum gibi görünmesin: okunamayan sorgu "—" yerine hata ve tekrar dene ile söylenir
  const failed = [keys, collections, assistants, usage, health, approvals, taskApprovals].filter((q) => q.isError)
  const percent = numberFormat({ style: "percent", maximumFractionDigits: 1 })
  const today: TodayItem[] = [
    {
      label: t("Bugünkü koşu"),
      value: h ? numberFormat().format(runs7[6] ?? 0) : "—",
      hint: t("Son 7 gün {{count}}", { count: runSum }),
      series: runs7,
      to: "/analytics",
    },
    {
      label: t("Hata oranı (7 gün)"),
      value: errorRate == null ? "—" : percent.format(errorRate),
      hint: errorRate == null ? t("Henüz koşu yok") : undefined,
      tone: errorRate == null ? "neutral" : errorRate > 0.15 ? "bad" : errorRate > 0.05 ? "warn" : "good",
      series: runs7.map((r, i) => (r ? errors7[i] / r : 0)),
      to: "/analytics",
    },
    {
      label: t("Onayını bekleyen"),
      value: String(waiting),
      hint: waiting ? t("Değişiklik ve görev işlemleri") : t("Bekleyen yok"),
      tone: waiting ? "warn" : "good",
      to: waiting && !(taskApprovals.data?.length ?? 0) ? "/approvals" : "/tasks",
    },
    {
      label: t("Bugünkü jeton"),
      value: u ? formatCompact(tokens7[6] ?? 0) : "—",
      hint: t("Son 7 gün {{value}}", { value: formatCompact(tokens7.reduce((a, b) => a + b, 0)) }),
      series: tokens7,
      to: "/analytics",
    },
  ]
  const summary: SummaryItem[] = [
    {
      label: t("Bu ay harcama"),
      value: u ? formatSpend(u.month_spend) : "—",
      hint: u?.monthly_budget ? t("Bütçe {{budget}}", { budget: formatSpend(u.monthly_budget) }) : undefined,
      tone: u?.monthly_budget && u.month_spend > u.monthly_budget * 0.8 ? "warn" : "neutral",
      to: "/analytics",
      extra:
        u?.monthly_budget != null ? (
          <ProgressMeter
            label={t("Bütçe kullanımı")}
            value={Math.min(u.month_spend, u.monthly_budget)}
            max={u.monthly_budget}
            tone={
              u.month_spend >= u.monthly_budget
                ? "danger"
                : u.month_spend > u.monthly_budget * 0.8
                  ? "warning"
                  : "primary"
            }
          />
        ) : undefined,
    },
    {
      label: t("İstek (30 gün)"),
      value: u ? formatCompact(u.totals.requests) : "—",
      hint: change != null ? t("Önceki 30 güne göre {{change}}", { change: formatChange(change) }) : undefined,
      to: "/analytics",
    },
    {
      label: t("Memnuniyet"),
      value: rate == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(rate),
      hint: rate == null ? t("Henüz geri bildirim yok") : undefined,
      tone: rate == null ? "neutral" : rate >= 0.8 ? "good" : rate >= 0.6 ? "warn" : "bad",
      to: "/analytics",
    },
    {
      label: t("Dikkat isteyen asistan"),
      value: String(flagged),
      hint: flagged ? t("Hata ya da bulamadım eşiği aşıldı") : t("Eşik aşan yok"),
      tone: flagged ? "warn" : "good",
      to: "/analytics",
    },
    {
      label: t("Bekleyen değerlendirme adayı"),
      value: String(h?.pending_candidates ?? 0),
      hint: t("Kullanıcıların paylaştığı geri bildirimler"),
      to: "/assistants",
    },
  ]
  return (
    <div className="flex flex-col gap-6">
      <WelcomeBanner tenantName={me.tenant?.name ?? "Fabreon"} canManage={canManage} />
      {failed.length > 0 && (
        <ErrorState error={failed[0].error} onRetry={() => failed.forEach((q) => void q.refetch())} />
      )}

      {/* İlerleme veriden: liste gelmeden kart çizilmez (yanlış "0/3" parlaması olmasın) */}
      {canManage && me.tenant && keys.isSuccess && collections.isSuccess && assistants.isSuccess && (
        <OnboardingCard
          tenantId={me.tenant.id}
          data={{
            keyCount: keys.data.length,
            collectionCount: collections.data.filter((c) => c.ready_count > 0).length,
            assistantCount: assistants.data.length,
          }}
        />
      )}

      {canManage && <TodayStrip items={today} loading={usage.isPending || health.isPending} />}

      <div className="grid gap-6 lg:grid-cols-4">
        <div className="min-w-0 lg:col-span-3">
          <QuickActions canManage={canManage} />
        </div>
        <SummaryRail loading={usage.isPending || health.isPending} items={summary} />
      </div>

      <AttentionCard />
      <RecentActivity />
      <TenantPanel />
    </div>
  )
}
