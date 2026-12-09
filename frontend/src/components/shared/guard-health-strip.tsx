import { TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { formatDateTime } from "@/lib/format"

/** Koruma servisi ve koruma modeli sağlığı (KS K3): Koruma sayfası ve operatör koruma modeli kartı aynı şeridi
 * kullanır. Servise ulaşılamıyorsa istekler denetimsiz, model seçili ve yanıt vermiyorsa anlamsal denetimsiz geçer;
 * ikisi de sağlıklıysa hiçbir şey çizilmez. */
export function GuardHealthStrip({
  reachable,
  judgeHealthy,
  judgeSelected,
  errorAt,
}: {
  reachable: boolean
  judgeHealthy: boolean
  /** Koruma modeli seçili mi (kapalıyken yargıç sağlığı uyarısı yok) */
  judgeSelected: boolean
  errorAt: string | null
}) {
  const { t } = useTranslation()
  const message = !reachable
    ? t("Koruma servisine ulaşılamıyor; istekler denetimsiz geçiyor.")
    : judgeSelected && !judgeHealthy
      ? t("Koruma modeli yanıt vermiyor; istekler anlamsal denetimsiz geçiyor.")
      : null
  if (!message) return null
  return (
    <InlineError
      as="div"
      className="flex items-start gap-3 rounded-lg border border-destructive/30 bg-destructive/5 p-4"
    >
      <TriangleAlertIcon aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div className="flex min-w-0 flex-col gap-0.5">
        <span className="font-medium">{message}</span>
        {errorAt && <span className="text-xs">{t("Son hata: {{date}}", { date: formatDateTime(errorAt) })}</span>}
      </div>
    </InlineError>
  )
}
