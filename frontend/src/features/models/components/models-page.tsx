import { useEffect } from "react"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { PUBLIC_API_URL } from "@/lib/config"
import { useApiServices } from "@/lib/models/hooks"
import type { ServiceId } from "@/lib/models/services"
import { ServiceCard } from "./service-card"
import { ServicePanel } from "./service-panel"

/** Modeller (MH): kurumda açık her model ve hizmet için kart; ayrıntı sağdan panelde, seçim adreste (`?model=`). */
export function ModelsPage({
  selected,
  onSelect,
  canSeeKeys,
}: {
  selected: ServiceId | undefined
  onSelect: (id: ServiceId | undefined) => void
  canSeeKeys: boolean
}) {
  const { t } = useTranslation()
  const catalog = useApiServices()
  const services = catalog.status === "success" ? catalog.services : undefined
  // Geçerli ama kurumda açık olmayan hizmet (ör. yerelde ?model=speech) adreste kalmaz
  const missing = services !== undefined && selected !== undefined && !services.some((s) => s.id === selected)
  useEffect(() => {
    if (missing) onSelect(undefined)
  }, [missing, onSelect])
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Modeller")}
        description={t("Kurumunda açık modeller ve hizmetler; her birinin API'den kullanımı.")}
      />
      <div className="flex max-w-2xl min-w-0 flex-col gap-2">
        <CodeBlock code={PUBLIC_API_URL} label="base_url" />
        <p className="text-xs text-muted-foreground">
          {t("API OpenAI uyumludur; mevcut SDK'nda yalnızca adresi ve anahtarı değiştir.")}
        </p>
      </div>
      {catalog.status === "pending" ? (
        <LoadingSkeleton rows={3} />
      ) : catalog.status === "error" ? (
        <ErrorState error={catalog.error} onRetry={catalog.retry} />
      ) : catalog.services.length === 0 ? (
        <EmptyState description={t("Kurumunda açık model yok; operatör açınca burada görünür.")} />
      ) : (
        <>
          <ul aria-label={t("Modeller ve hizmetler")} className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {catalog.services.map((s) => (
              <li key={s.id} className="flex">
                <ServiceCard service={s} onOpen={() => onSelect(s.id)} />
              </li>
            ))}
          </ul>
          <ServicePanel
            service={catalog.services.find((s) => s.id === selected)}
            onClose={() => onSelect(undefined)}
            canSeeKeys={canSeeKeys}
          />
        </>
      )}
    </div>
  )
}
