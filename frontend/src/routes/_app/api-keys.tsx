import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { ApiKeysPanel } from "@/features/api-keys/components/api-keys-panel"
import { Quickstart } from "@/features/api-keys/components/quickstart"
import { useMe } from "@/features/auth/hooks/use-me"
import { WebhooksPanel } from "@/features/webhooks/components/webhooks-panel"
import { can } from "@/lib/permissions"

/** ?olustur=1 → oluşturma diyaloğu açık gelir (onboarding 1. adım). */
const searchSchema = z.object({ create: z.boolean().optional().catch(undefined) })

export const Route = createFileRoute("/_app/api-keys")({
  validateSearch: searchSchema,
  component: ApiKeysPage,
})

function ApiKeysPage() {
  const { t } = useTranslation()
  const me = useMe()
  const { create } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  // Arayüz kolaylığı; yetkiyi backend denetler (owner/admin, docs/03)
  const canManage = can(me, "platform.api_keys.manage")
  // Modeller sayfası ve anahtar penceresindeki örnekler aynı izni ister (K2)
  const canSeeModels = can(me, "platform.catalog.view")
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("API anahtarları")} description={t("Uygulamanı platforma bağlayan anahtarlar.")} />
      <ApiKeysPanel
        canManage={canManage}
        openCreate={!!create}
        // Yenilemede tekrar açılmasın: parametre ilk açılışta adresten silinir
        onCreateOpened={() => navigate({ search: {}, replace: true })}
        canSeeModels={canSeeModels}
      />
      <Quickstart canSeeModels={canSeeModels} />
      {canManage && <WebhooksPanel />}
    </div>
  )
}
