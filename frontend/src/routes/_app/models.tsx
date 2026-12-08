import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useCallback } from "react"
import { z } from "zod"

import { useMe } from "@/features/auth/hooks/use-me"
import { ModelsPage } from "@/features/models/components/models-page"
import { SERVICE_IDS, type ServiceId } from "@/lib/models/services"
import { can } from "@/lib/permissions"

// Açık panel adreste (S1): bağlantı paylaşılabilir, geri tuşu çalışır; eski ?model=assistant / knowledge düşer (AKB)
const searchSchema = z.object({ model: z.enum(SERVICE_IDS).optional().catch(undefined) })

export const Route = createFileRoute("/_app/models")({
  validateSearch: searchSchema,
  component: ModelsRoute,
})

function ModelsRoute() {
  const { model } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  // Açma geçmişe eklenir: Geri önce paneli kapatır (S1). Kapatma yerinde: Geri paneli yeniden açmaz
  const onSelect = useCallback(
    (id: ServiceId | undefined) => void navigate({ search: { model: id }, replace: id === undefined }),
    [navigate]
  )
  return <ModelsPage selected={model} onSelect={onSelect} canSeeKeys={can(me, "platform.api_keys.view")} />
}
