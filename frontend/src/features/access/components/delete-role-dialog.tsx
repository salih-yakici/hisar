import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Skeleton } from "@/components/ui/skeleton"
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

  const confirm = (close: () => void) => {
    if (!role) return
    remove.mutate(
      { key: role.key, force: inUse || assignments.isError },
      {
        onSuccess: () => {
          toast.success(t("“{{name}}” silindi.", { name: role.display_name }))
          close()
        },
      }
    )
  }

  return (
    <ConfirmDialog
      open={!!role}
      onOpenChange={onOpenChange}
      title={t("“{{name}}” rolü silinsin mi?", { name: role?.display_name ?? "" })}
      description={
        assignments.isPending ? (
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
        )
      }
      confirmLabel={inUse ? t("Yine de sil") : t("Rolü sil")}
      pendingLabel={t("Siliniyor…")}
      mutation={remove}
      confirmDisabled={assignments.isPending && !!role}
      onConfirm={confirm}
    />
  )
}
