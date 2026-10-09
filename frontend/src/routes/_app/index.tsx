import { createFileRoute, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { BotIcon, CoinsIcon, MessagesSquareIcon, SparklesIcon } from "lucide-react"

import { useDocumentTitle } from "@/hooks/use-document-title"
import { useApiKeys } from "@/features/api-keys/hooks/use-api-keys"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { meQueryOptions } from "@/features/auth/api"
import { useMe } from "@/features/auth/hooks/use-me"
import { useCollections } from "@/features/collections/hooks/use-collections"
import { OnboardingCard } from "@/features/onboarding/components/onboarding-card"
import { QuickActions } from "@/features/overview/components/quick-actions"
import { RecentActivity } from "@/features/overview/components/recent-activity"
import { ServiceStatusCard } from "@/features/overview/components/service-status"
import { WelcomeBanner } from "@/features/overview/components/welcome-banner"
import { TenantPanel } from "@/features/tenant/components/tenant-panel"
import { StatCard } from "@/features/usage/components/stat-card"
import { UsageBreakdown } from "@/features/usage/components/usage-breakdown"
import { UsageTrendChart } from "@/features/usage/components/usage-trend-chart"
import { useUsage } from "@/features/usage/hooks/use-usage"
import { formatCompact, percentChange } from "@/features/usage/metrics"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ErrorState } from "@/components/shared/error-state"
import { useFormatSpend } from "@/lib/currency"

export const Route = createFileRoute("/_app/")({
  // Üyeler girişte Sohbet'e düşer (ADR-037); Panel yöneticinin özeti
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(meQueryOptions)
    if (me.role !== "owner" && me.role !== "admin") throw redirect({ to: "/sohbet", replace: true })
  },
  component: OverviewPage,
})

function OverviewPage() {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  useDocumentTitle(t("Panel"))
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const keys = useApiKeys()
  const collections = useCollections()
  const assistants = useAssistants()
  const usage = useUsage("30g", canManage)
  const u = usage.data
  return (
    <div className="flex flex-col gap-6">
      <WelcomeBanner tenantName={me.tenant?.name ?? "Hisar"} canManage={canManage} />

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

      {canManage &&
        (usage.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : usage.isError ? (
          <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <StatCard
              label={t("İstek (30 gün)")}
              icon={MessagesSquareIcon}
              value={formatCompact(u!.totals.requests)}
              change={percentChange(u!.totals.requests, u!.previous.requests)}
              spark={u!.daily.map((d) => d.metrics.requests)}
            />
            <StatCard
              label={t("Token (30 gün)")}
              icon={SparklesIcon}
              value={formatCompact(u!.totals.tokens)}
              change={percentChange(u!.totals.tokens, u!.previous.tokens)}
              spark={u!.daily.map((d) => d.metrics.tokens)}
            />
            <StatCard
              label={t("Harcama (30 gün)")}
              icon={CoinsIcon}
              value={formatSpend(u!.totals.spend)}
              change={percentChange(u!.totals.spend, u!.previous.spend)}
              hint={u!.totals.spend === 0 ? t("Yerel modeller ücretlendirilmiyor") : undefined}
            />
            <StatCard
              label={t("Asistan")}
              icon={BotIcon}
              value={String(assistants.data?.length ?? "—")}
              hint={`${t("{{count}} koleksiyon", { count: collections.data?.length ?? 0 })} · ${t("{{count}} anahtar", { count: keys.data?.length ?? 0 })}`}
            />
          </div>
        ))}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {canManage && u ? <UsageTrendChart daily={u.daily} /> : <QuickActions canManage={canManage} />}
        </div>
        <ServiceStatusCard />
      </div>

      {canManage && <QuickActions canManage={canManage} />}

      {canManage && (
        <div className="grid gap-4 lg:grid-cols-2">
          <UsageBreakdown
            title={t("Asistanlara göre")}
            items={u?.by_assistant ?? []}
            empty={t("Bu dönemde asistan çağrısı yok. Bir asistanı portaldan dene ya da API ile çağır.")}
          />
          <RecentActivity />
        </div>
      )}

      <TenantPanel />
    </div>
  )
}
