import { createFileRoute } from "@tanstack/react-router"

import { useMe } from "@/features/auth/hooks/use-me"
import { CollectionDetail } from "@/features/collections/components/collection-detail"

export const Route = createFileRoute("/_app/koleksiyonlar/$collectionId")({
  component: CollectionPage,
})

function CollectionPage() {
  const me = useMe()
  const { collectionId } = Route.useParams()
  return <CollectionDetail collectionId={collectionId} canManage={me.role === "owner" || me.role === "admin"} />
}
