import { createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"
import { KeysSummary } from "@/features/api-keys/components/keys-summary"
import { useApiKeys } from "@/features/api-keys/hooks/use-api-keys"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { useCollections } from "@/features/collections/hooks/use-collections"
import { OnboardingCard } from "@/features/onboarding/components/onboarding-card"
import { TenantPanel } from "@/features/tenant/components/tenant-panel"

export const Route = createFileRoute("/_app/")({
  component: OverviewPage,
})

function OverviewPage() {
  const me = useMe()
  const keys = useApiKeys()
  const collections = useCollections()
  const assistants = useAssistants()
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Genel bakış" description="Kurumunun durumu ve kısıtları." />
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
      <KeysSummary />
      <TenantPanel />
    </div>
  )
}
