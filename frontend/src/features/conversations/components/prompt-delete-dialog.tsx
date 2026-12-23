import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import type { ProjectPrompt } from "../api"
import { useDeletePrompt } from "../hooks/use-project-prompts"

/** Hazır prompt'u silme onayı (PPY maketi). `prompt` kapanırken de verilir: ad kapanış sırasında değişmez. */
export function PromptDeleteDialog({
  projectId,
  prompt,
  open,
  onOpenChange,
}: {
  projectId: string
  prompt: ProjectPrompt | undefined
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const remove = useDeletePrompt(projectId)
  if (!prompt) return null
  const { id, name } = prompt
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("“{{name}}” silinsin mi?", { name })}
      description={t(
        "Prompt bu projenin listesinden kalkar; onunla açılmış sohbetler etkilenmez. Bu işlem geri alınamaz."
      )}
      confirmLabel={t("Prompt'u sil")}
      pendingLabel={t("Siliniyor…")}
      onConfirm={() => remove.mutateAsync(id).then(() => toast.success(t("“{{name}}” silindi.", { name })))}
    />
  )
}
