import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { CollectionsPanel } from "@/features/collections/components/collections-panel"
import { can } from "@/lib/permissions"

/** ?olustur=true → oluşturma diyaloğu açık gelir (onboarding 2. adım). */
const searchSchema = z.object({ create: z.boolean().optional().catch(undefined) })

export const Route = createFileRoute("/_app/collections/")({
  validateSearch: searchSchema,
  component: CollectionsPage,
})

function CollectionsPage() {
  const { t } = useTranslation()
  const me = useMe()
  const { create } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const canManage = can(me, "knowledge.collections.manage") // arayüz kolaylığı; backend denetler
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("Koleksiyonlar")} description={t("Asistanların yanıt verirken dayandığı dokümanlar.")} />
      <CollectionsPanel
        canManage={canManage}
        openCreate={!!create}
        onCreateOpened={() => navigate({ search: {}, replace: true })}
      />
    </div>
  )
}
