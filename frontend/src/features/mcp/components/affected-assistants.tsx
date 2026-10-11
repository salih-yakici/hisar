import { TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import type { AffectedAssistant } from "../types"

/** Silme / araç kapatma öncesi (ADR-049): bu bağlantıyı kullanan asistanlar. Çalışan asistan durmaz, uyarı görünür. */
export function AffectedAssistants({
  query,
}: {
  query: { data?: AffectedAssistant[]; isPending: boolean; isError: boolean }
}) {
  const { t } = useTranslation()
  if (query.isPending || query.isError || !query.data?.length) return null
  return (
    <div
      role="status"
      className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3 text-[13px]"
    >
      <TriangleAlertIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
      <p>
        {t(
          "Etkilenecek asistanlar: {{names}}. Çalışmaya devam ederler ama bu sistemin kapanan araçlarını kullanamazlar; asistan sayfalarında uyarı görünür.",
          {
            names: query.data.map((a) => a.name).join(", "),
          }
        )}
      </p>
    </div>
  )
}
