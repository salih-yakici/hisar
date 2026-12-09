/** Profil satırı işlemleri: düzenle / gör, varsayılan yap, sil (onaylı; kullanılan ve varsayılan profil silinmez). */
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { useDeleteProfile, useSetDefaultProfile } from "../hooks/use-guard"
import type { GuardProfile } from "../types"

export function ProfileActions({
  profile: p,
  canManage,
  onEdit,
}: {
  profile: GuardProfile
  canManage: boolean
  onEdit: (id: string) => void
}) {
  const { t } = useTranslation()
  const remove = useDeleteProfile()
  const setDefault = useSetDefaultProfile()
  return (
    <div className="flex flex-wrap items-center justify-end gap-1">
      <Button type="button" variant="outline" size="sm" onClick={() => onEdit(p.id)}>
        {canManage ? t("Düzenle") : t("Gör")}
      </Button>
      {canManage && !p.is_default && (
        <>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={setDefault.isPending}
            onClick={() =>
              setDefault.mutate(p.id, {
                onSuccess: () => toast.success(t("“{{name}}” kurum varsayılanı oldu.", { name: p.name })),
                onError: (e) => toast.error(errorMessage(e)),
              })
            }
          >
            {t("Varsayılan yap")}
          </Button>
          <ConfirmDialog
            title={t("“{{name}}” silinsin mi?", { name: p.name })}
            description={t("Profil kalıcı olarak silinir. Bu profili kullanan asistan varsa silinmez.")}
            confirmLabel={t("Sil")}
            pendingLabel={t("Siliniyor…")}
            mutation={remove}
            onConfirm={(close) => remove.mutate(p.id, { onSuccess: close })}
            trigger={
              <Button type="button" variant="ghost" size="sm" className="text-destructive hover:text-destructive">
                {t("Sil")}
              </Button>
            }
          />
        </>
      )}
    </div>
  )
}
