/** "Tüm projeler" (KPA maketi; sekmeler PPY): kendi projelerin, seninle paylaşılanlar ve kuruma açık olanlar. Her sekmede
 * dört durum; sınır dolunca Yeni proje pasif ve nedeni yazılı. Kurumda paylaşım kapalıysa sekmeler yok. Yalnızca
 * projeler açıkken çizilir (`ProjectsGate`). */
import { useState } from "react"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useIsMobile } from "@/hooks/use-mobile"
import { ApiError } from "@/lib/api-error"
import { messageForCode } from "@/lib/errors"
import { formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useProjects, useSharedProjects } from "../hooks/use-projects"
import { PROJECT_TABS, type ProjectTab } from "../types"
import { OwnProjectCard, ProjectCardGrid } from "./project-card-parts"
import { ProjectFormDialog } from "./project-form-dialog"
import { SharedProjectList } from "./shared-project-list"

const SHARING_OFF = "project_sharing_disabled"

export function ProjectsPage({
  tab,
  onTab,
  onOpen,
}: {
  /** Açık sekme (adreste) */
  tab: ProjectTab
  onTab: (tab: ProjectTab) => void
  onOpen: (id: string) => void
}) {
  const { t } = useTranslation()
  const narrow = useIsMobile()
  const { projects_per_user: max, project_shares_max: sharesMax } = useTenantLimits()
  const sharingOn = sharesMax > 0
  const { data: projects, isPending, error, refetch } = useProjects()
  const { shared, org } = useSharedProjects(sharingOn)
  const [creating, setCreating] = useState(false)
  const count = projects?.length ?? 0
  const full = count >= max
  // Kısıt sayfa açıkken 0'a indiyse 403 söyler
  const sharingOff =
    !sharingOn || [shared, org].some((q) => q.error instanceof ApiError && q.error.code === SHARING_OFF)
  const openToOrg = projects?.filter((p) => p.sharing?.everyone) ?? []
  const newButton = (label: string, className?: string) => (
    <Button className={className} onClick={() => setCreating(true)} disabled={!projects || full}>
      <PlusIcon aria-hidden /> {label}
    </Button>
  )
  const mine = isPending ? (
    <LoadingSkeleton rows={3} />
  ) : error ? (
    <ErrorState error={error} onRetry={() => void refetch()} />
  ) : count === 0 ? (
    <EmptyState
      description={t(
        "Henüz projen yok. Örneğin “Çeyrek raporu” diye bir proje aç, talimatına raporun dilini ve biçimini yaz; istersen ekibinle paylaş."
      )}
      action={newButton(t("İlk projeni aç"))}
    />
  ) : (
    <ProjectCardGrid>
      {projects?.map((p) => (
        <OwnProjectCard key={p.id} project={p} onOpen={() => onOpen(p.id)} />
      ))}
    </ProjectCardGrid>
  )
  const total = (found: typeof shared.data, own = 0) =>
    found && `${formatNumber(found.items.length + own)}${found.truncated ? "+" : ""}`
  const counts = {
    mine: projects && formatNumber(count),
    shared: total(shared.data),
    org: total(org.data, openToOrg.length),
  }
  const labels = {
    mine: t("Projelerim"),
    shared: narrow ? t("Paylaşılanlar") : t("Benimle paylaşılanlar"),
    org: t("Kuruma açık"),
  }
  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-5 py-2">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-[1_1_20rem] flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">{t("Projeler")}</h1>
          <p className="text-muted-foreground">
            {t(
              "Proje, aynı konudaki sohbetleri tek bir kalıcı talimatla bir arada tutar. Paylaşmadıkça projeni yalnızca sen görürsün; paylaştığın kişiler sohbetlerini görmez."
            )}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 max-md:w-full">
          {tab === "mine" && count > 0 && (
            <span className="text-label text-muted-foreground tabular-nums">
              {t("{{n}} / {{max}} proje", { n: formatNumber(count), max: formatNumber(max) })}
            </span>
          )}
          {newButton(t("Yeni proje"), "max-md:w-full")}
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
      {sharingOff ? (
        <>
          {tab !== "mine" && (
            <p role="status" className="rounded-md border bg-card px-3 py-2 text-label">
              {messageForCode(SHARING_OFF)}
            </p>
          )}
          {mine}
        </>
      ) : (
        <Tabs value={tab} onValueChange={(v) => onTab(PROJECT_TABS.find((x) => x === v) ?? "mine")} className="gap-5">
          <TabsList
            aria-label={t("Projeler")}
            className="group-data-horizontal/tabs:h-10 max-md:w-full max-md:group-data-horizontal/tabs:h-[3.125rem]"
          >
            {PROJECT_TABS.map((x) => (
              <TabsTrigger key={x} value={x} className="px-3 max-md:px-1.5">
                {labels[x]}
                {counts[x] && (
                  <span className="text-label font-normal text-muted-foreground tabular-nums">{counts[x]}</span>
                )}
              </TabsTrigger>
            ))}
          </TabsList>
          <TabsContent value="mine">{mine}</TabsContent>
          <TabsContent value="shared">
            <SharedProjectList
              query={shared}
              empty={t(
                "Seninle paylaşılan proje yok. Biri seni ya da departmanını bir projeye eklediğinde burada görünür."
              )}
              action={
                <Button variant="outline" onClick={() => onTab("org")}>
                  {t("Kuruma açık projelere bak")}
                </Button>
              }
              onOpen={onOpen}
            />
          </TabsContent>
          <TabsContent value="org">
            <SharedProjectList
              query={org}
              own={openToOrg}
              empty={t("Kuruma açık proje yok. Kurumdaki herkese açılan projeler burada görünür.")}
              action={
                <Button variant="outline" onClick={() => onTab("mine")}>
                  {t("Projelerime dön")}
                </Button>
              }
              onOpen={onOpen}
            />
          </TabsContent>
        </Tabs>
      )}
      <ProjectFormDialog open={creating} onOpenChange={setCreating} onSaved={(p) => onOpen(p.id)} />
    </div>
  )
}
