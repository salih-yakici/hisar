import { useState } from "react"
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
    toast.success(`“${d.filename}” silindi.`)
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
          <span aria-hidden="true">Sil</span>
          <span className="sr-only">{d.filename} dokümanını sil</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>
            <span className="break-all">{d.filename}</span> silinsin mi?
          </AlertDialogTitle>
          <AlertDialogDescription>
            Doküman ve tüm sürümleri aramadan hemen çıkar; asistanlar bu bilgiyi artık kullanamaz.
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>Vazgeç</AlertDialogCancel>
          <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
            {remove.isPending ? "Siliniyor…" : "Dokümanı sil"}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
