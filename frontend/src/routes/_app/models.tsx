import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { z } from "zod"

import { useMe } from "@/features/auth/hooks/use-me"
import { ModelsPage } from "@/features/models/components/models-page"
import { SERVICE_IDS } from "@/lib/models/services"
import { can } from "@/lib/permissions"

// Açık panel adreste (S1): bağlantı paylaşılabilir, anahtar penceresinden doğrudan karta gidilir, geri tuşu çalışır
const searchSchema = z.object({ model: z.enum(SERVICE_IDS).optional().catch(undefined) })

export const Route = createFileRoute("/_app/models")({
  validateSearch: searchSchema,
  component: ModelsRoute,
})

function ModelsRoute() {
  const { model } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  return (
    <ModelsPage
      selected={model}
      onSelect={(id) => void navigate({ search: { model: id }, replace: true })}
      canSeeKeys={can(me, "platform.api_keys.view")}
    />
  )
}
