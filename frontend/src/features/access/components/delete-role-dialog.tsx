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
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { errorMessage } from "@/lib/errors"
import { useDeleteRole, useRoleAssignments } from "../hooks/use-access"
import type { TenantRole } from "../types"

/** K8: silmeden önce atama sayısı gösterilir; kullanılan rol onayla (`force`) silinir, kişilerden ve gruplardan kalkar. */
export function DeleteRoleDialog({
  role,
  onOpenChange,
}: {
  role: TenantRole | null
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const assignments = useRoleAssignments(role?.key ?? null)
  const remove = useDeleteRole()
  const users = assignments.data?.users.length ?? 0
  const groups = assignments.data?.groups.length ?? 0
  const inUse = users + groups > 0

  const confirm = () => {
    if (!role) return
    remove.mutate(
      { key: role.key, force: inUse || assignments.isError },
      {
        onSuccess: () => {
          toast.success(t("“{{name}}” silindi.", { name: role.display_name }))
          onOpenChange(false)
        },
      }
    )
  }

  return (
    <AlertDialog
      open={!!role}
      onOpenChange={(next) => {
        if (remove.isPending) return
        onOpenChange(next)
        if (!next) remove.reset()
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” rolü silinsin mi?", { name: role?.display_name ?? "" })}
          </AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2">
              {assignments.isPending ? (
                <Skeleton className="h-5 w-3/4" />
              ) : assignments.isError ? (
                <span>{t("Atamalar okunamadı; silersen rol kimdeyse ondan da kalkar.")}</span>
              ) : inUse ? (
                <span>
                  {t(
                    "Bu rol {{users}} kişide ve {{groups}} grupta. Silersen onlardan da kalkar; o kişiler rolün izinlerini en geç 5 dakikada kaybeder.",
                    { users, groups }
                  )}
                </span>
              ) : (
                <span>{t("Bu rol kimseye verilmemiş. Silme geri alınamaz.")}</span>
              )}
            </div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button
            variant="destructive"
            onClick={confirm}
            disabled={remove.isPending || (assignments.isPending && !!role)}
          >
            {remove.isPending ? t("Siliniyor…") : inUse ? t("Yine de sil") : t("Rolü sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
