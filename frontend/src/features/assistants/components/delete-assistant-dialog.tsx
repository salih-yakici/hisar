import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { useDeleteAssistant } from "../hooks/use-assistants"
import type { Assistant } from "../types"

export function DeleteAssistantButton({ assistant, onDeleted }: { assistant: Assistant; onDeleted: () => void }) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  const remove = useDeleteAssistant()
  // mutateAsync: liste yenilenince sayfa sökülebilir; onSuccess sökülmüş gözlemcide çağrılmazdı
  const confirm = async () => {
    try {
      await remove.mutateAsync(assistant.id)
    } catch {
      return
    }
    toast.success(t("“{{name}}” silindi.", { name: assistant.name }))
    onDeleted()
  }
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (remove.isPending) return
        setOpen(next)
        if (!next) remove.reset()
      }}
    >
      <AlertDialogTrigger asChild>
        <Button variant="outline" className="text-destructive hover:text-destructive">
          {t("Sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: assistant.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("{{model}} adını kullanan uygulamalar hata almaya başlar. Koleksiyonlar ve dokümanlar silinmez.", {
              model: assistant.model_name,
            })}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Asistanı sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
