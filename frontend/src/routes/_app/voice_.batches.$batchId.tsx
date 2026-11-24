import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { BatchDetailPanel, type BatchFilter } from "@/features/voice/components/batch-detail-panel"
import { useBatch } from "@/features/voice/hooks/use-batches"
import { pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values } from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { can } from "@/lib/permissions"

const searchSchema = z.object({
  sentiment: z.enum(nonNullValues(pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values)).optional().catch(undefined),
  topic: z.string().max(60).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/voice_/batches/$batchId")({
  validateSearch: searchSchema,
  component: BatchPage,
})

/** Süzgeç adreste (paylaşılabilir bağlantı). */
function BatchPage() {
  const { t } = useTranslation()
  const { batchId } = Route.useParams()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const batch = useBatch(batchId)
  const me = useMe()
  // Arayüz kolaylığı; yetkiyi backend denetler (işi açan ya da owner/admin değiştirir)
  const isAdmin = can(me, "voice.batches.view_all")
  const onFilter = (next: BatchFilter) => void navigate({ search: next, replace: true, resetScroll: false })
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={batch.data?.name ?? t("Toplu iş")}
        actions={
          <Button asChild variant="ghost" size="sm">
            <Link to="/voice/batches">
              <ArrowLeftIcon aria-hidden /> {t("Toplu işler")}
            </Link>
          </Button>
        }
      />
      <BatchDetailPanel batchId={batchId} isAdmin={isAdmin} filter={search} onFilter={onFilter} />
    </div>
  )
}
