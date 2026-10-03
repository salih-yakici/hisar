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
import { formatNumber } from "@/lib/format"
import { useDeleteCollection } from "../hooks/use-collections"
import type { Collection } from "../types"

export function DeleteCollectionButton({ collection, onDeleted }: { collection: Collection; onDeleted: () => void }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteCollection()
  // mutateAsync: liste yenilenince bu bileşen sökülür; mutate'in onSuccess'i sökülmüş gözlemcide
  // çağrılmaz ve kullanıcı "bulunamadı" sayfasında kalırdı (E2E yakaladı). await sonrası her durumda çalışır.
  const confirm = async () => {
    try {
      await remove.mutateAsync(collection.id)
    } catch {
      return // hata diyalogda gösterilir (remove.isError)
    }
    toast.success(`“${collection.name}” silindi.`)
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
          Sil
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>
            <span className="break-words">“{collection.name}”</span> silinsin mi?
          </AlertDialogTitle>
          <AlertDialogDescription>
            {formatNumber(collection.document_count)} doküman ve arama dizini hemen silinir; bu koleksiyonu kullanan
            asistanlar artık bu bilgiye ulaşamaz. İşlem geri alınamaz.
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
            {remove.isPending ? "Siliniyor…" : "Koleksiyonu sil"}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
