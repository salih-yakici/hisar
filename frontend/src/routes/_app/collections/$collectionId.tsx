import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { useMe } from "@/features/auth/hooks/use-me"
import { CollectionDetail } from "@/features/collections/components/collection-detail"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { QUESTION_NOTICE } from "@/features/tenant/question-notice"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/collections/$collectionId")({
  component: CollectionPage,
})

function CollectionPage() {
  const { t } = useTranslation()
  const me = useMe()
  const { collectionId } = Route.useParams()
  const tenant = useTenant()
  return (
    <CollectionDetail
      collectionId={collectionId}
      canManage={can(me, "knowledge.collections.manage")}
      chatNotice={tenant.data?.question_insights ? t(QUESTION_NOTICE) : undefined}
    />
  )
}
