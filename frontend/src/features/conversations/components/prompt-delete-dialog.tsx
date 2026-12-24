import { useRef, type RefObject } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import type { ProjectPrompt } from "../api"
import { useDeletePrompt } from "../hooks/use-project-prompts"
import type { PromptsCardHandle } from "./prompts-card"

/** Hazır prompt'u silme onayı (PPY maketi). `prompt` kapanırken de verilir: ad kapanış sırasında değişmez. Silinince
 * satırın düğmesi kalktığı için odak `card`'a geçer. */
export function PromptDeleteDialog({
  projectId,
  prompt,
  open,
  onOpenChange,
  card,
}: {
  projectId: string
  prompt: ProjectPrompt | undefined
  open: boolean
  onOpenChange: (open: boolean) => void
  card: RefObject<PromptsCardHandle | null>
}) {
  const { t } = useTranslation()
  const remove = useDeletePrompt(projectId)
  const removed = useRef(false)
  if (!prompt) return null
  const { id, name } = prompt
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("“{{name}}” silinsin mi?", { name })}
      description={t(
        "Prompt, projeyi gören herkesin listesinden kalkar. Bu prompt'la açılmış sohbetler etkilenmez. Bu işlem geri alınamaz."
      )}
      confirmLabel={t("Prompt'u sil")}
      pendingLabel={t("Siliniyor…")}
      onConfirm={() =>
        remove.mutateAsync(id).then(() => {
          removed.current = true
          toast.success(t("“{{name}}” silindi.", { name }))
        })
      }
      onCloseAutoFocus={(e) => {
        if (!removed.current) return
        removed.current = false
        e.preventDefault()
        card.current?.focus()
      }}
    />
  )
}
