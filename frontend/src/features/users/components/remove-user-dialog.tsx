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
import { useRemoveUser } from "../hooks/use-users"
import type { User } from "../types"

/** Üyelik kaldırılır, Keycloak hesabı kalır; açık oturumları bir sonraki istekte düşer (docs/03). */
export function RemoveUserButton({ user }: { user: User }) {
  const [open, setOpen] = useState(false)
  const remove = useRemoveUser()

  const confirm = () =>
    remove.mutate(user.id, {
      onSuccess: () => {
        setOpen(false)
        toast.success(`${user.email} kurumdan çıkarıldı.`)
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
          <span aria-hidden="true">Çıkar</span>
          <span className="sr-only">{user.email} kişisini kurumdan çıkar</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>
            <span className="break-all">{user.email}</span> kurumdan çıkarılsın mı?
          </AlertDialogTitle>
          <AlertDialogDescription>
            Portal ve asistan erişimi hemen kesilir. Hesabı silinmez; yeniden davet edilebilir.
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
            {remove.isPending ? "Çıkarılıyor…" : "Kurumdan çıkar"}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
