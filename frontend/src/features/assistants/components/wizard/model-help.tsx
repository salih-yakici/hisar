import { EyeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Badge } from "@/components/ui/badge"
import { formatNumber } from "@/lib/format"
import type { AvailableModel } from "@/lib/models/api"

/** Sihirbaz Model alanının yardım satırı: bağlam, resim okuyan modelde rozet (GR, `GET /models` `vision`) ve kurumun
 * kataloğunda görme modeli varsa ek düğmesinin kuralı. Model bilinmiyorsa çizmez. */
export function ModelHelp({ model, models }: { model: string; models: AvailableModel[] }) {
  const { t } = useTranslation()
  const m = models.find((x) => x.role === model)
  if (!m) return null
  return (
    <span className="flex flex-col gap-1">
      <span className="flex flex-wrap items-center gap-2">
        {t("Bağlam: {{value}} token", { value: formatNumber(m.context) })}
        {m.vision && (
          <Badge variant="secondary">
            <EyeIcon aria-hidden />
            {t("Resim okuyabilir")}
          </Badge>
        )}
      </span>
      {models.some((x) => x.vision) && (
        <span>
          {t(
            "Resim okuyabilen bir model seçersen kişiler bu asistana resim ekleyebilir (kurumda sohbette resim açıksa). Metin modelinde ek düğmesi yalnız dosya kabul eder."
          )}
        </span>
      )}
    </span>
  )
}
