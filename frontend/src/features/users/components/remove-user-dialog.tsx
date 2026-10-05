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
import { useRemoveUser } from "../hooks/use-users"
import type { User } from "../types"

/** Üyelik kaldırılır, Keycloak hesabı kalır; açık oturumları bir sonraki istekte düşer (docs/03). */
export function RemoveUserButton({ user }: { user: User }) {
  const [open, setOpen] = useState(false)
  const remove = useRemoveUser()
  const { t } = useTranslation()

  const confirm = () =>
    remove.mutate(user.id, {
      onSuccess: () => {
        setOpen(false)
        toast.success(t("{{email}} kurumdan çıkarıldı.", { email: user.email }))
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
          <span aria-hidden="true">{t("Çıkar")}</span>
          <span className="sr-only">{t("{{email}} kişisini kurumdan çıkar", { email: user.email })}</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-all">
            {t("{{email}} kurumdan çıkarılsın mı?", { email: user.email })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("Portal ve asistan erişimi hemen kesilir. Hesabı silinmez; yeniden davet edilebilir.")}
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
            {remove.isPending ? t("Çıkarılıyor…") : t("Kurumdan çıkar")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
