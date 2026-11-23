import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { useRemoveUser } from "@/features/users/hooks/use-users"
import type { User } from "@/features/users/types"

/** Üyelik kaldırılır, Keycloak hesabı kalır; açık oturumları bir sonraki istekte düşer (docs/03). */
export function RemoveUserButton({ user }: { user: User }) {
  const remove = useRemoveUser()
  const { t } = useTranslation()
  return (
    <ConfirmDialog
      title={t("{{email}} kurumdan çıkarılsın mı?", { email: user.email })}
      description={t("Portal ve asistan erişimi hemen kesilir. Hesabı silinmez; yeniden davet edilebilir.")}
      confirmLabel={t("Kurumdan çıkar")}
      pendingLabel={t("Çıkarılıyor…")}
      mutation={remove}
      onConfirm={(close) =>
        remove.mutate(user.id, {
          onSuccess: () => {
            close()
            toast.success(t("{{email}} kurumdan çıkarıldı.", { email: user.email }))
          },
        })
      }
      trigger={
        <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Çıkar")}</span>
          <span className="sr-only">{t("{{email}} kişisini kurumdan çıkar", { email: user.email })}</span>
        </Button>
      }
    />
  )
}
