import { createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"
import { ApiKeysPanel } from "@/features/api-keys/components/api-keys-panel"
import { Quickstart } from "@/features/api-keys/components/quickstart"
import { useMe } from "@/features/auth/hooks/use-me"

export const Route = createFileRoute("/_app/anahtarlar")({
  component: ApiKeysPage,
})

function ApiKeysPage() {
  const me = useMe()
  // Arayüz kolaylığı; yetkiyi backend denetler (owner/admin, docs/03)
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="API anahtarları" description="Uygulamanı platforma bağlayan anahtarlar." />
      <ApiKeysPanel canManage={canManage} />
      <Quickstart />
    </div>
  )
}
