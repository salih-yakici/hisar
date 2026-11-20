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
import { useDeleteDocument } from "../hooks/use-collections"
import type { DocumentItem } from "../types"

export function DeleteDocumentButton({ document: d }: { document: DocumentItem }) {
  const [open, setOpen] = useState(false)
  const { t } = useTranslation()
  const remove = useDeleteDocument()
  // mutateAsync: liste yenilenince satır (ve bu diyalog) sökülür; mutate'in onSuccess'i sökülmüş gözlemcide
  // çağrılmaz, bildirim hiç çıkmazdı (E2E'de aralıklı yakalandı). await sonrası her durumda çalışır.
  const confirm = async () => {
    try {
      await remove.mutateAsync(d.id)
    } catch {
      return // hata diyalogda gösterilir (remove.isError)
    }
    setOpen(false)
    toast.success(t("“{{name}}” Silinenler'e taşındı; oradan geri alabilirsin.", { name: d.filename }))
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
        <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Sil")}</span>
          <span className="sr-only">{t("{{name}} dokümanını sil", { name: d.filename })}</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-all">{t("{{name}} silinsin mi?", { name: d.filename })}</AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Doküman aramadan hemen çıkar ve Silinenler'e taşınır; süre dolana kadar oradan geri alabilirsin. Sonra kalıcı silinir."
            )}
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
            {remove.isPending ? t("Taşınıyor…") : t("Silinenler'e taşı")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
