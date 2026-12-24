import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { formatNumber } from "@/lib/format"
import type { Project } from "../api"
import { useDeleteProject } from "../hooks/use-projects"
import { seenByOthers } from "../project-access"

/** Projeyi silme onayı (PPY maketi): yalnızca kendi sohbetlerinin sayısı; paylaşılan kişilerin sohbetlerinin kaldığını
 * söyler, sayılarını söylemez. */
export function ProjectDeleteDialog({
  project: p,
  prompts,
  open,
  onOpenChange,
  onDeleted,
}: {
  project: Project
  /** Hazır prompt sayısı; okunmadıysa yok */
  prompts: number | undefined
  open: boolean
  onOpenChange: (open: boolean) => void
  onDeleted: () => void
}) {
  const { t } = useTranslation()
  const remove = useDeleteProject()
  const chats = p.conversation_count
  const n = formatNumber(chats)
  const list = prompts ? t("{{count}} hazır prompt", { count: prompts }) : t("hazır prompt'ları")
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("“{{name}}” silinsin mi?", { name: p.name })}
      description={
        <>
          <p>
            {chats
              ? t(
                  "Proje, talimatı, {{prompts}} ve senin bu projedeki {{n}} sohbetin kalıcı olarak silinir. Bu işlem geri alınamaz.",
                  { prompts: list, n }
                )
              : t(
                  "Proje, talimatı ve {{prompts}} kalıcı olarak silinir. Bu projede sohbetin yok. Bu işlem geri alınamaz.",
                  { prompts: list }
                )}
          </p>
          {seenByOthers(p) && (
            <p>{t("Paylaştığın kişiler projeyi artık göremez. Kendi sohbetleri silinmez, geçmişlerinde kalır.")}</p>
          )}
        </>
      }
      confirmLabel={chats ? t("Projeyi ve {{n}} sohbetimi sil", { n }) : t("Projeyi sil")}
      pendingLabel={t("Siliniyor…")}
      onConfirm={() =>
        remove.mutateAsync(p.id).then(() => {
          toast.success(
            chats
              ? t("“{{name}}” ve {{n}} sohbetin silindi.", { name: p.name, n })
              : t("“{{name}}” silindi.", { name: p.name })
          )
          onDeleted()
        })
      }
    />
  )
}
