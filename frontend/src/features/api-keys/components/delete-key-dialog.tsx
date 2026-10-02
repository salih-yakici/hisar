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
import { useDeleteApiKey } from "../hooks/use-api-keys"
import type { ApiKey } from "../types"

/**
 * Geri alınamaz işlem → onay (DNA). Onay butonu istek bitene kadar açık kalır; hata
 * diyalogda gösterilir, başarıda kapanır ve bildirim düşer.
 */
export function DeleteKeyButton({ apiKey }: { apiKey: ApiKey }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteApiKey()

  const confirm = () =>
    remove.mutate(apiKey.id, {
      onSuccess: () => {
        setOpen(false)
        toast.success(`“${apiKey.name}” anahtarı silindi.`)
      },
    })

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
        <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive max-md:h-11">
          <span aria-hidden="true">Sil</span>
          <span className="sr-only">{apiKey.name} anahtarını sil</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>“{apiKey.name}” silinsin mi?</AlertDialogTitle>
          <AlertDialogDescription>
            Bu anahtarı kullanan uygulamalar hemen çalışmayı durdurur. İşlem geri alınamaz.
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>Vazgeç</AlertDialogCancel>
          {/* AlertDialogAction tıklamada kapanır; istek bitmeden kapanmasın diye düz buton */}
          <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
            {remove.isPending ? "Siliniyor…" : "Anahtarı sil"}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
