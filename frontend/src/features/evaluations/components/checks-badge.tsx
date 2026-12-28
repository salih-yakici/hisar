/** Sonuçlar'daki rozet (IAK): önceki biten koşuya göre fark, yalnız kesin kontrollerden ve sunucunun kararıyla. Karar
 * yoksa (aynı ayar, az soru, kesin kontrol yok) rozet çıkmaz; karşılaştırma okunamazsa hatayı Karşılaştır sekmesi söyler. */
import { useTranslation } from "react-i18next"

import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip"
import { decisionValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { useEvalComparison } from "../hooks/use-evaluations"

const UNCLEAR = { label: k("Kesin kontrollerde: fark belirsiz"), tone: "neutral" } as const
const BADGE = enumMap(decisionValues)<{ label: string; tone: StatusTone } | null>({
  better: { label: k("Kesin kontrollerde: yeni daha iyi"), tone: "success" },
  worse: { label: k("Kesin kontrollerde: yeni daha kötü"), tone: "danger" },
  unclear: UNCLEAR,
  too_small: UNCLEAR,
  not_decided: null,
})

export function ChecksBadge({ assistantId, base, other }: { assistantId: string; base: string; other: string }) {
  const { t } = useTranslation()
  const decision = useEvalComparison(assistantId, base, other).data?.criteria.find(
    (c) => c.criterion === "checks"
  )?.decision
  const badge = decision && BADGE[decision]
  if (!badge) return null
  const content = <StatusBadge tone={badge.tone}>{t(badge.label)}</StatusBadge>
  if (badge !== UNCLEAR) return content
  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <button
            type="button"
            className="inline-flex min-h-6 items-center rounded-full outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {content}
          </button>
        </TooltipTrigger>
        <TooltipContent>{t("Bu, iki ayarın aynı olduğu anlamına gelmez.")}</TooltipContent>
      </Tooltip>
    </TooltipProvider>
  )
}
