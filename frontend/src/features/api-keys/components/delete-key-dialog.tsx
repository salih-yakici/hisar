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
import { useDeleteApiKey } from "../hooks/use-api-keys"
import type { ApiKey } from "../types"

/**
 * Geri alınamaz işlem → onay (DNA). Onay butonu istek bitene kadar açık kalır; hata
 * diyalogda gösterilir, başarıda kapanır ve bildirim düşer.
 */
export function DeleteKeyButton({ apiKey }: { apiKey: ApiKey }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteApiKey()
  const { t } = useTranslation()

  const confirm = () =>
    remove.mutate(apiKey.id, {
      onSuccess: () => {
        setOpen(false)
        toast.success(t("“{{name}}” anahtarı silindi.", { name: apiKey.name }))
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
        <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Sil")}</span>
          <span className="sr-only">{t("{{name}} anahtarını sil", { name: apiKey.name })}</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: apiKey.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("Bu anahtarı kullanan uygulamalar hemen çalışmayı durdurur. İşlem geri alınamaz.")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          {/* AlertDialogAction tıklamada kapanır; istek bitmeden kapanmasın diye düz buton */}
          <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Anahtarı sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
