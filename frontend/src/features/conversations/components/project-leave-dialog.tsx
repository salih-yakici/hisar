import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import type { Project } from "../api"
import { useLeaveProject } from "../hooks/use-projects"

/** Projeden ayrılma onayı (PPY maketi). Departmanı ya da kurum üzerinden erişimi olan kişi projeyi görmeye devam eder. */
export function ProjectLeaveDialog({
  project: p,
  open,
  onOpenChange,
  onLeft,
}: {
  project: Project
  open: boolean
  onOpenChange: (open: boolean) => void
  onLeft: () => void
}) {
  const { t } = useTranslation()
  const leave = useLeaveProject()
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("“{{name}}” projesinden ayrılıyor musun?", { name: p.name })}
      description={
        <>
          <p>
            {t(
              "Projeyi, talimatı ve prompt'ları artık göremezsin; departmanın ya da kurum üzerinden erişimin varsa görmeye devam edersin. Yeniden eklenmen için proje sahibine yazman gerekir."
            )}
          </p>
          <p>
            {t(
              "Bu projede açtığın sohbetler silinmez, geçmişinde kalır. Erişimin bitince yeni cevaplara proje talimatı eklenmez."
            )}
          </p>
        </>
      }
      confirmLabel={t("Projeden ayrıl")}
      pendingLabel={t("Ayrılıyorsun…")}
      onConfirm={() =>
        leave.mutateAsync(p.id).then(() => {
          toast.success(t("Projeden ayrıldın."))
          onLeft()
        })
      }
    />
  )
}
