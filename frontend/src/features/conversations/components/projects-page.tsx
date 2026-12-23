/** "Tüm projeler" (KPA maketi): kişinin bütün projeleri kart olarak, sayı / sınır ve yeni proje. Dört durum; sınır
 * dolunca Yeni proje pasif ve nedeni yazılı. Yalnızca projeler açıkken çizilir (`ProjectsGate`). */
import { useState } from "react"
import { FolderIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatDate, formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useProjects } from "../hooks/use-projects"
import { ProjectFormDialog } from "./project-form-dialog"

export function ProjectsPage({ onOpen }: { onOpen: (id: string) => void }) {
  const { t } = useTranslation()
  const max = useTenantLimits().projects_per_user
  const { data: projects, isPending, error, refetch } = useProjects(true)
  const [creating, setCreating] = useState(false)
  const count = projects?.length ?? 0
  const full = count >= max
  const newButton = (label: string) => (
    <Button onClick={() => setCreating(true)} disabled={!projects || full}>
      <PlusIcon aria-hidden /> {label}
    </Button>
  )
  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-5 py-2">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-[1_1_20rem] flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">{t("Projeler")}</h1>
          <p className="text-muted-foreground">
            {t(
              "Proje, aynı konudaki sohbetleri tek bir kalıcı talimatla bir arada tutar. Projelerini yalnızca sen görürsün."
            )}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {projects && count > 0 && (
            <span className="text-label text-muted-foreground tabular-nums">
              {t("{{n}} / {{max}} proje", { n: formatNumber(count), max: formatNumber(max) })}
            </span>
          )}
          {newButton(t("Yeni proje"))}
        </div>
      </div>
      {full && count > 0 && (
        <p role="status" className="rounded-md bg-warning/10 px-3 py-2 text-label text-warning">
          {t(
            "Proje sınırın doldu ({{n}} / {{max}}). Yeni proje açmak için kullanmadığın bir projeyi sil; sınırı kurum yöneticin belirler.",
            { n: formatNumber(count), max: formatNumber(max) }
          )}
        </p>
      )}
      {isPending ? (
        <LoadingSkeleton rows={3} />
      ) : error ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : count === 0 ? (
        <EmptyState
          description={t(
            "Henüz projen yok. Örneğin “Çeyrek raporu” diye bir proje aç, talimatına raporun dilini ve biçimini yaz; o projedeki her sohbet bu talimatla cevaplanır."
          )}
          action={newButton(t("İlk projeni aç"))}
        />
      ) : (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(18rem,100%),1fr))] gap-4">
          {projects?.map((p) => (
            <li key={p.id} className="flex">
              <button
                type="button"
                onClick={() => onOpen(p.id)}
                className="flex min-h-32 w-full flex-col gap-2 rounded-xl border bg-card p-4 text-left shadow-xs outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                <span className="flex w-full items-center gap-2">
                  <FolderIcon aria-hidden className="size-4 shrink-0 text-primary" />
                  <span className="min-w-0 truncate text-card-title font-semibold">{p.name}</span>
                </span>
                <span className="line-clamp-2 text-label break-words text-muted-foreground">
                  {p.instructions.split("\n")[0] || t("Talimat yok")}
                </span>
                <span className="mt-auto text-xs text-muted-foreground">
                  {t("{{n}} sohbet · {{date}} güncellendi", {
                    n: formatNumber(p.conversation_count),
                    date: formatDate(p.updated_at),
                  })}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <ProjectFormDialog open={creating} onOpenChange={setCreating} onSaved={(p) => onOpen(p.id)} />
    </div>
  )
}
