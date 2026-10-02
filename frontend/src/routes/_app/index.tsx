import { createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"
import { KeysSummary } from "@/features/api-keys/components/keys-summary"
import { TenantPanel } from "@/features/tenant/components/tenant-panel"

export const Route = createFileRoute("/_app/")({
  component: OverviewPage,
})

function OverviewPage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Genel bakış" description="Kurumunun durumu ve kısıtları." />
      <KeysSummary />
      <TenantPanel />
    </div>
  )
}
