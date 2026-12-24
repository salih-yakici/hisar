import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { useQuestionInsights, useUpdateQuestionInsights } from "../hooks/use-tenant"

/**
 * Soru konularını aç / kapat (ADR-033). Yalnızca kurum sahibi; açarken çalışanın bilgiyi nerede okuyacağı söylenir
 * (portal sohbetinde "i" simgesinin penceresi), kapatınca saklanan sorular ve konular hemen silinir.
 */
export function QuestionInsightsToggle({ isOwner }: { isOwner: boolean }) {
  const { t } = useTranslation()
  const setting = useQuestionInsights()
  const save = useUpdateQuestionInsights()
  if (!setting.data) return null
  const { enabled, retention_days, min_people } = setting.data
  if (!isOwner) {
    return (
      <p className="text-label text-muted-foreground">
        {enabled ? t("Soru konuları açık.") : t("Açmak için kurum sahibine başvur.")}
      </p>
    )
  }
  return (
    <ConfirmDialog
      title={enabled ? t("Soru konuları kapatılsın mı?") : t("Soru konuları açılsın mı?")}
      description={
        enabled
          ? t("Saklanan bütün sorular ve hesaplanmış konular hemen silinir.")
          : t(
              "Portal sohbetindeki sorular kişisel veriler maskelenerek {{days}} gün tutulur ve her gece konulara gruplanır. Kimin sorduğu gösterilmez; bir konu en az {{k}} farklı kişi sorunca görünür. Çalışanlar bu bilgiyi sohbet ekranındaki 'i' simgesinden okuyabilir; asıl bilgilendirme aydınlatma metninizde yer almalı.",
              { days: retention_days, k: min_people }
            )
      }
      confirmLabel={enabled ? t("Kapat ve sil") : t("Aç")}
      pendingLabel={t("Kaydediliyor…")}
      destructive={false}
      mutation={save}
      onConfirm={(close) =>
        save.mutate(!enabled, {
          onSuccess: () => {
            close()
            toast.success(enabled ? t("Soru konuları kapatıldı.") : t("Soru konuları açıldı."))
          },
        })
      }
      trigger={
        <Button variant={enabled ? "outline" : "default"} size="sm">
          {enabled ? t("Soru konularını kapat") : t("Soru konularını aç")}
        </Button>
      }
    />
  )
}
