/** Geçmiş panelindeki "Projeler" bölümü (KPA maketi): Sohbetler'in üstünde, en son güncellenen 4 proje, "Tüm projeler"
 * ve yeni proje. Sınır dolunca + pasif ve nedeni yazılı. Veri çağırandan (liste `ChatHome`'da bir kez okunur). */
import { useId, useState } from "react"
import { FolderIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatNumber } from "@/lib/format"
import type { Project } from "../api"
import { ProjectFormDialog } from "./project-form-dialog"

const PANEL_PROJECTS = 4

export function ProjectsPanel({
  projects,
  loading,
  error,
  onRetry,
  max,
  activeId,
  onOpen,
  onAll,
}: {
  projects: Project[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  /** Kişi başına proje sınırı (kurum kısıtı `projects_per_user`) */
  max: number
  activeId: string | null
  onOpen: (id: string) => void
  onAll: () => void
}) {
  const { t } = useTranslation()
  const headingId = useId()
  const [creating, setCreating] = useState(false)
  const count = projects?.length ?? 0
  const full = count >= max
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-1">
      <div className="flex items-center gap-1.5">
        <h3 id={headingId} className="flex-1 px-2 text-xs font-medium text-muted-foreground">
          {t("Projeler")}
        </h3>
        <Button
          variant="outline"
          size="icon"
          className="size-11 md:size-8"
          aria-label={t("Yeni proje")}
          title={full ? t("Proje sınırın doldu") : t("Yeni proje")}
          disabled={!projects || full}
          onClick={() => setCreating(true)}
        >
          <PlusIcon aria-hidden />
        </Button>
      </div>
      {loading ? (
        <LoadingSkeleton rows={2} />
      ) : error ? (
        <ErrorState error={error} onRetry={onRetry} />
      ) : count === 0 ? (
        <p className="px-2 py-1 text-label text-muted-foreground">
          {t("Aynı konudaki sohbetleri tek talimatla bir arada tutmak için")}{" "}
          <button
            type="button"
            className="rounded-sm text-primary underline underline-offset-2 outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
            onClick={() => setCreating(true)}
          >
            {t("proje aç")}
          </button>
          .
        </p>
      ) : (
        <ul className="flex flex-col">
          {projects?.slice(0, PANEL_PROJECTS).map((p) => (
            <li key={p.id}>
              <button
                type="button"
                onClick={() => onOpen(p.id)}
                aria-current={p.id === activeId ? "page" : undefined}
                className="flex min-h-11 w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-label outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-accent md:min-h-9"
              >
                <FolderIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                <span className="min-w-0 truncate">{p.name}</span>
              </button>
            </li>
          ))}
          <li>
            <button
              type="button"
              onClick={onAll}
              className="min-h-11 w-full rounded-md px-2 py-1.5 text-left text-label text-primary outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 md:min-h-9"
            >
              {t("Tüm projeler ({{n}})", { n: formatNumber(count) })}
            </button>
          </li>
        </ul>
      )}
      {full && count > 0 && (
        <p className="px-2 text-xs text-warning">
          {t("Proje sınırın doldu ({{n}} / {{max}}). Yeni proje için kullanmadığın birini sil.", {
            n: formatNumber(count),
            max: formatNumber(max),
          })}
        </p>
      )}
      <ProjectFormDialog open={creating} onOpenChange={setCreating} onSaved={(p) => onOpen(p.id)} />
    </section>
  )
}
