import { createFileRoute } from "@tanstack/react-router"
import { BotIcon, FileTextIcon, SendIcon, UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { TenantDetail } from "@/features/ops/components/tenant-detail"
import { TenantLimits } from "@/features/ops/components/tenant-limits"
import { useTenantAssistantHealth } from "@/features/ops/hooks"
import type { OpsTenantDetail } from "@/features/ops/types"
import { StatCard } from "@/features/analytics/components/stat-card"
import { UsageBreakdown } from "@/features/analytics/components/usage-breakdown"
import { UsageTrendChart } from "@/features/analytics/components/usage-trend-chart"
import { formatCompact } from "@/lib/format"
import { useFormatSpend } from "@/lib/currency"

export const Route = createFileRoute("/yonetim/kurumlar/$slug")({ component: TenantPage })

function TenantPage() {
  const { slug } = Route.useParams()
  return (
    <TenantDetail
      slug={slug}
      usage={(d) => (
        <>
          <TenantUsage detail={d} />
          <TenantAssistantHealth slug={slug} />
          <TenantLimits slug={slug} />
        </>
      )}
    />
  )
}

/** Kurumun asistan sağlığı (ADR-032): kurum yöneticisinin Analitik'te gördüğü raporun aynısı, son 7 gün. */
function TenantAssistantHealth({ slug }: { slug: string }) {
  const health = useTenantAssistantHealth(slug, 7)
  if (health.isPending) return <LoadingSkeleton rows={3} />
  if (health.isError) return <ErrorState error={health.error} onRetry={() => void health.refetch()} />
  return <AssistantHealthPanel report={health.data} />
}

/** Kurumun sayıları ve son 30 günü — müşterinin kendi Analitik ekranıyla aynı bileşenler. */
function TenantUsage({ detail }: { detail: OpsTenantDetail }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const { tenant, daily, by_model } = detail
  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label={t("Kullanıcı")} value={String(tenant.users)} icon={UsersIcon} />
        <StatCard label={t("Doküman")} value={String(tenant.documents)} icon={FileTextIcon} />
        <StatCard label={t("Asistan")} value={String(tenant.assistants)} icon={BotIcon} />
        <StatCard
          label={t("İstek (30 gün)")}
          value={formatCompact(tenant.usage.requests)}
          icon={SendIcon}
          hint={t("Harcama: {{spend}}", { spend: formatSpend(tenant.usage.spend) })}
        />
      </div>
      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <UsageTrendChart daily={daily} />
        <UsageBreakdown title={t("Modeller")} items={by_model} empty={t("Bu dönemde model çağrısı yok.")} />
      </div>
    </>
  )
}
