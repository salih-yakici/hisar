import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import {
  AlertDialog,
  AlertDialogAction,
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
import { useQuestionInsights, useSetQuestionInsights } from "../hooks/use-tenant"

/**
 * Soru konularını aç / kapat (ADR-033). Yalnızca kurum sahibi; açarken çalışanların bilgilendirileceği söylenir
 * (portal sohbetinde not gösterilir), kapatınca saklanan sorular ve konular hemen silinir.
 */
export function QuestionInsightsToggle({ isOwner }: { isOwner: boolean }) {
  const { t } = useTranslation()
  const setting = useQuestionInsights()
  const save = useSetQuestionInsights()
  if (!setting.data) return null
  const { enabled, retention_days, min_people } = setting.data
  if (!isOwner) {
    return (
      <p className="text-[13px] text-muted-foreground">
        {enabled ? t("Soru konuları açık.") : t("Açmak için kurum sahibine başvur.")}
      </p>
    )
  }
  const toggle = () =>
    save.mutate(!enabled, {
      onSuccess: () => toast.success(enabled ? t("Soru konuları kapatıldı.") : t("Soru konuları açıldı.")),
      onError: (e) => toast.error(errorMessage(e)),
    })
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant={enabled ? "outline" : "default"} size="sm">
          {enabled ? t("Soru konularını kapat") : t("Soru konularını aç")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>
            {enabled ? t("Soru konuları kapatılsın mı?") : t("Soru konuları açılsın mı?")}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {enabled
              ? t("Saklanan bütün sorular ve hesaplanmış konular hemen silinir.")
              : t(
                  "Portal sohbetindeki sorular kişisel veriler maskelenerek {{days}} gün tutulur ve her gece konulara gruplanır. Kimin sorduğu gösterilmez; bir konu en az {{k}} farklı kişi sorunca görünür. Çalışanlar sohbet ekranında bu konuda bilgilendirilir; aydınlatma metninizde de yer almalı.",
                  { days: retention_days, k: min_people }
                )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
          <AlertDialogAction onClick={toggle}>{enabled ? t("Kapat ve sil") : t("Aç")}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
