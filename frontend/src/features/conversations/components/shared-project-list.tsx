import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { formatNumber } from "@/lib/format"
import type { Project } from "../api"
import type { useSharedProjects } from "../hooks/use-projects"
import { OwnProjectCard, ProjectCardGrid, SharedProjectCard } from "./project-card-parts"

/** Bir sekmenin başkalarına ait projeleri (PPY maketi): dört durum; liste kesildiyse kaçının göründüğünü söyler.
 * `own`: aynı sekmede kendi projelerin (kuruma açtıkların), önce. */
export function SharedProjectList({
  query: { data, isPending, error, refetch },
  own = [],
  empty,
  action,
  onOpen,
}: {
  query: ReturnType<typeof useSharedProjects>["shared"]
  own?: Project[]
  /** Boş durum cümlesi ve düğmesi */
  empty: string
  action: ReactNode
  onOpen: (id: string) => void
}) {
  const { t } = useTranslation()
  if (isPending) return <LoadingSkeleton rows={3} />
  if (!data) return <ErrorState error={error} onRetry={() => void refetch()} />
  if (data.items.length + own.length === 0) return <EmptyState description={empty} action={action} />
  return (
    <div className="flex flex-col gap-4">
      {data.truncated && (
        <p role="status" className="text-label text-muted-foreground">
          {t("En son güncellenen {{n}} proje görünüyor. Aradığın burada yoksa bağlantısını proje sahibinden iste.", {
            n: formatNumber(data.items.length),
          })}
        </p>
      )}
      <ProjectCardGrid>
        {own.map((p) => (
          <OwnProjectCard key={p.id} project={p} inOrg onOpen={() => onOpen(p.id)} />
        ))}
        {data.items.map((p) => (
          <SharedProjectCard key={p.id} project={p} onOpen={() => onOpen(p.id)} />
        ))}
      </ProjectCardGrid>
    </div>
  )
}
