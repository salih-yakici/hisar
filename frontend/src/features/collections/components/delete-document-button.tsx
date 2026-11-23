import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { useDeleteDocument } from "@/features/collections/hooks/use-collections"
import type { DocumentItem } from "@/features/collections/types"

export function DeleteDocumentButton({ document: d }: { document: DocumentItem }) {
  const { t } = useTranslation()
  const remove = useDeleteDocument()
  // Söz biçimi: liste yenilenince satır (ve bu diyalog) sökülür; mutate'in onSuccess'i sökülmüş gözlemcide
  // çağrılmaz, bildirim hiç çıkmazdı (E2E'de aralıklı yakalandı). Söz bitince her durumda çalışır.
  const confirm = () =>
    remove.mutateAsync(d.id).then(() => {
      toast.success(t("“{{name}}” Silinenler'e taşındı; oradan geri alabilirsin.", { name: d.filename }))
    })
  return (
    <ConfirmDialog
      title={t("{{name}} silinsin mi?", { name: d.filename })}
      description={t(
        "Doküman aramadan hemen çıkar ve Silinenler'e taşınır; süre dolana kadar oradan geri alabilirsin. Sonra kalıcı silinir."
      )}
      confirmLabel={t("Silinenler'e taşı")}
      pendingLabel={t("Taşınıyor…")}
      mutation={remove}
      onConfirm={confirm}
      trigger={
        <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Sil")}</span>
          <span className="sr-only">{t("{{name}} dokümanını sil", { name: d.filename })}</span>
        </Button>
      }
    />
  )
}
