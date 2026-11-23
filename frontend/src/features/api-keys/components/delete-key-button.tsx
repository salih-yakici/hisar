import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { useDeleteApiKey } from "@/features/api-keys/hooks/use-api-keys"
import type { ApiKey } from "@/features/api-keys/types"

/**
 * Geri alınamaz işlem → onay (DNA). Onay butonu istek bitene kadar açık kalır; hata
 * diyalogda gösterilir, başarıda kapanır ve bildirim düşer.
 */
export function DeleteKeyButton({ apiKey }: { apiKey: ApiKey }) {
  const remove = useDeleteApiKey()
  const { t } = useTranslation()
  return (
    <ConfirmDialog
      title={t("“{{name}}” silinsin mi?", { name: apiKey.name })}
      description={t("Bu anahtarı kullanan uygulamalar hemen çalışmayı durdurur. İşlem geri alınamaz.")}
      confirmLabel={t("Anahtarı sil")}
      pendingLabel={t("Siliniyor…")}
      mutation={remove}
      onConfirm={(close) =>
        remove.mutate(apiKey.id, {
          onSuccess: () => {
            close()
            toast.success(t("“{{name}}” anahtarı silindi.", { name: apiKey.name }))
          },
        })
      }
      trigger={
        <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Sil")}</span>
          <span className="sr-only">{t("{{name}} anahtarını sil", { name: apiKey.name })}</span>
        </Button>
      }
    />
  )
}
